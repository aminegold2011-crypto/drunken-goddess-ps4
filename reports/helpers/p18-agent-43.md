# p18 helper (agent-43) — PreConstruct template size defaults and promoted FText bindings

## Summary

Helper slice for p18 (owner agent-32), branch `agent-43/help-p18` based on owner
checkpoint `ce45240`. Recovered and implemented two UMG PreConstruct template
behaviours in `src/ui/runtime/ui_extracted.cpp` from the committed Kismet lift
`analysis/ui/umg_bytecode_lift.json`:

1. class-default `SizeBox_0->SetWidthOverride(In Width Override)` /
   `SetHeightOverride(In Height Override)` applied to the five templates whose
   PreConstruct calls those setters — `WB_UINavButton_Text`,
   `WB_UINavButton_NoImage`, `WB_UINavButton_UseImage`,
   `WB_TutorialDialogButton`, `WB_ChoiseSimpleButton` — with per-dimension
   instance override precedence;
2. explicit PreConstruct promoted-FText parameter -> template `TextBlock` node
   bindings, headed by `WB_Common_OperateGuideItem` `TextBlock_54.SetText(In Text)`
   (fixes the 7 replacement CJK glyphs and wrong target in
   `WB_Common_OperateGuide`), plus `WB_CommonButton`, `WB_ChoiseHandItem_Right`,
   `WB_MainGame_Board_Score`, `WB_Setting_TabButton`, `WB_Setting_VolumeRow`
   and the Construct-only `WB_MessageBlackBelt` binding.

Delivered 3 new helper C++ test cases (73/73 host tests pass), a deterministic
Python audit tool with committed derived evidence JSON, its unit test, helper
docs, and one required expectation update in the owner real-renderer test
(`WB_Setting` glyph quads 280 -> 288, explained below).

## Findings

### Bytecode-confirmed PreConstruct SizeBox templates

Scanning all 101 packages in `analysis/ui/umg_bytecode_lift.json` for a
`PreConstruct` entry reaching `SetWidthOverride`/`SetHeightOverride` in
`ExecuteUbergraph_<Widget>` finds exactly these five, each with one width and one
height call site:

| Template | PreConstruct entry | Designer `SizeBox_0` | CDO defaults (`In Width Override` x `In Height Override`) | Embedded `_C` instances |
| --- | ---: | --- | --- | ---: |
| `WB_UINavButton_Text` | 143 | 488.4855 x 200 | 380 x 66 | 23 |
| `WB_UINavButton_NoImage` | 107 | 200 x 200 | 200 x 100 | 16 |
| `WB_UINavButton_UseImage` | 143 | 200 x 200 | 200 x 100 | 11 |
| `WB_TutorialDialogButton` | 143 | 470 x 82 | 469.5 x 81.5 | 5 |
| `WB_ChoiseSimpleButton` | 143 | 488.4855 x 200 | 469.5 x 81.5 | 0 (standalone only) |

55 embedded instances exist across the four hosted templates (20 host assets).
25 instances across 11 assets relied on missing class-default dimensions before
this change, exactly matching agent-40's baseline residual gap
`class_default_size_override_not_applied`: `WB_Choise` 9, `WB_ItemGet` 1,
`WB_LanguageSelect` 1, `WB_LevelUpOk` 1, `WB_MainGame_BeforeStart_V2` 5,
`WB_MainGame_StatusCheck` 1, `WB_Setting` 2, `WB_Setting_Confirm` 2,
`WB_SoulResult` 1, `WB_SoulTrickHelpDialog` 1, `WB_SoulTrickResult` 1.
The audit tool asserts 25 instances / 11 assets from the committed layouts.

Semantics implemented: an instance `In Width Override` / `In Height Override`
wins per dimension; a missing dimension receives the template CDO default.
Examples verified by tests: `WB_Setting` `DefaultButton` 380x66 (no outer
override), `DecideButton` 450x66 (outer width, class height), `BackButton`
310x56 (outer both); `WB_Setting_Confirm` `YesButton`/`NoButton` 469.5x81.5;
`WB_Choise` `NavButtonLeft` 486.2039x100 (outer width, class height) and
collapsed `HelpNav_DrinkDeck` 200x100; `WB_Title` `Button_NewGame` 400x70
(outer both, so its pixel golden is unchanged); standalone template roots take
the class defaults.

