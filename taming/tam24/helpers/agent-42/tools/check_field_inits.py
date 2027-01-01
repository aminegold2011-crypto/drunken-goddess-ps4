#!/usr/bin/env python3
"""Check that baseline constructor field initializers (non-trivial values) are preserved
somewhere in the override (field declaration initializer or ctor)."""
import re, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import semantic_audit as sa

BASE = Path(r"C:\taming\baseline_wave3")
OV = Path(r"C:\dgps4-a42\work\tam24\a42\ov25\Assets\Scripts\Assembly-CSharp")


def ctor_bodies(txt, cls):
    stripped = sa.strip_code(txt)
    m = re.search(r"\bclass\s+" + re.escape(cls) + r"\b[^{]*\{", stripped)
    if not m:
        return []
    b = m.end() - 1
    close = sa.find_matching(stripped, b, "{", "}")
    if close < 0:
        return []
    body = stripped[b + 1:close]
    res = []
    i = 0
    depth = 0
    while i < len(body):
        ch = body[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            mm = re.match(r"(?:(?:public|private|protected|internal|static)\s+)*" + re.escape(cls) + r"\s*\([^)]*\)\s*\{", body[i:])
            if mm and (i == 0 or body[i - 1] in " \t\r\n;"):
                lb = i + mm.end() - 1
                cb = sa.find_matching(body, lb, "{", "}")
                if cb > lb:
                    res.append(body[lb + 1:cb])
                i = cb + 1
                continue
        i += 1
    return res


def is_trivial_default(v):
    v = re.sub(r"\s+", "", v)
    return v in ("(Color)0", "default(Color)", "default", "color", "(Vector2)0", "default(Vector2)", "Vector2.zeroVector",
                 "null", "0", "0f", "false", "(Quaternion)0", "default(Quaternion)", "(Color32)0", "newColor()", "newVector2()",
                 "newList<Text>()", "list", "num", "array", "newfloat[0]", "0L", "_")


def main():
    ovroot = Path(sys.argv[1]) if len(sys.argv) > 1 else OV
    out = {}
    for p in sorted(ovroot.rglob("*.cs")):
        rel = p.relative_to(ovroot).as_posix()
        bfile = BASE / rel
        if not bfile.is_file():
            continue
        btxt = bfile.read_text(encoding="utf-8", errors="replace")
        otxt = p.read_text(encoding="utf-8", errors="replace")
        ostrip = sa.strip_code(otxt)
        ctors = ctor_bodies(btxt, Path(rel).stem)
        issues = []
        # map baseline local var alias -> expression for simple aliasing like `Color color = default; rowColor = color;`
        for cb in ctors:
            aliases = {}
            for lm in re.finditer(r"(?m)^\s*(?:[\w<>\[\],\.\?]+)\s+([A-Za-z_]\w*)\s*=\s*([^;\n]+);", cb):
                aliases[lm.group(1)] = lm.group(2).strip()
            for am in re.finditer(r"(?m)^\s*(?:this\.)?([A-Za-z_]\w*)\s*=\s*([^;\n]+);", cb):
                fn, fv = am.group(1), am.group(2).strip()
                if fn in ("base", "_", "num", "list", "color", "array", "action"):
                    continue
                # resolve alias chain
                expr = fv
                while expr in aliases:
                    expr = aliases[expr]
                if is_trivial_default(expr):
                    continue
                # normalize numeric cast forms like `(Vector2)1106247680` -> skip as unrecoverable raw bits (flag separately)
                if re.match(r"^\(?\w+\)?\d+L?$", expr):
                    issues.append({"field": fn, "baseline_ctor_value": fv, "resolved": expr, "kind": "raw_bits_in_baseline"})
                    continue
                # find assignments to fn in override stripped text
                vals = re.findall(r"(?<![\w.])" + re.escape(fn) + r"\s*=\s*([^;\n]+);", ostrip)
                if not vals:
                    issues.append({"field": fn, "baseline_ctor_value": fv, "resolved": expr, "kind": "NOT_ASSIGNED_IN_OVERRIDE"})
                else:
                    norm = lambda s: re.sub(r"\s+", "", s).lower().replace(".0f", "f").replace("f", "f")
                    if not any(norm(v) == norm(expr) or norm(expr) in norm(v) or norm(v) in norm(expr) for v in vals):
                        issues.append({"field": fn, "baseline_ctor_value": fv, "resolved": expr,
                                       "override_assignments": vals[:3], "kind": "value_differs"})
        if issues:
            out[rel] = issues
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
