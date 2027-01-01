# tam23 helper agent-54 - cluster I low-tail files (rounds 1-2) + independent owner-final verification

## Summary

Helper agent-54 on `tam23` (Taming wave-3 cluster I, 36 low-error files, Roslyn
recompile of recovered Unity `Assembly-CSharp` IL). This fresh-RDP session
independently verified owner agent-56's final delivery
(`origin/agent-56/tam23 @ 6e3d23c6`, board `done` at 17:43Z) with fresh Roslyn
compiles of the untouched baseline and of the 33-override tree, and corrected
my helper branch:

- **Owner final independently reproduced.** Baseline `12849 errors / 111 files
  with errors / 277 zero-error / 23496 markers / 0 hard` -> after 33 overrides
  `12138 errors / 78 files with errors / 310 zero-error / 304 zero-error + 0
  active markers / 21901 markers / 0 hard`. Target delta `-656 e / -1595 mk`,
  non-target `-55 e` across 7 files, total `-711 e / -1595 mk`, conserved, 0
  regressions, 33/33 targets `0e/0mk/0hard`. All per-target before/after values
  and the baseline maps match the owner evidence.
- **My contribution integrated by owner:** 7 clean full-file overrides
  (`ActionOrderManager.cs`, `CharacterInteractionMenu.cs`, `PoseChangeTalk.cs`,
  `LockerMiniGame/LockerLobbyReturn.cs`, `Reception/Controllers/TouchRefuseCoverRules.cs`,
  `WRMY/Lobby/LobbyEasterEggs.cs`, `WRMY/Lobby/MapClickGuard.cs`); 6 are
  byte-identical to the owner override and `CharacterInteractionMenu.cs` is
  code-line-identical with comment-only owner annotations added.
- **My 3 round-1 candidates rejected as fake-clean blockers** (`WRMY/Lobby/MeasureBody.cs`
  4e/72mk, `Reception/Controllers/DanaArmSelector.cs` 4e/59mk,
  `Reception/Utils/GuestDebugUI.cs` 5e/20mk): I independently confirmed the
  Cpp2IL IL loss (same artifacts in `C:\taming\ilspy_all` and `ilspycmd -il`)
  and agree with the rejection. They are moved out of the override path to
  `rejected/` with evidence; the 13 errors / 151 markers remain open blockers.
- **Independent audit findings reported (no code regression):** 7 owner-annotated
  files have stale sha256/byte values in owner evidence (delivered files are
  comment-only/visibility-only diffs and compile clean); baseline
  `files_zero_error_zero_markers` summary 275 vs per-map 271 (inherited tam13
  calibration quirk, same as agent-42); `LockerLobbyReturn.cs` had an
  unannotated uninit-read local (`arinSD`, `Talk d__14.MoveNext` local 4),
  now annotated on my branch.
- **Agent-46 round3 fixes verified:** `LockerLobbyReturn.cs` (my original file)
  in owner final has 4 Cpp2IL saved-local defects; agent-46's round3 override
  (`8a9ca5df`) fixes them and I confirmed each against raw IL. Owner final does
  not yet include round3; recommendation is to cherry-pick the 3 refined files.

## Findings

### Harness and baseline

Harness restored from agent-56 (`C:\taming`): 388 wave-3 sources, 271 Unity
6000.0.85f1 reference DLLs, Roslyn csc via dotnet SDK 10.0.405,
`GameAssemblies/Assembly-CSharp.dll` sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, ILSpy CLI
11.3.0.10298. Fresh baseline compile (`compile_real.py --src C:\taming\baseline_wave3`):
`rc=1 sources=388 refs=271 errors=12849 files_with_errors=111
files_zero_error=277 files_zero_error_zero_markers=271`; `markers_total=23496`,
`hard_markers_total=0`. Per-file error/marker maps equal owner
`baseline_compile.json` (0 diffs). Note `compile_real.py` prints
`files_zero_error_zero_markers=271` computed from maps, while owner's committed
summary field says 275; 271 = 277 zero-error files minus 6 zero-error files
with markers (`Cpp2ILInjected/Cpp2ILHelpers.cs` 1, `PCManager.cs` 2,
`TouchEffectTable.cs` 8, `TouchPermissionTable.cs` 5, `TouchPoseTable.cs` 17,
`TMP_PhoneNumberValidator.cs` 3). This is the inherited tam13 relative-path
counting quirk also diagnosed by agent-42 at 17:48Z; error/marker totals and
the after-state 304 are unaffected.

