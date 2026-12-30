# p61 - PS4 GNM 3D spike: real converted mesh with a synthetic 8-bone skinning rig

Minimal, real PS4 homebrew sample for the OpenOrbis/OpenGNM/PSBC path that
loads a **real converted game mesh** (`SM_GothicKnight01`), uploads its 64-byte
skinned vertex stream, index buffers and four real base-colour textures, runs
compiled `.sb` skinning/lighting shaders, renders a rest-pose frame and a
posed frame into 512x512 triple-buffered sRGB render targets with a Z32 depth
target, and presents them through VideoOut.

| Item | Status |
| --- | --- |
| Real GLB -> DGSM `mesh.dat` conversion (`convert_asset.py`) | **CONFIRMED on host** (4 primitives, 16,782 vertices, 85,734 indices, 28,578 triangles, 4 x 256x256 RGBA8 sRGB; locked by SHA-256 + FNV-1a 64) |
| Host CPU reference rasterizer (rest + posed) | **CONFIRMED on host** (`RESULT PASS`; deterministic PPM/PNG captures; **not** PS4 execution) |
| Shaders compiled (glslang 16.7.0 -> patched `opengnm-psbc`) + `validate_sb.py` + input-usage ABI check | **CONFIRMED on host** (3/3 valid, `target=base`, slots match `src/main.cpp`) |
| ELF cross-compile + link + static verification | **CONFIRMED on host** (`gnm_3d_sample.elf`, 1,036,376 B, 63 imports / 36 `sce*`, 13 markers, 32 `CHECK OK`) |
| `create-fself` -> `.oelf` + `eboot.bin` | **CONFIRMED on host** (fSELF magic `4f153d1d`, `SCE Executable`) |
| Unsigned fake PKG `DGOD00006` (`PkgTool.Core` build + validate) | **CONFIRMED on host** (28 `[OK]`, 0 `[FAIL]`) |
| Byte-reproducible rebuilds (same `--out-dir`, tools, run id) | **CONFIRMED on host** (two runs, identical 29-line `SHA256SUMS.txt`) |
| CI workflow job `ps4-gnm-3d-sample` | **NOT ADDED in this branch** - no published bundle contains the derived `mesh.dat` and machine-generated game payloads must not be committed; reproducible `build.py` + exact commands are provided instead (follow-up below) |
| Execution on PS4 hardware (GNM output, stdout `RESULT PASS`) | **PENDING** - no PS4 hardware in the build environment; exact runbook below |

The sample never draws a placeholder: geometry, normals, UVs, indices and
base-colour textures come from the original shipping game extraction. What is
explicitly **synthetic** is the 8-bone linear-blend-skinning rig and pose,
because the original game contains **zero `USkeletalMesh` / `AnimSequence`
assets** (only `StaticMesh` and flipbook animation). This spike proves the GNM
3D indexed-draw + vertex-fetch + skinning-constant + depth + texture path; it
is **not** a recovered game animation or a production skinning system.

## What the sample draws

One 512x512 triple-buffered frame (`GNM_FMT_R8G8B8A8_SRGB`, tiled, registered
with VideoOut as `A8B8G8R8_SRGB`), rendered `--frames N` times (default 2) and
presented with `sceGnmSubmitAndFlipCommandBuffers`:

* **Frame parity:** even frames = rest pose (all 8 skin matrices identity);
  odd frames = synthetic 8-bone LBS pose. Default 2 frames therefore presents
  one rest frame and one posed frame.
* **Clear pass:** embedded fullscreen VS (`GNM_EMBEDDED_VSH_FULLSCREEN`) +
  `clear.frag.sb`, 16-byte constant buffer at **PS user-data slot 2** holding
  the linearised clear colour. The render target is sRGB, so the shader writes
  `srgb_to_linear({14,17,22}/255)` and `1.0`; hardware sRGB encoding yields the
  host-reference background bytes `(14, 17, 22, 255)` / `#0e1116`. Drawn as
  `GNM_PT_RECTLIST`, 3 vertices, depth off. A GPU EOP label write + `WaitMem` +
  `WaitGraphicsWrite(GNM_ACQUIRE_TARGET_CB0)` retires the clear before colour
  writes.
* **Mesh pass:** 4 indexed draws (`GNM_INDEX_32`, `GNM_POLICY_LRU`,
  `GNM_PT_TRILIST`, `GNM_CULL_NONE`, CCW, solid fill, no blend) over the four
  real primitives, 28,578 triangles total. Depth is `GNM_Z_32_FLOAT`
  (`GNM_TM_DEPTH_2D_THIN_64`, HTile off): `zwrite=true`,
  `zfunc=GNM_DEPTH_COMPARE_LESS`, depth cleared to `1.0` on primitive 0 only
  (`DbRenderControl.depthclearenable`). `skinned_mesh.vert.sb` performs LBS
  and per-vertex Lambert lighting; `skinned_mesh.frag.sb` samples the
  primitive's RGBA8 sRGB texture and outputs `vec4(tex.rgb * shade, 1.0)`.
* **Presentation:** `sceGnmFlushGarlic`, `sceGnmSubmitAndFlipCommandBuffers`
  (VSYNC flip, arg = frame index), `sceGnmSubmitDone`, at most 3 flips in
  flight, all flip events drained; `finish()` requires
  `submitted == completed == --frames`, then prints `RESULT PASS`.

Runtime options: `--asset-dir DIR` (default `/app0/assets`, or env
`GNM_3D_SAMPLE_ASSET_DIR`), `--frames N` (1..1000, default 2), `--hold-ms N`
(0..60000, default 0). Exit codes: `0` success, `3` init/asset/shader/GNM/
VideoOut failure, `4` frame/submit/flip failure, `64` usage error.

## Source layout

```text
tools/ps4/gnm_3d_sample/
  build.py                         reproducible builder (asset lock, shaders, ELF, fSELF, fake PKG)
  convert_asset.py                 real GLB -> DGSM v1 mesh.dat + mesh_manifest.json (stdlib only)
  dgsm_container.h                 DGSM v1 parser shared by PS4 sample + host reference
  skinning_math.h                  shared camera, synthetic rig/pose, LBS/Lambert math, skin constants
  host_reference.cpp               host CPU reference rasterizer (rest/posed captures + stats)
  gen_asset_lock.py                generates asset_lock.h + asset-lock.json from mesh.dat/manifest
  ppm_to_png.py                    stdlib P6 PPM -> PNG helper for host captures
  patches/psbc_vs_input_prolog.patch  opengnm-psbc VS fetch-prolog fix (applied manually to psbc work tree)
  shaders/clear.frag.glsl          embedded-fullscreen clear PS
  shaders/skinned_mesh.vert.glsl   LBS + per-vertex Lambert VS, 5 fetch attributes
  shaders/skinned_mesh.frag.glsl   textured lit PS
  src/main.cpp                     standalone VideoOut + GNM 3D sample (~1200 lines, no engine dependency)
  README.md                        quick usage/build reference
docs/ps4/gnm_3d_spike.md           this document
reports/tasks/p61.md               task report with commands, hashes, counts and handoff
```

