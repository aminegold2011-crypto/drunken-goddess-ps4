# p60 — PS4 GNM 2D spike: real textured quads and R8 font atlas

Static-link, shader and packaging evidence for a minimal **real** PS4 homebrew
sample that uploads converted game assets (BC7 sRGB UI button, BC3 sRGB help
icon, R8 font atlas page) and draws them with OpenGNM shaders compiled to
`.sb`:

| Item | Status |
| --- | --- |
| Shaders compiled (glslang 16.7.0 → `opengnm-psbc`) + `validate_sb.py` | **CONFIRMED on host** (4/4 valid, `target=base`) |
| Real assets extracted, hashed and staged | **CONFIRMED on host** (3/3 match `assets.lock.json`) |
| ELF cross-compile + link + static verification | **CONFIRMED on host** (`gnm_2d_sample.elf`, 1,036,152 B) |
| `create-fself` → `.oelf` + `eboot.bin` | **CONFIRMED on host** (fSELF magic `4f153d1d`) |
| Unsigned fake PKG `DGOD00005` (`PkgTool.Core` build + validate) | **CONFIRMED on host** (28 `[OK]`, 0 `[FAIL]`) |
| Byte-reproducible rebuilds (same `--out-dir`, same tools) | **CONFIRMED on host** (identical `SHA256SUMS.txt`) |
| CI job `ps4-gnm-2d-sample` + `scripts/ps4/ci/build-ps4-gnm-2d-sample.sh` | Script bash-syntax-checked, workflow validated (`validate-workflow.py`, 0 errors); **Linux CI run not yet executed from this branch** |
| Execution on PS4 hardware (image, stdout `RESULT PASS`) | **PENDING** — no PS4 hardware in the build environment; runbook below |

The sample never draws a placeholder: every texture, glyph quad and shader is
real converted game data or compiled from the committed GLSL sources. There is
no fallback font, no synthetic bitmap and no stubbed decode path.

## What the sample draws

One 1280x720 triple-buffered frame (`GNM_FMT_R8G8B8A8_SRGB`, tiled, registered
with VideoOut as `A8B8G8R8_SRGB`), rendered `--frames N` times (default 2) and
presented through `sceGnmSubmitAndFlipCommandBuffers`:

1. **Clear pass** — embedded fullscreen VS (`GNM_EMBEDDED_VSH_FULLSCREEN`) +
   `clear.frag.sb`, 16-byte constant buffer `vec4(0.045, 0.055, 0.090, 1.0)`
   at PS user-data slot 0 (deep indigo), `GNM_PT_RECTLIST`, 3 vertices.
   A GPU EOP label write + `WaitMem` + `WaitGraphicsWrite(GNM_ACQUIRE_TARGET_CB0)`
   retires the clear before the colour writes.
2. **BC7 sRGB UI button** — `base_button_normal_.bc7` (940x164, native 1:1)
   at screen rect `(170, 40, 940, 164)`, UV `(0..1, 0..1)`, white vertex
   colour, `sample_2d.vert.sb` + `sample_2d.frag.sb`.
3. **BC3 sRGB help icon** — `help_icon.bc3` (500x500 source) scaled to
   `(60, 250, 400, 400)`, UV `(0..1, 0..1)`, white vertex colour, same pair of
   2D shaders.
4. **Three R8 font atlas runs** (`font_atlas_039.r8`, 1024x1024, face
   `oswald_medium`, `sample_text.frag.sb`; page rects are mapped to
   `gx = origin_x + pen_x + bearing_x`, `gy = baseline_y - bearing_y`,
   `pen_x += advance_q6 / 64`):

| Run | Text | Size | Origin x / baseline y | Colour | Records | Drawn quads | Kern pairs | Advance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `title` | `DRUNKEN GODDESS` | 48 px (`size_q4=192`) | 500 / 320 | `(1.0, 1.0, 1.0, 1.0)` | 15 | 14 | 2 | 246.6094 px |
| `subtitle` | `PS4 GNM 2D SAMPLE` | 24 px (`size_q4=96`) | 500 / 392 | `(1.0, 0.85, 0.55, 1.0)` | 17 | 14 | 2 | 132.1094 px |
| `detail` | `real BC7 + BC3 + R8 atlas` | 24 px (`size_q4=96`) | 500 / 444 | `(0.65, 0.80, 1.0, 1.0)` | 25 | 19 | 1 | 159.2812 px |

Per frame: **49 quads** (2 textured + 47 non-empty glyph quads), 98 triangles,
294 vertices. Glyph metrics are generated at build time by
`tools/ps4/gnm_2d_sample/scripts/gen_glyph_header.py` from
`analysis/fonts/font_atlas_manifest.json` and `assets.lock.json`; the header is
5,920 bytes (`sha256 392c5383593a63b8e6049f357aba371dd0ce5ab8e41f02c6cf1bee5f07837159`,
57 glyph records). Expected line metrics (`line_q6`): title
`[2473, -599, 0, 3072]`, subtitle/detail `[1236, -300, 0, 1536]`.

## Source layout

