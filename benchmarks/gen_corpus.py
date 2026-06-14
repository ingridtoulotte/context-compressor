"""Deterministic synthetic benchmark corpus generator.

Seeded so results are reproducible on any machine without shipping large blobs.
The corpora are designed to mimic *real* redundancy patterns rather than
artificially inflate ratios:

  conversation — agent log that re-reads the same files and restates rules
  document     — spec with repeated definitions / boilerplate / duplicated examples
  code         — module with duplicated helper blocks and verbose comments
  mixed        — a project handoff dump combining all of the above

Run:  python benchmarks/gen_corpus.py
"""
from __future__ import annotations

import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "corpus")

FILE_BLOB = """==== src/store.py ====
import json, os

class Store:
    def __init__(self, path):
        self.path = path
        self._cache = {}

    def get(self, key):
        return self._cache.get(key)

    def put(self, key, value):
        self._cache[key] = value
        self._flush()

    def _flush(self):
        with open(self.path, 'w') as fh:
            json.dump(self._cache, fh)
"""

RULES = [
    "The service MUST respond in under 100ms at p99.",
    "All writes MUST be durable before returning 200.",
    "We decided to use Postgres as the single source of truth.",
    "Authentication is required for every write endpoint.",
    "Prefer composition over inheritance in this codebase.",
]


def gen_conversation(seed=1):
    rnd = random.Random(seed)
    lines = []
    lines.append(json.dumps({"role": "user", "content":
        "Refactor the Store class to add a delete() method. " + RULES[0] + " " + RULES[1]}))
    fillers = [
        "Sure, I'd be happy to help with that!",
        "Got it, let me take a look.",
        "Okay, understood.",
        "Great, that makes sense.",
        "Thanks, I'll proceed now.",
    ]
    for turn in range(40):
        if turn % 4 == 0:
            lines.append(json.dumps({"role": "tool", "content": FILE_BLOB}))
        elif turn % 4 == 1:
            lines.append(json.dumps({"role": "assistant", "content": rnd.choice(fillers)}))
        elif turn % 4 == 2:
            lines.append(json.dumps({"role": "assistant", "content":
                "Let me re-read the file to be safe before editing."}))
        else:
            lines.append(json.dumps({"role": "user", "content":
                "Remember: " + rnd.choice(RULES)}))
    lines.append(json.dumps({"role": "assistant", "content":
        "Done. Added delete() that removes the key and flushes. " + RULES[1]}))
    return "\n".join(lines)


def gen_document(seed=2):
    defn = ("A widget is a JSON object with an id (UUID), a name (<=128 chars), "
            "and a list of lowercase tags.")
    example = ('    {"id": "u-1", "name": "blue", "tags": ["ui"]}')
    parts = ["# Widget Spec", ""]
    for i in range(14):
        parts.append("## Section %d" % i)
        parts.append("")
        parts.append(defn)  # repeated definition, every section
        parts.append("")
        parts.append("Boilerplate: this section is owned by the Platform team and "
                     "follows the standard review process. " + RULES[i % len(RULES)])
        parts.append("")
        parts.append("### Example")
        parts.append("")
        parts.append(example)  # duplicated example block
        parts.append("")
    parts.append("## Open Questions")
    parts.append("How do we cap tag cardinality? This is unresolved.")
    return "\n".join(parts)


def gen_code(seed=3):
    helper = ("def _validate(x):\n"
              "    # validate the input thoroughly and carefully before use\n"
              "    # this comment is intentionally verbose and low value\n"
              "    if x is None:\n"
              "        raise ValueError('x required')\n"
              "    return x\n")
    parts = ["import os\nimport json\n"]
    for i in range(12):
        parts.append(helper)  # duplicated helper across the file
        parts.append("def handler_%d(req):\n    v = _validate(req)\n"
                     "    return {'ok': True, 'n': %d}\n" % (i, i))
    return "\n\n".join(parts)


def gen_mixed(seed=4):
    return ("# Project Handoff\n\n## Rules\n\n" +
            "\n".join("- " + r for r in RULES) +
            "\n\n## Recent Conversation\n\n" +
            "User: " + RULES[0] + "\nAssistant: Sure, happy to help!\n"
            "User: Remember " + RULES[0] + "\nAssistant: Got it.\n\n" +
            "## Key File\n\n```\n" + FILE_BLOB + "```\n\n" +
            "## Key File (again, for reference)\n\n```\n" + FILE_BLOB + "```\n")


def main():
    os.makedirs(CORPUS, exist_ok=True)
    out = {
        "conversation.jsonl": gen_conversation(),
        "document.md": gen_document(),
        "code.py": gen_code(),
        "mixed.md": gen_mixed(),
    }
    for name, text in out.items():
        with open(os.path.join(CORPUS, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote corpus/%s (%d bytes)" % (name, len(text)))


if __name__ == "__main__":
    main()
