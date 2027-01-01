"""tam24 evidence assembly: blockers.json, validation.log, evidence README, copies."""
import json, shutil, hashlib, subprocess
from pathlib import Path

WORK = Path(r"C:\dgps4-a41\work\tam24")
REPO = Path(r"C:\dgps4-a41\repo")
EV = REPO / "taming" / "wave3" / "evidence"
TOOLS = REPO / "taming" / "wave3" / "tools"
FV = WORK / "final_verify"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

ver = json.loads((FV / "verification.json").read_text(encoding="utf-8"))
remaining = {r["file"]: r for r in ver["remaining"]}
final = json.loads((WORK / "final_overrides.json").read_text(encoding="utf-8"))

CLUSTERS = {
    "tam16": {"files": ["Reception/Controllers/CommandExecutor.cs", "MassageTutorial.cs"],
              "note": "tam16 owner blockers (targets list includes CommandExecutor + MassageTutorial + delivered MeasureDetailPage); taming/tam16/evidence/blockers.json"},
    "tam18": {"files": ["WRMY/Legal/BuyFullVersionMenu.cs", "SleepCutController.cs", "TooltipPanel.cs",
                        "VoiceReferenceReel.cs", "LockerMiniGame/LockerGameManager.cs"],
              "note": "tam18 0-override documented blockers (5 cluster-D files, 216 hard IL-loss notes); origin/agent-6/tam18:taming/tam18/evidence/blockers.json; all 5 verified blocked by a49/a42"},
    "tam19": {"files": ["ResultPanel.cs", "WRMY/Lobby/HStatusPage.cs", "WRMY/Lobby/TimeSlotCard.cs",
                        "ArinMood.cs", "WRMY/Lobby/ProfileArinLook.cs", "S1Massage.cs"],
              "note": "tam19 delivered 0 overrides, no blockers.json and a pending-finalization stub report (879 B); branch done record unsupported; all 6 cluster-E files remain at baseline counts (1178 errors / 1926 markers) and must be reopened"},
    "tam21": {"files": ["Reception/Controllers/GuestController.cs", "SelfActions.cs", "FaceController.cs", "SRouteMassage.cs",
                        "WRMY/Lobby/LobbyToast.cs", "MassageEnding.cs", "WRMY/Lobby/XwitterFeed.cs", "WRMY/Lobby/FertilityCycle.cs",
                        "WRMY/Lobby/EEPRoomTooltip.cs", "ActionEntryButton.cs", "DialogueTrigger.cs", "PartCondition.cs",
                        "WRMY/Lobby/LobbyCuts.cs"],
              "note": "tam21 owner evidence/blockers.json documents 15 cluster-G targets: 2 delivered (SensitivityPage, MeasureDatabasePage), 13 remain blocked"},
    "tam20": {"files": ["BodyPoseController.cs", "WRMY/Lobby/FertilityPage.cs"],
              "note": "tam20 owner residual targets (plus RageReaction.cs delivered by helper a42 and integrated; PartCondition.cs listed under tam21)"},
    "tam22": {"files": ["SMMassage.cs", "UIManager.cs", "LockerMiniGame/ArinLobbyFlow.cs",
                        "Reception/Controllers/PlayerActionSequencer.cs"],
              "note": "tam22 4 remaining of 30 targets: not delivered on any pushed branch (355 baseline errors / 698 markers per a42/a46); OpeningIntro.cs (a55) and OptionButtons.cs (a53) were delivered late and integrated here (26/30 verified); owner board done/tam22 @ 19:17Z was premature"},
    "tam23": {"files": ["WRMY/Lobby/MeasureBody.cs", "Reception/Controllers/DanaArmSelector.cs", "Reception/Utils/GuestDebugUI.cs"],
              "note": "tam23 3 blocked cluster-I targets: helper round-1 candidates compiled 0e/0mk only due to corrupted lifted IL (fake-clean) and are quarantined (rejected); recorded in origin/agent-56/tam23:taming/tam23/evidence/blockers.json"},
    "baseline-marker-only": {"files": ["Reception/Data/TouchPoseTable.cs", "Reception/Data/TouchEffectTable.cs",
                                        "Reception/Data/TouchPermissionTable.cs", "TMPro/TMP_PhoneNumberValidator.cs",
                                        "PCManager.cs", "Cpp2ILInjected/Cpp2ILHelpers.cs"],
                             "note": "6 zero-error files that still carry active markers in the post-tam13 baseline (36 markers total); why tam13's scalar 275 is really 271 zero-error+0-marker"},
}
assigned = set()
for c in CLUSTERS.values():
    for f in c["files"]:
        assert f in remaining, f
        assigned.add(f)
