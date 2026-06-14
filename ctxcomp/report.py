"""Terminal report — the shareable 'I want this now' moment.

Renders a compact box with before/after sizes, compression ratio, a visual bar,
the breakdown of what was removed (exact dups / near dups / low-value), the
effective-context multiplier, and the validation verdict.
"""
from __future__ import annotations

import os
import sys

_USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _unicode_ok() -> bool:
    enc = (getattr(sys.stderr, "encoding", None) or "").lower()
    if "utf" in enc:
        return True
    try:
        "─█░✓⚠".encode(enc or "ascii")
        return True
    except Exception:
        return False


_UNI = _unicode_ok()
_HLINE = "─" if _UNI else "-"
_FULL = "█" if _UNI else "#"
_EMPTY = "░" if _UNI else "."
_OK = "✓" if _UNI else "OK"
_WARN = "⚠" if _UNI else "!!"
_DOT = "·" if _UNI else "-"


def _c(code, s):
    if not _USE_COLOR:
        return s
    return "\033[%sm%s\033[0m" % (code, s)


def _dim(s):
    return _c("2", s)


def _bold(s):
    return _c("1", s)


def _green(s):
    return _c("32", s)


def _yellow(s):
    return _c("33", s)


def _cyan(s):
    return _c("36", s)


def _red(s):
    return _c("31", s)


def _human(n: int) -> str:
    if n >= 1_000_000:
        return "%.2fM" % (n / 1_000_000)
    if n >= 1_000:
        return "%.1fK" % (n / 1_000)
    return str(n)


def _bar(ratio: float, width: int = 32) -> str:
    removed = int(round(ratio * width))
    kept = width - removed
    return _green(_FULL * kept) + _dim(_EMPTY * removed)


def render(result, validation=None, *, width: int = 58) -> str:
    r = result
    line = _HLINE * width
    out = []

    def row(s=""):
        out.append("  " + s)

    out.append("")
    out.append(_bold("  context-compressor") + _dim("  " + _DOT + "  mode: ") + _cyan(r.mode))
    out.append(_dim("  " + line))

    # before / after
    row("%-14s %s tokens" % ("before", _bold(_human(r.orig_tokens))))
    row("%-14s %s tokens" % ("after", _bold(_green(_human(r.kept_tokens)))))
    row("")

    # the headline ratio
    pct = "%.0f%%" % (r.ratio * 100)
    row("%s  %s smaller" % (_bar(r.ratio, width - 22), _bold(_green(pct))))
    row("")

    # effective context
    mult = "%.2fx" % r.effective_multiplier
    row(_dim("effective context  ") + _bold(_cyan(mult))
        + _dim("  (same window now holds %s of raw context)"
               % _human(int(r.orig_tokens))))
    row("")

    # what was removed
    out.append(_dim("  " + line))
    row(_bold("removed"))
    row("  %-22s %4d  %s" % ("exact duplicates", r.n_exact, _dim("lossless")))
    row("  %-22s %4d  %s" % ("near duplicates", r.n_near, _yellow("labeled")))
    row("  %-22s %4d  %s" % ("low-value segments", r.n_dropped, _yellow("by importance")))
    row("")
    row(_bold("kept") + "   %d of %d segments" % (r.n_kept, r.n_total))

    # validation
    if validation is not None:
        out.append(_dim("  " + line))
        v = validation
        verdict = _green(_OK + " PASS") if v.ok else _red(_WARN + " WARN")
        row(_bold("validation  ") + verdict)
        row("  %-22s %s" % ("kept text is verbatim", _green("yes") if v.subset_ok else _red("NO")))
        row("  %-22s %s" % ("references resolve", _green("yes") if v.refs_ok else _red("NO")))
        row("  %-22s %d/%d kept" % ("critical preserved", v.n_critical_kept, v.n_critical))
        if v.n_ambiguous:
            row("  " + _yellow("%d dropped segment(s) had factual cues - review"
                              % v.n_ambiguous))
        for w in v.warnings[:3]:
            row("  " + _red("! " + w))

    out.append(_dim("  " + line))
    out.append("")
    return "\n".join(out)
