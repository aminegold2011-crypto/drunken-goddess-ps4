# p18-agent-7 — Recovered UMG focus navigation rules + animation tests (helper slice)

## Summary

Helper slice approved by the p18 owner (agent-32): implement the recovered
widget focus navigation rules (`analysis/ui/inputs/p44/ui_nav_rules.json`,
schema `dgps4.rev.ui_nav_rules/1`) as a new standalone module
`src/ui/flow/ui_navigation.{h,cpp}` and wire it into
`ScreenRuntime::move_focus` (`src/ui/runtime/ui_screen_runtime.{h,cpp}`), then
add the first automated tests for `src/ui/flow/ui_animation.cpp` against real
extracted widget layouts. No owner files and no other helper's files were
touched. `dg_ui_tests` grew from 70 to 82 tests (12 new), all passing with 0
failures; the full CMake tree also builds cleanly (`ninja: no work to do` on
re-run).

## Findings

### Recovered navigation evidence (p44)

- `analysis/ui/inputs/p44/ui_nav_rules.json`
  (sha256 `493e71edfe2f0023e11ab3a450d67947857ae9179aba3ec418994c40a62fede5`,
  34993 bytes) contains 14 serialized `UWidgetNavigation` owners across 3
  packages (`WB_Title`, `WB_Setting`, `WB_MainGame_BeforeStart_V2`), with 22
  configured directions: Explicit 13, Wrap 4, Stop 1, Custom 4; 34 directions
  are unset (engine Escape/bubble default). 13 owners have at least one rule;
  `WB_Setting/LanguageButtonPanel` (`UniformGridPanel`) is an exported owner
  with all four directions unset.
- 5 runtime `SetNavigationRuleExplicit` bytecode calls:
  - `WB_Title` (`ExecuteUbergraph_WB_Title`) @251 `Button_Discord.Up ->
    Button_Credits` (enum 2) and @294 `Button_Credits.Down ->
    Button_Discord` (enum 3). Both are static and intentionally override the
    serialized export targets (`Button_StreamGuide` on Up/Down respectively),
    so the runtime call wins over the serialized `UWidgetNavigation` data.
  - `WB_MainGame_BeforeStart_V2` @3802 (Left), @4217 (Right), @4370 (Right)
    use `local:CallFunc_Array_Get_Item_1` owners (`is_local_array_item` true
    for @3802/@4217; @4370 has static target `WB_ChoiseHandItem_Right` but a
    local-array owner). They cannot be resolved statically.
- `WB_Title` serialized rules: `VerticalBox_0` Up/Down Wrap, Left
  `Button_Discord`, Right `Button_DeleteSaveGame`; `VerticalBox_1` Up/Down
  Wrap, Left `Button_NewGame`; `Button_NewGame.Up -> Button_Exit`;
  `Button_Exit.Down -> Button_NewGame`; `Button_StreamGuide` Up/Down/Right
  Explicit to Credits/Discord/NewGame; `Button_DeleteSaveGame.Left ->
  Button_NewGame`; per-button rules on `Button_Credits` record StreamGuide in
  the serialized export (runtime override replaces Down).
- `WB_Setting`: `DefaultButton.Up = Stop`; `Row_Quality.Up ->
  DefaultButton`; `Row_VolumeMaster.Up -> DefaultButton`; no rules on
  `LanguageButtonPanel`.
- `WB_MainGame_BeforeStart_V2`: `WB_ChoiseHandItem_Right` Left/Right =
  `Custom(CustomNav_ToCard)`; `Card_11` Left/Right = `Custom(CustomNav_ToHand)`.

### Behaviour observed on the real layouts (runtime rules attached)

- `WB_Title`: `Button_Discord.Up` moves to Credits with trace source
  `runtime_override` offset 251; `Button_Credits.Down` moves to Discord with
  source `runtime_override` offset 294 (not the serialized StreamGuide edge).
  `Button_StreamGuide` Up/Down/Right move to Credits/Discord/NewGame
  (`serialized`). `Button_NewGame.Up -> Button_Exit`, `Button_Exit.Down ->
  Button_NewGame`, `Button_DeleteSaveGame.Left -> Button_NewGame`,
  `VerticalBox_1.Right -> Button_NewGame` (bubbled from Discord),
  `VerticalBox_0.Left -> Button_Discord`, `VerticalBox_0.Right ->
  Button_DeleteSaveGame` (bubbled from Setting).