unassigned = sorted(set(remaining) - assigned)

blockers = {
    "schema": "tam24-wave3-blockers/1",
    "task": "tam24",
    "summary": {
        "merged_after": ver["after"], "merged_before": ver["before"], "delta": ver["delta"],
        "remaining_unresolved_files": len(remaining),
        "remaining_files_with_errors": sum(1 for r in remaining.values() if r["errors"] > 0),
        "remaining_marker_only_zero_error_files": sum(1 for r in remaining.values() if r["marker_only_zero_error"]),
        "remaining_total_errors": sum(r["errors"] for r in remaining.values()),
        "remaining_total_markers": sum(r["markers"] for r in remaining.values()),
    },
    "quarantined_rejected_overrides": [
        {"file": "WRMY/Lobby/MeasureBody.cs", "baseline_errors": 4, "baseline_markers": 72,
         "candidate_sha256_lf": "faba7f89912c7db68be0ef6fc84f3ed0512000ee0987ef4cfecfb61329bd4bb5",
         "reason": "tam23 helper a54 round-1 candidate was fake-clean (corrupt cast/return/zero-clamp logic, 0 HYPOTHESIS tags); not in owner tam23 overrides and excluded from candidate", "in_candidate": False},
        {"file": "Reception/Controllers/DanaArmSelector.cs", "baseline_errors": 4, "baseline_markers": 59,
         "candidate_sha256_lf": "dbcc11ddaca212c6f326062ac38413e395101fc35dd32db628ae97ad4227e1bb",
         "reason": "tam23 helper a54 round-1 candidate fake-clean (blocked IL loss); excluded", "in_candidate": False},
        {"file": "Reception/Utils/GuestDebugUI.cs", "baseline_errors": 5, "baseline_markers": 20,
         "reason": "tam23 helper round-1 candidate fake-clean (blocked IL loss); excluded", "in_candidate": False},
    ],
    "post_owner_fixes": [
        {"file": r["rel"], "owner_sha256": r["owner_override_sha256"], "canonical_sha256": r["sha256"],
         "canonical_branch": r["provenance"], "canonical_commit": r["provenance_commit"],
         "reason": r["post_owner_fix"]["reason"],
         "single_fix_check_clean": ver["single_file_fixed_checks"][r["rel"]]["clean_single"]}
        for r in final if r.get("post_owner_fix")
    ],
    "manifest_and_metric_findings": {
        "tam13_metric_275_vs_271": "compile_real.py's files_zero_error_zero_markers scalar can miscount keys when cwd causes relative/absolute per_file key mismatch; true intersection is 277 zero-error minus 6 marker-only files = 271 baseline (344 after wave-3).",
        "tam23_stale_manifest_hashes": {
            "note": "7 tam23 evidence/manifest.json sha256/bytes entries are stale vs committed override blobs (owner post-manifest edits); committed blobs were audited, compiled 0e/0mk and are authoritative in candidate manifest",
            "files": ["BubbleLine.cs", "CharacterInteractionMenu.cs", "CustomerManager.cs", "FaceZoom.cs",
                      "MassageRejection.cs", "Reception/Controllers/DanaAssShakeVisual.cs", "SaveSlot.cs"]},
        "tam18_stale_manifest_hashes": "a42 found tam18 manifest hashes differ from CRLF/LF conversion only; blocker counts verified against fresh baseline",
    },
    "helper_cross_checks": {
        "agent-43": "independent all-71 compile: 12849->6612e/12607mk (71/71 targets clean, 0 reg, conservation exact -6237/-10889); confirmed 271 baseline; 69/71 solo-clean, 2 documented pairs",
        "agent-48": "independent baseline rebuilt byte-identical; all-71 compile 6612e/12607mk, 49? targets clean 0 reg",
        "agent-49": "independent tam22 24 reproduces owner numbers; found M1Massage missing ctor; all-73 (incl helper-only) 12849->6349e/12092mk; tam18 5 blockers verified; tam19 stub/no delivery",
        "agent-42": "independent tam22 + OpeningIntro 25: 12849->10898e/19847mk; M1Massage ctor bug; tam18/tam19 audit; tam23? n/a",
        "agent-46": "tam24 helper report recommends 74-file merge: tam23 round3 IL fixes for LockerLobbyReturn saved-locals, ArinStandingLook Child deref/ref cache, BraPeekSlider annotations; adds helper-only OptionButtons.cs (a53, solo 12756e/23321mk, target -93e/-175mk) and 5-defect raw-IL fix for tam17 OpeningStageScript.cs (a50); tam18/tam19 cross-ref",
        "agent-50": "tam17 helper: 5 raw-IL-confirmed defects in owner OpeningStageScript.cs (Switch bool boxing, Jolt/Whoosh Nudge defaults, ApplyEffect empty line, ShakesOnEntry IndexOf==-1) + fix c671ba3a compiling identically clean",
        "agent-55": "independently reviewed and confirmed tam17 OpeningStageScript 5 defects + fix (agent-55/help-tam17 @ e5b2a27e)",
    },
    "clusters": CLUSTERS,
    "unassigned_remaining": [
        {"file": f, "errors": remaining[f]["errors"], "markers": remaining[f]["markers"],
         "note": "not in tam16/18/19/20/21/22/23 residual lists; next-wave candidate"} for f in unassigned
    ],
    "remaining_detail": ver["remaining"],
}
(EV / "blockers.json").write_text(json.dumps(blockers, indent=1), encoding="utf-8")

