#!/usr/bin/env python3
"""agent-20 tam02 verifier: end-to-end verification of the owner's final
deliverable branch against the canonical 17031-error baseline (newpass7).

Checks, in order:
  A. manifest sha256/status/marker/tree consistency (verify_manifest20.py)
  B. reconstructed deliverable tree = raw baseline + overrides/ + wip_partial/
     from the branch; compile with the shared Roslyn harness; compare per-file
     errors and markers against manifest statuses
  C. override-only tree = raw baseline + overrides/ only; compile; report any
     errors in override files (self-consistency of the "zero-error" set)
  D. provenance stats: how many override/wip files are actually byte-identical
     to the raw baseline (should be 0 in a corrected manifest)

Usage:
  python verify_final20.py --branch origin/agent-59/tam02 ^
      --raw C:\taming\newpass7 --work C:\taming\final20 ^
      --out C:\taming\final20_report.json
"""
import argparse, hashlib, json, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREFIX = "taming/overrides/Assets/Scripts/Assembly-CSharp/"
WPREFIX = "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/"
REPO = Path(r"C:\dgps4-a20\repo")


def git(args, binary=False):
    return subprocess.run(["git"] + args, cwd=str(REPO), capture_output=True,
                          text=not binary, encoding=None if binary else "utf-8",
                          errors=None if binary else "replace")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def marker_counts(txt):
    return txt.count("//IL_") + txt.count("NoteDecompilerIssue") + txt.count("Method not found @")


def branch_cs(prefix, branch):
    r = git(["ls-tree", "-r", "--name-only", branch, prefix.rstrip("/")])
    return [x[len(prefix):] for x in r.stdout.splitlines()
            if x.startswith(prefix) and x.endswith(".cs")]


def overlay(work, raw, branch, prefix, rels):
    for rel in rels:
        b = git(["show", f"{branch}:{prefix}{rel}"], binary=True).stdout
        dst = work / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b)


