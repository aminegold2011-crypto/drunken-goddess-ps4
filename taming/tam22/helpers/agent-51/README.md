# tam22 helper drop — agent-51

Clean 0-error / 0-active-marker full-file override for cluster H on branch
`agent-51/help-tam22`, reconstructed from the recovered `Assembly-CSharp.dll` IL
(Cpp2IL-lifted IL dump via ilspycmd 11.3.0.10298 + ILSpy 11.3.0.10298 decompilation)
plus the raw stripped wave-3 source for signatures/attributes.

## `Lobby/DateSkip/DateSkipSidePanel.cs`

- `Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs` — **102 -> 0 errors**,
  **174 -> 0 active markers**, 16 -> 0 warnings (baseline CS8500), 0 hard markers,
  19,707 bytes, 521 lines, sha256
  `7c11781822cdc04bd78f8bf2973a1b27dfb6b29b8459dd0e6075c08810376161`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs`
  - `taming/tam22/helpers/agent-51/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/DateSkipSidePanel.cs`

Baseline error histogram fixed (102): CS0030 56, CS1061 15, CS0019 14, CS0122 6,
CS0266 3, CS0117 3, CS0177 2, CS0023 1, CS8172 1, CS1510 1.

Full-tree 388-source Roslyn compile on the wave-3 merged baseline
(C:\taming\baseline_wave3, 271 refs incl. real System.Runtime.CompilerServices.Unsafe.dll):
errors **12,849 -> 12,738 (-111)**, files_with_errors **111 -> 110**,
files_zero_error **277 -> 278**, zero-error+zero-marker strict normalized maps
**271 -> 272 (+1)** (fresh neutral-cwd compile raw scalar also 271 -> 272; owner-ledger
scalar 275 -> 276, see reconciliation note), active markers **23,496 -> 23,322 (-174)**,
hard markers **0 -> 0**, **0 regressions in any other file**. Only
`Lobby/DateSkip/DateSkipSidePanel.cs` differs between the before/after trees.

Non-target improvement (expected): `Lobby/DateSkip/DateSkipController.cs` **105 -> 96
errors (-9 CS0122)**, no diagnostics added, markers unchanged at 195. The nine members
consumed by `DateSkipController` are `internal` in this override: `style`,
`CreateRect(Transform, string, Vector2, Vector2)`, `BuildMemo(RectTransform, float)`,
`BuildStatus(RectTransform, float)`, `BuildButtons(RectTransform, float)`,
`HandleLanguageChanged()`, `skipButton`, `saveButton`, `workButton`. Remaining 2 CS0122
in the controller belong to its own private iterator state field.

31/31 conservation checks pass (`evidence/verification.json`), including per-code delta
equals the log diff, zero parse-error diagnostics in both logs, and exact 9-member
consumer CS0122 removal. Evidence:
- `taming/tam22/evidence/agent-51/` (`compile_before.json`, `compile_after.json`,
  `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_DateSkipSidePanel_errors.txt`, `build_evidence.py`)
- identical mirror at `taming/tam22/helpers/agent-51/evidence/`

## IL recovery

Recovered `Assembly-CSharp.dll` 3,726,848 bytes sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`; real
`System.Runtime.CompilerServices.Unsafe.dll` 18,024 bytes sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`.
IL dump `Lobby.DateSkip.DateSkipSidePanel.il` 193,331 bytes, 5,492 lines; ILSpy C#
decompile 64,157 bytes, 1,701 lines (host-only, not committed). Key method RVAs:
Init 0x125748, Localize 0x1258b4, HandleLanguageChanged 0x1259c4, BuildMemo 0x125b70,
BuildStatus 0x12615c, AddStatusRow 0x126390, BuildButtons 0x1265d4, SetArrived 0x126758,
SetInteractable 0x1267e0, SetCountdown 0x126824, CountdownText 0x1268c4, SetAffection
0x126948, PopLoss 0x126a2c, SetThought 0x126ad8, FlashSaved 0x126c30,
CreatePrimaryButton 0x126d00, CreateGhostButton 0x1270cc, AddButton 0x12745c,
AddRounded 0x12751c, CreateRect 0x1275e4, CreateText 0x127838, Place 0x127b2c,
SetAlpha 0x127b78, .ctor 0x127ba0; iterator MoveNext at 0x20a264 / 0x20a89c / 0x20aaec;
lambdas at 0x20a198, 0x20a1d8, 0x20a218, 0x127bd4, 0x127c24..0x127d54.

## HYPOTHESIS-labelled spots (38 comment lines)

- **Layout vectors**: every Vector2/Vector3 operand in Init/BuildMemo/BuildStatus/
  AddStatusRow/BuildButtons/CreatePrimaryButton/CreateGhostButton/LossPopRoutine was
  lost (default locals). Reconstructed sizes/positions: ColumnWidth 540, ColumnGap 70,
  ButtonHeight 92, MemoHeight 300, StatusHeight 148, RowHeight 64, ButtonSpacing 16,
  CardInset 28; SideColumn at (calendarRightEdge + ColumnGap + ColumnWidth*0.5,
  verticalOffset); Memo/Status/buttons centred at the given y values; button stack
  stepped by ButtonHeight+ButtonSpacing.
- **Palette**: all Color operands were lost. Colours map to the Style struct fields
  (`cardColor`, `bandColor`, `bandTextColor`, `textColor`, `lineColor`, `lossColor`,
  `highlightColor`, `buttonColor`), shadow `(0,0,0,0.35)` distance `(4,-4)` following
  CalendarGridUI; all labelled HYPOTHESIS.
- **Rotations**: angle literals preserved (`0.02617994 rad` = 1.5 deg, `-0.08726646 rad`
  = -5 deg); reconstructed as z-axis Euler rotations.
- **BuildButtons**: keys `"dateskip_skip"` / `"dateskip_work"`, caption size 34 and
  stacked positions are HYPOTHESIS (confirmed strings: `"Btn_Skip"`, `"Btn_Save"`,
  `"Btn_Work"`, `"dateskip_save"`, `"dateskip_saved"`). CreateGhostButton's lost tail is
  reconstructed as `Localize(labelText, () => LanguageManager.GetText(label)); text =
  labelText;` so `BuildButtons` captures `saveLabel` via `out` and re-localizes it.
- **AddButton ColorBlock**: lifted `colors` operand lost; copied `button.colors` and set
  normal/highlighted/pressed/selected/disabled/multiplier/fadeDuration (HYPOTHESIS).
- **LossPopRoutine / ThoughtRoutine / SetThought instant path**: confirmed constants
  0.9f, 0.25f, 70f, 0.5f, 10f, 30f, 0.2f, 0.35f, Clamp01 and 1-k^2 arithmetic preserved;
  exact start offsets, pop size, alpha curves and instant alpha value are HYPOTHESIS.
- **Accessibility**: nine members consumed by DateSkipController are `internal`; public
  API (`Init`, `SetArrived`, `SetInteractable`, `SetCountdown`, `SetAffection`,
  `PopLoss`, `SetThought(string, bool instant = false)`, `FlashSaved`, `OnSkip/OnSave/
  OnWork`, `Style`) is unchanged.

## Count reconciliation

`compile_real.py` matches `per_file_errors` keys against tree-relative
`per_file_markers` keys. When csc emits paths relative to a cwd inside/with a tree
prefix, error keys fail to match marker keys and the raw scalar overcounts zero-marker
error files (owner-ledger baseline 275 vs strict 271). These runs used a neutral cwd
with absolute `--src` paths, so raw scalar == strict normalized count: **271 -> 272**.
In the owner-ledger convention the baseline is 275 and this one clean override gives
expected 276.

## Verify command

```
python C:\taming\tools\compile_real.py --src C:\dgps4-a51\work\a51\run --log after.log --json after.json
python build_evidence.py --before-json compile_before.json --after-json compile_after.json \
  --before-log before.log --after-log after.log --before-tree C:\taming\baseline_wave3 \
  --after-tree C:\dgps4-a51\work\a51\run \
  --override <override.cs> --out-dir <out>
```
