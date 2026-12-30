# PS4 GNM 3D/skinning sample (p61)

Minimal real PS4 homebrew sample that renders a **real converted game mesh**
(`SM_GothicKnight01`, 4 primitives, 16,782 vertices, 28,578 triangles, four
real 256x256 RGBA8 sRGB base-colour textures) with OpenGNM + OpenOrbis on a
512x512 triple-buffered sRGB target and a Z32 depth buffer:

| Payload (staged under `/app0/assets`) | Source | Format | Size |
| --- | --- | --- | ---: |
| `mesh.dat` | `SM_GothicKnight01.glb` -> `convert_asset.py` (DGSM v1: 64-byte skinned vertices, uint32 indices, RGBA8 textures) | DGSM v1 | 2,465,776 B |
| `shaders/clear.frag.sb` | `shaders/clear.frag.glsl` -> glslang -> patched `opengnm-psbc` | PS4 `.sb` (PS) | 240 B |
| `shaders/skinned_mesh.vert.sb` | `shaders/skinned_mesh.vert.glsl` (LBS + per-vertex Lambert) | PS4 `.sb` (VS) | 1,396 B |
| `shaders/skinned_mesh.frag.sb` | `shaders/skinned_mesh.frag.glsl` (textured lit) | PS4 `.sb` (PS) | 316 B |

Each frame draws a clear pass (embedded fullscreen VS + `clear.frag.sb`), then
four indexed primitives with depth test/write and per-primitive texture, then
submits and flips one frame via `sceGnmSubmitAndFlipCommandBuffers`. Default
`--frames 2`: frame 0 = rest pose, frame 1 = synthetic 8-bone LBS posed frame.
No placeholder textures, no fake meshes, no stubbed pipeline.

**Important honesty note:** the original game contains zero `USkeletalMesh` /
`AnimSequence` assets. Geometry, normals, UVs, indices and base-colour textures
are real converted game data; the 8-bone rig, skin weights and pose are
explicitly synthetic (`convert_asset.py`, `skinning_math.h`) to exercise the
GNM skinning path. This is a spike, not recovered game animation.

Full design, DGSM layout, shader/PSBC details, hashes, GNM recipes, memory
budget and console runbook: [`docs/ps4/gnm_3d_spike.md`](../../../docs/ps4/gnm_3d_spike.md).

## Layout

```text
tools/ps4/gnm_3d_sample/
  build.py                         reproducible builder (asset lock, shaders, ELF, fSELF, fake PKG)
  convert_asset.py                 real GLB -> mesh.dat + mesh_manifest.json (stdlib only)
  dgsm_container.h                 DGSM v1 parser shared by PS4 + host reference
  skinning_math.h                  shared camera, rig/pose, LBS/Lambert math, constants layout
  host_reference.cpp               host CPU reference rasterizer (rest/posed)
  gen_asset_lock.py                generates asset_lock.h + asset-lock.json
  ppm_to_png.py                    stdlib PPM -> PNG helper
  patches/psbc_vs_input_prolog.patch  OpenGNM PSBC VS fetch-prolog patch
  shaders/{clear.frag,skinned_mesh.vert,skinned_mesh.frag}.glsl
  src/main.cpp                     standalone VideoOut + GNM sample (no engine dependency)
```

## Build

Requirements:

* OpenOrbis v0.5.4 extracted (`link.x`, `lib/crt1.o`, `lib/libc.a`,
  `lib/libc++.a`, `lib/libSceGnmDriver.so`, `lib/libSceVideoOut.so`,
  `samples/hello_world`, `bin/<platform>/create-fself`, `readoelf`,
  `PkgTool.Core`, `create-gp4`); `.NET` with `DOTNET_ROLL_FORWARD=Major`.
* clang++ 20.1.8 / ld.lld 20.1.8 (tested on Windows) targeting
  `x86_64-pc-freebsd12-elf`.
* glslang 16.7.0.
* `opengnm-psbc` **with** `patches/psbc_vs_input_prolog.patch` applied and
  rebuilt (`libpsbc/psbc_compile.c`; the repo's `build_psbc.py` does not apply
  it automatically). Patched binary used here has SHA-256
  `09a8f8cd9771d5bd11f0e62cec1f337e8c7224deb9d6bea6d59322a811c01144`.