### Bytecode-confirmed promoted FText SetText bindings

| Template | Property | Target node | PreConstruct / Construct evidence | CDO default | Host instances |
| --- | --- | --- | --- | --- | ---: |
| `WB_ChoiseHandItem_Right` | `Text_Right` | `TextBox_Right` | PreConstruct entry 1129 -> `goto L190` `TextBox_Right.SetText(Text_Right)` | `XXXXXX` | 1 |
| `WB_Common_OperateGuideItem` | `In Text` | `TextBlock_54` | PreConstruct entry 10 `TextBlock_54.SetText(In Text)` | `選択` (`1750907248CB0D6C326F3F989A7AA8C7`) | 3 |
| `WB_CommonButton` | `In Text` | `TextBlock` | PreConstruct entry 466 -> `goto L10` `TextBlock.SetText(In Text)` | `Accept` (`A1EB91BC4B30455282CC96918C27D3F0`) | 2 |
| `WB_MainGame_Board_Score` | `Name` | `TextBlock_Name` | PreConstruct entry 83 `TextBlock_Name.SetText(Name)` | `FAM` (`FF01A0DE4CA7467046D6C1A44183BEC4`) | 2 |
| `WB_Setting_TabButton` | `LabelText` | `Label` | PreConstruct entry 10 `Label.SetText(LabelText)` | `XXXXX` (`FCD9B97D443196B2DB1882BE1CDB7763`) | 3 |
| `WB_Setting_VolumeRow` | `LabelText` | `Label` | PreConstruct entry 10 `Label.SetText(LabelText)` | absent -> empty FText | 7 |
| `WB_MessageBlackBelt` | `In Text` | `TextBlock_38` | **Construct** entry 61 (not PreConstruct) | absent | 0 |

`WB_Common_OperateGuideItem` design tree has `GlyphText`
(`BCS_ButtonGuideGlyph`, UMG default `Text Block`, key `TextBlockDefaultValue`,
`promptfont_Font`) before `TextBlock_54` (`TextBlock`, design literal `Select`,
`Font_Main`). The previous stem heuristic failed for property `In Text`, fell
back to the first text node (`GlyphText`), and overwrote the controller-glyph
placeholder with the Japanese `In Text` literal using `promptfont`, producing 7
missing/replacement CJK glyphs. The recovered explicit target `TextBlock_54`
now receives CDO `選択` for the plain instance and keeps `決定 / 引く` (key
`C5B84CFB42B4F371E65F2D95ACBBA8A2`) and `ポーズ` (key
`D03B96B046FC53AB05A9EB82B2AB1709`) for the other two; all three `GlyphText`
nodes remain at UMG default `TextBlockDefaultValue` (skipped as default text by
the renderer, not drawn as fake glyphs).

Adding `Name` to `kPromotedTextProps` fixes `WB_MainGame_Board_Score`:
`Score_Fam`/`Score_Player` now copy `SYS_05BTN_BOARD_000` (`FEMME`) and
`SYS_05BTN_BOARD_010` (`YOU`) instead of both drawing the design literal `FAM`
(`glyph_quads` 14 -> 16 in `WB_MainGame_Board`).

An absent serialized CDO FText default is treated as the empty FText, matching
PreConstruct executing `SetText` with the class default property value: the
standalone `WB_Setting_VolumeRow` `Label` design literal `Volume` is cleared
(no embedded host omits `LabelText`; all 7 supply localized keys).
`WB_MessageBlackBelt` has no PreConstruct binding and no embedded instances, so
its Construct-only binding is currently inert; standalone instantiation keeps
design literal `XXXXXXXX`.

