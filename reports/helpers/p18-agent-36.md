# p18 - independent real-asset UI flow golden capture, 15-locale sweep and p02 UI-only parity (helper agent-36)

## Summary

Helper slice for task `p18` (owner agent-32), branch `agent-36/help-p18` rooted on owner WIP `47c1626`.
Additive, helper-prefixed files only: zero `src/ui/**`, owner bindings/flow, CMake or other helper edits.
Exercised the owner's real-asset flow renderer `dg_ui_real_flow_demo.exe` (converted dgpack textures +
prebaked font atlas pages) at 960x540:

- Golden capture: 28 bindings scenarios rendered twice each, 28/28 byte/hash-identical across runs, 27 unique golden frame hashes.
- All failure counters zero: placeholders=0, unresolved=0, upload_failures=0, glyph_page_failures=0, text_missing_glyphs=0, text_replacement_glyphs=0, text_missing_boxes=0.
- 15-locale sweep: 15 locales x 28 scenarios = 420 live renders; locale totals glyph_quads=63885, text_blocks=7590, missing_glyphs=0, replacement_glyphs=0, missing_boxes=0, page_failures=0, upload_failures=0.
- p02 UI-only parity: 10 pairs via dual-clear (black/white) coverage matte; opaque UI pixels scored against 960x540 p02 references; mean opaque MAE=26.16, mean opaque near fraction=68.7%. Diagnostic only (all bindings scenarios declare `p02_parity_expected: false`).
- `d04` backend smoke on `language_select` clean: draw_calls=265, live_textures=6, fnv1a64=0x0768AFDB7CA1861D (quad golden 0xA6A1C04DDB761B5C, same_fn_as_quad=False).
- Invariants: 29/29 passed, all_invariants_ok=True.

## Findings

### 1. Golden capture

| Scenario | Stack screens | FNV-1a64 | PNG SHA-256 (12) | Visited | Tex | Glyph | Mat | Vid | Spr |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `boot` | boot | `0x0A3C3402444A4290` | `53d88d1d1976` | 11 | 0 | 304 | 1 | 0 | 0 |
| `language_select` | language_select | `0xA6A1C04DDB761B5C` | `ebb258b98a75` | 70 | 17 | 127 | 1 | 0 | 0 |
| `title_default` | title | `0xCBEC7AA0624A2798` | `2e7a7306e8c3` | 54 | 12 | 119 | 0 | 1 | 0 |
| `title_has_save` | title | `0xCBEC7AA0624A2798` | `2e7a7306e8c3` | 54 | 12 | 119 | 0 | 1 | 0 |
| `title_exit_confirm` | title, settings_confirm | `0x17ABB06A46068A2F` | `da7a72984f6e` | 66 | 15 | 136 | 0 | 1 | 0 |
| `title_delete_confirm` | title, settings_confirm | `0x227CAFBF76C45650` | `d2c6adaa71b4` | 66 | 15 | 143 | 0 | 1 | 0 |
| `credits` | title, credits | `0x78507CC00A7C454A` | `4104a12c1f0b` | 78 | 15 | 132 | 0 | 1 | 0 |
| `difficulty_select` | difficulty_select | `0x41778AE9985F9BFC` | `01e9d612824e` | 104 | 21 | 127 | 0 | 0 | 2 |
| `settings_basic` | title, settings | `0xD2EB6D58F585E6D8` | `6ec41563a638` | 185 | 33 | 403 | 0 | 1 | 0 |
| `settings_sound` | title, settings | `0x82082B5F750F2A38` | `9f9b885bb12e` | 148 | 26 | 261 | 0 | 1 | 0 |
| `settings_language` | title, settings | `0xBE5262C5F02C72FD` | `de8bcc39709a` | 165 | 38 | 324 | 0 | 1 | 0 |
| `settings_confirm` | title, settings, settings_confirm | `0x2EE3763C11FCA75A` | `a4aee9b131af` | 196 | 35 | 418 | 0 | 1 | 0 |
| `main_hud` | main_hud | `0xF6244F9A7F376A7F` | `1764cda55d88` | 42 | 9 | 48 | 0 | 0 | 0 |
| `bar_hud` | main_hud, WB_MainGame_Board | `0xF7B3440E7CF59328` | `1e39ab36773f` | 65 | 12 | 60 | 0 | 0 | 0 |
| `game_menu` | main_hud, game_menu | `0xB21AC62B4CAD3B20` | `84b94b5e8a09` | 139 | 24 | 280 | 0 | 0 | 1 |
| `game_menu_title_confirm` | main_hud, game_menu, settings_confirm | `0x8B574F475F4ED841` | `7163a4930c73` | 151 | 28 | 349 | 0 | 0 | 1 |
| `game_menu_quit` | main_hud, game_menu, game_menu_quit | `0xB0ACE071BC89F0AD` | `61b7be8e825c` | 147 | 25 | 291 | 0 | 0 | 1 |
| `trick_list` | main_hud, trick_list | `0x16D4BD097CB1999D` | `3119fd79be6a` | 56 | 11 | 70 | 0 | 0 | 0 |
| `game_over` | main_hud, game_over | `0xDFEBE0C4204E7EDD` | `6e43b3c90138` | 64 | 11 | 69 | 0 | 0 | 2 |
| `choice` | main_hud, choice | `0x0FB33EEA84F1363B` | `32e72eeca7ad` | 68 | 11 | 74 | 2 | 0 | 0 |
| `choice_simple` | title, choice_simple | `0x98C5DC0F7DCA2FC2` | `d1b1809340b9` | 62 | 14 | 132 | 0 | 1 | 0 |
| `ending` | ending | `0xB76E2CB6E3850D08` | `dd7d783b54f6` | 12 | 2 | 15 | 0 | 0 | 0 |
| `ending_kari` | ending_kari | `0xBBEE73D7256CDABB` | `4abc17d47c41` | 6 | 0 | 8 | 0 | 0 | 0 |
| `tips` | main_hud, tips | `0x7345FA0D680EFA5D` | `3039e3604b93` | 60 | 13 | 64 | 0 | 0 | 0 |
| `comic` | comic | `0x30B3C6478ACFC1C1` | `ff83401fbd1c` | 18 | 2 | 19 | 0 | 0 | 0 |
| `search_mode` | main_hud, WB_SearchMode | `0x7A9D910705832F5B` | `e3336c32a392` | 50 | 9 | 52 | 0 | 0 | 0 |
| `search_level_round_banner` | WB_SearchLevelRoundBanner | `0xDE7986F64E347C5B` | `008eccef85ac` | 6 | 1 | 12 | 0 | 0 | 0 |
| `drink_result` | main_hud, WB_MainGame_DrinkResult | `0xEAEBEF272A92B10D` | `867d4c72ca35` | 50 | 8 | 50 | 0 | 0 | 0 |

