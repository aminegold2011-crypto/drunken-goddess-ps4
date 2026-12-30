#!/usr/bin/env python3
"""Verify agent-28 tam02 TMPro/Examples stock-source overrides.

Checks (always):
  - every override listed in MANIFEST.agent-28.json exists with matching sha256/bytes
  - every override has zero recovery markers (NoteDecompilerIssue / //IL_ / Cpp2ILInjected)
  - per-file IL-equivalence evidence flags are true (taming/tam02/agent-28/il_equiv.json)
Optional (--baseline C:\\taming\\newpass7 --compile-script C:\\taming\\tools\\compile_acs.py):
  - copy baseline -> temp tree, overlay overrides, run Roslyn compile harness and assert
    the same aggregate error/file counts recorded in verification.json and 0 errors for
    all 10 override files.
"""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys, tempfile


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parents[3]))
    ap.add_argument("--baseline")
    ap.add_argument("--compile-script")
    ap.add_argument("--plugins", default=r"C:\taming\scripts\inner\Assets\Plugins")
    ap.add_argument("--aux", default=r"C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies")
    ap.add_argument("--unsafe", default=r"C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll")
    args = ap.parse_args()
    repo = pathlib.Path(args.repo).resolve()
    manifest = json.loads((repo / "taming/overrides/MANIFEST.agent-28.json").read_text(encoding="utf-8"))
    il = json.loads((repo / "taming/tam02/agent-28/il_equiv.json").read_text(encoding="utf-8"))
    problems = []
    for o in manifest["overrides"]:
        p = repo / o["override_path"]
        if not p.is_file():
            problems.append(f"missing {o['override_path']}")
            continue
        if sha(p) != o["sha256"]:
            problems.append(f"sha mismatch {o['override_path']}")
        if p.stat().st_size != o["bytes"]:
            problems.append(f"bytes mismatch {o['override_path']}")
        txt = p.read_text(encoding="utf-8", errors="replace")
        for tok in ("NoteDecompilerIssue", "//IL_", "Cpp2ILInjected"):
            if tok in txt:
                problems.append(f"marker {tok} in {o['override_path']}")
        if o["after_errors"] != 0 or o["after_markers"] != 0:
            problems.append(f"nonzero status {o['override_path']}")
        cls = pathlib.Path(o["file"]).stem
        e = il["files"].get(cls, {})
        for k in ("outer_fields_equal", "method_names_equal", "real_string_literals_equal"):
            if not e.get(k):
                problems.append(f"il check {k} failed for {cls}")
        if not (e.get("method_count_rec") == e.get("method_count_stock") and e.get("method_count_rec")):
            problems.append(f"method count mismatch {cls}")
    if problems:
        print("FAIL", len(problems), problems[:10])
        return 1
    print(f"PASS manifest/hash/markers/IL checks: {len(manifest['overrides'])} overrides")
    if args.baseline and args.compile_script:
        base = pathlib.Path(args.baseline).resolve()
        with tempfile.TemporaryDirectory(prefix="a28_verify_") as td:
            td = pathlib.Path(td)
            tree = td / "tree"
            shutil.copytree(base, tree)
            for o in manifest["overrides"]:
                dst = tree / pathlib.Path(o["file"])
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(repo / o["override_path"], dst)
            out_json = td / "compile.json"
            log = td / "compile.log"
            cmd = [sys.executable, args.compile_script, "--src", str(tree), "--out", str(out_json),
                   "--log", str(log), "--plugins", args.plugins, "--aux", args.aux,
                   "--extra-ref", args.unsafe]
            subprocess.run(cmd, check=True)
            comp = json.loads(out_json.read_text(encoding="utf-8"))
            exp = json.loads((repo / "taming/tam02/agent-28/verification.json").read_text(encoding="utf-8"))["overlay_compile"]
            per = {pathlib.Path(k.replace("\\", "/")).as_posix(): v["total"] for k, v in comp["per_file"].items()}
            bad = [o["file"] for o in manifest["overrides"] if per.get(o["file"], 0) != 0]
            if comp["errors"] != exp["errors"] or comp["files_with_errors"] != exp["files_with_errors"] or bad:
                print("FAIL compile", comp["errors"], comp["files_with_errors"], bad[:5])
                return 1
            print(f"PASS overlay compile: files={comp['file_count']} refs={comp['ref_count']} errors={comp['errors']} files_with_errors={comp['files_with_errors']} slice_errors=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
