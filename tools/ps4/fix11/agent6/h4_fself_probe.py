#!/usr/bin/env python3
"""Summarise create-fself probe artifacts (helper agent-6, fix11 H4).

Counts host-path tokens inside printable ASCII strings of the probe outputs
(canonical eboot, relative-path fself eboot/oelf, absolute-path control,
source ELF, tag ELF). No arguments are required beyond paths to existing files.

Usage:
  python h4_fself_probe.py --out reports/evidence/fix11/agent6/fself_probe.json \
    --file canonical_eboot=... --file relative_eboot=... --file absolute_eboot=...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

HOST_PATTERNS = {
    "drive": re.compile(rb"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]"),
    "home_runner": re.compile(rb"/home/runner"),
    "dgps4_host": re.compile(rb"dgps4-a\d+"),
    "pafuhana": re.compile(rb"pafuhana"),
}


def scan(path: Path) -> dict:
    data = path.read_bytes()
    runs = re.findall(rb"[\x20-\x7e]{4,}", data)
    counts = {k: 0 for k in HOST_PATTERNS}
    host_strings: list[str] = []
    for run in runs:
        for name, pat in HOST_PATTERNS.items():
            counts[name] += len(pat.findall(run))
        if any(p.search(run) for p in HOST_PATTERNS.values()):
            s = run.decode("latin1")[:220]
            if s not in host_strings:
                host_strings.append(s)
    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "string_token_counts": counts,
        "host_strings": host_strings[:12],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    out = {
        "schema": "dg.ps4-fix11.agent6.fself-probe/1",
        "toolchain_root": r"C:\dgps4-a6\work\openorbis_min",
        "paid": "0x3800000000000011",
        "files": {},
    }
    for item in args.file:
        name, _, raw = item.partition("=")
        p = Path(raw)
        if not p.is_file():
            out["files"][name] = {"path": str(p), "missing": True}
            print(f"{name}: MISSING {p}")
            continue
        rec = scan(p)
        out["files"][name] = rec
        print(f"{name}: {rec['bytes']} B {rec['sha256']} {rec['string_token_counts']}")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
