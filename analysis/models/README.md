# Model / animation asset inventory (task e05)

Clean-room inventory and extraction probe for the non-texture 3D assets of the original
Windows UE5.8 build (`PUKEY_GODDESS_SHOT_TRICK`). Produced by the committed tool in
`tools/e05_models/` using CUE4Parse `1.2.2.202612` (NuGet) on `net10.0`.

- Committed: `model_inventory.json` (~2.2 MB, schema `dgps4.model_inventory.v1`), this README,
  and the extraction tool under `tools/e05_models/`.
- Not committed (derived cache): `C:\dgps4-cache\analysis\models\` with converted GLB, animated
  WebP, material parameter JSON, alternate-format samples and `extraction_manifest.json`.
- Never modified: `C:\dgps4-cache\original\`.

## Reproduction

From the workspace root (`C:\dgps4-a37`, assuming the clone is in `repo\`):

```powershell
python bin\ps4-fetch.py ensure
# Full pass: census -> extract all meshes/flipbooks/materials -> write cache manifest + inventory
python repo\tools\e05_models\run_e05_models.py --mode all
# Fast metadata-only refresh (about 5 s; merges conversion status from the cache manifest)
python repo\tools\e05_models\run_e05_models.py --mode inventory
# Smoke test of the extraction path into a scratch directory
python repo\tools\e05_models\run_e05_models.py --mode all --sample 2 --cache-out "$env:TEMP\e05smoke\cache" --inventory "$env:TEMP\e05smoke\inventory.json" --manifest "$env:TEMP\e05smoke\manifest.json"
```

The launcher:

1. copies `tools/e05_models/src/` into `%TEMP%\dgps4-e05-models\src` and runs
   `dotnet build -c Release -o %TEMP%\dgps4-e05-models\bin` there, so the repository never
   receives `bin/`, `obj/`, NuGet DLLs or the extracted `zlib-ng2.dll`;
2. downloads the Oodle runtime from the pinned WorkingRobot/OodleUE release
   (`clang-cl-x64-release.zip`, sha256 `37f816a3e8f5a65a11f6defc8c28c0508287602767741ba4803c6a21a62a877b`)
   and extracts `bin/oodle-data-shared.dll` (sha256 `cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b`),
   or verifies a local copy passed with `--oodle-dll`;
3. generates `game.usmap` (1,651,197 bytes, sha256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`)
   from the shipping executable with CUE4Parse `UsmapGenerator.Generate` (`--regenerate-usmap`
   forces this) because the UE 5.8 cook uses unversioned properties that need the exe mappings;
4. runs `ModelProbe.dll` with `EGame.GAME_UE5_8`, the IoStore pak directory and the AES key
   (the IoStore containers are unencrypted; a zero key is submitted to mount them).

Requirements: Windows x64, .NET SDK 10 or newer (verified with 11.0.101), Python 3.10+,
network access on first run for NuGet restore and the Oodle DLL (both cached afterwards in
`%TEMP%\dgps4-e05-models`).

`--sample N` limits conversion to the first N assets per kind for a smoke run; the census in
the inventory still covers all packages. `--build-dir`, `--paks`, `--exe`, `--oodle-dll`,
`--inventory`, `--cache-out`, `--manifest` and `--regenerate-usmap` override defaults.

## Confirmed census (full `--mode all` run)

- IoStore files: 9,998. `.uasset` packages: 4,179, parsed with **0 failures**:
  - 3,822 project ("game") packages under `PUKEY_GODDESS_SHOT_TRICK/` (3,799 `Content` + 23 `Plugins`)
  - 357 `Engine/` packages; 0 other
