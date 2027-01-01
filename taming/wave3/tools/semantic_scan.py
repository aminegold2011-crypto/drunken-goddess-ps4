#!/usr/bin/env python3
"""Semantic/fake-clean scan of all 71 wave-3 overrides against raw388 and fresh
ILSpy 11.3 decompile (Assembly-CSharp). Checks active/hard markers, forbidden
tokens in code, HYPOTHESIS labels, throw sites, empty bodies and real
method/type-name preservation (compiler-generated iterator names excluded).

Usage: python semantic_scan.py [--taming-root C:/taming] [--out-json FILE] [--out-txt FILE]
"""
import argparse, hashlib, json, re
from pathlib import Path

CSREL = "Assets/Scripts/Assembly-CSharp"
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
FORBIDDEN = ("TODO", "FIXME", "NotImplementedException", "#error", "PLACEHOLDER", "STUB")
TAMS = [15, 16, 17, 18, 19, 20, 21, 22, 23]
DECL = re.compile(
    r"^((?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|async|extern|unsafe|new|partial)\s+)+)"
    r"(?:([\w<>\[\],\.\?]+)\s+)?([A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*(?:\{|=>|;|\S*)$")
LOCAL_DECL = re.compile(
    r"^(?:(?:unsafe|static)\s+)*([\w<>\[\],\.\?]+)\s+([A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*$")
SKIP_NAMES = {"MoveNext", "Reset", "Dispose", "Finalize", "readonly"}
CONTROL_NAMES = {"if", "else", "for", "foreach", "while", "switch", "catch", "using", "lock", "do", "try", "finally"}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def strip_comments(txt):
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//[^\n]*", "", txt)


def method_names(txt, typename):
    names = set()
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("//") or s.startswith("new "):
            continue
        m = None
        if DECL.match(s):
            m = DECL.match(s)
            name = m.group(3)
        elif LOCAL_DECL.match(s) and not any(s.startswith(k + " ") for k in
                ("return", "throw", "if", "else", "for", "foreach", "while", "switch", "catch",
                 "using", "lock", "yield", "await")) and "=" not in s and s.endswith(")"):
            # local function declaration (e.g. "void Refresh(string value)")
            m = LOCAL_DECL.match(s)
            tok = m.group(1)
            if not (tok == "void" or tok[0].isupper() or tok.startswith(("List<", "Dictionary<", "IEnumerator", "string", "bool", "int", "float", "double"))):
                continue
            name = m.group(2)
        else:
            continue
        if (name in SKIP_NAMES or name in CONTROL_NAMES or name.startswith("_003C")
                or name.startswith("get_") or name.startswith("set_") or name == typename
                or name.endswith("Exception")):
            continue
        names.add(name)
    return names


def type_names(txt):
    return set(re.findall(r"\b(?:class|struct|interface|enum)\s+([A-Za-z_]\w*)", strip_comments(txt)))


def empty_bodies(txt):
    pat = re.compile(
        r"(?m)^[ \t]*((?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|async|unsafe|new)\s+)*"
        r"(?:[\w<>\[\],\.\?]+\s+)+(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)\s*\([^;{}]*\))\s*\{([^{}]*)\}")
    out = []
    for m in pat.finditer(txt):
        if m.group(2) in CONTROL_NAMES:
            continue
        if strip_comments(m.group(3)).strip() == "":
            out.append({"line": txt[:m.start()].count("\n") + 1, "name": m.group(2),
                        "signature": m.group(1).strip()})
    return out


