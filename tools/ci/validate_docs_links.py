#!/usr/bin/env python3
"""Validate relative Markdown links in the repository documentation.

Scans every Markdown file in the repository tree (excluding build/cache/VCS
directories), strips fenced code blocks and inline code spans, and checks that
each relative link/image destination resolves to an existing path inside the
repository. External URLs, mailto/tel schemes and pure ``#anchor`` links are
ignored.

Usage:
  python tools/ci/validate_docs_links.py [--root DIR] [--json] [--quiet]

Exit codes:
  0  every relative link resolved
  1  one or more relative links are missing/outside the repository
  2  invalid root directory
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

EXCLUDED_DIRS = {
    ".git",
    "build",
    "out",
    "dist",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
LINK_RE = re.compile(
    r"!?\[[^\]\n]*\]\(\s*(<[^>\n]*>|[^)\s]+)"
    r"(?:\s+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^)\n]*\)))?\s*\)"
)
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass
class BrokenLink:
    file: str
    line: int
    link: str
    reason: str


def _strip_inline_code(line: str) -> str:
    """Replace inline code spans (single or multi-backtick) with spaces."""
    out: List[str] = []
    i = 0
    length = len(line)
    while i < length:
        if line[i] == "`":
            j = i
            while j < length and line[j] == "`":
                j += 1
            fence = line[i:j]
            end = line.find(fence, j)
            if end == -1:
                out.append(line[i:j])
                i = j
                continue
            # Preserve character positions with spaces so reported columns
            # roughly match, while hiding link-like text inside code.
            out.append(" " * (end + len(fence) - i))
            i = end + len(fence)
        else:
            out.append(line[i])
            i += 1
    return "".join(out)


def _iter_markdown_files(root: Path) -> List[Path]:
    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".git")
        )
        for name in sorted(filenames):
            if name.lower().endswith(".md"):
                found.append(Path(dirpath) / name)
    return found


def _destination(raw: str) -> str:
    dest = raw.strip()
    if dest.startswith("<") and dest.endswith(">"):
        dest = dest[1:-1].strip()
    return dest.strip()


def _is_external(dest: str) -> bool:
    if dest.startswith("//"):
        return True
    return bool(SCHEME_RE.match(dest))


def _check_file(
    md_path: Path, root: Path, root_resolved: Path
) -> Tuple[int, int, List[BrokenLink]]:
    rel = md_path.relative_to(root).as_posix()
    try:
        text = md_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = md_path.read_text(encoding="utf-8", errors="replace")

    validated = 0
    skipped = 0
    broken: List[BrokenLink] = []

    fence_char = ""
    fence_len = 0
    for lineno, line in enumerate(text.splitlines(), start=1):
        fence = FENCE_RE.match(line)
        if fence:
            token = fence.group(1)
            if not fence_char:
                fence_char = token[0]
                fence_len = len(token)
            elif token[0] == fence_char and len(token) >= fence_len:
                fence_char = ""
                fence_len = 0
            continue
        if fence_char:
            continue

        stripped = _strip_inline_code(line)
        for match in LINK_RE.finditer(stripped):
            dest = _destination(match.group(1))
            if not dest or dest.startswith("#"):
                skipped += 1
                continue
            if _is_external(dest):
                skipped += 1
                continue

            path_part = dest.split("#", 1)[0]
            if not path_part:
                skipped += 1
                continue

            validated += 1
            normalized = urllib.parse.unquote(path_part)
            if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
                broken.append(
                    BrokenLink(rel, lineno, dest, "absolute path (must be repo-relative)")
                )
                continue
            if "\\" in normalized:
                broken.append(
                    BrokenLink(rel, lineno, dest, "backslash path separator (use '/')")
                )
                continue

            target = (md_path.parent / normalized).resolve()
            try:
                target.relative_to(root_resolved)
            except ValueError:
                broken.append(
                    BrokenLink(rel, lineno, dest, "path escapes the repository root")
                )
                continue
            if not target.exists():
                broken.append(
                    BrokenLink(rel, lineno, dest, f"missing target ({target.as_posix()})")
                )

    return validated, skipped, broken


def run(root: Path) -> Dict[str, object]:
    root_resolved = root.resolve()
    files = _iter_markdown_files(root)
    total_links = 0
    total_skipped = 0
    broken: List[BrokenLink] = []
    for md_path in files:
        checked, skipped, file_broken = _check_file(md_path, root, root_resolved)
        total_links += checked
        total_skipped += skipped
        broken.extend(file_broken)
    return {
        "tool": "validate_docs_links",
        "root": str(root),
        "files": len(files),
        "links_checked": total_links,
        "skipped_external_or_anchor": total_skipped,
        "broken_count": len(broken),
        "ok": not broken,
        "broken": [
            {"file": b.file, "line": b.line, "link": b.link, "reason": b.reason}
            for b in broken
        ],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate relative Markdown links in repository docs/reports."
    )
    default_root = Path(__file__).resolve().parents[2]
    parser.add_argument(
        "--root",
        default=str(default_root),
        help="Repository root (default: two levels above this script).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable JSON result.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check mode (default; accepted for symmetry with other validators).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-link lines; print only the summary line.",
    )
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"validate_docs_links: invalid root directory: {root}", file=sys.stderr)
        return 2

    result = run(root)
    broken = result["broken"]
    assert isinstance(broken, list)

    summary = (
        f"docs-links: {'OK' if result['ok'] else 'FAIL'} - "
        f"{result['files']} Markdown files, {result['links_checked']} relative links checked, "
        f"{result['broken_count']} broken "
        f"({result['skipped_external_or_anchor']} external/anchor links ignored)"
    )

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1

    if not args.quiet:
        for item in broken:
            print(
                f"BROKEN {item['file']}:{item['line']}: "
                f"{item['link']} -> {item['reason']}"
            )
    print(summary)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