- Game assets inventoried (`assets`):
  - **89 StaticMesh** (`PUKEY_GODDESS_SHOT_TRICK/Content/...`): 560,503 DTO triangles,
    644,584 DTO vertices, 0 Nanite meshes, 125 material slots (123 resolve to 88 MIC + 35
    Material references; 2 slots on `SM_CenterBottle03`/`SM_SideBottle01` are serialized null,
    slots `lambert1`/`lambert3`). Raw render data has 103 LODs across the 89 meshes; 4 meshes
    have 2-5 LODs (`SM_Dice_1`, `SM_Dices_DND_D20`, `SM_FruitBowl01`, `SM_Toilet01`), so the raw
    `lodTriangles[0]` sum is 730,392 while the DTO/GLB sum is 560,503: CUE4Parse
    `EMeshQuality.Highest` selects the first LOD whose `SkipLod` flag is false, and the exported
    GLB triangle counts equal the inventory `triangles` values (e.g. `SM_Toilet01` GLB = 8,082
    tris, raw `lodTriangles` = [129303, 64651, 32325, 16163, 8082]; `SM_FruitBowl01` GLB = 6,952,
    raw = [55620, 27809, 13905, 6952, 3477]; `SM_Dice_1` GLB = 1,612, raw = [1612, 806, 402, 80]).
    Largest exported meshes: `SM_Hourglass01` 44,230 tris, `SM_OvalMirrorFrame01` 35,257,
    `Bone_14` 34,416, `SM_Shelf01` 31,054, `SM_GothicKnight01` 28,578 (5 slots).
    `lodTriangles` in the inventory lists every raw LOD for reference.
  - **74 PaperFlipbook**: 1,762 keyframes / 1,762 played frames, 624 sprite references to 525
    distinct PaperSprites (527 exist; `S_Rabbit_Temp` and `S_RabbitMemo_Temp` are unreferenced by
    any game flipbook). FPS values: 24 (61), 15 (9), 12 (2), 40 (1), 60 (1). Default materials:
    `BaseM_SpriteMaterial_DisableDepthTest` 30, none/null 29, `BaseM_SpriteMaterial` 11,
    `MI_SpriteMaterialMask` 4.
  - **527 PaperSprite**: metadata only; all have a `BakedSourceTexture` Texture2D and a
    `DefaultMaterial`, 6 render vertices each (3,162 total), 11 distinct source dimensions
    (256x256, 1500x1500, 3840x2160, 2560x1440, 2000x2000, 2000x1500, 700x700, 1200x1200, ...),
    `PixelsPerUnrealUnit` 1.0 (415), 0.1707 (104), 4.0 (6), 8.0 (1), 6.8687 (1).
  - **Materials**: 104 Material + 159 MaterialInstanceConstant -> 263 parameter JSONs;
    42 MaterialFunction (no parameter payload -> `not_applicable`). BlendMode values across the
    263: 0 opaque (174), 1 masked (47), 2 translucent (35), 3 additive (7); ShadingModel 0 for
    all 263.
  - **83 BCS_FamAnimationDataAsset**: 10 flipbook-pair animations (`FlipbookFront`/`FlipbookBack`
    soft paths, `bLooping`, `bKeepLoaded`) and 73 comic-movie assets (`MediaSource` ->
    `FileMediaSource`, `MediaPlayerOptions`, `bReopenOnReplay`). These are the only Fam
    "animation" assets; they are flipbook/state-machine and media data, not skeletal animation.
- **No skeletal mesh or animation assets exist**: across all 4,179 packages the audit counts are
  0 for `SkeletalMesh`, `Skeleton`, `AnimSequence`, `AnimMontage`, `AnimComposite`, `AnimBlueprint`,
  `BlendSpace`, `BlendSpace1D`, `BlendSpace2D`, `AimOffset`, `PoseAsset`, `AnimStreamable`,
  `PhysicsAsset`, `ControlRig`, `IKRigDefinition`. Only leftovers are one
  `SkeletalMeshComponent` (in `BP_Player_Search`), one `NiagaraDataInterfaceSkeletalMesh`,
  engine `AnimBoneCompressionSettings`/`AnimCurveCompressionSettings` and ACL codec settings
  (2+1+3 objects), and `ControlRigShapeLibrary` (1, engine). `Engine/` adds 81 StaticMesh
  (engine BasicShapes/debug) and 58 Material + 16 MIC + 68 MaterialFunction; these are census-only
  in `summary.primaryClassCountsEngine` and were not extracted.

