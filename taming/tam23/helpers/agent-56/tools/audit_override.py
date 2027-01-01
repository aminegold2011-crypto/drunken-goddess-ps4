#!/usr/bin/env python3
"""tam23 override fidelity audit.

Compares a candidate override file against the ILSpy 11 decompile of the recovered
original Assembly-CSharp.dll (C:\\taming\\ilspy_all, produced by ilspycmd 11.3.0.10298
from GameAssemblies\\Assembly-CSharp.dll) for:
  - declared type names (class/struct/enum/interface)
  - method/constructor identifier multiset
  - property identifier multiset
  - suspicious stub/placeholder patterns
  - active markers / HYPOTHESIS tags
Also optionally cross-checks the recovered IL via ilspycmd -il -t <Type> for NoteDecompilerIssue
count (IL-loss markers) in the original IL.
"""
import argparse, json, re, subprocess, sys
from collections import Counter
from pathlib import Path

ILSPY_ALL = Path(r"C:\taming\ilspy_all")
ILSPYCMD = Path(r"C:\taming\ilspycmd\ilspycmd.cmd")
ASM = Path(r"C:\taming\GameAssemblies\Assembly-CSharp.dll")

TYPE_RX = re.compile(r"\b(class|struct|enum|interface)\s+(@?[A-Za-z_][A-Za-z0-9_<>]*)")
METHOD_RX = re.compile(
    r"^\s*(?:\[[^\]]*\]\s*)*(?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|extern|unsafe|new|async|partial|readonly)\s+)*"
    r"(?:[\w.<>\[\],?*&]+\s+)?(@?[A-Za-z_][A-Za-z0-9_]*)\s*\(")
PROP_RX = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|virtual|override|sealed|abstract|new|unsafe|extern)\s+)*"
    r"[\w.<>\[\],?*&]+\s+(@?[A-Za-z_][A-Za-z0-9_]*)\s*(?:\{\s*(?:get|set|init)|\s*=>)")
FIELD_RX = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|readonly|const|new|volatile|unsafe)\s+)+"
    r"[\w.<>\[\],?*&]+\s+(@?[A-Za-z_][A-Za-z0-9_]*)\s*(?:=|;)")
SKIP_NAMES = {"if", "for", "foreach", "while", "switch", "catch", "using", "lock", "fixed", "return", "new", "throw", "else", "do", "get", "set", "init", "add", "remove", "operator"}


def ref_path_for(rel: str) -> Path:
    rel = rel.replace("\\", "/")
    parts = rel.split("/")
    fname = parts[-1]
    ns = ".".join(parts[:-1])
    if ns:
        return ILSPY_ALL / ns / fname
    return ILSPY_ALL / fname


def parse_members(text: str):
    types, methods, props, fields = Counter(), Counter(), Counter(), Counter()
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            continue
        m = TYPE_RX.search(s)
        if m and (" class " in " " + s or s.startswith(("public ", "private ", "internal ", "protected ")) or s.startswith("class ") or s.startswith("struct ") or s.startswith("enum ") or s.startswith("interface ")):
            types[m.group(2)] += 1
        m = METHOD_RX.match(line)
        if m and m.group(1) not in SKIP_NAMES:
            methods[m.group(1)] += 1
        m = PROP_RX.match(line)
        if m:
            props[m.group(1)] += 1
        m = FIELD_RX.match(line)
        if m:
            fields[m.group(1)] += 1
    return {"types": types, "methods": methods, "properties": props, "fields": fields}


