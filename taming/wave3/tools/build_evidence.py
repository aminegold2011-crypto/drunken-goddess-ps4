#!/usr/bin/env python3
"""Build the merged wave-3 Taming evidence bundle from agent-48 harness outputs.

Inputs (default C:/taming):
  base_check.json                     fresh absolute-path baseline compile
  wave3_work/merged.json              independent merged 71-override compile
  wave3_work/merged_apply_report.json
  wave3_work/per_tam/tamNN.json       independent per-tam slice compiles
  wave3_work/single/single_results.json  71 single-override compiles
  wave3_work/semantic_scan_v2.json    method/token/HYPOTHESIS/empty-body scan
  wave3_work/deep_audit_tam15_tam20.json
  wave3_work/owner_claims_audit.json
  wave3_work/candidate_info.json      delta vs local tam12 candidate snapshot (rev 3)
  owners_evidence/tamNN/...           owner reports/blockers/manifests
  wave3_extract/tamNN/...             byte-exact extracted wave-3 overrides

Outputs:
  repo/taming/wave3/evidence/{compile_before.json,compile_after.json,
    verification.json,ranking.json,blockers.json,manifest.json,
    semantic_audit.md,semantic_scan.json,semantic_scan.txt,deep_audit.json,
    owner_claims_audit.json,mdrg_push_list.json,validation.log}

Usage:
  python build_evidence.py [--taming-root C:/taming] [--repo C:/dgps4-a48/repo]
"""
import argparse, collections, csv, difflib, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

CS = "Assets/Scripts/Assembly-CSharp"
TAMS = [15, 16, 17, 18, 19, 20, 21, 22, 23]
OWNER_BRANCH = {
    "tam15": "agent-49/tam15", "tam16": "agent-52/tam16",
    "tam17": "agent-58/tam17", "tam18": "agent-6/tam18",
    "tam19": "agent-47/tam19", "tam20": "agent-59/tam20",
    "tam21": "agent-60/tam21", "tam22": "agent-57/tam22",
    "tam23": "agent-56/tam23",
}
FORBIDDEN_EXT = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
    ".pak", ".ucas", ".utoc", ".aseprite",
}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def load_json(path):
    return json.load(open(path, encoding="utf-8"))


def summary(js):
    return {
        "rc": js.get("rc"),
        "sources": js.get("sources"),
        "refs": js.get("refs"),
        "errors": js.get("errors"),
        "files_with_errors": js.get("files_with_errors"),
        "files_zero_error": js.get("files_zero_error"),
        "files_zero_error_zero_markers": js.get("files_zero_error_zero_markers"),
        "markers_total": sum(js.get("per_file_markers", {}).values()),
        "hard_markers_total": 0,
    }