Non-simple PreConstruct `SetText` calls observed in the lift and intentionally
not modelled: `WB_CommonDialogue_ForSearch` entry 243
(`InteractPointData.RewardChoiceTitle` / `RewardChoiceDescriptionSub`),
`WB_Title` entry 7726 (`Version.SetText(Switch(...))`), and
`WB_GameOver_StatusUp` entry 737 (`Text_Category`/`Text_Old`/`Text_New` from
`Conv_StringToText`/`Conv_IntToText` temporaries).

### Runtime effects (host `dg_ui_real_demo`, 960x540, real dgpack + font atlas)

`WB_Common_OperateGuide`:

| Metric | Before (agent-40 baseline) | After |
| --- | ---: | ---: |
| `glyph_quads` | 26 | 10 |
| `text_blocks` | 5 | 3 |
| `text_missing_glyphs` / `text_replacement_glyphs` | 7 / 7 | 0 / 0 |
| `default_texts_skipped` | 1 | 3 |
| `font_stacks_used` | `main`, `promptfont` | `main` |
| FNV-1a64 | `0x873D64F63827569D` | `0x925B602175FF658F` |

All 101 layouts rendered through `dg_ui_real_demo --json` (`run_all_after.py`):
100 successful frames and the same one known baseline failure
`WB_OverkillBonus` (`widget document has no widgets`). 13 assets changed:

| Asset | Changed runtime metrics (before -> after) | FNV-1a64 |
| --- | --- | --- |
| `WB_ChoiseHandItem_Right` | glyph 8 -> 6, transformed 9 -> 7, rotated 8 -> 6 (explicit target preserves `Text_Right`) | `0x809DFD88512841D8` -> `0x2EF26A39F61F6248` |
| `WB_Common_OperateGuide` | glyph 26 -> 10, blocks 5 -> 3, missing/replacement 7 -> 0, default skipped 1 -> 3, stacks 2 -> 1 | `0x873D64F63827569D` -> `0x925B602175FF658F` |
| `WB_Common_OperateGuideItem` | glyph 6 -> 2 (CDO `選択` instead of design `Select`) | `0xB66C0782C6A5F1FA` -> `0x844BC181EA31545D` |
| `WB_LanguageSelect` | FNV-only geometry reflow (`DecideButton` 450x66) | `0xBC1B1C95B7936828` -> `0x609E7788FC595906` |
| `WB_MainGame_Board` | glyph 14 -> 16 (`FAM` -> `FEMME` / `YOU`) | `0x6B4551F0E3888976` -> `0xB1BC5DA472544EAE` |
| `WB_MainGame_StatusCheck` | FNV-only geometry reflow (`BackButton` 380x56) | `0x46AFC27559AEE92D` -> `0x73BBD969F3B9321C` |
| `WB_Setting` | glyph 280 -> 288, transformed 0 -> 8 (header/footer buttons 380x66/450x66/310x56) | `0x899979B73F7BDE25` -> `0x0FDF212EE112FA4D` |
| `WB_Setting_Confirm` | FNV-only geometry reflow (`YesButton`/`NoButton` 469.5x81.5) | `0x149C2119CD379ED7` -> `0x68BF2529AE02F83D` |
| `WB_Setting_TabButton` | glyph 3 -> 5 (CDO `XXXXX` vs design `TAB`) | `0x7D343E398B5A5E67` -> `0x1C89882C74098C8E` |
| `WB_Setting_VolumeRow` | glyph 10 -> 4, blocks 4 -> 3 (empty CDO `LabelText` clears standalone `Volume`) | `0x59B4D465B53C0548` -> `0xA4AA0CE84002B4BC` |
| `WB_SoulResult` | FNV-only geometry reflow (`OkButton` 380x56) | `0x13088C4346B2A0EE` -> `0x05732275993C0F33` |
| `WB_SoulTrickHelpDialog` | FNV-only geometry reflow (`OkButton` 380x56) | `0x885B0B4D187A118B` -> `0x4F48643457DCB928` |
| `WB_SoulTrickResult` | FNV-only geometry reflow (`BackButton` 310x56, `OkButton` 380x56) | `0xF072B9BF36B61C0C` -> `0x238887CA2ED03E47` |

