"""Benchmark runner.

Compresses every file in benchmarks/corpus and reports, per file:
  original tokens, compressed tokens, reduction %, effective multiplier,
  exact/near/dropped counts, and the validation verdict.

Honesty rules baked in:
  * reduction is measured, never assumed.
  * validation must PASS (kept text verbatim, refs resolve, criticals kept) or
    the row is flagged. A reduction with a failing validation is not a win.
  * if tiktoken is installed, counts are exact; otherwise heuristic (noted).

Run:  python benchmarks/run_benchmark.py
      python benchmarks/run_benchmark.py --target 0.7 --md > RESULTS.md
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ctxcomp import tokens  # noqa: E402
from ctxcomp.compress import compress  # noqa: E402
from ctxcomp.validate import validate  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "corpus")

MODE_BY_EXT = {".jsonl": "conversation", ".py": "code", ".md": "auto"}


def run(target=0.65, as_md=False):
    files = sorted(glob.glob(os.path.join(CORPUS, "*")))
    if not files:
        import gen_corpus  # type: ignore
        gen_corpus.main()
        files = sorted(glob.glob(os.path.join(CORPUS, "*")))

    rows = []
    for path in files:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
        ext = os.path.splitext(path)[1]
        mode = MODE_BY_EXT.get(ext, "auto")
        r = compress(text, mode=mode, target=target, filename=path)
        v = validate(r)
        rows.append({
            "file": os.path.basename(path),
            "mode": r.mode,
            "orig": r.orig_tokens,
            "comp": r.kept_tokens,
            "pct": r.ratio * 100,
            "mult": r.effective_multiplier,
            "exact": r.n_exact,
            "near": r.n_near,
            "drop": r.n_dropped,
            "valid": "PASS" if v.ok else "WARN",
        })

    exact = tokens.using_exact()
    if as_md:
        _print_md(rows, target, exact)
    else:
        _print_text(rows, target, exact)
    return rows


def _agg(rows):
    o = sum(r["orig"] for r in rows)
    c = sum(r["comp"] for r in rows)
    pct = (1 - c / o) * 100 if o else 0
    allpass = all(r["valid"] == "PASS" for r in rows)
    return o, c, pct, allpass


def _print_text(rows, target, exact):
    print("\ncontext-compressor benchmark  (target=%.0f%%, tokens=%s)\n"
          % (target * 100, "exact/tiktoken" if exact else "heuristic"))
    hdr = "%-18s %-12s %8s %8s %7s %6s %5s %5s %5s  %s" % (
        "file", "mode", "orig", "comp", "saved", "mult", "dup", "near", "drop", "valid")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print("%-18s %-12s %8d %8d %6.0f%% %5.2fx %5d %5d %5d  %s" % (
            r["file"], r["mode"], r["orig"], r["comp"], r["pct"], r["mult"],
            r["exact"], r["near"], r["drop"], r["valid"]))
    o, c, pct, allpass = _agg(rows)
    print("-" * len(hdr))
    print("%-18s %-12s %8d %8d %6.0f%%  %s" % (
        "TOTAL", "", o, c, pct, "ALLPASS" if allpass else "SOME WARN"))


def _print_md(rows, target, exact):
    print("# Benchmark Results\n")
    print("Target reduction: **%.0f%%** · Token counting: **%s** · "
          "Engine: deterministic, extractive.\n"
          % (target * 100, "exact (tiktoken)" if exact else "heuristic"))
    print("| File | Mode | Orig | Comp | Saved | Effective | Exact dups | "
          "Near dups | Dropped | Validation |")
    print("|---|---|--:|--:|--:|--:|--:|--:|--:|:--:|")
    for r in rows:
        print("| `%s` | %s | %d | %d | **%.0f%%** | %.2fx | %d | %d | %d | %s |" % (
            r["file"], r["mode"], r["orig"], r["comp"], r["pct"], r["mult"],
            r["exact"], r["near"], r["drop"],
            "✅" if r["valid"] == "PASS" else "⚠️"))
    o, c, pct, allpass = _agg(rows)
    print("| **Total** | | **%d** | **%d** | **%.0f%%** | **%.2fx** | | | | %s |"
          % (o, c, pct, o / c if c else 0, "✅" if allpass else "⚠️"))
    print("\n> Validation ✅ means: every kept token is verbatim from the "
          "input, all dedup references resolve, and 100% of detected "
          "constraints / decisions / preferences were preserved.\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--target", type=float, default=0.65)
    p.add_argument("--md", action="store_true")
    a = p.parse_args()
    run(target=a.target, as_md=a.md)
