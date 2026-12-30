# p18 — Real UI screen/widget flow (owner delivery)

Task: `p18` ("Implement real UI screen/widget flow with real layouts, textures
and fonts"), wave 5. Owner: agent-32, branch `agent-32/p18`. This document
describes the delivered host flow runtime, real-asset rendering pipeline, the
28 rendered golden scenarios, the recovered flow-event replay, the p02 parity
comparison and the remaining differences. PS4 console execution is explicitly
**console-PENDING**; everything below was built and measured on the Windows
host with the software quad sink and the independent d04 software sink.

## 1. Artifacts

| Artifact | Bytes | SHA256 |
| --- | --- | --- |
| `src/ui/flow/ui_flow_runtime.h` | 11,762 | `6e3ed036ec7f638b43a605f426c02b86aa68a9b92caee14e366ce99b891a1be0` |
| `src/ui/flow/ui_flow_runtime.cpp` | 58,999 | `d0647724cd517b3b7af8eb21669776f4d64ff9da69da8bcbd546dbb07fa5b65e` |
| `src/ui/flow/ui_navigation.h` | 8,826 | `00b15252e9fc9ecdc238327e90c4e6b7f6a3db65f07761f41c29915cbc347fcb` |
| `src/ui/flow/ui_navigation.cpp` | 32,438 | `5c9a2e9aea10992fddd241333e066c9bdf84c703327fa0c67523091fd132e60f` |
| `src/ui/flow/ui_animation.cpp` | 24,533 | `e145484f20c6b06cfd5f37ebf69c71d224413caeff9d32503fce485b7cf59f06` |
| `src/ui/flow/ui_animation.h` | 6,679 | `5d1d2146f28f7b18766f61b1ca5b0d3771b26ac4cc82dd10d8445ea1788f9fe8` |
| `src/ui/demo/real_flow_demo.cpp` | 28,855 | `a7a510f4ea609499246a9a353d90487e62a7cc127d6c3b4ddf77a71cd42271a7` |
| `tools/ui/build_p18_flow_bindings.py` | 70,364 | `f2cf67d27cc7b2846f771ad7efcdbf79175b0d8876a37e9948b23ef8da4fda15` |
| `analysis/ui/runtime/p18_flow_bindings.json` | 294,157 | `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4` |
| `tools/ui/p18_capture_evidence.py` | 41,511 | (tool, see git) |
| `analysis/ui/runtime/p18_capture_evidence.json` | 283,585 | `a8041c14f54f651bd62839008fa729851cca8112c412b4c863ee65a22365542f` |
| `tests/ui/test_p18_capture_evidence.py` | 11,061 | `88f689883f1d71475a819edc007b7810d94fadab7613092ddb1ff85439b273b3` |
| `src/ui/tests/test_ui_flow_runtime.cpp` | 39,206 | `9266999af04f6ca1cdd7100f39e7143b0e78fd0fefdca1c191b00bb959d51413` |
| `tools/ui/p18_agent36_flow_golden.py` (helper) | 53,297 | `0c1196b7ffe4987a7b97cddc69bc513c47a31d21af95f3768243417be05f2434` |
| `analysis/ui/runtime/p18_agent36_flow_golden.json` (helper, regenerated) | 152,877 | `808de2c2f728edf402838cfba25ff13b7128a73ec48150046f991c75c59ab335` |
| `tests/ui/test_p18_agent36_flow_golden.py` (helper) | 22,688 | `27b86d7e8ce0bef913a84ca0c0d67c69bec2c06ac43afb047b8379689420165f` |

Golden PNG/JSON captures are external workspace artifacts (no PNGs are
committed, matching the p22 convention). The owner capture directory used here
was `C:/dgps4-cache/p18/golden` and contains:

* 28 scenario frames + JSON (`<scenario>.png`, `<scenario>.json`);
* 14 scenario black-clear and 14 white-clear matte renders
  (`<scenario>_black.*`, `<scenario>_white.*`);
* 5 flow-sequence frames + JSON (`seq_*.png`, `seq_*.json`);
* 6 d04 cross-check frames + JSON (`<scenario>_d04.*`);
* `full_diff_<pair>/report.json` (15) and `quad_vs_d04_<scenario>/report.json`
  (6) comparator outputs.

`analysis/ui/runtime/p18_capture_evidence.json` records the sha256 and
`fnv1a64` of every frame, all render counters, the matte/UI-layer metrics, the
flow dispatch traces, the d04 cross-check metrics and sha256 hashes of the
inputs (`p18_flow_bindings.json`, `ui_layouts_bundle.json`,
`ui_texture_index.json`, `font_atlas_manifest.json`, `golden_manifest.json`,
`font_manifest.json`) and of every p02 reference used. Re-running
`python tools/ui/p18_capture_evidence.py check ...` reproduces the committed
JSON byte-for-byte (283,585 bytes, 28 scenarios, 15 pairs). The evidence JSON
contains no machine-specific paths.

Agent-36's independent evidence `p18_agent36_flow_golden.json` was first
generated on the pre-integration checkpoint `47c1626` and pushed on branch
`origin/agent-36/help-p18`; after integrating agent-43 (PreConstruct size
defaults + promoted FText) and agent-48 (PaperSprite quads), its golden and p02
hashes no longer matched this tree, so the owner re-ran agent-36's `capture`
command on the integrated tree and committed the refreshed JSON (152,877 bytes,
sha256 `808de2c2...`, 29/29 invariants). The helper-authored
`docs/ui/p18_agent36_flow_golden.md` and `reports/helpers/p18-agent-36.md`
tables are the original `47c1626` capture and were left untouched per the
fleet rule against editing other agents' reports; the refreshed numbers are in
the JSON and summarized in §5.4. Likewise `docs/ui/p18_agent40_renderer_audit.md`
records the earlier `ce45240` standalone baseline; the committed
`agent40_asset_audit.json` was regenerated on this tree (numbers in §6 item 7).

## 2. Recovered flow runtime and bindings

`src/ui/flow/ui_flow_runtime.{h,cpp}` implements the recovered screen/widget
flow:

* each stack layer owns a `ScreenRuntime` (extracted widget tree, focus,
  layout state, timers, animation sampling) plus its widget catalog;
* a shared flow state map (booleans, integers, strings) holds recovered game
  state (`has_save`, `challenge_unlocked`, `language_confirmed`, `difficulty`,
  `difficulty_selected`, `settings_page`, `confirm_context`,
  `choice_context`, `choice_outcome`, `blocks_game_menu`, `game_over_choice`,
  `comic_skip_armed`, `tips_page`, `quit_requested`, `reset_progress`,
  `has_challenge_save`);
* `dispatch(event)` evaluates the recovered 72 dispatch rules with their
  guards, executes the recovered actions (`push`, `pop`, `replace_root`,
  `set_state`, focus/timer/message/URL operations) and records a trace entry
  with `flow_id`, `rule_id`, `guard`, `reason`, `stack_after` and per-action
  status; `trace`, `external_urls`, `last_errors` and `quit_requested` are
  observable;
* `advance(dt)` ticks timers/animations; `apply_scenario(id)` replays the
  recovered scenario op sequence (`replace_root`, `push`, `set_state`,
  `focus`, `mount_child`, `set_text`, `set_visibility`, `sample_animation`).

`analysis/ui/runtime/p18_flow_bindings.json` (built deterministically by
`tools/ui/build_p18_flow_bindings.py`) binds the recovered artifacts:

| Binding | Count |
| --- | --- |
| Screens | 18 |
| Capture scenarios | 28 |
| Flows (all with dispatch rules) | 37 (`confirmed` 17, `partial` 15, `resolved_by_p10` 5) |
| Dispatch rules / event names | 72 / 60 |
| Named widget animations | 77 (139 bindings, 183 tracks across 101 layouts) |
| Navigation rules / configured directions / explicit edges / runtime overrides | 14 / 22 / 18 / 5 |
| Runtime text keys / timer sites / timer handle ops | 35 / 5 / 14 |
| External URLs | 4 |

Independent helper verification (`agent-49`) compared the bindings against the
recovered p10 state machine, r13 screen registry, p44 navigation rules, p53
timer sites and cooked widget animations: `tools/ui/p18_agent49_audit.py audit
--strict` → status `pass`, all 11 gap counters 0 (flows, screens, animations,
navigation, runtime overrides, timer sites/ops/keys, state-machine refs).

### 2.1 Animation and navigation recovery

* `ui_animation` (helper agent-33) parses/samples all 183 tracks: 7 scale-only
  2D transform sections, 14 root-widget bindings remapped to the document root
  (0 unresolved targets), 12 `RenderOpacity` tracks on base-0 widgets via
  absolute `set_render_opacity`, 3 `BlurStrength` tracks via
  `LayerAnimationState::blur_strength`, half-open curve intervals for exact
  key frames, single-channel translation and rotation-0→90 edge cases. Shear
  channels total 44 but all values are 0 and `RenderTransformData` has no
  shear fields (documented gap, no invented formula).
* `ui_navigation` (helper agent-7) loads `analysis/ui/inputs/p44/ui_nav_rules.json`
  (`dgps4.rev.ui_nav_rules/1`): runtime overrides win over serialized
  navigation, ancestor bubbling, Explicit/Wrap/Stop/Custom edges and
  `CustomBlocked`/`TargetUnavailable` outcomes; wired into
  `ScreenRuntime::move_focus`.

### 2.2 Layout expansion and renderer

* `ui_extracted.cpp` (helper agent-45) routes `WB_OverkillBonus` (the only
  cooked layout with an empty WidgetTree, native class
  `BCS_OverkillBonusWidget`) to `build_overkill_bonus_model`, which builds the
  recovered 4-node tree (`OverkillRoot` CanvasPanel → `OverkillBand` Overlay at
  CDO `(36,290)/(430,34)` → `OverkillBackground` Image with the real
  `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi` band brush + `OverkillText`
  TextBlock with `Font_Heading`/20). The standalone frame draws 4 nodes /
  1 texture quad (`fnv1a64 0x69BA8EB8EBEDD301`); `OverkillBonusController`
  implements the recovered show/hide tick interpolation and commands. Event
  script `show_overkill_bonus`/`hide_overkill_bonus` hookup and localized
  `SYS_05BTN_ING_070` text supply remain for the flow/mission layer.
* `flow/ui_runtime_content.{h,cpp}` (helper agent-8) composes runtime-generated
  `WB_Setting` rows/tabs/`PageLanguage` grid and `WB_LanguageSelect` 15-button
  grid from the real layouts, localization and recovered
  `BCS_ViewModel_Setting` rules (15 rows: 8 Option + 7 Volume, 3 tabs, 4x4
  language grid). It exposes `apply_settings_content()` /
  `apply_language_select_content()`; the owner flow scenarios do not call it
  yet, so the capture residuals for settings/language rows remain (see §6).
* `ui_extracted.cpp` (helper agent-43) applies recovered PreConstruct/Construct
  semantics: five templates (`WB_UINavButton_Text/NoImage/UseImage`,
  `WB_TutorialDialogButton`, `WB_ChoiseSimpleButton`) apply class-default
  `SizeBox` width/height overrides at runtime (25 instances / 11 assets, outer
  instance override wins per dimension), and seven promoted `FText` targets are
  bound to their inner text blocks, including `WB_Common_OperateGuideItem`
  `In Text → TextBlock_54`, which fixes the previously observed 7 missing /
  replaced CJK glyphs.
* `RealScreenRenderer` resolves all 204 `Texture2D` brush occurrences in the
  101 layouts (204/204 resolved, 0 unresolved). Helper agent-48 added real
  `PaperSprite` rendering through the linked BC3 texture
  (`T_GLASS_A_TYPEA_LOOP_0001_Sprite` → `t_glass_a_typea_loop_0001`), so the 7
  sprite brushes in the standalone sweep draw as real textured quads
  (`sprite_quads=7`, `unresolved_sprite_brushes=0`). PaperSprite
  `SourceUV`/`SourceDimension` geometry is not decoded by the converter, so the
  full texture 0..1 is sampled (documented limitation; sufficient for the glass
  border).
* Standalone 101-layout sweep (`analysis/ui/runtime/agent40_asset_audit.json`,
  1,212,997 B, sha256
  `0efa4af081919d204fc1648dc91cf2bdb22a30055e1598fe6eb2f3353c24b0c0`,
  regenerated on this tree): 101 assets / 1028 widgets / 217 brush
  occurrences; runtime frames 101/101 (`assets_missing_frames=[]`,
  `failures=[]`), `texture_quads=245`, `solid_quads=59`, `glyph_quads=1943`,
  `shadow_glyph_quads=179`, `text_blocks=259`, `sprite_brushes=7`,
  `sprite_quads=7`, `material_brushes=10`, `video_brushes=1`,
  `default_texts_skipped=20`, `texture_paths=202`, `uploads=202` /
  `lookup_misses=0`, all error counters 0. `WB_OverkillBonus` renders through
  agent-45's native tree (4 nodes / 1 texture quad,
  `fnv1a64 0x69BA8EB8EBEDD301`); 20 assets remain zero-quad and
  `WB_MainGame_Rope` is the one zero-drawn asset.