Aggregate deltas across the 100 rendered frames: `glyph_quads` 1959 -> 1943
(-16), `text_blocks` 262 -> 259 (-3), `text_missing_glyphs`/
`text_replacement_glyphs` 7 -> 0, `transformed_quads` 372 -> 378 (+6),
`rotated_quads` 33 -> 31 (-2), `default_texts_skipped` 18 -> 20 (+2),
`font_stacks` 91 -> 90 (-1). `placeholders`, `unresolved`, `upload_failures`,
`glyph_page_failures`, `text_missing_boxes` remain 0; `texture_quads` 237,
`solid_quads` 59, `visited` 1405 unchanged. Other hosts with template instances keep
the baseline FNV when instances are collapsed, already supply both outer
overrides, or are positioned without rendered change (e.g. `WB_Choise`,
`WB_LevelUpOk`, `WB_ItemGet`, `WB_MainGame_BeforeStart_V2`, `WB_Title`); the
model assertions for `WB_Choise`/`WB_ItemGet`/`WB_Title` are still verified by
the new tests.

### Owner test expectation change (must be carried on merge)

`src/ui/tests/test_ui_real_renderer.cpp` (owner file) previously asserted
`WB_Setting` `glyph_quads == 280`. With the recovered `WB_UINavButton_Text`
class-default size (380x66 instead of designer 488.4855x200), header/footer
buttons shrink, the settings body reflows, and 8 additional glyph quads
intersect the 960x540 viewport (280 -> 288; `transformed_quads` 0 -> 8; FNV
`0x899979B73F7BDE25` -> `0x0FDF212EE112FA4D`). Updated the assertion to 288 with
an explanatory comment. All other owner tests pass unchanged, including the
title pixel golden.

## Changes

* `src/ui/runtime/ui_extracted.cpp` (+230/-7): added
  `preconstruct_sets_size_override`, `widget_blueprint_defaults`,
  `PreconstructSizeDefaults`, `preconstruct_size_defaults`,
  `PromotedTextTarget`/`kPromotedTextTargets`, `find_promoted_text_target`,
  `preconstruct_text_default`, `apply_document_preconstruct_defaults`; applied
  class-default sizes and explicit/CDO text in `expand_embedded_widgets` and
  standalone `instantiate_extracted_widget`; added `Name` to
  `kPromotedTextProps`.
* `src/ui/tests/test_ui_p18_agent43_preconstruct.cpp` (new): 3 host test cases
  covering embedded template size overrides across 10 host assets, standalone
  template roots, PreConstruct/Construct promoted FText bindings and CDO
  defaults, and `WB_Common_OperateGuide` item/GlyphText behaviour.
* `src/ui/tests/CMakeLists.txt` (+1): register the new test source after
  `test_ui_real_renderer.cpp`.
* `src/ui/tests/test_ui_real_renderer.cpp` (+7/-3): `WB_Setting` expected
  `glyph_quads` 280 -> 288 and comment (owner file; see above).
* `tools/ui/agent43_preconstruct_audit.py` (new): deterministic bytecode +
  layout audit; emits `analysis/ui/runtime/p18_agent43_preconstruct_evidence.json`
  and supports `--check` (12 invariants).
* `analysis/ui/runtime/p18_agent43_preconstruct_evidence.json` (new, 84,280
  bytes, SHA-256
  `791219cbd0aa9e2f5752ffab37c7498afee9023ad60ed11c16393fc2ee5db977`):
  committed derived evidence (input hashes, templates, instances, bindings,
  OperateGuide detail, checks).
* `tests/ui/test_agent43_preconstruct_audit.py` (new): runs the tool with
  `--check` into a temp file and compares the generated JSON to the committed
  evidence.
* `docs/ui/p18_agent43_preconstruct.md` (new): recovery/implementation doc.

No original game files, binaries, media, or secrets were added. `build/` stays
untracked.

## Verification

