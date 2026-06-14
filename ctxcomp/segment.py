"""Segmentation: split raw input into Segments, per content mode.

Modes: conversation, document, code, memory (project rules), auto.
Each segmenter is deterministic and content-aware.
"""
from __future__ import annotations

import json
import re

from .model import (
    CODE,
    PARAGRAPH,
    SECTION,
    TOOL_RESULT,
    TURN,
    Bundle,
    Segment,
)

# ---------------------------------------------------------------- conversation

_ROLE_LINE = re.compile(r"^\s*(user|assistant|system|human|ai|tool)\s*[:\-]", re.I)


def _segment_jsonl(text: str) -> list:
    """Claude Code / OpenAI-style JSONL transcript. Tolerant to schema."""
    segs = []
    i = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        role, content = _extract_role_content(obj)
        if content is None:
            continue
        # split tool results into their own segments — they are the #1 source
        # of duplicated bulk in agent logs (repeated file reads, etc.)
        kind = TOOL_RESULT if role == "tool" else TURN
        segs.append(Segment(idx=len(segs), kind=kind, text=content, role=role))
        i += 1
    return segs


def _extract_role_content(obj):
    if not isinstance(obj, dict):
        return "", None
    msg = obj.get("message", obj)
    role = (msg.get("role") or obj.get("type") or "").lower()
    if role in ("human",):
        role = "user"
    if role in ("ai",):
        role = "assistant"
    content = msg.get("content", obj.get("content"))
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    parts.append(block.get("text", ""))
                elif block.get("type") == "tool_result":
                    role = "tool"
                    c = block.get("content", "")
                    parts.append(c if isinstance(c, str) else json.dumps(c))
                elif block.get("type") == "tool_use":
                    parts.append("[tool_use %s] %s" % (
                        block.get("name", ""), json.dumps(block.get("input", {}))[:400]))
                else:
                    parts.append(json.dumps(block)[:400])
            else:
                parts.append(str(block))
        content = "\n".join(p for p in parts if p)
    if not isinstance(content, str):
        content = "" if content is None else str(content)
    return role or "", content


def _segment_chat(text: str) -> list:
    """Plain 'User:/Assistant:' transcript."""
    segs = []
    cur_role = ""
    buf = []

    def flush():
        if buf:
            t = "\n".join(buf).strip()
            if t:
                segs.append(Segment(idx=len(segs), kind=TURN, text=t, role=cur_role))
        buf.clear()

    for line in text.splitlines():
        m = _ROLE_LINE.match(line)
        if m:
            flush()
            r = m.group(1).lower()
            cur_role = {"human": "user", "ai": "assistant"}.get(r, r)
            rest = line[m.end():].strip()
            if rest:
                buf.append(rest)
        else:
            buf.append(line)
    flush()
    return segs


def segment_conversation(text: str) -> list:
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        segs = _segment_jsonl(text)
        if segs:
            return segs
    if _ROLE_LINE.search(text):
        return _segment_chat(text)
    # fall back to paragraph segmentation
    return segment_document(text)


# ------------------------------------------------------------------- document

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^```")


def segment_document(text: str) -> list:
    """Markdown-aware: split by headings into sections, then paragraphs.
    Fenced code blocks become CODE segments and are never broken apart."""
    segs = []
    lines = text.splitlines()
    section = ""
    i = 0
    para = []

    def flush_para():
        if para:
            t = "\n".join(para).strip()
            if t:
                segs.append(Segment(idx=len(segs), kind=PARAGRAPH, text=t,
                                    meta={"section": section}))
        para.clear()

    while i < len(lines):
        line = lines[i]
        if _FENCE.match(line):
            flush_para()
            block = [line]
            i += 1
            while i < len(lines) and not _FENCE.match(lines[i]):
                block.append(lines[i])
                i += 1
            if i < len(lines):
                block.append(lines[i])
            segs.append(Segment(idx=len(segs), kind=CODE, text="\n".join(block),
                                meta={"section": section}))
            i += 1
            continue
        m = _HEADING.match(line)
        if m:
            flush_para()
            section = m.group(2).strip()
            segs.append(Segment(idx=len(segs), kind=SECTION, text=line.strip(),
                                meta={"level": len(m.group(1))}))
            i += 1
            continue
        if line.strip() == "":
            flush_para()
        else:
            para.append(line)
        i += 1
    flush_para()
    return segs


# ----------------------------------------------------------------------- code

_PY_DEF = re.compile(r"^(?:async\s+)?(?:def|class)\s+\w+", re.M)
_BRACE_DEF = re.compile(
    r"^[A-Za-z_].*\b(?:function|func|fn|def|class|interface|struct|impl)\b.*[\({]",
    re.M,
)


def segment_code(text: str) -> list:
    """Split source into top-level definition blocks. Language-agnostic with a
    Python fast path; falls back to brace/indent heuristics. Never alters code
    bytes inside a segment."""
    lines = text.splitlines(keepends=True)
    # find top-level definition start lines (column 0, Python) else brace heur.
    starts = []
    for n, line in enumerate(lines):
        s = line.rstrip("\n")
        if not s:
            continue
        if s[0] not in " \t":  # top-level
            if re.match(r"(async\s+)?(def|class|function|func|fn|public|private|"
                        r"export|interface|struct|impl|type)\b", s) or "(" in s and "{" in s:
                starts.append(n)
    if not starts:
        return [Segment(idx=0, kind=CODE, text=text)]
    if starts[0] != 0:
        starts = [0] + starts
    segs = []
    for j, st in enumerate(starts):
        end = starts[j + 1] if j + 1 < len(starts) else len(lines)
        chunk = "".join(lines[st:end]).rstrip("\n")
        if chunk.strip():
            segs.append(Segment(idx=len(segs), kind=CODE, text=chunk))
    return segs


# --------------------------------------------------------------------- memory

def segment_memory(text: str) -> list:
    """Project-memory / rules files: treat each bullet, numbered item, or
    paragraph as a candidate rule/preference/decision."""
    segs = segment_document(text)
    for s in segs:
        s.kind = PARAGRAPH
    return segs


# ---------------------------------------------------------------------- router

_SEGMENTERS = {
    "conversation": segment_conversation,
    "document": segment_document,
    "code": segment_code,
    "memory": segment_memory,
}


def detect_mode(text: str, filename: str = "") -> str:
    fn = filename.lower()
    if fn.endswith((".jsonl", ".json")):
        return "conversation"
    if fn.endswith((".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java",
                    ".c", ".cpp", ".h", ".rb", ".php", ".cs")):
        return "code"
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "conversation"
    if _ROLE_LINE.search(text[:2000]):
        return "conversation"
    # code if many definition lines and few prose lines
    if len(_PY_DEF.findall(text)) + len(_BRACE_DEF.findall(text)) >= 3:
        return "code"
    return "document"


def build(text: str, mode: str = "auto", filename: str = "") -> Bundle:
    if mode == "auto":
        mode = detect_mode(text, filename)
    fn = _SEGMENTERS.get(mode, segment_document)
    segs = fn(text)
    return Bundle(mode=mode, segments=segs, source_text=text)
