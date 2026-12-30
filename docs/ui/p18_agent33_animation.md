# p18 helper agent-33 — UMG widget animation playback gaps closed

Base branch: `origin/agent-32/p18` @ `ce45240` (owner branch was not pushed
past `ce45240` during this slice; local owner WIP `ui_flow_runtime.{h,cpp}` was
read over SSH to keep the API compatible). Helper branch: `agent-33/help-p18`.

## Scope

Recovered UMG `WidgetAnimation` playback in `src/ui/flow/ui_animation.{h,cpp}`
and the runtime properties it drives in `src/ui/runtime/ui_screen_runtime.{h,cpp}`.
Every claim below is derived from the committed original layout extraction
(`analysis/ui/layouts/widgets/**/*.json`, 101 layouts, 1,028 widgets), which
the owner's flow runtime and `p18_flow_bindings.json` consume. No game binaries
were needed or read for this slice.

Deterministic evidence: `analysis/ui/runtime/p18_agent33_animation_audit.json`
(15,654 bytes, sha256
`1b3fd0c3d1fe7d02e29817863fb17e59ee3c0c7bbf038a634431d751ad55e040`), produced
by `tools/ui/p18_agent33_animation_audit.py`, tested by
`tests/ui/test_p18_agent33_animation_audit.py`, plus 9 C++ tests in
`src/ui/tests/test_ui_animation.cpp`.

## Recovered animation inventory (101 layouts)

| Metric | Count |
| --- | --- |
| Layouts / widgets | 101 / 1,028 |
| Layouts with animations | 33 |
| WidgetAnimations | 77 |
| Empty animations in source | 1 (`WB_Coin` `Out_INST`, zero bindings) |
| Animation bindings | 139 |
| Tracks | 183 = 97 `MovieSceneFloatTrack` + 83 `MovieScene2DTransformTrack` + 3 `MovieSceneByteTrack` |
| Float properties | `RenderOpacity` 94, `BlurStrength` 3 |
| Transform channel combos | `Translation` only 32, `Translation+Rotation+Scale+Shear` 44, `Scale` only 7 |
| Keys | 829 (783 Cubic, 22 Linear, 20 Constant; 4 Byte keys carry no interp) |
| Tangents | 825 keys `RCTM_Auto`; 23 keys have tangent fields |
| Easing refs | 183 sections `ease_in=EaseInFunction`, 183 `ease_out=EaseOutFunction` |
| Tick resolution | 485 channel curves, all `60000` ticks/s |
| Playback range | 77/77 `Inclusive -> Exclusive`, 6,001..330,001 ticks |

## Gaps closed

1. **Scale-only 2D transform sections (7).** The parser required a
   `Translation` channel. It now accepts any of `Translation`/`Rotation`/
   `Scale`/`Shear`, prunes empty tracks, and reads the tick resolution from
   whichever channel exists. Sections recovered:
   `WB_Common_Frame` `FadeIn_INST`/`FadeOut_INST` `Frame` (1.06↔1.0),
   `WB_GameMenu` `In_INST` `WB_Common_Frame` (1.05→1.0), `WB_GameMenu`
   `Out_INST` `Root` (1.0→0.97), `WB_GameOver`
   `FadeIn_INST`/`FadeOut_INST` `Frame` (1.06↔1.0), and
   `WB_MainGame_SkillCard_Draw` `ChangeToCard_INST` `Image` (10 constant keys
   from scale 1.39×0.4 to 1.0×1.0).
2. **14 UserWidget-root bindings.** Names such as `WB_Title_C_67`,
   `WB_AutoSaveToast`, `WB_SearchLevelRoundBanner`, `WB_Choise_C_3`,
   `WB_Coin_C_12`, `WB_GameOver_StatusUp_C_21`, `WB_MainGame_DrawCard_C_5`,
   `WB_MainGame_DrinkResult_Number_C_3`, `WB_MainGame_RountTurnCount_C_15/_35`,
   `WB_MainGame_DialogueText`/`WB_MainGame_Dialogue_C_24/_48` are flagged
   `is_root_widget` in `animation_bindings[]`. The parser now remaps any
   binding whose name is not a widget node of the same layout, and is flagged
   `is_root_widget`, to the document's `root_widget` node (which is not always
   `Root`: `CanvasPanel_12`, `Overlay_24`, `Overlay_18`, `Overlay_0`, ...).
   Result: 0 unresolved track targets across all 183 tracks.