# copy supporting raw results
shutil.copyfile(WORK / "single" / "single_results.json", EV / "single_file_results_prefixed.json")
shutil.copyfile(WORK / "single" / "single_results.json", EV / "single_file_results_owner_versions.json")
shutil.copyfile(WORK / "final_verify" / "verification.json", EV / "verification.json")
shutil.copyfile(WORK / "final_verify" / "baseline_ranking.json", EV / "baseline_ranking.json")
shutil.copyfile(WORK / "final_verify" / "error_ranking.json", EV / "error_ranking.json")
shutil.copyfile(WORK / "redflag_scan.json", EV / "redflag_scan_owner_versions.json")
shutil.copyfile(WORK / "cand_apply_test" / "verify_candidate.json", EV / "candidate_apply_test.json")
if (FV / "opt_solo_result.json").exists():
    shutil.copyfile(FV / "opt_solo_result.json", EV / "optionbuttons_solo_check.json")
if (WORK / "merged" / "pair_verification.json").exists():
    shutil.copyfile(WORK / "merged" / "pair_verification.json", EV / "pair_checks.json")
shutil.copyfile(WORK / "baseline_rebuild_diff.json", EV / "baseline_rebuild_proof.json")
if (WORK / "inventory.json").exists():
    shutil.copyfile(WORK / "inventory.json", EV / "wave3_owner_inventory.json")
# remove redundant copy
(WORK / "single" / "single_results.json").exists() and (EV / "single_file_results_prefixed.json").unlink()