```text
tools/ps4/gnm_2d_sample/
  build.py                       reproducible builder (see "Build" below)
  assets.lock.json               pinned bundle packs, font atlas, staged assets
  shaders/clear.frag.glsl        embedded-fullscreen clear PS
  shaders/sample_2d.vert.glsl    2D VS: NDC pos, UV, vertex colour
  shaders/sample_2d.frag.glsl    sampler2D * vertex colour
  shaders/sample_text.frag.glsl  R8 coverage -> straight-alpha text colour
  scripts/gen_glyph_header.py    generates sample_glyphs.h + glyph-summary.json
  src/main.cpp                   standalone VideoOut + GNM sample (~1150 lines)
  README.md                      usage summary
scripts/ps4/ci/build-ps4-gnm-2d-sample.sh   Linux CI entry point
.github/workflows/build-ps4.yml             job ps4-gnm-2d-sample
```

`src/main.cpp` is a standalone PS4 program (no engine dependency) that mirrors
the GNM/VideoOut call sequences of the repo's PS4 backend
(`src/render/ps4/ps4_gnm_device_ps4.cpp` + `gnm_videoout_ps4.cpp`). At runtime
it verifies every staged asset against the byte length and FNV-1a 64 values
emitted into `sample_glyphs.h` from `assets.lock.json`, so a missing or
corrupted payload fails loudly instead of rendering garbage.

## GNM recipes and constants

All constants below are from the OpenGNM headers used to build the sample
(`opengnm-psbc` work tree, pinned by `scripts/ps4/opengnm/build_psbc.py`).

### Texture formats and upload

| Staged asset | GNM format | Encoding (`GnmDataFormat` bit layout: surfacefmt:8, chantype:4, chanx/y/z/w:3 each) | Bytes |
| --- | --- | --- | --- |
| `textures/base_button_normal_.bc7` | `GNM_FMT_BC7_SRGB` | `GNM_IMG_DATA_FORMAT_BC7=0x29`, `NUM_FORMAT_SRGB=0x9`, `CHAN_X/Y/Z/W=4/5/6/7` → **`0x00fac929`** | 154,160 |
| `textures/help_icon.bc3` | BC3 sRGB (`GNM_DATA_FORMAT_INIT(...)`) | `GNM_IMG_DATA_FORMAT_BC3=0x25`, SRGB, X/Y/Z/W → **`0x00fac925`** | 250,000 |
| `fonts/font_atlas_039.r8` | `GNM_FMT_R8_UNORM` | `IMG_DATA_FORMAT_8=0x1`, `UNORM=0x0`, `X, CONST0, CONST0, CONST1` → **`0x00204001`** | 1,048,576 |
| (render target) | `GNM_FMT_R8G8B8A8_SRGB` | `8_8_8_8=0xa`, SRGB, X/Y/Z/W → `0x00fac90a` | 3,686,400 each |

OpenGNM names `GNM_FMT_BC3_UNORM` but not a BC3 sRGB constant, so `main.cpp`
builds it with `GNM_DATA_FORMAT_INIT(GNM_IMG_DATA_FORMAT_BC3,
GNM_IMG_NUM_FORMAT_SRGB, GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W)` —
the same encoding as `GNM_FMT_BC7_SRGB`/`GNM_FMT_BC1_SRGB` with the BC3
surface format.

Upload sequence (`load_texture()` in `src/main.cpp`):

1. Read file, compute FNV-1a 64, require `bytes == lock.bytes` and
   `fnv == lock.fnv1a64` (fails with exit 3 otherwise).
2. `GnmTextureCreateInfo`: `texturetype=GNM_TEXTURE_2D`, `width/height` from
   the lock, `depth=1`, `pitch=width`, `nummiplevels=1`, `numslices=1`,
   `numfragments=1`, `tilemodehint=GNM_TM_DISPLAY_LINEAR_GENERAL` (`0x1f`),
   `mingpumode=GNM_GPU_BASE`.
3. `sceGnmCreateTexture` → `sceGnmTexCalcByteSize`; the computed GNM surface
   size must equal the file size (154,160 / 250,000 / 1,048,576 — 940, 500 and
   1024 are all multiples of 4, so 4x4 BC blocks and R8 rows are tightly
   packed at `pitch == width`).
4. `sceGnmDirectMemoryAllocate(size, pow2_ceil(max(align, 256)),
   GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW)`, flat `memcpy`,
   `sceGnmTexSetBaseAddress`, `sceGnmTexSetMemoryType(GNM_MEMORY_READONLY, false)`.

This is the spike's simple **display-linear** path. The production UI renderer
(p22/p62) is expected to use tiled textures (`GNM_TM_THIN_2D_THIN`, index
`0xe`, alignment 32,768, power-of-two padded dimension); the sample
deliberately keeps format verification, hashing and the draw path independent
of that tiling choice so it can be swapped in later.

### Vertex / descriptor ABI (shared with p67 shader bank)

* `Vertex` = 32 bytes: `float2 pos` at +0 (location 0, canonical NDC),
  `float2 uv` at +8 (location 1), `float4 colour` at +16 (location 2).
