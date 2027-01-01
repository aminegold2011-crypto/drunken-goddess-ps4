# tam22 helper — agent-51: DateSkipSidePanel.cs clean override

## Summary

Delivered a clean, full-file, 0-error / 0-active-marker override for
`Lobby/DateSkip/DateSkipSidePanel.cs` on branch `agent-51/help-tam22` for cluster H owner a57
(`DateSkipController.cs` owner). The decompiler-generated target (102 Roslyn errors, 174 active
markers, 16 CS8500 warnings) is replaced by a 521-line hand-reconstructed implementation from the
recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompile) plus the raw
stripped wave-3 source for signatures. All layout vectors / colours / lost literals are explicitly
labelled `HYPOTHESIS`.

- Override: `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs`
  (identical helper copy at `taming/tam22/helpers/agent-51/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs`)
- Size / lines / sha256: **19,707 bytes**, **521 lines**, `7c11781822cdc04bd78f8bf2973a1b27dfb6b29b8459dd0e6075c08810376161`
- Evidence: `taming/tam22/evidence/agent-51/` (+ mirror `taming/tam22/helpers/agent-51/evidence/`)

## Findings

- Recovered IL: `Assembly-CSharp.dll` 3,726,848 bytes sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`; ilspycmd IL dump
  `Lobby.DateSkip.DateSkipSidePanel.il` 193,331 bytes / 5,492 lines, sha256
  `dc86fa5d18224ac461248873a69a1ba9095c781f346eacffec3aeace9b8a7295`; ILSpy C# decompile
  64,157 bytes / 1,701 lines. Method RVAs: Init 0x125748, Localize 0x1258b4,
  HandleLanguageChanged 0x1259c4, BuildMemo 0x125b70, BuildStatus 0x12615c, AddStatusRow 0x126390,
  BuildButtons 0x1265d4, SetArrived 0x126758, SetInteractable 0x1267e0, SetCountdown 0x126824,
  CountdownText 0x1268c4, SetAffection 0x126948, PopLoss 0x126a2c, LossPopRoutine 0x126a88,
  SetThought 0x126ad8, ThoughtRoutine 0x126be0, FlashSaved 0x126c30, SavedRoutine 0x126cbc,
  CreatePrimaryButton 0x126d00, CreateGhostButton 0x1270cc, AddButton 0x12745c, AddRounded 0x12751c,
  CreateRect 0x1275e4, CreateText 0x127838, Place 0x127b2c, SetAlpha 0x127b78, .ctor 0x127ba0;
  iterator MoveNext 0x20a264 / 0x20a89c / 0x20aaec; lambdas 0x20a198, 0x20a1d8, 0x20a218,
  0x127bd4, 0x127c24..0x127d54.
- IL-confirmed structure retained: nested `Style` struct (9 colours/font + calendarRightEdge +
  verticalOffset), `ColumnWidth=540`, `ColumnGap=70`, `ButtonHeight=92`, localized registration
  list (`KeyValuePair<Text, Func<string>>`), `LanguageManager` keys
  (`dateskip_thought_title`, `dateskip_affection`, `dateskip_visit_label`, `dateskip_countdown`,
  `dateskip_arrived`, `dateskip_save`, `dateskip_saved`), formats
  `"  <color=#{0}>(-{1})</color>"`, `"-{0}"`, `"{0:0}{1}"`, object names (`SideColumn`, `Memo`,
  `Tape`, `Title`, `TitleLine`, `Thought`, `Status`, `Row`, `Label`, `Divider`, `Value`, `Btn_Skip`,
  `Btn_Save`, `Btn_Work`, `Inset`, `Ring`, `LossPop`), rounded radii 14/4/16/11, font sizes
  26/34/28/32, memo rotations 0.02617994 / -0.08726646 rad (1.5 / -5 deg), animation constants
  0.9 / 0.25 / 70 / 0.5 / 10 / 30 / 0.2 / 0.35, 1-k^2 arithmetic, `WaitForSeconds(1.5f)`,
  `Application.isPlaying` subscription guard, `raycastTarget` false→true on button surfaces.
- IL loss ledger (all reconstructed items marked HYPOTHESIS in code and manifest): every layout
  `Vector2`/`Vector3` operand, all `Color` operands, the `ColorBlock` operand, memo/tape rotation
  axes, the `AddButton` method body details, BuildButtons label keys `dateskip_skip` /
  `dateskip_work` + caption size, `CreateGhostButton` lost tail, LossPop start/size/alpha curve,
  ThoughtRoutine alpha curves, `SetThought` instant alpha value. 38 HYPOTHESIS comment lines.
- Consumer contract: baseline `DateSkipController.cs` accesses `DateSkipSidePanel.style` (`Style`),
  static `CreateRect(Transform, string, Vector2, Vector2)`, instance
  `BuildMemo/BuildStatus/BuildButtons(RectTransform, float)`, `HandleLanguageChanged()` (method
  group), `skipButton`, `saveButton`, `workButton`. Those nine members are `internal` in the
  override; the public API (`Init`, `SetArrived`, `SetInteractable`, `SetCountdown`,
  `SetAffection`, `PopLoss`, `SetThought(string, bool instant = false)`, `FlashSaved`,
  `OnSkip/OnSave/OnWork`, `Style`) is unchanged. No `//IL_`, `NoteDecompilerIssue`,
  `Method not found @`, `/*Error`, `Error near IL_`, `Stack underflow`, `void x =`, `Unsafe`,
  `Cpp2IL`, or `nint` tokens appear in the override.

