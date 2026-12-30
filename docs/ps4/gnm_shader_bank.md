# PS4 GNM shader bank (task p67)

Status: **host-compiled and deterministically validated; console-PENDING**.

This document is the ABI and runtime contract for the complete PS4 GNM shader
bank under `src/render/ps4/shaders/`. It supersedes the 5-shader s08 subset in
`docs/ps4/shaders.md` (kept as a historical runbook). All 37 `.sb` binaries are
built from GLSL 450 through `glslang 16.7.0` and the pinned, DG_P67-patched
`opengnm-psbc`, then validated by `scripts/ps4/opengnm/validate_sb.py`.
**No PS4 hardware was executed for this task**; the runtime binding changes in
`src/render/ps4/ps4_gnm_device_ps4.cpp` are syntax-checked against the OpenGNM
headers only and remain to be exercised on a console.

The deterministic manifest of the validated binaries is committed at
`analysis/rendering/gnm_shader_bank_manifest.json` (small JSON, hashes and
layouts only; no `.sb` or `.spv` binaries are committed).

## 1. Scope and source relationship

* The bank is real GNM shader code compiled to real PS4 `.sb` containers; it is
  **not** a clean-room placeholder and it does not synthesise assets.
* UE 5.8 ships cooked D3D/Vulkan PSO bytecode, not GNM binaries, so the port
  needs its own GNM shaders. These shaders render the original recovered
  textures, fonts, vertex data and render-state values with baseline lighting
  and post-processing. Material-graph/PBR parity with the original UE5
  materials is a later step; the `params.x/y` roughness/metallic slots are
  reserved for it. Nothing here claims recovered UE5 material math.
* GNM GLSL sources: 15 files (plus the 4 Vulkan/RADV-only sources
  `triangle.vert/frag`, `ui.vert/frag` in the same directory).
  `compile_shaders.py` runs 41 GLSL->SPIR-V builds in total: 37 GNM `.sb`
  outputs (including 12 `dg_mesh` builds per stage) and 4 Vulkan/RADV builds
  that are not fed to PSBC.

| Family | GLSL sources | `.sb` outputs | Purpose |
| --- | --- | --- | --- |
| Core | `clear.frag`, `dg_2d.vert`, `dg_2d.frag`, `tri_static.vert`, `tri_static.frag` | 5 | Clear, 2D textured batch (existing p60/s06 path), static vertex-pull triangle |
| UI | `dg_ui.vert/frag` | 2 | Textured UI quad: uv rect, tint, texture, optional alpha clip |
| Text | `dg_text.vert/frag` | 2 | Bitmap atlas or SDF glyph atlas (`DgUiParams.clip.z` mode switch) |
| Flipbook | `dg_flipbook.vert/frag` | 2 | Sprite-sheet sub-rect applied in VS, tint/clip in FS |
| Post-process | `dg_postprocess.vert/frag` | 2 | Fullscreen 4-texture + 24-LUT grade/vignette/depth pass |
| Mesh | `dg_mesh.vert`, `dg_mesh.frag` | 24 (2 skinning x 6 materials x vert/frag) | Static/skinned x lit, masked, unlit, translucent_lit, translucent_unlit, additive |

Mesh permutation defines (`compile_shaders.py`):

| Material | `DG_LIT` | `DG_ALPHA_CLIP` | `DG_TRANSLUCENT` | `DG_ADDITIVE` | Output / expected pipeline blend |
| --- | --- | --- | --- | --- | --- |
| `lit` | 1 | 0 | 0 | 0 | straight alpha rgb; blend NONE/ONE, depth test+write |
| `masked` | 1 | 1 | 0 | 0 | straight alpha; compile-time discard at `clip.x`; NONE/ONE |
| `unlit` | 0 | 0 | 0 | 0 | straight alpha; NONE/ONE |
| `translucent_lit` | 1 | 0 | 1 | 0 | premultiplied rgb `* base.a`; blend ONE/ONE_MINUS_SRC_ALPHA, no depth write |
| `translucent_unlit` | 0 | 0 | 1 | 0 | premultiplied rgb; ONE/ONE_MINUS_SRC_ALPHA |
| `additive` | 0 | 0 | 0 | 1 | premultiplied rgb, alpha 0; blend ONE/ONE (alpha unchanged) |

`DG_SKINNED` is only emitted on the vertex stage (`0` static, `1` skinned). As a
consequence the 6 material `.vert.sb` files for one skin are byte-identical,
and the static/skinned fragment stages for one material are byte-identical.
This is expected (the pipeline selects a VS/FS pair); every `.sb` still exists
under its own material name. `dg_ui.vert.sb` and `dg_text.vert.sb` are also
identical builds kept as separate names so text-specific VS changes stay local.

