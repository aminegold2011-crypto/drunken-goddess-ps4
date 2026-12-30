# p18 helper (agent-58) — real movie/video brush frame drawing

Scope: the two movie-brush surfaces recovered from the original shipping build
(`WB_Title Root/Movie -> M_EventScript -> T_PRERENDER_TITLE` and
`WB_Boot Root/AA_logo -> MP_Logo_Video_Mat -> T_PRERENDER_OP_EN`). Before this
slice `RealScreenRenderer` counted these brushes (`video_brushes`,
`video_brush_resources`) and skipped them, so the title and boot-logo movie
surfaces were never drawn. This slice adds a real decoded-RGBA8 frame
registration API and draws the frame in the movie-brush slot; no baseline
behaviour changes when no frame is registered.

Labels: **CONFIRMED** = read from committed extracted layout / bytecode lift /
shipping-exe disassembly / movie inventory. **HYPOTHESIS** = inferred.
**BLOCKER** = not implemented. **PS4 console status: PENDING** — all runtime
evidence below is host-side (Windows). No original game media, frames or PNG
captures are committed.

## 1. Confirmed mapping facts (re-verified by `tools/ui/p18_agent58_video_brush.py`)

### WB_Title `Root/Movie` → `M_EventScript` → `T_PRERENDER_TITLE`

- Layout `analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json`:
  `Root/Movie` is an `Image`, `ESlateVisibility::Visible`, slot order 0,
  z_order 0, render opacity 1.0, anchors min (0,0) max (1,1), zero offsets,
  `ESlateBrushImageType::FullColor`, ImageSize 1920×1080. Brush `ResourceObject`
  = Material `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`
  (`referenced_by: widget:Root/Movie.Brush.ResourceObject`). Asset ref
  `MP_EventScript` = MediaPlayer `/Game/Bacchus/Movie/Event/MP_EventScript.MP_EventScript`
  (`referenced_by: default:Default__WB_Title_C.MediaPlayer`).
- Bytecode lift `analysis/ui/umg_bytecode_lift.json`, package `WB_Title`,
  `ExecuteUbergraph_WB_Title` (672 pseudocode lines):
  - lines 25–39 (`PlayOnOpen = 1` idx 35/L599, `Loop = 1` idx 37/L628,
    `OpenSourceLatent` idx 39/L726) use `FileMediaSource'T_PRERENDER_TITLE'`.
  - lines 469–483 (`PlayOnOpen = 1` idx 479/L6497, raw `Loop = 2` idx 481/L6526,
    `OpenSourceLatent` idx 483/L6624) use `FileMediaSource'T_PRERENDER_DOOR_OPEN'`.
  - `analysis/ui/inputs/p44/ui_blueprint_behavior.json` confirms call tags
    include `OpenSourceLatent` and function `Play Movie OpenDoor`.
- Movie `T_PRERENDER_TITLE` (`analysis/video/video_inventory.json`): category
  Event, `Event/T_PRERENDER_TITLE.mp4`, sha256
  `779cd44b41ca62ec63381e3955d6cfa5fc73f383bae8bc637a38bd6cfac630fc`,
  3,344,485 bytes, H.264 High@L4.2 1920×1080 yuv420p 8-bit 30/1 fps, 113
  frames, 3.766667 s, AAC-LC 48 kHz stereo; referenced_by `WB_Title` and
  `DA_ComicMovie_Title`. Extracted file sha256 equals inventory.

### WB_Boot `Root/AA_logo` → `MP_Logo_Video_Mat` → `T_PRERENDER_OP_EN`

- Layout `analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json`:
  `Root/AA_logo` is an `Image`, **`ESlateVisibility::Collapsed` by default**,
  slot order 1, z_order 0, anchors min (0,0) max (1,1), zero offsets,
  FullColor, ImageSize 1920×1080. Brush `ResourceObject` = Material
  `/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat`.
- Asset refs: `MP_Logo` MediaPlayer (`/Game/Bacchus/Movie/Logo/MP_Logo.MP_Logo`,
  default `Default__WB_Boot_C.MediaPlayer`); `T_PRERENDER_OP_EN` /
  `T_PRERENDER_OP_JP` / `T_PRERENDER_OP_SC` FileMediaSource (defaults
  `LogoMovieEN/JP/SC`); `MP_Boot_Fam` MediaPlayer and `MI_Boot_Fam_ChromaKey`
  MaterialInstanceConstant (both referenced by `Root/Fam` — **out of scope**).