`src/main.cpp` mirrors the GNM/VideoOut call sequences of the repo's PS4
backend (`src/render/ps4/ps4_gnm_device_ps4.cpp`, `gnm_backend.cpp`) and the
p60 2D sample. At runtime it verifies `mesh.dat` against the generated
`asset_lock.h` (byte count, FNV-1a 64, DGSM header/records, per-primitive
counts/offsets and per-texture FNV-1a 64) before uploading anything to the GPU,
so a missing or corrupted payload fails loudly.

## Real asset provenance and DGSM v1 container

Source: original shipping build extracted into `C:\dgps4-cache\original`; model
GLB produced by the repo's e05 model extractor (`analysis/models`). Nothing from
the game is committed to git.

| Source item | Value |
| --- | --- |
| GLB | `SM_GothicKnight01.glb` (real UE `StaticMesh`, 4 primitives) |
| GLB bytes / SHA-256 | 10,291,724 B / `fdbaceaa67f7c94ddd52c57ad112bbdb77a20b5162982254c1eeb0022fec468a` |
| Staged runtime payload | `mesh.dat` (`app0/assets/mesh.dat` -> `/app0/assets/mesh.dat`) |
| `mesh.dat` bytes / SHA-256 | 2,465,776 B / `f4b0736e934bf38164ec7b19be8d5a3c08f1ddbbc71c1930441ac835116c9db4` |
| `mesh.dat` FNV-1a 64 | `0x8c2cbb927e4d2b72` |
| Mesh totals | 4 primitives, 16,782 vertices, 85,734 indices, 28,578 triangles, 8 bones |
| Bounds (glTF Y-up metres) | min `(-0.385, -0.019, -0.218)`, max `(0.332, 1.841, 0.315)` |
| UV range | min `(0.005, 0.001)`, max `(1.993, 0.996)` -> sampler uses wrap |
| Generated asset lock | `asset_lock.h` 1,959 B SHA-256 `df68579114367d4d871e319521c99e546da5e7cd64a8530e1ef90f1c9e796780`; `asset-lock.json` SHA-256 `4f196314e80212a315ed216af0a77f912fa0293c1abcdc0e9ce45b421e5378c1` |

Regenerate from the extracted cache (never commit the inputs/outputs):

```bash
python tools/ps4/gnm_3d_sample/convert_asset.py \
  --input "<cache>/analysis/models/meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_GothicKnight01.glb" \
  --out-dir "<cache>/analysis/p61"
# default --texture-size 256; writes mesh.dat + mesh_manifest.json
```

**DGSM v1 layout** (all little-endian `uint32` except byte regions):

* file header, 32 B: `magic="DGSM"`, `version=1`, `num_primitives=4`,
  `vertex_stride=64`, `num_bones=8`, `header_size=192` (32 + 4*40),
  reserved 0, 0;
* primitive record, 40 B each at offset 32: `vertex_count`, `index_count`,
  `tex_width`, `tex_height`, `material_index`, `vertex_offset`, `index_offset`,
  `texture_offset`, `texture_bytes` (`= w*h*4`), reserved 0;
* vertices, 64 B / vertex (16 float32): `pos.xyz@0`, `normal.xyz@12` (normalised
  during conversion), `uv.xy@24`, `joints.xyzw@32` (float bone indices 0..7),
  `weights.xyzw@48` (normalised, sum = 1.0 for every vertex);
* indices: tightly packed `uint32`; textures: tightly packed RGBA8, top row
  first, 256x256, box-resampled from the real 1024x1024 base-colour PNG in the
  GLB (sRGB-encoded bytes).

| Prim | Material | Source image | Vertices | Indices | Tris | Texture offset | Texture SHA-256 | Texture FNV-1a 64 |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| 0 | `MI_GKnight_Pants01` | `T_GothicKnight_Pants_D` | 3,246 | 16,374 | 5,458 | 273,440 | `bef3fee862a7c10a09e2ff31a6008b1f9d700077aa0e729e8aff18ca292948d8` | `0x4a80b1ad775c9c3a` |
| 1 | `MI_GKnight_Body01` | `T_GothicKnight_Body_D` | 5,554 | 27,126 | 9,042 | 999,552 | `1107fd36b78c90b10a09f0638752c97008cf6b4a403e4bc7b91f21b634f1ceb4` | `0x7ace840d9ea3a0a5` |
| 2 | `MI_GKnight_Helmet01` | `T_GothicKnight_Helmet_D` | 2,212 | 10,662 | 3,554 | 1,445,920 | `ad1010b3561de00143d616938e62096166dc7577d609eb4670ff6cfb80f7da85` | `0xde3b1b9bd478a843` |
| 3 | `MI_GKnight_Glove01` | `T_GothicKnight_Glove_D` | 5,770 | 31,572 | 10,524 | 2,203,632 | `abe5ed744d4ed2cc3ae4ed7eb0cf2e8cde3a818c6d03e0915b1496718015ef83` | `0x37301727361920d1` |

Source 1024x1024 PNG SHA-256 values and all offsets are recorded in
`mesh_manifest.json` (`sha256 0e49130f265e0264d4a26cf340f47c0f93580a61a069115b0d29b30c90ab06b4`,
5,474 B). The 256x256 downsample is a spike simplification to keep texture
memory and build output small; it is real game art, just lower resolution than
the source.

### Synthetic rig and pose (explicitly non-original)

Because the game ships no skeletal meshes or animations, weights and pose are
deterministic and clearly separated from the real mesh data:

* **Bones (parents before children):** `0 legs_pelvis_root` (root),
  `1 spine`, `2 chest`, `3 head`, `4 upperarm_L`, `5 upperarm_R`,
  `6 forearm_L`, `7 forearm_R`.
* **Weights** (`convert_asset.py:assign_weights`): smoothstep vertical bands on
  rest Y (`0.72..0.92` root->spine, `0.98..1.22` spine->chest, `1.48..1.64`
  chest->head) with lateral arm masks `|x|` in `0.17..0.30` between Y `0.70` and
  `1.56`; lower-arm fraction below Y `0.92..1.10` feeds forearm bones 6/7.
  At most 4 influences per vertex, renormalised; manifest reports
  `weight_sum_min = weight_sum_max = 1.0`.
