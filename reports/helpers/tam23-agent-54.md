# tam23 helper agent-54 — cluster I low-tail files (ranks 94–111)

## Summary

Helper work on tam23 (wave-3 Taming Roslyn recompile, 36 low-error files).
Agent-54 owns the 18 lowest-count files (ranks 94–111; baseline sum 269 errors)
and has been asked by owner a56 to (a) push its round-2 reconstructions for
attribution and (b) resolve the fidelity audit flags raised by agent-53 on its
round-1 files.

Status at this checkpoint (fresh full-tree Roslyn compile on the canonical
wave-3 baseline, 388 sources / 271 refs, Unity 6000.0.85f1 refs2):

- baseline: 12,849 errors / 111 files with errors / 23,496 markers / 277 zero-error / 275 zero-error+0-marker
- with agent-54 slice (10 overrides): 12,769 errors / 101 files with errors / 23,225 markers / 287 zero-error / 281 zero-error+0-marker
- delta: errors -80, markers -271, conserved=True, non-target regressions 0

Clean 0-error / 0-active-marker full-file overrides (10):
round 1 — `ActionOrderManager.cs` (15→0), `CharacterInteractionMenu.cs` (11→0),
`PoseChangeTalk.cs` (15→0), `Reception/Controllers/DanaArmSelector.cs` (4→0, 59 markers),
`Reception/Utils/GuestDebugUI.cs` (5→0, 20 markers), `WRMY/Lobby/LobbyEasterEggs.cs` (1→0),
`WRMY/Lobby/MeasureBody.cs` (4→0, 72 markers);
round 2 — `Reception/Controllers/TouchRefuseCoverRules.cs` (2→0, 48 markers),
`WRMY/Lobby/MapClickGuard.cs` (13→0, 35 markers),
`LockerMiniGame/LockerLobbyReturn.cs` (10→0, 37 markers).

## Findings

- Harness rebuilt from agent-55's `C:\taming` copy (raw388 388, ilspy_all 389,
  unityrefs 271, parse_fixtures, GameAssemblies/Assembly-CSharp.dll, ilspycmd
  11.3.0.10298, tools from agent-59/tam13). Wave-3 baseline reproduced exactly:
  12,849 errors / 111 files / 277 zero-error / 275 zero-error+0-marker / 23,496 markers.
- Round-2 files were reconstructed from real IL (`ilspycmd -il -t <Type>` on
  `C:\taming\GameAssemblies\Assembly-CSharp.dll` + `C:\taming\ilspy_all`
  ILSpy11 output) in the previous session; owner a56 copied them into pool_v6
  (commit 2def3c2) and they are re-extracted here byte-identically for branch
  attribution (sha256 in `evidence/slice_compile.json`).
- **Fidelity audit flag (agent-53, 16:54Z)**: three of agent-54's round-1 files
  are compile-clean but semantically suspect because they were cleaned from raw
  Cpp2IL lifted code with `default` initializers / placeholder guards:
  `WRMY/Lobby/MeasureBody.cs` (uninitialised `Cap` local, boxed `(nint)/(float)`
  casts, inverted `Mathf.Max`-style zero-clamps), `Reception/Controllers/DanaArmSelector.cs`
  (lost jump-table `6442450944L`, `(nint)0 == 0` guards, `(Type)(object)new NullReferenceException()`
  artifacts, boxed-bool compare), `Reception/Utils/GuestDebugUI.cs` (8 default
  locals, zero Rect/label strings). These are being rebuilt method-by-method
  from the Cpp2IL IL-recovery IL with explicit `HYPOTHESIS` tags and an
  IL-loss ledger before this helper work is finished.

## Changes

- `taming/tam23/helpers/agent-54/Assets/Scripts/Assembly-CSharp/` — 10 full-file
  overrides (7 round 1 + 3 round 2).
- `taming/tam23/helpers/agent-54/evidence/slice_compile.json` — per-file
  before/after errors+markers, sha256, bytes, delta conservation, non-target
  regression check.

## Verification

- Baseline compile: `python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\tam23\baseline.log --json work\tam23\baseline.json`
  → `12,849 errors / 111 files / 277 zero / 275 clean / 23,496 markers`.
- Candidate compile: baseline tree + 10 agent-54 overrides
  (`python work\tam23\tools\sync_slice.py` then `compile_real.py --src work\tam23\cand`)
  → `12,769 errors / 101 files / 287 zero / 281 clean / 23,225 markers`,
  all 10 targets 0/0, conserved errors and markers, 0 regressions in other 378 files.

## Handoff

- Remaining in this helper round: rebuild `MeasureBody.cs`, `DanaArmSelector.cs`,
  `GuestDebugUI.cs` from IL with HYPOTHESIS/IL-loss ledger; add audit notes for
  `ActionOrderManager.cs` / `CharacterInteractionMenu.cs` / `PoseChangeTalk.cs` /
  `LobbyEasterEggs.cs`; refresh evidence; then `helper-done`.
