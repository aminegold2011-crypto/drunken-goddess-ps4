# p18-agent-23 — BCS_ButtonGuideGlyph / BCS_ButtonGuideLibrary recovery (helper slice)

## Summary

Helper slice on p18 (owner agent-32): recovered the native
`BCS_ButtonGuideGlyph` / `BCS_ButtonGuideLibrary` glyph selection and the
default `Glyphs` table directly from the original shipping Windows executable,
then wired the recovered table into the host extracted-widget runtime and real
screen renderer so the 12 cooked `BCS_ButtonGuideGlyph` widgets resolve real
PromptFont glyph strings (instead of leaving the UMG `TextBlockDefaultValue`
placeholder unresolved). The expanded `WB_Common_OperateGuide` items now also
forward their instance `Action` to the embedded glyph and route promoted
`In Text` to `TextBlock_54`, matching the recovered native setter and blueprint
lift.

All work is additive in the helper slice: new module
`src/ui/runtime/ui_button_guide.{h,cpp}`, new test file
`src/ui/tests/test_ui_button_guide.cpp`, deterministic evidence tool/JSON, docs
and this report. Owner files (`src/ui/flow/ui_flow_runtime.*`,
`src/ui/demo/real_flow_demo.cpp`, `build_p18_flow_bindings.py`,
`p18_capture_evidence.py`, owner p18 docs/reports) were not modified. The host
`dg_ui_tests` suite is now 95/95 passing (baseline 91, four new `button_guide`
tests).

## Findings

### Recovered native code and default table

Source binary: `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image
base `0x140000000`.

- `BCS_DeveloperSettings_ButtonGuide` CDO constructor `0x144e4acd0` builds the
  default `Glyphs` TMap (settings `+0x58`, 0x50-byte entry stride, action key at
  `+0`, four FString slots at `+0x00` Keyboard, `+0x10` Xbox, `+0x20`
  PlayStation, `+0x30` Switch). The `mov edx, imm32` stores give:
  - Menu (0): Keyboard `U+242F`, Xbox `U+21FB`, PlayStation `U+21E8`, Switch `U+21FE`.
  - Confirm (1): Keyboard `U+242E`, Xbox `U+21D3`, PlayStation `U+21E3`, Switch `U+21D2`.
  - Select (2): Keyboard `U+2424`, Xbox/PlayStation/Switch `U+21CE`.
  - Interact (3): Keyboard `U+FF25`, Xbox `U+21D3`, PlayStation `U+21E3`, Switch `U+21D2`.
  - Move (4): Keyboard `U+FF37 U+FF21 U+FF33 U+FF24` (fullwidth WASD), Xbox/PlayStation/Switch `U+21F1`.
  - Back (5): empty in all four families.
- `GetCurrentDeviceFamily` `0x144e4a5e0`: device ids 0..8 dispatch via jump table
  to `[Keyboard, Keyboard, Xbox, Xbox, Xbox, PlayStation, Xbox, Xbox, Xbox]`
  (device 5 -> PlayStation); null/template/CDO/no local player -> Keyboard (0).
- Lookup helper `0x144e4b7c0`: row lookup via `0x144e4b750` on map `+0x58`;
  unknown action -> empty string; family index selects `+0/+0x10/+0x20/+0x30`
  (other family index -> `+0` Keyboard); `cmp dword [rdx+8], 1; cmovle rdx, rax`
  falls back to the Keyboard slot whenever the selected family value is empty.
- `GetButtonGuideText` `0x144e4a480` / `GetButtonGuideTextForFamily`
  `0x144e4a550`: Move + Keyboard reads the move-key preset (`0x144db7280` /
  `0x144db7920`) and calls `MakeMoveKeysGlyph` `0x144e4a760` (key string -> chars
  minus `0x120` for `A..Z`, match key appends `U+FF0C`, other keys reuse table
  fallback); otherwise uses the settings map lookup.
- `BCS_ButtonGuideGlyph::SetAction` `0x144e4a3c0` stores
  `[this+0x348]=action` and falls into `RefreshGlyph` `0x144e4a0f0`.
- `RefreshGlyph` resolves the glyph text and assigns it via the TextBlock vtable
  slot `[+0x350]`; on empty `FText` (`0x141205d30`) it records prior visibility
  in `[+0x369]` and sets visibility Collapsed (1) with `[+0x368]=1`; when
  non-empty and previously hidden it restores `[+0x369]` and clears `[+0x368]`.
- `BCS_OperateGuideItem::SetAction` `0x144e4bdd0` stores `[this+0x328]=action`,
  loads glyph pointer `[this+0x330]`, and tail-jumps to
  `BCS_ButtonGuideGlyph::SetAction`; blueprint lift for
  `WB_Common_OperateGuideItem` has `TextBlock_54.SetText(In Text)`.
- `analysis/input/input_map.json` confirms
  `EBCS_ButtonGuideAction {Menu=0, Confirm=1, Select=2, Interact=3, Move=4, Back=5}`
  and `EBCS_ButtonGuideDeviceFamily {Keyboard=0, Xbox=1, PlayStation=2, Switch=3}`.
  Extracted properties use `EBCS_ButtonGuideAction::<Name>`; exe rdata strings
  contain `BCS_ButtonGuideAction::<Name>` (no leading `E`).

### Extracted widget inventory (12 packages, 12 glyph widgets)

All 12 widgets keep raw `text.key == "TextBlockDefaultValue"`; 9 are Back (empty
in the shipped table):

- `WB_Common_OperateGuideItem HorizontalBox_22/GlyphText`: Select -> `U+2424`,
  promptfont_Font size 30, color `#AAA5AA`, Visible.