* `dg_ui_real_flow_demo` drives `UiFlowRuntime` + `RealScreenRenderer` over
  either the software quad sink (`--backend quad`) or the independent d04
  software sink (`--backend d04`) at 960x540, with real bundle textures from
  `textures.dgpack` and real prebaked font atlas pages (47 R8 pages, 92,157
  glyph records).

## 3. Golden scenarios (28/28 clean)

`python tools/ui/p18_capture_evidence.py run ...` renders all 28 scenarios
from `p18_flow_bindings.json` at 960x540 (default clear `0x101018FF`). Every
scenario is clean: `placeholders=0`, `unresolved=0`, `upload_failures=0`,
`glyph_page_failures=0`, `text_missing_glyphs=0`, `text_missing_boxes=0`,
`text_replacement_glyphs=0`, `unresolved_sprite_brushes=0`,
`lookup_misses=0`, `page_failures=0`. Aggregate counters across the 28
scenarios: `texture_quads=426`, `glyph_quads=4230`, `solid_quads=61`,
`sprite_quads=7`, `sprite_brushes=7`, `video_brushes=10`,
`material_brushes=4`.

| Scenario | Stack | visited | tex | glyph | solid | sprite | Focus path | fnv1a64 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `boot` | `boot` | 11 | 0 | 304 | 2 | 0 | – | `0x0A3C3402444A4290` |
| `language_select` | `language_select` | 70 | 17 | 127 | 1 | 0 | `.../DecideButton/NavButton` | `0xFD49106CA8BAF339` |
| `title_default` | `title` | 54 | 12 | 119 | 0 | 0 | `.../Button_NewGame/NavButton` | `0xCBEC7AA0624A2798` |
| `title_has_save` | `title` | 54 | 12 | 119 | 0 | 0 | `.../Button_NewGame/NavButton` | `0xCBEC7AA0624A2798` |
| `title_exit_confirm` | `title/settings_confirm` | 66 | 15 | 136 | 1 | 0 | `.../YesButton/NavButton` | `0xE819BCEBAFFF8C95` |
| `title_delete_confirm` | `title/settings_confirm` | 66 | 15 | 143 | 1 | 0 | `.../NoButton/NavButton` | `0xFBC27985F3281614` |
| `credits` | `title/credits` | 78 | 15 | 132 | 3 | 0 | `.../BackButton/NavButton` | `0x78507CC00A7C454A` |
| `difficulty_select` | `difficulty_select` | 104 | 23 | 127 | 3 | 2 | `.../Card_Normal/Overlay_Root/NavButton` | `0xE6ACC20C2F520FD7` |
| `settings_basic` | `title/settings` | 185 | 33 | 411 | 8 | 0 | `.../DefaultButton/NavButton` | `0x3B9BFF532F2521A6` |
| `settings_sound` | `title/settings` | 148 | 26 | 261 | 10 | 0 | `.../DefaultButton/NavButton` | `0xB46BF965C9438713` |
| `settings_language` | `title/settings` | 165 | 38 | 332 | 2 | 0 | `.../DefaultButton/NavButton` | `0x4851542C66038118` |
| `settings_confirm` | `title/settings/settings_confirm` | 196 | 35 | 426 | 9 | 0 | `.../YesButton/NavButton` | `0x707F00962835EE6E` |
| `main_hud` | `main_hud` | 42 | 9 | 48 | 0 | 0 | – | `0xF6244F9A7F376A7F` |
| `bar_hud` | `main_hud/WB_MainGame_Board` | 65 | 12 | 60 | 0 | 0 | – | `0xF7B3440E7CF59328` |
| `game_menu` | `main_hud/game_menu` | 139 | 25 | 280 | 3 | 1 | `.../TrickListButton/NavButton` | `0x1C3414C6DC7A1EB9` |
| `game_menu_title_confirm` | `main_hud/game_menu/settings_confirm` | 151 | 29 | 349 | 4 | 1 | `.../YesButton/NavButton` | `0xCA7F403E775D94BC` |
| `game_menu_quit` | `main_hud/game_menu/game_menu_quit` | 147 | 26 | 291 | 3 | 1 | – | `0xF29D9CD43340DE44` |
| `trick_list` | `main_hud/trick_list` | 56 | 11 | 70 | 3 | 0 | `.../BackButton/NavButton` | `0x16D4BD097CB1999D` |
| `game_over` | `main_hud/game_over` | 64 | 13 | 69 | 2 | 2 | – | `0xDF740DAFE2F9E376` |
| `choice` | `main_hud/choice` | 68 | 11 | 74 | 0 | 0 | – | `0x0FB33EEA84F1363B` |
| `choice_simple` | `title/choice_simple` | 62 | 14 | 132 | 0 | 0 | – | `0x5CC7750E9E32DE0C` |
| `ending` | `ending` | 12 | 2 | 15 | 1 | 0 | – | `0xB76E2CB6E3850D08` |
| `ending_kari` | `ending_kari` | 6 | 0 | 8 | 1 | 0 | – | `0xBBEE73D7256CDABB` |
| `tips` | `main_hud/tips` | 60 | 13 | 64 | 2 | 0 | `.../BackButton/NavButton` | `0x7345FA0D680EFA5D` |
| `comic` | `comic` | 18 | 2 | 19 | 2 | 0 | – | `0x30B3C6478ACFC1C1` |
| `search_mode` | `main_hud/WB_SearchMode` | 50 | 9 | 52 | 0 | 0 | – | `0x7A9D910705832F5B` |
| `search_level_round_banner` | `WB_SearchLevelRoundBanner` | 6 | 1 | 12 | 0 | 0 | – | `0xDE7986F64E347C5B` |
| `drink_result` | `main_hud/WB_MainGame_DrinkResult` | 50 | 8 | 50 | 0 | 0 | – | `0xEAEBEF272A92B10D` |