## Cache outputs (`C:\dgps4-cache\analysis\models`)

| Path | Content |
| --- | --- |
| `meshes/gltf/<IoStore package path>.glb` | 89 binary glTF 2.0 files (one per game StaticMesh), embedded PNG textures, plus sibling `Material/*.json` and `Texture/*.png` written by the exporter |
| `flipbooks/<IoStore package path>.webp` | 74 animated WebP flipbooks (one per game PaperFlipbook) |
| `materials/<IoStore package path>.json` | 263 material parameter JSONs (104 Material + 159 MIC) |
| `samples/usd/...` | USD (.usda) test exports for `SM_Mirror01` and `SM_Cauldron2` (plus material/textures) |
| `samples/actorx/...`, `samples/ueformat/...` | ActorX `.pskx` and UEFormat `.uemodel` test exports for `SM_Mirror01` |
| `extraction_manifest.json` | schema `dgps4.model_extraction_manifest.v1`: per-asset conversion status, output path, bytes, sha256, auxiliary files, warnings, sample records |

GLB files are self-contained (glTF 2.0 `buffers[0]` has no URI; PNG images use `bufferView`s)
so a runtime can consume the `.glb` directly; sibling files are exporter side products.

Verified output totals for the full pass (second run, 559.1 s including 521.9 s flipbook
encoding; first full pass 577.8 s):

- 89 GLB = 251,159,712 bytes, 121 primitives, 213 embedded PNG images, 0 external buffer URIs,
  0 parse errors. Primitive attributes are `POSITION`, `NORMAL`, `TANGENT`, `TEXCOORD_0..7`
  (8 UV channels) and a **custom** `_UE_COLOR_0` vertex-color attribute (glTF spec allows
  underscore-prefixed application attributes; loaders that only read `COLOR_0` will skip it).
  Example: `SM_GothicKnight01.glb` (10,291,724 bytes, sha256 `fdbaceaa...fec468a`) has 4
  primitives and 4 materials (`MI_GKnight_Pants01`, `MI_GKnight_Body01`, `MI_GKnight_Helmet01`
  [also used by the `MI_headD` slot], `MI_GKnight_Glove01`) with 8 embedded PNG images
  (base color `*_D` + normal `*_N` per material).
- 74 WebP = 138,630,354 bytes: 70 animated `VP8X` files (animation flag set) and 4 single-frame
  `VP8L` files (`PF_FAM_PUKE_A_02_{FRONT,BACK}_Event_010_{00,01}`, each 1 keyframe/frame).
- 263 material JSON = 493,072 bytes (all parse; identical top-level key set).
- Auxiliary outputs: the manifest lists 364 mesh auxiliary entries that deduplicate on disk to
  268 distinct files (177 PNG textures + 91 material JSON; 42 shared paths are listed under
  multiple meshes, e.g. `Engine/Content/EngineMaterials/WorldGridMaterial.json` and
  `T_Default_Material_Grid_{M,N}.png`, each shared by 14 meshes), plus 7 sample auxiliary files
  (3 PNG + 2 JSON + 2 USDA). The cache deduplicates to 706 files, 541,782,988 bytes
  (516.7 MiB) including `extraction_manifest.json` (354,971 bytes).
- Every primary/sample/auxiliary path in `extraction_manifest.json` was re-hashed on disk
  (430 primary + 371 auxiliary entries across 275 distinct files = 801 checks, 0 mismatches),
  and the inventory conversion entries match the manifest. Re-running `--mode all` produced
  byte-identical outputs for all 426 converted assets; `--mode inventory` reproduced the same
  `model_inventory.json` (2,250,429 bytes, sha256
  `c549f0673f23f5664e271ac22af7b742b91b4e64792eab1a65339b6e430d6acd`).