def suspicious_patterns(text: str):
    pats = {
        "NotImplementedException": text.count("NotImplementedException"),
        "NotSupportedException": text.count("NotSupportedException"),
        "throw new Exception": text.count("throw new Exception"),
        "return default;": text.count("return default;"),
        "return null;": text.count("return null;"),
        "return false;": text.count("return false;"),
        "return true;": text.count("return true;"),
        "TODO": text.count("TODO"),
        "FIXME": text.count("FIXME"),
        "empty_method_body": len(re.findall(r"\)\s*\{\s*\}", text)),
        "empty_get_set": len(re.findall(r"\{\s*get\s*\{\s*\}\s*set\s*\{\s*\}\s*\}", text)),
        "HYPOTHESIS": text.count("HYPOTHESIS"),
        "IL_comment": text.count("//IL_"),
        "NoteDecompilerIssue": text.count("NoteDecompilerIssue"),
        "Method not found @": text.count("Method not found @"),
    }
    return pats


def il_evidence(typename: str, cache: Path):
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / (typename + ".il")
    if not out.exists():
        r = subprocess.run(["cmd", "/c", str(ILSPYCMD), "-il", "-t", typename, str(ASM)], capture_output=True, text=True, errors="replace")
        out.write_text(r.stdout, encoding="utf-8", errors="replace")
    txt = out.read_text(encoding="utf-8", errors="replace")
    return {
        "il_path": str(out),
        "lines": txt.count("\n") + 1,
        "notes": txt.count("NoteDecompilerIssue"),
        "notimplemented": txt.count("NotImplementedException"),
        "methods": len(re.findall(r"^\s*\.method\b", txt, re.M)),
        "method_decl_count": txt.count(".method "),
    }


def diff_counter(ref: Counter, cand: Counter):
    missing = {}
    extra = {}
    for k, v in ref.items():
        if cand.get(k, 0) < v:
            missing[k] = {"ref": v, "cand": cand.get(k, 0)}
    for k, v in cand.items():
        if ref.get(k, 0) < v:
            extra[k] = {"ref": ref.get(k, 0), "cand": v}
    return missing, extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--override", required=True)
    ap.add_argument("--rel", required=True, help="relative path inside Assembly-CSharp, e.g. LockerMiniGame/LobbyLockerDoors.cs")
    ap.add_argument("--type", default="", help="full type name for IL evidence, e.g. LockerMiniGame.LobbyLockerDoors")
    ap.add_argument("--cache", default=r"C:\dgps4-a56\work\tam23\il_cache")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    cand_p = Path(args.override)
    cand_txt = cand_p.read_text(encoding="utf-8", errors="replace")
    ref_p = ref_path_for(args.rel)
    result = {"override": str(cand_p), "rel": args.rel, "reference": str(ref_p), "reference_exists": ref_p.exists()}
    if ref_p.exists():
        ref_txt = ref_p.read_text(encoding="utf-8", errors="replace")
        rm = parse_members(ref_txt)
        cm = parse_members(cand_txt)
        result["members"] = {}
        for k in ("types", "methods", "properties", "fields"):
            missing, extra = diff_counter(rm[k], cm[k])
            result["members"][k] = {
                "ref_count": sum(rm[k].values()), "cand_count": sum(cm[k].values()),
                "missing_in_override": missing, "extra_in_override": extra,
            }
    result["suspicious"] = suspicious_patterns(cand_txt)
    result["ref_suspicious"] = suspicious_patterns(ref_txt) if ref_p.exists() else None
    if args.type:
        result["il"] = il_evidence(args.type, Path(args.cache))
    out = json.dumps(result, indent=1)
    if args.json:
        Path(args.json).write_text(out, encoding="utf-8")
    # compact summary
    print("override:", cand_p.name, "ref_exists:", result["reference_exists"])
    if ref_p.exists():
        for k, v in result["members"].items():
            print(f"  {k}: ref={v['ref_count']} cand={v['cand_count']} missing={len(v['missing_in_override'])} extra={len(v['extra_in_override'])}")
            if v["missing_in_override"]:
                print("    missing:", dict(list(v["missing_in_override"].items())[:20]))
            if v["extra_in_override"]:
                print("    extra:", dict(list(v["extra_in_override"].items())[:20]))
    print("  suspicious:", {k: v for k, v in result["suspicious"].items() if v})
    if result.get("il"):
        print("  il:", result["il"])


if __name__ == "__main__":
    main()
