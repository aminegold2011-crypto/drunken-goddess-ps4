# p18 — agent-58 helper: real movie/video brush frames (WB_Title Root/Movie, WB_Boot Root/AA_logo)

## Summary

DELIVERED on branch `agent-58/help-p18`, rebased onto owner final p18
`afb9a24` (initial base `47c1626`). Slice: the two original movie-brush
surfaces — `WB_Title Root/Movie -> M_EventScript -> T_PRERENDER_TITLE` and
`WB_Boot Root/AA_logo -> MP_Logo_Video_Mat -> T_PRERENDER_OP_EN` — are now
drawn from real decoded movie frames instead of being only counted and skipped.
`RealScreenRenderer` gains an additive decoded-RGBA8 frame registration API;
without a registered frame all baseline hashes/pixels are unchanged and the
owner demo output is byte-identical. All runtime evidence is **host-side
(Windows); PS4 console status is PENDING** (no Orbis MediaPlayer/H.264/AAC
decode run). No original media, raw frames or PNG captures are committed.

## Findings

**CONFIRMED (re-verified by `tools/ui/p18_agent58_video_brush.py --facts-only`):**

- `WB_Title` layout (`analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json`):
  `Root/Movie` is an `Image`, `ESlateVisibility::Visible`, order 0, z_order 0,
  render_opacity 1.0, anchors (0,0)–(1,1), zero offsets, FullColor 1920×1080;
  Brush `ResourceObject` = Material
  `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`
  (`widget:Root/Movie.Brush.ResourceObject`). Asset ref `MP_EventScript` =
  MediaPlayer `/Game/Bacchus/Movie/Event/MP_EventScript.MP_EventScript`
  (`default:Default__WB_Title_C.MediaPlayer`).
- `WB_Title` bytecode lift (`analysis/ui/umg_bytecode_lift.json`,
  `ExecuteUbergraph_WB_Title`, 672 lines): `FileMediaSource'T_PRERENDER_TITLE'`
  OpenSourceLatent at idx 39/L726 with `PlayOnOpen=1` (idx 35/L599) and
  `Loop=1` (idx 37/L628); `FileMediaSource'T_PRERENDER_DOOR_OPEN'` at idx
  483/L6624 with `PlayOnOpen=1` (idx 479/L6497) and raw `Loop=2` (idx
  481/L6526); `Play Movie OpenDoor` exists in
  `analysis/ui/inputs/p44/ui_blueprint_behavior.json` (call tags include
  `OpenSourceLatent`).
- `WB_Boot` layout (`.../Boot/WB_Boot.json`): `Root/AA_logo` is an `Image`,
  **Collapsed by default**, slot order 1, z_order 0, anchors 0..1, zero
  offsets, FullColor 1920×1080; Brush `ResourceObject` = Material
  `/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat`. Asset refs:
  `MP_Logo` MediaPlayer; `T_PRERENDER_OP_EN/JP/SC` FileMediaSource
  (`LogoMovieEN/JP/SC` defaults); `MP_Boot_Fam` MediaPlayer and
  `MI_Boot_Fam_ChromaKey` MaterialInstanceConstant on `Root/Fam` (out of scope).
- `WB_Boot` bytecode lift (`ExecuteUbergraph_WB_Boot`, 90 lines):
  idx 5/L53 `AA_logo.SetVisibility(3)`, idx 7/L72
  `BCS_BootNoticeWidget.BeginLogoMovie(MediaPlayer)`, idx 29/L186
  `GetLocalizedLogoMovie()`, idx 41 `PlayOnOpen=0`, idx 43 `Loop=0`, idx
  45/L575 `OpenSourceLatent` with `CallFunc_GetLocalizedLogoMovie_ReturnValue`.
- Resolved shipping-exe functions (`analysis/ui/inputs/p44/ui_functions.json`,
  `analyzed_via: resolved_impl`): `GetLocalizedLogoMovie` `0x144e488c0`
  (85 instr / 347 B, UTF-16 strings `zh-Hans`, `zh-CN`, `zh-SG`);
  `BeginLogoMovie` `0x144e48530` (225 instr / 893 B, string
  `HandleLogoMovieEndReached`, named call `BCS_SkipButton::SetSkipAvailable`);
  `HandleLogoMovieEndReached` `0x144e48af0` (3 instr / 14 B).