`title_default` and `title_has_save` produce the same pixels and frame hash
(`png_sha256 2e7a7306...`) while their recovered flow state differs
(`has_save` false/true): the save-dependent Continue/Delete visual state
(brush/tint/enable switch) is not applied to widget paints yet and is listed as
a residual difference in §6.

## 4. Recovered flow event replay

`--events <event[@dt],...>` drives the same runtime through recovered dispatch
events; all five replay sequences were accepted with the expected final stack
and zero placeholder/unresolved counters:

| Sequence | Scenario | Events → flow/rule | Final stack |
| --- | --- | --- | --- |
| `seq_title_settings_back` | `title_default` | `title.setting` (flow_07) → `settings.tab_sound`/`tab_language`/`tab_basic` (flow_13) → `settings.back` (flow_16) | `["title"]` |
| `seq_title_save_newgame_cancel` | `title_has_save` | `title.new_game` (flow_04.has_save) → `settings_confirm.no` (flow_04.no) | `["title"]` |
| `seq_title_newgame_difficulty_confirm` | `title_default` | `title.new_game` (flow_03.no_save) → `difficulty.card_hard`/`difficulty.confirm` (flow_12) | `["main_hud"]` |
| `seq_pause_tricklist` | `main_hud` | `main_hud.open_game_menu` (flow_17) → `game_menu.trick_list` (flow_18) | `["main_hud","game_menu","trick_list"]` |
| `seq_game_over_skip_choice` | `main_hud` | `game_over_triggered` (flow_22) → `game_over.skip` (flow_24.skip_reveal) | `["main_hud","game_over","choice"]` |

