# p18 helper (agent-43) — Recovered UMG PreConstruct template semantics

This document records the PreConstruct template behaviour recovered from the
lifted UMG Kismet bytecode (`analysis/ui/umg_bytecode_lift.json`) and implemented
in `src/ui/runtime/ui_extracted.cpp` for task p18. It covers two independent
recoveries:

1. class-default `SizeBox` overrides for the five button/tab templates whose
   PreConstruct calls `SetWidthOverride(In Width Override)` /
   `SetHeightOverride(In Height Override)`;
2. explicit promoted `FText` parameter -> inner `TextBlock` bindings reached
   from PreConstruct, including the `WB_Common_OperateGuideItem` binding that
   fixes the corrupted CJK guide labels in `WB_Common_OperateGuide`.

Evidence is generated deterministically by
`tools/ui/agent43_preconstruct_audit.py` into
`analysis/ui/runtime/p18_agent43_preconstruct_evidence.json` (see
`## Reproduce` below).

## 1. PreConstruct SizeBox overrides

Scanning all 101 packages in the lift for a `PreConstruct` entry that reaches
`SizeBox_0->SizeBox.SetWidthOverride(...)` and
`SizeBox_0->SizeBox.SetHeightOverride(...)` in `ExecuteUbergraph_<Widget>`
yields exactly five packages (12 audit checks verified, including no other
package calls either setter):

| Template | PreConstruct entry | Designer `SizeBox_0` | CDO `In Width Override` x `In Height Override` |
| --- | ---: | --- | --- |
| `WB_UINavButton_Text` | 143 | 488.4855 x 200 | 380 x 66 |
| `WB_UINavButton_NoImage` | 107 | 200 x 200 | 200 x 100 |
| `WB_UINavButton_UseImage` | 143 | 200 x 200 | 200 x 100 |
| `WB_TutorialDialogButton` | 143 | 470 x 82 | 469.5 x 81.5 |
| `WB_ChoiseSimpleButton` | 143 | 488.4855 x 200 | 469.5 x 81.5 |

The designer widget tree keeps placeholder `SizeBox_0` extents; the runtime
values are the CDO parameter defaults in `widget_blueprint.defaults`
(`In Width Override` / `In Height Override`), which the PreConstruct call
passes into `SetWidthOverride` / `SetHeightOverride`.

Implemented semantics (`preconstruct_sets_size_override`,
`preconstruct_size_defaults` in `src/ui/runtime/ui_extracted.cpp`):

* Embedded `_C` instances: an instance-supplied `In Width Override` /
  `In Height Override` promoted property wins per dimension; a missing dimension
  receives the template class default. This mirrors UMG copying instance
  property values over class defaults before PreConstruct runs.
* Standalone instantiation of one of the five templates applies the class
  defaults to the root `SizeBox` (`apply_document_preconstruct_defaults`).
* There are 55 embedded instances of the five templates in the 101 extracted
  layout documents across 4 templates and 20 host assets;
  `WB_ChoiseSimpleButton` has no embedded `_C` instances (standalone only).
* 25 instances in 11 assets previously relied on missing class-default
  dimensions and matched agent-40's `class_default_size_override_not_applied`
  residual gap: `WB_Choise` (9, all `WB_UINavButton_NoImage_C`; also
  `NavButtonLeft` supplies width only), `WB_ItemGet` (1),
  `WB_LanguageSelect` (1), `WB_LevelUpOk` (1),
  `WB_MainGame_BeforeStart_V2` (5), `WB_MainGame_StatusCheck` (1),
  `WB_Setting` (2), `WB_Setting_Confirm` (2), `WB_SoulResult` (1),
  `WB_SoulTrickHelpDialog` (1), `WB_SoulTrickResult` (1).
* `WB_Title` supplies both dimensions on every `WB_UINavButton_UseImage_C`
  instance, so its rendered output is unchanged.

## 2. PreConstruct promoted FText bindings

`ExecuteUbergraph` calls reachable from `PreConstruct` that bind a promoted FText
property to a template `TextBlock` (simple parameter argument) and are modelled
explicitly in `kPromotedTextTargets`:

| Template | Promoted property | Target node | PreConstruct path | CDO default | Host instances |
| --- | --- | --- | --- | --- | ---: |
| `WB_ChoiseHandItem_Right` | `Text_Right` | `TextBox_Right` | entry 1129 -> `goto L190` `TextBox_Right.SetText(Text_Right)` | `XXXXXX` | 1 |
| `WB_Common_OperateGuideItem` | `In Text` | `TextBlock_54` | entry 10 `TextBlock_54.SetText(In Text)` | `選択` (`1750907248CB0D6C326F3F989A7AA8C7`) | 3 |
| `WB_CommonButton` | `In Text` | `TextBlock` | entry 466 -> `goto L10` `TextBlock.SetText(In Text)` | `Accept` (`A1EB91BC4B30455282CC96918C27D3F0`) | 2 |
| `WB_MainGame_Board_Score` | `Name` | `TextBlock_Name` | entry 83 `TextBlock_Name.SetText(Name)` | `FAM` (`FF01A0DE4CA7467046D6C1A44183BEC4`) | 2 |
| `WB_Setting_TabButton` | `LabelText` | `Label` | entry 10 `Label.SetText(LabelText)` | `XXXXX` (`FCD9B97D443196B2DB1882BE1CDB7763`) | 3 |
| `WB_Setting_VolumeRow` | `LabelText` | `Label` | entry 10 `Label.SetText(LabelText)` | absent -> empty FText | 7 |
| `WB_MessageBlackBelt` | `In Text` | `TextBlock_38` | Construct entry 61 `TextBlock_38.SetText(In Text)` (not PreConstruct) | absent | 0 |