# validation.log
lines = []
lines.append("tam24 wave-3 verification validation log (owner agent-41)")
lines.append("generated: 2027-01-01 (UTC)  host: Windows RDP a41  compile: Roslyn csc 10.0.405 via tam13 compile_real.py")
lines.append("compile_real.py sha256: " + sha(Path(r"C:\taming\tools\compile_real.py")))
lines.append("")
lines.append("[1] baseline reconstruction raw388 + 4 parse fixtures + tam12 253 + tam13 26 -> baseline_wave3 710 files (388 cs + 322 meta); diffs vs canonical branches: 0")
lines.append("[2] baseline compile (FINAL): rc=1 sources=388 refs=271 errors=12849 files_with_errors=111 files_zero_error=277 zero_error_zero_markers=271 markers=23496 hard_markers=0")
lines.append("    marker-only zero-error files (6, 36 markers): " + json.dumps(ver["before"]["marker_only_zero_error_files"]))
lines.append("[3] single-file compile per override over baseline_wave3: 73 collected owner/helper candidate files compiled pre-fix; 71/73 clean solo immediately; DateSkipController solo=9e CS0122 (needs DateSkipSidePanel pair); SaveLoadPanel solo=2e CS0122 (needs SaveSlot visibility pair)")
lines.append("    helper-only OptionButtons.cs (a53 @ e1f74b7a) solo over baseline_wave3: 93e/175mk -> 0e/0mk, tree 12756e/110f/23321mk, 0 regressions (opt_solo_result.json)")
lines.append("    single_file_results_owner_versions.json + per-file logs in work/tam24/single/results (not committed); documented coupling pairs pair_checks.json: DateSkipController+DateSkipSidePanel clean (both 0e/0mk/0hard), SaveLoadPanel+SaveSlot clean (both 0e/0mk/0hard)")
lines.append("[4] post-owner fixes single-file compile over baseline_wave3 (incl. tam17 OpeningStageScript 5-defect raw-IL fix):")
for k, v in ver["single_file_fixed_checks"].items():
    lines.append("    %-40s %s -> %s clean=%s regressions=%s/%s" % (k, v["before"], v["after"], v["clean_single"], v["non_target_error_regressions"], v["non_target_marker_regressions"]))
lines.append("[5] full merged compile of 74 canonical overrides over baseline_wave3 (388 sources, 271 refs):")
lines.append("    BEFORE: errors=12849 files_with_errors=111 zero_error=277 zero_error_0marker=271 markers=23496 hard=0")
lines.append("    AFTER : errors=%d files_with_errors=%d zero_error=%d zero_error_0marker=%d markers=%d hard=%d" % (
    ver["after"]["errors"], ver["after"]["files_with_errors"], ver["after"]["files_zero_error"],
    ver["after"]["files_zero_error_zero_markers"], ver["after"]["markers_total"], ver["after"]["hard_markers_total"]))
lines.append("    DELTA : errors=%+d markers=%+d hard=%+d" % (ver["delta"]["errors"], ver["delta"]["markers"], ver["delta"]["hard_markers"]))
lines.append("    conservation: " + json.dumps(ver["conservation"]))
lines.append("    non-target improvements (%d error / %d markers): %s" % (
    ver["conservation"]["non_target_error_improvement"], ver["conservation"]["non_target_marker_improvement"],
    json.dumps(ver["non_target_improvements"])))