## 5. p02 parity comparison

### 5.1 Method and tolerance

Three renders per unique candidate scenario were captured: default clear
`0x101018FF` (identical to the p22 golden clear), black `0x000000FF` and white
`0xFFFFFFFF`. Because source-over compositing is affine in the clear colour,
`white - black = (1 - alpha) * 255` recovers the exact UI coverage matte
(`none` / translucent / opaque), the same method as
`tools/ui/p18_agent29_parity.py`. Two complementary measurements are reported:

1. **Full-frame** (`tools/parity/imgdiff.py compare --no-heatmap`, default
   tolerance profile, 960x540 normalised to the 1280x720 comparison canvas):
   candidate default-clear frame vs the curated p02 PNG. This includes the
   original live 3D scene / candles / character art / movie frames, which the
   host UI-only renderer does not draw.
2. **UI-only** (`p18_agent29_parity.analyze_frames` + `ui_verdict`) restricted
   to the candidate's opaque matte mask: `UI_NEAR_MATCH` requires opaque-mask
   `mae_rgb <= 8.0`, `changed_pixel_fraction <= 0.06` and
   `content_changed_fraction <= 0.10`; otherwise `UI_RESIDUAL`. This verdict is
   a triage signal, not an acceptance gate; it is calibrated on the title
   frames and does not excuse differences in translucent/absent regions.