* **Posed rotations** (`skinning_math.h:skeleton_rig`, local Euler XYZ about
  pivot): spine `(0.10, 0, 0.24)`, chest `(-0.08, 0.30, 0.10)`, head
  `(0.05, 0.45, -0.10)`, upper arm L `(0, 0, -0.72)`, R `(0, 0, 0.85)`,
  forearm L `(0.35, 0, 0.25)`, R `(0.35, 0, -0.25)` rad. Local pivot matrices
  are composed parent->child; rest pose sets every skin matrix to identity.
* **Camera/light** (shared by PS4 shader and host reference): eye
  `(0.48, 1.12, 3.55)`, centre `(0, 0.93, 0)`, up `(0, 1, 0)`, fovy 38 deg,
  near/far `0.1/20`, ambient `0.30`, diffuse `0.82`, light direction
  `normalize(0.45, 0.65, 0.75)`, clear bytes `(14, 17, 22, 255)`.
* **Constants layout** (`SkinConstants`, 608 B, verified by `static_assert`
  and PSBC uniform size): `view_proj` mat4 @0 (64 B), `bones[8]` mat4 @64
  (512 B), `params` vec4 @576 (ambient, diffuse), `light_dir` vec4 @592.

## GNM recipes and constants

All constants are from the OpenGNM headers used to build the sample
(`opengnm-psbc` work tree).

### Vertex fetch and user-data binding ABI

* Compiled input-usage slots (parsed from each `.sb` GNM stage header, checked
  by `build.py`):

| Shader | Usage type / slot / startreg / flags | Meaning |
| --- | --- | --- |
| `skinned_mesh.vert.sb` | `(0x12, 0, 2, 0)` | `SUBPTR_FETCHSHADER` -> VS user-data slot 2 |
| `skinned_mesh.vert.sb` | `(0x17, 0, 4, 0)` | `PTR_VERTEXBUFFERTABLE` -> VS user-data slot 4 |
| `skinned_mesh.vert.sb` | `(0x1c, 0, 8, 0)` | `PTR_RESOURCETABLE` -> VS user-data slot 8 |
| `skinned_mesh.frag.sb` | `(0x1c, 0, 2, 0)` | `PTR_RESOURCETABLE` -> PS user-data slot 2 |
| `clear.frag.sb` | `(0x1c, 0, 2, 0)` | `PTR_RESOURCETABLE` -> PS user-data slot 2 |

* `sceGnmDrawCmdSetPointerUserData(stage, slot, ptr)` binds at the SGPR start
  register equal to `slot`; `src/main.cpp` therefore binds:
  * VS slot 2 = fetch shader entry pointer (`fetch_mem_.mapped`);
  * VS slot 4 = `GnmBuffer[5]` vertex-buffer table (pos, normal, uv, joints,
    weights), each `sceGnmCreateVertexBuffer(vbase + field_offset, fmt, 64,
    vertex_count)` with `R32G32B32_FLOAT` @0/@12, `R32G32_FLOAT` @24,
    `R32G32B32A32_FLOAT` @32/@48;
  * VS slot 8 = 16-byte descriptor set holding one `GnmBuffer` const buffer
    (`sceGnmCreateConstBuffer(gpu_constants, 608)`, set 0 binding 0);
  * PS slot 2 (skinned) = 0x30-byte `{ GnmTexture tex; GnmSampler samp; }`;
  * PS slot 2 (clear) = 16-byte `{ GnmBuffer buf; }` wrapping the 4-float clear
    colour. Do **not** copy p60's PS slot-0 binding: this shader's compiled
    `PTR_RESOURCETABLE` startreg is 2.
* Fetch shader: built from the compiled VS tables via
  `sceGnmFetchShaderCalcSize` / `sceGnmCreateFetchShader` with
  `GnmFetchShaderCreateInfo{regs, vtxinputs=sceGnmVsShaderInputSemanticTable,
  numvtxinputs=vs->numinputsemantics, inputusages=
  sceGnmVsShaderInputUsageSlotTable, numinputusages=
  vs->common.numinputusageslots}`, then
  `sceGnmVsRegsSetFetchShaderModifier(&vs->registers, &results)`.
* Shader binaries: `sceGnmShaderBinaryGetMetadata` -> stage header blob and
  shader code blob in separate 256-byte-aligned `WC_GARLIC` direct-memory
  allocations, `sceGnmVsRegsSetAddress` / `sceGnmPsRegsSetAddress`, and
  `ps->registers.spibaryccntl = 0` (same as `load_stage()` in
  `ps4_gnm_device_ps4.cpp`).

### Patched `opengnm-psbc` (required for VS vertex inputs)

Unpatched `opengnm-psbc` does not compile vertex inputs through the fetch
shader prolog reliably for this VS: the generated prolog instruction called
`s[0:1]` instead of the fetch-shader SGPR pair, and `has_prolog` was not forced
for the VS. Patch `patches/psbc_vs_input_prolog.patch` changes only
`libpsbc/psbc_compile.c`:

1. sets `gfx_state.vs.has_prolog = true` for `MESA_SHADER_VERTEX` so inputs are
   VGPR args filled by `sceGnmCreateFetchShader`;
2. emits the prolog only when `ctx->rinfo->vs.has_prolog &&
   ctx->rargs->prolog_inputs.used`;
3. encodes `s_swappc_b64 s[0:1], s[fetch_sgpr:fetch_sgpr+1]` with `fetch_sgpr`
   from the prolog input's SGPR offset (here 2), keeping `s[0:1]` as the return
   address for the fetch shader's `s_setpc_b64 s[0:1]`.

Rebuild recipe used here (the repo's `scripts/ps4/opengnm/build_psbc.py` does
not apply this patch automatically):

```bash
# 1. Initial build clones the four pinned repos and builds unpatched psbc:
python scripts/ps4/opengnm/build_psbc.py --work-dir C:/dgps4-cache/ps4-tools/psbc-work \
  --out-dir C:/dgps4-cache/ps4-tools/psbc-dist --jobs 8 --cc gcc --cxx g++
# 2. Apply the committed patch to the opengnm-psbc checkout and rebuild:
cd C:/dgps4-cache/ps4-tools/psbc-work/opengnm-psbc
git apply C:/dgps4-a38/repo/tools/ps4/gnm_3d_sample/patches/psbc_vs_input_prolog.patch
C:/mingw64/bin/make.exe -j8
cp opengnm-psbc.exe C:/dgps4-cache/ps4-tools/psbc-dist/opengnm-psbc-patched.exe
```

