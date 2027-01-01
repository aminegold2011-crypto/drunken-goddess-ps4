#!/usr/bin/env python3
"""Map methods in a raw C# file: line range, notes, //IL_, compile errors."""
import argparse, json, re, sys
from pathlib import Path

ERR_RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
METHOD_RX = re.compile(r"^(\t\t)(?:(?:public|private|protected|internal|static|sealed|unsafe|async|virtual|override|extern|new|readonly|partial)\s+)*[\w<>\[\],\.\?\(\)\s]+\s+([\w<>]+)\s*\([^;]*$")
CTOR_RX = re.compile(r"^(\t\t)(?:(?:public|private|protected|internal|static|unsafe|extern)\s+)*([\w<>]+)\s*\([^;]*$")


def map_methods(lines):
    ms = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        m = METHOD_RX.match(ln) or CTOR_RX.match(ln)
        if m and not ln.rstrip().endswith(';'):
            name = m.group(2)
            if name in ('if', 'else', 'for', 'foreach', 'while', 'switch', 'catch', 'using', 'lock', 'return', 'new', 'fixed', 'checked', 'unchecked', 'get', 'set', 'add', 'remove', 'delegate', 'class', 'struct'):
                i += 1
                continue
            # find body start '{' within next 2 lines
            j = i + 1
            while j < n and lines[j].strip() == '':
                j += 1
            if j < n and lines[j].strip() == '{':
                depth = 0
                k = j
                while k < n:
                    depth += lines[k].count('{') - lines[k].count('}')
                    if depth <= 0:
                        break
                    k += 1
                ms.append({'name': name, 'sig': ln.strip()[:120], 'start': i + 1, 'end': k + 1})
                i = k + 1
                continue
            else:
                # expression-bodied or multi-line signature: find ')' ... '{' or ';'
                k = i
                while k < n and '{' not in lines[k] and ';' not in lines[k]:
                    k += 1
                if k < n and '{' in lines[k] and lines[k].strip().endswith('{'):
                    depth = 0
                    kk = k
                    while kk < n:
                        depth += lines[kk].count('{') - lines[kk].count('}')
                        if depth <= 0:
                            break
                        kk += 1
                    ms.append({'name': name, 'sig': ln.strip()[:120], 'start': i + 1, 'end': kk + 1})
                    i = kk + 1
                    continue
        i += 1
    return ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file', nargs='+')
    ap.add_argument('--root', default=r'C:\taming\merged')
    ap.add_argument('--log', default=r'C:\taming\logs\merged.log')
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()
    root = Path(args.root).resolve()
    err_by_line = {}
    for l in Path(args.log).read_text(encoding='utf-8', errors='replace').splitlines():
        m = ERR_RX.match(l)
        if not m:
            continue
        p = Path(m.group(1)).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except Exception:
            continue
        err_by_line.setdefault(rel, []).append((int(m.group(2)), m.group(4), m.group(5)))
    for f in args.file:
        p = Path(f).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except Exception:
            rel = p.name
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
        ms = map_methods(lines)
        print(f'== {rel}: {len(lines)} lines, {len(ms)} methods, total notes={sum(l.count("NoteDecompilerIssue") for l in lines)} errs={len(err_by_line.get(rel, []))}')
        rows = []
        for m in ms:
            seg = lines[m['start'] - 1:m['end']]
            notes = sum(x.count('NoteDecompilerIssue') for x in seg)
            ilc = sum(x.count('//IL_') for x in seg)
            errs = [e for e in err_by_line.get(rel, []) if m['start'] <= e[0] <= m['end']]
            rows.append((notes, len(errs), ilc, m))
        if not args.all:
            rows = [r for r in rows if r[0] or r[1]]
        rows.sort(key=lambda r: (-r[0], -r[1]))
        for notes, ne, ilc, m in rows:
            print(f'  L{m["start"]:>5}-{m["end"]:<5} notes={notes:>3} ilc={ilc:>3} err={ne:>3}  {m["sig"]}')


if __name__ == '__main__':
    main()