* Fetch shader: built from the compiled VS input semantic tables
  (`sceGnmVsShaderInputSemanticTable`, `sceGnmVsShaderInputUsageSlotTable`) via
  `sceGnmFetchShaderCalcSize` / `sceGnmCreateFetchShader`, then
  `sceGnmVsRegsSetFetchShaderModifier`. VS user-data slot 0 points at the fetch
  shader.
* VS user-data slot 2 = `GnmBuffer[3]` (`sceGnmCreateVertexBuffer`):
  `R32G32_FLOAT` stride 32 @ +0, `R32G32_FLOAT` stride 32 @ +8,
  `R32G32B32A32_FLOAT` stride 32 @ +16.
* PS user-data slot 0 (2D/text shaders) = `Ps2DDescSet { GnmTexture tex;
  GnmSampler samp; }`, 0x30 bytes (texture at +0x00, sampler at +0x20).
* PS user-data slot 0 (clear) = `ClearDescSet { GnmBuffer }`, 0x10 bytes,
  wrapping a 16-byte `vec4` constant.
* Draws use `GNM_PT_TRILIST`, `GNM_CULL_NONE`, CCW, `GNM_PROVOKINGVTX_FIRST`,
  `sceGnmDrawCmdDrawIndexAuto` (indexed-style auto draw), vertex batches
  chunked at 16,384 vertices (largest batch here is 114 vertices, so one chunk).
* Blend: `GNM_COMB_DST_PLUS_SRC`, colour `SRC_ALPHA`/`ONE_MINUS_SRC_ALPHA`,
  separate alpha `ONE`/`ONE_MINUS_SRC_ALPHA`.
* Sampler: clamp-last-texel X/Y, bilinear min/mag, point mip/Z, `minlod=0`,
  `maxlod=0xfff`.
* Depth: zeroed `GnmDbRenderControl` + `GnmDepthStencilControl` with
  `zfunc = stencilfunc = GNM_DEPTH_COMPARE_NEVER`; no depth target bound.
* Viewport: `GnmSetViewportInfo` scale `(640, 360, 0.5)`, offset `(640, 360,
  0.5)`, `dmin=0`, `dmax=1`; `GnmViewportTransformControl` with scale/offset
  enables, perspective divide off, `invertw=true` → canonical top-left NDC
  (`x=-1 → 0`, `x=+1 → 1280`, `y=-1 → 0`, `y=+1 → 720`).
* Shader binaries: `sceGnmShaderBinaryGetMetadata` → stage header blob and code
  blob copied into separate direct memory allocations (256-byte
  `GNM_ALIGNMENT_SHADER_BYTES`, `WC_GARLIC`), register addresses fixed up via
  `sceGnmVsRegsSetAddress` / `sceGnmPsRegsSetAddress`, and
  `ps->registers.spibaryccntl = 0` (same as `load_stage()` in
  `ps4_gnm_device_ps4.cpp`).

### Command buffer, render targets and presentation

* Command buffer: `GNM_INDIRECT_BUFFER_MAX_BYTESIZE` (0x3ffffc ≈ 4 MiB), 64 KiB
  aligned direct memory, `sceGnmCmdInit`; per frame `sceGnmCmdReset` +
  `sceGnmDrawCmdInitDefaultHardwareState` +
  `sceGnmDrawCmdWaitUntilSafeForRendering(handle, buffer_index)`.
* Three render targets: `sceGpaFindOptimalSurface(GPA_SURFACE_COLORDISPLAY, 32,
  1, false, sceGnmGpuMode())` → `sceGnmRtCreateColorTarget(GNM_FMT_R8G8B8A8_SRGB,
  1280, 720, 1, 1, 1, tilemode, gpu, ...)` → direct memory →
  `sceGnmRtSetBaseAddr` → `sceVideoOutRegisterBuffers` (A8B8G8R8_SRGB, tiled,
  16:9, pitch = `sceGnmRtGetPitch`).
* VideoOut: `sceVideoOutOpen(0, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr)`,
  `sceVideoOutGetResolutionStatus`, `sceKernelCreateEqueue`, flip events via
  `sceVideoOutAddFlipEvent`, `sceVideoOutSetFlipRate(handle, 0)` (60 Hz).
* Present: `sceGnmFlushGarlic` → `sceGnmSubmitAndFlipCommandBuffers(1, &dcb,
  &dcb_bytes, nullptr, nullptr, handle, buffer, 1 /* VSYNC flip */, frame)` →
  `sceGnmSubmitDone`; at most 2 flips in flight, both flip events are awaited
  (`sceKernelWaitEqueue`, 500 ms timeout) before exit; `finish()` requires
  `submitted == completed == --frames`.
* Static imports: 63 undefined symbols, 36 `sce*`; `DT_NEEDED` =
  `libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`.

## Shaders

Pipeline: committed GLSL (`#version 450`,
`GL_ARB_separate_shader_objects`) → `glslang -V --quiet -S <stage>` → SPIR-V →
`opengnm-psbc -s <stage> -f <spv> -o <sb> -4` (GFX7 / `base`; `-n` for `neo`) →
`scripts/ps4/opengnm/validate_sb.py --allow-missing-required --target base`.
`--allow-missing-required` is needed only because the validator's
`REQUIRED_SHADERS` list hard-codes the five main-renderer shader names from
`src/render/ps4/shaders/`; the p60 shader set is still validated for PSSL
version, GNM stage type, target and non-empty GCN code. `opengnm-psbc` prints
`Unsupported SPIR-V capability: SpvCapabilityShader (1)` while compiling the
vertex shader and exits 0; the resulting `.sb` passes validation.

