# PS4 renderer: GNM backend (`s06`) and c06 prototype

This directory contains two layers:

1. **Task `s06` — PS4 GNM backend behind `dg::render::RenderBackend`**
   (`ps4_gnm_backend.*`, `ps4_gnm_device.h`, `ps4_gnm_device_ps4.*`,
   `gnm_videoout_ps4.cpp`, `ps4_firstlight_main.cpp`, `shaders/dg_2d.*`).
   The shared backend logic is compiled and unit-tested on the host (GCC 14.2
   and Clang 20.1); the real device is implemented with OpenGNM + OpenOrbis.
   **PS4-target compilation and ELF linking were executed on this Windows host
   with clang 20.1.8 + OpenOrbis v0.5.4 headers/libs + an OpenGNM `orbis`
   `libopengnm.a`, and in Linux CI with clang 18.1.8 (task `s08`).** Task
   `s08` adds the reproducible `opengnm-psbc` build, the 5 validated GNM `.sb`
   shaders, the `dg_ps4_ui2d` 2D UI driver and unsigned fake PKGs with the
   shaders under `assets/shaders` -> `/app0/assets/shaders`. The ELFs have not
   been run on a PS4 console yet (no console attached); see "Verification
   status" below and [`docs/ps4/shaders.md`](../../../docs/ps4/shaders.md).
   Task `s10` adds the unified `Ps4VideoPresenter` + runtime bridge, switches
   the GNM device to a three-target asynchronous flip queue
   (`GnmFlipQueueState`, `max_pending_flips=2`) and wires the
   `dg_ps4_video_smoke` executable (fake PKG `DGOD00004`); see
   [`docs/ps4/video_presenter.md`](../../../docs/ps4/video_presenter.md).
2. **Task `c06` — standalone prototype** (`gnm_backend.cpp`, `sw_renderer.cpp`,
   `host_main.cpp`, `vulkan_backend.cpp`, `shaders/triangle|ui|clear|tri_static.*`).
   Kept intact and still building; see the last section.

Design, backend comparison and milestones live in
[`docs/ps4/renderer_plan.md`](../../../docs/ps4/renderer_plan.md). The file
`src/render/ps4/CMakeLists.txt` belongs to the c06 prototype only; the s06
backend is part of the main `dg_render` target in `src/render/CMakeLists.txt`.

## s06 files

| File | Role |
| --- | --- |
| `ps4_gnm_device.h` | Host-compilable device boundary (`Ps4GnmDevice`), config/draw/upload structs, pure helpers (blend/sampler/pipeline mapping, pixel→NDC, 32-byte vertex packing, RGBA8 upload prep). Includes no OpenGNM/OpenOrbis headers. |
| `ps4_gnm_backend.h/.cpp` | `Ps4GnmBackend : dg::render::RenderBackend`: full 17-method contract, handle/lifetime validation, stats, CPU-side NDC transform and vertex packing, RGBA8/RGB8 upload normalisation, shader-dir resolution. Also defines `createPs4GcmBackend()` when `DG_PS4_GNM=1`, and `createPs4GnmBackendWithDevice()` for tests/factory. |
| `ps4_gnm_device_ps4.h/.cpp` | `Ps4GnmDevice` implementation using OpenGNM + OpenOrbis GNM/VideoOut. Returns `nullptr` from `createPs4GnmDevice()` when compiled without `DG_PS4_GNM` (host stub). |
| `gnm_videoout_ps4.cpp` | VideoOut open / tiled `A8B8G8R8_SRGB` buffer registration / flip-event queue shim (OpenOrbis build only). |
| `ps4_firstlight_main.cpp` | `dg_ps4_firstlight` executable: drives `dg::render::Renderer` with `BackendKind::Ps4Gcm` for a clear + one textured/tinted RGB triangle per frame. |
| `ps4_video_presenter.h/.cpp` | s10 unified presenter (`dg::render::ps4::Ps4VideoPresenter`): `VideoFrameUploader` for RGBA8/YUV420p/NV12 via `dg_video::videoFrameToRgba8`, aspect-fit RGBA8 movie draw through `Renderer`, shared `Ps4FramePacer` with audio/explicit/wall clock priority, optional overlay callback, stats/report. Never opens VideoOut. |
| `ps4_video_smoke_main.cpp` | s10 `dg_ps4_video_smoke` executable (PS4 GNM build): synthetic color-bar movie + software overlay through `Ps4VideoPresenter`, prints `video-smoke: RESULT PASS`. |
| `shaders/dg_2d.vert.glsl`, `shaders/dg_2d.frag.glsl` | GLSL 450 2D shader pair compiled to `.spv` and then PSBC `.sb`: VS takes NDC position, UV and RGBA colour from 3 vertex buffers; FS samples `sampler2D` and multiplies by vertex colour. No constant buffer. |
| `scripts/compile_shaders.py` | Updated: includes `dg_2d.*`, passes PS4 target flag `-4` (base GFX7, default) or `-n` (Neo GFX8) to PSBC via `--ps4-target base|neo`. |
| `../CMakeLists.txt` | `dg_render` links `dg_video` (PUBLIC) and always compiles `ps4_gnm_backend.cpp` + `ps4_gnm_device_ps4.cpp` + `ps4_video_presenter.cpp`; PS4 targets replace `ps4_gcm_hooks.cpp` with `gnm_videoout_ps4.cpp`, define `DG_PS4_GNM=1`, link OpenGNM + `SceGnmDriver` + `SceVideoOut`, and add `dg_ps4_firstlight` + `dg_ps4_video_smoke`. |
| `../../../tests/render/test_ps4_gnm_backend.cpp` | Host test using a fake recording device with failure injection and `GnmFlipQueueState` tests (443 checks in s10); registered as CTest `ps4_gnm_backend_host`. |
| `../../../tests/render/test_ps4_video_presenter.cpp` | s10 707-check presenter host test (software renderer): upload/conversion probes, overlay, pacing/clocks/seek/loops/ended, report; registered as CTest `ps4_video_presenter_host`. |
| `../../../tests/runtime/ps4_video_presentation_tests.cpp` | s10 683-check `VideoService` <-> presenter bridge host test (audio-clock grains, explicit time, seek, ended/replay, fade/overlay/report); registered as CTest `dg_ps4_video_presentation_tests`. |