## 2. Toolchain, PSBC patches and reproducibility

Pinned inputs (unchanged from s08): `PS4-OpenGNM/opengnm-psbc`
`28697f007862427ebec54388ec972ce6e3545912`, `PS4-OpenGNM/opengnm`
`4b295ca54c82c83acf308d1c646a2dfa9ae57350`, SPIRV-Headers
`ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e`, Vulkan-Headers
`b32b336a4e540ca06c830c48deee337b6f5bca20`, Khronos glslang 16.7.0.

`scripts/ps4/opengnm/build_psbc.py` applies four patches (build-info records
them; each patch is marker-checked and idempotent, and a pin bump fails loudly
if the upstream snippet is missing):

* `binary_io` (`cmd/psbc/main.c`): open SPIR-V input / `.sb` output in binary
  mode (Windows text mode otherwise truncates on 0x1A).
* `DG_P67_VS_PROLOG` (`libpsbc/psbc_compile.c`): set
  `gfx_state.vs.has_prolog = true` for vertex shaders after
  `gfx_state.ps.has_epilog = false`. Stock PSBC lowers every vertex attribute
  to zero because `radv_use_vs_prolog()` is false; this enables the real
  fetch-shader prolog.
* `DG_P67_SWAPPC_TARGET` (`libpsbc/psbc_compile.c`): the prepended prolog's
  `s_swappc_b64` word was hard-coded `0xbe802100` (target `s[0:1]`, the return
  address pair). It now targets the SGPR pair of `prolog_inputs` allocated for
  `SUBPTR_FETCHSHADER` (`0xbe802100 | (prolog_sgpr & 0xff)`).
* `DG_P67_VS_SEMANTIC_LOCATIONS` (`libpsbc/psbc_compile.c`): vertex input
  semantics iterate `location` over `vs_inputs`, skipping locations not set in
  `inputs_read`, instead of iterating only `popcount(inputs_read)`. This keeps
  `GnmVertexInputSemantic.semantic`/vgpr mapping correct when a shader skips
  attribute locations; the runtime fetch table then consumes attributes in
  emitted order (see section 6).
* Windows link additionally uses `LDFLAGS=-lm -lpthread -Wl,--no-insert-timestamp`.

Why not a pull-based vertex-shader workaround? A chat proposal suggested
reading vertices through `buffer_load` with `gl_VertexIndex` to avoid patching
PSBC. That discards the real attribute fetch path, requires a custom per-shader
vertex layout and blocks reusing the runtime fetch-shader path. Patching PSBC
restores the intended GNM fetch path (`SUBPTR_FETCHSHADER` +
`PTR_VERTEXBUFFERTABLE`) and keeps normal GLSL `layout(location = N) in`
attributes. Build-info from the local host build:

```text
opengnm-psbc host CLI build (scripts/ps4/opengnm/build_psbc.py)
binary: opengnm-psbc.exe
size: 91372661
sha256: b44956894dc7823e1a6c73d6bcc445acc329a0cd715a7f17edc15e1da57abbc8
patches: main.c binary_io; psbc_compile.c DG_P67 (vs_prolog_fetch_shader, swappc_target, vs_semantic_locations)
```

This host binary hash differs from the historical Linux CI PSBC hash
(`4a7eeb84...`) because the binary now contains the DG_P67 patches; CI rebuilds
PSBC from the same pinned sources with `build_psbc.py`.

Reproducibility evidence (Windows host, glslang 16.7.0, patched PSBC):
independent compile directories `work/p67final1`/`work/p67final2` and fresh
re-verification runs `work/p67verify1`/`work/p67verify2` were compiled with
identical command lines; all **37 `.sb` files are byte-identical** across every
run (total 26,096 bytes; SHA-256 set equals
`analysis/rendering/gnm_shader_bank_manifest.json`) and `validate_sb.py` exits
0 on all 37. The final patched `opengnm-psbc.exe` was built from
`work/psbc-work-clean` via `build_psbc.py`: `work/p67_build_psbc.log` records
the three DG_P67 markers already present, the build-info hash matches the
binary (`b449...`), and `work/psbc-clean-build.log` records the pinned fetch
(an earlier build before the third patch; binary `66f0...`). Linux CI
determinism/build is the existing `ps4-gnm` workflow job
(`scripts/ps4/ci/build-ps4-gnm.sh`) and was not run locally.

