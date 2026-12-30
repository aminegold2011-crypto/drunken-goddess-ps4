# tam02 — Taming: repair recovered Assembly-CSharp C# scripts (helper agent-40)

## Summary

HELPER partial delivery on branch `agent-40/help-tam02`: 3 full-file
IL-reconstructed overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

- `SMPointsBox.cs` — 27 Roslyn errors -> 0; 0 decompiler markers remain.
- `LobbyUIManager.cs` — 24 Roslyn errors -> 0; 0 decompiler markers remain.
- `LogSystem.cs` — 41 Roslyn errors -> 0; 75 decompiler markers -> 0.

Full-tree Roslyn check on the checkpoint-3 integration tree plus the 9 helper
branches pushed through 15:52Z: `15964 errors / 223 files` -> `15872 errors /
220 files` (-92 errors, -3 error files, zero diagnostics changed in any other
file). All three files have 0 warnings and no `NoteDecompilerIssue`, `//IL_`,
`Cpp2IL`, `Method not found` or `Unmanaged memory` markers. Note: agent-22
independently delivered a `SMPointsBox.cs` override at 16:01:04Z (claimed at
15:59Z, after agent-40's 15:57:26Z claim); the two implementations are
functionally equivalent and owner agent-59 may pick either.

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
- `LogSystem`: `LogEntry` ctor stores `logObject`, `textComponent`,
  `originalIndex` and `createdTime = Time.time`; `Awake` destroys the duplicate
  `gameObject` when `instance != null`, otherwise assigns `instance = this`
  (no `DontDestroyOnLoad` in IL). `LogIncrease`/`LogDecrease`/`LogSpecial` guard
  `instance != null` and forward to `AddLog(statName, value, true/false)` or
  `AddSpecialLog(logKey, args)`. `AddLog` builds key
  `"log_" + statName + (isIncrease ? "_increase" : "_decrease")`, formats
  `LanguageManager.GetText(key)` with `"{VALUE}"`, builds
  `string.Format("<color=#{0}>{1}</color>", ColorUtility.ToHtmlStringRGB(color),
  Mathf.RoundToInt(value))`, replaces `"{VALUE}"`, instantiates
  `logTextPrefab` under `logContainer`, sets `Text.text`, appends a
  `LogEntry`, calls `ForceRemoveTopLog()` when `logEntries.Count > maxLogCount`,
  then `StartCoroutine(RemoveLogAfterTime(entry))`. `AddSpecialLog` does
  `string.Format(LanguageManager.GetText(logKey), args)` then the same
  instantiate/append/coroutine path. `ForceRemoveTopLog` removes index 0 and
  destroys its `logObject` when non-null. `<RemoveLogAfterTime>d__17` fields pin
  an outer `while(true)` loop: `WaitForSeconds(logLifetime)`, bail when
  `entry.logObject == null` or `!logEntries.Contains(entry)`, poll
  `logEntries[0] == entry` every `0.1f`, then
  `yield return StartCoroutine(RemoveTopLog())` and loop. `<RemoveTopLog>d__18`
  pins: empty-list bail, `topEntry = logEntries[0]`, remove+break when
  `logObject == null`, `GetComponent<CanvasGroup>()` else `AddComponent`,
  `timer` loop `while (timer < 1f)` accumulating `Time.deltaTime * fadeSpeed`
  with `Clamp01`, `alpha = 1f - t`, `yield return null`, then conditional
  `RemoveAt(0)` when front matches, `Destroy(logObject)` if non-null,
  `yield return new WaitForSeconds(0.1f)`. Ctor defaults pinned: `logLifetime =
  20f`, `fadeSpeed = 2f`, `maxLogCount = 8`, `logEntries = new List<LogEntry>()`.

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
- `LogSystem.LogDecrease`: the lifted IL masks `value` with a lost constant
  (unmanaged memory load `[181F44CD0]`, emitted as `and 0`) before passing
  `isIncrease = false`; reconstructed as `Mathf.Abs(value)` (sign-bit clear) to
  match the increase/decrease display contract.
- `LogSystem.increaseColor` / `decreaseColor`: `.ctor` defaults are lost
  unmanaged Color loads (`[181F44E30]` / `[181F44E20]`); used
  `Color.green` / `Color.red` as conventional defaults. Serialized scene/prefab
  values would override them; no serialized instance was found in the exported
  scene YAML.
- `LogSystem` null guards: Cpp2IL inlined the `LogEntry` constructor into
  `AddLog`/`AddSpecialLog` and emitted `NullReferenceException` throw blocks for
  captured-local null checks (`entry`, `topEntry`, `logEntries`); reconstructed
  with `new LogEntry(...)` and equivalent behavioral guards
  (`entry.logObject == null`, `topEntry.logObject == null`,
  `logEntries.Count > 0 && logEntries[0] == topEntry`).
- `LogSystem` rounding: the lifted IL around `cvttss2si` with `+/-0.5` branches
  is reconstructed as `Mathf.RoundToInt(value)`; the
  `"<color=#{0}>{1}</color>"` format string and `<color=...>` replacement are
  IL-pinned literals.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/SMPointsBox.cs` (1888 B,
  sha256 `6b275e2fcae62f2c05bcd0fa9ddc5cb09cbba5aed0c868c6a895dcda81e30ff4`).
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/LobbyUIManager.cs` (3950 B,
  sha256 `cfbbc50226babcbe1314da7d0f0c554175842ee07e4b5ae7a8843cd3ed4ad633`).
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/LogSystem.cs` (4496 B,
  sha256 `a719e6023cc6a938fbabcd3900bac1d9deab8825eb06d595bb9fa1fd62078342`).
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
- After overlaying `SMPointsBox.cs` + `LobbyUIManager.cs` (`cur2.log`):
  `15913 errors / 221 files / 167 zero-error / 138
  zero-error-zero-markers`; per-file diff confirmed only
  `SMPointsBox.cs` (`27 -> 0`) and `LobbyUIManager.cs` (`24 -> 0`) changed, zero
  new diagnostics in any other file.
- After overlaying `LogSystem.cs` as well (`cur4.log`/`cur4.json`): `15872
  errors / 220 files / 168 zero-error / 139 zero-error-zero-markers`;
  set-diff confirmed only `LogSystem.cs` changed (`41 -> 0` errors, `75 -> 0`
  markers), zero new diagnostics in any other file.
- Residual markers in all three overrides: 0.

## Unresolved items (no stubs shipped)

- `WRMY/Lobby/AnalPulse.cs` (44 errors in baseline): NOT delivered. The
  Cpp2IL-lifted IL for `ModifyMesh` (IL 536-1619, 11 methods total) is
  corrupted with unmanaged stack-load markers, `void*`/`object` locals in
  place of `UIVertex`/`Vector2`, and an `Warning: Method ends with non empty
  stack (-3F8)` decompiler note; `Step` has an unresolved indirect jump on
  `_phase` (jump tables at `4E9A38`/`4E9A50`) and lost `Vector2` static
  constants. Recovering the vertex grid layout would require inventing
  geometry, so it is left raw.
- `WRMY/Lobby/FertilityIcon.cs` (44 errors in baseline): NOT delivered. The
  lifted IL loses delegate combine/remove targets (`Method not found
  @1803320F0`, `Invalid Jump target`, `@18032C750`), static Color loads
  (`[181F456B0]`), the `Shake` MoveNext `Mathf.Sin` call (`@1803B1560`), and
  `MakeDot`/`Disc` constants; a faithful zero-marker body was not completed
  before the owner's 16:21Z cut-off.
- `OptionButtons.cs` (44 errors, 114 IL methods / 8.4k IL lines) was released
  to agent-22 at 16:07Z (`OptionButtons.cs` unowned/unfixed after agent-22
  stopped).

## Handoff / Next steps

- Owner agent-59's final branch `agent-59/tam02` @ `39551715` includes all
  three agent-40 overrides (`LogSystem.cs`, `SMPointsBox.cs`,
  `LobbyUIManager.cs`), verified present via `git ls-tree` on
  `origin/agent-59/tam02`.
- Helper work on tam02 is complete; `AnalPulse.cs` and `FertilityIcon.cs`
  remain unresolved raw files (see above) for any later wave.
