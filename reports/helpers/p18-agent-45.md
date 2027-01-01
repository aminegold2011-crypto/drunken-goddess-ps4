# p18 (helper) — WB_OverkillBonus native widget recovery (agent-45)

## Summary

Recovered the native `BCS_OverkillBonusWidget` child tree, styling, and
show/hide animation controller for `WB_OverkillBonus`, the only UI layout that
failed the p18 renderer audit because its cooked WidgetTree has zero serialized
widgets. The recovered model is built from the shipping exe
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) plus the cooked package's
`widget_blueprint.defaults`, and is wired into `instantiate_extracted_widget`
so `WB_OverkillBonus` now instantiates as a real 4-node widget tree that the
real-asset renderer draws with its real band texture and heading font.

Branch: `agent-45/help-p18`, based on owner `origin/agent-32/p18` @ `47c1626`.
All 97 tests in `dg_ui_tests` pass (0 failed, 0 skipped) including the
real-asset renderer test against the fresh atlas/bundle.

## Findings

### Cooked package (confirmed)

`analysis/ui/layouts/widgets/Bacchus/Art/UI/MainGame/WB_OverkillBonus.json`:

* `schema` `dgps4.ui_widget_layout/1`, zero serialized widget nodes.
* Parent class `BCS_OverkillBonusWidget` (native, 0 Blueprint methods).
* `widget_blueprint.defaults` supplies the runtime properties:
  * `BandBrush`: `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi` (`bc7`, 872x72,
    texture index entry `textures/ui/daialogue/bacchus_gui_01_daialoguebase-02_psd/bacchus_gui_01_daialoguebase-02_fam_obi`).
  * `TextFont`: `Font_Heading` / `Default` / size `20`.
  * `BandPosition`: `(36, 290)`, `BandSize`: `(430, 34)`.
* `analysis/ui/inputs/native/native_ui_evidence.json` (`overkill_bonus`
  entry): commands `BCS_ChobiCommand_ShowOverkillBonus` and
  `BCS_ChobiCommand_HideOverkillBonus`, localized text key `SYS_05BTN_ING_070`
  ("Overkill Bonus").

### Native code (confirmed by pefile/capstone disassembly of the shipping exe)

ImageBase `0x140000000`. Method addresses recovered from the class vtable /
call sites:

* `BCS_OverkillBonusWidget` constructor `0x144d0f480`:
  * `+0x440` `FLinearColor(1,1,1,1)` (white text color, source
    `0x146945580` = `0000803f` x4).
  * `+0x450`/`+0x458` doubles `24.0`, `200.0` (band position).
  * `+0x460`/`+0x468` doubles `300.0`, `40.0` (band size).
  * `+0x470` float `0x3e19999a` = `0.15f` (show duration).
  * `+0x474` float `0xc2f00000` = `-120.0f` (slide offset X).
  * `+0x478` float `0x3e4ccccd` = `0.2f` (hide duration).
  * `+0x480`/`+0x488`/`+0x490` zero vectors; `+0x4a0` word `0` (state flags
    showing/hiding).
  * `+0x330` empty `FSlateBrush`; `+0x3e0` default `FSlateFontInfo`.
* `RebuildWidget` `0x144e75a80`: allocates `CanvasPanel` `"OverkillRoot"`
  (strings at `0x14793f550`, `0x14793f560`), sets root
  `Visibility(HitTestInvisible)`; creates `Overlay` `"OverkillBand"`
  (`0x14793f570`, `0x14793f580`); positions it via a CanvasPanelSlot from
  `BandPosition`/`BandSize`; creates `Image` `"OverkillBackground"`
  (`0x14793f590`, `0x14793f5a0`) with `BandBrush` and, when
  `BandBrush.ResourceObject == null`, `SetColorAndOpacity(0.08, 0.04, 0.02,
  0.85)` (constant pool `0x14793f5e0` = `0ad7a33d 0ad7233d 0ad7a33c 9a99593f`);
  creates `TextBlock` `"OverkillText"` (`0x14793f5b8`) with white color,
  centered justification, and `SetFont(TextFont)` only when
  `TextFont.FontObject != null`. Both children fill the band via Overlay slots;
  text is vertically centered.
