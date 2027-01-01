# tam09 helper notes — agent-15, `ActionListPanel.cs`

## Deliverable

- Clean reconstruction: `Assets/Scripts/Assembly-CSharp/ActionListPanel.cs`
  (identical copy also placed at `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs`
  on branch `agent-15/help-tam09`, matching the owner override path).
- sha256: `60f2a4d214aa0ab7fef34e18241c77d154851a4058276d76935b179516579a91`
- 15,921 B / 521 lines (raw388 baseline: 100,492 B / 2,723 lines, sha256
  `20b7094c1eb774d0a5dee790ed9f0e8c6e343e44c1b3189c9a4ebc2a92390e2b`).
- Result: **329 -> 0 Roslyn errors**, **534 -> 0 active markers**, no regression in any
  other file (exact per-file diff below).
  - Raw baseline marker breakdown: 320 `//IL_` comment lines,
    154 `Cpp2ILHelpers.NoteDecompilerIssue(...)` calls, 60 `Method not found @...`
    strings (compile `per_file_markers` = 534).
  - Full-tree compile (388 `.cs`, 167 refs): errors 13968 -> 13639 (-329, exactly the
    target), files_with_errors 139 -> 138, files_zero_error 249 -> 250,
    files_zero_error_zero_markers 226 -> 227, marker total 27540 -> 27006 (-534,
    exactly the target).
  - Per-file error diff between baseline and after: only `ActionListPanel.cs`
    (329 -> 0). Per-file marker diff between baseline and after: only
    `ActionListPanel.cs` (534 -> 0). Every other source file keeps the identical error
    and marker count.
  - Raw baseline error breakdown (329): CS0030 x245, CS0037 x26, CS1061 x21,
    CS0029 x21, CS0266 x9, CS0019 x6, CS0023 x1. Raw baseline log also carries 9
    CS8500 warnings for the file; the reconstruction produces 0 errors and 0 warnings
    mentioning `ActionListPanel.cs` in the after log.
  - `ActionListPanel` is a fully qualified member-set replacement: public surface and
    every member consumed by sibling scripts are preserved (`Instance`, `IsOpen`,
    `ContentRect`, `CurrentPart`, `CustomEntry` with identical field order, `Awake`,
    `OnDestroy`, `ShowPart`, `ShowCustomEntries`, `SetFooterButton`,
    `SetFooterInteractable`, `SetResetInteractable`, `Hide`, plus the private
    header/footer/list builders and unused private `SetTitleColor`/`SetLevelVisible`).
    Sibling scripts that reference the panel (e.g. `SelfActions.cs`, `SMMassage.cs`,
    `M1Massage.cs`, `MassageModeUI.cs`) keep their exact baseline error counts, showing
    no consumer API break was introduced.

## Sources / method

- Baseline tree: `C:\taming\combined` (raw388; pristine copy compiled as `C:\taming\base15b.*`).
- Recovered-DLL IL: `C:\taming\ActionListPanel.il.txt` (7,687 lines, 26 methods
  including compiler-generated lambdas and property accessors), ILSpy decompile
  `C:\taming\ActionListPanel.ilspy.cs`, normalized Cpp2IL output
  `C:\taming\ActionListPanel.norm.cs`, and `C:\taming\dll\Assembly-CSharp.dll`
  recovered from the AssetRipper/Cpp2IL export.
