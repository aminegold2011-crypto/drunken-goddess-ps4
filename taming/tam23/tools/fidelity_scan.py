#!/usr/bin/env python3
"""String-literal and artifact fidelity scan for tam23 overrides vs original ILSpy11 decompile + IL."""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_override as A
import tam23_lib as L

STR_RX = re.compile(r'"((?:[^"\\]|\\.)*)"')
CHAR_RX = re.compile(r"'(?:[^'\\]|\\.)*'")
ARTIFACTS = {
    "lost_switch_const": "6442450944",
    "uninit_guard": "(nint)0 == 0",
    "throw_nre_artifact": "new NullReferenceException",
    "default_literal": "default;",
    "uninitialized_default": "= default",
}


def extract_strings(txt):
    out = []
    for m in STR_RX.finditer(txt):
        s = m.group(1)
        if len(s) >= 2:
            out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--override", required=True)
    ap.add_argument("--rel", required=True)
    args = ap.parse_args()
    p = Path(args.override)
    txt = p.read_text(encoding="utf-8", errors="replace")
    ref_p = A.ref_path_for(args.rel)
    ref = ref_p.read_text(encoding="utf-8", errors="replace") if ref_p.exists() else ""
    ilp = L.WORK / "il_cache" / (args.rel.replace("/", ".").replace(".cs", "") + ".il")
    il = ilp.read_text(encoding="utf-8", errors="replace") if ilp.exists() else ""
    # if IL missing, dump
    if not il:
        parts = args.rel.split("/")
        fname = parts[-1]
        ns = ".".join(parts[:-1])
        tname = (ns + "." + fname[:-3]) if ns else fname[:-3]
        ilp = A.Path(A.il_evidence(tname, L.WORK / "il_cache")["il_path"])
        il = ilp.read_text(encoding="utf-8", errors="replace")
    strs = extract_strings(txt)
    uniq = sorted(set(strs))
    missing_ref = [s for s in uniq if s not in ref]
    missing_il = [s for s in uniq if s not in il]
    ref_strs = set(extract_strings(ref))
    cand_strs = set(strs)
    dropped = sorted(s for s in ref_strs if s not in cand_strs and len(s) >= 2)
    arts_ref = {k: ref.count(v) for k, v in ARTIFACTS.items()}
    arts_cand = {k: txt.count(v) for k, v in ARTIFACTS.items()}
    res = {
        "override": str(p), "rel": args.rel,
        "string_literals_cand": len(uniq),
        "strings_in_cand_not_in_ilspy_ref": missing_ref,
        "strings_in_cand_not_in_IL": missing_il,
        "strings_in_ref_dropped_by_cand": dropped,
        "artifact_counts_ref": arts_ref,
        "artifact_counts_cand": arts_cand,
        "notes_ref": ref.count("NoteDecompilerIssue"),
        "notes_cand": txt.count("NoteDecompilerIssue"),
        "il_notes": il.count("NoteDecompilerIssue"),
        "hypothesis_tags": txt.count("HYPOTHESIS"),
    }
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