lines.append("    regressions: errors=%s markers=%s hard=%s" % (ver["non_target_error_regressions"], ver["non_target_marker_regressions"], ver["non_target_hard_regressions"]))
lines.append("    targets clean: %d/74; by task: %s" % (ver["overrides"]["clean"], json.dumps(ver["overrides"]["by_task"])))
lines.append("    helper-only canonical overrides: %s" % ", ".join(ver["overrides"]["helper_only"]))
lines.append("    post-owner fixes applied: %s" % ", ".join(ver["overrides"]["post_owner_fixes"]))
lines.append("    HYPOTHESIS label lines across 74 overrides: %d; active markers in overrides: 0" % ver["overrides"]["hypothesis_lines_total"])
cat = json.loads((EV / "candidate_apply_test.json").read_text(encoding="utf-8")) if (EV / "candidate_apply_test.json").exists() else {}
lines.append("[6] candidate overlay apply test (scripts/taming/apply_taming_overlay.py): rc=%s overlay=540 files/4905146 bytes applied_cs=%s hash_mismatches=%d; baseline_wave3 + candidate vs verified merged tree cs diffs=%d" % (
    cat.get("apply_rc"), cat.get("applied_cs"), len(cat.get("applied_hash_mismatches") or []), len(cat.get("baseline_plus_candidate_vs_merged_tree_cs_diffs") or [])))
lines.append("[7] error ranking after wave-3 (remaining top files):")
for r in ver["remaining"][:20]:
    lines.append("    %-55s %4de %5dm%s" % (r["file"], r["errors"], r["markers"], "  [marker-only]" if r["marker_only_zero_error"] else ""))
lines.append("    ... %d unresolved files total (%d error files = %d errors; %d marker-only zero-error files = %d markers)" % (
    len(ver["remaining"]), blockers["summary"]["remaining_files_with_errors"], blockers["summary"]["remaining_total_errors"],
    blockers["summary"]["remaining_marker_only_zero_error_files"],
    sum(r["markers"] for r in remaining.values() if r["marker_only_zero_error"])))
pl = json.loads((EV / "pushlist.json").read_text(encoding="utf-8"))
lines.append("[8] pushlist: vs tam12 candidate base changed=%d (added=%d, modified=%d); vs MDRG tam12/candidate @ 92e9bda107 (rev4 = tam12+tam13) changed=%d (added=%d, modified=%d)" % (
    pl["vs_tam12_base"]["summary"]["changed"], pl["vs_tam12_base"]["summary"]["added"], pl["vs_tam12_base"]["summary"]["modified"],
    pl["vs_mdgr_rev4_92e9bda107"]["summary"]["changed"], pl["vs_mdgr_rev4_92e9bda107"]["summary"]["added"], pl["vs_mdgr_rev4_92e9bda107"]["summary"]["modified"]))