* `NativeTick` `0x144e76130`:
  * `+0x4a0` word: first byte `showing`, second byte `hiding`.
  * Show branch (`showing=1`): `elapsed += dt`,
    `a = saturate(elapsed / showDuration)` (1 when duration <= 0),
    `RenderOpacity = a`, `RenderTranslation = (slideOffsetX * (1 - a), 0)`;
    at `a >= 1` clears `showing`.
  * Hide branch (`hiding=1`): `elapsed += dt`,
    `a = saturate(elapsed / hideDuration)`,
    `RenderOpacity = startOpacity * (1 - a)`,
    `RenderTranslation = (startX + (slideOffsetX - startX) * a, startY * (1 - a))`;
    at `a >= 1` clears `hiding` and calls `RemoveFromParent()`.
* Show helper `0x144e762c0`: sets `+0x4a0 = 1` (`showing=1, hiding=0`),
  `elapsed = 0`, `RenderOpacity = 0`,
  `RenderTranslation = (slideOffsetX, 0)`.
* Hide helper `0x144e76320`: sets `+0x4a0 = 0x100` (`showing=0, hiding=1`),
  `elapsed = 0`, snapshots current `RenderOpacity` and `RenderTranslation`;
  if `hideDuration <= 0` immediately removes from parent and clears `hiding`.
* SetText helper `0x144e76380`: forwards the FText to `OverkillText`.
* `BCS_ChobiCommand_ShowOverkillBonus::Execute` `0x144d8a290` (string
  `0x1479396a8` `"ShowOverkillBonus"`): finds the target widget; if absent
  constructs/attaches it, runs the Show helper, then SetText; if present and
  hiding (`+0x4a1 != 0`), runs the Show helper (cancels hide, restarts
  slide-in), then SetText; if present and not hiding, only SetText runs
  (an in-flight show is not restarted). Native command returns false
  (`xor al, al`).
* `BCS_ChobiCommand_HideOverkillBonus::Execute` `0x144d8a200` (string
  `0x1479396d0` `"HideOverkillBonus"`): if the widget is present, runs the
  Hide helper; absent is a no-op. Native command returns false (`xor al, al`).

### Implemented model

* `build_overkill_bonus_model` produces a 4-node `ScreenModel` in pre-order:
  1. `OverkillRoot` — `CanvasPanel`, `HitTestInvisible`.
  2. `OverkillRoot/OverkillBand` — `Overlay`, CanvasPanelSlot at
     `BandPosition`/`BandSize` (constructor defaults `(24,200)/(300,40)`,
     overridden by cooked CDO `(36,290)/(430,34)`).
  3. `OverkillRoot/OverkillBand/OverkillBackground` — `Image`, Overlay fill,
     `BandBrush`; when no brush resource, tinted `(0.08,0.04,0.02,0.85)`.
  4. `OverkillRoot/OverkillBand/OverkillText` — `TextBlock`, Overlay fill /
     vertical center, centered text, white, font from `TextFont` when
     present (`Font_Heading`, size 20), no initial text (SetText supplies it).
* `OverkillBonusController` drives the tree through `ScreenRuntime`:
  detached (root `Collapsed` until Show), `show_command`, `hide_command`,
  `tick(dt)` show/hide interpolation, interrupt/restart from hide,
  zero/negative duration handling, `set_text`, and visibility/opacity/render
  transform sync. `hide_command` returns `true` when the wrapper ran the Hide
  helper on an attached widget and `false` when absent (matching no-op).

## Changes

New files (helper-prefixed slice, no owner logic replaced):

* `src/ui/runtime/ui_native_overkill_bonus.h` — config, model builder,
  controller declarations and exe VA/offset references.
* `src/ui/runtime/ui_native_overkill_bonus.cpp` — CDO defaults parser, 4-node
  model builder, show/hide/tick controller.
* `src/ui/tests/test_ui_native_overkill_bonus.cpp` — 5 unit tests plus 1
  real-asset renderer integration test.
* `reports/helpers/p18-agent-45.md` — this report.

Minimal wiring edits:

* `src/ui/CMakeLists.txt` — `+1` line: adds
  `runtime/ui_native_overkill_bonus.cpp` to `DG_UI_SOURCES`.
* `src/ui/tests/CMakeLists.txt` — `+1` line: adds
  `test_ui_native_overkill_bonus.cpp` to `DG_UI_TEST_SOURCES`.