- Movie inventory (`analysis/video/video_inventory.json`): 85 movies,
  484,012,981 bytes, 8,811 video frames. `T_PRERENDER_TITLE` sha256
  `779cd44b…` 3,344,485 B, H.264 1920×1080 yuv420p 30/1 fps, 113 frames,
  3.766667 s, AAC 48 kHz stereo; `T_PRERENDER_OP_EN` sha256 `3fa30081…`
  83,715,183 B, H.264 1920×1080 24/1 fps, 973 frames, 40.541667 s; both
  extracted files hash-match inventory. `T_PRERENDER_DOOR_OPEN` sha256
  `a5c596a9…`, 90 frames / 3.0 s (verified, not rendered this pass).

**HYPOTHESIS:** locale branch mapping inside `GetLocalizedLogoMovie` is not
disassembled branch-by-branch; the host `en` run pairs the `LogoMovieEN`
default (`T_PRERENDER_OP_EN`) with the boot logo.

**Parity observation:** `T_PRERENDER_TITLE` is the candlelit title-door
background (best p02 frame sweep: frame 30 vs 139 after-save MAE 19.89,
frame 44 vs 006 before-save MAE 18.68 before UI overlay); `T_PRERENDER_OP_EN`
frame 864 shows the pink DRUNKEN GODDESS REFLUX logo matching p02
`005_after_splash_wait2.png` (earlier coarse sweep MAE 4.47 at frame 864,
5.23 at 876). `004_after_splash_wait.png` is a different illustration splash
and is not paired with these movies.

**Failed/not done:** p02 comparisons still return `verdict=FAIL` under
`imgdiff.py` default full-frame tolerances (residual UI/glyph/frame-timing/
colour/skip-label differences; tolerances not relaxed). PS4 decode/playback is
not implemented. Material shaders `M_EventScript`/`MP_Logo_Video_Mat` are not
executed (frame sampled directly as full-slot quad). `MI_Boot_Fam_ChromaKey`
remains counted+skipped (material brush, agent-52/owner scope).

## Changes

- `src/ui/real/real_screen_renderer.h` / `.cpp`:
  - `RealRenderStats` adds `video_quads`, `video_frames_used`; existing
    `video_brushes`/`video_brush_resources` semantics unchanged.
  - `RealVideoFrame` + `register_video_frame(key, w, h, rgba, error)`,
    `has_video_frame(key)`, `clear_video_frames()`, `video_frame_count()`.
  - Key normalization `movie_asset_key()`: strips `.Object` suffix and path,
    lower-case leaf (`M_EventScript` / full package path -> `m_eventscript`;
    `MP_Logo_Video_Mat` -> `mp_logo_video_mat`).
  - Registration validates key/dims/buffer, uploads once via
    `sink_.create_rgba_texture`, destroys old texture on replace, destroys all
    frames on clear/destructor.
  - `draw_brush` movie branch: always counts `video_brushes` + resource; draws
    full-slot uv 0..1 quad with brush tint/opacity when a matching frame is
    registered (increments `video_quads`/`video_frames_used`), otherwise takes
    the exact old counted-but-skipped path.
- `src/ui/demo/p18_agent58_video_demo.cpp` + CMake target
  `dg_ui_p18_agent58_video_demo` in `src/ui/tests/CMakeLists.txt`: flow demo
  with `--video-frame <key>=<raw RGBA8>[@WxH]`, `--video-size WxH`,
  `--node-visibility <path>=<visibility>`; JSON adds
  `video_frames_registered`, `video_frames`, `node_visibility_overrides`,
  `video_quads`, `video_frames_used`; mirrors final owner demo sprite stats
  (`sprite_quads`, `unresolved_sprite_brushes`).
- `src/ui/tests/test_ui_p18_agent58_video_brush.cpp` registered in
  `DG_UI_TEST_SOURCES`: 3 tests (validation/replace/cleanup; WB_Title real
  fixture; WB_Boot real fixture with AA_logo Collapsed then shown).
- `tools/ui/p18_agent58_video_brush.py`: deterministic facts + ffmpeg frame
  extraction + helper/owner demo runs + imgdiff parity/quad-vs-d04 + evidence
  JSON writer. Outputs PNG/RGBA to workspace
  `C:\dgps4-a58\out58\p18_agent58_tool` (not committed).
- `analysis/ui/runtime/p18_agent58_video_brush_evidence.json` (60,561 bytes,
  sha256 `4BD118844B430A3731371BF4ACB09041F07EB8CDC720D5AA2278F0CD44482DE2`,
  deterministic across reruns; no absolute paths/media).
