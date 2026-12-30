# UE 5.8 material/shader -> PS4 GNM mapping study

**Task:** `p79` (owner agent-13), wave 5 real faithful port
**Status:** research/mapping complete; all 16 material categories classified and mapped
to target GNM state. Console execution is **PENDING** (no PS4 hardware in this task);
the committed baseline GNM device does not yet implement any of the 3D/post/UI
material states below.

Companion machine-readable data:

- `analysis/rendering/material_gnm_map.json` (schema `dgps4.material_gnm_map/1`,
  3,124,300 bytes, SHA-256 `092cae85a9b905c6e2cdd67ca829b46101e79a37eee488f647d9f183969b1c27`)
  - every one of the 263 renderable game `Material`/`MIC` assets,
  16 categories, GNM state, texture table, UI/media/array/flipbook/postprocess
  cross-references and 14 verification invariants.
- `analysis/rendering/material_raw.json` (schema `dgps4.material_raw/1`, 944,974
  bytes) - derived extract from the e09 CUE4Parse probe dump (338 Material/MIC
  exports, 112 material functions, 3 MPCs; no game binaries or pixels).
- Deterministic generator/validator: `tools/rendering/extract_material_raw.py`,
  `tools/rendering/material_gnm_rules.py`,
  `tools/rendering/build_material_gnm_map.py` (`--check` re-builds and compares).

Status labels: **[CONFIRMED]** observed in the cooked dump/inventories or committed
source; **[TARGET]** concrete GNM state specified by this study but not yet
implemented/hardware-tested; **[HYPOTHESIS]** inferred from names/parameters/flags
where the cooked graph is absent; **[BLOCKER]** missing input or renderer capability.

---

## 1. Scope, counts and key result

### 1.1 What "305 materials" means

| Population | Count | Notes |
| --- | ---: | --- |
| `model_inventory.assets.materials` | 305 | 104 `Material` + 159 `MaterialInstanceConstant` + 42 `MaterialFunction` |
| Renderable game MaterialInterfaces | **263** | 104 `Material` + 159 `MaterialInstanceConstant`; every one is categorized and mapped |
| Game `MaterialFunction` | 42 | listed in model inventory |
| Game `MaterialFunctionMaterialLayer` | 2 | `ML_SRS_Master`, `ML_SRS_Translucent`; present in raw dump, absent from model inventory list |
| All game material functions | **44** | 42 + 2; all 44 are used by at least one game Material |
| Engine MaterialInterface exports in raw dump | 75 | 74 unique package paths (one `DataflowTwoSidedVertexMaterial.uasset` exports 2 Material objects); excluded from the 263 game count |
| Engine material functions | 68 | engine-only helpers, not game content |
| MaterialParameterCollections | 3 | `MPC_LightColors`, `MPC_SRS_SelectedDirectionalLight`, `MPC_WaitSelectGlass` |

**Alignment is exact:** every 305 model-inventory entry matches a raw game asset
path (0 missing, 0 unmatched); the only extra raw game function records are the 2
layers above. `MaterialFunction`/layer records are graph helpers, not renderable
materials, which is why the renderable count is 263, not 305. `MI_Fam_Movie` is one
of the 263 game MICs (a chroma-key media material instance), carried in the
material map even though it is not named by the mesh/sprite/widget usage lists.

### 1.2 Sixteen categories (mutually exclusive, exhaustive)

| # | Category | Total | M / MIC | UE domain / blend / shading | Target pass | Fidelity |
| ---: | --- | ---: | --- | --- | --- | --- |
| 1 | `srs_material_attributes_masked` | 29 | 1 / 28 | Surface / Masked / DefaultLit | opaque + alpha-test | approximate (math) |
| 2 | `srs_material_attributes_translucent` | 3 | 1 / 2 | Surface / Translucent / Unlit | translucent sorted | approximate (math) |
| 3 | `adv_stylized_default_lit` | 67 | 2 / 65 | Surface / Opaque+Masked / DefaultLit | opaque | approximate (math) |
| 4 | `fab_pbr_default_lit` | 32 | 17 / 15 | Surface / Opaque / DefaultLit | opaque | approximate PBR |
| 5 | `unlit_opaque_props` | 13 | 5 / 8 | Surface / Opaque / Unlit | opaque | approximate (math) |
| 6 | `masked_unlit_cutouts` | 10 | 6 / 4 | Surface / Masked / Unlit | masked | high for state |
| 7 | `translucent_unlit_effects` | 19 | 9 / 10 | Surface / Translucent / Unlit | translucent sorted | high state, approx math |
| 8 | `translucent_lit_glass` | 1 | 1 / 0 | Surface / Translucent / DefaultLit | translucent sorted | approximate (math) |
| 9 | `additive_unlit_effects` | 4 | 2 / 2 | Surface / Additive / Unlit | additive | high state, approx falloff |
| 10 | `paper2d_sprite_flipbook` | 4 | 3 / 1 | Surface / Translucent+Masked / Unlit | sprite/flipbook | high state + textures |
| 11 | `chroma_key_media` | 6 | 4 / 2 | Surface+MD_UI / Masked+Opaque / mixed | UI or masked 3D | **blocked** video decode |
| 12 | `t2darray_animation` | 2 | 2 / 0 | MD_UI+Surface / Translucent / mixed | UI/world widget | **blocked** array upload |
| 13 | `ui_umg_3d_materials` | 12 | 10 / 2 | MD_UI+Surface / all 4 blends / mixed | 2D UI / world widget | implementable UI, approximate FX |
| 14 | `postprocess_gameplay` | 31 | 14 / 17 | MD_PostProcess / Opaque / mixed | HDR fullscreen | **blocked** HDR/depth MRT |
| 15 | `postprocess_srs_outline_library` | 25 | 25 / 0 | MD_PostProcess / Opaque / DefaultLit | HDR fullscreen | **blocked** + zero refs |
| 16 | `postprocess_debug_calibration` | 5 | 2 / 3 | MD_PostProcess / Opaque / mixed | fullscreen/debug | **blocked** + low priority |
| | **Total** | **263** | **104 / 159** | | | |

### 1.3 Effective property totals over the 263 assets [CONFIRMED]

- Domain: `Surface` 188, `MD_PostProcess` 61, `MD_UI` 14.
- Blend: `Opaque` 174, `BLEND_Masked` 47, `BLEND_TranslucentGreyTransmittance` 35,
  `BLEND_Additive` 7.
- Shading model: `DefaultLit` 180, `MSM_Unlit` 83.
- `TwoSided=true` 31; `bDisableDepthTest=true` 2 (both Paper2D sprite variants);
  `bUseMaterialAttributes=true` 32 (all 29 masked + 3 translucent SRS assets).
- `OpacityMaskClipValue` effective: `0.3333` on 159 assets (all 159 MICs),
  `0.5` on 3 root Materials (`M_BoardLiquidBubble`,
  `BaseM_T2DArrayAnimation_RemovePostProcess_CustomDepth`,
  `BaseM_Widget3DPassThrough_RemovePostProcess_CustomDepth`), absent (`None`) on
  the other 101 root Materials.
  UE's default clip when omitted is `0.3333`; per-asset GNM state substitutes
  `0.3333` for missing values on masked materials (so masked asset state never
  contains a null threshold). The `opacity_mask_clip_values` field in the JSON
  preserves the raw/effective absence separately.
- Blendables: `BL_BeforeTranslucency` 36, `BL_BeforeTonemapping` 1,
  `BlendableOutputAlpha=true` 30. Serialized `bIsBlendable` is false/omitted on all
  263 (UE uses `BlendableLocation` assignment; do not use `bIsBlendable` to decide
  post-process participation).
- Raw dump direct game-package references: 223 assets have >=1 referring game
  package, **40 have zero direct references** (see section 7.2).
- `AllowTranslucentCustomDepthWrites=true` on 3; `bUseTranslucencyVertexFog` false
  on all 263; `TranslucencyPass` omitted/null on all 263.

### 1.4 Headline [BLOCKER]

The committed baseline GNM device (`src/render/ps4/ps4_gnm_device_ps4.cpp`) can
only upload `GNM_FMT_R8G8B8A8_UNORM` `GNM_TEXTURE_2D` with 1 mip and
`DISPLAY_LINEAR` tiling, and renders to one `GNM_FMT_R8G8B8A8_SRGB` target with no
depth, `GNM_CULL_NONE`, `GNM_DEPTH_COMPARE_NEVER` and only the prototype
`clear/dg_2d/tri_static` shaders. It implements none of the 16 target pipelines.
This document is the target contract for p23/p24/p57/p60/p67, not a claim of
runtime parity.

---

## 2. Evidence and method

