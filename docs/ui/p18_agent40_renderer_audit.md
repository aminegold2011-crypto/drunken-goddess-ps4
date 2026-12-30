# Renderer real-asset audit - all 101 UI widget layouts (p18 helper agent-40)

Status: helper evidence for task `p18`, measured against owner checkpoint
`ce45240` (`p18 checkpoint: real UI renderer + flow animation module build`) on
branch `agent-40/help-p18`. This audit only reads committed layout JSON, the
texture index, the font manifests/localization and runtime frames emitted by
`dg_ui_real_demo`; it changes no renderer, flow, runtime or owner files.

| Artifact | Path | Role |
| --- | --- | --- |
| Audit tool | `tools/ui/agent40_asset_audit.py` | stdlib-only deterministic scanner + runtime frame rollup (schema `dg.ui-agent40-asset-audit/1`, generator version 2.0) |
| Committed audit | `analysis/ui/runtime/agent40_asset_audit.json` | static scan of all 101 layouts + 100/101 runtime frames + residual gap inventory |
| Unit tests | `tests/ui/test_agent40_asset_audit.py` | 13 stdlib `unittest` cases: static reproducibility, invariants, runtime aggregate sums, per-screen rollups, CLI determinism/check |
| This document | `docs/ui/p18_agent40_renderer_audit.md` | methodology, findings and per-screen residual gaps |
| Helper report | `reports/helpers/p18-agent-40.md` | commands run, verification and handoff |

## Inputs and fingerprints

| Input | SHA-256 / value |
| --- | --- |
| `analysis/ui/layouts/index.json` | `dc46786499a603639c3c7efc06cdbcb8b640a361bb004f70153bc017a0a8e315` |
| layout widget documents (101 files, tree hash) | `604ed2df74759e1ba6e432db78659617de2b3e056ec855dc217ca91e4aca225d` |
| `analysis/ui/runtime/ui_texture_index.json` | `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694` |
| `analysis/fonts/font_atlas_manifest.json` | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| `data/ui/font_manifest.json` | `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6` |
| `data/localization/localization.json` | `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854` |
| static fingerprint | `643bf4b4117e0f00455b1dbfd061b0c9562c772ad0aa76b55349febf25a7efc1` |
| runtime fingerprint | `3e670d20dc5c3e2a51cffdc62ada581236cc08b3b09b35edbe60f9ca213ff4ea` |

The runtime frames were generated with the host build
`C:\dgps4-a40\build\host\bin\Release\dg_ui_real_demo.exe` at 960x540, `--backend
quad`, one JSON frame per asset under `C:\dgps4-a40\allframes` (100 asset JSONs
+ `_failures.json` + 100 PNGs, 207,436,300 PNG bytes). The frames directory is
scratch evidence outside git and is not committed; the committed audit JSON
includes the complete runtime rollup so the static scan and runtime metrics can
be reviewed from the repository alone. `--check` compares generated output with
the committed file and therefore needs `--frames-dir` to reproduce the runtime
section byte-for-byte.

Reproduce:

```powershell
# static only (no frames): writes a static-only audit
python tools/ui/agent40_asset_audit.py --repo . --out <tmp>/audit_static.json

# regenerate the committed audit with the external frames directory
python tools/ui/agent40_asset_audit.py --frames-dir C:\dgps4-a40\allframes --out analysis/ui/runtime/agent40_asset_audit.json

# verify the committed audit matches regeneration byte-for-byte
python tools/ui/agent40_asset_audit.py --frames-dir C:\dgps4-a40\allframes --check

# generate frames and audit in one invocation (paths to pack/pages caches)
python tools/ui/agent40_asset_audit.py --run-demo build/host/bin/Release/dg_ui_real_demo.exe `
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --frames-dir <frames-dir> --out analysis/ui/runtime/agent40_asset_audit.json

# unit tests
python -m unittest tests.ui.test_agent40_asset_audit -v
python -m unittest discover -s tests/ui -p "test_*.py"
```

Expected summary line from the tool with frames:

```text
assets=101 widgets=1028 brushes=217 direct_nontexture=13 expanded_nontexture=25 expanded_visible=18 class_default_refs=60 blur=10 umg_defaults=15 literal_total=102 empty_docs=1 size_override_instances=25
frames=100/101 missing=['WB_OverkillBonus'] texture_quads=237 solid_quads=59 glyph_quads=1959 unresolved=0 missing_glyphs=7 video=1 material=10 sprite=7 brush_correlation_match=True
static_fingerprint=0x643bf4b4...a7efc1
runtime_fingerprint=0x3e670d20...13ff4ea
```

`agent40_asset_audit.json` top-level sections: `generator`, `inputs`,
`static`, `runtime`, `screens` (17 groups), `residual_gaps` (16 gap entries),
`static_fingerprint`, `runtime_fingerprint`, `schema`, `scope`. The JSON is
UTF-8/LF, sorted, timestamp-free; rerunning twice produces identical bytes.

## Static baseline (all 101 layouts)

| Metric | Value |
| --- | --- |
| Layouts in index / scanned | 101 / 101 |
| Layouts with widget trees / empty widget documents | 100 / 1 (`WB_OverkillBonus`) |
| Widgets / widget slots / animations | 1028 / 928 / 77 |
| Distinct widget classes | 58 |
| Widget visibility (`Visible`/`HitTestInvisible`/`Collapsed`/`SelfHitTestInvisible`/`Hidden`) | 873 / 77 / 68 / 5 / 5 |
| Asset references / unresolved refs / issues | 381 / 0 / 0 |
| Brush occurrences total | 217 = 193 widget-scope + 24 class-default |

Brush resource classes:

| Scope | Texture2D | Material | MaterialInstanceConstant | PaperSprite | Total |
| --- | --- | --- | --- | --- | --- |
| Widget `Brush` / `WidgetStyle` | 180 | 8 | 2 | 3 | 193 |
| Class-default render refs | 24 | 0 | 0 | 0 | 24 |
| **Total occurrences** | **204** | **8** | **2** | **3** | **217** |

Renderer classification of the 193 widget-scope brushes (matches
`real_screen_renderer.cpp`: `/Movie/` resource paths are video, Material /
MaterialInstanceConstant are material, PaperSprite is sprite, rest
Texture2D): texture 180, material 8, sprite 3, video 2. The two video-classified
brushes are `WB_Boot Root/AA_logo` (`MP_Logo_Video_Mat`, Collapsed) and
`WB_Title Root/Movie` (`M_EventScript`, Visible); both are stored as Material
resources under `/Game/Bacchus/Movie/`.

Texture2D resolution: all 204 brush Texture2D occurrences resolve (115 exact,
71 trailing-underscore, 14 inventory-fragment, 4 ui-art-to-art), 0 unresolved;
60 unique runtime texture paths are used by layouts. The index itself has 91
entries and resolves all 93 layout texture names (62 exact, 10
inventory-fragment, 6 trailing-underscore, 15 ui-art-to-art).

Text inventory:

- 150 widget text nodes + 72 promoted FText parameter overrides = 222 text
  occurrences (279 entries in layout `texts` arrays).
- 43 widget localized keys and 62 promoted localized keys = 105; all 105 are
  present in `data/localization/localization.json` (0 missing).
- 15 UMG class-default placeholder nodes (`TextBlockDefaultValue`, `"Text
  Block"`, namespace UMG): 12 `BCS_ButtonGuideGlyph`, 2 `TextBlock`, 1
  `BCS_FitTextBlock`. Runtime skips 18 due to embedded template expansion.
