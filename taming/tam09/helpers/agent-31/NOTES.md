# tam09 helper notes — agent-31, `Lobby/DateSkip/CalendarGridUI.cs`

## Deliverable

- Clean reconstruction: `Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/CalendarGridUI.cs`
  (same file copied to `taming/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/CalendarGridUI.cs`
  on this branch, matching the path used by agent-8's WIP on tam09; owner can take either copy).
- sha256: `5d6c785ab2a5dc0fde1311ae101da6c7a1054895e526bd614fea3e0a35f8e220`
- 71,129 B / 1,974 lines raw baseline -> 14,992 B / 523 lines reconstruction.
- Result: **290 -> 0 Roslyn errors**, **476 -> 0 markers**, no other file changed.
  - Baseline marker breakdown: 311 `//IL_` comment lines, 138 `Cpp2ILHelpers.NoteDecompilerIssue(...)`
    calls, 27 `Method not found @...` strings.
  - Full-tree compile (388 .cs, 167 refs): errors 13968 -> 13678 (-290, exactly the target),
    files_with_errors 139 -> 138, files_zero_error 249 -> 250,
    files_zero_error_zero_markers 226 -> 227, marker total 27540 -> 27064 (-476, exactly the target).
  - Per-file marker diff between baseline and after: only `Lobby/DateSkip/CalendarGridUI.cs` (476 -> 0).
  - Per-file error diff between baseline and after: only `Lobby/DateSkip/CalendarGridUI.cs` (290 -> 0).
  - `DateSkipController.cs` is unchanged and still compiles with the same error profile; the
    reconstructed `CalendarGridUI` keeps every member it consumes (`Style` with identical field
    order, public `arinVisits` field, `CardWidth { get; private set; }`, `Init(RectTransform, Style)`,
    `Populate(int,int,int)`, `HighlightDay(int)`, `SetArinVisitDays(params Vector2Int[])`).

## Sources / method

- Baseline tree: `C:\taming\combined` (raw388; pristine copy compiled at `C:\taming\base31tree`).
- Recovered-DLL IL dump: `ilspycmd` + Cpp2IL artifacts normalized into
  `C:\taming\local31\CalendarGridUI.il.txt` (1,56590 B) and `CalendarGridUI.norm.cs` (1,682 lines).
- Reconstructed file compiled in `C:\taming\work31` with `C:\taming\tools\compile_real.py`
  (copy of the owner's `taming/tam09/tools/compile_real.py`), flags and refs recorded in
  `evidence/MANIFEST.json` (`compile_real.py` auto-chose Roslyn `csc.dll`
  `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`, version 4.14.0-3.26064.1).
- Evidence: `evidence/before_compile.json`, `evidence/after_compile.json`,
  `evidence/before_target_errors.txt` (all 290 baseline csc error lines for the target),
  `evidence/after_target_errors.txt`, `evidence/compile_summary.json`, `evidence/MANIFEST.json`.

## Recovered behavior (confirmed from IL / raw388 artifacts)

### Style layout (used to resolve lost memory loads)

Recovered offset table (byte offsets relative to the embedded `Style` struct, consistent with
C# sequential field packing: Font/Sprite pointers 8 B, `Color` 16 B, `Vector2` 8 B):

| offset | field | offset | field |
|---|---|---|---|
| +40 | `font` | +C8 | `cardColor` |
| +48 | `arinSprite` | +D8 | `lineColor` |
| +50 | `normalTextColor` | +E8 | `bandColor` |
| +60 | `dimTextColor` | +F8 | `bandTextColor` |
| +70 | `saturdayTextColor` | +108 | `cardSprite` |
| +80 | `sundayTextColor` | +110 | `bandSprite` |
| +90 | `normalCellColor` | +118 | `bandOverhang` |
| +A0 | `highlightCellColor` | +B0/+B4 | `cellSize.x` / `cellSize.y` |
| +B8 | `cellSpacing` | +BC/+C0 | `verticalOffset` / `horizontalOffset` |
| +C4 | `paper` | | |

`verticalOffset`/`horizontalOffset` are **not referenced anywhere in the recovered IL of
CalendarGridUI**; they are only declared in `Style`. They were left unused (no invented layout use).

### `Init(RectTransform parent, Style calendarStyle)`

- `style = calendarStyle; language = PlayerPrefs.GetInt("Language", 1);`
- Creates `GameObject("CalendarPanel", typeof(RectTransform))`, parents to `parent` with
  `SetParent(parent, false)`, sets 4 RectTransform fields (anchorMin/anchorMax/pivot/anchoredPosition)
  and stores `panelRoot` (IL_00c3-IL_01cd).
- `gridWidth = cellSize.x * 7f + cellSpacing * 6f` (IL_01f9-IL_01fc: spacing * 6; cellSize.x * 7;
  sum stored to `gridWidth` and `CardWidth`).
- `gridHeight = cellSpacing * 5f + cellSize.y * 6f` (raw388 `num10 = cellSpacing * 5f`,
  `num11 = cellSize.y * 6f`, `num12 = sum`).
- `bandHeight`: if `paper && bandSprite != null` -> `bandSprite.rect.height - bandOverhang`
  (IL_0365-IL_039b: `get_rect`, subtract bandOverhang), else `110f` (`ldc.r4 110` at IL_1b24).
- `padding`: `paper ? cellSpacing : 0f` (IL_02a2/IL_0265 region; +B8 loaded only on the paper path).
- `totalHeight = bandHeight + 10f + 50f + 10f + gridHeight + padding * 2f`, then `+ 24f` when
  `paper` (raw388 num14..num18, literal 10f/50f/10f/24f preserved). If `paper && cardSprite != null`
  -> `totalHeight = cardSprite.rect.height` (raw388 `num18 = num6` after `get_rect`).
- `halfHeight = totalHeight * 0.5f` (IL_1b12/raw388 `num19`).
- Card:
  - `paper && cardSprite != null`: width = `cardSprite.rect.width`, `CardWidth = that width`,
    color = `Color.white` (raw388 line 518 `Unmanaged memory load: [181F44CC0]`), then
    `card.sprite = style.cardSprite` (IL_0632).
  - otherwise: `CardWidth = gridWidth + 48f` (IL_04d9 `ldc.r4 48`), color = `style.cardColor` (+C8
    lost load at raw388 line 516), then `Shadow` added: `effectDistance` built with two `ldc.r4 -8`
    constants (IL_058a and IL_0607), `effectColor` loaded from static address `181F45030`
    (raw388 lines 569/572).
- MonthBand: created via `CreatePanel(panelRoot, "MonthBand", ...)`.
  - `paper && bandSprite != null`: width = `bandSprite.rect.m_Width` (IL_0793-IL_0797), topY =
    `halfHeight + bandOverhang` (raw388 `num = num43 + 0f` with +118 load), color = `Color.white`
    (`181F44CC0` twice, raw388 lines 1226/1231), then `band.sprite = style.bandSprite` (IL_0813).
  - otherwise: width = card width (`loc14`), color = `style.bandColor` (+E8 lost load, raw388 IL_0657).
- MonthLabel (IL_0816-IL_0a00): `CreateLabel(panelRoot, "MonthLabel", 50, color)` with color =
  `paper ? style.bandTextColor (+F8) : style.normalTextColor (+50)` (raw388 line 481 etc.);
  then sets 5 RectTransform properties on `monthLabelText.rectTransform`
  (anchorMin, anchorMax, pivot, anchoredPosition, sizeDelta).
- WeekdayHeader: `new GameObject("WeekdayHeader", typeof(RectTransform))`, parent `panelRoot`,
  anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta; anchoredPosition.y computed as
  `halfHeight - bandHeight - 10f` (IL_0b01-IL_0b1c: `loc12 - loc15` then `- 10f`).
  Adds `HorizontalLayoutGroup`: `spacing = style.cellSpacing` (+B8), `childAlignment =
  TextAnchor.MiddleCenter (4)`, `childControlWidth = true`, `childControlHeight = true`,
  `childForceExpandWidth = false`, `childForceExpandHeight = false` (IL_0bf2-IL_0c42).
- Weekday loop `i = 0..6` (IL_0c47-IL_0dfd):
  - name `"Weekday_" + i.ToString()`;
  - base color `paper ? normalTextColor (+50) : dimTextColor (+60)` (norm lines 517-528);
  - `i == 0` -> `sundayTextColor (+80)`, `i == 6` -> `saturdayTextColor (+70)`;
  - `CreateLabel(weekdayHeader.transform, name, 28, color)`;
  - `text = UIText.Get("ui.weekday." + i, language)`;
  - `AddComponent<LayoutElement>()`: `preferredWidth = style.cellSize.x (+B0)`,
    `preferredHeight = 50f` (IL_0d93-IL_0dfd).
- Grid (IL_0f21-IL_147f):
  - `new GameObject("Grid", typeof(RectTransform))`, `gridRoot = GetComponent<RectTransform>()`,
    parent `panelRoot`, anchors/pivot/anchoredPosition/sizeDelta;
  - `sizeDelta = (gridWidth + 2*padding, gridHeight + 2*padding)` (IL_1158-IL_11db arithmetic);
  - `if (style.paper)` adds `Image`, color = `style.lineColor (+D8)` (IL_1220-IL_1354);
  - adds `GridLayoutGroup`: `padding = new RectOffset(p, p, p, p)` (IL_13c5),
    `cellSize = style.cellSize`, `spacing = (cellSpacing, cellSpacing)`,
    `constraint = FixedColumnCount (1)`, `constraintCount = 7`, `childAlignment = UpperCenter (1)`
    (IL_1421-IL_147f).
- Cell loop `i = 0..41` (IL_14a4..IL_1fdf):
  - `new GameObject("Cell_" + i, typeof(RectTransform), typeof(Image))` (IL_1607, IL_1fb1-IL_1fc3);
  - parent to `gridRoot` (`SetParent(gridRoot, false)`), `Image` color = `style.normalCellColor (+90)`
    (raw388 +90 load note), stored in `cellBackgrounds[i]` (IL_17e3);
  - `cellRect = cellObject.GetComponent<RectTransform>()`;
  - `Text label = CreateLabel(cellRect, "Number", 32, style.normalTextColor (+50))` (IL_1821 `ldc.i4 32`, +50);
  - label rect: `anchorMin`, `anchorMax`, `offsetMin`, `offsetMax` (IL_1889/IL_1ec3/IL_1ed5/IL_1f15);
  - stored in `cellTexts[i]`.

### Other methods (all recovered from IL)

- `SetArinVisitDays(params Vector2Int[] visits)` -> `arinVisits = visits;`
- `GetArinMarker(int n)`: if `arinMarkers.Count <= n` creates `"ArinMarker"` with RectTransform+Image,
  parents to `panelRoot`, `sprite = style.arinSprite (+48)`, `raycastTarget = false`,
  `SetActive(false)`, adds to `arinMarkers`; returns `arinMarkers[n]`.
- `SetCellTextCorner(int index, bool corner)`:
  - `!corner`: sets pivot, anchorMin, anchorMax, offsetMin, offsetMax; `alignment = MiddleCenter (4)`;
    `fontSize = 32` (raw388 lines 1486-1499).
  - `corner`: sets anchorMin, anchorMax, pivot, anchoredPosition, sizeDelta; `alignment = UpperLeft (0)`;
    `fontSize = 18` (raw388 lines 1502-1516).
- `UpdateArinMarkers(int month)`:
  - for each index in `arinCellIndices`: `SetCellTextCorner(index, false)`;
  - `arinCellIndices.Clear()` (IL_004f memory-load + IL_006d lost `List<int>.Clear`);
  - for each marker in `arinMarkers`: if non-null, `SetActive(false)` (IL_007d-IL_00b6);
    the pool `arinMarkers` is **not** cleared (IL_03a7 branches straight to IL_00cf);
  - returns if `style.arinSprite == null` (IL_00cf-IL_00ee);
  - iterates `arinVisits`: `cellIndex = visit.y + monthStartWeekday - 1`
    (IL_0138 `shr 32` extracts Vector2Int.y; + monthStartWeekday - 1);
    skips when `visit.x != month` (IL_0169-IL_017c), `cellIndex > 41` (IL_0186 `cgt 41`),
    or `arinCellIndices.Contains(cellIndex)` (IL_01a3-IL_01bb);
  - `marker = GetArinMarker(markerIndex)`, reparents under `cellBackgrounds[cellIndex].transform`
    (`SetParent(..., false)`, `SetSiblingIndex(0)`), sets anchorMin/anchorMax/pivot,
    anchoredPosition (lost bogus MousePositionDebug call), `sizeDelta = new Vector2(sprite.rect.width,
    sprite.rect.height)`, `SetActive(true)`, `SetCellTextCorner(cellIndex, true)`,
    `arinCellIndices.Add(cellIndex)`, increments markerIndex.
- `GetColumnTextColor(int column, Color defaultColor)`: switch `0 -> style.sundayTextColor (+80)`,
  `6 -> style.saturdayTextColor (+70)`, default -> `defaultColor` (IL_0000-IL_0084).
- `GetMonthLabel(int month)`: `UIText.Get("ui.month." + month.ToString(), language)`
  (IL_0038-IL_0061; the lost memory load `1829A6BB8` is the `month` argument).
- `Populate(int year, int month, int highlightDay)`:
  - `monthLabelText.text = UIText.Get("ui.month." + month + ...)` (inlined GetMonthLabel; `month`
    arg was lost as `1829A6BB8` in raw388/norm);
  - `monthStartWeekday = GameCalendar.GetWeekdayIndex(year, month, 1)` (IL_0031);
  - `daysInMonth = GameCalendar.GetDaysInMonth(month)` (IL_0048);
  - `previousMonth = (month == 1) ? 12 : month - 1` (IL_0056-IL_0086),
    `daysInPreviousMonth = GameCalendar.GetDaysInMonth(previousMonth)` (IL_0093);
  - loop `i = 0..41`: `isCurrentMonth = i >= monthStartWeekday && i < monthStartWeekday + daysInMonth`
    (IL_00b4-IL_0104); day number, `cellTexts[i].text = day.ToString()`,
    `column = i % 7` (IL_0149 imul-remainder pattern), `cellTexts[i].color = GetColumnTextColor(...)`,
    `cellBackgrounds[i].color = style.normalCellColor`;
  - after loop: `UpdateArinMarkers(month)` (IL_025a), `HighlightDay(highlightDay)` (IL_0264).
- `HighlightDay(int day)`:
  - `index = monthStartWeekday + day - 1`; if `index > 41` return (IL raw `cgt`/`brtrue`, no `< 0` guard);
  - resets all 42 `cellBackgrounds[i].color = style.normalCellColor (+90)`;
  - `cellBackgrounds[index].color = highlight color` (see inference below).
- Constructor: arrays 42, `arinVisits = new Vector2Int[0]`, two empty lists (raw388 lines 1966-1971).

## Inferred values / hypotheses (Cpp2IL lost struct/Color/Vector2 literals)

Cpp2IL collapsed every `Vector2`/`Color` literal into one reused struct temp, and constant
`cellSpacing`/`cellSize` loads into `0f`, so exact literals cannot be read back from the recovered
DLL IL. The following are **inferred** (semantics preserved, constants chosen to be geometrically
consistent with the recovered formulas); they are not claimed as byte-exact originals:

1. **Panel / rect anchors, pivots, positions, sizes** (lost `Vector2` temps in `Init`, `CreatePanel`,
   `SetCellTextCorner`, `UpdateArinMarkers`):
   - `panelRoot`: centered anchors/pivot `(0.5, 0.5)`, `anchoredPosition = Vector2.zero`,
     `sizeDelta = Vector2.zero` (one `Vector2` local passed to 4 RectTransform setters at IL_016d-IL_01b4).
   - `CreatePanel` and panel rects (`MonthLabel`, `WeekdayHeader`, `Grid`): anchorMin = anchorMax =
     `(0.5, 0.5)`, pivot `(0.5, 1)` (top-center), `anchoredPosition = (0, topY)`,
     `sizeDelta = (width, height)`. This makes the recovered geometry exact:
     card spans `[halfHeight - totalHeight, halfHeight] = [-halfHeight, +halfHeight]`; band spans
     `[halfHeight - bandHeight, halfHeight (+ bandOverhang for paper)]`; weekday header top =
     `halfHeight - bandHeight - 10f`; grid top = weekday top - 50f - 10f; grid bottom = -halfHeight
     (non-paper) and the paper band sprite's full `rect.height` = `bandHeight + bandOverhang` fills
     the band area down to `halfHeight - bandHeight` exactly.
   - `MonthLabel` rect: top at band top, height = `bandHeight` (or full band sprite rect height in
     paper mode), width = `gridWidth`; text is MiddleCenter aligned. (IL only shows 5 setters; values lost.)
   - `WeekdayHeader` sizeDelta: `(gridWidth, 50f)`; `Grid` topY: `halfHeight - bandHeight - 10f - 50f - 10f`
     (only weekday header y arithmetic survived in IL; grid y derived from identical 10/50/10 layout terms).
   - `CreatePanel` RectOffset padding: `(int)padding` for all four sides (same lost `RectOffset` args).
   - Cell `Number` label rect: full stretch (`anchorMin (0,0)`, `anchorMax (1,1)`,
     `offsetMin/offsetMax (0,0)`).
   - `SetCellTextCorner(false)`: centered/stretched (`pivot (0.5,0.5)`, anchors 0..1, zero offsets).
   - `SetCellTextCorner(true)`: top-left corner (`anchorMin/anchorMax/pivot (0,1)`,
     `anchoredPosition (4,-2)`, `sizeDelta (style.cellSize.x, 24f)`).
   - Arin marker rect: center anchors/pivot `(0.5, 0.5)`, `anchoredPosition Vector2.zero`,
     `sizeDelta = arinSprite.rect.size` (size source confirmed from `get_rect`; anchor values lost).
2. **Card shadow effectColor (`181F45030`)**: static palette color shared with the
   `DateSkipSidePanel` Memo shadow and `SecretCodeWindow` "Dim" overlay, so it is a dark translucent
   color; reconstructed as `new Color(0f, 0f, 0f, 0.35f)`. Exact RGBA is unknown.
3. **Card shadow effectDistance**: `new Vector2(-8f, -8f)` based on two `ldc.r4 -8` constants around
   the `set_effectDistance` call (IL_058a, IL_0607); exact x/y assignment is lost.
4. **`HighlightDay` highlight color**: raw388 loads `style.normalCellColor (+90)` inside the reset
   loop and the final `cellBackgrounds[index]` assignment reuses the same temp with no fresh load;
   `+A0` (`highlightCellColor`) is never loaded anywhere in the recovered IL. Reconstructed as
   `style.highlightCellColor`, the only style field whose purpose matches the final assignment.
5. **`Populate` day-number formulas and default text colors**:
   - current-month cell: day = `i - monthStartWeekday + 1`;
   - previous-month cells (`i < monthStartWeekday`): day = `daysInPreviousMonth - (monthStartWeekday - 1 - i)`
     (last days of previous month, standard calendar layout);
   - next-month cells: day = `i - (monthStartWeekday + daysInMonth) + 1`;
   - default text color `isCurrentMonth ? normalTextColor : dimTextColor`, overridden for Sunday
     (column 0) / Saturday (column 6) via `GetColumnTextColor`.
   The IL lost the `int` day local (`default`) and the color struct temps; the week/column structure
   (`i % 7`, weekend branch, 42 cells) is recovered from IL.
6. **`UpdateArinMarkers` bounds**: IL checks only `visit.x == month`, `cellIndex <= 41`
   (`cgt 41` -> skip) and `Contains`; there is no explicit `cellIndex >= 0` check, and no
   `arinMarkers.Clear()` (markers are pooled/reused). Kept exactly as IL shows (no extra guard added).
7. **Font fallback**: `style.font != null ? style.font : Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`
   (exact string `"LegacyRuntime.ttf"` preserved in norm IL lines 1492-1500).
8. **`GetColumnTextColor`**: recovered IL only copies the `.r` component in each branch (g/b/a
   writes lost to struct temps). Reconstructed as returning the full `Color` field / `defaultColor`.

## Verification

Commands and exact outputs are in `evidence/` and in `reports/helpers/tam09-agent-31.md`.
No `//IL_`, `Cpp2ILHelpers.NoteDecompilerIssue`, `Method not found @`, `Cpp2IL` strings, placeholders,
`NotImplementedException`, or empty reconstructed methods remain in the override.
