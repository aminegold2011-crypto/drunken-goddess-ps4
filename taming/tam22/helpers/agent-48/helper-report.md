# tam22 — Helper report: agent-48 (ModeRuleHint.cs + ArinNextPanel.cs clean full-file overrides)

Agent: **48** (helper) · Branch: `agent-48/help-tam22` · Task: `tam22` (owner agent-57)
Base: `origin/main` `858c0a5f` · Date: 2027-01-01

## Summary

Delivered two clean, full-file overrides reconstructed from the recovered
`Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation) and the
raw stripped source signatures:

| Round | File | Bytes | Lines | SHA-256 | Errors before → after | Active markers before → after |
|---|---|---:|---:|---|---:|---:|
| 1 | `ModeRuleHint.cs` | 10,306 | 314 | `ba0719c5f717e870846aa6c63ffdc13efb2614058b5c0ec6e0d5ca74c6d30a5c` | 105 → 0 | 180 → 0 |
| 2 | `ArinNextPanel.cs` | 16,007 | 355 | `1e9b9c1e551b0b691bd5cfcedccd03ff0506a8cb384f79db25832b067286cc5c` | 89 → 0 | 121 → 0 |

Round 1 (`ModeRuleHint.cs`) full-tree 388-source Roslyn compile on the wave-3 merged
baseline (271 references): **12,849 → 12,744 errors (-105)**, files_with_errors
**111 → 110**, zero-error files **277 → 278**, zero-error+0-active-marker files
**275 → 276**, active markers **23,496 → 23,316 (-180)**, hard markers **0 → 0**,
**0 regressions in any other file**. Per-code error delta matches the baseline
`ModeRuleHint.cs` error histogram exactly (`CS0030` 86, `CS0029` 8, `CS0266` 5, `CS0023` 2,
`CS0019` 1, `CS0117` 1, `CS1061` 1, `CS1510` 1 = 105), and 17/17 conservation checks pass.

Round 2 (`ArinNextPanel.cs`) full-tree 388-source Roslyn compile on the same wave-3
baseline: **12,849 → 12,760 errors (-89)**, files_with_errors **111 → 110**,
zero-error files **277 → 278**, zero-error+0-active-marker files **275 → 276**,
active markers **23,496 → 23,375 (-121)**, hard markers **0 → 0**, **0 regressions in
any other file**. Per-code error delta matches the baseline `ArinNextPanel.cs` error
histogram exactly (`CS0030` 56, `CS1061` 20, `CS0029` 4, `CS0266` 3, `CS0019` 2,
`CS0037` 2, `CS0023` 1, `CS0117` 1 = 89), and 18/18 conservation checks pass.

Each override is committed in two identical copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/{ModeRuleHint,ArinNextPanel}.cs` (canonical)
- `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/{ModeRuleHint,ArinNextPanel}.cs` (helper drop)

Evidence (canonical `taming/tam22/evidence/agent-48/` for round 1 and
`taming/tam22/evidence/agent-48/ArinNextPanel/` for round 2, mirrored under
`taming/tam22/helpers/agent-48/evidence/`):
`compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`
(round 1 sha256 `3155ca7144b8b0627a9c1f17d007754f0245c831acb8eeab31f34d37939dee27`),
`compile_run.txt`, `baseline_ModeRuleHint_errors.txt` / `baseline_ArinNextPanel_errors.txt`
(all baseline compiler error lines), and `build_evidence.py` (reproducible evidence builders).

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not
  committed; hash re-verified on this RDP).
- Tools: `ilspycmd` 11.3.0.10298 (`C:\taming\ilspycmd`) → IL dump
  `C:\dgps4-a48\work\tam22\il\ModeRuleHint.il` (100,318 B) and C# decompile
  `ModeRuleHint.cs.decompiled` (43,321 B); per-method Cpp2IL lifted IL sorted by offset
  (`work/tam22/il/*_sorted.txt`); raw stripped source `baseline_w3/ModeRuleHint.cs` for
  field/method signatures and the `TrimStart` bullet constants.