- 102 literal (non-localized) nodes: 92 widget + 10 promoted. Categories:
  28 authored literals (20 widget + 8 promoted), 2 format templates, 40
  numeric defaults, 32 sentinels (30 widget + 2 promoted). These are
  design-time values; standalone demo screens render them as-is unless a
  flow/state binding replaces them at runtime.

Embedded hierarchy: 36 embedded template documents instantiated 212 times
across the 101 layouts.

## Runtime baseline (100 of 101 assets)

`dg_ui_real_demo --json` was run standalone per asset (one root widget per
frame, default 960x540, `quad` backend). 100 assets produced frames; the only
failure is `WB_OverkillBonus` (return code 1, stderr/output `failed to
instantiate WB_OverkillBonus: WB_OverkillBonus: widget document has no
widgets`).

Aggregate over the 100 frames:

| Counter | Value |
| --- | --- |
| frames parsed / expected / missing | 100 / 101 / 1 (`WB_OverkillBonus`) |
| visited nodes | 1405 |
| texture quads / solid quads / glyph quads / shadow glyph quads | 237 / 59 / 1959 / 179 |
| text blocks | 262 |
| material / sprite / video brush draws (counted, **not rendered**) | 10 / 7 / 1 |
| placeholders / unresolved / upload failures / glyph page failures / skipped glyph quads | 0 / 0 / 0 / 0 / 0 |
| missing glyphs (Replacement / MissingBox) | 7 (7 / 0) |
| UMG default texts skipped | 18 |
| fit-text shrinks / focus outlines | 0 / 0 |
| transformed nodes / transformed quads / rotated quads | 101 / 372 / 33 |
| texture paths / font stacks | 197 / 91 |
| texture library lookups / uploads / misses / failures | 247 / 197 / 0 / 0 |
| uploaded texture bytes | 108,416,456 |
| atlas pages loaded / requested / failures / bytes | 118 / 118 / 0 / 123,731,968 |
| unique filter texture paths / unique font stacks | 43 / 5 (`amarante_regular`, `heading`, `main`, `mi_sans_demibold`, `promptfont`) |

`texture_quads` (237) plus `solid_quads` (59) plus glyphs (1959 + 179) account
for the rendered quads. Material, sprite and video brushes are counted by
`draw_brush()` and then skipped (`return false`) because they have no
resolved pack texture: their counters are gap measurements, not rendered output.

### Non-texture brush prediction vs runtime (all match)

| Kind | Direct widget occurrences | Expanded total (embedded) | Expanded visible-expected | Runtime draws | Runtime assets |
| --- | --- | --- | --- | --- | --- |
| Material / MaterialInstanceConstant | 8 (6 assets) | 16 | 10 | 10 | 8 (`WBP_VirtualPointer`, `WB_Boot`, `WB_CardBurnFX`, `WB_Choise`, `WB_ChoiseHandItem_Right`, `WB_LanguageSelect`, `WB_MainGame_BeforeStart_V2`, `WB_PlayerAnimation`) |
| PaperSprite | 3 (2 assets) | 7 | 7 | 7 | 4 (`WB_DifficultySelect`, `WB_GameMenu`, `WB_GameOver`, `WB_GameOver_Gauge`) |
| Video (`/Movie/` Material) | 2 (2 assets) | 2 | 1 | 1 | 1 (`WB_Title`) |
| **Total** | **13** | **25** | **18** | **18** | **13** |

The audit's rule-based prediction of visible expected non-texture draws matched
the runtime material/sprite/video counts on all 100 assets (`all_match: true`,
`mismatches: []`). Seven expanded occurrences are correctly gated off as
Collapsed:

- 5 material duplicates of `BaseM_T2DArrayAnimation`
  (`WB_PlayerAnimation Overlay_26/CanvasPanel_10/Image_Reverse`) expanded into
  `WB_Choise` (x2), `WB_ChoiseHandItem_Right`, `WB_MainGame_BeforeStart_V2`;
- 1 material `WB_MainGame_RunSkill Overlay_18/Image`
  (`BaseM_ChromaKeySimple`, Collapsed);
- 1 video `WB_Boot Root/AA_logo` (`MP_Logo_Video_Mat`, Collapsed).

## Residual gaps (quantified)

### 1. Non-texture brushes have no renderer (materials, sprites, video)

`draw_brush()` classifies and counts, then drops:

- **Material / MaterialInstanceConstant** - 10 runtime draws (8 assets, 5 unique
  material resources): `/CommonUI/M_UI_HoldProgress`,
  `/CommonUI/M_UI_VirtualPointer`,
  `/Game/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnFireField`,
  `/Game/Bacchus/Art/Shared/BaseMaterial/BaseM_T2DArrayAnimation`,
  `/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey`. Direct widget owners:
  `WBP_VirtualPointer` (2), `WB_Boot` (1, opacity 0),
  `WB_CardBurnFX` (1), `WB_LanguageSelect` (1), `WB_MainGame_RunSkill` (1,
  Collapsed), `WB_PlayerAnimation` (2). Embedded expansion adds
  `WB_Choise` (2 draws), `WB_ChoiseHandItem_Right` (1) and
  `WB_MainGame_BeforeStart_V2` (1), and propagates `BaseM_T2DArrayAnimation`
  into those assets. Two Class-default Material refs are also never consumed
  (see gap 6).
- **PaperSprite** - 7 runtime draws (4 assets, 1 shared sprite resource):
  `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite`.
  Direct widget owners `WB_GameMenu Root/PanelOverlay/Content/GlassIcon` (1)
  and `WB_GameOver_Gauge Overlay_3/Overlay_Icon/Icon` +
  `.../Icon_Outline` (2); embedded expansion adds the same two gauge icons to
  `WB_GameOver` (2) and `WB_DifficultySelect` (2).
- **Video** - 1 runtime draw: `WB_Title Root/Movie` with `/Movie/` material
  `M_EventScript` (1 of 2 direct video-classified brushes; `WB_Boot
  Root/AA_logo` `MP_Logo_Video_Mat` is Collapsed and not counted).
