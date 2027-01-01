#!/usr/bin/env python3
"""agent-56 tam24: merge fresh baseline-layer audit + fixture impact + tam12/a43 candidate checks
+ MDRG handoff into baseline_audit_final.json. Reads work dir artifacts produced by
audit_baseline.py, verify_compile.py, compile_real.py, collect_wave3.py.
"""
import hashlib, json, pathlib, subprocess, re, datetime

REPO = pathlib.Path(r"C:\dgps4-a56\repo")
WORK = pathlib.Path(r"C:\dgps4-a56\work\tam24_agent56")
TAM = pathlib.Path(r"C:\taming")
T13EV = pathlib.Path(r"C:\dgps4-a56\work\wt_tam13\taming\tam13\evidence\roslyn")
T12 = WORK / "inputs/tam12/taming/tam12/candidate"
T13 = WORK / "inputs/tam13/taming/overrides/Assets/Scripts/Assembly-CSharp"
A43 = WORK / "a43_extract/taming/wave3/candidate"
RAW = TAM / "raw388"
FX = TAM / "parse_fixtures/Assets/Scripts/Assembly-CSharp"


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def git(*args):
    r = subprocess.run(["git", "-C", str(REPO)] + list(args), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))
    return r.stdout


def tree_digest(root):
    h = hashlib.sha256()
    for p in sorted(pathlib.Path(root).rglob("*.cs")):
        rel = p.relative_to(root).as_posix()
        h.update((hashlib.sha256(p.read_bytes()).hexdigest() + "  " + rel + "\n").encode())
    return h.hexdigest()