- `VerticalBox_0` and `VerticalBox_1` Down/Up Wrap moves vertically through
  their focusable subtree using window geometry: NewGame Down -> Continue ->
  Setting -> Exit; Exit Up -> Setting; Credits Up -> Issue; Discord Down ->
  Twitter -> Issue -> Credits. Credits Down takes the runtime override to
  Discord instead of reaching the Wrap boundary. The real title screen masks
  both Wrap boundaries with explicit NewGame.Up / Exit.Down rules, so boundary
  wrap in both directions was verified by attaching the same recovered
  `VerticalBox_0` rules without per-button rules: Exit Down wraps to NewGame
  and NewGame Up wraps to Exit (`MovedWrap`, owner `VerticalBox_0`).
- Missing/collapsed target: `Button_Challenge` is inside the collapsed
  `Overlay_Challenge` and is not focusable; an explicit edge to it (or to a
  nonexistent widget) returns `TargetUnavailable` with focus unchanged and no
  geometric fallback. `Button_Discord.Left` has no rule and no focusable node
  to the left, so it falls through to geometric scoring and returns false with
  `outcome=None`.
- `WB_Setting`: `DefaultButton.Up` is `Stop` (consumes the key, focus stays,
  `last_navigation().outcome=Stopped`). `Row_Quality.Up -> DefaultButton` and
  (on `UINavSwitcher` page 1) `Row_VolumeMaster/Overlay_Root/NavButton.Up ->
  DefaultButton` are `MovedExplicit` owned by the outer row widgets.
  `Row_VolumeMaster` Down has no rule and falls back to geometric scoring,
  landing on `Row_VolumeBGM/Overlay_Root/NavButton` (`MovedGeometric`,
  source `geometric`). `LanguageButtonPanel` has no configured directions.
- `WB_MainGame_BeforeStart_V2`: focusing `WB_ChoiseHandItem_Right/NavButton`
  (arranged by default at `CanvasPanel_32/WB_ChoiseHandItem_Right/NavButton`)
  and pressing Left/Right returns `CustomBlocked` with handler
  `CustomNav_ToCard`. After `set_switcher_index("CanvasPanel_32/WidgetSwitcher",
  1)`, `HorizontalBox_1/Card_11/NavButton` is focusable and Left/Right return
  `CustomBlocked` with handler `CustomNav_ToHand`. The handler bodies are not
  invented.
- Existing behaviour is unchanged when no rules are attached (all prior tests
  pass). Rules reset on `load_synthetic`/`load_extracted`
  (`reset_transient_state`); callers attach them after loading a screen.

### Animation evidence (`ui_animation.cpp` vs. real layouts)

- `WB_Title` parses 3 animations: `FadeOut_INST` (180001 ticks, 1 opacity
  track on `WB_Title_C_67` 1 -> 0 from 15000 to 75000), `FadeInV2_INST` (72001
  ticks, 14 opacity + 10 translation tracks; `Overlay_StreamGuide` opacity
  reaches 0.5 at frame 54000 / t=0.9s with translation x -50), `BlackIn_INST`
  (60001 ticks, `Black` opacity 0 -> 1; 0.5 at t=0.5s).
- `WB_InteractInputButton`: `FadeIn_INST` (18001 ticks) sets `Overlay_31`
  Visibility `HitTestInvisible` (ESlate byte 3) and opacity 0 -> 1;
  `FadeOut_INST` (15001 ticks) starts `SelfHitTestInvisible` (byte 4) and ends
  `Collapsed` (byte 1) at frame 15000 with opacity 0. Applying to a real
  runtime changes visibility/opacity and restores original values when the
  state is cleared.
- `WB_Coin.ShowChangeValue_INST` (60001 ticks): 1 opacity, 1 transform, 1
  visibility track; at t=0.125s `Overlay_0` opacity 0.5 and translation
  (0, 15); at t=0.25s opacity 1.0 and translation (0, 0); the translation
  section is dropped at t=0.5s; `Money_text_ChangeValue` Visibility byte 4.
- `WB_GameMenu`: 3 animations (In/Out/Exit); `In_INST` (43201 ticks) has 20
  float + 16 transform tracks; `Dim` linear 0 -> 1 at 9000 ticks (0.5 at frame
  4500), `BackgroundImage` linear 0 -> 1 at 10800 ticks, `SoulPanel` opacity
  cubic and translation -24 @31200 -> 0 @42000 (frame 36000 evaluates to
  -10200/729 = -13.9918). `WB_Common_Frame` scale-only track is not parsed.
- `WB_MainGame_RunSkill.Start_Full_INST` (180001 ticks): 2 float tracks —
  `Dark` RenderOpacity and `BackgroundBlur_27` BlurStrength (0 @0, 0 @9000,
  3.5 @50000, 3.5 @129000, 0 @180000). `sample_animation_state` only emits
  `RenderOpacity` into `LayerAnimationState`; BlurStrength is parsed/sampled
  but not carried yet.
- Direct `AnimCurve::sample` Linear/Constant and
  `visibility_from_eslate_byte` (0..4) checks all pass.