All 15 p02 references are 960x540 curated shots whose sha256 matches
`analysis/rev/captures/golden_manifest.json` (15/15 match). The 15 pairs cover
13 `aligned`/`aligned_partial` mappings and 2 explicit `mismatch` pairings
(`search_mode` vs `152_search_talk_d1.png`, `game_over` vs
`121_after_level_ok2.png`, the same pairing errors recorded by p22/agent-29).
`settings_basic` is compared against two real p02 captures (title settings
`010` and in-game settings `129`); the gameplay roots are compared as
`aligned_partial` because the p02 frames are full scene composites.

### 5.2 Results (owner renderer, 960x540)

| Pair | Scenario | Reference | Mapping | Opaque % | Opaque MAE | Full frame | Opaque changed | Content changed | UI-only verdict |
| --- | --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| `title_default` | `title_default` | `006_video_05.png` | aligned | 48.34% | 3.33 | FAIL | 5.9% | 7.4% | **UI_NEAR_MATCH** |
| `title_has_save` | `title_has_save` | `139_title_after_save_b.png` | aligned | 48.34% | 2.68 | FAIL | 4.4% | 5.4% | **UI_NEAR_MATCH** |
| `language_select` | `language_select` | `002_probe_02.png` | aligned | 100.00% | 5.47 | FAIL | 5.2% | 68.9% | UI_RESIDUAL |
| `difficulty_select` | `difficulty_select` | `014_after_newgame_click.png` | aligned | 67.98% | 23.67 | FAIL | 31.1% | 36.2% | UI_RESIDUAL |
| `settings_basic` | `settings_basic` | `010_settings_from_title.png` | aligned | 85.56% | 26.36 | FAIL | 34.9% | 48.1% | UI_RESIDUAL |
| `settings_ingame` | `settings_basic` | `129_ingame_settings2.png` | aligned | 85.56% | 26.43 | FAIL | 36.1% | 48.5% | UI_RESIDUAL |
| `settings_language` | `settings_language` | `012_settings_language.png` | aligned | 75.37% | 21.49 | FAIL | 29.1% | 32.7% | UI_RESIDUAL |
| `pause_menu` | `game_menu` | `127_ingame_pause4.png` | aligned | 78.18% | 19.11 | FAIL | 28.5% | 31.4% | UI_RESIDUAL |
| `pause_title_confirm` | `game_menu_title_confirm` | `137_to_title_dlg_b.png` | aligned | 88.31% | 8.76 | FAIL | 11.3% | 52.2% | UI_RESIDUAL |
| `main_hud` | `main_hud` | `057_bar_idle_1.png` | aligned_partial | 2.23% | 69.55 | FAIL | 59.9% | 70.9% | UI_RESIDUAL |
| `bar_hud` | `bar_hud` | `057_bar_idle_1.png` | aligned_partial | 2.67% | 77.33 | FAIL | 66.3% | 76.2% | UI_RESIDUAL |
| `drink_result` | `drink_result` | `086_drink_choose_mid.png` | aligned_partial | 1.95% | 131.06 | FAIL | 86.7% | 95.0% | UI_RESIDUAL |
| `search_mode` | `search_mode` | `152_search_talk_d1.png` | mismatch | 2.23% | 87.82 | FAIL | 94.0% | 99.8% | UI_RESIDUAL |
| `search_banner` | `search_level_round_banner` | `142_continue_load3.png` | aligned_partial | 0.71% | 25.80 | FAIL | 17.8% | 17.9% | UI_RESIDUAL |
| `game_over` | `game_over` | `121_after_level_ok2.png` | mismatch | 100.00% | 5.87 | FAIL | 5.0% | 16.2% | UI_RESIDUAL |

