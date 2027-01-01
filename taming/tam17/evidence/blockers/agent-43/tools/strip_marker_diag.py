#!/usr/bin/env python3
"""DIAGNOSTIC ONLY (NOT a deliverable): strip active marker lines from raw388 or
ILSpy11 raw decompiles of ArinRequest.cs / ExpressionResolver.cs and compile the
full tree to quantify what compile-clean marker-stripping would hide.

Two variants per base:
  raw    - baseline raw388 files with NoteDecompilerIssue(...) lines and //IL_
           comment lines deleted.
  ilspy  - ILSpy-11 raw decompile files with the same lines deleted.
"""
import json, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "baseline_src"
OUT = ROOT / "cand" / "strip_diag"
LOGS = ROOT / "logs"
EVID = ROOT / "evidence"

TARGETS = [
    ("ArinRequest.cs", r"C:\taming\raw388\ArinRequest.cs", r"C:\taming\ilspy_all\ArinRequest.cs"),
    ("Reception/Controllers/ExpressionResolver.cs", r"C:\taming\raw388\Reception\Controllers\ExpressionResolver.cs",
     r"C:\taming\ilspy_all\Reception.Controllers\ExpressionResolver.cs"),
]

NDI_LINE = re.compile(r'^\s*Cpp2ILHelpers\.NoteDecompilerIssue\("(?:[^"\\]|\\.)*"\);\s*$')


def strip_text(t):
    kept = []
    removed_ndi = removed_il = 0
    for l in t.splitlines():
        if NDI_LINE.match(l):
            removed_ndi += 1
            continue
        if l.lstrip().startswith("//IL_"):
            removed_il += 1
            continue
        kept.append(l)
    return "\n".join(kept) + "\n", removed_ndi, removed_il


def build_tree(base_files, dest):
    if dest.exists():
        shutil.rmtree(dest)
    # copy baseline_src (already includes raw388 + tam02 + tam12 + tam13)
    shutil.copytree(SRC, dest)
    stats = []
    for rel, src in base_files.items():
        txt = Path(src).read_text(encoding="utf-8-sig", errors="replace")
        stripped, n_ndi, n_il = strip_text(txt)
        (dest / rel).write_text(stripped, encoding="utf-8")
        stats.append({"file": rel, "source": src, "removed_ndi_lines": n_ndi, "removed_il_comment_lines": n_il})
    return stats


def compile_tree(src, log, js):
    r = subprocess.run([sys.executable, r"C:\taming\compile_real.py", "--src", str(src), "--log", str(log), "--json", str(js)],
                       capture_output=True, text=True)
    if not Path(js).exists():
        raise SystemExit("compile failed: " + r.stdout + r.stderr)
    return json.loads(Path(js).read_text(encoding="utf-8"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for variant, idx in (("strip_raw", 1), ("strip_ilspy", 2)):
        files = {rel: t[idx] for rel, t in [(t[0], t) for t in TARGETS]}
        dest = OUT / variant / "src"
        stats = build_tree(files, dest)
        log = LOGS / (variant + ".log")
        js = EVID / (variant + ".json")
        j = compile_tree(dest, log, js)
        per = {}
        for rel, _ in [(t[0], t) for t in TARGETS]:
            norm = rel.replace("\\", "/")
            errs = sum(v for k, v in j["per_file_errors"].items() if k.replace("\\", "/").endswith(norm))
            err_keys = [{"key": k, "count": v} for k, v in j["per_file_errors"].items() if k.replace("\\", "/").endswith(norm)]
            mk = j["per_file_markers"].get(norm)
            per[rel] = {"errors": errs, "error_keys": err_keys, "markers": mk}
        summary[variant] = {
            "stats": stats, "total_errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"], "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "per_file": per, "compile_json": str(js), "log": str(log),
        }
        print(variant, json.dumps({k: per[k] for k in per})[:800])
    # Extra diagnostic: also rewrite the 11 ILSpy11 '(T)(ref x)' syntax artifacts in
    # ArinRequest.cs to '(T)x' so the stripped ILSpy candidate reaches 0 syntax errors.
    dest3 = OUT / "strip_ilspy_syntaxfix" / "src"
    if dest3.exists():
        shutil.rmtree(dest3)
    shutil.copytree(SRC, dest3)
    stats3 = []
    ref_rx = re.compile(r"\(([A-Za-z_][A-Za-z0-9_.<>]*)\)\(ref ([A-Za-z_][A-Za-z0-9_]*)\)")
    for rel, _raw, ilspy in TARGETS:
        txt = Path(ilspy).read_text(encoding="utf-8-sig", errors="replace")
        stripped, n_ndi, n_il = strip_text(txt)
        patched = 0
        if rel == "ArinRequest.cs":
            stripped, patched = ref_rx.subn(r"(\1)\2", stripped)
        (dest3 / rel).write_text(stripped, encoding="utf-8")
        stats3.append({"file": rel, "source": ilspy, "removed_ndi_lines": n_ndi,
                       "removed_il_comment_lines": n_il, "syntax_ref_rewrites": patched})
    log3 = LOGS / "strip_ilspy_syntaxfix.log"
    js3 = EVID / "strip_ilspy_syntaxfix.json"
    j3 = compile_tree(dest3, log3, js3)
    per3 = {}
    for rel, _raw, _ilspy in TARGETS:
        norm = rel.replace("\\", "/")
        errs = sum(v for k, v in j3["per_file_errors"].items() if k.replace("\\", "/").endswith(norm))
        per3[rel] = {"errors": errs, "markers": j3["per_file_markers"].get(norm)}
    summary["strip_ilspy_syntaxfix"] = {
        "stats": stats3, "total_errors": j3["errors"], "files_with_errors": j3["files_with_errors"],
        "files_zero_error": j3["files_zero_error"], "files_zero_error_zero_markers": j3["files_zero_error_zero_markers"],
        "per_file": per3, "compile_json": str(js3), "log": str(log3),
    }
    print("strip_ilspy_syntaxfix", json.dumps(per3))
    (EVID / "strip_diag.json").write_text(json.dumps({
        "warning": "DIAGNOSTIC ONLY - NOT A FAITHFUL RECONSTRUCTION AND NOT A DELIVERABLE",
        "explanation": "Deleting NoteDecompilerIssue/IL_ marker lines removes the compile-time diagnostics but not the underlying IL losses recorded by those markers.",
        "variants": summary,
    }, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