## 3. `.sb` container layout and input-usage slot parsing

Offsets in each `.sb`:

| Offset | Content |
| --- | --- |
| `0x00` | PSSL header (0x24 bytes; version 0.4, code type 1 = ISA) |
| `0x24` | `GnmShaderFileHeader` (0x10 bytes): magic `Shdr` (`0x72646853`), stage type at `0x2c`, target GPU mode at `0x2f` |
| `0x34` | `GnmVsShader` (0x28 bytes) or `GnmPsShader` (0x3c bytes); word 0 bits 24..31 = `numinputusageslots` |
| `0x34 + 0x28` (VS) / `0x34 + 0x3c` (PS) | `GnmInputUsageSlot[]`, 4 bytes each (`usagetype`, `apislot`, `startregister`, `flags`) |
| after slots | VS vertex-input semantics (`GnmVertexInputSemantic`, one per `numinputsemantics`), exports; VS exports/PS inputs are matched at draw time |
| before `OrbShdr` | GCN shader code (length from `OrbShdr` word at `+8`, bits 8..31) |
| `OrbShdr` | `GnmShaderBinaryInfo` (0x1c bytes), followed by zero padding (28 bytes for the current size class) |

`OrbShdr` fields used by the validator: byte 12 `chunkusagebaseoffsetdwords`,
byte 13 `numinputusageslots`, word at `+8` length, words at `+16/+20` shader
hash, word at `+24` PS4 CRC32.

**Caveat found during p67:** PSBC stores `chunkusagebaseoffsetdwords` in a
`uint8_t`, so for the skinned mesh vertex shader the true distance from the
slot table to `OrbShdr` (304 dwords) is truncated to 48 (`0x30`) and cannot be
used to locate the slot table. OpenGNM's own metadata reader
(`sceGnmShaderBinaryGetMetadata`) and
`sceGnmVsShaderInputUsageSlotTable`/`sceGnmPsShaderInputUsageSlotTable` use the
contiguous layout directly after the fixed stage header. `validate_sb.py`
therefore parses slots at `0x34 + stage_header_size` and additionally checks
that the `OrbShdr` byte equals the true distance modulo 256.

## 4. Input-usage slot map (validated from the `.sb` files)

Usage types: `0x12 SUBPTR_FETCHSHADER`, `0x17 PTR_VERTEXBUFFERTABLE`,
`0x1c PTR_INDIRECTRESOURCETABLE` (OpenGNM `GnmShaderInputUsageType`). All
shaders are set-0 only; no shader uses `PTR_CONSTBUFFERTABLE` or inline user
data.

| Shaders | Required input-usage slots (in order) |
| --- | --- |
| `clear.frag`, `dg_2d.frag`, `dg_ui.frag`, `dg_text.frag`, `dg_flipbook.frag`, `dg_postprocess.frag`, all 12 mesh `.frag` | `PTR_INDIRECTRESOURCETABLE@2` |
| `dg_2d.vert`, `dg_ui.vert`, `dg_text.vert` | `SUBPTR_FETCHSHADER@2`, `PTR_VERTEXBUFFERTABLE@4` |
| `dg_flipbook.vert` | `SUBPTR_FETCHSHADER@2`, `PTR_VERTEXBUFFERTABLE@4`, `PTR_INDIRECTRESOURCETABLE@8` |
| all 12 mesh `.vert` | `SUBPTR_FETCHSHADER@2`, `PTR_VERTEXBUFFERTABLE@4`, `PTR_INDIRECTRESOURCETABLE@8` |
| `tri_static.vert`, `dg_postprocess.vert` | none (attribute-less fullscreen from `gl_VertexIndex`; no fetch shader, no descriptor table) |
| `tri_static.frag` | none (PS input comes from VS interpolants only; no descriptor table) |

`validate_sb.py` enforces this exact list per shader. The manifest records each
slot's `usagetype`, `usage`, `apislot`, `startregister`, `flags`,
`input_usage_slot_offset`, `orbshdr_chunk_offset_dwords`,
`num_input_semantics`, `num_export_semantics` and `descriptor_set0`.

`numinputsemantics` / `numexportsemantics` (from the stage header): `dg_2d.*`,
`dg_ui.*`, `dg_text.*`, `dg_flipbook.*` = VS 3 inputs / 2 exports, FS 2 inputs;
`clear.frag` = 0/0; `dg_postprocess.*` = 0/0; `tri_static.vert` = 0 in / 1 out,
`tri_static.frag` = 1 in; mesh static VS = 4 inputs / 4 exports, skinned VS = 6
inputs / 4 exports, mesh FS = 4 inputs / 0 exports (values are in the manifest).

