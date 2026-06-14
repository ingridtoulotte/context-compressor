"""Core data model: Segment + Bundle.

A Segment is the atomic unit of context. The whole pipeline annotates Segments
(importance, redundancy status) rather than mutating raw text, so every decision
is auditable and the output is reviewable.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Optional

from . import tokens

# Segment kinds
TURN = "turn"
TOOL_RESULT = "tool_result"
SECTION = "section"
PARAGRAPH = "paragraph"
CODE = "code"
DECISION = "decision"
CONSTRAINT = "constraint"
REFERENCE = "reference"
PREFERENCE = "preference"
QUESTION = "question"

# Status set by the compressor
KEEP = "keep"            # retained verbatim
DEDUP = "dedup"          # exact duplicate, replaced by a reference to canonical
NEAR_DUP = "near_dup"    # near-duplicate, dropped (labeled lossy)
DROP = "drop"            # low-importance redundant boilerplate, dropped

# Fidelity labels (the trust model)
EXACT = "exact"              # byte-identical retained
HIGH = "high"               # retained, only whitespace normalized
REDUNDANT = "redundant"     # intentionally removed duplicate
AMBIGUOUS = "ambiguous"     # flagged: removal may lose nuance

_WS = re.compile(r"\s+")
_WORD = re.compile(r"\w+", re.UNICODE)


def normalize(text: str) -> str:
    return _WS.sub(" ", text.strip()).lower()


@dataclass
class Segment:
    idx: int
    kind: str
    text: str
    role: str = ""                 # user|assistant|system|tool|""
    importance: float = 0.0
    status: str = KEEP
    fidelity: str = EXACT
    ref: Optional[int] = None      # canonical idx if DEDUP
    tags: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    @property
    def tokens(self) -> int:
        return tokens.count(self.text)

    @property
    def norm(self) -> str:
        return normalize(self.text)

    @property
    def hash(self) -> str:
        return hashlib.sha1(self.norm.encode("utf-8")).hexdigest()[:12]

    def shingles(self, k: int = 8) -> set:
        # word-only tokens so trailing punctuation ("them." vs "them") does not
        # fragment shingles and defeat near-duplicate matching.
        toks = _WORD.findall(self.norm)
        if len(toks) < k:
            return {" ".join(toks)} if toks else set()
        return {" ".join(toks[i : i + k]) for i in range(len(toks) - k + 1)}


@dataclass
class Bundle:
    """A segmented context plus the mode it was parsed under."""

    mode: str
    segments: list  # list[Segment]
    source_text: str = ""

    def kept(self):
        return [s for s in self.segments if s.status == KEEP]

    def total_tokens(self) -> int:
        return tokens.count(self.source_text) if self.source_text else sum(
            s.tokens for s in self.segments
        )