### Backend/device split

`Ps4GnmBackend` owns every `RenderBackend` contract detail that can be tested
without a GPU:

* validation and error strings for every call; rejected commands increment
  `stats().rejected_commands`;
* monotonic texture/pipeline handles, destroyed handles never reused;
* `beginFrame` / `endFrame` sequencing; `stats().frame_index` advances only on
  a successful submit (the active frame is still closed on device failure);
* CPU transform from pixel-space vertices (top-left origin, `+y` down) to
  canonical NDC (`x = 2x/w-1`, `y = 2y/h-1`, so `y = -1` is the top scanline)
  and packing into 32-byte `Gnm2DVertex {x,y,u,v,r,g,b,a}` batches;
* texture upload normalisation: null pixels → zero fill, RGB8 → opaque RGBA8,
  RGBA8 copied verbatim; texture handle `0` in draw calls binds the device's
  1×1 white fallback texture;
* `supports_capture=false` (captureFrame returns false), `supports_textures=true`,
  `supports_resize=true`, `max_texture_dimension=16384`;
* shader directory: `$DG_PS4_SHADER_DIR` if non-empty, else
  `DG_PS4_DEFAULT_SHADER_DIR` (CMake option `DG_PS4_SHADER_DIR`, default
  `/app0/assets/shaders`).

`Ps4GnmDevice` is the narrow GPU boundary:

* `initialize(width, height, shader_dir, error)` / `shutdown()` / `isInitialized()`
* `resize(width, height, error)`
* `createTexture(TextureUpload, error)` / `updateTexture(handle, TextureUpload, error)` / `destroyTexture(handle)`
* `createPipeline(PipelineState, error)` / `destroyPipeline(handle)`
* `beginFrame(Color, error)` / `draw(const GnmDrawCommand&, error)` / `endFrame(error)`
* `captureFrame(std::vector<uint8_t>*, error)` (real device returns false)
* `name()`

The real device (`ps4_gnm_device_ps4.cpp`, `DG_PS4_GNM=1`) implements these
with OpenGNM + OpenOrbis:

* VideoOut: `sceVideoOutOpen`, `sceVideoOutSetBufferAttribute` (tiled
  `A8B8G8R8_SRGB`), `sceVideoOutRegisterBuffers`, flip event queue
  (`sceKernelCreateEqueue`, `sceVideoOutAddFlipEvent`,
  `sceKernelWaitEqueue`), `sceVideoOutSubmitFlip` via
  `sceGnmSubmitAndFlipCommandBuffers`.
* Render targets: three tiled `R8G8B8A8_SRGB` color targets created through
  `sceGnmRtCreateColorTarget` + `sceGnmDirectMemoryAllocate`, chosen with
  `sceGpaFindOptimalSurface`, rotating through `GnmFlipQueueState` (s10).
* Clear: embedded fullscreen VS + `clear.frag.sb` + 16-byte vec4 PS constant
  buffer at PS user data slot 0.
