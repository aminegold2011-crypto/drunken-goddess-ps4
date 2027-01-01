# PS4 GNM shader pipeline (`opengnm-psbc` -> `.sb`) and console runbook

Status (task `s08`): the shader compiler build, `.sb` emission/validation,
OpenGNM Orbis library build, PS4 test ELF link and fake-PKG packaging are
reproducible in Linux CI (`.github/workflows/build-ps4.yml`,
job **`PSBC + GNM shader .sb build + PS4 GNM test ELF/PKG build`**, script
`scripts/ps4/ci/build-ps4-gnm.sh`). **No PS4 hardware was available for this
task**; section 6 documents the exact expected on-console output and the
hardware steps, which remain pending.

## 1. Toolchain inputs

| Component | Pin / version | Where |
| --- | --- | --- |
| `PS4-OpenGNM/opengnm-psbc` | `28697f007862427ebec54388ec972ce6e3545912` | fetched by `scripts/ps4/opengnm/build_psbc.py` |
| `PS4-OpenGNM/opengnm` | `4b295ca54c82c83acf308d1c646a2dfa9ae57350` | same; headers for both PSBC and the Orbis `libopengnm.a` |
| `KhronosGroup/SPIRV-Headers` | `ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e` | same |
| `KhronosGroup/Vulkan-Headers` | `b32b336a4e540ca06c830c48deee337b6f5bca20` | same |
| Khronos `glslang` | `16.7.0` Linux release, sha256 `d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c` | `scripts/ps4/ci/install-glslang-ci.sh` (cached under `/opt/pacbrew/ps4/glslang-16.7.0`) |
| OpenOrbis PS4 Toolchain | `v0.5.4`, sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` | `scripts/ps4/ci/install-openorbis-ci.sh` (cached under `/opt/pacbrew/ps4/openorbis`) |
| Linux host compiler/linker | `clang-18`/`clang++-18` 18.1.8, `ld.lld-18`, `llvm-ar-18`, `ninja`, `cmake` 4.5.1 | GitHub `ubuntu-latest` runner |

`build_psbc.py` checks out the four repositories into `--work-dir`, verifies
each HEAD equals the pin, applies the minimal host portability edits (binary
file I/O, missing Mesa codegen outputs, MinGW compatibility on Windows), and
builds the `opengnm-psbc` CLI with `make`. It writes `psbc-build-info.txt`
(pins, binary size, sha256). Linux CI binary: `48,018,040` bytes, sha256
`4a7eeb845425afd288f4a27debd1725d13d72504a55d0aa487e2d6869a833c04`.

## 2. Shader compile and validation flow

```text
src/render/ps4/shaders/*.glsl
  -- glslang -V --quiet -S vert|frag --> shaders/spv/*.spv   (glslang 16.7.0)
  -- opengnm-psbc -s vertex|fragment -f in.spv -o out.sb -4 --> shaders/sb/*.sb
  -- scripts/ps4/opengnm/validate_sb.py --> shader-manifest.json
```

* `src/render/ps4/scripts/compile_shaders.py --require-psbc --ps4-target base`
  compiles all 9 GLSL sources to SPIR-V (the 4 Vulkan/RADV shaders are not fed
  to PSBC) and emits the 5 GNM `.sb` binaries. The GNM set is
  `clear.frag`, `dg_2d.vert`, `dg_2d.frag`, `tri_static.vert`,
  `tri_static.frag`.
* PSBC defaults to PS5 (GFX10.3); the script passes `-4` for PS4 base (GFX7,
  default) or `-n` for PS4 Pro (GFX8, `--ps4-target neo`). CI builds and stages
  the `base` target.
* `scripts/ps4/opengnm/validate_sb.py --sb-dir <dir> --target base --manifest
  shader-manifest.json` validates each binary as PSSL 0.4 (`GnmShaderFileHeader`
  + embedded `GnmVsShader`/`GnmPsShader`), checks the stage, GNM type
  (1 = VS, 2 = PS), GPU target mode (1 = base GFX7 / 2 = neo GFX8), GCN code
  size, ORB header offset, ORB shader hash and PS4 CRC32 (`sceGnm` CRC
  polynomial). It prints one `OK` line per shader and writes the manifest.

Reproduce locally (Windows or Linux with PSBC built):

```sh
python scripts/ps4/opengnm/build_psbc.py \
  --work-dir /tmp/psbc-work --out-dir /tmp/psbc-dist --jobs 4
python src/render/ps4/scripts/compile_shaders.py \
  --require-psbc --ps4-target base \
  --glslang /path/to/glslang --psbc /tmp/psbc-dist/opengnm-psbc \
  --spirv-out /tmp/shader-out/spv --sb-out /tmp/shader-out/sb
python scripts/ps4/opengnm/validate_sb.py \
  --sb-dir /tmp/shader-out/sb --target base \
  --manifest /tmp/shader-out/shader-manifest.json
```

The same five `.sb` files are produced byte-for-byte by the Windows host build
(MinGW `gcc` 14.2.0 `opengnm-psbc` version) and the Linux CI build (clang 18).

## 3. Shader outputs (base target)

From `shader-manifest.json` (`schema: 1`, `target: "base"`, `gnm_target_mode:
1`):

| File | Bytes | SHA-256 | Stage / GNM type | GCN code | Shader hash | CRC32 |
| --- | ---: | --- | --- | ---: | --- | --- |
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | PS / 2 | 68 | `16e03e8c383d5214` | `0xeb175efc` |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | PS / 2 | 164 | `8bf38db5495caf35` | `0x1fd77411` |
| `dg_2d.vert.sb` | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | VS / 1 | 60 | `0653987e8a64f2ac` | `0xe5383e57` |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | PS / 2 | 76 | `c9073741bde58f9b` | `0x05ed0bb7` |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | VS / 1 | 152 | `5cad813525cc96d8` | `0x95bb75e0` |

All five use PSSL container version `0.4`. No `.sb`/`.spv` binary is committed
to git; they are generated into build/artifact directories and shipped inside
the fake PKG at `assets/shaders/*.sb` (console path `/app0/assets/shaders`).

## 4. Linux CI job (`ps4-gnm`)

`.github/workflows/build-ps4.yml`, job `ps4-gnm` (step name `Build PSBC,
validate .sb shaders, OpenGNM and PS4 GNM test binaries/packages`), runs
`scripts/ps4/ci/build-ps4-gnm.sh`:

1. Builds `opengnm-psbc` via `build_psbc.py` (`--cc clang-18 --cxx clang++-18`).
2. Runs `compile_shaders.py --require-psbc --ps4-target base` and
   `validate_sb.py`; copies the `.sb` files to
   `$PS4_OUT_DIR/app0/assets/shaders/`.
3. Builds `libopengnm.a` from the 27 Orbis OpenGNM C sources with
   `scripts/ps4/opengnm/build_opengnm_ps4.py` (object paths preserve source
   subdirectories so the four `error.c` files do not collide). Linux CI
   archive: `443,116` bytes, sha256
   `a92b8e7915bde1863cd95506c729cfdd1559b8eea56b9e32485635ad5b3b8ebb`.
4. Configures the repo with `cmake/toolchains/ps4.cmake` + Ninja
   (`-DDG_BUILD_TESTS=OFF`, `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`) and
   links `dg_ps4_firstlight` (src/render) and `dg_ps4_ui2d` (src/ui).
5. Verifies each ELF with `readelf -h/-d/--dyn-syms`: ELF64 x86-64 PIE (`DYN`),
   `DT_NEEDED` `libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`,
   required `sce*` imports, embedded shader-name strings and `RESULT PASS`
   marker; writes `<name>.imports.txt` (unique undefined symbols, without the
   null symbol).
6. Runs `create-fself -in=<elf> -out=<oelf> -eboot=<eboot.bin> --paid
   0x3800000000000011`, checks `readoelf -h` reports `SCE Executable` /
   `EM_X86_64`, then packages each app with `scripts/ps4/build_pkg.py`:
   * `dg_ps4_firstlight`: `TITLE_ID=DGOD00002`, `CONTENT_ID=IV0000-DGOD00002_00-DRUNKENGODDESS00`,
     title `Drunken Goddess PS4 Firstlight`;
   * `dg_ps4_ui2d`: `TITLE_ID=DGOD00003`, `CONTENT_ID=IV0000-DGOD00003_00-DRUNKENGODDESS00`,
     title `Drunken Goddess PS4 UI2D`.
   Each staging dir contains `eboot.bin`, `sce_sys/{param.sfo,icon0.png,about/right.sprx}`,
   `sce_module/{libc.prx,libSceFios2.prx}` and the five `assets/shaders/*.sb`.
   `PkgTool.Core pkg_validate` must report 28 `[OK]` checks and no `[FAIL]`
   per package (56 total).
7. Writes `build-info.txt` + `SHA256SUMS.txt`; the workflow uploads the
   `ps4-gnm-*` artifact with shaders, manifest, ELFs, OELFs, `eboot.bin`,
   fake PKGs, header/dynamic/dynsym dumps, imports, logs and checksums.

### 4.1 GP4 `<rootdir>` fix required for `assets/shaders`

OpenOrbis v0.5.4 ships `create-gp4` v1.0, which hard-codes `<rootdir>` to
`sce_sys/about`, `sce_module` and `assets/{audio,fonts,images,misc,videos}`.
`PkgTool.Core` (LibOrbisPkg `PfsProperties.BuildFSTree`) resolves every file's
parent directory against that tree; for `assets/shaders/*.sb` it threw
`System.InvalidOperationException: Sequence contains no elements` and aborted
with exit code -6. `scripts/ps4/build_pkg.py` now parses the generated GP4,
and if any staged file's parent directory (e.g. `assets/shaders`) is missing
from `<rootdir>`, rewrites `<rootdir>` from the actual staged file list before
`pkg_build`. GP4 files that `create-gp4` already got right (such as the
`drunken_goddess` runtime package) are left byte-identical. Reproduced in CI
run 52535051523: both packages built (`6,619,136` bytes each) and passed
28/28 `pkg_validate` checks.

## 5. CI-verified artifacts

Verified on GitHub Actions run
[`52535051523`](https://github.com/aminegold2011-crypto/drunken-goddess-ps4/actions/runs/52535051523)
(run 14, commit `5bb7a143e10dfec4d2bb8455d97225f5cf8952c4`, all 4 jobs green;
artifact `ps4-gnm-52535051523-1`, id `18151175774`):

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `dg_ps4_firstlight.elf` | 2,004,440 | `c24f520e86c36fe5ef6cc607d17007bec9edf2765b91ec1f28caf5bf4c56a968` |
| `dg_ps4_firstlight.oelf` | 2,084,488 | `5f36c39983ac0020580b980a578c916fc4a8cc392ebbdf987e2153d68f063913` |
| `dg_ps4_firstlight.eboot.bin` | 1,429,120 | `6ec6fb0292c1d2e3adfe83781a6aa5c99712692b5a4fd4591eb5b9ee5380c4d8` |
| `IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `3557a87c492613de917c5367a20808f927ccac0b73aeb57662f29e69938acb1d` |
| `dg_ps4_ui2d.elf` | 2,138,936 | `66347ecd87646448a022f3d64b97202521cb39bd247750e48aff62768b377214` |
| `dg_ps4_ui2d.oelf` | 2,219,944 | `4122e0260443fd3083e3364f14da5038aecc5a317649128ae5374be6cae190db` |
| `dg_ps4_ui2d.eboot.bin` | 1,544,992 | `b51117e25ed8980e6df90077e73f201e9e7581a304f1e59ef1d162678de090b8` |
| `IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `5cc44126fdfa0ed82c244d2586b58aa101e526a98f98fa18085742b75b47257b` |

ELF headers: both `ELF64`, two's complement little endian, `Type: DYN
(Position-Independent Executable file)`, `Machine: Advanced Micro Devices
X86-64`, `DT_NEEDED`: `libkernel.so`, `libSceGnmDriver.so`,
`libSceVideoOut.so`, `FLAGS_1: PIE`. Entry points: `0x50690`
(`dg_ps4_firstlight`, 41 section headers) and `0x532f0` (`dg_ps4_ui2d`, 44
section headers). `readoelf -h` reports `Type: SCE Executable (ASLR) -
0xFE10`, `OS/ABI: FREEBSD`, `Machine: EM_X86_64`. Fake PKGs have magic
`7f 43 4e 54` (`\x7fCNT`) and each passed 28 `pkg_validate` checks
(`fake_pkg_validate_ok_checks_total=56`).

Undefined imports (81 per ELF, identical sets): 35 `sce*` symbols
(`sceGnmDrawIndex`, `sceGnmDrawIndexIndirect`,
`sceGnmDrawIndexIndirectCountMulti`, `sceGnmDrawIndexIndirectMulti`,
`sceGnmDrawIndexOffset`, `sceGnmDrawIndirect`, `sceGnmDrawIndirectMulti`,
`sceGnmDrawInitDefaultHardwareState350`, `sceGnmFlushGarlic`,
`sceGnmInsertWaitFlipDone`, `sceGnmSetEmbeddedPsShader`,
`sceGnmSetEmbeddedVsShader`, `sceGnmSubmitAndFlipCommandBuffers`,
`sceGnmSubmitDone`, `sceKernelAllocateDirectMemory`,
`sceKernelCreateEqueue`, `sceKernelDeleteEqueue`,
`sceKernelGetDirectMemorySize`, `sceKernelGetModuleInfo`,
`sceKernelGetModuleList`, `sceKernelIsNeoMode`, `sceKernelMapDirectMemory`,
`sceKernelMunmap`, `sceKernelReleaseDirectMemory`, `sceKernelWaitEqueue`,
`sceVideoOutAddFlipEvent`, `sceVideoOutClose`,
`sceVideoOutGetBufferLabelAddress`, `sceVideoOutGetResolutionStatus`,
`sceVideoOutOpen`, `sceVideoOutRegisterBuffers`,
`sceVideoOutSetBufferAttribute`, `sceVideoOutSetFlipRate`,
`sceVideoOutSubmitFlip`, `sceVideoOutUnregisterBuffers`) and 46 POSIX/CRT
symbols (24 `pthread_*` symbols plus 22 others: `__error`, `_exit`, `_ioctl`,
`_read`, `_readv`, `_write`, `_writev`, `close`, `fcntl`, `fstat`, `lseek`,
`madvise`, `mmap`, `munmap`, `nanosleep`, `open`, `poll`, `raise`,
`sched_yield`, `sigaction`, `sigprocmask`, `sysconf`).

Local Windows verification (not CI, kept in temp outside the repo): MinGW
`opengnm-psbc.exe` `91,368,565` bytes sha256
`cd63cddf67631bfcffd28ee25ec3209f5131bacb2f3915ef95c7042e19022a76`; the same
five `.sb` hashes as the run 14 table above. Host tests: `dg_render_tests.exe`
468 checks / 0 failures; `dg_ui_tests.exe --out-dir <dir>` passed=33 failed=0
total=33.

## 6. On-console expected output and hardware steps (PENDING)

**Nothing in this section has been executed on a PS4 console.** It records the
exact program contract so the first hardware run can confirm or falsify it.

### 6.1 Prerequisites

* A PS4 (base/slim or Pro; CI shaders target base GFX7) with a homebrew
  enabler (GoldHEN or equivalent) that allows installing unsigned fake PKGs.
* The `ps4-gnm-*` artifact from the CI run (or `PS4_OUT_DIR` from a local
  `build-ps4-gnm.sh` run) containing `IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg`
  and `IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg`.
* A display + optional capture card/phone camera; FTP/USB access to the console
  (e.g. GoldHEN FTP on port 2121, or USB mass storage).
* A way to read stdout from a homebrew process (console log/kernel log viewer,
  remote logger payload, or an elfloader with stdout redirection). The drivers
  print `RESULT PASS` to stdout; the frame on screen is the primary signal.

### 6.2 Install and launch

1. Copy both `.pkg` files to the PS4 (FTP to `/data/pkg/` or a USB drive).
2. On the PS4, open **Settings > GoldHEN > Package Installer** (or the debug
   settings package installer on the enabler build) and install each package.
   Confirm the titles `Drunken Goddess PS4 Firstlight` and
   `Drunken Goddess PS4 UI2D` appear on the home screen.
3. Launch `Drunken Goddess PS4 Firstlight`, observe the frame for ~2 frames
   (the app exits after two presented frames), then launch
   `Drunken Goddess PS4 UI2D`.
4. Record stdout lines (if a log viewer is available), exit codes, photos of
   the screen, PS4 model/firmware/GoldHEN version and the installed PKG
   sha256. Paste them into the s08 report/board and mark the hardware step
   done (or file the failure with the exit code).

### 6.3 `dg_ps4_firstlight` expected behaviour

Defaults: 1920x1080, 2 frames, shader dir `/app0/assets/shaders`; loads
`clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`. Expected stdout (exit code
0):

```text
first-light: backend=ps4-gnm 1920x1080 frames=2
first-light: frame 0 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)
first-light: frame 1 presented (frame_index=2 draw_calls=2 triangles=2 rejected=0)
first-light: RESULT PASS
```

Expected frame on screen (each of the 2 frames identical):

* Background cleared to `Color(16, 32, 64, 255)` (dark navy blue).
* One opaque triangle covering the centre-bottom of the screen with vertex
  colours approximating red (top, `(0.5w, 0.2h)`, `Color(255,64,64,255)`),
  green (bottom-right, `(0.8w, 0.8h)`, `Color(64,255,64,255)`) and blue
  (bottom-left, `(0.2w, 0.8h)`, `Color(64,128,255,255)`), sampled with the
  device 1x1 white fallback texture, alpha blend, nearest filter, clamp wrap.
* Apex near the top-centre of the screen at 20% height, base at 80% height
  spanning 20%-80% width. Unverified on hardware: viewport Y sign (if the
  triangle appears vertically flipped, see `docs/ps4/renderer_plan.md` section
  11) and sRGB encode (target `R8G8B8A8_SRGB` scanned out as `A8B8G8R8_SRGB`).
* Exit codes: `0` success; `1` usage; `2` renderer init failure (missing
  `/app0/assets/shaders/*.sb` or GNM shader metadata rejected); `3` frame
  command or stats check failure.

### 6.4 `dg_ps4_ui2d` expected behaviour

Defaults: 1920x1080, 2 frames, shader dir `/app0/assets/shaders`; loads the
same three s06 `.sb` shaders. Text is drawn from real TrueType/OpenType font
files supplied with `--font FILE[#FACE_INDEX]` (repeatable, ordered fallback
stack); with no `--font`, the driver looks for converted faces staged under
`/app0/assets/fonts/` (`oswald_medium.ttf`, `noto_serif_black.ttf`, plus the
camel-case spellings) and exits `3` with an explicit message if none are found.
There is no embedded/fallback bitmap font.

The expected text quad counts are derived at runtime with
`TextRenderer::measure()` on the loaded stack and must be non-zero with zero
missing/overflow glyphs. For a Latin face covering both strings the counts are
`20+22` per frame, giving 45 draw calls / 90 triangles (3 scene quads + 42 glyph
quads). Expected stdout for that case (exit code 0):

```text
ui_2d: backend=ps4-gnm 1920x1080 frames=2 fonts=1
ui_2d: frame 0 presented (frame_index=1 draw_calls=45 triangles=90 total_draws=45 text_quads=20+22 uploads=2 checker_updates=0 rejected=0)
ui_2d: frame 1 presented (frame_index=2 draw_calls=45 triangles=90 total_draws=90 text_quads=20+22 uploads=0 checker_updates=1 rejected=0)
ui_2d: RESULT PASS
```

Expected frame on screen (frame 0 vs frame 1 differ only in the checker
palette; both are presented for one frame each):

* Background cleared to `Color(14, 22, 42, 255)` (very dark navy).
* **Text backdrop**: untextured alpha-blended rect at `(4%w, 5%h)` size
  `(92%w, 36%h)` (at 1080p: `x=76.8, y=54, w=1766.4, h=388.8`), colour
  `Color(8, 12, 26, 200)` over the clear colour.
* **Checker panel** (`drawRect`, texture full UVs, nearest/clamp): square of
  side `min(0.30w, 0.40h)` = `432 px` at `(0.62w, 0.50h)` = `(1190.4, 540)`.
  Texture is 32x32 RGBA8 with 8-pixel tiles:
  * frame 0 palette A: `(220,80,40)` orange-red / `(40,80,220)` blue;
  * frame 1+ palette B (after one `updateTexture` between frame 0 and 1):
    `(40,200,120)` green / `(230,210,60)` yellow.
* **Tinted checker quad** (`drawQuad`): square of side `min(0.20w, 0.30h)` =
  `324 px` at `(0.10w, 0.52h)` = `(192, 561.6)` using the same checker texture;
  per-corner vertex tints top-left `(255,255,255)`, top-right `(160,220,255)`,
  bottom-right `(255,200,120)`, bottom-left `(120,255,160)`.
* **Text lines** through `D04RenderSink` + `TextRenderer` using the real font
  stack loaded from `--font` (or the staged `/app0/assets/fonts/` faces). No
  glyph quads are produced unless a real face supplies the glyph (a missing
  codepoint either draws the face's U+FFFD replacement or is rejected by the
  driver's missing-glyph check):
  * `DRUNKEN GODDESS REFLUX` at `(0.06w, 0.08h)` = `(115.2, 86.4)`, 28 px,
    colour `0xFFF2C8FF`; line 2 is positioned below the measured line-1
    height (`max(8, measured line1 height)`);
  * `PS4 GNM UI2D 0123456789 !?` at `(0.06w, line1_y + measured height)`,
    24 px, colour `0xA8E8FFFF`.
* Per frame the driver checks that the rendered text metrics match the
  measured expected quads with 0 missing / 0 overflow glyphs, 0 rejected
  commands, 0 sink failures, 2 texture creates + 2 pipeline creates (checker
  texture + glyph-atlas page, quad pipeline + `D04RenderSink` pipeline), 2
  glyph-atlas uploads in frame 0 (create for line 1, update for line 2's new
  glyphs) and 0 in later frames, 1 checker upload once `frame >= 1`, and full
  destroy on shutdown. Draw calls/triangles are `3 + glyph_quads` and twice that
  respectively (45/90 for the 20+22 Latin case). Exit codes: `0` success;
  `1` usage; `2` renderer init failure; `3` scene/font/frame/stat verification
  failure (including no real font found).

### 6.5 If the hardware run fails

* Exit `2` from `Renderer::initialize`: check the PKG actually contains
  `assets/shaders/{clear.frag,dg_2d.vert,dg_2d.frag}.sb` (unzip the PKG or
  inspect `/app0/assets/shaders` via FTP after install); if files exist,
  capture the error string printed after `failed:` (GNM shader metadata reject
  points at PSBC target flag `-4` vs `-n` or a shader/backend mismatch).
* Black screen / wrong colours: check sRGB encode/decode and
  `sceGnmSubmitAndFlipCommandBuffers` flip return codes; first suspects are
  listed in `docs/ps4/renderer_plan.md` section 11.
* Flipped triangle or upside-down text: viewport Y sign / NDC convention;
  document the observed orientation before changing the transform.