| Shader (`.sb`) | Stage | Size | SHA-256 | CRC32 | GCN code | PSSL codesize |
| --- | --- | --- | --- | --- | --- | --- |
| `clear.frag.sb` | PS (`gnm_type=2`) | 240 B | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | `0xeb175efc` | 68 B | 176 |
| `sample_2d.vert.sb` | VS (`gnm_type=1`) | 228 B | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | `0xe5383e57` | 60 B | 164 |
| `sample_2d.frag.sb` | PS (`gnm_type=2`) | 340 B | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | `0x1fd77411` | 164 B | 276 |
| `sample_text.frag.sb` | PS (`gnm_type=2`) | 328 B | `b966927314ef8f930c23075ac3e5579252652f54436b13e9798204b15010712b` | `0xeb1e764a` | 152 B | 264 |

`shader-manifest.json` (`validate_sb.py --manifest`):
`sha256 a522c3f2d273b73bbed378d8e1f03e9f34e30510460afc2545d0aeb037c11026`.
All four `.sb` are staged under `app0/assets/shaders/` in the fake PKG and land
at `/app0/assets/shaders/` on console.

## Real assets and provenance

All payloads come from the public `bundle-uniform720-v1` release of this repo
(never committed; downloaded or supplied locally) and are pinned in
`tools/ps4/gnm_2d_sample/assets.lock.json`
(`sha256 fae82121bd45e521a3eaf947aa4b29174d9a22eeba369a4a48258c46c7bce7ca`):

| Bundle file | Bytes | SHA-256 |
| --- | --- | --- |
| `manifest.json` | — | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `ui.dgpack` | 73,603,712 | `cd13831cfc9902cf9383c89086c4ef50b50a8d3c1a2666efcef4783916fc9aab` |
| `fonts.dgpack` | 41,789,450 | `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e` |
| `core.dgpack` | 915,955 | `135f795c2a424ddd481f0112b17ff8bbb12eba48b8952f9dde9684c41a872f69` |

Staged assets (extracted with `tools/assets/dgpack.py`, verified by build.py,
and re-verified on console by `main.cpp` before upload):

| Staged path (`/app0/assets/...`) | Origin | Dimensions | Bytes | SHA-256 | FNV-1a 64 |
| --- | --- | --- | --- | --- | --- |
| `textures/base_button_normal_.bc7` | `ui.dgpack` entry `textures/ui/common/texture/base_button_normal_`, offset 26,441,216, stored=raw=154,160 B, `mip_count=1`, `srgb=true` | 940x164 BC7 | 154,160 | `6b96aebe6c6a09d91c8738568bd54cf85edeb36f2f21ec2d03645b5964129946` | `0x4bb9750689ad6b39` |
| `textures/help_icon.bc3` | `ui.dgpack` entry `textures/ui/common/texture/help_icon`, offset 28,478,464, stored=raw=250,000 B, `mip_count=1`, `srgb=true` | 500x500 BC3 | 250,000 | `028f00d1db2ba29b859461a33ac6387a7e10fbed949e77b7a42c29a8c577a578` | `0x6ed2f9a782ae349c` |
| `fonts/font_atlas_039.r8` | Atlas page 39 of the committed R8 bake (`analysis/fonts/font_atlas_manifest.json`, `sha256 85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`), face `oswald_medium` | 1024x1024 R8 UNORM | 1,048,576 | `e9d262b4486e6fd0ce002a8c633b7aff3b96b89ef40511824af00aa287cb270e` | `0xaef4358639942dab` |

Font atlas build (when `--font-atlas-dir` is not given): `build.py` extracts 17
real font payloads (`data/ui/font_manifest.json`: 15 from `fonts.dgpack`, 2
from `core.dgpack`), verifies each against the manifest's byte count/SHA-256,
runs `tools/assets/bake_font_atlas.py --pixel-format r8` and requires the
re-baked manifest SHA-256 to equal the committed `85f200d7...`. Observed bake
summary: 17 faces selected / 15 baked (`noto_emoji`, `noto_serif_tibetan`
unbaked), 47 pages, 92,157 glyph records (92,011 non-empty), 11,595 kerning
pairs, padding 1, 49,283,072 page bytes (47 MiB), 0 unexplained misses,
fonttools 4.69.1 / FreeType 2.13.2 (freetype-py 2.5.1).

## Build

### Reproducible builder

```bash
python3 tools/ps4/gnm_2d_sample/build.py \
  --out-dir OUT \
  --bundle-dir BUNDLE_UNIFORM720_V1 \
  --openorbis /path/to/openorbis \
  --glslang /path/to/glslang \
  --psbc /path/to/opengnm-psbc \
  --opengnm-include /path/to/opengnm/include \
  --libopengnm /path/to/libopengnm.a
```

