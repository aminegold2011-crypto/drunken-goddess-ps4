#!/usr/bin/env python3
"""Independent CI-drift reproduction for tam04 overlay (agent-17 helper).

The owner overlay (agent-56/tam04 @ a794459) declares its baseline as
`scripts/taming/prepare_project.py @ CI repo main 8a37e22`.  Current CI main
(4fcdb10) additionally drops the zero-byte generated file
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`.
This script reproduces the consequences on a real fresh 4fcdb10-prepared
project, captures the exact CI validator / owner verifier outputs, and
simulates the minimal remediation (not copying the 278-byte PIMPL .meta).

Usage:
  audit_ci_drift.py --ci-repo C:\\taming\\ci-repo
                    --prepared-4fcdb10 C:\\taming\\U17_4fcdb10_prepared
                    --overlay C:\\taming\\w56\\taming\\project
                    --owner-verify C:\\taming\\w56\\taming\\tam04\\verify_project.py
                    --work-dir C:\\taming\\agent17\\ci_drift_work
                    --json-out ci_drift_evidence.json --md-out ci_drift_evidence.md
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

PIMPL_CS = "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs"
PIMPL_META = PIMPL_CS + ".meta"
EXPECTED_CI_REV = "4fcdb10"
EXPECTED_CI_FULL = "4fcdb108046176bd626e7ed0981ce727f546e13f"
EXPECTED_WORKFLOW_DEFAULT_RUN = "52746669712"
CURRENT_EXPORT_RUN = "52768422933"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None, timeout=900):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    return {"cmd": cmd, "rc": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr}


def load_json(path):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    return None


def walk(root):
    out = []
    for d, _, fs in os.walk(root):
        for f in fs:
            out.append(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/"))
    return sorted(out)


def compact_validate(doc):
    if not isinstance(doc, dict):
        return doc
    counts = dict(doc.get("counts") or {})
    for key in ("dummy_shader_files", "hard_marker_files"):
        if isinstance(counts.get(key), list):
            counts[key] = {"len": len(counts[key]), "items": counts[key]}
    return {"errors": doc.get("errors"), "warnings": doc.get("warnings"),
            "counts": counts, "project": doc.get("project")}


def compact_owner(doc):
    if not isinstance(doc, dict):
        return doc
    return {"ok": doc.get("ok"), "failures": doc.get("failures"),
            "checks_total": len(doc.get("checks") or []),
            "stats": doc.get("stats")}


def failure_names(doc):
    if not isinstance(doc, dict):
        return None
    out = []
    for f in doc.get("failures") or []:
        if isinstance(f, str):
            out.append(f.split(":", 1)[0].strip())
        elif isinstance(f, dict):
            out.append(f.get("check"))
    return out


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser()
    p.add_argument("--ci-repo", required=True)
    p.add_argument("--prepared-4fcdb10", required=True)
    p.add_argument("--overlay", required=True)
    p.add_argument("--owner-verify", required=True)
    p.add_argument("--work-dir", required=True)
    p.add_argument("--json-out", required=True)
    p.add_argument("--md-out", required=True)
    args = p.parse_args(argv)

    work = os.path.abspath(args.work_dir)
    if "agent17" not in work.replace("\\", "/"):
        raise SystemExit("refusing work dir outside agent17 scratch: " + work)
    os.makedirs(work, exist_ok=True)
    artifacts = os.path.join(work, "artifacts")
    os.makedirs(artifacts, exist_ok=True)
    overlaid = os.path.join(work, "overlaid")
    if os.path.isdir(overlaid):
        shutil.rmtree(overlaid)

    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:3000]})

    # --- CI repo identity -------------------------------------------------
    ci_validate = os.path.join(args.ci_repo, "scripts", "taming", "validate_taming_project.py")
    ci_apply = os.path.join(args.ci_repo, "scripts", "taming", "apply_taming_overlay.py")
    r = run(["git", "-C", args.ci_repo, "rev-parse", "HEAD"])
    ci_full = r["stdout"].strip()
    r2 = run(["git", "-C", args.ci_repo, "log", "-1", "--oneline"])
    check("ci.rev_is_4fcdb10", ci_full == EXPECTED_CI_FULL, "%s %s" % (ci_full, r2["stdout"].strip()))
    r3 = run(["git", "-C", args.ci_repo, "log", "-1", "--format=%s", "--",
              "scripts/taming/prepare_project.py"])
    check("ci.prepare_commit_subject_mentions_pimpl",
          "_PrivateImplementationDetails_" in r3["stdout"], r3["stdout"].strip())

    # --- prepared baseline facts (4fcdb10) --------------------------------
    prepared = os.path.abspath(args.prepared_4fcdb10)
    pfiles = walk(prepared)
    pcs = [f for f in pfiles if f.endswith(".cs")]
    pmeta = [f for f in pfiles if f.endswith(".cs.meta")]
    pmissing = [c for c in pcs if c + ".meta" not in set(pfiles)]
    check("prepared.file_count", len(pfiles) == 7190, len(pfiles))
    check("prepared.cs_count", len(pcs) == 396, len(pcs))
    check("prepared.pimpl_cs_absent", PIMPL_CS not in set(pfiles))
    check("prepared.pimpl_meta_absent", PIMPL_META not in set(pfiles))
    check("prepared.missing_cs_meta_67", len(pmissing) == 67, len(pmissing))
    acs = sum(1 for c in pcs if c.startswith("Assets/Scripts/Assembly-CSharp/"))
    fp = sum(1 for c in pcs if c.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"))
    ed = sum(1 for c in pcs if c.startswith("Assets/Editor/"))
    check("prepared.cs_split_386_9_1", (acs, fp, ed) == (386, 9, 1), (acs, fp, ed))

    # --- baseline validator on 4fcdb10 prepared (no overlay) --------------
    v_prep_json = os.path.join(artifacts, "validate_prepared_4fcdb10.json")
    r_prep = run([sys.executable, ci_validate, prepared, "--json-out", v_prep_json])
    v_prep = compact_validate(load_json(v_prep_json))
    check("baseline_validate.rc", r_prep["rc"] != 0, r_prep["rc"])
    check("baseline_validate.error_is_upstream_hard_markers",
          isinstance(v_prep, dict) and len(v_prep["errors"]) == 1
          and "unrecovered IL markers" in v_prep["errors"][0],
          v_prep.get("errors") if isinstance(v_prep, dict) else r_prep["stderr"])

    # --- apply owner overlay with 4fcdb10 applier -------------------------
    shutil.copytree(prepared, overlaid)
    apply_json = os.path.join(artifacts, "apply_4fcdb10.json")
    r_apply = run([sys.executable, ci_apply, os.path.abspath(args.overlay), overlaid,
                   "--manifest", apply_json])
    apply_doc = load_json(apply_json)
    check("apply4fcdb10.rc", r_apply["rc"] == 0, r_apply["stderr"] or r_apply["stdout"][-500:])
    check("apply4fcdb10.copied_96_files",
          isinstance(apply_doc, dict) and apply_doc.get("files") == 96
          and apply_doc.get("total_bytes") == 927819
          and len(apply_doc.get("applied") or []) == 96,
          {"files": apply_doc.get("files"), "total_bytes": apply_doc.get("total_bytes"),
           "applied_len": len(apply_doc.get("applied") or [])}
          if isinstance(apply_doc, dict) else None)
    pimpl_dst = os.path.join(overlaid, *PIMPL_META.split("/"))
    check("apply4fcdb10.orphan_meta_created", os.path.isfile(pimpl_dst), pimpl_dst)
    orphan_sha = sha256_file(pimpl_dst) if os.path.isfile(pimpl_dst) else None
    orphan_bytes = os.path.getsize(pimpl_dst) if os.path.isfile(pimpl_dst) else None
    check("apply4fcdb10.orphan_meta_278B_sha",
          (orphan_bytes, orphan_sha) ==
          (278, "14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4"),
          (orphan_bytes, orphan_sha))

    # --- validator on overlaid 4fcdb10 tree -------------------------------
    v_after_json = os.path.join(artifacts, "validate_overlaid_4fcdb10.json")
    r_after = run([sys.executable, ci_validate, overlaid, "--json-out", v_after_json])
    v_after = compact_validate(load_json(v_after_json))
    orphan_msg = "duplicate exported file must be dropped: " + PIMPL_META
    check("overlaid_validate.rc_fails", r_after["rc"] != 0, r_after["rc"])
    check("overlaid_validate.has_orphan_meta_error",
          isinstance(v_after, dict) and orphan_msg in v_after["errors"],
          v_after.get("errors") if isinstance(v_after, dict) else r_after["stderr"])
    check("overlaid_validate.error_count_2",
          isinstance(v_after, dict) and len(v_after["errors"]) == 2,
          len(v_after["errors"]) if isinstance(v_after, dict) else None)
    check("overlaid_validate.missing_cs_meta_0",
          isinstance(v_after, dict)
          and isinstance(v_after["counts"].get("missing_cs_meta"), list)
          and len(v_after["counts"]["missing_cs_meta"]) == 0,
          v_after.get("counts", {}).get("missing_cs_meta") if isinstance(v_after, dict) else None)

    # --- owner verifier on overlaid 4fcdb10 tree --------------------------
    ov_after_json = os.path.join(artifacts, "owner_verify_overlaid_4fcdb10.json")
    r_ov_after = run([sys.executable, os.path.abspath(args.owner_verify), overlaid,
                      "--overlay", os.path.abspath(args.overlay),
                      "--json-out", ov_after_json])
    ov_after = compact_owner(load_json(ov_after_json))
    check("owner_verify_4fcdb10.fails", r_ov_after["rc"] != 0,
          "rc=%d failures=%s" % (r_ov_after["rc"],
                                 failure_names(ov_after)
                                 if isinstance(ov_after, dict) else r_ov_after["stderr"][-400:]))
    check("owner_verify_4fcdb10.failure_is_zero_byte_check",
          isinstance(ov_after, dict) and ov_after.get("ok") is False
          and "scripts.zero_byte_has_meta" in (failure_names(ov_after) or []),
          ov_after.get("failures") if isinstance(ov_after, dict) else None)

    # --- simulate fixed 95-file overlay (do not copy PIMPL .meta) ---------
    if os.path.isfile(pimpl_dst):
        os.remove(pimpl_dst)
    v_fixed_json = os.path.join(artifacts, "validate_fixed95_4fcdb10.json")
    r_fixed = run([sys.executable, ci_validate, overlaid, "--json-out", v_fixed_json])
    v_fixed = compact_validate(load_json(v_fixed_json))
    check("fixed95_validate.rc_still_fails_on_upstream", r_fixed["rc"] != 0, r_fixed["rc"])
    check("fixed95_validate.only_upstream_hard_marker_error",
          isinstance(v_fixed, dict) and v_fixed["errors"] ==
          (v_prep.get("errors") if isinstance(v_prep, dict) else None),
          v_fixed.get("errors") if isinstance(v_fixed, dict) else None)
    check("fixed95_validate.missing_cs_meta_0_and_no_zero_byte_warning",
          isinstance(v_fixed, dict)
          and isinstance(v_fixed["counts"].get("missing_cs_meta"), list)
          and len(v_fixed["counts"]["missing_cs_meta"]) == 0
          and isinstance(v_fixed["counts"].get("zero_byte_cs"), list)
          and len(v_fixed["counts"]["zero_byte_cs"]) == 0,
          {"missing": v_fixed.get("counts", {}).get("missing_cs_meta"),
           "zero_byte": v_fixed.get("counts", {}).get("zero_byte_cs")}
          if isinstance(v_fixed, dict) else None)
    ov_fixed_json = os.path.join(artifacts, "owner_verify_fixed95_4fcdb10.json")
    r_ov_fixed = run([sys.executable, os.path.abspath(args.owner_verify), overlaid,
                      "--overlay", os.path.abspath(args.overlay),
                      "--json-out", ov_fixed_json])
    ov_fixed = compact_owner(load_json(ov_fixed_json))

    # --- overlay manifest + workflow evidence -----------------------------
    manifest = load_json(os.path.join(os.path.abspath(args.overlay), "manifest.json"))
    mentry = None
    if isinstance(manifest, dict):
        for f in manifest.get("files", []):
            if f.get("path") == PIMPL_META:
                mentry = f
    baseline = manifest.get("baseline", {}) if isinstance(manifest, dict) else {}
    check("manifest.declares_prepare_8a37e22",
          "8a37e22" in json.dumps(baseline), baseline.get("prepared_with"))
    check("manifest.includes_pimpl_meta_entry",
          mentry is not None and mentry.get("action") == "add"
          and mentry.get("bytes") == 278
          and mentry.get("sha256") == orphan_sha,
          mentry)
    workflow_path = os.path.join(args.ci_repo, ".github", "workflows", "taming-ios.yml")
    workflow_hits = {}
    if os.path.isfile(workflow_path):
        wl = open(workflow_path, encoding="utf-8").read().split("\n")
        for i, line in enumerate(wl, 1):
            if "EXPORT_RUN_ID" in line or "export_run_id" in line or "OVERLAY_REVISION" in line \
                    or "OVERLAY_DIR" in line:
                workflow_hits[i] = line.strip()
    check("workflow.default_run_id_stale",
          any(("default: \"%s\"" % EXPECTED_WORKFLOW_DEFAULT_RUN) in v
              or ("|| '%s'" % EXPECTED_WORKFLOW_DEFAULT_RUN) in v
              for v in workflow_hits.values()),
          {k: v for k, v in workflow_hits.items()
           if EXPECTED_WORKFLOW_DEFAULT_RUN in v or "export_run_id" in v})
    check("workflow.current_export_run_absent",
          not any(CURRENT_EXPORT_RUN in v for v in workflow_hits.values()),
          "run %s not referenced in taming-ios.yml" % CURRENT_EXPORT_RUN)

    failures = [c for c in checks if not c["ok"]]
    result = {
        "ok": not failures,
        "ci_repo": args.ci_repo,
        "ci_rev": ci_full,
        "ci_head_subject": r2["stdout"].strip(),
        "overlay": os.path.abspath(args.overlay),
        "prepared_4fcdb10": prepared,
        "checks_total": len(checks),
        "failures": failures,
        "checks": checks,
        "details": {
            "prepared": {"files": len(pfiles), "cs": len(pcs), "cs_meta": len(pmeta),
                         "missing_cs_meta": len(pmissing),
                         "split": {"Assembly-CSharp": acs, "firstpass": fp, "Editor": ed}},
            "apply": {"rc": r_apply["rc"], "stdout_tail": r_apply["stdout"][-600:],
                      "stderr": r_apply["stderr"][-600:],
                      "manifest_summary": {
                          "files": apply_doc.get("files"),
                          "total_bytes": apply_doc.get("total_bytes"),
                          "applied_len": len(apply_doc.get("applied") or []),
                          "applied_pimpl_meta": [
                              a for a in (apply_doc.get("applied") or [])
                              if a.get("path") == PIMPL_META],
                      } if isinstance(apply_doc, dict) else None},
            "validate_prepared": {"rc": r_prep["rc"], "parsed": v_prep,
                                  "stdout_tail": r_prep["stdout"][-600:]},
            "validate_overlaid": {"rc": r_after["rc"], "parsed": v_after,
                                  "stdout_tail": r_after["stdout"][-800:]},
            "owner_verify_overlaid": {"rc": r_ov_after["rc"], "parsed": ov_after,
                                      "stdout_tail": r_ov_after["stdout"][-600:]},
            "validate_fixed95_simulated": {"rc": r_fixed["rc"], "parsed": v_fixed,
                                           "stdout_tail": r_fixed["stdout"][-600:]},
            "owner_verify_fixed95_simulated": {"rc": r_ov_fixed["rc"], "parsed": ov_fixed,
                                               "stdout_tail": r_ov_fixed["stdout"][-600:]},
            "pimpl_meta": {"path": PIMPL_META, "bytes": orphan_bytes, "sha256": orphan_sha,
                           "manifest_entry": mentry},
            "workflow_taming_ios_hits": workflow_hits,
        },
    }
    with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    md = []
    md.append("# tam04 CI-drift reproduction (agent-17 helper)")
    md.append("")
    md.append("- overall: **%s** (%d checks, %d failures)" % (
        "PASS" if result["ok"] else "FAIL", len(checks), len(failures)))
    md.append("- CI repo commit: `%s` (%s)" % (ci_full, result["ci_head_subject"]))
    md.append("- prepared baseline: %d files, %d .cs (%d ACS + %d firstpass + %d Editor), "
              "%d missing .cs.meta" % (len(pfiles), len(pcs), acs, fp, ed, len(pmissing)))
    md.append("- overlay applied on 4fcdb10-prepared tree: 96 files / 927,819 B -> creates "
              "orphan `%s` (278 B sha256 `%s`)" % (PIMPL_META, orphan_sha))
    md.append("")
    if failures:
        md.append("## Failed expectations")
        for f in failures:
            md.append("- **%s**: %s" % (f["check"], f["detail"]))
        md.append("")
    md.append("## Validator / verifier return codes")
    md.append("")
    md.append("| step | rc | errors / failures | warnings |")
    md.append("|---|---|---|---|")
    def ev(v):
        if isinstance(v, dict):
            return "%d errors: %s" % (len(v.get("errors") or []), " | ".join(v.get("errors") or []))
        return str(v)
    md.append("| validate prepared 4fcdb10 | %d | %s | %s |" % (
        r_prep["rc"], ev(v_prep),
        len(v_prep.get("warnings") or []) if isinstance(v_prep, dict) else "?"))
    md.append("| validate overlaid 4fcdb10 (96 files) | %d | %s | %s |" % (
        r_after["rc"], ev(v_after),
        len(v_after.get("warnings") or []) if isinstance(v_after, dict) else "?"))
    md.append("| validate overlaid minus orphan meta (simulated 95) | %d | %s | %s |" % (
        r_fixed["rc"], ev(v_fixed),
        len(v_fixed.get("warnings") or []) if isinstance(v_fixed, dict) else "?"))
    md.append("")
    for name, res in (("owner verify (96-file overlay on 4fcdb10)", ov_after),
                      ("owner verify (95-file simulation on 4fcdb10)", ov_fixed)):
        if isinstance(res, dict):
            md.append("- %s: ok=%s failures=%s" % (
                name, res.get("ok"),
                json.dumps(res.get("failures"), ensure_ascii=False)))
        else:
            md.append("- %s: no JSON result" % name)
    md.append("")
    md.append("## Workflow drift")
    for lineno, line in sorted(workflow_hits.items()):
        md.append("- `taming-ios.yml:%d`: `%s`" % (lineno, line))
    md.append("")
    with open(args.md_out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(md) + "\n")

    for f in failures:
        print("FAIL: %s :: %s" % (f["check"], f["detail"]))
    print("audit_ci_drift: %s (%d checks, %d failures)" % (
        "PASS" if result["ok"] else "FAIL", len(checks), len(failures)))
    print("validate prepared rc=%d errors=%d warnings=%d" % (
        r_prep["rc"], len(v_prep.get("errors") or []), len(v_prep.get("warnings") or [])))
    print("validate overlaid rc=%d errors=%d warnings=%d" % (
        r_after["rc"], len(v_after.get("errors") or []), len(v_after.get("warnings") or [])))
    print("validate fixed95 rc=%d errors=%d warnings=%d" % (
        r_fixed["rc"], len(v_fixed.get("errors") or []), len(v_fixed.get("warnings") or [])))
    print("owner verify overlaid rc=%d ok=%s" % (
        r_ov_after["rc"], ov_after.get("ok") if isinstance(ov_after, dict) else None))
    print("owner verify fixed95 rc=%d ok=%s" % (
        r_ov_fixed["rc"], ov_fixed.get("ok") if isinstance(ov_fixed, dict) else None))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