Patched binary SHA-256:
`09a8f8cd9771d5bd11f0e62cec1f337e8c7224deb9d6bea6d59322a811c01144`.
Compiled VS verified by disassembly: `s_swappc_b64 s[0:1], s[2:3]`,
`s_mov_b32 s9, 0`, `s_load_dwordx4 s[0:3], s[8:9], 0x00`, and
`buffer_load_dwordx4 ... s[0:3]` loads at the 64-byte stride. `build.py` parses
the final `.sb` input-usage slots and fails if they differ from the table above.

### Shader pipeline and binaries

```bash
glslang -V --quiet -S <vert|frag> -o <file>.spv <file>.glsl
opengnm-psbc-patched -s <vertex|fragment> -f <file>.spv -o <file>.sb -4   # -4 = GFX7/base, -n = neo
python scripts/ps4/opengnm/validate_sb.py --sb-dir <sb_dir> \
  --allow-missing-required --target base --manifest shader-manifest.json
```

`opengnm-psbc` prints `Unsupported SPIR-V capability: SpvCapabilityShader (1)`
for each shader and exits 0; all three `.sb` files pass validation
(`--allow-missing-required` is only needed because the validator's required
list hard-codes five main-renderer shader names).

| Shader (`.sb`) | Stage | Size | SHA-256 | CRC32 | GCN code | PSSL codesize |
| --- | --- | ---: | --- | --- | ---: | ---: |
| `clear.frag.sb` | PS (`gnm_type=2`) | 240 B | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | `0xeb175efc` | 68 B | 176 |
| `skinned_mesh.vert.sb` | VS (`gnm_type=1`) | 1,396 B | `eea90962f7367898c8e0b050bfc2732b0b23fe273f499e84cf503a966f4530d0` | `0xff029afb` | 1,212 B | 1,332 |
| `skinned_mesh.frag.sb` | PS (`gnm_type=2`) | 316 B | `e772616c70a2e4974207f112a614b84368e4375eb74c6d0fa5762297b2ae33d5` | `0xecf01122` | 140 B | 252 |

`shader-manifest.json` (1,371 B) SHA-256:
`1c37b262da20cd70484e1bd9bcf9b4429f244af368f869c113e201db8a422495`.
All three `.sb` are staged under `app0/assets/shaders/` and land at
`/app0/assets/shaders/` on console.

### Texture upload, depth, render targets and viewport

* **Textures:** per primitive, `GnmTextureCreateInfo`: `format=GNM_FMT_R8G8B8A8_SRGB`,
  `texturetype=GNM_TEXTURE_2D`, `256x256`, `depth=1`, `pitch=256`,
  `nummiplevels=1`, `numslices=1`, `numfragments=1`,
  `tilemodehint=GNM_TM_DISPLAY_LINEAR_GENERAL`, `mingpumode=GNM_GPU_BASE`.
  `sceGnmCreateTexture` -> `sceGnmTexCalcByteSize` (must equal 262,144 B,
  checked) -> `sceGnmDirectMemoryAllocate(size, pow2_ceil(max(align,256)),
  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW)` -> flat `memcpy` ->
  `sceGnmTexSetBaseAddress` -> `sceGnmTexSetMemoryType(tex,
  GNM_MEMORY_READONLY, false)`. Top-row-first upload matches v=0 at the first
  row; real GLB UVs exceed 1.0, so the sampler uses `GNM_TEX_CLAMP_WRAP`.
* **Sampler:** clamp wrap X/Y/Z, bilinear min/mag, point mip/Z, `minlod=0`,
  `maxlod=0xfff`.
* **Colour targets:** `sceGpaFindOptimalSurface(GPA_SURFACE_COLORDISPLAY, 32,
  1, false, sceGnmGpuMode())` -> `sceGnmRtCreateColorTarget(GNM_FMT_R8G8B8A8_SRGB,
  512, 512, 1, 1, 1, props.tilemode, gpu, &size, &alignment)` -> direct memory
  `WC_GARLIC` -> `sceGnmRtSetBaseAddr` -> `sceVideoOutRegisterBuffers`
  (`A8B8G8R8_SRGB`, tiled, 16:9, pitch from `sceGnmRtGetPitch`). Three targets.
* **Depth target:** `GnmDepthRenderTargetCreateInfo{width=512, height=512,
  pitch=512, numslices=1, zfmt=GNM_Z_32_FLOAT, stencilfmt=GNM_STENCIL_INVALID,
  tilemodehint=GNM_TM_DEPTH_2D_THIN_64, mingpumode=GNM_GPU_BASE,
  numfragments=1, flags={0,0}}` -> `sceGnmCreateDepthRenderTarget` ->
  `sceGnmDrtCalcByteSize` -> direct memory (alignment power-of-two >= 256,
  checks 256-byte alignment) -> `sceGnmDrtSetZReadAddress` /
  `sceGnmDrtSetZWriteAddress`.
* **Viewport / Y orientation (bug found and fixed before final rebuild):**
  `skinning_math.h` uses OpenGL-style `mat_perspective_gl` (clip y up, z in
  `[-w,+w]`); host reference maps `sx=(ndc_x*0.5+0.5)*W`,
  `sy=(0.5-ndc_y*0.5)*H`, `z=0.5*ndc_z+0.5`. GNM window coordinates have the
  top-left origin, so `src/main.cpp:setup_viewport_canonical` sets
  `scale=(+W/2, -H/2, 0.5)`, `offset=(W/2, H/2, 0.5)`, `dmin=0`, `dmax=1`,
  `GnmViewportTransformControl` with scale/offset enabled,
  `perspectivedividexy=false`, `perspectivedividez=false`, `invertw=true`.
  The first cross-build used p60's positive `scale[1]` (p60's 2D vertices are
  y-down); that would have mirrored the 3D image vertically vs the host
  reference, so it was changed to negative `scale[1]` and fully rebuilt. This
  matches p80's cookbook (`negative scale.y`, `perspectivedivide=false`,
  `invertw=true`).
* **VideoOut/present:** `sceVideoOutOpen(0, BUS_MAIN, 0, nullptr)`,
  `sceVideoOutGetResolutionStatus`, `sceKernelCreateEqueue`,
  `sceVideoOutAddFlipEvent`, `sceVideoOutSetFlipRate(handle, 0)`.
  `sceGnmFlushGarlic` -> `sceGnmSubmitAndFlipCommandBuffers(1, &dcb,
  &dcb_bytes, nullptr, nullptr, handle, buffer, 1, frame)` ->
  `sceGnmSubmitDone`; flip events awaited with `sceKernelWaitEqueue` (500 ms
  timeout), at most 3 in flight, all drained before exit.
