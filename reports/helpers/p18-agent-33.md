# p18 — helper agent-33: UMG widget animation playback gaps closed

## Summary

Closed the UMG animation playback gaps documented against `origin/agent-32/p18` @ `ce45240`, in `src/ui/flow/ui_animation.{h,cpp}` and additive runtime property overrides in `src/ui/runtime/ui_screen_runtime.{h,cpp}`. Slice delivered on branch `agent-33/help-p18`: scale-only 2D transform tracks (7), UserWidget-root bindings (14), absolute `RenderOpacity` for base-0 widgets (12 tracks / 8 widgets), `BlurStrength` channel (3 tracks), constant-key half-open sampling, and single-channel Translation/Rotation handling. Built and tested with 9 new C++ tests (`dg_ui_tests` 79/79: 70 baseline + 9 new) and a deterministic stdlib audit script with 9 Python tests. No original game binaries are needed for this layout-driven slice; no placeholders/stubs added.

## Findings

Inventory of the 101 committed extracted layouts (`analysis/ui/layouts/widgets/**/*.json`, 1,028 widgets) via `tools/ui/p18_agent33_animation_audit.py`:

- 33 layouts carry animations; 77 `WidgetAnimation`s; 139 bindings; 183 tracks = 97 `MovieSceneFloatTrack` (94 `RenderOpacity`, 3 `BlurStrength`) + 83 `MovieScene2DTransformTrack` + 3 `MovieSceneByteTrack` (`Visibility`).
- 1 of 77 animations is authored empty in the source: `WB_Coin` `Out_INST` has zero bindings (not a parser loss).
- Transform channel combos: `Translation` only 32, `Translation+Rotation+Scale+Shear` 44, `Scale` only 7. The 7 scale-only sections were skipped by the old `find_channel(*channels,"Translation")` guard: `WB_Common_Frame` FadeIn/FadeOut `Frame` (1.06↔1.0), `WB_GameMenu` In `WB_Common_Frame` (1.05→1.0), `WB_GameMenu` Out `Root` (1.0→0.97), `WB_GameOver` FadeIn/FadeOut `Frame`, `WB_MainGame_SkillCard_Draw` `ChangeToCard_INST` `Image` (10 constant keys, X 1.39→1.0, Y 0.4→1.0).
- 14 bindings use generated root user-widget names flagged `is_root_widget` (`WB_Title_C_67`, `WB_AutoSaveToast`, `WB_SearchLevelRoundBanner`, `WB_Choise_C_3`, `WB_Coin_C_12`, `WB_GameOver_StatusUp_C_21`, `WB_MainGame_DrawCard_C_5`, `WB_MainGame_DrinkResult_Number_C_3`, `WB_MainGame_RountTurnCount_C_15/_35`, `WB_MainGame_Dialogue_C_24/_48`, ...). Their target is the layout `root_widget` node, which is not always named `Root` (`CanvasPanel_12`, `Overlay_24`, `Overlay_18`, `Overlay_0`, ...).
- 12 `RenderOpacity` tracks (8 distinct widgets) target widgets authored with `render_opacity=0.0`, so the old multiplicative `opacity_scale` (`0 * v = 0`) could never show them: `WB_Title/Black`, `WB_Boot/Fam`, `WB_Boot/Attention`, `WB_GameMenu/ExitFade`, `WB_MainGame_RunSkill/Dark` (×3 anims), `WB_MainGame_RunSkill/DarkFade` (×2), `WB_MainGame_SelectGlassGuide/Overlay_Root` (×2), `WB_MainGame_DialogueText/Image_WaitNext`.
- 3 `BlurStrength` tracks on `WB_MainGame_RunSkill/BackgroundBlur_27`: `Start_Full_INST` [0→3.5→3.5→0 at ticks 9000/50000/129000/180000], `Start_INST` [0→3.5→3.5 at 9000/50000/135000], `Finish_INST` [3.5→0 at 5000/56000]; authored widget properties are empty so base is 0.0.
- 3 visibility tracks: `WB_Coin/ShowChangeValue_INST/Money_text_ChangeValue` [(0,4)], `WB_InteractInputButton/FadeIn_INST/Overlay_31` [(0,3)], `FadeOut_INST/Overlay_31` [(0,4),(15000,1)].
- Keys: 829 total; interp 783 Cubic / 22 Linear / 20 Constant (4 Byte keys have no interp/tangent); tangents 825 `RCTM_Auto`, 23 keys carry tangent fields (`0.0001`); easing refs: 183 sections `ease_in=EaseInFunction`, 183 `ease_out=EaseOutFunction`; tick resolution 60000 for all 485 channel curves; playback ranges 77/77 `Inclusive -> Exclusive` (6,001..330,001 ticks).
- Single-channel curve: `WB_MainGame_SkillCard/Error_INST/Overlay_13` Translation has 1 channel (X only). 44 sections carry `Shear`, but all recovered key values are 0 and no widget has a non-zero `RenderTransform.Shear` property.