- `WB_GameMenu_OpenButton RootSize/OpenButton/ContentRow/KeyGlyph`: no serialized
  Action -> default Menu -> `U+242F`, promptfont_Font size 28, Visible.
- `WB_InteractInputButton CanvasPanel_24/Overlay_31/HorizontalBox_0/KeyGlyph`:
  Interact -> `U+FF25`, promptfont_Font size 30, Visible.
- 9 Back glyphs (all resolve empty): `WB_GameMenu`, `WB_TrickList`,
  `WB_MainGame_HandCheck`, `WB_MainGame_StatusCheck`, `WB_SoulTrickResult`,
  `WB_Setting`, `WB_TipsList`, `WB_Credits` (all promptfont_Font size 28, color
  `#262626`, HitTestInvisible) and `WB_DifficultySelect` (no font/color override,
  Visible).
- `WB_Common_OperateGuide` has no glyph itself; its three expanded
  `WB_Common_OperateGuideItem_C` children give: default child Select `U+2424` +
  `TextBlock_54` "Select"; instance `_1` outer Action Confirm -> glyph
  `U+242E` + `決定 / 引く`; instance `_2` outer Action Menu -> glyph `U+242F` +
  `ポーズ`.

### PromptFont coverage

`analysis/fonts/font_atlas_manifest.json` face `promptfont` (single_q4 tiers 112
and 120, 1,339 glyphs per size, source TTF sha256
`a5fe3498acda95c12694ddb5c1b6eccd56a73826977bdda85756b24c7cf0eeb3`) contains
all 16 required codepoints (`U+242F, U+21FB, U+21E8, U+21FE, U+242E, U+21D3,
U+21E3, U+21D2, U+2424, U+21CE, U+FF25, U+FF37, U+FF21, U+FF33, U+FF24, U+21F1`).
`data/ui/font_manifest.json` maps `promptfont_Font -> promptfont`.

### Unresolved / documented blockers

- Host has no live input device / move-key preset: runtime resolves with
  Keyboard (0), matching native CDO/template/no-local-player behavior; table and
  API support all four families and unit tests cover them.
- `WB_GameMenu_OpenButton` missing `Action` is treated as Menu (0), the
  zero-initialized native byte at `[this+0x348]`; no explicit CDO store for Action
  was observed in the decoded refresh path.
- Native `RefreshGlyph` collapses empty Back glyphs; host keeps nodes
  non-collapsed and skips drawing empty text to preserve existing layout/paint
  order and WB_Setting stats (`default_texts_skipped == 1`, `text_blocks == 44`,
  `glyph_quads == 280`).
- Initial native block in `RefreshGlyph` (`0x144e4a10d..0x144e4a1dd`, calls
  `0x144ceb800`/`0x14282dc20`/`0x143d87300`/`0x141621b00`/`0x143d9cfe0`) was not
  identified; preview/override semantics are not emulated.
- `DesignPreviewFamily` is confirmed in reflection schema but not referenced in
  the decoded runtime paths; parsed/stored only, not used for resolution.
- Local machine has no `C:/dgps4-cache/bundle` UI packs or PromptFont atlas page
  binary; real-asset pixel tests self-skip with the missing-bundle note. PromptFont
  manifest coverage is verified, rasterized glyph pixels await a machine with the
  real bundle/atlas.

## Changes

- Added `src/ui/runtime/ui_button_guide.h`: `ButtonGuideAction`,
  `ButtonGuideDeviceFamily`, `ButtonGuideGlyphTable`, default table, lookup,
  resolution helper, enum string parsers, class predicate.
- Added `src/ui/runtime/ui_button_guide.cpp`: recovered UTF-8 table (hex
  escapes codepage-independent), lookup semantics with Keyboard fallback and
  an out-of-range handling, parser implementations.