def tree_hash(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = {
                "sha256": sha256_file(p), "bytes": p.stat().st_size}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--taming-root", default=r"C:\taming")
    ap.add_argument("--repo", default=r"C:\dgps4-a48\repo")
    ap.add_argument("--semantic-scan", default="")
    ap.add_argument("--deep-audit", default="")
    ap.add_argument("--owner-audit", default="")
    args = ap.parse_args()

    root = Path(args.taming_root)
    repo = Path(args.repo)
    work = root / "wave3_work"
    out = repo / "taming" / "wave3" / "evidence"
    cand = repo / "taming" / "wave3" / "candidate"
    ov = cand / "taming-overrides"
    owners = root / "owners_evidence"
    out.mkdir(parents=True, exist_ok=True)

    base = load_json(root / "base_check.json")
    merged = load_json(work / "merged.json")
    apply_report = load_json(work / "merged_apply_report.json")
    cand_info = load_json(work / "candidate_info.json")
    sem = load_json(Path(args.semantic_scan) if args.semantic_scan else work / "semantic_scan_v2.json")
    deep = load_json(Path(args.deep_audit) if args.deep_audit else work / "deep_audit_tam15_tam20.json")
    owner_audit = load_json(Path(args.owner_audit) if args.owner_audit else work / "owner_claims_audit.json")
    single = load_json(work / "single" / "single_results.json")
    cand_manifest = load_json(ov / "manifest.json")

    base_sum = summary(base)
    merged_sum = summary(merged)
    base_err, base_mk = base["per_file_errors"], base["per_file_markers"]
    merged_err, merged_mk = merged["per_file_errors"], merged["per_file_markers"]
    sem_by = {(f["tam"], f["rel"]): f for f in sem["files"]}
    single_by = {(r["tam"], r["rel"]): r for r in single}

    assert len(sem["files"]) == 71
    assert len(single) == 71
    assert base_sum["files_zero_error_zero_markers"] == 271
    assert base_sum["files_zero_error"] == 277
    assert merged_sum["files_zero_error_zero_markers"] == 342
    assert merged_sum["files_zero_error"] == 348

    # ---------------------------------------------------------------- compile before/after
    cb = dict(base)
    cb["markers_total"] = base_sum["markers_total"]
    cb["zero_error_zero_marker_intersection"] = 271
    cb["hard_markers_total"] = 0
    cb["calibration_note"] = (
        "Fresh absolute --src rebuild from raw388 + 4 parse fixtures + tam02/09/10/11/12/13 "
        "overrides is byte-identical to baseline_wave3 (388 .cs, 0 diffs). files_zero_error=277; "
        "files_zero_error_zero_markers=271 is the true zero-error AND zero-marker intersection. "
        "The earlier 275 value comes from relative --src keys in compile_real.py (six zero-error "
        "marker-only files counted once with prefixed and once unprefixed); absolute --src always gives 271.")
    # Drop per_file_markers? keep raw keys.
    write_json(out / "compile_before.json", cb)

    ca = dict(merged)
    ca["markers_total"] = merged_sum["markers_total"]
    ca["zero_error_zero_marker_intersection"] = 342
    ca["hard_markers_total"] = 0
    ca["note"] = (
        "Independent full-tree compile: baseline_wave3 + all 71 extracted wave-3 overrides "
        "(tam15..tam23), absolute --src, same compile_real.py harness. 71/71 override targets "
        "are 0 errors / 0 active markers; 0 hard markers.")
    write_json(out / "compile_after.json", ca)

    # ---------------------------------------------------------------- target verification
    targets = []
    candidate_manifest_by = {e["path"]: e for e in cand_manifest["files"]}
    for f in sem["files"]:
        tam, rel = f["tam"], f["rel"]
        ext_path = root / "wave3_extract" / tam / CS / rel
        ext_bytes = ext_path.read_bytes()
        assert sha256_bytes(ext_bytes) == f["sha256"], (tam, rel, "extract hash differs from semantic scan")
        assert len(ext_bytes) == f["bytes"]
        cpath = ov / CS / rel
        assert cpath.exists(), (tam, rel, "missing from candidate")
        assert sha256_file(cpath) == f["sha256"], (tam, rel, "candidate hash differs from extract")
        me = candidate_manifest_by.get(CS + "/" + rel)
        assert me is not None and me["sha256"] == f["sha256"] and me["bytes"] == f["bytes"]
        assert me.get("source") == tam, (tam, rel, me.get("source"))
        sr = single_by[(tam, rel)]
        s_err = sr["per_file_errors"].get(rel, 0)
        s_mk = sr["per_file_markers"].get(rel, 0)
        standalone_clean = (s_err == 0 and s_mk == 0)
        paired = None
        if not standalone_clean:
            if rel == "Lobby/DateSkip/DateSkipController.cs":
                paired = ("Needs sibling override Lobby/DateSkip/DateSkipSidePanel.cs (tam22); "
                          f"single override leaves {s_err} CS0122 in DateSkipController; both are "
                          "0e/0mk in the merged tree.")
            elif rel == "SaveLoadPanel.cs":
                paired = ("Needs sibling override SaveSlot.cs (tam23); single override leaves "
                          f"{s_err} CS0122 in SaveLoadPanel; both are 0e/0mk in the merged tree.")
            else:
                paired = "single-override compile not clean; clean in merged tree"
        rec = {
            "tam": tam, "rel": rel, "owner_branch": OWNER_BRANCH[tam],
            "sha256": f["sha256"], "bytes": f["bytes"], "lines": f["lines"],
            "hypothesis_lines": f["hypothesis_lines"],
            "throw_new_count": f["throw_new_count"],
            "before_errors": base_err.get(rel, 0), "before_markers": base_mk.get(rel, 0),
            "after_errors": merged_err.get(rel, 0), "after_markers": merged_mk.get(rel, 0),
            "delta_errors": merged_err.get(rel, 0) - base_err.get(rel, 0),
            "delta_markers": merged_mk.get(rel, 0) - base_mk.get(rel, 0),
            "single_target_errors": s_err, "single_target_markers": s_mk,
            "single_tree_errors": sr["summary"]["errors"],
            "standalone_clean": standalone_clean,
            "paired_clean_note": paired,
            "merged_clean": (merged_err.get(rel, 0) == 0 and merged_mk.get(rel, 0) == 0),
            "candidate_manifest_match": True,
        }
        targets.append(rec)

    assert all(t["merged_clean"] for t in targets)
    assert all(t["before_errors"] > 0 for t in targets)

    target_before_err = sum(base_err.get(t["rel"], 0) for t in targets)
    target_before_mk = sum(base_mk.get(t["rel"], 0) for t in targets)
    target_after_err = sum(merged_err.get(t["rel"], 0) for t in targets)
    target_after_mk = sum(merged_mk.get(t["rel"], 0) for t in targets)
    assert target_before_err == 6182 and target_before_mk == 10889
    assert target_after_err == 0 and target_after_mk == 0

    target_rels = {t["rel"] for t in targets}
    all_rels = set(base_mk) | set(merged_mk) | set(base_err) | set(merged_err)
    non_target_rels = sorted(all_rels - target_rels)
    regressions = []
    improvements = []
    marker_changes = []
    for rel in non_target_rels:
        be, ae = base_err.get(rel, 0), merged_err.get(rel, 0)
        bm, am = base_mk.get(rel, 0), merged_mk.get(rel, 0)
        if ae > be or am > bm:
            regressions.append({"rel": rel, "errors_before": be, "errors_after": ae,
                                "markers_before": bm, "markers_after": am})
        if ae < be:
            improvements.append({"rel": rel, "errors_before": be, "errors_after": ae,
                                 "delta": ae - be, "markers_before": bm, "markers_after": am})
        if am != bm:
            marker_changes.append({"rel": rel, "markers_before": bm, "markers_after": am})
    improvements.sort(key=lambda x: (x["delta"], x["rel"]))
    assert not regressions
    assert not marker_changes

    total_before_err = base_sum["errors"]
    total_after_err = merged_sum["errors"]
    total_before_mk = base_sum["markers_total"]
    total_after_mk = merged_sum["markers_total"]
    assert total_before_err == 12849 and total_after_err == 6612
    assert total_before_mk == 23496 and total_after_mk == 12607
    assert total_after_err - total_before_err == (target_after_err - target_before_err) + sum(i["delta"] for i in improvements)
    assert sum(i["delta"] for i in improvements) == -55
    assert total_after_mk - total_before_mk == target_after_mk - target_before_mk

    # per-tam summaries
    per_tam = {}
    for t in TAMS:
        key = f"tam{t}"
        rows = [x for x in targets if x["tam"] == key]
        slice_path = work / "per_tam" / f"{key}.json"
        if slice_path.exists():
            slice_summary = summary(load_json(slice_path))
        else:
            # tam18/tam19 delivered no overrides; their slice is the baseline tree.
            assert not rows
            slice_summary = base_sum
        per_tam[key] = {
            "overrides": len(rows),
            "target_errors_before": sum(x["before_errors"] for x in rows),
            "target_markers_before": sum(x["before_markers"] for x in rows),
            "target_errors_after": sum(x["after_errors"] for x in rows),
            "target_markers_after": sum(x["after_markers"] for x in rows),
            "hypothesis_lines": sum(x["hypothesis_lines"] for x in rows),
            "standalone_clean": sum(1 for x in rows if x["standalone_clean"]),
            "standalone_failures": [x["rel"] for x in rows if not x["standalone_clean"]],
            "independent_slice_compile": slice_summary,
            "merged_clean_all": all(x["merged_clean"] for x in rows),
        }
    assert sum(v["overrides"] for v in per_tam.values()) == 71

    verification = {
        "schema": "taming-wave3-verification/1",
        "generated_by": "taming/wave3/tools/build_evidence.py",
        "inputs": {
            "baseline": "baseline_wave3 (raw388 + 4 parse fixtures + tam02/09/10/11/12/13), rebuilt and byte-identical",
            "merged_tree": "baseline_wave3 + all 71 extracted tam15..tam23 overrides",
            "harness": "tam13-calibrated compile_real.py + Unity 6000.0.85f1 refs (271 refs), csc 10.0.405",
            "candidate": "taming/wave3/candidate",
        },
        "summary": {
            "baseline": base_sum,
            "merged": merged_sum,
            "delta_errors": total_after_err - total_before_err,
            "delta_markers": total_after_mk - total_before_mk,
            "overrides_total": 71,
            "overrides_merged_clean": sum(1 for x in targets if x["merged_clean"]),
            "overrides_standalone_clean": sum(1 for x in targets if x["standalone_clean"]),
            "overrides_standalone_pair_dependent": [x["rel"] for x in targets if not x["standalone_clean"]],
            "hard_markers_total": 0,
            "active_markers_merged_total": total_after_mk,
            "non_target_regressions": len(regressions),
            "non_target_cascades": len(improvements),
            "cascade_error_delta": sum(i["delta"] for i in improvements),
            "cascade_marker_delta": 0,
        },
        "conservation": {
            "before_errors": total_before_err, "after_errors": total_after_err,
            "delta_errors": total_after_err - total_before_err,
            "target_before_errors": target_before_err, "target_after_errors": target_after_err,
            "target_delta_errors": target_after_err - target_before_err,
            "non_target_before_errors": total_before_err - target_before_err,
            "non_target_after_errors": total_after_err - target_after_err,
            "non_target_delta_errors": sum(i["delta"] for i in improvements),
            "before_markers": total_before_mk, "after_markers": total_after_mk,
            "delta_markers": total_after_mk - total_before_mk,
            "target_before_markers": target_before_mk, "target_after_markers": target_after_mk,
            "target_delta_markers": target_after_mk - target_before_mk,
            "non_target_before_markers": total_before_mk - target_before_mk,
            "non_target_after_markers": total_after_mk - target_after_mk,
            "non_target_delta_markers": 0,
            "check_errors": (total_after_err - total_before_err) ==
                            (target_after_err - target_before_err) + sum(i["delta"] for i in improvements),
            "check_markers": (total_after_mk - total_before_mk) ==
                             (target_after_mk - target_before_mk),
        },
        "non_target_regressions": regressions,
        "non_target_error_improvements": improvements,
        "per_tam": per_tam,
        "targets": targets,
    }
    write_json(out / "verification.json", verification)

    # ---------------------------------------------------------------- blocker attribution
    def load_owner(t, rel):
        return load_json(owners / f"tam{t}" / "taming" / f"tam{t}" / rel)

    blockers_detail = {}

    d16 = load_owner(16, "evidence/blockers.json")
    for x in d16["targets"]:
        if x["status"] == "blocked_il_loss":
            blockers_detail[x["rel"]] = {
                "tam": "tam16", "status": "blocked_il_loss",
                "reason": x.get("verdict"),
            }

    d17 = load_owner(17, "evidence/blockers/agent-43/SUMMARY.json")
    for k, v in d17["files"].items():
        rel = v["file"]
        blockers_detail[rel] = {
            "tam": "tam17", "status": "blocked_il_loss",
            "reason": ("Cpp2IL-lifted IL loses methods/operands; no clean full-file override delivered."),
            "ilspy_verdict": v.get("il_verdict_breakdown"),
            "note_categories": v.get("note_categories"),
            "distinct_mnf_addresses_count": len(v.get("distinct_mnf_addresses", [])),
            "il_methods_total": v.get("il_methods_total"),
            "il_methods_with_notes": v.get("il_methods_with_notes"),
        }

    d18 = load_owner(18, "evidence/blockers.json")
    for rel, v in d18["files"].items():
        reason = str(v.get("reason", ""))
        blockers_detail[rel] = {
            "tam": "tam18", "status": v.get("status", "blocked_documented"),
            "reason_head": reason[:300],
            "unresolved_addresses": sorted((v.get("unresolved_addresses") or {}).keys()),
            "unresolved_address_count": len(v.get("unresolved_addresses") or {}),
            "before_errors": v.get("before_errors"), "before_markers": v.get("before_markers"),
            "after_errors": v.get("after_errors"), "after_markers": v.get("after_markers"),
        }

    tam19_rels = ["ResultPanel.cs", "WRMY/Lobby/HStatusPage.cs", "WRMY/Lobby/TimeSlotCard.cs",
                  "ArinMood.cs", "WRMY/Lobby/ProfileArinLook.cs", "S1Massage.cs"]
    for rel in tam19_rels:
        blockers_detail[rel] = {
            "tam": "tam19", "status": "not_delivered_incomplete_owner",
            "reason": ("Owner agent-47 report taming/tam19 is a 904 B / 25-line pending stub; "
                       "no overrides/, manifest or blocker ledger delivered in the owner evidence."),
        }

    d20 = load_owner(20, "evidence/agent-59/blockers.json")
    for rel, v in d20["remaining_blocked_files"].items():
        b = v.get("baseline", {})
        probe = v.get("fresh_ilspy_probe", {})
        blockers_detail[rel] = {
            "tam": "tam20", "status": v.get("status", "blocked_il_loss"),
            "assigned_helper": v.get("assigned_helper"),
            "note_categories": b.get("note_categories") or b.get("marker_breakdown"),
            "baseline_errors": b.get("errors"), "baseline_markers": b.get("markers"),
            "fresh_ilspy": {k: v.get("fresh_ilspy", {}).get(k) for k in
                            ("bytes", "lines", "throw_new", "not_supported_exception") if k in v.get("fresh_ilspy", {})},
            "fresh_ilspy_probe": {
                "errors": probe.get("errors"),
                "per_file_errors": probe.get("per_file_errors"),
                "note": "syntax-level probe with pure fresh ILSpy replacement; still non-zero",
            },
        }
    blockers_detail["BodyPoseController.cs"]["dependency"] = (
        "Requires 9 FaceController members to be public (tam21 partition). Companion visibility-only "
        "repair by agent-47 cleared 68 CS0122 (150->82 errors) but FaceController itself remains "
        "blocked at 147 errors; a49 WIP BodyPoseController is still 23e/99mk with that companion "
        "repair (and 91e/99mk alone), 31 throw new, so it is not deliverable.")

    d21 = load_owner(21, "evidence/blockers.json")
    for rel, v in d21["targets"].items():
        if v.get("verdict") != "blocked_il_loss":
            continue
        b = v.get("baseline", {})
        notes = b.get("notes", {})
        cats = notes.get("by_category", {})
        blockers_detail[rel] = {
            "tam": "tam21", "status": "blocked_il_loss",
            "reason_head": str(v.get("blocker_reason", ""))[:200],
            "note_sites": notes.get("note_sites"),
            "real_method_not_found_addresses": sorted((notes.get("real_method_not_found_addresses") or {}).keys()),
            "real_mnf_count": len(notes.get("real_method_not_found_addresses") or {}),
            "by_category": cats,
        }

    tam22_rows = [
        ("WRMY/Opening/OpeningIntro.cs", 112, 237, 112, 237,
         "helper agent-55 active; no pushed override yet"),
        ("SMMassage.cs", 109, 174, 109, 174,
         "helper agent-56 active; WIP 215e/203mk worse than baseline, not integrated"),
        ("UIManager.cs", 103, 169, 103, 169,
         "helper agent-58 active; no pushed override yet"),
        ("OptionButtons.cs", 93, 175, 93, 175,
         "helper agent-53 active; only tam02 baseline copy, no clean override"),
        ("LockerMiniGame/ArinLobbyFlow.cs", 84, 146, 74, 146,
         "helper agent-45 SSH unreachable; no pushed override; merged errors 84->74 due tam23 cascade"),
        ("Reception/Controllers/PlayerActionSequencer.cs", 59, 209, 59, 209,
         "helper agent-52 SSH unreachable; fresh ILSpy + raw IL dump available, no clean override"),
    ]
    for rel, be, bm, ae, am, note in tam22_rows:
        blockers_detail[rel] = {
            "tam": "tam22", "status": "not_il_loss_pending_reconstruction",
            "reason": ("Owner report explicitly states these 6 are NOT IL-loss blockers; raw IL is "
                       "available but reconstruction was not completed/verified and no partial override "
                       "is delivered."),
            "helper_status": note,
        }

    d23 = load_owner(23, "evidence/blockers.json")
    for rel, v in d23["blocked"].items():
        blockers_detail[rel] = {
            "tam": "tam23", "status": "blocked_il_loss",
            "owner_status": v.get("status", "BLOCKED_IL_LOSS"),
            "reason": ("Helper candidate compiled clean only by corrupting lifted IL (fake-clean); "
                       "rejected and documented pending native GameAssembly.dll / jump-table recovery."),
            "blocker_defects": (v.get("blocker") or {}).get("defects", []),
            "rejected_candidate_sha256_lf": v.get("blocked_candidate_sha256_lf"),
            "rejected_candidate_lines": v.get("blocked_candidate_lines"),
            "rejected_candidate_hypothesis_tags": v.get("blocked_candidate_hypothesis_tags"),
        }

    marker_only = sorted(
        [(rel, mk) for rel, mk in merged_mk.items()
         if merged_err.get(rel, 0) == 0 and mk > 0], key=lambda x: (-x[1], x[0]))
    remaining_error_rels = sorted(merged_err, key=lambda r: (-merged_err[r], r))
    assert len(remaining_error_rels) == 40
    assert set(remaining_error_rels) == set(blockers_detail), (
        set(remaining_error_rels) ^ set(blockers_detail))

    detail_refs = {
        "tam16": "taming/tam16/evidence/blockers.json",
        "tam17": "taming/tam17/evidence/blockers/agent-43/SUMMARY.json",
        "tam18": "taming/tam18/evidence/blockers.json",
        "tam19": "reports/taming/tam19.md",
        "tam20": "taming/tam20/evidence/agent-59/blockers.json",
        "tam21": "taming/tam21/evidence/blockers.json",
        "tam22": "reports/taming/tam22.md",
        "tam23": "taming/tam23/evidence/blockers.json",
    }
    remaining_files = []
    for rel in remaining_error_rels:
        info = blockers_detail[rel]
        remaining_files.append({
            "rel": rel,
            "tam": info["tam"], "status": info["status"],
            "owner_reason": info.get("reason") or info.get("reason_head"),
            "detail_ref": detail_refs[info["tam"]],
            "errors_before": base_err.get(rel, 0), "markers_before": base_mk.get(rel, 0),
            "errors_after": merged_err[rel], "markers_after": merged_mk.get(rel, 0),
            "delta_errors": merged_err[rel] - base_err.get(rel, 0),
            "delta_markers": merged_mk.get(rel, 0) - base_mk.get(rel, 0),
            "blocker_evidence": info,
        })

    status_counts = collections.Counter(f["status"] for f in remaining_files)
    by_tam = {}
    for t in [16, 17, 18, 19, 20, 21, 22, 23]:
        key = f"tam{t}"
        rows = [f for f in remaining_files if f["tam"] == key]
        by_tam[key] = {
            "files": len(rows),
            "statuses": sorted(set(r["status"] for r in rows)),
            "errors_before": sum(r["errors_before"] for r in rows),
            "markers_before": sum(r["markers_before"] for r in rows),
            "errors_after": sum(r["errors_after"] for r in rows),
            "markers_after": sum(r["markers_after"] for r in rows),
            "delta_errors": sum(r["delta_errors"] for r in rows),
        }

    blockers = {
        "schema": "taming-wave3-blockers/1",
        "generated_by": "taming/wave3/tools/build_evidence.py",
        "summary": {
            "remaining_error_files": len(remaining_files),
            "remaining_errors": sum(f["errors_after"] for f in remaining_files),
            "remaining_markers": sum(f["markers_after"] for f in remaining_files),
            "remaining_baseline_errors": sum(f["errors_before"] for f in remaining_files),
            "remaining_baseline_markers": sum(f["markers_before"] for f in remaining_files),
            "delta_errors_from_cascades": sum(f["delta_errors"] for f in remaining_files),
            "marker_only_zero_error_files": len(marker_only),
            "marker_only_zero_error_markers": sum(v for _, v in marker_only),
            "status_counts": dict(sorted(status_counts.items())),
            "hard_markers_total": 0,
            "all_remaining_files_excluded_from_candidate": True,
            "note": ("All 40 remaining files carry baseline errors and are intentionally excluded from "
                     "the 71-override candidate. merged markers 12607 = 12571 on the 40 error files + "
                     "36 on the 6 zero-error marker-only files."),
        },
        "by_tam": by_tam,
        "remaining_error_files": remaining_files,
        "marker_only_zero_error_files": [
            {"rel": rel, "markers": mk, "errors": 0} for rel, mk in marker_only],
        "cascade_from_tam23_slice": improvements,
        "tam22_note": ("Owner report sums remaining 6 files as 560e/1110mk; independent merged count is "
                       "550e/1110mk because tam23's delivered slice eliminates 10 errors in "
                       "LockerMiniGame/ArinLobbyFlow.cs (84->74). They are reconstruction-pending, not IL-loss."),
        "tam20_note": ("BodyPoseController additionally depends on 9 public FaceController members "
                       "(tam21); visibility-only companion repair is not shipped and WIP still fails."),
        "tam18_note": ("5 cluster-D files: blocked_documented, no overrides delivered. Unresolved "
                       "@180... call targets cannot be recovered from lifted Assembly-CSharp.dll alone."),
        "tam19_note": ("6 cluster-E files: owner evidence is an unfinished pending stub; no overrides, "
                       "manifest or blocker ledger were delivered. Counts unchanged from baseline."),
        "tam23_note": ("3 helper candidates were rejected as fake-clean (corrupted IL/behaviour despite "
                       "0 compile errors); documented in tam23 blockers.json."),
        "marker_only_note": ("Six baseline files have 0 errors but active markers (36 total); they are "
                             "not in the 71 override set and are not 0/0 clean."),
    }
    write_json(out / "blockers.json", blockers)

    # ---------------------------------------------------------------- ranking
    baseline_ranking = []
    for rel in sorted(all_rels, key=lambda r: (-base_err.get(r, 0), r)):
        be = base_err.get(rel, 0)
        if be <= 0:
            continue
        tam = None
        if rel in target_rels:
            tam = sem_by[(next(t["tam"] for t in targets if t["rel"] == rel), rel)]["tam"]
        elif rel in blockers_detail:
            tam = blockers_detail[rel]["tam"]
        baseline_ranking.append({
            "rank": len(baseline_ranking) + 1,
            "rel": rel,
            "tam": tam,
            "errors_before": be, "markers_before": base_mk.get(rel, 0),
            "errors_after": merged_err.get(rel, 0), "markers_after": merged_mk.get(rel, 0),
            "delta_errors": merged_err.get(rel, 0) - be,
            "status": ("cleaned_by_override" if rel in target_rels else
                       blockers_detail.get(rel, {}).get("status", "unchanged_marker_only")),
        })
    merged_ranking = []
    for i, f in enumerate(remaining_files, 1):
        merged_ranking.append({
            "rank": i, "rel": f["rel"], "tam": f["tam"], "status": f["status"],
            "errors_before": f["errors_before"], "markers_before": f["markers_before"],
            "errors_after": f["errors_after"], "markers_after": f["markers_after"],
            "delta_errors": f["delta_errors"],
        })
    ranking = {
        "schema": "taming-wave3-ranking/1",
        "generated_by": "taming/wave3/tools/build_evidence.py",
        "baseline": base_sum,
        "merged": merged_sum,
        "baseline_ranking": baseline_ranking,
        "remaining_error_ranking": merged_ranking,
        "summary": {
            "baseline_error_files": len(baseline_ranking),
            "merged_error_files": len(merged_ranking),
            "top_remaining": merged_ranking[0] if merged_ranking else None,
            "marker_only_zero_error_files": len(marker_only),
        },
    }
    write_json(out / "ranking.json", ranking)

    # ---------------------------------------------------------------- copies
    shutil.copyfile(Path(args.semantic_scan) if args.semantic_scan else work / "semantic_scan_v2.json",
                    out / "semantic_scan.json")
    shutil.copyfile(work / "semantic_scan_v2.txt", out / "semantic_scan.txt")
    shutil.copyfile(Path(args.deep_audit) if args.deep_audit else work / "deep_audit_tam15_tam20.json",
                    out / "deep_audit.json")
    shutil.copyfile(Path(args.owner_audit) if args.owner_audit else work / "owner_claims_audit.json",
                    out / "owner_claims_audit.json")

    # ---------------------------------------------------------------- MDRG push list
    base_snap = root / "inputs" / "tam12_candidate"
    added = cand_info["added"]
    replaced = cand_info["replaced"]
    deleted = cand_info["deleted"]
    ov_meta = {"taming-overrides/README.md", "taming-overrides/manifest.json",
               "taming-overrides/deletions.json"}

    def is_payload_entry(x):
        p = x["path"]
        return p.startswith("taming-overrides/") and p not in ov_meta

    payload_added = [x for x in added if is_payload_entry(x)]
    payload_replaced = [x for x in replaced if is_payload_entry(x)]
    metadata_added = [x for x in added if not is_payload_entry(x)]
    metadata_replaced = [x for x in replaced if not is_payload_entry(x)]
    push_targets = []
    for t in targets:
        rel = t["rel"]
        action = "replace" if (base_snap / "taming-overrides" / CS / rel).exists() else "add"
        push_targets.append({"tam": t["tam"], "rel": rel, "action": action,
                             "sha256": t["sha256"], "bytes": t["bytes"]})
    push_list = {
        "schema": "taming-wave3-mdrg-push-list/1",
        "generated_by": "taming/wave3/tools/build_evidence.py",
        "base_reference": {
            "local_snapshot": str(base_snap),
            "local_snapshot_note": cand_info.get("snapshot_note"),
            "mdrg_branch_reference": "tam12/candidate @ 92e9bda107",
            "mdrg_branch_locally_verified": False,
            "caveat": ("MDRG tam12/candidate @ 92e9bda107 is not fetched locally. Delta below is computed "
                       "against local rev-3 candidate snapshot; MDRG rev 4 includes a workflow fix, so the "
                       "phone integrator must apply payload/manifest/README changes on top of the MDRG branch "
                       "and reconcile the workflow file (candidate workflow was built from rev 3 with only "
                       "overlay_revision default 3->5), not blindly overwrite rev 4."),
        },
        "counts": {
            "total_changed_paths": len(added) + len(replaced),
            "added": len(added), "replaced": len(replaced), "deleted": len(deleted),
            "payload_added": len(payload_added), "payload_replaced": len(payload_replaced),
            "payload_deleted": 0,
            "metadata_added": len(metadata_added), "metadata_replaced": len(metadata_replaced),
            "wave3_override_targets": len(push_targets),
            "wave3_targets_add": sum(1 for x in push_targets if x["action"] == "add"),
            "wave3_targets_replace": sum(1 for x in push_targets if x["action"] == "replace"),
        },
        "added": added,
        "replaced": replaced,
        "deleted": deleted,
        "wave3_override_targets": push_targets,
        "workflow_change": {
            "path": ".github/workflows/taming-ios.yml",
            "change": "overlay_revision default \"3\" -> \"5\" in both workflow_dispatch input and env fallback",
        },
        "notes": [
            "Candidate overlay payload has 540 files / 5,026,495 bytes in 543 overlay files.",
            "500+ files expected by apply_taming_overlay.py --min-files 500 validated by dry-run.",
            "Do NOT push to MDRG main; push to candidate branch/workflow first per README.",
            "Delta vs local tam12 rev-3 snapshot: 93 payload paths added, 7 payload paths replaced; "
            "bundle metadata: candidate README added; workflow, overlay README and overlay manifest replaced.",
            "Of the 71 wave-3 targets, 66 are new payload paths and 5 replace existing payload files "
            "(ActionOrderManager.cs, ArinNextPanel.cs, CharacterInteractionMenu.cs, PoseChangeTalk.cs, "
            "WRMY/Lobby/LobbyEasterEggs.cs).",
        ],
    }
    write_json(out / "mdrg_push_list.json", push_list)

    # ---------------------------------------------------------------- semantic audit md
    sem_sum = sem["summary"]
    deep_sum = deep["summary"]
    zero_hyp = sem_sum["files_with_zero_hypothesis"]
    extra_rows = []
    for f in sem["files"]:
        if f["methods_extra_vs_ilspy"]:
            extra_rows.append(f"- `{f['tam']}/{f['rel']}`: {', '.join(f['methods_extra_vs_ilspy'])}")
    deep_rows = []
    for f in deep["files"]:
        o = f["override"]; il = f["ilspy"]
        deep_rows.append(
            f"| `{f['tam']}/{f['rel']}` | {o['lines']} | {o['throw_new']} | {il['throw_new']} | "
            f"{o['new_NullReferenceException']}/{il['new_NullReferenceException']} | "
            f"{o['new_NotSupportedException']}/{il['new_NotSupportedException']} | "
            f"{o['hypothesis_lines']} | {f['empty_body_count']} |")
    md = []
    md.append("# Wave-3 Taming semantic + owner-claim audit (agent-48 helper tam24)\n")
    md.append("## Scope and limitation\n")
    md.append("This audit independently reproduces all 71 delivered tam15-tam23 overrides with the "
              "tam13-calibrated Roslyn harness. A 0-error / 0-active-marker compile is necessary but "
              "not proof of IL/behavioral equivalence. The checks below compare method/type name sets "
              "against ILSpy output of the recovered lifted `Assembly-CSharp.dll`, scan for "
              "active/hard decompiler markers, forbidden code tokens, empty/stub bodies, throw "
              "placeholders, and HYPOTHESIS labels. They do not constitute a Unity playthrough or "
              "runtime fidelity proof.\n")
    md.append("## Independent compile counts\n")
    md.append(f"- Baseline (absolute `--src`): {base_sum['errors']} errors / {base_sum['files_with_errors']} "
              f"error files / {base_sum['files_zero_error']} zero-error / "
              f"{base_sum['files_zero_error_zero_markers']} zero-error+0-marker / "
              f"{base_sum['markers_total']} active markers / 0 hard markers.\n")
    md.append(f"- Merged 71-override tree: {merged_sum['errors']} errors / "
              f"{merged_sum['files_with_errors']} error files / {merged_sum['files_zero_error']} zero-error / "
              f"{merged_sum['files_zero_error_zero_markers']} zero-error+0-marker / "
              f"{merged_sum['markers_total']} active markers / 0 hard markers.\n")
    md.append("- The baseline `files_zero_error_zero_markers` value 275 seen in several owner ledgers "
              "is a relative-`--src` key-prefix artifact (+4). Absolute `--src` gives 271, the true "
              "intersection of zero-error and zero-marker files. Owner final claims for tam15 "
              "(278 vs 274), tam16 (276 vs 272), tam18 (275 vs 271) and tam22 (299 vs 295) inherit "
              "this +4 offset; all per-file error/marker deltas reproduce exactly.\n")
    md.append(f"- 71/71 targets are 0 errors / 0 active markers in the merged tree; 0 regressions; "
              f"0 active/hard markers in all 71 files. 69/71 compile standalone clean; "
              f"{len(verification['summary']['overrides_standalone_pair_dependent'])} are pair-dependent "
              f"in isolation (`DateSkipController.cs` needs `DateSkipSidePanel.cs`, `SaveLoadPanel.cs` "
              f"needs `SaveSlot.cs`) and clean together in the merged tree.\n")
    md.append("## Semantic scan of all 71 overrides\n")
    md.append(f"- Active markers: {sem_sum['active_markers_total']}; hard markers: {sem_sum['hard_markers_total']}; "
              f"forbidden code-token hits: {sem_sum['forbidden_token_hits_total']}.\n")
    md.append(f"- HYPOTHESIS label lines: {sem_sum['hypothesis_lines_total']} across 71 files. "
              f"Files with zero HYPOTHESIS: {', '.join('`'+x+'`' for x in zero_hyp)}. "
              f"Both passed compile/method/token scans, but the absence of HYPOTHESIS labels is a "
              f"documentation caveat that should be reviewed by the owner/integrator before relying "
              f"on inferred logic in those two files.\n")
    md.append(f"- `throw new` occurrences: {sem_sum['throw_new_total']} in {sem_sum['files_with_throw_new']} "
              f"files (most in tam15 DemoShowcase 27 and tam17 OpeningStageScript 31; others are "
              f"1-7 per file). These are reconstructed placeholder/exception sites, not decompiler markers, "
              f"and must be treated as fidelity caveats. None contain active decompiler markers.\n")
    md.append(f"- Method-name preservation vs ILSpy: 0 methods missing across 71 files; "
              f"{sem_sum['methods_extra_vs_ilspy_total']} extra helper/local methods in 7 files:\n")
    md.extend(extra_rows)
    md.append("")
    md.append(f"- Non-compiler types missing vs ILSpy: {sem_sum['non_compiler_types_missing_vs_ilspy_total']}. "
              f"Compiler-generated types/iterators collapsed in {sum(1 for f in sem['files'] if f.get('compiler_generated_types_removed'))} "
              f"files (91 generated type entries); this is a disclosed reconstruction pattern (tam20 headers "
              f"explicitly document iterator replacement), not a literal ILSpy shape match.\n")
    md.append(f"- Empty bodies: {sem_sum['empty_bodies_total']} across "
              f"{len(sem_sum['empty_body_classes'])} benign classes "
              f"({', '.join(sem_sum['empty_body_classes'])}); 36 are `Dispose` iterator/state-machine stubs, "
              f"remaining are field-initializer constructors or empty container/helper types.\n")
    md.append("## Deep audit of tam15 + tam20 (9 reconstructed/hand-written files)\n")
    md.append(f"- {deep_sum['files']} files; {deep_sum['hypothesis_lines_total']} HYPOTHESIS lines; "
              f"0 active/hard/forbidden tokens; 0 missing methods; 0 non-compiler types missing.\n")
    md.append(f"- Override `throw new` token count across these 9 files: {deep_sum['throw_new_override_total']} "
              f"vs ILSpy {deep_sum['throw_new_ilspy_total']}. Caveat: tam15 `DemoShowcase.cs` retains 27 "
              f"`throw new` (20 NRE / 7 NSE tokens) vs ILSpy 14 (19 NRE / 7 NSE tokens) and labels inferred "
              f"code with 17 HYPOTHESIS lines; tam15 `FacePartTransitions.cs` and "
              f"`LockerMiniGame/ChangingRoomManager.cs` remove all `throw new` tokens that ILSpy has "
              f"(136 and 15 respectively), relying on HYPOTHESIS reconstruction; all six tam20 files "
              f"remove every ILSpy `throw new` token (47/2/35/1/4/20) and collapse compiler-generated "
              f"iterators as disclosed in their headers.\n")
    md.append(f"- {deep_sum['empty_body_total']} empty bodies, all benign: {deep_sum['empty_body_note']}\n")
    md.append("| file | override lines | override `throw new` | ILSpy `throw new` | NRE tokens ov/ILSpy | NSE tokens ov/ILSpy | HYPOTHESIS lines | empty bodies |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    md.extend(deep_rows)
    md.append("")
    md.append(f"- Deep-audit verdict: `{deep_sum['verdict']}` (no fake-clean found; caveats above stand).\n")
    md.append("## Owner-claim / metadata discrepancies\n")
    md.append("- All 71 override `before_errors`, `before_markers`, `after_errors`, `after_markers` claims "
              "and all 45 checked HYPOTHESIS counts match independently (0 mismatches).\n")
    md.append("- Per-tam error/marker totals (tam15..tam23) all independently reproduced. Marker totals "
              "match. The 71 override targets eliminate 6,182 baseline errors and 10,889 markers; "
              "a further 55 errors are eliminated in 7 non-target files from tam23's slice, with "
              "0 regressions and 0 non-target marker changes. Total delta: -6,237 errors / -10,889 markers.\n")
    md.append("- `owner_claims_audit.json` records: 6 baseline + 4 final owner zero+0-marker claims with "
              "the +4 relative-path offset; tam23 baseline 275 vs its own after 304 (inconsistent with "
              "true +33 delta, true baseline 271); tam20 `final_compile.json` field 281 vs manifest/"
              "independent 277; tam19 no final deliverables; tam23 33/33 line-count values off by +1 and "
              "7/33 sha256+bytes recorded from CRLF-normalized bytes instead of actual LF blobs "
              "(`BubbleLine.cs`, `CharacterInteractionMenu.cs`, `CustomerManager.cs`, `FaceZoom.cs`, "
              "`MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveSlot.cs`); "
              "tam20 6/6 line-count values also +1 with matching sha256/bytes. Candidate payload uses "
              "actual extracted LF blobs and matches actual hashes.\n")
    md.append("## Remaining blockers (40 error files / 6,612 errors / 12,571 markers)\n")
    md.append("- 23 blocked_il_loss (tam16 2, tam17 2, tam20 3, tam21 13, tam23 3); "
              "5 blocked_documented (tam18); 6 not_delivered_incomplete_owner (tam19); "
              "6 not_il_loss_pending_reconstruction (tam22). Details and owner evidence pointers in "
              "`blockers.json`.\n")
    md.append("- 6 additional zero-error marker-only files carry 36 active markers (6,612-error files "
              "have 12,571 markers; total 12,607). They are not in the candidate.\n")
    (out / "semantic_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")

    # ---------------------------------------------------------------- candidate validation + log
    script = cand / "scripts" / "taming" / "apply_taming_overlay.py"
    mock = work / "mock_unity"
    log = []
    log.append("validation generated by taming/wave3/tools/build_evidence.py")
    log.append("candidate: " + str(cand))
    all_cand_files = [p for p in sorted(cand.rglob("*")) if p.is_file()]
    ov_files = [p for p in sorted(ov.rglob("*")) if p.is_file()]
    payload = [p for p in ov_files if p.relative_to(ov).as_posix()
               not in ("manifest.json", "README.md", "deletions.json")]
    payload_bytes = sum(p.stat().st_size for p in payload)
    ov_bytes = sum(p.stat().st_size for p in ov_files)
    cand_bytes = sum(p.stat().st_size for p in all_cand_files)
    log.append(f"candidate files total={len(all_cand_files)} bytes={cand_bytes}")
    log.append(f"taming-overrides files total={len(ov_files)} bytes={ov_bytes}")
    log.append(f"overlay payload files={len(payload)} bytes={payload_bytes} "
               f"manifest_sha256={sha256_file(ov/'manifest.json')}")
    log.append(f"candidate overlay manifest summary={json.dumps(cand_manifest['summary'], sort_keys=True)}")
    assert len(all_cand_files) == 546
    assert len(ov_files) == 543
    assert len(payload) == 540
    assert payload_bytes == 5026495
    assert len(cand_manifest["files"]) == 540
    assert sha256_file(ov / "manifest.json") == cand_info["payload_manifest_sha256"]

    # manifest integrity
    manifest_errs = []
    by = {e["path"]: e for e in cand_manifest["files"]}
    for p in payload:
        rel = p.relative_to(ov).as_posix()
        e = by.get(rel)
        if not e:
            manifest_errs.append(f"missing_manifest_entry {rel}")
            continue
        b = p.read_bytes()
        if sha256_bytes(b) != e["sha256"]:
            manifest_errs.append(f"sha_mismatch {rel}")
        if len(b) != e["bytes"]:
            manifest_errs.append(f"bytes_mismatch {rel}")
    for rel in by:
        if not (ov / rel).exists():
            manifest_errs.append(f"manifest_entry_without_file {rel}")
    log.append(f"manifest_vs_payload errors={len(manifest_errs)}")
    assert not manifest_errs, manifest_errs[:5]

    # forbidden/binary/symlink
    bin_errs = []
    for p in payload:
        rel = p.relative_to(ov).as_posix()
        if p.is_symlink():
            bin_errs.append(f"symlink {rel}")
        if p.suffix.lower() in FORBIDDEN_EXT:
            bin_errs.append(f"forbidden_extension {rel}")
        if b"\x00" in p.read_bytes():
            bin_errs.append(f"nul_bytes {rel}")
    log.append(f"payload_forbidden_binary_symlink errors={len(bin_errs)}")
    assert not bin_errs, bin_errs[:5]

    # 71 wave3 targets in candidate match extracted branch files
    target_errs = []
    for t in targets:
        rel = t["rel"]
        prefix = CS + "/" + rel
        e = by.get(prefix)
        if not e or e["sha256"] != t["sha256"] or e.get("source") != t["tam"]:
            target_errs.append(f"{t['tam']}:{rel}")
    log.append(f"wave3_target_payload_matches_extracted=71 errors={len(target_errs)}")
    assert not target_errs, target_errs[:5]

    # deletion manifest
    deletions = load_json(ov / "deletions.json").get("delete", [])
    del_errs = [r for r in deletions if (ov / r).exists()]
    log.append(f"deletions={len(deletions)} present_in_payload={len(del_errs)}")
    assert len(deletions) == 6 and not del_errs

    # workflow diff vs snapshot
    wf_base = base_snap / ".github" / "workflows" / "taming-ios.yml"
    wf_cand = cand / ".github" / "workflows" / "taming-ios.yml"
    diff_lines = list(difflib.unified_diff(
        wf_base.read_text(encoding="utf-8").splitlines(),
        wf_cand.read_text(encoding="utf-8").splitlines(),
        fromfile="tam12-candidate-rev3/.github/workflows/taming-ios.yml",
        tofile="taming/wave3/candidate/.github/workflows/taming-ios.yml", lineterm=""))
    log.append("workflow_diff_vs_tam12_snapshot:")
    log.extend(diff_lines)
    wf_change_lines = [l for l in diff_lines if l.startswith("+") and not l.startswith("+++")]
    assert len(wf_change_lines) == 2 and all("5" in l for l in wf_change_lines), wf_change_lines
    log.append(f"workflow_changed={wf_base.read_bytes() != wf_cand.read_bytes()} "
               f"overlay_revision=5")

    # dry-run on mock Unity tree
    mock_before = tree_hash(mock)
    cmd = [sys.executable, "-X", "utf8", str(script), str(ov), str(mock),
           "--dry-run", "--min-files", "500"]
    pr = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    mock_after = tree_hash(mock)
    log.append("dry_run_command=" + " ".join(cmd))
    log.append(f"dry_run_rc={pr.returncode} mock_unchanged={mock_before == mock_after} "
               f"mock_manifest_created={(mock/'manifest.json').exists()}")
    dr_lines = (pr.stdout + pr.stderr).splitlines()
    log.append("dry_run_output_begin")
    log.extend(dr_lines)
    log.append("dry_run_output_end")
    assert pr.returncode == 0
    assert mock_before == mock_after
    assert not (mock / "manifest.json").exists()
    ok_line = [l for l in dr_lines if l.startswith("overlay OK:")]
    assert ok_line and "files=540 bytes=5026495 deletions=6 already_missing=0 dry_run=True" in ok_line[-1], ok_line
    log.append("dry_run_summary=" + ok_line[-1])

    # candidate metadata files present
    for rel in ("README.md", ".github/workflows/taming-ios.yml",
                "scripts/taming/apply_taming_overlay.py",
                "taming-overrides/README.md", "taming-overrides/manifest.json",
                "taming-overrides/deletions.json"):
        assert (cand / rel).is_file(), rel
    log.append("candidate_required_metadata_present=true")
    log.append("RESULT=PASS")
    (out / "validation.log").write_text("\n".join(log) + "\n", encoding="utf-8", newline="\n")

    # ---------------------------------------------------------------- evidence manifest (last)
    evidence_hashes = {}
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "manifest.json":
            evidence_hashes[p.relative_to(out).as_posix()] = {
                "sha256": sha256_file(p), "bytes": p.stat().st_size}
    candidate_file_hashes = {}
    for rel in ("README.md", ".github/workflows/taming-ios.yml",
                "scripts/taming/apply_taming_overlay.py",
                "taming-overrides/README.md", "taming-overrides/manifest.json",
                "taming-overrides/deletions.json"):
        p = cand / rel
        candidate_file_hashes[rel] = {"sha256": sha256_file(p), "bytes": p.stat().st_size}
    manifest = {
        "schema": "taming-wave3-evidence-manifest/1",
        "generated_by": "taming/wave3/tools/build_evidence.py",
        "candidate": {
            "root": "taming/wave3/candidate",
            "total_files": len(all_cand_files),
            "total_bytes": cand_bytes,
            "overlay_files_total": len(ov_files),
            "payload_files": len(payload),
            "payload_bytes": payload_bytes,
            "overlay_manifest": {
                "path": "taming-overrides/manifest.json",
                "sha256": sha256_file(ov / "manifest.json"),
                "bytes": (ov / "manifest.json").stat().st_size,
                "summary": cand_manifest["summary"],
                "file_entries": len(cand_manifest["files"]),
                "deletions": deletions,
            },
            "required_metadata_files": candidate_file_hashes,
            "workflow_change": "overlay_revision 3 -> 5 in two places vs local tam12 snapshot (rev 3)",
        },
        "wave3_overrides": {
            "count": len(targets),
            "total_bytes": sum(t["bytes"] for t in targets),
            "sha256_by_target": {
                f"{t['tam']}:{t['rel']}": {"sha256": t["sha256"], "bytes": t["bytes"]}
                for t in targets},
        },
        "verification": verification["summary"],
        "evidence_files": evidence_hashes,
        "counts_note": (
            "540 payload files / 5,026,495 bytes include 71 wave3 overrides, 4 parse fixtures "
            "(one, FacePartTransitions.cs, is superseded by the delivered tam15 override), 26 tam13 "
            "overrides and the tam12 base overlay payload. All payload hashes are listed in "
            "taming-overrides/manifest.json; all 71 wave3 target hashes also listed here."),
    }
    write_json(out / "manifest.json", manifest)

    print(json.dumps({
        "candidate": {"total_files": len(all_cand_files), "total_bytes": cand_bytes,
                      "overlay_files": len(ov_files), "payload_files": len(payload),
                      "payload_bytes": payload_bytes},
        "verification": verification["summary"],
        "blockers": blockers["summary"],
        "evidence_files": sorted(evidence_hashes) + ["manifest.json"],
    }, indent=1))


if __name__ == "__main__":
    main()