- Bytecode lift `WB_Boot`, `ExecuteUbergraph_WB_Boot` (90 lines):
  - idx 5/L53 `AA_logo.SetVisibility(3)` (HitTestInvisible)
  - idx 7/L72 `BCS_BootNoticeWidget.BeginLogoMovie(MediaPlayer)`
  - idx 29/L186 `GetLocalizedLogoMovie()`
  - idx 41 `PlayOnOpen = 0`, idx 43 `Loop = 0`, idx 45/L575 `OpenSourceLatent`
    with `CallFunc_GetLocalizedLogoMovie_ReturnValue`.
  - `ui_blueprint_behavior.json` confirms call tags `BeginLogoMovie`,
    `GetLocalizedLogoMovie`, `OpenSourceLatent`, `Play LogoMovie`,
    `SetVisibility` and functions `Play LogoMovie`, `OnLogoMovieFinished`.
- Shipping-exe resolved functions (`analysis/ui/inputs/p44/ui_functions.json`,
  `analyzed_via: resolved_impl`):
  - `GetLocalizedLogoMovie` 0x144e488c0, 85 instructions / 347 bytes, strings
    `zh-Hans`, `zh-CN`, `zh-SG` (UTF-16).
  - `BeginLogoMovie` 0x144e48530, 225 instructions / 893 bytes, string
    `HandleLogoMovieEndReached`, named call
    `BCS_SkipButton::SetSkipAvailable`.
  - `HandleLogoMovieEndReached` 0x144e48af0, 3 instructions / 14 bytes.
- **HYPOTHESIS (locale branch mapping):** the three FileMediaSource defaults
  map EN/JP/SC to `T_PRERENDER_OP_{EN,JP,SC}`; the exact per-locale branch
  inside `GetLocalizedLogoMovie` is not claimed. The host `en` run pairs the
  `LogoMovieEN` default with `T_PRERENDER_OP_EN`.
- Movie `T_PRERENDER_OP_EN`: category Logo, `Logo/T_PRERENDER_OP_EN.mp4`,
  sha256 `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`,
  83,715,183 bytes, H.264 1920×1080 yuv420p 24/1 fps, 973 frames, 40.541667 s,
  AAC-LC 48 kHz stereo; referenced_by `WB_Boot`. Extracted file sha256 equals
  inventory. `T_PRERENDER_DOOR_OPEN` (90 frames, 3.0 s, sha256
  `a5c596a9…`) is inventory-verified but not rendered in this pass.

Inventory totals: 85 movies, 484,012,981 bytes, 8,811 video frames
(`analysis/video/video_inventory.json`).

## 2. Changes

### Renderer (additive; `src/ui/real/real_screen_renderer.h/.cpp`)

- `RealRenderStats` adds `video_quads` (movie-brush quads drawn from a
  registered frame) and `video_frames_used` (unique, sorted normalized asset
  keys). `video_brushes` / `video_brush_resources` keep their exact previous
  meaning (counted on every movie brush visited).
- New API:
  - `bool register_video_frame(const std::string& resource_key, uint32_t width, uint32_t height, const uint8_t* rgba, std::string* error = nullptr)`
  - `bool has_video_frame(const std::string& resource_key) const`
  - `void clear_video_frames()`
  - `uint32_t video_frame_count() const`
- Canonical key = lower-case leaf asset name: path components and a trailing
  `.Object` suffix are stripped, so `M_EventScript`,
  `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript` and
  `m_eventscript` all match (`m_eventscript`, `mp_logo_video_mat`).
- Registration validates key/dimensions/buffer, uploads once through
  `RenderSink::create_rgba_texture`, destroys the old texture when replacing a
  key, and destroys all frame textures on `clear_video_frames()` and in the
  destructor.
- `draw_brush` movie branch: counts `video_brushes` + `video_brush_resources`
  unchanged; if a matching frame is registered, emits a full-slot quad
  (uv 0..1, brush tint/opacity, clip applied) and increments
  `video_quads` / `video_frames_used`; otherwise it takes the exact previous
  counted-but-skipped path (zero `video_quads`, zero frame change).

### Helper demo + tests + tool

- `src/ui/demo/p18_agent58_video_demo.cpp` (target
  `dg_ui_p18_agent58_video_demo`, copy of `real_flow_demo.cpp` flow driver):
  adds `--video-frame <key>=<raw RGBA8>[@WxH]`, `--video-size WxH`,
  `--node-visibility <path>=<visibility>`; JSON reports
  `video_frames_registered`, `video_frames`, `node_visibility_overrides`,
  `video_quads`, `video_frames_used`.
