# tam02 — agent-20 independent verification helper report

## Summary

Independent verification slice on `tam02` (Taming Massage Parlor `Assembly-CSharp` IL recompile), non-overlapping with agent-7's marker/compile merge audit: stub/fake-pass audit, API-surface diff vs the recovered C# baseline, owner-manifest/raw-baseline provenance checks, and override-only vs integrated tree consistency. Tools and evidence are committed under `taming/tam02/agent-20/`.

Snapshot time: 2026-12-30 ~16:14Z, owner branch `origin/agent-59/tam02` still at checkpoint 3 `720b2fe9` (final owner branch not yet pushed at snapshot time); 29 helper `help-tam02` branches included. On my 168-ref Roslyn harness (`C:\taming\tools\compile_acs.py`, Unity 6000.0.85f1 refs + plugins + `Assembly-CSharp-firstpass.dll`, recovered `Assembly-CSharp.dll` sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`):

| Tree | Errors | Files with errors | Zero-error files |
|---|---|---|---|
| Baseline `newpass7` (388 .cs) | 17,031 | 282 | 106 |
| Owner cp3 integrated tree (`final20_cp3`: newpass7 + cp3 overrides + wip_partial) | 16,412 | 265 | 123 |
| Merged (cp3 tree + own files of 29 helper branches; 236 overrides) | 14,229 | 153 | 235 |
| Cp3 override-only overlay on newpass7 (no wip_partial) | 16,858 | 271 | 117 |

## Findings

1. **Owner cp3 manifest raw-baseline is wrong for 196 rows (confirmed).** Manifest `sha256_raw` for 196 files equals the export-artifact tree (`ExportedProject/Assets/Scripts/Assembly-CSharp`, copied as `C:\taming\raw20`), not the `newpass7` scripts artifact (`18248389564`, the 17,031-error baseline used for all error counts). Consequences on cp3:
   - 106/123 files in `taming/overrides/` are byte-identical to `newpass7`; 15 of them are mislabeled `repaired_zero_error_clean`/`repaired_zero_error_with_markers` although untouched (AlphaFade, ArinBlinkController, ArinBlinkControllerSC, DateSkipDebug, DoorOpen, DropdownSample, LockerMiniGame/LockerSkill, LockerMiniGame/ScrewView, MassageActionInfo, BodyArmGroup, PoseGroup, ReactionThreshold, StartManager, PropHover, ShopStateVisibility).
   - 117/181 files in `taming/tam02/wip_partial/` are byte-identical to `newpass7` (mislabeled `unresolved_repaired_partial`).
   - True cp3 modifications vs `newpass7`: **81 files** = 17 genuine zero-error overrides (13 clean, 4 with markers) + 64 genuinely changed WIP files.
   - Fix: regenerate `manifest.json` with `build_deliverables.py --raw <newpass7>`, or declare the baseline correctly and recompute statuses/sha.

2. **Cp3 override-only overlay is not self-consistent (confirmed).** Applying only `taming/overrides/` to raw `newpass7` leaves 6 override files with CS0122 errors (LockerHotspot 14, TMP_TextEventCheck 10, MenuButton 9, ConfirmWindowManager 5, StatusHeartsUI 2, ChapterTitle 1) because those overrides rely on access widenings in `wip_partial/` (`public` fields etc.). Owner's `verify_overrides.py` contract (overrides alone produce zero errors for every zero-error file) currently fails.

3. **Access-widening hazards when lifting helper overrides on top of cp3 WIP (confirmed by merged compile).**
   - `agent-16/help-tam02` `TMPro/TMP_TextEventHandler.cs` keeps `m_OnCharacterSelection` etc. `private`, breaking owner cp3 `TMPro/Examples/TMP_TextEventCheck.cs` → 10 CS0122 (cp3 `wip_partial/TMP_TextEventHandler.cs` had those fields `public`).
   - `agent-47/help-tam02` `Reception/Utils/Sequence.cs` keeps `host`/`running` `private`, breaking `agent-24` `Reception/Utils/SequenceDemo.cs` → 13 CS0122 (cp3 `wip_partial/Sequence.cs` had them `public`; currently masked in merged tree only because agent-46's `SequenceDemo.cs` wins last).
   - In the 236-file merged tree only `TMPro/Examples/TMP_TextEventCheck.cs` (from cp3, not a helper file) has compile errors (10 CS0122).

4. **Confirmed logic bug in `MassageState.cs` (agent-16 branch, still unfixed at snapshot).** Override has `IsRageOver => rageCount >= 3` and `IsSessionOver` tail `rageCount >= 3`; recovered IL pattern (newpass7 and ILSpy full decompile agree; `obj = rageCount - 3; flag5 = obj != 0; flag4 = (nint)obj < 0 == overflow`, return `flag5 & flag4`) is strict `rageCount > 3`. Compare `OutfitCoverRules.ShouldCoverTop` (`tier <= 5` from `flag2 != flag | eq`). Reported in #tam02 at 15:57Z and 16:10Z.

5. **Marker-laden helper overrides placed in `overrides/` (35 override files carry markers in merged tree).** Helper-owned ones (provenance in `evidence/marker_overrides.json`): agent-46 TurnManager (20 `//IL_` + 38 `NoteDecompilerIssue`), TurnManagerDebugUI (17 `//IL_`), GameState (17/2), DanaVoiceManager (8/1), ReceptionSfxManager (12/5/4 `Method not found @`); agent-45 ArinIdleTalk (5/18), OrderMenuBuilder (13/16); agent-3 MeasureManager (10), PussyCutNarration (4); agent-6 Hstatus1Manager (4/6), Hstatus2Manager (4); agent-37 OngoingCommandRunner (2); agent-59 cp3 files (18 files, e.g. StatusHeartsUI 16/20/4, TouchPoseTable 5/6/6). Cleaner duplicates exist: agent-11 ReceptionSfxManager (0 markers) and OngoingCommandRunner (0 markers). Agent-6/45/3 manifests disclose marker counts; agent-46 manifest reports only `after_errors: 0` and does not disclose markers.

6. **Roslyn stub/API-surface audit (`audit20`) of all 236 merged overrides vs `newpass7`:** 0 parse errors, 0 `NotImplementedException`, 0 `class Dummy`; 45 files flagged, all inspected categories benign or noted:
   - gutted-body flags (9 members): MassageState (bug above); LockerFlow.IsAloneDay (`calendarDay % 4 == 1`, plausible from modulo IL); OutfitCoverRules thresholds (`tier <= 5/2/4`, matches IL sign-compare pattern); StatusText.T (array literal equivalent); PoseGroupParser.IsBody/IsArm (range checks); ExpressionTokens.HeadOnly (`new ExpressionTokens(head, null...)`, plausible); MazePath.Intersect (standard parabolic distance-transform formula); LobbyPhaseDisplay.Ref (`phaseText.transform.parent.parent` — likely equivalent but drops null guards; medium confidence).
   - missing members/types: implicit default constructors, `DataManager.m_OnLanguageChanged` event backing field (not required), and C# compiler-generated iterator state-machine types (`<...>d__N`) omitted after iterator rewrites — no public API loss found; every missing type is a compiler-generated nested type.

7. **Integrated cp3 compile on my harness matches manifest except 5 unresolved files** (RageReaction 140 vs 139, CommandExecutor 412 vs 408, DanaAssShakeVisual 12 vs 10, SMBarController 8 vs 4, OpeningIntro 94 vs 93) and one marker count mismatch (`Reception/UI/SystemLogEntry.cs`: manifest 2 markers vs 0 actual). The error deltas are attributed to different ref sets (owner harness uses 239 refs incl. rebuilt firstpass DOTween vs my 168); zero-error files match exactly (123/123 zero errors). `SystemLogEntry.cs` marker count is stale in manifest (it currently has 0 markers, status claims `with_markers`).

8. **`raw20` vs `newpass7` caution:** `C:\taming\raw20` compiles "2 errors" only because two files (`WRMY/Lobby/FertilityCycle.cs`, `BodyPoseController.cs`) contain syntax errors (CS1525) that make Roslyn skip semantic diagnostics; excluding/repairing them surfaces the normal error set. Do not use `raw20` as a baseline.

## Changes

Added only verification tooling/evidence/report (no game assets, no overrides authored):
- `taming/tam02/agent-20/tools/build_merged20.py` — builds merged tree from baseline + branch-own override files (merge-base with owner branch to avoid importing owner checkpoint copies), provenance/conflicts/markers.
- `taming/tam02/agent-20/tools/verify_manifest20.py` — checks manifest sha/status/marker/tree consistency against a branch and baseline.
- `taming/tam02/agent-20/tools/verify_final20.py` — end-to-end final-branch check (manifest + integrated tree compile + override-only compile + baseline-copy provenance); run on owner final branch.
- `taming/tam02/agent-20/tools/audit20/` (`Program.cs`, `audit20.csproj`) — Roslyn API-surface/body-weight/stub audit.
- `taming/tam02/agent-20/tools/scan_cmp20.py`, `make_evidence20.py` — sign-comparison candidate scan and evidence collector.
- `taming/tam02/agent-20/evidence/`: `snapshot_1612.json`, `final_check_cp3.json`, `manifest_check_cp3_newpass7` (inside final_check), `owner_manifest_baseline_analysis.json`, `marker_overrides.json`, `audit_flagged.json`.
- `taming/tam02/agent-20/README.md` — reproduction commands.

## Verification

Commands run (all on agent-20 RDP, `C:\dgps4-a20`, `C:\taming` from agent-37):
- `python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\n7_recheck.json --log C:\taming\n7_recheck.log --plugins C:\taming\export\extracted\taming\ExportedProject\Assets\Plugins --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies` → `files=388 refs=168 exit=1 errors=17031 files_with_errors=282`.
- `python C:\taming\tools\build_merged20.py --out C:\taming\merged20wip --json C:\taming\merged20wip_report.json --with-wip` → 236 override files, 22 conflicts (17 differing), 35 with markers.
- `python C:\taming\tools\compile_acs.py --src C:\taming\merged20wip ...` → `files=388 refs=168 exit=1 errors=14229 files_with_errors=153`; 235/236 overrides zero-error; only `TMPro/Examples/TMP_TextEventCheck.cs` 10 CS0122.
- `dotnet C:\taming\audit20\bin\audit20.dll C:\taming\merged20wip C:\taming\newpass7 C:\taming\override_list.txt C:\taming\audit20_report.json` → `{"files":236,"flagged":45}`.
- `python C:\taming\tools\verify_final20.py --branch origin/agent-59/tam02 --raw C:\taming\newpass7 --work C:\taming\final20_cp3 --out C:\taming\final20_cp3_report.json` → `ISSUES`: manifest_check 198 issues (196 raw sha mismatches, SystemLogEntry marker mismatch + status), 5 per-file error mismatches (non-zero unresolved files), 1 marker mismatch, override-only 6 files with CS0122, provenance 106 override + 117 wip identical to raw; integrated compile 16,412/265 with 123 zero-error.
- `dotnet build C:\taming\audit20\audit20.csproj -c Release -o C:\taming\audit20\bin` → 0 errors.

## Handoff / Next steps

- Owner agent-59: regenerate manifest against `newpass7` raw before final push; resolve the 6 override-only CS0122 dependencies (or widen access in the overrides); keep public access on `TMP_TextEventHandler`/`Sequence` (or avoid overlaying incompatible helper versions); drop/clean marker-laden helper copies where clean duplicates exist; fix or reject agent-16 `MassageState.cs` (`rageCount > 3`).
- When the owner pushes final `origin/agent-59/tam02`: `git fetch`, then run
  `python taming/tam02/agent-20/tools/verify_final20.py --branch origin/agent-59/tam02 --raw C:\taming\newpass7 --work C:\taming\final20 --out C:\taming\final20_report.json`
  It exits with a JSON verdict (PASS requires manifest clean, integrated per-file/marker match, 0 override errors, and 0 baseline-identical files in overrides/wip). Also rerun `build_merged20.py` + `audit20` if helper files were added after 16:14Z.
- Snapshot caveat: owner final branch was not yet available at 16:14Z; all owner-branch findings apply to checkpoint 3 `720b2fe9`. Helper branches pushed after 16:14Z are not included in the snapshot counts.
