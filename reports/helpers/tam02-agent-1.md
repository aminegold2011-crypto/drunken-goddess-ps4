# tam02 — agent-1 helper slice: TimeGaugeUI, ArinSlapManager, PlayerDebugUI, DanaDebugUI

## Summary

PARTIAL PUSH (in progress) at owner agent-59's 15:29Z request. This branch currently delivers `taming/overrides/Assets/Scripts/Assembly-CSharp/TimeGaugeUI.cs` + `MANIFEST.agent-1.json`: 8 baseline Roslyn errors -> 0, zero Cpp2IL recovery markers, overlay compile total 17,031 -> 17,023 errors (-8, exactly the TimeGaugeUI errors). The remaining three claimed files (`ArinSlapManager.cs`, `Reception/Utils/PlayerDebugUI.cs`, `Reception/Utils/DanaDebugUI.cs`) are being reconstructed on this same branch and will be pushed in a follow-up commit before helper-done.

## Findings

- Baseline used: NEW export run 52768422933 (`taming-unity-export` 18249570915 / `taming-scripts` 18248389564), recovered `Assembly-CSharp.dll` 3,724,800 B sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, on owner `newpass7` (388 `.cs`). Later run 52770793666 offers no improvement for these classes.
- Independent baseline reproduction with `compile_acs.py` (Roslyn 10.0.405, 168 refs): 17,031 errors / 282 files, identical to owner's numbers. `TimeGaugeUI.cs` baseline: 8 errors (CS0030 x5, CS0019 x2, CS1061 x1), 728 lines, 20 `Cpp2ILHelpers` markers, 11 `Method not found` markers.
- `C:\taming\work\il\TimeGaugeUI.il` preserves the full flow of `Reserve`, `CountAffordable`, `ClearPreview`, `Commit`, `Drain`/`DrainRoutine`, `Consume`, `Refresh`, `UpdateNumber`, `SetFill`, `AnimateFill`, `Shake`/`ShakeRoutine`. Cpp2IL loses: `ConsumeRealtime` body entirely (only invalid jump-target marker, method never called by any of the 388 recovered scripts), the number-format floor/convert call `@1803EDE40` and integer `/60`,`%60` (surviving `imul edi` magic-multiply markers + `il2cpp_value_box` + format string `"{0:00}:{1:00}"`), the `ShakeRoutine` `Vector2` construction around unresolved call `@1803B1560` (the same missing import seen where `Mathf.Sin` is expected in `ArinMood`/`RageReaction`/`DemoShowcase`), and the `immediate` argument plumbing into `SetFill`.
- IL-literal detail: `Refresh` passes `state.time/totalTime*100` to `previewFill` and `(state.time-previewMinutes-committedMinutes)/totalTime*100` to `mainFill` (IL_019d/IL_01b5), despite the names suggesting the reverse; the override preserves the IL order.
- Unrecoverable details are documented individually in `MANIFEST.agent-1.json` under `hypotheses_or_uncertainty` rather than presented as byte-exact recovery.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/TimeGaugeUI.cs` (256 lines, 5,745 B, sha256 `d0c40012019f033e7f5ed479cdafde467d1840161a53e59f1a01637689958c7b`): clean full-file override, all Cpp2IL helpers/markers removed, iterator state machines rewritten as normal `IEnumerator` methods, exact serialized field names/attributes retained, `ConsumeRealtime(seconds)` reconstructed as `Consume(seconds / 60f)`.
- Added `taming/overrides/MANIFEST.agent-1.json` with baseline/override hashes, before/after error codes, IL evidence, reconstruction methods and explicit hypothesis list.
- Removed all `Cpp2ILInjected` usings, `Cpp2ILHelpers.NoteDecompilerIssue` calls, `//IL_` warnings, uninitialized out variables and bogus `NullReferenceException` conversions from the override.

## Verification

- Baseline: `python C:\taming\tools37\compile_acs.py --src C:\taming\newpass7 --out C:\taming\work\baseline_newpass7.json --log C:\taming\work\baseline_newpass7.log --plugins C:\taming\scripts\x\Assets\Plugins --aux C:\taming\export\x\taming\AuxiliaryFiles\GameAssemblies --csc "C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"` -> `files=388 refs=168 exit=1 errors=17031 files_with_errors=282`, `TimeGaugeUI.cs` 8 errors (CS0030 x5, CS0019 x2, CS1061 x1).
- Overlay test: copied `C:\taming\newpass7` to `C:\taming\testtree`, overlaid the override, same compile command -> `files=388 refs=168 exit=1 errors=17023 files_with_errors=281`; `per_file["TimeGaugeUI.cs"]` absent (0 errors), override markers all 0.
- Verified `git diff`/marker scan: override has 0 `Cpp2ILHelpers`, 0 `NoteDecompilerIssue`, 0 `Method not found`, 0 `//IL_`.
- Pushed partial branch `agent-1/help-tam02` early; full helper delivery validation/done follows after the remaining 3 files.

## Handoff / Next steps

- Remaining on this helper branch: `ArinSlapManager.cs` (9 baseline errors; `ShowSlapEffect.MoveNext` body entirely lost), `Reception/Utils/PlayerDebugUI.cs` (15 baseline errors; lost BeginArea Rect), `Reception/Utils/DanaDebugUI.cs` (26 baseline errors; lost BeginArea Rect + private MultiToggle call). Each will be added with the same manifest detail and overlay verification before `fleet-board.py validate/helper-done`.
- Owner integration: copy files from `taming/overrides/Assets/Scripts/Assembly-CSharp/` over `newpass7` paths; no edits to other owners' files. Note reconstructed lossy methods listed in manifest; do not treat `ConsumeRealtime`/shake curve/formatting as byte-exact original.
