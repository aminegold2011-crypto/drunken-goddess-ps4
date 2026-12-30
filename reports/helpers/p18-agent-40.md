# p18 - Renderer real-asset audit (helper agent-40)

## Summary

Helper delivery for task `p18` on branch `agent-40/help-p18`, based on owner
checkpoint `ce45240` (`p18 checkpoint: real UI renderer + flow animation module
build`). Per the owner's split ("renderer real-asset audit - scan all 101
layouts for remaining non-rendered brush classes (material/sprite/video/
BackgroundBlur) and any placeholder/fallback glyph paths; quantify per-screen
residual gaps"), this helper produced:

- `tools/ui/agent40_asset_audit.py` - deterministic stdlib-only audit tool that
  scans the 101 committed layout documents, resolves all Texture2D brushes
  against the committed texture index, predicts non-texture brush visibility
  through embedded templates, inventories BackgroundBlur / Slider / ProgressBar
  / class-default / text / placeholder paths, and rolls up runtime frames from
  `dg_ui_real_demo --json` with per-screen residual gaps.
- `analysis/ui/runtime/agent40_asset_audit.json` - committed audit evidence
  (schema `dg.ui-agent40-asset-audit/1`, generator version 2.0) covering the
  static scan of all 101 layouts and the runtime rollup of 100/101 rendered
  frames.
- `tests/ui/test_agent40_asset_audit.py` - 13 `unittest` cases checking static
  regeneration, runtime aggregate sums, per-screen rollups, code isolation and
  CLI determinism/`--check`.
- `docs/ui/p18_agent40_renderer_audit.md` - methodology, per-screen residual
  tables, asset-level gap listings and handoff priorities.

No owner files (`src/ui/real/*`, `src/ui/flow/ui_flow_runtime.*`,
`ui_flow_bindings.*`, `tools/ui/p18_capture_evidence.py`, `docs/ui/p18_*.md`,
`reports/tasks/p18.md`) or other agents' files were modified.

## Findings

All numbers below are confirmed by the committed audit JSON and the committed
unit tests (except where marked as a follow-up).

### Static baseline (101 layouts)

- 101 layouts in `analysis/ui/layouts/index.json`, 101 scanned; 100 have widget
  trees, 1 is empty (`WB_OverkillBonus`). 1028 widgets, 928 widget slots, 77
  animations, 58 distinct widget classes, 381 asset refs, 0 unresolved refs,
  0 issues.
- 217 brush occurrences = 193 widget-scope + 24 class-default. Widget scope:
  Texture2D 180, Material 8, MaterialInstanceConstant 2, PaperSprite 3. After
  the renderer's `/Movie/` path rule: texture 180, material 8, sprite 3,
  video 2 (`WB_Boot Root/AA_logo` `MP_Logo_Video_Mat` Collapsed and `WB_Title
  Root/Movie` `M_EventScript` Visible).
- All 204 Texture2D brush occurrences resolve through
  `analysis/ui/runtime/ui_texture_index.json` (91 index entries, 93/93 layout
  textures resolved: 62 exact, 10 inventory-fragment, 6 trailing-underscore,
  15 ui-art-to-art); 0 unresolved. 60 unique runtime texture paths used.
- 36 embedded template documents expanded 212 times across the layouts.
- Text: 150 widget text nodes + 72 promoted overrides = 222 occurrences; 105
  localized keys, all found in localization (0 missing); 15 UMG
  `TextBlockDefaultValue` placeholder nodes; 102 literal nodes (28 authored,
  2 format templates, 40 numeric defaults, 32 sentinels).

### Runtime baseline (100 frames)

- 100/101 assets rendered through `build/host/bin/Release/dg_ui_real_demo.exe`
  (960x540, `--backend quad`, frame schema `dg.ui-real-render/1`); frames stored
  externally in `C:\dgps4-a40\allframes` (100 asset JSONs + `_failures.json`,
  100 PNGs 207,436,300 bytes) and not committed. The committed audit JSON
  embeds the runtime rollup.
- Only failure: `WB_OverkillBonus` returns 1 with `widget document has no
  widgets`.