### 2.1 Inputs (all committed input hashes verified)

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/rendering/material_raw.json` | 944,974 | `b2cd2a8ae5fdf176474ab7ca13ac2a25afa90737908f6fc4377e41da4a5583c1` |
| `analysis/models/model_inventory.json` | 2,180,785 | `4a3829c93b5d3ab3f539ffd1b59225562aa5824f76b9dea24747ba86c124adb4` |
| `analysis/textures/texture_semantics.json` | 285,815 | `33cfd61b0b39d3a6965b7167f90d0ad979ceb14b3011fd3b9ede6a7cb65fcf88` |
| `analysis/textures/texture_inventory.json` | 2,333,902 | `d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f` |
| `analysis/rendering/features.json` | 252,353 | `d9a7bcc7b8e938925ef8e5657e49703ff5cfe314ad92d21227d46f1a4b74bd24` |
| `analysis/ui/widget_inventory.json` | 1,085,431 | `737f664951681bd7530f9a2f55cc7f54139124b8a8473f1e19639ebdbb95d0dd` |
| `analysis/flipbooks/flipbook_manifest.json` | 449,221 | `1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243` |

`material_raw.json` is extracted from the e09 raw probe dump
`C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl` (31,573,881 bytes,
SHA-256 `e7e4d88bf1395974c83a38e07d3a8c77ac3381dc9eba4a75a416532abda66873`,
4,201 packages). The raw dump is outside the repo and is not committed; the
committed extract contains only metadata (class names, properties, parameter
names, paths, reference hits), no pixels or compiled shaders.

Baseline device facts are read from `src/render/ps4/ps4_gnm_device.h`,
`src/render/ps4/ps4_gnm_device_ps4.cpp`, `src/render/ps4/gnm_backend.cpp`,
`src/render/renderer.h` and the GNM shader manifest in
`src/render/ps4/scripts/compile_shaders.py` (5 GNM shaders). Format names follow
`docs/ps4/renderer_plan.md` section 6.1 exactly.

### 2.2 Resolution rules

1. **MIC inheritance.** `MaterialInstanceConstant` properties are resolved by
   walking `parent` chains to a root `Material`; a non-null stored MIC
   `BasePropertyOverrides` field wins over the inherited effective value. Every
   one of the 159 game MICs reaches a game root Material (cycles/missing parents
   fail the build). Cooked MICs often serialize effective non-default fields even
   without an explicit override flag (e.g. `MI_PP_LevelLook_L2` carries
   `MSM_Unlit` while its parent is `DefaultLit`); the builder preserves the stored
   value.
2. **Classification.** A root `Material` maps by exact name through the 104-entry
   `ROOT_CATEGORY` table in `tools/rendering/material_gnm_rules.py`; MICs inherit
   their root's category. The build asserts all 16 category counts and a total of
   263, so no asset can silently fall through.
3. **Texture resolution.** Every texture reference is resolved against
   `texture_semantics.json` (`entries` by `/Game/...`/`/Engine/...` asset path)
   and `texture_inventory.json` (`textures[]`), class first, then pixel format.
   All 245 unique references resolve; no fallback guess is generated. MediaTexture
   and Texture2DArray entries have no cooked pixels and are marked accordingly.
4. **Usage.** Mesh slots, PaperSprites, flipbook defaults, widget material refs,
   non-widget UI assets and weighted post-process blendables from the committed
   inventories are attached to each asset record. Raw dump package-reference hits
   are retained separately as `game_refs`.
5. **Texture references.** Per asset, references are recorded from Material
   `TextureValues` slot defaults, `ReferencedTextures`, `ReferencedDefaultTextures`
   and MIC `TextureParameterValues`. Duplicate identical `(source, slot, path)`
   occurrences are collapsed per asset; the same texture referenced through several
   different roles is kept as separate occurrence rows and counted once in the
   unique table.

### 2.3 Fundamental limitation of cooked UE material data [CONFIRMED / BLOCKER G-01]

The shipping cook contains **no material expression graph and no HLSL**. For each
Material/MIC the dump yields: `Properties` (domain/blend/shading/two-sided/clip/
usage/blendable fields), `CachedExpressionData` lists (scalar/vector/texture
parameters, static switches, `TextureValues`), `FunctionInfos`, `PropertyConnectedMask`
and `bHas*` flags (world position, scene color, customized UVs, per-instance custom
data, per-vertex interpolator, tessellation). Therefore:

- **State, blend, depth, cull, clip, slots, texture formats, parameter names,
  function names and counts are evidence.**
- **Exact shader math (BRDF, gradient ramps, chroma-key thresholds, dissolve/burn
  curves, blur kernels, outline edge detection) is not recoverable from the cook
  and is marked approximate/hypothesis until reconstructed from SRS family evidence
  or Windows reference captures (p02/p49/p52).** No formulas are invented here;
  the target PS names describe required inputs/behavior, not claimed recovered code.

---

## 3. GNM pipeline conventions [TARGET]

### 3.1 Base render targets and passes

| Use | Colour target | Depth/stencil |
| --- | --- | --- |
| 3D scene HDR | `GNM_FMT_R16G16B16A16_FLOAT` | `D24S8` via `sceGnmDepthRenderTarget` |
| 3D custom depth | `D24S8`/custom-depth stencil (`r.CustomDepth=3` in project config) | custom depth separate pass/range |
| UI / final present | `GNM_FMT_R8G8B8A8_SRGB` | none (depth test disabled) |
| Post-process HDR ping-pong | `GNM_FMT_R16G16B16A16_FLOAT` | none (reads scene colour/depth/custom depth) |

Geometry passes: opaque + masked -> translucent (back-to-front) -> additive
(back-to-front) -> post-process blendables by `BlendableLocation`/priority ->
tonemap/LUT/outline/drunk/frost chain -> UI 2D pass -> present. Camera is 1920x1080
for ScreenResolution-dependent post materials; 3D uses the recovered gameplay
camera matrices (p23/p13).

### 3.2 Blend / depth / raster state map

| UE blend mode | GNM colour blend | GNM alpha blend | Depth write | Depth compare | Alpha test | Assets |
| --- | --- | --- | --- | --- | --- | ---: |
| `Opaque` | off (`ONE`/`ZERO`) | off | on | `GNM_DEPTH_COMPARE_LESS` | none | 174 |
| `BLEND_Masked` | off | off | on | `GNM_DEPTH_COMPARE_LESS` | PS discard when opacity < clip (`0.3333` default, `0.5` overrides) | 47 |
| `BLEND_TranslucentGreyTransmittance` | `SRC_ALPHA` / `ONE_MINUS_SRC_ALPHA` | `ONE` / `ONE_MINUS_SRC_ALPHA` | off | `LESS`, or `ALWAYS` when `bDisableDepthTest` | none | 35 |
| `BLEND_Additive` | `SRC_ALPHA` / `ONE` | `ONE` / `ONE` | off | `LESS`, or `ALWAYS` when disabled | none | 7 |

All use `GNM_COMB_DST_PLUS_SRC`. Culling: `GNM_CULL_BACK` when `TwoSided=false`,
`GNM_CULL_NONE` when `TwoSided=true`; screen/UI/fullscreen passes always
`GNM_CULL_NONE`, depth test `GNM_DEPTH_COMPARE_ALWAYS`, depth write off.
Translucent sorting is back-to-front; opaque/masked do not sort. `MD_PostProcess`
blendables with `BlendableOutputAlpha=true` (30 assets) composite weighted with
the translucent alpha equations above; the fullscreen material write itself is
opaque unless the blendable composite pass consumes its alpha.

### 3.3 Texture format -> GNM map (p24 owner; from `renderer_plan.md` 6.1)

| UE format / class | Material refs (unique) | Target GNM format | Sampling notes |
| --- | ---: | --- | --- |
| `PF_BC7` | 3 | `GNM_FMT_BC7_UNORM` / `GNM_FMT_BC7_SRGB` | colour uses `_SRGB` |
| `PF_DXT5` | 13 | `GNM_FMT_BC3_UNORM` | sRGB decode in shader where `srgb=true`; `BC3_SRGB` view unconfirmed |
| `PF_DXT1` | 123 | `GNM_FMT_BC1_UNORM` / `GNM_FMT_BC1_SRGB` | colour `_SRGB`; masks linear |
| `PF_BC5` | 76 | `GNM_FMT_BC5_UNORM` | normals/masks, linear only |
| `PF_B8G8R8A8` | 15 | `GNM_FMT_B8G8R8A8_UNORM` / `_SRGB` | colour `_SRGB`; baseline RGBA8 requires repack |
| `PF_G8` | 6 | `GNM_FMT_R8_UNORM` | linear data; shader replicates `.r` |
| `PF_FloatRGBA` | 2 | `GNM_FMT_R16G16B16A16_FLOAT` (or RGBA32F) | linear curve/LUT/EXR data |
| `MediaTexture` | 6 | dynamic `GNM_FMT_R8G8B8A8_UNORM`/`_SRGB` per frame | uploaded by video path p60; no cooked pixels |
| `Texture2DArray` | 2 | `GNM_TEXTURE_2D_ARRAY` | T2D_ColorNoise + placeholder T2DArray_Empty; slice index input; p24 pending |
| `CurveLinearColorAtlas` | 1 | float LUT (`RGBA16F`) | `CA_Default`, linear curve lookup |
| `PF_Unknown` | 1 | none (placeholder) | `T2DArray_Empty`, no pixels, must not sample as content |

Sampling: bilinear, mip chain from p24; clamp for UI/sprites/LUTs/decals,
repeat for tiling world textures. BCn/mip/tiling upload is owned by p24
(THIN_2D tiling with the OpenGNM BCn geometry fix noted in p24's chat update).
Baseline supports only `RGBA8_UNORM` single-mip `GNM_TEXTURE_2D`.

### 3.4 Vertex / shader-bank contract agreed with peers

- **3D (`dg_mesh`, p67):** `POSITION f32x3@0, NORMAL f32x3@12, TEXCOORD_0 f32x2@24,
  TANGENT f32x4@32, COLOR_0 unorm8x4@48, TEXCOORD_1 f32x2@52`, stride 60/64 (p67
  `docs/ps4/gnm_shader_bank.md`, PENDING). Skinned meshes add p23 skinning path.
- **2D/UI (`dg_ui`, `dg_text`, `dg_flipbook`; p60/p67):** 32-byte `Gnm2DVertex`
  (pixel-space pos, UV, colour) with PS user-data0 `{GnmTexture, GnmSampler}`
  (0x30 bytes), bilinear + clamp-last, RT `GNM_FMT_R8G8B8A8_SRGB`; alpha blend
  `SRC_ALPHA/ONE_MINUS_SRC_ALPHA` + separate alpha `ONE/ONE_MINUS_SRC_ALPHA`.
- **Post (`dg_postprocess`, p67):** fullscreen triangle, screen UV from
  `ScreenResolution`, inputs scene HDR colour/depth/custom-depth; PENDING.
- **PSBC constraint reported by p67 (2026-12-30 01:50 UTC) [CONFIRMED by p67 ACO
  inspection, not re-run here]:** PSBC currently emits zero for
  `layout(location=N)` attribute inputs, so every vertex shader in the bank must
  be pull-based (descriptor-bound UBO/SSBO read via `gl_VertexIndex`). The runtime
  must bind the PS descriptor table at PS user-data slot 2 (`s2`), the VS
  descriptor table at VS slot 3 (`s3`) with base vertex `s2 = 0`. The vertex
  stream layouts above remain the mesh-input data contract; p67 owns the final
  pull-based `.sb` ABI. Proposed per-attribute vs packed pull buffers and
  uniform-block layouts are still open with p67 (p79 sent its required streams
  and parameters in #p67).
- None of these shaders are in the committed baseline (only `clear.frag`,
  `dg_2d.vert/frag`, `tri_static.vert/frag` exist; p67 is authoring the bank).
- Shader permutations map to material categories, not per-asset HLSL copies:
  `dg_mesh` opaque lit (SRS / AdvStylized / PBR), masked lit, unlit opaque,
  translucent lit, translucent unlit, additive; `dg_flipbook`; `dg_ui`
  (font/media/array/burn/skill-card); `dg_postprocess`. Exact parameter uniform
  blocks come from each asset's `parameters` arrays in the JSON.

### 3.5 Baseline vs target gap summary

| Capability | Baseline committed GNM | Target required | Owner |
| --- | --- | --- | --- |
| Render target | 1 x `RGBA8_SRGB` LDR, no depth | LDR UI + HDR `RGBA16F` scene/ping-pong + `D24S8` + custom depth | p23/p24/p57 |
| Depth/cull | ALWAYS, write off, `CULL_NONE` | LESS/ALWAYS, write on/off, BACK/NONE | p23 |
| Blend | Alpha only | Opaque/Masked/Translucent/Additive + weighted blendable composite | p23/p60 |
| Alpha test | none | PS discard at `OpacityMaskClipValue` | p67 |
| Textures | RGBA8 1-mip 2D linear | BC1/3/5/7, BGRA8, R8, RGBA16F, mips, sRGB views, arrays, dynamic media | p24/p60 |
| 3D shaders | none (2D only) | `dg_mesh` + lighting/MPCs | p67/p23 |
| Post/UI | `dg_2d` prototype | `dg_postprocess`, `dg_ui`, `dg_text`, `dg_flipbook` | p67/p60/p23 |

---

## 4. Category mappings (all 16)

Each subsection gives the evidence-derived UE inputs and the concrete GNM target.
Per-asset records (all 263) in `material_gnm_map.json` carry the same state plus
parameters, texture refs, functions and usage.

### 4.1 `srs_material_attributes_masked` - 29 (1 Material + 28 MIC) [approximate math]

- **UE:** `Surface / BLEND_Masked / MSM_DefaultLit / TwoSided=false /
  bUseMaterialAttributes=true`; root `M_SRS_BASE` (29 assets in family). Clip
  `0.3333` on 28 MICs, root omitted -> default `0.3333`. 0 zero-ref assets.
- **GNM state:** 3D opaque geometry pass with alpha-test discard; HDR RGBA16F +
  D24S8; depth `LESS`, write on; cull BACK; blend off; PS discard when opacity <
  clip. VS `dg_mesh`; PS `dg_mesh` SRS MaterialAttributes permutation (BaseColor
  sRGB decode, Normal, Metallic/Roughness/Specular/Emissive masks, opacity mask,
  dynamic lights + `MPC_LightColors` / `MPC_SRS_SelectedDirectionalLight`).
- **Textures:** 39 unique / 66 refs (`DXT1` 27, `BC5` 10, `B8G8R8A8` 1, `DXT5` 1).
  Slots: Base Texture 24 assets, Normal Texture 10, Metallic Texture 3; 11 unique functions
  including `ML_SRS_Master`, `SRS_MaterialAttributes`, `SRS_AttributeConverter`,
  `SRS_CameraAlignedTexture`, `SRS_MetallicShading`, `SRS_NormalStrength`.
- **Fidelity/gaps:** state and slot wiring exact; exact stylized BRDF and
  MaterialAttributes conversion are reconstructed (G-01, G-02, G-03, G-04, G-08).
  `ML_SRS_Master` is one of the 2 MaterialLayer functions; all 29 assets report
  the same 11 unique inherited functions (13 `FunctionInfos` entries per asset).

### 4.2 `srs_material_attributes_translucent` - 3 (1 + 2) [approximate math]

- **UE:** `Surface / BLEND_TranslucentGreyTransmittance / MSM_Unlit /
  TwoSided=false / bUseMaterialAttributes=true`; root `M_SRS_BASE_Translucent`
  (+2 MICs), 0 zero-ref. Clip `0.3333` effective on 2 MICs, absent on root; blend
  is translucent so clip is not applied.
- **GNM state:** 3D translucent pass after opaque/masked, sorted back-to-front;
  HDR RGBA16F + D24S8; depth `LESS` test, write off; cull BACK; alpha blend
  `SRC_ALPHA/ONE_MINUS_SRC_ALPHA` (alpha `ONE/ONE_MINUS_SRC_ALPHA`). VS `dg_mesh`;
  PS unlit SRS translucent (Pattern/Base/Normal + gradient/rim/highlight lookups).
- **Textures:** 7 unique / 25 refs (`DXT1` 3, `DXT5` 1, `BC5` 1, `B8G8R8A8` 1,
  `G8` 1). Slots: Pattern Texture 2 assets, Base Texture 2, plus Highlight/Rimlight/
  Shadow gradient and size/colour textures; functions include `ML_SRS_Translucent`.
- **Fidelity/gaps:** blend/depth/slot map exact; gradient/rim equations are
  reconstructed from function names (G-01..G-04, G-08).

### 4.3 `adv_stylized_default_lit` - 67 (2 + 65) [approximate math]

- **UE:** `Surface`, `MSM_DefaultLit`, `TwoSided=false` on all; roots
  `M_Stylized_DefaultLit` (65 assets) and `M_Stylized_DefaultLit_Mask` (2 assets;
  `MI_Board01`). Blend: Opaque 65, Masked 2 (both `_Mask` family); clip `0.3333`
  on 65 MICs, None on 2 roots. 0 zero-ref. Static switches set true: `Use Color Map`
  61 assets, `Affect Shading` 60, `Use Object UVs Normal` 60, `Use Fake Outline` 58,
  `Use Normal` 41 (plus 1 explicit false), `Use Fake Reflection` 10, `Use Rim Light`
  2, and single-asset `Use DF AO` / `Use Fake Directional Light` / `Use Gradient
  Map` / `Use Procedural Gradient`; `Preview Gradient` is explicitly false on 9.
- **GNM state:** 3D opaque pass (masked variants add PS discard); HDR RGBA16F +
  D24S8; depth `LESS`, write on; cull BACK (all false); blend off. VS `dg_mesh`
  (world pos/normal for triplanar); PS AdvStylized permutation: ColorMap sRGB,
  Normal BC5, fake reflection/detail/gradient/rim masks, dynamic lights; no
  Lumen/Nanite/static lighting.
- **Textures:** 119 unique / 165 refs (`DXT1` 63, `BC5` 53, `DXT5` 1,
  `B8G8R8A8` 1, `G8` 1). Slots: Color Map 67 assets, Normal Map 63, Fake
  Reflection Map 8, Detail Layer Map 2, etc.
- **Fidelity/gaps:** state exact; color banding/triplanar/fake-reflection math
  must be reconstructed and visually calibrated (G-01..G-04, G-08, G-09).

### 4.4 `fab_pbr_default_lit` - 32 (17 + 15) [approximate PBR]

- **UE:** `Surface / Opaque / MSM_DefaultLit`; 17 root Materials
  (`M_DefaultPreset` 10 assets, `M_Plastic_and_Metal` 5, `M_FIREE` 2,
  `Material_Mushroom` 2, plus single-asset roots such as `Bone_1`, `Bone_14`) and
  15 MICs; `TwoSided=true` only `MI_Gold`. Clip stored `0.3333` on 15 MICs,
  absent on roots; irrelevant for opaque. 0 zero-ref.
- **GNM state:** 3D opaque pass; HDR RGBA16F + D24S8; depth `LESS`, write on; cull
  BACK unless `MI_Gold` (NONE); blend off. VS `dg_mesh`; PS metallic-roughness PBR
  (BaseColor sRGB, Normal BC5, ORM linear) + dynamic lights + simple ambient
  constant.
- **Textures:** 72 unique / 122 refs (`DXT1` 49, `BC5` 22, `DXT5` 1). Slots:
  BaseColor 12 assets, Normal 12, ORM 10, `Occlusion_Roughness_Metallic` 2.
- **Fidelity/gaps:** PBR wiring/state exact; exact UE DefaultLit BRDF constants and
  tonemap need capture calibration (G-01..G-04, G-08).

### 4.5 `unlit_opaque_props` - 13 (5 + 8) [approximate math]

- **UE:** `Surface / Opaque / MSM_Unlit`; roots `bottlelight` (5 assets),
  `M_BoardLiquid` (3), `M_BoardEye_Stylized` (2), `M_FrozenMirror` (2),
  `M_BoardEye` (1, **zero direct refs**). 5 roots + 8 MICs; clip `0.3333` on 8
  MICs, absent on roots (opaque).
- **GNM state:** 3D opaque pass; HDR RGBA16F + D24S8; depth `LESS`, write on; cull
  BACK; blend off. VS `dg_mesh`; PS unlit-opaque flow/noise/frost animation using
  time + scalar/vector params, no lighting.
- **Textures:** 3 unique / 11 refs, all `DXT1`. Slots: FlowNoise 2 assets,
  FrostTexture 1, NoiseTexture 1. Static switches: `UseLiquidFlow` true 1,
  `UseRichLayers` true 1; `UseCrystal` and `UseWindow` are explicit false on 1
  asset each.
- **Fidelity/gaps:** unlit state exact; noise/flow/frost math reconstructed
  (G-01..G-04, G-09).

### 4.6 `masked_unlit_cutouts` - 10 (6 + 4) [high for state/unlit]

- **UE:** `Surface / BLEND_Masked / MSM_Unlit`; roots
  `BaseM_UnLitMasked_RemovePostProcess` (4), `BaseM_OverlayOutline` (2),
  `M_BoardLiquidBubble`, `M_Event000_FamWave`, `M_OpacityMask0`, `M_Outline`.
  `TwoSided=true` 9, false 1 (`M_Outline`); clip `0.3333` on 4 MICs, `0.5` on
  root `M_BoardLiquidBubble`, absent on the other 5 roots (default `0.3333`
  applies). 0 zero-ref.
- **GNM state:** 3D masked pass with PS discard below effective clip; HDR RGBA16F +
  D24S8; depth `LESS`, write on; cull NONE when two-sided, BACK otherwise; blend
  off. VS `dg_mesh` (outline variants may use vertex extrusion); PS unlit texture
  * colour/vertex colour + discard.
- **Textures:** 5 unique / 9 refs (`DXT5` 3, `BC7` 1, `DXT1` 1); slot `Texture`
  on 5 assets.
- **Fidelity/gaps:** alpha-test/two-sided/unlit sampling directly reproducible;
  outline vertex extrusion math pending mesh shader work (G-01..G-04, G-09).

### 4.7 `translucent_unlit_effects` - 19 (9 + 10) [high state, approximate math]

- **UE:** `Surface / BLEND_TranslucentGreyTransmittance / MSM_Unlit`;
  `TwoSided=true` 13, false 6; 9 roots include `BaseM_OverlayOutline_FocusGlow` 4,
  `BaseM_OverlayOutline_SoulGlow` 4, `M_EVE110_KeyFade` 3, `M_GodRay` 2,
  `M_Mat_Circle` 2, plus single-asset roots `M_AuraEffect`, `M_AuraEffectNoise`,
  `M_BOTTLE_Aura`, `T_DrinkDeck_Smoke_Mat`. Clip `0.3333` on 10 MICs,
  absent on roots (translucent, unused). 0 zero-ref.
- **GNM state:** 3D translucent pass sorted back-to-front; HDR RGBA16F + D24S8;
  depth `LESS` test, write off; cull NONE when two-sided else BACK; alpha blend
  `SRC_ALPHA/ONE_MINUS_SRC_ALPHA`. VS `dg_mesh` or billboard path; PS unlit sample
  * vertex/scalar colour * curve/gradient; optional CurveLinearColorAtlas lookup.
- **Textures:** 9 unique / 27 refs (`DXT5` 5, `DXT1` 2, `FloatRGBA` 1
  [`CA_Default` CurveLinearColorAtlas], `G8` 1). Slots: `Texture` 5 assets,
  `ColorCurve` 2. Static switches true: `UseFlicker` 2, `UseHalo` 2, `UsePulse` 2,
  `UseFimToneMapInverse` 2, `UseBurst` 1, `UseExit` 1; `UseWave` is explicit false
  on 2.
- **Fidelity/gaps:** blend/depth/cull/wiring exact; additive-like glow falloff and
  curve atlas evaluation need shader authoring and visual match (G-01..G-04,
  G-08, G-09).

### 4.8 `translucent_lit_glass` - 1 (1 + 0) [approximate math]

- **UE:** `M_CenterLowBottle_Front01`, `Surface / BLEND_TranslucentGreyTransmittance
  / MSM_DefaultLit / TwoSided=false`; no `TextureValues` slot; texture
  `T_CenterLowBottle_Front01` (PF_DXT5, sRGB) appears through
  `ReferencedTextures`/`ReferencedDefaultTextures` (2 refs).
- **GNM state:** 3D translucent pass; HDR RGBA16F (+ optional scene-colour
  refraction) + D24S8; depth `LESS`, write off; cull BACK; alpha blend. VS
  `dg_mesh`; PS Fresnel/roughness glass with dynamic light, unlit fallback not used.
- **Textures:** 1 unique / 2 refs (`DXT5` sRGB).
- **Fidelity/gaps:** translucency state exact; glass BRDF/Fresnel reconstructed
  (G-01..G-03, G-08).

### 4.9 `additive_unlit_effects` - 4 (2 + 2) [high state, approximate falloff]

- **UE:** `Surface / BLEND_Additive / MSM_Unlit / TwoSided=true`; roots
  `M_LightShaftCone` (+ MIC `_Event000`) and `M_BoardEyeHalo` (+ MIC), 0 zero-ref.
- **GNM state:** 3D additive pass after opaque, sorted; HDR RGBA16F + D24S8; depth
  `LESS`, write off; cull NONE; additive blend `SRC_ALPHA/ONE` (alpha `ONE/ONE`).
  VS `dg_mesh`; PS procedural color/falloff from vector/scalar params, **no texture
  sampling**.
- **Textures:** 0 slots / 0 refs. `M_LightShaftCone` uses `Color` vector and
  `Intensity`/`Opacity`/`EdgePower` scalars; `M_BoardEyeHalo` uses
  Streak/Halo colour vectors and 29 scalar params (depth fade, halo/streak sizes,
  timing).
- **Fidelity/gaps:** blend/depth/cull exact; soft falloff and halo timing math need
  visual tuning (G-01..G-04).

### 4.10 `paper2d_sprite_flipbook` - 4 (3 + 1) [high state + textures]

- **UE:** `Surface / MSM_Unlit / TwoSided=true`; 3 root Materials
  (`BaseM_SpriteMaterial`, `BaseM_SpriteMaterial_DisableDepthTest`,
  `BaseM_SpriteMaterial_DisableDepthTest_CustomDepth`) plus 1 MIC
  `MI_SpriteMaterialMask` (parent `BaseM_SpriteMaterial`; Masked, clip `0.3333`;
  so the `BaseM_SpriteMaterial` root accounts for 2 assets). The 3 roots are
  translucent; both `DisableDepthTest` roots set `bDisableDepthTest=true`.
- **GNM state:** 3D world-space sprite/flipbook pass after opaque; HDR RGBA16F +
  D24S8; depth `LESS`, write off for translucent; overlay/DisableDepthTest uses
  `ALWAYS`, no depth write; CustomDepth variant writes custom depth; cull NONE
  (two-sided); alpha blend, or `BLEND_Masked` discard on `MI_SpriteMaterialMask`.
  VS `dg_flipbook` (p67) using 2D 32-byte vertex ABI or world sprite mesh; PS
  `Texture * vertex tint * frame UV`.
- **Textures:** material records reference only
  `/Paper2D/PlaceholderTextures/DummySpriteTexture` (1 unique `DXT5`, 10
  slot/reference occurrences; placeholder, not content). Real content:
  - **527 `PaperSprite` records** each bind a real Texture2D (527 unique sprite
    textures, all sRGB: `BC7` 342, `DXT5` 185; 14 distinct dimensions: 256x256
    105, 1116x1116 104, 1920x1080 84, 1280x720 56, 1000x1000 47, 700x700 36,
    1200x1200 27, 1024x768 26, 720x720 17, 640x480 16, 384x384 6, plus
    2560x1440 / 1280x960 / 340x340 1 each). 352 sprites use
    `MI_SpriteMaterialMask`, 175 use engine `/Paper2D/TranslucentUnlitSpriteMaterial`.
  - **74 flipbooks** (74 manifest records): defaults 30
    `BaseM_SpriteMaterial_DisableDepthTest`, 11 `BaseM_SpriteMaterial`, 4
    `MI_SpriteMaterialMask`, 29 no default (component/actor override or inherited).
    Render hints: 40 `alpha_test=0,depth_test=1,overlay=0`; 30
    `alpha_test=0,depth_test=0,overlay=1`; 4 `alpha_test=1,depth_test=1,overlay=0`.
    Frames are pre-rasterised RGBA8 sRGB atlases (manifest `pixel_format=rgba8`,
    `srgb=true`), not cooked UE textures; upload as `GNM_FMT_R8G8B8A8_SRGB`.
- **Fidelity/gaps:** state, flipbook UV/render-hint wiring and texture set are
  complete; `dg_flipbook` shader/pipeline is PENDING p67/p23 (G-02..G-04, G-08).

### 4.11 `chroma_key_media` - 6 (4 + 2) [BLOCKED on video decode]

- **UE:** `BaseM_ChromaKey` (`Surface / Masked / Unlit`, MIC `MI_Fam_Movie`),
  `BaseM_ChromaKeySimple` (`MD_UI / Masked / Unlit`, MIC
  `MI_Boot_Fam_ChromaKey`), `M_EventScript` and `MP_Logo_Video_Mat`
  (`MD_UI / Opaque / DefaultLit`; UI video sampling is effectively unlit).
  Clip `0.3333` on the 2 MICs, absent (default) on roots. 0 zero-ref.
- **GNM state:** MD_UI assets on 2D UI pass (LDR `RGBA8_SRGB`, no depth, cull NONE,
  bilinear clamp); Surface `BaseM_ChromaKey` on 3D masked pass (HDR + D24S8,
  `LESS` write on, cull BACK) with chroma-key PS discard. VS `dg_ui`/2D quad for
  MD_UI, `dg_mesh` for Surface; PS samples dynamic MediaTexture, computes
  chroma-key alpha (`Chroma_Key_Alpha` function family) and optional mouth overlay
  (`UseMouthOverlay` static switch 1 asset); discard or blend.
- **Media refs (16 occurrences, 6 materials, 6 unique MediaTextures):**
  `BaseM_ChromaKey` -> `MT_MainGame_Fam_00` + `MT_MainGame_Fam_01` (Texture00/01,
  referenced_texture, referenced_default_texture); `MI_Fam_Movie` ->
  `MT_MainGame_Fam_00` (Texture00) + `MT_MainGame_Fam_01` (referenced_default_texture);
  `BaseM_ChromaKeySimple` -> `MP_MainGame_Runskill_Video`; `MI_Boot_Fam_ChromaKey`
  -> `MT_Boot_Fam`; `M_EventScript` -> `MT_EventScript`; `MP_Logo_Video_Mat` ->
  `MP_Logo_Video`. An additional `FILTER_FAM_Light` sRGB DXT5 and the engine
  default `Black` DXT1 texture are referenced by the chroma materials (8 unique
  total: 6 Media + `FILTER_FAM_Light` + `Black`, 21 refs).
- **Blocker:** all 8 inventory MediaTextures (7 `/Game` + `/CommonUI/DefaultMediaTexture`)
  have zero cooked pixels. 6 are referenced by game materials; the 2 unreferenced
  ones are `/Game/.../MT_Comic_Movie` and `/CommonUI/DefaultMediaTexture`.
  Video decode + per-frame RGBA upload is p60; chroma threshold/mouth math must
  be reconstructed (G-01, G-03, G-06, G-08).

### 4.12 `t2darray_animation` - 2 (2 + 0) [BLOCKED on array upload]

- **UE:** `BaseM_T2DArrayAnimation` (`MD_UI / Translucent / DefaultLit`) and
  `BaseM_T2DArrayAnimation_RemovePostProcess_CustomDepth` (`Surface / Translucent
  / Unlit`, stored `OpacityMaskClipValue=0.5`; unused while translucent). Both
  have `TextureArray` slot pointing to placeholder
  `T2DArray_Empty` (PF_Unknown, skipped, no pixels); 6 placeholder refs total.
- **GNM state:** UI variant on LDR `RGBA8_SRGB` 2D pass; Surface variant on HDR +
  D24S8/custom depth translucent world-space widget pass. VS 2D/widget quad with
  slice/frame params; PS samples `Texture2DArray` at `floor(FrameIndex)` with
  optional crossfade and chroma-key alpha function; alpha blend.
- **Real data:** 9 game Texture2DArrays exist for runtime binding (see 5.4);
  `T2D_ColorNoise` is also referenced by `M_PostProcess_Drunk`.
- **Blocker:** baseline device only creates `GNM_TEXTURE_2D`; GNM array upload,
  slice indexing and shader slice select are PENDING p24/p23 (G-03, G-07, G-08).

### 4.13 `ui_umg_3d_materials` - 12 (10 + 2) [implementable UI, approximate FX]

- **UE:** 9 `MD_UI` + 3 `Surface` assets. Blends: Additive 3
  (`M_UI_BurnFireField`, `M_UI_BurnParticle`, `M_UI_BurnStreak`), Masked 1
  (`M_SkillCard`), Translucent 7 (`M_SkillCardBurn`, `M_SkillCardUse`,
  `M_FontGlow`, `MI_FontGlow_Outline`, `MI_FontGlow_Outline_BlackBelt`,
  `BaseM_Widget3DPassThrough_RemovePostProcess` + `_CustomDepth`), Opaque 1
  (`M_BurnPBake`, Surface/Unlit). Shading DefaultLit 7 / Unlit 5. Clip `0.3333`
  on 2 MICs, `0.5` on root `BaseM_Widget3DPassThrough_RemovePostProcess_CustomDepth`,
  absent on the other 9 roots. Two zero-ref assets: `M_SkillCard`,
  `M_SkillCardUse`.
- **GNM state:** MD_UI on LDR `RGBA8_SRGB` 2D pass (no depth, cull NONE), blend per
  asset (Opaque off; Translucent alpha blend; Additive `SRC_ALPHA/ONE`; Masked
  discard). Surface widget pass-through variants on HDR scene + D24S8/custom
  depth. VS `dg_ui`/`dg_text` 32-byte 2D vertex; PS `dg_ui`/`dg_text` permutations
  for font glow outline, burn/dissolve noise, skill-card use, SlateUI/PTex handles.
- **Textures:** 4 unique / 24 refs (`DXT5` 1, `DXT1` 1, `B8G8R8A8` 1, `FloatRGBA` 1
  - likely visual/noise/curve data). Slots: `Texture` 3 assets, `PTex` 2,
  `SlateUI` 2, `NoiseTex` 1. `PTex`/`SlateUI` are widget render-target/batching
  handles, not cooked texture assets.
- **Fidelity/gaps:** basic UI blending/sampling and font glow can be implemented
  directly; burn/dissolve/skill-card and Widget3DPassThrough/custom-depth math need
  shader reconstruction; PTex needs a UI render graph (G-01..G-04, G-08, G-09).

### 4.14 `postprocess_gameplay` - 31 (14 + 17) [BLOCKED on HDR scene + depth MRT]

- **UE:** all 31 effective `MD_PostProcess / Opaque` (14 DefaultLit, 17 Unlit).
  Families: `M_PP_LevelLook` + 6 MICs (L2/L3/L4 + `_Search`), `M_PostProcess_Drunk`
  + 5 MICs `MI_PostProcess_Drunk_00..04`, `M_PP_SRSCelOutline` + 2 MICs,
  `M_PostProcessFrost` + `PP_FrostScreenFX`, `M_SRS_BASE_CelShader` + MIC,
  `PP_GradientBG` + `_Blue`, plus `PP_RunSkill`(+Inst), `M_PP_NegaPulse`,
  `M_PP_RadialBlur`, `M_PP_ChobiDofBlur`, `PP_Outline`, `PP_ColorBasedOutlines`,
  `M_Fog`, `M_Fog_PostTranslucent`.
- **Blendable placement (12 of 31 in this category; 37 total including 25 outline
  library):** `BL_BeforeTranslucency` 11 (`M_PP_SRSCelOutline`, both SRSOutline
  MICs, `M_SRS_BASE_CelShader`, its MIC, `M_Fog`, `PP_Outline`,
  `PP_ColorBasedOutlines`, `PP_GradientBG`, `PP_GradientBG_Blue`,
  `M_PP_ChobiDofBlur`), `BL_BeforeTonemapping` 1 (`M_Fog_PostTranslucent`).
  Priorities seen: 5 (LevelLook family), 10 (`M_PP_NegaPulse`), 99
  (`PP_ColorBasedOutlines`), 101 (`M_PP_SRSCelOutline`/MICs), 126 (`M_Fog`/
  `M_Fog_PostTranslucent`), 500 (`PP_Outline`), 1000 (`M_PP_ChobiDofBlur`); some
  entries have null priority. `BlendableOutputAlpha=true` within this category:
  `M_Fog`, `M_Fog_PostTranslucent`, `M_PP_SRSCelOutline`, both SRSOutline MICs,
  `M_SRS_BASE_CelShader`, its MIC (7; remaining 23 output-alpha assets are the
  outline library). 8 zero-ref assets: `M_PP_RadialBlur`, `PP_RunSkill_Inst`,
  `M_PP_ChobiDofBlur`, `MI_PostProcess_Drunk_00..04`.
- **GNM state:** fullscreen triangle in HDR chain after scene render
  (`BL_BeforeTranslucency`) or after translucent (`BL_BeforeTonemapping`); reads
  scene HDR colour + depth + custom-depth/stencil (`r.CustomDepth=3`), ping-pong
  `RGBA16F`; depth test ALWAYS/write off, cull NONE, blend off (weighted alpha
  composite when output alpha true). VS `dg_postprocess` fullscreen; PS permutation
  per family (LUT level-look, cel-outline edge detect + 14 gradient textures,
  drunk swirl/noise on `T2D_ColorNoise`, frost, nega-pulse, radial/DOF blur,
  gradient background, colour outline, fog, cel shader).
- **Textures:** 21 unique / 119 refs (20 `Texture2D` + 1 `Texture2DArray`; `Texture2D`
  formats `B8G8R8A8` 10, `G8` 4, `DXT1` 2, `BC7` 2, `DXT5` 1, `BC5` 1; the array is
  `T2D_ColorNoise` 15-slice `DXT1`). `M_PP_SRSCelOutline` + its 2 MICs each
  carry 14 gradient slots (`SB/H/R/S/RB/HB/RS/RSB/MR/MRB/MS/MSB/MH/MHB Gradient`);
  LevelLook family has LUT_BG/LUT_Fam/Smoke/Smoke2/Grain/Blobs/Screen slots
  (7 slots on full variants). `M_PostProcess_Drunk` references `T2D_ColorNoise`.
- **Runtime post-process volumes [CONFIRMED from features.json]:** 9 volume actors,
  13 components with settings, 6 unbound. Weighted blendables: `PP_Outline` 6,
  `MI_PP_SRSOutline_Search` 3, `PP_FrostScreenFX` 3, `MI_PP_SRSOutline` 2,
  `DA_PPDark_MainGame` 2, `DA_PPDark_SearchLose` 1, `PP_GradientBG_Blue` 1, four
  `LV_Sandbox_MainGame_Fog_*` actor keys 1 each. `M_PostProcess_Drunk` is driven
  through DataAssets `DA_PPDark_MainGame` (`NoiseAdd=0.165`) and
  `DA_PPDark_SearchLose` (`DarkAdd=0.5`).
- **Blocker:** no HDR target, depth/custom-depth MRT, scene colour copy or
  fullscreen post chain exists in baseline; all 31 assets are NOT YET RENDERABLE
  (G-01..G-03, G-05, G-08, G-09). `M_PP_SRSCelOutline` and the fog/outline families
  are core gameplay presentation, not optional polish.

### 4.15 `postprocess_srs_outline_library` - 25 (25 + 0) [BLOCKED + zero refs]

- **UE:** `M_SRS_Outline01`..`M_SRS_Outline25` (`MD_PostProcess / Opaque /
  DefaultLit / TwoSided=false`); all 25 set `BlendableLocation=BL_BeforeTranslucency`,
  priorities 101..125 (one per variant), `BlendableOutputAlpha=true` on 23
  (`M_SRS_Outline04` and `M_SRS_Outline24` are false). Clip absent (post only).
  **All 25 have zero direct package references** in the raw dump; runtime
  selection/activation is unproven.
- **GNM state:** fullscreen outline pass in HDR chain (same as 4.14); no texture
  slots (0 refs), scene colour/depth/custom-depth generated inputs; VS
  `dg_postprocess`; PS parameterized outline variant (15 unique functions each:
  contrast/BW, scale, vector length, component split, inverse transform matrix,
  lerp 3-colour, screen resolution).
- **Textures:** none.
- **Fidelity/gaps:** state and variant parameters (priorities/output alpha) are
  exact; activation is unproven and HDR/post inputs are absent (G-01..G-03, G-05,
  G-09).

### 4.16 `postprocess_debug_calibration` - 5 (2 + 3) [BLOCKED, low gameplay priority]

- **UE:** `M_SRS_Warning` + MICs `MI_SRS_InsufficientQuality_Warning`,
  `MI_SRS_InsufficientQuality_Fog_Warning`,
  `MI_SRS_ProjectSetting_Warning` (4 assets; Warning Texture slot), and
  `M_SRS_LC_Calibration` (light-colour calibration via
  `MF_SRS_SceneTexture_LightColor`). Domain `MD_PostProcess / Opaque`; shading
  DefaultLit 2 / Unlit 3. None set BlendableLocation or priority (effective null).
  `M_SRS_Warning` has 3 direct refs; the other 4 assets have 0.
- **GNM state:** fullscreen debug overlay (or final overlay) in HDR/LDR chain;
  depth ALWAYS/write off, cull NONE, blend off; VS `dg_postprocess`; PS samples
  the `Warning Texture` slot (3 assets) or scene light colour. 4 unique / 7 refs
  (`B8G8R8A8` 3, `DXT5` 1).
- **Fidelity/gaps:** state known, debug-only, blocked on post-process inputs
  (G-01..G-03, G-05, G-09).

---

## 5. Cross-cutting material systems

### 5.1 Texture reference table (all 263 game assets)

**245 unique textures, 614 reference occurrences, 100% resolved** to
`texture_semantics.json`/`texture_inventory.json`.

| Dimension | Distribution |
| --- | --- |
| Class | `Texture2D` 236, `MediaTexture` 6, `Texture2DArray` 2 (T2D_ColorNoise + placeholder), `CurveLinearColorAtlas` 1 (`CA_Default`) |
| Pixel format | `PF_DXT1` 123, `PF_BC5` 76, `PF_B8G8R8A8` 15, `PF_DXT5` 13, `PF_G8` 6, `PF_BC7` 3, `PF_FloatRGBA` 2, `MediaTexture` none 6, `PF_Unknown` 1 |
| sRGB | true 123, false 107, unknown 15 (6 MediaTextures + 9 engine/placeholder/curve entries) |
| Mips | 11 mips 181, 10 mips 8, 1 mip 35, 9 mips 3, 6/7/8 mips 7, 5 mips 2, 12 mips 2, 0 mips 6 (Media), unknown 1 |
| GNM owner | p24 239, p60/p23 (MediaTexture) 6 |

The 9 non-media sRGB-unknown entries are engine/placeholder assets:
`/Engine/EngineMaterials/FlatNormal` (BC5), `Good64x64TilingNoiseHighFreq` (G8),
`/Engine/EngineResources/Black|DefaultTexture|WhiteSquareTexture` (DXT1 engine
defaults), `LowResBlurredNoise` (G8), `Black_1x1_EXR_Texture` (FloatRGBA),
`/Game/_Fab/AnimeAuraVFX/Curves/CA_Default` (CurveLinearColorAtlas float), and
`/Paper2D/PlaceholderTextures/DummySpriteTexture` (DXT5 placeholder). Their formats
imply linear for BC5/G8/FloatRGBA; the three DXT1 engine defaults and the Paper2D
placeholder have no semantic flag and should not drive visual parity decisions.

Texture slots by category (asset_count; top slots): SRS masked Base Texture 24 /
Normal Texture 10 / Metallic Texture 3; SRS translucent Pattern Texture+Base Texture 2 each; AdvStylized Color Map
67 / Normal Map 63; Fab PBR BaseColor 12 / Normal 12 / ORM 10; unlit opaque
FlowNoise 2 / FrostTexture 1 / NoiseTexture 1; masked cutouts Texture 5; translucent
unlit Texture 5 / ColorCurve 2; glass none; additive none; sprites SpriteTexture 3;
chroma Texture00 2 / Texture 2 / MouthTexture 1 / Texture01 1; arrays TextureArray
2; UI Texture 3 / PTex 2 / SlateUI 2 / NoiseTex 1; postprocess gameplay 119 refs
across 21 textures; outline library 0; debug Warning Texture 3. Complete per-asset
texture refs and the full 245-row table are in `material_gnm_map.json`.

### 5.2 UI / UMG / Slate materials

`analysis/ui/widget_inventory.json` records **12 material packages referenced by
widgets** (10 game + 2 engine), 14 widget reference entries, **20 reference
occurrences**, 0 unresolved, plus **4 non-widget UI material assets** and 9
external material-reference entries (material assets imported across widget
package boundaries).

| Material package | Origin / category | Widget refs (count) | Total occ |
| --- | --- | --- | ---: |
| `M_UI_HoldProgress` | engine, referenced by UI | `WBP_VirtualPointer` 1 | 1 |
| `M_UI_VirtualPointer` | engine, referenced by UI | `WBP_VirtualPointer` 1 | 1 |
| `M_BurnPBake` | game, `ui_umg_3d_materials` | `WB_MainGame_BeforeStart_V2` 1 | 1 |
| `M_UI_BurnFireField` | game, `ui_umg_3d_materials` | `WB_CardBurnFX` 1 | 1 |
| `M_SkillCardBurn` | game, `ui_umg_3d_materials` | `WB_MainGame_BeforeStart_V2` 1 | 1 |
| `BaseM_ChromaKeySimple` | game, `chroma_key_media` | `WB_MainGame_RunSkill` 1 | 1 |
| `BaseM_T2DArrayAnimation` | game, `t2darray_animation` | `WB_PlayerAnimation` 2 | 2 |
| `MI_Boot_Fam_ChromaKey` | game, `chroma_key_media` | `WB_Boot` 1, `WB_LanguageSelect` 1 | 2 |
| `MI_FontGlow_Outline` | game, `ui_umg_3d_materials` | `WB_ApproachMessage` 1, `WB_MainGame_DialogueText` 6 | 7 |
| `MI_FontGlow_Outline_BlackBelt` | game, `ui_umg_3d_materials` | `WB_MessageBlackBelt` 1 | 1 |
| `M_EventScript` | game, `chroma_key_media` | `WB_Title` 1 | 1 |
| `MP_Logo_Video_Mat` | game, `chroma_key_media` | `WB_Boot` 1 | 1 |

Non-widget UI material assets: `MI_Boot_Fam_ChromaKey`, `MI_FontGlow_Outline`,
`MI_FontGlow_Outline_BlackBelt` (all MIC) and `M_FontGlow` (Material) - the font
glow root plus its two outline MICs, and the boot chroma-key MIC. Other UMG
materials are referenced through game package imports rather than widget-level
references and are covered by sections 4.11-4.13.

Target UI contract: LDR `GNM_FMT_R8G8B8A8_SRGB` 2D orthographic pass after
post-process (no depth, cull NONE, bilinear + clamp, per-asset blend/discard);
p60 32-byte 2D vertex ABI + PS user-data0 `{GnmTexture, GnmSampler}`; `dg_ui` /
`dg_text` permutations PENDING p67/p60. `texture_inventory.json` holds 98 textures
under `/Game/Bacchus/Art/UI/` (94 Texture2D, 3 MediaTexture, 1 Texture2DArray; 95
extracted, 3 MediaTexture skipped) plus engine UI textures; PTex/SlateUI material
params are render-target/batching handles and are intentionally not resolved as
texture assets.

### 5.3 Media / chroma-key materials

- 6 game materials reference MediaTextures (16 occurrences, 8 material-media
  pairs, 6 unique MediaTextures); mapping is listed in section 4.11.
- Inventory has 8 `MediaTexture` assets (7 `/Game`, 1 `/CommonUI/DefaultMediaTexture`);
  all are `skipped` for extracted pixels because they have no cooked pixel data.
  6 are referenced by the 6 game materials above; the 2 unreferenced assets are
  `/Game/Bacchus/Art/UI/Comic/MT_Comic_Movie` and
  `/CommonUI/DefaultMediaTexture`.
- `widget_inventory.media_inventory` has 12 entries mixing 4 `FileMediaSource`
  (external MP4 paths), 3 UI `MediaPlayer` (Boot, Comic, RunSkill), 2 external
  `MediaPlayer` (`MP_EventScript`, `MP_Logo`), and 3 UI `MediaTexture` entries
  (`MT_Boot_Fam`, `MT_Comic_Movie`, `MP_MainGame_Runskill_Video`). Do not confuse
  these 12 mixed entries with the 8 MediaTexture assets.
- **BLOCKER:** needs p60 decode + per-frame RGBA upload to a dynamic GNM texture;
  auto-clear color `00FF00` on the RunSkill media texture (from e09 features) is
  the chroma-key background for `BaseM_ChromaKeySimple`. Threshold and mouth-overlay
  math are not cooked (G-06, G-01, G-08).

### 5.4 Texture2DArray animation materials

9 game `Texture2DArray` assets (the inventory has 12 arrays total; the other 3 are
engine `/Engine/...` arrays not referenced by any of the 263 game materials):

| Asset | Size | Slices | Container | sRGB | Status |
| --- | --- | ---: | --- | --- | --- |
| `T2DArray_Choise_No` | 1920x1080 | 6 | `PF_DXT1` | true | extracted |
| `T2DArray_Choise_Wait` | 1920x1080 | 4 | `PF_DXT1` | true | extracted |
| `T2DArray_Choise_Yes` | 1920x1080 | 5 | `PF_DXT1` | true | extracted |
| `T2DArray_Empty` | - | - | none | true | skipped (placeholder, no pixels) |
| `T2DArray_Player_Cheer` | 1920x1080 | 7 | `PF_DXT1` | true | extracted |
| `T2DArray_Player_Drink` | 1920x1080 | 12 | `PF_DXT1` | true | extracted |
| `T2DArray_Player_WaitCheer` | 1920x1080 | 1 | `PF_DXT1` | true | extracted |
| `T2D_ColorNoise` | 1280x720 | 15 | `PF_DXT1` | true | extracted |
| `T2DA_Number` | 317x438 | 24 | `PF_B8G8R8A8` | true | extracted |

Material refs: `BaseM_T2DArrayAnimation` and its `_RemovePostProcess_CustomDepth`
variant bind placeholder `T2DArray_Empty` via `TextureArray` slot/refs;
`M_PostProcess_Drunk` binds `T2D_ColorNoise` (default/texture refs). The five
`BCS_TextureArrayFrameMap` tables (148 frames -> 6/4/5/7/12 slices per e09) map
frames to slices at runtime. Target: `GNM_TEXTURE_2D_ARRAY` upload + slice-index
uniform/vertex attribute + `dg_ui`/`dg_postprocess` sampling; PENDING p24/p23
(G-07, G-03, G-08).

### 5.5 Sprites, flipbooks and 3D meshes

- **Static meshes:** 89 meshes, 125 material slots: 109 game-material slots (90
  unique game assets), 14 engine `WorldGridMaterial` slots (on meshes whose
  material should be assigned at runtime or is a grid default), 2 empty slots.
- **PaperSprites:** 527 total, 352 `MI_SpriteMaterialMask`, 175 engine
  `TranslucentUnlitSpriteMaterial`; all 527 bind 527 unique resolved sRGB
  `Texture2D` assets (342 BC7, 185 DXT5; 14 distinct dimensions, largest
  2560x1440, with 256x256 105, 1116x1116 104, 1920x1080 84 and 1280x720 56).
  Sprite materials in the 263 table only carry the placeholder slot; actual
  per-sprite texture binding is required at draw time.
- **PaperFlipbooks:** 74 total; defaults and render hints are detailed in 4.10.
  Flipbook frames are pre-rasterised RGBA8 sRGB atlases (`flipbook_manifest.json`,
  1,762 frames per e09) and are not UE texture objects; upload via p24/p60 as
  `GNM_FMT_R8G8B8A8_SRGB` with per-frame UV rect + tint. Overlay/depth-test flags
  directly drive the `dg_flipbook` depth permutations. PENDING p67/p23.
- **Unreal static-mesh vertex layout:** p67 `dg_mesh` layout (60/64-byte stride)
  covers position/normal/UV0/tangent/vertex colour/UV1 for the material families
  above; skeletal paths remain p23's responsibility (no game skinning extension is
  asserted by this study).

### 5.6 Post-process stack and volumes

- 61 `MD_PostProcess` assets = 31 gameplay + 25 outline library + 5 debug/
  calibration. Fullscreen chain inputs: HDR scene colour, scene depth, custom
  depth/stencil (`r.CustomDepth=3`), `ScreenResolution` 1920x1080, optional MPC
  light vectors (`MPC_LightColors`, `MPC_SRS_SelectedDirectionalLight`).
- Placement: 37 assets set `BlendableLocation` (36 `BL_BeforeTranslucency`, 1
  `BL_BeforeTonemapping`); 30 set `BlendableOutputAlpha=true`; 0 set effective
  `bIsBlendable=true` (serialized false/omitted). Priorities span 5 (LevelLook),
  10 (NegaPulse), 99 (ColorBasedOutlines), 101-125 (SRS outline library; 101 also
  shared by gameplay SRS/cel outline entries), 126 (fog), 500 (PP_Outline), 1000
  (Chobi DoF). Entries with null priority have no serialized priority; their
  ordering must be established from runtime/volume state (hypothesis, unproven).
- Weighted blendables from the 13 settings components / 9 volumes (`features.json`):
  `PP_Outline` 6, `MI_PP_SRSOutline_Search` 3, `PP_FrostScreenFX` 3,
  `MI_PP_SRSOutline` 2, `DA_PPDark_MainGame` 2, `DA_PPDark_SearchLose` 1,
  `PP_GradientBG_Blue` 1, 4 fog actor entries 1 each (11 exact keys in JSON,
  including `.N` actor suffixes).
- Drunk effect data: `M_PostProcess_Drunk` gets `NoiseAdd=0.165` from
  `DA_PPDark_MainGame` and `DarkAdd=0.5` from `DA_PPDark_SearchLose`; its texture
  `T2D_ColorNoise` is a 15-slice `DXT1` sRGB array.
- **BLOCKER:** baseline has no HDR target/MRT/custom depth/fullscreen post chain;
  implementing the 37-asset blendable contract and 30-alpha composite is p23/p24/
  p67 work, not a material-only change (G-05, G-02, G-03, G-08, G-09).

### 5.7 Engine default materials directly referenced by game packages

75 engine Material/MIC exports exist in the dump; 5 are directly referenced by
game packages (192 game-package reference entries / 252 raw hits):

| Engine asset | Type / effective | Game packages | Raw hits | GNM handling |
| --- | --- | ---: | ---: | --- |
| `/Engine/BasicShapes/BasicShapeMaterial` | Material, Surface/Opaque/DefaultLit | 1 (`BP_Board`) | 2 | opaque DefaultLit mesh state (PBR fallback) |
| `/Engine/EngineDebugMaterials/BlackUnlitMaterial` | Material, Surface/Opaque/Unlit | 1 (`LV_Sandbox_MainGame_Env.umap`) | 1 | opaque unlit black |
| `/Engine/EngineMaterials/WorldGridMaterial` | Material, Surface/Opaque/DefaultLit | 14 (meshes incl. SM_BoardLiquid_Wave, SM_Relief*) | 72 | opaque DefaultLit grid/world fallback (should not be final art for game props) |
| `/Paper2D/TranslucentUnlitSpriteMaterial` | MIC; parent `/Paper2D/DefaultSpriteMaterial`; BPO blend Translucent, shading Unlit, two-sided, clip `0.3333`; effective Surface/Translucent/Unlit | 175 (PaperSprites) | 175 | unlit translucent sprite, alpha blend, cull NONE, no depth write (pixel shader uses per-sprite texture) |
| `/Niagara/DefaultAssets/DefaultSpriteMaterial` | Material, Surface/Additive/Unlit | 1 (`NS_Firefly_Fam`) | 2 | additive unlit sprite particle |

Engine MICs resolve properties from parent + `base_property_overrides`: e.g.
`TranslucentUnlitSpriteMaterial` inherits parent `/Paper2D/DefaultSpriteMaterial`
(Surface, Masked, Unlit, two-sided) then overrides blend to Translucent, giving
effective Surface / Translucent / Unlit / two-sided / clip `0.3333`. All 5 map
onto the same GNM state rules as game assets with equal domain/blend/shading;
they are recorded in `engine_materials` and `engine_materials_directly_
referenced_by_game` (with `effective` and raw `base_property_overrides`) but
excluded from the 263 count. The duplicate engine package
`/Engine/EditorMaterials/Dataflow/DataflowTwoSidedVertexMaterial` exports both
`DataflowTwoSidedVertexMaterial` and `SculptMaterial`; it has zero game refs.

---

## 6. Fidelity summary and gaps

| Fidelity level | Assets | Categories |
| --- | ---: | --- |
| `high_for_state_and_texture` | 4 | Paper2D sprites/flipbooks |
| `high_for_state_and_unlit` | 10 | masked unlit cutouts |
| `high_for_state_approximate_for_falloff` | 4 | additive unlit effects |
| `high_for_state_approximate_for_math` | 19 | translucent unlit effects |
| `implementable_ui_approximate_effects` | 12 | UI/UMG materials |
| `approximate_pbr_reconstruction` | 32 | Fab PBR DefaultLit |
| `approximate_reconstruction_required` | 113 | SRS masked 29 + SRS translucent 3 + AdvStylized 67 + unlit opaque 13 + lit glass 1 |
| `blocked_on_video_decode` | 6 | chroma-key/media |
| `blocked_on_array_texture_upload` | 2 | Texture2DArray animation |
| `blocked_on_hdr_scene_and_depth_mrt` | 31 | postprocess gameplay |
| `blocked_zero_direct_references_and_no_postprocess` | 25 | SRS outline library |
| `blocked_no_postprocess_and_debug_only` | 5 | debug/calibration |
| **Total** | **263** | |

### Gap list (`gaps` in JSON)

- **G-01 cooked graphs absent:** no Material expression graph/HLSL in the cook;
  only parameter lists, `FunctionInfos`, `TextureValues`, `ReferencedTextures`,
  connected-mask and `bHas*` flags survive. Exact math must be reconstructed or
  matched against Windows captures.
- **G-02 3D GNM path absent in baseline:** only 2D clear/triangle/`dg_2d` shaders
  exist; no depth, cull, 3D lighting, 60/64-byte vertex layout or shader bank yet
  (p23/p67).
- **G-03 baseline device caps:** one `RGBA8_SRGB` RT, no depth,
  `GNM_TEXTURE_2D`/`RGBA8_UNORM`/1 mip/`DISPLAY_LINEAR`, `CULL_NONE`,
  `DEPTH_COMPARE_NEVER`.
- **G-04 BCn/tiling/mips/arrays:** BC1/3/5/7, R8, BC7 sRGB, array, float and
  THIN_2D tiling uploads are p24 work, not in baseline.
- **G-05 post-process MRT/HDR/custom depth:** 61 `MD_PostProcess` assets need
  HDR RGBA16F ping-pong, scene depth and custom-depth/stencil (`r.CustomDepth=3`);
  none exist in baseline.
- **G-06 media/video:** 8 inventory MediaTextures (7 `/Game` + 1 `/CommonUI`) have
  zero cooked pixels; 6 game MediaTextures feed 6 game materials; p60 decode +
  per-frame RGBA upload PENDING.
- **G-07 Texture2DArray:** 9 game arrays feed t2darray animation and drunk PP;
  GNM array upload + slice index PENDING p24/p23.
- **G-08 sRGB:** BC3_SRGB/BC5/array SRGB view exact GNM enum support not
  hardware-verified; baseline RT is `GNM_FMT_R8G8B8A8_SRGB`; 15 material texture
  entries have unknown sRGB semantics (6 Media + 9 engine/placeholder/curve).
- **G-09 implicit/dynamic references:** 40 game materials have zero direct package
  references in the raw dump: 25 outline library (`M_SRS_Outline01..25`), 8
  gameplay post-process (`M_PP_RadialBlur`, `PP_RunSkill_Inst`,
  `M_PP_ChobiDofBlur`, `MI_PostProcess_Drunk_00..04`), 2 UI (`M_SkillCard`,
  `M_SkillCardUse`), 4 debug/calibration (3 warning MICs + `M_SRS_LC_Calibration`)
  and 1 unlit (`M_BoardEye`). They are mapped, but runtime activation must be
  probed.
- **G-10 UE5.8 SM5 shaders cannot run on PS4:** all material shaders must be
  re-authored in the p67 shader bank and validated visually against Windows
  captures.

### Other limitations

- Cooked MICs often store effective values rather than only explicit overrides;
  effective resolution uses the stored values and raw BPOs are preserved per asset
  for audit.
- Engine `TranslucentUnlitSpriteMaterial` is an engine MIC; its `effective`
  state is resolved from parent `/Paper2D/DefaultSpriteMaterial` plus its
  `base_property_overrides` (`blend=BLEND_TranslucentGreyTransmittance`,
  `shading=MSM_Unlit`, `two_sided=true`, `opacity_mask_clip=0.3333`). It is an
  engine fallback record, not one of the 263 game `effective` records.
- `OpacityMaskClipValue` absence on roots is the UE default, not "no clipping";
  the builder substitutes `0.3333` in per-asset GNM alpha-test strings only.
- Pixel-level deliverables (exact shader math, burn/chroma thresholds, blur kernels,
  BRDF constants) are outside what the cooked material metadata can prove; this
  study defines the render state/texture/parameter contract and flags math as
  approximate.
- No PS4 hardware or shader-binary test was executed here; all target states are
  host-side specification only. Console validation remains PENDING.

---

## 7. Reproduction, validation and handoff

### 7.1 Commands

Run from `repo/`:

```powershell
# regenerate derived raw material extract from the e09 probe dump (dump outside repo)
python tools\rendering\extract_material_raw.py `
  --dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl

# build the map (deterministic)
python tools\rendering\build_material_gnm_map.py

# full validation: schema, 14 invariants, counts, no duplicate/missing state,
# texture table length, and deterministic byte-for-byte rebuild
python tools\rendering\build_material_gnm_map.py --check

# syntactically validate JSON
python -m json.tool analysis\rendering\material_gnm_map.json > $null
```

