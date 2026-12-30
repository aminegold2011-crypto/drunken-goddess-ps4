# p18 agent-23 — BCS_ButtonGuideGlyph / BCS_ButtonGuideLibrary glyph recovery

## Summary

Recovered the native ButtonGuide glyph lookup and the default `Glyphs` table from
the original shipping executable
(`PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`) and wired it into the extracted-widget runtime and real UI renderer.
The 12 cooked `BCS_ButtonGuideGlyph` widgets now resolve their real PromptFont
glyph text instead of leaving the UMG `TextBlockDefaultValue` placeholder; the
expanded `WB_Common_OperateGuide` items also propagate their instance `Action`
and place promoted `In Text` on `TextBlock_54` as the recovered blueprint does.

## Recovered native behavior (confirmed from exe disassembly)

### Default `Glyphs` TMap

Built by the `BCS_DeveloperSettings_ButtonGuide` CDO constructor at `0x144e4acd0`
(the settings object is reached at `+0x118` via `0x144ceb800(0)`; map at
settings `+0x58`, entry stride `0x50`, key byte `+0`, values at `+0x00`
Keyboard, `+0x10` Xbox, `+0x20` PlayStation, `+0x30` Switch):

| Action | Value | Keyboard | Xbox | PlayStation | Switch |
|---|---|---|---|---|---|
| Menu | 0 | `U+242F` (E2 90 AF) | `U+21FB` (E2 87 BB) | `U+21E8` (E2 87 A8) | `U+21FE` (E2 87 BE) |
| Confirm | 1 | `U+242E` (E2 90 AE) | `U+21D3` (E2 87 93) | `U+21E3` (E2 87 A3) | `U+21D2` (E2 87 92) |
| Select | 2 | `U+2424` (E2 90 A4) | `U+21CE` (E2 87 8E) | `U+21CE` (E2 87 8E) | `U+21CE` (E2 87 8E) |
| Interact | 3 | `U+FF25` (EF BC A5) | `U+21D3` (E2 87 93) | `U+21E3` (E2 87 A3) | `U+21D2` (E2 87 92) |
| Move | 4 | `U+FF37 U+FF21 U+FF33 U+FF24` (EF BC B7 EF BC A1 EF BC B3 EF BC A4, fullwidth `ＷＡＳＤ`) | `U+21F1` (E2 87 B1) | `U+21F1` | `U+21F1` |
| Back | 5 | empty | empty | empty | empty |

The immediate codepoint stores (`mov edx, 0x242f`, `0x21fb`, ... `0x21f1`) were
read directly from the constructor. `Glyphs_Key` is at `0x1478b3f38`,
`GlyphFont` at `0x1478b3f20`, and the class name string at `0x1478baec0`.

### Lookup and dispatch

* `BCS_ButtonGuideLibrary::GetCurrentDeviceFamily` `0x144e4a5e0`: null/template/CDO
  or missing local player returns Keyboard (0). Device ids 0..8 map through the
  jump table to `[Keyboard, Keyboard, Xbox, Xbox, Xbox, PlayStation, Xbox, Xbox, Xbox]`
  (device 5 is PlayStation).
* `GetButtonGuideTextForFamily` `0x144e4a550`: gets the settings object
  (`0x144ceb800(0)+0x118`) and calls helper `0x144e4b7c0` on the map.
* Helper `0x144e4b7c0`: finds the row for the action via `0x144e4b750`
  (`TMap` + `0x58`); missing action returns an empty `FString`. Otherwise selects
  the family slot (`0/1/2/3` -> `+0/+0x10/+0x20/+0x30`, other values -> `+0`),
  then `cmp dword [rdx+8], 1; cmovle rdx, rax` falls back to the Keyboard slot
  whenever the selected `FString` is empty. An empty Keyboard fallback therefore
  stays empty.
* `BCS_ButtonGuideLibrary::GetButtonGuideText` `0x144e4a480`: if action is Move (4)
  and family is Keyboard (0), reads the move-key preset via `0x144db7280` /
  `0x144db7920` and builds the glyph with `MakeMoveKeysGlyph` `0x144e4a760`
  (games keys become fullwidth `A..Z` by subtracting `0x120`; match key appends
  `U+FF0C`; other keys reuse the table fallback). Otherwise it uses the map lookup
  above. The default WASD preset produces `U+FF37 U+FF21 U+FF33 U+FF24`.
* `BCS_ButtonGuideGlyph::SetAction` `0x144e4a3c0` stores the action byte at
  `[this+0x348]` and jumps to `RefreshGlyph` `0x144e4a0f0`.
* `RefreshGlyph` `0x144e4a0f0`: resolves the glyph via `GetCurrentDeviceFamily` +
  `GetButtonGuideText` (or the Move/Keyboard path), assigns it through the
  TextBlock virtual slot `[vtable+0x350]` (`SetText`), and checks
  `FText::IsEmpty` (`0x141205d30`). If empty, it hides the widget via
  `SetVisibility(1)` (Collapsed) after saving the prior visibility in `[+0x369]`
  and setting `[+0x368]=1` (unless already collapsed); if non-empty and previously
  hidden, it restores `[+0x369]` through `[vtable+0x2b0]` and clears `[+0x368]`.