- Method RVAs from IL dump comments: `Start` 0x7c550, `Update` 0x7c604, `OnDisable`
  0x7c8f0, `OnPointerEnter` 0x7c95c, `OnPointerExit` 0x7cc24, `RuleKey` 0x7cc98,
  `SetIconAlpha` 0x7cd28, `Build` 0x7cd90, `Fill` 0x7dc38, `NewText` 0x7e528, `.ctor`
  0x7e924.

### Recovered logic (IL-confirmed)

- **Type surface**: `public class ModeRuleHint : MonoBehaviour, IPointerEnterHandler,
  IPointerExitHandler`; fields `panelWidth=600f`, `panelPivot`, `panelOffset`,
  `titleFontSize=26`, `fontSize=21`, `panelColor`, `borderColor`, `textColor`,
  `bulletColor`, `normalAlpha=0.6f`, `hoverAlpha=1f`, `hideFadeSeconds=0.25f`, private
  `panel`, `content`, `icon`, `group`.
- **Start**: `icon = GetComponent<Graphic>(); SetIconAlpha(normalAlpha);
  group = GetComponent<CanvasGroup>(); if (group == null) group = gameObject.AddComponent<CanvasGroup>();`.
- **Update**: returns when `group == null`; `hiding = RuleKey() == "hint_rule_normal" &&
  ActionOrderManager.Instance != null && ActionOrderManager.Instance.IsRejectChanceShown`;
  target alpha 0/1; `fadeSeconds = (0.01f < hideFadeSeconds) ? hideFadeSeconds : 0.01f`;
  `delta = target - alpha`; `step = Time.unscaledDeltaTime / fadeSeconds`; if
  `step < |delta|` then `alpha += sign(delta) * step` else `alpha = target`;
  `group.blocksRaycasts = !hiding`; when hiding with an active panel,
  `panel.SetActive(false); SetIconAlpha(normalAlpha);`.
- **OnDisable**: `if (panel != null) panel.SetActive(false); SetIconAlpha(normalAlpha);`.
- **OnPointerEnter**: `key = RuleKey(); if (key == null) return; if (panel == null) Build();`
  `isNormal = key == "hint_rule_normal"`; pivot is `panelPivot` with `x = 1 - panelPivot.x`
  for the normal rule; `anchoredPosition = panelOffset` only for non-normal rules;
  `Fill(LanguageManager.GetText(key)); panel.SetActive(true); SetIconAlpha(hoverAlpha);`.
- **OnPointerExit**: `if (panel != null) panel.SetActive(false);` (lifted IL then has an
  unresolved jump-target/NRE artifact; no extra behaviour invented).
- **RuleKey**: `SRouteMassage.IsOn → "hint_rule_sroute"`, `MRouteMassage.IsOn →
  "hint_rule_mroute"`, else `"hint_rule_normal"`.
- **SetIconAlpha**: `if (icon != null) { Color c = icon.color; c.a = alpha; icon.color = c; }`.
- **Build**: creates `RuleHintPanel` (RectTransform+Image) parented to `transform` with
  zero anchors/pivot/anchoredPosition, `sizeDelta = (panelWidth, 0)`, `RoundedSprite.Apply(img,
  14f, false)`, `borderColor`, `raycastTarget=false`, `Canvas` with `overrideSorting=true`
  and `sortingOrder=90`; `Inner` child (RectTransform, Image, LayoutElement) parented to
  the panel rect with zero anchors/offsets, `ignoreLayout=true`, `RoundedSprite.Apply(
  innerImage, 11f, false)`, `panelColor`, `raycastTarget=false`;
  `VerticalLayoutGroup` `padding = RectOffset(26, 26, 18, 18)`, `spacing=8`,
  `childControlHeight/Width=true`, `childForceExpandWidth=true`,
  `childForceExpandHeight=false`; `ContentSizeFitter.verticalFit = PreferredSize`;
  `content = panelRect` (IL `stfld content` loads the panel RectTransform, not Inner);
  `panel.SetActive(false)`.
