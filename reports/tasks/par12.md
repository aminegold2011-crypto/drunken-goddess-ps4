# par12 — Original-vs-port parity: renderer, GNM, shaders & visual output

Owner: agent-47 (branch `agent-47/par12`). Track brief:
`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` section `par12`.
Comparison basis: ORIGINAL shipping Windows UE 5.8 build under
`C:\dgps4-cache\original` vs the port candidate pinned below.

## Summary

| Row | Subject | Verdict | One-line result |
| --- | --- | --- | --- |
| P12-A | GNM/renderer implementation vs original UE5/WARP reference | **MISMATCH** (console runtime BLOCKED) | Original is a lit UE 5.8 D3D11/SM5 renderer (15 features, 76 lights, 45 PP materials, flipbooks, Niagara, 3D UI). Port canonical ELF links only the 2D GNM backend + video presenter; the 3D GNM sink exists in source/CI target `dg_ps4_scene3d` but is **not** in canonical ELF `a1b86d9f`. Host 3D renderer is an unlit CPU rasterizer. |
| P12-B | 7 shader blobs (`8cfd506e` current) pins + GNM-ON build + stale-shader negative control | **PASS** (artifact/host); console execution **BLOCKED** | 7/7 canonical `.sb` binaries validate for PS4 base (`validate_sb.py`, rc 0); manifest `8cfd506e…` (CRLF) equals Git LF `456d857f…` after LF normalisation and matches canonical PKG `shader_manifest_sha256`; corrupt/missing/wrong-stage negative controls all rejected. Caveat: canonical ELF references only 3 of the 7 shader filenames (`clear`, `dg_2d.vert`, `dg_2d.frag`). |
| P12-C | Host build/capture frames vs original captures | **PASS (build/tests) / MISMATCH (visual parity)** | Fresh Release build `build-par12` (GCC 14.2, Ninja, `DG_RENDER_PS4_GNM=ON`, OpenH264 OFF) clean; render/UI/presenter tests all pass; golden unit PPMs byte-identical; fresh p88 run on `a520f1f1` reproduces committed port frames 57/57 PNG-identical, but UI parity is 0/57 full-frame PASS, 4 `UI_NEAR_MATCH`, 53 `UI_RESIDUAL`; p23 host 3D captures vs original WARP: MAE 68.64–84.09/255, PSNR 7.28–8.95 dB. |
| P12-D | Original exe renderer xrefs/pseudocode vs recovered port renderer code | **MISMATCH** (deep pseudocode/xrefs **BLOCKED**; helper a58 no report) | Independent PE import/string scan of original exe `9c657b78…` confirms DXGI/D3D11/D3D12/Vulkan/Slate/XBC/SM5 renderer stacks, 0 Orbis/GNM refs; cooked ini pins `DefaultGraphicsRHI_DX11`, `PCD3D_SM5`. Port code is hand-written GLSL/CPU, covers only 2D + unlit 3D. Deep Ghidra xrefs/pseudocode of D3D11 RHI functions were not delivered by helper agent-58. |
| P12-E | Color/aspect/tonemap parity | **MISMATCH** | UI authored sRGB colors now parsed correctly (`hex` / `linear_to_srgb`), opaque UI layer is near-match (MAE 2.65–2.69/255), but GNM `beginFrame` clears an sRGB RT with `r/255` (double-encode vs software/original), host software path is pass-through 8-bit with no sRGB/linear/tonemap/HDR, scene camera hardcodes 16:9, host default is 1280x720, no post-process/tonemap at all. |

**Console gate:** no physical PS4 in the fleet (0/12 console gates PASS,
12 PENDING) — on-hardware GNM/GS rendering, scanout colour and video decode
parity are **BLOCKED** and not claimed.

**Candidate / artifact pins used throughout**

- Candidate source: `origin/agent-2/p95` tip `a520f1f1` (contains merged p93 `d8d0a25f`; evidence bundle `2c594d42`), clean worktree `C:\dgps4-a47\work\wt-par12`.
- Fresh host build: `C:\dgps4-a47\work\build-par12` (CMake `Release`, `Ninja`, `CXX=C:/mingw64/bin/g++.exe` GCC 14.2.0, `CMAKE_HOME_DIRECTORY=C:/dgps4-a47/work/wt-par12`, `DG_RENDER_PS4_GNM=ON`, `DG_VIDEO_ENABLE_OPENH264=OFF`); `ninja` re-run: `ninja: no work to do` rc=0; `bin\` 119 `.exe`.
- Canonical package: single-file v2.1 `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, embedded ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B), eboot `38ff5b9e…` (6,904,240 B), from `reports/evidence/p93/final_delivery.json` and `reports/tasks/p95.md`.
- Original executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (matches `analysis/rev/captures/env.json`).
- Original captures: `analysis/rev/captures/golden_manifest.json` — 32 curated shots (15,366,996 B) from 162 raw, 960x540 / 16:9, D3D11 WARP, args `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`; plus `p49/boot_title` (13 shots) and `p49/late_flow` (21 shots) `.png.b64`.

## Findings

### P12-A — GNM/renderer implementation vs original UE5/WARP reference

**Original reference (cooked data + runtime evidence, committed on candidate
tree):**

- `analysis/rendering/features.json` (`dg.rendering.features/1`, sha256
  `d9a7bcc7b8e938925ef8e5657e49703ff5cfe314ad92d21227d46f1a4b74bd24`) and
  `docs/rendering/features.md`: 4,201 packages / 18,404 exports parsed with 0
  errors; **15 features R-01..R-15** (P0: 10, P1: 3, P2: 2), 30 backlog
  items, 10 excluded areas.