## 5. Descriptor set 0 ABI

Rules verified from PSBC's descriptor output and the compiled slot tables:

* Only descriptor **set 0** is supported. `layout(set = 1, ...)` fails PSBC:
  `psbc: t uses descriptor set 1, only set 0 is supported` /
  `Shader compilation failed: SPIR-V to NIR compilation failed` (exit 1, no
  `.sb`). `validate_sb.py` therefore checks set-0 layouts only.
* Binding `N` is placed at byte offset `N * 64` in the descriptor table.
* Descriptor sizes: uniform buffer (`V#`) = 16 bytes; combined image sampler =
  32-byte `GnmTexture` (`T#`) + 16-byte `GnmSampler` (`S#`) = 48 bytes.
* A table is only emitted when its descriptors affect shader output; a shader
  with no descriptors has no `PTR_INDIRECTRESOURCETABLE` slot.
* Set size is the end of the highest binding (`max(offset + size)`), with holes
  left untouched (allocated but not read).

| Set-0 owner | Bindings (offset, bytes) | Set size |
| --- | --- | --- |
| `clear.frag` | 0: UBO 16 B @0 | 16 |
| `dg_2d.frag` | 0: combined sampler @0 | 48 |
| `dg_ui.frag`, `dg_text.frag`, `dg_flipbook.frag` | 0: `DgUiParams` UBO @0; 1: sampler @64 | 112 |
| `dg_flipbook.vert` | 0: `DgUiParams` UBO @0 | 16 |
| `dg_postprocess.frag` | 0: `DgPostParams` UBO @0; 1: scene_color @64; 2: scene_depth @128; 3: custom_depth @192; 4: `post_textures[24]` @256 (24 x 48 = 1152) | 1408 |
| mesh VS (static) | 0: `DgFrameGlobals` UBO @0 | 16 |
| mesh VS (skinned) | 0: `DgFrameGlobals` UBO @0; 2: `DgSkinPalette` UBO @128 | 144 |
| all 12 mesh `.frag` | 0: `DgFrameGlobals` UBO @0; 1: `DgMaterial` UBO @64; 3: albedo combined sampler @192 (binding 2 unused in FS) | 240 |

Runtime table allocation: allocate tables with `sceGnmCmdAllocInside` (16-byte
alignment) and bind the pointer with `sceGnmDrawCmdSetPointerUserData(stage,
startreg, table)` at the `PTR_INDIRECTRESOURCETABLE` `startregister` above.
For a full mesh draw a single 240-byte table works for both stages: VS reads
binding 0 @0 and (skinned) binding 2 @128; PS reads bindings 0 @0, 1 @64, 3
@192. A `V#` entry is a 16-byte `GnmBuffer` (`sceGnmCreateConstBuffer`), a
combined sampler entry is `{GnmTexture tex; GnmSampler samp;}` (0x20 + 0x10).
`dg_postprocess.frag` requires all 24 array entries at binding 4 to be backed
by valid combined samplers because PSBC allocates the whole array; a 1x1 white
fallback texture is an identity LUT for `post_textures[0]`.

## 6. Vertex and uniform ABI

### 6.1 2D vertex format (`Gnm2DVertex`, 32 bytes)

Used by `dg_2d.*`, `dg_ui.*`, `dg_text.*`, `dg_flipbook.*` (locations 0/1/2):
`position` f32x2 @0 (already canonical NDC), `uv` f32x2 @8, `color` f32x4 @16
(straight RGBA). Interleaved buffer stride 32; the runtime builds one
`GnmBuffer` per attribute (3 entries) at `PTR_VERTEXBUFFERTABLE`, as the
existing p60 2D path does.

### 6.2 3D mesh vertex format (64 bytes static / 80 bytes skinned)

| Location | Attribute | Format | Offset (static / skinned) | Fetched by current permutations? |
| --- | --- | --- | --- | --- |
| 0 | POSITION | f32x3 | 0 / 0 | yes |
| 1 | NORMAL | f32x3 | 12 / 12 | yes |
| 2 | TEXCOORD_0 | f32x2 | 24 / 24 | yes |
| 3 | TANGENT | f32x4 | 32 / 32 | no (reserved) |
| 4 | COLOR_0 | u8x4 unorm | 48 / 48 | yes |
| 5 | TEXCOORD_1 | f32x2 | 52 / 52 | no (reserved) |
| 6 | JOINTS_0 | u8x4 unorm | - / 60 | skinned only |
| 7 | WEIGHTS_0 | f32x4 | - / 64 | skinned only |