* **Command buffer:** `GNM_INDIRECT_BUFFER_MAX_BYTESIZE` (0x3ffffc), 64 KiB
  direct memory, `sceGnmCmdInit`; per frame `sceGnmCmdReset`,
  `sceGnmDrawCmdInitDefaultHardwareState`, `WaitUntilSafeForRendering`.
  Per-primitive constants, descriptor sets, vertex-buffer tables and clear
  colour are allocated inside the command buffer with `sceGnmCmdAllocInside`.
* **Static imports:** 63 undefined symbols, 36 `sce*`; `DT_NEEDED` =
  `libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`; 13 embedded
  markers checked (log prefix, `RESULT PASS/FAIL`, shader/asset/material names,
  source GLB SHA-256).

## Host CPU reference rasterizer (not PS4 execution)

`host_reference.cpp` includes the same `dgsm_container.h` and
`skinning_math.h`, rasterises the same 512x512 rest and posed frames with
perspective-correct interpolation, depth test, bilinear wrap sampling and
per-vertex Lambert shading, and writes PPM captures + `host_reference_stats.json`.
Built with MinGW g++ 14.2.0 (`g++ -O2 -std=c++17 -I. host_reference.cpp -o
host_reference`) and run:

```bash
host_reference.exe <cache>/analysis/p61/mesh.dat <cache>/analysis/p61
```

Observed output and stats (`RESULT PASS`, exit 0):

```text
host_reference: primitives=4 resolution=512x512
host_reference: rest  covered=29279 (11.17%) bbox=[165,66..325,460] mean_lum=0.4144
host_reference: posed covered=33582 (12.81%) bbox=[155,71..374,460] mean_lum=0.4106
host_reference: posed-vs-rest changed pixels=28846 (11.00%)
host_reference: RESULT PASS
```

| Capture | Bytes | SHA-256 |
| --- | ---: | --- |
| `rest_reference.ppm` | 786,447 | `ba39dee50f6a1c7e1515c4c686942d18244646bb58b8d73c8661270ece0ed8d2` |
| `posed_reference.ppm` | 786,447 | `88eedbcbf7ea48762f4da82b56f1c2916f2d9a8899b7741b354a9a5268198986` |
| `rest_reference.png` | 62,276 | `7fa00e218920d54d7d52c262e5894bfd4a663a30d2d627e028bf232b408ce30a` |
| `posed_reference.png` | 70,996 | `10bd1361728ea88b01a48c973ffea58d2922e8b4545aa63c871f3adaa8d13b858` |

Visual inspection (host, PNGs): the rest frame shows the upright armoured knight
centred on `#0e1116`; the posed frame shows clearly deformed torso/arms with the
same framing (28,846 changed pixels, 11.00% of the frame). The PPM hashes are
deterministic across reruns. These captures are host-only references for the
console image and are not committed (`C:\dgps4-cache\analysis\p61`).

## Build

### Reproducible builder

```bash
BUILD_RUN_ID=p61-a38-20261230 python tools/ps4/gnm_3d_sample/build.py \
  --out-dir <cache>/analysis/p61/build \
  --mesh-dir <cache>/analysis/p61 \
  --openorbis <openorbis-root> \
  --glslang <glslang> \
  --psbc <opengnm-psbc-patched.exe> \
  --opengnm-include <opengnm-work>/include \
  --libopengnm <opengnm-ps4>/libopengnm.a \
  --clangxx <clang++> --ld <ld.lld> --readelf <readelf>
```

`build.py` (re)creates `--out-dir`, fails fast on any verification mismatch
(exit 1, writes `status=failed`; usage errors exit 2), and runs:

1. **Asset lock:** `gen_asset_lock.py` verifies `mesh.dat` against
   `mesh_manifest.json`, writes scratch `asset_lock.h` and `asset-lock.json`.
2. **Shaders:** glslang -> patched `opengnm-psbc` (target `base`, `-4`),
   `validate_sb.py --allow-missing-required --manifest`, checks the manifest
   set/target and parses the exact GNM input-usage slots listed above; stages
   the three `.sb` under `app0/assets/shaders/`; writes `shader-compile.log`
   and `shader-validate.log`.
3. **Mesh:** verifies `mesh.dat` against the lock, stages it as
   `app0/assets/mesh.dat`, writes `asset-verify.log` with exact counts,
   offsets, texture FNV-1a 64 values and totals.
4. **Compile + link:** `clang++ --target=x86_64-pc-freebsd12-elf -fPIC
   -funwind-tables -D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__
   -isysroot <openorbis> ... -O2 -std=c++17 -Wall -Wextra -Wno-unused-parameter`
   (zero warnings), then `ld.lld -m elf_x86_64 -pie --script=<openorbis>/link.x
   --eh-frame-hdr -L<openorbis>/lib <crt1.o> -lc -lkernel -lc++
   <libopengnm.a> -lSceGnmDriver -lSceVideoOut`.
5. **ELF verification:** `readelf -h/-d/--dyn-syms`; checks ELF64/X86-64/DYN,
   the 3 `DT_NEEDED`, `>=30` `sce*` imports (observed 36), 16 required imports,
   13 embedded markers; writes the `readelf-*.txt` artifacts and
   `gnm_3d_sample.imports.txt`.
6. **fSELF + fake PKG:** `create-fself -in=<abs elf> -out=<abs oelf>
   -eboot=<abs eboot> --paid 0x3800000000000011`; checks `oelf` ELF magic,
   `eboot` magic `4f153d1d`, `readoelf -h` (`SCE Executable`, `EM_X86_64`).
   Stages `eboot.bin`, `app0/assets` -> `assets/`, OpenOrbis hello_world
   `sce_sys/about/right.sprx`, `sce_module/libc.prx`, `libSceFios2.prx`, and a
   procedural icon from `scripts/ps4/ci/make_ps4_icon.py` (never game art).
   Builds SFO + GP4 with `scripts/ps4/build_pkg.py` (pins
   `<volume_ts>2025-01-01 00:00:00</volume_ts>`), runs `PkgTool.Core pkg_build`
   and `pkg_validate` and requires exactly 28 `[OK]` and no `[FAIL]`.
7. Writes `build-info.txt`, `run-manifest.json` (schema
   `dg.ps4-gnm-3d-sample-run/1`), `SHA256SUMS.txt` (all non-scratch files
   except itself); removes `.scratch` unless `--keep-scratch`.