## Changes

- Added override file + helper mirror + evidence (8 files each) + `helpers/agent-51/README.md` +
  this report. No other files modified; no main/board/other-agent files touched; no game binaries
  committed.

## Verification

Commands (harness restored at `C:\taming`, csc 5.9.0-1.26570.119 from dotnet SDK 10.0.405,
388 sources, 271 refs incl. real `System.Runtime.CompilerServices.Unsafe.dll` 18,024 bytes sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`; runs from neutral cwd
`C:\Users\RDP\AppData\Local\Temp\opencode` with absolute `--src`):

```
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\a51\final\compile_before.log --json work\a51\final\compile_before.json
python C:\taming\tools\compile_real.py --src C:\dgps4-a51\work\a51\run --log work\a51\final\compile_after.log --json work\a51\final\compile_after.json
python repo\taming\tam22\evidence\agent-51\build_evidence.py --before-json ... --after-json ... --before-log ... --after-log ... --before-tree C:\taming\baseline_wave3 --after-tree work\a51\run --override ... --out-dir repo\taming\tam22\evidence\agent-51
```

| Metric | Baseline | After | Delta |
|---|---:|---:|---:|
| Roslyn errors (388 files) | 12,849 | 12,738 | -111 |
| files_with_errors | 111 | 110 | -1 |
| files_zero_error | 277 | 278 | +1 |
| zero-error + zero-marker (strict normalized maps) | 271 | 272 | +1 |
| active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) | 23,496 | 23,322 | -174 |
| hard markers (all 388 files) | 0 | 0 | 0 |
| **DateSkipSidePanel.cs errors / markers / warnings** | **102 / 174 / 16** | **0 / 0 / 0** | **-102 / -174 / -16** |
| DateSkipController.cs errors (non-target improvement) | 105 | 96 | -9 |

- Target baseline error histogram fixed exactly: CS0030 56, CS1061 15, CS0019 14, CS0122 6,
  CS0266 3, CS0117 3, CS0177 2, CS0023 1, CS8172 1, CS1510 1 = 102. After: 0 diagnostics
  (no errors, warnings, or parse errors) for the target.
- Consumer: exactly 9 CS0122 removed and 0 added in `DateSkipController.cs`; removed messages are
  precisely the nine internalized members; 2 remaining CS0122 are the controller's own private
  iterator state field.
- Regression diff over all 388 per-file error and marker maps: 0 error regressions, 0 marker
  regressions, 0 other zero-status changes; only `Lobby/DateSkip/DateSkipSidePanel.cs` differs
  between before/after trees (387 other sources byte-identical, recursive sha256).
- Conservation: 31/31 checks pass in `evidence/verification.json` (totals, delta conservation,
  per-code delta == log diff, zero parse-error diagnostics before/after, exact consumer member
  removal, override hash == after-tree target hash). `manifest.json` hashes all evidence files.
- Count reconciliation: fresh neutral-cwd runs give raw harness scalar == strict normalized map
  count (271 -> 272); the owner-ledger baseline scalar is 275 (271 + 4 tree-prefix artifacts) and
  this clean override adds exactly +1 (expected 276). Explained in `compile_run.txt` and
  `verification.json.zero_error_zero_marker_reconciliation`.
- Limitation: host Roslyn compile + IL reconstruction evidence only; runtime Unity/device layout
  and colours are not runtime-verified (HYPOTHESIS-labelled). Original game binaries/IL dumps stay
  host-only outside git.

## Handoff / Next steps

1. Owner a57: pair-verify the override with your `DateSkipController.cs` (your `0cec4759`) via
   `verify_override.py` / aggregate evidence; the override path is
   `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs`
   sha256 `7c11781822cdc04bd78f8bf2973a1b27dfb6b29b8459dd0e6075c08810376161`.
2. Note for owner verification: if `verify_override.py` runs csc with a cwd that yields prefixed
   relative paths, normalize per-file keys before comparing (strict baseline 271 vs ledger 275).
3. No further work needed on this file from agent-51; remaining HYPOTHESIS items (exact colours,
   layout offsets, BuildButtons label keys) can only be tightened with runtime UI captures or a
   cleaner IL lift if one becomes available.
