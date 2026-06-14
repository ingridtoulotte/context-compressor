# Benchmark Results

Target reduction: **65%** · Token counting: **exact (tiktoken)** · Engine: deterministic, extractive.

| File | Mode | Orig | Comp | Saved | Effective | Exact dups | Near dups | Dropped | Validation |
|---|---|--:|--:|--:|--:|--:|--:|--:|:--:|
| `code.py` | code | 846 | 277 | **67%** | 3.05x | 11 | 0 | 4 | ✅ |
| `conversation.jsonl` | conversation | 1997 | 248 | **88%** | 8.05x | 30 | 0 | 0 | ✅ |
| `document.md` | document | 1220 | 270 | **78%** | 4.52x | 48 | 0 | 0 | ✅ |
| `mixed.md` | document | 335 | 205 | **39%** | 1.63x | 1 | 0 | 5 | ✅ |
| **Total** | | **4398** | **1000** | **77%** | **4.40x** | | | | ✅ |

> Validation ✅ means: every kept token is verbatim from the input, all dedup references resolve, and 100% of detected constraints / decisions / preferences were preserved.

