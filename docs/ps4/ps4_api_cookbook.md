# PS4 / OpenGNM API Cookbook (wave 5, task p80)

Status: **compile-checked cookbook; all runtime behaviour is console-PENDING**.
Every snippet under `tools/ps4/cookbook/` compiles to an x86-64 PS4-ELF object
with the pinned headers below, but **none of it has been run on a PS4 in this
task**. Hardware behaviour claims are sourced from the pinned headers, the
pinned OpenOrbis / freegnm / OpenGNM sources, or from the repo's verified code
and are labelled with their evidence class.

## Evidence labels

| Label | Meaning |
|---|---|
| `[VERIFIED-HEADER]` | Declaration/constant read directly from a pinned header (hash listed below). |
| `[VERIFIED-REPO]` | Pattern already present and tested in this repo (file cited). |
| `[VERIFIED-SAMPLE]` | Pattern from the pinned OpenOrbis v0.5.4 / freegnm / OpenGNM samples or sources (file cited). |
| `[THIRD-PARTY]` | Value from third-party documentation/source (shadPS4/fpPS4, OpenGNM README) not confirmed on hardware. |
| `[ASSUMED]` | Design target/budget, not measured. |
| `[CONSOLE-PENDING]` | Needs a run on PS4 hardware under GoldHEN/OpenOrbis; exact probe listed in section 9. |

## 0. Pins, hashes and compile check

### 0.1 Pinned sources

| Artifact | Pin | Archive SHA-256 |
|---|---|---|
| OpenOrbis toolchain v0.5.4 (`toolchain-llvm-18.tar.gz`) | v0.5.4; repo comments also cite OpenOrbis commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725` | `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` |
| OpenGNM | commit `4b295ca54c82c83acf308d1c646a2dfa9ae57350` | `44ce8910b85febfca1c36b783fa5d5c3387f4182092da6b790c89a742f146cc7` |
| freegnm-examples | commit `ffd055563e5b849ebef1b276ba29e730199670f8` | `e54f2ce0474f02159bee933a52cd473f494feffba4a3a13002d7c97d6c8511a1` |

The three archives were downloaded and extracted to
`C:\dgps4-cache\third_party\` (`openorbis-v0.5.4\`,
`opengnm-4b295ca54c82c83acf308d1c646a2dfa9ae57350\`,
`freegnm-examples-ffd055563e5b849ebef1b276ba29e730199670f8\`). These are
third-party toolchains, never committed to this repo.

### 0.2 Pinned header SHA-256 (lowercase hex)

| Header | SHA-256 |
|---|---|
| `openorbis-v0.5.4/include/orbis/VideoOut.h` | `910142e308e7ad9a6e1bc952e5ba1f24e8b7348f86180f62f4fa27c1e0ff016f` |
| `openorbis-v0.5.4/include/orbis/AudioOut.h` | `a1832e3033f032b0630c2d5b6e5a897150a0ec4f27c5e7ee299ad66a69211348` |
| `openorbis-v0.5.4/include/orbis/Pad.h` | `b2964a4f42d25fbf77a44ab13a1bb30410847f8491354ce25809d412576f6400` |
| `openorbis-v0.5.4/include/orbis/SaveData.h` | `5e108f65ed141a5d285d504e27c2b695408a0079c0f81604fc11104e4709ca30` |
| `openorbis-v0.5.4/include/orbis/GnmDriver.h` | `f7c9932429b8542f1a1e15c72bbc9b5d5a2fd31420913ec58f55e2190a83dc36` |
| `openorbis-v0.5.4/include/orbis/libkernel.h` | `3c9de7af9d0ec7227540fc2defbc5c08e3bcd7693caa6ff8088a125f7b35a4cf` |
| `openorbis-v0.5.4/include/orbis/UserService.h` | `251076b4443a4d8e286d953b61710aeb81f99c7c4f58896f6f3c4f5354f8c35f` |
| `opengnm-.../include/gnm.h` | `39f641ba77b06222f78392ec6fd0a549f1f9e8f92742e189e9c7532c803ddb22` |
| `opengnm-.../include/gnm_helpers.h` | `9205f34b8503bcb61453e9edbde418f1a4c7dc25faf3bf5c45da011027a48245` |
| `opengnm-.../include/gnm_shader.h` | `03c5066b2fe9bb2ae445081866740e43ec1dc340dd90ea157ec8d0494e8a1010` |
| `opengnm-.../include/gnm_shaderbinary.h` | `55f7343d7315ffdc3f604c9776ccd400d09aa945fa6dd7f89422a370d96dcd71` |

### 0.3 Compile check (host, no link, no runtime)

Script: `tools/ps4/cookbook/compile_check.py`. It finds the pinned headers,
runs clang++ for each snippet and reports pass/fail. Default paths match the
fleet cache layout; override with `--cache` / `--opengnm` / `--openorbis` /
`--cxx`.

```powershell
cd C:\dgps4-a17\repo
python tools\ps4\cookbook\compile_check.py
```

Observed on this RDP host (2026-12-30):

```text
compiler: C:\Program Files\LLVM\bin\clang++.exe
clang version 20.1.8
opengnm:  C:\dgps4-cache\third_party\opengnm-4b295ca54c82c83acf308d1c646a2dfa9ae57350
openorbis:C:\dgps4-cache\third_party\openorbis-v0.5.4
PASS audioout.cpp -> audioout.o (4272 bytes)
PASS gnm_cmd_2d.cpp -> gnm_cmd_2d.o (6984 bytes)
PASS gnm_depth_rt.cpp -> gnm_depth_rt.o (7088 bytes)
PASS gnm_shader_fetch.cpp -> gnm_shader_fetch.o (2696 bytes)
PASS gnm_texture.cpp -> gnm_texture.o (2528 bytes)
PASS memory_budget.cpp -> memory_budget.o (3152 bytes)
PASS pad.cpp -> pad.o (3200 bytes)
PASS save_data.cpp -> save_data.o (4952 bytes)
PASS videoout.cpp -> videoout.o (3952 bytes)
compile_check: 9/9 passed
```

Compile flags (same as the repo's PS4 compile check):

```text
clang++ --target=x86_64-pc-freebsd12-elf -std=c++17 -O1 -fPIC -funwind-tables
  -D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__ -DOPENGNM_ORBIS
  -I<opengnm>/include -I<opengnm>/src
  -isysroot <openorbis> -isystem <openorbis>/include -isystem <openorbis>/include/c++/v1
  -Wall -Wextra -Werror -Wno-missing-field-initializers -c <snippet>.cpp -o <out>.o