* 2D draw: `dg_2d.vert.sb` + `dg_2d.frag.sb`, fetch shader built with
  `sceGnmFetchShaderCalcSize` / `sceGnmCreateFetchShader` from the VS
  semantic tables, 3 interleaved vertex buffers (offsets 0/8/16, formats
  `R32G32_FLOAT`/`R32G32_FLOAT`/`R32G32B32A32_FLOAT`, stride 32), texture T#/S#
  at PS user data slot 0, PS user data slot 1 for the VS user data, blend and
  depth/stencil controls set per pipeline, `sceGnmDrawCmdDrawIndexAuto(3)`.
* Submission: `sceGnmSubmitAndFlipCommandBuffers` -> `sceGnmSubmitDone`; flip
  events are drained non-blockingly each frame and the device waits (500 ms
  timeout) only when `GnmFlipQueueState::needs_flip_wait()` reports more than
  `max_pending_flips=2` outstanding flips (i.e. the next buffer may still be
  scanned out). Teardown drains outstanding flips best-effort before
  unregistering buffers. See `docs/ps4/video_presenter.md`.

## Build selection and CMake options

`src/render/CMakeLists.txt`:

```cmake
option(DG_RENDER_PS4_GNM "Build the real OpenGNM/OpenOrbis PS4 GNM backend on PS4 targets" ON)
set(DG_OPENGNM_INCLUDE_DIR "" CACHE PATH "OpenGNM include/ directory (PS4 GNM backend)")
set(DG_OPENORBIS_INCLUDE_DIR "" CACHE PATH "OpenOrbis include/ directory (PS4 GNM backend)")
set(DG_OPENGNM_LIBRARY "" CACHE FILEPATH "OpenGNM Orbis static library (libopengnm.a)")
set(DG_PS4_GNM_LINK_LIBRARIES "SceGnmDriver;SceVideoOut" CACHE STRING "...")
set(DG_PS4_SHADER_DIR "/app0/assets/shaders" CACHE PATH "...")
```

* **Host build** (`DG_TARGET_PS4` off and `CMAKE_SYSTEM_NAME != Orbis`):
  compiles `ps4_gnm_backend.cpp`, the nullptr stub `ps4_gnm_device_ps4.cpp`,
  `ps4_gcm_hooks.cpp` and `ps4_vulkan_hooks.cpp`. `createPs4GcmBackend()` /
  `createPs4VulkanBackend()` still return `nullptr` on host, so existing
  `dg_render_tests` hook-failure checks remain green.
* **PS4 build** (`DG_TARGET_PS4` on or `CMAKE_SYSTEM_NAME == Orbis`, with
  `DG_RENDER_PS4_GNM=ON`): omits `ps4_gcm_hooks.cpp`, compiles
  `gnm_videoout_ps4.cpp`, defines `DG_PS4_GNM=1` and
  `DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}"`, links
  `${DG_OPENGNM_LIBRARY}` plus `${DG_PS4_GNM_LINK_LIBRARIES}` and adds the
  `dg_ps4_firstlight` executable. Missing OpenGNM/OpenOrbis paths are a
  configure-time fatal error unless `-DDG_RENDER_PS4_GNM=OFF` (nullptr hook).

## Host build and tests (verified)

Verified on Windows with mingw64 `g++` 14.2.0 and LLVM `clang++` 20.1.8
(MSVC target), both with `-DDG_WARNINGS_AS_ERRORS=ON`:

```powershell
cmake -S . -B build/render-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_WARNINGS_AS_ERRORS=ON
cmake --build build/render-host
ctest --test-dir build/render-host --output-on-failure
# dg_ps4_gnm_tests.exe -> Summary: 408 checks, 0 failures  [PASS]
# dg_render_tests.exe  -> Summary: 468 checks, 0 failures  [PASS]
# ctest: 32/32 tests passed (includes ps4_gnm_backend_host)
```

On a host build `dg_ps4_firstlight` is not generated. If its source is compiled
manually against host `libdg_render.a`, running it prints the hook error and
exits 2:

```
first-light: Renderer::initialize(Ps4Gcm 1920x1080) failed: PS4 GCM backend is not available in this host build ...
```

## Shader pipeline and PSBC

`shaders/` holds the canonical Vulkan-dialect GLSL 450 sources:

* Vulkan/RADV set (M3): `triangle.vert`, `triangle.frag`, `ui.vert`, `ui.frag`;
* GNM core set: `clear.frag`, `dg_2d.vert`, `dg_2d.frag`, `tri_static.vert`,
  `tri_static.frag` (the last two are used by the c06 prototype);
* GNM full bank (task p67): `dg_ui.vert/frag`, `dg_text.vert/frag`,
  `dg_flipbook.vert/frag`, `dg_postprocess.vert/frag` and the 24 `dg_mesh`
  permutations (static/skinned x lit/masked/unlit/translucent_lit/
  translucent_unlit/additive x vert/frag) - 37 `.sb` outputs total. ABI,
  slot map, descriptor tables and the deterministic manifest are documented in
  [`docs/ps4/gnm_shader_bank.md`](../../../docs/ps4/gnm_shader_bank.md).