Because locations 3 and 5 are unused, the patched semantic emitter skips those
gaps; the fetch-shader semantic table has 4 entries (static: POSITION, NORMAL,
TEXCOORD_0, COLOR_0) or 6 entries (skinned: plus JOINTS_0, WEIGHTS_0) in that
order. The runtime `GnmBuffer` table bound at `PTR_VERTEXBUFFERTABLE` must be
built in that same order (each entry points at the attribute's byte offset in
the interleaved buffer). `in_color` arrives as a normalized vec4 (0..1);
`in_joints` is normalized u8 and scaled by 255 in the shader to index
`bones[0..127]`. `in_tangent`/`in_uv1` are declared but not read, so they do
not occupy fetch slots.

Exports: location 0 `v_world_pos` vec4, 1 `v_normal` vec3, 2 `v_uv` vec2,
3 `v_color` vec4. FS inputs match locations 0..3; VS exports/FS inputs are
wired with `sceGnmDrawCmdSetPsInputUsage` from the semantic tables.

### 6.3 Uniform buffer layouts (std140 offsets)

`DgFrameGlobals` (272 bytes, binding 0 VS and FS; also mesh VS): `view_proj`
mat4 @0, `model` mat4 @64, `camera_pos` vec4 @128, `camera_forward` vec4 @144,
`light_dir` vec4 @160 (xyz normalized direction TO light), `light_color` vec4
@176, `ambient` vec4 @192, `misc` vec4 @208 (x = time), `screen_res` vec4 @224
(xy pixels, zw 1/pixels), `fog_color` vec4 @240, `fog_params` vec4 @256
(x start, y end, z unused, w blend 0..1).

`DgMaterial` (80 bytes, binding 1 FS): `tint` vec4 @0 (rgb multiplier, a global
alpha), `uv_rect` vec4 @16 (xy offset, zw scale), `clip` vec4 @32 (x alpha clip
threshold; >0 discards in non-masked variants too), `emissive` vec4 @48,
`params` vec4 @64 (x roughness/reserved, y metallic/reserved, z rim strength,
w reserved).

`DgSkinPalette` (8192 bytes, binding 2 VS skinned): `mat4 bones[128]`,
column-major skinning matrices (typically inverse bind * animated bone). Bind
at offset 128 of the VS descriptor table (or a shared 240-byte table).

`DgUiParams` (64 bytes, bindings: 0 PS for ui/text/flipbook, 0 VS for
flipbook): `tint` vec4 @0, `uv_rect` vec4 @16 (xy offset, zw scale; applied in
VS for flipbook and in FS for ui/text), `clip` vec4 @32, `extra` vec4 @48.
`clip.x` = alpha clip threshold / SDF edge, `clip.y` = SDF width, `clip.z` =
SDF mode (`> 0.5` selects `smoothstep(edge-width, edge+width, tex.r)` in
`dg_text.frag`; bitmap mode outputs `tex.rgba * vertex_color * tint` and
discards below `clip.x`).

`DgPostParams` (64 bytes, binding 0 PS): `grade` vec4 @0 (x exposure, y
saturation, z contrast about 0.5, w vignette strength), `fx` vec4 @16 (x scene
depth scale, y custom depth mix, z LUT mix, w reserved), `tint` vec4 @32 (rgb
output multiplier), `resolution` vec4 @48 (xy pixels, zw 1/pixels).

### 6.4 Clear descriptor

`clear.frag` takes binding 0 as a 16-byte `GnmBuffer` V# (`vec4` clear colour
normalized to 0..1) at offset 0 of the PS descriptor table; the current 2D
runtime allocates `ClearDescSet` (0x10 bytes) for it.

## 7. Runtime binding contract and p67 changes

Every shader declares where its user-data pointers live in its
`GnmInputUsageSlot` table; hard-coding register numbers from a sample is wrong
once attributes/descriptors change. `src/render/ps4/ps4_gnm_device_ps4.cpp`
now discovers them at runtime with
`find_input_usage_startreg(slots, count, usagetype)` using
`sceGnmVsShaderInputUsageSlotTable` / `sceGnmPsShaderInputUsageSlotTable` and
`common.numinputusageslots`:

* Clear (`beginFrame`): `clear.frag.sb` PS `PTR_INDIRECTRESOURCETABLE` -> bound
  to `ClearDescSet` at startreg 2 (observed). Fails with an explicit error if
  the slot is absent, instead of silently writing to the wrong user SGPR.