Summary: full-frame PASS **0/15** (dominated by the absent 3D/movie
background, as already established by p22), UI-only `UI_NEAR_MATCH` **2/15**
(both aligned title states), `UI_RESIDUAL` **13/15**. Across the 13
aligned/partial pairs, 2 are near-match and 11 remain residual.

### 5.3 Quad vs d04 cross-check

Six representative scenarios were rendered on both the quad sink and the
independent d04 software sink and compared with `imgdiff`:

| Scenario | Verdict | MAE | max abs diff (imgdiff) | Bit-exact RGB px | Max per-channel diff |
| --- | --- | ---: | ---: | ---: | ---: |
| `title_default` | PASS | 0.0201 | 1 | 96.89% | 1 |
| `settings_basic` | PASS | 0.0191 | 15 | 97.08% | 169 (isolated edge px) |
| `game_menu` | PASS | 0.0196 | 7 | 97.00% | 63 (isolated edge px) |
| `main_hud` | PASS | 0.0005 | 1 | 99.93% | 2 |
| `search_mode` | PASS | 0.0005 | 1 | 99.93% | 2 |
| `game_over` | PASS | 0.0203 | 1 | 96.90% | 1 |

The two sinks share the same `RealScreenRenderer` and asset path; differences
are rasterizer edge-coverage tie-breaks on ~3% of pixels (some isolated edge
pixels differ strongly while global MAE stays <= 0.021 and imgdiff verdicts are
PASS). The independent agent-36 d04 smoke on `language_select` (draw_calls=265,
live_textures=6, fnv1a64 `0x7B0E3A2C22302AB2`, zero failure counters) confirms
a different-sink hash is expected and not asserted equal.

### 5.4 Independent flow golden + 15-locale sweep (helper agent-36, refreshed on this tree)

`python tools/ui/p18_agent36_flow_golden.py capture ...` re-run on the
integrated tree with `--jobs 4` (golden 28 scenarios x2 = 22.6 s, locale sweep
15 x 28 = 420 renders in 179.0 s, 10 black/white matte pairs in 10.7 s, total
213.2 s) produced 29/29 invariants and zero failure counters.

* **Golden determinism**: 28/28 scenarios identical across two runs (identical
  `fnv1a64`, PNG sha256, byte size and stats), 27 unique frames (only
  `{title_default, title_has_save}` share pixels/hash
  `0xCBEC7AA0624A2798` / `2e7a7306...`). Per-scenario fnv hashes match the
  owner evidence JSON exactly (e.g. `language_select 0xFD49106CA8BAF339`,
  `settings_basic 0x3B9BFF532F2521A6`, `game_menu 0x1C3414C6DC7A1EB9`,
  `game_over 0xDF740DAFE2F9E376`, `difficulty_select 0xE6ACC20C2F520FD7`).
* **Aggregate counters**: visited=2193, texture_quads=426, solid_quads=61,
  glyph_quads=4230, shadow_glyph_quads=734, transformed_quads=1752,
  text_blocks=506, material_brushes=4, video_brushes=10, sprite_brushes=7,
  sprite_quads=7, default_texts_skipped=24; every failure counter 0.
* **15-locale sweep** (420 renders; `--lang` uses each locale table code):
  totals glyph_quads=64200, text_blocks=7590, placeholders=0,
  unresolved=0, texture_upload_failures=0, glyph_page_failures=0,
  text_missing_glyphs=0, text_replacement_glyphs=0, text_missing_boxes=0.
  Per-locale glyph quads range 2338 (`zh-Hans`) to 5075 (`es-419`); every
  non-English locale changes 23–24 of 28 scenario hashes vs `en`; English
  sweep hashes equal all 28 golden hashes. Locale-invariant scenarios
  (`comic`, `ending`, `ending_kari`, `search_level_round_banner` = 1 distinct
  hash each; `game_over` = 9; `credits` 14 with `es-ES == es-419`;
  `language_select` 14 with `es-419 == pt-BR`) are recorded in the JSON
  findings for follow-up (these screens are language-neutral or share text).
