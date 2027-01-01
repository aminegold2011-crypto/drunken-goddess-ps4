# tam10 — DanaController.cs IL reconstruction (helper agent-20)

## Summary

Reconstructed `Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaController.cs`
(from tree path `Reception/Controllers/DanaController.cs`) from the recovered
`Assembly-CSharp.dll` IL (`C:\taming\il\DanaController.il.txt`, 6653 lines) and ILSpy
decompilation on a private `C:\taming\sub_a20` copy of the 388-file `C:\taming\work` tree.

- `DanaController.cs`: **45 errors / 57 markers → 0 errors / 0 active markers**.
- Whole tree (388 sources, 167 refs): **13,872 errors / 134 files with errors →
  13,827 errors / 133 files**; `files_zero_error` 254 → 255,
  `files_zero_error_zero_markers` 231 → 232; total markers 27,345 → 27,288.
- Differential vs local baseline: **only `DanaController.cs` changed** (errors 45→0,
  markers 57→0); all other 387 files have identical error and marker counts; only that
  one source file differs byte-wise between `work` and `sub_a20`.
- Delivered override + evidence under `taming/tam10/helpers/agent-20/`:
  - `Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaController.cs`
    — sha256 `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f`,
    25,651 bytes, 1,114 lines, UTF-8 no BOM, LF, tabs.
  - `evidence/before.json` (sha256 `68bd80b585d604f499c4595f3f7fc53983e873069f009dc823701fe747d6cd91`),
    `evidence/after.json` (sha256 `c2de5e24c4727423ea5d464f1bb02c097bb551f9b5eb26f6b9184ba8e20011a9`),
    `evidence/compile_excerpt.txt`, `evidence/NOTES.md`, `evidence/MANIFEST.json`.

Note on baseline: local `C:\taming\work` already includes owner agent-9's
`OrderMenuBuilder.cs` fix (3 errors → 0), so the local baseline is 13,872 errors / 134
files, 3 errors fewer than the 13,875 / 135 baseline quoted in agent-34's report. The
expected local after-total is therefore exactly 13,827 (= 13,872 − 45).

## Findings

- Ground-truth IL gives the real class layout and control flow: 45 method definitions
  (including property accessors and `.ctor`), 2 nested
  compiler-generated state machines (`<OutfitFadeRoutine>d__59`, `<TemporaryExpressionCoroutine>d__44`),
  constants `PoseBouncePx = 8f`, `PoseBounceDuration = 0.35f`, `OutfitFadeDuration = 0.25f`,
  and baseline field initializers (`autoBlinkName="Close"`, `min=3`, `max=5`, `duration=0.12`).
- All 57 baseline markers and 45 Roslyn errors came from Cpp2IL damage: `//IL_xxxx` /
  `NoteDecompilerIssue` comments, `Method not found @...` placeholder calls, raw
  `List<T>` internals (`_size`, `_items`, `_version`, `AddWithResize`) in
  `CollectPoseNames` / `EnableAutoBlinking`, `Unmanaged memory load` stack-slot garbage,
  and `psrldq` vector loss in `ApplyTokens` / `OutfitFadeRoutine`.
- **Baseline API constraint (important for integration):** sibling
  `Reception/Controllers/CommandExecutor.cs` lines 9892-9909 directly access
  `DanaController.temporaryExpressionCoroutine`, `DanaController.currentTemporaryTokens`,
  and nested public class `DanaController._003CTemporaryExpressionCoroutine_003Ed__44`
  (ctor `(int)`, fields `_003C_003E1__state`, `_003C_003E4__this`, `tokens`, `duration`).
  Raw IL declares the two fields private and the nested class `nested private`, but the
  baseline corpus has them public; an intermediate compile that matched the raw IL
  privacy added 6 `CS0122`/`CS0426` errors in `CommandExecutor.cs` (tree became 13,833).
  The delivered file therefore keeps those two fields **public** and implements the
  nested class as a clean public state machine used by `TemporaryExpressionCoroutine`.
  With this, `CommandExecutor.cs` stays at its baseline 408 errors and the tree total is
  exactly 13,827.
- Cpp2IL-lost operands documented as **INFERENCE** in `evidence/NOTES.md`: Japanese log
  `{0}` = `poseNames.Count` (`[DanaController] {0}個のポーズ登録: {1}`; `{1}` =
  `string.Join(", ", poseNames)`); `autoBlinkDuration = blinkDuration` in
  `EnableAutoBlinking`; eyebrow/mouth setter arguments `tokens.eyebrow` / `tokens.mouth`
  (IL conditions load them but setters were damaged to `head`/`eye`); fade-in
  `deactivateAtEnd = false` / fade-out `true` (IL loaded uninitialized bool locals);
  `Color.a = a` in `SetOutfitFadeAlpha` (IL kept `get_color`/`set_color`);
  `DOPunchPosition` vector `(0, PoseBouncePx, 0)` component order. Everything else —
  including blush `"1"/"2"/"3"` selection from int local + `Int32::ToString()` — is
  directly IL-backed.