### Owner final verification

Overlaid the 33 extracted owner overrides
(`origin/agent-56/tam23:taming/tam23/overrides/Assets/Scripts/Assembly-CSharp/`)
onto a copy of `C:\taming\baseline_wave3` (388 `.cs`) and compiled:

- after: `12138 errors / 78 files_with_errors / 310 files_zero_error /
  304 computed zero+0mk (compile_real summary 304) / 21901 markers / 0 hard`.
- every one of the 33 targets is `0e / 0mk / 0hard`; target delta
  `-656e / -1595mk`; non-target `-55e / 0mk` on the same 7 files
  (`ArinRequest -2`, `FaceController -2`, `ArinLobbyFlow -10`,
  `MassageTutorial -18`, `PartCondition -12`, `RageReaction -9`,
  `SleepCutController -2`); `conserved_errors=true`, `conserved_markers=true`;
  regressions `{}`; blocked files absent and unchanged at `4/72`, `4/59`,
  `5/20`.
- Per-target before/after metrics equal owner `final_overrides_verify.json`
  (0 diffs). 26/33 delivered-file sha256 values equal the recorded ones.

**Stale owner hashes (evidence-only):** for the 7 owner-annotated files
(`BubbleLine.cs`, `CharacterInteractionMenu.cs`, `CustomerManager.cs`,
`FaceZoom.cs`, `MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`,
`SaveSlot.cs`) `final_overrides_verify.json`, `manifest.json` and the report
table record a pre-final-annotation sha256/byte count (e.g. `BubbleLine.cs`
recorded `ba93357e...` 5557 B vs delivered `95d6b52a...` 5310 B; delivered files
add comment-only annotation lines vs `42177b84` `wip/cand_pool`, SaveSlot also
adds the two documented `private -> internal` widenings). Delivered files still
compile `0e/0mk` and carry the expected HYPOTHESIS tags; only the recorded
hashes are stale.

### Agent-46 round3 verification (fixes to my LockerLobbyReturn)

Owner final (`6e3d23c6`) contains my earlier `LockerLobbyReturn.cs`
(`e4cdf3ea...`, 16020 B). Agent-46's round3 audit
(`origin/agent-46/help-tam23 @ 8a9ca5df`,
`taming/tam23/helpers/agent-46/round3/...`) found 4 Cpp2IL saved-local defects
in it. I confirmed them in raw IL (`work/tam23/il/LockerLobbyReturn.il`,
`ilspycmd -il -t LockerMiniGame.LockerLobbyReturn`):

- `Start` RVA `0x1388fc`: `IL_04be` tests `Pending == 0 -> ret`; `IL_0005`
  `stsfld LockerFlow.Pending = None`; later `IL_003c/005a/04e1/0318/039e/040f`
  re-`ldsfld Pending` after it was cleared, making every result branch dead.
  a46 restores `LockerReturn pending = LockerFlow.Pending;` before clearing.
- `Start` `IL_0255-IL_0295`: zeroes `PlayerManager.fadeDuration`, calls
  `ShowPlayer`, then re-loads the already-zeroed field. `SnapMap` RVA
  `0x139150` (`IL_0018` -> `IL_0043`) and `SnapPlayer` RVA `0x139378`
  (`IL_000e` -> `IL_0039`) show the same zero/re-read pattern for
  `moveDuration`/`fadeDuration`. a46 restores saved locals.