- Aggregate: visited 1405; texture quads 237; solid quads 59; glyph quads 1959;
  shadow glyph quads 179; text blocks 262; material/sprite/video brush
  counters 10/7/1 (counted then skipped by `draw_brush`, not drawn);
  placeholders 0; unresolved 0; upload failures 0; glyph page failures 0;
  glyph quads skipped 0; missing glyphs 7 (Replacement 7, MissingBox 0); UMG
  default texts skipped 18; fit-text shrinks 0; focus outlines 0; transformed
  nodes 101; transformed quads 372; rotated quads 33; texture paths 197; font
  stacks 91. Library: 247 lookups, 197 uploads, 108,416,456 uploaded bytes, 0
  misses/failures. Fonts: 118/118 atlas pages, 123,731,968 bytes, 0 failures.
  43 unique texture paths and 5 font stacks (`amarante_regular`, `heading`,
  `main`, `mi_sans_demibold`, `promptfont`).

### Residual gaps

1. **Non-texture brushes (18 visible runtime draws across 13 assets):**
   - Material/MaterialInstanceConstant: 8 direct occurrences in 6 assets, 16
     expanded, 10 visible-expected, 10 runtime draws in 8 assets
     (`WBP_VirtualPointer`, `WB_Boot`, `WB_CardBurnFX`, `WB_Choise`,
     `WB_ChoiseHandItem_Right`, `WB_LanguageSelect`,
     `WB_MainGame_BeforeStart_V2`, `WB_PlayerAnimation`; 5 unique material
     resources). 6 expanded occurrences are Collapsed (5
     `BaseM_T2DArrayAnimation` `Image_Reverse` duplicates + `WB_MainGame_RunSkill
     Overlay_18/Image`).
   - PaperSprite: 3 direct occurrences in 2 assets, 7 expanded visible, 7
     runtime draws in 4 assets (`WB_DifficultySelect`, `WB_GameMenu`,
     `WB_GameOver`, `WB_GameOver_Gauge`), all the single shared sprite
     `T_GLASS_A_TYPEA_LOOP_0001_Sprite`.
   - Video: 2 direct (`WB_Boot`, `WB_Title`), 2 expanded, 1 visible-expected
     (`WB_Title` `M_EventScript`), 1 runtime draw.
   - Rule-based static prediction of visible non-texture draws matched runtime
     on all 100 assets (`all_match=true`, `mismatches=[]`).
   - Also outside the widget renderer: 5 MediaPlayer refs, 4 FileMediaSource
     refs, 1 Niagara system (`NS_CardBurnFX` on `WB_CardBurnFX`), 6 other
     data-asset ref classes, and 61 SlateSound occurrences (5 unique SoundWave
     cues: ClickButton, FocusButton, CancelSelected, SwitchTab, DoorBell).
2. **BackgroundBlur (10 widgets in 10 assets):** rendered as a flat black quad
   with `alpha = clamp(blur_strength/40,0,0.5)`, no framebuffer blur.
   `WB_ComicEvent`, `WB_Credits`, `WB_DifficultySelect`, `WB_GameMenu`,
   `WB_Setting`, `WB_SoulResult`, `WB_SoulTrickResult`, `WB_TipsList`,
   `WB_TrickList` author `BlurStrength=3.0` (alpha 0.075);
   `WB_MainGame_RunSkill Overlay_18/BackgroundBlur_27` has no `BlurStrength`
   property and draws nothing.
3. **Slider (2) / ProgressBar (2):**
   - `WB_Credits Root/PanelOverlay/Content/Body/ScrollColumn/ScrollBar` is
     `Orient_Vertical` (Value 1.0, BarThickness 4, bar `B3B3B3`, handle
     `00F4B3`, RoundedBox thumb styles, no Texture2D resources);
     `WB_Setting_VolumeRow SizeBox_Root/Overlay_Root/HBox/Slider` is
     `Orient_Horizontal` (BarThickness 8, same colors, RoundedBox thumb styles).
     `WidgetKind::Slider` ignores `WidgetStyle` and orientation (always draws a
     flat horizontal bar + solid handle); `ui_extracted.cpp` parses only
     SliderBarColor/SliderHandleColor/Value, no Orientation field.
   - Both ProgressBars (`WB_GameMenu .../XPBarOverlay/XPBar`,
     `WB_GameOver_Gauge .../ProgressBar`) author real Texture2D
     `BackgroundImage=EXPbar_Negative` and `FillImage=EXPbar_Positive`; the
     renderer consumes them (`progress_bar_real_widget_style_count=2`), so both
     draw real EXPbar textures (`WB_GameOver_Gauge` also uses
     `FillColorAndOpacity=00BCFF`). No shipped ProgressBar uses the flat
     fallback.