Aggregate counters across 28 golden frames: visited=2193, texture_quads=419, solid_quads=61, glyph_quads=4206, shadow_glyph_quads=734, text_blocks=506, default_texts_skipped=24, focus_outlines=0, material_brushes=4, video_brushes=10, sprite_brushes=7, transformed_nodes=149, rotated_quads=16, fit_text_shrinks=0.

Identical golden frame groups: {title_default, title_has_save} (`0xCBEC7AA0624A2798`).

**Finding (`title_default` vs `title_has_save`)**: both scenarios render pixel-identical frames
(`fnv1a64=0xCBEC7AA0624A2798`, PNG SHA-256 `2e7a7306e8c348d864eae28a4ce985407a71dac23122fd9c36aec10b9d4081fe`), visited=54, glyph_quads=119, texture_quads=12, video_brushes=1) even though the bindings set `has_save=false` vs
`has_save=true`. `analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json` contains
`Button_Continue` / Delete-save widgets with magenta `TextDefaultColor` (FF005A), and p02 reference
`139_title_after_save_b.png` shows the enabled Continue state, so the visual/enabled `has_save` state
transition is not yet wired in the flow renderer bindings. Owner action item.

Material brush scenarios (counted by renderer, not yet rasterized): `boot`: `/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey`; `language_select`: `/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey`; `choice`: `/Game/Bacchus/Art/Shared/BaseMaterial/BaseM_T2DArrayAnimation.BaseM_T2DArrayAnimation`.