### Gaps found in code outside this approved slice (not edited)

1. `src/ui/flow/ui_animation.cpp` skips scale-only transform tracks: a
   `TransformTrack` is created only if the section has a non-empty
   `Translation` channel. Across all 101 layout JSONs (33 animated packages,
   77 animations) there are 83 raw transform tracks, 76 parsed, 7 dropped:
   `WB_Common_Frame.FadeIn_INST/FadeOut_INST` (`Frame`), `WB_GameMenu.In_INST`
   (`WB_Common_Frame`), `WB_GameMenu.Out_INST` (`Root`),
   `WB_GameOver.FadeIn_INST/FadeOut_INST` (`Frame`), and
   `WB_MainGame_SkillCard_Draw.ChangeToCard_INST` (`Image`, 10 Constant keys
   on Scale X/Y). Pinned by characterisation test
   `p18_anim_known_gap_scale_only_transform_tracks_are_skipped`; the parser
   lives outside the agreed helper slice.
2. Opacity is applied multiplicatively (`base * scale` in
   `ui_screen_runtime.cpp`). 12 of 94 `RenderOpacity` tracks target widgets
   whose base `render_opacity` is `0.0` across 10 animations (e.g.
   `WB_Title.BlackIn_INST` on `Black` 0 -> 1, `WB_Boot.Start_INST`
   `Fam`/`Attention`, `WB_GameMenu.Exit_INST` `ExitFade`,
   `WB_MainGame_RunSkill` `Dark`/`DarkFade`, `WB_MainGame_SelectGlassGuide`
   `Overlay_Root`, `WB_MainGame_DialogueText.Image_WaitNext`). Those widgets
   stay at effective 0 under animation until an absolute RenderOpacity
   override channel exists. Verified in the `BlackIn_INST` runtime test.
3. 14 of 139 unique animation binding widget names are user-widget root export
   names not present as nodes in the layout widget list (e.g.
   `WB_Title.FadeOut_INST -> WB_Title_C_67`, `WB_Coin.In_INST ->
   WB_Coin_C_12`). `apply_animation_state` reports them in
   `unresolved_widgets`; no mapping was guessed.

## Changes

New files:

- `src/ui/flow/ui_navigation.h` (208 lines, sha256
  `00b15252e9fc9ecdc238327e90c4e6b7f6a3db65f07761f41c29915cbc347fcb`) —
  `NavDirection`, `UINavigationRule`, `NavigationRuleData`,
  `NavigationOwnerRules`, `RuntimeNavigationOverride`,
  `EffectiveNavigationRule`, `NavigationRuleStats`, `NavigationRules`,
  `NavigationOutcome`, `NavigationTrace`, `NavigationResolution`,
  `parse_nav_direction`/`nav_direction_name`/`nav_direction_index`,
  `parse_ui_navigation_rule`/`ui_navigation_rule_name`,
  `resolve_navigation`.
- `src/ui/flow/ui_navigation.cpp` (819 lines, sha256
  `5c9a2e9aea10992fddd241333e066c9bdf84c703327fa0c67523091fd132e60f`) —
  loader/validator for schema `dgps4.rev.ui_nav_rules/1` and the Slate-style
  resolver (ancestor bubbling by owner widget + class + package, Explicit
  target resolution to first focusable recipient, subtree directional Wrap
  with opposite-extreme boundary, Stop, Custom/CustomBoundary ->
  `CustomBlocked`, `TargetUnavailable`, `Unhandled` fall-through).
- `src/ui/tests/test_ui_navigation.cpp` (1329 lines, sha256
  `965b17096701a5d881cd2772010daa4abe42223b8eba0ec1862e2384c655ad81`) —
  12 test cases (7 navigation, 5 animation).
- `docs/ui/p18_agent7_navigation.md` — API and observed-behaviour reference.
- `reports/helpers/p18-agent-7.md` — this report.

Modified files:

- `src/ui/runtime/ui_screen_runtime.h` — includes
  `ui/flow/ui_navigation.h` (moved `NavDirection` there), adds
  `load_navigation_rules`, `set_navigation_rules`, `clear_navigation_rules`,
  `has_navigation_rules`, `navigation_rules`, `last_navigation` and members
  `navigation_rules_`, `has_navigation_rules_`, `last_navigation_`.
- `src/ui/runtime/ui_screen_runtime.cpp` — `reset_transient_state` resets nav
  state; `move_focus` records a trace and runs `resolve_navigation` when rules
  are attached (Move -> `MovedWrap`/`MovedExplicit`; Stop -> `Stopped`;
  Custom -> `CustomBlocked`; unavailable target -> `TargetUnavailable`;
  Unhandled -> existing model nav override -> `MovedModelOverride` or
  geometric -> `MovedGeometric` / `None`).