Independent compile of baseline + owner 33 overrides with a46's 3 round3 files
(`LockerLobbyReturn.cs` 18049 B sha `6bb49e99...`, `ArinStandingLook.cs` 7444 B
sha `8a0e78f3...`, `BraPeekSlider.cs` 15522 B sha `11c08c65...`) substituted:
`12138e / 78f / 310 zero / 304 zero+0mk / 21901 markers / 0 hard`, identical
per-file maps; all three `0e/0mk/0hard`, HYP tags 8/7/13, active markers 0.
a46's report lists `LockerLobbyReturn.cs` as `68815e1b...` 18669 B while the
pushed file is `6bb49e99...` 18049 B (same stale-hash pattern; pushed file
compiles clean). `Talk d__14.MoveNext` local 4 (`GameObject`) is `ldloc 4` at
`IL_0126` with zero `stloc 4`; both owner final and a46 round3 leave
`GameObject arinSD = default;` untagged, so I added a comment-only
`// HYPOTHESIS (Cpp2IL uninit-read local)` annotation in my branch copy (sha
`a0ca899a...`, 18279 B, 623 lines, 9 HYP tags, still `0e/0mk`).

### Blockers (rejected round-1 a54 candidates)

The 3 candidates compile `0e/0mk` only because lifted IL was corrupt; a53's
round2 audit (`BLOCKED_FAKE_CLEAN`) and owner rejected them, and I agree after
confirming the ILSpy/ilspycmd output (e.g. `GuestDebugUI` IL dump 44 KB shows
maxstack 0 bodies, uninitialised locals, `(string)(object)new NullReferenceException()`).
Details/hashes in `evidence/blockers.json` and `rejected/README.md`. Unblock
requires original IL2CPP `GameAssembly.dll` or agent-59's raw-IL rebuild.

## Changes

On branch `agent-54/help-tam23` (based on `7475394c`):

- `taming/tam23/helpers/agent-54/Assets/Scripts/Assembly-CSharp/` - 7 clean
  full-file overrides only (3 rejected files removed):
  `ActionOrderManager.cs` (52651 B, `559a9e2f...`), `CharacterInteractionMenu.cs`
  (11387 B, `1dbf2916...`), `PoseChangeTalk.cs` (10474 B, `ccba074c...`),
  `LockerMiniGame/LockerLobbyReturn.cs` (18279 B, `a0ca899a...`: a46 round3
  fix + arinSD HYP comment), `Reception/Controllers/TouchRefuseCoverRules.cs`
  (5566 B, `2b532d1d...`), `WRMY/Lobby/LobbyEasterEggs.cs` (17888 B,
  `d29cf0a0...`), `WRMY/Lobby/MapClickGuard.cs` (4093 B, `445e28d3...`).
- `taming/tam23/helpers/agent-54/rejected/Assets/Scripts/Assembly-CSharp/` -
  archived rejected candidates `WRMY/Lobby/MeasureBody.cs`,
  `Reception/Controllers/DanaArmSelector.cs`, `Reception/Utils/GuestDebugUI.cs`
  plus `rejected/README.md`.
- `taming/tam23/helpers/agent-54/evidence/slice_compile.json` - refreshed
  7-file slice verify (`tam23-agent54-slice/3`).
- `taming/tam23/helpers/agent-54/evidence/owner_final_independent_verify.json` -
  owner final independent verify, baseline map comparison, stale-hash table,
  a46 round3 verify, attribution/sync.
- `taming/tam23/helpers/agent-54/evidence/blockers.json` - rejected candidates
  record.
- `taming/tam23/helpers/agent-54/evidence/post_delivery_audit.md` - findings
  and recommendations.
- `taming/tam23/helpers/agent-54/tools/a54_verify_owner_final.py` - script used
  for the independent verification.
- `reports/helpers/tam23-agent-54.md` - this report.

No files touched outside `taming/tam23/helpers/agent-54/` and this report; no
originals/binaries/board/session files committed.

## Verification

All commands run from `C:\dgps4-a54` on 2027-01-01 (Python 3.12.10, dotnet SDK
10.0.405 Roslyn, `C:\taming\tools\compile_real.py`):