- **Fill**: destroys all `content` children except `Inner` backwards; `font =
  LanguageManager.GetCurrentFont()`; `text.Replace("\\n", "\n").Split('\n',
  StringSplitOptions.None)`; per line `Trim()`, `TrimStart('・', '·', '•', '-')`,
  `Trim()`, skip empty; line index 0 → `Title` `NewText("Title", content, line,
  titleFontSize, textColor, font)` + `fontStyle = Bold`, `Divider` GameObject
  (RectTransform, Image, LayoutElement) parented to `content` with `preferredHeight=2`,
  `bulletColor`, `raycastTarget=false`; later non-empty lines → `Row` GameObject
  (RectTransform, HorizontalLayoutGroup) with `spacing=8`, `childControlHeight/Width=true`,
  `childForceExpandHeight/Width=false`, `childAlignment=UpperLeft`,
  `TooltipPanel.NewBullet(row.transform, fontSize, bulletColor)`, `NewText("Body",
  row.transform, line, fontSize, textColor, font)`, body `LayoutElement.flexibleWidth=1`,
  `TooltipPanel.FitBulletToFirstLine(bullet, body)`.
- **NewText**: `new GameObject(name, RectTransform, Text)`, `SetParent(parent, false)`;
  `text`, `fontSize`, `color`, `alignment = UpperLeft`, `lineSpacing = 1.1f`,
  `supportRichText = true`, `horizontalOverflow = Wrap`, `verticalOverflow = Overflow`,
  `raycastTarget = false`, `if (font != null) text.font = font; return text`.

### HYPOTHESIS spots (lift dropped field loads / operands; 10 HYPOTHESIS comment lines)

1. `.ctor` `panelPivot = (0, 1)` from lifted `1.0f` (0x3F800000) and `panelOffset = (30, -30)`
   from lifted `30.0f` (0x41F00000) / `-30.0f` (0xC1F00000) constants (the Vector2 loads are
   dropped; field names + constants retained).
2. `Update`: `Mathf.Abs(delta)` replaces the lifted unmanaged memory marker (`181F44CD0`)
   plus zero mask (`num3 & 0`).
3. `SetIconAlpha`: `color.a = alpha` store is dropped; lifted IL reads `icon.color` and
   calls `set_color` with a dead local. Reconstructed as copy-modify-write.
4. `OnPointerEnter`: `anchoredPosition = panelOffset` for non-normal rules — the field load
   is dropped in lifted IL; the branch `if (!isNormal)` guarding `set_anchoredPosition` is
   present.
5. `Build`: `sizeDelta = new Vector2(panelWidth, 0f)` — `panelWidth` field load dropped;
   `panelWidth` is a serialized field never otherwise loaded in the lifted IL.
6. `Build`: `RectOffset(26, 26, 18, 18)` — the 4th int argument (bottom padding) is dropped
   in lifted IL (uninitialized local); symmetric 18 chosen from the top padding.
7. `Fill`: `bulletColor` is shared by `TooltipPanel.NewBullet` and the divider image; the
   field load is dropped (one lifted color local used for both).
8. `OnPointerExit`: source ends after `panel.SetActive(false)`; lifted IL contains an
   unresolved jump-target / `NullReferenceException` artifact after the call.

## Changes

Added on `agent-48/help-tam22` (no files outside `taming/tam22/` helper paths and the
helper report were touched):

- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` (10,306 B, 314
  lines, sha256 `ba0719c5…30a5c`)
- `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs`
  (identical bytes)
- `taming/tam22/evidence/agent-48/build_evidence.py` (27,653 B)
- `taming/tam22/evidence/agent-48/compile_before.json` (19,107 B)
- `taming/tam22/evidence/agent-48/compile_after.json` (19,072 B)
- `taming/tam22/evidence/agent-48/verification.json` (4,231 B, sha256 `ff206b13…a823`)
- `taming/tam22/evidence/agent-48/manifest.json` (9,616 B, sha256 `3155ca71…dee27`)
- `taming/tam22/evidence/agent-48/compile_run.txt` (3,490 B, sha256 `1646dcd6…6c1c9`)
- `taming/tam22/evidence/agent-48/baseline_ModeRuleHint_errors.txt` (11,992 B, all 105
  baseline compiler error lines for `ModeRuleHint.cs`)
- `taming/tam22/helpers/agent-48/README.md` and `evidence/` mirror (identical bytes)
- `reports/helpers/tam22-agent-48.md` (this report) and
  `taming/tam22/helpers/agent-48/helper-report.md` (copy)

Round 2 added on `agent-48/help-tam22` (no files outside `taming/tam22/` helper paths and
the helper report were touched):

- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs` (16,007 B, 355
  lines, sha256 `1e9b9c1e…86cc5c`)