`build.py` (re)creates `--out-dir`, runs these stages and fails on the first
verification mismatch (exit 1; writes `status=failed` to `build-info.txt`;
usage errors exit 2):

1. `gen_glyph_header.py` → scratch `sample_glyphs.h` + `glyph-summary.json`.
2. Compile the 4 shaders (glslang → `opengnm-psbc`) and run `validate_sb.py`;
   stage `.sb` files and write `shader-manifest.json`, `shader-compile.log`,
   `shader-validate.log`.
3. Verify + stage the two UI textures from `ui.dgpack` (or `--ui-raw-dir`) and
   the R8 atlas page (from `--font-atlas-dir`, `--fonts-root`, or by extracting
   and baking from `--bundle-dir`); write `asset-verify.log`.
4. Compile `src/main.cpp` with `clang++ --target=x86_64-pc-freebsd12-elf -O2
   -std=c++17` and link with `ld.lld -pie --script=link.x` against `crt1.o`,
   `-lc -lkernel -lc++ libopengnm.a -lSceGnmDriver -lSceVideoOut`.
5. Inspect the ELF (`readelf -h/-d/--dyn-syms`): ELF64/X86-64/DYN, required
   `DT_NEEDED`, ≥30 `sce*` imports, 15 required imports, 11 embedded markers
   (`gnm-2d-sample: `, `RESULT PASS`, `RESULT FAIL`, shader names, asset names,
   `oswald_medium`).
6. `create-fself -in=<abs elf> -out=<abs oelf> -eboot=<abs eboot> --paid
   0x3800000000000011`, check `oelf` ELF magic and `eboot.bin` magic `4f153d1d`,
   `readoelf -h`.
7. Package the unsigned fake PKG (`DGOD00005`, content id
   `IV0000-DGOD00005_00-DRUNKENGODDESS00`, title `Drunken Goddess PS4 GNM 2D
   Sample`, version 1.00): stage `eboot.bin`, `app0/assets` → `assets/`,
   `sce_sys/about/right.sprx`, `sce_module/libc.prx`, `libSceFios2.prx` and a
   procedural icon from `scripts/ps4/ci/make_ps4_icon.py` (never game art);
   build SFO + GP4 with `scripts/ps4/build_pkg.py` (`sfo`, `gp4` — keeps the
   repo's workaround for the OpenOrbis v0.5.4 `create-gp4` nested-`<rootdir>`
   bug), pin `<volume_ts>2025-01-01 00:00:00</volume_ts>`, then run
   `PkgTool.Core pkg_build` and `pkg_validate` directly and require 28 `[OK]`
   and no `[FAIL]`.
8. Write `build-info.txt`, `record_artifacts`, `run-manifest.json`
   (`dg.ps4-gnm-2d-sample-run/1`) and `SHA256SUMS.txt`; remove `.scratch` unless
   `--keep-scratch` (it is excluded from `SHA256SUMS.txt`).

Tool overrides/env: `--clangxx --ld --readelf --create-fself --readoelf`,
`OO_PS4_TOOLCHAIN`, `GLSLANG_VALIDATOR`, `PSBC`, `OPENGNM_INCLUDE`,
`LIBOPENGNM`, `PS4_CXX`, `PS4_LD`, `PS4_READELF`. `--shader-target base|neo`,
`--skip-pkg`, `--keep-scratch`. `run_id` comes from `GITHUB_RUN_ID` or
`BUILD_RUN_ID`, else `local`.

### Determinism

Two consecutive full builds from `--bundle-dir` only (fonts extracted + atlas
baked) into the same `--out-dir` produced identical `SHA256SUMS.txt` (33 files,
`sha256 f65a2874bcb9b236c0545e3b46d938933aabd2a23969049acaac8ca24d5c6d93`,
0 differing lines), with identical asset, shader and ELF hashes across
different output directories as well.

Caveat: `create-fself` embeds the absolute `-in=` ELF path into the `.oelf` and
`eboot.bin`, and the fake PKG contains that eboot. The ELF, `.sb`, staged
assets and staged `app0/assets` tree are path-independent; `.oelf`,
`eboot.bin` and the `.pkg` are byte-identical only when rebuilt into the same
`--out-dir` path with the same tool versions. Log files that echo command lines
(`compile.log`, `shader-validate.log`, `font-atlas-bake.log`, ...) likewise
contain the build's absolute paths.

### CI

`.github/workflows/build-ps4.yml` defines job `ps4-gnm-2d-sample` (Ubuntu,
60 min timeout, 12 steps) and adds path filters for
`tools/ps4/gnm_2d_sample/**`, `tools/assets/bake_font_atlas.py`,
`tools/assets/dgpack.py`, `analysis/fonts/font_atlas_manifest.json`,
`analysis/fonts/font_atlas_corpus.json` and `data/ui/font_manifest.json`.
The job reuses the same OpenOrbis v0.5.4 cache/install, clang-18/lld-18 and
glslang 16.7.0 steps as the other PS4 jobs, installs
`freetype-py==2.5.1` + `fonttools==4.69.1` into
`$RUNNER_TEMP/p60-venv` (`--system-site-packages`, so `python3-yaml`/`mako`
remain visible to `build_psbc.py`) and runs
`scripts/ps4/ci/build-ps4-gnm-2d-sample.sh` with `PYTHON` pointing at that
venv and `PS4_COMPAT_LIBDIR` at the PkgTool.Core libssl1.1 compat directory.