4. **Missing glyphs / fallback paths:**
   - Static code isolation: 7 real-path sources scanned for 9 forbidden legacy
     tokens (`bitmap_fallback_font`, `BitmapFallbackFont`, `system_fonts`,
     `SystemFontSet`, `discover_system_fonts`, `ui_screen_renderer.h`,
     `UiScreenRenderer`, `ui/text_renderer.h`, `TextRenderer`) -> 0 hits,
     `real_path_is_isolated_from_legacy_glyph_paths=true`. Legacy modules
     (`bitmap_fallback_font.*`, `text_renderer.*`, `system_fonts.*`,
     `runtime/ui_screen_renderer.*`) still exist in the repo for other/legacy
     demo paths and are hashed in the audit, but are unreferenced by the real
     path.
   - Runtime: placeholders 0, unresolved 0, upload/page failures 0; 7 missing
     glyphs all `Replacement` (0 `MissingBox`) in one asset,
     `WB_Common_OperateGuide` (26 glyph quads, 5 text blocks, 2 font stacks
     `main`+`promptfont`, FNV-1a64 `0x873D64F63827569D`, 1 default text
     skipped). Rechecked with `--lang en|ja|zh-Hans|ko`: identical counts
     (glyph 26, missing 7, replacement 7, box 0, skip 1, FNV same) in all four.
   - Root cause (confirmed from layout JSON and `src/ui/runtime/ui_extracted.cpp`
     ~lines 827-910): `WB_Common_OperateGuide` embeds
     `WB_Common_OperateGuideItem` 3x and sets promoted `In Text` literals on
     items 1/2 (`決定 / 引く`, `ポーズ`). Expansion derives stem `in` from the
     property name and searches inner TextBlock names; neither
     `HorizontalBox_22/GlyphText` (`BCS_ButtonGuideGlyph`, UMG
     `TextBlockDefaultValue`, promptfont face) nor `HorizontalBox_22/TextBlock_54`
     (design literal `Select`) contains `in`, so the target stays the first
     text-without-own-text node = `GlyphText`. The Japanese literal is copied
     to the controller-glyph widget and shaped with `promptfont`, which has no
     CJK coverage -> 7 Replacement glyphs for codepoints 12367, 12474, 12509,
     12540, 23450, 24341, 27770. `TextBlock_54` keeps `Select`, and `GlyphText`
     never gets its native Action glyph. The `main` stack covers all 7
     codepoints at tier 112 across 5 faces (`shippori_antique_b1_regular`,
     `min_sans_semibold`, `mi_sans_demibold`, `mi_sans_tc_demibold`,
     `noto_serif_sc_black`); `promptfont` covers 0 of them.
5. **Class-default refs and size overrides:**
   - 60 class-default asset refs: 10 `Button Style` Texture2D refs are
     consumed; 50 other refs are not read by current UI sources (Texture2D 47,
     Material 2, Texture2DArray 1; all 57 Texture2D refs resolve). Key items:
     2 materials on `WB_MainGame_BeforeStart_V2` (`DiscardBurnBakeMaterial`
     `M_BurnPBake`, `DiscardBurnMaterial` `M_SkillCardBurn`), 30 numbered
     texture refs on `WB_GlassLabel` (20 `DigitTextures`/`DigitFocusTextures`)
     and `WB_MainGame_DrinkResult_Number` (10 `NumberTextures`),
     `T2DArray_Player_Cheer` on `WB_PlayerAnimation`, 12 `StyleOverride`
     refs across 4 classes, `Texture`/heading frame textures, and
     `WB_OverkillBonus.BandBrush`.
   - 25 embedded instances across 11 assets (`WB_Choise`, `WB_ItemGet`,
     `WB_LanguageSelect`, `WB_LevelUpOk`, `WB_MainGame_BeforeStart_V2`,
     `WB_MainGame_StatusCheck`, `WB_Setting`, `WB_Setting_Confirm`,
     `WB_SoulResult`, `WB_SoulTrickHelpDialog`, `WB_SoulTrickResult`) miss the
     template class-default `In Width/Height Override`, leaking design-time
     root SizeBox sizes (e.g. `WB_UINavButton_Text` 488.4855x200 vs class
     default 380x66; `WB_TutorialDialogButton` 470x82 vs 469.5x81.5).