```

`-Wno-missing-field-initializers` only silences aggregate-init warnings raised
by OpenGNM's own public headers; every snippet compiles otherwise under
`-Wall -Wextra -Werror`. Object files go to `%TEMP%\dgps4-cookbook-build\` by
default (`--out-dir` overrides). The snippets are helper-function translation
units, not standalone executables; they are not linked here.

### 0.4 Link libraries and symbol provenance

| Symbol group | Provided by | Link |
|---|---|---|
| `sceGnmCmd*`, `sceGnmDrawCmd*`, `sceGnmDirectMemoryAllocate/Release`, `sceGnmVideoOut*`, `sceGnmTexCreate2d`, `sceGnmRtCreateColorTarget`, `sceGnmShaderBinaryGetMetadata`, `sceGnmCmdValidate`, `sceGnmFetchShaderCalcSize`, `sceGnmCreateFetchShader`, `sceGnmVsRegsSetFetchShaderModifier`, `sceGnmCreateTexture`, `sceGnmTexCalcByteSize`, `sceGnmCreateDepthRenderTarget`, `sceGnmDrtCalcByteSize`, `sceGpaFindOptimalSurface` | OpenGNM static library (OpenGNM README: 207 `sceGnm*` functions; the `orbis` build delegates firmware-backed calls to `libSceGnmDriver`) `[VERIFIED-SAMPLE]` `CMakeLists.txt:92-113`, `README.md:11-18,78-86` | `-lopengnm -lkernel -lSceGnmDriver -lSceVideoOut` |
| `sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitCommandBuffers`, `sceGnmSubmitDone`, `sceGnmFlushGarlic`, `sceGnmDrawInitDefaultHardwareState`, `sceGnmSetVsShader`, `sceGnmSetPsShader` | firmware `libSceGnmDriver` (declared in OpenOrbis `GnmDriver.h`) `[VERIFIED-HEADER]` | `-lSceGnmDriver` |
| `sceVideoOut*` | firmware `libSceVideoOut` | `-lSceVideoOut` |
| `sceAudioOut*` | firmware `libSceAudioOut` | `-lSceAudioOut` |
| `scePad*` | firmware `libScePad` | `-lScePad` |
| `sceUserService*` | firmware `libSceUserService` | `-lSceUserService` |
| `sceSaveData*` | firmware `libSceSaveData` | `-lSceSaveData` |
| `sceKernelOpen/Read/Write/Close/Fstat/Stat/Mkdir/Rename/Unlink/Fsync/Lseek`, `sceKernelAllocateDirectMemory/MapDirectMemory/ReleaseDirectMemory/Munmap/GetDirectMemorySize/GetDirectMemoryType`, `sceKernelCreateEqueue/WaitEqueue/DeleteEqueue`, `sceKernelGetProcessTime` | firmware `libkernel` | `-lkernel` |

OpenGNM's own GNM header set is a clean rewrite that exports `sceGnm*` names;
`libSceGnmDriver` is still required on real hardware for submission and
firmware state functions. OpenGNM's README claims `opengnm-psbc` and the
library are hardware-validated on PS4 FW 9.00 `[THIRD-PARTY]`; this task only
verified compilation.

---

## 1. GNM 2D command buffers, clears, textured quads, submit-and-flip

Snippet: **`tools/ps4/cookbook/gnm_cmd_2d.cpp`** (`dg_cookbook_gnm_2d_frame`,
`dg_cookbook_gnm_validate_cmd`).

### 1.1 Verified API surface

| Call | Header / source | Notes |
|---|---|---|
| `GnmCommandBuffer sceGnmCmdInit(void* buffer, uint32_t bytesize, GnmCommandCallbackFunc* cb, void* cbdata)` | OpenGNM `gnm_commandbuffer.h:47` | `cmdptr` advances through the CPU-writable command buffer; `sizeof(GnmCommandBuffer) == 0x40`. |
| `void sceGnmCmdReset(GnmCommandBuffer*)` | `gnm_commandbuffer.h:53` | `cmdptr = beginptr`. |
| `void* sceGnmCmdAllocInside(GnmCommandBuffer*, uint32_t size, uint32_t alignment)` | `gnm_commandbuffer.h:57` | Bump-allocates inside the same command buffer (vertex data, descriptor sets, labels). |
| `void sceGnmDrawCmdInitDefaultHardwareState(GnmCommandBuffer*)` | `gnm_drawcommandbuffer.h:24` | Emits the default hardware state block. |
| `void sceGnmDrawCmdWaitUntilSafeForRendering(GnmCommandBuffer*, int32_t voHandle, uint32_t displayIndex)` | `gnm_drawcommandbuffer.h:225` | Call before writing a render target that VideoOut is still scanning out. |
| `sceGnmDrawCmdSetRenderTarget/Mask/DepthRenderTarget`, `SetPrimitiveSetup`, `SetBlendControl`, `SetDepthStencilControl`, `SetDbRenderControl`, `SetViewport`, `SetViewportTransformControl`, `SetScreenScissor`, `SetEmbeddedVsShader`, `SetVsShader`, `SetPsShader`, `SetPsInputUsage`, `SetPointerUserData`, `SetPrimitiveType`, `DrawIndexAuto`, `DrawIndex`, `EventWriteEop`, `WaitMem`, `WaitGraphicsWrite` | OpenGNM `gnm_drawcommandbuffer.h` (lines 24-225 as cited in snippet) | Wrappers encode PM4 packets (`src/drawcommandbuffer.c`, `src/pm4/`). |
| `int32_t sceGnmSubmitAndFlipCommandBuffers(...)` | OpenOrbis `GnmDriver.h:237` | Signature used: `(1, &dcb_address, &dcb_size, nullptr, nullptr, vo_handle, display_index, 1 /* FLIP_VSYNC */, flip_arg)`. |
| `int32_t sceGnmSubmitDone(void)` | OpenOrbis `GnmDriver.h:252` | Waits for submitted work. |
| `void sceGnmFlushGarlic(void)` | OpenOrbis `GnmDriver.h:97` | Flush CPU writes to WC_GARLIC direct memory before submit. |

`GnmCommandBuffer` / `GnmDrawCmd*` are **OpenGNM library functions**, not
firmware exports; only `sceGnmSubmit*`, `sceGnmFlushGarlic`,
`sceGnmDrawInitDefaultHardwareState*` and `sceGnmSetVs/PsShader` are declared
in OpenOrbis `GnmDriver.h`.

### 1.2 Verified sequence (`[VERIFIED-REPO]` `src/render/ps4/ps4_gnm_device_ps4.cpp`, `[VERIFIED-SAMPLE]` freegnm `shared/src/misc.c`, `cube/src/main.c`, `gltf/src/pass_ui.c`)

1. `sceGnmCmdInit(cmd_buffer, bytes, nullptr, nullptr)` then
   `sceGnmDrawCmdInitDefaultHardwareState(&cmd)` then
   `sceGnmDrawCmdWaitUntilSafeForRendering(&cmd, vo_handle, display_index)`.
2. **Clear pass:** `set_no_depth` (zfunc/stencilfunc `NEVER`), blend disabled,
   `sceGnmDrawCmdSetEmbeddedVsShader(&cmd, GNM_EMBEDDED_VSH_FULLSCREEN, 0)`,
   `sceGnmDrawCmdSetPsShader(&cmd, &clear_ps->registers)`. Allocate a 16-byte
   float4 inside the command buffer and a `GnmBuffer` descriptor via
   `sceGnmCreateConstBuffer(color, 16)`, publish with
   `sceGnmDrawCmdSetPointerUserData(&cmd, GNM_STAGE_PS, 0, desc)`. Bind the
   colour RT (`sceGnmDrawCmdSetRenderTarget(&cmd, 0, rt)`,
   `SetRenderTargetMask(&cmd, 0xf)`), set viewport/scissor, then
   `SetPrimitiveType(&cmd, GNM_PT_RECTLIST)` and `DrawIndexAuto(&cmd, 3)`.
3. **Barrier:** write a known sentinel to a 64-bit label in direct memory,
   emit `EventWriteEop(cmd, GNM_CACHE_FLUSH_AND_INV_TS_EVENT, label_addr,
   GNM_DATA_SEL_SEND_DATA64, 1)`, then
   `WaitMem(cmd, GNM_WAIT_REG_MEM_FUNC_EQUAL, label_addr, 1, 0xffffffff)` and
   `WaitGraphicsWrite(cmd, GNM_ACQUIRE_TARGET_CB0)`. Re-seed the label to a
   non-matching value each frame so the wait cannot match a stale EOP.
4. **2D textured pass:** alpha blend
   (`colorfunc=GNM_COMB_DST_PLUS_SRC`, `colorsrcmult=GNM_BLEND_SRC_ALPHA`,
   `colordstmult=GNM_BLEND_ONE_MINUS_SRC_ALPHA`, separate alpha), bind VS/PS
   registers and PS input usage via the shader semantic tables. VS user-data
   slot 0 = fetch shader pointer; VS slot 2 = array of `GnmBuffer` vertex
   buffers (`sceGnmCreateVertexBuffer`); PS user-data slot 0 = `GnmTexture`
   (0x20 bytes) immediately followed by `GnmSampler` (0x10 bytes) = 0x30 bytes.
   Vertex layout used by the repo: 32-byte `{x,y,u,v,r,g,b,a}`. Draw with
   `GNM_PT_TRILIST` + `DrawIndexAuto`.
5. **Submit:** `sceGnmFlushGarlic()`, then
   `sceGnmSubmitAndFlipCommandBuffers(1, &dcb, &dcb_bytes, nullptr, nullptr,
   vo_handle, display_index, 1, flip_arg)`, then `sceGnmSubmitDone()`.

### 1.3 Pitfalls / console-PENDING

- `label_gpu_addr64` must live in GPU-visible direct memory (e.g.
  `GnmDirectMemory.mapped`); do not use a stack address.
- Command-buffer memory itself must be GPU-visible direct memory on hardware
  (`[VERIFIED-REPO]` allocates it in WC_GARLIC); the snippet takes a raw
  `void*` from the caller.
- `sceGnmCmdValidate(&cmd, &info)` is an OpenGNM helper for a pre-submit
  check; `info.useddwords` / `remainingdwords` are useful during bring-up.
  Not a firmware validation guarantee.
- `[CONSOLE-PENDING]` 2D pipeline has never been executed on PS4 here (p60 /
  p22 own first light).

---

## 2. GNM 3D: shader binaries, fetch shaders, render targets, depth, indexed draws

Snippets: **`tools/ps4/cookbook/gnm_shader_fetch.cpp`** and
**`tools/ps4/cookbook/gnm_depth_rt.cpp`**.

### 2.1 Shader binary loading

| Item | Evidence |
|---|---|
| Shader binary magic `GNM_SHADER_BINARY_INFO_MAGIC "OrbShdr"`, file header id `0x72646853` (`Shdr`) | `[VERIFIED-HEADER]` OpenGNM `gnm_shaderbinary.h:6-7` |
| `GnmShaderType`: `INVALID=0, VERTEX=1, PIXEL=2, GEOMETRY=3, COMPUTE=4, EXPORT=5, LOCAL=6, HULL=7` | `gnm_shaderbinary.h:10-18` |
| `GnmError sceGnmShaderBinaryGetMetadata(const void* data, size_t size, GnmShaderMetadata* out)` | `gnm_helpers.h:146-147` (OpenGNM helper) |
| `GnmShaderMetadata` fields `type`, `stage` (stage header bytes), `stagesize`, `shadercode`, `shadercodesize` | `gnm_helpers.h:129-144` |
| `GnmVsShader` size `0x28`, `GnmPsShader` size `0x3c` | compile-time `static_assert` in `gnm_shader_fetch.cpp` |
| `sceGnmVsRegsSetAddress(GnmVsStageRegisters*, void*)` / `sceGnmPsRegsSetAddress(GnmPsStageRegisters*, void*)` | `gnm_shader.h:157,162` (inline in header) |

Loading sequence (mirrors `[VERIFIED-REPO]`
`src/render/ps4/ps4_gnm_device_ps4.cpp` `load_stage()` and `[VERIFIED-SAMPLE]`
freegnm `shared/src/misc.c` `loadvshader`/`loadpshader`):

1. Read the `.sb` file from `/app0/...` (or `.dgpack` stream) into ordinary
   memory; call `sceGnmShaderBinaryGetMetadata`.
2. Check `meta.type` matches the stage (`GNM_SHADER_VERTEX` or
   `GNM_SHADER_PIXEL`) and `meta.stage`/`meta.shadercode` are non-empty.
3. Allocate a 256-byte aligned WC_GARLIC direct-memory block for the stage
   header (`meta.stagesize`) and another for the shader code
   (`meta.shadercodesize`); copy both. Alignment constants:
   `GNM_ALIGNMENT_SHADER_BYTES == 256`, `GNM_ALIGNMENT_FETCHSHADER_BYTES == 4`,
   `GNM_ALIGNMENT_BUFFER_BYTES == 4` (`[VERIFIED-HEADER]` `gnm_types.h:33-35`).
4. Patch register addresses: VS `sceGnmVsRegsSetAddress(&vs->registers,
   code_mem.mapped)`; PS `sceGnmPsRegsSetAddress(&ps->registers,
   code_mem.mapped)` and clear `ps->registers.spibaryccntl = 0` (matches
   freegnm `loadpshaderwithcode`).
5. Release both direct-memory blocks when the pipeline is torn down.

The `.sb` input is produced offline by `opengnm-psbc` (glslang → PSBC/OrbShdr);
it is **not** raw GCN ISA. `opengnm-psbc` hardware validation on FW 9.00 is
`[THIRD-PARTY]` (OpenGNM README).

### 2.2 Fetch shader creation

Types in OpenGNM `gnm_shader.h:255-283`:
`GnmFetchShaderCreateInfo { GnmVsStageRegisters* regs; const
GnmVsShaderInputSemantic* vtxinputs; uint32_t numvtxinputs; const
GnmVsShaderInputUsageSlot* inputusages; uint32_t numinputusages; }`,
`GnmFetchShaderResults` (opaque result written by create).

Sequence (`gnm_shader_fetch.cpp`, transcribed from repo + freegnm
`cube/src/main.c`):

```cpp
GnmFetchShaderCreateInfo ci{};
ci.regs = &vs->registers;
ci.vtxinputs = sceGnmVsShaderInputSemanticTable(vs);
ci.numvtxinputs = vs->numinputsemantics;
ci.inputusages = sceGnmVsShaderInputUsageSlotTable(vs);
ci.numinputusages = vs->common.numinputusageslots;
uint32_t fetchsize = 0;
sceGnmFetchShaderCalcSize(&fetchsize, &ci);
// allocate fetchsize bytes in WC_GARLIC direct memory (repo/freegnm align 256)
GnmFetchShaderResults res{};
sceGnmCreateFetchShader(mem.mapped, fetchsize, &ci, &res);
sceGnmVsRegsSetFetchShaderModifier(&vs->registers, &res);
```

The fetch shader address is bound in the VS user-data slot 0 pointer (see
section 1.2); the modifier write must happen after creation and before
`sceGnmDrawCmdSetVsShader`. `sceGnmFetchShaderCalcSize`,
`sceGnmCreateFetchShader`, and `sceGnmVsRegsSetFetchShaderModifier` are
declared in `gnm_shader.h:274-283`; semantics tables are inline helpers in the
same header.

### 2.3 Colour + depth targets and 3D pass

Verified calls (`gnm_depth_rt.cpp`):

| Call | Header |
|---|---|
| `GnmGpuMode sceGnmGpuMode(void)` | OpenGNM `gnm_types.h` / `gnm.h` |
| `GpaError sceGpaFindOptimalSurface(GpaSurfaceProperties*, GpaSurfaceType, uint32_t bpp, uint32_t numFragments, bool mipmap, GnmGpuMode)` | OpenGNM `gpuaddr/gpa.h` (via `gnm.h`) |
| `GnmError sceGnmRtCreateColorTarget(GnmRenderTarget*, void* baseaddr, GnmDataFormat, uint32_t w, uint32_t h, uint32_t slices, uint32_t samples, uint32_t frags, GnmTileMode, GnmGpuMode, uint64_t* outSize, uint32_t* outAlign)` | OpenGNM `gnm_helpers.h:122-125` + `gnm_rendertarget.h:155` |
| `void sceGnmRtSetBaseAddr(GnmRenderTarget*, void*)`, `uint32_t sceGnmRtGetPitch(const GnmRenderTarget*)` | `gnm_rendertarget.h:163,167` |
| `GnmError sceGnmCreateDepthRenderTarget(GnmDepthRenderTarget*, const GnmDepthRenderTargetCreateInfo*)` | `gnm_depthrendertarget.h:135` |
| `GnmError sceGnmDrtCalcByteSize(uint64_t* size, uint32_t* align, const GnmDepthRenderTarget*)` | `gnm_depthrendertarget.h:139` |
| `sceGnmDrtSetZReadAddress`, `sceGnmDrtSetZWriteAddress` | `gnm_depthrendertarget.h:157,163` |
| `uint16_t sceGnmDrtGetWidth/Height(const GnmDepthRenderTarget*)` | `gnm_depthrendertarget.h:233,239` |
| `sceGnmDrawCmdSetDepthClearValue(GnmCommandBuffer*, float)` / `SetDepthRenderTarget` | `gnm_drawcommandbuffer.h:73-74` |
| `sceGnmDrawCmdDrawIndex(cmd, count, index_data)` / `SetIndexSize(cmd, GNM_INDEX_16|GNM_INDEX_32, GNM_POLICY_LRU)` | `gnm_drawcommandbuffer.h:27,86` |

Colour target creation: query `sceGnmGpuMode()`, call
`sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu)`,
pass `props.tilemode` into `sceGnmRtCreateColorTarget(out, nullptr,
GNM_FMT_R8G8B8A8_SRGB, w, h, 1, 1, 1, props.tilemode, gpu, &size, &align)`,
allocate `size` bytes in WC_GARLIC with alignment ≥ 256, then
`sceGnmRtSetBaseAddr`. The scanout pitch is `sceGnmRtGetPitch(rt)` (pixels).
`[VERIFIED-REPO]` `src/render/ps4/ps4_gnm_device_ps4.cpp` `create_targets()`.

Depth target: `Z32_FLOAT`, `GNM_STENCIL_INVALID`, `numfragments=1`,
`pitch=0` (dra computed), `tilemodehint=props.tilemode` from
`GPA_SURFACE_DEPTH`; allocate `align`-rounded size; bind both Z read and Z
write addresses to the same base. Depth clear pass: `db.depthclearenable =
true`, `ds.zwrite = true`, `ds.zfunc = GNM_DEPTH_COMPARE_ALWAYS`,
`ds.depthenable = true`, `sceGnmDrawCmdSetRenderTargetMask(cmd, 0)`, embedded
fullscreen VS + clear PS, PS slot 0 vec4 const buffer, then RECTLIST draw 3.

3D pass setup (`dg_cookbook_setup_3d_pass`): `GNM_CULL_BACK`,
`GNM_FACE_CCW`, `GNM_FILL_SOLID`, blend off, `ds.zwrite=true`,
`ds.zfunc=GNM_DEPTH_COMPARE_LESSEQUAL`, `ds.depthenable=true`, bind RT + DRT.
Viewport in the freegnm convention uses **negative `scale[1]`** (GL-style NDC
+y up) while disabling perspective divide in the hardware transform
(`perspectivedividexy/z = false`, `invertw = true`); the vertex shader does
the w division itself. The 2D path instead uses positive `scale[1]` because
its VS outputs NDC directly from pixel y-down coordinates.

Indexed draw (`dg_cookbook_draw_indexed_3d`): bind VS/PS, call
`sceGnmDrawCmdSetPsInputUsage(cmd, sceGnmVsShaderExportSemanticTable(vs),
vs->numexportsemantics, sceGnmPsShaderInputSemanticTable(ps),
ps->numinputsemantics)`, publish fetch shader in VS slot 0, copy a
`GnmBuffer` array to command memory and publish in VS slot 2, then
`SetPrimitiveType(GNM_PT_TRILIST)`, `SetIndexSize(...)`,
`DrawIndex(count, index_data)`.

Pitfalls:

- User-data slot numbers (VS 0, VS 2, PS 0; VS 6 for constants in freegnm
  gltf) must match the shader's declared resources; the shader metadata
  `inputusageslots` describes the compiled layout. Mismatches are silent
  garbage on hardware.
- `[CONSOLE-PENDING]` 3D path, fetch shader, PS input usage matching and PS
  `spibaryccntl` fixup have not been executed here (p61/p23 own the 3D
  bring-up).

---

## 3. Textures and samplers

Snippet: **`tools/ps4/cookbook/gnm_texture.cpp`** (`dg_cookbook_upload_rgba8_texture`,
`dg_cookbook_query_tiled_texture`, `dg_cookbook_release_texture`,
`dg_cookbook_format_checksum`).

| Item | Evidence |
|---|---|
| `sizeof(GnmTexture) == 0x20`, `sizeof(GnmSampler) == 0x10`, `sizeof(GnmBuffer) == 0x10` | compile-time `static_assert` in `gnm_texture.cpp` |
| `GnmError sceGnmCreateTexture(GnmTexture* tex, const GnmTextureCreateInfo* ci)` | OpenGNM `gnm_texture.h:77-78` |
| `GnmError sceGnmTexCalcByteSize(uint64_t* outSize, uint32_t* outAlign, const GnmTexture* tex)` | `gnm_texture.h:189` |
| `void sceGnmTexSetBaseAddress(GnmTexture*, void*)` | `gnm_texture.h:84` |
| `void sceGnmTexSetMemoryType(GnmTexture*, GnmMemoryType, bool)` | `gnm_texture.h:164` |
| `bool sceGnmDfIsBlockCompressed(GnmDataFormat)` | OpenGNM `dataformat.h` (via `gnm.h`) |
| `GnmError sceGnmTexCreate2d(GnmTexture*, void* base, GnmDataFormat, uint32_t w, uint32_t h, uint32_t mipcount, GnmTileMode, GnmGpuMode, uint64_t* outSize, uint32_t* outAlign)` | `gnm_helpers.h:110-113` (OpenGNM helper) |
| `GnmTextureCreateInfo` fields `format, texturetype, width, height, depth, pitch, nummiplevels, numslices, numfragments, tilemodehint, mingpumode` | `gnm_texture.h:9-27` `[VERIFIED-HEADER]` |

Linear RGBA8 upload flow:

1. Fill `GnmTextureCreateInfo` (`GNM_FMT_R8G8B8A8_UNORM`, `GNM_TEXTURE_2D`,
   `depth=1`, `pitch=width`, `nummiplevels=1`, `numslices=1`,
   `numfragments=1`, `tilemodehint=GNM_TM_DISPLAY_LINEAR_GENERAL`,
   `mingpumode=GNM_GPU_BASE`) and call `sceGnmCreateTexture`.
2. `sceGnmTexCalcByteSize` returns the byte size and alignment; allocate
   WC_GARLIC direct memory (round alignment up to a power of two, ≥ 256), copy
   the tightly packed rows (`width * height * 4` bytes for linear RGBA8), then
   `sceGnmTexSetBaseAddress(tex, mem.mapped)` and
   `sceGnmTexSetMemoryType(tex, GNM_MEMORY_READONLY, false)`.
3. To sample it, copy the `GnmTexture` (0x20) and `GnmSampler` (0x10) into a
   0x30-byte descriptor block referenced by PS user-data slot 0 and bind the
   sampler filter/clamp fields (`clampx/y/z`, `xyminfilter`, `xymagfilter`,
   `mipfilter`, `zfilter`, `minlod`, `maxlod`; see
   `make_linear_clamp_sampler()` in `gnm_cmd_2d.cpp` — bilinear, clamp last
   texel).

Tiled/compressed textures: `sceGnmTexCreate2d(out, nullptr, format, w, h,
mipcount, tile_mode, gpu_mode, &size, &align)` gets size/alignment for a
descriptor without binding memory; block-compressed formats (BC1/BC3/BC7,
detected via `sceGnmDfIsBlockCompressed`) use 4x4 texel blocks so width/height
must be multiples of 4. The snippet only queries the layout; it does **not**
perform GPU tiling or verify block payload layout. That is owned by p62/p24
(texture pipeline validation) `[CONSOLE-PENDING]`.

Pitfalls:

- Uncompressed RGBA8 is only for small UI/glyph textures (≤1024² per
  `runtime_constraints.md` §4.1); world art uses mipmapped BCn.
- `GnmTexture` descriptor copies embed the base address; after re-allocating
  or destroying the base memory, re-copy/recreate descriptors.

---

## 4. VideoOut (scanout, flip, event queue)

Snippet: **`tools/ps4/cookbook/videoout.cpp`** (`dg_cookbook_videoout_open`,
`_register_tiled`, `_submit_flip`, `_wait_flip`, `_poll_flip`, `_status`,
`_close`).

### 4.1 Verified declarations (`OpenOrbis v0.5.4/include/orbis/VideoOut.h`)

| Line | Declaration |
|---|---|
| `VideoOut.h:14` | `int32_t sceVideoOutOpen(OrbisUserServiceUserId, int32_t bus, int32_t index, const void *param);` |
| `VideoOut.h:15` | `int32_t sceVideoOutClose(int32_t handle);` |
| `VideoOut.h:17` | `int32_t sceVideoOutRegisterBuffers(int32_t handle, int32_t index, void * const *buffers, int32_t count, const OrbisVideoOutBufferAttribute *attr);` |
| `VideoOut.h:18` | `int32_t sceVideoOutUnregisterBuffers(int32_t handle, int index);` |
| `VideoOut.h:19` | `int32_t sceVideoOutSubmitFlip(int32_t handle, int32_t index, uint32_t flipMode, int64_t flipArg);` |
| `VideoOut.h:20` | `void sceVideoOutSetBufferAttribute(void *attr, uint32_t format, uint32_t tiling, uint32_t aspect, uint32_t width, uint32_t height, uint32_t pitch);` |
| `VideoOut.h:21` | `int32_t sceVideoOutSetFlipRate(int32_t handle, int32_t fliprate);` |
| `VideoOut.h:22` | `int32_t sceVideoOutAddFlipEvent(OrbisKernelEqueue, int32_t handle, void *);` |
| `VideoOut.h:23` | `int32_t sceVideoOutGetFlipStatus(int32_t, OrbisVideoOutFlipStatus *);` |
| `VideoOut.h:24` | `int32_t sceVideoOutIsFlipPending(int32_t);` |
| `VideoOut.h:25` | `int32_t sceVideoOutGetResolutionStatus(int32_t, OrbisVideoOutResolutionStatus *);` |

Constants (`_types/video.h`):
`ORBIS_VIDEO_OUT_BUS_MAIN = 0` (L7),
`ORBIS_VIDEO_OUT_FLIP_VSYNC = 1` / `HSYNC = 2` (L13-14),
`ORBIS_VIDEO_OUT_FLIP_60HZ = 0` / `30HZ = 1` / `20HZ = 2` (L19-21),
`ORBIS_VIDEO_OUT_TILING_MODE_TILE = 0x0` (L25),
`ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9 = 0x0` (L30),
`ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB = 0x80002200` (L33).
Structs: `OrbisVideoOutBufferAttribute` (L36-44), `OrbisVideoOutFlipStatus`
(L47-57), `OrbisVideoOutResolutionStatus` (L60-70).
Equeue: `sceKernelCreateEqueue(OrbisKernelEqueue*, const char*)`
(`libkernel.h:91`), `sceKernelWaitEqueue(equeue, events, count, &outCount,
timeout)` (`libkernel.h:445`; timeout `nullptr` blocks indefinitely),
`sceKernelDeleteEqueue` (`libkernel.h:105`).

### 4.2 Verified sequence

1. `sceVideoOutOpen(0, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr)` — first argument
   is `OrbisUserServiceUserId`; every repo and sample caller passes 0
   (`[VERIFIED-REPO]` `src/render/ps4/gnm_videoout_ps4.cpp:62`,
   `src/video/ps4_videoout_orbis.cpp:228`; `[VERIFIED-SAMPLE]` freegnm
   `shared/src/displayctx.c`).
2. `sceVideoOutGetResolutionStatus(handle, &status)`.
3. `sceKernelCreateEqueue(&equeue, "name")` then
   `sceVideoOutAddFlipEvent(equeue, handle, nullptr)`.
4. `sceVideoOutSetFlipRate(handle, 0)` (60 Hz; 1/2 throttle to 30/20 Hz).
5. Per scanout buffer: `sceVideoOutSetBufferAttribute(&attr,
   ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB, ORBIS_VIDEO_OUT_TILING_MODE_TILE,
   ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9, width, height, pitch)` where the buffer
   is a tiled GNM render target in direct memory and `pitch =
   sceGnmRtGetPitch(&rt)`. Register with
   `sceVideoOutRegisterBuffers(handle, index, &address, 1, &attr)`.
6. Present via `sceGnmSubmitAndFlipCommandBuffers(...)` (section 1) or
   standalone `sceVideoOutSubmitFlip(handle, index,
   ORBIS_VIDEO_OUT_FLIP_VSYNC, flip_arg)`.
7. Wait for the flip event with `sceKernelWaitEqueue(equeue, &event, 1,
   &count, timeout)` or poll `sceVideoOutGetFlipStatus` /
   `sceVideoOutIsFlipPending`.
8. Teardown: delete equeue; for each registered buffer index call
   `sceVideoOutUnregisterBuffers(handle, index)`; `sceVideoOutClose(handle)`.

### 4.3 Notes / console-PENDING

- **OpenGNM convenience wrapper difference:** `sceGnmVideoOutOpen` (OpenGNM
  `src/helpers.c:223`) uses `GnmVideoOutCreateInfo`, whose default from
  `sceGnmVideoOutInitDefaultCreateInfo` is **linear** tiling
  (`GNM_VIDEO_OUT_TILING_MODE_LINEAR = 1`, pitch = width, 2 buffers, 2 MiB
  alignment). The repo/freegnm path registers **tiled** render targets. Do
  not mix the two without matching the GNM RT tile mode and pitch.
- The Double-buffer/single-buffer policy and flip_arg rules (`flip_arg`
  monotonic int64) are owned by `src/video/ps4_videoout_orbis.cpp`; this
  snippet only exposes primitives.
- `[CONSOLE-PENDING]` Event struct layout (`OrbisKernelEvent` / `kevent`),
  actual `sceVideoOutGetResolutionStatus` values on the target display, and
  flip pacing are not hardware-verified here (p63/p21).

---

## 5. AudioOut

Snippet: **`tools/ps4/cookbook/audioout.cpp`** (`dg_cookbook_audioout_init`,
`_open`, `_output`, `_drain`, `_close`, `_error_name`).

### 5.1 Verified declarations (OpenOrbis v0.5.4 `AudioOut.h`)

| Line | Declaration |
|---|---|
| `AudioOut.h:26` | `int32_t sceAudioOutInit(void);` |
| `AudioOut.h:33` | `int32_t sceAudioOutOpen(OrbisUserServiceUserId userId, enum OrbisAudioOutPort port, int32_t portNo, uint32_t length, uint32_t sampleRate, uint32_t paramType);` |
| `AudioOut.h:36` | `int32_t sceAudioOutOutput(int32_t handle, const void *ptr);` |
| `AudioOut.h:38` | `int32_t sceAudioOutSetVolume(int32_t handle, int32_t flags, int32_t *volumes);` |
| `AudioOut.h:14` | `int32_t sceAudioOutClose(int32_t handle);` |
| `AudioOut.h:17` | `int32_t sceAudioOutGetLastOutputTime(int32_t handle, uint64_t *);` |
| `AudioOut.h:20` | `int32_t sceAudioOutGetPortState(int32_t handle, void *);` |

Constants (`_types/audio_out.h`):
`ORBIS_AUDIO_OUT_PORT_TYPE_MAIN = 0`;
`ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_MONO = 0`,
`S16_STEREO = 1`, `FLOAT_MONO = 3`, `FLOAT_STEREO = 4`.
`ORBIS_USER_SERVICE_USER_ID_SYSTEM = 0xFF` (`_types/user.h:10`).
There is **no `sceAudioOutTerm`** in the OpenOrbis header (process-global
init).

### 5.2 Verified sequence (`[VERIFIED-SAMPLE]` OpenOrbis
`samples/audio-wav/audio-wav/main.cpp`; `[VERIFIED-REPO]`
`src/audio/ps4_audio_out_backend/ps4_audio_out.cpp`,
`src/audio/include/dg/audio/ps4_audio_out_backend.hpp`, `docs/ps4/audio_backend.md` §3)

1. `sceUserServiceInitialize(nullptr)` (sample ignores return) then
   `sceAudioOutInit()`. The snippet treats `0` or `0x8026000E` (ALREADY_INIT,
   `[THIRD-PARTY]`) as success.
2. `sceAudioOutOpen(ORBIS_USER_SERVICE_USER_ID_SYSTEM,
   ORBIS_AUDIO_OUT_PORT_TYPE_MAIN, 0 /*portNo*/, 1024 /*frames*/,
   48000 /*Hz*/, ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO)` → handle ≥ 0.
   Repo default block size is **1024 frames** (21.33 ms); allowed range is
   **256..2048 frames in steps of 256** `[THIRD-PARTY]` shadPS4/fpPS4 (not in
   OpenOrbis headers; console verification needed).
3. `sceAudioOutSetVolume(handle, 3 /*L=1|R=2*/, {32768, 32768})`; `0 dB =
   32768`, range 0..32768, flags L=1/R=2 `[THIRD-PARTY]`. The repo backend
   applies this on open (`applyHardwareVolume`).
4. Per block: `sceAudioOutOutput(handle, interleaved_s16)` with 1024 frames ×
   2 channels × 2 bytes = 4096 bytes. The call **blocks** until the device has
   consumed the previous block; use a dedicated audio thread with 3-4 ring
   buffers (runtime_constraints §4.2).
5. Drain: `sceAudioOutOutput(handle, nullptr)` waits for queued output to
   finish (sample calls it before each block in its loop; use it once after
   the producer stops).
6. `sceAudioOutClose(handle)`.

### 5.3 Error table `[THIRD-PARTY]` (repo
`ps4_audio_out_backend.hpp` / `docs/ps4/audio_backend.md`, shadPS4/fpPS4
evidence — **not in OpenOrbis headers**)

`0x80260001` NOT_OPENED · `0x80260002` BUSY · `0x80260003` INVALID_PORT ·
`0x80260004` INVALID_POINTER · `0x80260005` PORT_FULL · `0x80260006`
INVALID_SIZE · `0x80260007` INVALID_FORMAT · `0x80260008` INVALID_SAMPLE_FREQ
· `0x80260009` INVALID_VOLUME · `0x8026000A` INVALID_PORT_TYPE · `0x8026000C`
INVALID_CONF_TYPE · `0x8026000D` OUT_OF_MEMORY · `0x8026000E` ALREADY_INIT ·
`0x8026000F` NOT_INIT · `0x80260010` MEMORY · `0x80260011` SYSTEM_RESOURCE ·
`0x80260012` TRANS_EVENT · `0x80260013` INVALID_FLAG · `0x80260014`
INVALID_MIXLEVEL · `0x80260015` INVALID_ARG · `0x80260016` INVALID_PARAM.

Pitfalls / console-PENDING: the sample treats `handle <= 0` as failure while
valid handles can be 0 on some runtimes; the snippet uses `< 0` only.
`[CONSOLE-PENDING]` Block sizes, volume scale, ALREADY_INIT, and error codes
need hardware confirmation (p64/p26/c12).

---

## 6. scePad and UserService

Snippet: **`tools/ps4/cookbook/pad.cpp`** (`dg_cookbook_user_service_get_initial_user`,
`_pad_open`, `_pad_read_state`, `_pad_read`, `_pad_get_info`, `_pad_set_led`,
`_pad_set_vibration`, `_pad_close`).

### 6.1 Verified declarations (OpenOrbis v0.5.4 `Pad.h`)

| Line | Declaration |
|---|---|
| `Pad.h:22` | `int32_t scePadInit(void);` |
| `Pad.h:23` | `int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);` |
| `Pad.h:25` | `int32_t scePadClose(int32_t handle);` |
| `Pad.h:26` | `int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);` |
| `Pad.h:27` | `int32_t scePadReadState(int32_t handle, OrbisPadData *data);` |
| `Pad.h:29` | `int32_t scePadSetLightBar(int32_t handle, OrbisPadColor *inputColor);` |
| `Pad.h:30` | `int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);` |
| `Pad.h:34` | `int32_t scePadSetVibration(int32_t handle, const OrbisPadVibeParam *param);` |

`UserService.h`: `sceUserServiceGetInitialUser(int32_t*)` (L13),
`sceUserServiceGetUserName(int32_t, char*, size_t)` (L14),
`sceUserServiceInitialize(void*)` (L15),
`sceUserServiceGetForegroundUser(int32_t*)` (L17),
`sceUserServiceTerminate()` (L352).
`_types/user.h`: `ORBIS_USER_SERVICE_USER_ID_SYSTEM = 0xFF` (L10),
`ORBIS_USER_SERVICE_USER_ID_INVALID = -1` (L11),
`ORBIS_KERNEL_PRIO_FIFO_LOWEST = 0x2FF` (L15),
`OrbisUserServiceInitializeParams { uint32_t priority; }` (L19-21).

Port type: `ORBIS_PAD_PORT_TYPE_STANDARD = 0`, `SPECIAL = 2`
(`_types/pad.h:6-7`). Button masks (`_types/pad.h:15-30`): L3 `0x2`,
R3 `0x4`, OPTIONS `0x8`, UP `0x10`, RIGHT `0x20`, DOWN `0x40`, LEFT `0x80`,
L2 `0x100`, R2 `0x200`, L1 `0x400`, R1 `0x800`, TRIANGLE `0x1000`,
CIRCLE `0x2000`, CROSS `0x4000`, SQUARE `0x8000`, TOUCH_PAD `0x100000`.
`ORBIS_PAD_MAX_TOUCH_NUM = 2` (`_types/pad.h:33`).
`OrbisPadData` (`_types/pad.h:71-91`): `buttons`, `leftStick{x,y}`,
`rightStick{x,y}`, `analogButtons{l2,r2}`, `padding`, `quat`, `vel`,
`acell`, `touch`, `connected`, `timestamp`, `ext[16]`, `count`,
`unknown[15]`. Sticks/triggers are unsigned bytes (0..255, 128 centre
`[ASSUMED]` per docs/ps4/input_ps4.md §5.1).

### 6.2 Verified sequence (`[VERIFIED-SAMPLE]`
`samples/input/input/controller.cpp`; `[VERIFIED-REPO]`
`src/input/ps4_input.cpp`, `src/input/ps4_input_core.hpp`,
`src/input/ps4_user_service_sce.cpp`)

1. `OrbisUserServiceInitializeParams param; param.priority =
   ORBIS_KERNEL_PRIO_FIFO_LOWEST; sceUserServiceInitialize(&param);
   sceUserServiceGetInitialUser(&userID);` (controller.cpp:16-24). The
   snippet resolves the initial user in a helper; on failure it returns the
   error and leaves `-1` (`ORBIS_USER_SERVICE_USER_ID_INVALID`).
2. `scePadInit()` → 0 on success.
3. `scePadOpen(userID, ORBIS_PAD_PORT_TYPE_STANDARD /*0*/, 0 /*index*/,
   nullptr)` → handle ≥ 0 or negative error. Note: the sample checks `< 0`
   and allocates handles from 0.
4. Per frame: `scePadReadState(handle, &data)` → 0 on success. The repo keeps
   both `ReadState` and `scePadRead(handle, &data, 1)` behind
   `Ps4PadReadApi` because **`Pad.md` claims `scePadReadState` is button-only
   while the OpenOrbis sample reads buttons and analog fields from it**; if
   analog sticks/triggers read as zero on hardware, switch to `scePadRead`.
5. Optional: `scePadGetControllerInformation` for
   `OrbisPadInformation {touchpadDensity, touchResolutionX/Y,
   stickDeadzoneL/R, connectionType, count, connected, deviceClass, unknown}`
   (`_types/pad.h:118-130`); `scePadSetLightBar(handle, &OrbisPadColor{r,g,b,a})`;
   `scePadSetVibration(handle, &OrbisPadVibeParam{lgMotor, smMotor})`.
6. `scePadClose(handle)`.

Repo mapping note (`[VERIFIED-REPO]` `src/input/ps4_input_core.hpp:89-96`):
on read failure / disconnect the repo feeds neutral input and retries
`scePadOpen` every 60 frames (~1 s at 60 FPS). The shipped game uses only
Cross/Circle/D-pad/Options/L1/R1/sticks (no touchpad/gyro bindings;
`runtime_constraints.md` §7).

NIDs logged in repo comments (`src/input/ps4_input.cpp:26-32`, not
independently re-derived here): `scePadInit 0x86FD65BA226BA903`,
`scePadOpen 0xC64D0071AACFDD5E`, `scePadRead 0xAB570735F1B270B2`,
`scePadReadState 0x6277605EA41557B7`.

`[CONSOLE-PENDING]` ReadState-vs-Read analog behavior, handle 0 validity,
lightbar/vibration, and disconnect detection (p65/p27/c07).

---

## 7. Save/data APIs, filesystem and memory budgets

Snippets: **`tools/ps4/cookbook/save_data.cpp`** and
**`tools/ps4/cookbook/memory_budget.cpp`**.

### 7.1 Kernel file I/O (OpenOrbis v0.5.4 `libkernel.h`)

| Line | Declaration |
|---|---|
| `libkernel.h:339` | `int32_t sceKernelOpen(const char* path, int32_t flags, OrbisKernelMode mode);` |
| `libkernel.h:363` | `size_t sceKernelRead(int32_t fd, void* buf, size_t nbytes);` |
| `libkernel.h:451` | `size_t sceKernelWrite(int32_t fd, const void* buf, size_t nbytes);` |
| `libkernel.h:81` | `int32_t sceKernelClose(int32_t fd);` |
| `libkernel.h:141` | `int32_t sceKernelFstat(int32_t fd, OrbisKernelStat* st);` |
| `libkernel.h:415` | `int32_t sceKernelStat(const char* path, OrbisKernelStat* st);` |
| `libkernel.h:295` | `off_t sceKernelLseek(int32_t fd, off_t offset, int whence);` |
| `libkernel.h:143` | `int32_t sceKernelFsync(int32_t fd);` |
| `libkernel.h:317` | `int32_t sceKernelMkdir(const char* path, OrbisKernelMode mode);` |
| `libkernel.h:375` | `int32_t sceKernelRename(const char* old, const char* new);` |
| `libkernel.h:435` | `int32_t sceKernelUnlink(const char* path);` |

Also declared: `sceKernelPread` (L349), `sceKernelPwrite` (L355),
`sceKernelPreadv`/`Pwritev` (L351/357), `sceKernelGetProcessTime` (L209),
`sceKernelUsleep` (L437). OpenOrbis `fcntl.h` defines `O_RDONLY=00`,
`O_WRONLY=01`, `O_RDWR=02`, `O_CREAT=01000`, `O_TRUNC=02000`,
`O_APPEND=010`, `O_EXCL=04000`. `sys/stat.h` provides `struct stat` (used as
`OrbisKernelStat`), `S_ISDIR`, `S_ISREG`. `ORBIS_KERNEL_ERROR_*` constants are
in `orbis/_types/errors.h` (e.g. `ENOENT 0x80020002`, `EIO 0x80020005`,
`EACCES 0x8002000D`, `EEXIST 0x80020011`, `ENOTDIR 0x80020014`, `EISDIR
0x80020015`, `EINVAL 0x80020016`, `ENOSPC 0x8002001C`, `EROFS 0x8002001E` —
check exact value in `errors.h` before hardcoding; prefer macro names).

Verified repo rules (`[VERIFIED-REPO]` `src/platform/file_ps4.cpp`,
`src/platform/paths_ps4.cpp`, `docs/ps4/runtime_constraints.md` §6):

- **Absolute paths only** — libkernel rejects relative paths; validate
  `path[0] == '/'` before calling.
- **Case-sensitive `/data`**; `/app0` is the read-only package root; `/temp0`
  is scratch. Save roots: `/data/DGR-PS4` (bgs layout) and legacy
  `/data/drunken-goddess-reflux` (`src/save/include/dg/save/paths.hpp:21-22`),
  overridable by `$DG_SAVE_DIR`.
- `sceKernelRead/Write/Pread` return `size_t` in the header but the kernel
  reports negative `ORBIS_KERNEL_ERROR_*` in the low 32 bits (sign-extended).
  Check `(raw & 0x80000000ULL) != 0`, decode the low 32 bits, retry `EINTR`,
  and reject counts `> requested` (`file_ps4.cpp:142-170`).
- `mkdir -p`: `sceKernelMkdir(path, 0755)`; accept `EEXIST` only after
  `sceKernelStat` + `S_ISDIR` (`paths_ps4.cpp:131-150`).
- Atomic save replace: write `<path>.tmp` in the same directory, `fsync`,
  close, `rename` over destination; unlink temp on any failure
  (`runtime_constraints.md` §6.2; implemented in `save_data.cpp`
  `dg_cookbook_write_file_atomic`). Filesystems have no hardlinks.
- Open-file soft limit ~250; keep the repo's LRU open-file cache ≤ 64 handles
  `[VERIFIED-PUBLIC]` runtime_constraints §6.3.

### 7.2 OpenOrbis SaveData

Real prototypes (`[VERIFIED-HEADER]` `SaveData.h`):

| Line | Declaration |
|---|---|
| `SaveData.h:11` | `int32_t sceSaveDataInitialize3(int32_t initParams);` |
| `SaveData.h:12` | `int32_t sceSaveDataMount(OrbisSaveDataMount* mount, OrbisSaveDataMountResult* result);` |
| `SaveData.h:13` | `int32_t sceSaveDataUmount(OrbisSaveDataMountPoint* mp);` |
| `SaveData.h:14` | `int32_t sceSaveDataDelete(OrbisSaveDataDelete* del);` |
| `SaveData.h:15` | `int32_t sceSaveDataSetParam(const OrbisSaveDataMountPoint* mp, uint32_t type, void* buffer, size_t bufferSize);` |
| `SaveData.h:34` | `void sceSaveDataGetMountInfo(...);` (void placeholder) |
| `SaveData.h:36` | `int32_t sceSaveDataGetParam(...);` |
| `SaveData.h:50` | `int32_t sceSaveDataMount2(const OrbisSaveDataMount2*, OrbisSaveDataMountResult*);` |

Everything else in `SaveData.h` is an unreversed `void name();` placeholder —
**do not call those**.

Structs (`_types/save_data.h`):

- Constants (L6-37): mount modes `RDONLY=1`, `RDWR=2`, `CREATE=4`,
  `DESTRUCT_OFF=8`, `COPY_ICON=16`, `CREATE2=32`; param types `ALL=0`,
  `TITLE=1`, `SUB_TITLE=2`, `DETAIL=3`, `USER_PARAM=4`; limits
  `MOUNT_MAX_COUNT=16`, `DIRNAME_MAX_COUNT=1024`, `ICON 228x128` max 116736 B,
  `BLOCK_SIZE=32768`, `BLOCKS_MIN2=96`, `BLOCKS_MAX=32768`,
  `MEMORY_MAXSIZE3=33554432`, `TITLE_ID_DATA_SIZE=10`, `DIRNAME_DATA_MAXSIZE=32`,
  `MOUNT_POINT_DATA_MAXSIZE=16`, `FINGERPRINT_DATA_SIZE=65`,
  `TITLE_MAXSIZE=128`, `SUBTITLE_MAXSIZE=128`, `DETAIL_MAXSIZE=1024`.
- `OrbisSaveDataMountPoint { char data[16]; }` (L58-60).
- `OrbisSaveDataMountInfo { uint64_t blocks; uint64_t freeBlocks; uint8_t
  reserved[32]; }` (L62-66).
- `OrbisSaveDataMount` **packed** (L68-78): `{ int32_t userId; int32_t
  unknown1; const char* titleId; const char* dirName; const char* fingerprint;
  uint64_t blocks; uint32_t mountMode; uint8_t reserved[36]; }`.
- `OrbisSaveDataMountResult` **packed** (L80-86): `{ char
  mountPathName[16]; uint64_t requiredBlocks; uint32_t progress; uint8_t
  reserved[32]; }`.
- `OrbisSaveDataTitleId { char data[10]; char padding[6]; }` (L53-56);
  `OrbisSaveDataDirName { char data[32]; }` (L49-51); `OrbisSaveDataFingerprint
  { char data[65]; char padding[15]; }` (L44-47).
- `OrbisSaveDataDelete { int32_t userId; int32_t unknown1; const
  OrbisSaveDataTitleId* titleId; const OrbisSaveDataDirName* dirName; uint32_t
  unused; uint8_t reserved[32]; int32_t unknown2; }` (L88-97).
- `OrbisSaveDataParam { char title[128]; char subtitle[128]; char
  details[1024]; uint32_t userParam; uint32_t unknown1; char unknown2[0x20];
  time_t mtime; char unknown3[0x20]; }` (L99-108) — partially unreversed.

Snippet wrappers: `dg_cookbook_savedata_init()` calls
`sceSaveDataInitialize3(0)`; `_mount` fills the packed mount struct with zeroed
`unknown1`/`reserved`, NULL `fingerprint`, user-supplied title id/dir
name/blocks/mode, then copies `result.mountPathName` into a NUL-terminated
`OrbisSaveDataMountPoint`; `_umount` calls `sceSaveDataUmount`.

**Uncertainties (all `[CONSOLE-PENDING]`):**
- `sceSaveDataInitialize3(0)` init-parameter meaning is undocumented in
  OpenOrbis; 0 is unverified.
- `OrbisSaveDataMount.unknown1` and 36 reserved bytes are unreversed.
- `titleId` is a 9-character ASCII title ID stored in a 10-byte struct with
  6 bytes padding; pass the package title ID once packaging (p66) fixes it.
- `fingerprint` is passed as NULL; nonzero fingerprint usage is unverified.
- `mountPathName` is driver-assigned; concatenate filenames only after
  `sceSaveDataMount` succeeds, and never assume the `/savedata0` spelling.
- Mount/unmount behaviour under GoldHEN/OpenOrbis loaders is untested
  (device_testing gates 21/22 and 158). Keep `/data/DGR-PS4` as the primary
  fallback store and mount `sceSaveData` only around explicit save/load
  operations; keep saves ≤ 1 MiB target (8 MiB cap).

### 7.3 Direct memory and budget model

APIs (`[VERIFIED-HEADER]` `libkernel.h`):

| Line | Declaration |
|---|---|
| `libkernel.h:167` | `size_t sceKernelGetDirectMemorySize(void);` |
| `libkernel.h:169` | `int32_t sceKernelGetDirectMemoryType(off_t, int32_t*, off_t*, off_t*);` |
| `libkernel.h:49` | `int32_t sceKernelAllocateDirectMemory(off_t searchStart, off_t searchEnd, size_t length, size_t align, int32_t type, off_t* outOffset);` |
| `libkernel.h:305` | `int32_t sceKernelMapDirectMemory(void** addr, size_t length, int32_t protection, int32_t flags, off_t offset, size_t align);` |
| `libkernel.h:335` | `int32_t sceKernelMunmap(void* addr, size_t length);` |
| `libkernel.h:371` | `int32_t sceKernelReleaseDirectMemory(off_t offset, size_t length);` |
| `libkernel.h:53` | `int32_t sceKernelAvailableDirectMemorySize(off_t, off_t, size_t, off_t, size_t);` — **last parameter is declared by value, not `size_t*`; treated as an unreversed/broken prototype and NOT called in the snippet.** |

Allocation pattern (`[VERIFIED-REPO]` `src/video/ps4_videoout_orbis.cpp:172-200`,
`Ps4OrbisDirectMemoryConfig` in `src/video/ps4_videoout_orbis.h`; OpenOrbis
sample `_common/graphics.cpp` `allocateVideoMem`):

```cpp
off_t offset = 0;
sceKernelAllocateDirectMemory(0, (off_t)sceKernelGetDirectMemorySize(),
                              aligned_size, alignment /* default 0x200000 (2 MiB) */,
                              memory_type /* default 3 = WB/WC_GARLIC */, &offset);