```sh
# GLSL -> SPIR-V (and .sb if psbc is available):
python3 src/render/ps4/scripts/compile_shaders.py \
  --glslang /path/to/glslang --spirv-out out/spv --sb-out out/sb \
  --psbc /path/to/psbc --ps4-target base --require-psbc

# Print the PSBC commands without running anything:
python3 src/render/ps4/scripts/compile_shaders.py --print-only --ps4-target base
```

PSBC defaults to PS5 (GFX10.3), so the script appends `-4` for PS4 base
(GFX7, default) or `-n` for PS4 Pro (GFX8) to each GNM `.sb` command.

> **p67 update:** the bank is now 37 GNM `.sb` outputs built with a
> DG_P67-patched `opengnm-psbc` (vertex-prolog/fetch-shader and semantic
> location fixes). `validate_sb.py` defaults to all 37, `compile_shaders.py`
> runs 41 GLSL builds, and `dg_2d.vert.sb` changed from 228 B to 236 B
> (`c75769120cadef3fc0db8eccf87060b4a3f7f88fb3ded300eaff53350ecb7138`). The
> s08 paragraphs below are historical for the 5-shader subset.

Verified locally (Windows) and in Linux CI (task `s08`):

* all 9 shaders compile to SPIR-V with glslang 16.7.0 (sizes: `triangle.vert`
  1300, `triangle.frag` 560, `ui.vert` 2112, `ui.frag` 664, `clear.frag` 572,
  `dg_2d.vert` 952, `dg_2d.frag` 692, `tri_static.vert` 1336,
  `tri_static.frag` 416 bytes);
* `opengnm-psbc` is built from pinned upstream sources by
  `scripts/ps4/opengnm/build_psbc.py` (Linux CI: clang 18; Windows: MinGW gcc)
  and `compile_shaders.py --require-psbc --ps4-target base` emits all 5 GNM
  `.sb` binaries;
* `scripts/ps4/opengnm/validate_sb.py` checks every `.sb` (PSSL 0.4 container
  header, GNM shader type, target mode 1, stage, ORB shader hash and PS4
  CRC32) and writes `shader-manifest.json`; exact sizes/hashes are recorded in
  [`docs/ps4/shaders.md`](../../../docs/ps4/shaders.md);
* the Linux CI job `PSBC + GNM shader .sb build + PS4 GNM test ELF/PKG build`
  (`.github/workflows/build-ps4.yml`) runs the whole pipeline and uploads the
  shaders, manifest, ELFs, OELFs, `eboot.bin` and fake PKGs.

Runtime layout expected by the s06 backend (`DG_PS4_SHADER_DIR`, default
`/app0/assets/shaders`); the current CI fake PKGs stage all 37 bank `.sb`
files (task p67) under `assets/shaders/`. The existing s06 backend/UI2D
drivers load these five core files:

```
/app0/assets/shaders/clear.frag.sb
/app0/assets/shaders/dg_2d.vert.sb
/app0/assets/shaders/dg_2d.frag.sb
/app0/assets/shaders/tri_static.vert.sb
/app0/assets/shaders/tri_static.frag.sb
```

The c06 prototype (`gnm_backend.cpp`) uses `tri_static.vert.sb` and
`tri_static.frag.sb`; the s06 backend/UI2D drivers load `clear.frag.sb`,
`dg_2d.vert.sb` and `dg_2d.frag.sb`. The UI/text/flipbook/postprocess/mesh
`.sb` files are built, validated and staged for the p22/p23/p60/p61/p79/p80
runtime consumers; their descriptor/UBO/vertex/fetch contracts are in
`docs/ps4/gnm_shader_bank.md` and `analysis/rendering/gnm_shader_bank_manifest.json`.

## PS4 cross-compile and link (verified)

Inputs used here (all in temp storage outside the repo):

* LLVM/clang 20.1.8 (`--target=x86_64-pc-freebsd12-elf`, `ld.lld`,
  `llvm-ar`, `llvm-nm`);
* OpenOrbis PS4 Toolchain v0.5.4 headers/libs/`link.x`/`crt1.o`;
* OpenGNM @ `4b295ca54c82c83acf308d1c646a2dfa9ae57350` built for Orbis.

### 1. OpenGNM Orbis static library

All 27 Orbis C sources from the OpenGNM Makefile (`driver_orbis.c`,
`platform_orbis.c`, core, gpuaddr, gcn, pm4) compiled with:

```sh
clang --target=x86_64-pc-freebsd12-elf -std=c11 -O2 -fPIC -DOPENGNM_ORBIS \
  -I$OPENGNM/include -I$OPENGNM/src \
  -isysroot $OO_PS4_TOOLCHAIN -isystem $OO_PS4_TOOLCHAIN/include -c <src>.c
llvm-ar rcs ps4build/libopengnm.a <27 objects>
```

