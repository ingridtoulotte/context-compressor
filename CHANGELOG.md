# Changelog

All notable changes to this project are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.

## [0.1.0] — 2026-06-14

First public release.

### Added
- Deterministic, extractive compression engine (stdlib-only core).
- Content-aware modes: `conversation`, `document`, `code`, `memory`, `auto`.
- Exact dedup (lossless) + near-dup detection (Jaccard over token shingles).
- Heuristic importance scoring with cue-based tagging of constraints,
  decisions, preferences, and open questions.
- Conservative, target-driven trimming that never drops criticals or canonicals.
- Trust layer (`validate`): verbatim-subset check, reference integrity,
  100%-critical-preservation check, ambiguity flags.
- Exports: structured markdown, JSON, prompt-ready, and a human-readable audit log.
- Shareable terminal report with before/after, ratio bar, effective multiplier,
  removal breakdown, and validation verdict (ASCII fallback for non-UTF terminals).
- CLI (`ctxcomp`) with stdin support and `--selftest`.
- Token counting: exact via optional `tiktoken`, deterministic heuristic otherwise.
- Reproducible benchmark harness + seeded synthetic corpus.
- 29-check built-in selftest and pytest suite; CI on 3 OSes × Python 3.8/3.11/3.12.
