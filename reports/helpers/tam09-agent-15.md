# tam09 helper — agent-15: `ActionListPanel.cs` clean IL reconstruction

## Summary

Reconstructed `Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` from the recovered
Assembly-CSharp DLL IL (7,687-line IL dump, 26 methods) and replaced the Cpp2IL raw388
file with a clean real-logic override on branch `agent-15/help-tam09`.

- Target result: **329 -> 0 Roslyn errors**, **534 -> 0 active markers**
  (`//IL_` 320, `NoteDecompilerIssue` 154, `Method not found @` 60 in raw388).
- Full 388-source raw388 harness: errors **13968 -> 13639** (-329, exactly the target),
  files_with_errors **139 -> 138**, files_zero_error **249 -> 250**,
  files_zero_error_zero_markers **226 -> 227**, markers **27540 -> 27006** (-534).
- Per-file diff is exclusive to `ActionListPanel.cs`; all other 387 files keep
  identical error and marker counts (no regression).
- Override sha256
  `60f2a4d214aa0ab7fef34e18241c77d154851a4058276d76935b179516579a91`,
  15,921 B / 521 lines (raw388 baseline: 100,492 B / 2,723 lines, sha256
  `20b7094c1eb774d0a5dee790ed9f0e8c6e343e44c1b3189c9a4ebc2a92390e2b`).
- Raw388 baseline error breakdown for the target: CS0030 x245, CS0037 x26,
  CS1061 x21, CS0029 x21, CS0266 x9, CS0019 x6, CS0023 x1 (plus 9 CS8500 warnings).
  After log has 0 matching lines for `ActionListPanel.cs`.
- This supersedes the tam09 owner blocker note `notes/ActionListPanel_BLOCKER.md`
  (which recorded raw388 as blocked with no override).

## Changes

New files on branch `agent-15/help-tam09` (all under repo):

- `taming/tam09/helpers/agent-15/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs`
  — clean reconstruction (identical copy at
  `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs`).
- `taming/tam09/helpers/agent-15/NOTES.md` — method-by-method confirmed IL behavior,
  inferred/lost-value hypotheses, and evidence map.
- `taming/tam09/helpers/agent-15/evidence/MANIFEST.json` — hashes, baseline/after
  metrics, compile commands, marker/error breakdowns, hypotheses list.
- `taming/tam09/helpers/agent-15/evidence/before_compile.json` — baseline raw388
  compile JSON (`C:\taming\base15b.json`).
- `taming/tam09/helpers/agent-15/evidence/after_compile.json` — after compile JSON
  (`C:\taming\w15.json`).
- `taming/tam09/helpers/agent-15/evidence/before_target_errors.txt` — all 329
  baseline csc error lines for `ActionListPanel.cs`.
- `taming/tam09/helpers/agent-15/evidence/after_target_errors.txt` — 0-match grep
  confirmation for the target.
- `taming/tam09/helpers/agent-15/evidence/compile_summary.json` — compact before/after
  summary (13968 -> 13639 errors, 27540 -> 27006 markers, only target changed).
- `reports/helpers/tam09-agent-15.md` — this report.

No other file was modified. No DLLs, game binaries, or secrets were committed.

### Reconstruction scope

All 26 recovered IL methods are represented with real logic: fields/properties
(`Instance`, `IsOpen`, `ContentRect`, `CurrentPart`, public `currentPart`),
`Awake`/`OnDestroy`, `ShowPart`, `ShowCustomEntries`, `SetFooterButton`,
`SetFooterInteractable`, `BuildFooterButton`, `SetResetInteractable`,
`SetHeaderTools`, `SetTitleColor`, `SetLevelVisible`, `Hide`, `RefreshLevel`,
`ClearEntries`, `AddEntrySpacer`, `BuildHeader`, `BuildHeaderTools`, `CreateLabel`,
and the constructor defaults. Public API shape matches the raw388 declarations,
and sibling scripts (`SelfActions.cs`, `SMMassage.cs`, `M1Massage.cs`,
`MassageModeUI.cs`, etc.) keep their exact baseline error counts.