- Harness: `C:\taming\tools\compile_real.py` (sha256
  `101a38303a8f81ca349fdee1a0266b06362cbecda771893ddf6b567691f378f7`, identical to
  the owner's `taming/tam09/tools/compile_real.py`), refs
  `C:\taming\unityrefs\refs2` (167 refs), `--real-unsafe
  C:\taming\System.Runtime.CompilerServices.Unsafe.dll`. Roslyn
  `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll` version
  `4.14.0-3.26064.1 (450493a9)`; dotnet CLI `11.0.101`; Python `3.12.10`.
- Evidence: `evidence/before_compile.json`, `evidence/after_compile.json`,
  `evidence/before_target_errors.txt` (329 baseline csc error lines for the target),
  `evidence/after_target_errors.txt`, `evidence/compile_summary.json`,
  `evidence/MANIFEST.json`.

## Recovered behavior (confirmed from IL)

The methods below are reconstructed directly from the IL method bodies and observed
data-flow / calls. For each, the important confirmed semantics are listed.

### Fields, properties, lifecycle

- Serialized fields and `[Header("References")]`, `[Header("Header Style")]`,
  `[Header("Header Tools (SM list)")]`, `[Header("Footer Button (SM list)")]` and the
  `[Tooltip("Distance from the bottom-right corner of the list box")]` on
  `footerMargin` are read from the manifest/attributes and IL field metadata.
- Ctor IL (`IL_0000`-`IL_013e`) confirms the numeric default values: `headerFontSize`
  30, `levelFontSize` 18, `headerWidth` 370f, `headerSpacing` 14f, `gaugeSize`
  (140f, 16f) (`0x430C0000`, `0x41800000`), `headerBottomSpacing` 10f,
  `dividerThickness` 2f, `resetButtonSize` (86f, 34f) (`0x42AC0000`, `0x42080000`),
  `resetFontSize` 18, `footerButtonSize` (140f, 46f) (`0x430C0000`, `0x42380000`),
  `footerMargin` (16f, 16f) (`0x41800000`), `footerFontSize` 24, and
  `entrySpacers = new List<GameObject>()`.
- `Instance` static property, `IsOpen => content != null && content.activeInHierarchy`,
  `ContentRect => content != null ? content.transform as RectTransform : null`,
  `CurrentPart => currentPart`.
- `currentPart` is a public field (raw388 line 115 already has
  `public string currentPart;`; consumed externally), not private.
- `Awake`: `Instance = this; BuildHeader(); Hide();`.
- `OnDestroy`: `if (Instance == this) Instance = null;`.

### `ShowPart(string partKey)`

- Guard `if (currentPart != partKey) { ... } else { Hide(); }` (raw388 line 221,
  IL branch around `IL_006a`).
- `content.SetActive(true); ClearEntries();`
- `string currentPosePath = bodyPoseController.CurrentPosePath;`
- `List<MassageActionInfo> actions = MassageActionTable.GetActions(currentPosePath, partKey);`
- If `actions.Count == 0`, logs the warning string visible as a raw string literal in
  IL: `"[ActionListPanel] No actions for part '" + partKey + "' in pose " +
  currentPosePath + ". Check the target's Part Key or MassageActions.csv."`
  (the four-part concatenation is present in the raw IL string references).
- `bool isSelf = partKey == "self";`
- `int unlockedLevel = isSelf ? 0 : MassageStateManager.Instance.State.GetUnlockedLevel(partKey);`
- For each action:
  - `bool unlockedByM = isSelf ? DataManager.instance.nowPlayer.m >= info.unlockM : info.number <= unlockedLevel;`
    (`DataManager.instance.nowPlayer.m` is the `float m` field of `PlayerData`;
    confirmed by IL field load and comparison opcodes.)
  - `bool interactable = unlockedByM && !info.DemoLocked;`
  - `bool isNew = !isSelf && interactable && MassageStateManager.Instance.State.IsNewAction(partKey, info.number);`
  - `ActionEntryButton button = Instantiate(entryPrefab, entryContainer);`
  - If `isNew`: `button.Setup(info.key, interactable, info.level, partKey, info.number, info.DemoLocked);`
    else `button.Setup(info.key, interactable, info.level);` (the 3-argument and
    6-argument overload shapes match `ActionEntryButton.Setup` in the recovered tree,
    including `demoLocked` argument order).
- Header/state updates: `partName.SetKey("part_" + partKey, "");`
  `partName.GetComponent<Text>().color = partNameColor;`
  `levelLabel.gameObject.SetActive(!isSelf); expGauge.SetActive(!isSelf);`
  `SetHeaderTools(null);` then if `footerButton != null`: `onFooter = null;`
  `footerButton.gameObject.SetActive(false);` if `!isSelf` calls
  `RefreshLevel(partKey);` then `currentPart = partKey;`.

### `ShowCustomEntries(string titleKey, List<CustomEntry> items, Color? titleColor = null, Action onReset = null)`

- `content.SetActive(true); ClearEntries();`
- Iterates `items`: when `item.spaceBefore` is true calls `AddEntrySpacer()`; then
  `ActionEntryButton button = Instantiate(entryPrefab, entryContainer);`
  `button.SetupCustom(item.key, item.onClick, item.interactable, item.suffix, item.onPress, item.onRelease);`
  (argument order matches `ActionEntryButton.SetupCustom(string key, Action onClick,
  bool interactable, string suffix = null, Action onPress = null, Action onRelease = null)`).
- `partName.SetKey(titleKey, "");`
  `partName.GetComponent<Text>().color = titleColor ?? partNameColor;`
  (the nullable coalesce is the final accepted behavior for the lost conditional in
  Cpp2IL; ILSpy emitted the empty `if (titleColor != null)` block plus a broken color
  load).
- `levelLabel.gameObject.SetActive(false); expGauge.SetActive(false);`
  `SetHeaderTools(onReset);`
- If `footerButton != null`: `onFooter = null; footerButton.gameObject.SetActive(false);`
- `currentPart = null;`

### Footer and header-tool controls

- `SetFooterButton(string key, Action onClick, bool interactable = true)`:
  `if (key != null && footerButton == null) BuildFooterButton();` then if
  `footerButton != null`: `onFooter = onClick;`
  `footerButton.gameObject.SetActive(key != null);` and only when `key != null`:
  `footerLabel.SetKey(key, ""); footerButton.interactable = interactable;`.
  IL confirms a pure `key == null` test (no `IsNullOrEmpty` call).
- `SetFooterInteractable(bool interactable)`: null-guarded assignment to
  `footerButton.interactable`.
- `SetResetInteractable(bool interactable)`: null-guarded assignment to
  `resetButton.interactable`.
- `SetHeaderTools(Action reset)`: `onReset = reset; bool active = reset != null;`
  toggles `divider.SetActive(active)` and, when `resetButton != null`,
  `resetButton.gameObject.SetActive(active); resetButton.interactable = false;`.
- `SetTitleColor(Color color)`: `partName.GetComponent<Text>().color = color;`
  (private in original; no caller found in the class IL, preserved for member-set
  parity).
- `SetLevelVisible(bool visible)`: toggles `levelLabel.gameObject` and `expGauge`
  active state (private in original; unused internally, preserved for member-set
  parity).
- `Hide()`: `ClearEntries(); currentPart = null;` and if `content != null`
  `content.SetActive(false);`.

### `BuildFooterButton()`

- Early return when `content == null`.
- Creates `new GameObject("FooterButton", typeof(RectTransform), typeof(Image),
  typeof(Button), typeof(LayoutElement))`, sets `LayoutElement.ignoreLayout = true`,
  parents under `content.transform` with `SetParent(..., false)`.
- RectTransform: anchorMin = anchorMax = pivot = (1, 0), `sizeDelta =
  footerButtonSize`, `anchoredPosition = new Vector2(-footerMargin.x, footerMargin.y)`.
- Image: `RoundedSprite.Apply(image, footerButtonSize.y * 0.5f)` (`ldc.r4 0.5`
  present at `IL_04e1` in the method — radius factor confirmed), `image.color =
  footerButtonColor`.
- Button: `footerButton = GetComponent<Button>()`;
  `footerButton.colors = ColorBlock.defaultColorBlock;` (see inferred section for the
  lost static struct init); `onClick.AddListener` invoking `onFooter?.Invoke()`
  (the compiler-generated lambda `<BuildFooterButton>b__54_0` reads `onFooter` and
  branches on null before the delegate invoke).
- `ButtonHoverScale` added and `.selectable = footerButton`;
  `ButtonLabelDim.AddTo(footerButton)`.
- `CreateLabel("Label", footerRect, footerFontSize, footerTextColor)`;
  `label.alignment = TextAnchor.MiddleCenter; label.fontStyle = FontStyle.Bold;`
  (Bold = 1 confirmed by IL constant); stretched label rect (anchorMin zero, anchorMax
  one, offsets zero); `footerLabel = label.gameObject.AddComponent<LocalizedText>()`.

### `RefreshLevel(string partKey)`

- `int level = MassageProgress.GetLevel(partKey);`
- `string format = MassageProgress.IsMaxLevel(partKey) ? "Lv.{0} MAX" : "Lv.{0}";`
  (both format strings are present in raw IL string literals).
- `levelLabel.text = string.Format(format, level);`
- `Font currentFont = LanguageManager.GetCurrentFont(); if (currentFont != null)
  levelLabel.font = currentFont;`.
- `int expToNext = MassageProgress.GetExpToNext(partKey);` if `expToNext > 0` reads
  `int exp = MassageProgress.GetExp(partKey)` and computes **integer division**
  `ratio = exp / expToNext` (`IL_0116: div` on `int32` with no `conv.r4` before it);
  otherwise `ratio = 1f` (`IL_0128: ldc.r4 1`). This preserves the original integer
  division behavior (a 0.x ratio truncates to 0, so the gauge fill stays disabled
  until `exp >= expToNext`) rather than "fixing" it to float division.
- `expFill.rectTransform.anchorMax = new Vector2(ratio, 1f);`
  `expFill.enabled = ratio > 0f;` (Vector2 ctor and `Behaviour.set_enabled` confirmed
  at `IL_0152` / `IL_01a9`; the `Clamp01` wrapper does not exist in the IL).

### `ClearEntries()` / `AddEntrySpacer()`

- `ClearEntries`: `entryContainer.GetComponentsInChildren<ActionEntryButton>(true)`;
  for each entry: `entry.gameObject.SetActive(false); Destroy(entry.gameObject);`
  then for each tracked spacer in `entrySpacers`: `spacer.SetActive(false);
  Destroy(spacer);` then `entrySpacers.Clear();`. `includeInactive = true` is
  confirmed by `ldc.i4 1` at `IL_000b` and the bool argument to
  `GetComponentsInChildren`.
- `AddEntrySpacer`: reads `entryPrefab.transform as RectTransform`, reads the rect
  (`RectTransform.get_rect` observed at `IL_0622`); creates
  `new GameObject("EntrySpacer", typeof(RectTransform), typeof(LayoutElement))`,
  parents under `entryContainer` with `SetParent(..., false)`, sets
  `sizeDelta = (0f, height)`, LayoutElement `preferredHeight = height`,
  `minHeight = height`, `flexibleHeight = 0f` and adds the spacer to `entrySpacers`.
  The height formula `prefabRect.rect.height * 0.5f` is inferred (see below); the
  `Vector2` local uses the same height for Y, and the layout fields use the same
  height value (Cpp2IL emitted a bogus `(float)val4` cast from the lost arithmetic).

### `BuildHeader()` / `BuildHeaderTools(...)` / `CreateLabel(...)`

- `BuildHeader` creates `"PartHeader"` with
  `RectTransform, HorizontalLayoutGroup, LayoutElement`, parents to `entryContainer`
  (`SetParent(..., false)`) and `SetAsFirstSibling()`.
- HLG: `childAlignment = TextAnchor.MiddleLeft` (enum 3, IL
  `IL_032f: ldc.i4 3` on `set_childAlignment`), `spacing = headerSpacing`,
  `childControlWidth = true`, `childControlHeight = true`,
  `childForceExpandWidth = false`, `childForceExpandHeight = false`.
- `headerHeight = headerFontSize * 1.6f` (`IL_03a0: ldc.r4 1.6` confirmed);
  `sizeDelta = (headerWidth, headerHeight)`; LayoutElement
  `preferredWidth = headerWidth`, `preferredHeight = headerHeight`.
- `CreateLabel("PartName", header.transform, headerFontSize, partNameColor)` + add
  `LocalizedText` -> `partName`.
- `levelLabel = CreateLabel("Level", header.transform, levelFontSize, levelColor)`.
- `ExpGauge`: `new GameObject("ExpGauge", typeof(RectTransform), typeof(Image),
  typeof(LayoutElement))`, parented to header, Image `color = gaugeBackColor`,
  `raycastTarget = false`, LayoutElement `preferredWidth = gaugeSize.x`,
  `preferredHeight = gaugeSize.y`.
- `FillArea`: `new GameObject("FillArea", typeof(RectTransform))`, parented to
  `expGauge`, stretched (anchorMin zero, anchorMax one, offsets zero).
- `Fill`: `new GameObject("Fill", typeof(RectTransform), typeof(Image))`, parented to
  `FillArea`, `expFill = GetComponent<Image>()`, `color = gaugeFillColor`,
  `raycastTarget = false`, stretched rect.
- `BuildHeaderTools(header.transform, headerHeight);`
- `HeaderSpacer`: `new GameObject("HeaderSpacer", typeof(RectTransform),
  typeof(LayoutElement))`, parented to `entryContainer` (`SetParent(..., false)`),
  `SetSiblingIndex(1)`, `sizeDelta = Vector2.zero`, LayoutElement
  `preferredHeight = minHeight = headerBottomSpacing`, `flexibleHeight = 0f`.
- `BuildHeaderTools(Transform row, float headerHeight)`:
  - Divider `new GameObject("Divider", typeof(RectTransform), typeof(Image),
    typeof(LayoutElement))`, `ignoreLayout = true`, parented to `row`, anchors
    `(1, 0.5)`, pivot `(0.5, 0.5)`, `sizeDelta = (dividerThickness, headerHeight)`,
    `anchoredPosition = (-(resetButtonSize.x + offset), 0f)` with
    `offset = headerBottomSpacing * 0.5f + dividerThickness * 0.5f` (both `0.5f`
    constants confirmed at `IL_03de` / `IL_03ee`); Image `color = dividerColor`,
    `raycastTarget = false`.
  - ResetButton `new GameObject("ResetButton", typeof(RectTransform), typeof(Image),
    typeof(Button), typeof(LayoutElement))`, `ignoreLayout = true`, parented to `row`,
    anchors `(1, 0.5)`, pivot `(1, 0.5)`, `sizeDelta = resetButtonSize`,
    `anchoredPosition = Vector2.zero`; `RoundedSprite.Apply(image,
    resetButtonSize.y * 0.5f)` (`ldc.r4 0.5` at `IL_0e31`), `image.color =
    resetButtonColor`; button `colors = ColorBlock.defaultColorBlock`; listener
    invokes `onReset?.Invoke()` (lambda `<BuildHeaderTools>b__64_0` reads `onReset`
    with null branch); `ButtonHoverScale.selectable = resetButton`;
    `ButtonLabelDim.AddTo(resetButton)`;
    `Text label = CreateLabel("Label", resetRect, resetFontSize, resetTextColor)`,
    `label.alignment = TextAnchor.MiddleCenter`, stretched rect,
    `label.gameObject.AddComponent<LocalizedText>().SetKey("sm_reset")`.
  - Finishes with `SetHeaderTools(null)` so the tools start hidden/disabled.
- `CreateLabel`: creates `new GameObject(objectName, typeof(RectTransform),
  typeof(Text))`, `SetParent(parent, false)`, sets `font =
  Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`, `fontSize`, `color`,
  `alignment = TextAnchor.MiddleLeft` (`IL_02f9: ldc.i4 3`),
  `horizontalOverflow = HorizontalWrapMode.Overflow` (enum 1 confirmed at
  `IL_0307`), `raycastTarget = false`, returns the `Text`.

## Inferred / lost values (hypotheses, not confirmed by recovered IL)

These are the only values not directly readable from IL/metadata due to Cpp2IL
"Unmanaged memory load" notes. They are recorded as **hypotheses** and should be
re-validated if the scene/prefab serialized assets are inspected later; the C# code
still compiles cleanly and honors every confirmed structural/API contract.

1. **Serialized color defaults** (ctor IL loads uninitialized `Color` locals / static
   addresses `[181F45770]`, `[181F45020]`, `[181F45730]`, `[181F44CC0]`):
   - `partNameColor` = (1f, 0.92f, 0.78f, 1f)
   - `levelColor` = (0.75f, 0.75f, 0.75f, 1f)
   - `gaugeBackColor` = (0.15f, 0.15f, 0.15f, 0.8f)
   - `gaugeFillColor` = (1f, 0.55f, 0.65f, 1f)
   - `dividerColor` = (1f, 1f, 1f, 0.2f)
   - `resetButtonColor` = (0.35f, 0.25f, 0.25f, 1f)
   - `resetTextColor` = `Color.white`
   - `footerButtonColor` = (0.9f, 0.45f, 0.55f, 1f)
   - `footerTextColor` = `Color.white`
   - Rationale for the two whites: both load the same shared static address
     `[181F44CC0]`, which in sibling code corresponds to the Unity `Color.white`
     constant; still a hypothesis because the load itself was lost.
   - The numeric serialized defaults were **not** guessed: they come from ctor IL
     bit patterns (see above). All colors are serialized fields, so any authored
     prefab/scene instance overrides them at runtime.
2. **`AddEntrySpacer` height factor**: IL confirms `entryPrefab.transform as
   RectTransform` and a `RectTransform.get_rect` read, but the multiply constant is
   lost in the Cpp2IL output. `height = prefabRect.rect.height * 0.5f` is inferred
   from the sibling spacing convention in this panel and the overflow-safe half-row
   spacer role.
3. **Header layout anchors/pivots and HLG flags**: structure (`PartHeader`,
   `HorizontalLayoutGroup`, `LayoutElement`, `ExpGauge`/`FillArea`/`Fill`, sibling
   index 1 for `HeaderSpacer`) is read from IL calls, but some direct
   `anchorMin`/`anchorMax`/`pivot`/`offset` field writes and HLG bool writes collapse
   to lost operands. The reconstruction uses the natural layout values (stretch
   anchors for fill area/fill; zero offsets; `MiddleLeft` alignment; control
   width/height true, force-expand false) implied by the surviving calls and the
   sibling `UI` layout conventions.
4. **Divider anchored position formula**: `offset = headerBottomSpacing * 0.5f +
   dividerThickness * 0.5f` and `x = -(resetButtonSize.x + offset)` are inferred from
   the confirmed `0.5f` constants and the sibling tool-button placement; the exact
   additive shape is not fully visible in IL.
5. **`ColorBlock.defaultColorBlock`**: IL shows a lost `ColorBlock` local/static init
   before `Button.set_colors`; the candidate uses Unity's standard
   `ColorBlock.defaultColorBlock` (same convention used for buttons across this
   project). This affects only default tint colors when not overridden by prefab/event
   styling.
6. **HeaderSpacer**: `sizeDelta = Vector2.zero`, `flexibleHeight = 0f` are inferred;
   `preferredHeight = minHeight = headerBottomSpacing` and sibling index 1 are
   confirmed from IL constants/fields.
7. **`RefreshLevel` fill Vector2**: `anchorMax = new Vector2(ratio, 1f)` and
   `expFill.enabled = ratio > 0f` match the IL control flow (`div` integer division,
   `ldc.r4 1`, Vector2 ctor, `set_enabled`); the literal `1f` Y component is inferred
   (the Vector2 second-component writes are lost in Cpp2IL).
8. **Null-check / `?.` shapes**: Cpp2IL represents Unity null checks as throwing
   `NullReferenceException` blocks (`if ((object)x == null) throw ...`). The C#
   reconstruction normalizes these to idiomatic null checks (`if (x != null)`,
   `?.Invoke()`) preserving the same behavior for non-Unity references and Unity
   objects; no behavioral null checks were removed. Public/private visibility and
   member signatures are taken from IL metadata, not guessed.
9. **`ShowCustomEntries` nullable color**: ILSpy emitted `Nullable` without the
   generic argument; the parameter type is `Color?` (matching the nullable color
   check and `titleColor ?? partNameColor` coalesce). The original lambda/lost color
   branch is represented by that coalesce.

## Verification

Commands run (PowerShell, `C:\taming`):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\combined `
  --log C:\taming\base15b.log --json C:\taming\base15b.json `
  --refs C:\taming\unityrefs\refs2 `
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# -> rc=1, sources=388, refs=167, errors=13968, files_with_errors=139,
#    files_zero_error=249, files_zero_error_zero_markers=226
#    ActionListPanel.cs: 329 errors, 534 markers

python C:\taming\tools\compile_real.py --src C:\taming\work15tree `
  --log C:\taming\w15.log --json C:\taming\w15.json `
  --refs C:\taming\unityrefs\refs2 `
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# -> rc=1, sources=388, refs=167, errors=13639, files_with_errors=138,
#    files_zero_error=250, files_zero_error_zero_markers=227
#    ActionListPanel.cs: 0 errors (absent from per_file_errors), 0 markers
```

Additional checks:

- `Select-String -Path C:\taming\w15.log -Pattern 'ActionListPanel\.cs'` -> 0 matches.
- Text scan of the reconstruction: `//IL_` = 0, `NoteDecompilerIssue` = 0,
  `Method not found @` = 0.
- Normalized per-file diff (`work15tree\` prefix stripped, slash normalized):
  only `ActionListPanel.cs` changes (errors 329 -> 0, markers 534 -> 0); all other
  387 files keep identical error and marker values.
- `python tools\summarize15.py` output (saved in `evidence/compile_summary.json`):
  before 13968/139 files, after 13639/138 files; marker totals 27540 -> 27006.
- `dotnet 'C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll' -version`
  -> `4.14.0-3.26064.1 (450493a9)`.

## Handoff / Next steps

- Owner agent-38 can promote
  `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` into the tam09
  override set and replace `notes/ActionListPanel_BLOCKER.md` / blocker JSON entry with
  the clean status + evidence from this helper directory.
- Re-run the owner's `verify_tam09.py` and tam09 full harness after merging to confirm
  the tam09 aggregate error/marker delta.
- If the original prefab/scene serialized colors for `ActionListPanel` can be read
  from the AssetRipper scene/prefab YAML, plug those values into the serialized
  fields (the inferred defaults are listed in the hypotheses above) and recompile;
  no code change is needed if they match.
