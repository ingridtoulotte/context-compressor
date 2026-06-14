"""Redundancy detection.

Two passes, both deterministic:
  1. Exact dedup  — identical normalized text -> reference canonical (LOSSLESS).
  2. Near dedup   — Jaccard over token shingles >= threshold -> drop (labeled).

Exact dedup is the workhorse on agent logs (repeated tool outputs / file reads)
and is information-preserving: the duplicate is replaced by a pointer, not lost.
"""
from __future__ import annotations

from .model import (
    DEDUP,
    EXACT,
    NEAR_DUP,
    REDUNDANT,
    Segment,
)
from .score import is_critical


def exact_dedup(segments) -> int:
    """Mark exact duplicates. First occurrence is canonical. Returns count."""
    seen = {}
    n = 0
    for seg in segments:
        if not seg.text.strip():
            continue
        h = seg.hash
        if h in seen:
            seg.status = DEDUP
            seg.fidelity = REDUNDANT
            seg.ref = seen[h]
            n += 1
        else:
            seen[h] = seg.idx
    return n


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def near_dedup(segments, threshold: float = 0.82, k: int = 8) -> int:
    """Mark near-duplicates of an earlier KEPT segment. Critical segments are
    never dropped this way. Returns count."""
    kept = []  # (idx, shingles)
    n = 0
    for seg in segments:
        if seg.status != "keep":
            continue
        if is_critical(seg):
            kept.append((seg.idx, seg.shingles(k)))
            continue
        sh = seg.shingles(k)
        dup_of = None
        for idx, ksh in kept:
            if _jaccard(sh, ksh) >= threshold:
                dup_of = idx
                break
        if dup_of is not None:
            seg.status = NEAR_DUP
            seg.fidelity = REDUNDANT
            seg.ref = dup_of
            n += 1
        else:
            kept.append((seg.idx, sh))
    return n