- **Native non-brush effects/inputs** referenced by layouts are also outside
  the widget renderer: 5 `MediaPlayer` refs (`MP_Boot_Fam`, `MP_Logo`,
  `MP_MainGame_Runskill`, `MP_EventScript`; `MP_Boot_Fam` in both `WB_Boot` and
  `WB_LanguageSelect`), 4 `FileMediaSource` refs (`T_PRERENDER_OP_EN/JP/SC`,
  `T_FAM_STANDBY_A_TYPEC_07`), 1 Niagara system (`WB_CardBurnFX
  Overlay_0/BurnFX.NiagaraSystem` -> `NS_CardBurnFX`), and 6 other data-asset
  ref classes (`BCS_DrinkDataAsset` 4, `BCS_SkillItemDataAsset` 3,
  `BCS_StaffRollDataAsset` 1, `BCS_TipsDataAsset` 1, `CBS_ScriptAsset` 1,
  `None` 4).
- **Slate sound cues**: 61 `SlateSound` occurrences (5 unique SoundWave
  resources: `ClickButton`, `FocusButton`, `CancelSelected`, `SwitchTab`,
  `DoorBell`) on button styles/class defaults; the UI renderer emits no audio.

### 2. BackgroundBlur - 10 widgets in 10 assets replaced by a flat tint

`WidgetKind::BackgroundBlur` in `real_screen_renderer.cpp` draws a flat black
quad with `alpha = clamp(blur_strength / 40, 0, 0.5)` and never blurs the
framebuffer.

| Asset | Widget | `BlurStrength` | Effective tint alpha |
| --- | --- | --- | --- |
| `WB_ComicEvent` | `CanvasPanel_0/KeyLevelBackdrop/KeyLevelBlur` | 3.0 | 0.075 |
| `WB_Credits` | `Root/PanelOverlay/Blur` | 3.0 | 0.075 |
| `WB_DifficultySelect` | `Root/PanelOverlay/Blur` | 3.0 | 0.075 |
| `WB_GameMenu` | `Root/PanelOverlay/BackgroundBlur` | 3.0 | 0.075 |
| `WB_MainGame_RunSkill` | `Overlay_18/BackgroundBlur_27` | (absent) | 0.0 (nothing drawn) |
| `WB_Setting` | `Root/PanelOverlay/BackgroundBlur_106` | 3.0 | 0.075 |
| `WB_SoulResult` | `Root/PanelOverlay/BackgroundBlur` | 3.0 | 0.075 |
| `WB_SoulTrickResult` | `Root/PanelOverlay/BackgroundBlur` | 3.0 | 0.075 |
| `WB_TipsList` | `Root/PanelOverlay/BackgroundBlur` | 3.0 | 0.075 |
| `WB_TrickList` | `Root/PanelOverlay/BackgroundBlur` | 3.0 | 0.075 |

9 of 10 widgets author `BlurStrength = 3.0`; `WB_MainGame_RunSkill` omits it,
so the renderer's default 0 draws nothing. `real_screen_renderer.cpp` also
never applies blur tint color in the flat stand-in.

### 3. Slider and ProgressBar WidgetStyle handling

**Slider (2 widgets, 2 assets)** - `WidgetKind::Slider` always draws a flat
horizontal bar quad plus a solid handle quad from `SliderBarColor` /
`SliderHandleColor`; it never parses `WidgetStyle` bar/thumb brushes, corner
radii, or the Orientation property. Both shipped sliders author RoundedBox
thumb styles with no Texture2D resources, so no bitmap is currently missed,
but the styled rounded thumb/bar geometry is.

| Asset | Widget | Orientation | Value | BarThickness | Style brushes | Colors |
| --- | --- | --- | --- | --- | --- | --- |
| `WB_Credits` | `Root/PanelOverlay/Content/Body/ScrollColumn/ScrollBar` | `Orient_Vertical` | 1.0 | 4.0 | Normal/Hovered/Disabled `ThumbImage` RoundedBox; Disabled `BarImage` null | bar `B3B3B3` (0.45,0.45,0.45), handle `00F4B3` (0,0.9,0.45) |
| `WB_Setting_VolumeRow` | `SizeBox_Root/Overlay_Root/HBox/Slider` | `Orient_Horizontal` | (default) | 8.0 | Normal/Hovered/Disabled `ThumbImage` RoundedBox; Disabled `BarImage` null | bar `B3B3B3`, handle `00F4B3` |

`WB_Credits` is authored vertical, but the current renderer computes the bar
along `rect.w` (horizontal) for every Slider; this is a concrete per-screen
geometry difference (the vertical credits scrollbar shape is wrong in
addition to the flat style).

**ProgressBar (2 widgets, 2 assets)** - both shipped bars author real
`WidgetStyle.BackgroundImage` (`EXPbar_Negative`) and `FillImage`
(`EXPbar_Positive`) Texture2D brushes that resolve through the index, and
`WidgetKind::ProgressBar` consumes them via the parsed `brush` /
`brush_hovered` fields (plus `FillColorAndOpacity`). Both are real-texture
renders; the flat fallback only triggers for bars without authored brushes, of
which there are none in the 101 layouts.

| Asset | Widget | BackgroundImage | FillImage | Percent | FillColorAndOpacity |
| --- | --- | --- | --- | --- | --- |
| `WB_GameMenu` | `Root/PanelOverlay/Content/XPBarBox/XPBarOverlay/XPBar` | `EXPbar_Negative` | `EXPbar_Positive` | 0.5 | (none) |
| `WB_GameOver_Gauge` | `Overlay_3/SizeBox_0/Overlay_Gauge/ProgressBar` | `EXPbar_Negative` | `EXPbar_Positive` | (default) | `00BCFF` (0,0.5,1) |

### 4. Missing glyphs / placeholder-font paths

**Static code isolation (real path).** The audit scans 7 sources on the
`dg_ui_real_demo -> RealScreenRenderer -> FontAtlasRuntime` path
(`src/ui/real/real_screen_renderer.{cpp,h}`,
`font_atlas_runtime.{cpp,h}`, `font_atlas_manifest.{cpp,h}`,
`src/ui/demo/real_screen_demo.cpp`) for 9 forbidden legacy tokens:
`bitmap_fallback_font`, `BitmapFallbackFont`, `system_fonts`,
`SystemFontSet`, `discover_system_fonts`, `ui_screen_renderer.h`,
`UiScreenRenderer`, `ui/text_renderer.h`, `TextRenderer`. Result: **0 hits**,
`real_path_is_isolated_from_legacy_glyph_paths: true`. The legacy modules still
exist in the repository for legacy/demo paths
(`src/ui/bitmap_fallback_font.{cpp,h}`, `src/ui/text_renderer.{cpp,h}`,
`src/ui/system_fonts.{cpp,h}`, `src/ui/runtime/ui_screen_renderer.{cpp,h}`)
and are hashed in the audit `static.code_isolation`, but the real-assets
render path never references them. Runtime confirms: `placeholders = 0`,
`unresolved = 0`, `upload_failures = 0`, `glyph_page_failures = 0`,
`glyph_quads_skipped = 0`; all 1959 + 179 glyph quads come from atlas pages,
never a 5x7 bitmap fallback.