`build-ps4-gnm-2d-sample.sh`:

1. Verifies the toolchain files and host tools.
2. Builds `opengnm-psbc` (`scripts/ps4/opengnm/build_psbc.py` with
   clang-18/ar on Linux, `--jobs`) and Orbis `libopengnm.a`
   (`scripts/ps4/opengnm/build_opengnm_ps4.py`), keeping their logs and
   `*-build-info.txt`.
3. Downloads `manifest.json ui.dgpack fonts.dgpack core.dgpack` from
   `https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/bundle-uniform720-v1/`
   unless a local bundle (`PS4_GNM_2D_BUNDLE_DIR` / `PS4_BUNDLE_DIR`) or local
   pre-extracted inputs (`PS4_GNM_2D_FONT_ATLAS_DIR`, `PS4_GNM_2D_UI_RAW_DIR`)
   are given.
4. Runs `build.py` and copies `build.log`, `psbc-build.log`,
   `opengnm-ps4-build.log`, `psbc-build-info.txt`,
   `opengnm-ps4-build-info.txt` into `PS4_OUT_DIR`.
5. Re-checks the produced artifacts: eboot magic `4f153d1d`, `RESULT PASS`
   marker in the ELF, all four `.sb` and three real assets staged, PKG magic
   `7f434e54`, exactly 28 `[OK]` and no `[FAIL]` in `pkg-build.txt`.
6. Rewrites `SHA256SUMS.txt` over the complete output and runs
   `sha256sum -c`. On failure before completion, `on_exit` writes
   `status=failed(exit=N)` to `build-info.txt` and checksums.

The artifact is uploaded as `ps4-gnm-2d-<run_id>-<run_attempt>`
(`if-no-files-found: error`, retention 14 days); the job summary echoes
`build-info.txt`, `asset-verify.log` and `SHA256SUMS.txt` and states that
console execution is pending. A `run_id`-stamped `run-manifest.json` and
`build-info.txt` are written by `build.py` from `GITHUB_RUN_ID`.

## Host verification evidence (local build, run id `local`)

Host: Windows-2022Server 10.0.20348 (AMD64), Python 3.12.10, clang 20.1.8,
LLD 20.1.8, glslang 16.7.0, `opengnm-psbc` `sha256 70b3c847...`,
`libopengnm.a` `sha256 fd82adff...`, OpenOrbis v0.5.4.

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| `gnm_2d_sample.elf` | 1,036,152 | `4c7a2fc2799cf8a668a1b97724561cc7f67c593865426938b90389de9f444bf9` |
| `gnm_2d_sample.oelf` | 1,078,072 | `6cd87d6db641cd12b6387163007950510e1dd9db5e79101a93fc4a5d8f4c6ddd` |
| `gnm_2d_sample.eboot.bin` | 734,256 | `c3df35d969c264e21462659318b68adc8cdca502d1f676fc5d2cedbd79ec5db9` |
| `IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `c233265425b420ba3aa6361dba19be2eb39fbdba8594cfc1a8dc695b127c823b` |

Build checks passed: 4/4 SPIR-V + `.sb` files, shader manifest set, 3/3 assets
(lock bytes + SHA-256 + FNV-1a 64, plus dgpack offsets), object 68,152 B, ELF
magic/class/machine/type, 3/3 `DT_NEEDED`, 36 `sce*` imports, 15/15 required
imports, 11/11 embedded markers, oelf/eboot magics, 28/28 PKG `[OK]` checks.
`SHA256SUMS.txt` covers 33 files and self-verifies.

`build-info.txt` explicitly records `console_run_pending=1` and
`console_run_status=pending (no PS4 hardware in build environment; run on
console per docs/ps4/gnm_2d_spike.md)`; `run-manifest.json` records
`"console": {"status": "pending", "expected_marker": "gnm-2d-sample: RESULT PASS", ...}`.

## Console runbook (PENDING — no PS4 hardware in the build environment)

This runbook is the exact procedure to turn the console-PENDING row into
evidence. None of the console steps below have been executed yet; treat every
console outcome (including stdout capture path and pixel output) as unverified
until observed.

### 0. Prerequisites

* PS4 on a homebrew-capable firmware with GoldHEN (or equivalent) loaded at
  XMB, on the same LAN as the build/analysis host; FTP (default 2121) and Klog
  (TCP 3232) reachable (see `docs/ps4/device_run_checklist.md` /
  `docs/ps4/device_testing.md` for the CONFIRM table).
* A build output directory containing the artifacts listed above
  (from the CI artifact `ps4-gnm-2d-<run_id>-<run_attempt>` or a local build).
* Verify the artifact set before transfer:
  `sha256sum -c SHA256SUMS.txt` inside the output directory; record
  `build-info.txt` (`content_id`, hashes) and `run_id`.

### 1. Start log capture before launching

```bash
python scripts/ps4/device/ps4_log_capture.py <console-ip> --port 3232 \
  --out run-p60/logs/klog.log --seconds 180 --json
