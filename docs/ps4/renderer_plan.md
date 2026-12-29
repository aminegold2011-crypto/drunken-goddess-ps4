# Drunken Goddess Reflux — PS4 renderer plan

**Task:** `c06` (agent-23), updated by `s06` (agent-16) · **Status:** design
accepted for bring-up; M0 prototype verified on host; `s06` implemented the PS4
GNM backend behind `dg::render::RenderBackend` and verified PS4-target
compilation + ELF linking (OpenGNM `orbis` + OpenOrbis v0.5.4 + clang 20.1.8);
PSBC `.sb` generation and execution on PS4 hardware are still pending (see
section 8.4 and 9.4).
**Last updated:** 2026-12-29 (s06 update).

Status labels used throughout:

* **[CONFIRMED]** — directly observed in this task's session (tool output,
  compile, test run, or file read from a pinned upstream commit).
* **[HYPOTHESIS]** — reasoned from source/docs/upstream claims; not yet
  verified on this agent.
* **[BLOCKER]** — cannot be executed in this environment (no WSL2 distro, no
  OpenOrbis/PS4 toolchain build, no PS4 console, no PSBC binary).

---

## 1. Decision in one page

1. **Abstraction first.** Game code talks only to `dg::render::IRenderer`
   (`src/render/ps4/renderer.h`). No `sceGnm*`, Vulkan, or PSBC types leak
   above it. Every backend must satisfy the same clip-space, pixel-space,
   texture-orientation, colour, and frame-lifecycle contract.