```
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\tam23\verify\baseline_a54.log --json work\tam23\verify\baseline_a54.json
  -> {"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":271}

# final_src = baseline_wave3 + 33 owner overrides; compiled from C:\Temp\a54_verify\final_src
python C:\taming\tools\compile_real.py --src C:\Temp\a54_verify\final_src --log C:\Temp\a54_verify\final_a54.log --json C:\Temp\a54_verify\final_a54.json
  -> {"rc":1,"sources":388,"refs":271,"errors":12138,"files_with_errors":78,"files_zero_error":310,"files_zero_error_zero_markers":304}
python work\tam23\verify\a54_verify_final.py
  -> baseline 12849/111/277 zero/271 computed zz/23496 mk
  -> final    12138/78/310 zero/304 zz/21901 mk; summary_matches_owner {errors:true, files_with_errors:true, files_zero_error:true, markers_total:true}
  -> targets 33; all clean; target delta -656/-1595; non-target -55/0 across 7 files; conserved true/true; regressions {}
  -> blocked in_overrides false; after counts 4/72, 4/59, 5/20 unchanged; hard markers 0
  -> a54 attribution: 6 byte-identical, CharacterInteractionMenu code_lines_identical=true (16 comment lines added by owner)
  -> 7 owner stale-sha files identified (comment-only/visibility-only diffs)

# round3 substituted tree C:\Temp\a54_r3_src
python C:\taming\tools\compile_real.py --src C:\Temp\a54_r3_src --log C:\Temp\a54_r3_final.log --json C:\Temp\a54_r3_final.json
  -> errors=12138 files_with_errors=78 files_zero_error=310 files_zero_error_zero_markers=304; markers_total=21901; per-file maps equal final_a54 maps = true

# a54 7-file slice C:\Temp\a54_slice_src
python work\tam23\verify\build_slice_evidence.py
  -> before 12849/111/277/271/23496 -> after 12782/104/284/278/23376; delta -67e/-120mk; target delta -67/-120; conserved true/true; non_target_changes {}; regressions {}; all_targets_clean true
  -> per file: ActionOrderManager 15/0->0/0, CharacterInteractionMenu 11/0->0/0, PoseChangeTalk 15/0->0/0, LockerLobbyReturn 10/37->0/0, TouchRefuseCoverRules 2/48->0/0, LobbyEasterEggs 1/0->0/0, MapClickGuard 13/35->0/0
```

Raw-IL dumps used for the checks above: `work/tam23/il/LockerLobbyReturn.il`
(77127 B, `ilspycmd -il -t LockerMiniGame.LockerLobbyReturn`),
`work/tam23/il/ActionOrderManager.il`, `work/tam23/il/ArinFaceScript.il`,
`work/tam23/il/GuestDebugUI.il`. No in-Unity runtime/stateful test was run
(headless RDP); verification is Roslyn compile + raw-IL branch matching.

## Handoff / Next steps

- **Owner/integrator:** cherry-pick the 3 agent-46 round3 overrides
  (`LockerMiniGame/LockerLobbyReturn.cs`, `LockerMiniGame/ArinStandingLook.cs`,
  `BraPeekSlider.cs`) from `origin/agent-46/help-tam23 @ 8a9ca5df`; owner final
  `6e3d23c6` still carries my earlier `LockerLobbyReturn.cs` (`e4cdf3ea...`)
  with the 4 saved-local defects confirmed above. Also add the one-line
  `arinSD` HYPOTHESIS annotation (a54 branch sha `a0ca899a...`).
- **Owner evidence hygiene:** refresh sha256/bytes/lines for the 7
  owner-annotated files in `final_overrides_verify.json`, `manifest.json` and
  the report table (delivered files are clean), and correct the baseline
  `files_zero_error_zero_markers` summary from 275 to 271 (or annotate it as
  the inherited calibration field). Agent-46 should also fix its round3 report
  hash for `LockerLobbyReturn.cs` (`6bb49e99...` actual vs `68815e1b...`).
- **Blocked files (13 e / 151 mk):** `MeasureBody.cs`, `DanaArmSelector.cs`,
  `GuestDebugUI.cs` remain blockers; agent-59 announced raw-IL reconstruction
  on `agent-59/help-tam23` (not pushed at verification time). When pushed,
  independently verify with the same harness recipe before replacing blockers.
- All 7 a54 clean overrides are in `taming/tam23/helpers/agent-54/Assets/Scripts/Assembly-CSharp/`;
  ready for `helper-done` on tam23.
