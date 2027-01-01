#!/usr/bin/env python3
"""Summarize compile_real.py --json output: totals + per-target error codes/markers."""
import argparse, collections, json, re
from pathlib import Path

TARGETS = [
    "DemoShowcase.cs",
    "FacePartTransitions.cs",
    "LockerMiniGame/ChangingRoomManager.cs",
    "Reception/Controllers/CommandExecutor.cs",
    "WRMY/Lobby/MeasureDetailPage.cs",
]
RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("summary", help="compile_real.py --json output")
    ap.add_argument("--log", default="", help="csc log to break down per-file error codes")
    ap.add_argument("--root", default="", help="source root used to relativize log paths")
    args = ap.parse_args()
    s = json.loads(Path(args.summary).read_text(encoding="utf-8"))
    print(json.dumps({k: s[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors",
                                         "files_zero_error", "files_zero_error_zero_markers")}))
    print("top codes:", list(s.get("per_code", {}).items())[:12])
    pfe = s.get("per_file_errors", {})
    pfm = s.get("per_file_markers", {})
    byfile = collections.defaultdict(collections.Counter)
    byfile_msg = collections.defaultdict(list)
    if args.log:
        root = Path(args.root).resolve() if args.root else None
        for line in Path(args.log).read_text(encoding="utf-8", errors="replace").splitlines():
            m = RX.match(line)
            if not m:
                continue
            p = m.group(1)
            if root:
                try:
                    p = Path(p).resolve().relative_to(root).as_posix()
                except Exception:
                    p = p.replace("\\", "/")
            byfile[p][m.group(4)] += 1
            if len(byfile_msg[p]) < 400:
                byfile_msg[p].append((int(m.group(2)), m.group(4), m.group(5)))
    for t in TARGETS:
        codes = dict(sorted(byfile.get(t, {}).items(), key=lambda kv: -kv[1]))
        print(f"\n== {t}: errors={pfe.get(t, 0)} markers={pfm.get(t, 0)} codes={codes}")
        if t in byfile_msg:
            for ln, code, msg in sorted(byfile_msg[t])[:25]:
                print(f"   L{ln} {code}: {msg[:150]}")


if __name__ == "__main__":
    main()