```

Keep this running from before install/launch through the sample's exit.

### 2. Install the fake PKG

```bash
python scripts/ps4/device/ps4_ftp.py put <console-ip> \
  IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg \
  /data/pkg/IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg --anonymous --makedirs --json
```

On the console, open the Package Installer (GoldHEN / Debug Settings menu),
install `/data/pkg/IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg`, and confirm that
**Drunken Goddess PS4 GNM 2D Sample** appears on the XMB. The package is
unsigned fake-PKG signed (dev/homebrew install path), not a retail-signed PKG.

### 3. Launch and capture stdout (`RESULT PASS`)

Launch **Drunken Goddess PS4 GNM 2D Sample** from the XMB. Homebrew `printf`
output is expected on the Klog stream (confirm on device); the process exits on
its own after 2 rendered/flipped frames (default `--frames 2`, `hold_ms=0`)
with exit code 0.

Expected stdout sequence (values marked `...` depend on GNM surface sizes and
viewport; the key lines must match exactly):

```text
gnm-2d-sample: starting p60 GNM 2D sample: asset_dir=/app0/assets frames=2 hold_ms=0
gnm-2d-sample: shader clear.frag.sb header_bytes=... code_bytes=... OK
gnm-2d-sample: shader sample_2d.vert.sb header_bytes=... code_bytes=... OK
gnm-2d-sample: shader sample_2d.frag.sb header_bytes=... code_bytes=... OK
gnm-2d-sample: shader sample_text.frag.sb header_bytes=... code_bytes=... OK
gnm-2d-sample: fetch shader bytes=... OK
gnm-2d-sample: loaded asset textures/base_button_normal_.bc7 bytes=154160 fnv1a64=0x4bb9750689ad6b39 OK
gnm-2d-sample: texture textures/base_button_normal_.bc7 940x164 BC7_SRGB gnm_bytes=154160 align=... OK
gnm-2d-sample: loaded asset textures/help_icon.bc3 bytes=250000 fnv1a64=0x6ed2f9a782ae349c OK
gnm-2d-sample: texture textures/help_icon.bc3 500x500 BC3_SRGB gnm_bytes=250000 align=... OK
gnm-2d-sample: loaded asset fonts/font_atlas_039.r8 bytes=1048576 fnv1a64=0xaef4358639942dab OK
gnm-2d-sample: texture fonts/font_atlas_039.r8 1024x1024 R8_UNORM gnm_bytes=1048576 align=... OK
gnm-2d-sample: videoout open handle=... display=...
gnm-2d-sample: render target 0 bytes=... align=... pitch=... tilemode=0x...
gnm-2d-sample: render target 1 bytes=... align=... pitch=... tilemode=0x...
gnm-2d-sample: render target 2 bytes=... align=... pitch=... tilemode=0x...
gnm-2d-sample: targets 1280x720 GNM_FMT_R8G8B8A8_SRGB tiled x3 registered
gnm-2d-sample: init OK
gnm-2d-sample: text run title face=oswald_medium size_q4=192 glyphs=15 quads=14 advance_px=246.61
gnm-2d-sample: text run subtitle face=oswald_medium size_q4=96 glyphs=17 quads=14 advance_px=132.11
gnm-2d-sample: text run detail face=oswald_medium size_q4=96 glyphs=25 quads=19 advance_px=159.28
gnm-2d-sample: frame 0 buffer=0 quads=49 vertices=294 dcb_bytes=...
gnm-2d-sample: submit flip frame=0 buffer=0 arg=0 OK
... (same four lines for frame 1, buffer=1, arg=1)
gnm-2d-sample: flips submitted=2 completed=2
gnm-2d-sample: frames=2 flips=2 shaders=4 textures=3 text_runs=3 glyph_quads=47 total_quads=49
gnm-2d-sample: RESULT PASS
```

**Pass criteria:** the captured Klog contains `gnm-2d-sample: init OK` and
`gnm-2d-sample: RESULT PASS`, with `flips submitted=2 completed=2`, no
`gnm-2d-sample: ERROR:` line and no crash/hang before exit. Archive the
Klog excerpt with the artifact hashes.

### 4. Visual capture (recommended: held loose-ELF run)

The default PKG run presents only 2 frames (~33 ms at 60 Hz), too short for a
reliable screenshot. For a visual check, launch the same ELF with arguments
through the console's homebrew ELF loader / payload path (mechanism depends on
the installed GoldHEN/loader; confirm on device):

1. Upload the loose files:
   `gnm_2d_sample.elf` → `/data/gnm-2d-sample/gnm_2d_sample.elf`, and
   `app0/assets/{shaders,textures,fonts}` → `/data/gnm-2d-sample/assets/`
   (via `ps4_ftp.py put --makedirs`; the three payloads must still match the
   FNV values above).
2. Launch:
   `gnm_2d_sample.elf --asset-dir /data/gnm-2d-sample/assets --frames 120 --hold-ms 16`
   (or set `GNM_2D_SAMPLE_ASSET_DIR`). This renders 120 frames with a 16 ms
   hold between frames, keeping the image on screen for ~2 s.
3. Capture the TV output (capture card / PS4 Share screenshot / camera) while
   the sample runs, then archive the image.

Expected image (derived from `src/main.cpp`, **not yet observed on console**):
deep indigo background (clear constant 0.045/0.055/0.090 linear, ≈ `#3c4255`
after sRGB encoding to the target); the 940x164 BC7 UI button near the top
(`x 170..1110`, `y 40..204`); the 500x500 BC3 help icon scaled into a 400x400
box at the left (`x 60..460`, `y 250..650`); and to its right three lines of
real `oswald_medium` glyphs from atlas page 39 starting at `x=500`: white
`DRUNKEN GODDESS` at 48 px (baseline 320), warm amber `PS4 GNM 2D SAMPLE` at
24 px (baseline 392), and light blue `real BC7 + BC3 + R8 atlas` at 24 px
(baseline 444). No missing-glyph boxes and no console-black frames.

