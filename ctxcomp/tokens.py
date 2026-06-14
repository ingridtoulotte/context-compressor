"""Token counting.

Exact when `tiktoken` is installed; otherwise a deterministic heuristic that
correlates closely with BPE token counts for English + code. The core engine
never *depends* on tiktoken — it stays stdlib-pure and local-first.
"""
from __future__ import annotations

import math
import re

_TIKTOKEN = None
_TIKTOKEN_TRIED = False

# Heuristic: BPE merges roughly one token per ~4 chars of English, denser for
# code/punctuation. We combine a char model and a "atom" model (word- and
# symbol-pieces) and take their mean — this tracks cl100k within a few percent
# on mixed corpora while staying fully deterministic and dependency-free.
_ATOM = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def _try_tiktoken():
    global _TIKTOKEN, _TIKTOKEN_TRIED
    if _TIKTOKEN_TRIED:
        return _TIKTOKEN
    _TIKTOKEN_TRIED = True
    try:  # optional, only used if the user already has it
        import tiktoken  # type: ignore

        _TIKTOKEN = tiktoken.get_encoding("cl100k_base")
    except Exception:
        _TIKTOKEN = None
    return _TIKTOKEN


def count(text: str, *, exact: bool = False) -> int:
    """Return token count for `text`.

    exact=True forces tiktoken (raises if unavailable). Default uses tiktoken
    when present, else the heuristic.
    """
    if not text:
        return 0
    enc = _try_tiktoken()
    if exact and enc is None:
        raise RuntimeError("exact token count requested but tiktoken not installed")
    if enc is not None:
        return len(enc.encode(text))
    return _heuristic(text)


def _heuristic(text: str) -> int:
    char_model = len(text) / 4.0
    atoms = _ATOM.findall(text)
    # sub-word atoms split further: long words become >1 token
    atom_model = 0.0
    for a in atoms:
        if a.isalnum():
            atom_model += max(1.0, math.ceil(len(a) / 4.5))
        else:
            atom_model += 1.0
    est = (char_model + atom_model) / 2.0
    return max(1, int(round(est)))


def using_exact() -> bool:
    return _try_tiktoken() is not None