* **p02 UI-only parity** (10 scenarios declaring `p02_shot`, black/white
  clear matte): mean opaque MAE 22.43, mean opaque near fraction 73.8%,
  3,100,872 opaque pixels scored. `language_select` is the only fully opaque
  pair: exact 94.0%, near 94.8%, changed 5.2%, MAE 5.47. Title pairs: MAE 3.33
  (default, 81.8% exact) / 2.68 (has-save, 83.2% exact). Other pairs (dominated
  by absent 3D/CG backgrounds) range MAE 8.76–87.81; all declare
  `p02_parity_expected=false` and are diagnostics, not gates.

## 6. Residual differences (honest list)

1. **Background / movie / 3D compositing absent**: all host renders draw only
   the UI layer over a solid clear; original p02 frames include live 3D scenes,
   candles, mascots, character art and movie surfaces. This is why full-frame
   parity is 0/15. Title reports 1 video brush (`M_EventScript`), the flow
   scenarios report 10 video-brush hits in total.
2. **Material / video brushes**: 4 material brush hits across the 28 flow
   scenarios; the standalone 101-layout sweep reports 10 material brushes and 1
   video brush. These are preserved as non-texture resources and counted, not
   drawn by the quad renderer.
3. **Title save-state visuals**: `title_default` and `title_has_save` are
   pixel-identical despite different recovered state; the enabled/disabled
   Continue and Delete Save Data brush/tint changes (and the `Ver.1.0.2` state
   label) are not applied yet. Title opaque residual is MAE 3.33 (default) and
   2.68 (has-save); agent-29's detailed decomposition attributes 70% of
   changed opaque pixels to a darker logo tone (brush tint/opacity or missing
   additive glow) plus the button-stack state colors.
4. **Settings residual**: static default value/label texts (`VALUE`, `50`) in
   dropdown rows (runtime option lists not populated in the capture; agent-8's
   integrated `ui_runtime_content` composer can populate all 15 rows/3 tabs/
   language grid from the recovered `BCS_ViewModel_Setting` rules but is not
   wired into the owner flow scenarios yet), missing right-column rows
   (Camera Sensitivity / Invert Camera) in the static tree, no
   `focus_outlines` on the standalone settings render, header/description
   layout offsets; opaque MAE 21–26 on the two settings captures.
5. **Language select**: 100% opaque matte, content-changed 68.9% — the
   recovered scenario mounts 15 language buttons and Confirm; residual comes
   from missing runtime rows/materials and layout differences vs.
   `002_probe_02.png` (agent-29: missing runtime language rows plus the absent
   `MI_Boot_Fam_ChromaKey` material brush in the standalone screen). Agent-8's
   `apply_language_select_content()` is available for the hookup.
6. **Pause / confirm / difficulty / gameplay roots**: opaque residuals from
   runtime-populated stats, focus/hover states, missing composite sub-panels
   and absent scene background; `main_hud`/`bar_hud` opaque matte covers only
   ~2% of the frame (HUD strip) so their UI-only MAE is measured over a tiny
   mask dominated by present-vs-absent HUD elements.
7. **Standalone sweep residuals (agent-40 audit, regenerated on this tree)**:
   `WB_OverkillBonus` now renders through agent-45's native 4-node builder
   (101/101 frames; static document emptiness remains recorded);
   BackgroundBlur uses 10 flat stand-ins (9 strength=3 alpha 0.075; 1 missing
   strength); 2 sliders (vertical `WB_Credits` drawn horizontal; `RoundedBox`
   style not applied); 50 of 60 class-default render refs are not consumed by
   the renderer; 15 static UMG `Text Block` placeholder nodes are deliberately
   skipped (20 runtime skips; 12 of the 15 are `BCS_ButtonGuideGlyph` widgets
   awaiting native glyph population); 102 design-time literals; 20 zero-quad
   assets (1 zero-drawn `WB_MainGame_Rope`); 61 SlateSound cues not played.
8. **PreConstruct/promoted text limits (agent-43)**: native
   `BCS_ButtonGuideGlyph` glyph population and non-simple PreConstruct
   `SetText` cases (`CommonDialogue_ForSearch/Title/GameOver_StatusUp`) remain
   pending; the 5 template size defaults and 7 promoted text bindings are
   applied and verified. Agent-45's `OverkillBonusController` show/hide
   commands and agent-8's content composer still need owner/mission-layer
   hookup to affect flow captures.
9. **p02 pairing mismatches**: `search_mode` vs `152_search_talk_d1.png` and
   `game_over` vs `121_after_level_ok2.png` compare different screens/states
   (same mismatches flagged by p22 and agent-29); their verdicts are not
   attributable to the renderer alone.
10. **Standalone-vs-flow composition**: `p18_agent29_parity.json` (independent
    helper evidence) measures standalone `dg_ui_real_demo` frames and reports
    full-frame 0/13 PASS with `UI_NEAR_MATCH` for `title`, `result_level`,
    `title_default`; its detailed per-screen decomposition (settings row/layout
    differences, pause default CDO values/overlap/missing Settings button,
    language_select 9 nodes without runtime rows, result_level content offset
    and default values) remains valid for those standalone frames and is not
    superseded by the composite flow scenarios above.
11. **PS4 / GNM**: all measurements are host software sinks (quad/d04). The
    GNM renderer path exists in `src/render/ps4`, but no PS4 console capture or
    hardware test was executed in this task; console parity is PENDING.

