#!/usr/bin/env python3
"""Scan a fix08 candidate tree for stale p20 trace/golden pins (helper agent-58).

Targets the pre-fix p20 pins: old trace/golden/save hashes, old entry counts
(559), old record counts (730/732) and old byte sizes (99,102 / 5,752).  The
owner's pre-literal trace hash 47417b66 is included as a negative pin (it must
not appear in any current artifact; only historical prose may mention it).

Matches are collected with file:line; classification (historical prose /
negative test vector / current-fact violation) is in the agent-58 report.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

TOKEN_PATTERNS = [
    ("hash_8b579471", r"8b579471"),
    ("hash_7a3a1ba2", r"7a3a1ba2"),
    ("hash_f142f4ea", r"f142f4ea"),
    ("hash_9b591e95", r"9b591e95"),
    ("hash_47417b66_preliteral", r"47417b66"),
    ("hash_75341afa", r"75341afa"),
    ("bytes_99102", r"(?<![0-9A-Za-z])99102(?![0-9A-Za-z])"),
    ("bytes_99,102", r"\b99,102\b"),
    ("bytes_5752", r"(?<![0-9A-Za-z])5752(?![0-9A-Za-z])"),
    ("bytes_5,752", r"\b5,752\b"),
    ("entries_559", r"\b559[- ]entr(?:y|ies)\b"),
    ("entries_561", r"\b561[- ]entr(?:y|ies)\b"),
    ("records_730_732", r"(?:\b(?:730|732)\s+records\b|\brecords\s*[=:]\s*(?:730|732)\b)"),
    ("session_entries_559", r"session_entries\s*[=:]\s*559\b"),
]
TEXT_EXTS = (".md", ".py", ".json", ".txt", ".cpp", ".h", ".hpp", ".inc",
             ".cmake", ".ini", ".yaml", ".yml", ".ps1", ".jsonl")


def scan(tree: Path, roots: list[str]):
    compiled = [(name, re.compile(pat)) for name, pat in TOKEN_PATTERNS]
    hits = {name: [] for name, _ in TOKEN_PATTERNS}
    for root in roots:
        base = tree / root
        if not base.is_dir():
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__")]
            for f in fn:
                p = Path(dp) / f
                rel = p.relative_to(tree).as_posix()
                if not rel.endswith(TEXT_EXTS):
                    continue
                try:
                    if rel.endswith(".jsonl"):
                        with open(p, encoding="utf-8", errors="replace") as fh:
                            lines = [fh.readline()]
                    else:
                        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    continue
                for i, line in enumerate(lines, 1):
                    for name, rx in compiled:
                        if rx.search(line):
                            hits[name].append({
                                "file": rel, "line": i,
                                "text": line.strip()[:240],
                            })
    return hits


def main() -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", default=".")
    ap.add_argument("--out", default="")
    ap.add_argument("--roots", default="docs,analysis/parity,tools,tests,src,reports")
    ap.add_argument("--tree-commit", default="")
    args = ap.parse_args()
    tree = Path(args.tree)
    roots = [r for r in args.roots.split(",") if r]
    hits = scan(tree, roots)
    out = {
        "schema": "dgps4.fix08.agent58.stale_pin_scan/1",
        "tree_commit": args.tree_commit,
        "roots": roots,
        "tokens": [name for name, _ in TOKEN_PATTERNS],
        "counts": {name: len(hits[name]) for name, _ in TOKEN_PATTERNS},
        "hits": hits,
    }
    text = json.dumps(out, indent=1) + "\n"
    if args.out:
        op = Path(args.out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(text, encoding="utf-8", newline="\n")
    for name, _ in TOKEN_PATTERNS:
        print(f"=== {name} {len(hits[name])}")
        for h in hits[name][:15]:
            print(f"  {h['file']}:{h['line']}: {h['text'][:170]}")
    print("TOTAL", sum(len(v) for v in hits.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