* `BCS_OperateGuideItem::SetAction` `0x144e4bdd0`: stores `Action` in
  `[this+0x328]`, loads its glyph pointer `[this+0x330]`, and tail-jumps to
  `BCS_ButtonGuideGlyph::SetAction`. The blueprint lift for
  `WB_Common_OperateGuideItem` shows `TextBlock_54.SetText(In Text)` only, so
  promoted `In Text` must go to `TextBlock_54`, not to `GlyphText`.

### Schema / enum names

`analysis/input/input_map.json` confirms
`EBCS_ButtonGuideAction {Menu=0, Confirm=1, Select=2, Interact=3, Move=4, Back=5}`
and `EBCS_ButtonGuideDeviceFamily {Keyboard=0, Xbox=1, PlayStation=2, Switch=3}`.
Extracted layouts serialize values as `EBCS_ButtonGuideAction::Back` etc.
The exe rdata strings at `0x14783e081`.. contain `BCS_ButtonGuideAction::<Name>`
without the leading `E`; the parser accepts both forms and bare enum suffixes.

## Host integration

* `src/ui/runtime/ui_button_guide.h/.cpp`: enum values, recovered default table
  (`ButtonGuideGlyphTable::defaults()`), lookup with family/empty fallback,
  `resolve_button_guide_glyph`, action/family string parsers, class predicate.
* `src/ui/runtime/ui_model.h`: additive `WidgetNode` fields
  `has_button_guide_action`, `button_guide_action`,
  `has_button_guide_preview_family`, `button_guide_preview_family` (defaults 0).
* `src/ui/runtime/ui_extracted.cpp`:
  * parses `Action` on `BCS_ButtonGuideGlyph` and `_C` embedded widgets into the
    enum; absent action stays default `Menu = 0` and is distinguished by
    `has_button_guide_action`;
  * preserves `DesignPreviewFamily` when serialized but does not use it for
    runtime resolution;
  * copies an outer `_C` `Action` onto the merged item node and forwards it to
    embedded `BCS_ButtonGuideGlyph` children (native `SetAction` forwarding);
  * excludes `BCS_ButtonGuideGlyph` from promoted-text `text_target` / `first_text`
    selection and stem-name matching, so `In Text` lands on `TextBlock_54`;
  * resolves `resolved_text` for `BCS_ButtonGuideGlyph` from the recovered table
    with Keyboard family, keeping `text.key == "TextBlockDefaultValue"` and the
    original placeholder `TextSpec` untouched.
* `src/ui/real/real_screen_renderer.cpp/.h`: `draw_text_block` now skips the UMG
  default placeholder only when `text.key == "TextBlockDefaultValue"` **and**
  `resolved_text.empty()`. Non-empty ButtonGuide glyphs draw through their real
  `promptfont_Font` at the authored size/color; empty Back glyphs keep the
  previous `default_texts_skipped` accounting.

## Extracted widget coverage (12 packaged glyph widgets)

| Asset | Path | Serialized Action | Host glyph | Font / size | Color | Visibility |
|---|---|---|---|---|---|---|
| WB_Common_OperateGuideItem | `HorizontalBox_22/GlyphText` | Select | `U+2424` | promptfont_Font 30 | `#AAA5AA` | Visible |
| WB_Credits | `Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_DifficultySelect | `Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph` | Back | empty | no override (inherits) | none | Visible |
| WB_GameMenu | `Root/PanelOverlay/Content/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_GameMenu_OpenButton | `RootSize/OpenButton/ContentRow/KeyGlyph` | none (defaults to Menu) | `U+242F` | promptfont_Font 28 | none | Visible |
| WB_InteractInputButton | `CanvasPanel_24/Overlay_31/HorizontalBox_0/KeyGlyph` | Interact | `U+FF25` | promptfont_Font 30 | none | Visible |
| WB_MainGame_HandCheck | `Root/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_MainGame_StatusCheck | `Root/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_Setting | `Root/PanelOverlay/Content/FooterOverlay/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_SoulTrickResult | `Root/PanelOverlay/Content/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_TipsList | `Root/PanelOverlay/Content/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |
| WB_TrickList | `Root/PanelOverlay/Content/BackGuideGlyph` | Back | empty | promptfont_Font 28 | `#262626` | HitTestInvisible |

9 of the 12 are Back (empty in the shipped table), so their placeholder stays
skipped; 3 resolve to real non-empty PromptFont glyphs. All 12 keep raw
`text.key == TextBlockDefaultValue`.

### `WB_Common_OperateGuide` embedded expansion

Three `WB_Common_OperateGuideItem_C` children expand from
`WB_Common_OperateGuideItem`:

| Instance path | Outer Action | Effective GlyphText Action | Glyph | `TextBlock_54` label |
|---|---|---|---|---|
| `HorizontalBox_0/WB_Common_OperateGuideItem` | none | Select (embedded) | `U+2424` | `Select` (embedded design default) |
| `HorizontalBox_0/WB_Common_OperateGuideItem_1` | Confirm | Confirm (forwarded) | `U+242E` | `決定 / 引く` (`In Text` key `C5B84CFB42B4F371E65F2D95ACBBA8A2`) |
| `HorizontalBox_0/WB_Common_OperateGuideItem_2` | Menu | Menu (forwarded) | `U+242F` | `ポーズ` (`In Text` key `D03B96B046FC53AB05A9EB82B2AB1709`) |

### PromptFont coverage

`analysis/fonts/font_atlas_manifest.json` face `promptfont` contains all 16
required codepoints in both baked sizes (`single_q4` tiers 112 and 120, 1,339
mapped glyphs each; TTF source sha256
`a5fe3498acda95c12694ddb5c1b6eccd56a73826977bdda85756b24c7cf0eeb3`, 255,828
bytes; ufont payload sha256 `c406acfe...`). `data/ui/font_manifest.json` maps
wrapper `promptfont_Font` to face `promptfont`. No substitute glyphs are invented.

## Deviations / unresolved (honest status)

* **Device family:** host has no live input device or move-key preset, so runtime
  resolution uses Keyboard (0), matching native behavior for CDO/template/no
  local player. The other families and full table are implemented and unit
  tested for future device integration.
* **Missing Action default:** `WB_GameMenu_OpenButton` omits `Action` in extracted
  properties; host treats it as `Menu (0)`, the zero-initialized native enum
  default at `[this+0x348]`. No explicit CDO constructor store for `Action` was
  observed in the decoded refresh path.
* **Collapse state:** native `RefreshGlyph` collapses an empty glyph and restores
  prior visibility when non-empty. Host keeps nodes non-collapsed and skips
  drawing empty glyph text, preserving existing layout/paint-order and
  `WB_Setting` renderer stats (`default_texts_skipped == 1`, `text_blocks == 44`,
  `glyph_quads == 280`).
* **Native initial block in `RefreshGlyph`** (`0x144e4a10d..0x144e4a1dd`, calls
  `0x144ceb800` / `0x14282dc20` / `0x143d87300` / `0x141621b00` / `0x143d9cfe0`):
  identity and override/preview semantics were not established. Host does not
  emulate it.
* **`DesignPreviewFamily`:** confirmed in reflection schema, but no reference was
  found in the decoded `RefreshGlyph` / `GetCurrentDeviceFamily` /
  `GetButtonGuideText` paths. Parsed and stored only; not used at runtime.
* **Real-asset pixel verification:** agent-23 has no `C:/dgps4-cache/bundle` UI
  packs or PromptFont atlas page binary, so the existing `RealRenderFixture`
  tests self-skip with the missing bundle note. Glyph string/codepoint/font
  resolution and PromptFont atlas manifest coverage are verified; actual
  rasterized glyph pixels await a machine with the real bundle/atlas.

## Evidence files

* `src/ui/runtime/ui_button_guide.h`, `src/ui/runtime/ui_button_guide.cpp`
* `src/ui/runtime/ui_model.h`, `src/ui/runtime/ui_extracted.cpp`
* `src/ui/real/real_screen_renderer.h`, `src/ui/real/real_screen_renderer.cpp`
* `src/ui/tests/test_ui_button_guide.cpp`
* `tools/ui/p18_agent23_button_guide.py` — deterministic generator/checker
* `analysis/ui/runtime/p18_agent23_button_guide.json` — table, addresses, 12
  widget inventory, expansion expectations, PromptFont coverage and blocker list

## Verification

```powershell
python tools/ui/p18_agent23_button_guide.py
python tools/ui/p18_agent23_button_guide.py --check
cmake --build build/host --target dg_ui_tests --config Release
.\build\host\bin\Release\dg_ui_tests.exe --out-dir build\host\ui_button_guide_test_out
```

Observed results on agent-23 (2026-12-30):

* `python tools/ui/p18_agent23_button_guide.py` -> wrote JSON, 12 widgets, 16
  codepoints all covered; `--check` -> `OK: ... is current`.
* Release `dg_ui_tests` -> `passed=95 failed=0 skipped=0 total=95` (baseline was
  91; four new `button_guide` tests pass):
  * `button_guide: recovered default table and lookup fallback semantics`
  * `button_guide: enum parsing mirrors extracted UEnum property strings`
  * `button_guide: all 12 extracted BCS_ButtonGuideGlyph widgets resolve natively`
  * `button_guide: WB_Common_OperateGuide Item expansion routes In Text and propagates Action`
* Existing tests that assert the raw `TextBlockDefaultValue` key on
  `WB_GameMenu` remain unchanged and pass. The `WB_Setting` real-asset renderer
  expectations (line 918-920) are preserved by construction (empty Back still
  hits `default_texts_skipped`); that fixture test self-skips on agent-23 because
  `C:/dgps4-cache/bundle` is absent, as noted above.