- `analysis/rendering/render_sources.json`: `DefaultGraphicsRHI=DefaultGraphicsRHI_DX11`,
  `D3D11TargetedShaderFormats=[-PCD3D_SM5,+PCD3D_SM5]`,
  `D3D12TargetedShaderFormats=[-PCD3D_SM5]`; shipped shader archives are
  `Engine/GlobalShaderCache-PCD3D_SM5.bin` (1,931,865 B, sha256
  `a50bf3ce8c56df13867e60ed1b6af4fc4e1b7b755ffbd991357a167dc6bc481b`) and two
  `PCD3D_SM5` `.ushaderbytecode` archives + two `.stinfo`. No Orbis/PS4 shader
  archives exist — PS4 shaders must be clean-room authored.
- Renderer settings: `r.AllowStaticLighting=False`, `r.AntiAliasingMethod=1`,
  `r.CustomDepth=3`,
  `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True`,
  `r.DefaultFeature.AutoExposure.Method=0`,
  `r.DefaultFeature.MotionBlur=False`, `r.DynamicGlobalIlluminationMethod=0`,
  `r.ReflectionMethod=0`, `r.Nanite=False`, `r.Substrate=True`,
  `r.Substrate.ProjectGBufferFormat=0`, `r.Shadow.Virtual.Enable=0`,
  `r.SkinCache.CompileShaders=False`,
  `r.GenerateMeshDistanceFields=False`. Date: e09 dump.
- Asset workload: 89 game static meshes (730,392 LOD0 tris; 560,503 tris in
  exported LODs), 528 Paper2D sprites / 74 flipbooks (1,762 frames), 9 game
  `Texture2DArray`, 1,107 `Texture2D` (BC7 510, DXT5 303, DXT1 148, BC5 78,
  B8G8R8A8 52, …), 163 `Material` (Opaque 98, TranslucentGreyTransmittance 42,
  Masked 16, Additive 7; DefaultLit 93, Unlit 70; **45 PostProcess**), 76 light
  actors / 82 light components, 9 `PostProcessVolume` + 13
  `PostProcessComponent`, 85 `.mp4` media, 6 Niagara systems / 10 emitters,
  5 `WidgetComponent` (3D UI), 101 WidgetBlueprints. 0 skeletal assets
  (confirmed absent in original).

**Port implementation (candidate `a520f1f1`):**

- 2D renderer API `src/render/renderer.h`: `TextureFormat` RGBA8/RGB8/BGRA8/R8/
  BC1/BC3/BC7 (lines 117–125), `BlendMode` None/Alpha only (lines 158–161),
  default surface 1280x720 (lines 195–196). `src/render/software_backend.cpp`:
  CPU 2D rasterizer (straight-alpha blend, nearest/linear, clamp/repeat; no
  depth, no 3D, no offscreen targets, pass-through 8-bit).
- PS4 2D GNM path `src/render/ps4/ps4_gnm_backend.cpp` +
  `ps4_gnm_device_ps4.cpp`: clear + 2D textured quads into a 1x
  `GNM_FMT_R8G8B8A8_SRGB` tiled target pair (lines 328, 844), sRGB texture
  formats BC1/BC3/BC7/BGRA8/RGBA8 (`ps4_gnm_device_ps4.cpp:320-346`),
  capture API explicitly unimplemented (`ps4_gnm_device_ps4.cpp:778`),
  VideoOut scanout `A8B8G8R8_SRGB` (`gnm_videoout_ps4.cpp:5,32-33,116`).
- 3D path `src/render/scene3d/*` (GLB loader, scene manifest, CPU reference
  rasterizer, flipbook overlays, PNG/PPM) and GNM planner/executor
  `src/render/ps4/gnm_scene3d*.cpp` + `dg_scene3d.{vert,frag}.glsl`:
  unlit `textured * vertex color * tint`, Opaque/Masked/Translucent/Additive,
  depth test/write for opaque+masked, alpha cutoff, back-face cull, no
  lighting, no shadows, no emission, no post-process, no skinning (original has
  no skeletal assets). `scene_manifest.cpp` builds camera with hardcoded
  `16/9` aspect.
- `ps4_app` runtime (`src/ps4_app/ps4_runtime_ports.cpp:242`): fails fast
  unless the real GNM renderer is compiled in, uses `dg::render::Renderer`
  (2D GNM) + `Ps4VideoPresenter`; **no `scene3d` reference anywhere in
  `src/ps4_app`**.
- Shipping ELF `a1b86d9f` content scan (owner script
  `work\par12\elf_main_markers.py` + byte-string counts):
  `Ps4GnmBackend` 25, `Ps4GnmDevice` 26, `createPs4GnmBackend` 1,
  `createPs4GcmBackend` 2, `Ps4VideoPresenter` 25, `sceGnmDrawIndex` 12,
  `/app0/assets/shaders` 1, `/clear.frag.sb` 1, `/dg_2d.frag.sb` 1,
  `/dg_2d.vert.sb` 1, `DG_PS4_SHADER_DIR` 1; but **0** occurrences of
  `tri_static`, `dg_scene3d`, `gnm_scene3d`, `GnmScene3D`, `Gnm3DPlan`,
  `build_gnm_scene3d_plan`, `Ps4GnmScene3DSink`, `scene3d`, `dg_scene3d.frag.sb`.
  `gnm_scene3d_ps4.cpp` has 75 string literals; only 7 appear in the ELF and
  all 7 are shared with `ps4_gnm_device_ps4.cpp`/`gnm_backend.cpp` (0 unique).
  `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in
  this build` is present in the ELF.
