"""Command-line interface.

    ctxcomp <file>                    compress, print report + write .compressed.md
    ctxcomp <file> --target 0.75     aim for 75% reduction
    ctxcomp <file> --mode code       force a mode
    ctxcomp <file> --format json     emit json | md | prompt | audit to stdout
    ctxcomp <file> -o out.md         write export to a file
    ctxcomp --selftest               run the built-in test suite
    cat log.jsonl | ctxcomp -        read from stdin
"""
from __future__ import annotations

import argparse
import sys

from . import __version__, formats, report, tokens
from .compress import compress
from .validate import validate


def _read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="ctxcomp",
        description="Lossless-first semantic compression for LLM context windows.",
    )
    p.add_argument("input", nargs="?", help="file to compress, or - for stdin")
    p.add_argument("--mode", default="auto",
                   choices=["auto", "conversation", "document", "code", "memory"])
    p.add_argument("--target", type=float, default=0.65,
                   help="target fraction to remove (0.65 = aim 65%% smaller)")
    p.add_argument("--near", type=float, default=0.82,
                   help="near-duplicate Jaccard threshold (0..1)")
    p.add_argument("--aggressive", action="store_true",
                   help="allow dropping mid-importance segments to hit target")
    p.add_argument("--format", default="md",
                   choices=["md", "json", "prompt", "audit"],
                   help="export format written to stdout/-o")
    p.add_argument("-o", "--out", help="write export to this file")
    p.add_argument("--no-report", action="store_true",
                   help="suppress the terminal report")
    p.add_argument("--quiet", action="store_true", help="report only, no export")
    p.add_argument("--selftest", action="store_true", help="run tests and exit")
    p.add_argument("--version", action="version", version="context-compressor " + __version__)
    args = p.parse_args(argv)

    if args.selftest:
        from . import selftest
        return selftest.run()

    if not args.input:
        p.print_help()
        return 2

    text = _read_input(args.input)
    fn = "" if args.input == "-" else args.input
    result = compress(
        text, mode=args.mode, target=args.target,
        near_threshold=args.near, filename=fn, aggressive=args.aggressive,
    )
    vrep = validate(result)

    if not args.no_report:
        sys.stderr.write(report.render(result, vrep))
        if not tokens.using_exact():
            sys.stderr.write(
                "  note: token counts are heuristic; `pip install tiktoken` for exact.\n\n")

    exporters = {
        "md": formats.to_markdown,
        "json": formats.to_json,
        "prompt": formats.to_prompt,
        "audit": formats.to_audit,
    }
    rendered = exporters[args.format](result)

    if args.quiet:
        return 0 if vrep.ok else 1

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        sys.stderr.write("  wrote %s\n" % args.out)
    elif args.input != "-":
        default_out = args.input + ".compressed." + (
            "json" if args.format == "json" else "md")
        with open(default_out, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        sys.stderr.write("  wrote %s\n" % default_out)
    else:
        sys.stdout.write(rendered)

    return 0 if vrep.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
