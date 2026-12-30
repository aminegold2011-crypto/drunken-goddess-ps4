# PS4 GNM 2D sample (p60)

Minimal real PS4 homebrew sample that renders **real converted game assets** with
OpenGNM + OpenOrbis on a 1280x720 framebuffer:

| Asset (staged under `/app0/assets`) | Source | Format | Size |
| --- | --- | --- | --- |
| `textures/base_button_normal_.bc7` | `ui.dgpack` entry `textures/ui/common/texture/base_button_normal_` | BC7 sRGB 940x164 | 154,160 B |
| `textures/help_icon.bc3` | `ui.dgpack` entry `textures/ui/common/texture/help_icon` | BC3 sRGB 500x500 | 250,000 B |
| `fonts/font_atlas_039.r8` | `font_atlas_039.r8` baked from `oswald_medium` | R8 UNORM 1024x1024 | 1,048,576 B |
| `shaders/clear.frag.sb` | `shaders/clear.frag.glsl` -> glslang -> opengnm-psbc | PS4 `.sb` (PS) | 240 B |
| `shaders/sample_2d.vert.sb` | `shaders/sample_2d.vert.glsl` -> glslang -> opengnm-psbc | PS4 `.sb` (VS) | 228 B |
| `shaders/sample_2d.frag.sb` | `shaders/sample_2d.frag.glsl` -> glslang -> opengnm-psbc | PS4 `.sb` (PS) | 340 B |
| `shaders/sample_text.frag.sb` | `shaders/sample_text.frag.glsl` -> glslang -> opengnm-psbc | PS4 `.sb` (PS) | 328 B |

Each frame draws (in order) a clear pass, the BC7 UI button quad, the BC3 help
icon quad, and three text runs (57 glyph records, 47 non-empty glyph quads) from
the R8 atlas page, then submits and flips one frame via
`sceGnmSubmitAndFlipCommandBuffers` and waits for the flip event. No placeholder
textures, no hashed blocks, no 5x7 fallback font, no synthetic glyphs.

Full design, asset provenance, hashes, GNM recipes and the console runbook are in
[`docs/ps4/gnm_2d_spike.md`](../../../docs/ps4/gnm_2d_spike.md).

## Layout

```
tools/ps4/gnm_2d_sample/
  build.py                       reproducible builder (shaders, assets, ELF, fSELF, fake PKG)
  assets.lock.json               pinned bundle/font-atlas/staged-asset hashes + sizes
  shaders/clear.frag.glsl        embedded-fullscreen clear pixel shader
  shaders/sample_2d.vert.glsl    2D vertex shader (NDC position, UV, vertex colour)
  shaders/sample_2d.frag.glsl    sampler2D * vertex colour (BC7/BC3 quads)
  shaders/sample_text.frag.glsl  R8 coverage -> straight-alpha text
  scripts/gen_glyph_header.py    generates sample_glyphs.h from analysis/fonts/font_atlas_manifest.json
  src/main.cpp                   standalone VideoOut + GNM sample (no engine dependency)
```

## Build

Requirements:

* OpenOrbis v0.5.4 extracted (`link.x`, `lib/crt1.o`, `lib/libc.a`, `lib/libc++.a`,
  `lib/libSceGnmDriver.so`, `lib/libSceVideoOut.so`, `samples/hello_world`,
  `bin/<platform>/create-fself`, `readoelf`, `PkgTool.Core`, `create-gp4`);
  PkgTool.Core needs `.NET` with `DOTNET_ROLL_FORWARD=Major`.
* `clang++` (tested 20.1.8 on Windows, 18 on Linux CI) and `ld.lld`
  targeting `x86_64-pc-freebsd12-elf`.
* glslang 16.7.0 (`glslang` or `glslangValidator`).
* `opengnm-psbc` built from pinned sources via `scripts/ps4/opengnm/build_psbc.py`.
* Orbis `libopengnm.a` built via `scripts/ps4/opengnm/build_opengnm_ps4.py`.
* Python 3.10+; `freetype-py==2.5.1` and `fonttools==4.69.1` only when the font
  atlas is baked from the extracted fonts (i.e. no `--font-atlas-dir`).

One-shot CI script (Linux/Windows Git Bash):

```bash
OO_PS4_TOOLCHAIN=/opt/pacbrew/ps4/openorbis \
PS4_OUT_DIR=$PWD/artifacts \
PYTHON=python3 \
bash scripts/ps4/ci/build-ps4-gnm-2d-sample.sh
```