def find_ilspy(ilspy_root, rel):
    p = ilspy_root / rel
    if p.exists():
        return p
    cands = sorted(ilspy_root.rglob(Path(rel).name))
    if not cands:
        return None
    # All 71 wave-3 basenames are unique in ilspy_all; assert when not.
    if len(cands) > 1:
        raise SystemExit(f"ambiguous ILSpy basename for {rel}: {[str(c) for c in cands]}")
    return cands[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--taming-root", default=r"C:\taming")
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-txt", default="")
    args = ap.parse_args()
    root = Path(args.taming_root)
    raw_root, ext, ilspy = root / "raw388", root / "wave3_extract", root / "ilspy_all"
    rows = []
    for t in TAMS:
        troot = ext / f"tam{t}" / CSREL
        if not troot.is_dir():
            continue
        for p in sorted(troot.rglob("*.cs")):
            rel = p.relative_to(troot).as_posix()
            txt = p.read_text(encoding="utf-8", errors="replace")
            ilp = find_ilspy(ilspy, rel)
            iltxt = ilp.read_text(encoding="utf-8", errors="replace") if ilp else ""
            typename = Path(rel).stem
            code = strip_comments(txt)
            mo, mi = method_names(txt, typename), method_names(iltxt, typename)
            to, ti = type_names(txt), type_names(iltxt)
            empties = empty_bodies(txt)
            lines = txt.splitlines()
            row = {
                "tam": f"tam{t}", "rel": rel, "sha256": sha(p), "bytes": p.stat().st_size,
                "lines": len(lines), "raw_lines": len((raw_root / rel).read_text(encoding="utf-8", errors="replace").splitlines())
                if (raw_root / rel).exists() else None,
                "ilspy_lines": len(iltxt.splitlines()) if iltxt else None,
                "ilspy_file": str(ilp.relative_to(ilspy)) if ilp else None,
                "active_markers_total": sum(txt.count(m) for m in MARKERS),
                "hard_markers_total": sum(txt.count(m) for m in HARD),
                "hypothesis_lines": sum(1 for l in lines if "HYPOTHESIS" in l),
                "forbidden_token_hits_code_only": {t: code.count(t) for t in FORBIDDEN if code.count(t)},
                "throw_new_count": txt.count("throw new"),
                "throw_new_NullRef": txt.count("throw new NullReferenceException"),
                "throw_new_NotSupp": txt.count("throw new NotSupportedException"),
                "throw_new_other": txt.count("throw new") - txt.count("throw new NullReferenceException")
                                      - txt.count("throw new NotSupportedException"),
                "method_names_count": len(mo),
                "ilspy_method_names_count": len(mi),
                "methods_missing_vs_ilspy": sorted(mi - mo),
                "methods_extra_vs_ilspy": sorted(mo - mi),
                "non_compiler_types_missing_vs_ilspy": sorted(t for t in ti - to if not t.startswith("_003C")),
                "compiler_generated_types_removed": sorted(t for t in ti - to if t.startswith("_003C")),
                "empty_bodies": empties,
                "empty_bodies_all_benign": all(e["name"] in ({"Dispose", typename} | to) for e in empties),
            }
            rows.append(row)

    summary = {
        "files": len(rows),
        "active_markers_total": sum(r["active_markers_total"] for r in rows),
        "hard_markers_total": sum(r["hard_markers_total"] for r in rows),
        "forbidden_token_hits_total": sum(sum(r["forbidden_token_hits_code_only"].values()) for r in rows),
        "hypothesis_lines_total": sum(r["hypothesis_lines"] for r in rows),
        "files_with_zero_hypothesis": [r"{}.{}".format(r["tam"], r["rel"]) for r in rows if r["hypothesis_lines"] == 0],
        "files_with_throw_new": sum(1 for r in rows if r["throw_new_count"]),
        "throw_new_total": sum(r["throw_new_count"] for r in rows),
        "methods_missing_vs_ilspy_total": sum(len(r["methods_missing_vs_ilspy"]) for r in rows),
        "methods_extra_vs_ilspy_total": sum(len(r["methods_extra_vs_ilspy"]) for r in rows),
        "non_compiler_types_missing_vs_ilspy_total": sum(len(r["non_compiler_types_missing_vs_ilspy"]) for r in rows),
        "empty_bodies_total": sum(len(r["empty_bodies"]) for r in rows),
        "empty_body_classes": sorted({e["name"] for r in rows for e in r["empty_bodies"]}),
        "empty_bodies_all_benign": all(r["empty_bodies_all_benign"] for r in rows),
        "methods_missing_examples": {
            f'{r["tam"]}:{r["rel"]}': r["methods_missing_vs_ilspy"] for r in rows if r["methods_missing_vs_ilspy"]
        },
        "non_compiler_types_missing_examples": {
            f'{r["tam"]}:{r["rel"]}': r["non_compiler_types_missing_vs_ilspy"] for r in rows
            if r["non_compiler_types_missing_vs_ilspy"]
        },
    }
    out = {"schema": "taming-wave3-semantic-scan/2", "generated_by": "taming/wave3/tools/semantic_scan.py",
           "summary": summary, "files": rows}
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    txt_lines = []
    for r in rows:
        flags = []
        if r["active_markers_total"] or r["hard_markers_total"]:
            flags.append("MARKERS")
        if r["forbidden_token_hits_code_only"]:
            flags.append("FORBIDDEN:" + json.dumps(r["forbidden_token_hits_code_only"]))
        if r["methods_missing_vs_ilspy"] or r["methods_extra_vs_ilspy"]:
            flags.append("METHOD_DIFF")
        if r["non_compiler_types_missing_vs_ilspy"]:
            flags.append("TYPE_MISSING")
        if not r["empty_bodies_all_benign"]:
            flags.append("EMPTY_BODY")
        txt_lines.append(
            f'{r["tam"]} {r["rel"]}: bytes={r["bytes"]} ov_lines={r["lines"]} ilspy_lines={r["ilspy_lines"]} '
            f'hyp={r["hypothesis_lines"]} methods={r["method_names_count"]}/ilspy={r["ilspy_method_names_count"]} '
            f'throws={r["throw_new_count"]} ' + (" | ".join(flags) if flags else "OK"))
    txt_out = "\n".join(txt_lines) + "\n"
    if args.out_txt:
        Path(args.out_txt).write_text(txt_out, encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