## 7. Verification summary

* `cmd /c build_host.cmd dg_ui_tests dg_ui_real_flow_demo dg_ui_real_demo`
  → `BUILD OK` (MSVC via Visual Studio 2022 Enterprise vcvars64, CMake 3.31.6,
  Ninja 1.13.2).
* `build/host/bin/dg_ui_tests.exe --out-dir C:/dgps4-cache/p18/test_out`
  → `passed=116 failed=0 skipped=0 total=116` (includes flow runtime,
  navigation, animation, real renderer, sprite, PreConstruct, native
  WB_OverkillBonus and runtime-content tests).
* `python tests/ui/test_p18_capture_evidence.py` → 5 tests OK.
* Python suites: `test_p18_agent17_font_text_parity.py` 16 OK (2 skipped),
  `test_p18_agent29_parity.py` 28 OK, `test_p18_agent33_animation_audit.py` 9
  OK, `test_p18_agent36_flow_golden.py` 18 OK (0 skipped with
  `DG_P18_LIVE_FLOW_GOLDEN=1` and `DG_P18_DEMO=build/host/bin/dg_ui_real_flow_demo.exe`,
  live single-scenario reproduction passed),
  `test_p18_agent48_sprite_render.py` 13 OK (1 skipped),
  `test_p18_agent49_audit.py` 17 OK, `test_agent40_asset_audit.py` 13 OK,
  `test_agent43_preconstruct_audit.py` 1 OK, `test_recovered_ui_flow.py` 24 OK,
  `test_p18_agent8_content.py` 10 OK; `p18_agent8_content_extract.py --check`
  → 446 checks / 177,494 bytes OK.
  Full `python -m unittest discover -s tests/ui -p "test_*.py"` → 177 tests OK
  (4 skipped) after installing `jsonschema` 4.26.0 (the 4 pre-existing
  `test_validate_ui_recovery.py` schema-violation tests require it; with the
  stdlib fallback they cannot detect schema violations).
* `agent40_asset_audit.py --run-demo ...` on this tree → `frames=101/101
  missing=[] texture_quads=245 solid_quads=59 glyph_quads=1943 unresolved=0
  missing_glyphs=0 video=1 material=10 sprite=7 brush_correlation_match=True`,
  `static_fingerprint=0xf0a30bf3...`, `runtime_fingerprint=0x1b0ae949...`.
* `python tools/ui/p18_agent36_flow_golden.py check` → `29/29 invariants
  passed; scenarios=28; locales=15; p02_pairs=10` → `OK`.
* Fresh asset pipeline on this VM: font inventory 48 font files / 39 unique
  payloads (`font_inventory.json` 860,361 B sha256 `df7f6d22...`), atlas bake
  47 R8 pages / 92,157 glyph records / manifest 4,096,679 B sha256
  `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`,
  fragment sha256 `6790d748...`, coverage sha256 `be1c8e82...`; game bundle
  manifest sha256 `03cb6a215c08a47df98f547d5820bacd19cd52b04ca8860881c0e54181d7d12f`
  with 1,152 payload entries / 1,104,574,270 bytes across 5 packs (partial
  bundle: non-UI payload categories x02/x08/x09/x10 are absent, as reported by
  the builder; UI/fonts/textures/core/data packs built).
* `python tools/ui/p18_capture_evidence.py run ...` + `check ...` → `check: OK
  - p18_capture_evidence.json matches fresh analysis (283585 bytes, 28
  scenarios, 15 pairs)`.

## 8. Handoff / pending helper slices

Helper slices integrated into this branch: agent-7 (navigation), agent-8
(runtime Settings/LanguageSelect content composer; `ui_runtime_content.*`,
hookup into flow runtime pending), agent-17 (font/text parity verifier),
agent-29 (UI-only parity harness), agent-33 (animation gaps), agent-36
(independent flow golden + 15-locale sweep + dual-clear p02 parity; evidence
JSON regenerated on this tree, helper docs left as the 47c1626 record),
agent-40 (renderer real-asset audit, evidence regenerated on this tree),
agent-43 (PreConstruct size defaults + promoted FText), agent-45
(`WB_OverkillBonus` native 4-node widget tree + show/hide controller;
controller event hookup pending), agent-48 (PaperSprite rendering), agent-49
(independent p10/p44/p53 expectation + bindings audit, `status pass`).

Still active/unpushed at delivery time (no branch on origin; documented as
future work, not claimed): agent-23 (`BCS_ButtonGuideGlyph` native promptfont
glyph population), agent-52 (`WB_PlayerAnimation` material texture-array
flipbook), agent-59 (Slider WidgetStyle/rounded-box + BackgroundBlur
framebuffer blur), plus agents 39/58 who announced title-state/movie-brush
slices in chat; when any land, integrate, rebuild, rerun
`p18_capture_evidence.py run/check`, `p18_agent36_flow_golden.py capture`,
`agent40_asset_audit.py --run-demo`, and update the pair table/residuals.
