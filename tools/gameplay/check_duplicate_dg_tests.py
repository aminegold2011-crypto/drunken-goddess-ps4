#!/usr/bin/env python3
"""Fail when any ``DG_TEST(<name>)`` name is defined more than once.

The C++ test harness registers every ``DG_TEST(name)`` as a file-scope
``dg::test::Registrar dg_test_registrar_<name>`` plus a function with the same
name (tests/test_harness.h).  A duplicated test name is therefore a hard
compile error (redefinition of both the registrar and the test function).
This guard catches that class of regression in seconds without configuring or
building the tree.

Usage (run from the repository root)::

    python tools/gameplay/check_duplicate_dg_tests.py [--tests-dir tests] [--json]

Exit codes: 0 = no duplicate names, 1 = duplicates found, 2 = usage/IO error.
The report is deterministic (sorted paths, no timestamps/absolute paths).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# [ \t]* (not \s*) so a match never starts on a preceding blank line; the
# reported line number is the line of the DG_TEST token itself.
DG_TEST_RE = re.compile(r"^[ \t]*DG_TEST[ \t]*\([ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*\)", re.M)


def scan(tests_dir: Path, repo_root: Path) -> dict:
    occurrences: dict[str, list[dict]] = defaultdict(list)
    files = sorted(tests_dir.rglob("*.cpp"))
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        try:
            rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            rel = path.as_posix()
        for match in DG_TEST_RE.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            occurrences[match.group(1)].append({"file": rel, "line": line})
    duplicates = {
        name: sorted(locs, key=lambda loc: (loc["file"], loc["line"]))
        for name, locs in sorted(occurrences.items())
        if len(locs) > 1
    }
    return {
        "schema": "dgps4.check_duplicate_dg_tests.v1",
        "tests_dir": tests_dir.resolve().relative_to(repo_root.resolve()).as_posix()
        if tests_dir.resolve().is_relative_to(repo_root.resolve())
        else tests_dir.as_posix(),
        "files_scanned": len(files),
        "total_tests": sum(len(v) for v in occurrences.values()),
        "distinct_names": len(occurrences),
        "duplicates": duplicates,
        "ok": not duplicates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tests-dir", default="tests",
                        help="directory to scan (default: tests relative to repo root)")
    parser.add_argument("--repo-root", default=None,
                        help="repository root for relative paths (default: two levels above this script)")
    parser.add_argument("--json", action="store_true", help="emit JSON only")
    args = parser.parse_args(argv)
    repo_root = (Path(args.repo_root) if args.repo_root
                 else Path(__file__).resolve().parents[2])
    tests_dir = Path(args.tests_dir)
    if not tests_dir.is_absolute():
        tests_dir = repo_root / tests_dir
    if not tests_dir.is_dir():
        print(f"error: tests directory not found: {tests_dir}", file=sys.stderr)
        return 2
    report = scan(tests_dir, repo_root)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"files_scanned={report['files_scanned']} "
              f"total_tests={report['total_tests']} "
              f"distinct_names={report['distinct_names']} "
              f"duplicates={len(report['duplicates'])}")
        for name, locs in report["duplicates"].items():
            where = ", ".join(f"{loc['file']}:{loc['line']}" for loc in locs)
            print(f"DUPLICATE DG_TEST {name}: {where}")
        print("RESULT " + ("PASS" if report["ok"] else "FAIL"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