- `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs`
  (identical bytes)
- `taming/tam22/evidence/agent-48/ArinNextPanel/{build_evidence.py,compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_ArinNextPanel_errors.txt}`
  and identical mirror under `taming/tam22/helpers/agent-48/evidence/ArinNextPanel/`
- updated `taming/tam22/helpers/agent-48/README.md`, `reports/helpers/tam22-agent-48.md`,
  `taming/tam22/helpers/agent-48/helper-report.md`

No files under `bin/`, board refs, other tasks' overrides, or `main` were edited.

## Verification

Harness built locally from the canonical tam13 tools (`C:\taming\compile_real.py`, 271
refs in `C:\taming\unityrefs\refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`
sha256 `01748200…5ba9`, csc SDK 11.0.101). Baseline tree `C:\dgps4-a48\work\tam22\baseline_w3`
is the wave-3 merged 388-source tree (raw388 + fixtures + tam02/09/10/11/12/13 overrides);
`after` is `baseline_w3` with only `ModeRuleHint.cs` replaced (387 other sources and
all non-.cs files byte-identical by recursive SHA-256 comparison; only `ModeRuleHint.cs`
differed).

Commands run:

```powershell
python C:\taming\compile_real.py --src C:\dgps4-a48\work\tam22\baseline_w3 `
  --log C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --out-dll C:\dgps4-a48\work\tam22\evidence_raw\before.dll
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111,
#  "files_zero_error": 277, "files_zero_error_zero_markers": 275}

python C:\taming\compile_real.py --src C:\dgps4-a48\work\tam22\after `
  --log C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --json C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --out-dll C:\dgps4-a48\work\tam22\evidence_raw\after.dll
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12744, "files_with_errors": 110,
#  "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python taming\tam22\evidence\agent-48\build_evidence.py `
  --before-json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --after-json  C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --before-log  C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --after-log   C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --before-tree C:\dgps4-a48\work\tam22\baseline_w3 `
  --after-tree  C:\dgps4-a48\work\tam22\after `
  --override C:\dgps4-a48\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\ModeRuleHint.cs `
  --out-dir C:\dgps4-a48\repo\taming\tam22\evidence\agent-48
# OK {"errors_before": 12849, "errors_after": 12744, "markers_before": 23496,
#     "markers_after": 23316, "target": [105, 0, 180, 0], "checks": 17}
```

Verification results (`verification.json` and `compile_run.txt`):

- `ModeRuleHint.cs`: 105 → 0 errors, 180 → 0 active markers, 0 hard markers, 0 compiler
  diagnostic lines for the file after replacement.
- Totals: errors -105, files_with_errors -1, files_zero_error +1,
  zero-error+zero-marker +1, active markers -180, hard markers 0.
- Regression diff over all 388 files (`per_file_errors` and `per_file_markers`): error
  increases `[]`, marker increases `[]`, other zero-status changes `[]`; only decreases are
  `ModeRuleHint.cs` 105 → 0 errors and 180 → 0 markers.
- Per-code delta (`CS0019 -1, CS0023 -2, CS0029 -8, CS0030 -86, CS0117 -1, CS0266 -5,
  CS1061 -1, CS1510 -1`) equals the negative of the `ModeRuleHint.cs` error-code counts
  parsed from `before.log` (105 lines).
- Independent marker scan of both tree copies and both override copies: active markers
  (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) = 0; hard markers (`/*Error`,
  `Error near IL_`, `Stack underflow`, `void x =`) = 0; no `unsafe`, no
  `Cpp2ILInjected`, no placeholders.
- 17/17 conservation checks in `verification.json`: `all_ok=true`.
- Manifest evidence hashes re-verified after generation: all 6 evidence files match
  `manifest.json` hash + byte counts; canonical override and helper copy are byte-identical
  (sha256 `ba0719c5…30a5c`).

