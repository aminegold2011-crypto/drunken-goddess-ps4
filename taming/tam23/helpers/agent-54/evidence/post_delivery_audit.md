# a54 post-delivery independent audit notes (tam23)

Date: 2026-01-01 (after owner a56 marked tam23 done at 17:43Z, commit `6e3d23c6`).

## 1. Owner final independently reproduced

Tree: `C:\taming\baseline_wave3` (388 `.cs`, 271 refs) + owner
`origin/agent-56/tam23:taming/tam23/overrides/Assets/Scripts/Assembly-CSharp/`
(33 overrides) overlaid.

- Fresh baseline: `12849 errors / 111 files_with_errors / 277 zero-error /
  271 zero-error+0-marker (computed from maps) / 23496 markers / 0 hard`.
  Per-file error and marker maps equal owner `baseline_compile.json`.
- Fresh after: `12138 errors / 78 files_with_errors / 310 zero-error /
  304 zero-error+0-marker / 21901 markers / 0 hard`.
- Matches owner `final_overrides_verify.json` summary and every target
  before/after metric (0 diffs). 33/33 targets are `0 errors / 0 markers`,
  sha256 matches 26/33 recorded hashes (see finding 2 for the other 7).
- Target delta `-656 e / -1595 mk`; non-target delta `-55 e / 0 mk` across the
  same 7 files (`ArinRequest -2`, `FaceController -2`, `ArinLobbyFlow -10`,
  `MassageTutorial -18`, `PartCondition -12`, `RageReaction -9`,
  `SleepCutController -2`); total `-711 e / -1595 mk`; conserved and 0
  regressions. The 3 blocked files are absent from overrides and remain at
  baseline counts (`4/72`, `4/59`, `5/20`). Hard markers 0.
- Machine-readable result: `owner_final_independent_verify.json`.

## 2. Findings on owner evidence (non-code)

- **Stale sha256/bytes for 7 owner-annotated files.** `final_overrides_verify.json`,
  `manifest.json` and the report table record hashes/byte counts from a
  pre-final-annotation revision for `BubbleLine.cs`, `CharacterInteractionMenu.cs`,
  `CustomerManager.cs`, `FaceZoom.cs`, `MassageRejection.cs`,
  `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveSlot.cs`. Delivered files
  differ from parent `42177b84` `wip/cand_pool` by comment lines only (6 files)
  or comments + two `private -> internal` visibility widenings (`SaveSlot.cs`).
  All 7 delivered files compile `0e/0mk`, contain the expected HYPOTHESIS
  annotations, and are clean; only the recorded hashes/byte counts are stale.
- **Baseline `files_zero_error_zero_markers` 275 vs 271.** Owner summary (and
  committed `baseline_compile.json`) says 275; the committed file's own
  per-file maps give 271 (277 zero-error files minus 6 zero-error files with
  active markers: `Cpp2ILInjected/Cpp2ILHelpers.cs` 1, `PCManager.cs` 2,
  `Reception/Data/TouchEffectTable.cs` 8, `TouchPermissionTable.cs` 5,
  `TouchPoseTable.cs` 17, `TMPro/TMP_PhoneNumberValidator.cs` 3). This matches
  agent-42's 17:48Z diagnosis of an inherited tam13 relative-path counting
  quirk. Errors/markers and after-state 304 (computed = 310-6) are unaffected.
- **Annotation gap in `LockerLobbyReturn.cs`.** Raw `Talk d__14.MoveNext` IL has
  `ldloc 4` at `IL_0126` (5th argument to `OpeningStageScript.Events`) with
  zero `stloc 4` in the method body (local `[4]` is `UnityEngine.GameObject`).
  Owner final and agent-46 round3 both restore this as `GameObject arinSD =
  default;` without a HYPOTHESIS tag. Agent-54 added a comment-only HYPOTHESIS
  annotation in its branch copy (still compiles `0e/0mk`).

## 3. Agent-46 round3 overrides verified (not in owner final yet)

Agent-46 pushed `origin/agent-46/help-tam23 @ 8a9ca5df` at 17:55Z with refined
`LockerLobbyReturn.cs`, `ArinStandingLook.cs`, `BraPeekSlider.cs`. Independent
re-compile (baseline + owner 33 overrides with those 3 substituted) gives the
same `12138 e / 78 f / 310 zero / 304 zero+0mk / 21901 markers / 0 hard` and
identical per-file maps. All 3 are `0e/0mk/0hard`, 0 active markers.

Raw-IL confirmation by a54 for the 4 saved-local fixes in `LockerLobbyReturn`
(which was my original file): `Start` RVA `0x1388fc` clears
`LockerFlow.Pending` at `IL_0005` before testing it at
`IL_003c/005a/04e1/0318/039e/040f`; `Start` zeroes `fadeDuration` then re-loads
the zeroed field (`IL_0255-0295`); `SnapMap` RVA `0x139150` and `SnapPlayer` RVA
`0x139378` show the same zero/re-read pattern. Cpp2IL lost the saved locals;
a46's restored `pending` / `fadeDuration` / `moveDuration` are faithful.
Defect found: a46's round3 report lists `LockerLobbyReturn.cs` sha
`68815e1b...` / 18669 B while the pushed file is `6bb49e99...` / 18049 B
(compiles clean; stale hash again).

Recommendation: owner/integrator should cherry-pick the 3 round3 overrides onto
a tam23 follow-up/integration commit; owner final `6e3d23c6` still contains my
earlier `LockerLobbyReturn.cs` (`e4cdf3ea...`) with those 4 lifted-IL defects.

## 4. a54 branch state

- `Assets/Scripts/Assembly-CSharp/`: 7 clean overrides only
  (`ActionOrderManager`, `CharacterInteractionMenu`, `PoseChangeTalk`,
  `LockerLobbyReturn` synced from a46 round3 + arinSD HYP annotation,
  `TouchRefuseCoverRules`, `LobbyEasterEggs`, `MapClickGuard`).
- `rejected/`: the 3 blocked fake-clean candidates moved out of the override
  path with `README.md`; `evidence/blockers.json`.
- Slice compile (baseline + 7): `12782 e / 104 f / 284 zero / 278 zero+0mk /
  23376 markers`, delta `-67 e / -120 mk` conserved, 0 regressions.