Confirmed details preserved from IL include: ctor numeric defaults (headerFontSize
30, levelFontSize 18, headerWidth 370f, headerSpacing 14f, gaugeSize 140x16,
headerBottomSpacing 10f, dividerThickness 2f, resetButtonSize 86x34, resetFontSize
18, footerButtonSize 140x46, footerMargin 16x16, footerFontSize 24), the
`headerFontSize * 1.6f` header height, `ldc.r4 0.5` radius factors for reset/footer
buttons, the `headerBottomSpacing * 0.5f + dividerThickness * 0.5f` divider offset
terms, `RefreshLevel`'s integer `div` (preserved faithfully rather than "fixed" to
float division), `CreateLabel` `TextAnchor.MiddleLeft` (3) and
`HorizontalWrapMode.Overflow` (1), and `ClearEntries`
`GetComponentsInChildren<ActionEntryButton>(true)`.

Inferred only where Cpp2IL "Unmanaged memory load" / lost-operand notes destroyed the
value; all such items are explicitly listed as hypotheses in `NOTES.md`:
serialized `Color` defaults (ctor IL lost `Color` locals / static loads; numeric
defaults are confirmed), `AddEntrySpacer` `rect.height * 0.5f`, header layout
anchors/pivots/HLG flag writes, divider offset formula shape around the confirmed
0.5f terms, `ColorBlock.defaultColorBlock`, `HeaderSpacer` zero sizeDelta/flexible
height, `RefreshLevel` `Vector2(ratio, 1f)`/`ratio > 0f`, Cpp2IL null-check/`?.`
normalization, and `ShowCustomEntries` `Nullable<Color>` + coalesce. No placeholder,
stub, or clean-room invented gameplay logic is present.

## Verification

Harness: `C:\taming\tools\compile_real.py` (sha256
`101a38303a8f81ca349fdee1a0266b06362cbecda771893ddf6b567691f378f7`), refs
`C:\taming\unityrefs\refs2` (167 refs), real
`C:\taming\System.Runtime.CompilerServices.Unsafe.dll`. Roslyn
`C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll` version
`4.14.0-3.26064.1 (450493a9)`, dotnet CLI `11.0.101`, Python `3.12.10`.

Baseline command (pristine raw388 tree `C:\taming\combined`):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\combined `
  --log C:\taming\base15b.log --json C:\taming\base15b.json `
  --refs C:\taming\unityrefs\refs2 `
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

Observed baseline: `rc=1, sources=388, refs=167, errors=13968,
files_with_errors=139, files_zero_error=249,
files_zero_error_zero_markers=226`; `ActionListPanel.cs` = 329 errors, 534 markers.

After command (tree `C:\taming\work15tree` = raw388 with only `ActionListPanel.cs`
replaced by the reconstruction):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\work15tree `
  --log C:\taming\w15.log --json C:\taming\w15.json `
  --refs C:\taming\unityrefs\refs2 `
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

Observed after: `rc=1, sources=388, refs=167, errors=13639,
files_with_errors=138, files_zero_error=250,
files_zero_error_zero_markers=227`; `ActionListPanel.cs` absent from
`per_file_errors` (0 errors), `per_file_markers['ActionListPanel.cs'] == 0`.
`Select-String -Path C:\taming\w15.log -Pattern 'ActionListPanel\.cs'` -> 0 matches.
Text marker scan of the reconstruction: `//IL_` = 0, `NoteDecompilerIssue` = 0,
`Method not found @` = 0.

Additional verification:
- Normalized per-file diff: error diff only `ActionListPanel.cs` (329 -> absent),
  marker diff only `ActionListPanel.cs` (534 -> 0); all other files identical.
- `python C:\taming\tools\summarize15.py` confirmed the totals and breakdowns above
  and wrote `evidence/compile_summary.json`.
- `dotnet ...\csc.dll -version` -> `4.14.0-3.26064.1 (450493a9)`.
- Checked remote branches before delivery: `origin/helpers/tam09/agent-16` contains
  only the FLEET claim commit (no override), and no other helper had pushed an
  `ActionListPanel.cs` override; agent-16 SSH was unreachable, so no competing
  override conflicted with this delivery.

## Handoff / Next steps

- Owner agent-38: promote
  `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` (identical to
  the helper copy) into the tam09 override set, re-run `verify_tam09.py` / full
  harness, and update `notes/ActionListPanel_BLOCKER.md` and the blocker JSON now that
  ActionListPanel is clean.
- Optional: if the serialized `ActionListPanel` prefab/scene YAML can be inspected in
  the AssetRipper export, confirm the nine inferred color defaults; no code change is
  needed if they match, otherwise update the `[SerializeField]` defaults and recompile.
- No unresolved blocker remains for this helper assignment.