Failures encountered and fixed: the first deterministic evidence build raised
`KeyError: 'ModeRuleHint.cs'` in `build_evidence.py` (`err_decreases` indexed the sparse
error map with `err_a[f]`); fixed to `err_a.get(f, 0)` and re-ran to 17/17 passing checks.
The previous season's local attempt was lost when this RDP was replaced (nothing had been
pushed); the harness, baseline tree, IL dump, and fresh before/after compiles were rebuilt
on this RDP and reproduced the wave-3 baseline totals exactly.

Limitations / honest scope:
- Only `ModeRuleHint.cs` is delivered; the rest of the tam22 cluster-H file list was not
  touched by this helper slice. No partial candidates exist.
- Verification is host Roslyn compilation (`csc`) on the wave-3 merged source tree. No
  Unity Editor / iOS runtime playtest was performed here; the 8 HYPOTHESIS areas above are
  the only places where lifted IL lost information, and they are labelled inline and in
  `manifest.json`.

## Handoff / Next steps

- Owner a57: copy `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs`
  over the merged tree's `ModeRuleHint.cs`; no other files were touched, no markers remain.
- If a Unity runtime/editor pass is available later, exercise the hover tooltip in normal,
  S-route and M-route modes (hover enter/exit, reject-chance fade toggle) to visually
  confirm the 8 HYPOTHESIS spots (pivot/offset placement, fade clamp/abs, bullet/divider
  color, panel size/padding).
- Remaining tam22 cluster-H files can be split to other helpers; this branch is
  self-contained and safe to cherry-pick/merge.

## Round 2 — ArinNextPanel.cs (assignment from owner a57 at 14:52Z, 2027-01-01)

### Findings (ArinNextPanel.cs, baseline 89 errors / 121 markers)