* Orbis `libopengnm.a` (SHA-256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`).
* Python 3.10+ (stdlib only) and a staged `mesh.dat` + `mesh_manifest.json`
  produced by `convert_asset.py` from the extracted original GLB.

Convert the real mesh once (needs the extracted original cache, never commit):

```bash
python tools/ps4/gnm_3d_sample/convert_asset.py \
  --input path/to/SM_GothicKnight01.glb \
  --out-dir path/to/mesh_dir
```

Build artifacts (ELF, `.oelf`, `eboot.bin`, fake PKG, staged assets, logs,
manifest, checksums):

```bash
BUILD_RUN_ID=local python tools/ps4/gnm_3d_sample/build.py \
  --out-dir /path/to/out \
  --mesh-dir /path/to/mesh_dir \
  --openorbis /path/to/openorbis \
  --glslang /path/to/glslang \
  --psbc /path/to/opengnm-psbc-patched \
  --opengnm-include /path/to/opengnm/include \
  --libopengnm /path/to/libopengnm.a \
  --clangxx /path/to/clang++ --ld /path/to/ld.lld --readelf /path/to/readelf
```

Useful flags: `--shader-target base|neo` (default `base`, GFX7 `-4`),
`--skip-pkg` (stop after ELF/fSELF, debug), `--keep-scratch`. Tool overrides
also via `OO_PS4_TOOLCHAIN`, `GLSLANG_VALIDATOR`, `PSBC`, `OPENGNM_INCLUDE`,
`LIBOPENGNM`, `PS4_CXX`, `PS4_LD`, `PS4_READELF`.

Rebuilding into the same `--out-dir` with the same tools, env and run id is
byte-reproducible (`SHA256SUMS.txt` identical). `create-fself` embeds the
absolute ELF path, so `.oelf`/`eboot.bin`/PKG hashes differ across output
directories (same caveat as p60).

## Artifacts (`--out-dir`)

```text
gnm_3d_sample.elf                        ELF64/X86-64/DYN PS4 executable
gnm_3d_sample.oelf                       create-fself-wrapped SELF ELF
gnm_3d_sample.eboot.bin                  fSELF eboot (magic 4f153d1d)
IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg unsigned fake PKG (DGOD00006, 28 [OK] checks)
app0/assets/mesh.dat                     verified DGSM v1 real mesh + textures
app0/assets/shaders/*.sb                 3 validated PS4 shader binaries
asset-lock.json asset-verify.log         mesh lock summary + staged asset verification
shader-manifest.json                     validate_sb.py manifest (sizes/hashes/crc32)
build-info.txt                           tool versions, hashes, console_run_pending=1
run-manifest.json                        machine-readable run record (dg.ps4-gnm-3d-sample-run/1)
SHA256SUMS.txt                           sha256 of every artifact (deterministic)
compile.log link.log shader-compile.log shader-validate.log create-fself.log
readelf-*.log pkg-build.txt readoelf-header.log icon.log
gnm_3d_sample.{readelf-header,readelf-dynamic,readelf-dynsyms,imports,oelf-header}.txt
```

## Running on console

Copy `IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg` (fake-PKG signed) to the PS4,
install with a homebrew-enabled console, launch **Drunken Goddess PS4 GNM 3D
Skinning Sample**, and capture stdout/Klog. A passing run prints `init OK`,
two frame/submit lines, `flips submitted=2 completed=2`, the final summary and:

```text
gnm-3d-sample: RESULT PASS
```

and exits 0. For visual capture, run the loose ELF with `--asset-dir
/data/gnm-3d-sample/assets --frames 120 --hold-ms 16` (or set
`GNM_3D_SAMPLE_ASSET_DIR`). Exact steps, expected stdout, failure table and
host reference captures are in [`docs/ps4/gnm_3d_spike.md`](../../../docs/ps4/gnm_3d_spike.md).

## Status

Cross-compiled, linked, SELF-wrapped and fake-PKG validated on the build host;
host CPU reference pass; **console execution PENDING** (no PS4 hardware in the
build environment; `console_run_pending=1` in `build-info.txt` /
`run-manifest.json`). See `reports/tasks/p61.md`.