Result: `libopengnm.a` 441,330 bytes, SHA-256
`aa10553906212523455af9ba6e71298b171080e96167e995e0d3ee09e4cd51e0`.

### 2. Backend + driver objects

```sh
CXXFLAGS="--target=x86_64-pc-freebsd12-elf -std=c++17 -O2 -fPIC -funwind-tables \
  -D_DEFAULT_SOURCE=1 -D__ORBIS__=1 -DDG_PS4_GNM=1 \
  -isysroot $OO_PS4_TOOLCHAIN -isystem $OO_PS4_TOOLCHAIN/include \
  -isystem $OO_PS4_TOOLCHAIN/include/c++/v1 \
  -Irepo/src -I$OPENGNM/include"
# compiled with clang++ (all exit 0):
#   ps4_gnm_backend.cpp (39,696 B), ps4_gnm_device_ps4.cpp (47,440 B),
#   gnm_videoout_ps4.cpp (5,336 B), ps4_vulkan_hooks.cpp (1,000 B),
#   ps4_firstlight_main.cpp (7,832 B),
#   renderer.cpp, image_io.cpp, null_backend.cpp, software_backend.cpp
```

### 3. Link ELF and package FSELF

```sh
ld.lld <9 objects> -o ps4build/dg_ps4_firstlight.elf \
  -m elf_x86_64 -pie --script $OO_PS4_TOOLCHAIN/link.x --eh-frame-hdr \
  -L$OO_PS4_TOOLCHAIN/lib -lc -lkernel -lSceGnmDriver -lSceVideoOut -lc++ \
  -Lps4build -lopengnm $OO_PS4_TOOLCHAIN/lib/crt1.o

create-fself -in=ps4build/dg_ps4_firstlight.elf \
  -out=ps4build/dg_ps4_firstlight.oelf -eboot=ps4build/eboot.bin \
  --paid 0x3800000000000011
```

Verified artifacts:

| Artifact | Size | SHA-256 |
| --- | --- | --- |
| `dg_ps4_firstlight.elf` | 2,005,616 B | `118d24fd65bde2f289ee1deb356a5c25988b6d3eb4b46a496233e05afbcb936b` |
| `dg_ps4_firstlight.oelf` | 2,085,584 B | `d91a3587a9755e95b968aa3c3567a2e929392857b28fc59ba4cdc4d679f1978a` |
| `eboot.bin` | 1,429,040 B | `800d833586bb053c3e055921a7cc5a0221c1fe19bd9075ae980de9536fffa7ce` (magic `4f 15 3d 1d`) |

The linked ELF is `ELF64 x86-64` (`Type: DYN`/PIE) with `DT_NEEDED`:
`libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`.

### 4. CMake PS4 configuration (verified)

With a minimal wrapper `CMakeLists.txt` that calls
`add_subdirectory(<repo>/src/render dg_render)` (or the repo root with the
same flags), this configure/build produced a working 2,005,920-byte
`dg_ps4_firstlight` ELF (SHA-256
`d57d0091b5687c4475f4e783adc2685323e8ad4ddd2710721dd3a5bf70617b24`) through
CMake + Ninja + clang++:

```sh
cmake -S <wrapper> -B build-cmake-ps4 -G Ninja -DCMAKE_SYSTEM_NAME=Generic \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_AR=llvm-ar \
  -DCMAKE_CXX_FLAGS="$CXXFLAGS_WITHOUT_DG_PS4_GNM" \
  -DCMAKE_EXE_LINKER_FLAGS="-nostdlib -fuse-ld=lld -pie -Wl,--script,$OO_PS4_TOOLCHAIN/link.x -Wl,--eh-frame-hdr $OO_PS4_TOOLCHAIN/lib/crt1.o -L$OO_PS4_TOOLCHAIN/lib" \
  -DCMAKE_CXX_STANDARD_LIBRARIES="-lc -lc++ -lkernel" \
  -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY \
  -DDG_TARGET_PS4=ON \
  -DDG_OPENGNM_INCLUDE_DIR=$OPENGNM/include \
  -DDG_OPENORBIS_INCLUDE_DIR=$OO_PS4_TOOLCHAIN/include \
  -DDG_OPENGNM_LIBRARY=<path>/libopengnm.a
cmake --build build-cmake-ps4 --target dg_ps4_firstlight
```

`CMAKE_SYSTEM_NAME=Generic` is a workaround so CMake neither assumes a Windows
linker nor demands a `Platform/Orbis.cmake`; the `cmake/toolchains/ps4.cmake`
hook in this repo sets `CMAKE_SYSTEM_NAME=Orbis` and is owned by the toolchain
tasks. `PS4_LINKER_SCRIPT` / `PS4_EXTRA_LINK_LIBRARIES` are also honored by
the `dg_ps4_firstlight` target if a verified toolchain sets them.

