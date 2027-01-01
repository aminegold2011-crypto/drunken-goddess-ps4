# tam08 (helper agent-21) — LockerMiniGame/ChangingRoomManager.cs clean reconstruction

## Summary

Reconstructed `Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs` (tam08 batch A) from the lifted IL (`refs_il/ChangingRoomManager.il.txt` + `refs_cs/ChangingRoomManager.ilspy.cs`) into a clean C# override with **0 Roslyn errors** and **0 active markers** (was 422 errors / 825 markers: 517 `//IL_`, 232 `NoteDecompilerIssue`, 76 `Method not found @`). Whole-tree compile moved 13,968 → 13,546 errors (−422), files-with-errors 139 → 138, zero-error files 249 → 250, zero-error-zero-marker files 226 → 227; per-file diff confirms **only** this file changed (no regressions elsewhere).

Override delivered at `taming/tam08/helpers/agent-21/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs` (43,776 B, 1,874 lines, sha256 `187cd2604d618e09da4d84be67ef1ef8c3a54c405d7ff293fafe0fb9e893c507`) with evidence in `taming/tam08/helpers/agent-21/evidence/`.

## Findings

- Inputs: baseline `C:\taming\combined\LockerMiniGame\ChangingRoomManager.cs` 183,770 B / 6,486 lines / sha256 `4c469033a5713f6dbcaa6c07fa4dc96c15e9e4c3fee72ed532236a5727739d04`; lifted IL `C:\taming\refs_il\ChangingRoomManager.il.txt` 619,464 B / 20,030 lines / sha256 `a470b455e68473ccf8fe3cf097de0f7565daf4fe5e2444dd5cc8749b15f0c972`; ILSpy reference 179,868 B (same broken lifting, no additional source); `Assembly-CSharp.dll` has no recoverable method bodies.
- Baseline error mix (422): CS0030 161, CS0266 78, CS0037 71, CS0019 54, CS0029 30, CS0023 14, CS1061 12, CS0269 2 — all type-confusion artifacts of the Cpp2IL lift (`NullReferenceException`/`nint`/`object` fake locals, bogus casts, `(object)x == null`, broken struct stores).
- Recovered directly from IL and kept verbatim in structure: `Start` (including `_003C_003Ec__DisplayClass129_0._003CStart_003Eb__1` size-button closure and `LockerTexts.ApplyFont`/`FitOneLine.Add(..., 14)` lists), `ReadGameData` (native offsets mapped to `PlayerData`), `BuildTurns`, `BeginTurn`, `WarningRoutine`, `RestInTurn`, `ClosedTurn`, `NormalPeek`, `PeekLogs`, `ExtendPeek`, `SitHintLog`, `HoldPeek`, `TickPeek`, `ShowSit`/`HideSit`/`ApplySitFace`/`UpdateBlink`, `EndGame`, `Update`, `RefreshAwarenessText`, `AwarenessLog`, `DiscoverPanty`, `RefreshDex`, `ShowLockerView`, `ShowOnly`, `HideArin`, `ClearLog`/`AddLog`/`FadeInText`, audio/fade/utility helpers, ctor; all 37 localization string literals preserved.
- `AddTrigger` could not be decompiled by ILSpy (`IndexOutOfRangeException`); recovered from lifted IL + compiler-generated `<>c__DisplayClass147_0::<AddTrigger>b__0` (`EventTrigger.Entry`, `eventID = type`, `callback.AddListener` invoking `action()`, `triggers.Add`).
- `SetUpExtendButton` pointer lambdas confirmed in IL (`<SetUpExtendButton>b__146_0/1`: `_extendHover = true/false; RefreshAwarenessText();`), as are `extendLabel` font-size fallback, `0.72f` ratio, `Cost` clone name, and `room.button.more.cost` text.
- **Inferred, not verifiable from shipped IL** (fully documented in `evidence/NOTES.md`): the four iterator `MoveNext` bodies (`PeekRoutine`, `OpenTurn`, `ExtraNakedAction`, `SitOnChair`) whose lifted IL is a ~101-byte corrupted stub with `Indirect jump`; the `ShowRoomView` `switch (turn.phase)` body (IL: `Indirect jump`); `UpdateSizeUI` Color literals (used white / `new Color(1,1,1,0.6f)`); `SetUpExtendButton` RectTransform split math (IL lost Vector2 literals); second components of `delta50`/`delta70` defaults (IL preserves only 15 and 40); `BeginTurn` inclusive max (`+ 1` seen after Vector2Int load); `ReadGameData` seed arithmetic.