### 5. Failure diagnosis

| Symptom | Likely cause / next probe |
| --- | --- |
| `ERROR: init failed: cannot read shader binary ...` or `asset ...` / `asset lock mismatch ...` | `/app0/assets` not populated or wrong loose `--asset-dir`; compare staged FNV-1a 64 with the table above |
| `... is not a valid shader binary (GnmError N)` or `wrong stage type` | `.sb` corrupted/truncated in transfer or rebuilt for the wrong target (`base` vs `neo`); re-verify `shader-manifest.json` hashes |
| `GNM surface size mismatch for ...: gnm_bytes=... expected=...` | mismatch between the asset and the GNM format/pitch rules in this build (should not happen; record the numbers) |
| `sceGnmDirectMemoryAllocate` / `texture allocation` / `command buffer allocation` failed | console direct-memory pressure (sample needs ≈10.5 MiB targets + ≈4 MiB command buffer + 1.4 MiB textures); close other apps, retry |
| `sceVideoOutOpen` / `sceGpaFindOptimalSurface` / `sceGnmRtCreateColorTarget` failure | VideoOut/GPU mode not available in the current context (e.g. launched from a loader that does not own the display); capture the return codes |
| `sceGnmSubmitAndFlipCommandBuffers failed: N` / `sceGnmSubmitDone failed: N` | GPU command error; check `init OK` preceded it, then save the full Klog and check dcb size in the `frame` line |
| `flip wait timed out` or `flip count mismatch` | flip events not delivered within 500 ms; check VSync/VideoOut state |
| Exit 64 + `unknown or incomplete argument` | bad CLI flags (`--frames` 1..1000, `--hold-ms` 0..60000) |
| No `RESULT PASS` in Klog | confirm that stdout is routed to Klog for this loader; fall back to launching the ELF via payload with stdout redirected to a file if the loader supports it |

Exit codes: `0` success, `3` init failure (shader/asset load/verification or
GNM/VideoOut setup), `4` frame build/submit/flip failure, `64` usage error.

### 6. Recording the result

Follow `docs/ps4/device_testing.md` / `device_run_checklist.md`: attach the
Klog excerpt with `gnm-2d-sample: RESULT PASS`, the screenshot, the artifact
`SHA256SUMS.txt` and the `CONFIRM` table to the device run record. Only after
that evidence exists should `console_run_pending` be flipped to `0` / a
console-PASS row recorded.

## Open items / next steps

* **Console execution** — run the runbook above on real PS4 hardware; report
  Klog lines, screenshot and exit status. Until then all runtime/visual
  behaviour is console-PENDING.
* **CI execution** — trigger the workflow on a branch/PR and attach the
  produced artifact (`ps4-gnm-2d-<run_id>-<run_attempt>`) plus its
  `run-manifest.json`/`SHA256SUMS.txt`; the job and script are statically
  validated only in this branch.
* **Renderer integration (p22/p62)** — replace the display-linear texture
  upload with the renderer's tiled `THIN_2D_THIN` path (alignment 32,768,
  power-of-two dimensions), add mip levels for downscaled UI, and fold the
  cleared/2D/text passes into the shared GNM backend (`src/render/ps4/`).
* **Shader bank (p67)** — align `sample_2d.vert/frag` and `sample_text.frag`
  with the shared `dg_ui`/`dg_text` ABI (vertex format, constant layout,
  sampler slots) before the UI renderer consumes them.
* **Path-independent packaging** — if cross-directory byte-identical
  `.oelf`/`eboot`/PKG hashes are needed for release manifests, normalize or
  patch the ELF path embedded by `create-fself` (current caveat documented
  above).

## References

* `tools/ps4/gnm_2d_sample/README.md` — quick usage/build reference.
* `tools/ps4/gnm_2d_sample/assets.lock.json` — pinned asset provenance.
* `docs/ps4/real_port_plan.md`, `docs/ps4/renderer_plan.md`,
  `docs/ps4/shaders.md` — wave-5 plan and renderer/shader context.
* `docs/ps4/device_run_checklist.md`, `docs/ps4/device_testing.md` — console
  run capture conventions.
* `reports/tasks/p60.md` — task report with commands, counts and handoff.
