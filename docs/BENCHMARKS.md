# Benchmark Methodology

The goal of this benchmark is **honesty**, not a big number. A reduction only
counts if validation passes — i.e. the compressed context is provably a
verbatim subset of the input with every constraint/decision/preference retained.

## What is measured

| Metric | Definition |
|---|---|
| **Saved %** | `1 - compressed_tokens / original_tokens`. |
| **Effective multiplier** | `original_tokens / compressed_tokens` — how much raw context now fits in the same window. |
| **Exact dups** | Repeated segments removed losslessly (replaced by a reference). |
| **Near dups** | Segments dropped because they are ≥ threshold-similar to a kept one (labeled lossy). |
| **Dropped** | Low-importance, non-critical, non-canonical segments removed to reach the target. |
| **Validation** | PASS only if: kept text is verbatim, all references resolve, 100% of detected criticals preserved. |

## Token counting

Counts are **exact** when `tiktoken` is installed (`pip install context-compressor[exact]`),
otherwise a deterministic heuristic that tracks `cl100k_base` within a few
percent on mixed text/code. The benchmark header states which mode was used so
results are never ambiguous.

## Corpus

The corpus is generated deterministically by `benchmarks/gen_corpus.py` (seeded),
so anyone can reproduce it byte-for-byte without downloading large blobs. It is
designed to mimic **real** redundancy patterns, not to inflate ratios:

- `conversation.jsonl` — an agent log that re-reads the same files and the user
  restates the same rules (the dominant real-world waste pattern).
- `document.md` — a spec that repeats a definition and an example block in every
  section, plus boilerplate.
- `code.py` — a module with a helper duplicated across handlers and verbose,
  low-value comments.
- `mixed.md` — a project handoff dump combining rules, a short conversation, and
  a file pasted twice.

## Reproduce

```bash
python benchmarks/gen_corpus.py
python benchmarks/run_benchmark.py --target 0.65          # text table
python benchmarks/run_benchmark.py --target 0.65 --md     # markdown table
```

## Caveats (read these)

- **Synthetic corpus.** These files model realistic patterns but are generated.
  Your mileage depends on how repetitive your real context is. Highly unique
  prose compresses *less*; agent logs and multi-section docs compress *more*.
- **"Lossless" is scoped.** Exact dedup and whitespace handling are lossless.
  Near-dup removal and importance trimming are **near-lossless / lossy** and are
  always labeled as such in the output and audit log. The tool never claims a
  compressed artifact is identical when it is not.
- **No task-success eval yet.** v0.1 validates *fidelity* (verbatim subset,
  criticals kept). A downstream task-success benchmark (does an LLM answer the
  same with compressed vs. full context?) is on the roadmap and intentionally
  not claimed here.

See [`../benchmarks/RESULTS.md`](../benchmarks/RESULTS.md) for the current numbers.
