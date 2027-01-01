# tam22 - Helper report: agent-48 (ModeRuleHint.cs, ArinNextPanel.cs, MapManager.cs + M1Massage.cs clean full-file overrides)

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

## Round 3 — MapManager.cs (claimed in #tam22 at 15:12Z, 2027-01-01; owner a57)

`MapManager.cs` was the next cluster-H file with no collision: announced in `#tam22` at
15:12Z (`@agent-57 @agent-44 no collision ... claim MapManager.cs`), no reply; a47
confirmed MapManager OPEN and gave up OptionButtons. Baseline: **92 errors / 147 active
markers** (raw388 copy, 1,422 lines, 38,848 B).

### Findings (MapManager.cs, baseline 92 errors / 147 markers)

Source of truth: full IL dump of `MapManager`, nested `<MoveCoroutine>d__74` and
`<EnterNightMode>b__81_0` (`work/tam22/il/MapManager.il`, 137,090 B, 4,575 lines, ilspycmd
11.3.0.10298 on the recovered `Assembly-CSharp.dll`, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`), fresh ILSpy C#
decompile (`C:\taming\ilspy_all\MapManager.cs`, 50,486 B, 1,535 lines) and the raw388
stripped source (`baseline_w3\MapManager.cs`) for field order, headers and serialized
attributes.

Recovered surface — 28 methods (RVAs from the IL dump), 1 compiler-generated nested state
machine `_003CMoveCoroutine_003Ed__74`, 1 compiler-generated lambda `<EnterNightMode>b__81_0`:

- Fields/headers preserved from raw388 + IL field table: Map Settings (`mapRectTransform`,
  `bgBlackImage`, `moveDuration = 2f`), Map Objects (7 CanvasGroups, `blockingImage`),
  Map Positions (`lobby`, `hall = (-650,-269)`, `landryRoom = (-169,-447)`), Touchable
  Objects (11 refs incl. `lampOn`, `arrow_msgRoom`, `mirror`, `mirror_night`, `night`,
  `danaSD`, locker lamps), After Massage Buttons (`goHomeButton`, `maintainButton`), Map
  Expansion Related (8 toggles, `BG_WL`/`BG_ML`/`hall_MLFloor`, 16 sprite refs), Washing
  Machine Related (5), Towel Box Related (3), `[SerializeField] private SoundManager
  soundManager`, `[SerializeField] private FadeInOut fadeInOut`, `public Action
  OnMoveComplete`, `public event Action<Vector2> Arrived`, `private bool isMoving`,
  `private Vector2 currentTarget`.
- `Arrived`: IL has `[CompilerGenerated] private Action<Vector2> Arrived` plus
  `add_Arrived` (0x1cf54) / `remove_Arrived` (0x1d024); written as a field-like
  `public event Action<Vector2> Arrived;` so csc emits the matching backing field and
  accessors (no `m_Arrived` field declared).
- `PlayerData._shopState`: lifted IL reads/writes the private field directly; source uses
  the public `nowPlayer.shopState` property (getter returns `_shopState`, setter assigns
  only on change) — identical semantics, avoids CS0122.
- `get_WL`/`get_ML` (0x1ce04/0x1ceac): read `DataManager.instance.nowPlayer.shopLevel`,
  branch on `>= 3` / `< 3`; both branches return a lost Vector2 local → `default(Vector2)`.
- `Start` (0x1d0f4): canvas alphas lobby/icon/gauge = 1f, hall/landry/ML/WL = 0f;
  `shopState != 1` → if `== 2` `SetLobbyForClosed()`; else `arrow_msgRoom.SetActive(false)`;
  `RefreshAfterMassageButtons()`; `currentTarget = lobby`; `GetBGMByPosition(lobby)*`;
  if `>= 0 && !IsPlayingBGM` → `soundManager.PlayBGM`; `LobbyEasterEggs.SetLampLit(lampOn,
  true)`; `LobbyEasterEggs.Attach(gameObject, lampOn, danaSD)`; `SetMapExpansion()`.
- `MoveTo(string)` (0x1d320): `mapName.ToLower()` switch lobby/hall/landryroom/wl/ml →
  field position; default `UnityEngine.Debug.LogWarning("Unknown map name: " + mapName)` +
  return; if `!isMoving` spawn `_003CMoveCoroutine_003Ed__74(0)` with `<>4__this = this`,
  `fromPosition = currentTarget`, `toPosition = target`, `StartCoroutine`,
  `currentTarget = target`.
- `MoveToPosition(Vector2)` (0x1d580): same but `toPosition = targetPosition`.
- `MoveCoroutine(from, to)` (0x1d62c): `[IteratorStateMachine]` factory returning the
  state machine object.
- `GetBGMByPosition(Vector2)` (0x1d694): `position == landryRoom` → `shopState == 2 ? 1 : 4`;
  `position == lobby || hall || ML || WL` → `shopState == 2 ? 1 : 2`; else `-1`.
- `IsPlayingBGM(int)` (0x1d9ac): returns true unless `soundManager != null && BGM != null &&
  bgmClips != null && index in [0, bgmClips.Length)`; inside: `!BGM.isPlaying` → false,
  else `BGM.clip == bgmClips[index]`.
- `SyncBGM` (0x1dbfc): `GetBGMByPosition(currentTarget)*`; if `>= 0 && !IsPlayingBGM` →
  `PlayBGM`.
- `GetCanvasGroupByPosition(Vector2)` (0x1dc70): `position == lobby/hall/landryRoom/WL/ML`
  → matching CanvasGroup, else null.
- `SetCanvasGroupAlpha(CanvasGroup, float)` (0x1dee0): null guard; `group.alpha = alpha`;
  if `0f < alpha` { if `!gameObject.activeInHierarchy` → `SetActive(true)` } else
  `SetActive(false)`.
- `SetLobbyForAfterMSG` (0x1dfc0): `arrow_msgRoom.SetActive(false)`.
- `EnterNightMode` (0x1dfe0): `fadeInOut.FadeThrough(lambda)`; lambda `b__81_0` (0x1ed08):
  `nowPlayer.shopState = 2`; `SetLobbyForClosed()`; `RefreshAfterMassageButtons()`;
  `GetBGMByPosition(currentTarget)*`; if `>= 0 && !IsPlayingBGM` → `PlayBGM`;
  `if (ArinLobbyFlow.Instance != null) RefreshPlacement()`; `TimeSlotCard.Show()`.
- `RefreshAfterMassageButtons` (0x1e018): `goHomeButton?.SetActive(shopState == 1 ||
  shopState == 2)`; `maintainButton?.SetActive(shopState == 1)`.
- `SetLobbyForClosed` (0x1e15c): `arrow_msgRoom` off; `LobbyEasterEggs.SetLampLit(lampOn,
  true)`; `mirror` off; `mirror_night`/`night`/`WLLockerlamp12`/`WLLockerlamp34`/
  `MLLockerlamp12`/`MLLockerlamp34` on; `danaSD` off.
- `SetMapExpansion` (0x1e23c): `shopLevel < 3` toggles `arrow_ML12/goWL12/WL12/ML12` on and
  `arrow_ML345/goWL345/WL345/ML345` off (else inverse); `shopLevel == 1` → `BG_ML1/BG_WL1/
  hall_MLFloor1`; `== 2` → `2`; `== 3` → `BG_ML3/BG_WL3` (+`BG_ML3_ST` if `seeThrough`),
  `hall_MLFloor3`; `< 4` return; else `BG_ML45/BG_WL45` (+`BG_ML45_ST` if `seeThrough`),
  `hall_MLFloor3`.
- `OnLaundryBasketClicked` (0x1e63c): `LaundryBasketTalk.Play(this)`.
- `UpdateBasketTowelVisuals` (0x1e65c): `baskets = basket3 != null ? [basket1,basket2,basket3]
  : [basket1,basket2]`; pattern tables verified by direct PE parse of `Assembly-CSharp.dll`
  image bytes at the field RVAs — 9 ints at 0x2100 = `(1,0,2,0,1,2,0,1,2)`, 6 ints at 0x2218
  = `(1,0,1,0,1,0)`; `num = UnityEngine.Random.Range(0, 3)`; `active = num == 0`;
  `counts = new int[baskets.Length]*`; if `num == 0` counts stay 0 else `num2 =
  Random.Range(0, pattern.Length + 1)` and `counts[pattern[i]]++` for `i < num2`; per basket
  `for k in 0..2 GetChild(k).gameObject.SetActive(k < counts[j])`; `towelCount = num == 0 ?
  Random.Range(0, 3) : Mathf.RoundToInt((float)((pattern.Length - num2) / pattern.Length) *
  3f)*`; `towels = [towelStation_Towel1/2/3]`, `SetActive(l < towelCount)`;
  `washingMachine_vibration`/`washingMachine_Content` `SetActive(active)`.
- Nested `<MoveCoroutine>d__74`: `.ctor 0x1b6ab0`, `Dispose 0x26f2` (empty), `MoveNext
  0x1b6ad0`, explicit `IEnumerator<object>.get_Current 0x1b7894`, `IEnumerator.Reset
  0x1b78a8` (throws `NotSupportedException`), `IEnumerator.get_Current 0x1b78f8`.
  `MoveNext`: state 0 → `blockingImage.SetActive(true)`, `toBGM =
  GetBGMByPosition(toPosition)*`, `changeBGM = toBGM >= 0 && !IsPlayingBGM(toBGM)`, if
  changeBGM `StopBGM()`, `isMoving = true`, `startPosition = mapRectTransform.anchoredPosition`,
  `endPosition = toPosition`, `isFromLobby = fromPosition == lobby`, `isToLobby = toPosition
  == lobby`, `startAlpha = 0f`: isFromLobby && !isToLobby → `endAlpha = 1f`; isToLobby &&
  !isFromLobby → `startAlpha = 1f, endAlpha = 0f`; else if `bgBlackImage != null` →
  start = end = `bgBlackImage.color.a`*, else 0/0; `fromCanvasGroup =
  GetCanvasGroupByPosition(fromPosition)*`, `toCanvasGroup = GetCanvasGroupByPosition(
  toPosition)*`, `elapsedTime = 0f`. Loop `while (moveDuration > elapsedTime)`:
  `elapsedTime += Time.deltaTime`; `t = elapsedTime / moveDuration`;
  `mapRectTransform.anchoredPosition = Vector2.Lerp(startPosition, endPosition,
  Mathf.Clamp01(t))*`; if `bgBlackImage != null` → `Color copy; copy.a = Mathf.Lerp(
  startAlpha, endAlpha, Mathf.Clamp01(t))*; bgBlackImage.color = copy`; if both canvas
  groups non-null and different: `from = 1 - Clamp01(t)`, `to = Clamp01(t + t)`; if
  isFromLobby && !isToLobby → icon/gauge `1 - Clamp01(t)`; else if isToLobby → icon/gauge
  `Clamp01(t + t)`; `<>2__current = null; <>1__state = 1; return true`. Exit:
  `anchoredPosition = endPosition*`; if `bgBlackImage != null` → `copy.a = endAlpha*`;
  `isMoving = false`; `blockingImage.SetActive(false)`; if changeBGM `PlayBGM(toBGM)`;
  OnMoveComplete captured-local null-check invoke; `Arrived(toPosition)*`; return false.
- `.ctor` (0x1ecac): stores `moveDuration = 2f`, `lobby = (0,0)` (only `ldc.i4 0` survived),
  `hall = (-650,-269)` (immediates `0xC4228000`/`0xC3868000`), `landryRoom = (-169,-447)`
  (`0xC3290000`/`0xC3DF8000`); restored as field initializers with an explicit empty ctor.
- `Vector2 ==` in lifted IL appears inlined as `(a - b).sqrMagnitude < 9.9999994E-11f`
  (Unity's `Vector2 ==`), so the source comparisons use `==` with identical semantics.

### HYPOTHESIS spots (22 HYPOTHESIS comment lines in the override; full list in manifest.json)

1. `get_WL`/`get_ML`: both `shopLevel` branches return an uninitialized Vector2 local in the
   lifted IL; both constants are lost → returned as `default(Vector2)` instead of inventing
   coordinates.
2. Field defaults: `lobby` only loaded `ldc.i4 0`, so `lobby.y` is lost (set 0);
   `hall = (-650,-269)` and `landryRoom = (-169,-447)` recovered from the ctor float
   immediates; `moveDuration = 2f`.
3. Lost Vector2 operands at call sites: `Start` `GetBGMByPosition(lobby)`;
   `SyncBGM` and `EnterNightMode` lambda `GetBGMByPosition(currentTarget)`;
   `MoveNext` `GetBGMByPosition(toPosition)`, `GetCanvasGroupByPosition(fromPosition)` /
   `(toPosition)`, `Vector2.Lerp(startPosition, endPosition, Clamp01(t))`, final
   `anchoredPosition = endPosition`, and `Arrived(toPosition)`.
4. `MoveNext` bgBlackImage alpha: initial `startAlpha`/`endAlpha` both =
   current `bgBlackImage.color.a`; loop alpha = `Mathf.Lerp(startAlpha, endAlpha,
   Clamp01(t))`; final snap = `endAlpha`.
5. `MoveNext` `Mathf.Clamp01` write-back lost; `Clamp01(t)` and `Clamp01(t + t)` applied at
   the surviving IL clamp sites.
6. `MoveNext` final `OnMoveComplete` read from the field after nulling it (lift artifact) →
   invoked via captured local under null check.
7. `UpdateBasketTowelVisuals`: `counts` length load lost → `new int[baskets.Length]`;
   float-to-int helper `Method not found @1803EDE40` → `Mathf.RoundToInt` (reachable `f` is
   exactly 0f or 3f).
8. Nested state machine: outer redundant `_003C_003E1__state = 0` stores dropped (private
   `<>1__state`, ctor already sets state from arg 0); `IEnumerator.Reset` throws
   `NotSupportedException`; `.ctor` keeps the call to the empty `Dispose()` for IL parity;
   lifted `NullReferenceException` artifact blocks and Cpp2IL markers omitted.
9. PE-verified pattern tables (evidence, not a guess): RVA 0x2100 = `(1,0,2,0,1,2,0,1,2)`,
   RVA 0x2218 = `(1,0,1,0,1,0)`.

### Verification (MapManager.cs, fresh before/after compile)

Harness unchanged from rounds 1–2: `C:\taming\compile_real.py`, 271 refs, wave-3 merged
baseline tree `C:\dgps4-a48\work\tam22\baseline_w3` (388 sources, tree digest
`83b02c6a0f85dc64d875335646a3c4e27bc24050222f227543a79b7f54c5628c`). Fresh `after` tree =
copy of `baseline_w3` with only `MapManager.cs` replaced; recursive SHA-256 comparison of
all 710 files shows exactly one differing path (`MapManager.cs`; 387 other `.cs` sources
byte-identical).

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
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12757, "files_with_errors": 110,
#  "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python taming\tam22\evidence\agent-48\MapManager\build_evidence.py `
  --before-json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --after-json  C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --before-log  C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --after-log   C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --before-tree C:\dgps4-a48\work\tam22\baseline_w3 `
  --after-tree  C:\dgps4-a48\work\tam22\after `
  --override C:\dgps4-a48\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\MapManager.cs `
  --out-dir C:\dgps4-a48\repo\taming\tam22\evidence\agent-48\MapManager
# OK {"errors_before": 12849, "errors_after": 12757, "markers_before": 23496,
#     "markers_after": 23349, "target": [92, 0, 147, 0], "checks": 18}
```

Results:

- `MapManager.cs`: **92 → 0 errors**, **147 → 0 active markers**, 0 hard markers, 0
  compiler diagnostics for the file after replacement.
- Totals: errors 12,849 → 12,757 (-92), files_with_errors 111 → 110, files_zero_error
  277 → 278, zero-error+zero-marker 275 → 276, active markers 23,496 → 23,349 (-147),
  hard markers 0 → 0.
- Regression diff over all 388 files: error increases `[]`, marker increases `[]`, other
  zero-status changes `[]`; only `MapManager.cs` decreased (92→0 errors, 147→0 markers).
- Per-code delta (`CS0019 -52, CS0030 -19, CS0103 -4, CS0104 -1, CS0117 -1, CS0122 -3,
  CS1510 -12`) equals the negative of the baseline `MapManager.cs` error histogram parsed
  from before.log (92 lines); 18/18 conservation checks pass.
- Override: 23,393 bytes, 821 lines, sha256
  `b4e03c6c05bfd713c61b180c382ff03f3727795fbcb04bad60a5b85f17602fae`, 22 HYPOTHESIS-labelled
  comment lines, independent marker scan active 0 / hard 0; canonical override and helper
  copy byte-identical.
- Round 3 files: `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MapManager.cs` and
  `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/MapManager.cs`; evidence in
  `taming/tam22/evidence/agent-48/MapManager/` mirrored under
  `taming/tam22/helpers/agent-48/evidence/MapManager/`.

### Handoff (MapManager.cs)

- Owner a57: copy `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MapManager.cs`
  over the merged tree's `MapManager.cs` (or use the helper copy); no other files touched,
  0 errors / 0 active markers / 0 hard markers / 0 regressions.
- `get_WL`/`get_ML` lost coordinates return `default(Vector2)` rather than invented values;
  they are labelled HYPOTHESIS inline and in `evidence/agent-48/MapManager/manifest.json`.
  Runtime confirmation of the HYPOTHESIS spots (WL/ML positions, lost Lerp/alpha operands)
  needs a Unity/iOS runtime pass, which is blocked here (MDRG Unity repo suspended).

## Round 4 — M1Massage.cs (assigned by owner a57; 2027-01-01)

`M1Massage.cs` was assigned by owner a57 as round 4 of the cluster-H helper drop.
Baseline: **101 errors / 241 active markers** (wave-3 merged tree copy, 1,954 lines,
55,790 B). IL source: full IL dump of `M1Massage`, nested `M1Action`, the five iterator
state machines and the two compiler-generated closures (`work/tam22/il/M1Massage.il`,
182,947 B, 6,401 lines, ilspycmd 11.3.0.10298 on the recovered `Assembly-CSharp.dll`,
sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`), ILSpy C#
decompile (`C:\taming\ilspy_all\M1Massage.cs`, 59,555 B, 1,976 lines), the raw388 stripped
source (`baseline_w3\M1Massage.cs`) for signatures/tooltips/headers, and raw388 API
sources for the called members' signatures.

### Findings (M1Massage.cs, baseline 101 errors / 241 markers)

Recovered surface — 28 methods (RVAs from the IL dump), nested private struct
`M1Action`, and 5 hand-written iterator methods replacing the compiler-generated
state machines `<PlayRoutine>d__40`, `<LimitRoutine>d__42`, `<ClimaxRoutine>d__43`,
`<End>d__44`, `<Undress>d__45` (no `_003C...d__NN` classes, lambdas or attributes in the
delivered source):

- Usings: `System`, `System.Collections`, `System.Collections.Generic`,
  `System.Globalization`, `Spine`, `Spine.Unity`, `UnityEngine`, `WRMY.Lobby`.
- Nested `private struct M1Action` (field order from IL field table): `string key;
  float limit; float orgasm; float minOrgasm; float maxOrgasm; int exp;`.
- Serialized fields/attributes (baseline + ctor IL 0x66758): `[Header("Demo")][Tooltip(
  "Play M1 in the demo build too. Off = the SM list stays locked in the demo")]
  [SerializeField] private bool playableInDemo;` `[Header("Limit")][Tooltip("Limit gain
  is divided by (1 + M / this). M 50 -> half")][SerializeField] private float
  mHalfLimit = 50f;` `[Header("Not Ready (orgasm below the action's minimum)")]
  [Tooltip("Limit gain multiplier when orgasm is 0 (fully not ready). Scales down to x1
  at the minimum")][SerializeField] private float notReadyLimitMultiplier = 2f;`
  `[Tooltip("Orgasm gain multiplier when orgasm is 0 (fully not ready). Scales up to x1
  at the minimum")][Range(0f, 1f)][SerializeField] private float
  notReadyOrgasmMultiplier = 0.2f;` `[Header("Tolerance")][Tooltip("Exp needed from
  level 1 to 2. Each next level needs this much more")][SerializeField] private int
  toleranceExpStep = 20;` `[Tooltip("Action minimum orgasm lowered per tolerance level
  above 1")][SerializeField] private float minOrgasmCutPerTolerance = 5f;`
  `[Header("Playback")][SerializeField] private float actionSeconds = 1.6f;`
  `private readonly List<M1Action> actions; private bool active; private bool playing;
  private int turn; private int pose; private float savedLimit; private readonly bool[]
  undressPushed; private string exitKey; private Color titleColor; private Action exit;
  private Coroutine routine; public static M1Massage Instance { get; private set; }`.
  Ctor stores the field initializers plus `actions = new List<M1Action>();
  undressPushed = new bool[2];` and calls `MonoBehaviour..ctor`.
- Properties: `CanUndress` (0x64cb0) = `Instance != null && Instance.active &&
  !Instance.playing`; `IsActive` (0x64d9c) = `Instance != null && Instance.active`;
  `Playable` (0x64e20) = `!DataManager.IsDemo || playableInDemo`; `State` (0x64e78) =
  `MassageStateManager.Instance.State`; `Runner` (0x64ec8) = `SMMassage.Instance != null
  ? SMMassage.Instance : this` (returns `MonoBehaviour`).
- `Awake` (0x64f18): `Instance = this; LoadTable(); LanguageManager.OnLanguageChanged +=
  OnLanguageChanged;`. `OnDestroy` (0x64f70): unsubscribe; `if (Instance == this)
  Instance = null;`. `OnLanguageChanged` (0x64fe4): `if (active) Refresh();`.
- `Begin` (0x65018): `pose = poseNumber; exitKey = exitEntryKey; exit = onExit;
  titleColor = listTitleColor; active = true; turn = 1; undressPushed[1] = false;
  undressPushed[0] = false; savedLimit = State.limit; State.limit = 0f; State.orgasm =
  0f; if (MassageGaugeUI.Instance != null) MassageGaugeUI.Instance.RefreshAll(true,
  -1f); RefreshTolerance(); tolerance = FindTolerance(pose);` then `Debug.Log(string.
  Format("[M1] Start: pose {0}, tolerance Lv{1} (max Lv{2})", ...));` (arguments
  dropped — see HYPOTHESIS) then `Refresh();`.
- `Stop` (0x65218): `if (!active) return; if (routine != null)
  Runner.StopCoroutine(routine); routine = null; active = false; State.limit =
  savedLimit;`.
- `Refresh` (0x652dc): returns when `ActionListPanel.Instance == null`; builds
  `List<ActionListPanel.CustomEntry>`; for each action `orgasm = State.orgasm`; suffix
  `" <color=#9A9A9A><size=18>" + GetText("m1_tag_maxed") + "</size></color>"` when
  `orgasm >= action.maxOrgasm`, else computes `level = FindTolerance(pose)?.level ?? 1`,
  `min = action.minOrgasm - (level - 1) * minOrgasmCutPerTolerance`, clamps `min < 0f`
  to `0f`, and sets `" <color=#E06A6A><size=18>" + GetText("m1_tag_early") +
  "</size></color>"` when `min > state.orgasm`; click action runs `if (active &&
  !playing) routine = Runner.StartCoroutine(PlayRoutine(action));`; adds one entry per
  action plus an exit row (`exitKey`, `exit`, `spaceBefore = true`); calls
  `ActionListPanel.Instance.ShowCustomEntries("sm_m_list_title", list, titleColor, null)`
  (struct field stores are dropped — see HYPOTHESIS).
- `Play` (0x65698): `if (active && !playing) routine =
  Runner.StartCoroutine(PlayRoutine(action));`.
- `PlayRoutine` (factory 0x6576c; `MoveNext` 0x1c5094): `playing = true; Refresh();
  PlayCutAnimation(action.key); HStatus.OnActionContact(action.key, null); level =
  FindTolerance(pose)?.level ?? 1; minOrgasm = action.minOrgasm - (level - 1) *
  minOrgasmCutPerTolerance; notReady = 0f; if (minOrgasm > 0f) { notReady = (minOrgasm -
  State.orgasm) / minOrgasm; clamp01 (0 > x -> 0; x > 1 -> 1); } nowPlayer =
  DataManager.instance.nowPlayer; half = mHalfLimit > 1f ? mHalfLimit : 1f;
  notReadyLimit = mHalfLimit < 1f ? 0f : Mathf.Clamp01(notReady); ratio =
  nowPlayer.m / half; limitGain = action.limit / (ratio + 1f) * ((notReadyLimitMultiplier
  - 1f) * notReadyLimit + 1f); notReadyOrg = Mathf.Clamp01(notReady); orgasmGain =
  action.orgasm * ((notReadyOrgasmMultiplier - 1f) * notReadyOrg + 1f); State.limit =
  Mathf.Min(100f, State.limit + limitGain); if (action.maxOrgasm > State.orgasm)
  State.orgasm = Mathf.Min(action.maxOrgasm, State.orgasm + orgasmGain); if
  (MassageGaugeUI.Instance != null) MassageGaugeUI.Instance.RefreshAll(false,
  actionSeconds * 0.8f);` two-`string.Format` `Debug.Log` (strings and second call's
  args survive verbatim); `yield return new WaitForSeconds(actionSeconds);
  AddToleranceExp(action.exp); if (State.limit >= 100f) yield return LimitRoutine();
  else if (State.orgasm >= 100f) yield return ClimaxRoutine(); else { turn++;
  playing = false; routine = null; Refresh(); }`.
- `PlayCutAnimation` (0x657cc, static): `obj = SMMassage.Instance != null ?
  SMMassage.Instance.CutSkeleton : null; if (obj == null) return; skeletonGraphic =
  (SkeletonGraphic)obj; if (skeletonGraphic.Skeleton == null) return; if
  (skeletonGraphic.Skeleton.Data.FindAnimation(key) != null) {
  skeletonGraphic.AnimationState.SetAnimation(0, key, false); if
  (skeletonGraphic.Skeleton.Data.FindAnimation("idle") != null)
  skeletonGraphic.AnimationState.AddAnimation(0, "idle", true, 0f); }`. Lifted IL shows
  `ldfld Skeleton::data` (Cpp2IL inlined property getter); written as the public
  `Skeleton.Data` accessor (compile-verified against spine-csharp.dll).
- `LimitRoutine` (0x65980; `MoveNext` 0x1c4e40): `Debug.Log("[M1] End: limit
  reached"); if (SMMassage.Instance != null) yield return SMMassage.Instance.
  SayOnCut($"m1_limit_{UnityEngine.Random.Range(1, 3)}"); else yield return End();`.
- `ClimaxRoutine` (0x659c4; `MoveNext` 0x1c4980): `Debug.Log("[M1] End: Arin climaxed
  (M2 not made yet)"); if (TipToast.Instance != null) TipToast.Instance.ShowTextWhen(
  LanguageManager.GetText("m1_climax_wip"), () => true); if (SMMassage.Instance != null)
  yield return SMMassage.Instance.SayOnCut("m1_climax_arin_1"); else yield return
  End();`.
- `End` (0x65a08; `MoveNext` 0x1c4c70): `yield return new WaitForSeconds(0.4f);
  routine = null; exitAction = exit; playing = false; if (exitAction != null)
  exitAction();`.
- `Undress` (0x65a4c; `MoveNext` 0x1c645c): `playing = true; Refresh(); nowPlayer =
  DataManager.instance.nowPlayer; success = false; if (neededM > nowPlayer.m) key =
  "m1_undress_never_1"; else if (50f < nowPlayer.m || 50f < State.orgasm ||
  undressPushed[top ? 0 : 1]) { key = top ? "m1_undress_bra_1" : "m1_undress_panty_1";
  success = true; } else key = "m1_undress_refuse_1"; if (SMMassage.Instance != null)
  yield return SMMassage.Instance.SayOnCut(key); if (done != null) done(success);
  playing = false; Refresh();`.
- `MinOrgasm` (0x65ab8): `level = FindTolerance(pose)?.level ?? 1; cut = (level - 1) *
  minOrgasmCutPerTolerance; min = action.minOrgasm - cut; return 0f < min ? min : 0f;`
  (NaN -> 0f, not `Mathf.Max`).
- `MaxToleranceLevel` (0x65b80, static): `n = DataManager.instance.nowPlayer.m - 20f;
  n2 = n / 10f; level = Math.Floor(n2) + 1.0 (double); if (level < 1.0) return 1;
  return level > 7.0 ? 7 : (int)level;`.
- `GetToleranceLevel` (0x65ca8, public static): `FindTolerance(pose)?.level ?? 1`;
  `ExpToNext` (0x65cf0): `level * toleranceExpStep`.
- `AddToleranceExp` (0x65d10): `if (amount <= 0) return; tolerance =
  FindTolerance(pose); if (tolerance == null) { tolerance = new ArinTolerance { pose =
  pose }; DataManager.instance.nowPlayer.arinTolerance.Add(tolerance); } maxLevel =
  MaxToleranceLevel(); tolerance.exp += amount; while (tolerance.level < maxLevel) {
  need = toleranceExpStep * tolerance.level; if (tolerance.exp < need) break;
  tolerance.level++; tolerance.exp -= need; Debug.Log(string.Format("[M1] Tolerance up:
  pose {0} -> Lv{1}", pose, tolerance.level)); LobbyToast.Show(string.Format(
  LanguageManager.GetText("tolerance_up"), tolerance.level), LanguageManager.GetFont(
  PlayerPrefs.GetInt("Language", 0)), default(Vector2)); } if (tolerance.level >=
  maxLevel) { cap = toleranceExpStep * tolerance.level; if (tolerance.exp >= cap)
  tolerance.exp = cap; } RefreshTolerance();`.
- `RefreshTolerance` (0x66104): `t = FindTolerance(pose); (level, exp) = t != null ?
  (t.level, t.exp) : (1, 0); if (MassageGaugeUI.Instance == null) return; need = level *
  toleranceExpStep; q = exp / need (int32 multiply/divide confirmed in IL); ratio =
  Mathf.Clamp01((float)q); MassageGaugeUI.Instance.SetTolerance(level, ratio);`.
- `FindTolerance` (0x6622c, static): `DataManager.instance.nowPlayer.arinTolerance.Find(
  t => t.pose == pose)`.
- `LoadTable` (0x66330): `TextAsset table = Resources.Load<TextAsset>("M1Table"); if
  (table != null) { invariant = CultureInfo.InvariantCulture; rows =
  LanguageManager.ParseCsv(table.text); for (i = 1; i < rows.Count; i++) { row =
  rows[i]; if (row.Count >= 6 && row[0].Trim().Length != 0) { key = row[0].Trim();
  float.TryParse(row[1].Trim(), NumberStyles.Float, invariant, out limit); ... row[2]
  orgasm, row[3] minOrgasm, row[4] maxOrgasm; int.TryParse(row[5].Trim(), out exp); if
  (!(limit > 0f)) limit = 100f; actions.Add(new M1Action { key, limit, orgasm,
  minOrgasm, maxOrgasm, exp }); } } } else Debug.LogError("[M1]
  Resources/M1Table.csv not found");` (struct stores and column mapping are
  HYPOTHESIS).
- Raw388 API signatures verified before use: `ActionListPanel.CustomEntry` struct
  (`key`, `interactable`, `onClick`, `onPress`, `onRelease`, `spaceBefore`, `suffix`),
  `ActionListPanel.ShowCustomEntries(string titleKey, List<CustomEntry> items,
  Color? titleColor = null, Action onReset = null)`, `TipToast.ShowTextWhen(string
  message, Func<bool> ready)`, `LobbyToast.Show(string message, Font font, Vector2
  offset)`, `HStatus.OnActionContact(string key, string pairKey = null)`,
  `SMMassage.Instance.SayOnCut(string)` / `.CutSkeleton`, `MassageGaugeUI.Instance.
  RefreshAll(bool immediate = false, float duration = -1f)` / `.SetTolerance(int,
  float)`, `LanguageManager.GetText/GetFont/ParseCsv/OnLanguageChanged`,
  `PlayerData.m` (float) / `.arinTolerance` (`List<ArinTolerance>`), `ArinTolerance {
  pose, level = 1, exp }`, `DataManager.instance`, `DataManager.IsDemo`.

### HYPOTHESIS spots (9 HYPOTHESIS comment lines in the override; 11 entries in manifest.json)

1. `Begin`: the three boxed arguments of the `"[M1] Start: pose {0}, tolerance Lv{1}
   (max Lv{2})"` call were dropped (notes at `IL_00cd`, `IL_01d1`, `IL_01e4`;
   `MaxToleranceLevel` is only called on the null-tolerance path) → restored as `pose`,
   `t?.level ?? 1`, `MaxToleranceLevel()`.
2. `Refresh`: the two `ActionListPanel.CustomEntry` field stores were dropped (opaque
   locals 39/41 and 42/43/45, no `stfld`) → action row `{ key = action.key,
   interactable = true, onClick, suffix, spaceBefore = false }`, exit row `{ key =
   exitKey, interactable = true, onClick = exit, spaceBefore = true }`; the
   `ShowCustomEntries` `Color?` ctor survives (`IL_023c-0244`) but the source field load
   was lost → `titleColor`; `onReset` local 5 is never assigned → `null`.
3. `PlayRoutine`: the first `string.Format` call dropped the turn counter (unset local
   126), the action label (whole `M1Action` boxed at `IL_07df`; restored `action.key`)
   and three unset boxed locals (144/147/150) → `minOrgasm`, `action.maxOrgasm`,
   `notReady` in placeholder order; the second `Format` call's arguments survived
   verbatim (`limitGain`, `State.limit`, `orgasmGain`, `State.orgasm`).
4. `PlayRoutine`: the `State.orgasm` 100f guard compared with a placeholder `0f` in IL
   → `State.orgasm >= 100f`, mirroring the explicit `!(limit < 100)` limit guard.
5. `notReadyLimit`: the surviving IL guard is `1f > mHalfLimit -> 0f`, else
   `Mathf.Clamp01(notReady)`; the exact arithmetic is preserved, the label is inferred
   from the Limit tooltip.
6. `PlayCutAnimation`: `AddAnimation` delay argument is an uninitialized local → `0f`;
   `ldfld Skeleton::data` written as the public `Skeleton.Data` property of the
   referenced spine-csharp.dll.
7. `Undress`: dropped indirect call `[v280 @ rcx_v4 (Action<bool>)+18]` restored as
   `done(success)` (the `if (done != null)` guard survives at `IL_02f6-0315`);
   `undressPushed` index `(top == 0 ? 1 : 0)` from `IL_0047-0054` (`ldc.i4 0; ceq`) →
   `top ? 0 : 1`.
8. `AddToleranceExp`: boxed arguments of the tolerance-up `Debug.Log` and of the
   `tolerance_up` `string.Format` were dropped → `pose`, `tolerance.level` and
   `tolerance.level` (only values in scope matching the surrounding stores).
9. `LoadTable`: `M1Action` struct stores dropped → CSV columns 0..5 mapped to
   `key/limit/orgasm/minOrgasm/maxOrgasm/exp` in struct declaration order; the
   surviving `!(limit > 0f)` guard clamps `limit` to `100f`.
10. `MaxToleranceLevel`: the `conv.i4` between the double bounds check and the return is
    dropped → `(int)level` after the 1..7 bounds.
11. All other lifted compiler-generated noise (`_003C...d__NN` classes, `[IteratorState
    Machine]`, `Cpp2ILHelpers` notes, inserted `NullReferenceException`/`ceq` artifacts)
    omitted in favour of natural C# `yield` iterators and direct calls.

### Verification (M1Massage.cs, fresh before/after compile)

Harness unchanged from rounds 1–3: `C:\taming\compile_real.py`, 271 refs, wave-3 merged
baseline tree `C:\dgps4-a48\work\tam22\baseline_w3` (388 sources; baseline totals
identical to rounds 1–3: 12,849 errors / 111 files_with_errors / 277 zero-error / 275
zero-error+zero-marker / 23,496 active markers). Fresh `after` tree = copy of
`baseline_w3` with only `M1Massage.cs` replaced; full recursive SHA-256 comparison shows
exactly one differing path (`M1Massage.cs`; 387 other `.cs` sources byte-identical).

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
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12748, "files_with_errors": 110,
#  "files_zero_error": 278, "files_zero_error_zero_markers": 276}

python C:\dgps4-a48\repo\taming\tam22\helpers\agent-48\evidence\M1Massage\build_evidence.py `
  --before-json C:\dgps4-a48\work\tam22\evidence_raw\before.json `
  --after-json  C:\dgps4-a48\work\tam22\evidence_raw\after.json `
  --before-log  C:\dgps4-a48\work\tam22\evidence_raw\before.log `
  --after-log   C:\dgps4-a48\work\tam22\evidence_raw\after.log `
  --before-tree C:\dgps4-a48\work\tam22\baseline_w3 `
  --after-tree  C:\dgps4-a48\work\tam22\after `
  --override C:\dgps4-a48\work\tam22\M1Massage.cs `
  --out-dir C:\dgps4-a48\work\tam22\evidence_out
# OK {"errors_before": 12849, "errors_after": 12748, "markers_before": 23496,
#     "markers_after": 23255, "target": [101, 0, 241, 0], "checks": 18}
# (evidence_out/* committed byte-identically to evidence/agent-48/M1Massage/ and
#  helpers/agent-48/evidence/M1Massage/)
```

Results:

- `M1Massage.cs`: **101 → 0 errors**, **241 → 0 active markers**, 0 hard markers, 0
  compiler diagnostics for the file after replacement.
- Totals: errors 12,849 → 12,748 (-101), files_with_errors 111 → 110, files_zero_error
  277 → 278, zero-error+zero-marker 275 → 276, active markers 23,496 → 23,255 (-241),
  hard markers 0 → 0.
- Regression diff over all 388 files: error increases `[]`, marker increases `[]`, other
  zero-status changes `[]`; only `M1Massage.cs` decreased (101→0 errors, 241→0 markers).
- Per-code delta (before → after, delta): `CS0019` 1235→1232 (-3), `CS0029` 294→293 (-1),
  `CS0030` 6795→6753 (-42), `CS0037` 685→676 (-9), `CS0103` 12→11 (-1), `CS0104`
  169→159 (-10), `CS0117` 147→146 (-1), `CS0122` 680→670 (-10), `CS0266` 769→761 (-8),
  `CS1061` 1463→1449 (-14), `CS1661` 23→22 (-1), `CS1678` 26→25 (-1) — sum -101, equal
  to the negative of the baseline `M1Massage.cs` error histogram parsed from before.log
  (101 lines across 12 codes); 18/18 conservation checks pass.
- Override: 17,396 bytes, 643 lines, sha256
  `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4`, 9
  HYPOTHESIS-labelled comment lines, independent marker scan active 0 / hard 0;
  canonical override and helper copy byte-identical.
- Notes on compile fixes found during the round: `Spine.Skeleton.data` field access in
  Cpp2IL output was written as the public `Skeleton.Data` accessor; `bool` index local
  in `Undress` corrected to `top ? 0 : 1`; both fixed before the final compile.
- Round 4 files: `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs` and
  `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/M1Massage.cs`; evidence in
  `taming/tam22/evidence/agent-48/M1Massage/` mirrored under
  `taming/tam22/helpers/agent-48/evidence/M1Massage/`.

### Handoff (M1Massage.cs)

- Owner a57: copy `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs`
  over the merged tree's `M1Massage.cs` (or use the helper copy); no other files touched,
  0 errors / 0 active markers / 0 hard markers / 0 regressions.
- HYPOTHESIS spots (dropped boxed args / struct stores / `CustomEntry` fields) are
  labelled inline and listed in `evidence/agent-48/M1Massage/manifest.json`; they cannot
  be recovered from managed IL alone and need a Unity/iOS runtime/asset pass (blocked:
  MDRG Unity repo suspended).
- No partial candidates left behind. Next cluster-H file if the owner still wants
  another round: `OptionButtons.cs` (re-confirm with owner a57/a47 first).