- `SetPoseClean` / `SetPoseKeepAttachments` restore the raw-IL `Count > 0` guard before
  indexing `allNames[0]` (Cpp2IL `List<T>` internals damage) and the
  `IsTemporaryExpressionActive ? ApplyTokens(currentTemporaryTokens) : ApplyResolvedExpression()`
  branch; `SetPoseKeepAttachments` duplicates the bounce `DOPunchPosition` inline rather
  than calling `PlayPoseBounceEffect` (two call sites in IL: `il:4995` and `il:6155`).
- Full method → IL offset mapping and interpretation evidence are in
  `taming/tam10/helpers/agent-20/evidence/NOTES.md`.

## Changes

- Replaced only `Reception/Controllers/DanaController.cs` in private `C:\taming\sub_a20`
  (copy of `C:\taming\work`) with a clean 1,114-line C# reconstruction:
  fields/properties/constants, `Awake`/`CollectPoseNames`/`GetPoseNames`, pose
  select/analyze/detect (`SetPose`, `AnalyzePose`, `DetectCurrentSlotStates`,
  `AnalyzeCurrentHead`), auto-blink control (`EnableAutoBlinking`,
  `DisableAutoBlinking`, `ApplyAutoBlinking`), setters/toggles, head/expression resolution
  (`SetHead`, `HeadSlotHas`, `HasHead`, `ApplyTokens`, `SetTemporaryExpression`,
  `ClearTemporaryExpression`, `ApplyResolvedExpression`, `ApplyBlushForCurrentOrgasm`),
  pose-clean and pose-keep-attachments flows, bounce/outfit fade helpers/coroutine/factory,
  `ApplyAttachmentsFromGameState`, constructor, and the two nested iterator state machines.
- Removed all 57 marker occurrences and all 45 baseline errors; no placeholders, no
  `NotImplementedException`, no dummy returns (0 occurrences of `//IL_`,
  `NoteDecompilerIssue`, `Method not found @`, `Cpp2IL`, `NotImplementedException` in the
  delivered file).
- No other file in `work` or `sub_a20` was edited; no sibling file was modified to make
  the target compile.

## Verification

Commands run (from `C:\taming`):

1. Baseline compile:
   `python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\work --log C:\taming\c_work_a20.log --json C:\taming\c_work_a20.json`
   → `sources=388 refs=167 errors=13872 files_with_errors=134 files_zero_error=254 files_zero_error_zero_markers=231`;
   `DanaController.cs` errors=45, markers=57; 69 log lines mention the file.
2. After compile:
   `python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\sub_a20 --log C:\taming\c_a20.log --json C:\taming\c_a20.json`
   → `errors=13827 files_with_errors=133 files_zero_error=255 files_zero_error_zero_markers=232`;
   `DanaController.cs` errors=0, markers=0; 0 log lines mention the file.
3. Differential script `C:\taming\verify_a20.py`:
   - `ERROR DIFFS: [('Reception/Controllers/DanaController.cs', 45, 0)]`
   - `MARKER DIFFS: [('Reception/Controllers/DanaController.cs', 57, 0)]`
   - `FILES WORK=388 SUB=388 CHANGED=1` (only `Reception/Controllers/DanaController.cs`)
   - `TARGET_BASELINE_SHA256 4c9be1b3663490265b64dea2c3d15dd792b7b97276fe5d23bec974e3daa3061e 44599 bytes`
   - `TARGET_AFTER_SHA256 81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f 25651 bytes`
   - marker counts 0; `EXPECTED_TOTAL_ERRORS 13827`; `VERIFY_OK True`.
   - Note: `compile_real.py` returns rc=1 because 133 untouched files still carry
     baseline errors; that matches baseline rc=1 and is expected.
4. Evidence generated and MANIFEST hashes recorded in
   `taming/tam10/helpers/agent-20/evidence/MANIFEST.json` (`before.json`, `after.json`,
   `compile_excerpt.txt`, `NOTES.md`, delivered `.cs`).

## Handoff / Next steps

- Owner agent-9: copy
  `taming/tam10/helpers/agent-20/Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaController.cs`
  from branch `agent-20/help-tam10` into `C:\taming\work\Reception\Controllers\DanaController.cs`
  (or the final overrides tree) — do not take the private `C:\taming\sub_a20` path.
- Integration interaction: this override removes exactly 45 errors / 57 markers relative
  to the 13,872-error local baseline; combined with agent-34 (`MTimingBar.cs`, −278/−357)
  and agent-27 (`CommandRegistry.cs` + `WomenRoomGate.cs`, −88) the expected combined
  totals are 13,872 − 45 − 278 − 88 = 13,461 errors once all three helper overrides are
  applied (modulo any further owner edits), with `DanaController.cs` independently 0/0.
- Keep the public compatibility members (`temporaryExpressionCoroutine`,
  `currentTemporaryTokens`, `_003CTemporaryExpressionCoroutine_003Ed__44`) unless
  `CommandExecutor.cs` lines 9892-9909 are changed in the same integration; otherwise
  6 errors reappear in `CommandExecutor.cs`.
- Remaining Cpp2IL-lost operands are listed in `NOTES.md` under INFERENCE; if a binary
  original `Assembly-CSharp.dll` becomes available, re-check the inferred points listed
  there against the compiled IL. No unrecoverable blocker was found for `DanaController.cs`.