## Runtime asset conversion (task x08)

`tools/assets/convert_models.py` turns the e05 cache into validated runtime payloads plus
one committed fragment (`analysis/models/model_fragment.json`). Payloads stay in the derived
cache (`C:\dgps4-cache\analysis\models\runtime`, never committed).

```powershell
# From the repository root, after e05 cache + e01 texture inventory exist:
python tools\assets\convert_models.py
# Outputs: analysis\models\model_fragment.json + C:\dgps4-cache\analysis\models\runtime
# Deterministic tests (synthetic fixtures only):
python tests\assets\test_convert_models.py -v
# Validate the fragment end-to-end with the real manifest builder:
python tools\assets\build_manifest.py `
  --fragment analysis\models\model_fragment.json `
  --out $env:TEMP\dg_x08_manifest\manifest.json --verify --json
python tools\ps4\validate_asset_manifest.py $env:TEMP\dg_x08_manifest\manifest.json `
  --root $env:TEMP\dg_x08_manifest --verify-payloads
```

The converter verifies every e05 manifest conversion entry (bytes + sha256) and checks each
output against `model_inventory.json`; it validates each GLB (framing, bufferViews,
accessors, POSITION bounds vs actual floats, triangle indices vs POSITION counts, material
and texture references, embedded PNG chunk CRCs/IHDR/zlib scanline length, no external URIs
or `data:` URIs) and each material params JSON. Output is deterministic: compact sorted-key
UTF-8 JSON with one trailing newline, sorted catalog arrays, stale owned payload files pruned;
re-running produces byte-identical payloads and fragment (`fragment` 128,186 bytes, sha256
`223a50e048e98b321beb8b54977836227ced9a85036c161e890726253a4afd23`, 354 entries).

Runtime payloads (`C:\dgps4-cache\analysis\models\runtime`, 354 files, 253,219,692 bytes):

| Path | Count / bytes | Content |
| --- | --- | --- |
| `models/static/<slug>.glb` | 89 files, 251,159,712 bytes | Byte-identical copies of the e05 GLBs (`raw`, `format: glb`, `meta.category: model_glb`, `codec: none`, pack `misc`), with `deps` pointing at resolved game-material entries |
| `data/models/materials/<slug>.json` | 263 files, 1,303,365 bytes | Normalized material params (`schema: dgps4.material.v1`), `data/json`, dataset `model_material`, pack `data`, auto zlib |
| `data/models/materials/index.json` | 434,338 bytes, sha256 `9c23bdc796223e1961a30556ac36bb025d1a50cf485332434a868b17a29a92e6` | Material index (`dgps4.materials_index.v1`): summary, per-material records, `by_name`, `by_asset_path`; `residency: preload`, priority 120 |
| `data/models/catalog.json` | 322,277 bytes, sha256 `e8bd9947780fc36b6551f089d943f0733a9471fecc0c91838f81dc7dd87a2c90` | Mesh catalog (`dgps4.model_catalog.v1`): per-mesh primitives, bounds, slots, GLB material bindings, embedded image inventory, deps, `runtime_scope`; `residency: preload`, priority 110 |

Fragment `analysis/models/model_fragment.json` (`dg.asset-fragment/1`, `source_root`
`C:/dgps4-cache/analysis/models/runtime`, overridable with `--source-root`): 354 entries =
89 `raw/glb` (`models/static/...`, priority 160, ondemand) + 265 `data/json` (263 materials
priority 180 ondemand + catalog priority 110 and index priority 120 preload). Validated with
`build_manifest.py --verify`: exit 0, 2 packs — `data` 265 zlib entries / 423,731 bytes and
`misc` 89 stored entries / 251,166,996 bytes (total 251,590,727 pack bytes), manifest
134,892 bytes; `validate_asset_manifest.py --root --verify-payloads` reports
`OK ... payloads=verified`. Note: `build_manifest.py` writes a timestamp unless
`--generated-utc`/`SOURCE_DATE_EPOCH` is supplied; the fragment and payloads themselves are
deterministic.

Confirmed counts and verification (full e05 cache):

- Meshes: 89 GLBs, 560,503 triangles (matches inventory exactly), 121 primitives all
  indexed, 639,322 GLB POSITION vertices (inventory DTO count 644,584; 29 meshes differ
  because the glTF exporter splits vertices by normals/UVs), 213 embedded PNGs =
  177,996,290 bytes across 166 unique image names (all resolve by `export_name` to an e01
  `Texture2D`, 0 dimension mismatches), 93 distinct GLB material names -> 105
  `game_material` bindings + 14 `engine_default` (`WorldGridMaterial`) + 2 `null_slot`
  (`lambert1` on `SM_CenterBottle03`, `lambert3` on `SM_SideBottle01`) = 121 bindings.
  Inventory slots: 125 = 109 game + 14 engine + 2 null; 4 game slots are duplicate/collapsed
  by the exporter (`SM_GothicKnight01`, `SM_Wall03`, `StaticMesh`), recorded in each mesh's
  `extra_inventory_slots`. 86/89 bounds match inventory raw-LOD bounds within 1e-4 m; the 3
  multi-LOD meshes (`SM_Dice_1`, `SM_Dices_DND_D20`, `SM_FruitBowl01`, rawLods 4/4/5) export
  a lower LOD whose extents differ and are explicitly marked `bounds_match_inventory_raw_lod:
  false`.
- Materials: 263 normalized files (104 `Material` + 159 `MaterialInstanceConstant`); 42
  `MaterialFunction` entries are `not_applicable` and not emitted. Blend modes: 174 opaque,
  47 masked, 35 translucent, 7 additive; all 263 use `ShadingModel = MSM_Unlit`. Flags:
  120 `has_top_diffuse`, 86 `has_top_normals`, 10 `has_top_specular_masks`, 0
  `has_top_emissive`, 35 `is_translucent`, 94 `is_null`.
- Texture reference resolution (`Textures` slots + `Properties.ReferencedDefaultTextures`):
  1,461 references = 791 slot refs + 670 default-texture refs; formats: 796
  `object_ref` (`ObjectName`/`ObjectPath`), 131 `soft_object_path`
  (`AssetPathName`/`SubPathString`), 534 `null`. All 927 non-null refs resolve exactly in
  `analysis/textures/texture_inventory.json` by normalized `asset_path`: 898 extracted + 29
  skipped (0 missing, 0 failed, 0 non-texture), covering 245 unique assets (238 extracted +
  7 skipped, e.g. `MediaTexture`/`Texture2DArray`). Raw `Properties` is preserved verbatim
  (it contains 12 `PhysMaterial` refs that are not texture slots and are not counted in
  `texture_summary`).
- Material runtime mapping: `d04_blend_equivalent` is `none` for 174 opaque, `alpha` for 35
  translucent, `null` (unsupported) for 47 masked + 7 additive. `requires_alpha_test = true`
  on 47, `requires_additive_blend = true` on 7. `d04_shading_supported = true` only because
  all materials are `MSM_Unlit`.

Runtime scope (`runtime_scope` in `catalog.json`, from `src/render/renderer.h`,
`src/render/ps4/`, `reports/tasks/d04.md`, `reports/tasks/s06.md`): the current d04 API and
s06 PS4 GNM backend render only 2D screen-space textured/tinted triangles/quads with 32-byte
`Vertex{x,y,u,v,r,g,b,a}`, RGBA8/RGB8 textures and `BlendMode` None/Alpha. There is no 3D
vertex layout, index-buffer draw, depth/transform stack, lighting/PBR shader graph, PNG
decoder or masked/additive blend mode. **No converted static mesh or material can be drawn
by the current runtime** (`models_renderable_now: false`, `materials_renderable_now:
false`): the 89 GLBs and normalized materials are validated, packed and indexed for a future
3D renderer, and 2D sprite/UI work continues to use the separated texture/flipbook outputs.

## Inventory schema (`model_inventory.json`)

Top-level keys: `schema`, `generator`, `summary`, `assets`.

- `generator`: `tool`, `cue4parse`, `game` (`GAME_UE5_8`), `usmapSha256`, `oodleSha256`.
- `summary`: file/package counts, `parseFailures`, `errors`, `primaryClassCountsGame`,
  `primaryClassCountsEngine`, `animationClassAuditAllPackages`, `counts`, `staticMeshStats`,
  `flipbookStats`, `conversion` (per-kind totals and `totalOutputBytes`).
- `assets.staticMeshes[]`: `path` (IoStore package path), `assetPath` (`/Game/...`),
  `name`, `class`, `triangles`/`vertices` (LOD0 DTO), `rawLods`, `lodTriangles`,
  `nanite`, `bounds{min,max}`, `materials[{slot, material, class, package}]`,
  `conversion{status, format, output, bytes, sha256, error}`.
- `assets.paperFlipbooks[]`: `path`, `assetPath`, `name`, `class`, `fps`, `keyFrameCount`,
  `frames`, `durationSeconds`, `spriteCount`, `sprites[]`, `defaultMaterial` (+ class/package),
  `keyFrames[{sprite, frameRun}]`, `conversion`.
- `assets.paperSprites[]`: metadata only (no conversion): `path`, `assetPath`, `name`, `class`,
  `texture` (+ class/package), `material` (+ package), `pixelsPerUnrealUnit`, `sourceUV`,
  `sourceDimension`, `renderVertexCount`, `renderVertices`.
- `assets.materials[]`: `path`, `assetPath`, `name`, `class`, `params` (CUE4Parse
  `ExportSessionCache.ReadParameters(material, EMaterialDepth.TopLayerOnly)` serialized as JSON:
  `BlendMode`, `ShadingModel`, `Textures`, `Colors`, `Scalars`, `Switches`, `Properties`,
  `HasTopDiffuse`, `HasTopNormals`, `HasTopSpecularMasks`, `HasTopEmissive`, `IsTranslucent`,
  `IsNull`; `null` for MaterialFunction), `conversion`.
- `assets.famAnimationDataAssets[]`: `path`, `assetPath`, `name`, `class`, `kind`
  (`flipbookPair` | `comicMovie`), `data` (`flipbookFront`/`flipbookBack`/`looping`/`keepLoaded`
  or `mediaSource`/`mediaSourceClass`/`mediaSourcePackage`/`reopenOnReplay`, plus `propertyNames`).

`conversion.status` values: `converted` (primary output written, `output` relative to the cache
root, `bytes`/`sha256` of that file), `failed` (`error` has the first error line), `not_attempted`
(metadata-only / sampled out), `not_applicable` (MaterialFunction).

Output is deterministic: packages are scanned in ordinal path order, JSON keys are inserted in a
fixed order, no timestamps or machine-local absolute paths are written.

## Format support and blockers

- **FBX: not supported.** CUE4Parse-Conversion `1.2.2.202612` `EMeshFormat` only offers `ActorX`,
  `Gltf2`, `Alembic`, `UEFormat` and `USD`; there is no FBX writer in the package or on this
  host (no Blender/assimp/FBX SDK). GLB was chosen as the primary runtime format, with USD,
  ActorX `.pskx` and UEFormat `.uemodel` samples tested as alternates. If FBX is ever required
  for an external DCC, convert the GLB or USD with that DCC.
- **Skeletal animation: no assets to extract.** The game has no SkeletalMesh/Skeleton/
  AnimSequence/AnimMontage/BlendSpace/PoseAsset content; character "Fam" animation is Paper2D
  flipbooks (front/back pairs) driven by `BCS_FamAnimationDataAsset` and PaperZD/BCS commands,
  plus 73 comic-movie assets (`FileMediaSource`). There are therefore no bone/skin/animation
  tracks to port; query the flipbook and Fam asset tables instead.
- **Textures inside material exports:** CUE4Parse's `MaterialExporter` can emit referenced
  textures as child exports; for `MI_Fam_Movie` that fails with `Failed to decode texture mip -1`
  (`TextureExporter.AddMip`) because the reference is a `MediaTexture`. The probe therefore writes
  material parameters directly via `ReadParameters` + JSON (no texture traversal), and GLB
  exports keep success as long as the primary `.glb` exists; such child-texture errors are
  recorded in the manifest `warnings` array.
- **Engine assets** (`Engine/`, 81 StaticMesh etc.) are counted in the summary but not extracted;
  they are engine defaults, not game content.
- **Build warning:** `dotnet build` prints `MSB3246: Resolved file has a bad image ... PE image
  does not have metadata` for the NuGet `CUE4Parse-Natives.dll`; it is a native helper DLL and the
  build succeeds.
- **`MaterialFunction`** (42 game packages) has no parameter payload from `ReadParameters`; its
  node graph is not dumped here.
- **Paper2D sprite UV/quads:** `bakedSourceUV`/`bakedSourceDimension` and the 6 `bakedRenderData`
  vertices per sprite are recorded in the inventory; the flipbook WebP files are flattened
  animations (3840x2160 or 2560x1440 frames for result/trick animations, down to small effect
  sprites), so runtime UI can either blit the WebP frames or re-pack sprites from the e01
  texture extraction.

## Runtime fidelity recommendations (PS4 clean-room runtime)

1. **Static props/interactables:** load the 89 `.glb` files (glTF 2.0: POSITION/NORMAL/TANGENT/
   COLOR_0/TEXCOORD_0..3, embedded PNG base-color/normal, material list mirrored by
   `assets.staticMeshes[].materials`). Use `assets.materials[].params` for tint/UV/switch overrides
   keyed by material package path. No Nanite; only 4 meshes have multiple raw LODs, and the GLB
   files already contain the first non-skipped LOD (the lowest-triangle LOD for `SM_Toilet01` and
   `SM_FruitBowl01`); extra LODs in `lodTriangles` are not exported.
2. **Characters ("Fam"), result screens, trick effects:** these are 2D Paper2D flipbooks, not 3D
   skeletal characters. Play the 74 animated WebP files at their `fps` (mostly 24), or decode the
   `keyFrames[{sprite, frameRun}]` table with `durationSeconds = frames / fps` for exact frame
   timing; honor `defaultMaterial` (`DisableDepthTest` = UI overlay without depth test,
   `MI_SpriteMaterialMask` = masked) and the front/back pair from the 10 `flipbookPair` Fam assets
   (`bLooping` for idle/result, one-shot otherwise; `bKeepLoaded`).
3. **Comic movies / event cutscenes:** 73 `BCS_FamAnimationDataAsset` entries of kind
   `comicMovie` reference `FileMediaSource` and `bReopenOnReplay`; hand those to the video/movie
   task (e04) rather than treating them as 3D animation.
4. **No skeletal runtime needed:** do not budget a skinning/animation-graph path for shipped
   content; the `SkeletalMeshComponent`/`AnimBoneCompressionSettings` leftovers are engine
   defaults in blueprints/engine content.
5. **Normal maps / shading:** exported PNG normals are DirectX-style (`*_Normal_DirectX.png` in
   the cache sibling textures); if the PS4 renderer uses OpenGL/Vulkan convention, flip green on
   import. Material JSON has no shader graph, only parameter values and flags; replicate the
   small set of master material setups (Masked/Translucent/Additive + sprite/UI unlit) from the
   material names and parameters.
