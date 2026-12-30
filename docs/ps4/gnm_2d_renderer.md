# GNM 2D UI renderer (wave 5, task p22)

Real-asset 2D UI renderer for the PS4 GNM port: the extracted original widget
trees (p10/p18) are drawn with the original converted UI textures (BC7/BC3/
BC1/BGRA8/RGBA8) and the prebaked original font atlas (R8 coverage pages),
through the `RenderSink` -> `D04RenderSink` -> `dg::render::Renderer` ->
`Ps4GnmBackend` -> OpenGNM/OpenOrbis path. There are no placeholder blocks, no
hashed colour blocks and no embedded bitmap fallback glyphs in this path.

Status summary:

| Area | Status | Evidence |
| --- | --- | --- |
| Real asset pipeline (textures, fonts, atlas, bundle) | DONE (reproduced from `C:\dgps4-cache\original`) | counts/hashes below |
| `ui_texture_index.json` (91 entries, 93/93 layout textures resolved) | DONE | `analysis/ui/runtime/ui_texture_index.json` |
| Prebaked font atlas runtime (47 R8 pages, 92,157 glyph records) | DONE host | `dg_ui_tests` (`font_atlas_manifest`, `font_atlas_runtime`) |
| Real widget-tree renderer + textures + fonts | DONE host (quad + d04 software backends) | 29 captures, `analysis/ui/runtime/p22_capture_evidence.json` |
| GNM native texture formats + upload (BGRA8/R8/BC1/BC3/BC7) | DONE host tests + PS4-target compile/link | `dg_ps4_gnm_tests`, `ps4_gnm_backend.cpp`, `ps4_gnm_device_ps4.cpp` |
| PS4-target build of modified GNM/UI code | DONE (compile + link + eboot) | `dg_ps4_ui2d`, `dg_ui_real_demo_ps4.elf`, `eboot.bin` |
| PS4 console execution / frame capture | **PENDING** (no console hardware here) | next commands in "PS4-PENDING" |
| p02 screenshot parity | **PARTIAL** — 0/10 pairs pass default tolerance; root causes below | `p22_capture_evidence.json` |

## Data flow

```
analysis/ui/layouts (p10/p18)      analysis/ui/runtime/ui_texture_index.json
        |  WidgetCatalog / ScreenRuntime             |
        |  (compiled layout JSON)                    v
        v                                    dg::ui::real::DgTextureLibrary
dg::ui::real::RealScreenRenderer  <---- UI + textures .dgpack payloads (BC7/BC3/BC1/BGRA8)
        |  brushes, text, fills
        v
dg::ui::real::FontAtlasRuntime  <---- analysis/fonts/font_atlas_manifest.json
        |  R8 coverage pages (47 x 1024x1024)        + font_atlas_*.r8 pages
        v
dg::ui::RenderSink
   |-- D04RenderSink -> dg::render::Renderer -> Ps4GnmBackend -> Ps4GnmDevice -> OpenGNM (PS4)
   |                                          \-> SoftwareBackend (host d04 captures)
   \-- SoftwareQuadSink (host quad captures; independent second implementation)
```

On host both sinks are rendered for every screen variant and compared
(`qd_diff_*`): `quad` is a standalone CPU rasterizer with its own BCn/bcdec
decode, bilinear sampler and alpha blend; `d04` goes through `D04RenderSink` and
the `dg::render` software backend with the same `TextureFormat`/`texture_decode`
helpers the GNM backend uses. Title/settings/bar-drink agree at SSIM >=
0.9999 and 0 changed pixels (`p22_capture_evidence.json`).

## Asset pipeline (reproducible from originals)

