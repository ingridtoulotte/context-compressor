"""Importance scoring.

Deterministic heuristic scorer. Produces importance in [0,1] from interpretable
signals, and tags segments that must never be dropped (constraints, decisions,
preferences, open questions). No model calls — fully auditable.
"""
from __future__ import annotations

import re

from .model import (
    CODE,
    CONSTRAINT,
    DECISION,
    PREFERENCE,
    QUESTION,
    SECTION,
    Segment,
)

# Cue lexicons -> these phrases mark high-value, must-keep content.
_CONSTRAINT_CUES = re.compile(
    r"\b(must|must not|never|always|require[ds]?|shall|forbidden|mandatory|"
    r"only|do not|don't|cannot|ensure|invariant|constraint|limit|deadline|"
    r"at least|at most|no more than)\b",
    re.I,
)
_DECISION_CUES = re.compile(
    r"\b(decided|decision|we will|we'll|chose|chosen|going with|approved|"
    r"agreed|final|use\s+\w+\s+instead|switch(?:ed)?\s+to|plan is)\b",
    re.I,
)
_PREF_CUES = re.compile(
    r"\b(prefer|preference|i like|i want|please always|convention|style|"
    r"standard|rule:|policy)\b",
    re.I,
)
_QUESTION_CUES = re.compile(r"\?\s*$|\b(unresolved|open question|TODO|FIXME|TBD)\b", re.I)
_FACT_CUES = re.compile(
    r"`[^`]+`|https?://|\b\d+(\.\d+)?\s*(%|ms|s|kb|mb|gb|tokens?|px|x)\b|"
    r"[A-Za-z0-9_./\\-]+\.(py|js|ts|md|json|yaml|yml|txt|html|css|rs|go)\b",
    re.I,
)
_LOW_VALUE = re.compile(
    r"^\s*(ok(ay)?|sure|thanks?|thank you|got it|sounds good|great|perfect|"
    r"you're welcome|no problem|certainly|of course|here you go|done)\b",
    re.I,
)


def classify(seg: Segment) -> None:
    """Tag a segment's special kind in-place if it matches a cue class."""
    t = seg.text
    if _CONSTRAINT_CUES.search(t):
        seg.tags.append(CONSTRAINT)
    if _DECISION_CUES.search(t):
        seg.tags.append(DECISION)
    if _PREF_CUES.search(t):
        seg.tags.append(PREFERENCE)
    if _QUESTION_CUES.search(t):
        seg.tags.append(QUESTION)


def is_critical(seg: Segment) -> bool:
    """Critical segments are never dropped, even if redundant-ish."""
    return any(tag in seg.tags for tag in (CONSTRAINT, DECISION, PREFERENCE))


def score(seg: Segment, *, position: float = 0.5) -> float:
    """position: 0=oldest, 1=newest (only used for conversation recency)."""
    classify(seg)
    s = 0.30  # base

    # cue bonuses
    if CONSTRAINT in seg.tags:
        s += 0.40
    if DECISION in seg.tags:
        s += 0.35
    if PREFERENCE in seg.tags:
        s += 0.25
    if QUESTION in seg.tags:
        s += 0.20

    # factual density (paths, code spans, numbers, urls)
    facts = len(_FACT_CUES.findall(seg.text))
    s += min(0.20, 0.04 * facts)

    # role weighting: user intent outranks assistant prose
    if seg.role == "user":
        s += 0.15
    elif seg.role == "assistant":
        s += 0.02
    elif seg.role == "tool":
        s -= 0.05

    # structure
    if seg.kind == SECTION:
        s += 0.10
    if seg.kind == CODE:
        s += 0.08

    # recency for conversations
    s += 0.10 * position

    # penalties
    if _LOW_VALUE.match(seg.text.strip()):
        s -= 0.35
    wc = len(seg.text.split())
    if wc > 400 and not is_critical(seg):
        s -= 0.10  # very long, verbose, non-critical
    if wc < 3:
        s -= 0.10

    return max(0.0, min(1.0, s))


def score_all(segments) -> None:
    n = max(1, len(segments) - 1)
    for i, seg in enumerate(segments):
        seg.importance = round(score(seg, position=i / n), 4)