- `src/ui/runtime/ui_model.h`: additive `WidgetNode` fields
  `has_button_guide_action`, `button_guide_action`,
  `has_button_guide_preview_family`, `button_guide_preview_family`.
- `src/ui/runtime/ui_extracted.cpp`: parse Action for `BCS_ButtonGuideGlyph` and
  `_C` widgets; preserve DesignPreviewFamily; copy outer action onto merged item
  root and forward to embedded glyphs; exclude glyph from promoted-text target
  and stem-name matching; resolve glyph `resolved_text` from the table with
  Keyboard family while keeping raw TextBlockDefaultValue placeholder.
- `src/ui/real/real_screen_renderer.cpp/.h`: draw non-empty placeholder-key
  resolved glyph text through its real font; skip only empty placeholder text
  and keep `default_texts_skipped` accounting.
- `src/ui/CMakeLists.txt`: add `runtime/ui_button_guide.cpp`.
- Added `src/ui/tests/test_ui_button_guide.cpp` (4 tests): full 6x4 table,
  fallback/missing/empty-map edge cases, enum parser, all 12 widgets, and
  WB_Common_OperateGuide expansion/action forwarding/In-Text routing.
- `src/ui/tests/CMakeLists.txt`: register `test_ui_button_guide.cpp`.
- Added `tools/ui/p18_agent23_button_guide.py` and
  `analysis/ui/runtime/p18_agent23_button_guide.json`: deterministic evidence
  and check (`--check`) verifying C++ table against recovered bytes, widget
  inventory, expansion expectations, PromptFont coverage and source hashes.
- Added `docs/ui/p18_agent23_button_guide.md`: full native semantics, table,
  widget mapping, integration details, deviations and verification.
- Added `reports/helpers/p18-agent-23.md` (this report).

No original game files, binaries, fonts, media, secrets, iOS material, or large
dumps are committed.

## Verification

Commands run from `C:\dgps4-a23\repo`:

```powershell
python tools/ui/p18_agent23_button_guide.py
python tools/ui/p18_agent23_button_guide.py --check
cmake --build build/host --target dg_ui_tests --config Release
.\build\host\bin\Release\dg_ui_tests.exe --out-dir build\host\ui_button_guide_test_out
```

Observed outputs:

- Generator: `wrote analysis\ui\runtime\p18_agent23_button_guide.json: 12 glyph
  widgets, 16 codepoints all covered`; `--check`: `OK:
  analysis\ui\runtime\p18_agent23_button_guide.json is current`.
- Release build succeeded; `dg_ui_tests` output:
  `passed=95 failed=0 skipped=0 total=95`.
- New tests all PASS:
  `button_guide: recovered default table and lookup fallback semantics`,
  `button_guide: enum parsing mirrors extracted UEnum property strings`,
  `button_guide: all 12 extracted BCS_ButtonGuideGlyph widgets resolve natively`,
  and `button_guide: WB_Common_OperateGuide Item expansion routes In Text and
  propagates Action`.
- Existing extracted screen/renderer tests remain PASS; the real-asset renderer
  tests print `[note] skipped: C:/dgps4-cache/bundle/{packs/,}{ui,textures}.dgpack
  not present` on agent-23 (release exe is built with real-asset support, but the
  local machine lacks the bundle/atlas page payloads).

## Handoff

- Branch: `agent-23/help-p18` (based on `origin/agent-32/p18` @ `47c1626`),
  additive files only.
- Owner integration: merge/cherry-pick `agent-23/help-p18`; no conflicts with
  owner flow files expected. `ui_extracted.cpp` changes are additive and scoped
  to `Action` parsing, promoted-text exclusion for `BCS_ButtonGuideGlyph`,
  embedded Action forwarding, and final glyph resolution. `real_screen_renderer`
  change is the one-line skip-condition refinement plus comment update.
- Next steps for owner/future helpers:
  - On a machine with `C:/dgps4-cache/bundle` + `analysis/fonts/atlas/*.r8`,
    rerun `dg_ui_tests` (especially `real_screen_renderer: real title and
    settings frames render without placeholders`) to confirm the 9 empty Back
    glyphs remain skipped and `WB_Common_OperateGuide`/`WB_InteractInputButton`
    draw `promptfont_Font` glyphs.
  - If live device-family switching is added to host flow, call
    `resolve_button_guide_glyph(action, family)` or `ButtonGuideGlyphTable::lookup`
    keyed by the current device family; update extracted resolution only when a
    real device source exists.
  - Optionally emulate native collapse/restore in a separate slice after
    reconciling existing layout/paint-order and renderer-stat expectations.
  - Identify the `RefreshGlyph` initial block only if a real runtime override
    path is needed; do not invent `DesignPreviewFamily` runtime semantics.