Run from `C:\dgps4-a24\repo` with the original cache populated by
`python bin\ps4-fetch.py ensure` (1,195,412,703-byte `original-ue5-core.zip`,
SHA256 verified by the fetcher; 107 files extracted to
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK`):

```powershell
python tools\textures\extract_textures.py --ensure-deps
python tools\textures\extract_textures.py
python tools\fonts\font_inventory.py --oodle-dll C:\dgps4-cache\tools\oodle\oodle-data-shared.dll `
    --out-dir C:\dgps4-cache\analysis\fonts --inventory C:\dgps4-cache\analysis\fonts\font_inventory.json
python tools\assets\bake_font_atlas.py --fonts-root C:/dgps4-cache/analysis/fonts `
    --pages-dir C:/dgps4-cache/analysis/fonts/atlas
python tools\assets\convert_textures.py --progress
python tools\assets\build_game_bundle.py --out C:/dgps4-cache/bundle --allow-missing `
    --allow-missing-payloads --no-cpp --no-jsonschema --video-variant uniform720
python tools\assets\build_ui_texture_index.py --manifest C:\dgps4-cache\bundle\manifest.json `
    --out analysis\ui\runtime\ui_texture_index.json --json
```

Observed results (this run):

* **Textures** — 1,138 textures indexed, extracted 1,128, skipped 10, failed 0;
  4,264 output files, 379,519,616 bytes. `TextureExtractor` built with `dotnet`;
  Oodle DLL `oodle-data-shared.dll` sha256
  `cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b`.
* **Font inventory** — 48 font files (pak `.ufont` 32, `.ttf`/`.otf` 15, loose
  1), 39 unique payloads, 48/48 fontTools parse / FreeType load / render OK,
  32/32 `.ufont` wrappers valid; inventory sha256
  `df7f6d225f0a8952948135db3f73550f421ec6271389091d2e27fc82c760e123`.
* **Font atlas** — 47 R8 pages of 1024x1024 (1,048,576 B each, 47.0 MiB total,
  `C:\dgps4-cache\analysis\fonts\atlas\font_atlas_NNN.r8`), 92,157 glyph
  records, 0 misses. Committed manifest sha256
  `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`,
  fragment `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8`,
  coverage `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa`.
  Pages are not committed (large binary); the runtime loads them from
  `--pages-dir`.
* **Converted textures** — 1,101 entries from 1,035 assets, 1,059,831,930 bytes
  (1,010.73 MiB); `ui` pack 118 entries / 71,345,472 bytes; formats bc1=169,
  bc3=290, bc5=75, bc7=509, bgra8=54, r8=4. Fragment sha256
  `13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80`.
* **Bundle** — 1,152 entries, 1,104,574,270 bytes in 5 packs (`core`, `data`,
  `fonts`, `ui`, `textures`), manifest validator + dgpack CLI checks pass.
  Pack sha256: core `c8d12d87…11940`, data `6a6d13a9…adcd1`, fonts
  `fe50a97b…d600e`, ui `a5f9b3d3…ce7c4b`, textures `90916af9…306159`.
  The bundle is intentionally partial (`--allow-missing*`); known missing
  payloads are `x02:890 x08:354 x09:152 x10:85` (non-UI subsystems). Manifest
  sha256 `03cb6a215c08a47df98f547d5820bacd19cd52b04ca8860881c0e54181d7d12f`.

## UI texture index

`tools/assets/build_ui_texture_index.py` joins the widget-layout brush
resources against the converted bundle manifest, texture fragment/inventory
and `ui_layouts_bundle.json`, and records layout textures that are not
`Texture2D` (Movie/Material/PaperSprite) separately instead of guessing.

`analysis/ui/runtime/ui_texture_index.json` (`dg.ui-texture-index/1`, 56,881 B,
sha256 `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694`):

* 91 entries; formats bc7=43, bc3=24, bc1=11, bgra8=13 (all BC entries have
  dimensions that are multiples of 4, so the linear-general probe upload has
  no partial blocks).
* 93 layout texture references resolved, 0 unresolved; resolution kinds:
  exact 62, `inventory_fragment` 10, `trailing_underscore` 6,
  `ui_art_to_art` 15.
* No entry uses a format the GNM device cannot consume natively (no BC5
  entries are referenced by UI layouts).

## Font atlas runtime

`src/ui/real/font_atlas_manifest.{h,cpp}` parses the committed
`analysis/fonts/font_atlas_manifest.json` (`dg.font-atlas/1`); `font_atlas_
runtime.{h,cpp}` implements the original stack/tier model:

* Language font stacks (`data/ui/font_manifest.json`): `main` (Font_Main
  composite with fallback faces), `heading` (Font_Heading), and single-face
  wrappers (`amarante_regular`, `mi_sans_demibold`, ...) used by individual
  widgets.
* Size tiers are snapped to the baked quarter-pixel ladder; layout uses the
  baked line metrics/ascent/descent, GPOS kerning from the manifest, wrapping,
  alignment, `BCS_FitTextBlock` shrinking, shadow glyphs, and the original
  replacement/`.notdef` policy (counted in `RealRenderStats`, never silently
  swapped for a hash block).
* R8 pages are uploaded on demand per requested page through
  `RenderSink::create_alpha_texture` (the D04/GNM path expands coverage to
  white RGB + coverage alpha in an RGBA8 texture, since alpha is not
  gamma-encoded under sRGB formats; `TextureFormat::R8` is also implemented and
  maps to `GNM_FMT_R8_UNORM` in the GNM backend for a future R8/coverage
  shader path).
* Host tests decode and sample the real pages (`font_atlas_runtime` test and
  `real_screen_renderer` test), covering glyph quads on every captured frame.

## Widget tree and runtime

`WidgetCatalog` / `ScreenRuntime` (p10/p18) load the compiled layout JSON
(`analysis/ui/layouts`) including composite widgets, slot kinds, padding,
alignment, visibility, render transforms, button styles, localization tables
and FText parameters. Changes in p22:

* combined localization table load; FText parameter promotion; class-default
  button styles; fill colour handling; `RenderTransform` propagation
  (`transformed_nodes`, `rotated_quads` when a widget is rotated);
* `RealScreenRenderer` walks the live widget tree every frame and emits only:
  * textured quads for resolved `Texture2D` brushes through
    `DgTextureLibrary::upload` (native payload, uploaded once per texture),
  * solid tint quads for tint-only brushes/primitives (with brush tint and
    widget opacity),
  * glyph quads from `FontAtlasRuntime` for every non-empty text block,
  * arbitrary corner quads (`draw_textured_quad_corners`) under rotated
    transforms;
* UMG class-default placeholder texts (`TextBlockDefaultValue`, namespace
  `UMG`, source "Text Block") are counted in `default_texts_skipped` and not
  drawn;
* unresolved brushes, missing glyph pages and upload failures are counted and
  listed; `placeholder_quads` is always 0;
* non-static brush classes are classified and reported instead of drawn as
  placeholders: Movie/media brushes (`video_brushes`, e.g. `WB_Title`
  `Root/Movie` -> `/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`),
  `Material`/`MaterialInstanceConstant` brushes (`material_brushes`), and
  `PaperSprite` brushes (`sprite_brushes`).

The host demo `dg_ui_real_demo` (`src/ui/demo/real_screen_demo.cpp`) renders
any screen id/asset with `--screen --backend quad|d04 --width --height --lang
--state k=v --clear --json --out` and writes the PPM/PNG plus a JSON report
(node/draw counts, library and font stats, FNV-1a 64 hash, resource lists).

Observed per-frame stats (960x540, default state, quad backend):

| Screen | nodes | drawn | texture quads | solid | glyph quads | text blocks | default skipped | unresolved | draw calls | textures | font pages | FNV-1a64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `WB_Title` | 73 | 54 | 12 | 0 | 119 | 12 | 0 | 0 | 131 | 8 | 1 | `0xCBEC7AA0624A2798` |
| `WB_Setting` | 191 | 130 | 20 | 8 | 280 | 44 | 1 | 0 | 308 | 12 | 3 | `0x899979B73F7BDE25` |
| `WB_GameMenu` | 112 | 104 | 18 | 3 | 241 | 28 | 1 | 0 | 429 | 20 | 6 | `0x86183B1DE553A3B8` |
| `WB_GameOver` | 29 | 29 | 4 | 2 | 20 | 8 | 0 | 0 | 26 | 10 | 5 | `0x0D89E92B25B20585` |
| `WB_GameOver_Gauge` | 21 | 21 | 3 | 0 | 16 | 7 | 0 | 0 | 19 | 7 | 3 | `0xA035E826AE75BF4D` |
| `WB_SoulResult` | 63 | 49 | 6 | 2 | 82 | 12 | 0 | 0 | 90 | 5 | 1 | `0x13088C4346B2A0EE` |
| `WB_SoulTrickResult` | 25 | 24 | 5 | 3 | 22 | 3 | 1 | 0 | 30 | 8 | 2 | `0xF072B9BF36B61C0C` |
| `WB_LanguageSelect` | 9 | 9 | 1 | 1 | 7 | 1 | 0 | 0 | 9 | 3 | 1 | `0xBC1B1C95B7936828` |
| `WB_MainGame` | 65 | 35 | 7 | 0 | 50 | 7 | 1 | 0 | 57 | 11 | 4 | `0xC9E17659B7A01430` |
| `WB_MainGame_Board` (`bar_drink`) | 23 | 23 | 3 | 0 | 14 | 6 | 0 | 0 | 17 | 5 | 2 | `0x6B4551F0E3888976` |
| `WB_MainGame_StatusCheck` | 5 | 5 | 1 | 0 | 4 | 1 | 1 | 0 | 5 | 3 | 1 | `0x46AFC27559AEE92D` |
| `WB_MainGame_BeforeStart_V2` | 398 | 66 | 12 | 0 | 81 | 7 | 1 | 0 | 93 | 16 | 4 | `0x08244B4C64F993DB` (9 rotated quads) |
| `WB_SearchLevelRoundBanner` | 6 | 6 | 1 | 0 | 16 | 2 | 0 | 0 | 17 | 3 | 1 | `0x3D5128229F2C4D9E` |
| `WB_RewardAcceptDialogue` | 5 | 5 | 1 | 0 | 178 | 3 | 0 | 0 | 179 | 5 | 3 | `0x3870364090119D7F` |
| `WB_ItemGet` | 26 | 26 | 5 | 1 | 2 | 1 | 0 | 0 | 8 | 7 | 1 | `0xEE0A8040453838B8` |
| `WB_TipsList` | 25 | 25 | 6 | 2 | 14 | 5 | 1 | 0 | 22 | 9 | 3 | `0xE98D2C472E4061AE` |
| `WB_SearchMode` / `WB_MainGame_DrinkResult` | 24 / 43 | 1 / 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | `0x8C2EEB1FC970E325` |

`WB_SearchMode` and `WB_MainGame_DrinkResult` render only the clear colour on
the host under default state: their visible sub-panels are Composite/Visibility
bound widgets whose runtime state/bindings are not executed by the host demo
(they collapse to the root). The visible search/result frames in the captures
are therefore `WB_SearchLevelRoundBanner`, `WB_MainGame_Board`,
`WB_MainGame_StatusCheck`, `WB_SoulResult`, `WB_SoulTrickResult` and
`WB_GameOver`.

`dg_ui_real_demo` accepts `--state name=true|false|number|string` to drive
visibility bindings; the default capture set uses default state only.

## GNM texture formats and upload

`src/render/texture_decode.{h,cpp}` is the single source of truth for storage
sizes and host decode:

| `TextureFormat` | Storage (tight, top mip) | Host decode | GNM data format (`gnm_format_for_texture_format`) |
| --- | --- | --- | --- |
| `RGBA8` | `w*h*4` | copy | `GNM_FMT_R8G8B8A8_SRGB` |
| `RGB8` | `w*h*3` | expand alpha 255 | expanded to `RGBA8` by the backend before the device |
| `BGRA8` | `w*h*4` | channel swap | `GNM_FMT_B8G8R8A8_SRGB` |
| `R8` | `w*h` | expand `(255,255,255,r)` | `GNM_FMT_R8_UNORM` |
| `BC1` | `ceil(w/4)*ceil(h/4)*8` | bcdec | `GNM_FMT_BC1_SRGB` |
| `BC3` | `ceil(w/4)*ceil(h/4)*16` | bcdec | `GNM_DATA_FORMAT_INIT(GNM_IMG_DATA_FORMAT_BC3, GNM_IMG_NUM_FORMAT_SRGB, X, Y, Z, W)` (OpenGNM defines no named `GNM_FMT_BC3_SRGB`) |
| `BC5` | not accepted by the backend | — | not a UI format in the index |

Color surfaces are declared sRGB because all UI colour textures in the
converted bundle carry `meta.srgb == true` and the render target is
`GNM_FMT_R8G8B8A8_SRGB`; R8 is single-channel linear data (UNORM).

`Ps4GnmBackend` (`ps4_gnm_backend.cpp`, `prepare_gnm_texture_upload`):

* accepts every defined format; RGBA8/RGB8 are normalized on the CPU to
  straight-alpha RGBA8 (`build_gnm_rgba8_upload`), while BGRA8/R8/BC1/BC3/BC7
  are copied verbatim (top-mip storage only, trailing mip data in pack
  payloads is ignored) and uploaded GPU-direct with no CPU decode;
* `Ps4GnmDeviceImpl::create_texture_resource` maps the format, rounds
  compressed dimensions up to whole 4x4 blocks and creates the surface with
  `GNM_TM_DISPLAY_LINEAR_GENERAL`, pitch = surface width, `nummiplevels = 1`
  (this is the display-linear probe path from p60; the converted UI pack
  layouts are tight block rows and the index contains no non-multiple-of-4 BC
  entries);
* `updateTexture` re-validates storage size/format and copies the payload;
* host tests (`dg_ps4_gnm_tests`) cover BGRA8/R8/BC1/BC3/BC7 upload validation,
  rejection of short buffers/mismatched formats, and storage sizes.

**Production upload `TODO` (PS4 handoff):** tiled `THIN_1D`/`THIN_2D` surfaces
with 32,768-byte alignment (the p24 texture upload/planner work) are not
implemented in the device yet; the current linear-general path is complete for
the probe/smoke targets and is what the PS4 smoke/render targets compile
against. The comment at `create_texture_resource` in
`src/render/ps4/ps4_gnm_device_ps4.cpp` points here.

## Host verification

Build and tests (CMake/Ninja, g++ host build, `build/host`):

```powershell
cmake --build build/host --parallel 8
build\host\bin\dg_ui_tests.exe        # passed=70 failed=0 skipped=0 total=70
build\host\bin\dg_render_tests.exe    # Summary: 468 checks, 0 failures
build\host\bin\dg_ps4_gnm_tests.exe   # Summary: 497 checks, 0 failures
ctest --test-dir build/host --output-on-failure   # 100% tests passed, 0 failed out of 141
```

New p22 test coverage in `dg_ui_tests`: `ui_texture_index` (committed index
resolves every layout brush), `texture_decode`, `font_atlas_manifest`,
`font_atlas_runtime`, `dg_texture_library` (real UI bundle payloads, BC7
decode, native uploads), `real_screen_renderer` (real title/settings frames
without placeholders; material and sprite brush classification; `WB_GameOver`
progress bar draws real EXPbar textures).

Capture/evidence generation is deterministic:
`tools/ui/p22_capture_evidence.py --run` runs `dg_ui_real_demo` over 29
frame/backend combinations, runs the p52 `imgdiff.py` parity comparator for the
10 p02 pairs and the 3 quad-vs-d04 pairs, and writes the committed
`analysis/ui/runtime/p22_capture_evidence.json` (83,734 B, sha256
`6937b8e4c51a3001535d31b0280de3a9a4c441833b7e3ad1b8963dfb72061378`). Captures
and heatmaps stay outside the repo (`C:\dgps4-a24\captures_final`).

Quad vs d04 (same frame, two independent host rasterizers):

| Frame | Verdict | SSIM | MAE | PSNR dB | Changed px |
| --- | --- | ---: | ---: | ---: | ---: |
| `title` | PASS | 0.999926 | 0.020093 | 65.100444 | 0 |
| `settings` | PASS | 0.999976 | 0.005625 | 68.559710 | 0 |
| `bar_drink` | PASS | 1.000000 | 0.000016 | 96.112914 | 0 |

The FNV frame hashes differ slightly between quad and d04 (e.g. title
`0xCBEC7AA0624A2798` vs `0x7E2A28AB0B903A7C`) because each sink rounds its own
bilinear/alpha blend; the diff is visually zero.

Additional host audit sweeps (outside the committed evidence JSON; captures in
`C:\dgps4-a24\captures`):

* **101 extracted widget assets, 960x540 quad**: 100/101 instantiate and render
  (`WB_OverkillBonus` fails with "widget document has no widgets" because its
  extracted layout has `counts.widgets = 0`); 67 render texture quads, 64 render
  glyph quads, 0 unresolved brushes, 0 placeholder quads, 0 texture upload
  failures, 0 glyph page failures. 13 assets carry deferred non-Texture2D
  resources (1 video brush, 10 material brushes across 5 unique resources,
  7 sprite brushes). The only glyph misses are 7 replacement glyphs for the
  design-time Japanese text in `WB_Common_OperateGuide`.
* **16 named screens at 960x540, quad and d04**: 32/32 renders, 0 failures,
  0 unresolved. Cross-backend pixel differences stay small (title MAE 0.0198 /
  max 1, settings MAE 0.0060 / changed 0.43% with isolated edge rounding,
  choice MAE 0.228 / changed 0.12%, `WB_GameMenu` MAE 0.0188 / changed 1.65%);
  hash equality holds for empty frames, and non-identical hashes come from
  sub-LSB rounding in bilinear/alpha edges.
* **6 older pixel-hash snapshots in `tests/scoring_ui/test_scoring_ui.cpp`**
  (`WB_DifficultySelect` default/normal/hard, `WB_GameOver` default/level-up,
  `WB_Ending` default) were refreshed after promoted FText parameters and the
  combined localization table changed the rendered strings; every functional
  assertion in that suite is unchanged and passing.

## p02 parity comparison (honest result: 0/10 PASS)

References: `C:\dgps4-a24\orig\p02\analysis\rev\captures\shots\*.png`
(1920x1080 originals), candidates: our 960x540 (or matching) captures,
comparator: `p52tools/tools/parity/imgdiff.py compare` default profile
(`min_global_ssim 0.92`, `max_mae_rgb 8`, `min_psnr_db 26`,
`max_changed_pixel_fraction 0.01`). The comparator downsizes/normalizes to a
common canvas. All 10 pairs FAIL:

| Pair | p02 ref -> candidate | Verdict | SSIM | MAE | PSNR | Changed | Failing tiles (hard) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| title | `139_title_after_save_b` -> `title_quad_960` | FAIL | 0.834989 | 15.499617 | 17.223104 | 0.331350 | 4986 (4890) |
| settings | `010_settings_from_title` -> `settings_quad_960` | FAIL | 0.298849 | 34.573838 | 13.143911 | 0.547001 | 11528 (10951) |
| settings_language | `012_settings_language` -> `WB_LanguageSelect_960` | FAIL | 0.057412 | 43.532704 | 12.657786 | 0.852747 | 14263 (14263) |
| pause_menu | `127_ingame_pause4` -> `WB_GameMenu_960` | FAIL | 0.685909 | 15.361442 | 16.829614 | 0.259909 | 5616 (5363) |
| result_gauge | `121_after_level_ok2` -> `WB_GameOver_960` | FAIL | 0.914051 | 5.506716 | 19.723614 | 0.063116 | 1433 (1424) |
| result_level | `121_after_level_ok2` -> `WB_SoulResult_960` | FAIL | 0.605220 | 7.392598 | 19.644854 | 0.061076 | 8648 (8611) |
| bar_idle | `057_bar_idle_1` -> `WB_MainGame_960` | FAIL | 0.447746 | 58.197924 | 9.267555 | 0.767365 | 12122 (12046) |
| search_bar | `162_search_bar_choose5` -> `WB_MainGame_Board_960` | FAIL | 0.393395 | 63.007231 | 9.098864 | 0.864918 | 13545 (13431) |
| search_talk | `152_search_talk_d1` -> `WB_SearchLevelRoundBanner_960` | FAIL | 0.438807 | 64.036937 | 8.791657 | 0.811649 | 12873 (12842) |
| drink_choose | `086_drink_choose_mid` -> `bar_drink_quad_960` | FAIL | 0.512536 | 45.322532 | 10.851319 | 0.708702 | 11564 (11428) |

These are **not** parity passes and must not be reported as such. Confirmed
reasons for the mismatches (from the captures and stats):

1. **Layer scope mismatch.** The p02 references are full 1920x1080 game frames
   (3D bar/characters scene, movie/video playback, 3D UI, HUD composed over the
   world). Our candidates are individual widget layouts rendered on a clear
   background, since the 3D renderer (p23), movie playback and full scene
   composition are separate wave-5 tasks.
2. **Movie/video surfaces not composited.** `WB_Title` has a Movie brush
   (`M_EventScript`) covering the animated background; `video_brushes=1` is
   reported instead of drawing it (video pipeline integration pending). The
   title comparison (SSIM 0.835) reflects the real logo/menu frame matching but
   the animated background missing.
3. **Material and PaperSprite brushes are classified, not rendered.**
   `WB_LanguageSelect` (1 material brush), `WB_GameMenu` (1 sprite),
   `WB_GameOver` / `WB_GameOver_Gauge` (2 sprites each),
   `WB_MainGame_BeforeStart_V2` (1 material) are counted and listed.
4. **Runtime state/bindings/cooked defaults not executed.** Settings shows the
   real panel frame/buttons/labels but not the original backdrop and bound
   option values (`VALUE`/`50` remain the cooked default text). The host demo
   uses default state; `WB_SearchMode` and `WB_MainGame_DrinkResult` collapse
   to the root (0 draw calls) because their visible sub-panels depend on
   runtime logic/bindings not wired yet.
5. **Partial bundle.** The bundle built from the available fragments lacks
   payloads for `x02` (890), `x08` (354), `x09` (152), `x10` (85); none of
   those are UI texture references today (all 93 layout textures resolve), but
   non-UI render layers are absent.
6. **Composition/layout details still missing in host captures.** The settings
   capture lacks the full-screen picture layering of the original; the results
   and search candidates match individual widget layers rather than the whole
   screen (e.g. `WB_GameOver` is a sub-panel of the result screen).

Known-good partial evidence: real title logo/menu buttons/text, real settings
panel frame/labels/controls, real `WB_GameMenu` frame/level name, real stats
rows and OK button in `WB_SoulResult`, real `WB_GameOver` gauge frame,
`WB_SearchLevelRoundBanner` banner, `WB_MainGame` HUD, `WB_MainGame_Board`
FAM 47/50 columns — all drawn from original textures and the prebaked font
atlas with 0 unresolved brush resources and 0 glyph page failures.

## PS4-target build status

No console is attached to this Windows VM; the PS4 target was cross-compiled
and linked with the repo's pinned tools (the recipe from
`reports/tasks/s06.md`):

* OpenOrbis v0.5.4 toolchain tarball (`toolchain-llvm-18.tar.gz`, 158,688,666 B,
  sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`)
  extracted to `C:\dgps4-cache\tools\ps4\openorbis`.
