"""Pytest entry points. The exhaustive suite lives in ctxcomp.selftest (also
runnable with `python -m ctxcomp --selftest` and zero external deps); these
wrap it plus a few targeted invariant checks for CI readability."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ctxcomp import compress, validate, selftest  # noqa: E402
from ctxcomp.model import KEEP  # noqa: E402


def test_selftest_allpass():
    assert selftest.run() == 0


def test_lossless_subset_and_refs():
    text = "\n".join(json.dumps({"role": "tool", "content": "BLOCK " + "z" * 200})
                      for _ in range(8))
    r = compress(text, mode="conversation", target=0.5)
    v = validate(r)
    assert r.n_exact >= 6          # repeated blocks deduped
    assert v.subset_ok and v.refs_ok
    assert r.ratio > 0.5


def test_constraints_never_lost():
    text = ("You MUST never log secrets.\n\n"
            + "\n\n".join("Filler paragraph number %d." % i for i in range(40)))
    r = compress(text, mode="document", target=0.8, aggressive=True)
    v = validate(r)
    assert v.constraints_ok
    kept = " ".join(s.text for s in r.bundle.segments if s.status == KEEP)
    assert "MUST never log secrets" in kept


def test_determinism():
    text = "Repeated line.\n\n" * 20 + "Unique tail."
    a = compress(text, mode="document", target=0.5)
    b = compress(text, mode="document", target=0.5)
    assert a.kept_tokens == b.kept_tokens and a.n_exact == b.n_exact


def test_empty_safe():
    r = compress("", mode="auto")
    assert r.orig_tokens == 0 and r.ratio == 0.0
    assert validate(r).ok