Options/env: `--scratch-dir`, tool-path overrides `--create-fself PATH` and
`--readoelf PATH`, `--shader-target base|neo`, `--skip-pkg`, `--keep-scratch`;
`OO_PS4_TOOLCHAIN`/`OPENORBIS_ROOT`, `GLSLANG_VALIDATOR`, `PSBC`,
`OPENGNM_INCLUDE`, `LIBOPENGNM`, `PS4_CXX`, `PS4_LD`, `PS4_READELF`.
`run_id` comes from `BUILD_RUN_ID`/`GITHUB_RUN_ID`, else `local`. `build.py`
requires `.NET` settings for `PkgTool.Core` (`DOTNET_ROLL_FORWARD=Major`,
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`), set internally.

### Tool versions used

Host: Windows-2022Server-10.0.20348-SP0 (AMD64), Python 3.12.10, OpenOrbis
v0.5.4 (`C:\dgps4-cache\ps4-tools\extract\OpenOrbis\PS4Toolchain`), glslang
16.7.0, clang 20.1.8, LLD 20.1.8, GNU readelf 2.44, patched `opengnm-psbc`
SHA-256 `09a8f8cd...`, `libopengnm.a` (440,932 B) SHA-256
`fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.

### Host build artifacts (run id `p61-a38-20261230`)

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `gnm_3d_sample.elf` | 1,036,376 | `e4f13e538162489f6fc08c92d144e9e3801151531baef086a279f9d4d3e2dee8` |
| `gnm_3d_sample.oelf` | 1,078,216 | `84ba097bef0ec0d471080e5410a754280f04b51e379f51a63a84ef30fed1c09f` |
| `gnm_3d_sample.eboot.bin` | 734,176 | `834d9bd3115c70dfe9abd36cc5af2dec204991d5033eb8848f4de4b946887b9c` |
| `IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `7585106ca736058d82dd4119a98472ddbf0e1f67e0fc9e7eff70b25ccd700144` |
| `app0/assets/mesh.dat` | 2,465,776 | `f4b0736e934bf38164ec7b19be8d5a3c08f1ddbbc71c1930441ac835116c9db4` |
| `app0/assets/shaders/clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` |
| `app0/assets/shaders/skinned_mesh.vert.sb` | 1,396 | `eea90962f7367898c8e0b050bfc2732b0b23fe273f499e84cf503a966f4530d0` |
| `app0/assets/shaders/skinned_mesh.frag.sb` | 316 | `e772616c70a2e4974207f112a614b84368e4375eb74c6d0fa5762297b2ae33d5` |
| `asset-lock.json` | 2,636 | `4f196314e80212a315ed216af0a77f912fa0293c1abcdc0e9ce45b421e5378c1` |
| `shader-manifest.json` | 1,371 | `1c37b262da20cd70484e1bd9bcf9b4429f244af368f869c113e201db8a422495` |
| `SHA256SUMS.txt` (29 entries) | 2,605 | `0cd1c9613a559e06d7f07ad3d4ad781b7bd419f040728d8005a8e4fced8381b6` |

`build-info.txt` records: `status=ok`,
`run_id=p61-a38-20261230`, `title_id=DGOD00006`,
`content_id=IV0000-DGOD00006_00-DRUNKENGODDESS00`, `mesh_primitives=4`,
`mesh_vertices=16782`, `mesh_indices=85734`, `mesh_triangles=28578`,
`mesh_bones=8`, `mesh_rig_synthetic=1`, `mesh_pose_synthetic=1`,
`gnm_3d_sample_imports=63`, `gnm_3d_sample_sce_imports=36`,
`fake_pkg_validate_ok_checks=28`, `console_run_pending=1`,
`console_run_status=pending (no PS4 hardware in build environment; run on
console per docs/ps4/gnm_3d_spike.md)`.

### Determinism

Two consecutive full builds into the **same** `--out-dir` with the same tool
versions, env and `BUILD_RUN_ID=p61-a38-20261230` produced identical 29-line
`SHA256SUMS.txt` (`sha256 0cd1c961...`, 0 differing lines; 32 `CHECK OK` each;
28 `[OK]` / 0 `[FAIL]` in `pkg-build.txt`). Caveat (same as p60):
`create-fself` embeds the absolute `-in=` ELF path into `.oelf`/`eboot.bin` and
the PKG embeds that eboot; those are byte-identical only for the same output
path. The ELF, `.sb`, `mesh.dat` and staged `app0/assets` tree are
path-independent; logs echo command lines and paths, and `run-manifest.json` /
`build-info.txt` include the run id.

### CI status

`.github/workflows/build-ps4.yml` on `main` currently has `ps4-samples`,
`ps4-runtime`, `ps4-cross-compile`, `ps4-gnm` and `ps4-full-package` jobs
(p60's `ps4-gnm-2d-sample` job lives on its unmerged branch). No p61 CI job is
added here because the sample consumes `mesh.dat` derived from the original
extracted `SM_GothicKnight01.glb` (2.47 MB containing real game texture pixels)
which cannot be committed and is not in a published release bundle. The
committed `build.py` + `convert_asset.py` + this document are the full
reproduction path from the extracted cache; a Linux CI job becomes
straightforward once the derived payload is supplied as a release artifact/CI
input (or CI is allowed to run from a cached original extraction).

## Memory budget and PS4 constraints

Estimated direct-memory footprint (host calculation; exact render-target,
depth, fetch and shader allocation sizes are printed by the console run and
should be recorded):

| Allocation | Request | Notes |
| --- | ---: | --- |
| Mesh container (`mesh_mem_`) | 2,465,776 B | 64 KiB alignment -> 2,490,368 B direct; includes vertices, indices and all 4 textures as staged, uploaded once |
| 4 textures (`textures_[].mem`) | 4 x 262,144 = 1,048,576 B | 256x256 RGBA8 sRGB, display-linear, WC_GARLIC; per-texture `align` logged |
| 3 colour RTs | ~3 x 1,048,576 = 3,145,728 B | 512x512 sRGB tiled; actual `size/align/tilemode/pitch` logged on console |
| Depth RT | ~1,048,576 B | 512x512 Z32 thin64, HTile off; actual `sceGnmDrtCalcByteSize` logged |
| Command buffer | 4,194,300 B (`0x3ffffc`) | 64 KiB alignment -> 4,194,304 B; holds all per-frame and per-primitive command/embedded data |
| EOP label | 64 B | 64-byte aligned direct memory |
| Shader stage+code (6 allocs) + fetch shader | small (<~8 KiB) | 256-B aligned; `.sb` files total 1,952 B; exact sizes logged (`header_bytes`, `code_bytes`, `fetch shader bytes`) |
| **Direct memory total** | **~11.4 MiB** | plus small shader/fetch padding/alignment; well within PS4 direct-memory budget |

Transient CPU heap: `std::vector` reading `mesh.dat` peaks at 2,465,776 B
during init (freed when `load_mesh_and_textures` returns), plus small shader
blob vectors. Total runtime footprint is roughly 12 MiB direct + ~2.4 MiB
transient heap, excluding libc/ELF overhead. Other constraints: 512x512
single-colour-target pass, no mipmaps (point mip filter, bilinear min/mag),
256x256 textures downsampled from 1024x1024 for the spike, GFX7/base shader
target, HTile disabled, and no production renderer integration. GPU execution
of the patched-PSBC `.sb`, fetch prolog, viewport sign, depth target and
texture upload remains unverified until run on a PS4.

## Console runbook (PENDING - no PS4 hardware in the build environment)

None of the steps below have been executed; treat every console outcome
(stdout capture path, pixel output, flip behaviour) as unverified until
observed on hardware.

### 0. Prerequisites

* PS4 on a homebrew-capable firmware with GoldHEN (or equivalent) loaded at
  XMB, on the same LAN as the build/analysis host; FTP (default 2121) and Klog
  (TCP 3232) reachable (see `docs/ps4/device_run_checklist.md`,
  `docs/ps4/device_testing.md`).
* Build output directory containing the artifacts listed above (from a local
  build with `BUILD_RUN_ID` set, or CI artifact if a job is added).
* Verify `sha256sum -c SHA256SUMS.txt` inside the output directory and record
  `build-info.txt`, `run_id=p61-a38-20261230`, and the PKG SHA-256.

### 1. Start log capture before launching

```bash
python scripts/ps4/device/ps4_log_capture.py <console-ip> --port 3232 \
  --out run-p61/logs/klog.log --seconds 180 --json
```

Keep it running from before install/launch through the sample's exit.

### 2. Install the fake PKG

```bash
python scripts/ps4/device/ps4_ftp.py put <console-ip> \
  IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg \
  /data/pkg/IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg --anonymous --makedirs --json
```

On the console, open the Package Installer (GoldHEN / Debug Settings menu),
install `/data/pkg/IV0000-DGOD00006_00-DRUNKENGODDESS00.pkg`, and confirm that
**Drunken Goddess PS4 GNM 3D Skinning Sample** appears on the XMB. This is an
unsigned fake-PKG signed homebrew package, not a retail-signed PKG.

### 3. Launch and capture stdout (`RESULT PASS`)

Launch **Drunken Goddess PS4 GNM 3D Skinning Sample** from the XMB. Homebrew
`printf` output is expected on Klog (confirm on device); with defaults
(`--frames 2`, `hold_ms=0`) the sample renders/flips 2 frames and exits 0.
Expected stdout sequence (ellipses are runtime values such as shader header/
code sizes, surface align/pitch/tilemode and DCB bytes; all other text should
match):

```text
gnm-3d-sample: starting p61 GNM 3D sample: asset_dir=/app0/assets frames=2 hold_ms=0
gnm-3d-sample: shader clear.frag.sb header_bytes=... code_bytes=... OK
gnm-3d-sample: shader skinned_mesh.vert.sb header_bytes=... code_bytes=... OK
gnm-3d-sample: shader skinned_mesh.frag.sb header_bytes=... code_bytes=... OK
gnm-3d-sample: fetch shader bytes=... sgprs=... vgprcompcnt=... OK
gnm-3d-sample: loaded asset mesh.dat bytes=2465776 fnv1a64=0x8c2cbb927e4d2b72 OK
gnm-3d-sample: mesh SM_GothicKnight01 source_sha256=fdbaceaa67f7c94ddd52c57ad112bbdb77a20b5162982254c1eeb0022fec468a primitives=4 vertices=16782 indices=85734 triangles=28578 bones=8 OK
gnm-3d-sample: mesh prim 0 material=MI_GKnight_Pants01 image=T_GothicKnight_Pants_D vertices=3246 indices=16374 triangles=5458
gnm-3d-sample: texture prim 0 MI_GKnight_Pants01 256x256 RGBA8_SRGB gnm_bytes=262144 align=... fnv1a64=0x4a80b1ad775c9c3a OK
gnm-3d-sample: mesh prim 1 material=MI_GKnight_Body01 image=T_GothicKnight_Body_D vertices=5554 indices=27126 triangles=9042
gnm-3d-sample: texture prim 1 MI_GKnight_Body01 256x256 RGBA8_SRGB gnm_bytes=262144 align=... fnv1a64=0x7ace840d9ea3a0a5 OK
gnm-3d-sample: mesh prim 2 material=MI_GKnight_Helmet01 image=T_GothicKnight_Helmet_D vertices=2212 indices=10662 triangles=3554
gnm-3d-sample: texture prim 2 MI_GKnight_Helmet01 256x256 RGBA8_SRGB gnm_bytes=262144 align=... fnv1a64=0xde3b1b9bd478a843 OK
gnm-3d-sample: mesh prim 3 material=MI_GKnight_Glove01 image=T_GothicKnight_Glove_D vertices=5770 indices=31572 triangles=10524
gnm-3d-sample: texture prim 3 MI_GKnight_Glove01 256x256 RGBA8_SRGB gnm_bytes=262144 align=... fnv1a64=0x37301727361920d1 OK
gnm-3d-sample: videoout open handle=... display=...
gnm-3d-sample: render target 0 bytes=... align=... pitch=... tilemode=0x...
gnm-3d-sample: render target 1 bytes=... align=... pitch=... tilemode=0x...
gnm-3d-sample: render target 2 bytes=... align=... pitch=... tilemode=0x...
gnm-3d-sample: depth target 512x512 GNM_Z_32_FLOAT htile=off bytes=... align=... OK
gnm-3d-sample: targets 512x512 GNM_FMT_R8G8B8A8_SRGB tiled x3 registered
gnm-3d-sample: init OK
gnm-3d-sample: frame 0 buffer=0 pose=rest draw_calls=4 triangles=28578 dcb_bytes=...
gnm-3d-sample: submit flip frame=0 buffer=0 arg=0 OK
gnm-3d-sample: frame 1 buffer=1 pose=posed draw_calls=4 triangles=28578 dcb_bytes=...
gnm-3d-sample: submit flip frame=1 buffer=1 arg=1 OK
gnm-3d-sample: flips submitted=2 completed=2
gnm-3d-sample: frames=2 flips=2 primitives=4 vertices=16782 indices=85734 triangles=28578 bones=8 textures=4 shaders=3
gnm-3d-sample: RESULT PASS
```

**Pass criteria:** captured Klog contains `gnm-3d-sample: init OK`,
`gnm-3d-sample: flips submitted=2 completed=2`,
`gnm-3d-sample: frames=2 flips=2 primitives=4 vertices=16782 indices=85734 triangles=28578 bones=8 textures=4 shaders=3`
and `gnm-3d-sample: RESULT PASS`; no `gnm-3d-sample: ERROR:` line; no crash or
hang before exit. Archive the Klog excerpt with artifact hashes.

### 4. Visual capture (recommended: held loose-ELF run)

The default PKG run shows only 2 frames (~33 ms at 60 Hz), too short for a
reliable screenshot. For a visual check, launch the same ELF with arguments via
the console's homebrew ELF loader/payload path (mechanism depends on the
installed GoldHEN/loader; confirm on device):

1. Upload `gnm_3d_sample.elf` to `/data/gnm-3d-sample/gnm_3d_sample.elf` and
   `app0/assets/{mesh.dat,shaders/}` to `/data/gnm-3d-sample/assets/` with
   `ps4_ftp.py put --makedirs`; verify the uploaded hashes still match the
   table above.
2. Launch:
   `gnm_3d_sample.elf --asset-dir /data/gnm-3d-sample/assets --frames 120 --hold-ms 16`
   (or set `GNM_3D_SAMPLE_ASSET_DIR`). This renders 120 frames alternating
   rest/posed with a 16 ms hold (~2 s on screen).
3. Capture the TV output (capture card / PS4 Share screenshot / camera) while
   running; archive the image.

Expected image (derived from shader + viewport math, **not yet observed on
console**): `#0e1116` background, upright armoured Gothic Knight centred in
the 512x512 frame, alternating rest and synthetic posed frames (torso twist,
arms raised/rotated). Compare against the host reference captures
(`rest_reference.png`, `posed_reference.png`, hashes above); note that a 512x512
buffer is scaled to the display resolution by VideoOut registration. If the
image is upside-down, `setup_viewport_canonical`'s negative `scale[1]` or the
host projection convention was altered - check before filing any pipeline bug.

### 5. Failure diagnosis

| Symptom | Likely cause / next probe |
| --- | --- |
| `ERROR: init failed: cannot read shader binary ...` / `cannot read asset ...` | `/app0/assets` not staged in the PKG/loose dir or wrong `--asset-dir`; verify `mesh.dat` bytes/FNV and `.sb` hashes |
| `asset lock mismatch` / `DGSM v1 structural validation` / `texture fnv1a64 mismatch` | corrupted/truncated `mesh.dat` in transfer, or `asset_lock.h` out of sync with the staged `mesh.dat`; regenerate lock + rebuild |
| `not a valid shader binary` / `wrong stage type` | `.sb` corrupted or built for wrong target (`base` vs `neo`); check `shader-manifest.json` hashes and CRC32 |
| `sceGnmFetchShaderCalcSize` / `sceGnmCreateFetchShader` failure | compiled VS input-usage slots differ from the expected ABI; confirm the patched `opengnm-psbc` was used and inspect `shader_abi_*` checks |
| `GNM surface size mismatch` | texture layout/format or size rule changed; record `gnm_bytes` vs expected 262,144 |
| direct-memory allocation failure | sample needs ~11.4 MiB direct + ~2.4 MiB transient heap; close other apps, retry; record the failing allocation stage and error code |
| `sceVideoOutOpen` / `sceGpaFindOptimalSurface` / `sceGnmRtCreateColorTarget` failure | VideoOut/GPU mode unavailable in loader context; capture return codes and display status |
| `sceGnmSubmitAndFlipCommandBuffers failed` / `sceGnmSubmitDone failed` | GPU command error; verify `init OK` preceded it, save full Klog and `dcb_bytes` from the frame line |
| `flip wait timed out` / `flip count mismatch` | flip events not delivered within 500 ms; inspect VSync/VideoOut state; ensure no loader overlay interferes |
| Image upside-down or mirrored | viewport sign regression (must be `scale=(+256,-256,0.5)`, `offset=(256,256,0.5)`, `perspectivedividexy/z=false`, `invertw=true`) or render-target row orientation |
| Image all background or black | check clear constant sRGB linearisation / PS slot 2 binding, shader fetch prolog, depth clear/test, and texture upload; record full Klog |
| No `RESULT PASS` in Klog | confirm stdout routing for the loader; fall back to launching the ELF via payload with stdout redirected, or capture serial/Klog with the exact expected lines above |
| Exit 64 + `unknown or incomplete argument` | invalid CLI flags (`--frames` 1..1000, `--hold-ms` 0..60000) or missing `--asset-dir` value |

### 6. Recording the result

Follow `docs/ps4/device_testing.md` / `device_run_checklist.md`: attach Klog
excerpt with `gnm-3d-sample: RESULT PASS`, screenshot/capture (including both
rest/posed if possible), `SHA256SUMS.txt` and `pkg-build.txt`, and record the
console model/firmware/GoldHEN version. Only after that evidence exists should
`console_run_pending` be flipped to `0` and a console-PASS row recorded.

## Open items / next steps

* **Console execution** - run the runbook on PS4 hardware and record Klog,
  visual capture, allocation logs and exit status. Until then GPU execution is
  console-PENDING.
* **CI job** - add `ps4-gnm-3d-sample` once the derived `mesh.dat` is available
  as a pinned release/CI input (not committed) or as part of the p60/p23 asset
  bundle work; `build.py` is already deterministic and fail-fast for CI.
* **Real game 3D integration (p23/p67/p24/p79)** - the shipping game has no
  skeletal assets; production StaticMesh rendering should reuse the fetch-shader
  ABI, negative-Y viewport, depth/RT recipe and patched-PSBC requirements
  documented here, with real materials/textures at source resolution and tiled
  uploads (p24). The synthetic rig is only a skinning-path spike, not game
  animation.
* **Shader bank (p67)** - align VS input/constant/PS resource layouts with the
  shared shader bank; fold the patched PSBC prolog fix into
  `scripts/ps4/opengnm/build_psbc.py` so every build gets the corrected fetch
  call and slot metadata.
* **Path-independent packaging** - if cross-directory byte-identical
  `.oelf`/`eboot`/PKG hashes are required, normalize the ELF path embedded by
  `create-fself` (same caveat as p60).

## References

* `tools/ps4/gnm_3d_sample/README.md` - quick usage/build reference.
* `reports/tasks/p61.md` - task report with commands, hashes, counts, failures.
* `docs/ps4/real_port_plan.md`, `docs/ps4/fleet_roles.md`,
  `docs/ps4/device_run_checklist.md`, `docs/ps4/device_testing.md`.
* `src/render/ps4/ps4_gnm_device_ps4.cpp`, `src/render/ps4/gnm_backend.cpp` -
  repo GNM backend sequences mirrored by the sample.
* `scripts/ps4/opengnm/validate_sb.py`, `scripts/ps4/build_pkg.py`,
  `scripts/ps4/ci/make_ps4_icon.py` - shared validation/packaging helpers.
