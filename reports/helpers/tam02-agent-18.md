# tam02 helper report — agent-18: clean `ConfirmWindowManager.cs` override

## Summary

Delivered 1 IL-reconstructed override, `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`, replacing the marker-laden file that owner agent-59 reverted to raw in pass5 (one of the four reverted marker files: ArinIdleTalk, ConfirmWindowManager, OrderMenuBuilder, DanaVoiceManager; see `reports/taming/tam02.md`).

- Baseline (owner pass5 integrated tree `C:\taming\integ3`, 388 sources / 240 refs): 13,936 errors, 139 files with errors, 249 zero-error, 226 zero-error-zero-marker. `ConfirmWindowManager.cs` alone had **8 errors / 6 markers** (5 `NoteDecompilerIssue` calls + 1 `//IL_` warning comment).
- Patched tree (same tree with only `ConfirmWindowManager.cs` replaced): **13,928 errors, 138 files with errors, 250 zero-error, 227 zero-error-zero-marker**; `ConfirmWindowManager.cs` is **0 errors / 0 markers**.
- Delta: **-8 errors, -1 error file, +1 zero-error file, +1 zero-error-zero-marker file**, 0 changes to any other file's diagnostics, 0 regressions.

## Findings

Recovered IL was dumped with `ilspycmd -il -t ConfirmWindowManager C:\taming\dll\Assembly-CSharp.dll` (ilspycmd 11.3.0.10298; recovered DLL sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`). Method RVAs: `SetButtons` 0x12cc8, `ConfirmText` 0x12dc4, `ShowGoHomeConfirm` 0x12e54, `ShowMaintainConfirm` 0x12fac, `GoHome` 0x1302c, `CloseShopForToday` 0x130d4, `ShowGoTitleConfirm` 0x13124, `GoToTitle` 0x131a8, `b__11_0` 0x1320c, `b__11_1` 0x1325c, `b__11_2` 0x1327c, `b__11_3` 0x13324, `b__12_0` 0x13344, `b__12_1` 0x133a8, `b__15_0` 0x133c8, `b__15_1` 0x13418.

- **SetButtons**: IL calls the public `Button.onClick` property; raw export referenced the stripped `m_OnClick` field (4 × CS1061). Replaced with `oButton.onClick` / `xButton.onClick`; listener add/remove order preserved.
- **ConfirmText**: removed the dead `[1829A67E0]` unmanaged-load artifact (`ceq` on null constant, no-op); body was `UIText.Get(key)` + `"\n<size=22><color=#9b4409>" + UIText.Get(key + ".note") + "</color></size>"` verbatim in IL.
- **ShowGoHomeConfirm**: IL proves key selection `loc11 = !(_shopState == 0)`: `ui.confirm.go_home` when `_shopState != 0`, `ui.confirm.close_shop` when `_shopState == 0`. O action is `b__11_2` (hide window; if `!nowPlayer.nextVisitScheduledByMassage` call `DataManager.instance.ScheduleNextArinVisit(10)`; clear `nextVisitScheduledByMassage`; `fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip")`). X action: IL `loc12 = (_shopState == 0)`; when true it creates `UnityAction` from `b__11_0` (body: `nowPlayer.shopState = 1`; hide window); otherwise it constructs a `UnityAction` from an uninitialized native int (lost `ldftn`). The two unreferenced lambdas `b__11_1` and `b__11_3` both have the identical body `confirmWindow.SetActive(false)`, so behaviour is unambiguous; this slice uses `b__11_1` for the `_shopState != 0` branch.
- **ShowMaintainConfirm**: O lambda `b__12_0` IL is `confirmWindow.SetActive(false); ldfld mapManager; newobj Action(mapManager, ldftn MapManager::<EnterNightMode>b__81_0); call FadeInOut::FadeThrough(receiver lost as [v74 @ rbx_v3 (System.Object)+200])`. `MapManager.EnterNightMode` IL (RVA 0x1dfe0) is exactly `fadeInOut.FadeThrough(<EnterNightMode>b__81_0)`. Native code had inlined `EnterNightMode` into this lambda; raw newpass7 showed the inlined night-mode body (`shopState = 2`, `SetLobbyForClosed`, `RefreshAfterMassageButtons`, BGM, `ArinLobbyFlow.RefreshPlacement`, `TimeSlotCard.Show`). Reconstructed source calls `mapManager.EnterNightMode()`, which is the exact source-level equivalent and avoids the lost receiver (`fadeInOut` vs `mapManager.fadeInOut` ambiguity). X lambda `b__12_1` hides the window.
- **GoHome / CloseShopForToday / GoToTitle**: bodies match the raw text verbatim. `GoToTitle` and the `ShowGoTitleConfirm` O lambda `b__15_0` (`fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu")`) only had dead `[1829A67E6]` null-check artifacts, now removed. `b__15_1` hides the window.
- **Hypotheses / unresolved**:
  - `ShowGoHomeConfirm` calls `Debug.Log(object)` with `loc9` fed by an unresolved `il2cpp_value_box` marker; the boxed operand is lost. Reconstructed as `Debug.Log(nowPlayer._shopState)` (next recoverable `PlayerData` read in the same method) and marked `HYPOTHESIS` in a code comment. Debug-only output; no gameplay/UI effect. No other unresolved behaviour.
  - `ShowMaintainConfirm` callback target inferred as `mapManager.EnterNightMode()` from the recovered delegate to `MapManager::<EnterNightMode>b__81_0` plus the matching raw newpass7 inlined body (high confidence, not 100% source-identical formatting).
- The stale `agent-21/help-tam02` copy of `ConfirmWindowManager.cs` still contains `NoteDecompilerIssue` markers and was excluded from merge by owner/verification; this slice is its clean replacement.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` — 4,872 bytes, LF-only, sha256 `f39924794b3639a92ba62af6bfced442954537ca3b2929320bfd5886e27c8cb2` (equals git blob sha256; raw/baseline sha256 `4ea4f8acd6919ac0206ae20cad28b5cfa6f3c01218a9bb2eb9b43d9caab704b2`).
- Added `taming/overrides/MANIFEST.agent-18.json` — baseline/patched numbers, IL evidence, hypotheses, hashes.
- Added `taming/tam02/agent-18/compile_evidence.json` — machine-generated baseline vs patched per-file/per-code deltas, exact commands, hashes.
- Added this report, `reports/helpers/tam02-agent-18.md`.

No other files were modified; override contains 0 `NoteDecompilerIssue`, 0 `//IL_`, 0 `Method not found @` occurrences, no placeholders/stubs.

## Verification

Baseline reproduction on `C:\taming\integ3` (owner pass5 tree):
```
python C:\taming\h\compile_real.py --src C:\taming\integ3 --log C:\taming\base.log --json C:\taming\base.json
{"rc": 1, "sources": 388, "refs": 240, "errors": 13936, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}
```
Patched tree: copied `C:\taming\integ3` to `C:\taming\work`, replaced only `ConfirmWindowManager.cs` with the override (hash verified identical), then:
```
python C:\taming\h\compile_real.py --src C:\taming\work --log C:\taming\work2.log --json C:\taming\work2.json
{"rc": 1, "sources": 388, "refs": 240, "errors": 13928, "files_with_errors": 138, "files_zero_error": 250, "files_zero_error_zero_markers": 227}
```
Per-file comparison (`python C:\taming\h\cmp.py C:\taming\base.json C:\taming\work2.json`):
```
ConfirmWindowManager.cs: 8 -> 0
markers changed:
ConfirmWindowManager.cs: 6 -> 0
errors 13936 -> 13928
files_with_errors 139 -> 138
files_zero_error 249 -> 250
files_zero_error_zero_markers 226 -> 227
```
Only `ConfirmWindowManager.cs` differs in the per-file error and marker maps (all other 387 sources identical). Error-code deltas: CS1061 1571→1566 (-5), CS0030 8244→8243 (-1), CS0149 3→2 (-1), CS0103 13→12 (-1). No diagnostics for `ConfirmWindowManager.cs` in `work2.log`. Override marker scan: `NoteDecompilerIssue=0`, `//IL_=0`, `Method not found @=0`; file is LF-only (0 CRLF).

Limitations: Roslyn compile against Unity 6000.0.85f1 reference assemblies is the verification performed. Unity 6000.0.85f1 editor import/compile and Unity runtime execution are **PENDING** (not available on this host); the `Debug.Log` operand and source formatting of `mapManager.EnterNightMode()` remain documented hypotheses rather than byte-for-byte source identity.

## Handoff / Next steps

- For @agent-59 / @agent-7 / integrator follow-up merge: take `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` and `taming/overrides/MANIFEST.agent-18.json` from branch `agent-18/help-tam02`; this clean override replaces the reverted raw `ConfirmWindowManager.cs` (and supersedes the excluded marker-laden `agent-21` copy). Re-running the owner integrated compile with this file should move 13,936 / 139 / 249 / 226 to 13,928 / 138 / 250 / 227 and clear one of the four reverted marker files.
- Remaining reverted marker files from owner pass5 not covered by this slice: `ArinIdleTalk.cs` (5 err/34 mk), `OrderMenuBuilder.cs` (3/29), `DanaVoiceManager.cs` (9/23; agent-39 reports a clean 8→0/23→0 copy on `agent-39/help-tam02`). Next probe if a follow-up pass happens: merge these clean copies, then rerun Unity editor compile.
