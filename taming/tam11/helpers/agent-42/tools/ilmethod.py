#!/usr/bin/env python3
"""Dump IL method bodies from an ilspycmd -il text file by method-name substring."""
import sys

def main():
    path, pat = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    starts = []
    for i, l in enumerate(lines):
        if l.strip().startswith(".method ") or l.strip().startswith(".method\t") or (l.strip().startswith(".method") and "(" not in l):
            starts.append(i)
    starts.append(len(lines))
    for a, b in zip(starts, starts[1:]):
        seg = lines[a:b]
        head = " ".join(x.strip() for x in seg[:12])
        if pat in head:
            print("\n".join(seg[:limit]))
            print("" + "=" * 30 + " end method " + "=" * 30)

if __name__ == "__main__":
    main()