Expected last line of `--check`:
`PASS material_gnm_map.json: schema=dgps4.material_gnm_map/1 categories=16
materials=263 unique_textures=245 invariants=14`.

### 7.2 Verified invariants (14/14, output `verification.all_ok=true`)

raw Material/MIC exports 338; game material interfaces 263 (104 Material + 159 MIC);
category counts match expected and sum 263; every game asset has a category and GNM
state; model-inventory 305 fully matched (0 missing/unmatched; 2 layers); engine
exports 75 (74 unique packages, 1 duplicate package); 5 engine materials directly
referenced by game; 44 game functions / 42 MaterialFunction + 2 layers; 245/245
texture references resolved; post-process domain 61; UI widget material packages 12
(10 game + 2 engine); texture table non-empty (245 unique / 614 occurrences); every
`BLEND_Masked` asset has a numeric discard threshold (47/47).

### 7.3 Handoff by owner

- **p57 / p23 (3D, shaders, lighting):** consume per-asset `gnm` state and category
  `CATEGORY_SPECS` for `dg_mesh` permutations; validate the 3D opaque/masked/
  translucent/additive draw order, depth write rules, flipbook overlay/CustomDepth
  permutations, and custom-depth MRT needs for widgets/post. p57's
  `scene3d_inventory.json` should carry the material category IDs.
