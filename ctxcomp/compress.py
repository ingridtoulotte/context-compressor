"""Compression orchestrator.

Runs the pipeline and applies a drop/keep policy driven by a target ratio.
Order of operations:
  segment -> score -> exact dedup -> near dedup -> importance cutoff -> trim.

The policy is *conservative by construction*: it removes provable redundancy
first (lossless), then near-duplicates (labeled), and only then drops the
lowest-importance non-critical segments to reach the target — never touching
constraints, decisions, or preferences.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import redundancy, score, segment, tokens
from .model import (
    DROP,
    KEEP,
    AMBIGUOUS,
    Bundle,
    Segment,
)


@dataclass
class CompressResult:
    bundle: Bundle
    mode: str
    orig_tokens: int
    kept_tokens: int
    n_total: int
    n_kept: int
    n_exact: int
    n_near: int
    n_dropped: int
    target: float

    @property
    def ratio(self) -> float:
        if self.orig_tokens == 0:
            return 0.0
        return 1.0 - self.kept_tokens / self.orig_tokens

    @property
    def effective_multiplier(self) -> float:
        if self.kept_tokens == 0:
            return 0.0
        return self.orig_tokens / self.kept_tokens


def compress(
    text: str,
    mode: str = "auto",
    *,
    target: float = 0.65,
    near_threshold: float = 0.82,
    filename: str = "",
    keep_floor: float = 0.55,
    aggressive: bool = False,
) -> CompressResult:
    """Compress `text`. target = desired fraction removed (0.65 = aim 65% off).

    keep_floor: importance below which a non-critical segment is eligible to drop
    once redundancy alone hasn't met the target. Critical segments and segments
    >= keep_floor are always kept.
    """
    bundle = segment.build(text, mode=mode, filename=filename)
    segs = bundle.segments
    orig_tokens = tokens.count(text)

    score.score_all(segs)
    n_exact = redundancy.exact_dedup(segs)
    n_near = redundancy.near_dedup(segs, threshold=near_threshold)

    # importance-driven trimming to approach the target
    n_dropped = _trim_to_target(
        segs, orig_tokens, target, keep_floor, aggressive
    )

    kept = [s for s in segs if s.status == KEEP]
    kept_tokens = sum(s.tokens for s in kept)

    return CompressResult(
        bundle=bundle,
        mode=bundle.mode,
        orig_tokens=orig_tokens,
        kept_tokens=kept_tokens,
        n_total=len(segs),
        n_kept=len(kept),
        n_exact=n_exact,
        n_near=n_near,
        n_dropped=n_dropped,
        target=target,
    )


def _trim_to_target(segs, orig_tokens, target, keep_floor, aggressive) -> int:
    """Drop lowest-importance non-critical segments until target reached."""
    if orig_tokens == 0:
        return 0
    target_tokens = orig_tokens * (1.0 - target)
    cur = sum(s.tokens for s in segs if s.status == KEEP)
    if cur <= target_tokens:
        return 0

    # never drop a segment that another (deduped) segment points to as its
    # canonical copy — doing so would orphan the reference and lose content.
    referenced = {s.ref for s in segs if s.ref is not None}

    # candidates: KEEP, non-critical, below the keep_floor, not a canonical.
    floor = keep_floor if not aggressive else min(0.95, keep_floor + 0.20)
    cands = [
        s for s in segs
        if s.status == KEEP
        and not score.is_critical(s)
        and s.importance < floor
        and s.idx not in referenced
    ]
    # drop lowest importance first; tie-break by larger token cost
    cands.sort(key=lambda s: (s.importance, -s.tokens))

    n = 0
    for s in cands:
        if cur <= target_tokens:
            break
        s.status = DROP
        # if the segment carried any factual cues, flag it for review
        if score._FACT_CUES.search(s.text):
            s.fidelity = AMBIGUOUS
        cur -= s.tokens
        n += 1
    return n