void* base = nullptr;
sceKernelMapDirectMemory(&base, aligned_size, protection /* 0x33: CPU RW|GPU RW */,
                         /*flags=*/0, offset, alignment);
// ... use base ...
sceKernelMunmap(base, aligned_size);
sceKernelReleaseDirectMemory(offset, aligned_size);
```

OpenGNM wraps the same two calls in `GnmDirectMemory`
(`gnm_helpers.h:30-51`; `src/helpers.c:83-171`): `sceGnmDirectMemoryAllocate`
aligns the size up to a power-of-two alignment, calls
`sceKernelAllocateDirectMemory(0, GetDirectMemorySize(), aligned, align, type,
&offset)` then `sceKernelMapDirectMemory(&mapped, aligned, protection, 0,
offset, align)`, storing `mapped`, `directmemory`, `size`, `alignment`,
`allocated`; `sceGnmDirectMemoryRelease` calls `sceKernelMunmap` first, then
`sceKernelReleaseDirectMemory`. `GNM_PROT_CPU_GPU_RW` = `0x01|0x02|0x10|0x20`
= `0x33`; `GNM_DIRECT_MEMORY_TYPE_WC_GARLIC = 3`.

Budget table (`[ASSUMED]`, `docs/ps4/runtime_constraints.md` §3 — targets to be
validated by c12 telemetry; GPU buffers and CPU heap share the ~5.0 GiB base
PS4 game pool):

| Category | Steady-state target | Hard cap |
|---|---:|---:|
| Executable, code, static data | 96 MiB | 160 MiB |
| Runtime, allocator, stacks, libc++ | 48 MiB | 96 MiB |
| GPU driver + command buffers + shader cache | 160 MiB | 256 MiB |
| Render targets (1080p) | 40 MiB | 64 MiB |
| Texture pool (streaming, LRU) | 768 MiB | 1024 MiB |
| Geometry / skeletal animation / flipbooks | 192 MiB | 256 MiB |
| Audio mixer + decoded buffers + stream rings | 48 MiB | 64 MiB |
| Video decode surfaces + ring (while playing) | 96 MiB | 128 MiB |
| Gameplay state, UI, scripts, localization | 192 MiB | 256 MiB |
| Streaming scratch / decompression / staging | 96 MiB | 128 MiB |
| File cache / manifests / indexes | 32 MiB | 64 MiB |
| **Total (video active)** | **1,768 MiB** | **2,496 MiB** |
| **Total (no video)** | **1,672 MiB** | **2,368 MiB** |

Media sub-budgets most relevant to the API users:
- Textures: max single texture 2048² BC1/BC3/BC7 (8 MiB at BC3/BC7 + mips); no
  uncompressed 4096² RGBA8; UI/font atlas subset 128/192 MiB; ≤ 128 texture
  switches/frame target (`runtime_constraints.md` §4.1).
- Audio: 48 kHz S16 stereo output, 1024-frame blocks (4 KiB/block), 32 voices,
  ≤ 64 MiB total (`§4.2`).
- Video: 1080p30 H.264 High max, typical 720p30 ≤ 4 Mbps, decode surfaces
  96/128 MiB only while playing (`§4.3`); software decode fallback 720p30 ≤ 2
  workers.

How to measure on console `[CONSOLE-PENDING]`: log
`dg_cookbook_direct_memory_total()` (`sceKernelGetDirectMemorySize()`) at
boot, track every `dg_cookbook_direct_memory_alloc` / OpenGNM
`sceGnmDirectMemoryAllocate` in a budget registry (category tags matching the
table above), and compare with c12 telemetry. `sceKernelGetDirectMemoryType`
can confirm what type a given offset maps to once you have a real allocation.

---

## 8. Snippet index

| File | API area | Exported helpers | Compile result |
|---|---|---|---|
| `tools/ps4/cookbook/gnm_cmd_2d.cpp` | 1 (2D GNM) | `dg_cookbook_gnm_2d_frame`, `dg_cookbook_gnm_validate_cmd` | PASS |
| `tools/ps4/cookbook/gnm_shader_fetch.cpp` | 2 (3D shaders) | `dg_cookbook_load_shader_stage`, `_release_shader_stage`, `_create_fetch_shader` | PASS |
| `tools/ps4/cookbook/gnm_depth_rt.cpp` | 2 (3D RT/depth) | `dg_cookbook_create_color_target`, `_create_depth_target`, `_clear_depth`, `_setup_3d_pass`, `_draw_indexed_3d` | PASS |
| `tools/ps4/cookbook/gnm_texture.cpp` | 3 (textures) | `dg_cookbook_upload_rgba8_texture`, `_query_tiled_texture`, `_release_texture`, `_format_checksum` | PASS |
| `tools/ps4/cookbook/videoout.cpp` | 4 (VideoOut) | `dg_cookbook_videoout_open`, `_register_tiled`, `_submit_flip`, `_wait_flip`, `_poll_flip`, `_status`, `_close` | PASS |
| `tools/ps4/cookbook/audioout.cpp` | 5 (AudioOut) | `dg_cookbook_audioout_init`, `_open`, `_output`, `_drain`, `_close`, `_error_name` | PASS |
| `tools/ps4/cookbook/pad.cpp` | 6 (scePad) | `dg_cookbook_user_service_get_initial_user`, `dg_cookbook_pad_open`, `_pad_read_state`, `_pad_read`, `_pad_get_info`, `_pad_set_led`, `_pad_set_vibration`, `_pad_close` | PASS |
| `tools/ps4/cookbook/save_data.cpp` | 7 (save/data) | `dg_cookbook_mkdir_p`, `_stat_kind`, `_write_file_atomic`, `_read_file`, `_savedata_init`, `_savedata_mount`, `_savedata_umount` | PASS |
| `tools/ps4/cookbook/memory_budget.cpp` | 7 (memory/budgets) | `dg_cookbook_direct_memory_total`, `_type_at`, `_alloc`, `_alloc_default`, `_free`, `_gnm_direct_memory_alloc`, `_free` | PASS |
| `tools/ps4/cookbook/compile_check.py` | build harness | runs clang++ over all `.cpp` snippets | 9/9 passed |

Companion docs already in the repo (read these for domain design detail):
`docs/ps4/runtime_constraints.md` (§3-7), `docs/ps4/audio_backend.md`,
`docs/ps4/input_ps4.md`, `docs/ps4/video_backend.md`,
`docs/ps4/video_presenter.md`, `docs/ps4/video_playback.md`,
`docs/ps4/device_testing.md`, `docs/ps4/shaders.md`,
`docs/ps4/renderer_plan.md`.

---

## 9. Console-PENDING probe matrix

Every item below must be verified on real PS4 hardware (GoldHEN/OpenOrbis
loader) before being marked confirmed; suggested owners from the wave-5 board
in parentheses.

| # | Probe | Expected / source of truth | Owner |
|---|---|---|---|
| 1 | Compile + link an ELF using all 9 snippet objects with `-lopengnm -lkernel -lSceGnmDriver -lSceVideoOut -lSceAudioOut -lScePad -lSceUserService -lSceSaveData` | Zero undefined symbols; OpenGNM README link line (`README.md:78-86`) `[THIRD-PARTY]` | p21, p80 follow-up |
| 2 | 2D frame: clear + textured quad via `gnm_cmd_2d.cpp` | Colour clear visible, textured quad alpha-blended correctly, flip locked to 60 Hz; verify EOP label semantics don't hang | p60, p22 |
| 3 | 3D: load `.sb` via `sceGnmShaderBinaryGetMetadata`, build fetch shader, render indexed mesh with depth | No GPU hang; `sceGnmCmdValidate` reports no error; depth test works; check PS `spibaryccntl=0` and VS/PS user-data slot matching | p61, p23 |
| 4 | Texture upload: linear RGBA8 + tiled BCn via `gnm_texture.cpp` / `sceGnmTexCreate2d` | Correct colours and dimensions; confirm `sceGnmTexCalcByteSize` alignment and whether CPU BCn upload needs GPU tiling | p62, p24 |
| 5 | VideoOut: open 0/MAIN/0, register tiled RT with `sceGnmRtGetPitch`, submit flip, wait equeue | Image scanout, flip event arrives, `GetFlipStatus` advances, no unregister errors | p63, p25 |
| 6 | AudioOut: `sceAudioOutInit` (record rc), open MAIN 1024-frame 48 kHz S16 stereo, volume 32768, output a sine block, drain, close | Audible tone, blocking timing ~21.3 ms, rc codes match table or record actual | p64, p26 |
| 7 | scePad: `scePadInit`, `scePadReadState` vs `scePadRead`, button masks and analog sticks/triggers, disconnect | Both read calls return analog or document which one; neutral on disconnect after 60-frame retry | p65, p27 |
| 8 | Save/data: `/data` mkdir/write/fsync/rename/read; `sceSaveDataInitialize3(0)` + `sceSaveDataMount(CREATE2, RDWR)` + `sceSaveDataUmount` | `/data/DGR-PS4` round-trip works; record SaveData rc codes and `mountPathName`; fallback to `/data` if `sceSaveData` fails | p27, p65 |
| 9 | Memory: `sceKernelGetDirectMemorySize()` value, allocate/map/release cycle, peak usage vs budget table | Record actual total pool, validate/modify `[ASSUMED]` budgets in runtime_constraints §3 via c12 | c12, p21 |
| 10 | `sceKernelAvailableDirectMemorySize` real ABI | Determine whether the 5th arg is `size_t*` (likely) before adding a wrapper | c12 |

## 10. Source references

- OpenOrbis v0.5.4 (`toolchain-llvm-18.tar.gz`,
  SHA-256 `3c7cd5bb...be4526`): `include/orbis/{VideoOut,AudioOut,Pad,SaveData,UserService,libkernel,GnmDriver}.h`,
  `include/orbis/_types/{video,audio_out,pad,save_data,user,kernel,errors}.h`,
  `samples/audio-wav/audio-wav/main.cpp`,
  `samples/input/input/controller.cpp`, `samples/_common/graphics.cpp`.
- OpenGNM `4b295ca54c82c83acf308d1c646a2dfa9ae57350`: `include/{gnm.h,gnm_helpers.h,gnm_shader.h,gnm_shaderbinary.h,gnm_drawcommandbuffer.h,gnm_commandbuffer.h,gnm_rendertarget.h,gnm_depthrendertarget.h,gnm_texture.h,gnm_types.h,gpuaddr/*}`,
  `src/{helpers.c,shader.c,depthrendertarget.c,rendertarget.c,texture.c,drawcommandbuffer.c,commandbuffer.c}`,
  `CMakeLists.txt`, `README.md`.
- freegnm-examples `ffd055563e5b849ebef1b276ba29e730199670f8`:
  `shared/src/displayctx.c`, `shared/src/misc.c`, `cube/src/main.c`.
- Repo: `src/render/ps4/ps4_gnm_device_ps4.cpp`, `src/render/ps4/gnm_videoout_ps4.cpp`,
  `src/video/ps4_videoout_orbis.cpp`, `src/audio/ps4_audio_out_backend/ps4_audio_out.cpp`,
  `src/audio/include/dg/audio/ps4_audio_out_backend.hpp`,
  `src/input/{ps4_input.cpp,ps4_input_core.hpp,ps4_user_service_sce.cpp}`,
  `src/platform/{file_ps4.cpp,paths_ps4.cpp}`, `src/save/include/dg/save/paths.hpp`,
  `docs/ps4/{runtime_constraints,audio_backend,input_ps4,video_backend,device_testing,shaders}.md`.