**Runtime missing glyphs (7, all Replacement, one asset).**
`WB_Common_OperateGuide` is the only asset with missing glyphs: 7
`Replacement` glyphs, 0 `MissingBox`, 26 primary glyph quads, 5 text blocks,
font stacks `main` and `promptfont`, frame FNV-1a64
`0x873D64F63827569D`, and 1 UMG default text skipped. Re-running the demo for
this asset across `--lang en|ja|zh-Hans|ko` (960x540) produced identical
counts each time: glyph 26, missing 7, replacement 7, missing_box 0, skip 1,
stacks `main,promptfont`, FNV `0x873D64F63827569D`.

Root cause (confirmed from layout JSON + `src/ui/runtime/ui_extracted.cpp`
promoted-text binding, lines ~827-910):

- `WB_Common_OperateGuide` embeds `WB_Common_OperateGuideItem` three times and
  sets promoted `In Text` on two instances:
  `HorizontalBox_0/WB_Common_OperateGuideItem_1` = `決定 / 引く` (key
  `C5B84CFB42B4F371E65F2D95ACBBA8A2`, history_type Base, not localized) and
  `..._2` = `ポーズ` (key `D03B96B046FC53AB05A9EB82B2AB1709`). The template
  `WB_Common_OperateGuideItem` has text nodes
  `HorizontalBox_22/GlyphText` (`BCS_ButtonGuideGlyph`, class-default
  `TextBlockDefaultValue`, promptfont controller-glyph face) and
  `HorizontalBox_22/TextBlock_54` (design-time literal `Select`, key
  `816BFCA34C1681456E071C847E104CA3`).
- Expansion computes the match stem from the promoted property name (`In
  Text` -> `in` after trimming `text`/punctuation) and looks for an inner
  TextBlock whose name contains `in`; neither `GlyphText` nor `TextBlock_54`
  matches. `text_target` remains the initial first-text-without-own-text pick,
  which is `GlyphText`. The promoted Japanese literal is copied onto
  `GlyphText` (the BCS glyph widget) and shaped with `promptfont`, which has no
  CJK coverage; the 7 CJK codepoints (U+304F, U+30BA, U+30DD, U+30FC, U+5B9A,
  U+5F15, U+6C7A = 12367, 12474, 12509, 12540, 23450, 24341, 27770) each
  become a Replacement glyph.
- The real label `TextBlock_54` keeps its design-time `"Select"` literal, and
  `GlyphText` never receives its native Action glyph (it is a UMG placeholder
  node). The `main` stack covers all 7 codepoints at tier 112 across 5 faces
  (`shippori_antique_b1_regular`, `mi_sans_demibold`, `mi_sans_tc_demibold`,
  `min_sans_semibold`, `noto_serif_sc_black`); `promptfont` covers 0 of them.
- Fix direction: bind `In Text` to the item's visible label node
  (`TextBlock_54`) rather than the glyph placeholder (or add an explicit
  parameter-to-node mapping for embedded templates), and leave
  `BCS_ButtonGuideGlyph` for native Action-glyph population (not FText). That
  removes the 7 Replacement glyphs and draws the intended Japanese labels.

### 5. Design-time literals and UMG placeholders

- 102 literal nodes (92 widget + 10 promoted) remain in the layouts as
  authored/design-time values: 28 authored literals, 2 format templates,
  40 numeric defaults, 32 sentinels. They render in the standalone demo unless
  the flow/state layer overrides or hides them; they are not placeholders
  invented by the renderer, but each is a residual "standalone frame vs live
  game" difference to verify per screen (per-screen literal counts in the table
  below; e.g. `game_menu` 28, `result` 23, `bar_drink` 13, `search_mode` 13,
  `main_hud` 12, `common_ui` 11, `settings` 10, `game_over` 9,
  `choice` 8, `title` 6, `ending` 3, `tips` 2, `comic`/`boot` 0 per-screen
  widget nodes; promoted literals add 10 more assets).
- 15 UMG `TextBlockDefaultValue` nodes are skipped by the renderer (the
  renderer returns before text drawing when `node.text.key ==
  "TextBlockDefaultValue"`), 18 runtime skips across 15 assets:
  `WB_Common_OperateGuide` 1, `WB_Common_OperateGuideItem` 1, `WB_Credits` 1,
  `WB_DifficultyCard` 2, `WB_DifficultySelect` 3, `WB_GameMenu` 1,
  `WB_GameMenu_OpenButton` 1, `WB_MainGame` 1, `WB_MainGame_BeforeStart_V2` 1,
  `WB_MainGame_HandCheck` 1, `WB_MainGame_StatusCheck` 1, `WB_Setting` 1,
  `WB_SoulTrickResult` 1, `WB_TipsList` 1, `WB_TrickList` 1. Twelve of the 15
  static nodes are `BCS_ButtonGuideGlyph` widgets awaiting native controller
  glyph assignment; the other 3 are design-time defaults in
  `WB_DifficultyCard` (2) and `WB_MainGame_CurrentFamRule` (1). In the live
  game these nodes need native/flow population; standalone frames show them
  empty by design (not replacement glyphs / not 5x7).

### 6. Class-default resources not consumed and class-default size overrides

- 60 class-default asset references exist (`defaults` CDO of the widget
  classes): 10 `Button Style` Texture2D refs are consumed through
  `class_default_button_brushes()`; the other **50** are not read by the
  current UI sources (`Texture2D` 47, `Material` 2, `Texture2DArray` 1).
  - 2 Materials on `WB_MainGame_BeforeStart_V2`: `DiscardBurnBakeMaterial`
    (`M_BurnPBake`) and `DiscardBurnMaterial` (`M_SkillCardBurn`), both for
    the card-burn effect.
  - 30 numbered texture refs across 2 assets: `WB_GlassLabel`
    `DigitTextures{0..9}` + `DigitFocusTextures{0..9}` (20) and
    `WB_MainGame_DrinkResult_Number` `NumberTextures[0..9]` (10), all
    Texture2D; plus `WB_PlayerAnimation` `Texture2DArray` =
    `T2DArray_Player_Cheer`. `StyleOverride.*` (12 refs on 4 classes) duplicates
    the template's own `Button Style` images; `Texture`/heading frame textures
    (`WB_ComicEvent`, `WB_Common_Frame`) and `BandBrush` (`WB_OverkillBonus`)
    are additional CDO-driven render resources.
  - 57 class-default Texture2D refs resolve in the texture index (0
    unresolved).
