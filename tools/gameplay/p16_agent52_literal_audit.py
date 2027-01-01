#!/usr/bin/env python3
"""MSVC string-literal limit audit for generated gameplay data (p16 agent-52).

MSVC cl 19.29 and 19.44 reject a single narrow string-literal token longer
than 16,384 bytes with C2026 ("string too big, trailing characters truncated");
adjacent literals are concatenated at translation phase 6 up to 65,535 bytes.
The recovered scoring runtime generator embeds JSON payloads as raw string
literals (`scoring_recovered_data.inc`), so an unchunked kLevelsJson (22,229
bytes) breaks the MSVC Release build of dg_scoring.

This audit scans generated gameplay data includes and reports:
  * the longest source line and its line number,
  * the number of raw string literals and the longest literal token,
  * every violation above --max-literal / --max-line.

It is deterministic (canonical JSON with sorted keys, LF, trailing newline)
and depends only on the Python standard library.

Run:
  python tools/gameplay/p16_agent52_literal_audit.py
  python tools/gameplay/p16_agent52_literal_audit.py --json
  python tools/gameplay/p16_agent52_literal_audit.py --check   # CI quiet mode
  python tools/gameplay/p16_agent52_literal_audit.py --path path/to/file.inc

Exit status: 0 when every scanned file is within limits, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

# Measured with MSVC 19.29.30159 and 19.44.35230: a raw literal whose token
# (`R"DELIM(` + payload + `)DELIM"`, 17 delimiter bytes for DGJSON) is 16,384
# bytes compiles; 16,417 fails with C2026.  Keep the documented token limit at
# 16,384 so headers and generated includes stay compilable by both toolchains.
MSVC_SINGLE_LITERAL_LIMIT = 16384
MSVC_MAX_CONCATENATED_LITERAL = 65535

# C++ raw string literal with a non-empty delimiter: R"DELIM(payload)DELIM".
RAW_LITERAL_RE = re.compile(r'R"([A-Za-z_][A-Za-z0-9_]*)\((.*?)\)\1"', re.S)
DEFAULT_GLOB = "src/gameplay/*_data.inc"


def scan_text(text: str, max_literal: int = MSVC_SINGLE_LITERAL_LIMIT,
              max_line: int = MSVC_SINGLE_LITERAL_LIMIT) -> dict[str, Any]:
    """Return limit-audit metrics and violations for one source file."""
    max_line_len = 0
    max_line_no = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        size = len(line.encode("utf-8"))
        if size > max_line_len:
            max_line_len = size
            max_line_no = lineno

    raw_tokens = RAW_LITERAL_RE.findall(text)
    raw_lengths = [
        len(f'R"{delim}({payload}){delim}"'.encode("utf-8"))
        for delim, payload in raw_tokens
    ]
    violations: list[dict[str, Any]] = []
    for match in RAW_LITERAL_RE.finditer(text):
        token = match.group(0)
        token_len = len(token.encode("utf-8"))
        if token_len > max_literal:
            lineno = text.count("\n", 0, match.start()) + 1
            violations.append({
                "kind": "raw_literal",
                "line": lineno,
                "bytes": token_len,
                "limit": max_literal,
            })
    if max_line_len > max_line:
        violations.append({
            "kind": "line",
            "line": max_line_no,
            "bytes": max_line_len,
            "limit": max_line,
        })
    violations.sort(key=lambda item: (item["kind"], item["line"], item["bytes"]))
    return {
        "bytes": len(text.encode("utf-8")),
        "lines": len(text.splitlines()),
        "max_line": max_line_len,
        "max_line_number": max_line_no,
        "raw_literals": len(raw_tokens),
        "max_raw_literal": max(raw_lengths) if raw_lengths else 0,
        "violations": violations,
        "ok": not violations,
    }


def default_targets(repo: Path = REPO) -> list[Path]:
    return sorted(repo.glob(DEFAULT_GLOB))


def audit_paths(paths: Iterable[Path], repo: Path = REPO,
                max_literal: int = MSVC_SINGLE_LITERAL_LIMIT,
                max_line: int = MSVC_SINGLE_LITERAL_LIMIT) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    missing: list[str] = []
    for path in paths:
        try:
            rel = path.resolve().relative_to(repo.resolve()).as_posix()
        except ValueError:
            rel = path.as_posix()
        if not path.is_file():
            missing.append(rel)
            continue
        text = path.read_text(encoding="utf-8")
        entry = {"path": rel, **scan_text(text, max_literal, max_line)}
        entries.append(entry)
    ok = not missing and all(entry["ok"] for entry in entries)
    return {
        "schema": "p16_agent52_literal_audit/v1",
        "limits": {
            "msvc_single_literal": max_literal,
            "msvc_concatenated_literal": MSVC_MAX_CONCATENATED_LITERAL,
        },
        "files": entries,
        "missing": missing,
        "summary": {
            "files": len(entries),
            "ok": sum(1 for entry in entries if entry["ok"]),
            "violations": sum(len(entry["violations"]) for entry in entries),
            "raw_literals": sum(entry["raw_literals"] for entry in entries),
            "max_line": max((entry["max_line"] for entry in entries), default=0),
            "max_raw_literal": max(
                (entry["max_raw_literal"] for entry in entries), default=0),
            "all_ok": ok,
        },
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(REPO),
                        help="repository root (default: %(default)s)")
    parser.add_argument("--path", action="append", default=[],
                        help="file to audit instead of the default glob")
    parser.add_argument("--max-literal", type=int,
                        default=MSVC_SINGLE_LITERAL_LIMIT)
    parser.add_argument("--max-line", type=int,
                        default=MSVC_SINGLE_LITERAL_LIMIT)
    parser.add_argument("--json", action="store_true",
                        help="print canonical JSON report")
    parser.add_argument("--check", action="store_true",
                        help="print only a one-line PASS/FAIL summary")
    args = parser.parse_args(argv)

    repo = Path(args.root).resolve()
    if args.path:
        paths = [Path(p) if Path(p).is_absolute() else repo / p
                 for p in args.path]
    else:
        paths = default_targets(repo)
    report = audit_paths(paths, repo, args.max_literal, args.max_line)

    if args.json:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    elif args.check:
        status = "PASS" if report["summary"]["all_ok"] else "FAIL"
        print(f"{status} files={report['summary']['files']} "
              f"raw_literals={report['summary']['raw_literals']} "
              f"max_raw_literal={report['summary']['max_raw_literal']} "
              f"max_line={report['summary']['max_line']} "
              f"violations={report['summary']['violations']}")
    else:
        for entry in report["files"]:
            state = "ok" if entry["ok"] else "FAIL"
            print(f"{state} {entry['path']}: lines={entry['lines']} "
                  f"bytes={entry['bytes']} max_line={entry['max_line']} "
                  f"(@{entry['max_line_number']}) "
                  f"raw_literals={entry['raw_literals']} "
                  f"max_raw_literal={entry['max_raw_literal']}")
            for violation in entry["violations"]:
                print(f"  violation {violation['kind']} at line "
                      f"{violation['line']}: {violation['bytes']} bytes "
                      f"> {violation['limit']}")
        for rel in report["missing"]:
            print(f"FAIL missing {rel}")
        print(f"SUMMARY files={report['summary']['files']} "
              f"ok={report['summary']['ok']} "
              f"raw_literals={report['summary']['raw_literals']} "
              f"max_raw_literal={report['summary']['max_raw_literal']} "
              f"max_line={report['summary']['max_line']} "
              f"violations={report['summary']['violations']} "
              f"all_ok={report['summary']['all_ok']}")

    if not report["summary"]["all_ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
