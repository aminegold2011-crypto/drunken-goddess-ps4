# p18 helper (agent-12) - WB_Title has_save / challenge state wiring

## Summary

Helper slice for p18 (owner agent-32), branch `agent-12/help-p18` based on
`origin/agent-32/p18@afb9a24`. It implements the WB_Title widget-state rules
recovered by helper agent-39 (branch `agent-39/help-p18`):

- `Button_Continue.SetIsEnabled(DoesSaveDataExist())` from `Construct` /
  `Clear SaveData` (ExecuteUbergraph L7583);
- `RefreshChallengeButton()`: `challenge_unlocked` toggles
  `Button_Challenge` between `SelfHitTestInvisible` and `Collapsed`;
  `challenge_unlocked && challenge_new` shows `ChallengeNewBadge` as
  `HitTestInvisible`, otherwise `Collapsed`; missing/null state is false;
- `Button_DeleteSaveGame` enabled state is explicitly NOT touched because no
  recovered `SetIsEnabled` call exists for it.

The slice adds runtime enabled/disabled semantics (focus/hit/pointer/click
gating with descendant inheritance, node remains arranged+drawn), parses real
`Button Style` `DisabledForeground`/`Disabled` brushes and transfers them to
expanded inner Buttons, teaches `RealScreenRenderer` to draw disabled Buttons
with their Disabled brush and DisabledForeground, and wires the title-state
projection into `UiFlowRuntime` mount, state changes and accepted dispatches
(`flow_09.yes` clears `has_save` then pops -> Continue re-disabled).

Result: 5 new C++ tests, `dg_ui_tests` 121/121 passing (116 baseline + 5), and
`title_default` now renders differently from `title_has_save`
(`0x5F5969B650AE75AE` vs unchanged baseline `0xCBEC7AA0624A2798`), with all
4,354 changed pixels inside the Continue button rect and zero
placeholder/unresolved counters.

## Findings

- WB_Title `Button_Continue` (expanded `WB_UINavButton_UseImage_C`) has:
  - instance `Button Style` `Disabled` brush `Base_Button_Normal_` tint
    linear `(0.1,0.1,0.1,0.8)`;
  - `DisabledForeground` `SpecifiedColor (0.5271,0.5271,0.5271,1)` =
    `C0C0C0` (`ColorUseRule::UseColor_Specified`).
  Instance style was parsed on the outer node but expansion replaced the merged
  root with the template root and only transferred brushes + default/nav colors
  to the inner Button. The new parser also reads `DisabledForeground` from
  `Button Style`/`WidgetStyle` and transfers instance (or real class-default)
  disabled foreground to the inner first Button.
- Template class defaults (`WB_UINavButton_Text` / `_UseImage`) encode
  `DisabledForeground` as `FF00FF` with `ColorUseRule::UseColor_Foreground`,
  which is a design-time "inherit foreground" placeholder, not a color. The
  parser rejects non-`UseColor_Specified` rules so the magenta placeholder never
  reaches rendering.
- `Button_DeleteSaveGame` has `DisabledForeground` `C0C0C0` and
  `TextDefaultColor 595959` / `TextNavigatedColor 000000`, but its style has no
  `Disabled` brush (only Normal/Hovered/Pressed). Its enabled state stays
  untouched and is still a known residual pending a native probe.
- `WidgetNode` had no enabled flag; `ScreenRuntime` had no enabled overrides;
  `RealScreenRenderer` never selected `brush_disabled` and always used
  default/nav text colors. `p18_flow_bindings.json` has no `set_enabled` op and
  no `challenge_new` key, so `read_title_state` treats missing/null keys as
  false.

## Changes

New helper-prefixed files:

- `src/ui/flow/ui_title_state_agent12.h/.cpp`: `TitleStateSnapshot`,
  `read_title_state()`, `is_title_screen()`, `apply_title_state()` with the
  recovered Continue + challenge button/badge rules and DeleteSave untouched.
- `src/ui/tests/test_ui_p18_agent12_title_state.cpp`: 5 test cases covering style
  parse/transfer, enabled gating and draw preservation, all state rule branches,
  flow integration (`title_default`, `title_has_save`, state updates,
  `title.delete_save` -> `settings_confirm.yes`/`flow_09.yes`), and an optional
  real-asset renderer test (skips cleanly when external assets are absent).
- `docs/ui/p18_agent12_title_state.md`: implementation/evidence doc (this
  report is its delivery counterpart).

Additive edits to existing files (minimal wiring, no owner-file rewrites):

- `src/ui/runtime/ui_model.h`: `WidgetNode::enabled = true`,
  `has_text_disabled_color`, `text_disabled_color`.
- `src/ui/runtime/ui_screen_runtime.h/.cpp`: `set_enabled`, `clear_enabled`,
  `node_enabled`, effective-enabled computation in `recompute()`, exclusion
  from focus/hit/pointer/activation, focus/hover/press clearing on disable,
  override preservation across `clear_appended_children` and reset.