- **Class-default size override leak**: 25 embedded instances across 11 assets
  (`WB_Choise`, `WB_ItemGet`, `WB_LanguageSelect`, `WB_LevelUpOk`,
  `WB_MainGame_BeforeStart_V2`, `WB_MainGame_StatusCheck`, `WB_Setting`,
  `WB_Setting_Confirm`, `WB_SoulResult`, `WB_SoulTrickHelpDialog`,
  `WB_SoulTrickResult`) inherit the template root SizeBox's design-time size
  instead of the template class's `In Width/Height Override` defaults, because
  `ui_extracted.cpp` reads `In Width/Height Override` only from the outer
  instance and never applies the template's class defaults. Example:
  `WB_UINavButton_Text` template root `SizeBox_0` is 488.4855x200 in the widget
  tree, while its class defaults are 380x66; `WB_TutorialDialogButton` is
  470x82 vs class defaults 469.5x81.5. Full instance list is in
  `residual_gaps.class_default_size_override_not_applied.instances`.

### 7. Empty widget document and zero-quad assets

- **`WB_OverkillBonus`** (1 of 101) is the only empty widget document:
  class hierarchy `WB_OverkillBonus_C -> BCS_OverkillBonusWidget -> UserWidget
  -> Widget -> Visual -> Object`, 0 widgets, CDO defaults containing
  `BandBrush` (Texture2D `Bacchus_GUI_01_DialogueBASE-02_Fam_Obi`, 430x34),
  `BandPosition` (36, 290), `BandSize` (430, 34), `TextFont` (`Font_Heading`,
  size 20); asset refs list `BandBrush.ResourceObject` and
  `TextFont.FontObject`; `bHasScriptImplementedPaint=false`,
  `bHasScriptImplementedTick=false`. The demo fails to instantiate it
  (`widget document has no widgets`), so no frame exists. Reconstructing it
  needs native widget painting logic (not present in layout JSON) or a
  decision by the owner; it is the only missing frame and sits in `main_hud`.
- **20 assets emit zero quads** in standalone rendering:
  - 1 with zero visible nodes: `WB_MainGame_Rope` (root `CanvasPanel_16` is
    authored `Collapsed`, so 0 nodes are visited/drawn; the layout has 4
    widgets, 1 Image `Overlay_28/Rope` + 1 Button). Whether native flow toggles
    visibility is not proven from layout JSON; mark as flow/native gap.
  - 19 drawn-but-zero-quad assets: materials/video-only visible content
    (`WBP_VirtualPointer`, `WB_CardBurnFX`, `WB_PlayerAnimation`), plus
    container/helper widgets whose visible content has no renderable brush or
    awaits native/flow population (`WB_ApproachMessage`, `WB_ChoiseSimple`,
    `WB_GameMenu_QuitDialogue`, `WB_GlassLabel`, `WB_InteractInputButton`,
    `WB_MainGame_BeforeStart`, `WB_MainGame_DialogueText`,
    `WB_MainGame_DrinkResult`, `WB_MainGame_SelectGlassGuide`,
    `WB_MainGame_SkillCard`, `WB_MainGame_SkillCard_Draw`, `WB_PaperFlipbook`,
    `WB_SearchMode`, `WB_SharedDialogue`, `WB_ShowImageCommand`,
    `WB_UINavButton_NoImage`). These are not necessarily bugs (some are
    native-driven), but they produce no pixels in standalone demo frames and
    need per-widget flow/native verification for live screens.

## Per-screen residual gap table (17 screen groups)

Asset counts are `total (primary + embedded-only)`: every layout belongs
primarily to one screen group; embedded templates referenced by a layout in
another screen appear as embedded-only in that screen too. `Rendered` counts
runtime frames present in `allframes`. `Non-tex direct/exp-visible` counts
static direct / expanded-visible material+sprite+video brush occurrences.
`Runtime M/S/V` counts runtime material/sprite/video brush draws (all skipped
by `draw_brush`). `Zero-quad` counts assets with no texture/solid/glyph quads
in standalone rendering. `UMG skip` is the group's static
`umg_default_nodes` count, `Literals` is widget literal nodes only, and
`Text nodes + promoted` adds promoted FText occurrences.

**Embedded rows double-count by design.** A screen group aggregates its
primary + embedded-only asset rows, so summing the 17 rows exceeds the unique
layout/frame totals:

| Metric | Sum of screen rows | Unique / global |
| --- | --- | --- |
| Assets | 133 | 101 |
| Widgets | 1414 | 1028 |
| Text nodes / promoted occurrences | 205 / 103 | 150 / 72 |
| Class-default other refs | 89 | 50 |
| Size-override instances | 42 | 25 |
| UMG skip nodes | 17 | 15 |
| Widget literals | 138 | 92 (102 incl. 10 promoted) |
| Blur / Slider / ProgressBar widgets | 13 / 3 / 3 | 10 / 2 / 2 |
| Rendered frames | 132 | 100 (one asset missing frame) |
| Runtime material / sprite / video draws | 13 / 11 / 1 | 10 / 7 / 1 |
| Zero-quad assets | 23 | 20 |

Runtime columns in a screen row are the sum of the standalone frames for that
row's assets; an embedded template's frame therefore contributes to both its
primary screen and the screens that embed it. Missing glyphs (7) appear only
in `common_ui` (`WB_Common_OperateGuide`, not embedded elsewhere), so that
column is unaffected. The asset-level `screens` mapping in
`analysis/ui/runtime/agent40_asset_audit.json` (and `static.assets[*].screens`)
gives each asset's primary and embedding screens.