## PS4 API surface used (evidence from linked ELF symbols)

Our device objects (`ps4_gnm_device_ps4.cpp.o` + `gnm_videoout_ps4.cpp.o`)
reference 51 `sce*` symbols: 37 are defined by `libopengnm.a` and resolved at
static link, and 14 are direct firmware imports.

**Resolved inside `libopengnm.a` (37):**
`sceGnmCmdAllocInside`, `sceGnmCmdInit`, `sceGnmCreateFetchShader`,
`sceGnmCreateTexture`, `sceGnmDfGetBitsPerElement`, `sceGnmDirectMemoryAllocate`,
`sceGnmDirectMemoryRelease`, `sceGnmDrawCmdDrawIndexAuto`,
`sceGnmDrawCmdEventWriteEop`, `sceGnmDrawCmdInitDefaultHardwareState`,
`sceGnmDrawCmdSetBlendControl`, `sceGnmDrawCmdSetDbRenderControl`,
`sceGnmDrawCmdSetDepthStencilControl`, `sceGnmDrawCmdSetEmbeddedVsShader`,
`sceGnmDrawCmdSetPointerUserData`, `sceGnmDrawCmdSetPrimitiveSetup`,
`sceGnmDrawCmdSetPrimitiveType`, `sceGnmDrawCmdSetPsInputUsage`,
`sceGnmDrawCmdSetPsShader`, `sceGnmDrawCmdSetRenderTarget`,
`sceGnmDrawCmdSetRenderTargetMask`, `sceGnmDrawCmdSetViewport`,
`sceGnmDrawCmdSetViewportTransformControl`, `sceGnmDrawCmdSetVsShader`,
`sceGnmDrawCmdWaitGraphicsWrite`, `sceGnmDrawCmdWaitMem`,
`sceGnmDrawCmdWaitUntilSafeForRendering`, `sceGnmFetchShaderCalcSize`,
`sceGnmGpuMode`, `sceGnmRtCreateColorTarget`, `sceGnmShaderBinaryGetMetadata`,
`sceGnmTexCalcByteSize`, `sceGnmTexSetBaseAddress`,
`sceGnmVsRegsSetFetchShaderModifier`, `sceGnmWriteMsg`, `sceGnmWriteMsgf`,
`sceGpaFindOptimalSurface`.

**Direct firmware imports from our device objects (14):**
`sceGnmFlushGarlic`, `sceGnmSubmitAndFlipCommandBuffers` (from
libSceGnmDriver.so); `sceKernelCreateEqueue`, `sceKernelDeleteEqueue`,
`sceKernelWaitEqueue` (libkernel.so); `sceVideoOutOpen`,
`sceVideoOutSetBufferAttribute`, `sceVideoOutRegisterBuffers`,
`sceVideoOutAddFlipEvent`, `sceVideoOutSetFlipRate`, `sceVideoOutSubmitFlip`,
`sceVideoOutClose`, `sceVideoOutUnregisterBuffers`,
`sceVideoOutGetResolutionStatus` (libSceVideoOut.so). `sceGnmSubmitDone` is
also emitted as an undefined import in the final ELF.

**Additional `sce*` imports pulled in by `libopengnm.a` members (21):**
`sceGnmDrawIndex`, `sceGnmDrawIndexIndirect`,
`sceGnmDrawIndexIndirectCountMulti`, `sceGnmDrawIndexIndirectMulti`,
`sceGnmDrawIndexOffset`, `sceGnmDrawIndirect`, `sceGnmDrawIndirectMulti`,
`sceGnmDrawInitDefaultHardwareState350`, `sceGnmInsertWaitFlipDone`,
`sceGnmSetEmbeddedPsShader`, `sceGnmSetEmbeddedVsShader`,
`sceKernelAllocateDirectMemory`, `sceKernelGetDirectMemorySize`,
`sceKernelGetModuleInfo`, `sceKernelGetModuleList`, `sceKernelIsNeoMode`,
`sceKernelMapDirectMemory`, `sceKernelMunmap`,
`sceKernelReleaseDirectMemory`, `sceVideoOutGetBufferLabelAddress`,
`sceVideoOutSubmitFlip` (35 `sce*` imports total in the final ELF).

The remaining undefined symbols in the final ELF are POSIX/CRT runtime
functions (`_exit`, `mmap`, `pthread_*`, `sigaction`, `sysconf`, ...) provided
by `libkernel.so`, plus C++ runtime symbols resolved from `-lc++`.

## First-light driver (`dg_ps4_firstlight`)

Built only for PS4 targets (`DG_RENDER_PS4_GNM_BUILD`). Usage:

```
dg_ps4_firstlight [--width W] [--height H] [--frames N] [--shader-dir DIR]
```

Defaults: 1920×1080, 2 frames. `--shader-dir` sets `DG_PS4_SHADER_DIR`.
Each frame clears to `Color(16,32,64,255)` and draws one triangle
(pixel-space vertices at `(0.5w, 0.2h)`, `(0.8w, 0.8h)`, `(0.2w, 0.8h)`;
colours red/green/blue) with `BlendMode::Alpha`, `FilterMode::Nearest`,
`WrapMode::Clamp` using texture handle 0 (device 1×1 white fallback).
Exit codes: 0 success, 1 usage error, 2 init failure, 3 frame command or
stats check failure. Successful output ends with:

```
first-light: backend=ps4-gnm 1920x1080 frames=2
first-light: frame 0 presented (...)
first-light: frame 1 presented (...)
first-light: RESULT PASS
```

## UI 2D driver (`dg_ps4_ui2d`, task `s08`)

Built only for PS4 targets alongside `dg_ps4_firstlight`. Usage:

```
dg_ps4_ui2d [--width W] [--height H] [--frames N] [--shader-dir DIR]
```

Defaults: 1920×1080, 2 frames. Drives `dg::ui::Ui2dScene` through
`dg::render::Renderer` on `BackendKind::Ps4Gcm`: an untextured alpha-blended
text block backdrop, a textured 32×32 RGBA8 checker panel (updated once to a
second palette on frame >= 1), a per-corner tinted checker quad, and two lines
of text (`DRUNKEN GODDESS REFLUX` at 28 px and `PS4 GNM UI2D 0123456789 !?` at
24 px) rendered through `D04RenderSink` + `TextRenderer` with the embedded 5x7
bitmap fallback font (two glyph-atlas uploads on frame 0, none afterwards).
Per frame it issues 45 draw calls / 90 triangles and verifies 2 texture and 2
pipeline creates/destroys, 0 rejected commands and 0 sink failures. Exit
codes: 0 success, 1 usage error, 2 renderer init failure, 3 scene/frame/stat
verification failure. Successful output ends with `ui2d: RESULT PASS`.

### Verification status

| Check | Status |
| --- | --- |
| Shared backend + helpers + fake-device tests (GCC 14.2, Clang 20.1, `-Werror`) | **PASS** — 408 checks, 0 failures |
| Existing renderer tests (incl. PS4 hook nullptr behavior) | **PASS** — 468 checks, 0 failures; CTest 32/32 |
| GLSL → SPIR-V for all 9 shaders (glslang 16.7.0) | **PASS** |
| `opengnm-psbc` build from pinned upstream (Linux CI + Windows host) | **PASS** (s08) — see `docs/ps4/shaders.md` |
| PSBC `.sb` generation + validation (5 GNM shaders, s08 subset) | **PASS** (s08) - superseded by the p67 row below; see `docs/ps4/shaders.md` |
| Full GNM shader bank (37 `.sb`, patched PSBC, slots + descriptor metadata) | **PASS** (host, p67) - 41 GLSL builds, 37 validated `.sb`, byte-identical across clean compiles; console execution **PENDING** - see `docs/ps4/gnm_shader_bank.md` |
| OpenGNM Orbis static library (27 C sources) | **PASS** — `libopengnm.a` built (Linux CI 443,116 B) |
| PS4-target compile of backend, device, VideoOut shim, drivers | **PASS** — CMake + clang 18.1.8 (CI) / clang 20.1.8 (host) + OpenOrbis v0.5.4 |
| PS4 link to ELF + `create-fself` + fake PKG (`dg_ps4_firstlight`, `dg_ps4_ui2d`) | **PASS** (s08) — 28+28 `pkg_validate` checks; s08 hashes in `reports/tasks/s08.md` |
| Shared UI2D scene host test (`dg_ui_tests`) | **PASS** — 33/33 tests (s08) |
| Run on PS4 hardware / visual confirmation of frames | **PENDING** — no console attached; expected output and steps in `docs/ps4/shaders.md` |

### What remains to prove real PS4 frames

Steps 1-2 of the s06 handoff are now done in CI: `opengnm-psbc` is built from
pinned sources (with the p67 vertex-prolog patches), all 37 bank `.sb` shaders
are emitted and validated, and both s08 ELFs are packaged as fake PKGs with
`/app0/assets/shaders/*.sb` staged (the smoke targets still load the five core
files listed above).

1. Install `IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg` (`dg_ps4_firstlight`) or
   `IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg` (`dg_ps4_ui2d`) on a
   GoldHEN-enabled PS4; the full checklist and exact expected console output
   are in [`docs/ps4/shaders.md`](../../../docs/ps4/shaders.md).
