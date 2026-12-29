# Renderer prototype (`src/render/ps4`)

Clean-room prototype for task `c06`: one backend-agnostic renderer interface
(`renderer.h`) with a host-compilable software reference backend that renders
the first-frame target scene (full-screen clear + textured triangle +
alpha-blended UI quad) and deterministic host stubs for the two PS4 backends.
The PS4 direct GNM backend source (`gnm_backend.cpp` + `gnm_videoout_ps4.cpp`)
is included for milestone M1; it is **compile-checked only** in this task and
has not been linked or run on PS4 hardware. The design, backend comparison,
shader strategy, texture formats, frame pacing and milestones live in
[`docs/ps4/renderer_plan.md`](../../../docs/ps4/renderer_plan.md).

## Layout

| File | Purpose | Status |
| --- | --- | --- |
| `renderer.h` | `dg::render::IRenderer` abstraction, formats, canonical conventions | compiled, host |
| `sw_renderer.cpp` | host software rasterizer: clear, perspective-correct textured triangle, alpha UI quad | compiled + tested on host |
| `host_main.cpp` | driver: renders scene, asserts pixel probes, writes PPM, prints FNV-1a 64 hash | compiled + tested on host |
| `gnm_backend.cpp` | PS4 GNM backend (OpenGNM + PSBC `.sb`): M1 clear + static vertex-pull triangle; host stub otherwise | host stub tested; `DG_PS4_GNM` path syntax-checked against OpenGNM headers, **not run** |
| `gnm_videoout_ps4.h/.cpp` | VideoOut tiled scanout / flip-event shim (OpenOrbis headers) | **not compiled** (no OpenOrbis sysroot on this host) |
| `vulkan_backend.cpp` | ps4-kit RADV Vulkan backend placeholder (milestone M3) | init fails with explicit message |
| `shaders/*.glsl` | GLSL 450 sources: canonical triangle/UI + GNM clear/static-triangle | SPIR-V compile verified with glslangValidator (see below) |
| `scripts/compile_shaders.py` | GLSL -> SPIR-V -> PSBC `.sb` build script | tested with glslangValidator on host; PSBC step printed only |

## Host build and run

Requirements: CMake >= 3.16 (or any C++17 compiler) and a C++17 toolchain.
Tested on Windows with `g++` 14.2.0 (mingw64); the GNM backend path was
syntax-checked separately with LLVM `clang++` 20.1.8.

```powershell
cmake -S src/render/ps4 -B build/render_proto -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/render_proto
./build/render_proto/dg_ps4_render_proto.exe --out out
```

Or directly without CMake (PowerShell, mingw64 g++):

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -o out/dg_ps4_render_proto.exe `
  src/render/ps4/host_main.cpp src/render/ps4/sw_renderer.cpp `
  src/render/ps4/gnm_backend.cpp src/render/ps4/vulkan_backend.cpp
./out/dg_ps4_render_proto.exe --out out
```

Outputs:

* `out/frame_<N>.ppm` - 1920x1080 P6 screenshot of the last frame.
* stdout - capabilities, per-frame stats, pixel probes, `[PASS]`/`[FAIL]`
  checks, FNV-1a 64 hash of the RGBA8 framebuffer, `RESULT: PASS`.

Useful flags: `--width W --height H --frames N --out DIR --backend software|gnm|vulkan --shader-dir DIR`.
Choosing `gnm` or `vulkan` on a host build is expected to print the precise
reason the backend cannot initialise and exit 0 (they are stubs on host).
When built for PS4 with `-DDG_PS4_GNM=1`, `--backend gnm --shader-dir
/app0/assets/shaders --frames 60` runs the M1 loop (clear + static triangle,
no textures/UI/readback) and returns exit code 2 if GNM initialisation fails.
The UI rect uses fixed pixel coordinates while the triangle is placed in
NDC, so the three "UI rect vs triangle separation" probes are only asserted
at the default 1920x1080 layout; other sizes still render and run the
remaining probes.

## Shaders

The canonical shaders (`triangle.*`, `ui.*`) are Vulkan-dialect GLSL 450 used
by the RADV path and mirrored by the software renderer. The GNM shaders
(`clear.frag`, `tri_static.*`) follow the `PS4-OpenGNM/freegnm-examples`
conventions consumed by `opengnm-psbc`.

```sh
# SPIR-V for every shader (needs glslangValidator, or glslc):
python3 src/render/ps4/scripts/compile_shaders.py \
  --glslang /path/to/glslangValidator \
  --spirv-out build/render_proto/spv

