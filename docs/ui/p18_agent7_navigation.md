# p18 helper (agent-7) — recovered UMG focus navigation + animation tests

Scope: helper slice on `agent-7/help-p18` (base `ce45240`). Adds
`src/ui/flow/ui_navigation.{h,cpp}` consuming the recovered p44 widget
navigation evidence and hooks it into `ScreenRuntime::move_focus` (only
existing runtime file touched besides both `CMakeLists.txt`). Adds
`src/ui/tests/test_ui_navigation.cpp` with navigation tests and the first
automated tests for `src/ui/flow/ui_animation.cpp` against real extracted
layout JSON. No owner files (`ui_flow_runtime.*`, `build_p18_flow_bindings.py`,
`real_flow_demo.cpp`, `tools/ui/p18_*`, `analysis/ui/runtime/p18_*`,
`docs/ui/p18_*.md`, `reports/tasks/p18.md`) and no other helper files edited.

## Evidence input

`analysis/ui/inputs/p44/ui_nav_rules.json`
(sha256 `493e71edfe2f0023e11ab3a450d67947857ae9179aba3ec418994c40a62fede5`,
34993 bytes, schema `dgps4.rev.ui_nav_rules/1`):

* 14 serialized `UWidgetNavigation` owners across 3 widget blueprints
  (`WB_Title`, `WB_Setting`, `WB_MainGame_BeforeStart_V2`).
* 22 configured directions (Explicit 13, Wrap 4, Stop 1, Custom 4) and
  34 unset directions (engine Escape/bubble default). 13 owners have at least
  one rule; `LanguageButtonPanel` is an extracted `UniformGridPanel` export
  with all four directions unset.
* 5 runtime `SetNavigationRuleExplicit(...)` bytecode calls:
  * `WB_Title` `ExecuteUbergraph_WB_Title` @251 `Button_Discord.Up -> Button_Credits`
    and @294 `Button_Credits.Down -> Button_Discord` — both static, overriding
    the serialized `Button_StreamGuide` targets from the WidgetNavigation export.
  * `WB_MainGame_BeforeStart_V2` @3802 `Left`, @4217 `Right`, @4370 `Right` —
    owner expressions are dynamic `local:CallFunc_Array_Get_Item_1` values
    (`is_local_array_item` for @3802/@4217; @4370 has a static target
    `WB_ChoiseHandItem_Right` but a local-array owner). Not statically applicable.

## API (`ui/flow/ui_navigation.h`)

* `enum class NavDirection { Up, Down, Left, Right }` now lives here (moved from
  `ui_screen_runtime.h`, which includes this header — existing users unchanged).
* `UINavigationRule` (`Escape=0, Explicit=1, Wrap=2, Stop=3, Custom=4,
  CustomBoundary=5, Invalid=6`), `NavigationRuleData`, `NavigationOwnerRules`
  (`directions[4]` indexed by `nav_direction_index`: Up=0 Down=1 Left=2 Right=3),
  `RuntimeNavigationOverride`, `NavigationRuleStats`.
* `NavigationRules`: `load_file`, `parse_document`, `find_owner(package,
  owner_widget, owner_class)`, `effective_rule(package, owner_widget,
  direction)`. Loader validates the schema, duplicate owners, rule names,
  Explicit/Custom targets, configured-vs-unset overlap, EUINavigation enum
  values, and cross-checks the `summary` block when present. Runtime
  `SetNavigationRuleExplicit` overrides take precedence over serialized rules
  only when both owner and target are static (2 static / 3 dynamic here).
* `resolve_navigation(model, focused, direction, rules, can_focus, node_rect)`
  plus `NavigationResolution` / `NavigationTrace`:
  * Walks the focused node's ancestor chain (Slate Escape bubbling) matching
    `package == model.source_asset`, `node.name == owner_widget`, and
    `node.class_name == owner_class` when both are present.
  * First configured rule wins:
    * `Explicit`: finds the outermost widget node named `target_widget`, then
      its first focusable recipient (itself or first focusable descendant such
      as `NavButton` inside `WB_UINavButton_UseImage_C`). Missing/unfocusable
      target -> `TargetUnavailable` (no geometric fallback).
    * `Wrap`: directional search among currently focusable nodes in the rule
      owner's subtree; at the boundary wraps to the opposite extreme, breaking
      ties by perpendicular alignment.
    * `Stop`: consumes the key, focus unchanged.
    * `Custom` / `CustomBoundary`: `CustomBlocked`, recording the recovered
      handler name (never invents a target).
  * Unconfigured directions bubble to the parent; if no ancestor handles the
    key, `ScreenRuntime::move_focus` falls through to the existing
    `WidgetNode.nav` override and then geometric scoring.
* Trace outcomes: `None`, `MovedFirst`, `MovedExplicit`, `MovedWrap`,
  `MovedModelOverride`, `MovedGeometric`, `Stopped`, `CustomBlocked`,
  `TargetUnavailable`; trace carries rule owner, rule, source
  (`serialized` / `runtime_override` / `model` / `geometric`), target, and the
  runtime override bytecode offset.

## ScreenRuntime hook

`ScreenRuntime` gains opt-in `load_navigation_rules`, `set_navigation_rules`,
`clear_navigation_rules`, `has_navigation_rules`, `navigation_rules` and
`last_navigation` (trace of the most recent `move_focus`). Rules are cleared by
`reset_transient_state`, so `load_synthetic` / `load_extracted` reset them;
attach rules after loading a screen. With no rules attached, `move_focus`
behaves exactly as before (all pre-existing tests still pass).