- **p24 (textures):** execute section 3.3 format table: BC7/BC1/BC3/BC5/BC7 sRGB,
  BGRA8, R8, RGBA16F, mips/THIN_2D tiling, Texture2DArray upload, dynamic media
  RGBA8 update; preserve the 245-entry texture reference table for coverage tests.
- **p67 (shader bank):** author `dg_ui`, `dg_text`, `dg_mesh`, `dg_skinned`,
  `dg_flipbook`, `dg_postprocess` against sections 3.4 and 4; all math beyond
  state/texture wiring is reconstruction pending captures. Keep dg_mesh layout
  60/64 bytes and p60 32-byte 2D vertex ABI.
- **p60 (2D/UI/video):** 12 widget material packages (20 occurrences) + 4
  non-widget UI assets; UI pass LDR RGBA8_SRGB, alpha/additive/masked behaviour,
  font-glow MICs, media chroma-key per-frame upload and UI array playback.
- **p23/p57 integrate post-process order:** 37 blendable-location assets (36
  BeforeTranslucency, 1 BeforeTonemapping), priorities 5..1000, 30 output-alpha
  composites, 9 volumes/13 components, drunk DataAssets; 25 outline library
  variants currently have zero direct refs and should be treated as runtime-
  selectable until a probe proves activation.
- **Remaining unknowns to probe on Windows (p02/p49/p52):** actual activation of
  40 zero-ref materials, runtime selection of outline variants, exact chroma-key
  threshold/mouth overlay, burn/dissolve/font-glow math, LUT mapping of
  `M_PP_LevelLook` L2/L3/L4 (and `_Search`), and `M_PP_RadialBlur`/`PP_RunSkill`
  parameter curves. Console: all 16 categories PENDING until p23/p24/p67 land the
  HDR/depth/texture/shader capabilities and a PS4 hardware capture exists.

No original binaries, media, textures or compiled shaders are committed by this
task; all committed artifacts are metadata, scripts and documentation.