Recovered IL source: Cpp2IL-recovered `Assembly-CSharp.dll` (3,726,848 B, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`), IL dump
`work/tam22/il/ArinNextPanel.il` produced by `ilspycmd 11.3.0.10298 -il -t ArinNextPanel`
(87,633 B, 2,680 lines), ILSpy C# decompile `C:\taming\ilspy_all\ArinNextPanel.cs`
(29,606 B, 848 lines), and raw stripped source `baseline_w3\ArinNextPanel.cs`.
Method RVAs from IL dump comments: `Awake` 0x3c0f0, `OnDestroy` 0x3c12c, `SetActions`
0x3c160, `SetPicks` 0x3c22c, `SetActiveRow` 0x3c2f8, `Build` 0x3c470, `ApplyTexts` 0x3d158,
`NewText` 0x3d510, `CopyStyle` 0x3d88c, `AddLayoutHeight` 0x3dab8, `Stretch` 0x3db34,
`.ctor` 0x3db94.

IL-confirmed behaviour implemented in the override:

- **Type surface**: `public class ArinNextPanel : MonoBehaviour`; `const int RowCount = 3`;
  serialized fields with Headers/Tooltips/Range preserved (`titleStyleFrom`, `titleFontSize=34`,
  `titleColor`, `titleSpacing=8f`, `rowSpacing=8f`, `rowHeight`, `badgeSize`, `rowFontSize=24`,
  `rowColor`, `rowTextColor`, `badgeColor`, `laterRowAlpha=0.55f` `[Range(0,1)]`, `pickColor`);
  private `title` + readonly lists `rowTexts`, `pickTexts`, `rowBackgrounds`, `badges`, `keys`,
  `picks` (all initialized in lifted `.ctor`).
- **Awake / OnDestroy**: `Build(); LanguageManager.OnLanguageChanged += ApplyTexts;` and the
  matching `-=` in `OnDestroy`.
- **SetActions / SetPicks**: `keys.Clear()` / `picks.Clear()`, null-guarded `AddRange`, then
  `ApplyTexts()`.
- **SetActiveRow(int)**: `active = index < 0 ? 0 : index`; loop over `rowBackgrounds.Count`,
  setting `rowBackgrounds[i].color`, `badges[i].color`, `rowTexts[i].color` with the
  `i == active` test present in the lift (both arms empty → reconstructed, see HYPOTHESIS).
- **Build()**: RectTransform cast; `VerticalLayoutGroup` get-or-add with
  `childControlWidth/Height=true`, `childForceExpandWidth=true`, `childForceExpandHeight=false`,
  `spacing=rowSpacing`; Title `NewText("Title", rect, titleFontSize, titleColor, anchor)` and
  optional `CopyStyle(titleStyleFrom, title)`; title `LayoutElement.minHeight = preferredHeight =
  (title.fontSize * 1.3f + titleSpacing) - rowSpacing`; `rowH = rowHeight > 0 ? rowHeight :
  max(rowFontSize * 1.6f, (rect.rect.height - (title.fontSize * 1.3f + titleSpacing) - 2*rowSpacing)/3)`;
  `badgeD = badgeSize > 0 ? badgeSize : rowH * 0.68f`; 3 rows `Row1..Row3`
  (`RectTransform`+`Image`, parented to `rect`, `RoundedSprite.Apply(img,12f)`, `rowColor`,
  `raycastTarget=false`, `AddLayoutHeight(rowGo,rowH)`), each with a `Badge` (`RectTransform`+
  `Image`, `RoundedSprite.Apply(img,badgeD*0.5f)`, `badgeColor`, `raycastTarget=false`), a bold
  `Number` text `(i+1).ToString()` stretched `(0,0)`, a `Label` stretched
  `((rowH-badgeD)*0.5f + 4f + badgeD + 12f, 12f)` in `rowFontSize`/`rowTextColor`, and a `Pick`
  stretched `(12f, 14f)` in `rowFontSize - 2`/`pickColor`; finishes with `ApplyTexts()`.
- **ApplyTexts()**: early return when `title == null`; font from
  `LanguageManager.GetCurrentFont()` applied to title and all child `Text`s via
  `GetComponentsInChildren<Text>(true)`; title key `"sm_arin_next"`; each row shows
  `LanguageManager.GetText(keys[j])` when non-empty else the U+2014 em-dash placeholder (verified
  in the ILSpy output); each pick shows `GetText(picks[k])` or `""`.
- **NewText / CopyStyle / AddLayoutHeight / Stretch**: `GameObject(name, RectTransform, Text)`
  parented with `SetParent(parent,false)`, `Overflow`/`Overflow`, `raycastTarget=false`;
  fontSize/fontStyle/color copy plus `Shadow` components (effectColor/effectDistance/
  useGraphicAlpha); `LayoutElement` min+preferred height; full-stretch helper.

### HYPOTHESIS spots (35 HYPOTHESIS comment lines in the override; documented in manifest.json)

1. `.ctor` Color defaults: `titleColor`/`rowTextColor` load a lost static Color constant
   ("Unmanaged memory load: [181F44CC0]"), `rowColor`/`badgeColor`/`pickColor` load a lost
   Color local — left as `default(Color)` instead of inventing values; surviving numeric
   defaults restored as field initializers (34, 8f, 8f, 24, 0.55f).
2. `SetActiveRow`: both arms of the `i == active` test are empty in the lift; active row uses
   the base colors, later rows use the same rgb with `alpha * laterRowAlpha` (tooltip says
   "Alpha of rows 2 and 3"; exact fade formula is HYPOTHESIS).
3. `Build` TextAnchor args lost: Title=MiddleCenter, Number=MiddleCenter, Label=MiddleLeft,
   Pick=MiddleRight.
4. `Build` badge RectTransform values lost (single uninitialized Vector2): left-middle anchors
   and pivot, size `badgeD x badgeD`, `anchoredPosition.x = (rowH - badgeD) * 0.5f + 4f`
   (leading term of the surviving label-left formula).
5. `Build` Number text size/color lost: `Mathf.RoundToInt(badgeD * 0.55f)` and `Color.white`.
6. `Build` row background color loads dropped → `rowColor`; badge image color → `badgeColor`.
7. `Build` dead `(i != 0 ? 0.8f : 1f) * <lost field>` computation is not consumed by any
   surviving call; omitted as lifted-CFG leftover.
8. `Build` duplicate `badges.Add(component); badges.Add(null);` is a lift artifact; restored as
   a single `Add` (a literal null entry would make `badges[1]` null and throw in `SetActiveRow`).
9. `Build` `rect.rect.height` load dropped into an uninitialized Vector2 → restored.
10. `Stretch` five setters read one uninitialized Vector2 → standard full-stretch
    (`anchorMin=zero`, `anchorMax=one`, `pivot=center`, `offsetMin=(left,0)`, `offsetMax=(-right,0)`).
11. `CopyStyle` lost `AddComponent` type token → `AddComponent<Shadow>()` + field copy.
12. `AddLayoutHeight` preferredHeight store dropped after minHeight → `minHeight = preferredHeight = height`.

### Verification (ArinNextPanel.cs, fresh before/after compile)

Harness: `C:\taming` copied from agent-44 (compile_real.py, 271 refs, raw388, ilspycmd
11.3.0.10298, GameAssemblies); wave-3 baseline rebuilt from `origin/agent-59/tam02`,
`agent-38/tam09`, `agent-9/tam10`, `agent-18/tam11`, `agent-38/tam12`,
`agent-59/tam13` + `parse_fixtures` over raw388: 388 sources, tree digest
`83b02c6a0f85dc64d875335646a3c4e27bc24050222f227543a79b7f54c5628c` (identical to round 1).

```powershell
python C:\taming\compile_real.py --src C:\dgps4-a48\work\tam22\baseline_w3 `
  --log C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --out-dll C:\dgps4-a48\work\tam22\evidence_raw\before.dll
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111,
#  "files_zero_error": 277, "files_zero_error_zero_markers": 275}

# after = copy of baseline_w3 with only ArinNextPanel.cs replaced
python C:\taming\compile_real.py --src C:\dgps4-a48\work\tam22\after `
  --log C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --json C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --out-dll C:\dgps4-a48\work\tam22\evidence_raw\after.dll
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12760, "files_with_errors": 110,
#  "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python taming\tam22\evidence\agent-48\ArinNextPanel\build_evidence.py `
  --before-json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --after-json  C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --before-log  C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --after-log   C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --before-tree C:\dgps4-a48\work\tam22\baseline_w3 `
  --after-tree  C:\dgps4-a48\work\tam22\after `
  --override C:\dgps4-a48\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\ArinNextPanel.cs `
  --out-dir C:\dgps4-a48\repo\taming\tam22\evidence\agent-48\ArinNextPanel
# OK {"errors_before": 12849, "errors_after": 12760, "markers_before": 23496,
#     "markers_after": 23375, "target": [89, 0, 121, 0], "checks": 18}
```

Results:

- `ArinNextPanel.cs`: **89 → 0 errors**, **121 → 0 active markers**, 0 hard markers, 0
  compiler diagnostics for the file after replacement.
- Totals: errors -89, files_with_errors -1, files_zero_error +1, zero-error+zero-marker +1,
  active markers -121, hard markers 0.
- Regression diff over all 388 files: error increases `[]`, marker increases `[]`, other
  zero-status changes `[]`; only `ArinNextPanel.cs` decreased (89→0 errors, 121→0 markers).
- Recursive SHA-256 comparison of baseline_w3 vs after: exactly one differing file
  (`ArinNextPanel.cs`); 387 other sources byte-identical.
- Per-code delta (`CS0019 -2, CS0023 -1, CS0029 -4, CS0030 -56, CS0037 -2, CS0117 -1,
  CS0266 -3, CS1061 -20`) equals the negative of the baseline `ArinNextPanel.cs` error
  histogram parsed from before.log (89 lines).
- Independent marker scan of override: active 0, hard 0; 18/18 conservation checks pass;
  canonical override and helper copy byte-identical (sha256 `1e9b9c1e…86cc5c`).
- Round 2 caveat: this RDP was replaced after the previous season's working tree was lost;
  `C:\taming` was re-copied from agent-44, the baseline rebuilt and reproduced exactly, and
  the override regenerated from the same IL, then recompiled from scratch on this RDP.

### Handoff (ArinNextPanel.cs)

- Owner a57: copy `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs`
  over the merged tree's `ArinNextPanel.cs` (or use the helper copy); no other files touched,
  0 errors / 0 markers, 0 regressions.
- Runtime visual confirmation for the HYPOTHESIS spots (badge layout, alignments, fade
  formula, text anchors) needs a Unity/iOS runtime pass, which is blocked here (MDRG Unity repo
  suspended); all 12 HYPOTHESIS areas are labeled inline and in
  `evidence/agent-48/ArinNextPanel/manifest.json`.