- `docs/ui/p18_agent58_video_brush.md` (mapping, API, results, limitations).
- Rebase onto `afb9a24` resolved additive conflicts in
  `real_screen_renderer.cpp` (kept owner `ascii_lower_copy` /
  `strip_sprite_suffix` / `strip_object_suffix` plus new video helpers) and
  `src/ui/tests/CMakeLists.txt` (kept owner test sources plus helper test).
- Owner files `real_flow_demo.cpp`, `ui_flow_runtime.*`,
  `p18_capture_evidence.py`, `docs/ui/p18_real_flow.md`, `reports/tasks/p18.md`
  were not edited.

## Verification

Environment: Windows host, g++ MinGW, CMake/Ninja; ffmpeg
`9.1-essentials_build-www.gyan.dev` at
`C:\tools\ffmpeg58\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe` (sha256
`ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`), Pillow
13.0.0, numpy 2.6.0, Python 3.12.10. Assets: `C:\dgps4-cache\bundle\packs`
(dgpack), `C:\dgps4-cache\analysis\fonts\atlas` (47 pages + manifest),
`C:\dgps4-cache\analysis\video` (movies extracted via
`tools/video/extract_video.py`), p02 shots at
`C:\dgps4-cache\p02_shots\analysis\rev\captures\shots`.

Commands run (repo `C:\dgps4-a58\repo`):

1. `cmake -S src/ui -B build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++`
   and `cmake --build build/ui-host -j 4` → clean build on `afb9a24` + slice.
2. `build\ui-host\bin\dg_ui_tests.exe --out-dir build\ui-host\ui_test_output`
   → **passed=119 failed=0 skipped=0 total=119** (owner final 116 + 3 helper
   tests; all `video_brush:` tests PASS, pre-existing
   `test_ui_real_renderer` WB_Title assertions still pass).
3. `python tools\ui\p18_agent58_video_brush.py` (with
   `C:\mingw64\bin` prepended to PATH inside the tool) → `OK`; rerun produced
   byte-identical evidence (sha256 `4BD11884…` both runs);
   `python tools\ui\p18_agent58_video_brush.py --facts-only --no-write-evidence`
   → facts OK.
4. `python tools\parity\imgdiff.py` invoked by the tool with
   `--report <out>/diffs/<name>.json --no-heatmap` (default profile). Note:
   `--json` redirection was used only in early manual probes; the committed
   tool writes reports directly.

Frames extracted (1920×1080 RGBA8 = 8,294,400 B each): `T_PRERENDER_TITLE`
frame 30 sha256 `25b801d15c98d94f2d0db09f4b839b26ef22e78a05654e6aca203524b507f9ca`,
frame 44 `20de45978f3c9b341e53cf1e45ebe1b82b1f621744f4a2693329c187b0fc2d48`;
`T_PRERENDER_OP_EN` frame 864
`a788f36b44757c9d2787b0473843acf32ef952a2a8b0873c80ea909b682afbdb`.

Renders (960×540, quad unless noted):

| Scene | fnv1a64 | video_quads | frames_used | PNG sha256 (16) |
|---|---|---:|---|---|
| title_default base helper | 0xCBEC7AA0624A2798 | 0 | [] | 2e7a7306e8c348d8 |
| title_default base owner demo | 0xCBEC7AA0624A2798 | n/a | n/a | 2e7a7306e8c348d8 |
| title_default + TITLE f30 | 0xFEB695D05F24054C | 1 | m_eventscript | b2474a059167b3fb |
| title_default + TITLE f44 | 0x77C9577EE7CE927D | 1 | m_eventscript | 63612f43e880a431 |
| title_default + TITLE f30 d04 | 0xB87267B8F93412EF | 1 | m_eventscript | 00dc688d0fc372c6 |
| boot base helper | 0x0A3C3402444A4290 | 0 | [] | 53d88d1d19763d4e |
| boot base owner demo | 0x0A3C3402444A4290 | n/a | n/a | 53d88d1d19763d4e |
| boot + OP_EN f864 AA_logo Collapsed | 0x0A3C3402444A4290 | 0 | [] | 53d88d1d19763d4e |
| boot logo + OP_EN f864 overrides | 0x5C380F202825C75C | 1 | mp_logo_video_mat | 10f733f5185c9e29 |
| boot logo + OP_EN f864 d04 | 0xE764555DC9AB9C95 | 1 | mp_logo_video_mat | 6aea69bdd5ce6b16 |

- 14/14 evidence regression checks pass: owner==helper baseline PNG/hash/common
  stats for title and boot; title base `video_brushes=1, video_quads=0,
  video_frames_used=[]`; boot base `material_brushes=1, video_brushes=0`; frame
  registered while `AA_logo` Collapsed uploads texture (live 4→5) but output
  stays hash `0x0A3C3402444A4290`/same PNG with `video_quads=0`.