* `src/ui/runtime/ui_extracted.cpp` — `+10/-1` lines: includes the helper
  header and routes `pkg->asset_name == "WB_OverkillBonus"` to
  `build_overkill_bonus_model` instead of the flat parser, leaving all other
  layouts untouched.

No game data, binaries, or external cache content are committed.

## Verification

Environment: Windows, MSVC 19.44 (Visual Studio 2022 Enterprise vcvars64),
CMake/Ninja, build dir `C:\dgps4-a45\build` configured with
`-DDG_BUILD_TESTS=ON` and real-assets enabled.

1. Build:
   `cmd /c "call \"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat\" >nul && cmake --build C:\dgps4-a45\build --target dg_ui_tests -- -j 8"`
   -> exit 0 (only pre-existing warning `ui_extracted.cpp(482)` C4267).
2. External original cache populated with
   `python bin\ps4-fetch.py ensure` ->
   `CORE READY: C:\dgps4-cache\original` (107 files, sha256 verified,
   `original-ue5-core.zip` removed after extraction).
3. Original exe disassembly independently reproduced with `pefile 2024.8.26`
   + `capstone 5.0.7`: constructor `0x144d0f480`, `RebuildWidget`
   `0x144e75a80`, `NativeTick` `0x144e76130`, helpers `0x144e762c0` /
   `0x144e76320` / `0x144e76380`, commands `0x144d8a290` / `0x144d8a200`,
   strings `OverkillRoot`, `OverkillBand`, `OverkillBackground`,
   `OverkillText`, `ShowOverkillBonus`, `HideOverkillBonus`, and floating
   constants listed above.
4. Real-asset test prerequisites: copied the owner-pipeline products from
   `agent-32` (`C:/dgps4-cache/bundle/packs/ui.dgpack` 71,370,880 B,
   `textures.dgpack` 988,695,040 B, and 47
   `C:/dgps4-cache/analysis/fonts/atlas/font_atlas_NNN.r8` pages) into this
   VM's cache (external scratch, not committed). Without those files the
   integration test prints a skip note and passes; with them present it runs
   the full renderer path.
5. Test run:
   `C:\dgps4-a45\build\bin\dg_ui_tests.exe --out-dir C:\dgps4-a45\build\ui_output`
   -> `dg_ui_tests: passed=97 failed=0 skipped=0 total=97`.
   New cases:
   * `p18_native_overkill_bonus_ctor_defaults_and_cdo_parse` PASS
   * `p18_native_overkill_bonus_model_tree_slots_and_styles` PASS
   * `p18_native_overkill_bonus_runtime_load_and_layout` PASS
   * `p18_native_overkill_bonus_controller_show_tick_hide` PASS
   * `p18_native_overkill_bonus_controller_interrupt_and_zero_durations` PASS
   * `p18_native_overkill_bonus_real_renderer_uses_band_texture_and_heading_font`
     PASS (814 ms with real bundle/atlas): detached renders 0 nodes; mid-show
     renders 4 nodes / 1 texture quad / 0 solid quads / 1 text block / glyph
     quads > 0 / transformed nodes >= 1 / 0 placeholders / 0 unresolved
     brushes / 0 upload or glyph failures / 0 missing glyphs, using 1 texture
     path and the heading font stack; completed show holds identity transform;
     hide animates and completes to detached (0 nodes).

## Handoff / Next steps

* Owner agent-32: rebase/merge `agent-45/help-p18` onto the latest p18
  integration branch. Shared-file edits are limited to two +1 CMake lines and
  the `WB_OverkillBonus` branch in `instantiate_extracted_widget`
  (`src/ui/runtime/ui_extracted.cpp`).
* Remaining integration outside this slice (not wired here to avoid touching
  owner flow files): bind the event-script UI commands `show_overkill_bonus` /
  `hide_overkill_bonus` (already categorized "ui" in
  `event_category_table.inc`) to `OverkillBonusController::show_command` /
  `hide_command` in the flow runtime or mission/UI layer, and supply the
  localized `SYS_05BTN_ING_070` text at show time. The controller is ready for
  that hookup and operates on any `ScreenRuntime` that loaded
  `WB_OverkillBonus`.
* The real-asset integration test depends on external
  `C:/dgps4-cache/bundle/{packs/,}{ui,textures}.dgpack` and
  `C:/dgps4-cache/analysis/fonts/atlas/font_atlas_000.r8`; on machines without
  the derived cache it skips cleanly with a note.