* OpenGNM `PS4-OpenGNM/opengnm` @ `4b295ca54c82c83acf308d1c646a2dfa9ae57350`
  in `C:\dgps4-cache\tools\ps4\opengnm`; `scripts\ps4\opengnm\
  build_opengnm_ps4.py` built `libopengnm.a` (440,932 B, sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`,
  `opengnm-ps4-build-info.txt` recorded alongside).
* Host LLVM 20.1.8 (`clang`/`clang++`/`ld.lld`/`llvm-ar` in
  `C:\Program Files\LLVM\bin`) with `cmake/toolchains/ps4.cmake`.

Commands (from `C:\dgps4-a24\repo`):

```powershell
cmake -S C:/dgps4-a24/repo -B C:/dgps4-cache/tools/ps4/build-repo -G Ninja `
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_TOOLCHAIN_FILE=C:/dgps4-a24/repo/cmake/toolchains/ps4.cmake `
  -DPS4_TOOLCHAIN=C:/dgps4-cache/tools/ps4/openorbis `
  -DPS4_CLANG="C:/Program Files/LLVM/bin/clang.exe" `
  -DPS4_CLANGXX="C:/Program Files/LLVM/bin/clang++.exe" `
  -DPS4_LD="C:/Program Files/LLVM/bin/ld.lld.exe" `
  -DPS4_AR="C:/Program Files/LLVM/bin/llvm-ar.exe" `
  -DDG_OPENGNM_INCLUDE_DIR=C:/dgps4-cache/tools/ps4/opengnm/include `
  -DDG_OPENORBIS_INCLUDE_DIR=C:/dgps4-cache/tools/ps4/openorbis/include `
  -DDG_OPENGNM_LIBRARY=C:/dgps4-cache/tools/ps4/build-opengnm/libopengnm.a
cmake --build C:/dgps4-cache/tools/ps4/build-repo --target dg_render dg_ui --parallel 8
cmake --build C:/dgps4-cache/tools/ps4/build-repo --target dg_ps4_ui2d dg_ps4_firstlight --parallel 8
```

Result: both `dg_render` and `dg_ui` (including `real/real_screen_renderer.cpp`,
`real/dg_texture_library.cpp`, `real/font_atlas_*.cpp`, `real/ui_texture_index.
cpp` and the modified `ps4_gnm_backend.cpp` / `ps4_gnm_device_ps4.cpp`) compile
for `x86_64-pc-freebsd12-elf`; `dg_ps4_ui2d` (2,192,640 B) and
`dg_ps4_firstlight` (2,041,048 B) link against `libopengnm.a`; and the real-UI
demo also compiles and links for PS4:
`dg_ui_real_demo_ps4.elf` 2,938,480 B sha256
`6c7488c08eb715a1b9d1952ebdcf2fe3dc2c0a87b96f67cda4880043d271d3e5`, packaged
with `create-fself.exe` into `eboot.bin` (2,188,048 B, magic `4f153d1d`).
Compilation emits only pre-existing warnings in untouched files
(`-Wunused-private-field` in `ui_layout_engine.cpp` / `ps4_gnm_device_ps4.cpp`).

Note: `dg_ps4_ui2d` is the s08 smoke target that still draws its checker scene
plus two text lines rendered from real TrueType/OpenType faces supplied with
`--font FILE[#FACE_INDEX]` (or staged under `/app0/assets/fonts/`) through
`Ui2dScene`; it has no embedded fallback font and exits `3` when no real font is
available. It exercises the GNM texture create/update/draw/present path; it is
**not** the real-UI presenter. The
real-UI PS4 target is `dg_ui_real_demo_ps4.elf` (`src/ui/demo/
real_screen_demo.cpp` compiled with the PS4 toolchain); on a console it needs
the converted dgpack bundle + font atlas pages + the three GNM shader `.sb`
files (`clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`, p60/p67) staged
under `DG_PS4_SHADER_DIR`, which is a console-run step.

## PS4-PENDING items and handoff

Nothing below is claimed as verified on console hardware.

**Shader bank handoff (p67, agent-56 @44725e0).** The validated GNM bank now
contains the `dg_ui`/`dg_text` shaders that this renderer targets: 32 B
`Gnm2DVertex` (`pos f32x2@0`, `uv f32x2@8`, `color f32x4@16`), a 112 B PS
descriptor table at startreg 2 (binding0 `DgUiParams` UBO 64 B: tint@0,
uv_rect@16, clip@32, extra@48; binding1 combined sampler `GnmTexture` 32 B +
`GnmSampler` 16 B @64), VS fetch@2 + VB table@4, PS desc@2. `dg_text` uses
`clip.z > 0.5` for SDF mode, otherwise bitmap RGBA with optional `clip.x` alpha
discard. This is the ABI for p24/p61 to wire `RealScreenRenderer`'s GNM path to
the p67 bank; it has not been executed on console here. See
`docs/ps4/gnm_shader_bank.md` and `analysis/rendering/gnm_shader_bank_manifest.json`.

1. **Console run + frame capture.** Stage `eboot.bin` (or a packaged pkg with
   `eboot.bin` + shader `.sb` files + `/app0` bundle/atlas pages) on a PS4
   test kit and run the real-UI demo; capture frames via the GPU copy/`sceGpa`
   path. `Ps4GnmDevice::captureFrame` currently returns false on PS4 because the
   tiled `R8G8B8A8_SRGB` render target needs `sceGpa` detiling or a GPU copy to
   linear memory — implement that to produce console screenshots.
2. **Production tiled texture upload (`THIN_1D`/`THIN_2D`).** The device uses
   `GNM_TM_DISPLAY_LINEAR_GENERAL` probe surfaces now. Coordinate with p24
   (agent-34) on the tiled upload planner (alignment 32,768 B, pitch align,
   BCn block tiling) and switch `create_texture_resource` once verified. The
   `TextureFormat`/storage-size contract in `texture_decode.h` is already the
   format source of truth.
3. **Glyph coverage path on GNM.** Font atlas pages are uploaded through
   `create_alpha_texture` as RGBA8 (white RGB, coverage in alpha); GNM sRGB
   formats only gamma-convert RGB, so alpha coverage should stay linear. This
   is expected to match the host, but must be confirmed visually on console;
   if edge weight differs, either upload coverage through `TextureFormat::R8`
   (`GNM_FMT_R8_UNORM`) with a shader swizzle or add a linear non-sRGB RGBA8
   data format for alpha textures.
4. **Movie/material/sprite brushes.** Integrate the video pipeline for Movie
   brushes (`M_EventScript` on `WB_Title`), the p80 material-to-GNM work for
   Material brushes, and PaperSprite sheets for `WB_GameMenu`/`WB_GameOver`
   sprites. Today they are classified/counted, not drawn.
5. **Runtime state/bindings.** Wire `ScreenRuntime` bindings/visibility and
   cooked default values so `WB_Setting` shows bound option values,
   `WB_SearchMode`/`WB_MainGame_DrinkResult` show their sub-panels, and result
   screens populate real run data. `dg_ui_real_demo --state` is the hook for
   testing bindings.
6. **Full-screen composition.** Compose the real 2D widget layers over the 3D
   scene (p23) and movie/screen layers to produce whole-frame captures; only
   then can the p02 parity comparison be re-run meaningfully at the default
   tolerance.
7. **Full bundle.** Rebuild the bundle on a machine with all fragments
   (`x02/x08/x09/x10` payloads were unavailable here) so non-UI layers and
   complete validation can run.

## Repro / test commands

```powershell
# host build + tests
cmake --build build/host --parallel 8
build\host\bin\dg_ui_tests.exe
build\host\bin\dg_render_tests.exe
build\host\bin\dg_ps4_gnm_tests.exe
ctest --test-dir build/host --output-on-failure

# real-UI captures + p02/quad-d04 parity + committed evidence JSON
python tools\ui\p22_capture_evidence.py --run --repo C:/dgps4-a24/repo `
  --demo C:/dgps4-a24/repo/build/host/bin/dg_ui_real_demo.exe `
  --bundle C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --out-dir C:/dgps4-a24/captures_final --p52tools C:/dgps4-a24/p52tools `
  --p02-shots C:/dgps4-a24/orig/p02/analysis/rev/captures/shots `
  --evidence analysis/ui/runtime/p22_capture_evidence.json

# single frame (example)
build\host\bin\dg_ui_real_demo.exe --screen title --repo C:/dgps4-a24/repo `
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --width 960 --height 540 --backend quad --out title.png --json title.json
```