2. Run on a PS4 (or a console-attached CI runner) with a capture card:
   confirm clear colour `(16,32,64,255)`, triangle orientation (top vertex at
   `y = 0.2h`, NDC `y = -0.6`, positive viewport `scale.y`), colour/sRGB
   behaviour (`R8G8B8A8_SRGB` target scanned out as `A8B8G8R8_SRGB`),
   flip pacing, and that `dg_ps4_firstlight` prints `RESULT PASS`.
3. For `dg_ps4_ui2d`, confirm the backdrop, checker panel, tinted quad and two
   bitmap-font text lines described in `docs/ps4/shaders.md`, and that the
   driver prints `ui2d: RESULT PASS`.
4. First suspects if the screen is wrong: PSBC target flag (`-4` vs `-n`),
   fetch-shader/USER_DATA slot offsets, sRGB encode, and viewport Y sign
   (all documented in `docs/ps4/renderer_plan.md` section 11).

---

## c06 prototype (legacy standalone prototype, still building)

Clean-room prototype for task `c06`: one backend-agnostic renderer interface
(`renderer.h`) with a host-compilable software reference backend that renders
the first-frame target scene (full-screen clear + textured triangle +
alpha-blended UI quad) and deterministic host stubs for the two PS4 backends.
The PS4 direct GNM backend source (`gnm_backend.cpp` + `gnm_videoout_ps4.cpp`)
is isolated from the s06 `dg_render` backend; it is kept for reference and
compile-checked only.

| File | Purpose | Status |
| --- | --- | --- |
| `renderer.h` | `dg::render::IRenderer` abstraction, formats, canonical conventions | compiled, host |
| `sw_renderer.cpp` | host software rasterizer: clear, perspective-correct textured triangle, alpha UI quad | compiled + tested on host |
| `host_main.cpp` | driver: renders scene, asserts pixel probes, writes PPM, prints FNV-1a 64 hash | compiled + tested on host |
| `gnm_backend.cpp` | prototype PS4 GNM backend (OpenGNM + PSBC `.sb`): M1 clear + static vertex-pull triangle; host stub otherwise | host stub tested; `DG_PS4_GNM` path syntax-checked against OpenGNM headers, **not run** |
| `gnm_videoout_ps4.h/.cpp` | VideoOut tiled scanout / flip-event shim (OpenOrbis headers); also compiled by s06 PS4 target | compiled for PS4 target (s06); c06 target not linked |
| `vulkan_backend.cpp` | ps4-kit RADV Vulkan backend placeholder (milestone M3) | init fails with explicit message |
| `shaders/*.glsl` | GLSL 450 sources (c06 set plus shared `clear.frag`) | SPIR-V compile verified with glslang 16.7.0 |
| `scripts/compile_shaders.py` | GLSL -> SPIR-V -> PSBC `.sb` build script | tested with glslang on host; PSBC step printed only |
| `CMakeLists.txt` | c06 standalone prototype build | builds and runs PASS |

### c06 host build and run

Requirements: CMake >= 3.16 (or any C++17 compiler) and a C++17 toolchain.
Tested on Windows with `g++` 14.2.0 (mingw64).

```powershell
cmake -S src/render/ps4 -B build/render_proto -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/render_proto
./build/render_proto/dg_ps4_render_proto.exe --out out
```

The prototype outputs `out/frame_<N>.ppm`, per-frame stats, pixel probes,
FNV-1a 64 hash of the RGBA8 framebuffer (`0x945eafb44e6ba8ad` in the last
verified run, 10 checks passed, `RESULT: PASS`). Flags: `--width W --height H
--frames N --out DIR --backend software|gnm|vulkan --shader-dir DIR`.

### c06 prototype limitations

* Color is written as 8-bit UNORM holding sRGB-encoded values; there is no
  linear-light pipeline or hardware sRGB conversion yet.
* `gnm_backend.cpp` M1 ignores the `TriangleDraw` vertices/texture and draws
  the static vertex-pull triangle from `tri_static.*.sb`; `create_texture`
  returns an invalid handle and `draw_ui_quad` is a no-op until M2.
* GNM readback is unsupported (`readback_rgba8` returns false).
* NDC convention is Vulkan-style (y = -1 top). The software backend and RADV
  agree natively; the GNM backend uses a positive `scale.y` viewport. This
  must be confirmed on hardware.

## PS4 Vulkan backend (ps4-kit RADV, M3)

Not implemented. The intended path is to build `ps4-kit` (Mesa 26.0.8 RADV +
37 PS4 patches + vkd3d 2.1) on Linux/WSL2 with clang 21 and
`glslangValidator`, then compile the same `triangle.*`/`ui.*` shaders to
SPIR-V and use `ps4_vk_wsi` for the VideoOut swapchain. `ps4_vulkan_hooks.cpp`
keeps returning `nullptr` on all builds until M3.