| Screen | Assets (primary+embedded) | Rendered | Widgets | Text nodes + promoted | Non-tex direct/exp-visible | Blur | Slider | ProgBar | Class-default other refs | Size ov | UMG skip | Literals | Runtime M/S/V | Missing glyphs | Zero-quad | Empty doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bar_drink | 10 (4+6) | 10 | 131 | 13+0 | 0/3 | 0 | 0 | 0 | 13 | 9 | 0 | 13 | 3/0/0 | 0 | 2 | - |
| boot | 2 (2+0) | 2 | 17 | 2+1 | 3/2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 2/0/0 | 0 | 0 | - |
| choice | 4 (4+0) | 4 | 73 | 8+0 | 0/3 | 0 | 0 | 0 | 3 | 9 | 0 | 8 | 3/0/0 | 0 | 1 | - |
| comic | 1 (1+0) | 1 | 20 | 0+1 | 0/0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0/0/0 | 0 | 0 | - |
| common_ui | 23 (23+0) | 23 | 119 | 18+2 | 2/1 | 0 | 0 | 0 | 7 | 0 | 1 | 11 | 1/0/0 | 7 | 6 | - |
| ending | 2 (2+0) | 2 | 18 | 3+2 | 0/0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 0/0/0 | 0 | 0 | - |
| engine_common | 1 (1+0) | 1 | 3 | 0+0 | 2/2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2/0/0 | 0 | 1 | - |
| fx_misc | 2 (2+0) | 2 | 8 | 0+0 | 1/1 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 1/0/0 | 0 | 2 | - |
| game_menu | 15 (7+8) | 15 | 215 | 44+32 | 1/1 | 3 | 1 | 1 | 6 | 4 | 4 | 28 | 0/1/0 | 0 | 1 | - |
| game_over | 4 (4+0) | 4 | 38 | 10+0 | 2/4 | 0 | 0 | 1 | 0 | 1 | 0 | 9 | 0/4/0 | 0 | 0 | - |
| main_hud | 30 (24+6) | 29 | 265 | 23+6 | 1/1 | 1 | 0 | 0 | 23 | 6 | 3 | 12 | 1/0/0 | 0 | 7 | WB_OverkillBonus |
| misc | 0 (0+0) | 0 | 0 | 0+0 | 0/0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0 | 0 | 0 | - |
| result | 14 (6+8) | 14 | 170 | 29+7 | 2/4 | 2 | 0 | 1 | 10 | 4 | 1 | 23 | 0/4/0 | 0 | 1 | - |
| search_mode | 10 (6+4) | 10 | 123 | 19+6 | 0/0 | 2 | 0 | 0 | 0 | 4 | 2 | 13 | 0/0/0 | 0 | 2 | - |
| settings | 8 (8+0) | 8 | 89 | 13+24 | 0/0 | 1 | 1 | 0 | 6 | 4 | 1 | 10 | 0/0/0 | 0 | 0 | - |
| tips | 2 (2+0) | 2 | 19 | 4+4 | 0/0 | 1 | 0 | 0 | 0 | 0 | 1 | 2 | 0/0/0 | 0 | 0 | - |
| title | 5 (5+0) | 5 | 106 | 19+18 | 1/3 | 2 | 1 | 0 | 0 | 0 | 4 | 6 | 0/2/1 | 0 | 0 | - |

Per-screen runtime residual assets:

| Screen | Zero-quad assets (runtime) |
| --- | --- |
| bar_drink | `WB_ChoiseSimple`, `WB_MainGame_DrinkResult` |
| choice | `WB_ChoiseSimple` |
| common_ui | `WB_ApproachMessage`, `WB_PaperFlipbook`, `WB_PlayerAnimation`, `WB_SharedDialogue`, `WB_ShowImageCommand`, `WB_UINavButton_NoImage` |
| engine_common | `WBP_VirtualPointer` |
| fx_misc | `WB_CardBurnFX`, `WB_GlassLabel` |
| game_menu | `WB_GameMenu_QuitDialogue` |
| main_hud | `WB_MainGame_BeforeStart`, `WB_MainGame_DialogueText`, `WB_MainGame_Rope`, `WB_MainGame_SelectGlassGuide`, `WB_MainGame_SkillCard`, `WB_MainGame_SkillCard_Draw`, `WB_GlassLabel` |
| result | `WB_MainGame_DrinkResult` |
| search_mode | `WB_InteractInputButton`, `WB_SearchMode` |

Non-texture runtime draws by screen (asset attribution):

| Screen | Material draws | Sprite draws | Video draws | Missing glyphs | UMG default skips |
| --- | --- | --- | --- | --- | --- |
| bar_drink | 3: `WB_Choise`, `WB_ChoiseHandItem_Right` | - | - | - | - |
| boot | 2: `WB_Boot`, `WB_LanguageSelect` | - | - | - | - |
| choice | 3: `WB_Choise`, `WB_ChoiseHandItem_Right` | - | - | - | - |
| common_ui | 1: `WB_PlayerAnimation` | - | - | 7: `WB_Common_OperateGuide` | 2: `WB_Common_OperateGuide`, `WB_Common_OperateGuideItem` |
| engine_common | 2: `WBP_VirtualPointer` | - | - | - | - |
| fx_misc | 1: `WB_CardBurnFX` | - | - | - | - |
| game_menu | - | 1: `WB_GameMenu` | - | - | 4: `WB_GameMenu`, `WB_GameMenu_OpenButton`, `WB_TrickList`, `WB_Setting` |
| game_over | - | 4: `WB_GameOver`, `WB_GameOver_Gauge` | - | - | - |
| main_hud | 1: `WB_MainGame_BeforeStart_V2` | - | - | - | 4: `WB_MainGame`, `WB_MainGame_BeforeStart_V2`, `WB_MainGame_HandCheck`, `WB_MainGame_StatusCheck` |
| result | - | 4: `WB_GameOver`, `WB_GameOver_Gauge` | - | - | 1: `WB_SoulTrickResult` |
| search_mode | - | - | - | - | 1: `WB_SoulTrickResult` |
| settings | - | - | - | - | 1: `WB_Setting` |
| tips | - | - | - | - | 1: `WB_TipsList` |
| title | - | 2: `WB_DifficultySelect` | 1: `WB_Title` | - | 6: `WB_Credits`, `WB_DifficultyCard`, `WB_DifficultySelect` |

Asset-level screen notes (all mappings below are generated from the screen
groups' primary + embedded-only asset lists and the asset rows of
`analysis/ui/runtime/agent40_asset_audit.json`):

- **bar_drink** (4 primary + 6 embedded-only): widget literals 13 (`WB_Choise`
  6, `WB_MainGame_Board_Score` 3, `WB_MainGame_Board_Drink` 2,
  `WB_ChoiseHandItem_Right` 1, `WB_ChoiseSimpleButton` 1); class-default
  other refs 13 (`WB_ChoiseSimpleButton` 3 `StyleOverride`, `WB_MainGame_DrinkResult_Number`
  10 `NumberTextures`); 3 material draws from `WB_Choise` +
  `WB_ChoiseHandItem_Right` frames; zero-quad `WB_ChoiseSimple`,
  `WB_MainGame_DrinkResult`; 9 size overrides; no blur/slider/progress bar.
- **boot**: no blur/slider/progress bar/UMG skips/literals; 2 direct
  non-texture occurrences in `WB_Boot` (material `MI_Boot_Fam_ChromaKey` at
  opacity 0, Collapsed video `MP_Logo_Video_Mat` at `Root/AA_logo`) and 1 in
  `WB_LanguageSelect` (material `MI_Boot_Fam_ChromaKey`); runtime 2 material
  draws (`WB_Boot`, `WB_LanguageSelect`), video gated off.
