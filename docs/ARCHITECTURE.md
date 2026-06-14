# Architecture

context-compressor is a small, deterministic, **extractive** pipeline. It never
generates new text — it *selects, references, and structures* existing text — so
its central guarantee ("every kept token is verbatim from the input") is
provable rather than promised.

```
            ┌───────────┐   ┌──────────────┐   ┌───────────┐   ┌──────────────┐
  input ──▶ │ segment   │─▶ │ score        │─▶ │ redundancy│─▶ │ compress     │
            │ (mode)    │   │ (importance) │   │ exact+near│   │ (policy/trim)│
            └───────────┘   └──────────────┘   └───────────┘   └──────┬───────┘
                                                                       │
                              ┌──────────────┐   ┌───────────┐   ┌─────▼───────┐
                    output ◀──│ format       │◀──│ validate  │◀──│ annotated   │
                    md/json   │ (structure)  │   │ (trust)   │   │ segments    │
                              └──────────────┘   └───────────┘   └─────────────┘
```

## Modules (`ctxcomp/`)

| File | Role |
|---|---|
| `tokens.py` | Token counting. Exact via `tiktoken` if present; else a deterministic heuristic. |
| `model.py` | `Segment` / `Bundle` data model, normalization, hashing, shingling. |
| `segment.py` | Content-aware splitting: conversation (JSONL / chat), document (markdown), code (defs), memory. |
| `score.py` | Heuristic importance scoring + cue-based tagging (constraint / decision / preference / question). |
| `redundancy.py` | Exact dedup (lossless) + near-dup detection (Jaccard over token shingles). |
| `compress.py` | Orchestrator + drop/keep policy driven by a target ratio. |
| `validate.py` | Trust layer: subset, reference integrity, critical preservation, ambiguity flags. |
| `formats.py` | Structure reconstruction → markdown / json / prompt / audit. |
| `report.py` | The shareable terminal report. |
| `cli.py` | Command-line interface. |
| `selftest.py` | Built-in zero-dependency test suite. |

## Design decisions

**Extractive, not generative.** A generative summarizer can hallucinate and is
non-deterministic. By restricting the engine to selection + referencing, we get
reproducibility, auditability, and a provable no-fabrication property. The
trade-off — the engine cannot *rewrite* two paragraphs into one shorter one — is
deliberate, and is the seam where an optional LLM rewrite stage can later plug
in behind the same validation gate. See the Roadmap in the README.

**Exact dedup is the workhorse.** Real LLM context bloat is dominated by
*repetition*, not verbosity: agents re-read the same files, users restate the
same rules, docs duplicate definitions and examples. Exact dedup replaces a
repeat with a reference to its first occurrence — fully information-preserving —
and accounts for the bulk of the reduction on realistic inputs.

**Importance trimming is last and conservative.** Only after provable
redundancy is removed does the policy drop the lowest-importance, non-critical,
non-canonical segments to approach the target. Constraints, decisions, and
preferences are never eligible. Anything dropped that carried factual cues
(paths, numbers, code spans, URLs) is flagged `AMBIGUOUS` for review.

**Determinism.** No randomness, no model calls in the core. Same input + same
flags → byte-identical output. This is asserted in the test suite.

## Complexity

Segmentation and scoring are O(n) in segments. Exact dedup is O(n) via hashing.
Near-dup is O(k²) over *kept* segments in the naive form shipped here (fine for
typical conversation/doc sizes); a MinHash/LSH backend is a planned drop-in for
very large corpora.