- CMake confirms: `dg_scene3d` is built as a separate static lib; its real GNM
  sink (`gnm_scene3d_ps4.cpp`) is PS4-only and only linked into separate
  executables `dg_ps4_scene3d` (`src/render/CMakeLists.txt:152-166`), which is
  not the shipping runtime.

**Gap list R-01..R-15 (candidate vs original):**

| Feature | Verdict | Gap in candidate |
| --- | --- | --- |
| R-01 mixed 2D/3D streamed scene | MISMATCH | Shipping ELF has no 3D scene sink; runtime draws 2D UI/video only. Host `dg_scene3d_cli` is unlit CPU reference. |
| R-02 UMG/Slate UI | PARTIAL | Real extracted UMG layouts/fonts/textures rendered via p88 runtime; 4/57 near-match, 53 residual, 0 full-frame pass; no scissor/masked/additive UI states in `dg_render` API. |
| R-03 Paper2D/flipbook | MISMATCH (host-only) | Host scene3d has flipbook keyframe/atlas + overlap quads; not in shipping ELF; only sample flipbook overlays wired (p23). |
| R-04 texture formats/mips/sRGB | MISMATCH | No mip chains/streaming; BC5/G8/BC6H absent; sRGB view only implicit on GNM colour surfaces. |
| R-05 3D static meshes | MISMATCH (host-only) | Host: 89 GLBs/560,503 tris loadable; p23 bar scene renders 79 meshes/1,198,888 tris; not in shipping ELF, no 3D HUD meshes (p23: 21 gameplay `StaticMeshComponent` missing). |
| R-06 material/shader system | MISMATCH | 7 shader binaries total vs 163 materials/175 MICs/110 material functions; unlit only; 94/263 material params lacked base-colour texture → 93 draws use 1x1 white fallback (p23). |
| R-07 blend/depth/cull | PARTIAL | Host scene3d planner covers Opaque/Masked/Translucent/Additive + depth/cull; 2D API only None/Alpha; Substrate GreyTransmittance (42 materials) not represented. |
| R-08 lighting | MISMATCH | No lights/shadows/emission in any port renderer; original 76 actors/82 components, 8 lights in bar scene; p23 captures mean luma +10..+26 vs reference, panes clip white. |
| R-09 post-processing | MISMATCH | No HDR target, tonemap, bloom, grade, cel outline, DoF/radial blur, frost, fog; original 9 PPV / 13 components / 45 PP materials. |
| R-10 render targets/offscreen | MISMATCH | No RT/pass graph, no custom depth/stencil; GNM device has only the two backbuffer colour targets. |
| R-11 media/video | PARTIAL / BLOCKED | `Ps4VideoPresenter` uploads RGBA8/YUV420p/NV12, aspect-fit movie quad, pacer; host smoke PASS. Canonical ELF has OpenH264 OFF → no software decode on PS4; 85 `.mp4`/7 media players in original. |
| R-12 Niagara VFX | MISMATCH | 0 of 6 original Niagara systems / 49 scripts / 10 emitters implemented. |
| R-13 camera/sequencer | PARTIAL (host-only) | Host manifest camera `BP_WarpPoint_C_1.Camera` at UE (0,0,229.00109) cm, pitch 0, yaw -90, FOV 90; hardcoded 16:9; not in shipping ELF; camera shakes/FOV commands not rendered. |
| R-14 world-space 3D UI | MISMATCH | No WidgetComponent pass-through (5 components, 2 in gameplay map). |
| R-15 colour/output/1080p | MISMATCH | Host software pass-through 8-bit; GNM sRGB RT with linear /255 clear; no HDR/tonemap; scanout 1920x1080 A8B8G8R8_SRGB. |

### P12-B — 7 shader blobs + GNM-ON build + stale-shader negative control

Canonical shader directory `C:\dgps4-a47\work\par12\canonical_shaders`
(extracted/verified canonical 7 `.sb` files):