lines.append("[9] helper independent cross-checks: a43 all-71 6612e/12607mk 71/71 clean conservation exact; a48 same 6612e/12607mk; a49 all-73 6349e/12092mk matching owner result; a42 25 tam22 10898e/19847mk; a46 recommended 74 (OptionButtons + OpeningStageScript fix) + round3 fixes; a50/a55 OpeningStageScript 5 IL defects confirmed; all confirm baseline 12849/111/277/271/23496/0")
lines.append("")
lines.append("NOTE: host Roslyn harness only; Unity iOS build/device/emulator PASS not claimed.")
(EV / "validation.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

readme = """# Taming wave-3 merged evidence (tam24, owner agent-41)

Independent verification of all wave-3 Assembly-CSharp overrides over the clean
post-tam13 baseline (`baseline_wave3`: raw388 + 4 parse fixtures + tam12 253 +
tam13 26 = 388 sources, 271 refs). Host Roslyn csc 10.0.405 via tam13
`compile_real.py`; no Unity/device build claimed.

## Headline

| metric | baseline (after tam13) | merged wave-3 (74 overrides) | delta |
|---|---:|---:|---:|
| errors | 12,849 | 6,256 | -6,593 |
| files with errors | 111 | 37 | -74 |
| zero-error files | 277 | 351 | +74 |
| zero-error + 0 markers (true) | 271 | 345 | +74 |
| active markers | 23,496 | 11,917 | -11,579 |
| hard markers | 0 | 0 | 0 |

- 74/74 canonical overrides compile 0 errors / 0 active markers / 0 hard markers
  in the merged tree; exact delta conservation; 0 regressions in other files;
  the only 74 changed files are exactly the 74 targets.
- 71 owner-branch overrides + 3 helper-only canonical overrides
  (`RageReaction.cs` a42/help-tam20, `WRMY/Opening/OpeningIntro.cs`
  a55/help-tam22, `OptionButtons.cs` a53/help-tam22) + 5 post-owner fidelity
  fixes integrated (M1Massage ctor initializers from a49/help-tam24;
  LockerLobbyReturn saved locals, ArinStandingLook Child deref/ref cache,
  BraPeekSlider annotations from a46/help-tam23 round3; OpeningStageScript
  5 raw-IL defects from a50/help-tam17).
- Non-target cascade improvement: -47 errors across 6 files (ArinRequest -2,
  FaceController -2, LockerMiniGame/ArinLobbyFlow -10, MassageTutorial -18,
  PartCondition -13, SleepCutController -2); 0 marker changes.
- 43 unresolved files remain: 37 error files (6,256 errors) and 6 marker-only
  zero-error files (36 markers). See `blockers.json`, `error_ranking.json`.
- Metric correction: tam13's scalar `275 zero-error+0-marker` is a key-prefix
  artifact; the true baseline intersection is 271 (277 zero-error minus 6
  marker-only files); after wave-3 it is 345 (351 minus the same 6).

## Files

- `compile_before.json`, `compile_after.json` — normalized per-file Roslyn
  errors/markers (post-tam13 baseline; final merged wave-3 tree).
- `verification.json` — full audit: before/after, delta conservation, 74
  per-override rows (sha256/bytes/before/after/HYPOTHESIS/post-owner fix),
  non-target improvements/regressions, fixed single-file checks, remaining list.
- `override_audit.json` — per-override audit table (74 rows).
- `manifest.json` / `candidate_manifest.json` — candidate payload manifest is
  also at `../candidate/taming-overrides/manifest.json` (overlay_revision 5);
  `candidate_manifest.json` hashes all 545 candidate files.
- `blocks.json` — see `blockers.json`: quarantined/rejected candidates,
  post-owner fixes, manifest findings, helper cross-checks, remaining files by
  cluster (tam16/18/19/20/21/22/23 + 6 marker-only files + unassigned 2).
- `error_ranking.json`, `baseline_ranking.json` — remaining/baseline rankings.
- `pushlist.json` — diff vs tam12 candidate base (83a54ad0) and vs MDRG
  `tam12/candidate @ 92e9bda107` (rev4), plus overlay metadata refresh notes.
- `single_file_results_owner_versions.json`, `redflag_scan_owner_versions.json`
  — pre-fix owner-version single-file results and red-flag scan.
- `pair_checks.json` — documented coupling pair compiles (DateSkipController +
  DateSkipSidePanel; SaveLoadPanel + SaveSlot), both clean.
- `optionbuttons_solo_check.json` — tam24 owner solo compile of OptionButtons.cs.
- `candidate_apply_test.json` — apply_taming_overlay.py test proving candidate
  reproduces the verified merged tree.
- `validation.log` — exact counts/commands log.
- `baseline_rebuild_proof.json` — provenance proof of baseline_wave3.
- `wave3_owner_inventory.json` — owner-version override inventory.
- `../tools/` — tam13 calibrated `compile_real.py`, `verify_compile.py`,
  `build_manifest.py` + tam24 drivers (`tam24_build_final.py`,
  `tam24_run_final_verify.py`, `build_candidate.py`).
"""
readme = readme.replace("`blocks.json` — see `blockers.json`: ", "`blockers.json` — ")
(EV / "README.md").write_text(readme, encoding="utf-8")
print("evidence written")
print("unassigned remaining:", unassigned, [remaining[f] for f in unassigned])
print("quarantined check:", [f for f in ("WRMY/Lobby/MeasureBody.cs", "Reception/Controllers/DanaArmSelector.cs", "Reception/Utils/GuestDebugUI.cs") if f in remaining])