6. **Text placeholders / literals:** 15 static UMG default nodes -> 18 runtime
   skips across 15 assets (`WB_Common_OperateGuide` 1,
   `WB_Common_OperateGuideItem` 1, `WB_Credits` 1, `WB_DifficultyCard` 2,
   `WB_DifficultySelect` 3, `WB_GameMenu` 1, `WB_GameMenu_OpenButton` 1,
   `WB_MainGame` 1, `WB_MainGame_BeforeStart_V2` 1, `WB_MainGame_HandCheck` 1,
   `WB_MainGame_StatusCheck` 1, `WB_Setting` 1, `WB_SoulTrickResult` 1,
   `WB_TipsList` 1, `WB_TrickList` 1). 12 of 15 static nodes are
   `BCS_ButtonGuideGlyph` controller-glyph widgets awaiting native assignment.
   102 literal nodes (28 authored, 2 format templates, 40 numeric defaults, 32
   sentinels) render as-is in standalone frames unless flow/state bindings
   replace them.
7. **Zero-quad assets (20):** 1 zero-drawn `WB_MainGame_Rope` (root
   `CanvasPanel_16` is Collapsed, 0 nodes visited), 19 drawn-but-zero-quad
   assets (material/video-only visible content or container/helper widgets
   awaiting native/flow population): `WBP_VirtualPointer`, `WB_ApproachMessage`,
   `WB_CardBurnFX`, `WB_ChoiseSimple`, `WB_GameMenu_QuitDialogue`,
   `WB_GlassLabel`, `WB_InteractInputButton`, `WB_MainGame_BeforeStart`,
   `WB_MainGame_DialogueText`, `WB_MainGame_DrinkResult`, `WB_MainGame_Rope`,
   `WB_MainGame_SelectGlassGuide`, `WB_MainGame_SkillCard`,
   `WB_MainGame_SkillCard_Draw`, `WB_PaperFlipbook`, `WB_PlayerAnimation`,
   `WB_SearchMode`, `WB_SharedDialogue`, `WB_ShowImageCommand`,
   `WB_UINavButton_NoImage`.
8. **Per-screen rollups:** 17 screen groups (`bar_drink`, `boot`, `choice`,
   `comic`, `common_ui`, `ending`, `engine_common`, `fx_misc`, `game_menu`,
   `game_over`, `main_hud`, `misc`, `result`, `search_mode`, `settings`,
   `tips`, `title`). Screen rows aggregate primary + embedded-only assets, so
   row sums double-count embedded templates (e.g. 133 asset rows vs 101 unique
   layouts; 20 blur row-counts vs 10 unique widgets). Full tables and
   asset-level mappings are in `docs/ui/p18_agent40_renderer_audit.md` and
   `screens` in the audit JSON. Highlights: `main_hud` has the only missing
   frame (`WB_OverkillBonus`), 7 zero-quad assets, 6 size overrides, 23
   class-default other refs, 1 material draw; `common_ui` has the only missing
   glyphs and 6 zero-quad assets; `title` has 2 sprite draws + 1 video draw,
   2 blur widgets, 1 vertical slider; `game_menu` has 3 blur widgets, 1
   horizontal slider, 1 real-texture progress bar, 1 sprite draw; `result` has
   2 blur widgets, 4 sprite draws, 1 real-texture progress bar, 23 widget
   literals; `settings` has 1 blur, 1 slider, 10 widget literals, 24 promoted.

## Changes

Added only helper-owned files:

- `tools/ui/agent40_asset_audit.py` (104,755 bytes, SHA-256
  `120B3078ECD6D2630EE6630BEC3D43FEAED812EA43F8241F656815EA97606CB1`) - static
  scanner + runtime frame rollup + `--run-demo`/`--frames-dir`/`--check` CLI.
  Includes per-screen aggregation over primary+embedded-only assets, the
  non-texture brush prediction/correlation, `widget_style_fallbacks` (Slider /
  ProgressBar WidgetStyles), `code_isolation` scan for placeholder/legacy glyph
  paths, and `residual_gaps` with `slider_widget_style_approximated` and
  `placeholder_path_audit`.
- `analysis/ui/runtime/agent40_asset_audit.json` (1,202,358 bytes, SHA-256
  `18109DF0D791298ED85FBD241B167FA70023D2075D38F56C3D9C0ABE13593285`) -
  regenerated audit evidence matching the tool byte-for-byte.
- `tests/ui/test_agent40_asset_audit.py` (20,827 bytes, SHA-256
  `9797E15FD06ED33495FE1DE901A051B097A163DF7B7FC469EF21715FD842C5F9`) -
  13 unit tests.
- `docs/ui/p18_agent40_renderer_audit.md` (43,389 bytes, SHA-256
  `47A0693F3523004B5A86EAA97FDBF8E96A648431837B16B64D5B901706B0933D`) -
  audit methodology, tables and per-screen gap listings.
- `reports/helpers/p18-agent-40.md` - this report.

## Verification

All commands run from `C:\dgps4-a40\repo` with Python 3.12.10 (Windows).

1. Tool syntax check and generation:

```powershell
python -m py_compile tools\ui\agent40_asset_audit.py tests\ui\test_agent40_asset_audit.py
# py_compile_exit=0
python tools\ui\agent40_asset_audit.py --frames-dir C:\dgps4-a40\allframes --out analysis\ui\runtime\agent40_asset_audit.json
```

Output:

```text
assets=101 widgets=1028 brushes=217 direct_nontexture=13 expanded_nontexture=25 expanded_visible=18 class_default_refs=60 blur=10 umg_defaults=15 literal_total=102 empty_docs=1 size_override_instances=25
frames=100/101 missing=['WB_OverkillBonus'] texture_quads=237 solid_quads=59 glyph_quads=1959 unresolved=0 missing_glyphs=7 video=1 material=10 sprite=7 brush_correlation_match=True
static_fingerprint=0x643bf4b4117e0f00455b1dbfd061b0c9562c772ad0aa76b55349febf25a7efc1
runtime_fingerprint=0x3e670d20dc5c3e2a51cffdc62ada581236cc08b3b09b35edbe60f9ca213ff4ea
wrote C:\dgps4-a40\repo\analysis\ui\runtime\agent40_asset_audit.json
```

2. Deterministic `--check` and byte comparison:

```powershell
python tools\ui\agent40_asset_audit.py --frames-dir C:\dgps4-a40\allframes --check
# check ok: analysis/ui/runtime/agent40_asset_audit.json matches generated output; exit 0
python tools\ui\agent40_asset_audit.py --frames-dir C:\dgps4-a40\allframes --out C:\Users\RDP\AppData\Local\Temp\opencode\audit_recheck.json
# regenerated SHA-256 18109DF0D791298ED85FBD241B167FA70023D2075D38F56C3D9C0ABE13593285
# committed SHA-256   18109DF0D791298ED85FBD241B167FA70023D2075D38F56C3D9C0ABE13593285 (match)
```

3. Unit tests:

```powershell
python -m unittest tests.ui.test_agent40_asset_audit -v
# Ran 13 tests in 2.464s - OK
python -m unittest discover -s tests/ui -p "test_*.py"
# Ran 60 tests in 24.385s - OK (after installing jsonschema 4.26.0, see below)
```

Environment note (pre-existing, not caused by this helper): the first full
discovery run without `jsonschema` installed produced 4 failures in
`tests/ui/test_validate_ui_recovery.py` (`AssertionError: True != False :
schema-map / schema-flow ...: stdlib structural fallback (jsonschema not
installed)`). I installed `jsonschema 4.26.0` locally with `python -m pip
install --quiet jsonschema`; re-running the full discovery then passed all 60
tests. No repo test/source was changed for this.