* 2D draw: `dg_2d.vert.sb` `SUBPTR_FETCHSHADER` -> fetch-shader buffer at
  startreg 2, VS `PTR_VERTEXBUFFERTABLE` -> 3-entry `GnmBuffer[3]` at startreg
  4, `dg_2d.frag.sb` `PTR_INDIRECTRESOURCETABLE` -> `Ps2DDescSet` (0x30) at
  startreg 2. The same helper looks up all three and rejects the draw with an
  error if any slot is missing.
* Fetch shader creation (`create_fetch_shader`) already passes the VS
  `inputusages`/`numinputusages` to `sceGnmFetchShaderCalcSize` /
  `sceGnmCreateFetchShader`; OpenGNM locates `PTR_VERTEXBUFFERTABLE` in that
  table (startreg 4) and emits the `s_load_dwordx4` from it.
* The existing host-testable backend (`ps4_gnm_backend.cpp`) and the nullptr
  host stub are untouched. Mesh/UI/text/flipbook/postprocess draw paths are not
  yet wired into the device interface (current device API is the 2D batch
  path); the bank gives p79/p80 and UI tasks the exact startregs, set sizes and
  UBO/vertex ABI to bind:
  * UI/text: bind 112 B table (UBO @0 + sampler @64) at PS startreg 2; VS needs
    fetch @2 and VB table @4.
  * Flipbook: VS needs an additional 16 B table (binding 0 UBO) at VS
    `PTR_INDIRECTRESOURCETABLE` startreg 8, plus the PS 112 B table at startreg
    2.
  * Mesh static: VS table 16 B at startreg 8; skinned VS 144 B (or shared
    240 B) at startreg 8 with binding 2 @128; PS 240 B table at startreg 2;
    fetch shader from VS slots (4 or 6 semantics).
  * Post-process: attribute-less VS (no slots/no fetch); PS 1408 B table at
    startreg 2 with all 24 LUT slots backed.

## 8. Build, validation and CI wiring

Local Windows commands (PowerShell; equivalent in `docs/ps4/shaders.md` §2):

```powershell
python scripts/ps4/opengnm/build_psbc.py --work-dir work/psbc-work-clean `
  --out-dir work/psbc-dist-clean --jobs 4 --cc gcc --cxx g++ --ld g++ --ar ar
python src/render/ps4/scripts/compile_shaders.py --require-psbc --ps4-target base `
  --glslang work/tools/glslang-16.7.0/bin/glslang.exe `
  --psbc work/psbc-dist-clean/opengnm-psbc.exe `
  --spirv-out work/p67bank1/spv --sb-out work/p67bank1/sb
python scripts/ps4/opengnm/validate_sb.py --sb-dir work/p67bank1/sb `
  --target base --manifest analysis/rendering/gnm_shader_bank_manifest.json