| File | Bytes | sha256 |
| --- | --- | --- |
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` |
| `dg_2d.vert.sb` | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` |
| `dg_scene3d.frag.sb` | 384 | `3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb` |
| `dg_scene3d.vert.sb` | 308 | `7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3` |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` |

- `python scripts\ps4\opengnm\validate_sb.py --sb-dir C:/dgps4-a47/work/par12/canonical_shaders`
  → all 7 `OK` (PSSL v0.4, stage 1 vertex / 2 fragment, GNM target mode 1 =
  PS4 base GFX7, non-zero shader hash, CRC32 verified) ending with
  `validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`, rc=0.
  All 7 hashes/sizes equal the `shaders[]` entries of
  `reports/evidence/p92/shader-manifest.json`.
- Manifest pin reconciliation (the documented `8cfd506e` vs Git LF confusion resolved):
  - `work\p93_verify\shader-manifest.json` (canonical packaging copy, CRLF, 3,059 B): sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` = `reports/evidence/p93/final_delivery.json` `"shader_manifest_sha256"` (canonical PKG pin).
  - Git blob `HEAD:reports/evidence/p92/shader-manifest.json` and `reports/evidence/p92-agent54/final/shader-manifest.json` (LF, 2,954 B, git blob `aa35beeb…`): sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`; 105 CRLF pairs.
  - The two files are **byte-identical after CRLF→LF normalisation**; no shader content drift, only line-ending representation. Both list the same 7 shader records.
- GNM-ON build evidence: `reports/evidence/p92-agent54/final/gnm-build.log`
  records `opengnm-psbc` build + glslang→SPIR-V→`.sb` compiles for all 7
  sources (`src/render/ps4/shaders/*.glsl` incl. `dg_scene3d.vert/frag`);
  `reports/evidence/p92/build-info.txt` pins the p92 build; the canonical ELF
  `a1b86d9f` contains the OpenGNM device symbols (`Ps4GnmDevice` 26,
  `Ps4GnmBackend` 25, `createPs4GnmBackend` 1, `sceGnmDrawIndex` 12) and
  `/app0/assets/shaders` with no Git/MSYS path mangling (`C:/Program Files/Git`
  absent; verified on canonical package by p95/p93).
- **Caveat (scope mismatch, tracked under P12-A):** canonical ELF only
  references 3 of 7 shader filenames (`clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb`); `tri_static.*` and `dg_scene3d.*` are packaged as extra
  assets but the shipping ELF has no code path that loads them.
- Stale/malformed negative controls run by owner against `validate_sb.py`:
  1. Stale/corrupt `dg_2d.frag.sb` (byte 200 XOR 0xFF in a copy):
     `FAIL dg_2d.frag.sb: PS4 CRC32 mismatch (stored 0x1fd77411, computed 0xff75046e)`, rc=1.
  2. Missing `clear.frag.sb`: `validate_sb: missing required shader(s): clear.frag.sb`, rc=1.
  3. Wrong stage (`dg_scene3d.vert.sb` copied over `dg_2d.frag.sb`):
     `FAIL dg_2d.frag.sb: GNM stage type 1 != expected 2`, rc=1.
  All three rejected as required; positive dir still validates 7/7.

### P12-C — Host build / capture frames vs original captures

**Fresh build and tests (candidate `a520f1f1`, `C:\dgps4-a47\work\build-par12`):**

- Configure+build completed (log `work\build-par12-build.log`: 0 `FAILED`/`error:` lines; `ninja` re-run `ninja: no work to do` rc=0; `bin\` 119 executables; GCC 14.2.0, Release, Ninja).
- Host test suites (rc=0):
  - `dg_render_tests.exe`: `Summary: 468 checks, 0 failures` `[PASS]`
  - `dg_software_backend_parity_tests.exe`: `software_backend_parity checks=825 failures=0` `[PASS]`
  - `dg_ps4_gnm_tests.exe`: `Summary: 497 checks, 0 failures` `[PASS]`
  - `dg_ps4_video_presenter_tests.exe`: `Summary: 707 checks, 0 failures` `[PASS]`
  - `dg_ps4_video_presentation_tests.exe`: `Summary: 683 checks, 0 failures` `[PASS]`
  - `dg_ui_tests.exe`: `passed=122 failed=0 skipped=0 total=122`
  - `dg_video_tests.exe`: `PASS: 1115 checks`
  - `dg_host_av_tests.exe`: `checks=91 failures=0` with 2 SKIPs (`cache not staged at C:/dgps4-cache/host_av`)
- Render golden tests (`work\par12\render_out\render_test_output\`), PPM outputs byte-identical to committed goldens:
  - `quad_64x48.ppm` 9,229 B sha256 `d31755841c8ab7d93a9f9984ace1dd4ed38f324ddb431c56e86f936bcbee46a2` (`quad_64x48.png` `ed17f7cc…`)
  - `textured_32x32.ppm` 3,085 B sha256 `b51f89cbdde1b04a5c6bd3d843a5c43d800036d8ef963df10f41b48539a262f7` (`textured_32x32.png` `f6bcb469…`)
  - `triangle_32x32.ppm` 3,085 B sha256 `e007cdc510b66062401128f4b7fe2d43ad31c69108ccce538d71872a5959a824` (`triangle_32x32.png` `4a1b8ea5…`)
  - screenshot checks: `screenshot_auto.png` = `screenshot_upper.PNG` sha256 `282ef299…`, `screenshot_auto.ppm` = `screenshot_explicit.dat` sha256 `18252202…`.
- Video host presenter smoke:
  `dg_ps4_video_smoke_host.exe --width 960 --height 540 --frames 4 --shader-dir C:/dgps4-a47/work/par12/canonical_shaders --backend software`
  → `format=yuv420p movie=320x180 fps=24.000 movie_frames=48`, frames 0–3
  presented (`overlay_draws` 2→8, `movie_visible=1`, `new_frame=1`),
  `uploads=4 yuv=4 upload_failures=0 presents=4 movie_draws=4`,
  `videoout_owner=gnm_device`, `video: RESULT PASS`, rc=0.

**UI capture parity (fresh p88 harness on `build-par12\bin\dg_ui_real_flow_demo.exe`,
sha256 `8a57f66854d1df7bee70930e73552e1fdde530ea29d7317990cbc33b7fe15893`):**

Command (from `wt-par12`):
`python tools\ui\p88_capture_harness.py run --demo C:/dgps4-a47/work/build-par12/bin/dg_ui_real_flow_demo.exe --frames-dir C:/dgps4-a47/work/par12/p88_frames --originals-dir C:/dgps4-a47/work/par12/p88_originals --work-dir C:/dgps4-a47/work/par12/p88_imgdiff --evidence C:/dgps4-a47/work/par12/p88_parity_fresh.json --report C:/dgps4-a47/work/par12/p88_capture_fresh.json --port-label "candidate a520f1f1 fresh build-par12" --jobs 8`

- Evidence sha256: `p88_parity_fresh.json` 570,596 B `29e0186f…`; `p88_capture_fresh.json` 35,645 B `919ffc4c…`.
- Originals verified: 66 shots, 31,645,947 PNG bytes; manifest sha checks 32/32 (`p02_golden`) + 13/13 (`p49_boot_title`) + 21/21 (`p49_late_flow`) matched.
- Port frames: 84 rendered (28 scenarios × default/black/white clear) → 57 compared, 9 no-port-scenario entries.
- Results: **0/57 full-frame PASS (57 FAIL)**, **4 `UI_NEAR_MATCH`**, **53 `UI_RESIDUAL`**; mapping classes aligned 24, aligned_state_variant 4, partial_layer 29, no_port_scenario 9.
- Sidecars: 19/19 referenced scenarios have sidecar, `sidecar_fnv1a64_matched=19`, 0 mismatches.
- Full-frame metrics over 57 entries: MAE min/median/max 3.15 / 24.50 / 118.56; PSNR min/median/max 4.80 / 15.18 / 24.46 dB (default profile thresholds: MAE ≤ 8, PSNR ≥ 26 dB, changed-pixel fraction).
- The 4 near-match entries (opaque UI layer near-match; background excluded because it is the original WARP 3D render):
  - `p49_boot_05_title`: opaque MAE 2.65, opaque changed 4.28%, content_changed 5.17%, full-frame MAE 16.23 / PSNR 17.13 dB
  - `p49_late_03_probe_title2`: opaque MAE 2.69, opaque changed 4.33%, content_changed 5.29%, full 14.47 / 17.60 dB
  - `p02_006_video_05`: opaque MAE 2.68, opaque changed 4.28%, content_changed 5.16%, full 14.23 / 17.68 dB
  - `p02_139_title_after_save_b`: opaque MAE 2.68, opaque changed 4.32%, content_changed 5.29%, full 15.46 / 17.23 dB
- Reproducibility vs committed baseline `analysis/ui/runtime/p88_parity.json` (571,117 B, sha256 `9ad5c993…`): all 57 port `png_sha256` and `rgb_fnv1a64` values are identical; the only field difference across 66 entries is `port.sidecar_json_sha256` (57 entries), caused by the absolute `bindings` path embedded in sidecar JSON (fresh run uses `C:\dgps4-a47\work\wt-par12/...`), not by rendered pixels.
- 9 no-port-scenario entries: `p49_boot_04_splash_alliance`, `p49_boot_04b_boot_video_card`, `p49_late_56_after_rule_accept_b`, `p02_001_probe_01`, `p02_003_after_lang_confirm`, `p02_004_after_splash_wait`, `p02_005_after_splash_wait2`, `p02_118_after_fade`, `p02_141_continue_load2`.

**3D host capture parity (p23 evidence, branch `origin/agent-18/p23`, not merged
into candidate `a520f1f1`; flagged as branch evidence, not re-run here because
x08 runtime assets are not staged in this worktree):**

- `reports/tasks/p23.md` (20,598 B, sha256 `607ce09ff95568b0…`) and
  `analysis/rendering/p23_captures/parity_vs_p02.json` (22,176 B, sha256
  `51111d51b5b19c3ac04b378b53c8481059a07952ac7c682f018cedd3bf4ec8a6`), 30 pairs
  (5 host captures × 6 original p02 D3D11 gameplay screenshots 960x540):
  - against `057_bar_idle_1.png` (mean luma 68.49): `bar_scene` MAE 82.37 /
    PSNR 7.37 dB / luma 90.21; `bar_fam_standby_f0` 81.97 / 7.67 dB / 89.57;
    `bar_fam_standby_f3` 82.19 / 7.65 dB / 89.76; `bar_trick_overlay` 79.51 /
    7.83 dB / 78.18; `bar_ghost_overlay` 84.00 / 7.28 dB / 94.31.
  - Across all 30 pairs MAE 68.64–84.09, PSNR 7.28–8.95 dB → partial
    composition match only (camera framing, upright orientation, real
    textures/UVs, Fam idle overlay placement); not pixel parity.
  - `bar_scene` stats: 271 draws (133 opaque, 138 masked), 79 unique meshes,
    87 unique textures, 93 fallback-texture draws, 1,198,888 triangles, 271
    depth-writing draws, CPU reference rasterizer; parity causes: no
    lighting/shadows/emission/post, no 2D/UMG HUD or VN layer, 94/263 material
    params missing base-colour texture, torch flipbook actors unwired, 21
    gameplay `StaticMeshComponent`s missing.
- `dg_scene3d_cli.exe` was not re-run in `build-par12` (x08 runtime assets
  absent); p23 captures remain branch evidence until assets are staged.

### P12-D — Original exe renderer xrefs/pseudocode vs recovered port renderer code

Owner independent scan `work\par12\orig_exe_renderer_scan.py` (stdlib PE32+
parser; output `work\par12\orig_exe_renderer_scan.json`) on original exe
`9c657b78…` (151,393,064 B):

- 41 imported DLLs. **`dxgi.dll`** imports `CreateDXGIFactory`,
  `CreateDXGIFactory1`, `CreateDXGIFactory2`. No static `d3d11.dll`/`d3d12.dll`
  import — loaded dynamically: strings `d3d11.dll` 2, `d3d12.dll` 2,
  `D3D11CreateDevice` 6 (incl. `D3D11CreateDeviceAndSwapChain`, debug string
  `D3D11CreateDevice( Adapter.DXGIAdapter, DriverType…`, `AmdD3D11CreateDeviceExt`),
  `CreateDXGIFactory` 4. `vulkan-1.dll` 0, `d3dcompiler_47.dll` 0.
- Engine/source strings: `…\Source\Runtime\Windows\D3D11RHI\Private\Windows\WindowsD3D11Device.cpp`
  present; counts: `D3D11RHI` 20, `D3D12RHI` 29, `VulkanRHI` 109, `DXBC` 1,
  `SM5` 13, `SlateRHIRenderer` 2, `PostProcess` 59, `SceneColor` 19,
  `Tonemapper` 3, `UMG` 77, `ElectraPlayer` 14 (UE media player stack).
- Original exe is **Windows-only**: `Orbis` 0, `libSce` 0, `sceGnm` 0; the 4 raw
  `GNM` byte hits are entries in unrelated hash/digraph tables (context shows
  `drh\0 GNM`, `khk\0 GNM`, `mn\0\0 GNM`, `mvf\0 GNM`), not renderer code.
- Cooked config (`analysis/rendering/render_sources.json`): Default RHI DX11,
  only `PCD3D_SM5` shader archives shipped; `r.Nanite=False`,
  `r.RayTracing.*.ProjectEnabled=False`, `r.GenerateMeshDistanceFields=False`,
  `r.Shadow.Virtual.Enable=0`, `r.SkinCache.CompileShaders=False`,
  `r.Substrate=True`, `r.AntiAliasingMethod=1`,
  `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True`.

Mapping to recovered port renderer code:

| Original UE 5.8 behavior (evidence) | Port candidate (`a520f1f1`) | Verdict |
| --- | --- | --- |
| Dynamic D3D11 RHI + DXGI factory, SM5 DXBC shaders, full UE scene renderer (`WindowsD3D11Device.cpp`, `Tonemapper`, `PostProcess`, `SceneColor`) | PS4 GNM 2D backend (`ps4_gnm_backend.cpp`/`ps4_gnm_device_ps4.cpp`) + clean-room `dg_2d.*`/`clear.frag` GLSL via opengnm-psbc; no D3D11/DXBC path (platform target is PS4) | Expected platform replacement; shader coverage mismatch (next rows) |
| 76 lights / 82 components, DefaultLit 93 materials, SSAO/GI off | Unlit `textured * vcolor * tint` only (host scene3d); no light data | **MISMATCH** |
| 45 PostProcess materials, 9 PostProcessVolume/13 components, tonemapper, auto-exposure extended luminance range, FXAA | No HDR target, no tonemap/exposure/AA/post passes; 8-bit pass-through | **MISMATCH** |
| 89 static meshes 730,392 LOD0 tris + 5 WidgetComponents 3D UI | Host CPU rasterizer handles 79-mesh bar scene unlit (p23); shipping ELF has no 3D sink (`scene3d` 0 in ELF) | **MISMATCH** |
| 85 `.mp4` via ElectraPlayer/MediaTexture | `Ps4VideoPresenter` (YUV420p/RGBA8/NV12 upload, aspect-fit quad, pacer); canonical ELF `DG_VIDEO_ENABLE_OPENH264=OFF` → decode stub | **MISMATCH / BLOCKED** |
| UMG/Slate 2D UI (101 WidgetBlueprints, 145 TextBlocks) with authored sRGB `FLinearColor` | `src/ui/runtime` real asset flow + p88 frames; 4 near-match / 53 residual; opaque UI MAE ~2.65–2.69/255 on 4 title-like screens | **PARTIAL / MISMATCH** |
| 6 Niagara systems / 49 scripts, 10 emitters | None | **MISMATCH** |

**Limitation (truthful):** helper agent-58 (P12-D) announced the row at
2027-01-01T02:49Z but pushed no work: `origin/helpers/par12/agent-58` is still
only the FLEET auto-offer commit `5c9b30ba` (no merge-base with main, no
report). Deep Ghidra/IDA function-level xrefs and pseudocode for
`WindowsD3D11Device.cpp` / `Tonemapper` call sites were therefore **not
produced**; the owner's PE-import/string/config evidence above covers the
renderer stack identity and settings, not instruction-level pseudocode. This
is an explicit **BLOCKED** sub-item.

### P12-E — Color / aspect / tonemap parity

Evidence:

- **Original output reference:** all curated captures 960x540, 16:9, WARP
  (`analysis/rev/captures/golden_manifest.json` `session`: 960x540,
  `renderer` D3D11 software/WARP). `DefaultEngine.ini`: UE sRGB output,
  tonemapper with `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True`,
  `r.DefaultFeature.AutoExposure.Method=0`, `r.AntiAliasingMethod=1`,
  `r.DefaultFeature.MotionBlur=False`; 45 post-process materials incl.
  `M_PP_LevelLook`, `M_PP_SRSCelOutline`, `M_PP_ChobiDofBlur`,
  `M_SRS_Outline*`, fog.
- **Port host 2D (`software_backend.cpp`):** 8-bit straight-alpha pass-through
  — no sRGB decode of textures, no linear-space blending, no sRGB encode, no
  tonemap/HDR. Default surface 1280x720 (`src/render/renderer.h:195-196`), 16:9.
- **Port 2D GNM:** textures sampled with sRGB numeric format into
  `GNM_FMT_R8G8B8A8_SRGB` tiled colour targets
  (`ps4_gnm_device_ps4.cpp:320-346,844`), scanout `A8B8G8R8_SRGB`
  (`gnm_videoout_ps4.cpp:116`). **Clear-colour mismatch:**
  `ps4_gnm_device_ps4.cpp:595-598` writes `colorbuf[i] = clear_color.r/255.0f`
  directly into the sRGB render target. On a `_SRGB` RT the GPU encodes the
  clear value again: e.g. mid-grey clear 0.5 → software/host raw 128, GNM
  stores sRGB(0.5) ≈ 188. That is a double-gamma clear relative to the
  software path and to the original (which clears in linear and encodes once).
  Console-dependent proof requires hardware (BLOCKED).
- **UI colour parsing** `src/ui/runtime/ui_parse.cpp:101-166`: prefers authored
  sRGB `hex` (`RRGGBB` + float alpha, or `AARRGGBB` alpha-first, e.g. Continue
  `FF005A`) over dumped linear floats; falls back to
  `linear_to_srgb()` for `{r,g,b}` floats. This removes the earlier
  linear-as-sRGB darkening, consistent with the 4 near-match screens.
- **Aspect / resolution:** original captures 960x540 (16:9); port scene3d
  camera hardcodes `16/9` (`src/render/scene3d/scene_manifest.cpp:61`), host
  software default 1280x720 (16:9), GNM scanout 1920x1080 (16:9,
  `gnm_videoout_ps4.cpp:77-80`). Aspect ratio 16:9 is consistent; resolution is
  not the original 960x540 (p23 includes a `bar_scene_1080p` capture). No
  letterboxing policy is exercised because all paths are 16:9.
- **Measured colour results:**
  - p88 fresh (host software 2D): opaque UI layer on 4 near-match screens MAE
    2.65–2.69/255 (content changed 5.16–5.29%); 53 residual screens driven by
    background (original WARP 3D/lighting/post vs port solid clear) and
    translucent layer mismatch (translucent changed 0.50–0.60 in near-match
    entries); full-frame MAE up to 118.56, PSNR 4.8–24.46 dB.
  - p23 host 3D (origin/agent-18/p23): mean luma 78.18–94.31 vs original
    reference 68.49 (Δ +10..+26; panes/lamps clip to white) because there is
    no lighting/exposure/tonemap/post; luma hist16 intersection 0.49–0.59.
- **Verdict: MISMATCH.** UI authored-sRGB handling and 16:9 geometry are
  consistent; the original tonemap/exposure/post-process colour pipeline,
  linear lighting, translucency colour and sRGB clear behaviour are not
  reproduced. No console evidence exists for scanout sRGB encoding.

### Helper status (truthful)

- `agent-56` (P12-B, announced 2027-01-01T02:53Z): `origin/helpers/par12/agent-56`
  = commit `f87a8967` FLEET auto-offer only; no report, no `helper-done`.
  Owner sent status request in thread `par12` at 03:15Z. P12-B was verified
  directly by owner (above).
- `agent-58` (P12-D, announced 2027-01-01T02:49Z): `origin/helpers/par12/agent-58`
  = commit `5c9b30ba` FLEET auto-offer only; no report, no `helper-done`.
  Owner sent status request at 03:15Z. P12-D owner-verified as far as above;
  deep pseudocode/xrefs remain BLOCKED.
- Consequently no `reports/helpers/par12-agent-{56,58}.md` exist to cite; none
  are claimed.

### Stale evidence flags

- p92 `reports/evidence/p92/build-info.txt` / `SHA256SUMS.txt` pin the earlier
  p92 build (eboot `9c01f334…` 6,372,928 B, pkg `d5df89cd…`, elf `d6942f9a…`)
  — superseded by canonical p93 `c1d9a22a…` / ELF `a1b86d9f…` / eboot
  `38ff5b9e…`; only the 7 shader binaries and 7-line-endings-reconciled
  manifest are reused here.
- p95 notes repo-tip `analysis/video/prepared_movies_manifest.json` sha
  `1df0c144…` vs canonical package `370f53cf…` (uniform720), and p34 evidence
  pins stale `software_backend.cpp` hash (source `7179a4b9` vs evidence
  `80db1c7b`) — flagged as pre-existing drift outside par12 rows.
- p23 evidence (`analysis/rendering/p23_captures/`, `parity_vs_p02.json`) is on
  unmerged branch `origin/agent-18/p23`, absent from candidate tree `a520f1f1`;
  cited as branch evidence, not a candidate-tree artifact.
- Canonical ELF `a1b86d9f` built with `DG_VIDEO_ENABLE_OPENH264=OFF` (p95
  report; confirmed by the string in the ELF) — movie decode on PS4 is not
  functional in the canonical package.

## Changes

- Added this report `reports/tasks/par12.md` on branch `agent-47/par12`.
- No source/asset changes were made by par12; the work is parity measurement
  and evidence. (Existing candidate fixes evidenced: p88 UI authored-sRGB
  parsing in `src/ui/runtime/ui_parse.cpp`; unified GNM video presenter +
  OpenGNM 2D backend already present in candidate `a520f1f1`.)
- Out-of-repo verification artifacts created under `C:\dgps4-a47\work\par12\`
  (not committed: contains no original binaries; shrunk evidence only):
  `canonical_shaders/`, `neg_stale_shaders/`, `neg_missing_shader/`,
  `neg_wrong_stage_vs/`, `orig_exe_renderer_scan.json`,
  `orig_exe_renderer_scan.py`, `elf_main_markers.py`, `elf_scene3d_check.py`,
  `p88_frames/`, `p88_originals/`, `p88_imgdiff/`, `p88_parity_fresh.json`,
  `p88_capture_fresh.json`, `render_out/`, `build-par12-finalize.log`.

## Verification

All commands run on this Windows host from `C:\dgps4-a47\work\wt-par12`
(candidate `a520f1f1`) unless noted; outputs quoted above.

```
# Build state
cd C:\dgps4-a47\work\build-par12; ninja            -> "ninja: no work to do" rc=0
# Shader validation (positive)
python scripts\ps4\opengnm\validate_sb.py --sb-dir C:/dgps4-a47/work/par12/canonical_shaders
  -> 7x OK; "7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)" rc=0
# Negative controls: corrupt byte -> CRC mismatch rc=1; missing clear -> missing required rc=1;
#   swapped vert into frag slot -> "GNM stage type 1 != expected 2" rc=1
# Host tests (all rc=0)
build-par12\bin\dg_render_tests.exe                    -> 468 checks, 0 failures
build-par12\bin\dg_software_backend_parity_tests.exe   -> 825 checks, 0 failures
build-par12\bin\dg_ps4_gnm_tests.exe                   -> 497 checks, 0 failures
build-par12\bin\dg_ps4_video_presenter_tests.exe       -> 707 checks, 0 failures
build-par12\bin\dg_ps4_video_presentation_tests.exe    -> 683 checks, 0 failures
build-par12\bin\dg_ui_tests.exe                        -> passed=122 failed=0 skipped=0 total=122
build-par12\bin\dg_video_tests.exe                     -> PASS: 1115 checks
build-par12\bin\dg_host_av_tests.exe                   -> checks=91 failures=0 (2 SKIP: host_av cache not staged)
build-par12\bin\dg_ps4_video_smoke_host.exe --width 960 --height 540 --frames 4 \
  --shader-dir C:/dgps4-a47/work/par12/canonical_shaders --backend software
  -> video: RESULT PASS rc=0 (presents=4 movie_draws=4 overlay_draw_calls=8 upload_failures=0)
# Fresh p88 capture/parity on candidate build
python tools\ui\p88_capture_harness.py run --demo C:/dgps4-a47/work/build-par12/bin/dg_ui_real_flow_demo.exe \
  --frames-dir C:/dgps4-a47/work/par12/p88_frames \
  --originals-dir C:/dgps4-a47/work/par12/p88_originals \
  --work-dir C:/dgps4-a47/work/par12/p88_imgdiff \
  --evidence C:/dgps4-a47/work/par12/p88_parity_fresh.json \
  --report C:/dgps4-a47/work/par12/p88_capture_fresh.json \
  --port-label "candidate a520f1f1 fresh build-par12" --jobs 8
  -> rendered 84 frames; parity: 57 compared, 4 UI_NEAR_MATCH, 53 UI_RESIDUAL,
     0 full-frame PASS, 57 FAIL
# Original exe + ELF scans
python C:/dgps4-a47/work/par12/orig_exe_renderer_scan.py
  -> sha256 9c657b78… 151,393,064 B, 41 DLLs, dxgi imports 3, 0 Orbis/sceGnm
C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe C:/dgps4-a47/work/par12/elf_main_markers.py
C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe C:/dgps4-a47/work/par12/elf_scene3d_check.py
  -> Ps4GnmBackend 25 / Ps4GnmDevice 26 / Ps4VideoPresenter 25; scene3d/tri_static/dg_scene3d 0
# Original p23 branch evidence hashes
git show origin/agent-18/p23:analysis/rendering/p23_captures/parity_vs_p02.json -> sha256 51111d51… 22,176 B
git show origin/agent-18/p23:reports/tasks/p23.md -> sha256 607ce09f… 20,598 B
```

Cross-checks that passed: canonical 7 shader hashes match p92 manifest
entries and all 7 validate; p93 `final_delivery.json` `shader_manifest_sha256`
= `8cfd506e…` = CRLF manifest sha; LF-normalized manifests byte-equal; golden
render PPM hashes unchanged; p88 fresh port frames PNG-identical to committed
baseline 57/57; originals manifest sha checks 66/66 matched.

## Handoff / Next steps

1. **Fix-as-found (highest impact, renderer):** link the 3D GNM scene sink
   (`gnm_scene3d_ps4.cpp` / `dg_ps4_scene3d` path) into the shipping
   `ps4_app` ELF or explicitly scope the port to 2D UI+video; the canonical
   ELF currently cannot draw the 3D bar scene at all. This is the biggest
   original-vs-port renderer gap.
2. **Lighting/post/tonemap:** implement at least the original level look for
   the bar scene (8 bar lights → simple forward lighting, emission for
   lamps/panes, exposure/tonemap sRGB output) and the core `M_PP_LevelLook`
   behaviour; without it 3D captures stay at MAE 68–84 / PSNR 7–9 dB.
3. **sRGB clear fix (P12-E):** in `ps4_gnm_device_ps4.cpp:595-598` convert
   clear colour from sRGB bytes to linear before clearing the `_SRGB` RT (or
   clear a UNORM target) and A/B on console; add a host fake-device regression
   test asserting clear linearization.
4. **Aspect/resolution:** replace hardcoded `16/9` in
   `scene_manifest.cpp:61` with viewport-derived aspect and pin the intended
   render resolution (960x540 reference vs 1280x720 host default vs 1920x1080
   scanout) in one place.
5. **Video on PS4:** rebuild/replace canonical ELF with
   `DG_VIDEO_ENABLE_OPENH264=ON` (p95 blocker) so movie frames actually decode;
   then verify `Ps4VideoPresenter` on hardware (BLOCKED until console exists).
6. **Helper follow-up:** agent-56 (P12-B) and agent-58 (P12-D) delivered
   nothing beyond auto-offer commits; if deep D3D11 RHI xrefs/pseudocode are
   still required, re-assign P12-D pseudocode extraction (Ghidra) with a
   concrete task, otherwise treat P12-D's pseudocode sub-item as BLOCKED.
7. **Console:** all hardware-dependent verdicts (GNM draw execution, sRGB
   scanout, capture API, video decode, aspect on 720p/1080p displays) remain
   PENDING until a PS4 console is available; do not mark them PASS without
   console evidence.