## Verified behaviour on real layouts

* `WB_Title`: Discord Up -> Credits (@251 runtime override, not StreamGuide);
  Credits Down -> Discord (@294 runtime override, not StreamGuide); NewGame
  Up -> Exit; Exit Down -> NewGame; StreamGuide Up/Down/Right -> Credits /
  Discord / NewGame; VerticalBox_0 Right -> DeleteSaveGame and DeleteSaveGame
  Left -> NewGame; Discord Right -> NewGame (VerticalBox_1); NewGame Down ->
  Continue -> Setting -> Exit through VerticalBox_0 Down=Wrap; Exit Up ->
  Setting and Credits Up -> Issue through Up=Wrap; Credits Down -> Discord via
  runtime override instead of VerticalBox_1 boundary wrap; boundary wrap
  itself verified in both directions with the same recovered VerticalBox_0
  rules alone (the explicit NewGame.Up / Exit.Down rules mask it on WB_Title).
  Collapsed `Button_Challenge` and a missing widget both produce
  `TargetUnavailable` with focus unchanged.
* `WB_Setting`: DefaultButton Up = Stop (focus unchanged); Row_Quality Up ->
  DefaultButton; on switcher page 1 Row_VolumeMaster (`Overlay_Root/NavButton`)
  Up -> DefaultButton; Row_VolumeMaster Down has no rule and falls back to
  geometric (lands on Row_VolumeBGM's NavButton); LanguageButtonPanel has no
  configured directions.
* `WB_MainGame_BeforeStart_V2`: `WB_ChoiseHandItem_Right/NavButton` Left/Right
  -> `CustomBlocked` (`CustomNav_ToCard`); after switching `WidgetSwitcher` to
  page 1, `HorizontalBox_1/Card_11/NavButton` Left/Right -> `CustomBlocked`
  (`CustomNav_ToHand`). All three dynamic runtime overrides stay unapplied.
* Animation tests cover `WB_Title` (FadeOut_INST, FadeInV2_INST, BlackIn_INST),
  `WB_InteractInputButton` (FadeIn/FadeOut visibility + opacity),
  `WB_Coin` (ShowChangeValue_INST opacity/transform/visibility),
  `WB_GameMenu` (In_INST linear opacity + transform),
  `WB_MainGame_RunSkill` (Start_Full_INST RenderOpacity + BlurStrength parse
  and sample), `WB_MainGame_SkillCard_Draw` (ChangeToCard_INST gap), plus
  `AnimCurve::sample` Linear/Constant and `visibility_from_eslate_byte`.

## Known gaps / next steps

1. **Custom navigation handlers not reconstructed.** `CustomNav_ToHand`
   (`Card_11`) and `CustomNav_ToCard` (`WB_ChoiseHandItem_Right`) are Blueprint
   delegate bodies; runtime blocks the key and reports the handler name.
2. **Dynamic runtime navigation overrides.** The three
   `WB_MainGame_BeforeStart_V2` calls use local-array items as owners; they need
   the runtime hand/card list to resolve. Loader tracks them as dynamic (3).
3. **Scale-only transform tracks skipped by `ui_animation.cpp`.**
   `parse_widget_animations` only creates a `TransformTrack` when a channel
   array named `Translation` exists. Survey of all 101 layouts / 33 animated
   packages / 77 animations: 83 raw transform tracks, 76 parsed, 7 dropped:
   `WB_Common_Frame.FadeIn_INST/FadeOut_INST` (`Frame`), `WB_GameMenu.In_INST`
   (`WB_Common_Frame`), `WB_GameMenu.Out_INST` (`Root`), `WB_GameOver.FadeIn_INST`
   / `FadeOut_INST` (`Frame`), `WB_MainGame_SkillCard_Draw.ChangeToCard_INST`
   (`Image`, 10 Constant keys on Scale X/Y). Characterisation test:
   `p18_anim_known_gap_scale_only_transform_tracks_are_skipped`.
4. **Multiplicative opacity cannot lift base RenderOpacity 0.** 12 of 94
   `RenderOpacity` tracks across 10 animations target widgets whose layout
   `render_opacity` is `0.0` (e.g. `WB_Title.BlackIn_INST` on `Black` 0->1;
   `WB_Boot.Start_INST` `Fam`/`Attention`; `WB_GameMenu.Exit_INST` `ExitFade`;
   `WB_MainGame_RunSkill` `Dark`/`DarkFade`; `WB_MainGame_SelectGlassGuide`
   `Overlay_Root`; `WB_MainGame_DialogueText` `Image_WaitNext`).
   `apply_animation_state` multiplies `base * scale`, so these remain 0.
   Needs an absolute RenderOpacity override channel.
5. **Root user-widget animation bindings unresolved.** 14 of 139 unique
   binding widget names are user-widget root exports rather than child nodes
   (`WB_Title.FadeOut_INST` -> `WB_Title_C_67`; `WB_Coin.In_INST` ->
   `WB_Coin_C_12`; `WB_AutoSaveToast`, `WB_SearchLevelRoundBanner`, ...).
   `apply_animation_state` reports them in `unresolved_widgets`.
6. **BlurStrength not carried in `LayerAnimationState`.** Parsed and sampleable
   (`WB_MainGame_RunSkill.Start_Full_INST` `BackgroundBlur_27` 0 -> 3.5 -> 0),
   but `sample_animation_state` only emits RenderOpacity and there is no blur
   channel in `LayerAnimationState`/renderer yet.
