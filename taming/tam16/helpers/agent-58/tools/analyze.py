#!/usr/bin/env python3
"""Summarize a compile_real log/json for target files (suffix match on normalized path)."""
import argparse
import collections
import json
import re
from pathlib import Path

RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
HARD = ("ILSpy could not decompile", "Error decompiling", "NotImplementedException", "#if", "#define")


def norm(p):
    return p.replace("\\", "/")


def parse_log(log):
    errs = []
    for line in Path(log).read_text(encoding="utf-8", errors="replace").splitlines():
        m = RX.match(line)
        if m:
            errs.append((norm(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4), m.group(5)))
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--json", default="")
    ap.add_argument("--suffix", default="", help="e.g. WRMY/Lobby/MeasureDetailPage.cs")
    ap.add_argument("--src", default="")
    args = ap.parse_args()
    errs = parse_log(args.log)
    if args.suffix:
        suf = norm(args.suffix)
        te = [e for e in errs if e[0].endswith(suf)]
        print("target", suf, "errors", len(te), "codes", collections.Counter(e[3] for e in te).most_common())
        for _p, line, col, code, msg in te:
            print(f"  {line}:{col} {code}: {msg}")
        if args.src:
            t = Path(args.src).read_text(encoding="utf-8", errors="replace")
            marks = t.count("//IL_") + t.count("NoteDecompilerIssue") + t.count("Method not found @")
            hard = {h: t.count(h) for h in HARD if t.count(h)}
            print("target markers", marks, "hard", hard)
    else:
        print("errors", len(errs), "codes", collections.Counter(e[3] for e in errs).most_common(8))


if __name__ == "__main__":
    main()