- **choice**: no blur/slider/progress bar/UMG skips; widget literals 8
  (`WB_Choise` 6, `WB_ChoiseHandItem_Right` 1, `WB_ChoiseSimpleButton` 1);
  class-default refs 3 (`WB_ChoiseSimpleButton` `StyleOverride`); 3 material
  draws from `WB_Choise` + `WB_ChoiseHandItem_Right`; zero-quad
  `WB_ChoiseSimple`; 9 size overrides.
- **comic**: 1 BackgroundBlur `WB_ComicEvent
  CanvasPanel_0/KeyLevelBackdrop/KeyLevelBlur` (strength 3.0); 1 class-default
  other ref (`WB_ComicEvent.Text`); 1 promoted literal (`PreviewDialogueText`
  `WWWWWWWWWWW\r\nWWWW`), 0 widget literals.
- **common_ui** (23 primary): the only missing-glyph asset
  `WB_Common_OperateGuide` (7 Replacement glyphs); static UMG node 1
  (`WB_Common_OperateGuideItem GlyphText`), runtime default skips 2
  (`WB_Common_OperateGuide`, `WB_Common_OperateGuideItem`); widget literals 11
  across `WB_Coin` 2, `WB_CommonDialogue` 2, `WB_TutorialDialog` 2,
  `WB_CommonButton` 1, `WB_Common_OperateGuideItem` 1, `WB_Common_SkipButton` 1,
  `WB_MessageBlackBelt` 1, `WB_UINavButton_Text` 1 (plus 2 promoted literals on
  `WB_Common_OperateGuide`); class-default refs 7 (`WB_Common_Frame` 2,
  `WB_PlayerAnimation` 1, `WB_TutorialDialog` 1,
  `WB_TutorialDialogButton` 3 `StyleOverride`); 1 material draw
  (`WB_PlayerAnimation`); zero-quad `WB_ApproachMessage`, `WB_PaperFlipbook`,
  `WB_PlayerAnimation`, `WB_SharedDialogue`, `WB_ShowImageCommand`,
  `WB_UINavButton_NoImage`.
- **ending**: widget literals 3 + promoted 2 on `WB_Ending` and
  `WB_Ending_Kari`; no other residual gaps.
- **engine_common**: `WBP_VirtualPointer` only - 2 material draws (M_UI_HoldProgress,
  M_UI_VirtualPointer), zero-quad (material brushes draw no quad).
- **fx_misc**: `WB_CardBurnFX` (1 material draw `M_UI_BurnFireField`, 1 Niagara
  `NS_CardBurnFX`, zero-quad) and `WB_GlassLabel` (20 class-default digit
  textures `DigitTextures`/`DigitFocusTextures`, zero-quad).
- **game_menu** (7 primary + 8 embedded-only): 3 BackgroundBlurs
  (`WB_GameMenu`, `WB_TrickList`, embedded `WB_Setting`); 1 Slider (embedded
  `WB_Setting_VolumeRow`, horizontal); 1 ProgressBar `WB_GameMenu XPBar`;
  UMG static 4 (`WB_GameMenu`, `WB_GameMenu_OpenButton`, `WB_TrickList`,
  `WB_Setting`), runtime skips 4; widget literals 28 (`WB_GameMenu` 15,
  `WB_Setting_VolumeRow` 4, `WB_TrickList_RankPanel` 3, `WB_Setting_OptionRow`
  3, `WB_Setting_ChoiceButton` 1, `WB_Setting_ChoiceButtonLang` 1,
  `WB_Setting_TabButton` 1) + 32 promoted; class-default refs 6
  (`WB_Setting_ChoiceButtonLang` 3, `WB_Setting_OptionRow` 3); 1 sprite draw
  (`WB_GameMenu` glass icon); zero-quad `WB_GameMenu_QuitDialogue`.
- **game_over**: 1 ProgressBar `WB_GameOver_Gauge Overlay_3/SizeBox_0/Overlay_Gauge/ProgressBar`;
  widget literals 9 (`WB_GameOver_Gauge` 6, `WB_GameOver_StatusUp` 3);
  2 direct sprite occurrences on `WB_GameOver_Gauge` (`Icon`, `Icon_Outline`);
  runtime 4 sprite draws across `WB_GameOver` + `WB_GameOver_Gauge`; 1 size
  override.
- **main_hud** (24 primary + 6 embedded-only): the only missing frame
  `WB_OverkillBonus`; 1 BackgroundBlur `WB_MainGame_RunSkill
  Overlay_18/BackgroundBlur_27` with no `BlurStrength` (draws nothing);
  widget literals 12 (`WB_MainGame_DialogueText` 3, `WB_MainGame_Board_Score`
  3, `WB_MainGame_BeforeStart_V2` 2, `WB_MainGame_SelectSkillItem` 2,
  `WB_MainGame_CurrentFamRule` 1, `WB_MainGame_DrinkDeckBonus` 1,
  `WB_MainGame_RountTurnCount` 1) + 6 promoted; class-default refs 23
  (`WB_GlassLabel` 20, `WB_MainGame_BeforeStart_V2` 2 materials,
  `WB_OverkillBonus` 1 `BandBrush`); static UMG 3 (`WB_MainGame_CurrentFamRule`,
  `WB_MainGame_HandCheck`, `WB_MainGame_StatusCheck`), runtime skips 4 (adds
  `WB_MainGame`; `WB_MainGame_BeforeStart_V2` expands to 1 skip); 1 material
  draw `WB_MainGame_BeforeStart_V2` (`BaseM_T2DArrayAnimation`); 7 zero-quad
  assets (see table) including the only zero-drawn `WB_MainGame_Rope` (root
  `CanvasPanel_16` is Collapsed); 6 size overrides.
- **misc**: empty screen group (0 assets).
- **result** (6 primary + 8 embedded-only): 2 BackgroundBlurs
  (`WB_SoulResult`, `WB_SoulTrickResult`); 1 ProgressBar (embedded
  `WB_GameOver_Gauge`); runtime 4 sprite draws from `WB_GameOver` +
  `WB_GameOver_Gauge` frames; widget literals 23 (`WB_SoulResult` 8,
  `WB_GameOver_Gauge` 6, `WB_GameOver_StatusUp` 3, `WB_Ending` 3,
  `WB_RewardAcceptDialogue` 3, `WB_Ending_Kari` 2) + 7 promoted; class-default
  refs 10 (`WB_MainGame_DrinkResult_Number` `NumberTextures`); runtime UMG skip
  1 (`WB_SoulTrickResult`); zero-quad `WB_MainGame_DrinkResult`; 4 size
  overrides.
