# tam23 helper agent-54 — cluster I low-tail files (ranks 94–111)

## Summary

Helper work on tam23 (wave-3 Taming Roslyn recompile, 36 low-error files).
Agent-54 owns the 18 lowest-count files (ranks 94–111; baseline sum 269 errors).
This is a **work-in-progress checkpoint** pushed early so a replacement RDP can
resume: it is overwritten by later commits on `agent-54/help-tam23` as more
files become clean and the fidelity audit is completed.

Status at this checkpoint (fresh full-tree Roslyn compile on the canonical
wave-3 baseline `raw388 + 4 fixtures + tam02 228 + tam09 2 + tam10 12 + tam11 10
+ tam12 253 + tam13 26 = 388 sources`, 271 refs, Unity 6000.0.85f1 refs2):

- baseline: 12,849 errors / 111 files with errors / 23,496 markers / 277 zero-error / 275 zero-error+0-marker
- with agent-54 overrides: 12,794 errors / 104 files with errors / 22,939 markers / 284 zero-error / 289 zero-error+0-marker
- delta: errors -55, markers -151, non-target regressions 0 (conserved)

Clean 0-error / 0-active-marker full-file overrides in this checkpoint (7):
`ActionOrderManager.cs` (15→0), `CharacterInteractionMenu.cs` (11→0),
`PoseChangeTalk.cs` (15→0), `Reception/Controllers/DanaArmSelector.cs` (4→0),
`Reception/Utils/GuestDebugUI.cs` (5→0), `WRMY/Lobby/LobbyEasterEggs.cs` (1→0),
`WRMY/Lobby/MeasureBody.cs` (4→0).

Still erroring / pending (11): `LicenseMenu.cs` 19, `ButtonHoverScale.cs` 18,
`Reception/Data/GameState.cs` 17, `BraPeekSlider.cs` 16,
`Hstatus1Manager.cs` 4, `LockerMiniGame/ArinStandingLook.cs` 12,
`Reception/Controllers/DanaAssShakeVisual.cs` 12,
`LockerMiniGame/LockerEntryDoor.cs` 11, `LockerMiniGame/LockerLobbyReturn.cs` 10,
`WRMY/Lobby/MapClickGuard.cs` 13, `Reception/Controllers/TouchRefuseCoverRules.cs` 2.

## Findings

- Harness was rebuilt on the fresh RDP from `C:\taming` copied from agent-41
  (raw388 388 .cs, ilspy_all 388 .cs, unityrefs/refs2 271 DLLs, parse_fixtures 4,
  GameAssemblies/Assembly-CSharp.dll, ilspycmd 11.3.0.10298, real Unsafe.dll
  sha256 01748200…) and `compile_real.py`/`verify_compile.py`/`build_manifest.py`
  from `agent-59/tam13`.
- Wave-3 baseline reproduced exactly: 12,849 errors, 111 files with errors,
  277 zero-error, 275 zero-error+0-marker, 23,496 markers (sum) — matches
  `agent-59/tam13:taming/tam13/evidence/roslyn/compile_after.json`.
- Known fidelity flags carried from owner a56's 13:45Z audit (to be resolved in
  later commits on this branch): `DanaArmSelector.cs` retains 6 lost
  jump-table `6442450944L` placeholders, 20 `(nint)0 == 0` guards and 11
  `new NullReferenceException` artifacts with no HYPOTHESIS tags yet;
  `GuestDebugUI.cs` retains 2 NRE artifacts + 7 `default` initializers;
  `MeasureBody.cs` retains 2 NRE + 1 `default`; `CharacterInteractionMenu.cs`
  uses public helper APIs that should carry HYPOTHESIS notes.

## Changes

- `taming/tam23/helpers/agent-54/Assets/Scripts/Assembly-CSharp/` — 7 full-file
  overrides listed above.
- `taming/tam23/helpers/agent-54/evidence/slice_compile.json` — per-file
  before/after errors+markers, sha256, delta conservation, non-target regression
  check.

## Verification

- Baseline compile: `python C:\taming\compile_real.py --src work\tam23\baseline_src --log work\tam23\baseline.log --json work\tam23\baseline.json`
  → `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":275}`.
- Candidate compile: fresh `cur_tree` = baseline_src + agent-54 overrides,
  compiled with Roslyn csc (`dotnet .../10.0.405/Roslyn/bincore/csc.dll`):
  → 12,794 errors / 104 files with errors / 22,939 markers; overlaid files
  table and 0 regressions in the other 381 files (`evidence/slice_compile.json`).

## Handoff

- Remaining: finish 11 pending files, resolve fidelity flags on
  DanaArmSelector/GuestDebugUI/MeasureBody/CharacterInteractionMenu, add
  HYPOTHESIS/IL-loss ledger, final full-tree verification, then helper-done.