def main():
    res = {}
    base = load(WORK / "baseline_audit.json")
    inv = load(WORK / "wave3_inventory.json")
    pl = load(WORK / "pushlist_agent56.json")
    res["schema"] = "tam24-agent56-baseline-layers-audit/1"
    res["agent"] = "agent-56 (tam24 HELPER)"
    res["generated_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    res["environment"] = {
        "work_dir": str(WORK),
        "repo": str(REPO),
        "compile_real_sha256": sha(TAM / "tools/compile_real.py"),
        "verify_compile_sha256": sha(TAM / "tools/verify_compile.py"),
        "harness_source": "C:\\taming\\taming_full.tgz (43,244,804 B copied from agent-60; tam13 calibrated tools identical to origin/agent-59/tam13:taming/tam13/tools/compile_real.py)",
        "compile_real_tools_identical_to_tam13_branch_bytes": (TAM / "tools/compile_real.py").read_bytes() == git("show", "origin/agent-59/tam13:taming/tam13/tools/compile_real.py"),
        "compile_real_content_identical_after_lf_normalization": (TAM / "tools/compile_real.py").read_bytes().replace(b"\r\n", b"\n") == git("show", "origin/agent-59/tam13:taming/tam13/tools/compile_real.py").replace(b"\r\n", b"\n"),
        "compile_real_harness_bytes_crlf": (TAM / "tools/compile_real.py").read_bytes().count(b"\r\n"),
        "dotnet_host": subprocess.run(["dotnet", "--version"], capture_output=True, text=True).stdout.strip(),
        "csc": r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll",
        "refs": 271,
        "real_unsafe_sha256": sha(TAM / "System.Runtime.CompilerServices.Unsafe.dll"),
    }
    res["inputs"] = {
        "raw388_count": len(list(RAW.rglob("*.cs"))),
        "raw388_tree_digest_sha256_of_sha_rel_lines": tree_digest(RAW),
        "parse_fixtures": [p.relative_to(FX).as_posix() for p in sorted(FX.rglob("*.cs"))],
        "baseline_wave3_tree_digest_sha256_of_sha_rel_lines": tree_digest(TAM / "baseline_wave3"),
        "branch_pins": {
            "tam02": "agent-59/tam02 @ 39551715", "tam09": "agent-38/tam09 @ 2b340958",
            "tam10": "agent-9/tam10 @ 96667641", "tam11": "agent-18/tam11 @ 5478b0fc",
            "tam12": "agent-38/tam12 @ 83a54ad0", "tam13": "agent-59/tam13 @ d25b476c",
            **{t["task"]: t["branch"] + " @ " + t["expected_tip"][:8] for t in inv["tasks"]},
            "helper_only_RageReaction": "agent-42/help-tam20 @ 825f78e8",
            "helper_only_OpeningIntro": "agent-55/help-tam22 @ acbc15d7",
            "a43_merged_candidate": "agent-43/help-tam24 @ 4b6d29f5",
            "a49_m1massage_fix": "agent-49/help-tam24 @ 3e88496d",
        },
    }
    # fresh reconstruction
    res["fresh_reconstruction"] = {
        "command": "python C:\\taming\\tools\\verify_compile.py --raw388 C:\\taming\\raw388 --fixture-dir C:\\taming\\parse_fixtures --baseline tam02=... tam09=... tam10=... tam11=... tam12=... --tam13-overrides ... --work recon_work --out-dir recon_evidence",
        "summary": base["summary"],
        "per_file_maps_equal_committed_tam13_evidence": base["per_file_maps_equal_committed"],
        "reconstructed_after_tree_equals_baseline_wave3_388_of_388": base["tree_hashes"]["after_equals_baseline_wave3"],
        "diff_files_vs_baseline_wave3": base["tree_hashes"]["diff_files"],
        "compiles_cwd_artifact_note": "verify_compile.py invoked from WORK (parent of --work) makes csc emit cwd-relative error paths; compile_real.py only normalizes absolute paths, so per_file_errors keys are cwd-relative while per_file_markers keys are src-relative -> files_zero_error_zero_markers scalar counts markers==0 files (249/275) instead of true 245/271. Raw per-file maps still match committed tam13 compile_before/after exactly after normalization; errors/markers totals and delta unaffected.",
        "tam13_committed_compile_before_after_summaries": {
            "before": {k: load(T13EV / "compile_before.json").get(k) for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "sources", "refs")},
            "after": {k: load(T13EV / "compile_after.json").get(k) for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "sources", "refs")},
        },
        "tam12_committed_clean_tree_compile_after": {k: load(WORK / "tam12_clean_after.json").get(k) for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "sources", "refs")} if (WORK / "tam12_clean_after.json").exists() else None,
        "errpos_with_markers0_before": base["errpos_markers0"]["before"],
        "errpos_with_markers0_after": base["errpos_markers0"]["after"],
        "zero_error_with_markers_before": base["zero_err_with_markers"]["before"],
        "zero_error_with_markers_after": base["zero_err_with_markers"]["after"],
    }
    res["layer_composition"] = {
        "layers": base["layers"],
        "last_writer_counts": base["composition"]["last_writer_counts"],
        "mismatches": base["composition"]["mismatches"],
        "collision_count": base["composition"]["collision_count"],
        "overridden_paths": base["composition"]["overridden_paths"],
        "note": "raw388 has 388 files; 4 are overridden in both before/after trees by parse fixtures (tam02 wip_partial), 249 paths are overridden by later baseline layers; final 388/388 hashes equal C:\\taming\\baseline_wave3.",
    }
    # tam13 audit
    files = base["tam13_overrides"]["files"]
    lf_mismatch = [f for f in files if not f["checks"]["sha_matches_manifest"]]
    crlf_detail = []
    for f in lf_mismatch:
        p = T13 / f["path"].replace("/", "\\")
        raw_b = p.read_bytes()
        crlf = raw_b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        crlf_detail.append({
            "path": f["path"], "manifest_sha256": load(T13EV / "manifest.json")["overrides"][[x["path"] for x in load(T13EV / "manifest.json")["overrides"]].index(f["path"])]["sha256"],
            "lf_sha256": f["sha256"], "lf_bytes": f["bytes"],
            "crlf_sha256": hashlib.sha256(crlf).hexdigest(), "crlf_bytes": len(crlf),
            "crlf_equals_manifest": hashlib.sha256(crlf).hexdigest() == load(T13EV / "manifest.json")["overrides"][[x["path"] for x in load(T13EV / "manifest.json")["overrides"]].index(f["path"])]["sha256"],
        })
    man = load(T13EV / "manifest.json")
    numeric_ok = all(all(v for k, v in f["checks"].items() if k not in ("sha_matches_manifest", "bytes_matches_manifest")) for f in files)
    res["tam13_manifest_audit"] = {
        "count": len(files),
        "all_numeric_checks_pass_before_after_zero_differs_raw": numeric_ok,
        "sha256_bytes_match_git_blob_lf": len(files) - len(lf_mismatch),
        "sha256_bytes_match_crlf_working_tree": len(lf_mismatch),
        "crlf_mismatch_detail": crlf_detail,
        "hypothesis_label_counts_total": sum(f["hypothesis_labels"] for f in files),
        "files_with_hypothesis_literal": sum(1 for f in files if f["hypothesis_labels"] > 0),
        "files_with_zero_hypothesis_literal": [f["path"] for f in files if f["hypothesis_labels"] == 0],
        "manifest_status_counts": {
            "il_reconstructed_with_hypothesis": sum(1 for f in files if f["status"] == "il_reconstructed_with_hypothesis"),
            "il_reconstructed": sum(1 for f in files if f["status"] == "il_reconstructed"),
        },
        "spot_check_4_tiny_marker_only_overrides": {
            "files": ["LockerMiniGame/SkillPathSet.cs", "Reception/Data/MenuDefinition.cs", "TMPro/Examples/SimpleScript.cs", "WRMY/Lobby/ChatStageSettings.cs"],
            "finding": "Diffs inspected: each removes Cpp2ILHelpers.NoteDecompilerIssue(...) and reconstructs the ctor/Update body from IL (explicit field assignment, inline comment citing IL/RVA); no marker-farm deletion. They carry 0 literal HYPOTHESIS keyword but manifest status is il_reconstructed; 13/26 tam13 overrides are il_reconstructed with 0 HYPOTHESIS literal (all had 0 before-errors, marker-only).",
        },
        "scope_limitation": "Mechanical audit (hashes, counts, markers, hard markers, zero errors, delta conservation, blockers) only; independent IL-fidelity review of tam13's 26 overrides was not part of this slice (tam13 owner/helper evidence + 4-file spot check).",
        "files": files,
    }
    res["tam13_conservation_recomputed"] = base["tam13_conservation_recomputed"]
    res["tam13_blockers"] = base["tam13_blockers"]
    # fixtures
    fx_info = []
    for rel in ["BodyPoseController.cs", "FacePartTransitions.cs", "SelfActions.cs", "WRMY/Lobby/FertilityCycle.cs"]:
        wip_path = "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/" + rel
        wip = git("show", "origin/agent-59/tam02:" + wip_path)
        fx = (FX / rel).read_bytes()
        raw = (RAW / rel).read_bytes()
        import difflib
        d = [l for l in difflib.unified_diff(raw.decode("utf-8", "replace").splitlines(), fx.decode("utf-8", "replace").splitlines(), n=0) if (l.startswith("+") or l.startswith("-")) and not l.startswith(("+++", "---"))]
        fb = load(WORK / "recon_evidence/compile_before.json")
        fa = load(WORK / "recon_evidence/compile_after.json")
        fx_info.append({
            "rel": rel,
            "raw388_sha256": hashlib.sha256(raw).hexdigest(), "raw388_bytes": len(raw),
            "fixture_sha256": hashlib.sha256(fx).hexdigest(), "fixture_bytes": len(fx),
            "equals_tam02_wip_partial_blob": wip == fx,
            "tam02_wip_partial_blob_sha256": hashlib.sha256(wip).hexdigest(),
            "changed_lines_vs_raw": len(d),
            "baseline_before_errors": fb["per_file_errors"].get(rel, 0), "baseline_after_errors": fa["per_file_errors"].get(rel, 0),
            "baseline_before_markers": fb["per_file_markers"].get(rel), "baseline_after_markers": fa["per_file_markers"].get(rel),
            "in_tam12_rev3_candidate_overlay": (T12 / "taming-overrides/Assets/Scripts/Assembly-CSharp" / rel).exists(),
            "in_tam13_overrides": (T13 / rel).exists(),
            "in_a43_merged_candidate": (A43 / "taming-overrides/Assets/Scripts/Assembly-CSharp" / rel).exists(),
            "replaced_by_wave3_override": [r["task"] for r in inv["records"] if r["rel"] == rel],
        })
    res["parse_fixtures"] = {
        "origin": "4 files byte-identical to agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/{BodyPoseController,FacePartTransitions,SelfActions,WRMY/Lobby/FertilityCycle}.cs; documented in tam13 README as '4 parse fixtures from tam02 wip_partial'; not committed under taming/overrides or tam12/tam13 candidate payload; live in host C:\\taming\\parse_fixtures + taming_full.tgz.",
        "files": fx_info,
        "why_required": "raw388 WRMY/Lobby/FertilityCycle.cs line 400 has invalid C# '(ref ...)' => Roslyn emits 2 CS1525 syntax errors and skips semantic analysis; reverting BodyPoseController+SelfActions to raw388 produces 3 CS0104 'Animation' ambiguity declaration errors and likewise collapses semantic diagnostics. On the fixture tree Roslyn reports 13,389/12,849 errors.",
    }
    res["fixture_impact"] = {
        "no_fixture_baseline_compile_evidence": str(WORK / "nofix_work/evidence/compile_before.json"),
        "no_fixture_baseline_summary": {k: load(WORK / "nofix_work/evidence/compile_before.json")[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "per_file_errors")},
        "no_fixture_after_summary": {k: load(WORK / "nofix_work/evidence/compile_after.json")[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "per_file_errors")},
        "fixture_baseline_before_errors": 13389, "fixture_baseline_after_errors": 12849,
        "merged_71_fresh_compile": {k: load(WORK / "neutral_cwd/merged.json")[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "merged_71_summary_matches_a43_and_a48_claims": load(WORK / "neutral_cwd/merged.json")["errors"] == 6612 and load(WORK / "neutral_cwd/merged.json")["files_zero_error_zero_markers"] == 342,
        "merged_71_with_BodyPose_and_SelfActions_reverted_to_raw388": {k: load(WORK / "neutral_cwd/nofix_bs.json")[k] for k in ("errors", "files_with_errors", "files_zero_error")},
        "merged_71_with_FertilityCycle_raw388": {k: load(WORK / "neutral_cwd/raw_fert.json")[k] for k in ("errors", "files_with_errors", "files_zero_error")},
        "merged_71_with_all_3_remaining_fixtures_raw388": {k: load(WORK / "neutral_cwd/allraw.json")[k] for k in ("errors", "files_with_errors", "files_zero_error")},
        "logs": {"nofix_bs": (WORK / "neutral_cwd/nofix_bs.log").read_text(encoding="utf-8", errors="replace"), "raw_fert": (WORK / "neutral_cwd/raw_fert.log").read_text(encoding="utf-8", errors="replace").splitlines()[-2:]},
    }
    # tam12 candidate audit
    cand = base["tam12_candidate"]
    bundle = json.loads(git("show", "origin/agent-38/tam12:taming/tam12/evidence/candidate_bundle_manifest.json").decode("utf-8"))
    missing, bada, total = [], [], 0
    for e in bundle["entries"]:
        p = T12 / e["path"]
        if not p.is_file():
            missing.append(e["path"]); continue
        b = p.read_bytes(); total += len(b)
        if hashlib.sha256(b).hexdigest() != e["sha256"] or len(b) != e["bytes"]:
            bada.append(e["path"])
    disk = sorted(p.relative_to(T12).as_posix() for p in T12.rglob("*") if p.is_file())
    res["tam12_candidate_rev3_audit"] = {
        "root": str(T12),
        "manifest": {k: cand[k] for k in ("manifest_schema", "overlay_revision", "export_run_id", "mdrg_base_commit", "payload_files", "by_action", "summary_declared", "mismatches", "deletions", "candidate_cs_in_assembly_csharp")},
        "payload_manifest_all_sha_bytes_match": len(cand["mismatches"]) == 0,
        "labels_keys": list(load(T12 / "taming-overrides/manifest.json").get("labels", {}).keys()),
        "replacements": load(T12 / "taming-overrides/manifest.json").get("replacements"),
        "deletions_absent_from_payload": all(not x["present_in_payload"] for x in cand["deletions"]),
        "bundle_evidence_manifest": bundle["schema"],
        "bundle_entries": len(bundle["entries"]), "bundle_declared_files": bundle["files"],
        "bundle_declared_bytes": bundle["bytes"], "bundle_actual_bytes": total,
        "bundle_entries_missing_on_disk": missing, "bundle_entries_bad_sha_or_bytes": bada,
        "bundle_disk_files_not_in_entries": sorted(set(disk) - {e["path"] for e in bundle["entries"]}),
        "bundle_sha256_declared": bundle["bundle_sha256"],
        "bundle_sha256_reproducible_from_committed_tools": False,
        "bundle_sha256_note": "Generator/algorithm for deterministic bundle_sha256 is not committed in tam12 tools; value is quoted consistently in report + evidence. All 452 entries individually verified sha256/bytes against extracted candidate payload.",
        "tam12_report_local_mdrg_commit": "1cd972c7 on 4fcdb108 (452 changed files) - cannot be verified, C:\\taming\\mdrg_tam12 was local to agent-38 RDP and not restored.",
    }
    # a43 merged candidate audit
    a43m = load(WORK / "a43_extract/taming/wave3/evidence/candidate_manifest.json")
    bad43 = 0
    for r in a43m["files"]:
        p = A43 / r["path"]
        if not p.is_file() or sha(p) != r["sha256"]:
            bad43 += 1
    res["a43_merged_candidate_audit"] = {
        "branch": "agent-43/help-tam24 @ 4b6d29f5",
        "candidate_manifest_files": a43m["files_count"], "candidate_manifest_bytes": a43m["bytes"],
        "candidate_manifest_entries_verified_bad_or_missing": bad43,
        "overlay_manifest_summary": load(A43 / "taming-overrides/manifest.json").get("summary"),
        "overlay_manifest_revision": load(A43 / "taming-overrides/manifest.json").get("overlay_revision"),
        "workflow_overlay_revision_bug": inv["a43_candidate_audit"],
        "fixture_files_present": inv["a43_candidate_audit"]["fixtures_present_in_candidate"],
        "pushlist_cross_check": inv["counts"],
        "m1massage_sha256": inv["a43_candidate_audit"]["m1massage_sha256"],
        "helper_only_2_not_in_a43_candidate": "RageReaction.cs (83b9d677...) and OpeningIntro.cs (a20e28e4...) verified on agent-42/help-tam20 @825f78e8 and agent-55/help-tam22 @acbc15d7, absent from a43 candidate (which covers 71 owner-branch overrides).",
    }
    res["m1massage_fix_reference"] = {
        "buggy_branch_file": "agent-57/tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs",
        "buggy_sha256": inv["records"][[r["rel"] for r in inv["records"]].index("M1Massage.cs")]["sha256"],
        "buggy_bytes": inv["records"][[r["rel"] for r in inv["records"]].index("M1Massage.cs")]["bytes"],
        "a49_fix_branch": "agent-49/help-tam24 @ 3e88496d",
        "a49_fix_path": "taming/tam24/helpers/agent-49/fixes/M1Massage.cs",
        "a49_fix_sha256": sha(WORK / "a49_m1.cs"), "a49_fix_bytes": (WORK / "a49_m1.cs").stat().st_size,
        "fix_diff_summary": "2 lines: 'private readonly List<M1Action> actions = new List<M1Action>();' and 'private readonly bool[] undressPushed = new bool[2];' (restores dropped .ctor 0x66758 initialization; reported independently by agent-42 and agent-49).",
    }
    res["mdrg_handoff"] = {
        "status": inv["mdrg_status"],
        "diff_vs_tam12_rev3": {
            "override_files_changed": len(pl["diff_vs_rev3"]),
            "by_action": {"add": sum(1 for f in pl["diff_vs_rev3"] if f["action"] == "add"), "modify": sum(1 for f in pl["diff_vs_rev3"] if f["action"] == "modify")},
            "matches_a43_pushlist_97_exactly": inv["counts"]["a43_pushlist_matches_set"] and not inv["counts"]["a43_pushlist_hash_mismatches"] and not inv["counts"]["a43_pushlist_action_mismatches"],
        },
        "diff_vs_assumed_mdrg_rev4": {
            "override_files_changed": len(pl["diff_vs_rev4_assumed"]),
            "by_action": {"add": sum(1 for f in pl["diff_vs_rev4_assumed"] if f["action"] == "add"), "modify": sum(1 for f in pl["diff_vs_rev4_assumed"] if f["action"] == "modify")},
            "modified_files": [f["overlay_path"] for f in pl["diff_vs_rev4_assumed"] if f["action"] == "modify"],
        },
        "metadata_files_to_update": pl["metadata_files_to_update"],
        "helper_only_adds": pl["helper_only_adds"],
        "required_missing_fixtures_to_match_roslyn_tree": pl["missing_from_merged_candidate_but_in_roslyn_tree"],
        "hold_items": pl["hold_items"],
        "evidence_files": ["wave3_inventory.json", "pushlist_agent56.json"],
        "no_push_performed": True,
        "note": "MDRG tam12/candidate @92e9bda107 cannot be fetched/verified: github.com repo page, api repo, api branch all HTTP 404 (aminegold1970-bot suspended per fleet-talk 2026-01-01 13:50Z) and 92e9bda107 is not an object in the DG repo. Counts are derived from extracted branch artifacts, not from an MDRG checkout.",
    }
    findings = []
    for f in base["findings"]:
        findings.append(f)
    findings += [
        {"id": "F56-01", "severity": "HIGH", "title": "Roslyn baseline/merged tree includes 4 parse-fixture files from tam02 wip_partial that are NOT in the shipped overlay; 3 remain missing from agent-43 merged candidate",
         "detail": "Fixtures BodyPoseController.cs, FacePartTransitions.cs, SelfActions.cs, WRMY/Lobby/FertilityCycle.cs (identical to agent-59/tam02 wip_partial blobs) are applied in BOTH before/after harness trees and are required for Roslyn semantic analysis (raw388 FertilityCycle.cs:400 has invalid C# '(ref ...)' -> 2 CS1525; no-fixture compile = 2 errors, skipped semantics; reverting BodyPose+SeflActions = 3 CS0104 errors). tam12 rev3 candidate and agent-43 merged candidate omit BodyPoseController/SelfActions/FertilityCycle fixtures (FacePartTransitions is superseded by tam15 wave3 override). Shipped Unity tree therefore does not match the Roslyn-audited tree; raw388 versions include syntax/ambiguity errors.",
         "recommendation": "Either include the 3 fixture files (labeled as tam02 wip_partial partials, with hashes) in wave3 candidate overlay + manifest, or replace them with clean verified overrides and re-run Roslyn without fixture fallback; do not claim Unity compile from Roslyn evidence until aligned."},
        {"id": "F56-02", "severity": "MEDIUM", "title": "tam13 'zero-error + 0-marker' scalar 249/275 is a cwd-dependent path-key artifact; true counts 245/271",
         "detail": base["findings"][0]["root_cause"] if base["findings"] else "",
         "impact": "Errors/markers totals and delta -540/-897/+26 unchanged; tam12's own committed compile_after shows correct field 245 for 13389 baseline; fresh neutral-cwd compile yields 271 baseline and 342 merged (matches agent-43/48)."},
        {"id": "F56-03", "severity": "MEDIUM", "title": "tam13 manifest sha256/bytes for 7/26 overrides are CRLF working-tree hashes, not committed LF git blobs",
         "detail": "ActionListPanel.cs, LockerMiniGame/SkillPathSet.cs, Reception/Data/MenuDefinition.cs, Reception/UI/FirstVisitGuideUI.cs, TMPro/Examples/SimpleScript.cs, WRMY/Lobby/ChatStageSettings.cs, WRMY/Lobby/LaundryBasketTalk.cs: manifest sha/bytes equal CRLF-converted bytes (e.g. ActionListPanel 18,410 B) while committed git blobs are LF (17,873 B); all 7 CRLF hashes equal manifest exactly. All other 19 match LF. Before/after counts match all 26.",
         "recommendation": "Record LF-normalized blob hashes in manifests or add .gitattributes; note same CRLF-vs-LF manifest class found by agent-42 on tam18."},
        {"id": "F56-04", "severity": "MEDIUM", "title": "agent-43 merged candidate manifest/README say overlay_revision 5 but workflow .github/workflows/taming-ios.yml is byte-identical to rev3 (default '3', env fallback '3')",
         "detail": "Cache key Library-Taming-iOS-...-ov3-v2 would not invalidate for wave3 overlay; manifest.json overlay_revision=5 / README 'overlay revision 5'. Candidate diff vs rev3 root files = only README.md + manifest.json.",
         "recommendation": "Before push, bump workflow overlay_revision default and env fallback to '5' (or push as override_revision 5) and regenerate candidate manifest/README consistency."},
        {"id": "F56-05", "severity": "HIGH", "title": "agent-43 candidate and pushlist carry buggy M1Massage.cs (sha 31a0a173...), runtime NRE due to dropped .ctor",
         "detail": "Independently confirmed same file/hash in agent-43 candidate and agent-57/tam22 @f2b69142; agent-42 and agent-49 identified missing .ctor 0x66758 field initializers. HOLD before MDRG/Unity merge; a49 fix (agent-49/help-tam24 @3e88496d, taming/tam24/helpers/agent-49/fixes/M1Massage.cs) sha 1d0a855d... bytes 17,552 adds the two field initializers.",
         "recommendation": "Apply a49 fixed M1Massage.cs (or equivalent) and re-verify 0e/0mk + full-tree counts; mark all-73 variant separately."},
        {"id": "F56-06", "severity": "INFO/BLOCKER", "title": "MDRG tam12/candidate @92e9bda107 inaccessible; exact diff vs that commit unverified",
         "detail": "github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS (web, API repo, API branch) HTTP 404; account suspended per fleet-talk; 92e9bda107 absent from DG repo. Derived push lists: 97 override files vs tam12 rev3 (90 add/7 modify; matches agent-43 pushlist paths/actions/sha256 100%) + manifest/README (+workflow bump) = 99/100 repo files; vs assumed rev4 (rev3+tam13 26) 71 override files (66 add/5 modify) + manifest/README + workflow bump = 74 repo files; helper-only 2 adds on top (all-73); plus 3 missing fixtures if F56-01 fixed.",
         "recommendation": "Integrator with MDRG access must diff the actual tam12/candidate @92e9bda107 tree against this pushlist before push; no MDRG push performed here."},
        {"id": "F56-07", "severity": "LOW", "title": "tam12 deterministic bundle_sha256 82d38666... has no committed generator/algorithm; 452 entries otherwise verified",
         "detail": "All 452 candidate bundle entries match disk sha256/bytes and total 3,949,056 B; payload manifest 447/447 verified, 95 add + 352 replace, 6 deletions absent, 5 labels, 2 replacements. bundle_sha256 quoted in report/evidence cannot be recomputed from committed tools. Local MDRG commit 1cd972c7 on 4fcdb108 cited in tam12 report is not preserved/unverifiable."},
        {"id": "F56-08", "severity": "LOW", "title": "tam13 13/26 overrides il_reconstructed carry no literal HYPOTHESIS keyword (all were 0-error marker-only files)",
         "detail": "13 files have 0 literal HYPOTHESIS occurrences; manifest status il_reconstructed; 13 others il_reconstructed_with_hypothesis with 35 HYPOTHESIS occurrences total. Spot check of 4 tiny marker-only overrides shows genuine IL-based ctor/Update reconstruction (not marker-farm deletion); no blocker, but richer IL notes in-file would improve auditability."},
    ]
    res["findings"] = findings
    res["summary_for_report"] = {
        "fresh_baseline_before": {"errors": 13389, "files_with_errors": 122, "files_zero_error": 266, "zero_error_zero_markers_true": 245, "zero_error_zero_markers_field": 249, "markers_total": 24393, "hard_markers": 0},
        "fresh_baseline_after": {"errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "zero_error_zero_markers_true": 271, "zero_error_zero_markers_field": 275, "markers_total": 23496, "hard_markers": 0},
        "tam13_delta_errors": -540, "tam13_delta_markers": -897, "tam13_targets_clean": "26/26", "tam13_regressions": 0,
        "tam13_manifest_numeric_match": "26/26", "tam13_manifest_hash_match_lf": "19/26", "tam13_manifest_hash_match_crlf": "7/26",
        "blockers_match": "4/4", "tree_after_equals_baseline_wave3": "388/388",
        "tam12_candidate_payload": "447/447 sha+bytes, 452 bundle entries verified, 6 deletions, 5 labels, 2 replacements",
        "wave3_inventory": "71 canonical (all branch blobs verified; 0 dups; 0 collisions with tam13; 0 identical to baseline) + 2 helper-only verified; agent-43 candidate 542/542 files match manifest (71/71 canonical, excludes helper-only 2)",
        "pushlist_vs_rev3": "97 override files (90 add, 7 modify) + manifest.json + README.md = 99 changed files (workflow unchanged in a43 candidate; should be bumped -> 100); exact match to agent-43 pushlist",
        "pushlist_vs_assumed_rev4": "71 override files (66 add, 5 modify) + manifest.json + README.md + workflow bump = 74 changed repo files; helper-only 2 adds -> 76; missing fixtures 3 -> 79 (if F56-01 fixed)",
        "merged_71_recompile_independent": "6612e / 40 files / 348 zero-error / 342 true zero+0mk / 12607mk - matches agent-43/48/a49",
    }
    (WORK / "baseline_audit_final.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote baseline_audit_final.json", (WORK / "baseline_audit_final.json").stat().st_size, "bytes")
    print(json.dumps(res["summary_for_report"], indent=1))


if __name__ == "__main__":
    main()