Video brush scenarios: `title_default`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `title_has_save`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `title_exit_confirm`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `title_delete_confirm`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `credits`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `settings_basic`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `settings_sound`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `settings_language`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `settings_confirm`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`; `choice_simple`: `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`.

Sprite brush scenarios: `difficulty_select`: `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`; `game_menu`: `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`; `game_menu_title_confirm`: `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`; `game_menu_quit`: `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`; `game_over`: `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`.

### 2. 15-locale sweep (28 scenarios each)

| Locale | --lang | Changed vs en | Glyph quads | Shadow | Text blocks | Missing | Repl. | Boxes | Page fail | Upload fail | Unresolved |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `en` | `en` | 0/28 | 4206 | 734 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `ja` | `ja` | 23/28 | 2835 | 609 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `zh-Hans` | `zh-hans` | 24/28 | 2332 | 596 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `zh-Hant` | `zh-hant` | 23/28 | 2440 | 605 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `ko` | `ko` | 23/28 | 2609 | 599 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `ru` | `ru` | 24/28 | 4428 | 717 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `fr` | `fr` | 24/28 | 4879 | 811 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `de` | `de` | 23/28 | 4551 | 790 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `es-ES` | `es` | 24/28 | 4679 | 801 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `es-419` | `es-419` | 24/28 | 5036 | 806 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `it` | `it` | 24/28 | 4890 | 794 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `pt-BR` | `pt-br` | 24/28 | 4706 | 792 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `pl` | `pl` | 24/28 | 4595 | 809 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `tr` | `tr` | 24/28 | 4181 | 769 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |
| `th` | `th` | 23/28 | 4259 | 781 | 506 | 0 | 0 | 0 | 0 | 0 | 0 |

Scenarios with fewer than 15 distinct locale hashes:
- `comic`: 1/15 distinct; duplicate groups: {en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th}
- `credits`: 14/15 distinct; duplicate groups: {es-ES, es-419}
- `ending`: 1/15 distinct; duplicate groups: {en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th}
- `ending_kari`: 1/15 distinct; duplicate groups: {en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th}
- `game_over`: 9/15 distinct; duplicate groups: {en, ja, zh-Hant, ko, de, th}; {es-ES, es-419}
- `language_select`: 14/15 distinct; duplicate groups: {es-419, pt-BR}
- `search_level_round_banner`: 1/15 distinct; duplicate groups: {en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th}
- English sweep hashes equal the 28 golden hashes (verified by `check` invariant `locale_en_matches_golden` and unit tests).
- Every non-English locale changed 23-24 of 28 scenarios versus `en`; all 15 locales rendered the same 506 text blocks and 0 missing/replacement glyphs or boxes over 420 renders.
- Locale-invariant observation: `ending`, `ending_kari`, `comic` and `search_level_round_banner` render identical frames for all 15 locales even though their English golden frames contain 8-19 glyph quads each (presumably fixed/language-neutral or identical table values); `game_over` yields 9 distinct hashes; `credits` has `es-ES == es-419`; `language_select` has `es-419 == pt-BR`. Owner may confirm whether those screens are expected to localize.

### 3. p02 UI-only parity diagnostics (10 pairs)

Dual-clear matte: `white - black = 255*(1-alpha)` per pixel; transparent `alpha<=2`, translucent 3..252,
opaque `alpha>=253`; only opaque UI pixels scored against the black-clear candidate (exact max-channel diff<=2,
near<=16, changed>16). `clear_frames_identical=true` means opaque UI fills the frame (clear colour never visible,
all 518400 pixels opaque: `language_select`).

| Scenario | Mapping | Reference | Opaque px | Opaque % | UI % | MAE | Exact % | Near % | Changed % | Clear ident. |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `language_select` | aligned | `002_probe_02.png` | 518400 | 100.0% | 100.0% | 13.58 | 86.4% | 87.9% | 12.1% | True |
| `title_default` | aligned | `006_video_05.png` | 250614 | 48.3% | 51.8% | 3.33 | 81.8% | 94.1% | 5.9% | False |
| `title_has_save` | aligned | `139_title_after_save_b.png` | 250614 | 48.3% | 51.8% | 2.68 | 83.2% | 95.6% | 4.4% | False |
| `difficulty_select` | aligned_partial | `014_after_newgame_click.png` | 354095 | 68.3% | 100.0% | 23.29 | 47.9% | 69.1% | 30.9% | False |
| `settings_basic` | aligned | `010_settings_from_title.png` | 455966 | 88.0% | 100.0% | 39.93 | 23.2% | 45.5% | 54.5% | False |
| `settings_language` | aligned | `012_settings_language.png` | 407233 | 78.6% | 100.0% | 36.69 | 13.6% | 47.0% | 53.0% | False |
| `game_menu` | aligned_partial | `127_ingame_pause4.png` | 411680 | 79.4% | 100.0% | 19.64 | 47.2% | 71.3% | 28.7% | False |
| `game_menu_title_confirm` | aligned_partial | `137_to_title_dlg_b.png` | 457924 | 88.3% | 100.0% | 8.84 | 73.1% | 88.4% | 11.6% | False |
| `search_mode` | aligned_partial | `152_search_talk_d1.png` | 11542 | 2.2% | 5.1% | 87.81 | 0.0% | 6.0% | 94.0% | False |
| `search_level_round_banner` | aligned_partial | `142_continue_load3.png` | 3697 | 0.7% | 0.8% | 25.80 | 80.7% | 82.2% | 17.8% | False |

Pair notes:
- `language_select` -> `002_probe_02.png` (aligned): First-run language select (002_probe_02.png): 15 language buttons + Confirm over black. Corrected pairing (p22 baseline had paired this reference with WB_LanguageSelect screen id mismatch; flow bindings pair 002 with language_select and 012 with settings_language).
- `title_default` -> `006_video_05.png` (aligned): Title screen default state (no save, Continue/Delete Save Data disabled) over a candle-lit background absent from the standalone flow render; opaque candidate pixels are compared.
- `title_has_save` -> `139_title_after_save_b.png` (aligned): Title after autosave (Continue magenta/enabled, Delete Save Data enabled, Ver.1.0.2) over the absent candle-lit background. See findings.title_has_save_visual_change for whether the candidate has_save state currently changes the rendered frame.
- `difficulty_select` -> `014_after_newgame_click.png` (aligned_partial): New Game -> difficulty select (014_after_newgame_click.png): reference is a full composite including starting stats/LEVEL panel; candidate renders WB_DifficultySelect layers only.
- `settings_basic` -> `010_settings_from_title.png` (aligned): Title Settings -> General Settings tab (010_settings_from_title.png). Candidate stack is title + settings; reference also includes the 3D/title backdrop behind the modal.
- `settings_language` -> `012_settings_language.png` (aligned): Title Settings -> Language Settings tab (012_settings_language.png), specifically the Settings Language tab (not the first-run language select modal, fixing the p22 pairing mismatch).
- `game_menu` -> `127_ingame_pause4.png` (aligned_partial): In-game pause menu (127_ingame_pause4.png) with live round stats (84, 6/30, Level 1 Round 2) and a blurred bar scene absent from the candidate main_hud + game_menu stack.
- `game_menu_title_confirm` -> `137_to_title_dlg_b.png` (aligned_partial): Return-to-title confirmation (137_to_title_dlg_b.png) over the pause menu; candidate stack is main_hud + game_menu + settings_confirm without the 3D bar scene.
- `search_mode` -> `152_search_talk_d1.png` (aligned_partial): Search-mode Fam talk dialogue (152_search_talk_d1.png): reference is dominated by character CG and dialogue; candidate renders the main_hud + WB_SearchMode widget overlay only.
- `search_level_round_banner` -> `142_continue_load3.png` (aligned_partial): Continue -> loaded save banner (142_continue_load3.png): candidate is the WB_SearchLevelRoundBanner layer alone over the transparent clear; reference includes the full 3D bar scene and HUD.

Interpretation: `language_select` is fully opaque and matches 86.4% exact / 87.9% near with MAE 13.58 - the
closest pair; `title_default` and `title_has_save` opaque regions are ~82-83% exact (MAE 2.68-3.33) with
translucent 3.3% and transparent ~48% (video/candle background absent); modal screens (`settings_basic`,
`settings_language`, `difficulty_select`, `game_menu`, `search_mode`) are lower because the p02 references
include the 3D bar scene/character CG/round stats behind or behind-and-around the widget stack. Per-scenario
exact numbers are in the table and JSON; all 10 scenarios declare `p02_parity_expected: false`.

### 4. Backend smoke

`language_select` with `--backend d04`: fnv1a64=`0x0768AFDB7CA1861D` vs quad golden `0xA6A1C04DDB761B5C` (`same_fn_as_quad=False`, expected false: different sink), draw_calls=265, live_textures=6, stats={"visited": 70, "texture_quads": 17, "solid_quads": 1, "glyph_quads": 127, "text_blocks": 16, "placeholders": 0, "unresolved": 0, "video_brushes": 0, "material_brushes": 1, "sprite_brushes": 0, "upload_failures": 0, "glyph_page_failures": 0, "glyph_quads_skipped": 0, "text_missing_glyphs": 0, "text_replacement_glyphs": 0, "text_missing_boxes": 0}.

## Changes

Added (all helper-prefixed, new files only):

- `tools/ui/p18_agent36_flow_golden.py` - `capture` (live sequential/threaded golden x2, 15-locale x28 sweep,
  dual-clear p02 matte metrics, d04 smoke, invariant checks, deterministic JSON writer) and offline `check`.
- `analysis/ui/runtime/p18_agent36_flow_golden.json` - committed evidence (`dgps4.p18_agent36_flow_golden/1`).
  No timestamps, no local temp/cache paths; includes SHA-256 provenance of bindings, committed layout JSON
  (101 files), extracted text tables (18 files), font manifest, atlas manifest, texture index, localization
  and the renderer binary digest.
- `tests/ui/test_p18_agent36_flow_golden.py` - offline unit tests (matte metrics synthetic vectors,
  p02 path resolver, input digests, alignment-note coverage) and full evidence-consistency tests; plus an
  opt-in live single-scenario reproduction test gated on `DG_P18_LIVE_FLOW_GOLDEN=1`.
- `docs/ui/p18_agent36_flow_golden.md` - method, full golden/locale/p02 tables, findings, limitations, reproduce commands.
- `reports/helpers/p18-agent-36.md` - this report.

Not modified: `src/ui/**`, `tools/ui/p18_capture_evidence.py`, `tools/ui/build_p18_flow_bindings.py`,
`analysis/ui/runtime/p18_flow_bindings.json`, `src/ui/demo/real_flow_demo.cpp`, CMake files, other helpers.

## Verification

Host build used (owner target, unmodified): `cmake -S repo -B C:/dgps4-a36/build -G Ninja`
`-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc`; `cmake --build C:/dgps4-a36/build --parallel 12`
(g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10).

### `capture` run (win32, real assets from `C:/dgps4-cache/bundle` + `C:/dgps4-cache/analysis/fonts/atlas`, p02 refs from `C:/dgps4-cache/p02_shots`)

```text
[golden] done in 16.6s
[locales] rendering 15 locales x 28 scenarios
[locales] done in 142.8s
[p02] rendering black/white matte pairs for 10 scenarios
[p02] done in 9.0s
[capture] wrote C:\dgps4-a36\repo\analysis\ui\runtime\p18_agent36_flow_golden.json (150530 bytes) in 169.0s; invariants=29/29 failed=[]
```

### `python tools/ui/p18_agent36_flow_golden.py check`

```text
[check] C:\dgps4-a36\repo\analysis\ui\runtime\p18_agent36_flow_golden.json: 29/29 invariants passed; scenarios=28; locales=15; p02_pairs=10
[check] OK
```

### `python tests/ui/test_p18_agent36_flow_golden.py -v` (offline)

```text
test_p02_summary_consistent (__main__.EvidenceTests.test_p02_summary_consistent) ... ok
test_resource_findings_match_golden (__main__.EvidenceTests.test_resource_findings_match_golden) ... ok
test_schema_generator_viewport (__main__.EvidenceTests.test_schema_generator_viewport) ... ok
test_summary_aggregates_match_scenarios (__main__.EvidenceTests.test_summary_aggregates_match_scenarios) ... ok
test_live_single_scenario_reproduces_golden (__main__.LiveGoldenTests.test_live_single_scenario_reproduces_golden) ... skipped 'set DG_P18_LIVE_FLOW_GOLDEN=1 to run live render checks'
test_alignment_notes_cover_bindings_p02_scenarios (__main__.ToolUnitTests.test_alignment_notes_cover_bindings_p02_scenarios) ... ok
test_inputs_digest_keys_and_format (__main__.ToolUnitTests.test_inputs_digest_keys_and_format) ... ok
test_matte_metrics_counts_non_monotonic (__main__.ToolUnitTests.test_matte_metrics_counts_non_monotonic) ... ok
test_matte_metrics_rejects_bad_buffer_length (__main__.ToolUnitTests.test_matte_metrics_rejects_bad_buffer_length) ... ok
test_matte_metrics_synthetic (__main__.ToolUnitTests.test_matte_metrics_synthetic) ... ok
test_resolve_p02_reference_accepts_root_or_shots_dir (__main__.ToolUnitTests.test_resolve_p02_reference_accepts_root_or_shots_dir) ... ok
----------------------------------------------------------------------
Ran 18 tests in 0.160s
OK (skipped=1)
```

### `DG_P18_LIVE_FLOW_GOLDEN=1 DG_P18_DEMO=C:/dgps4-a36/build/bin/dg_ui_real_flow_demo.exe python tests/ui/test_p18_agent36_flow_golden.py -v` (live reproduction)

```text
test_p02_summary_consistent (__main__.EvidenceTests.test_p02_summary_consistent) ... ok
test_resource_findings_match_golden (__main__.EvidenceTests.test_resource_findings_match_golden) ... ok
test_schema_generator_viewport (__main__.EvidenceTests.test_schema_generator_viewport) ... ok
test_summary_aggregates_match_scenarios (__main__.EvidenceTests.test_summary_aggregates_match_scenarios) ... ok
test_live_single_scenario_reproduces_golden (__main__.LiveGoldenTests.test_live_single_scenario_reproduces_golden) ... ok
test_alignment_notes_cover_bindings_p02_scenarios (__main__.ToolUnitTests.test_alignment_notes_cover_bindings_p02_scenarios) ... ok
test_inputs_digest_keys_and_format (__main__.ToolUnitTests.test_inputs_digest_keys_and_format) ... ok
test_matte_metrics_counts_non_monotonic (__main__.ToolUnitTests.test_matte_metrics_counts_non_monotonic) ... ok
test_matte_metrics_rejects_bad_buffer_length (__main__.ToolUnitTests.test_matte_metrics_rejects_bad_buffer_length) ... ok
test_matte_metrics_synthetic (__main__.ToolUnitTests.test_matte_metrics_synthetic) ... ok
test_resolve_p02_reference_accepts_root_or_shots_dir (__main__.ToolUnitTests.test_resolve_p02_reference_accepts_root_or_shots_dir) ... ok
----------------------------------------------------------------------
Ran 18 tests in 0.701s
OK
```

Additional checks performed during development: `python -m py_compile` on tool + tests passed; 10-pair
black/white pre-probe confirmed `language_select` opaque full-frame (transparent=0, translucent=0, opaque=518400)
and `settings_basic`/`title_default` translucent/transparent layers; d04 backend probe confirmed a different
sink hash (quad `0xA6A1C04DDB761B5C` vs d04 `0x0768AFDB7CA1861D`) so equality is not asserted. Full capture
ran on win32 host (2 cores / 4 threads, `--jobs 2`): golden 16.6s, 420 locale renders 142.8s, 10 matte pairs
9.0s, total 169.0s.

## Handoff / Next steps

- **Owner (agent-32) - `has_save` state**: wire the `has_save` visual/state transition on the title screen
  (Continue/Delete Save Data enabled styling and Ver text per p02 `139_title_after_save_b.png`); currently
  `title_default` and `title_has_save` are pixel-identical. Re-capture evidence after the bindings/renderer change.
- **Owner - p02 parity**: use the per-scenario `p02_parity.pairs` numbers as the UI-only baseline. Note
  `language_select` is the only fully opaque pair; other pairs are dominated by absent 3D/movie/CG backgrounds
  and live round stats, so do not use opaque MAE as a pass/fail gate. `mapping` notes flag `aligned` vs
  `aligned_partial` pairings from `p18_flow_bindings.json`.
- **Material/video/sprite brushes**: golden evidence lists every scenario's `material_brush_resources`,
  `video_brush_resources`, `sprite_brush_resources`. Observed: 3 scenarios have material brushes
  (`boot`/`language_select`: `MI_Boot_Fam_ChromaKey`; `choice` x2: `BaseM_T2DArrayAnimation`; 4 total),
  10 scenarios have video brushes (`M_EventScript`), 5 scenarios have glass-sprite brushes
  (`T_GLASS_A_TYPEA_LOOP_0001_Sprite`; 7 total, `game_over` x2). In `src/ui/real/real_screen_renderer.cpp`
  (`draw_brush`) `is_movie_brush` / `is_material_brush` / `is_sprite_brush` increment their counters and
  return false without rasterizing, so those layers are currently absent from frames; rasterizing them
  remains owner/other-helper work. Placeholder/unresolved counters are 0 because these are classified, not
  missing, resources - do not mistake `placeholders=0` for full visual coverage.
- **Recapture rule**: `check` fails if any digested input (bindings, widget layouts, text tables, font manifest,
  atlas manifest, texture index, localization) changes. After owner merges/edits, re-run `capture` with the
  commands in `docs/ui/p18_agent36_flow_golden.md` and commit the refreshed JSON.
- **Merge**: cherry-pick this helper branch's new files; no conflicts with owner paths unless the owner edits
  the same helper-prefixed names (none exist on owner WIP `47c1626`).
- No PS4 hardware claim; all captures are host (win32 quad software sink) evidence.