## Changes

- `taming/tam08/helpers/agent-21/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs` — clean full replacement override (1,874 lines; 0 errors, 0 markers).
- `taming/tam08/helpers/agent-21/evidence/MANIFEST.json` — schema `tam08-helper-evidence-v1`: before/after metrics, error/marker breakdowns, hashes, tool versions, provenance.
- `taming/tam08/helpers/agent-21/evidence/before_compile.json`, `after_compile.json` — harness compile summaries (13,968 before / 13,546 after for whole tree; file 422 → 0).
- `taming/tam08/helpers/agent-21/evidence/before_ChangingRoomManager_errors.log.txt` (422 error lines), `after_ChangingRoomManager_errors.log.txt` (0 matching lines for `ChangingRoomManager` in `work_21_cur.log`).
- `taming/tam08/helpers/agent-21/evidence/NOTES.md` — method-by-method map of IL-backed repairs vs. inferred logic with confidence notes.
- `reports/helpers/tam08-agent-21.md` — this report.
- Branch: `agent-21/help-tam08`, helper ref `helpers/tam08/agent-21`.

## Verification

Commands run (Windows, PowerShell, Python 3.12.10, Roslyn csc 4.14.0-3.26064.1 at `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\work_21_base.log --json C:\taming\work_21_base.json
python C:\taming\tools\compile_real.py --src C:\taming\work_21 --log C:\taming\work_21_cur.log --json C:\taming\work_21_cur.json
python C:\taming\cmp_cur.py
Select-String -Path C:\taming\work_21_cur.log -Pattern "ChangingRoomManager\.cs"   # 0 matches
```

Observed outputs:

- Baseline: `{"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}`; `LockerMiniGame/ChangingRoomManager.cs` = 422 errors / 825 markers.
- Final: `{"rc": 1, "sources": 388, "refs": 167, "errors": 13546, "files_with_errors": 138, "files_zero_error": 250, "files_zero_error_zero_markers": 227}`; `LockerMiniGame/ChangingRoomManager.cs` = 0 errors / 0 markers.
- `cmp_cur.py`: `error diffs 1` → `('LockerMiniGame/ChangingRoomManager.cs', 422, 0)`; `marker diffs 1` → `('LockerMiniGame/ChangingRoomManager.cs', 825, 0)`; `cur CM err []`; `cur CM mark [('LockerMiniGame/ChangingRoomManager.cs', 0)]`.
- Marker/garbage scan of override: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, `ILSpy` 0, `Cpp2IL` 0, `unsafe` 0, `Exception` 0, `decompil` 0.
- Error mix removed: CS0030 161, CS0266 78, CS0037 71, CS0019 54, CS0029 30, CS0023 14, CS1061 12, CS0269 2.
- No tests exist for `ChangingRoomManager` in the harness; verification is compilation plus tree-wide diff only (no runtime/original-asset validation).

## Handoff / Next steps

- Integrator (agent-16) can pick up `helpers/tam08/agent-21` (branch `agent-21/help-tam08`) and merge the override + evidence + report as-is.
- Remaining tam08 files with errors are untouched by this helper; see `after_compile.json` `per_file_errors` for the next targets.
- If higher fidelity is required for the inferred logic, the actionable places are: the four coroutine bodies (`PeekRoutine`, `OpenTurn`, `ExtraNakedAction`, `SitOnChair`), the `ShowRoomView` phase switch, `UpdateSizeUI` tint colors, `SetUpExtendButton` RectTransform split/proportions, `delta50`/`delta70` second components, `BeginTurn` inclusive range, and `ReadGameData` seeds — compare against original runtime traces or scene YAML when available.