Toolchain: Python 3.12.10, CMake 3.31.6, MSVC 19.44.35230 (Visual Studio 2022
Enterprise x64), Windows host.

Commands and observed results:

```powershell
python tools\ui\agent43_preconstruct_audit.py --check
# wrote analysis/ui/runtime/p18_agent43_preconstruct_evidence.json
# packages=101 size_templates=5 embedded_instances=55 class_default_reliant=25 assets=11
# checks: 12 passed   (EXIT=0; second run byte-identical)

python -m unittest tests.ui.test_agent43_preconstruct_audit -v
# Ran 1 test ... OK   (EXIT=0)

cmake --build build\ui --config Release --target dg_ui_tests dg_ui_real_demo
# build succeeded; only pre-existing C4267 warning at ui_extracted.cpp(482)

build\ui\bin\Release\dg_ui_tests.exe --out-dir build\ui\test_output
# [ PASS ] p18 agent43: PreConstruct size override class defaults on embedded templates
# [ PASS ] p18 agent43: PreConstruct size defaults apply to standalone templates
# [ PASS ] p18 agent43: PreConstruct SetText target bindings and class-default text
# dg_ui_tests: passed=73 failed=0 skipped=0 total=73   (EXIT=0)

build\ui\bin\Release\dg_ui_real_demo.exe --screen WB_Common_OperateGuide ^
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
  --width 960 --height 540 --json <temp>\guide_final.json
# screen=WB_Common_OperateGuide nodes=16 drawn=16 glyph_quads=10 text_blocks=3
# default_texts_skipped=3 text_missing_glyphs=0 (replacement=0 missing_box=0)
# font_stacks=1 (main) glyph_quads_skipped=0 sink draw_calls=10
# fnv1a64=0x925B602175FF658F
```

The all-assets audit used scratch driver scripts (not committed)
`run_all_after.py` / `compare_after.py` in the session temp dir, invoking
`dg_ui_real_demo --json` for every layout in `analysis/ui/layouts/index.json`
against the same real asset caches (`C:\dgps4-cache\bundle`,
`C:\dgps4-cache\analysis\fonts\atlas`, 47 atlas pages / 48 files), and compared
against the agent-40 baseline audit (`agent40_audit.json`). Result: 101 assets,
100 frames, 1 unchanged failure (`WB_OverkillBonus`), 13 changed assets, aggregate
numbers above. `ctest` in the standalone `build/ui` tree was not used (stale
exe-path config unrelated to this work); the direct test executable includes all
70 pre-existing cases plus the 3 new cases.

## Handoff / Next steps

* Owner/integrator: merge `agent-43/help-p18` on top of `ce45240` (or latest
  `agent-32/p18`) and accept the `WB_Setting` 280 -> 288 expectation update in
  `src/ui/tests/test_ui_real_renderer.cpp`. The one-line insertion in
  `src/ui/tests/CMakeLists.txt` may conflict with other helper slices adding
  test sources; resolve by keeping all additions.
* Re-run the audit doc command and `dg_ui_tests` after merging helper branches
  (especially agent-33 `ui_animation.*` / agent-7 `ui_navigation.*`) to confirm
  73+ tests still pass and the 13-asset runtime delta is stable.
* Unresolved / next probes (honest PENDING, not claimed): native
  `BCS_ButtonGuideGlyph` controller-glyph population for the `GlyphText`
  placeholders (currently UMG default `TextBlockDefaultValue`, skipped by the
  renderer; the OperateGuide guide now draws its three Japanese labels in
  `Font_Main` with 0 missing glyphs); `WB_CommonDialogue_ForSearch`
  `InteractPointData.*` PreConstruct struct-member SetText; `WB_Title` `Version`
  Switch text; `WB_GameOver_StatusUp` computed conv-temp SetText;
  `WB_MessageBlackBelt` Construct-only binding execution if an instance is ever
  added; `WB_OverkillBonus` empty widget document remains a baseline failure.
* PS4 console build/hardware: not exercised by this helper slice (Windows host
  tests and real-asset host renderer only).
