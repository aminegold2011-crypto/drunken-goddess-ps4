#!/usr/bin/env python3
"""IL-fidelity heuristic review for full-file C# overrides vs raw388 + fresh ILSpy.

For every override under --override-root:
  * sha256 + size
  * method name set in raw388 baseline vs override (missing/added)
  * field name set in baseline vs override (missing/added, info)
  * suspicious stub detection: override method body <=4 non-empty lines returning a
    constant/empty where the baseline (raw388 or fresh ILSpy) method body is larger
  * HYPOTHESIS line count
Writes JSON + prints summary. This is a review aid, not a semantic proof.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

DECL_RX = re.compile(
    r"^\s*(?:\[[^\]]*\]\s*)*"
    r"(?:(?:public|private|protected|internal|static|sealed|unsafe|async|virtual|override|extern|new|partial|abstract)\s+)*"
    r"(?:[\w<>\[\],\.\?]+\s+)?([\w<>]+)\s*\(([^;{}]*)\)\s*(?:\{|;|=>|$)")
FIELD_RX = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|readonly|const|volatile|new)\s+)+"
    r"([\w<>\[\],\.\?]+)\s+([\w@]+)\s*(?:=|;)")
KEYWORDS = {"if", "else", "for", "foreach", "while", "switch", "catch", "using", "lock",
            "return", "new", "throw", "fixed", "checked", "unchecked", "get", "set",
            "add", "remove", "delegate", "class", "struct", "interface", "enum", "do", "try",
            "finally", "yield", "await", "when", "nameof", "typeof", "sizeof", "default"}


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def parse_members(text):
    """Return dict method_name -> list of (sigline, body_lines, nonempty_count, start_line)."""
    lines = text.splitlines()
    methods = {}
    # brace depth at start of each line
    depth = 0
    depths = []
    for i, l in enumerate(lines):
        depths.append(depth)
        depth += l.count("{") - l.count("}")
    in_block_comment = False
    i = 0
    n = len(lines)
    while i < n:
        l = lines[i]
        stripped = l.strip()
        if stripped.startswith("/*"):
            in_block_comment = True
        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            i += 1
            continue
        if stripped.startswith("//") or stripped.startswith("#") or not stripped:
            i += 1
            continue
        m = DECL_RX.match(l)
        if m:
            name = m.group(1)
            # skip control statements and generic type declarations / attributes
            if name in KEYWORDS or " class " in l or " struct " in l or " interface " in l:
                i += 1
                continue
            # ensure it's a method/ctor declaration: next non-empty line ')' or '{' or line already has '{'
            # or line ends with ')' / ';' / '=>'
            st = stripped.rstrip()
            is_decl = (st.endswith("{") or st.endswith(";") or st.endswith(")") or "=>" in st
                       or m.group(2).strip() != "")
            # reject object creation / invocation lines (e.g. 'new Foo(' / 'return Bar(' / 'if (')
            if re.match(r"^\s*(return|new|throw|else|yield|await|case)\b", l):
                i += 1
                continue
            if "(" in l and not is_decl:
                i += 1
                continue
            # find body extent if next non-empty line is '{' or line has '{'
            body_lines = 0
            body_txt = []
            body_start = i
            if "{" in l and (l.count("{") - l.count("}")) > 0:
                d = 0
                j = i
                while j < n:
                    d += lines[j].count("{") - lines[j].count("}")
                    body_txt.append(lines[j])
                    if d <= 0:
                        break
                    j += 1
                body_lines = j - i + 1
            else:
                j = i + 1
                while j < n and lines[j].strip() == "":
                    j += 1
                if j < n and lines[j].strip() == "{":
                    d = 0
                    k = j
                    while k < n:
                        d += lines[k].count("{") - lines[k].count("}")
                        body_txt.append(lines[k])
                        if d <= 0:
                            break
                        k += 1
                    body_lines = k - j + 1
                elif "=>" in l or (j < n and "=>" in lines[j]):
                    # expr-bodied; collect to ';'
                    k = i
                    while k < n and ";" not in lines[k]:
                        body_txt.append(lines[k])
                        k += 1
                    if k < n:
                        body_txt.append(lines[k])
                    body_lines = max(1, len(body_txt))
                elif st.endswith(";") and "(" in st and not st.startswith("using"):
                    # abstract/extern/interface declaration; skip
                    i += 1
                    continue
            if body_lines > 0 or j < n and lines[j].strip() == "{":
                nonempty = [x.strip() for x in body_txt if x.strip() and x.strip() not in "{}"]
                methods.setdefault(name, []).append({
                    "sig": stripped[:140], "line": i + 1, "body_lines": body_lines,
                    "nonempty": len(nonempty),
                    "body_head": " ".join(nonempty[:4])[:200],
                })
                # don't jump over body: nested local functions could exist, but skip
                # to after body to avoid misparsing body lines as declarations
                if body_lines > 0 and "{" in "".join(body_txt[:2]):
                    i = body_start + body_lines
                    continue
        i += 1
    return methods


def parse_fields(text):
    fields = {}
    for i, l in enumerate(text.splitlines()):
        code = l.split("//", 1)[0]
        s = code.strip()
        head = code.split("=", 1)[0]
        if not s or "(" in head or "=>" in s:
            continue
        if " class " in s or " struct " in s or " enum " in s or " interface " in s:
            continue
        m = FIELD_RX.match(l)
        if m:
            names = [n.strip() for n in re.split(r",", m.group(2)) if n.strip()]
            for nm in names:
                fields[nm] = m.group(1)
        else:
            # multi-declarator or modifier combos: capture type + rest before '='
            m2 = re.match(r"^\s*(?:(?:public|private|protected|internal|static|readonly|const|volatile|new)\s+)+([\w<>\[\],\.\?]+)\s+([^=;]+)", l)
            if m2:
                for nm in re.split(r",", m2.group(2)):
                    nm = nm.strip().split()[-1] if nm.strip() else ""
                    if nm and re.match(r"^[\w@]+$", nm):
                        fields[nm] = m2.group(1)
    return fields


CONST_RE = re.compile(r"^(return\s+(?:null|true|false|0|0f|-?\d+(?:\.\d+)?f?|\"\"|default(?:\([^)]*\))?)\s*;|return\s*;|\{\s*\}|throw new NotSupportedException\(\);)$")


def is_stub(meth):
    head = meth["body_head"].strip()
    if meth["nonempty"] == 0:
        return True
    if meth["nonempty"] <= 2 and CONST_RE.match(head):
        return True
    # simple assignment/add of one line
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default=r"C:\taming\raw388")
    ap.add_argument("--ilspy", default=r"C:\taming\ilspy_all")
    ap.add_argument("--override-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    base = Path(args.baseline)
    ilspy = Path(args.ilspy)
    ovr = Path(args.override_root)
    ilspy_by_name = {}
    for p in ilspy.rglob("*.cs"):
        ilspy_by_name.setdefault(p.name, []).append(p)

    out = {}
    for p in sorted(ovr.rglob("*.cs")):
        rel = p.relative_to(ovr).as_posix()
        bpath = base / rel
        btxt = bpath.read_text(encoding="utf-8", errors="replace") if bpath.exists() else ""
        otxt = p.read_text(encoding="utf-8", errors="replace")
        # locate fresh ilspy file: prefer one with matching parent dir name if namespaced
        cands = ilspy_by_name.get(p.name, [])
        ipath = None
        if len(cands) == 1:
            ipath = cands[0]
        elif cands:
            for c in cands:
                if c.parent.name.replace(".", "/") in rel:
                    ipath = c
                    break
            ipath = ipath or cands[0]
        itxt = ipath.read_text(encoding="utf-8", errors="replace") if ipath else ""
        bm, om, im = parse_members(btxt), parse_members(otxt), parse_members(itxt)
        bf, of = parse_fields(btxt), parse_fields(otxt)
        bnames, onames = set(bm), set(om)
        missing = sorted(bnames - onames)
        missing_ilspy = sorted(set(im) - onames)
        # filter compiler-generated names for headline but keep full list
        missing_user = [x for x in missing if not re.search(r"_003C|<|\$|>d__", x)]
        missing_ilspy_user = [x for x in missing_ilspy if not re.search(r"_003C|<|\$|>d__", x)]
        stubs = []
        for name, lst in om.items():
            for meth in lst:
                if is_stub(meth):
                    bsz = max([x["nonempty"] for x in bm.get(name, [{"nonempty": 0}])])
                    isz = max([x["nonempty"] for x in im.get(name, [{"nonempty": 0}])])
                    if bsz >= 6 or isz >= 6:
                        stubs.append({"method": name, "line": meth["line"], "body_head": meth["body_head"],
                                      "raw388_nonempty": bsz, "ilspy_nonempty": isz})
        # fields: missing fields that are serialized/public in baseline
        missing_fields = sorted(set(bf) - set(of))
        out[rel] = {
            "sha256": sha256(p), "bytes": p.stat().st_size,
            "baseline_file": str(bpath) if bpath.exists() else None,
            "ilspy_file": str(ipath) if ipath else None,
            "methods_baseline": len(bnames), "methods_override": len(onames),
            "methods_ilspy": len(set(im)),
            "missing_methods_vs_raw388": missing,
            "missing_methods_vs_raw388_user": missing_user,
            "missing_methods_vs_ilspy_user": missing_ilspy_user,
            "added_methods": sorted(onames - bnames),
            "suspicious_stubs": stubs,
            "fields_baseline": len(bf), "fields_override": len(of),
            "missing_fields": missing_fields,
            "hypothesis_lines": sum(1 for l in otxt.splitlines() if "HYPOTHESIS" in l),
        }
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for rel, r in out.items():
        flag = ""
        if r["missing_methods_vs_raw388_user"]:
            flag += " MISSING_M=" + ",".join(r["missing_methods_vs_raw388_user"][:8])
        if r["missing_methods_vs_ilspy_user"]:
            flag += " MISSING_ILSPY=" + ",".join(r["missing_methods_vs_ilspy_user"][:8])
        if r["suspicious_stubs"]:
            flag += " STUBS=" + ",".join(s["method"] for s in r["suspicious_stubs"][:6])
        if r["missing_fields"]:
            flag += " MISSING_F=" + ",".join(r["missing_fields"][:6])
        print("%-58s m=%d/%d/%d hyp=%d%s" % (rel, r["methods_baseline"], r["methods_ilspy"], r["methods_override"], r["hypothesis_lines"], flag))


if __name__ == "__main__":
    main()
