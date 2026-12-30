#!/usr/bin/env python3
"""Agent-28 tam02 IL-equivalence evidence for stock TMP example overrides.

Compares recovered Assembly-CSharp.dll IL (Cpp2IL ISIL, sha256 2B28D301...) with
IL of the 10 stock TMP Example scripts compiled by Roslyn against the same
Unity 6000.0.85f1 reference assemblies. Cpp2IL ISIL is lossy (native bodies
partly unlifted -> NoteDecompilerIssue pseudo-strings and missing static/operator
calls), so we compare all facts ISIL preserves reliably:
  - outer class field declarations (names, exact order)
  - method declaration count and method names (multiset)
  - real ldstr string literals (excluding Cpp2IL "Warning: ..." artifacts)
  - direct call targets overlap (documented; Cpp2IL drops/lifts many calls)
"""
import re, sys, json, pathlib, hashlib
from collections import Counter

REC = r"C:\taming\work\rec_full.il"
STOCK = r"C:\taming\work\stock_full.il"
OUT = r"C:\taming\work\il_equiv_agent28.json"
NAMES = ["TMP_TextSelector_B", "VertexJitter", "VertexShakeA", "VertexShakeB", "VertexZoom",
         "WarpTextExample", "SkewTextExample", "TextMeshProFloatingText", "CameraController", "Benchmark01"]
PSEUDO = re.compile(r'^"(Method not found|Unmanaged memory load|Not implemented instruction|Indirect call|Invalid numeric operand|Warning: )')


def class_block(lines, full):
    pat = re.compile(r"^\.class\b.*\b" + re.escape(full) + r"\s*$")
    start = next((i for i, l in enumerate(lines) if pat.match(l.strip())), None)
    if start is None:
        return None
    endpat = re.compile(r"^\} // end of class " + re.escape(full) + r"\s*$")
    for j in range(start, len(lines)):
        if endpat.match(lines[j].strip()):
            return "\n".join(lines[start:j + 1])
    return None


def norm(s):
    return re.sub(r"\[[^\]]+\]", "", s).strip()


def outer_fields(block):
    out = []
    for l in block.splitlines():
        m = re.match(r"^\t\.field\b(.*)$", l)
        if m:
            decl = m.group(1).split("=", 1)[0].strip()
            name = decl.split()[-1]
            out.append(name)
    return out


def method_sigs(block):
    """Method declaration names (constructor/accessor/operator names included)."""
    lines = block.splitlines()
    out = []
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith(".method "):
            j = i
            decl = []
            while j < len(lines) and "cil managed" not in lines[j]:
                decl.append(lines[j].strip())
                j += 1
            if j < len(lines):
                decl.append(lines[j].strip())
            txt = " ".join(decl)
            # method name is token before '(' (handles .ctor, .cctor, operators, explicit iface impl)
            m = re.search(r"([^\s\(]+)\s*\(", txt)
            name = m.group(1) if m else txt
            out.append(name)
            i = j + 1
        else:
            i += 1
    return out


def events(block):
    calls = []
    strings = []
    for l in block.splitlines():
        s = l.strip()
        if not s.startswith("IL_"):
            continue
        body = s.split(":", 1)[1].strip()
        m = re.match(r"(callvirt|call|newobj|ldftn|ldstr)\s*(.*)", body)
        if not m:
            continue
        op, arg = m.group(1), m.group(2)
        if op == "ldstr":
            strings.append(arg)
        else:
            arg = re.sub(r"^(instance|static)\s+", "", arg)
            name = norm(arg).split("(")[0]
            calls.append(("call" if op == "callvirt" else op, name))
    return calls, strings


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main():
    rec = open(REC, encoding="utf-8", errors="replace").read().splitlines()
    stock = open(STOCK, encoding="utf-8", errors="replace").read().splitlines()
    out = {"recovered_il": {"path": REC, "sha256": sha(REC)},
           "stock_compiled_il": {"path": STOCK, "sha256": sha(STOCK)},
           "files": {}}
    for n in NAMES:
        full = "TMPro.Examples." + n
        rb, sb = class_block(rec, full), class_block(stock, full)
        rf, sf = outer_fields(rb), outer_fields(sb)
        rm, sm = method_sigs(rb), method_sigs(sb)
        rc, rs = events(rb)
        sc, ss = events(sb)
        r_real = sorted(x for x in rs if not PSEUDO.match(x))
        s_real = sorted(x for x in ss if not PSEUDO.match(x))
        r_pseudo = [x for x in rs if PSEUDO.match(x)]
        cr, cs = Counter(rc), Counter(sc)
        # stock call target occurrences whose (op,name) appears in recovered (ignoring multiplicity)
        stock_targets = set(sc)
        matched_targets = stock_targets & set(rc)
        entry = {
            "class": full,
            "source_file": n + ".cs",
            "rec_il_lines": len(rb.splitlines()),
            "stock_il_lines": len(sb.splitlines()),
            "outer_fields_rec": rf,
            "outer_fields_stock": sf,
            "outer_fields_equal": rf == sf,
            "method_count_rec": len(rm),
            "method_count_stock": len(sm),
            "method_names_equal": sorted(rm) == sorted(sm),
            "method_names_only_rec": sorted(set(rm) - set(sm)),
            "method_names_only_stock": sorted(set(sm) - set(rm)),
            "real_string_literals_rec": r_real,
            "real_string_literals_equal": r_real == s_real,
            "string_literals_only_rec": sorted(set(r_real) - set(s_real)),
            "string_literals_only_stock": sorted(set(s_real) - set(r_real)),
            "cpp2il_pseudo_strings_count": len(r_pseudo),
            "stock_direct_call_targets": len(stock_targets),
            "stock_call_targets_resolved_in_recovered_il": len(matched_targets),
            "stock_call_target_multiset_total": sum(cs.values()),
            "recovered_call_multiset_total": sum(cr.values()),
            "note": "Cpp2IL ISIL leaves unlifted native calls as NoteDecompilerIssue pseudo-ops; call-target overlap is partial by IL-loss design.",
        }
        out["files"][n] = entry
        print(f"{n:26s} fields={rf==sf} methods={len(rm)}/{len(sm)} names={sorted(rm)==sorted(sm)} realstr={r_real==s_real}({len(r_real)}) calls_resolved={len(matched_targets)}/{len(stock_targets)} pseudo_str={len(r_pseudo)}")
        if sorted(rm) != sorted(sm):
            print("   only rec:", entry["method_names_only_rec"], "only stock:", entry["method_names_only_stock"])
        if r_real != s_real:
            print("   str only rec:", entry["string_literals_only_rec"], "only stock:", entry["string_literals_only_stock"])
    pathlib.Path(OUT).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
