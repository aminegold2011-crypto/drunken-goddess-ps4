# tam09 helper — agent-31: `Lobby/DateSkip/CalendarGridUI.cs` reconstruction

## Summary

Reconstructed `Lobby/DateSkip/CalendarGridUI.cs` (assigned slice of tam09 batch B) from the
recovered Assembly-CSharp DLL IL (`CalendarGridUI.il.txt` / normalized ILSpy) and raw388 baseline
into clean, real C# with the recovered behavior intact.

- Baseline (pristine raw388): **290 Roslyn errors**, **476 markers**
  (311 `//IL_` lines, 138 `Cpp2ILHelpers.NoteDecompilerIssue` calls, 27 `Method not found @`).
- After override: **0 Roslyn errors**, **0 markers**, 0 warnings for the target file.
- Full-tree compile (388 .cs / 167 refs) drops 13968 -> 13678 errors (-290, exactly the target)
  and marker total 27540 -> 27064 (-476, exactly the target). Per-file diff confirms **only**
  `Lobby/DateSkip/CalendarGridUI.cs` changed; no regressions in any other file
  (files_with_errors 139 -> 138, zero-error 249 -> 250, zero-error-zero-markers 226 -> 227).
- No placeholders/stubs/`NotImplementedException`; all public API used by `DateSkipController`
  is preserved (`Style` field order unchanged, public `arinVisits` field, `CardWidth`, `Init`,
  `Populate`, `HighlightDay`, `SetArinVisitDays`). `DateSkipController.cs` itself is unchanged.

## Findings

- Recovered the Style field offsets (+40..+118) that Cpp2IL left as memory-load notes, which
  resolved every lost style field reference (paper/card/band/line/text/cell colors, sprites,
  cellSize/cellSpacing, paper flag, bandOverhang). `verticalOffset`/`horizontalOffset` (+BC/+C0)
  are never referenced in CalendarGridUI IL and were left unused rather than inventing layout use.
- Recovered the full `Init` geometry from preserved IL float arithmetic: `gridWidth =
  cellSize.x*7 + cellSpacing*6`, `gridHeight = cellSpacing*5 + cellSize.y*6`, `bandHeight =
  bandSprite.rect.height - bandOverhang` (paper+bandSprite) else `110f`, `padding = paper ?
  cellSpacing : 0f`, `totalHeight = bandHeight + 10 + 50 + 10 + gridHeight + 2*padding (+24 if
  paper)`, overridden to `cardSprite.rect.height` in paper-card mode; `CardWidth = gridWidth`
  initially, `cardSprite.rect.width` (paper) or `gridWidth + 48f` (otherwise).
- Recovered panel/card/band/label/weekday/grid/cell construction, `HorizontalLayoutGroup` and
  `GridLayoutGroup` settings (cellSize, spacing, FixedColumnCount=7, UpperCenter), weekday
  colors/names/`LayoutElement`, cell `Number` labels, `GetMonthLabel`/`GetColumnTextColor`,
  `Populate` week/day ordering and `UpdateArinMarkers`/`HighlightDay` control flow.
- Cpp2IL collapsed every `Vector2`/`Color` literal and some constants into reused struct temps.
  Exact literals are unrecoverable from the recovered DLL IL; inferred layout geometry, the
  shadow RGBA (`181F45030` -> dark translucent), the two `-8` shadow offset components, the
  `HighlightDay` target color (`+A0 highlightCellColor`), and the `Populate` day formulas are
  documented as hypotheses with their IL evidence in `taming/tam09/helpers/agent-31/NOTES.md`.
- Notable IL facts mirrored exactly: `arinMarkers` is a reusable pool and is **not** cleared in
  `UpdateArinMarkers` (only deactivated); `arinCellIndices.Clear()` is the lost `List<int>.Clear`
  call; marker eligibility checks `visit.x == month`, `cellIndex > 41` skip and duplicate
  `Contains` guard with no extra `< 0` guard; `HighlightDay` has no `< 0` guard either.

## Changes

Committed on branch `agent-31/help-tam09` (only these files):

