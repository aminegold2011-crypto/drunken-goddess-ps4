# tam13 ΓÇö Helper report: agent-27 (ActionListPanel.cs clean full-file override)

Agent: **27** (helper) ┬╖ Branch: `agent-27/help-tam13` ┬╖ Task: `tam13` (owner agent-59)
Base: `origin/main` `71435aa6` ┬╖ Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `ActionListPanel.cs` reconstructed from the
recovered `Assembly-CSharp.dll` IL, the raw decompiled source, and the serialized
`ActionListPanel` values in `MassageRoom.unity`:

| File | Bytes | Lines | SHA-256 | Errors before ΓåÆ after | Markers before ΓåÆ after |
|---|---:|---:|---|---:|---:|
| `ActionListPanel.cs` | 17,869 | 537 | `8f6b3b53ae480f663c70c3f808db5a64736769b129337157f6ed50cf2eea2a49` | 329 ΓåÆ 0 | 534 ΓåÆ 0 |

Full-tree 388-source compile against 167 references: **12,245 ΓåÆ 11,916 errors (-329)**,
files with errors **118 ΓåÆ 117**, zero-error files **270 ΓåÆ 271**, zero-error + 0-marker files
**249 ΓåÆ 250**, **0 regressions** in any other file.

The override is committed in two identical copies:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` (canonical override path)
- `taming/tam13/helpers/agent-27/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` (helper drop, a11 convention)

Evidence: `taming/tam13/helpers/agent-27/evidence/{manifest.json,compile_run.txt,baseline_merged.json,after_actionlistpanel.json}`
and `taming/tam13/helpers/agent-27/README.md`.

Honest scope note: **`ArinRequest.cs` (374 errors / 873 markers) was not started** in this
session; all effort went into finishing `ActionListPanel.cs` to a verifiable 0/0 state rather
than leaving two partial files. No partial `ArinRequest.cs` candidate exists.

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not committed).
  Note: owner a59's README cites the 3,724,800 B variant (`2B28D301...`); the 3,726,848 B
  variant is the one used by helpers a11 and a18 and matches the method bodies in the prior
  tam12/tam13 notes. No claim is made that RVAs are byte-identical to the other variant.
- Tools: `ilspycmd` 11.3.0.10298 at `C:\taming\dotnettools`; IL dump
  `C:\taming\il\out\ActionListPanel.il` (236,364 B), C# decompile
  `C:\taming\out\alp_ilspy.cs` (115,093 B); raw stripped source
  `C:\taming\out\alp_clean_raw.txt` (2,249 lines).
- Scene reference: `MassageRoom.unity` `MonoBehaviour &1316` serialized `ActionListPanel`
  fields (host-only). Values: `headerFontSize=30`, `levelFontSize=18`, `headerWidth=370`,
  `headerSpacing=10`, `headerBottomSpacing=8`, `gaugeSize=(140,16)`,
  `resetButtonSize=(86,34)`, `footerButtonSize=(140,46)`, `footerMargin=(16,16)`,
  `footerFontSize=24`, `resetFontSize=18`; colors `partNameColor=(0.9529412,0.9137255,0.85490197,1)`,
  `levelColor=(0.90588236,0.7176471,0.4745098,1)`, `gaugeBackColor=(0.05,0.05,0.05,0.9)`,
  `gaugeFillColor=(0.85,0.85,0.85,1)`, `dividerColor=(1,1,1,0.35)`,
  `resetButtonColor=(1,1,1,0.12)`, `resetTextColor=(1,1,1,1)`,
  `footerButtonColor=(0.94509804,0.32156864,0.38431373,1)`, `footerTextColor=(1,1,1,1)`.

### Recovered logic (IL-confirmed)

- **Structure/API**: `CustomEntry` nested struct, all 26 serialized/private fields with original
  names, types, `[Header]`/`[Tooltip]`/`[SerializeField]` attributes, `Instance`, `IsOpen`,
  `ContentRect`, `CurrentPart`, `Awake`, `OnDestroy`, `ShowPart`, `ShowCustomEntries`,
  `SetFooterButton`, `SetFooterInteractable`, `SetResetInteractable`, `SetTitleColor`,
  `SetLevelVisible`, `Hide`, `RefreshLevel`, `ClearEntries`, `AddEntrySpacer`, `BuildHeader`,
  `BuildHeaderTools`, `BuildFooterButton`, `CreateLabel`. Public callers in the merged tree
  (`S1Massage`, `SMMassage`, `M1Massage`, `SleepCutController`, `MassageTutorial`, `UIManager`,
  `TargetManager`, `ActionOrderManager`, `BodyPoseController`, `RageReaction`, `SRouteMassage`)
  compile unchanged against the override.
- **Constructor initializers** (recovered from `.ctor` IL): `headerFontSize=30`,
  `levelFontSize=18`, `headerWidth=370f`, `headerSpacing=14f`, `gaugeSize=(140,16)`,
  `headerBottomSpacing=10f`, `dividerThickness=2f`, `resetButtonSize=(86,34)`,
  `resetFontSize=18`, `footerButtonSize=(140,46)`, `footerMargin=(16,16)`,
  `footerFontSize=24`, `entrySpacers = new List<GameObject>()`.
- **ShowPart**: early `Hide()` when `currentPart == partKey`; `content.SetActive(true)`;
  `ClearEntries()`; `CurrentPosePath`; `MassageActionTable.GetActions(pose, partKey)`; exact
  warning text `[ActionListPanel] No actions for part '...' in pose .... Check the target's Part Key or MassageActions.csv.`;
  `isSelf = partKey == "self"`; `unlockedLevel = isSelf ? 0 : State.GetUnlockedLevel(partKey)`;
  `canUnlock = isSelf ? nowPlayer.m >= unlockM : number <= unlockedLevel` (IL `clt` negation
  for self, `sub/xor/clt/ceq/ceq/or` pattern for non-self); `unlocked = canUnlock && !DemoLocked`;
  `isNew = !isSelf && unlocked && State.IsNewAction(partKey, number)`; single merged
  `Instantiate(entryPrefab, entryContainer)` + `entry.Setup(key, unlocked, level, newPart, number, demoLocked)`;
  tail `partName.SetKey("part_" + partKey)`, `partNameColor`, `SetLevelVisible(!isSelf)`,
  `SetHeaderTools(null)`, footer hide + `onFooter=null`, `RefreshLevel(partKey)` if not self,
  `currentPart = partKey`.