- Title f30 stats: `video_brushes=1, video_quads=1, texture_quads=12,
  glyph_quads=119, draw_calls=132, live_textures=9, unresolved=0,
  placeholders=0`, `video_brush_resources` unchanged
  `["/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"]`. Boot logo f864:
  `video_brushes=1, video_quads=1, material_brushes=1, glyph_quads=4,
  draw_calls=7, unresolved=0, placeholders=0`, frames_used
  `["mp_logo_video_mat"]`. Boot logo overrides: `Root/AA_logo=hit_test_invisible`
  (from `ExecuteUbergraph_WB_Boot` L15) and `Root/Attention=collapsed` (owner
  `boot` scenario samples `Start` leaving attention text visible; collapsing
  isolates the logo movie layer as in p02 005).
- Quad vs d04: `title_frame030_quad_vs_d04` **PASS** (`ssim_luma=0.999835,
  mae_rgb=0.033054, max_abs_diff=1, changed_pixel_fraction=0.0`);
  `boot_logo_frame864_quad_vs_d04` **PASS** (`ssim_luma=0.999894,
  mae_rgb=0.028744, max_abs_diff=1, changed_pixel_fraction=0.0`).
- p02 parity (default imgdiff profile; all pairs `verdict=FAIL` on full-frame
  tolerances — exact metrics):

| p02 ref | render | SSIM luma base → video | MAE RGB base → video | changed px base → video |
|---|---|---|---|---|
| 139_title_after_save_b.png | title + f30 | 0.834989 → 0.951027 | 15.499617 → 3.207998 | 0.331350 → 0.036927 |
| 006_video_05.png | title + f44 | 0.838134 → 0.942082 | 14.575408 → 3.496179 | 0.311385 → 0.052947 |
| 005_after_splash_wait2.png | boot logo + f864 | 0.033242 → 0.968879 | 26.833219 → 2.916466 | 0.950200 → 0.063390 |

  Frame indices 30/44/864 come from an offline MAE sweep, not a recovered
  playback clock. Residual explanations: title `title_default` has
  `has_save=false` vs 139 Continue enabled; boot `Root/SkipButton`
  (`WB_Common_SkipButton_C`) draws 4 glyphs in host `en` vs English "Skip" in
  p02 005; frame-time offset and glyph AA/colour conversion.

## Handoff / Next steps

- Integration: branch `agent-58/help-p18` is based on owner final p18
  `afb9a24`; only 3 existing files change additively
  (`src/ui/real/real_screen_renderer.h/.cpp`, `src/ui/tests/CMakeLists.txt`)
  plus helper-prefixed new files
  (`src/ui/demo/p18_agent58_video_demo.cpp`,
  `src/ui/tests/test_ui_p18_agent58_video_brush.cpp`,
  `tools/ui/p18_agent58_video_brush.py`,
  `analysis/ui/runtime/p18_agent58_video_brush_evidence.json`,
  `docs/ui/p18_agent58_video_brush.md`, this report). Owner can merge/ff or
  cherry-pick; owner docs/report should then mention the video slice.
- PS4 console (PENDING/BLOCKER): implement H.264/AAC decode + MediaPlayer
  `OpenSourceLatent` playback clock on Orbis, feed frames to
  `register_video_frame()` per frame, honour `PlayOnOpen`, `T_PRERENDER_TITLE`
  loop (`Loop=1`), door-open trigger (`T_PRERENDER_DOOR_OPEN`, raw `Loop=2`),
  boot logo locale selection (`T_PRERENDER_OP_EN/JP/SC`) and `OnLogoMovieFinished`
  / `HandleLogoMovieEndReached`; play AAC 48 kHz stereo audio.
- Materials: either execute `M_EventScript` / `MP_Logo_Video_Mat` graphs or
  keep the direct full-slot quad path (documented), and handle
  `MI_Boot_Fam_ChromaKey` (`Root/Fam`) separately.
- Scenario gaps: add `title_has_save` wiring (Continue enabled) to compare
  fairly with p02 139; localize `WB_Common_SkipButton_C` label for `en`;
  capture the door-open transition to pair `T_PRERENDER_DOOR_OPEN`; if a
  recovered playback clock is available, replace the MAE-swept frame indices
  with real timestamps and update evidence via
  `python tools/ui/p18_agent58_video_brush.py`.