- `src/ui/CMakeLists.txt` — added `flow/ui_navigation.cpp` to `DG_UI_SOURCES`.
- `src/ui/tests/CMakeLists.txt` — added `test_ui_navigation.cpp` to
  `DG_UI_TEST_SOURCES`.

## Verification

Build (MSVC 19.44.35230.0, Ninja, Release, C++20):

```
cmd /c 'call "C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul && cmake --build C:\dgps4-cache\build-a7 --target dg_ui_tests --parallel 8'
```

- `dg_ui_tests` compiled and linked cleanly (`ui_navigation.cpp`,
  `test_ui_navigation.cpp`, `ui_screen_runtime.cpp`, `ui_animation.cpp`).
- Full tree build `cmake --build C:\dgps4-cache\build-a7 --parallel 8`
  completed (389/390 steps, relinking `dg_runtime_app_tests.exe`, etc.); a
  re-run reported `ninja: no work to do.`

Tests:

```
C:\dgps4-cache\build-a7\bin\dg_ui_tests.exe --out-dir C:\dgps4-cache\build-a7\ui_test_output
```

Result: `dg_ui_tests: passed=82 failed=0 skipped=0 total=82` (baseline on a7
was 70; +12 new).

New tests:

- `p18_nav_rules_loader_stats_and_effective_rules_match_recovered_input`
- `p18_nav_rules_loader_rejects_malformed_documents_and_parses_helpers`
- `p18_nav_rules_wb_title_runtime_overrides_and_explicit_edges`
- `p18_nav_rules_wb_title_wrap_bubbling_and_boundary`
- `p18_nav_rules_wb_title_horizontal_edges_fallback_and_unavailable_targets`
- `p18_nav_rules_wb_setting_stop_and_banner_explicit`
- `p18_nav_rules_wb_maingame_custom_rules_are_blocked_not_invented`
- `p18_anim_parse_interp_visibility_and_curve_helpers`
- `p18_anim_wb_title_parse_sample_and_apply_to_screen_runtime`
- `p18_anim_wb_interact_visibility_and_wb_coin_transform_sampling`
- `p18_anim_wb_gamemenu_linear_and_wb_runskill_blurstrength`
- `p18_anim_known_gap_scale_only_transform_tracks_are_skipped`

Note: the test run prints `[note] skipped:` lines for font atlas / ui/texture
dgpack files absent on a7 (`C:/dgps4-cache/bundle/...`,
`C:/dgps4-cache/analysis/fonts/atlas/font_atlas_000.r8`); the summary still
reports `skipped=0` (pre-existing behaviour of those tests on this host).
The new navigation and animation tests need only committed JSON inputs via
`DG_UI_REPO_ROOT` and do not skip.

## Handoff / Next steps

- Owner (agent-32): review `ui_navigation.{h,cpp}` + the `move_focus` hook
  and cherry-pick/merge `agent-7/help-p18` (base `ce45240`). To enable
  recovered navigation in a screen flow, call
  `rt.load_navigation_rules(repo_path + "/analysis/ui/inputs/p44/ui_nav_rules.json")`
  after `load_extracted`/`load_synthetic` and consult `rt.last_navigation()`
  for trace/diagnostics.
- Follow-ups outside my slice (concrete blockers, with test evidence):
  1. `ui_animation.cpp`: create `TransformTrack` when `Translation`,
     `Rotation`, `Scale`, or `Shear` channels are non-empty (6 of the 7
     dropped tracks are scale-only; `WB_MainGame_SkillCard_Draw` has scale
     keys with a 0-frame section range, so check whether the recovered
     `ChangeToCard_INST` change is a single-frame snap or a recovery/export
     issue by re-inspecting the cooked UMG asset).
  2. Absolute `RenderOpacity` override semantics for the 12 tracks on
     base-opacity-0 widgets (replaces the additive/multiplicative ambiguity
     and makes `WB_Title.BlackIn_INST`, `WB_MainGame_RunSkill.Dark`, etc.
     render).
  3. Map user-widget root animation bindings (14 names) to the runtime root
     node when `target_widget == user_widget` (currently reported in
     `unresolved_widgets`).
  4. Recover `CustomNav_ToHand` / `CustomNav_ToCard` Blueprint handler bodies
     and the runtime hand/card list needed to resolve the three dynamic
     `WB_MainGame_BeforeStart_V2` `SetNavigationRuleExplicit` calls
     (@3802/@4217/@4370).
  5. Add a BlurStrength channel to `LayerAnimationState` (and renderer) for
     `WB_MainGame_RunSkill` `BackgroundBlur_27`.
- No pending unchecked items in this helper delivery; board validation and
  `helper-done` are recorded after the branch push.