- **search_mode** (6 primary + 4 embedded-only): 2 BackgroundBlurs (embedded
  `WB_SoulResult`, `WB_SoulTrickResult`); widget literals 13 (`WB_SoulResult`
  8, `WB_RewardAcceptDialogue` 3, `WB_SearchLevelRoundBanner` 2) + 6 promoted;
  static UMG 2 (`WB_InteractInputButton`, embedded `WB_SoulTrickResult`),
  runtime skips 1 per frame (`WB_SoulTrickResult`); zero-quad
  `WB_InteractInputButton`, `WB_SearchMode`; 4 size overrides; no non-texture
  brush draws.
- **settings** (8 primary): 1 BackgroundBlur `WB_Setting
  Root/PanelOverlay/BackgroundBlur_106`; 1 Slider `WB_Setting_VolumeRow`
  (horizontal, BarThickness 8); 0 ProgressBar; widget literals 10
  (`WB_Setting_VolumeRow` 4, `WB_Setting_OptionRow` 3, `WB_Setting_ChoiceButton`
  1, `WB_Setting_ChoiceButtonLang` 1, `WB_Setting_TabButton` 1) + 24 promoted;
  class-default refs 6 (`WB_Setting_ChoiceButtonLang` 3,
  `WB_Setting_OptionRow` 3); runtime UMG skip 1 (`WB_Setting`); 4 size
  overrides.
- **tips** (2 primary): 1 BackgroundBlur `WB_TipsList
  Root/PanelOverlay/BackgroundBlur`; widget literals 2 + 4 promoted
  (`WB_TipsList` 3 + `WB_TipsList_Entry` 1); runtime UMG skip 1
  (`WB_TipsList`).
- **title** (5 primary): 2 BackgroundBlurs (`WB_Credits
  Root/PanelOverlay/Blur`, `WB_DifficultySelect Root/PanelOverlay/Blur`);
  1 Slider `WB_Credits Root/PanelOverlay/Content/Body/ScrollColumn/ScrollBar`
  (vertical, BarThickness 4); widget literals 6 (`WB_DifficultySelect` 4,
  `WB_Credits` 2) + 18 promoted; static UMG 4 (`WB_DifficultyCard` 2,
  `WB_Credits` 1, `WB_DifficultySelect` 1), runtime skips 6 (`WB_Credits` 1,
  `WB_DifficultyCard` 2, `WB_DifficultySelect` 3 via embedded templates);
  2 sprite draws in `WB_DifficultySelect` (embedded `WB_GameOver_Gauge` icons)
  and 1 video draw `WB_Title` (`M_EventScript`).

## Handoff priorities for the owner (p18)

1. **Missing glyphs (highest signal, tiny fix):** 7 Replacement glyphs in
   `WB_Common_OperateGuide` only. Fix promoted `In Text` expansion for
   `WB_Common_OperateGuideItem` to target `HorizontalBox_22/TextBlock_54`
   (real label) instead of `HorizontalBox_22/GlyphText` (controller glyph
   slot), and keep `GlyphText` for native Action glyph population. Expected
   after fix: `text_missing_glyphs = 0`; `default_texts_skipped` drops by 1 for
   that asset (the `GlyphText` placeholder still skips); Japanese labels
   `決定 / 引く` and `ポーズ` draw from the `main` stack.
2. **Non-texture brushes (18 visible draws on 13 assets):** 10 material draws
   (5 unique material resources; includes `BaseM_T2DArrayAnimation` on 3
   chooser assets and `MI_Boot_Fam_ChromaKey` on 2 boot/language assets), 7
   sprite draws (single shared glass sprite `T_GLASS_A_TYPEA_LOOP_0001_Sprite`
   on 4 assets), 1 video draw (`WB_Title Root/Movie` -> `M_EventScript`).
   Decide with agent-59/owner whether to resolve sprite textures through the
   texture index, implement material/video hooks, or explicitly document them
   as native/video-pipeline pending. Also wire 5 `MediaPlayer` + 4
   `FileMediaSource` refs and 1 Niagara system.
3. **BackgroundBlur real blur (10 widgets / 10 assets):** currently a flat
   black quad at alpha 0.075 for the 9 widgets with `BlurStrength=3.0`;
   `WB_MainGame_RunSkill Overlay_18/BackgroundBlur_27` (no `BlurStrength`)
   draws nothing. Agent-59 owns Slider/BackgroundBlur in `src/ui/real/*`; this
   audit is the static/runtime baseline to compare against.
4. **Slider style/orientation (2 widgets):** `WB_Credits` is vertical
   (`Orient_Vertical`, BarThickness 4) yet drawn horizontally as a flat bar;
   `WB_Setting_VolumeRow` is horizontal (BarThickness 8); both author
   RoundedBox thumb styles and no Texture2D resources. Assign to the Slider
   workstream (agent-59) with this per-widget baseline.
5. **WB_OverkillBonus (1/101):** empty widget document (class hierarchy
   `BCS_OverkillBonusWidget`, CDO `BandBrush`/`TextFont`/`BandPosition`/
   `BandSize`, `bHasScriptImplementedPaint=false`). Needs native paint logic
   recovered or an explicit owner decision; currently the only missing frame
   and the only empty document.
6. **Class-default propagation/consumption:** 50 other class-default refs
   (2 materials, 30 numbered digit textures, `T2DArray_Player_Cheer`, 5
   `StyleOverride` classes, etc.) and 25 class-default size-override instances
   across 11 assets leak design-time root sizes. Fix class-default size
   inheritance in `ui_extracted.cpp` and decide which CDO render resources
   (card burn materials, digit arrays, `Text`/heading frame textures,
   `BandBrush`) need rendering for real screens.
7. **Design-time literals and UMG placeholders:** 102 literals (28 authored,
   2 format templates, 40 numeric defaults, 32 sentinels) render as-is in
   standalone frames and must be substituted/hidden by flow/state bindings;
   15 UMG placeholder nodes (18 runtime skips) await native/flow text
   population (12 `BCS_ButtonGuideGlyph` controller glyphs, 2
   `WB_DifficultyCard`, 1 `WB_MainGame_CurrentFamRule`).

## Scope limits / confidence

- Static layout numbers are deterministic from committed JSON and verified by
  `tests/ui/test_agent40_asset_audit.py`.
- Runtime numbers come from one standalone render per asset at 960x540 in
  `quad` backend with default (English) locale, plus a 4-locale recheck of
  `WB_Common_OperateGuide`. Per-screen frames are standalone root renders, not
  full flow-driven compositions; flow/state-driven visibility and text
  substitution are explicitly out of scope for this audit.
- The renderer source inspected is at owner checkpoint `ce45240`; sibling
  helpers (agent-59 Slider/BackgroundBlur, agent-7 flow, agent-29/49) may move
  these targets on their branches. Re-run the tool + tests after merging any
  renderer/runtime change; static fingerprint changes if layout inputs change,
  and the runtime fingerprint changes if frames are regenerated.