Implemented semantics:

* Explicit targets take precedence over the promoted-name stem heuristic and
  over the previous `first_text` fallback.
* `In Text` / `Name` etc. only become `outer.text` when parsed as promoted text
  properties; `Name` was added to `kPromotedTextProps` for
  `WB_MainGame_Board_Score` (FEMME / YOU instead of two `FAM` labels).
* If an instance omits a promoted property whose template PreConstruct calls
  `SetText`, the CDO default is applied; an absent serialized CDO FText default
  is the empty FText (clears the design-time `Volume` literal on the standalone
  `WB_Setting_VolumeRow`). `WB_MessageBlackBelt` is Construct-only, so it is
  inert for standalone instantiation and has no embedded instances.
* The `WB_Common_OperateGuideItem` fix: `In Text` now binds to
  `HorizontalBox_22/TextBlock_54` (class `TextBlock`, font `Font_Main`) instead
  of the `BCS_ButtonGuideGlyph` controller-glyph placeholder `GlyphText`
  (UMG default `Text Block`, key `TextBlockDefaultValue`, `promptfont_Font`).
  In `WB_Common_OperateGuide`, the plain instance receives CDO `選択`, and the
  other two keep their supplied `決定 / 引く` (key
  `C5B84CFB42B4F371E65F2D95ACBBA8A2`) and `ポーズ` (key
  `D03B96B046FC53AB05A9EB82B2AB1709`).

### Observed non-simple PreConstruct SetText calls (not modelled)

The audit also lists PreConstruct-reachable `SetText` calls whose argument is a
struct member or expression rather than a single promoted property. They remain
explicit gaps for a follow-up probe, not guessed:

* `WB_CommonDialogue_ForSearch` entry 243:
  `Text_Heading.SetText(InteractPointData.RewardChoiceTitle)`,
  `Text_Sub.SetText(InteractPointData.RewardChoiceDescriptionSub)`.
* `WB_Title` entry 7726:
  `Version.SetText(Switch(Temp_bool_Variable) { ... })`.
* `WB_GameOver_StatusUp` entry 737: `Text_Category`,
  `Text_Old`, `Text_New` bound to `Conv_StringToText` / `Conv_IntToText`
  temporaries.

## 3. Runtime effect (host real-asset demo, 960x540)

`WB_Common_OperateGuide` before -> after:

| Metric | Before | After |
| --- | ---: | ---: |
| `glyph_quads` | 26 | 10 |
| `text_blocks` | 5 | 3 |
| `text_missing_glyphs` | 7 | 0 |
| `text_replacement_glyphs` | 7 | 0 |
| `default_texts_skipped` | 1 | 3 |
| `font_stacks` | `main`, `promptfont` | `main` |
| FNV-1a64 | `0x873D64F63827569D` | `0x925B602175FF658F` |

The three `GlyphText` nodes keep UMG default `TextBlockDefaultValue` and are
skipped as default text (`default_texts_skipped` 1 -> 3); populating native
`BCS_ButtonGuideGlyph` controller glyphs from the actual input device remains
unrecovered (PENDING, outside this helper slice).

All 101 layouts were rendered through `dg_ui_real_demo --json` (100 successful
frames; the known `WB_OverkillBonus` empty-widget-document failure is unchanged
from baseline). 13 assets changed; aggregate deltas:

| Metric | Before | After |
| --- | ---: | ---: |
| `glyph_quads` | 1959 | 1943 (-16) |
| `text_blocks` | 262 | 259 (-3) |
| `text_missing_glyphs` / `text_replacement_glyphs` | 7 / 7 | 0 / 0 |
| `transformed_quads` | 372 | 378 (+6) |
| `rotated_quads` | 33 | 31 (-2) |
| `default_texts_skipped` | 18 | 20 (+2) |
| `font_stacks` | 91 | 90 (-1) |

`placeholders`, `unresolved`, `upload_failures`, `glyph_page_failures`,
`text_missing_boxes` remain 0; `texture_quads` (237), `solid_quads` (59) and
`visited` (1405) are unchanged.

## 4. Reproduce

```powershell
python tools/ui/agent43_preconstruct_audit.py --check
python -m unittest tests.ui.test_agent43_preconstruct_audit -v
cmake -S src/ui -B build/ui -G "Visual Studio 17 2022" -A x64
cmake --build build/ui --config Release --target dg_ui_tests dg_ui_real_demo
build\ui\bin\Release\dg_ui_tests.exe --out-dir build\ui\test_output
```

The helper C++ tests live in
`src/ui/tests/test_ui_p18_agent43_preconstruct.cpp` (3 test cases). The owner
real-renderer test `src/ui/tests/test_ui_real_renderer.cpp` updates the
`WB_Setting` expected `glyph_quads` from 280 to 288; the comment there explains
the recovered 380x66 header/footer button size and reflow.