- `src/ui/tests/test_ui_p18_agent58_video_brush.cpp` (registered in
  `src/ui/tests/CMakeLists.txt`): 3 tests — registration validation /
  replacement / texture cleanup; real WB_Title fixture (baseline untouched,
  magenta frame drawn, clear restores exact pixels+hash); real WB_Boot fixture
  (frame uploaded but undrawn while `AA_logo` is Collapsed; drawn after
  `set_visibility("Root/AA_logo", HitTestInvisible)`).
- `tools/ui/p18_agent58_video_brush.py`: re-verifies the facts above,
  extracts single frames with ffmpeg into workspace raw RGBA8, runs the helper
  and owner demos (quad + d04, baseline + video + visibility overrides), runs
  `tools/parity/imgdiff.py`, writes
  `analysis/ui/runtime/p18_agent58_video_brush_evidence.json` (60,561 bytes).
  PNG/RGBA outputs stay outside the repo (`--out-dir`, default
  `<workspace>/out58/p18_agent58_tool`).
- Rebased onto the owner's final p18 commit `afb9a24`; the merge keeps the
  owner's integrated sprite-brush changes (`sprite_quads`,
  `unresolved_sprite_brushes`, `test_ui_real_sprite.cpp`,
  `test_ui_runtime_content.cpp`, `test_ui_p18_agent43_preconstruct.cpp`,
  etc.) alongside this slice. The helper demo also reports
  `sprite_quads`/`unresolved_sprite_brushes` like the final owner demo.
- Owner files (`real_flow_demo.cpp`, `ui_flow_runtime.*`, `p18_capture_evidence.py`,
  `docs/ui/p18_real_flow.md`, `reports/tasks/p18.md`) were not edited.

## 3. Verification (host, Windows)

Build:
`cmake -S src/ui -B build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ && cmake --build build/ui-host -j 4`
(d04 renderer adapter + wave-5 real-asset renderer enabled).

Unit tests: `dg_ui_tests.exe --out-dir build\ui-host\ui_test_output` →
**passed=119 failed=0 skipped=0 total=119** (owner final base 116 + 3 helper
tests); the pre-existing `test_ui_real_renderer` WB_Title assertions
(`video_brushes == 1`, `M_EventScript` in `video_brush_resources`) still pass.

Tool: `python tools/ui/p18_agent58_video_brush.py` (`--facts-only` also passes):
ffmpeg `9.1-essentials_build-www.gyan.dev` (sha256 `ed8f66cb…`), Pillow 13.0.0,
numpy 2.6.0, Python 3.12.10. 3 real frames extracted (1920×1080 RGBA8 =
8,294,400 bytes each: `T_PRERENDER_TITLE` f30 sha256 `25b801d1…`, f44
`20de4597…`; `T_PRERENDER_OP_EN` f864 `a788f36b…`), 10 scenes rendered.

| Scene (960×540) | Backend | fnv1a64 | video_quads | frames_used | PNG sha256 (16) |
|---|---|---|---:|---|---|
| `title_default` base (helper) | quad | 0xCBEC7AA0624A2798 | 0 | [] | 2e7a7306e8c348d8 |
| `title_default` base (owner demo) | quad | 0xCBEC7AA0624A2798 | n/a | n/a | 2e7a7306e8c348d8 |
| `title_default` + TITLE f30 | quad | 0xFEB695D05F24054C | 1 | m_eventscript | b2474a059167b3fb |
| `title_default` + TITLE f44 | quad | 0x77C9577EE7CE927D | 1 | m_eventscript | 63612f43e880a431 |
| `title_default` + TITLE f30 | d04 | 0xB87267B8F93412EF | 1 | m_eventscript | 00dc688d0fc372c6 |
| `boot` base (helper) | quad | 0x0A3C3402444A4290 | 0 | [] | 53d88d1d19763d4e |
| `boot` base (owner demo) | quad | 0x0A3C3402444A4290 | n/a | n/a | 53d88d1d19763d4e |
| `boot` + OP_EN f864 (AA_logo still Collapsed) | quad | 0x0A3C3402444A4290 | 0 | [] | 53d88d1d19763d4e |
| `boot` logo + OP_EN f864 (`AA_logo=hit_test_invisible`, `Attention=collapsed`) | quad | 0x5C380F202825C75C | 1 | mp_logo_video_mat | 10f733f5185c9e29 |
| `boot` logo + OP_EN f864 (same overrides) | d04 | 0xE764555DC9AB9C95 | 1 | mp_logo_video_mat | 6aea69bdd5ce6b16 |