- **ShowCustomEntries**: activate + clear; `items` loop with `AddEntrySpacer()` when
  `entry.spaceBefore`; `Instantiate` + `SetupCustom(key, onClick, interactable, suffix, onPress, onRelease)`;
  null-guarded `partName.SetKey(titleKey)` and color; hide `levelLabel`/`expGauge`;
  `SetHeaderTools(onReset)`; footer hide + `onFooter=null`; `currentPart=null`.
- **Footer/header controls**: `SetFooterButton` builds the footer lazily when `key != null &&
  footerButton == null`, sets `onFooter`, toggles active by `key != null`, and only when key is
  non-null calls `footerLabel.SetKey(key)` and sets `interactable`; `SetFooterInteractable` /
  `SetResetInteractable` null-guarded; `SetHeaderTools(reset)` sets `onReset`, toggles divider
  and reset button active on `reset != null`, and forces `resetButton.interactable = false`;
  `Hide` clears entries, nulls `currentPart`, deactivates `content` if non-null.
- **RefreshLevel**: `GetLevel`, `IsMaxLevel ? "Lv.{0} MAX" : "Lv.{0}"`, `string.Format`,
  `LanguageManager.GetCurrentFont() != null ΓåÆ levelLabel.font`, `GetExpToNext > 0` gate with
  `1f` fallback, `expFill.rectTransform.anchorMax` update, `expFill.enabled = !(fill < 0) && !(fill == 0)`.
- **ClearEntries / AddEntrySpacer**: `GetComponentsInChildren<ActionEntryButton>(true)` loop
  deactivates and destroys each `gameObject`; spacers loop deactivates/destroys non-null
  entries then `entrySpacers.Clear()`. `AddEntrySpacer` reads `entryPrefab.transform as
  RectTransform` ΓåÆ `rect`, creates `EntrySpacer` with `RectTransform` + `LayoutElement`,
  parents to `entryContainer`, sets `sizeDelta`, `preferredHeight = size.y`, `minHeight = size.y`,
  `flexibleHeight = 0f`, then `entrySpacers.Add(go)`.