- `src/ui/runtime/ui_parse.h/.cpp`: `parse_button_disabled_foreground()`.
- `src/ui/runtime/ui_extracted.cpp`: parse `DisabledForeground` from
  `WidgetStyle`/`Button Style`; extract class-default foreground; transfer to
  the expanded inner Button during embedded expansion.
- `src/ui/real/real_screen_renderer.cpp`: disabled Button uses `brush_disabled`
  (when defined), never hover/pressed/focus; text subtree receives disabled
  Button context and uses `DisabledForeground`.
- `src/ui/flow/ui_flow_runtime.cpp`: include helper header; apply title state
  in `mount_layer`, `set_state`, `clear_state`, and at the end of accepted
  `dispatch()` results.
- `src/ui/CMakeLists.txt`: add `flow/ui_title_state_agent12.cpp` to `dg_ui`.
- `src/ui/tests/CMakeLists.txt`: register new test file.

## Verification

Build (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):

```powershell
cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build build\host --target dg_ui_tests --parallel
cmake --build build\host --target dg_ui_real_flow_demo --parallel
```

Tests:

```powershell
build\host\bin\dg_ui_tests.exe --out-dir C:\Users\RDP\AppData\Local\Temp\p18a12\ui_test_output
```

Observed: `dg_ui_tests: passed=121 failed=0 skipped=0 total=121`. All 5 new
agent-12 tests pass; existing 116 tests (including owner flow/runtime/nav/
renderer tests and agent-43 tests) pass. Note: the first test run had 3 failures
-- the new test incorrectly asserted disabled style on the merged outer SizeBox
root (style is transferred to inner `NavButton`), used an invalid synthetic JSON
schema, and `test_d04_render_sink` failed only because the temp `--out-dir` did
not exist. After correcting the test and creating the output directory, the full
run is 121/121.

Real flow demo commands:

```powershell
build\host\bin\dg_ui_real_flow_demo.exe --scenario title_default --repo C:\dgps4-a12\repo --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --width 960 --height 540 --out C:\Users\RDP\AppData\Local\Temp\p18a12\demo\title_default.png --json C:\Users\RDP\AppData\Local\Temp\p18a12\demo\title_default.json
build\host\bin\dg_ui_real_flow_demo.exe --scenario title_has_save --repo C:\dgps4-a12\repo --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --width 960 --height 540 --out C:\Users\RDP\AppData\Local\Temp\p18a12\demo\title_has_save.png --json C:\Users\RDP\AppData\Local\Temp\p18a12\demo\title_has_save.json
```

Observed outputs:

- `title_default`: FNV-1a64 `0x5F5969B650AE75AE`; PNG SHA-256
  `72149B12A75AD9428B7EFDB488BF1CD54A2CD6BDCC18BEE90DD9D49EB9EE2D02`;
  stats visited 54, texture_quads 12, glyph_quads 119, text_blocks 12,
  placeholders 0, unresolved 0, video_brushes 1, upload/glyph failures 0,
  missing glyphs 0.
- `title_has_save`: FNV-1a64 `0xCBEC7AA0624A2798` (equals owner baseline,
  proving enabled rendering is unchanged); PNG SHA-256
  `2E7A7306E8C348D864EAE28A4CE985407A71DAC23122FD9C36AEC10B9D4081FE`;
  same clean stats.
- Pixel diff between the two 960x540 PNGs: 4,354 changed pixels, bbox
  `(400,341)-(559,368)` (entirely inside Continue rect `380,334,580,369` at
  0.5 scale), 0 changed pixels outside, max channel delta 134.
- The real-renderer unit test independently renders disabled vs enabled title
  and asserts disabled hash differs while enabled hash is the baseline
  `0xCBEC7AA0624A2798`.

Not verified here: p02 reference-capture parity (external screenshots not in
this VM cache), Delete Save disabled behavior (not recovered), PS4 console
(GNM path remains host-only/PENDING).

## Handoff / Next steps

- Owner: merge `agent-12/help-p18` on top of `afb9a24` (new helper files + small
  additive edits listed above), rebuild host tests/demo, and refresh
  `p18_capture_evidence.py`, `p18_agent36_flow_golden.py`, and agent-29 parity
  tables. Owner docs/report should then replace the "title_default and
  title_has_save are pixel-identical" residual with the new hashes and note
  `title_default` Continue is now disabled-styled.
- Remaining title-specific gaps: `Button_DeleteSaveGame` enabled rule (needs
  native/runtime subsystem-state probe or further bytecode evidence),
  `Ver.1.0.2`/state label, and p02 residual (logo tone etc.).
- Global color pipeline caveat: `DisabledForeground` `C0C0C0` is serialized
  linear 0.5271 and currently packed directly to RGBA8 (~134) like all other
  parsed colors; a global linear-to-sRGB policy change is needed for exact
  authored display tones and was intentionally not mixed into this helper slice.
- Committed bindings declare no `challenge_new` key and no scenario sets
  `challenge_unlocked=true`; if owner adds scenarios, the implemented rules
  already react to `set_state` changes and default missing/null `challenge_new`
  to false.
- PS4/GNM console verification remains PENDING (host software sink evidence only).
