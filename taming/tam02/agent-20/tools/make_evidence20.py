#!/usr/bin/env python3
"""Collect agent-20 tam02 verification evidence JSON files into the repo."""
import hashlib, json, os, subprocess
from pathlib import Path

REPO = Path(r"C:\dgps4-a20\repo")
EV = REPO / "taming" / "tam02" / "agent-20" / "evidence"
EV.mkdir(parents=True, exist_ok=True)
N7 = Path(r"C:\taming\newpass7")
R20 = Path(r"C:\taming\raw20")
TMP = Path(r"C:\taming")


def git(args):
    return subprocess.run(["git", "-C", str(REPO)] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def wjson(name, obj):
    (EV / name).write_text(json.dumps(obj, indent=1), encoding="utf-8")
    print(name, (EV / name).stat().st_size)


# --- snapshot ---
branches = []
for line in git(["for-each-ref", "--format=%(refname:short)|%(objectname)|%(creatordate:iso)", "refs/remotes/origin"]).splitlines():
    ref, sha, date = line.split("|")
    if ref == "origin/agent-59/tam02" or (ref.endswith("/help-tam02") and "agent-" in ref):
        branches.append({"ref": ref, "sha": sha, "date": date})

mr = json.loads((TMP / "merged20wip_report.json").read_text(encoding="utf-8"))
mc = json.loads((TMP / "merged20wip_compile.json").read_text(encoding="utf-8"))
au = json.loads((TMP / "audit20_report.json").read_text(encoding="utf-8"))
prov = mr["provenance"]
pf = {k.replace("\\", "/"): v for k, v in mc["per_file"].items()}
ov_errors = {k: v for k, v in pf.items() if k in prov}
markers = []
for rel, cnt in sorted(mr["markers"].items()):
    if cnt["IL_"] + cnt["NoteDecompilerIssue"] + cnt["MethodNotFound"] > 0:
        markers.append({"path": rel, "provenance": prov[rel], **cnt})
snapshot = {
    "generated_at_utc": "2026-12-30T16:14Z",
    "owner_tip": git(["rev-parse", "origin/agent-59/tam02"]).strip(),
    "owner_tip_subject": git(["log", "-1", "--format=%s", "origin/agent-59/tam02"]).strip(),
    "branches": branches,
    "merged_tree": {
        "provenance_counts": {b: sum(1 for v in prov.values() if v == b) for b in sorted(set(prov.values()))},
        "override_files": len(prov),
        "conflicts_total": len(mr["conflicts"]),
        "conflicts_different": [c for c in mr["conflicts"] if c["different"]],
        "marker_override_files": len(markers),
    },
    "merged_compile_168ref": {
        "errors": mc["errors"], "files_with_errors": mc["files_with_errors"],
        "files_zero_error": mc["file_count"] - len(pf),
        "ref_count": mc["ref_count"], "error_codes": mc["error_codes"],
        "override_files_with_errors": ov_errors,
        "zero_error_overrides": len(prov) - len([k for k in ov_errors if k in prov]),
    },
    "audit20": {
        "files": au["files"], "flagged": au["flagged"], "parse_error_files": 0,
        "gutted_files": sorted(r["path"] for r in au["results"] if r["gutted"]),
        "missing_member_files": sorted(r["path"] for r in au["results"] if r["missingMembers"]),
        "missing_type_files": sorted(r["path"] for r in au["results"] if r["missingTypes"]),
        "dummy_class_or_notimplemented_in_markers": 0,
    },
}
wjson("snapshot_1612.json", snapshot)

# --- audit flagged detail (without pairs) ---
flagged = []
for r in au["results"]:
    if r["gutted"] or r["missingMembers"] or r["missingTypes"] or r["extraTypes"] or r["parseErrors"]:
        flagged.append({
            "path": r["path"],
            "parseErrors": r["parseErrors"],
            "gutted": r["gutted"],
            "missingMembers": r["missingMembers"],
            "missingTypes": r["missingTypes"],
            "extraTypes": r["extraTypes"],
            "stubCount": r.get("stubCount", 0),
        })
wjson("audit_flagged.json", {"files": au["files"], "flagged": au["flagged"],
                              "note": "missingTypes are mostly C# compiler-generated iterator state machines (display classes) omitted when helpers rewrote iterator bodies; missing ctors are implicit default ctors. gutted = override body weight<=2 vs reference weight>=8.",
                              "results": flagged})

# --- marker overrides ---
wjson("marker_overrides.json", {"count": len(markers), "definition": "IL_ = '//IL_' lines; NDI = Cpp2ILHelpers.NoteDecompilerIssue; MNF = 'Method not found @'",
                                "files": markers})

# --- cp3 manifest + final check ---
cp3 = json.loads((TMP / "final20_cp3_report.json").read_text(encoding="utf-8"))
wjson("final_check_cp3.json", cp3)

# --- owner manifest baseline analysis ---
owner_manifest = json.loads(Path(os.path.expandvars(r"%TEMP%\opencode\owner_manifest.json")).read_text(encoding="utf-8"))
rows = owner_manifest["files"]
def sha_file(root, rel):
    return hashlib.sha256((root / rel).read_bytes()).hexdigest()
mislabeled_zero = []
raw_mismatch_n7 = []
wip_untouched = []
genuine_zero = []
genuine_wip = []
for r in rows:
    rel = r["path"]
    hn = sha_file(N7, rel); hr = sha_file(R20, rel)
    if r["sha256_raw"] != hn:
        raw_mismatch_n7.append(rel)
    if r["sha256_repaired"] == hn:
        if r["errors"] == 0 and r["changed"]:
            mislabeled_zero.append({"path": rel, "manifest_status": r["status"]})
        elif r["errors"] > 0 and r["changed"]:
            wip_untouched.append(rel)
    elif r["changed"]:
        if r["errors"] == 0:
            genuine_zero.append({"path": rel, "status": r["status"], "manifest_markers": r["markers"]})
        else:
            genuine_wip.append(rel)
analysis = {
    "baseline_used_for_compile_and_error_counts": "C:\\taming\\newpass7 (scripts artifact 18248389564, 388 files, 17031 errors / 282 files with errors)",
    "tree_matching_manifest_sha256_raw_for_196_rows": "C:\\taming\\raw20 = export artifact extracted ExportedProject\\Assets\\Scripts\\Assembly-CSharp",
    "raw_mismatch_rows_count": len(raw_mismatch_n7),
    "manifest_override_files": sum(1 for r in rows if r["errors"] == 0),
    "manifest_changed_rows": sum(1 for r in rows if r["changed"]),
    "overrides_identical_to_newpass7_total": sum(1 for r in rows if r["errors"] == 0 and r["sha256_repaired"] == sha_file(N7, r["path"])),
    "overrides_identical_to_newpass7_but_manifest_changed": len(mislabeled_zero),
    "overrides_genuinely_different_from_newpass7": sum(1 for r in rows if r["errors"] == 0 and r["sha256_repaired"] != sha_file(N7, r["path"])),
    "wip_partial_identical_to_newpass7": len(wip_untouched),
    "mislabeled_repaired_zero_error_but_identical_to_baseline": mislabeled_zero,
    "genuine_zero_error_repairs_vs_newpass7": genuine_zero,
    "genuine_zero_error_repairs_count": len(genuine_zero),
    "genuine_zero_error_clean_count": sum(1 for x in genuine_zero if "clean" in x["status"]),
    "genuine_zero_error_with_markers_count": sum(1 for x in genuine_zero if "with_markers" in x["status"]),
    "genuine_wip_changes_count": len(genuine_wip),
    "genuine_modified_files_total_vs_newpass7": len(genuine_zero) + len(genuine_wip),
    "wip_untouched_examples": wip_untouched[:15],
    "wip_untouched_count": len(wip_untouched),
    "raw_mismatch_rows": raw_mismatch_n7,
}
wjson("owner_manifest_baseline_analysis.json", analysis)
print("done")