- `taming/tam09/helpers/agent-31/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/CalendarGridUI.cs`
  — clean reconstruction (sha256 `5d6c785ab2a5dc0fde1311ae101da6c7a1054895e526bd614fea3e0a35f8e220`,
  14,992 B / 523 lines; baseline was 71,129 B / 1,974 lines).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/CalendarGridUI.cs`
  — byte-identical copy at the overrides path (matches the path agent-8's tam09 WIP used).
- `taming/tam09/helpers/agent-31/evidence/` — `before_compile.json`, `after_compile.json`,
  `before_target_errors.txt` (all 290 baseline csc errors for the target),
  `after_target_errors.txt`, `compile_summary.json`, `MANIFEST.json` (sha256 + counts + exact
  commands/flags/csc version).
- `taming/tam09/helpers/agent-31/NOTES.md` — repair-to-IL mapping, confirmed vs inferred ledger.
- `reports/helpers/tam09-agent-31.md` — this report.

## Verification

Harness: `C:\taming\tools\compile_real.py` (copy of owner's
`taming/tam09/tools/compile_real.py`); it auto-selected `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`
(Roslyn 4.14.0-3.26064.1, `dotnet` CLI 11.0.101, Python 3.12.10). Refs: `C:\taming\unityrefs\refs2`
(167 DLLs incl. real `System.Runtime.CompilerServices.Unsafe.dll`) with owner flags
(`-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+
-debug- -optimize-` + `-nowarn:...` list).

Baseline command (pristine `C:\taming\combined` copied to `C:\taming\base31tree`):

```
python C:\taming\tools\compile_real.py --src C:\taming\base31tree --log C:\taming\base31r.log --json C:\taming\base31r.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

Result: `{"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}` —
target `Lobby/DateSkip/CalendarGridUI.cs`: 290 errors, 476 markers
(top error codes: CS0030 x199, CS0037 x32, CS0019 x14, CS1061 x13, CS0266 x12, CS1503 x9,
CS0029 x8, CS0023 x2, CS0165 x1).

After command (`C:\taming\work31` = copy of raw388 with only the target replaced):

```
python C:\taming\tools\compile_real.py --src C:\taming\work31 --log C:\taming\work31.log --json C:\taming\work31.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

Result: `{"rc": 1, "sources": 388, "refs": 167, "errors": 13678, "files_with_errors": 138, "files_zero_error": 250, "files_zero_error_zero_markers": 227}` —
target: 0 errors (absent from `per_file_errors`), 0 markers, 0 csc log lines matching
`CalendarGridUI.cs`; file contains 0 occurrences of `//IL_`, `Cpp2ILHelpers.NoteDecompilerIssue`,
`Method not found @`, `Cpp2IL`.

Differential check (Python over `base31r.json` vs `work31.json`):
- error diffs: `[('Lobby/DateSkip/CalendarGridUI.cs', 290, 0)]` — count 1 (only target)
- marker diffs: `[('Lobby/DateSkip/CalendarGridUI.cs', 476, 0)]` — count 1 (only target)
- marker totals: 27540 -> 27064 (delta -476).

## Handoff / Next steps

- Owner agent-38: integrate the override from
  `taming/tam09/helpers/agent-31/Assets/Scripts/Assembly-CSharp/Lobby/DateSkip/CalendarGridUI.cs`
  (or the identical `taming/overrides/...` copy) into the tam09 tree; re-run
  `taming/tam09/verify_tam09.py` / owner manifest to include agent-31's file.
- Reviewers/verifiers: the inferred constants in `NOTES.md` (lost Cpp2IL struct/Color literals)
  can only be made byte-exact from original Taming runtime/editor data (e.g. original
  `GameAssembly.dll` or a runtime capture of the Date Skip calendar); the logic/control flow and
  every recovered numeric/string/field-offset constant are documented with IL evidence. If such
  original data becomes available, revisit: static color `181F45030`, `SetCellTextCorner` corner
  rect values, shadow offset vector, `MonthLabel`/`Grid` rect vectors, and the (already standard)
  `Populate` day-number formulas.
- Further tam09 helpers on other batch B files: reuse the same offset-table + raw388/norm-IL
  cross-check method; `DateSkipController.cs` Style tooltips (lines ~340-460) confirm field meanings.