def compile_tree(compile_script, src, out_prefix, plugins, aux):
    out_json = Path(str(out_prefix) + ".json")
    out_log = Path(str(out_prefix) + "_csc.log")
    cmd = [sys.executable, compile_script, "--src", str(src), "--out", str(out_json),
           "--log", str(out_log), "--plugins", plugins, "--aux", aux]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if not out_json.exists():
        raise SystemExit(f"compile failed without json: {p.stdout}\n{p.stderr}")
    return json.loads(out_json.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--branch", default="origin/agent-59/tam02")
    ap.add_argument("--manifest", default="taming/tam02/evidence/manifest.json")
    ap.add_argument("--raw", default=r"C:\taming\newpass7")
    ap.add_argument("--work", default=r"C:\taming\final20")
    ap.add_argument("--out", required=True)
    ap.add_argument("--compile-script", default=r"C:\taming\tools\compile_acs.py")
    ap.add_argument("--plugins", default=r"C:\taming\export\extracted\taming\ExportedProject\Assets\Plugins")
    ap.add_argument("--aux", default=r"C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies")
    args = ap.parse_args()

    raw = Path(args.raw).resolve()
    work = Path(args.work).resolve()
    raw_files = {p.relative_to(raw).as_posix(): sha(p.read_bytes()) for p in raw.rglob("*.cs")}

    report = {"branch": args.branch,
              "branch_tip": git(["rev-parse", args.branch]).stdout.strip(),
              "raw": str(raw), "raw_file_count": len(raw_files)}

    # A. manifest check
    chk_out = Path(str(args.out) + ".manifest_check.json")
    vm = HERE / "verify_manifest20.py"
    if not vm.exists():
        vm = Path(r"C:\taming\tools\verify_manifest20.py")
    p = subprocess.run([sys.executable, str(vm), "--branch", args.branch, "--manifest",
                        args.manifest, "--baseline", str(raw), "--out", str(chk_out)],
                       capture_output=True, text=True)
    if chk_out.exists():
        report["manifest_check"] = json.loads(chk_out.read_text(encoding="utf-8"))
    else:
        report["manifest_check"] = {"error": p.stdout + p.stderr}

    # manifest data from branch
    mr = git(["show", f"{args.branch}:{args.manifest}"])
    manifest = json.loads(mr.stdout) if mr.returncode == 0 else {"files": []}
    rows = {r["path"]: r for r in manifest.get("files", [])}

    # provenance stats vs raw
    ov = branch_cs(PREFIX, args.branch)
    wip = branch_cs(WPREFIX, args.branch)
    ov_same = []
    wip_same = []
    ov_blob = {}
    wip_blob = {}
    for rel in ov:
        b = git(["show", f"{args.branch}:{PREFIX}{rel}"], binary=True).stdout
        h = sha(b)
        ov_blob[rel] = h
        if raw_files.get(rel) == h:
            ov_same.append(rel)
    for rel in wip:
        b = git(["show", f"{args.branch}:{WPREFIX}{rel}"], binary=True).stdout
        h = sha(b)
        wip_blob[rel] = h
        if raw_files.get(rel) == h:
            wip_same.append(rel)
    report["provenance"] = {
        "override_files": len(ov), "override_identical_to_raw": len(ov_same),
        "override_identical_examples": ov_same[:15],
        "wip_files": len(wip), "wip_identical_to_raw": len(wip_same),
        "wip_identical_examples": wip_same[:15],
        "genuinely_modified_vs_raw": len([r for r in ov if r not in ov_same]) +
                                     len([r for r in wip if r not in wip_same]),
    }

    # B. integrated deliverable tree
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(raw, work)
    overlay(work, raw, args.branch, PREFIX, ov)
    overlay(work, raw, args.branch, WPREFIX, wip)
    comp = compile_tree(args.compile_script, work, Path(str(args.out) + ".integrated"),
                        args.plugins, args.aux)
    per_file = {k.replace("\\", "/"): v for k, v in comp["per_file"].items()}
    zero_error = comp["file_count"] - len(per_file)
    expect_zero_mismatch = []
    marker_mismatch = []
    for rel, r in rows.items():
        e = per_file.get(rel, {}).get("total", 0) if isinstance(per_file.get(rel), dict) else int(per_file.get(rel, 0) or 0)
        want_e = r["errors"]
        if e != want_e:
            expect_zero_mismatch.append({"path": rel, "manifest_errors": want_e, "compile_errors": e,
                                         "status": r["status"], "codes": per_file.get(rel, {}).get("codes")})
        if rel in ov or rel in wip:
            txt = (work / rel).read_text(encoding="utf-8", errors="replace")
            mk = marker_counts(txt)
            if mk != r.get("markers"):
                marker_mismatch.append({"path": rel, "manifest_markers": r.get("markers"), "actual": mk})
    override_errors = sorted(
        ({"path": rel, "errors": v["total"], "codes": v["codes"]}
         for rel, v in per_file.items() if rel in ov),
        key=lambda x: -x["errors"])
    report["integrated_compile"] = {
        "errors": comp["errors"], "files_with_errors": comp["files_with_errors"],
        "files_zero_error": zero_error, "ref_count": comp["ref_count"],
        "per_file_mismatches_vs_manifest": expect_zero_mismatch[:30],
        "per_file_mismatch_count": len(expect_zero_mismatch),
        "marker_mismatches_vs_manifest": marker_mismatch[:30],
        "marker_mismatch_count": len(marker_mismatch),
        "override_files_with_errors": override_errors,
        "zero_error_override_files": len([r for r in ov if r not in per_file]),
        "zero_error_wip_files": len([r for r in wip if r not in per_file]),
    }

    # C. override-only tree (self-consistency of zero-error override set)
    work2 = Path(str(work) + "_ovonly")
    if work2.exists():
        shutil.rmtree(work2)
    shutil.copytree(raw, work2)
    overlay(work2, raw, args.branch, PREFIX, ov)
    comp2 = compile_tree(args.compile_script, work2, Path(str(args.out) + ".ovonly"),
                         args.plugins, args.aux)
    per2 = {k.replace("\\", "/"): v for k, v in comp2["per_file"].items()}
    report["override_only_compile"] = {
        "errors": comp2["errors"], "files_with_errors": comp2["files_with_errors"],
        "files_zero_error": comp2["file_count"] - len(per2),
        "override_files_with_errors": sorted(
            ({"path": rel, "errors": v["total"], "codes": v["codes"]}
             for rel, v in per2.items() if rel in ov), key=lambda x: -x["errors"]),
    }

    # overall verdict
    issues = []
    if report["manifest_check"].get("issues"):
        issues.append(f"manifest_check: {len(report['manifest_check']['issues'])} issues")
    if expect_zero_mismatch:
        issues.append(f"integrated: {len(expect_zero_mismatch)} per-file mismatches vs manifest")
    if marker_mismatch:
        issues.append(f"integrated: {len(marker_mismatch)} marker mismatches vs manifest")
    if override_errors:
        issues.append(f"integrated: {len(override_errors)} override files have compile errors")
    if report["override_only_compile"]["override_files_with_errors"]:
        issues.append("override-only: %d override files have compile errors" %
                      len(report["override_only_compile"]["override_files_with_errors"]))
    if report["provenance"]["override_identical_to_raw"] or report["provenance"]["wip_identical_to_raw"]:
        issues.append("provenance: %d override + %d wip files byte-identical to raw" %
                      (report["provenance"]["override_identical_to_raw"],
                       report["provenance"]["wip_identical_to_raw"]))
    report["verdict"] = "PASS" if not issues else "ISSUES"
    report["issues"] = issues

    Path(args.out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("branch_tip", "verdict", "issues", "provenance")}, indent=1))
    print("integrated:", {k: report["integrated_compile"][k] for k in
                          ("errors", "files_with_errors", "files_zero_error", "per_file_mismatch_count",
                           "marker_mismatch_count")})
    print("override_only:", {k: report["override_only_compile"][k] for k in
                             ("errors", "files_with_errors", "files_zero_error")})


if __name__ == "__main__":
    main()