4. Runtime frame verification:

- Frames directory: `C:\dgps4-a40\allframes` - 101 JSON files (143,746 bytes
  total: 100 asset frames + `_failures.json`) and 100 PNG files
  (207,436,300 bytes). Demo binary used:
  `C:\dgps4-a40\build\host\bin\Release\dg_ui_real_demo.exe` (644,096 bytes,
  SHA-256 `93070A4B50E7D9B9D4FFDB68BEF63F0D9B170776353C5C50E771CEB31FB9D001`).
- Expected failure (reproduced): `WB_OverkillBonus` returns 1, output
  `failed to instantiate WB_OverkillBonus: WB_OverkillBonus: widget document
  has no widgets`.
- Locale recheck of `WB_Common_OperateGuide` with
  `dg_ui_real_demo.exe --screen WB_Common_OperateGuide --repo C:\dgps4-a40\repo
  --width 960 --height 540 --lang <locale> --json <file> --out <png>` for
  `en`, `ja`, `zh-Hans`, `ko`: all returned 0 with `glyph=26 missing=7 repl=7
  box=0 skipped=1 stacks=main,promptfont fnv=0x873D64F63827569D`.
- No fixes are claimed for the renderer itself: the audit quantifies current
  behavior at checkpoint `ce45240`.

## Handoff / Next steps

1. **Missing glyph fix (owner code, `ui_extracted.cpp`):** bind promoted
   `In Text` on `WB_Common_OperateGuideItem` to `HorizontalBox_22/TextBlock_54`
   (the real visible label) instead of `HorizontalBox_22/GlyphText`
   (`BCS_ButtonGuideGlyph`), and reserve `GlyphText` for native Action-glyph
   population. Re-run the audit after the fix; expected missing glyphs 0.
2. **Non-texture renderers:** 10 material draws (5 resources incl.
   `BaseM_T2DArrayAnimation` on chooser assets and `MI_Boot_Fam_ChromaKey`),
   7 sprite draws (one shared glass sprite across 4 assets), 1 video draw
   (`WB_Title`/`M_EventScript`), plus 5 MediaPlayers, 4 FileMediaSources and 1
   Niagara system. Coordinate with agent-59/owner on whether to resolve the
   sprite texture through the index, hook material/video rendering, or record
   them as native/video-pipeline pending.
3. **BackgroundBlur and Slider:** agent-59 owns Slider/BackgroundBlur in
   `src/ui/real/*`; use this audit's 10 blur widgets (9 with strength 3.0, 1
   missing property) and 2 sliders (notably vertical `WB_Credits` currently
   drawn horizontal) as the baseline; ProgressBars already draw real EXPbar
   textures.
4. **`WB_OverkillBonus`:** empty widget document (4 CDO fields, no widgets,
   `bHasScriptImplementedPaint=false`); needs native paint recovery or an
   explicit owner decision. It is the only missing frame.
5. **Class-default propagation:** fix template class-default `In Width/Height
   Override` inheritance for the 25 instances across 11 assets; decide which
   of the 50 unconsumed class-default resources (2 burn materials, 30 digit
   textures, `T2DArray_Player_Cheer`, `StyleOverride`, heading frame textures,
   `BandBrush`) must render for real screens.
6. **Text population:** flow/native bindings must replace the 102 design-time
   literals and populate the 15 UMG placeholder nodes (18 runtime skips, 12
   controller-glyph widgets) for live screens; standalone frames will keep
   showing design-time literals/blank placeholders until then.
7. To refresh evidence after renderer/runtime changes: regenerate frames with
   `dg_ui_real_demo`, run `python tools\ui\agent40_asset_audit.py --frames-dir
   <frames> --out analysis\ui\runtime\agent40_asset_audit.json`, then `--check`
   and `python -m unittest tests.ui.test_agent40_asset_audit -v`; static
   fingerprint changes only if layout/texture-index/font inputs change (hashes
   recorded under `inputs`), runtime fingerprint changes when frames change.
