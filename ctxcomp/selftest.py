"""Built-in test suite: `python -m ctxcomp --selftest`.

Zero external deps. Asserts the engine's core guarantees, especially the
lossless/subset property and the never-drop-critical invariant.
"""
from __future__ import annotations

import json

from . import formats, segment, tokens
from .compress import compress
from .model import CONSTRAINT, DECISION, DROP, KEEP, NEAR_DUP, normalize
from .score import classify, is_critical
from .validate import validate

_PASS = 0
_FAIL = 0
_FAILED = []


def check(cond, name):
    global _PASS, _FAIL
    if cond:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILED.append(name)


def _conv_with_dups():
    msg = {"role": "tool", "content": "FILE README.md\n" + ("x" * 400)}
    lines = []
    lines.append(json.dumps({"role": "user", "content": "Build a parser. It MUST be deterministic and never use regex backtracking."}))
    lines.append(json.dumps({"role": "assistant", "content": "Sure, happy to help! I'll start now."}))
    for _ in range(6):  # six identical big tool outputs (repeated file reads)
        lines.append(json.dumps(msg))
    lines.append(json.dumps({"role": "user", "content": "We decided to use the shunting-yard algorithm."}))
    lines.append(json.dumps({"role": "assistant", "content": "Got it."}))
    return "\n".join(lines)


def run() -> int:
    # --- token counting -----------------------------------------------------
    check(tokens.count("") == 0, "tokens empty=0")
    check(tokens.count("hello world") >= 2, "tokens nonzero")
    check(tokens.count("a" * 400) > tokens.count("a" * 40), "tokens monotonic")

    # --- normalization ------------------------------------------------------
    check(normalize("  Foo   BAR\n baz ") == "foo bar baz", "normalize ws+case")

    # --- conversation: exact dedup is lossless ------------------------------
    text = _conv_with_dups()
    r = compress(text, mode="conversation", target=0.5)
    check(r.n_exact >= 5, "exact dups detected (>=5)")
    check(r.ratio > 0.3, "conversation ratio > 30%%")
    v = validate(r)
    check(v.subset_ok, "kept text is verbatim subset")
    check(v.refs_ok, "references resolve")

    # --- critical never dropped --------------------------------------------
    check(v.constraints_ok, "critical preserved")
    crit_texts = [s.text for s in r.bundle.segments if is_critical(s)]
    check(any("MUST be deterministic" in t for t in crit_texts), "constraint tagged")
    kept_texts = " ".join(s.text for s in r.bundle.segments if s.status == KEEP)
    check("MUST be deterministic" in kept_texts, "constraint kept in output")
    check("shunting-yard" in kept_texts, "decision kept in output")

    # --- determinism --------------------------------------------------------
    r2 = compress(text, mode="conversation", target=0.5)
    check(formats.to_json(r) == formats.to_json(r2), "deterministic output")

    # --- near-dup detection -------------------------------------------------
    base = "The configuration loader reads YAML files from the config directory and merges them."
    near = "The configuration loader reads YAML files from the config directory and merges them together."
    doc = base + "\n\n" + near + "\n\n" + "Totally unrelated sentence about cats."
    rn = compress(doc, mode="document", target=0.1, near_threshold=0.7)
    check(any(s.status == NEAR_DUP for s in rn.bundle.segments), "near-dup detected")

    # --- document: code fences preserved as atomic units --------------------
    md = "# Title\n\nText.\n\n```python\ndef f():\n    return 1\n```\n\nMore text."
    b = segment.build(md, mode="document")
    code_segs = [s for s in b.segments if s.kind == "code"]
    check(len(code_segs) == 1, "one code fence segment")
    check("def f():" in code_segs[0].text, "code fence intact")

    # --- code mode: splits defs, never alters bytes -------------------------
    src = "import os\n\ndef a():\n    return 1\n\ndef b():\n    return 2\n"
    bc = segment.build(src, mode="code")
    joined = "".join(s.text for s in bc.segments)
    check("def a():" in joined and "def b():" in joined, "code defs present")

    # --- memory mode --------------------------------------------------------
    mem = "- Always run tests before commit.\n- Prefer tabs over spaces.\n- We use pnpm."
    rm = compress(mem, mode="memory", target=0.1)
    vm = validate(rm)
    check(vm.subset_ok, "memory subset ok")

    # --- empty / tiny input -------------------------------------------------
    re_ = compress("", mode="auto")
    check(re_.orig_tokens == 0 and re_.ratio == 0.0, "empty input safe")
    rt = compress("hi", mode="auto")
    check(validate(rt).ok, "tiny input validates")

    # --- export formats parse ----------------------------------------------
    j = json.loads(formats.to_json(r))
    check(j["stats"]["exact_dups"] == r.n_exact, "json stats match")
    check("# " in formats.to_markdown(r), "markdown has heading")
    check("AUDIT" in formats.to_audit(r), "audit renders")

    # --- ratio math ---------------------------------------------------------
    check(abs(r.ratio - (1 - r.kept_tokens / r.orig_tokens)) < 1e-9, "ratio math")
    check(r.effective_multiplier >= 1.0, "effective multiplier >= 1")

    # --- subset property over a larger synthetic corpus ---------------------
    big = "\n\n".join(
        ["Paragraph %d about topic %d with detail." % (i, i % 5) for i in range(60)]
    )
    rb = compress(big, mode="document", target=0.6)
    check(validate(rb).subset_ok, "large corpus subset ok")
    check(rb.ratio > 0.0, "large corpus compressed")

    # --- classify sanity ----------------------------------------------------
    from .model import Segment
    s = Segment(idx=0, kind="paragraph", text="You must never delete the prod db.")
    classify(s)
    check(CONSTRAINT in s.tags, "classify constraint")
    s2 = Segment(idx=0, kind="paragraph", text="We decided to go with Postgres.")
    classify(s2)
    check(DECISION in s2.tags, "classify decision")

    total = _PASS + _FAIL
    print("\nselftest: %d/%d passed" % (_PASS, total))
    if _FAILED:
        print("FAILED:")
        for n in _FAILED:
            print("  - " + n)
        return 1
    print("ALLPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