- **BuildHeader / BuildHeaderTools / BuildFooterButton / CreateLabel**: object hierarchy,
  component order, names (`PartHeader`, `PartName`, `Level`, `ExpGauge`, `FillArea`, `Fill`,
  `HeaderSpacer`, `Divider`, `ResetButton`, `FooterButton`, `Label`), `HorizontalLayoutGroup`
  flags, `headerHeight = headerFontSize * 1.6f`, `LayoutElement.preferredWidth/Height`,
  `RoundedSprite.Apply(radius = size.y * 0.5f)`, `ColorBlock.defaultColorBlock`, `ButtonHoverScale.selectable`,
  `ButtonLabelDim.AddTo`, `LocalizedText.SetKey("sm_reset")`, label alignment/styles/stretch,
  and `CreateLabel` using `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`.

### IL damage and HYPOTHESIS items (not claimed as recovered)

Cpp2IL's stack analysis lost multiple `Vector2`/`Color` constants, struct field loads and locals
in `ActionListPanel`. Every inferred spot carries an explicit `HYPOTHESIS` comment in the source
(16 occurrences; full list in `evidence/manifest.json`):

1. **Color field initializers**: recovered `.ctor` IL loads static addresses for colors
   (`181F45730`, `181F45020`, `181F45760`, `181F45770`, `181F44CC0`, `181F44D70`); values
   cannot be decoded from IL. Initializers use the serialized `MassageRoom.unity` values as
   defaults. In serialized scenes the YAML values override initializers anyway.
2. **ShowPart Setup locals** (`newPart`, `number`, `demoLocked`): assignment blocks are damaged;
   reconstructed as `isNew ? partKey : null`, `isNew ? info.number : 0`,
   `isNew && info.DemoLocked`. IL confirms the single merged `Setup` call and the branch at
   `IL_049a ΓåÆ IL_0776` that only loads `DemoLocked` when `isNew` is true.
3. **ShowCustomEntries title color fallback**: `titleColor ?? partNameColor` (`Color?` handling
   was damaged in IL).
4. **RefreshLevel fill**: IL shows an int32-typed `div` stored into a float slot; reconstructed
   as float division `(float)GetExp(partKey) / (float)expToNext` (int division would make the
   exp gauge read 0 for partial progress). `anchorMax` Vector2 constant was lost; inferred
   `new Vector2(fill, 1f)`.
5. **AddEntrySpacer size**: only `0f` constants survived; inferred `new Vector2(0f, rect.height)`
   and `sizeDelta = size` (`preferredHeight`/`minHeight` confirmed by IL; `flexibleHeight = 0f` confirmed).
6. **BuildHeader**: `sizeDelta` Vector2 lost, inferred `new Vector2(headerWidth, headerHeight)`;
   `FillArea` and `Fill` stretch anchors/offsets lost, inferred full stretch (`anchorMin=0`,
   `anchorMax=1`, zero offsets).
7. **HeaderSpacer**: `sizeDelta` and `flexibleHeight` constant lost; inferred
   `(0, headerBottomSpacing)` and `0f` (`preferredHeight`/`minHeight` confirmed by IL).
8. **BuildHeaderTools divider**: anchors/pivot/sizeDelta lost; only the vertical offset formula
   `(-headerBottomSpacing * 0.5f) + dividerThickness * 0.5f` survived (IL `0x03c0-0x0404`).
9. **BuildHeaderTools reset button**: anchors/pivot/anchoredPosition lost; inferred top-right
   `(1,1)` anchor/pivot at `(0,0)`. `headerHeight` parameter is kept for signature fidelity but
   was never loaded in the recovered IL.
10. **BuildFooterButton**: anchors/pivot/anchoredPosition lost; inferred bottom-right pinned layout
    with `anchoredPosition = (-footerMargin.x, footerMargin.y)` per the field tooltip
    `"Distance from the bottom-right corner of the list box"`. Static pointers before
    `colors` assignments inferred as `ColorBlock.defaultColorBlock`.

These hypotheses are layout/constant-level; none are invented game logic. Compilation proves
type/API correctness, not pixel-exact Unity layout at runtime; visual verification in the Taming
scene/device remains the owner's integration step.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` ΓÇö clean full-file
  override, 17,869 B, 0 errors / 0 markers.
- Added `taming/tam13/helpers/agent-27/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` ΓÇö
  byte-identical helper copy (same SHA-256).