```

Observed outputs: `compile_shaders.py --print-only` reports
`shader bank: 41 GLSL builds, 37 GNM .sb outputs`; real compile exits 0 with 37
files; `validate_sb.py` prints 37 `OK` lines and
`validate_sb: 37 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`.
PSBC emits a harmless warning for every input (`Unsupported SPIR-V capability:
SpvCapabilityShader (1)`) and still exits 0.

`scripts/ps4/ci/build-ps4-gnm.sh` now checks all 37 outputs exist and are
non-empty, rejects a different `.sb` count, runs `validate_sb.py` (which
requires all 37 by default), stages all 37 under `app0/assets/shaders`
(console `/app0/assets/shaders`), and writes a `shader_<name>_bytes=` line for
every binary in `build-info.txt`. `validate_sb.py` `REQUIRED_SHADERS` contains
all 37 names with expected stages and `DESCRIPTOR_LAYOUTS`; tests using the old
5-shader subset must pass `--allow-missing-required` explicitly.

`validate_sb.py` checks per file: PSSL 0.4/ISA header, `Shdr` magic, stage
type, target GPU mode, non-zero shader hash, GCN code size fit, common/OrbShdr
slot count agreement, exact expected input-usage slot list, slot table offset
and `chunkusagebaseoffsetdwords` modulo-256 agreement, and the PS4 CRC32 over
`GCN code + zero pad to 8 + first 24 bytes of OrbShdr`.

## 9. Validated bank (base target, deterministic)

All files use PSSL container `0.4`, GNM target mode `1` (PS4 base GFX7),
GCN code sizes as listed. Input slots are `usage@startregister`. Descriptor set
bytes are the validated set-0 size (`-` = no descriptor table). Full
`shader_hash`, `crc32`, `input_usage_slots` and descriptor binding entries are
in `analysis/rendering/gnm_shader_bank_manifest.json`.

| File | Bytes | SHA-256 | GCN code | Set 0 B | Input usage slots |
| --- | ---: | --- | ---: | ---: | --- |
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | 68 | 16 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | 164 | 48 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_2d.vert.sb` | 236 | `c75769120cadef3fc0db8eccf87060b4a3f7f88fb3ded300eaff53350ecb7138` | 64 | - | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4 |
| `dg_flipbook.frag.sb` | 404 | `cde9de7b2042ae945b68adfd18c38437acba6ed2969e87d93777ea44b3d8662d` | 228 | 112 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_flipbook.vert.sb` | 276 | `7fa2ed3741cfcb7298dc9b3b520473fd9e508c989cdf3112d134595daf63e6bd` | 100 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_additive.frag.sb` | 784 | `3b374c5540bd4070ba50bd1a9fa04aed47e079106eb99982c98a6ad6e28c6650` | 604 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_additive.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_lit.frag.sb` | 888 | `328bd618d9aa37db8c76b7a3c9ef5ce482870bcbf7856ba4056e68bc6471036e` | 708 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_lit.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_masked.frag.sb` | 876 | `ebdce4ed0033102743f1f74e631b7240d09edef09a0807a36486cc82530bdd4a` | 696 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_masked.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_translucent_lit.frag.sb` | 900 | `b7bca979eb4ca597417b50e5d7bdaac8959eade1dda3bb7d0a6f4a04f21c789b` | 720 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_translucent_lit.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_translucent_unlit.frag.sb` | 780 | `c0f087743497f2c5ab08215bd858917adf2dc0e256b7f6fc8c27bccb5736b37e` | 600 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_translucent_unlit.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_skinned_unlit.frag.sb` | 768 | `549e9b4d39b02a2a8e3d09fd51eab259a12bd57a0f1e485ed55d5655670c37cf` | 588 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_skinned_unlit.vert.sb` | 1364 | `54fa90b3751abf68571c1cb8841f51e6b624912cd56b4d5f2dfac819c0da53b3` | 1172 | 144 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_additive.frag.sb` | 784 | `3b374c5540bd4070ba50bd1a9fa04aed47e079106eb99982c98a6ad6e28c6650` | 604 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_additive.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_lit.frag.sb` | 888 | `328bd618d9aa37db8c76b7a3c9ef5ce482870bcbf7856ba4056e68bc6471036e` | 708 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_lit.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_masked.frag.sb` | 876 | `ebdce4ed0033102743f1f74e631b7240d09edef09a0807a36486cc82530bdd4a` | 696 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_masked.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_translucent_lit.frag.sb` | 900 | `b7bca979eb4ca597417b50e5d7bdaac8959eade1dda3bb7d0a6f4a04f21c789b` | 720 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_translucent_lit.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_translucent_unlit.frag.sb` | 780 | `c0f087743497f2c5ab08215bd858917adf2dc0e256b7f6fc8c27bccb5736b37e` | 600 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_translucent_unlit.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_mesh_static_unlit.frag.sb` | 768 | `549e9b4d39b02a2a8e3d09fd51eab259a12bd57a0f1e485ed55d5655670c37cf` | 588 | 240 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_mesh_static_unlit.vert.sb` | 584 | `29b7880c344f5c5cd7ea0212e25800aaa5eb5f0912d04b7a3fd9946ed3049c1f` | 400 | 16 | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4, PTR_INDIRECTRESOURCETABLE@8 |
| `dg_postprocess.frag.sb` | 680 | `40e6e55b0df19082a9dd9a315639f213751b70358b99870fc9bb2eaa952770c5` | 508 | 1408 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_postprocess.vert.sb` | 232 | `f1d4b1249f142652306b32c1b77baa807e41b7fc80f1ab79cd068e0b80b6b8b4` | 84 | - | - |
| `dg_text.frag.sb` | 556 | `ed5db4772a508537133c6c778fde4557d4a117abbdbd9279afc55d32e8ba2fc3` | 380 | 112 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_text.vert.sb` | 236 | `ab97165d64e2070b9bdb638580cd366de3dda5826671279803781691ea085e2f` | 64 | - | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4 |
| `dg_ui.frag.sb` | 428 | `b85318fcd93eb5c39ff91cee20b88d573536329560a1683000d3e1b9b05dcd67` | 252 | 112 | PTR_INDIRECTRESOURCETABLE@2 |
| `dg_ui.vert.sb` | 236 | `ab97165d64e2070b9bdb638580cd366de3dda5826671279803781691ea085e2f` | 64 | - | SUBPTR_FETCHSHADER@2, PTR_VERTEXBUFFERTABLE@4 |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | 76 | - | - |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | 152 | - | - |

Total bank size 26,096 bytes across 37 `.sb` files.

### 9.1 Changed core hash relative to `docs/ps4/shaders.md`

`dg_2d.vert.sb` is now **236 bytes**
(`c75769120cadef3fc0db8eccf87060b4a3f7f88fb3ded300eaff53350ecb7138`, GCN code
64 B, shader hash `0653987e8a64f2ac`, CRC32 `0x0bb243f1`) instead of the s08
228-byte `7a93aa8f...` build. The old PSBC left the chosen `s_swappc_b64` target
at `s[0:1]` and did not use the fetch-shader prolog; the DG_P67 build emits the
real prolog (`s_swappc` to the `SUBPTR_FETCHSHADER` SGPR pair) and the two input
usage slots above. The other four legacy `.sb` files (`clear.frag`,
`dg_2d.frag`, `tri_static.vert/frag`) keep their s08 bytes/hashes.

## 10. Unsupported features and known limits

Observed with the same glslang 16.7.0 + patched PSBC:

* **Descriptor set != 0**: exact PSBC error
  `psbc: t uses descriptor set 1, only set 0 is supported` then
  `Shader compilation failed: SPIR-V to NIR compilation failed` (exit 1, no
  `.sb`). The bank uses set 0 only.
* **Push constants**: `layout(push_constant)` compiles with exit 0 but emits a
  `.sb` with **0 input-usage slots** and no descriptor table (`push.frag.sb`,
  216 bytes), so there is no user-data binding for the driver to supply. Push
  constants must not be used; the bank passes all parameters through set-0 UBOs
  bound via `PTR_INDIRECTRESOURCETABLE`.
* **`OrbShdr.chunkusagebaseoffsetdwords` overflow** (PSBC bug): it is stored as
  an 8-bit value; the skinned mesh VS true distance 304 dwords is stored as 48.
  Locate slots via the stage header + `sizeof(GnmVsShader/GnmPsShader)`, not
  this field. `validate_sb.py` checks both.
* **Stock PSBC zeroes vertex attributes**; the DG_P67 patches in
  `build_psbc.py` are mandatory. Any build that uses an unpatched PSBC will
  produce broken attribute shaders (including the old `dg_2d.vert.sb` path).
* **Geometry/tessellation/compute**: no such shaders are part of the bank;
  PSBC accepted a trivial geometry shader in a probe (rc 0), so this is a scope
  limit, not a claimed compiler rejection.
* **Baseline shading model**: mesh lighting is a simple ambient + directional
  lambert + emissive/rim + distance fog model; no shadow maps, normal maps or
  recovered UE5 material graph yet. Post-processing is a fixed grade/vignette/
  depth/LUT baseline. These are renderer building blocks, not fake game
  content; replacing them with recovered UE5 material parameters is follow-up
  work.
* **Console pending**: no PS4 hardware/OpenOrbis run was available. The CI
  script rebuilds PSBC with the new patches, compiles/validates all 37 `.sb`,
  cross-compiles the three PS4 binaries and packages all 37 shaders, but real
  GPU execution (clear/2D draw with dynamic startregs, mesh/fetch shaders,
  postprocess table) remains to be verified on console. Watch for:
  dynamic slot lookups succeeding, PS CIE/CRC acceptance, and non-black frames.

## 11. Handoff

* `src/render/ps4/scripts/compile_shaders.py`: bank list, mesh defines,
  `GNM_SHADER_OUTPUTS`, `--print-only` 41 builds / 37 `.sb`.
* `scripts/ps4/opengnm/validate_sb.py`: 37-shader required set, slot parsing/
  validation, descriptor layout metadata in the manifest.
* `scripts/ps4/opengnm/build_psbc.py`: four PSBC patches (binary_io + three
  DG_P67 VS fixes) and build-info patch list.
* `src/render/ps4/ps4_gnm_device_ps4.cpp`: dynamic input-usage startreg lookup
  for clear + 2D draw.
* `scripts/ps4/ci/build-ps4-gnm.sh`: all 37 outputs checked, validated, staged
  and reported in `build-info.txt`.
* Consumers: p79/p80 (mesh/scene runtime), p22 UI/text, p60/p61 (2D/flipbook),
  p23 (postprocess) should use the set sizes/startregs/UBO offsets above.