3. **Absolute `RenderOpacity` on base-0 widgets (12 tracks, 8 distinct widgets).**
   UMG float tracks assign the property; they do not multiply the authored
   value. Multiplying could never show widgets authored `render_opacity=0`:
   `WB_Title/Black`, `WB_Boot/Fam`, `WB_Boot/Attention`,
   `WB_GameMenu/ExitFade`, `WB_MainGame_RunSkill/Dark` (3 animations),
   `WB_MainGame_RunSkill/DarkFade` (2 animations),
   `WB_MainGame_SelectGlassGuide/Overlay_Root` (2 animations),
   `WB_MainGame_DialogueText/Image_WaitNext`. `ScreenRuntime` gains
   `set_render_opacity`/`clear_render_opacity`; the layout engine now uses the
   override as the node's own opacity (`parent_opacity * override`).
   `LayerAnimationState` gains `opacity` (absolute) while `opacity_scale`
   stays populated as the multiplicative product for backward compatibility
   with owner WIP and agent-7 tests; `apply_animation_state` prefers `opacity`.
4. **`BlurStrength` channel (3 tracks).** `sample_animation_state` previously
   dropped non-`RenderOpacity` float tracks. It now fills
   `LayerAnimationState::blur_strength` and `apply_animation_state` drives
   `ScreenRuntime::set_blur_strength`/`clear_blur_strength` on the
   `BackgroundBlur` node (`WB_MainGame_RunSkill` `BackgroundBlur_27`:
   `Start_Full_INST` 0→3.5→0, `Start_INST` 0→3.5, `Finish_INST` 3.5→0;
   authored widget properties are empty, so the base value is 0).
5. **Constant-key boundary and single-channel curves.** `AnimCurve::sample`
   used closed intervals `[a,b]`, so a sample exactly on a key returned the
   previous key's value. It now uses half-open `[a,b)` with the exact last key
   clamped, matching `RCIM_Constant` step keys in
   `WB_MainGame_SkillCard_Draw` (verified at 0/6000/18000 ticks) and all
   linear/cubic segments. The single-channel Translation curve
   (`WB_MainGame_SkillCard` `Error_INST` `Overlay_13`, 0→10→0) parses and
   applies with `translation.y=0`; `WB_Boot` `Start_INST` rotation 0→90°
   applies too.
6. **Visibility tracks (3).** Already parsed; verified end-to-end through
   `SampleAnimationState` + `apply_animation_state` with
   `WB_InteractInputButton` `FadeOut_INST` `Overlay_31` (4 → 1 Collapsed) and
   `WB_Coin` `ShowChangeValue_INST` (4).

## Remaining gaps / limits (not invented)

- **Shear**: 44 transform sections carry `Shear` channels, but all recovered
  key values are 0 and no extracted widget has a non-zero
  `RenderTransform.Shear` property. `RenderTransformData` in
  `src/ui/runtime/ui_types.h` has no shear fields and the real renderer's
  `local_render_transform` does not apply shear. No formula was invented; if a
  future non-zero source is found, add shear fields and verify against UE
  Slate layout math.
- **Tangents / easing**: keys store `RCTM_Auto` (825) with 23 explicit tangent
  fields, and sections reference built-in easing functions (`EaseInFunction` /
  `EaseOutFunction`). The current sampler uses the existing clamped monotone
  Hermite auto-tangent approximation (unit-tested against the recovered
  constant/linear keys and monotone opacity keys); exact UE cubic-bezier
  easing for explicit tangent fields remains an approximation. No observed
  key uses a non-zero tangent value (all stored tangent fields are `0.0001`).
- **Playback range exclusivity**: all 77 ranges are `Inclusive -> Exclusive`;
  the parser keeps `[start_frame, end_frame]` with `duration = end - start`, a
  one-tick difference at most. Keys end at `end_frame - 1`, so sampling at
  `duration` clamps to the last key exactly.
- **Owner WIP not on origin**: `origin/agent-32/p18` is still `ce45240`
  (owner flow runtime/bindings uncommitted on a32). This helper branch is
  based on `ce45240`; `LayerAnimationState::prev_state` and
  `unresolved_anim_widgets` in the owner WIP remain source compatible.
- **PS4 console**: host x86-64 tests only; no PS4 hardware run (console-PENDING).

## Verification commands

```powershell
# C++ build + tests (standalone src/ui build, MinGW g++ 14.2.0, Ninja)
cmake -S src/ui -B C:\dgps4-a33\build\ui33 -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build C:\dgps4-a33\build\ui33 --target dg_ui_tests
C:\dgps4-a33\build\ui33\bin\dg_ui_tests.exe --out-dir C:\dgps4-a33\build\ui33\test_output
# -> dg_ui_tests: passed=79 failed=0 skipped=0 total=79 (70 baseline + 9 new p18_agent33_*)

# Audit evidence + tests (stdlib Python 3.12)
python tools/ui/p18_agent33_animation_audit.py audit --repo .
python tools/ui/p18_agent33_animation_audit.py check --repo .
python tests/ui/test_p18_agent33_animation_audit.py -v   # 9 tests OK
```