The CI script builds `opengnm-psbc` + `libopengnm.a`, downloads the pinned real
asset packs (`manifest.json`, `ui.dgpack`, `fonts.dgpack`, `core.dgpack`) from
the public `bundle-uniform720-v1` release, runs `build.py` (which extracts the 17
fonts, bakes the 47-page R8 atlas and checks it against the committed manifest
`sha256 85f200d7...`) and uploads the full artifact set.

Direct invocation (local machines with tools already built):

```bash
python3 tools/ps4/gnm_2d_sample/build.py \
  --out-dir /path/to/out \
  --bundle-dir /path/to/bundle-uniform720-v1 \
  --openorbis /path/to/openorbis \
  --glslang /path/to/glslang \
  --psbc /path/to/opengnm-psbc \
  --opengnm-include /path/to/opengnm/include \
  --libopengnm /path/to/libopengnm.a
```

Useful flags:

* `--font-atlas-dir DIR` uses a pre-baked `font_atlas_039.r8` instead of baking
  from the bundle (the page is still verified against `assets.lock.json`).
* `--ui-raw-dir DIR` / `--fonts-root DIR` use pre-extracted inputs instead of
  extracting them from the packs.
* `--shader-target base|neo` selects GFX7 (`-4`, default) or GFX8 (`-n`) `.sb`.
* `--skip-pkg` stops after ELF/fSELF (debug); `--keep-scratch` keeps intermediates.
* Tool overrides: `--clangxx --ld --readelf --create-fself --readoelf`, or env
  `OO_PS4_TOOLCHAIN`, `GLSLANG_VALIDATOR`, `PSBC`, `OPENGNM_INCLUDE`,
  `LIBOPENGNM`, `PS4_CXX`, `PS4_LD`, `PS4_READELF`.

## Artifacts (`--out-dir`)

```
gnm_2d_sample.elf                        ELF64/X86-64/DYN PS4 executable
gnm_2d_sample.oelf                       create-fself-wrapped SELF ELF
gnm_2d_sample.eboot.bin                  fSELF eboot (magic 4f153d1d)
IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg unsigned fake PKG (magic 7f434e54, 28 [OK] checks)
app0/assets/{shaders,textures,fonts}/    validated real payloads staged for /app0/assets
shader-manifest.json                     validate_sb.py manifest (size/sha256/crc32/gnm_type)
glyph-summary.json                       generated glyph run metrics
asset-verify.log                         staged asset hashes + dgpack offsets
build-info.txt                           tool versions, hashes, console_run_pending=1
run-manifest.json                        machine-readable run record (schema dg.ps4-gnm-2d-sample-run/1)
SHA256SUMS.txt                           sha256 of every artifact (deterministic)
compile.log link.log shader-compile.log shader-validate.log create-fself.log
readelf-*.log pkg-build.txt readoelf-header.log icon.log font-atlas-bake.log
gnm_2d_sample.{readelf-header,readelf-dynamic,readelf-dynsyms,imports,oelf-header}.txt
```

Rebuilding with the same `--out-dir` and tool versions is byte-reproducible:
the fake-PKG `<volume_ts>` is pinned, and `create-fself` embeds the absolute ELF
path, so different output directories produce different `oelf`/`eboot.bin`/PKG
hashes while the ELF itself stays identical.

## Running on console

Copy `IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg` (fake-PKG signed) to the PS4,
install with a homebrew-enabled console, launch "Drunken Goddess PS4 GNM 2D
Sample", and capture the stdout log. A passing run prints:

```
gnm-2d-sample: starting p60 GNM 2D sample: asset_dir=/app0/assets frames=2 hold_ms=0
gnm-2d-sample: shader clear.frag.sb header_bytes=... code_bytes=... OK
...
gnm-2d-sample: frames=2 flips=2 shaders=4 textures=3 text_runs=3 glyph_quads=47 total_quads=49
gnm-2d-sample: RESULT PASS
```

and exits 0. `--frames 120 --hold-ms 16` (or `GNM_2D_SAMPLE_ASSET_DIR` for
loose files) keeps the image on screen for capture. Exact steps, expected output
and failure codes are in `docs/ps4/gnm_2d_spike.md`.

## Status

Cross-compiled, linked, SELF-wrapped and fake-PKG validated on the build host
(see `reports/tasks/p60.md`). **Console execution has not been performed** —
there is no PS4 hardware in the build environment; it is recorded as
`console_run_pending=1` in `build-info.txt` / `run-manifest.json`.
