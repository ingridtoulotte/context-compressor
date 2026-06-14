"""Structure reconstruction + export.

Turns a compressed Bundle into a clean, reviewable representation with explicit
blocks (Constraints / Decisions / Preferences / Open Questions / References /
Context), or into JSON / raw-kept formats.
"""
from __future__ import annotations

import json

from .model import (
    CONSTRAINT,
    DECISION,
    DROP,
    KEEP,
    PREFERENCE,
    QUESTION,
    REFERENCE,
)
from .score import is_critical


def _collect_exclusive(segs):
    """Assign each kept special segment to exactly one block, highest priority
    first: constraint > decision > preference > question."""
    constraints, decisions, prefs, questions = [], [], [], []
    claimed = set()
    order = [(CONSTRAINT, constraints), (DECISION, decisions),
             (PREFERENCE, prefs), (QUESTION, questions)]
    for tag, bucket in order:
        for s in segs:
            if s.status == KEEP and tag in s.tags and s.idx not in claimed:
                bucket.append(s)
                claimed.add(s.idx)
    return constraints, decisions, prefs, questions, claimed


def to_markdown(result, *, title: str = "Compressed Context") -> str:
    segs = result.bundle.segments
    kept = [s for s in segs if s.status == KEEP]

    constraints, decisions, prefs, questions, special_ids = _collect_exclusive(segs)
    body = [s for s in kept if s.idx not in special_ids]

    out = []
    out.append("# %s" % title)
    out.append("")
    out.append("> Compressed by context-compressor — mode: `%s` · "
               "%d -> %d tokens (%.0f%% smaller) · %.2fx effective context."
               % (result.mode, result.orig_tokens, result.kept_tokens,
                  result.ratio * 100, result.effective_multiplier))
    out.append("")

    def block(name, items, prefix="- "):
        if not items:
            return
        out.append("## %s" % name)
        for s in items:
            txt = s.text.strip().replace("\n", " ")
            out.append("%s%s" % (prefix, txt))
        out.append("")

    block("Constraints", constraints)
    block("Decisions", decisions)
    block("Preferences", prefs)
    block("Open Questions", questions)

    if body:
        out.append("## Context")
        out.append("")
        for s in body:
            t = s.text.rstrip()
            if s.role:
                out.append("**%s:** %s" % (s.role.capitalize(), t))
            else:
                out.append(t)
            out.append("")

    return "\n".join(out).rstrip() + "\n"


def to_prompt(result) -> str:
    """Minimal prompt-ready format: kept segments concatenated, special blocks
    hoisted to the top so the model sees constraints first."""
    md = to_markdown(result, title="Context")
    return md


def to_json(result) -> str:
    segs = result.bundle.segments
    payload = {
        "mode": result.mode,
        "stats": {
            "orig_tokens": result.orig_tokens,
            "kept_tokens": result.kept_tokens,
            "ratio": round(result.ratio, 4),
            "effective_multiplier": round(result.effective_multiplier, 3),
            "segments_total": result.n_total,
            "segments_kept": result.n_kept,
            "exact_dups": result.n_exact,
            "near_dups": result.n_near,
            "dropped": result.n_dropped,
        },
        "segments": [
            {
                "idx": s.idx,
                "kind": s.kind,
                "role": s.role,
                "status": s.status,
                "fidelity": s.fidelity,
                "importance": s.importance,
                "ref": s.ref,
                "tags": s.tags,
                "tokens": s.tokens,
                "text": s.text if s.status == KEEP else None,
            }
            for s in segs
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def to_audit(result) -> str:
    """Human-readable audit log: every segment with its decision + reason."""
    segs = result.bundle.segments
    lines = ["AUDIT — %s mode" % result.mode, ""]
    for s in segs:
        mark = {KEEP: "KEEP", DROP: "DROP"}.get(s.status, s.status.upper())
        ref = " ->#%d" % s.ref if s.ref is not None else ""
        tags = ("[" + ",".join(s.tags) + "]") if s.tags else ""
        preview = s.text.strip().replace("\n", " ")[:70]
        lines.append("#%-4d %-9s imp=%.2f %-9s %s%s  %s" % (
            s.idx, mark, s.importance, s.fidelity, ref, tags, preview))
    return "\n".join(lines)
