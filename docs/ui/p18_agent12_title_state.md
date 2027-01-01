# WB_Title has_save / challenge state wiring (p18, agent-12 helper)

This slice implements the WB_Title state projection recovered by agent-39
(`docs/ui/p18_agent39_title_state.md`, `analysis/ui/runtime/p18_agent39_title_state.json`
on branch `agent-39/help-p18`) in the real runtime, extracted-style parser and
real-asset renderer. It makes `title_default` and `title_has_save` render
different frames by disabling `Button_Continue` when no save exists, and it
applies the recovered `RefreshChallengeButton()` visibility rules.

Base: `origin/agent-32/p18@afb9a24` (`main` at `6ed57ab`). Branch:
`agent-12/help-p18`.

## Recovered rules implemented

| State | Widget effect | Evidence |
| --- | --- | --- |
| `has_save == true` | `Button_Continue` enabled | `DoesSaveDataExist()` -> `Button_Continue.SetIsEnabled(...)`, ExecuteUbergraph L7583 + Clear SaveData branch (only two `SetIsEnabled` calls in WB_Title) |
| `has_save == false` | `Button_Continue` disabled | same site; `title_default` scenario has `has_save=false` |
| `challenge_unlocked == false` | `Button_Challenge` visibility `Collapsed`(1); `ChallengeNewBadge` `Collapsed`(1) | `RefreshChallengeButton()` locked branch |
| `challenge_unlocked == true`, `challenge_new == false` | `Button_Challenge` `SelfHitTestInvisible`(4); `ChallengeNewBadge` `Collapsed`(1) | `RefreshChallengeButton()` unlocked / `IsChallengeNew()==false` |
| `challenge_unlocked == true`, `challenge_new == true` | `Button_Challenge` `SelfHitTestInvisible`(4); `ChallengeNewBadge` `HitTestInvisible`(3) | `RefreshChallengeButton()` unlocked / `IsChallengeNew()==true` |
| `challenge_unlocked` / `challenge_new` missing or null | false | committed bindings have no `challenge_new` key in `initial_state` |
| `Button_DeleteSaveGame` enabled | **not modified** | no recovered `SetIsEnabled` call on this button; left explicitly unresolved |

`apply_title_state()` runs for `WB_Title` layers on:

1. `UiFlowRuntime::mount_layer()` after extracting the widget tree and applying
   current state;
2. `UiFlowRuntime::set_state()` / `clear_state()` for every mounted layer;
3. the end of an accepted `UiFlowRuntime::dispatch()` after its actions (covers
   `flow_09.yes`: `clear_state has_save`, `clear_state has_challenge_save`, `pop`).

The challenge button rule targets `Root/VerticalBox_0/Overlay_Challenge/Button_Challenge`
(falling back to `/NavButton` if the merged root is absent); the badge targets
`Root/VerticalBox_0/Overlay_Challenge/ChallengeNewBadge`. The Continue rule
targets the merged root `Root/VerticalBox_0/Button_Continue`, which expands from
`WB_UINavButton_UseImage` into `SizeBox -> Button(NavButton) -> TextBlock(NavText)`.

## Style parsing and runtime/renderer semantics

- `Button Style` / `WidgetStyle` `DisabledForeground` is parsed by
  `detail::parse_button_disabled_foreground()` only when the Slate color rule is
  absent or `UseColor_Specified`. The template design-time placeholder
  `UseColor_Foreground` with magenta `FF00FF` (`WB_UINavButton_*` class defaults)
  is ignored, not used as a real color.
- For WB_Title buttons the explicit instance `DisabledForeground` is
  `C0C0C0` (serialized linear 0.5271,0.5271,0.5271,1). Expansion transfers the
  instance foreground (or a real class-default foreground) to the inner first
  `Button`, alongside the already-transferred state brushes.
- WB_Title `Button_Continue` and `Button_NewGame` disabled brushes are
  `Base_Button_Normal_` with tint `(0.1,0.1,0.1,0.8)` and
  `(0.45,0.45,0.45,0.8)` respectively.
- `Button_DeleteSaveGame` has an authored `DisabledForeground` (`C0C0C0`) but its
  `Button Style` has no `Disabled` brush (only Normal/Hovered/Pressed). Its
  enabled state is never changed by this slice.

`WidgetNode` gains `bool enabled = true;` plus
`has_text_disabled_color` / `text_disabled_color`.
`ScreenRuntime` gains `set_enabled(path,bool)`, `clear_enabled(path)` and
`node_enabled(idx)`. Effective enabled state is inherited by descendants during
`recompute()`:

- a disabled node stays arranged and drawn at the same rect;
- it is excluded from focus candidates, hit testing, pointer hover/press/click
  and keyboard activation;
- an existing focus/hover/press on a newly disabled widget is cleared;
- `original_enabled_` restores the authored value on `clear_enabled`/reset and
  is trimmed on `clear_appended_children`.

`RealScreenRenderer`:

- `draw_self` for `Button`: a disabled button picks `brush_disabled` when defined
  and never selects hovered/pressed/focus brushes;
- `draw_subtree` propagates a disabled-Button context to its text content;
- `draw_text_block` uses `button_ctx->text_disabled_color` when the button context
  is disabled and a real disabled foreground exists.

## Verification

Host build (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):

```powershell
cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build build\host --target dg_ui_tests --parallel
build\host\bin\dg_ui_tests.exe --out-dir C:\Users\RDP\AppData\Local\Temp\p18a12\ui_test_output
```

Result: `dg_ui_tests: passed=121 failed=0 skipped=0 total=121` (116 baseline
tests + 5 new agent-12 tests). New tests:

- `p18 agent12: WB_Title Button Style DisabledForeground and Disabled brush parse`
- `p18 agent12: disabled nodes stay drawn but are excluded from focus, hit and clicks`
- `p18 agent12: WB_Title state rules for Continue, Challenge button, badge and Delete Save`
- `p18 agent12: flow runtime applies title state on mount, state changes and flow_09.yes`
- `p18 agent12: real renderer draws disabled Continue differently while enabling restores baseline`

Real flow demo (`dg_ui_real_flow_demo`, 960x540, real `C:/dgps4-cache/bundle`
and `C:/dgps4-cache/analysis/fonts/atlas`):

```powershell
cmake --build build\host --target dg_ui_real_flow_demo --parallel
build\host\bin\dg_ui_real_flow_demo.exe --scenario title_default --repo C:\dgps4-a12\repo --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --width 960 --height 540 --out <tmp>\title_default.png --json <tmp>\title_default.json
build\host\bin\dg_ui_real_flow_demo.exe --scenario title_has_save --repo C:\dgps4-a12\repo --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --width 960 --height 540 --out <tmp>\title_has_save.png --json <tmp>\title_has_save.json
```

| Scenario | FNV-1a 64 frame hash | PNG SHA-256 | Stats |
| --- | --- | --- | --- |
| `title_default` (`has_save=false`) | `0x5F5969B650AE75AE` | `72149B12A75AD9428B7EFDB488BF1CD54A2CD6BDCC18BEE90DD9D49EB9EE2D02` | visited 54, texture_quads 12, glyph_quads 119, text_blocks 12, placeholders 0, unresolved 0, video_brushes 1, upload/glyph failures 0, missing glyphs 0 |
| `title_has_save` (`has_save=true`) | `0xCBEC7AA0624A2798` (unchanged owner baseline) | `2E7A7306E8C348D864EAE28A4CE985407A71DAC23122FD9C36AEC10B9D4081FE` | same counts, placeholders 0, unresolved 0, video_brushes 1, failures 0 |

Pixel comparison of the two 960x540 frames: 4,354 changed pixels, bounding box
`(400,341)-(559,368)`, which is entirely inside the Continue button rect
(design `760,668,400,70` scaled 0.5 -> `380,334,580,369`); 0 changed pixels
outside; max channel delta 134. The enabled real-renderer frame in the C++ test
also equals the pre-change baseline hash `0xCBEC7AA0624A2798`, confirming no
enabled-button regression.

## Caveats / remaining work

- `Button_DeleteSaveGame` enabled state remains unresolved (no recovered
  `SetIsEnabled` call); `title_default` therefore only changes Continue. Its
  authored `DisabledForeground` is parsed and ready if a future probe confirms
  the disable rule.
- The `Ver.1.0.2` state label/state-dependent version text and other title
  residual items are not part of this slice.
- Color packing follows the existing renderer convention: serialized linear
  floats are packed directly to RGBA8 (`parse_color_value` ignores `hex`).
  `DisabledForeground` linear 0.5271 therefore packs as ~134/255 rather than
  sRGB `C0C0C0` (192/255). Fixing that is a global linear-to-sRGB policy change,
  intentionally left out of this helper slice.
  - **p88 update (agent-33):** this global fix is now implemented in
    `src/ui/runtime/ui_parse.cpp`: the authored sRGB `hex` is decoded (6-digit
    RRGGBB with float alpha; 8-digit AARRGGBB alpha-first) and raw linear
    r/g/b objects fall back to linear-to-sRGB. `C0C0C0` now parses as 192/255.
    `title_default`/`title_has_save` hashes after the fix are
    `0xC3521084E0878B53` / `0x27E00E9446DA95E8`; see `reports/tasks/p88.md`.
    Note the original capture renders disabled Continue as dimmed pink rather
    than opaque `C0C0C0`; that native disabled-label styling remains a residual.
- Committed `p18_flow_bindings.json` still declares no `challenge_new` key and no
  scenario sets `challenge_unlocked=true`; the rules are implemented and covered
  by C++ tests via `set_state`, but no existing scenario exercises the unlocked
  branch.
- p02 capture parity was not re-measured locally because the p02 reference shots
  are not in this VM's cache; only the deterministic demo hashes and pixel diff
  above are observed here.
- PS4/GNM hardware rendering remains PENDING; verification here is host-only.