2. **Primary PS4 renderer for the game: ps4-kit (Mesa 26.0.8 RADV Vulkan +
   VideoOut WSI).** It gives a modern desktop-class Vulkan API on the PS4
   GPU (ps4-kit's GPU sample requests `VK_API_VERSION_1_3`), direct SPIR-V
   consumption (no proprietary shader compiler), a working
   swapchain over VideoOut, and the shortest path to PBR, compute, render
   graphs, and porting UE5-derived render content. vkd3d (D3D12 on top of the
   same Vulkan driver) is the escape hatch if we later reuse D3D12-oriented
   code; it is **not** the default because it adds a second API layer
   (LGPL-2.1) and its PS4 path is less exercised than plain Vulkan.
3. **Mandatory first-light and fallback: direct GNM via OpenGNM + PSBC
   (`opengnm-psbc`).** No Mesa, no RADV, no WSI shim: a tiled GNM render
   target scanned out by VideoOut, one clear, one triangle. This gives us an
   independent, small-surface proof that the toolchain, packaging, VideoOut
   mode, and shader binaries work on the console, and a low-dependency
   fallback if RADV hits a game-blocking bug.
4. **Host reference backend: `sw_renderer.cpp`.** A deterministic CPU
   rasterizer implementing the same contract. It produces the golden frame
   hash and pixel probes used to validate both PS4 backends. It is not a
   shipping renderer.
5. **Watch item:** `PS4-OpenGNM/vulkan-ps4` (a standalone Vulkan 1.0 ICD on
   OpenGNM + PSBC, MIT). Attractive for avoiding Mesa, but newer and less
   proven than ps4-kit; track it, do not depend on it yet.

The first PS4 frame (M1) is deliberately tiny: **1920x1080 clear + one
untextured static triangle scanned out through VideoOut, built with
OpenOrbis + OpenGNM + PSBC, with a hardware-observed screenshot**. The full
prototype scene (clear + textured triangle + alpha-blended UI quad) already
runs on the host software backend and is the M2/M3 target. Section 10 scopes
M1 precisely; section 11 lists milestones.

---

## 2. Evidence base

All upstream repositories were cloned read-only into a temporary directory
outside the repo; only clean-room findings, docs, and our own code are
committed. No original game files were needed or read for `c06`; the
prototype textures are procedural.

### 2.1 Upstream projects inspected

| Project | Commit | Commit date (UTC+offset) | License | What it is / why it matters | Key facts used here |
| --- | --- | --- | --- | --- | --- |
| [ps4-kit](https://github.com/iHaiDeeZ/ps4-kit) | `a59130492a134443ba7ce747e56968127fe11142` | 2026-12-26 | MIT (Mesa patches MIT, dlmalloc notice) | Toolchain, runtime, Mesa 26.0.8 RADV on GNM (37 patches), vkd3d 2.1 D3D12, D3D9, VideoOut WSI | `ps4_kit_app`, `ps4_kit_link_mesa/vkd3d`; `ps4_vk_wsi`; `VK_EXT_headless_surface` + `VK_KHR_swapchain` on VideoOut; clang 21 + libc++ 21 toolchain; `samples/kit-test/bench_gpu.cpp` sets `app.apiVersion = VK_API_VERSION_1_3` |
| [OpenGNM](https://github.com/PS4-OpenGNM/opengnm) | `4b295ca54c82c83acf308d1c646a2dfa9ae57350` | 2026-07-25 | MIT | Clean-room `sceGnm*`/`sceGpa*` implementation (207 functions), orbis and host generic backends | Headers are self-contained and host-parseable; host `ctest` has failures (see 2.3); APIs used by our GNM backend |
| [opengnm-psbc](https://github.com/PS4-OpenGNM/opengnm-psbc) | `28697f007862427ebec54388ec972ce6e3545912` | 2026-10-23 | MIT (Mesa contributors) | SPIR-V → NIR → ACO → GCN ISA → PS4 `GnmShaderFileHeader`/`GnmVsShader`/`GnmPsShader` compiler | CLI `opengnm-psbc -s vertex|fragment -f in.spv -o out.sb`; base PS4 GFX7 default with `-4`; README claims hardware validation on FW 9.00 |
| [freegnm-examples](https://github.com/PS4-OpenGNM/freegnm-examples) | `ffd055563e5b849ebef1b276ba29e730199670f8` | 2026-07-21 | MIT | Hardware-oriented GNM/VideoOut samples (`triangle`, `cube`, `displayctx.c`, `misc.c`) | Tiled RT + VideoOut registration, embedded fullscreen VS clear recipe, viewport setup, shader load sequence, PSBC build flow |
| [OpenOrbis](https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain) | `0a1aaf9dd4a92695538bdeb09fb056d06dd11725` | 2026-02-27 | GPL-3.0 (toolchain; LLVM binaries Apache-2.0 with LLVM exception) | Community PS4 toolchain, headers, libraries, packaging tools | `clang --target=x86_64-ps4-elf`, `ld.lld`, `create-fself`, `create-gp4`, `PkgTool.Core`; `orbis/GnmDriver.h`, `orbis/VideoOut.h`, `orbis/libkernel.h` |
| [vulkan-ps4](https://github.com/PS4-OpenGNM/vulkan-ps4) | `f4d940b723771b3fe637e8ac0704bb5d6ab19622` | 2026-07-25 | MIT | Vulkan 1.0 ICD on OpenGNM + PSBC, VideoOut swapchain, `vk_ps4_triangle_test` | Watch item only; not used |
| Mesa / RADV (as vendored by ps4-kit) | Mesa 26.0.8 + ps4-kit `gpu/mesa-patches/0001..0037` | — | MIT | RADV GCN 1.1 (Liverpool) on GNM kernel interface | 37 patches confirmed by counting files; patch 0036 has `RADV_PS4_RASTER=0` off switch |

GitHub star counts seen at research time: ps4-kit 19, opengnm-psbc 3 — small
projects, so pinning commits and keeping an independent fallback path is
deliberate risk management, not optional polish.

### 2.2 What was actually executed on this agent

* Linux/WSL2: `wsl -l -v` → **no installed distributions**. [BLOCKER] ps4-kit
  and OpenOrbis cannot be built here.
* PS4 hardware / remote play / FTP target: **not available**. [BLOCKER]
* `glslangValidator` / `glslc` / `psbc` on PATH: **absent**. We downloaded
  the official Khronos Windows release `glslang-16.7.0-windows-x86_64-release.zip`
  (12,715,291 bytes) to a temp tools dir; its `glslang.exe` reports
  `Glslang Version 11:16.7.0` (supports up to SPIR-V 1.6). `-V` targets
  Vulkan 1.0 and emitted **SPIR-V 1.0** (header version word `0x00010000`) for
  all seven GLSL shaders with `-V --quiet`; hashes in section 5.4. PSBC was **not** built
  (needs GNU make + opengnm + Mesa submodule under Linux); the script prints
  the exact PSBC commands and skips with a note. [BLOCKER for `.sb` emission]
* OpenGNM host build with clang 20.1.8: **succeeded** (generic backend).
  `ctest` ran `opengnm_tests.exe`: **4 suites failed, the rest passed** — DRT
  byte size, Depth target stencil layout, freegnm helper aliases, Resource
  setup helpers. Surface 6/7, drawcmd 40/41, validate 9/9, api/linkage 18/18,
  compat 2/3, helpers 7/8, pm4 2/2. The upstream README's "passes 88 tests"
  claim did **not** hold on this host compiler; treat OpenGNM as
  source-compatible and useful, not fully green. [CONFIRMED]
* OpenOrbis headers include `<sys/time.h>` (via `orbis/_types/kernel.h`), so
  they do not compile against the Windows host includes; they require the
  OpenOrbis/FreeBSD sysroot. [CONFIRMED]
* `clang --target=x86_64-ps4-elf -c` on a trivial C file exits 0 (clang 20.1.8
  with lld accepts the target), but no PS4 sysroot/libs were available to
  compile or link the prototype for PS4. [CONFIRMED for syntax, BLOCKER for link/run]
* GNM backend compile check: `clang++ -std=c++17 -fsyntax-only -DDG_PS4_GNM=1
  -I <opengnm>/include` on `gnm_backend.cpp`: **exit 0, 0 errors**; 101
  warnings originate in OpenGNM headers (bit-field truncation in
  `gnm_dataformat.h`), 1 warning in our code (`fopen` deprecation on Windows
  clang). No warnings from the GNM API calls we emit. [CONFIRMED as syntax
  check against real OpenGNM headers only — not linked, not run]
* `gnm_videoout_ps4.cpp` (OpenOrbis `<orbis/VideoOut.h>`,
  `<orbis/libkernel.h>`) fails on host with `'orbis/VideoOut.h' file not
  found` as expected; it is PS4-build-only. [CONFIRMED, BLOCKER easy to clear
  with an OpenOrbis sysroot]
* Host prototype (mingw64 `g++` 14.2.0 and CMake/Ninja): builds clean with
  `-Wall -Wextra -Wpedantic`; software backend renders 1920x1080, 10/10
  assertions pass, **FNV-1a 64 = `0x945eafb44e6ba8ad`**, PPM SHA-256
  `c623091f547a5c6f9616880c0c5e4d65dcb4bb0f160ba37334395f8f2880c609`.
  Details in `reports/tasks/c06.md`. [CONFIRMED]

---

## 3. Backend comparison

### 3.1 The options

**A. OpenOrbis GCM direct (raw `sceGnm*` / PM4).** OpenOrbis exposes
`libSceGnmDriver`, `libSceVideoOut`, `libkernel` headers and stub/import
libraries. There is no open-source high-level GNM command layer in
OpenOrbis itself; OpenGNM fills that role by reimplementing the 207
`sceGnm*`/`sceGpa*` ABI functions (orbis backend forwards driver/submit calls
to firmware libraries, generic backend emits PM4 on the host for testing).
Shaders must be in Sony's `.sb` container (`GnmShaderFileHeader` + stage
structs + code).

**B. ps4-kit RADV Vulkan (+ optional vkd3d).** ps4-kit builds Mesa 26.0.8
RADV for the PS4 GPU (GCN 1.1 Liverpool) on top of a GNM kernel interface
(`ac_ps4_drm.c` + 37 Mesa patches), links it statically into a PS4 app, and
ships a Vulkan WSI that presents Vulkan swapchain images through VideoOut.
Apps call ordinary Vulkan (RADV via ps4-kit; the kit's GPU sample requests
`VK_API_VERSION_1_3`, plus driver extensions). vkd3d
2.1 provides D3D12 on the same Vulkan device with a DXGI swapchain on
VideoOut; D3D9 support is described by upstream as experimental.

**C. `vulkan-ps4` standalone ICD.** A Vulkan 1.0 ICD over OpenGNM + PSBC
with its own VideoOut swapchain. MIT, one triangle test. Same API surface as
option B without Mesa, but much smaller and newer (same-day commit as the
OpenGNM updates); no evidence yet of a large renderer running on it.

**D. Host software reference.** Our `sw_renderer.cpp`, C++17, deterministic,
validates the abstraction and produces golden frames. Not for PS4.

### 3.2 Comparison matrix

Ratings are relative and evidence-labeled; "unknown" means no data available
to this task.

| Criterion | A. OpenGNM direct GNM | B. ps4-kit RADV Vulkan (+ vkd3d) | C. vulkan-ps4 ICD | D. Host software |
| --- | --- | --- | --- | --- |
| API level | Low-level GNM command buffers + VideoOut; we own state, tiling, sync | Modern Vulkan via RADV (sample requests 1.3); RADV owns pipelines, memory, descriptors, barriers | Vulkan 1.0 (subset unknown) | Our `IRenderer` only |
| Dependencies | OpenOrbis + OpenGNM (+ PSBC) | OpenOrbis + ps4-kit sysroot/runtime + Mesa static libs (+ vkd3d, LGPL-2.1, if used) | OpenOrbis + OpenGNM + PSBC | C++17 stdlib |
| Shader path | GLSL → SPIR-V → **PSBC `.sb`**; tuning via PSBC | GLSL → SPIR-V → RADV (ACO) at pipeline creation, or precompiled SPIR-V | SPIR-V → PSBC `.sb`; claims runtime compile | C++ math mirroring GLSL |
| Proven on real PS4 | OpenGNM README claims hardware run of samples; our integration unproven | Upstream reports ports/samples/demos running; 37 patches still evolving (raster fallback switch 0036) | One triangle test claimed | n/a (host only) |
| Debuggability | Hard: PM4/state bugs, no validation layer, limited logs | Vulkan validation possible, API-level errors, `ps4kit` logs, host-side unit tests of math | Unknown | Easiest |
| Toolchain cost | OpenOrbis (Docker/Linux) + OpenGNM + PSBC | Linux/WSL2 with clang 21, libc++ 21, CMake, Ninja, glslangValidator; build Mesa + vkd3d once | OpenOrbis + OpenGNM + PSBC | Any C++17 |
| API breadth for a real game | Must hand-roll render graph, transitions, descriptor/model management | Mature: render passes, compute, MSAA, depth, BC formats, queries | Unknown; likely incomplete | None |
| Frame pacing / present | Explicit: 2-3 tiled RTs, `SubmitAndFlip`, EOP/flip-event wait | `ps4_vk_wsi`: FIFO/MAILBOX→VSYNC, IMMEDIATE→HSYNC, 3 banks × 4 VideoOut slots, timeline semaphores, `flip_pending`/`wait_vblank` | Own VideoOut swapchain | Synchronous |
| Performance risk | High effort to reach parity; direct control | Mesa/RADV overhead on 1.6 GHz Jaguar cores; upstream notes 8 render backend variants unmeasured | Unknown | Irrelevant |
| Licensing | MIT (OpenGNM/PSBC), OpenOrbis GPL-3.0 is build tooling only | MIT (ps4-kit/Mesa); vkd3d LGPL-2.1 | MIT | Ours |
| Main risk | We become GPU-driver authors; slowest path to game visuals | Patch churn/regressions across Mesa updates; WSL2-only build on Windows agents | Immaturity | Not a PS4 renderer |

### 3.3 Recommendation and rationale

* **Build the game renderer on ps4-kit RADV Vulkan (option B).** Vulkan is a
  stable, documented target; RADV is actively maintained and already absorbs GNM
  details; PSBC/OpenGNM then matter only for the fallback backend. The same
  GLSL 450 sources compile to SPIR-V for RADV and feed PSBC for GNM.
* **Keep option A as a first-class backend, not a dead prototype.** It is the
  bring-up canary: if the M1 clear + triangle works through OpenGNM + PSBC
  and VideoOut, then the toolchain, `.sb` shaders, console display mode, and
  packaging are all proven independently of Mesa. It also limits blast radius
  if RADV cannot run a feature we need.
* **Do not start with vkd3d.** Add D3D12 only if a concrete workload (for
  example, ported D3D12 shaders/render code) justifies it. It shares the
  RADV foundation, so adopting it later does not invalidate the abstraction.
* **Track option C quarterly / at milestones.** If `vulkan-ps4` reaches
  multi-sample coverage of a real renderer, it could replace Mesa as the
  Vulkan implementation behind the same `IRenderer` without touching game
  code.
* **Backend selection** is a build-time default plus a runtime flag
  (`--backend software|gnm|vulkan`); the host build always includes the
  software backend and stubs that fail with explicit messages.

---

## 4. API abstraction requirements

`src/render/ps4/renderer.h` is the initial contract. Requirements for any
backend that wants to ship the game:

### 4.1 Canonical conventions (non-negotiable)

| Concern | Contract | Software | RADV Vulkan | GNM direct |
| --- | --- | --- | --- | --- |
| NDC / clip space | Vulkan: x −1 left … +1 right, y −1 **top** … +1 bottom, z 0..1 | native | native | `SetViewport` with **positive** `scale.y = +h/2`, `offset.y = top + h/2` (freegnm samples use negative `scale.y` for GL-style y-up; we must not copy that blindly) |
| Viewport / scissor | pixel rect, top-left origin, clipped to framebuffer | bounding box per primitive | `VkViewport` (positive height) + scissor | viewport command derived from rect |
| UI coordinates | pixels, top-left origin | rect math | push-constant → NDC shader | ortho viewport transform or NDC shader |
| Texture origin | UV (0,0) = top-left texel, v down | direct | texture upload rows top-first; shader UV unchanged | upload rows top-first, account for GNM tiling/`SWIZZLE` when 2D textures land in M2 |
| Winding / culling | CCW front face in NDC-y-down space, cull none for 2D/UI (prototype), gameplay pipeline decides | no cull | `VK_FRONT_FACE_COUNTER_CLOCKWISE`, `CULL_NONE` default prototype | `GNM_CULL_NONE`, `GNM_FACE_CCW` prototype; verify orientation sign on hardware in M1 |
| Colour values | `Color` floats 0..1 are linear *intent*; prototype writes pass-through 8-bit sRGB-encoded values with **no hardware sRGB conversion** (see 6.3) | raw float→u8 rounding | UNORM target, UNORM sampling | M1 uses `R8G8B8A8_SRGB` per validated samples — expected potential gamma delta vs software golden (6.3) |
| Blend | UI: colour `SRC_ALPHA / ONE_MINUS_SRC_ALPHA`, alpha `ONE / ONE_MINUS_SRC_ALPHA` | explicit formula | fixed-function blend state | `GnmBlendControl` in M2 |
| Sampler | nearest + clamp-to-edge for prototype; trilinear + mips for game | explicit | `VkSampler` | GNM `Ssharp` in M2 |
| Alpha channel | 8-bit RGBA throughout prototype; alpha is stored, not ignored | yes | R8G8B8A8_UNORM | A8B8G8R8 scanout path |

### 4.2 Interface requirements

1. **Frame lifecycle:** `begin_frame()` → state (`set_viewport`, `clear`,
   `draw_triangle`, `draw_ui_quad`, later `draw_mesh`) → `end_frame()`
   (submit/present) → `wait_frame(timeout_us)` (pace/retire). No backend may
   block indefinitely inside `end_frame` once real pacing exists; the
   prototype accepts blocking `end_frame` for M1 simplicity and documents it.
2. **Resource handles:** opaque `TextureHandle`/`BufferHandle`/`PipelineHandle`
   IDs owned by the renderer; `create_texture` validates dimensions, format,
   row pitch, and upload alignment; destroy is deferred until the frame using
   the resource has retired. Stubs may return invalid handles only where
   documented (GNM M1 returns invalid for textures; callers must check).
3. **Capabilities:** backend name, shader model, colour-space policy, max
   texture size, vsync control, software-raster flag, readback support. Game
   code branches on capabilities, never on concrete backend type.
4. **Errors:** every init failure fills a caller buffer with a specific
   message; frame failures return `false` and bump `stats().flips_skipped`;
   no silent partial state.
5. **Stats and determinism:** per-frame triangle/UI counters, frames
   presented, flips skipped. The reference scene must produce identical
   pixels for identical inputs on the software backend so it can act as a
   golden test.
6. **Threading model:** API calls are made from the render thread in
   submission order. PS4 strict-priority scheduler (256..767, no timeslicing,
   busy-wait starves peers — ps4-kit README) means the render thread must not
   spin at high priority; use blocking waits (`sceKernelWaitEqueue`, Vulkan
   fences/timeline semaphores) and keep a starvation guard as ps4-kit does.
   The host prototype is single-threaded.
7. **Readback:** software always; GNM returns false until `sceGpa` detiling
   is added (M3+); RADV only on host or via a debug path.
8. **Resize / mode changes:** not in prototype; PS4 stays 1920x1080 output
   (the system scales for 720p TVs), matching ps4-kit WSI and freegnm
   samples.
9. **No backend headers in public API.** `gnm.h`, Vulkan, and OpenOrbis
   types stay inside backend translation units; the public header must
   compile on a plain host C++17 compiler (verified).
10. **Future surface needed before real content** (not in prototype): mesh
    vertex/index buffers, pipeline/pass objects, depth-stencil target,
    render-to-texture, compute, async uploads, uniform buffers/dynamic
    offsets, and a frame graph to drive Vulkan barriers vs GNM cache events.

### 4.3 Mapping summary

| `IRenderer` call | Vulkan (RADV) | GNM direct (OpenGNM) |
| --- | --- | --- |
| `init` | instance/device/queue + `ps4_vk_wsi` headless surface + swapchain (min 3 images) | VideoOut open + 2 tiled RTs registered as VideoOut buffers + command buffer + `.sb` shader loads |
| `create_texture` | staging buffer → `vkCmdCopyBufferToImage` + layout transition | M2: direct-memory alloc + `sceGnmTexCreate2d` + `sceGpa` tiling / texture upload |
| `clear` | `vkCmdBeginRenderPass` with `CLEAR` load op (or `vkCmdClearAttachments`) | embedded fullscreen VS + `clear.frag.sb` + PS user data 0 vec4, `RECTLIST` draw 3 |
| `draw_triangle` | graphics pipeline + push constants + descriptor set (scene UBO, sampler) | M1: `tri_static.*.sb` vertex-pull draw 3; M2: fetch shader + vertex buffer + descriptors |
| `draw_ui_quad` | UI pipeline (alpha blend) + push constants + sampler | M2: `RECTLIST` draw 3, blend control, pixel-space transform, `Ssharp`/`Tsharp` |
| `end_frame` | queue submit (timeline + acquire/release per WSI), `vkQueuePresentKHR` | `sceGnmSubmitAndFlipCommandBuffers(..., VSYNC, arg)` then wait flip queue + `sceGnmSubmitDone()` |
| `wait_frame` | WSI `wait_vblank`/fence/timeline wait or `flip_pending` grace | flip event already consumed in `end_frame`; M3 decouples wait |

---

## 5. Shader strategy

### 5.1 Pipeline

```
GLSL 450 sources (shaders/*.glsl)
   │  glslangValidator -V --quiet -S vert|frag
   ▼
SPIR-V 1.0 (.spv)  ──────────────────────────────► RADV / ps4-kit Vulkan pipelines
   │  opengnm-psbc -s vertex|fragment -f x.spv -o x.sb
   ▼
PS4 GNM shader binary (.sb: GnmShaderFileHeader/GnmVsShader/GnmPsShader) ─► OpenGNM path
```

* One GLSL source of truth per stage; Vulkan and GNM differ only in shader
  I/O bindings (section 5.2), so the small GNM-specific shaders (`clear.frag`,
  `tri_static.*`) are kept separate and tiny rather than forcing #ifdef soup
  into the canonical shaders.
* `scripts/compile_shaders.py` is the deterministic build entry point:
  GLSL→SPIR-V for all 7 shaders using `glslangValidator -V --quiet` (or
  `glslc` fallback), then `.sb` for the 3 GNM shaders with `psbc`.
  `--print-only` prints exact commands; missing PSBC prints a note and skips
  `.sb` generation; `--require-psbc` makes that an error for CI once PSBC is
  provisioned.
* SPIR-V 1.0 output: glslang 16.7.0's `-V` targets Vulkan 1.0 and emitted
  SPIR-V 1.0 (header version word `0x00010000`) for all seven shaders, even
  though the tool supports up to SPIR-V 1.6. That is the baseline PSBC
  consumes via Mesa's NIR; raise the target (`--target-env vulkan1.1` or
  later) only if a future shader needs newer capabilities. RADV accepts the
  current output.
* Shader binaries are build artifacts: generated into ignored `build/`
  directories, never committed. On PS4 they ship in the app package
  (`/app0/...`) and are loaded from `InitDesc::shader_dir`.

### 5.2 Binding conventions

| Resource | Vulkan GLSL | GNM / PSBC GLSL |
| --- | --- | --- |
| Frame constants | `layout(set=0, binding=0) uniform SceneParams { mat4 view_proj; }` | UBO/constant buffer mapped through PS/VS descriptor user-data slot (M2) |
| Texture + sampler | `layout(set=0, binding=1) uniform sampler2D scene_tex;` | combined `Ssharp`/`Tsharp` written as pointer user-data + `SetPsInputUsage` (M2, see freegnm `cube` sample) |
| Vertex colour | `location 0..1` inputs (position, uv) | static vertex-pull `gl_VertexIndex` for M1; fetch shader + vertex buffer for M2 |
| UI rect/colour | `push_constant` block (`viewport_size, origin, size, color`) | M2: constant buffer / inline constants; same math replicated in a GNM UI shader |
| Texture sampling | sampler object (nearest, clamp) | sampler state in `Ssharp` (M2) |

### 5.3 Shader inventory

| File | Stage | Target | Purpose | SPIR-V (this task) |
| --- | --- | --- | --- | --- |
| `shaders/triangle.vert.glsl` | vert | Vulkan/RADV (canonical) | MVP transform, UV passthrough | 1300 B, 325 words |
| `shaders/triangle.frag.glsl` | frag | Vulkan/RADV (canonical) | `texture(scene_tex, uv)` nearest/clamp | 560 B, 140 words |
| `shaders/ui.vert.glsl` | vert | Vulkan/RADV | pixel rect → NDC via push constants, tint | 2112 B, 528 words |
| `shaders/ui.frag.glsl` | frag | Vulkan/RADV | texture × vertex colour, blending in pipeline | 664 B, 166 words |
| `shaders/clear.frag.glsl` | frag | GNM (PSBC) | returns constant-buffer `vec4` clear colour; pairs with `GNM_EMBEDDED_VSH_FULLSCREEN` | 572 B, 143 words |
| `shaders/tri_static.vert.glsl` | vert | GNM (PSBC) | 3 hard-coded NDC vertices + colour from `gl_VertexIndex` | 1336 B, 334 words |
| `shaders/tri_static.frag.glsl` | frag | GNM (PSBC) | interpolated vertex colour | 416 B, 104 words |

### 5.4 Shader compile evidence

`glslang 16.7.0` (`glslang.exe -V --quiet -S <stage>`), all exit 0, all output
starts with SPIR-V magic `0x07230203`:

| Shader | Bytes | Words | SHA-256 |
| --- | --- | --- | --- |
| `clear.frag.spv` | 572 | 143 | `54544ae3cf09f51a44ab7c18bc8e4298684d947b7acaf2a81c0915bebbdf9590` |
| `tri_static.frag.spv` | 416 | 104 | `a93cde18438faec65bcd61bf70230a52f5a1b4ab8307de4ce42833daa03a6ae5` |
| `tri_static.vert.spv` | 1336 | 334 | `c3f2e0c7b318aa394cac12a88d7abf0ceb7b4ee3b383998bdf52328afb8d8e49` |
| `triangle.frag.spv` | 560 | 140 | `0fb59326bcbf91354182ec4b37ccb524df446e4e085a1e19a657486a68abedc8` |
| `triangle.vert.spv` | 1300 | 325 | `fdc9444116e9220464683f0316aba38da9047085206ae6e4afd9a7cce1d3ac8a` |
| `ui.frag.spv` | 664 | 166 | `a23cecc3e64a509971e4c1137424bce1f744954c80298f8332c2fa3e511eaa66` |
| `ui.vert.spv` | 2112 | 528 | `6d0fcad34e2079d8e96022244069a23d9b8a24adf579434ba14c152d3a7c82cf` |

PSBC `.sb` generation: **[BLOCKER]** not run (no PSBC build). Untested
question for M1: whether `clear.frag.glsl`'s `layout(binding = 0)` uniform
compiles cleanly through PSBC into a PS user-data CB at slot 0 (freegnm uses
the same GLSL pattern with `psbc`, so it should). The SPIR-V 1.0 output
removes the expected SPIR-V-version risk.

---

## 6. Texture formats, render targets, and colour

### 6.1 Format mapping

| `Format` | Vulkan (RADV) | GNM (OpenGNM name) | Notes |
| --- | --- | --- | --- |
| `RGBA8Unorm` | `VK_FORMAT_R8G8B8A8_UNORM` | `GNM_FMT_R8G8B8A8_UNORM` | prototype texture + swapchain format (ps4-kit offers R8G8B8A8 and B8G8R8A8 UNORM) |
| `RGBA8Srgb` | `VK_FORMAT_R8G8B8A8_SRGB` | `GNM_FMT_R8G8B8A8_SRGB` | sRGB colour textures / optional RT (M1 uses SRGB RT per samples) |
| `BGRA8Unorm` | `VK_FORMAT_B8G8R8A8_UNORM` | `GNM_FMT_B8G8R8A8_UNORM` | presentable alternative on Vulkan; memory layout of A8R8G8B8 scanout |
| `BGRA8Srgb` | `VK_FORMAT_B8G8R8A8_SRGB` | `GNM_FMT_B8G8R8A8_SRGB` | |
| `BC1Rgba` | `VK_FORMAT_BC1_RGBA_UNORM_BLOCK` | `GNM_FMT_BC1_UNORM` / `_SRGB` | opaque/diffuse compression; upload block rows |
| `BC3Rgba` | `VK_FORMAT_BC3_UNORM_BLOCK` | `GNM_FMT_BC3_UNORM` | alpha-capable |
| `BC7Rgba` | `VK_FORMAT_BC7_UNORM_BLOCK` | `GNM_FMT_BC7_UNORM` / `_SRGB` | high-quality albedo; verify block layout/tiling on GNM |
| `RGBA16Float` | `VK_FORMAT_R16G16B16A16_SFLOAT` | `GNM_FMT_R16G16B16A16_FLOAT` | HDR intermediate target |
| `D24S8` | `VK_FORMAT_D24_UNORM_S8_UINT` | depth-stencil target via `sceGnmDepthRenderTarget` | depth path M3+ |

Software backend supports only `RGBA8Unorm`/`RGBA8Srgb` (stores 8-bit RGBA)
and returns an invalid handle for the rest. GNM M1 `create_texture` returns
an invalid handle by design; M2 adds 2D textures. The enum values are ours;
the table is the contract every backend implements.

### 6.2 Render targets and layout

* **GNM direct (M1):** two 1920x1080 tiled colour targets
  (`sceGpaFindOptimalSurface` with `GPA_SURFACE_COLORDISPLAY`, 32 bpp 1
  sample → `sceGnmRtCreateColorTarget` with
  `GNM_FMT_R8G8B8A8_SRGB` and returned tilemode), allocated from direct
  memory (`GNM_DIRECT_MEMORY_TYPE_WC_GARLIC`), registered as tiled VideoOut
  buffers (`A8B8G8R8_SRGB`, `TILING_MODE_TILE`, 16:9, pitch from
  `sceGnmRtGetPitch`). This is the sequence the freegnm examples use on
  hardware. Double buffering (2) is enough for M1 with a synchronous flip
  wait; M3 raises to 3 for overlap.
* **RADV (ps4-kit WSI):** the swapchain owns **linear** host-visible images
  (2 MiB aligned, pitch from subresource layout) and the WSI registers them
  in VideoOut (3 banks × 4 slots 0–11; slots 12–15 reserved for app overlay).
  sRGB presentation uses `VK_KHR_swapchain_mutable_format` + sRGB image views
  of the UNORM swapchain image, not a separate sRGB swapchain format.
  Offscreen textures live in RADV-managed memory; uploads via staging.
* **Uploads:** row-major top-first RGBA8 for the prototype; top-first origin
  is the contract, and GNM tiling/swizzle is handled inside the backend (not
  by callers). Compressed textures arrive as pre-blocked rows in M4+.

### 6.3 Colour space policy and M1 caveat

The prototype contract treats `Color` as floats 0..1 and writes them
directly to 8-bit UNORM storage (no hardware encode/decode), so the software
golden image is "what you specify is what you get". The GNM samples use
`GNM_FMT_R8G8B8A8_SRGB` targets scanned out as `A8B8G8R8_SRGB`; depending on
hardware behaviour this may perform an sRGB encode on RT writes or decode on
scanout, producing a visible delta from the software frame even when every
command is correct. **M1 must therefore be judged first on "correct clear
colour + triangle in the right place/orientation", not exact byte equality
with the software hash.** [HYPOTHESIS: on M1 hardware bring-up we compare
both `GNM_FMT_R8G8B8A8_SRGB` and `GNM_FMT_R8G8B8A8_UNORM` targets with
`A8B8G8R8` scanout to see which matches the pass-through golden.]

Long-term colour policy (M4): assets stored sRGB, colour textures sampled
through sRGB views, lighting in linear space, tone-map, then write to an
sRGB-encoded target or apply an explicit encode; UI textures sampled with
straight alpha in the same target space. That policy is identical for RADV
and GNM and is a shader/render-graph concern, not an API difference.

---

## 7. Frame pacing, presentation, and threading

### 7.1 GNM direct (M1 as implemented, M3 target)

```
frame N:  clear + draws into RT[N % 2]
          sceGnmSubmitAndFlipCommandBuffers(1, &dcb, &size, nullptr, nullptr,
              vo_handle, buf_idx, GNM_VIDEO_OUT_FLIP_VSYNC (1), flip_arg)
          wait flip event on equeue (sceKernelWaitEqueue)   // M1 blocks here
          sceGnmSubmitDone()
```

* VideoOut opened on `ORBIS_VIDEO_OUT_BUS_MAIN`, flip rate set to 0 (60 Hz),
  flip events delivered to an `OrbisKernelEqueue`.
* Alternative validated sample path: `sceGnmSubmitCommandBuffers` + EOP label
  (`sceGnmDrawCmdEventWriteEop` / cache flush TS) + `sceVideoOutSubmitFlip` +
  wait + `sceGnmSubmitDone`. Our M1 uses the submit-and-flip export because
  it is a single call; if that proves flaky on hardware, switch to the
  split path (freegnm `displayctx.c` style).
* M3 goal: do not block the CPU for a full frame. Keep 3 targets, submit
  frame N, wait for frame N−1's flip (or timeout), process input in between.
  Pacing target 60 Hz, frame budget 16.6 ms; typical UE5-class target on
  base PS4 is 30 Hz (33.3 ms), which we support via `SetFlipRate(..., 1)` or
  skipping presentation.
* Queue starvation rule: never busy-wait in the render thread; the PS4
  scheduler has no timeslicing and a spinning high-priority thread starves
  video/audio threads. Use equeue/fences with timeouts.

### 7.2 RADV / ps4-kit WSI

* `VK_EXT_headless_surface` + `VK_KHR_swapchain` over VideoOut; FIFO and
  MAILBOX map to VSYNC flips, IMMEDIATE to HSYNC flips; `set_force_vsync()`
  forces VSYNC. MAILBOX is only a CPU-side newest-frame slot because flips
  can't be cancelled once queued (per ps4-kit WSI notes).
* Timeline semaphores are the only working binary-free sync path (binary
  semaphores were dropped because they could lose the device); one in-order
  queue. Use `flip_pending(grace_us)`, `wait_vblank(timeout_us)`,
  `vblank_rate()`, `flip_info()`, `PresentStats` for pacing diagnostics.
* Swapchain: min 3 images for triple buffering; every image is a VideoOut
  buffer; pools of 3 banks × 4 slots retire after later flips. Never hold an
  acquired image across a blocking wait longer than the pacing budget.
* 1920x1080 render resolution regardless of TV mode; system scales for 720p.

### 7.3 Host software

Synchronous; `end_frame()` increments counters, `readback_rgba8` copies the
full RGBA8 buffer. `wait_frame` is a no-op success.

---

## 8. PS4 compile flags and toolchains

Two supported build paths. Both are Linux/WSL2-hosted; this Windows agent
cannot run either ([BLOCKER] no WSL2 distro, no OpenOrbis sysroot, no PSBC).

### 8.1 ps4-kit / RADV path (for the Vulkan renderer)

From `ps4-kit/toolchain/ps4-kit-toolchain.cmake` and `ps4-kit/ps4-kit.cmake`
(commit `a591304`):

* Host prerequisites: Linux or WSL2, clang/lld/llvm **21**, CMake, Ninja,
  `glslangValidator`; OpenOrbis checkout at `/opt/pacbrew/ps4/openorbis`
  (override `OPENORBIS`); `~/ps4kit-build/sysroot` built by
  `toolchain/prepare-sysroot.sh` and `toolchain/build-libcxx.sh`; then
  `gpu/build-mesa.sh` and `gpu/build-vkd3d.sh`.
* C flags: `-target x86_64-pc-freebsd12-elf -D_GNU_SOURCE -D__PS4__
  -D__OPENORBIS__ -D__ORBIS__ -DPS4 -D__BSD_VISIBLE -D_BSD_SOURCE -fPIC
  -funwind-tables -march=btver2 -isysroot ${OPENORBIS} -isystem
  ${PS4_SYSROOT}/libc-overlay -isystem ${OPENORBIS}/include`.
* C++ adds `-nostdinc++ -isystem ${PS4_SYSROOT}/include/c++/v1`; link
  `${PS4_SYSROOT}/lib/libc++.a ${PS4_SYSROOT}/lib/libc++abi.a
  ${OPENORBIS}/lib/libunwind.a` with sysroot `toolchain/ps4-link.x`.
* CMake: `-DCMAKE_TOOLCHAIN_FILE=~/ps4-kit/toolchain/ps4-kit-toolchain.cmake`;
  `include(~/ps4-kit/ps4-kit.cmake)`, `ps4_kit_link_mesa(app)`,
  optionally `ps4_kit_link_vkd3d(app)` (D3D12), then `ps4_kit_app(app)`
  (runtime objects, linker wraps, `eboot.bin`). `ps4kit::vk_get_instance_proc_addr()`
  resolves Vulkan entry points; link with `-lSceGnmDriver -lSceVideoOut -lkernel`
  as the samples do (the kit wraps the rest).
* Runtime pitfalls from upstream README (design constraints for us): weak
  undefined symbols break the eboot; stdio must go through the kit's thread-safe
  wrappers; strict-priority scheduler 256..767 needs the starvation guard;
  render backend selection patch 0036 can be disabled with
  `RADV_PS4_RASTER=0` for A/B testing.
* Shaders: `glslangValidator -V --quiet --vn <var> -o <out.h> file.glsl` in
  the kit samples (embed) or ship `.spv` and load at runtime. Our
  `compile_shaders.py` emits `.spv`; embedding via `--vn` is an M3 packaging
  choice.

### 8.2 OpenOrbis direct path (GNM M1)

From `freegnm-examples/triangle/Makefile`:

* Host: Linux (or WSL2) with OpenOrbis at `$OO_PS4_TOOLCHAIN`; build OpenGNM
  with `-DOPENGNM_PLATFORM=orbis` (clang `--target=x86_64-ps4-elf`) to get
  `libopengnm.a` and `include/`; build `opengnm-psbc` (`psbc`), then compile
  shaders to `.sb`.
* Compile: `clang --target=x86_64-ps4-elf -fPIC -c -isysroot
  $OO_PS4_TOOLCHAIN -isystem $OO_PS4_TOOLCHAIN/include -std=c11 -O2
  -DUSE_OPENGNM -I$OPENGNM/include -I$FREEGNM ...` (for our C++ sources
  replace `-std=c11` with `-std=c++17`; OpenOrbis does not ship libc++ by
  default, so either add ps4-kit's libc++ or keep the GNM backend C++ subset
  free of exceptions/RTTI and link `-lc++ -lc++abi` if available).
* Link: `ld.lld -m elf_x86_64 -pie --script $OO_PS4_TOOLCHAIN/link.x
  --eh-frame-hdr -L$OO_PS4_TOOLCHAIN/lib -o eboot.elf <objs> crt1.o -lc
  -lkernel -lSceGnmDriver -lSceVideoOut libopengnm.a`.
* Package: `create-fself` → `eboot.bin`, `create-gp4` with `sce_sys` and
  assets, `PkgTool.Core` → `.pkg` or FTP staging, same as the sample
  `Makefile`.
* Verified on this host: `clang --target=x86_64-ps4-elf -c` accepts a trivial
  C file (exit 0), so the compiler front end supports the target; nothing
  more was linkable here.

### 8.3 Host prototype build (verified)

```powershell
# Direct (mingw64 g++ 14.2.0)
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -o out/dg_ps4_render_proto.exe `
  src/render/ps4/host_main.cpp src/render/ps4/sw_renderer.cpp `
  src/render/ps4/gnm_backend.cpp src/render/ps4/vulkan_backend.cpp
./out/dg_ps4_render_proto.exe --out out

# CMake/Ninja (verified)
cmake -S src/render/ps4 -B build/render_proto -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/render_proto

# GNM backend syntax check against OpenGNM headers (verified on host)
clang++ -std=c++17 -fsyntax-only -DDG_PS4_GNM=1 -I <opengnm>/include `
  -I src/render/ps4 src/render/ps4/gnm_backend.cpp
```

### 8.4 s06 verified PS4 cross-build (GNM backend + `dg_ps4_firstlight`)

Unlike the c06 research notes above, `s06` executed the full OpenGNM Orbis
build, PS4-target compilation of the backend and driver, ELF linking and
`create-fself` packaging on the Windows host using LLVM/clang 20.1.8
(`--target=x86_64-pc-freebsd12-elf`), OpenOrbis PS4 Toolchain v0.5.4 and
OpenGNM @ `4b295ca54c82c83acf308d1c646a2dfa9ae57350`. No PS4 console was
available, so the ELF was not executed.

* OpenGNM Orbis library: 27 C sources from `opengnm/Makefile` compiled with
  `-DOPENGNM_ORBIS` and archived into `libopengnm.a` (441,330 B, SHA-256
  `aa10553906212523455af9ba6e71298b171080e96167e995e0d3ee09e4cd51e0`).
* Backend/driver objects compiled with clang++ (`-std=c++17 -O2 -fPIC
  -funwind-tables -D_DEFAULT_SOURCE=1 -D__ORBIS__=1 -DDG_PS4_GNM=1`):
  `ps4_gnm_backend.cpp` (39,696 B), `ps4_gnm_device_ps4.cpp` (47,440 B),
  `gnm_videoout_ps4.cpp` (5,336 B), `ps4_vulkan_hooks.cpp` (1,000 B),
  `ps4_firstlight_main.cpp` (7,832 B), plus `renderer.cpp`, `image_io.cpp`,
  `null_backend.cpp`, `software_backend.cpp`.
* Link: `ld.lld ... -m elf_x86_64 -pie --script link.x --eh-frame-hdr -lc
  -lkernel -lSceGnmDriver -lSceVideoOut -lc++ -lopengnm crt1.o` produced
  `dg_ps4_firstlight.elf` (2,005,616 B, SHA-256
  `118d24fd65bde2f289ee1deb356a5c25988b6d3eb4b46a496233e05afbcb936b`;
  `DT_NEEDED`: `libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`).
  `create-fself` produced `dg_ps4_firstlight.oelf` (2,085,584 B) and
  `eboot.bin` (1,429,040 B, SHA-256
  `800d833586bb053c3e055921a7cc5a0221c1fe19bd9075ae980de9536fffa7ce`,
  magic `4f 15 3d 1d`).
* CMake path: `-DDG_TARGET_PS4=ON` with `-DDG_OPENGNM_INCLUDE_DIR`,
  `-DDG_OPENORBIS_INCLUDE_DIR`, `-DDG_OPENGNM_LIBRARY` selects the real
  sources in `src/render/CMakeLists.txt` and builds `dg_render` +
  `dg_ps4_firstlight`. Verified end-to-end with Ninja using
  `-DCMAKE_SYSTEM_NAME=Generic` + `-nostdlib -fuse-ld=lld` flags (ELF 2,005,920
  B, SHA-256 `d57d0091b5687c4475f4e783adc2685323e8ad4ddd2710721dd3a5bf70617b24`).
* Shaders: all 9 GLSL sources compile to SPIR-V with glslang 16.7.0.
  `compile_shaders.py` now includes `dg_2d.vert/frag` and appends PSBC `-4`
  (PS4 base, default) or `-n` (Neo) because PSBC defaults to PS5/GFX10.3.
  `.sb` generation is still pending (no `psbc` binary built locally).

Exact commands, SHA-256 values, the full `sce*` API split (37 resolved inside
`libopengnm.a`, 14 direct firmware imports from our device objects, 21 more
pulled in from OpenGNM members) and the pending hardware run checklist are in
`src/render/ps4/README.md` and `reports/tasks/s06.md`.

---

## 9. Prototype plan and status

### 9.1 Target scene (M0 golden, implemented)

* 1920x1080 RGBA8; clear `(0.07, 0.06, 0.12, 1.0)` → bytes `(18,15,31,255)`.
* Procedural 256×256 scene texture: `R = x/255`, `G = y/255`,
  `B = 255` for odd `(x/32 + y/32)` checker else `40`, `A = 255`; nearest,
  clamp-to-edge; no game assets.
* Triangle in canonical Vulkan NDC (y down), `w = 1`: `(0,−0.60)` uv
  `(0.5,0)`, `(−0.65,0.55)` uv `(0,1)`, `(0.65,0.55)` uv `(1,1)`.
* UI quad: pixel rect `(64,64,384,96)`, solid white 16×16 texture, tint
  `(1.0,0.78,0.16,0.75)`, alpha blend `SRC_ALPHA/ONE_MINUS_SRC_ALPHA` for
  colour and `ONE/ONE_MINUS_SRC_ALPHA` for alpha.
* Output: `out/frame_<N>.ppm` + stdout stats + FNV-1a 64 hash of the RGBA8
  framebuffer. Probes: corner, UI centre `(196,153,38,255)`, triangle
  centre `(128,133,40,255)`, triangle second probe `(33,232,40,255)`, empty
  bottom-right, gaps around the UI rect, stats counters.

### 9.2 Prototype files and status

| Path (under `src/render/ps4/`) | Role | Status |
| --- | --- | --- |
| `renderer.h` | `IRenderer`, enums, conventions | compiled on host (g++ 14.2); included in clang 20 syntax check |
| `sw_renderer.cpp` | host software rasterizer | compiled + 10/10 assertions, hash `0x945eafb44e6ba8ad` |
| `host_main.cpp` | demo driver, probes, PPM, hash | compiled + run at 1920×1080 (3 frames ×10 checks) and 640×360 (7 checks) |
| `gnm_backend.cpp` | PS4 GNM backend (M1) + host stub | host stub compiled + returns explicit failure; `DG_PS4_GNM` path syntax-checked vs OpenGNM headers (0 errors); **not linked/run** |
| `gnm_videoout_ps4.h/.cpp` | VideoOut open/tiled buffer register/flip queue wait | **not compiled** (needs OpenOrbis sysroot) |
| `vulkan_backend.cpp` | RADV Vulkan backend slot | placeholder; init fails with "milestone M3" message |
| `shaders/*.glsl` (7 files) | GLSL 450 shaders | all 7 compiled to SPIR-V with glslang 16.7.0 |
| `scripts/compile_shaders.py` | GLSL→SPIR-V→PSBC build | tested with glslang (7 `.spv`); PSBC step printed/skipped (no PSBC) |
| `CMakeLists.txt`, `README.md` | build + instructions | CMake/Ninja host build verified |

The c06 prototype target remains isolated and still builds/runs PASS (10
checks, hash `0x945eafb44e6ba8ad`). The production PS4 backend delivered by
`s06` is a separate set of files compiled into `dg_render` (see 9.4).

### 9.4 s06 PS4 GNM backend files and status

| Path | Role | Status (`s06`) |
| --- | --- | --- |
| `src/render/ps4/ps4_gnm_device.h` | host-compilable `Ps4GnmDevice` boundary, config/draw/upload structs, pure helpers | compiled + unit-tested on host (GCC 14.2, Clang 20.1); compiled for PS4 target |
| `src/render/ps4/ps4_gnm_backend.h/.cpp` | `Ps4GnmBackend : RenderBackend` (all 17 methods), `createPs4GnmBackendWithDevice`, PS4 `createPs4GcmBackend` | 408 host checks pass; compiled for PS4 target; linked into ELF |
| `src/render/ps4/ps4_gnm_device_ps4.h/.cpp` | real OpenGNM/OpenOrbis device (VideoOut, tiled RTs, clear, fetch shader, 2D pipeline, textures, blend/sampler) + nullptr host stub | host stub tested; PS4 target compiled (47,440 B object) + linked; **not run on console** |
| `src/render/ps4/gnm_videoout_ps4.cpp` | VideoOut open/tiled registration/flip-event wait | PS4 target compiled (5,336 B) + linked |
| `src/render/ps4/ps4_firstlight_main.cpp` | `dg_ps4_firstlight`: clear + RGB triangle frames via `Renderer(Ps4Gcm)` | PS4 target compiled (7,832 B) + linked; ELF 2,005,616 B; `eboot.bin` packaged; **not run** |
| `src/render/ps4/shaders/dg_2d.vert.glsl`, `dg_2d.frag.glsl` | GNM 2D shader pair (3 vertex buffers, sampler at PS user data 0) | SPIR-V verified (`dg_2d.vert` 952 B, `dg_2d.frag` 692 B); `.sb` pending PSBC |
| `src/render/ps4/scripts/compile_shaders.py` | adds `dg_2d.*` + `--ps4-target base\|neo` (`-4`/`-n`) | `--print-only` verified (5 PSBC commands with `-4`); `.sb` pending |
| `src/render/CMakeLists.txt` | host/PS4 source selection + options + `dg_ps4_firstlight` target | host build + tests verified; PS4 CMake build verified with `CMAKE_SYSTEM_NAME=Generic` |
| `tests/render/test_ps4_gnm_backend.cpp` | 408-check fake-device test suite, CTest `ps4_gnm_backend_host` | PASS with GCC 14.2 and Clang 20.1 |

### 9.3 Milestones

| Milestone | Scope | Exit criteria | Blockers |
| --- | --- | --- | --- |
| **M0 (done)** Host reference | `IRenderer`, software clear + textured triangle + alpha UI quad, probes, PPM, hash, shader script, GNM compile check | Host build clean, 10/10 probes, hash recorded; all 7 shaders → SPIR-V | none |
| **M1** PS4 first light (GNM direct) | Build OpenOrbis + OpenGNM (`orbis`) + PSBC; emit `.sb`; compile `gnm_backend.cpp` + `gnm_videoout_ps4.cpp` + minimal `main`; package; run on PS4 | 1920x1080 screen shows clear colour + static triangle, orientation per canonical convention, clean exit; capture photo/screenshot | needs WSL2/Linux, OpenOrbis, PSBC, PS4 console (all missing on this agent) |
| **M2** GNM textured triangle + UI quad | Fetch shader + vertex buffer or descriptor path, 2D texture upload (`sceGnmTexCreate2d` + tiling), `Ssharp`/`Tsharp`, `GnmBlendControl`, pixel-space UI shader, sampler state | GNM frame matches software golden layout/pixels modulo documented sRGB delta; optional readback via `sceGpa` detiling | M1 |
| **M3** RADV Vulkan backend | Build ps4-kit (clang 21, libc++ 21, Mesa 26.0.8 + 37 patches) on Linux/WSL2; implement `VulkanRenderer` over `ps4_vk_wsi` using the canonical SPIR-V; swapchain min 3 images; clear + textured triangle + UI pipelines | Same scene through `--backend vulkan` on a real PS4, 60 Hz pacing (`PresentStats`), matches golden within tolerance | Linux build host + PS4; disk/time for Mesa build |
| **M4** Renderer foundations | Depth-stencil, render graph/passes, mesh buffers, BC1/BC3/BC7 textures, mip chains/samplers, sRGB/linear pipeline, triple-buffer overlap and non-blocking `end_frame` | 3D test scene with depth + compressed textures at stable frame rate on RADV; GNM parity for clear/triangle/UI | M3; asset format decisions (IoStore/UE5 extraction owned by other tasks) |
| **M5** Engine integration | Feed extracted game content through `IRenderer`, GPU profiling, vkd3d only if needed, PS4 optimization (Jaguar SIMD/thread budget) | Real game scene rendered on PS4 | M4 + asset pipeline |

**s06 progress (2026-12-29):** the M1 toolchain/compile/link prerequisites are
verified on the Windows host (OpenGNM Orbis library, PS4-target compile of the
backend/device/VideoOut/driver, ELF link + `create-fself`, CMake selection).
The M2 shared backend logic (texture create/update/destroy, pipeline state
mapping, CPU NDC transform + 32-byte vertex packing, blend/sampler mapping,
resize, stats) is implemented and host-tested through a fake device; the real
device implements clear, texture upload and the 2D textured/tinted triangle
draw. Remaining for the M1/M2 exit criteria: generate PSBC `.sb` shader
binaries, stage them under `/app0/assets/shaders`, and run the packaged ELF on
a PS4 console for visual/hardware confirmation.

---

## 10. First PS4 frame: precise scope (M1)

**Definition of done for "first PS4 frame":** a packaged PS4 homebrew
executable, built from this repo with OpenOrbis + OpenGNM + PSBC, opens
VideoOut at 1920x1080, clears a tiled render target to
`(0.07, 0.06, 0.12, 1.0)`, draws the 3-vertex static triangle from
`tri_static.vert.sb`/`tri_static.frag.sb` (top vertex at NDC `(0, -0.6)`,
base at y `+0.55`, spanning roughly x `-0.65..+0.65`), presents it via
vsync flip for 60 frames or until a pad/button/time exit, and a human
confirms the image on a TV or a capture card (the clear is dark blue-violet;
the triangle interpolates red/orange/yellow-ish from vertex colours
`(1,0.1,0.2)`, `(1,0.5,0.2)`, `(1,0.9,0.2)`).

**What is already written for M1:**

* `gnm_backend.cpp` `DG_PS4_GNM` path: VideoOut open + flip queue
  (`gnm_videoout_ps4.cpp`), `GPA_SURFACE_COLORDISPLAY` optimal surface, two
  `sceGnmRtCreateColorTarget` tiled `R8G8B8A8_SRGB` targets, direct-memory
  alloc, VideoOut tiled registration, command buffer alloc/init/reset,
  `.sb` loading via `sceGnmShaderBinaryGetMetadata` + stage/code copies +
  register address fixups, embedded fullscreen VS + clear PS with PS user
  data 0 constant buffer, static triangle draw (`SetVsShader`/`SetPsShader`/
  `SetPsInputUsage`/`PRIMITIVE_SETUP`/viewport/`DrawIndexAuto(3)`),
  `sceGnmSubmitAndFlipCommandBuffers` + flip wait + `sceGnmSubmitDone`.
* `shaders/clear.frag.glsl`, `shaders/tri_static.vert.glsl`,
  `shaders/tri_static.frag.glsl` compiled to SPIR-V; `compile_shaders.py`
  emits the PSBC commands.
* Host stub exercising the factory/init failure path (`--backend gnm`).

**s06 update (RenderBackend + first-light driver):** the production path is
now `dg::render::Renderer` (`BackendKind::Ps4Gcm`) -> `Ps4GnmBackend` ->
`Ps4GnmDevice` (OpenGNM + OpenOrbis), exercised by the `dg_ps4_firstlight`
executable (`src/render/ps4/ps4_firstlight_main.cpp`). It clears to
`(16,32,64,255)` and draws one RGBA-coloured textured triangle per frame for
two 1920x1080 frames by default, printing
`first-light: RESULT PASS`; exit codes 0/1/2/3 are success/usage/init/frame
failure. `clear.frag.sb`, `dg_2d.vert.sb` and `dg_2d.frag.sb` are expected
under `$DG_PS4_SHADER_DIR` (default `/app0/assets/shaders`). Both this driver
and the c06 `gnm_backend.cpp` remain available; the c06 prototype is isolated
and still runs on the host software backend.

**What is explicitly NOT yet proven for M1 (c06 list, status updated by
s06):**

1. **Partly resolved (s06):** the OpenGNM `orbis` library was built and the
   backend/device linked against it. Still pending: build PSBC and emit
   `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` (and `tri_static.*.sb`
   for the c06 path), and confirm `sceGnmShaderBinaryGetMetadata` accepts
   them.
2. **Resolved (s06):** `ps4_gnm_backend.cpp`, `ps4_gnm_device_ps4.cpp`,
   `gnm_videoout_ps4.cpp` and `ps4_firstlight_main.cpp` compile for PS4 with
   clang 20.1.8 against OpenOrbis v0.5.4 headers and OpenGNM headers. (The
   c06 `gnm_backend.cpp` was not rebuilt for PS4 in s06.)
3. **Resolved (s06):** linked with `crt1.o`, `-lc++`, OpenOrbis `link.x` and
   `libopengnm.a`; `create-fself` produced `eboot.bin`. Runtime entry/thread
   setup is still unexecuted on hardware.
4. Runtime API checks (pending hardware): `sceGnmSubmitAndFlipCommandBuffers`
   flip argument conventions, `sceGnmSubmitDone` after a flip wait, whether
   `clear.frag.sb` expects the CB at PS user data slot 0 (freegnm precedent),
   whether the 2D shaders' fetch-shader/user-data layout matches PSBC output,
   and whether `sceGnmDrawCmdSetRenderTarget` + viewport needs an explicit
   initial hardware state beyond `sceGnmDrawCmdInitDefaultHardwareState`.
5. Colour (pending hardware): confirm whether `R8G8B8A8_SRGB` +
   `A8B8G8R8_SRGB` shifts values; if so evaluate `R8G8B8A8_UNORM` target (6.3).
6. **Partly resolved (s06):** `create-fself` packaging is verified; staging
   the `.sb` files under `/app0/assets/shaders` with `create-gp4`/FTP and
   running `dg_ps4_firstlight` on a PS4 with capture confirmation is pending.

**Why hardware proof is still scoped rather than proven:** this Windows agent
has no PS4 console/emulator and no built PSBC. Everything that could be
verified without a console or PSBC is verified: host tests (408 + 468 checks),
SPIR-V compilation of all 9 shaders, OpenGNM Orbis library build, PS4-target
compilation, ELF link, `create-fself`, and the CMake PS4 source-selection
build. The remaining steps need a PSBC build (Linux/CI) and a console-attached
run.

---

## 11. Risks and open questions

| Risk / question | Impact | Mitigation / next probe |
| --- | --- | --- |
| ps4-kit/Mesa patch churn (37 patches, active repo) | Build breaks or rendering regressions when updating | Pin commit `a591304`; keep per-patch inventory; test `RADV_PS4_RASTER=0` A/B; independent GNM fallback remains |
| RADV performance on 1.6 GHz Jaguar (draw-call / barrier overhead) | Frame misses 33 ms budget | Benchmark early (M4); use dynamic state, bindless where available, minimize render passes; M1/M2 gives a baseline |
| OpenGNM host tests not fully green (4 failing suites) | Generic backend less trustworthy for host validation of GNM logic | Use host only for API/type checks and PM4 unit tests; rely on hardware tests for correctness; report upstream |
| PSBC build/toolchain friction (vendored Mesa, mako, GNU make) | M1/M2 shader pipeline blocked | Build on Linux/WSL2; PSBC CLI is simple; `compile_shaders.py` now passes PS4 target `-4`/`-n` (default PSBC is PS5/GFX10.3); fallback: ask a Linux peer / CI runner |
| sRGB RT vs pass-through golden mismatch | M1 golden comparison false negative | Judge layout first; compare UNORM vs SRGB targets (6.3) |
| Viewport Y sign on GNM | Upside-down triangle | Parameterize `scale.y` sign; verify on first hardware run |
| No PS4 hardware on Windows agents | M1–M3 cannot complete on agent-23 alone | Hand off to a Linux/CI runner or a console-attached agent; `s06` already verified PS4-target compile/link + `create-fself`, leaving PSBC `.sb` generation and a console run |
| Hand-rolled GNM pipeline breadth | If RADV fails, GNM path needs much more work (textures, depth, meshes) | Keep GNM scope to first-light + simple 2D fallback until RADV is proven; only then decide how far to grow GNM |
| vkd3d LGPL-2.1 if adopted | Licence obligations / static linking review | Only add on a concrete D3D12 workload; legal review before shipping |
| UE5 asset formats (IoStore, Oodle, material graphs) | Renderer cannot show game content until assets are decoded | Out of scope for c06; renderer API accepts RGBA8/BCn textures and mesh buffers from the asset pipeline tasks |

---

## 12. Licensing

| Component | Licence | How we use it |
| --- | --- | --- |
| OpenOrbis toolchain | GPL-3.0 (LLVM binaries Apache-2.0 with LLVM exception) | Build tooling only; not linked into our runtime beyond the standard PS4 CRT/libs it provides |
| ps4-kit | MIT; Mesa patches MIT; dlmalloc notice | ps4-kit toolchain file/runtime + Mesa RADV static libs in M3 |
| Mesa (RADV) | MIT | Vulkan driver compiled by ps4-kit |
| vkd3d | LGPL-2.1 | Optional D3D12 layer; static linking needs compliance review |
| OpenGNM | MIT | Clean-room GNM library linked in the GNM backend |
| opengnm-psbc | MIT (includes Mesa contributors' code) | Shader compiler build tool (host), not shipped |
| freegnm-examples | MIT | Reference recipes; no files copied into this repo (our shaders/backend are written from the documented API usage) |
| vulkan-ps4 | MIT | Watch item; not used |
| Our prototype/docs | Original clean-room work for this repo | Procedural content only, no game assets |

---

## 13. References

* ps4-kit: <https://github.com/iHaiDeeZ/ps4-kit> @ `a59130492a134443ba7ce747e56968127fe11142` — `README.md`, `toolchain/ps4-kit-toolchain.cmake`, `ps4-kit.cmake`, `gpu/ps4_vk_wsi.h`, `docs/merge-notes/wsi.md`, `samples/kit-test/bench_gpu.cpp`.
* OpenGNM: <https://github.com/PS4-OpenGNM/opengnm> @ `4b295ca54c82c83acf308d1c646a2dfa9ae57350` — `include/gnm*.h`, `src/*.c`, `tests/`.
* opengnm-psbc: <https://github.com/PS4-OpenGNM/opengnm-psbc> @ `28697f007862427ebec54388ec972ce6e3545912` — `README.md`, `Makefile`.
* freegnm-examples: <https://github.com/PS4-OpenGNM/freegnm-examples> @ `ffd055563e5b849ebef1b276ba29e730199670f8` — `shared/src/displayctx.c`, `shared/src/misc.c`, `triangle/src/main.c`, `triangle/Makefile`, `cube/src/main.c`.
* OpenOrbis: <https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain> @ `0a1aaf9dd4a92695538bdeb09fb056d06dd11725` — `README.md`, `include/orbis/GnmDriver.h`, `include/orbis/VideoOut.h`, `include/orbis/libkernel.h`.
* vulkan-ps4: <https://github.com/PS4-OpenGNM/vulkan-ps4> @ `f4d940b723771b3fe637e8ac0704bb5d6ab19622` — `README.md`, `tests/test_triangle_ps4.c`.
* Khronos glslang 16.7.0 Windows release (shader compile evidence).
* Repository files: `src/render/ps4/README.md`, `src/render/ps4/renderer.h`, `reports/tasks/c06.md`.