## Changes

- `src/ui/flow/ui_animation.h`: added `TransformTrack::empty()`, `LayerAnimationState::opacity` (absolute RenderOpacity) and `LayerAnimationState::blur_strength`; kept `opacity_scale` populated for backward compatibility with owner WIP `ui_flow_runtime` and agent-7 tests; documented binding-root remap/scale-only/shear recovery in header comments.
- `src/ui/flow/ui_animation.cpp`: parse any 2D transform channel group (not only Translation), skip empty tracks, detect tick from any channel; remap `is_root_widget` bindings to the document `root_widget` when not a widget node; fill absolute `opacity` and `blur_strength`; half-open `[a,b)` curve sampling for constant-key boundaries (last key clamped); `apply_animation_state` now sets/clears `set_render_opacity`, `set_blur_strength`, and keeps `set_opacity_scale` for states without absolute opacity; removed the pre-existing unused `prev_interp` helper (warning cleanup).
- `src/ui/runtime/ui_screen_runtime.h/.cpp`: added `set_render_opacity` / `clear_render_opacity` (absolute override replacing the node's own opacity) and `set_blur_strength` / `clear_blur_strength` (restores authored value on clear); override maps cleared/trimmed with the rest of transient state.
- `src/ui/tests/test_ui_animation.cpp` (new): 9 tests against the real layouts (inventory, scale-only tracks incl. constant keys, root remap + 0 unresolved targets, absolute opacity on base-0, transform apply/clear on `WB_Common_Frame`/`WB_GameMenu`, blur strength apply/clear, single-channel translation + rotation on `WB_Boot`, visibility + multi-animation merge, and a full sweep applying all 77 animations at 0/50%/100% duration with zero unresolved targets).
- `src/ui/tests/CMakeLists.txt`: registered `test_ui_animation.cpp`.
- `tools/ui/p18_agent33_animation_audit.py` (new): deterministic stdlib audit (`audit`/`check`) over committed layout JSON.
- `analysis/ui/runtime/p18_agent33_animation_audit.json` (new): 15,654 bytes, sha256 `1b3fd0c3d1fe7d02e29817863fb17e59ee3c0c7bbf038a634431d751ad55e040`.
- `tests/ui/test_p18_agent33_animation_audit.py` (new): 9 unittest cases locking counts/hashes/determinism.
- `docs/ui/p18_agent33_animation.md` (new): evidence, semantics, gaps and commands.

No owner files (`src/ui/flow/ui_flow_runtime.*`, `tools/ui/p18_capture_evidence.py`, `real_flow_demo.cpp`, `p18_flow_bindings.json`) and no other helper files were edited.

## Verification

Environment: Windows VM `C:\dgps4-a33`, MinGW `g++ 14.2.0`, CMake + Ninja, Python 3.12.10. No `C:\dgps4-cache` on this VM; this slice only reads committed derived layouts.

```powershell
cd C:\dgps4-a33\repo
cmake -S src/ui -B C:\dgps4-a33\build\ui33 -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
# -> dg_ui: d04 renderer adapter enabled; wave-5 real-asset renderer enabled (dgpack + font atlas)
cmake --build C:\dgps4-a33\build\ui33 --target dg_ui_tests
# -> [76/76] Linking CXX executable bin\dg_ui_tests.exe; no warnings after removing prev_interp
C:\dgps4-a33\build\ui33\bin\dg_ui_tests.exe --out-dir C:\dgps4-a33\build\ui33\test_output
# -> dg_ui_tests: passed=79 failed=0 skipped=0 total=79
C:\dgps4-a33\build\ui33\bin\dg_ui_tests.exe --out-dir C:\dgps4-a33\build\ui33\test_output --filter p18_agent33
# -> 9/9 PASS: animation_inventory_77_anims_all_parse_nonempty,
#    scale_only_transform_sections_parsed_and_sampled,
#    root_userwidget_bindings_remap_to_root_node,
#    absolute_opacity_lifts_base_zero_widgets,
#    transform_and_opacity_state_applied_and_cleared,
#    blur_strength_channel_sampled_applied_and_cleared,
#    single_channel_translation_and_rotation_channels,
#    visibility_tracks_and_multi_animation_merge,
#    all_recovered_animations_apply_with_zero_unresolved_targets
python tools/ui/p18_agent33_animation_audit.py audit --repo .
# -> layouts=101 widgets=1028 animated=33 animations=77 scale_only=7 root_bindings=14 base_zero_opacity=12 blur=3 visibility=3 unresolvable=0
#    wrote analysis/ui/runtime/p18_agent33_animation_audit.json (15654 bytes, sha256 1b3fd0c3...e040)
python tools/ui/p18_agent33_animation_audit.py check --repo .
# -> OK: ... matches fresh audit
python tests/ui/test_p18_agent33_animation_audit.py -v
# -> Ran 9 tests in 0.158s, OK
```

## Handoff / Next steps

- Owner agent-32: `origin/agent-32/p18` was still `ce45240` throughout (your local WIP flow runtime/bindings were not pushable); merge/rebase this helper branch on your updated flow branch. `LayerAnimationState::opacity_scale` stays populated (multiplicative product) so your existing `prev_state` and `unresolved_anim_widgets` usage compiles unchanged; rendering now prefers `opacity`, and `blur_strength` is new. Re-run your `p18_capture_evidence.py` after merging because 7 scale animations, 12 base-0 opacity fades, 14 root-target tracks and 3 blur tracks now change runtime state (`WB_MainGame_RunSkill` Start/Finish blur 0→3.5, `WB_Title` Black fade-in, `WB_GameMenu` root scale-out, `WB_Common_Frame`/`WB_GameOver` frame scale).
- Merge notes: `src/ui/tests/CMakeLists.txt` adds `test_ui_animation.cpp` after `test_ui_real_renderer.cpp` (agent-7 adds `test_ui_navigation.cpp` there too — trivial conflict); `ui_screen_runtime.h/.cpp` changes are additive near `set_opacity_scale`/`reset_transient_state` (agent-7 adds nav members; straightforward conflict).
- Real-renderer/console check is still PENDING: this VM has no `C:\dgps4-cache` original assets, so golden-frame capture was not rerun here; a17/a49 can run `p18_capture_evidence.py` after owner merge. PS4 hardware is console-PENDING.
- Remaining honest gap: shear has no `RenderTransformData` fields/real-renderer support, but every recovered shear key and property is 0; do not implement without a non-zero original source sample and UE Slate shear formula evidence. Exact UE cubic-bezier easing for the 183 `EaseInFunction`/`EaseOutFunction` refs and explicit tangent fields (23 keys, `0.0001`) remains approximated by the existing clamped monotone Hermite auto-tangent model.