- 14/14 regression checks pass in the evidence JSON: owner vs helper baseline
  PNGs are byte-identical for `title_default` and `boot`; title baseline is
  `video_brushes=1, video_quads=0, video_frames_used=[]`; boot baseline is
  `material_brushes=1, video_brushes=0`; a frame registered for the collapsed
  `AA_logo` is uploaded (live textures 4→5) but produces the exact baseline
  hash/pixels (`video_quads=0`).
- Real frame draw: title f30 `video_brushes=1, video_quads=1, texture_quads=12,
  glyph_quads=119, draw_calls=132, live_textures=9, unresolved=0,
  placeholders=0`; boot logo `video_brushes=1, video_quads=1,
  material_brushes=1 (MI_Boot_Fam_ChromaKey still counted+skipped),
  glyph_quads=4, draw_calls=7, unresolved=0, placeholders=0`.
- Quad vs d04 (`tools/parity/imgdiff.py`, default profile): title f30 **PASS**
  (`ssim_luma=0.999835, mae_rgb=0.033054, max_abs_diff=1,
  changed_pixel_fraction=0.0`); boot logo f864 **PASS** (`ssim_luma=0.999894,
  mae_rgb=0.028744, max_abs_diff=1, changed_pixel_fraction=0.0`).
- p02 original-game capture parity (`imgdiff.py` default profile; full-frame
  tolerances **not** relaxed — all pairs still FAIL as expected, deltas show
  the real movie surface being restored):

| p02 reference | Render | SSIM luma base → video | MAE RGB base → video | Changed px base → video |
|---|---|---|---|---|
| `139_title_after_save_b.png` | title + TITLE f30 | 0.834989 → **0.951027** | 15.499617 → **3.207998** | 0.331350 → **0.036927** |
| `006_video_05.png` | title + TITLE f44 | 0.838134 → **0.942082** | 14.575408 → **3.496179** | 0.311385 → **0.052947** |
| `005_after_splash_wait2.png` | boot logo + OP_EN f864 | 0.033242 → **0.968879** | 26.833219 → **2.916466** | 0.950200 → **0.063390** |

Frames 30 / 44 (`T_PRERENDER_TITLE`) and 864 (`T_PRERENDER_OP_EN`) were chosen
by an offline MAE sweep against those captures (not a recovered playback
clock). Frame 006 is the title before save; 139 is after save (Continue
enabled); 005 is the logo splash (pink `DRUNKEN GODDESS REFLUX` logo) and
matches `T_PRERENDER_OP_EN`, not `T_PRERENDER_TITLE` (which is the candlelit
title door background); `004_after_splash_wait.png` is a different
illustration splash and is not paired here.

## 4. Limitations / blockers and next steps

- **PS4 console PENDING / BLOCKER:** no Orbis video decoder, MediaPlayer
  `OpenSourceLatent`, playback clock, looping (`T_PRERENDER_TITLE Loop=1`),
  door-open trigger, or AAC audio playback exists yet. The host API draws one
  static registered frame per render; ffmpeg `yuv420p → rgba8` swscale is a
  decode proxy and colour-matrix/gamma equivalence to the Orbis decoder is
  unproven.
- **Material graphs not executed:** `M_EventScript` / `MP_Logo_Video_Mat` are
  bypassed by sampling the RGBA8 frame directly as the full-slot quad; tint /
  opacity from the brush still apply. `Root/Fam` (`MI_Boot_Fam_ChromaKey`,
  `MP_Boot_Fam`) remains counted+skipped (agent-52 / owner scope).
- **Residual p02 differences:** title 139 still differs because
  `title_default` has `has_save=false` (Continue disabled) vs the capture;
  the boot logo render keeps `Root/SkipButton` (`WB_Common_SkipButton_C`) which
  draws 4 glyphs in the host `en` run vs the English "Skip" label in p02 005;
  frame-time offset and text/glyph anti-aliasing account for the rest. The
  boot logo scene uses explicit visibility overrides `Root/AA_logo=hit_test_invisible`
  (directly from `ExecuteUbergraph_WB_Boot` L15) and `Root/Attention=collapsed`
  (the owner `boot` scenario samples the `Start` animation and leaves the
  attention text visible; collapsing isolates the logo movie layer as in p02 005).
- **Integration:** owner can merge/cherry-pick this branch; owner files are
  unchanged and the renderer change is additive. Next owner steps: wire
  `title_has_save` and boot Skip localisation scenarios, add playback clock /
  decoder loops around `register_video_frame()`, pair `T_PRERENDER_DOOR_OPEN`
  when a door-open capture exists, and re-run the full owner suite with this
  slice applied.
