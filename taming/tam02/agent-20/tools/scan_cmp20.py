#!/usr/bin/env python3
"""Find Cpp2IL sign-comparison patterns in reference files and compare with
the corresponding override method body (simple comparisons only)."""
import json, re, sys
from pathlib import Path

ROOT = Path(r"C:\taming\merged20wip")
REF = Path(r"C:\taming\raw20")
LST = Path(r"C:\taming\override_list.txt")


def extract_methods(text):
    """Return {method_name: [body,...]} crude brace matcher for 'Type name(params)' methods."""
    out = {}
    # find method headers and capture balanced body
    for m in re.finditer(r"\b(?:public|private|protected|internal|static|virtual|override|sealed|async|unsafe|new|\s)+[\w<>\[\],\.\?]+\s+(\w+)\s*\([^;{}]*\)\s*(?:where[^{]*)?\{", text):
        name = m.group(1)
        i = m.end() - 1
        depth = 0
        j = i
        while j < len(text):
            c = text[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        out.setdefault(name, []).append(text[i:j])
    return out


def main():
    hits = []
    for rel in LST.read_text().splitlines():
        rel = rel.strip()
        if not rel:
            continue
        op = ROOT / rel
        rp = REF / rel
        if not op.exists() or not rp.exists():
            continue
        ot, rt = op.read_text(encoding="utf-8", errors="replace"), rp.read_text(encoding="utf-8", errors="replace")
        om, rm = extract_methods(ot), extract_methods(rt)
        for name, bodies in rm.items():
            for rb in bodies:
                if "obj == null" not in rb and "flag2 != flag" not in rb and "flag2 == flag" not in rb:
                    continue
                obodies = om.get(name, [])
                if len(obodies) != 1 or len(bodies) != 1:
                    continue
                ob = obodies[0]
                # only examine override bodies that are simple comparisons (no loops etc.)
                if len(ob) > 320 or any(k in ob for k in ("for ", "while ", "foreach ", "switch")):
                    continue
                hits.append({"path": rel, "method": name, "override": ob, "ref": rb})
    print(f"sign-compare candidates: {len(hits)}")
    for h in hits:
        print("=" * 10, h["path"], h["method"])
        print("OV :", re.sub(r"\s+", " ", h["override"])[:300])
        print("REF:", re.sub(r"\s+", " ", h["ref"])[:600])
    Path(r"C:\taming\compare_candidates20.json").write_text(json.dumps(hits, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