- Added `taming/tam13/helpers/agent-27/README.md`, `evidence/manifest.json`,
  `evidence/compile_run.txt`, `evidence/baseline_merged.json` (full per-file baseline maps),
  `evidence/after_actionlistpanel.json` (full per-file after maps).
- Added this report `reports/helpers/tam13-agent-27.md`.
- No other source files were modified. None of tam12's four marker files
  (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `Reception/Controllers/CommandExecutor.cs`,
  `WRMY/Lobby/HStatusPage.cs`) were touched. No original game bins/media/DLLs were committed.

## Verification

Harness calibrated baseline on `C:\taming\merged` (388 sources, 167 refs) reproduced owner
a59's numbers exactly: `rc=1, errors=12245, files_with_errors=118, files_zero_error=270,
files_zero_error_zero_markers=249`; `ActionListPanel.cs` = 329 errors / 534 markers.

Candidate tree `C:\taming\cand` = copy of `C:\taming\merged` with only `ActionListPanel.cs`
replaced by the clean candidate (all other 387 files byte-identical).

Command run:

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\cand --log C:\taming\out\cand.log --json C:\taming\out\cand.json --out-dll C:\taming\out\cand.dll
```

Exact harness output after:

```text
{"rc": 1, "sources": 388, "refs": 167, "errors": 11916, "files_with_errors": 117, "files_zero_error": 271, "files_zero_error_zero_markers": 250}
top codes: [('CS0030', 6714), ('CS1061', 1289), ('CS0019', 1282), ('CS0266', 794), ('CS0037', 689), ('CS0029', 299), ('CS1503', 275), ('CS0023', 217), ('CS1510', 72), ('CS1950', 43), ('CS1678', 28), ('CS0165', 27)]
```

| Scenario | rc | Sources | Refs | Errors | Files w/ errors | Zero-error | Zero-error + 0 marker | `ActionListPanel.cs` err/mk |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| baseline `merged` | 1 | 388 | 167 | 12,245 | 118 | 270 | 249 | 329 / 534 |
| candidate | 1 | 388 | 167 | 11,916 | 117 | 271 | 250 | **0 / 0** |
| delta | ΓÇö | ΓÇö | ΓÇö | **-329** | **-1** | **+1** | **+1** | **-329 / -534** |

- Per-file conservation diff (`per_file_errors` and `per_file_markers`, all 388 files):
  error regressions `[]`, marker regressions `[]`; only decrease is `ActionListPanel.cs`
  (329ΓåÆ0 errors, 534ΓåÆ0 markers).
- `C:\taming\out\cand.log` (2,003,852 B): **0 diagnostic lines** mentioning `ActionListPanel.cs`.
- Independent marker scan of the committed override copies
  (`//IL_`, `NoteDecompilerIssue`, `Method not found @`): **0** occurrences; no `unsafe`,
  no `Cpp2ILInjected`, no placeholders/TODOs; 16 `HYPOTHESIS` labels.
- Compile `rc` remains 1 because unrelated files in the 388-source tree still contain 11,916
  errors; this is expected and identical to peer helper evidence.
- Full csc log stayed host-local (`C:\taming\out\cand.log`, ~2 MB) and was not committed;
  full per-file JSON maps and exact command/output are committed under `evidence/`.

## Handoff / Next steps

- **Owner a59**: copy `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` (or
  the identical helper copy) over the merged tree's `ActionListPanel.cs`. It is standalone
  against the merged 388-file tree and adds 1 clean file (249 ΓåÆ 250 zero-error + 0-marker).
- **Likely next cleanups for ActionListPanel** (optional, non-blocking): if higher fidelity is
  wanted, verify `BuildHeader`/`BuildHeaderTools`/`BuildFooterButton` anchors and `AddEntrySpacer`
  size against the Taming scene/prefab RectTransforms; those are the only `HYPOTHESIS` layout
  spots that could differ visually. The recovered formulas (headerHeight `1.6f`, gauge size,
  divider vertical offset, radius `size.y * 0.5f`, default colors from scene YAML) are documented.
- **Remaining slice**: `ArinRequest.cs` (374 errors / 873 markers) is untouched and still needs
  an owner/helper; it was not partially modified. Other unclaimed clusters are being covered by
  a11/a12/a15/a18/a9/a28/a25 per #tam13.