# Also emit PSBC GNM shader binaries (needs a built opengnm-psbc `psbc`):
python3 src/render/ps4/scripts/compile_shaders.py \
  --glslang /path/to/glslangValidator --psbc /path/to/psbc \
  --spirv-out build/render_proto/spv --sb-out build/render_proto/sb

# Print only the exact commands (no tools required; placeholder names used
# if glslang/psbc are not on PATH):
python3 src/render/ps4/scripts/compile_shaders.py --print-only
```

PS4 runtime layout expected by `gnm_backend.cpp` (`InitDesc::shader_dir`,
e.g. `/app0/assets/shaders`): `clear.frag.sb`, `tri_static.vert.sb`,
`tri_static.frag.sb`.

## PS4 cross-compile (GNM backend, M1) - documented, not executed here

Blocker on this agent: no WSL2 distribution (`wsl -l -v`: none installed), no
OpenOrbis sysroot, no PS4 console. The commands follow the verified
`freegnm-examples/triangle/Makefile` and `opengnm` CMake flows.

1. Build OpenGNM for the PS4 (`OPENGNM_PLATFORM=orbis`, clang/ld.lld from
   OpenOrbis) producing `libopengnm.a` and headers; build `opengnm-psbc`
   (`libpsbc.a` host + psbc CLI) and compile the shaders to `.sb`.
2. Compile the prototype units for PS4 (OpenOrbis toolchain in
   `$OO_PS4_TOOLCHAIN`, e.g. `/opt/pacbrew/ps4/openorbis`):

```sh
CLANG=${CLANG:-clang}
CFLAGS="--target=x86_64-ps4-elf -fPIC -isysroot $OO_PS4_TOOLCHAIN \
  -isystem $OO_PS4_TOOLCHAIN/include -std=c++17 -O2 -DDG_PS4_GNM=1 \
  -I$OPENGNM_PATH/include -Isrc/render/ps4"
for f in host_main.cpp sw_renderer.cpp gnm_backend.cpp vulkan_backend.cpp gnm_videoout_ps4.cpp; do
  $CLANG $CFLAGS -c src/render/ps4/$f -o build/render_proto/${f%.cpp}.o
done
ld.lld -m elf_x86_64 -pie --script $OO_PS4_TOOLCHAIN/link.x --eh-frame-hdr \
  -L$OO_PS4_TOOLCHAIN/lib -o build/render_proto/dg_ps4_render_proto.elf \
  $OO_PS4_TOOLCHAIN/lib/crt1.o build/render_proto/*.o \
  -lc -lc++ -lc++abi -lkernel -lSceGnmDriver -lSceVideoOut \
  $OPENGNM_PATH/libopengnm.a
```

OpenOrbis normally needs C sources/libs built as C; `gnm_backend.cpp` is C++
and uses no exceptions/RTTI. If libc++ is not linked in your OpenOrbis
version, add `-nostdinc++ -isystem <libc++ include>` and `libc++/libc++abi` as
`ps4-kit` does. Packaging to `.pkg`/FTP staging is the same as
`freegnm-examples` (`create-fself`, `create-gp4`, `PkgTool.Core`).

## PS4 Vulkan backend (ps4-kit RADV, M3)

Not implemented in this prototype. The intended path is to build `ps4-kit`
(Mesa 26.0.8 RADV + 37 PS4 patches + vkd3d 2.1) on Linux/WSL2 with clang 21
and `glslangValidator`, then compile the same `triangle.*`/`ui.*` shaders to
SPIR-V and use `ps4_vk_wsi` for the VideoOut swapchain. See the plan for the
comparison and the full build flag list.

## Known limitations (prototype scope)

* Color is written as 8-bit UNORM holding sRGB-encoded values; there is no
  linear-light pipeline or hardware sRGB conversion yet. The PS4 GNM path
  renders to `R8G8B8A8_SRGB` and scans out `A8B8G8R8_SRGB`; if colors differ
  from the software reference, the sRGB encode step is the first suspect.
* GNM backend M1 ignores the `TriangleDraw` vertices/texture and draws the
  static vertex-pull triangle from `tri_static.*.sb`; `create_texture` returns
  an invalid handle and `draw_ui_quad` is a no-op until M2.
* GNM readback is unsupported (`readback_rgba8` returns false); compare
  against the software frame visually first, then add `sceGpa` detiling.
* NDC convention is Vulkan-style (y = -1 top). The software backend and RADV
  agree natively; the GNM backend uses a positive `scale.y` viewport. This
  must be confirmed on hardware in M1.
