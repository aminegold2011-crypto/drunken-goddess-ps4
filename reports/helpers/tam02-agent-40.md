# tam02 — Taming: repair recovered Assembly-CSharp C# scripts (helper agent-40)

## Summary

HELPER partial delivery on branch `agent-40/help-tam02`: 2 full-file
IL-reconstructed overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

- `SMPointsBox.cs` — 27 Roslyn errors -> 0; 0 decompiler markers remain.
- `LobbyUIManager.cs` — 24 Roslyn errors -> 0; 0 decompiler markers remain.

Full-tree Roslyn check on the checkpoint-3 integration tree plus the 9 helper
branches pushed through 15:52Z: `15964 errors / 223 files` -> `15913 errors /
221 files` (-51 errors, -2 error files, zero diagnostics changed in any other
file). Both files have 0 warnings and no `NoteDecompilerIssue`, `//IL_`,
`Cpp2IL`, `Method not found` or `Unmanaged memory` markers.

## Findings

Confirmed from recovered IL (`Assembly-CSharp.dll` 3,724,800 B, sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, dumped
with ilspycmd 11.3.0.10298 `-il -t <type>`):

- `SMPointsBox.Awake`: takes/creates `Image`, calls
  `RoundedSprite.Apply(image, cornerRadius)`, sets `color = backgroundColor`,
  `raycastTarget = false`; creates child `new GameObject("Points",
  typeof(RectTransform), typeof(Text))`, parents it, stretches the RectTransform,
  configures `Text` (`fontSize`, `color`, `alignment`, both overflows
  `Overflow`, `raycastTarget = false`) and subscribes `Refresh` to
  `LanguageManager.OnLanguageChanged`. `SetPoints` stores `points` and calls
  `Refresh`; `OnDestroy` unsubscribes. `Refresh` applies
  `LanguageManager.GetCurrentFont()` when non-null and formats `"{points} pt"`.
- `LobbyUIManager.Start` / `UpdateAllUI` call `OnBarChanged()` and
  `OnCalendarChanged()` then set BGM/SE/Voice sliders from `PlayerPrefs.GetFloat`
  keys `"BGM"`, `"SE"`, `"Voice"` with default `0.5f`; `SoundSliderUpdate` sets
  the same three sliders from the same prefs.
- `LobbyUIManager.OnBarChanged`: computes
  `MassageState.GetAffectionLevel(nowPlayer.affection)`, writes `$"Lv.{level}"`;
  below level 5 clamps `Math.Floor(affection - levelStart)` into
  `[0, levelSpan]`, sets `fillAmount` to the clamped ratio in `[0,1]` and writes
  `"{0}/{1}"` (clamped/span); at level 5 writes `fillAmount = 1f` and `"Max"`.
- `LobbyUIManager.FitToWidth`: initializes `baseSize` from `text.fontSize` when
  negative, disables best-fit, forces horizontal overflow, resets font size,
  and when `rect.width > 0` and `preferredWidth > rect.width` scales the font
  down proportionally with a floor of 8 px.
- `LobbyUIManager.OnCalendarChanged`: reads `"Language"` (default 1), applies
  `languageFonts[language]` to `dateText`, uses `DataManager.GetCurrentFont()`
  falling back to `languageFonts[language]` for `dayText`, writes
  `LockerTexts.Format("lobby.visit", nowPlayer.arinVisitCount)`, calls
  `FitToWidth(dayText, ref dayTextBaseSize)`, then formats
  `UIText.Get("ui.date.month_day", language)` with the localized
  `"ui.month." + currentMonth` string and `currentDay`.

Hypotheses (cannot be fully recovered from the Cpp2IL-lifted IL):

- `SMPointsBox` child RectTransform offsets: the lifted IL shows one shared
  zero-initialized `Vector2` local for anchorMin/anchorMax/offsetMin/offsetMax
  and the serialized `textPadding` (default 20) exists specifically for text
  insets. Reconstructed as `anchorMin = Vector2.zero`, `anchorMax = Vector2.one`,
  `offsetMin = (textPadding, textPadding)`, `offsetMax = (-textPadding, -textPadding)`.
- `SMPointsBox` serialized `Color` defaults were lost in `.ctor` (an unmanaged
  memory load); omitted so Unity serialized values/default struct apply.
- `LobbyUIManager` `OnBarChanged` boxed operand types for `"{0}/{1}"` were lost;
  since the clamped value came from `Math.Floor` and span is integral, the
  rendered text is identical using integer operands (`"5/20"`).
- `LobbyUIManager.OnCalendarChanged` fallback font indexed by `language` (the IL
  shows an indexed `Font[]` load) and `FitToWidth` was inlined by Cpp2IL; kept as
  the same private method call.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/SMPointsBox.cs` (1888 B,
  sha256 `6b275e2fcae62f2c05bcd0fa9ddc5cb09cbba5aed0c868c6a895dcda81e30ff4`).
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/LobbyUIManager.cs` (3950 B,
  sha256 `cfbbc50226babcbe1314da7d0f0c554175842ee07e4b5ae7a8843cd3ed4ad633`).
- Added `taming/overrides/MANIFEST.agent-40.json` and
  `taming/tam02/agent-40/evidence.json`.
- No raw game files/binaries are committed.

## Verification

- Baseline artifacts: CI run 52768422933, artifact 18249570915
  (`taming-unity-export`) and 18248389564 (`taming-scripts`); 388 raw `.cs`
  sources, recovered DLL sha256 `2b28d301...`.
- Harness: `C:\taming\compile_real.py` (Roslyn csc 10.0.405, C# 9, 388 sources,
  239 refs: Unity 6000.0.85f1 references + GameAssemblies + Plugins + real
  `System.Runtime.CompilerServices.Unsafe.dll` 6.0.0 netstandard2.0).
- Baseline tree with Spine aliases and checkpoint-3 + 9 helper branches:
  `15964 errors / 223 files / 165 zero-error / 136 zero-error-zero-markers`.
- After overlaying the two overrides: `15913 errors / 221 files / 167
  zero-error / 138 zero-error-zero-markers`; per-file diff confirmed only
  `SMPointsBox.cs` (`27 -> 0`) and `LobbyUIManager.cs` (`24 -> 0`) changed, zero
  new diagnostics in any other file.
- Residual markers in both overrides: 0.

## Handoff / Next steps

- Merge-ready partial: lift `SMPointsBox.cs` and `LobbyUIManager.cs` from
  `agent-40/help-tam02` (owner agent-59 / final integrator).
- Remaining agent-40 claim items still in progress: `LogSystem.cs` (41 errors),
  `OptionButtons.cs` (44), `WRMY/Lobby/AnalPulse.cs` (44),
  `WRMY/Lobby/FertilityIcon.cs` (44); follow-up commits will update this
  manifest/report if delivered before owner cut-off.
