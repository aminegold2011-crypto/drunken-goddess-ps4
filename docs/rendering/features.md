# Drunken Goddess Reflux - rendering feature inventory

> **Task:** e09 - Shader/material and rendering feature analysis (agent-59, branch `agent-59/e09`).  
> **Machine-readable inventories:** [`analysis/rendering/features.json`](../../analysis/rendering/features.json) (`dg.rendering.features/1`, 252,353 bytes, sha256 `d9a7bcc7b8e938925ef8e5657e49703ff5cfe314ad92d21227d46f1a4b74bd24`) and [`analysis/rendering/render_sources.json`](../../analysis/rendering/render_sources.json) (`dg.rendering.sources/1`, 17,224 bytes, sha256 `b9b673a738823a4937634abfaa0a0e04d06ef0ee867c2474ba3f247ed60e106b`).  
> **Evidence base:** the shipped Windows UE 5.8 build only (main `.pak` + `.utoc`), read with a clean-room CUE4Parse probe. No compiled UE shaders are copied or reused. PS4 mappings are design-level and have not been exercised on console.

## 1. Summary

The game is a **2.5D/3D hybrid**: a lit 3D diorama built from static-mesh props (`170` `StaticMesh` assets, `89` game meshes, `730,392` game LOD0 triangles) is layered with a large **Paper2D sprite/flipbook** cast (`528` `PaperSprite`, `74` `PaperFlipbook`, `1,762` frames, plus `9` game `Texture2DArray` assets, `5` of them driven by `BCS_TextureArrayFrameMap` tables), a dense **UMG/CommonUI** screen layer (`101` widget blueprints, `167` `Image`, `145` `TextBlock`, `77` `WidgetAnimation`), and **video media textures** (`85` `.mp4` files, `7` media players, `8` `MediaTexture`). Look and feel come from a stylized shader package (`_Fab/StylizedRenderingSystem`, `_Fab/AdvStylizedFramework`) and a chain of `MD_PostProcess` blendable materials (level look, cel/outline, fog, drunk effect, DoF blur, radial blur, frost).

The project deliberately disables most heavy UE5 renderer features: **Nanite, Lumen GI/reflections, ray tracing, virtual shadow maps, static lighting/lightmaps, skeletal skin cache and motion blur are all off** in `DefaultEngine.ini`. Lighting is fully dynamic (`76` light actors / `82` components; `5` light sublevels carry `BP_StylizedRenderingSystem_C`), and the build ships only DX11 `PCD3D_SM5` shader archives, so every shader on PS4 must be clean-room authored.

### Headline numbers (all confirmed from the cooked dump)

| Area | Finding |
| --- | --- |
| Packages / exports | `4,201` packages (`4,179` `.uasset` + `22` `.umap`), `18,404` exports, `765` export classes, `0` dump errors; matches the a07 census exactly |
| Maps | `22`: `Boot`, `LV_Sandbox_MainGame` + 19 streamed sublevels (`_Collision`, `_Env`, `_GamePlay`, `_InteractObject`, `_Prop`, `_Sequencer`, `_Opening_*`, `_SearchMode_Fam`, 4 `_Fog_*`, 5 `_Light_*`), `Maps/Entry` |
| Materials | `163` `Material` (`104` game/fab, `59` engine): Surface `101`, PostProcess `45`, UI `14`, LightFunction `2`, DeferredDecal `1`; blend Opaque `98`, TranslucentGreyTransmittance `42` (Substrate), Masked `16`, Additive `7`; shading DefaultLit `93`, Unlit `70` |
| Material instances | `175` `MaterialInstanceConstant` with `51` distinct parents (top: `M_Stylized_DefaultLit` `60`, `MI_SRS_BASE` `27`), `44` `MaterialInstanceDynamic`, `110` `MaterialFunction` (`42` game), `3` `MaterialParameterCollection` |
| Textures | `1,107` `Texture2D` (`1,027` game, `80` engine); BC7 `510`, DXT5 `303`, DXT1 `148`, BC5 `78`, B8G8R8A8 `52`, G8 `12`, FloatRGBA `3`, BC6H `1`; estimated cooked payload `981.8 MiB` (game `956.8`, UI `55.3`); `623` `NeverStream`; `139` explicit `SRGB=false`, `968` rely on the sRGB default |
| Paper2D | `528` `PaperSprite` (`352` default to `MI_SpriteMaterialMask`, `175` to `TranslucentUnlitSpriteMaterial`), `74` `PaperFlipbook` (`1,762` frames, max `42`, `61` at 24 fps, `2` at 12 fps, `1` at 40 fps, `1` at 60 fps), `55` `PaperFlipbookComponent`, `11` `PaperFlipbookActor`, `18` `PaperSpriteComponent`, `4` `PaperZDAnimationComponent` |
| Texture arrays | `12` `Texture2DArray`: `9` game (5 with `BCS_TextureArrayFrameMap` covering `148` frames across `6+4+5+7+12` slices), `3` engine placeholders |
| Meshes | `170` `StaticMesh` (`89` game, `81` engine); `800,187` LOD0 triangles total (`730,392` game), `698,959` vertices reported for `168/170` LOD0s; `22` multi-LOD, `25` multi-section; heaviest game mesh `SM_Toilet01` `129,303` tris / 5 LODs |
| Lighting | `76` actors / `82` components: Spot `55/57`, Point `9/13`, Directional `5/5`, Sky `4/4`, Rect `3/3`; `19` explicit `Movable`, `62` explicit `Candelas`, `12` explicit `CastShadows=False`; no SkyAtmosphere, fog actor, volumetric cloud or reflection-capture exports |
| Post-processing | `9` `PostProcessVolume` + `13` `PostProcessComponent` (`13` with Settings, `6` unbound); `45` post-process materials incl. `M_PP_LevelLook` (priority 5), `M_PP_SRSCelOutline` (101, BeforeTranslucency, output alpha), `M_PP_ChobiDofBlur` (1000), 25 `M_SRS_Outline*` (101-125), fog (126) |
| Media | `85` `FileMediaSource` -> `85` `.mp4` files, `7` game `MediaPlayer`, `7` game `MediaTexture` (+1 engine default), `2` `MediaSoundComponent`, `13` `PlayMovie` script commands; RunSkill media texture uses `ClearColor 00FF00` chroma key |
| Niagara | `6` systems, `10` emitters, `49` scripts (`6` GPU compute, `11` simulation stage, `10` spawn + `10` update, `6` system spawn + `6` system update), `6` components, `6` sprite renderer property blocks, `11` `NiagaraSimulationStageGeneric` |
| UI / text | `101` `WidgetBlueprintGeneratedClass`, `167` `Image`, `145` `TextBlock`, `54` `CanvasPanel` (`192` slots), `115` `Overlay` (`256` slots), `77` `WidgetAnimation`, `83` 2D transform tracks, `35` `Font`, `32` `FontFace`, `63` UI-group textures, `93` `Bacchus/Art/UI` textures, `5` `WidgetComponent` (`2` placed in the gameplay map) |
| Camera / sequences | `7` `CameraComponent`, `1` `CineCameraActor`, `11` `CameraRigAsset`, `79` `MovieScene`, `2` `LevelSequence`, `7` camera-shake sections, `65` `SetCameraOffset`, `6` `SetCameraFOV`, `8` `CameraShake` script commands |

The inventory defines **15 features (`R-01`..`R-15`)** in **4 tiers**, **30 concrete backlog items (`RB-01`..`RB-30`)**, and **10 excluded feature areas**. Of the 30 backlog items, `21` are P0 (first playable frame), `6` are P1 (gameplay-loop presentation) and `3` are P2 (polish); by c06 milestone, `20` land in M4, `8` in M5 and `2` in M2.

## 2. Method and reproducibility

1. **Probe** (`tools/rendering/probe/Program.cs`, `ProbeE09.csproj`): a .NET 10 console tool on NuGet `CUE4Parse 1.2.2.202612` (no CUE4Parse source clone, no native build). It generates `game.usmap` from the shipping exe (`1,651,197` bytes, sha256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`), mounts the main `.pak` + `.utoc` (`9,998` virtual files, `2` VFS, `1` unloaded global container), lists paths, extracts `.ini`/`.uproject` and shader archives, and dumps every package's exports to JSONL. The built DLL is `17,408` bytes, sha256 `0d36904df7a5a9810809de795bcd0a9dbcd6900a8e134a6eaafe5e4098a2b5b2`.

2. **Source manifest** (`tools/rendering/collect_sources.py`): classifies the shader archives (`1` global shader cache, `2` `.ushaderbytecode`, `2` `.stinfo`), keeps `AssetRegistry.bin` separately as `other_extracted`, hashes the `5` container files, and records the renderer-relevant keys from `DefaultEngine.ini`, `DefaultGame.ini`, `DefaultScalability.ini` and the `.uproject` (`135` plugins: `101` enabled, `34` disabled).

3. **Aggregation** (`tools/rendering/aggregate_rendering.py`): reads the raw JSONL dump (`31,573,881` bytes, sha256 `e7e4d88bf1395974c83a38e07d3a8c77ac3381dc9eba4a75a416532abda66873`), the sources manifest and the mounted path list, computes the `facts` block, and emits `analysis/rendering/features.json` with the feature catalog, mappings, excluded list, backlog and limitations. Every number quoted in a feature's `evidence` is resolved from `facts` by the verifier.

4. **Verification** (`tools/rendering/verify_features.py`): independently re-scans the raw dump and sources, re-derives all headline counts, validates the tier/backlog model and evidence metrics, and cross-checks the a07 `analysis/gameplay/asset_probe.json` census. Current run: **`1045` checks passed, `ALL CHECKS PASSED`**.

Raw dumps, extracted configs and shader archives live under `C:\dgps4-cache\tools\render_pipeline` and are **not committed**; the repo only contains the scripts, the two derived JSON files and this document. The full command sequence is in section 12.

## 3. Ground truth from the build configuration

### 3.1 Renderer settings (`DefaultEngine.ini` `[/Script/Engine.RendererSettings]`)

| Setting | Value | What it means for the port |
| --- | --- | --- |
| `r.Nanite`, `r.Nanite.ProjectEnabled` | `False`, `False` | Nanite is off; render standard LOD static meshes (mesh data still carries `NaniteResources`). |
| `r.AllowStaticLighting` | `False` | No lightmaps or lightmass; lights are fully dynamic. |
| `r.DynamicGlobalIlluminationMethod`, `r.ReflectionMethod` | `0`, `0` | Lumen GI and Lumen reflections off; no ReflectionCapture exports. |
| `r.RayTracing.RayTracingProxies.ProjectEnabled` | `False` | Ray tracing off (8 materials still carry the `bCastRayTracedShadows` usage flag). |
| `r.Shadow.Virtual.Enable` | `0` | Virtual shadow maps off; 12 light components explicitly disable shadows. |
| `r.SkinCache.CompileShaders` | `False` | No GPU skin cache; no SkeletalMesh/Skeleton/AnimSequence assets are mounted. |
| `r.DefaultFeature.MotionBlur` | `False` | No motion blur in the post chain. |
| `r.AntiAliasingMethod` | `1` | FXAA (no TAA/TSR). |
| `r.CustomDepth` | `3` | Custom depth + stencil enabled (stencil writes); used by `*_RemovePostProcess*` and outline variants. |
| `r.Substrate`, `r.Substrate.ProjectGBufferFormat` | `True`, `0` | Substrate materials enabled; `BLEND_TranslucentGreyTransmittance` is Substrate translucency. |
| `r.DefaultFeature.AutoExposure.*` | `ExtendDefaultLuminanceRange=True`, `Method=0` | Manual exposure range in candela-based light units. |
| `r.DefaultFeature.LocalExposure.*ContrastScale` | `0.8` / `0.8` | Local exposure highlight/shadow contrast scales. |
| `r.GenerateMeshDistanceFields` | `False` | No mesh distance fields (confirms no Lumen/DFAO dependency). |

### 3.2 Platform and cook settings

- **Engine / target:** UE 5.8 unversioned packages (usmap required); project `PUKEY GODDESS SHOT TRICK` version `1.0.2`; `DefaultGraphicsRHI_DX11`; `D3D11TargetedShaderFormats = -PCD3D_SM5 / +PCD3D_SM5` only.
- **Packaging:** IoStore (`bUseIoStore=True`), Oodle/Kraken compression, `bShareMaterialShaderCode=True`, `bCookMapsOnly=True`, `MapsToCook = /Game/Bacchus/Maps/Boot` + `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame`, `bSkipMovies=False`, `DirectoriesToAlwaysStageAsUFS = Movie`, `Slate`.
- **Shader archives shipped** (DX11 SM5 only; evidence of shader presence, **not** reusable on PS4):

| Archive | Kind | Bytes | SHA-256 |
| --- | --- | --- | --- |
| `GlobalShaderCache-PCD3D_SM5.bin` | `global_shader_cache` | 1,931,865 | `a50bf3ce8c56df13867e60ed1b6af4fc4e1b7b755ffbd991357a167dc6bc481b` |
| `ShaderArchive-Global-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` | `shader_archive` | 107,656 | `86b94f982a189e1b6be218d05f1315665333a02990acb3263f581f1906b059fe` |
| `ShaderArchive-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` | `shader_archive` | 37,528 | `c48f1a8558f92865fca2b9fcc9f407bb18ab83cf4bea32c22b1f9896bdd0befb` |
| `ShaderTypeInfo-Global-PCD3D_SM5-PCD3D_SM5.stinfo` | `shader_type_info` | 47,360 | `98ebe9a2f0b25d32fdf8173b92380deaf035fac50ea08db18248ada83047f513` |
| `ShaderTypeInfo-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.stinfo` | `shader_type_info` | 13,824 | `bbc245ac1da2519f672de0fe053d579407b46373f0c5916739bd801abefe09bc` |

- **Other extracted:** `AssetRegistry.bin` (1,299,548 bytes, sha256 `4732af254fc9cdb11b2a3bf4b408b1723defdc61acf25fc8100617a9e54abea1`), kept outside `shader_archives` because it is not a shader archive.
- **Container files:** `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B, `PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` 390,163,568 B, `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` 849,459 B, `global.ucas` 3,485,872 B, `global.utoc` 842 B (SHA-256 in `render_sources.json`).
- **Render/media-relevant plugins enabled** (of 101 enabled / 34 disabled of 135): `BinkMedia`, `ElectraPlayer`, `WebMMedia`, `AvfMedia`, `CommonUI`, `NiagaraUIRenderer`, `TextureGraph`, `Text3D`, `ImGui`, `MediaPlate`, `TmvMedia`, `ProceduralMeshComponent`, `WaveTable`, `Metasound`, `ModelViewViewModel`, `GeometryScripting`.
- **Game default map:** `/Game/Bacchus/Maps/Boot.Boot`; `bSkipMovies=False`.

## 4. Priority tiers and feature matrix

| Tier | Name | Definition | Features |
| --- | --- | --- | --- |
| **P0** | First playable frame | Minimum renderer for the first interactive gameplay frame with real assets: mixed 3D world + 2D sprite/flipbook/UI layers, static meshes, material/pipeline state, forward lighting, camera matrices and a pinned colour pipeline. Maps to c06 M4 foundations and the start of M5. | R-01, R-02, R-03, R-04, R-05, R-06, R-07, R-08, R-13, R-15 |
| **P1** | Gameplay-loop presentation stack | Presentation features needed for the complete boot -> comic/event video -> gameplay loop: linear-HDR post-processing chain and blendable PP materials, render targets with custom depth/stencil masks, and decoded-video media-texture surfaces. Maps to c06 M5. | R-09, R-10, R-11 |
| **P2** | Visual parity / polish | Effects that improve fidelity without blocking gameplay: a clean-room sprite particle/VFX system replacing Niagara, world-space 3D widgets and optional shadow maps. | R-12, R-14 |
| **P3** | Out of scope / not required | Engine features disabled by project config, absent from placed content or editor-only; listed in `excluded` instead of backlog work. | none (see section 9 `excluded`) |

### 4.1 Feature matrix

| ID | Tier | Category | Feature | Primary backlog |
| --- | --- | --- | --- | --- |
| R-01 | P0 | `scene_composition` | 2D/3D mixed scene composition with streamed sublevels | `RB-01`, `RB-02` |
| R-02 | P0 | `ui` | 2D UI, text and animated widget layer (UMG/CommonUI/Slate) | `RB-03`, `RB-04`, `RB-29` |
| R-03 | P0 | `sprites` | Paper2D sprites, flipbook playback and Texture2DArray frame animation | `RB-06`, `RB-07`, `RB-08` |
| R-04 | P0 | `textures` | Texture formats, mip chains, sRGB views and memory budget | `RB-05`, `RB-08`, `RB-09`, `RB-10` |
| R-05 | P0 | `meshes` | 3D static mesh pipeline (LODs, multi-section, ~800k tris) | `RB-01`, `RB-11`, `RB-12` |
| R-06 | P0 | `materials` | Material/shader system and clean-room shader library | `RB-13`, `RB-14`, `RB-15`, `RB-16` |
| R-07 | P0 | `blending` | Blend modes, alpha-test, depth/cull state and translucency sorting | `RB-06`, `RB-17` |
| R-08 | P0 | `lighting` | Dynamic lighting for 3D props (directional, spot, point, rect, skylight) | `RB-15`, `RB-18`, `RB-19` |
| R-09 | P1 | `post_processing` | Post-processing stack: HDR target, tonemap/grade/bloom and PP materials | `RB-02`, `RB-20`, `RB-21`, `RB-22` |
| R-10 | P1 | `render_targets` | Render targets, custom depth/stencil and offscreen passes | `RB-21`, `RB-23`, `RB-24` |
| R-11 | P1 | `media` | Media textures and fullscreen video surfaces | `RB-04`, `RB-25` |
| R-12 | P2 | `vfx` | Particles and VFX (Niagara systems + sprite-sheet effects) | `RB-06`, `RB-26` |
| R-13 | P0 | `camera` | Camera projection, camera rigs and sequencer-driven transforms | `RB-01`, `RB-27` |
| R-14 | P2 | `ui` | World-space 3D UI widgets (WidgetComponent pass-through) | `RB-23`, `RB-28` |
| R-15 | P0 | `color_pipeline` | Output, colour space, HDR/sRGB handling and 1080p presentation | `RB-09`, `RB-29`, `RB-30` |

## 5. Feature requirements, evidence and mappings

### P0 - First playable frame

#### R-01 - 2D/3D mixed scene composition with streamed sublevels (`scene_composition`, P0)

**Requirement.** Render the main gameplay scene as a 3D environment (static-mesh props, flipbooks and lights in streamed sublevels) with 2D sprite/flipbook and UI layers composited on top, using a perspective camera for the world and a screen-space camera for UI.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `maps.count` = `22` - all .umap packages mounted
- `config.maps_to_cook` = `["+(FilePath=\"/Game/Bacchus/Maps/Boot\")", "+(FilePath=\"/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame\")"]` - cook is maps-only
- `maps.sandbox_actor_totals` = `{"BP_SRS_Fog_C": 4, "BP_StylizedRenderingSystem_C": 5, "CameraActor": 0, "DirectionalLight": 5, "DirectionalLightComponent": 5, "NiagaraActor": 0, "NiagaraComponent": 2, "PaperFlipbookActor": 11, "PaperFlipbookComponent": 46, "PaperSpriteComponent": 16, "PointLight": 9, "PointLightComponent": 12, "PostProcessVolume": 9, "RectLight": 3, "RectLightComponent": 3, "SkyLight": 4, "SkyLightComponent": 4, "SpotLight": 55, "SpotLightComponent": 56, "StaticMeshActor": 293, "StaticMeshComponent": 357, "WidgetComponent": 2}` - sum across Bacchus/Maps/Sandbox/* sublevels
- `config.game_default_map` = `/Game/Bacchus/Maps/Boot.Boot` - boot map

- **Host API / software:** src/render/renderer.h is 2D-first: drawTriangles/drawQuad/drawRect use screen-space x/y Vertex (float x,y + uv + rgba), no depth buffer, no projection matrix, no render passes. Software backend rasterizes 2D triangles/quads only; needs a z-buffered 3D path for mixed-scene golden tests.
- **PS4 Vulkan (ps4-kit RADV):** RADV/ps4-kit: perspective pipeline with view-proj UBO, D24S8 depth attachment, 3D opaque -> 3D translucent -> sprite -> post -> UI pass order (c06 M4 scope).
- **PS4 GNM (OpenGNM + PSBC):** GNM direct: M1 clear+triangle only; M2 adds 2D textures/UI; M4 adds depth+mesh path via fetch shader/vertex buffers.
- **Gaps / blockers:** No depth-stencil or 3D camera in host API; No render-pass ordering model; No 3D mesh submission
- **Backlog:** `RB-01`, `RB-02`

#### R-02 - 2D UI, text and animated widget layer (UMG/CommonUI/Slate) (`ui`, P0)

**Requirement.** Draw textured, tinted, alpha-blended pixel-space quads for UMG widgets (Images, TextBlocks, panels, buttons), support scissor/clipping, widget transforms/animation and dynamic font-atlas textures.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `ui.widget_blueprint_generated_class` = `101`
- `ui.image` = `167`
- `ui.text_block` = `145`
- `ui.canvas_panel` = `54`
- `ui.canvas_panel_slot` = `192`
- `ui.widget_animation` = `77`
- `ui.movie_scene_2d_transform_section` = `83`
- `ui.font` = `35`
- `ui.font_face` = `32`
- `ui.ui_texture_group_count` = `63`
- `vfs.slate_content_paths` = `789` - Engine/Content/Slate paths in mounted VFS
- `config.dirs_staged_as_ufs` = `["+(Path=\"Movie\")", "+(Path=\"Slate\")"]` - Slate staged as UFS

- **Host API / software:** drawQuad/drawRect with BlendMode::Alpha, FilterMode Nearest/Linear, WrapMode Clamp/Repeat and TextureFormat RGBA8/RGB8 already match pixel-space UI quads; drawRect uses a 1x1 white texture fallback. 2D alpha-blended quad rasterization is the reference golden path (d04).
- **PS4 Vulkan (ps4-kit RADV):** ui.vert/ui.frag SPIR-V pair with push-constant pixel rect and SRC_ALPHA/ONE_MINUS_SRC_ALPHA blend; needs scissor/clip and sRGB texture views.
- **PS4 GNM (OpenGNM + PSBC):** M2 UI quad via RECTLIST draw, blend control, pixel-space transform, Ssharp/Tsharp; shader .sb not yet built (no PSBC).
- **Gaps / blockers:** No scissor/clip rectangle in API; No masked/additive UI states; Text layout/font atlas handled by d05 UI layer; renderer needs dynamic texture upload (RB-04) and sRGB sampling (RB-29)
- **Backlog:** `RB-03`, `RB-04`, `RB-29`

#### R-03 - Paper2D sprites, flipbook playback and Texture2DArray frame animation (`sprites`, P0)

**Requirement.** Draw PaperSprite quads with per-sprite atlas UVs and tint, play PaperFlipbook frame sequences at their authored FPS, and sample Texture2DArray slices through BCS_TextureArrayFrameMap for character/UI animation.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `sprites.paper_sprite` = `528`
- `sprites.paper_flipbook` = `74`
- `sprites.flipbook_frames_total` = `1762`
- `sprites.flipbook_fps_histogram` = `{"12.0": 2, "24.0": 61, "40.0": 1, "60.0": 1}`
- `sprites.paper_flipbook_component` = `55`
- `sprites.paper_flipbook_actor` = `11`
- `sprites.paper_sprite_component` = `18`
- `sprites.paper_zd_animation_component` = `4`
- `sprites.sprite_default_materials` = `{"/Game/Bacchus/Art/Shared/BaseMaterial/MI_SpriteMaterialMask": 352, "/Paper2D/TranslucentUnlitSpriteMaterial": 175, "none": 1}`
- `sprites.frame_maps` = `[{"asset": "Bacchus/Art/Character/Player/Media/T2DArray_Choise_No.uasset", "export": "BCS_TextureArrayFrameMap_0", "frames": 41, "slices": 6}, {"asset": "Bacchus/Art/Cha…` - BCS_TextureArrayFrameMap frame->slice tables
- `textures.texture2darray_game_count` = `9`
- `materials.by_blend` = `{"Additive": 7, "Masked": 16, "Opaque": 98, "TranslucentGreyTransmittance": 42}` - sprite materials use masked and translucent blend

- **Host API / software:** Vertex carries arbitrary (u,v) + RGBA, so atlas sub-rects map to drawQuad; BlendMode currently exposes only None/Alpha (no Masked/Additive) and TextureFormat has no array type. Alpha blend works; add alpha-test discard and (optionally) linear slice fetch for reference frames.
- **PS4 Vulkan (ps4-kit RADV):** sprite.vert/frag with sampler2D (atlas) and sampler2DArray (slice select), BC7/DXT5 uploads, masked discard variant, additive/alpha blend state.
- **PS4 GNM (OpenGNM + PSBC):** M2 2D textured UI/sprite quad; 2D-array textures and alpha-test need M4 parity; sprite .sb shader via PSBC.
- **Gaps / blockers:** No Masked/Additive blend modes; No Texture2DArray resource/sampling; No sprite batch/atlas or flipbook helper; Sprite material graphs cooked (MI_SpriteMaterialMask / BaseM_SpriteMaterial*) not recoverable -> clean-room shader
- **Backlog:** `RB-06`, `RB-07`, `RB-08`

#### R-04 - Texture formats, mip chains, sRGB views and memory budget (`textures`, P0)

**Requirement.** Upload and sample the cooked texture formats used by the game (BC7, DXT5/BC3, DXT1/BC1, BC5, B8G8R8A8, G8; FloatRGBA/BC6H engine-only), with mip chains, sampler overrides, sRGB decode and a residency budget.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `textures.texture2d_total` = `1107`
- `textures.origin` = `{"game": 1027, "engine": 80}`
- `textures.format_total` = `{"PF_B8G8R8A8": 52, "PF_BC5": 78, "PF_BC6H": 1, "PF_BC7": 510, "PF_DXT1": 148, "PF_DXT5": 303, "PF_FloatRGBA": 3, "PF_G8": 12}`
- `textures.origin_format` = `{"game": {"PF_B8G8R8A8": 30, "PF_BC5": 75, "PF_BC7": 509, "PF_DXT1": 119, "PF_DXT5": 290, "PF_G8": 4}, "engine": {"PF_B8G8R8A8": 22, "PF_BC5": 3, "PF_BC6H": 1, "PF_BC7":…`
- `textures.compression_settings` = `{"TC_BC7": 511, "TC_DistanceFieldFont": 2, "TC_EditorIcon": 14, "TC_Grayscale": 12, "TC_HDR": 12, "TC_HDR_Compressed": 1, "TC_Masks": 3, "TC_Normalmap": 79, "TC_VectorDi…`
- `textures.lod_groups` = `{"TEXTUREGROUP_Bokeh": 1, "TEXTUREGROUP_ColorLookupTable": 7, "TEXTUREGROUP_HierarchicalLOD": 8, "TEXTUREGROUP_Pixels2D": 519, "TEXTUREGROUP_RenderTarget": 1, "TEXTUREGR…`
- `textures.mip_histogram` = `{"0": 6, "1": 776, "2": 1, "4": 1, "5": 5, "6": 8, "7": 6, "8": 7, "9": 13, "10": 62, "11": 220, "12": 2}`
- `textures.imported_vs_cooked_changed` = `682` - cook-time downscale of imported dimensions
- `textures.downscaled_3840x2160_to_1920x1080` = `89`
- `textures.srgb_explicit_false` = `139`
- `textures.srgb_omitted_default_true` = `968`
- `textures.never_stream` = `623`
- `textures.virtual_texture_streaming` = `6`
- `textures.estimated_cooked_mib` = `981.8` - metadata-derived estimate over cooked mip dimensions; excludes arrays/cubes/volumes

- **Host API / software:** TextureFormat enum in dg_render only has RGB8/RGBA8; software backend supports only RGBA8/RGB8. c06's ps4/renderer.h Format enum already lists RGBA8/BGRA8 (UNORM+SRGB), BC1, BC3, BC7, RGBA16Float, D24S8. Keep RGBA8/RGB8 golden path; add CPU decoders for compressed fixtures only if needed by tests.
- **PS4 Vulkan (ps4-kit RADV):** VkImage + VK_FORMAT_BC7/BC5/BC3/BC1(_UNORM/_SRGB) block upload via staging; VkSampler per mip/filter/wrap; sRGB VkImageView; texture arrays (VK_IMAGE_VIEW_TYPE_2D_ARRAY).
- **PS4 GNM (OpenGNM + PSBC):** M2 sceGnmTexCreate2d + sceGpa tiling for uncompressed/BGRA8; compressed BC formats and tiling layout must be validated on hardware (c06 table).
- **Gaps / blockers:** BGRA8, BC1, BC3, BC7, RGBA16F declared in ps4/renderer.h but not implemented in backends; BC5/G8/BC6H missing from both format enums; No mip/sampler object, sRGB view or async streaming; ~981.8 MiB cooked Texture2D estimate vs 623 NeverStream textures -> explicit residency budget needed
- **Backlog:** `RB-05`, `RB-08`, `RB-09`, `RB-10`

#### R-05 - 3D static mesh pipeline (LODs, multi-section, ~800k tris) (`meshes`, P0)

**Requirement.** Render static meshes with vertex/index buffers, per-section material binding and LOD selection, with depth testing against 2D sprites and post-process passes.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `meshes.total` = `170`
- `meshes.game` = `89`
- `meshes.engine` = `81`
- `meshes.lod_histogram` = `{"1": 148, "3": 8, "4": 3, "5": 9, "6": 2}`
- `meshes.multi_lod` = `22`
- `meshes.section_histogram` = `{"1": 145, "2": 18, "3": 2, "5": 2, "6": 2, "8": 1}`
- `meshes.multi_section` = `25`
- `meshes.lod0_tris` = `800187`
- `meshes.game_lod0_tris` = `730392`
- `meshes.lod0_verts_reported` = `698959` - sum over 168/170 LOD0s whose PositionVertexBuffer serialized
- `meshes.lod0_vertex_counts_present` = `168`
- `meshes.top_meshes` = `[{"path": "Bacchus/Art/Enviroment/Prop/Mesh/SM_Toilet01.uasset", "lod0_triangles": 129303, "lods": 5, "sections": 1, "lod0_vertices": null}, {"path": "Bacchus/Art/Enviro…` - heaviest LOD0 game meshes
- `class_counts.StaticMeshActor` = `293`
- `class_counts.StaticMeshComponent` = `393`

- **Host API / software:** No mesh vertex/index buffers or 3D pipeline; Vertex is a 32-byte 2D struct (x,y,uv,rgba). Add z-buffered indexed triangle rasterizer for static-mesh golden frames.
- **PS4 Vulkan (ps4-kit RADV):** VkBuffer vertex/index + per-material pipelines with dynamic viewport/scissor, depth test/write on D24S8.
- **PS4 GNM (OpenGNM + PSBC):** M4 vertex fetch shader + garland buffers; M1-M2 only cover clear and 2D UI.
- **Gaps / blockers:** Mesh resources + vertex layout; LOD/section submission; Depth buffer; GPU triangle throughput on base PS4 (800k tris content set, heaviest mesh 129,303 tris) unmeasured
- **Backlog:** `RB-01`, `RB-11`, `RB-12`

#### R-06 - Material/shader system and clean-room shader library (`materials`, P0)

**Requirement.** Provide a data-driven material model (shader family, render state, parameters, texture slots, MPC values) covering the cooked material families: unlit/masked sprites and world props, DefaultLit stylized surfaces (SRS), translucent/additive effects, post-process materials and UI materials.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `materials.total` = `163`
- `materials.by_domain` = `{"DeferredDecal": 1, "LightFunction": 2, "PostProcess": 45, "Surface": 101, "UI": 14}`
- `materials.by_blend` = `{"Additive": 7, "Masked": 16, "Opaque": 98, "TranslucentGreyTransmittance": 42}`
- `materials.by_shading_model` = `{"DefaultLit": 93, "Unlit": 70}`
- `materials.by_origin` = `{"engine": 59, "game": 104}`
- `materials.material_instance_constants` = `175`
- `materials.material_instance_dynamics` = `44`
- `materials.material_function_count` = `110`
- `materials.material_function_origin` = `{"game": 42, "engine": 68}`
- `materials.material_parameter_collections` = `["Bacchus/Art/Shared/MPC_WaitSelectGlass.uasset", "_Fab/StylizedRenderingSystem/Materials/Private/Misc/MPC_LightColors.uasset", "_Fab/StylizedRenderingSystem/Materials/P…`
- `material_instance_parents` = `{"/Engine/EditorLandscapeResources/ColorMaskBrushMaterial": 1, "/Engine/EditorLandscapeResources/MaskBrushMaterial": 1, "/Engine/EditorLandscapeResources/SelectBrushMate…` - distinct parent shaders referenced by MICs
- `config.renderer_settings` = `{"r.AllowStaticLighting": "False", "r.AntiAliasingMethod": "1", "r.CustomDepth": "3", "r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange": "True", "r.DefaultFeat…` - Substrate enabled; GBuffer format 0; usage flags in materials.by_domain
- `config.shader_archives` = `[{"path": "Engine/GlobalShaderCache-PCD3D_SM5.bin", "kind": "global_shader_cache", "bytes": 1931865, "sha256": "a50bf3ce8c56df13867e60ed1b6af4fc4e1b7b755ffbd991357a167dc…` - only PCD3D_SM5 DX11 shader archives shipped; not reusable on PS4

- **Host API / software:** No shader language, pipeline objects beyond BlendMode/Filter/Wrap, or material parameters; renderer only samples one texture per pipeline. Shader formulas reimplemented in C++ per shader family for golden tests (no GLSL dependency).
- **PS4 Vulkan (ps4-kit RADV):** GLSL 450 -> SPIR-V (glslang, already verified for 7 shaders) with explicit descriptor set/uniform block layout; one pipeline per render-state permutation; material params in UBO or push constants.
- **PS4 GNM (OpenGNM + PSBC):** Same GLSL via PSBC .sb; constant buffers via PS/VS user-data slots; not yet exercised because PSBC is unavailable on this Windows host.
- **Gaps / blockers:** Cooked materials expose only metadata (properties + CachedExpressionData), not expression graphs -> clean-room shader equivalents must be authored from naming/usage/params and visual matching (hypothesis until captures compared); Shader permutation table + parameter manifest missing; Substrate 'TranslucentGreyTransmittance' assumed equivalent to straight-alpha blend; verify visually
- **Backlog:** `RB-13`, `RB-14`, `RB-15`, `RB-16`

#### R-07 - Blend modes, alpha-test, depth/cull state and translucency sorting (`blending`, P0)

**Requirement.** Support Opaque, Masked (opacity clip), straight-alpha and Additive blending, two-sided rendering, depth-test toggles, and deterministic sorting for translucent meshes/sprites and UI.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `materials.by_blend` = `{"Additive": 7, "Masked": 16, "Opaque": 98, "TranslucentGreyTransmittance": 42}`
- `materials.two_sided` = `31`
- `materials.disable_depth_test` = `13`
- `materials.opacity_mask_clip_value` = `7`
- `materials.translucency_pass` = `8`
- `materials.use_translucency_vertex_fog` = `6`
- `materials.allow_translucent_custom_depth_writes` = `3`
- `materials.translucency_lighting_mode` = `2`
- `sprites.sprite_default_materials` = `{"/Game/Bacchus/Art/Shared/BaseMaterial/MI_SpriteMaterialMask": 352, "/Paper2D/TranslucentUnlitSpriteMaterial": 175, "none": 1}` - 352 sprites masked, 175 translucent

- **Host API / software:** BlendMode has None and Alpha only; no alpha-test/opacity clip, additive blend, depth test/write, cull or sort-key state. Implement explicit blend formulas + discard for mask; deterministic painter order for 2D.
- **PS4 Vulkan (ps4-kit RADV):** VkPipelineColorBlendAttachmentState (opaque/alpha/additive) + depth-stencil state + cull mode + RGBA8/RGBA16F targets; alpha-test via discard in fragment shader.
- **PS4 GNM (OpenGNM + PSBC):** GnmBlendControl + depth control + cull none/two-sided; M2 covers UI alpha only.
- **Gaps / blockers:** Masked/Additive blend modes; Depth/cull state flags; Translucency sort keys; Substrate GreyTransmittance semantics to confirm by capture
- **Backlog:** `RB-06`, `RB-17`

#### R-08 - Dynamic lighting for 3D props (directional, spot, point, rect, skylight) (`lighting`, P0)

**Requirement.** Forward-light 3D props with directional, spot, point and rect lights plus skylight ambient (colour/intensity/attenuation); static lighting, Lumen GI/reflections and virtual shadow maps are disabled by config, so lighting is fully dynamic.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `lights.classes` = `{"SpotLight": 55, "SpotLightComponent": 57, "PointLight": 9, "PointLightComponent": 13, "DirectionalLight": 5, "DirectionalLightComponent": 5, "SkyLight": 4, "SkyLightCo…`
- `lights.components_total` = `82`
- `lights.actors_total` = `76`
- `lights.mobility` = `{"Movable": 19}`
- `lights.intensity_units` = `{"Candelas": 62}`
- `lights.cast_shadows_property_present` = `12`
- `lights.cast_shadows_false_explicit` = `12`
- `lights.property_presence` = `{"AttachParent": 4, "AttenuationRadius": 14, "BarnDoorAngle": 3, "BarnDoorLength": 2, "CastShadows": 12, "CreationMethod": 4, "InnerConeAngle": 19, "Intensity": 70, "Int…`
- `lights.maps_with_srs_blueprint` = `["Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_Event000.umap", "Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_MainGame.umap", "Bacchus/Maps/Sandbox/…`
- `config.renderer_settings` = `{"r.AllowStaticLighting": "False", "r.AntiAliasingMethod": "1", "r.CustomDepth": "3", "r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange": "True", "r.DefaultFeat…` - AllowStaticLighting=False, DynamicGlobalIlluminationMethod=0, ReflectionMethod=0, Shadow.Virtual.Enable=0

- **Host API / software:** No lighting model or uniform buffers in dg_render. CPU approximation of the default-lit stylized formula for reference tests only.
- **PS4 Vulkan (ps4-kit RADV):** Forward lighting: per-frame light UBO (position/dir/colour/intensity/cone/radius), sampler for gradient LUTs, PBR-lite normal mapping.
- **PS4 GNM (OpenGNM + PSBC):** Light block through PS user-data constant buffer (M4); no deferred G-buffer needed for a forward stylized path.
- **Gaps / blockers:** Light data model + per-frame light UBO layout; DefaultLit/unlit shader family (SRS gradient-LUT cel look approximated later via RB-15/RB-21); Shadow policy: 12 components explicitly CastShadows=False; classic shadow maps are optional P2 (RB-19)
- **Backlog:** `RB-15`, `RB-18`, `RB-19`

### P1 - Gameplay-loop presentation stack

#### R-09 - Post-processing stack: HDR target, tonemap/grade/bloom and PP materials (`post_processing`, P1)

**Requirement.** Run a linear-HDR post chain (exposure, filmic tonemap, bloom, colour grading, white balance, vignette, grain) and support post-process blendable materials with priority/order for level look, drunk effect, blur/DoF, radial blur and stylized outlines/fog.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `postprocess.post_process_volume` = `9`
- `postprocess.post_process_component` = `13`
- `postprocess.override_key_counts` = `{"AutoExposureBias": 8, "AutoExposureMaxBrightness": 8, "AutoExposureMethod": 8, "AutoExposureMinBrightness": 8, "BloomIntensity": 6, "BloomMethod": 6, "ColorContrast": …`
- `postprocess.setting_key_counts` = `{"AmbientCubemap": 6, "AmbientCubemapIntensity": 6, "AutoExposureBias": 3, "AutoExposureMaxBrightness": 8, "AutoExposureMinBrightness": 8, "BloomIntensity": 6, "BlueCorr…`
- `postprocess.weighted_blendables` = `{"/Game/Bacchus/Art/PostProcess/DA_PPDark_MainGame": 2, "/Game/Bacchus/Art/PostProcess/DA_PPDark_SearchLose": 1, "/Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline": 2, "/G…`
- `postprocess.pp_domain_material_count` = `45`
- `materials.by_domain` = `{"DeferredDecal": 1, "LightFunction": 2, "PostProcess": 45, "Surface": 101, "UI": 14}` - 45 post-process domain materials incl. engine defaults and SRS outline/fog/cel family
- `materials.pp_dark_blendables` = `[{"path": "Bacchus/Art/PostProcess/DA_PPDark_MainGame.uasset", "material": "/Game/Bacchus/Gameplay/MainGame/Other/M_PostProcess_Drunk", "properties": {"NoiseAdd": 0.165}…`
- `config.renderer_settings` = `{"r.AllowStaticLighting": "False", "r.AntiAliasingMethod": "1", "r.CustomDepth": "3", "r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange": "True", "r.DefaultFeat…` - AA method 1 (FXAA), motion blur off, Substrate on, LocalExposure scales 0.8

- **Host API / software:** No HDR target, offscreen passes or fullscreen shader path; renderer only clears the 8-bit target and draws geometry/UI directly. Software golden for tonemap/grade/vignette formula; PP material effects approximated in CPU for tests.
- **PS4 Vulkan (ps4-kit RADV):** RGBA16Float scene target + fullscreen triangle passes, ping-pong targets for bloom/DoF, pipeline per PP material with scene colour/depth/custom depth inputs.
- **PS4 GNM (OpenGNM + PSBC):** RGBA16Float render target + fullscreen embedded VS passes (clear path already uses embedded fullscreen VS); PP material .sb shaders via PSBC.
- **Gaps / blockers:** No render-to-texture/pass graph (RB-20/RB-23); No PP material interface or blendable ordering (RB-21); Exact PP material formulas not recoverable from cooked data -> fixed chain first (LevelLook/Drunk/RadialBlur approximated by params + visual match)
- **Backlog:** `RB-02`, `RB-20`, `RB-21`, `RB-22`

#### R-10 - Render targets, custom depth/stencil and offscreen passes (`render_targets`, P1)

**Requirement.** Support offscreen render targets (RGBA8/RGBA16F/depth), custom depth+stencil (r.CustomDepth=3) and sampling a target as a texture; no standalone UTextureRenderTarget2D gameplay assets exist, but HDR post, SRS outlines, RemovePostProcess masking, media surfaces and 3D widgets require render-to-texture.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `render_targets.texture_render_target_2d` = `0`
- `render_targets.texture_render_target_cube` = `0`
- `render_targets.texture_render_target_2d_array` = `1`
- `render_targets.scene_capture_2d` = `0`
- `render_targets.scene_capture_component_2d` = `0`
- `render_targets.niagara_render_target_2d_interface` = `2`
- `render_targets.media_texture` = `8`
- `render_targets.widget_component` = `5`
- `render_targets.texture2darray` = `12`
- `render_targets.custom_depth_cvar` = `3`
- `textures.texturerendertarget2darray_paths` = `["Engine/Plugins/VirtualProduction/GeometryMask/Content/GeometryMask/GeometryMaskDefaultRenderTarget.uasset"]`
- `materials.allow_translucent_custom_depth_writes` = `3`

- **Host API / software:** No render-target concept; createTexture only accepts CPU texel data and every draw targets the single frame target. Add CPU render targets and target-to-texture sampling for golden tests.
- **PS4 Vulkan (ps4-kit RADV):** VkImage targets + VkRenderPass/VkFramebuffer + sampled VkImageView; custom depth as D24S8 with stencil ops; RADV WSI swapchain unchanged.
- **PS4 GNM (OpenGNM + PSBC):** sceGnmRtCreateColorTarget depth targets + texture binding; M1 already creates two tiled colour targets, no depth/offscreen yet.
- **Gaps / blockers:** Render-target resources and pass abstraction (RB-23); Custom depth/stencil pass (RB-24); RemovePostProcess exclusion mechanism inferred from material names/variants; exact stencil usage to confirm visually
- **Backlog:** `RB-21`, `RB-23`, `RB-24`

#### R-11 - Media textures and fullscreen video surfaces (`media`, P1)

**Requirement.** Display decoded video frames (boot logo, comic cutscenes, run-skill video, FAM media, event/logo movies) as per-frame updated textures sampled by UI/canvas quads and masked chroma-key materials.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `media.file_media_source` = `85`
- `media.media_player` = `7`
- `media.media_texture` = `8`
- `media.media_sound_component` = `2`
- `media.play_movie_command` = `13`
- `media.media_players` = `["Bacchus/Art/UI/Boot/MP_Boot_Fam.uasset", "Bacchus/Art/UI/Comic/MP_Comic_Movie.uasset", "Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill.uasset", "Bacchus/Gamepla…`
- `media.media_texture_props` = `[{"path": "Bacchus/Art/UI/Boot/MT_Boot_Fam.uasset", "player": "/Game/Bacchus/Art/UI/Boot/MP_Boot_Fam", "auto_clear": null, "clear_color": null, "new_style_output": true}…` - MediaTexture->MediaPlayer bindings and clear colours
- `media.mp4_files` = `85`
- `config.b_skip_movies` = `False`
- `config.render_plugins_enabled` = `["BinkMedia", "ElectraPlayer", "WebMMedia", "AvfMedia", "CommonUI", "NiagaraUIRenderer", "TextureGraph", "Text3D", "ImGui", "MediaPlate", "TmvMedia", "ProceduralMeshComp…`

- **Host API / software:** Renderer can upload RGBA8 textures (uploadTexture) and draw quads/rects; no per-frame streaming texture contract yet. Upload decoded RGBA8 frame and draw as one quad in the reference path.
- **PS4 Vulkan (ps4-kit RADV):** Per-frame staging -> VkImage upload (or YUV plane shaders if decoder emits NV12) sampled by UI quad; synchronize before overwriting staging ring.
- **PS4 GNM (OpenGNM + PSBC):** M2 2D texture upload path reused; video decode is owned by the video task (c05/docs/architecture/video.md), renderer only consumes frames.
- **Gaps / blockers:** No streaming texture update ring (RB-04); Chroma-key MD_UI masked material needs masked blend state (RB-06) and green ClearColor handling; Video decode/audio sync out of scope for e09
- **Backlog:** `RB-04`, `RB-25`

### P2 - Visual parity / polish

#### R-12 - Particles and VFX (Niagara systems + sprite-sheet effects) (`vfx`, P2)

**Requirement.** Render VFX with a clean-room sprite particle system (billboards, sub-UV animation, curves, additive/alpha blending) equivalent to the 6 Niagara systems, plus flipbook-based VFX already covered by R-03.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `niagara.system` = `6`
- `niagara.emitter` = `10`
- `niagara.script` = `49`
- `niagara.component` = `6`
- `niagara.sprite_renderer_properties` = `6`
- `niagara.simulation_stage_generic` = `11`
- `niagara.script_usage` = `{"ParticleGPUComputeScript": 6, "ParticleSimulationStageScript": 11, "ParticleSpawnScriptInterpolated": 10, "ParticleUpdateScript": 10, "SystemSpawnScript": 6, "SystemUp…` - includes ParticleGPUComputeScript and ParticleSimulationStageScript
- `niagara.systems` = `["Bacchus/Art/Effect/BoardLiquid/NS_BoardLiquidBubbles.uasset", "Bacchus/Art/Effect/Glass/NS_Glass.uasset", "Bacchus/Art/Effect/NS_Firefly_Fam.uasset", "Bacchus/Art/NS_A…`
- `niagara.data_interfaces` = `{"NiagaraDataInterfaceActorComponent": 4, "NiagaraDataInterfaceArrayFloat4": 5, "NiagaraDataInterfaceCamera": 2, "NiagaraDataInterfaceCurve": 12, "NiagaraDataInterfaceEm…`

- **Host API / software:** drawTriangles with per-vertex UV/RGBA can stream dynamic sprite quads; needs Masked/Additive blend states and a particle updater outside the core renderer. Deterministic CPU particle update + CPU sprite quads for reference frames.
- **PS4 Vulkan (ps4-kit RADV):** Dynamic vertex buffer ring for particle quads, alpha/additive pipelines, sampler array for sprite sheets; GPU compute optional and not required.
- **PS4 GNM (OpenGNM + PSBC):** Use the M2/M4 dynamic 2D sprite draw path; avoid compute dependency.
- **Gaps / blockers:** Cooked Niagara scripts contain VM bytecode (CachedScriptVM.ByteCode) that is not portable to PS4 -> VFX must be re-authored from parameters/visual reference; No particle system module or additive pipeline
- **Backlog:** `RB-06`, `RB-26`

### P0 - First playable frame

#### R-13 - Camera projection, camera rigs and sequencer-driven transforms (`camera`, P0)

**Requirement.** Accept per-frame world (perspective) and UI (ortho) camera matrices, FOV and viewport changes; camera rig/sequence/shake logic stays in gameplay code and drives renderer uniforms.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `camera_sequences.camera_component` = `7`
- `camera_sequences.cine_camera_actor` = `1`
- `camera_sequences.camera_rig_asset` = `11`
- `camera_sequences.movie_scene` = `79`
- `camera_sequences.level_sequence` = `2`
- `camera_sequences.movie_scene_float_track` = `100`
- `camera_sequences.movie_scene_2d_transform_track` = `83`
- `camera_sequences.movie_scene_3d_transform_track` = `5`
- `camera_sequences.set_camera_offset_command` = `65`
- `camera_sequences.set_camera_fov_command` = `6`
- `camera_sequences.camera_shake_command` = `8`
- `camera_sequences.movie_scene_camera_shake_section` = `7`

- **Host API / software:** No camera/uniform concept: draws are in final 2D screen-space pixels. Matrix multiply in the rasterizer front-end; add perspective-correct interpolation test.
- **PS4 Vulkan (ps4-kit RADV):** Per-frame scene UBO/push constants with view_proj + UI ortho matrix; update on SetCameraOffset/SetCameraFOV/sequence evaluation.
- **PS4 GNM (OpenGNM + PSBC):** Same matrices in VS user-data constant buffer.
- **Gaps / blockers:** Camera matrix/viewport uniform contract (RB-27); Sequence/camera-rig evaluation is gameplay work, out of renderer scope
- **Backlog:** `RB-01`, `RB-27`

### P2 - Visual parity / polish

#### R-14 - World-space 3D UI widgets (WidgetComponent pass-through) (`ui`, P2)

**Requirement.** Render a widget layer into an offscreen target and display it on a 3D quad with a translucent pass-through material for in-world UI.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `ui.widget_component` = `5`
- `maps.sandbox_actor_totals` = `{"BP_SRS_Fog_C": 4, "BP_StylizedRenderingSystem_C": 5, "CameraActor": 0, "DirectionalLight": 5, "DirectionalLightComponent": 5, "NiagaraActor": 0, "NiagaraComponent": 2, "PaperFlipbookActor": 11, "PaperFlipbookComponent": 46, "PaperSpriteComponent": 16, "PointLight": 9, "PointLightComponent": 12, "PostProcessVolume": 9, "RectLight": 3, "RectLightComponent": 3, "SkyLight": 4, "SkyLightComponent": 4, "SpotLight": 55, "SpotLightComponent": 56, "StaticMeshActor": 293, "StaticMeshComponent": 357, "WidgetComponent": 2}` - WidgetComponent count in sandbox sublevels
- `materials.by_domain` = `{"DeferredDecal": 1, "LightFunction": 2, "PostProcess": 45, "Surface": 101, "UI": 14}` - UI-domain and pass-through materials
- `materials.property_presence` = `{"AllowTranslucentCustomDepthWrites": 3, "BlendMode": 65, "BlendableLocation": 33, "BlendableOutputAlpha": 27, "BlendablePriority": 33, "FloatPrecisionMode": 1, "Lightma…` - two-sided/disable-depth/custom depth variants used by pass-through materials

- **Host API / software:** No render targets or 3D quads; requires R-10 plus a world-space quad draw. UI layer -> CPU RGBA8 buffer -> textured quad (deferred).
- **PS4 Vulkan (ps4-kit RADV):** UI render pass to RGBA8 target, sampled on a 3D quad with translucent blend pipeline.
- **PS4 GNM (OpenGNM + PSBC):** Target + 3D textured quad path (M4).
- **Gaps / blockers:** Depends on RB-23 render targets and 3D mesh/quad pipeline; Pass-through material variants (_RemovePostProcess, _CustomDepth) need clean-room equivalents
- **Backlog:** `RB-23`, `RB-28`

### P0 - First playable frame

#### R-15 - Output, colour space, HDR/sRGB handling and 1080p presentation (`color_pipeline`, P0)

**Requirement.** Define and test the colour pipeline: sRGB texture decode, linear-light blending and post-processing in RGBA16F, tonemap and sRGB encode to the 8-bit 1920x1080 output, with a documented pass-through mode for 2D golden images and PS4 scanout format validation.

**Evidence from the shipped build** (full values in `features.json` -> `facts`):

- `textures.srgb_explicit_false` = `139` - textures with SRGB=False serialized; 968 omit the key (UTexture default SRGB=True)
- `textures.srgb_omitted_default_true` = `968`
- `ui.ui_texture_group_count` = `63`
- `textures.imported_3840x2160` = `95`
- `textures.cooked_1920x1080` = `132`
- `config.default_rhi` = `DefaultGraphicsRHI_DX11`
- `config.d3d11_shader_formats` = `["-PCD3D_SM5", "+PCD3D_SM5"]`
- `config.renderer_settings` = `{"r.AllowStaticLighting": "False", "r.AntiAliasingMethod": "1", "r.CustomDepth": "3", "r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange": "True", "r.DefaultFeat…`
- `postprocess.setting_key_counts` = `{"AmbientCubemap": 6, "AmbientCubemapIntensity": 6, "AutoExposureBias": 3, "AutoExposureMaxBrightness": 8, "AutoExposureMinBrightness": 8, "BloomIntensity": 6, "BlueCorr…` - colour grading / tonemap / exposure keys used by volumes

- **Host API / software:** Renderer writes 8-bit RGBA8/RGB8 directly; no sRGB decode or encode; software golden uses pass-through UNORM semantics. Add explicit sRGB decode/encode test modes and keep pass-through legacy golden hash documented.
- **PS4 Vulkan (ps4-kit RADV):** Sample colour textures through *_SRGB views, render scene+post in R16G16B16A16_SFLOAT, write to UNORM/sRGB swapchain image view (ps4-kit WSI mutable format per c06).
- **PS4 GNM (OpenGNM + PSBC):** c06 6.3 caveat: M1 uses R8G8B8A8_SRGB target with A8B8G8R8 scanout; must A/B test SRGB vs UNORM target on hardware before locking the policy.
- **Gaps / blockers:** No sRGB views/linear workspace; No HDR intermediate; PS4 scanout colour delta unresolved (c06 6.3)
- **Backlog:** `RB-09`, `RB-29`, `RB-30`

## 6. Material and shader families

### 6.1 Material census

| Dimension | Counts |
| --- | --- |
| Domain | DeferredDecal 1, LightFunction 2, PostProcess 45, Surface 101, UI 14 |
| Blend mode | Additive 7, Masked 16, Opaque 98, TranslucentGreyTransmittance 42 |
| Shading model | DefaultLit 93, Unlit 70 |
| Origin | game/fab 104, engine 59 |
| Material property presence | `TwoSided` 31, `bDisableDepthTest` 13 (2 game sprites + 11 engine editor), `AllowTranslucentCustomDepthWrites` 3, `TranslucencyPass` 8, `OpacityMaskClipValue` 7, `BlendablePriority` 33, `BlendableLocation` 33, `BlendableOutputAlpha` 27, `bUseMaterialAttributes` 5 |
| Instances / functions | `MaterialInstanceConstant` 175 over 51 parents, `MaterialInstanceDynamic` 44, `MaterialFunction` 110 (game 42, engine 68) |
| Parameter collections | `MPC_WaitSelectGlass.uasset`, `MPC_LightColors.uasset`, `MPC_SRS_SelectedDirectionalLight.uasset` |

Most-used MIC parents: `M_Stylized_DefaultLit` (60), `MI_SRS_BASE` (27), `M_DefaultPreset` (9), `M_PostProcess_Drunk` (5), `M_Plastic_and_Metal` (4), `MI_Picture03` (4), `bottlelight` (4), `Widget3DPassThrough` (3), `M_PP_LevelLook` (3), `BaseM_UnLitMasked_RemovePostProcess` (3).

### 6.2 Game material families (confirmed properties)

| Family / asset | Domain | Blend | Shading | Notable properties |
| --- | --- | --- | --- | --- |
| `BaseM_SpriteMaterial` (`MI_SpriteMaterialMask` parent; 352 sprites default to the MIC) | Surface | TranslucentGreyTransmittance | Unlit | TwoSided; sprite/atlas path |
| `BaseM_SpriteMaterial_DisableDepthTest(_CustomDepth)` | Surface | TranslucentGreyTransmittance | Unlit | TwoSided + `bDisableDepthTest`; depth-independent UI sprites |
| `BaseM_T2DArrayAnimation` / `_RemovePostProcess_CustomDepth` | UI / Surface | TranslucentGreyTransmittance | DefaultLit / Unlit | texture-array frame animation; custom-depth variant has `OpacityMaskClipValue=0.5` |
| `BaseM_UnLitMasked_RemovePostProcess` | Surface | Masked | Unlit | TwoSided; masked world sprite/decal-like props |
| `BaseM_Widget3DPassThrough_RemovePostProcess(_CustomDepth)` | Surface | TranslucentGreyTransmittance | Unlit | world-space 3D widget pass-through; custom-depth variant masks at 0.5 |
| `BaseM_OverlayOutline` / `_FocusGlow` / `_SoulGlow` | Surface | Masked / TranslucentGreyTransmittance | Unlit | TwoSided overlay outlines |
| `BaseM_ChromaKey` / `BaseM_ChromaKeySimple` | Surface / UI | Masked | Unlit | chroma-key video / UI keying; `ClearColor 00FF00` on the RunSkill media texture |
| `M_SRS_BASE` / `_Translucent` / `M_SRS_BASE_CelShader` | Surface / PostProcess | Masked / TranslucentGreyTransmittance / Opaque | DefaultLit / Unlit / DefaultLit | SRS cel-shaded world base (`MI_SRS_BASE` has 27 MIC children); cel post pass is `BL_BeforeTranslucency` + output alpha |
| `_Fab/StylizedRenderingSystem/.../M_SRS_Outline01..25` | PostProcess | Opaque | DefaultLit | 25 outline pass variants, priorities 101-125, `BL_BeforeTranslucency`, output alpha |
| `M_Fog` / `M_Fog_PostTranslucent` | PostProcess | Opaque | DefaultLit | priority 126; `BL_BeforeTranslucency` / `BL_BeforeTonemapping`; output alpha |
| `_Fab/AdvStylizedFramework/.../M_Stylized_DefaultLit` | Surface | - | - | most-used MIC parent (60 children); PP siblings `PP_Outline` (priority 500), `PP_GradientBG` |
| `_Fab/StylizedRenderingSystem/.../PP_ColorBasedOutlines` | PostProcess | Opaque | DefaultLit | priority 99, `BL_BeforeTranslucency` |
| `M_PP_LevelLook` (+ `MI_PP_LevelLook_L2/L3/L4` and their `_Search` variants) | PostProcess | Opaque | DefaultLit | priority 5; per-level colour look blendable with `T_LevelLook_LUT_*` colour LUTs, smoke and grain textures |
| `M_PP_SRSCelOutline` (+ `MI_PP_SRSOutline(_Search)`) | PostProcess | Opaque | DefaultLit | priority 101, `BL_BeforeTranslucency`, output alpha |
| `M_PP_ChobiDofBlur` / `M_PP_RadialBlur` / `M_PP_NegaPulse` / `PP_RunSkill` | PostProcess | Opaque | DefaultLit | DoF blur priority 1000 `BL_BeforeTranslucency`; NegaPulse priority 10; radial blur, run-skill PP |
| `M_PostProcess_Drunk` (+ `MI_PostProcess_Drunk_00..04`; used by `DA_PPDark_MainGame`/`_SearchLose`) | PostProcess | Opaque | DefaultLit | drunk effect; dark blendable data assets set `NoiseAdd=0.165` / `DarkAdd=0.5` |
| `M_PostProcessFrost` (`PP_FrostScreenFX`) | PostProcess | Opaque | DefaultLit | frost overlay blendable (3 references) |

**Material usage flags** in the census include legacy/disabled-feature flags rather than active requirements: `bUsedWithStaticLighting` 22, `bUsedWithSkeletalMesh` 13, `bUsedWithMeshDeformer` 13, `bUsedWithNanite` 11, `bUsedWithNiagaraSprites` 10, `bUsedWithInstancedStaticMeshes` 7, `bUsedWithSplineMeshes` 6, `bUsedWithNiagaraMeshParticles` 4, `bUsedWithEditorCompositing` 3, `bUsedWithMorphTargets` 3, `bCastRayTracedShadows` 8, `bUsedWithNiagaraRibbons` 2, `bUsedWithGeometryCollections` 2, `bUsedWithStaticMesh` 2, plus 1 each for `GeometryCache`, `MeshParticles`, `ParticleSprites`. Static lighting, skeletal meshes, Nanite and ray tracing are disabled or absent (section 9); they do not add renderer features.

**Confirmed vs hypothesis:** the asset names, classes, domains, blend/shading enums, properties and references above are read directly from cooked packages. **Material expression graphs are not present in cooked materials** (only `Properties` + `CachedExpressionData` references), so the exact shader math for each family is a hypothesis reconstructed from domain/blend/shading/flags/usage and must be validated against reference captures. In particular, Substrate `BLEND_TranslucentGreyTransmittance` is assumed to behave as straight-alpha translucency for the clean-room shader until compared visually.

## 7. Textures, Paper2D sprites, texture arrays and media

### 7.1 Texture formats and cook behavior

| Format | Total | Game | Engine | Clean-room / PS4 status |
| --- | --- | --- | --- | --- |
| `PF_BC7` | 510 | 509 | 1 | in `ps4/renderer.h` enum; backend upload not implemented (RB-05) |
| `PF_DXT5` | 303 | 290 | 13 | = BC3; in `ps4/renderer.h` enum; backend upload not implemented (RB-05) |
| `PF_DXT1` | 148 | 119 | 29 | = BC1; in `ps4/renderer.h` enum; backend upload not implemented (RB-05) |
| `PF_BC5` | 78 | 75 | 3 | missing from both format enums; needed for 78 normal maps (RB-05) |
| `PF_B8G8R8A8` | 52 | 30 | 22 | BGRA8 in `ps4/renderer.h` enum; game UI/MediaTexture path (RB-05) |
| `PF_G8` | 12 | 4 | 8 | missing from both format enums; 12 grayscale/mask textures (RB-05) |
| `PF_FloatRGBA` | 3 | 0 | 3 | engine-only HDR helper (3); RGBA16Float exists for targets, not texture upload |
| `PF_BC6H` | 1 | 0 | 1 | engine-only HDR compressed LUT (1); optional (RB-05) |
| **Total** | **1107** | **1027** | **80** | |

Other texture facts:

- **Compression settings** (non-default serialized): TC_BC7 511, TC_DistanceFieldFont 2, TC_EditorIcon 14, TC_Grayscale 12, TC_HDR 12, TC_HDR_Compressed 1, TC_Masks 3, TC_Normalmap 79, TC_VectorDisplacementmap 11.
- **LOD groups:** TEXTUREGROUP_Bokeh 1, TEXTUREGROUP_ColorLookupTable 7, TEXTUREGROUP_HierarchicalLOD 8, TEXTUREGROUP_Pixels2D 519, TEXTUREGROUP_RenderTarget 1, TEXTUREGROUP_UI 63, TEXTUREGROUP_WorldNormalMap 76.
- **Mip histogram:** 0 mips x6, 1 mips x776, 2 mips x1, 4 mips x1, 5 mips x5, 6 mips x8, 7 mips x6, 8 mips x7, 9 mips x13, 10 mips x62, 11 mips x220, 12 mips x2. The `6` zero-mip textures are engine virtual-texture placeholders; `776` textures have a single mip.
- **Cook-time downscaling:** `682` of `1,107` textures differ between imported and cooked dimensions; `95` were imported at 3840x2160 and `132` cook at 1920x1080 (including `89` 3840x2160 -> 1920x1080). Other top pairs: 2048x2048->1024x1024 x145, 1500x1500->1116x1116 x104, 3840x2160->1920x1080 x89, 2560x1440->1280x720 x59, 2000x2000->1000x1000 x49, 4096x4096->1024x1024 x49.
- **Sampler / colour flags:** `SRGB=False` serialized on `139` textures; `968` omit the key (UTexture default SRGB=true; hypothesis to confirm in conversion). `Filter` overridden on `212`, `AddressX/Y` on `43`; `NeverStream=True` on `623`; `VirtualTextureStreaming=True` on `6` engine placeholders only.
- **Memory estimate:** `981.8 MiB` across `1101` textures (game `956.8 MiB`, engine `25.0 MiB`, game UI `55.3 MiB`), computed from cooked mip dimensions x format block size; excludes arrays/cubes/volumes/media surfaces and allocator padding.

### 7.2 Paper2D sprites, flipbooks and texture-array animation

- **Sprites:** `528` `PaperSprite`; default materials: `/Game/Bacchus/Art/Shared/BaseMaterial/MI_SpriteMaterialMask` x352, `/Paper2D/TranslucentUnlitSpriteMaterial` x175, `none` x1.
- **Flipbooks:** `74` assets, `1762` total frames (min `1`, max `42`); authored FPS: 12.0 fps x2, 24.0 fps x61, 40.0 fps x1, 60.0 fps x1.
- **Components / actors:** `PaperFlipbookComponent` 55, `PaperFlipbookActor` 11, `PaperSpriteComponent` 18, `PaperZDAnimationComponent` 4. Sandbox maps place 11 `PaperFlipbookActor` and 46 `PaperFlipbookComponent`.

- **Game texture arrays (9):** `T2DArray_Choise_No`, `T2DArray_Choise_Wait`, `T2DArray_Choise_Yes`, `T2DArray_Empty`, `T2DArray_Player_Cheer`, `T2DArray_Player_Drink`, `T2DArray_Player_WaitCheer`, `T2D_ColorNoise` (post-process noise), `T2DA_Number` (UI numbers). Three engine placeholders (`AGlintTex2dArray*`, `WeightMapArrayPlaceholderTexture`).
- **`BCS_TextureArrayFrameMap` tables (5):** `T2DArray_Choise_No.uasset` 41 frames -> 6 slices, `T2DArray_Choise_Wait.uasset` 24 frames -> 4 slices, `T2DArray_Choise_Yes.uasset` 24 frames -> 5 slices, `T2DArray_Player_Cheer.uasset` 24 frames -> 7 slices, `T2DArray_Player_Drink.uasset` 35 frames -> 12 slices (`148` mapped frames).
- **Required renderer behavior:** atlas UV sub-rects per sprite, per-vertex tint, frame timing from flipbook FPS, 2D-array slice selection, masked (opacity clip) + straight-alpha blend, and a `DisableDepthTest` pipeline variant. Current `dg_render` has only RGBA8/RGB8, None/Alpha blend and no array resources.

### 7.3 Media textures

| MediaPlayer | MediaTexture | Notes |
| --- | --- | --- |
| `MP_Boot_Fam` | `MT_Boot_Fam.uasset` (Bacchus/Art/UI/Boot) | NewStyleOutput=True |
| `MP_Comic_Movie` | `MT_Comic_Movie.uasset` (Bacchus/Art/UI/Comic) | NewStyleOutput=True |
| `MP_MainGame_Runskill` | `MP_MainGame_Runskill_Video.uasset` (Bacchus/Art/UI/MainGame/RunSkill) | AutoClear=True, ClearColor=#00FF00, NewStyleOutput=True |
| `MP_MainGame_Fam_00` | `MT_MainGame_Fam_00.uasset` (Bacchus/Gameplay/Character/Fam) | NewStyleOutput=True |
| `MP_MainGame_Fam_01` | `MT_MainGame_Fam_01.uasset` (Bacchus/Gameplay/Character/Fam) | NewStyleOutput=True |
| `MP_EventScript` | `MT_EventScript.uasset` (Bacchus/Movie/Event) | NewStyleOutput=True |
| `MP_Logo` | `MP_Logo_Video.uasset` (Bacchus/Movie/Logo) | NewStyleOutput=True |
| `none` | `DefaultMediaTexture.uasset` (Engine/Plugins/Runtime/CommonUI/Content) | NewStyleOutput=True |

Totals: `85` `FileMediaSource` assets referencing `./Bacchus/Movie/.../*.mp4` (`85` `.mp4` files in the mounted VFS), `7` game `MediaPlayer`, `8` `MediaTexture` (`7` game + `1` engine default), `2` `MediaSoundComponent`, `4` `BCS_MediaPlayerHandler`, `13` `BCS_ChobiCommand_PlayMovie` commands. The RunSkill texture clears to green (`00FF00`) for chroma-keying through `BaseM_ChromaKeySimple` (`MD_UI`, Masked, Unlit). Renderer work is limited to a per-frame texture upload surface (RB-04/RB-25); decode/audio sync belongs to the video task (`docs/architecture/video.md`).

## 8. Meshes, lighting, post-processing, UI and camera

### 8.1 Static meshes

- `170` `StaticMesh` exports (`89` game/fab, `81` engine): LOD count histogram 1 LOD x148, 3 LOD x8, 4 LOD x3, 5 LOD x9, 6 LOD x2; section histogram 1 sec x145, 2 sec x18, 3 sec x2, 5 sec x2, 6 sec x2, 8 sec x1. `22` meshes have >1 LOD and `25` have >1 material section.
- **Triangles:** `800,187` LOD0 total, `730,392` game; `698,959` LOD0 vertices reported across `168/170` meshes (the two missing are `SM_Toilet01`, `SM_FruitBowl01`; see limitations).
- **Heaviest game meshes:** `SM_Toilet01` 129,303 tris / 5 LOD / 1 sec, `SM_FruitBowl01` 55,620 tris / 5 LOD / 8 sec, `SM_Hourglass01` 44,230 tris / 1 LOD / 6 sec, `SM_OvalMirrorFrame01` 35,257 tris / 1 LOD / 2 sec, `Bone_14` 34,416 tris / 1 LOD / 1 sec, `SM_Shelf01` 31,054 tris / 1 LOD / 2 sec, `SM_GothicKnight01` 28,578 tris / 1 LOD / 5 sec, `SM_Candle7` 26,354 tris / 1 LOD / 1 sec, `SM_Candle2` 19,378 tris / 1 LOD / 1 sec.
- **Placement:** `293` `StaticMeshActor` and `393` `StaticMeshComponent` exports; sandbox sublevels alone hold 293 actors / 357 components.

### 8.2 Lighting

| Light class | Actors | Components |
| --- | --- | --- |
| `SpotLight` | 55 | 57 |
| `PointLight` | 9 | 13 |
| `DirectionalLight` | 5 | 5 |
| `SkyLight` | 4 | 4 |
| `RectLight` | 3 | 3 |
| **Total** | **76** | **82** |

- `Mobility` is serialized explicitly on `19` components (all `Movable`); `IntensityUnits` is explicit on `62` components (all `Candelas`); `bUseInverseSquaredFalloff` appears on `5`.
- `CastShadows` is serialized on `12` components and is **explicitly `False` on 12**; the rest omit the property (engine default stationary/dynamic). No `SkyAtmosphere`, `ExponentialHeightFog`, `VolumetricCloud`, `ReflectionCapture` or `LightmassImportanceVolume` exports exist.
- Five light sublevels carry `BP_StylizedRenderingSystem_C`: `LV_Sandbox_MainGame_Light_Event000.umap`, `LV_Sandbox_MainGame_Light_MainGame.umap`, `LV_Sandbox_MainGame_Light_MainGame_Backup.umap`, `LV_Sandbox_MainGame_Light_Search.umap`, `LV_Sandbox_MainGame_Light_Search_Backup.umap`. `BP_SRS_Fog_C` appears in `4` fog sublevels. SRS fog is a **post-process material**, not a volumetric/fog actor.
- Property presence: `Intensity` 70, `LightColor` 71, `OuterConeAngle` 52, `InnerConeAngle` 19, `AttenuationRadius` 14, `BarnDoorAngle` 3, `BarnDoorLength` 2, `ShadowResolutionScale` 3, `SoftSourceRadius` 4, `SourceHeight` etc. (full list in `facts.lights.property_presence`).

### 8.3 Post-processing

- `9` `PostProcessVolume` + `13` `PostProcessComponent`; `13` carry a `Settings` block and `6` volumes are unbound (`bUnbound=True`).
- **Overridden keys** (count of `bOverride_*=True` across all settings blocks): `AutoExposureBias` 8, `AutoExposureMaxBrightness` 8, `AutoExposureMethod` 8, `AutoExposureMinBrightness` 8, `BloomIntensity` 6, `BloomMethod` 6, `ColorContrast` 1, `ColorGainShadows` 1, `DynamicGlobalIlluminationMethod` 6, `FilmShoulder` 6, `LensFlareIntensity` 6, `LocalExposureHighlightContrastScale` 6, `LocalExposureMethod` 6, `VignetteIntensity` 1, `WhiteTemp` 3.
- **Representative values** in settings blocks: `FilmSlope` 1.0, `FilmToe` 0.65, `FilmWhiteClip` 0.01, `BloomIntensity` 0.2, `FilmGrainIntensity` 0.1, `BlueCorrection` 0.2, `LensFlareIntensity` 0.0, `VignetteIntensity` 0.8/0.5, `WhiteTemp` 5000, `AmbientCubemapIntensity` 0.5, `LocalExposureShadowContrastScale` 0.4, `AutoExposure min/max` 5.0/1.0/0.0.
- **Weighted blendables referenced by volumes:** `DA_PPDark_MainGame` x2, `DA_PPDark_SearchLose` x1, `MI_PP_SRSOutline` x2, `MI_PP_SRSOutline_Search` x3, `PP_FrostScreenFX` x3, `LV_Sandbox_MainGame_Fog_Event000.9` x1, `LV_Sandbox_MainGame_Fog_MainGame.9` x1, `LV_Sandbox_MainGame_Fog_Seach_Lose.11` x1, `LV_Sandbox_MainGame_Fog_Seach_Win.9` x1, `PP_GradientBG_Blue` x1, `PP_Outline` x6.
- `45` `MD_PostProcess` materials exist (45 of 163); the full material inventory is in `features.json -> facts.material_inventory`. `DA_PPDark_MainGame` and `DA_PPDark_SearchLose` are `BCS_PostProcessDarkBlendable` assets pointing at `M_PostProcess_Drunk` with `NoiseAdd=0.165` and `DarkAdd=0.5`.

### 8.4 UI, text and camera

- **UI:** `101` `WidgetBlueprintGeneratedClass`, `101` `WidgetTree`, `167` `Image`, `145` `TextBlock`, `54` `CanvasPanel` / `192` `CanvasPanelSlot`, `115` `Overlay` / `256` `OverlaySlot`, `159` `HorizontalBoxSlot` / `158` `VerticalBoxSlot`, `16` `Button`, `17` `ScaleBox`, `14` `WidgetSwitcher`, `77` `WidgetAnimation`, `83` 2D transform tracks, `100` float tracks.
- **Text:** `35` `Font`, `32` `FontFace`, `32` `.ufont` + `15` `.ttf` files on the VFS. UI textures: `63` `TEXTUREGROUP_UI` textures, `94` under `Bacchus/Art/UI/`; `519` `TEXTUREGROUP_Pixels2D` (sprite sheets). `789` `Engine/Content/Slate` paths are mounted and `Slate` is staged as UFS, so the port cannot rely on engine Slate resources and needs its own font atlas/text layout (UI layer task) feeding `drawQuad`.
- **3D widgets:** `5` `WidgetComponent` exports (`2` placed in the gameplay map).
- **Camera / sequencing:** `7` `CameraComponent`, `1` `CineCameraActor`, `11` `CameraRigAsset`, `2` `CameraShakeAsset`, `79` `MovieScene`, `2` `LevelSequence`, `5` 3D transform tracks, `7` camera-shake sections. Script commands: `SetCameraOffset` 65, `SetCameraFOV` 6, `CameraShake` 8. The renderer only needs per-frame world + UI matrices/viewport; rigs and sequences are gameplay work.

### 8.5 Niagara VFX

- **Systems (6):** `NS_BoardLiquidBubbles.uasset`, `NS_Glass.uasset`, `NS_Firefly_Fam.uasset`, `NS_AnimeAura_Noise_Hard_Blue.uasset`, `NS_CardBurnFX.uasset`, `NS_AuraStandalone.uasset`.
- `10` emitters, `49` scripts by usage: `ParticleGPUComputeScript` 6, `ParticleSimulationStageScript` 11, `ParticleSpawnScriptInterpolated` 10, `ParticleUpdateScript` 10, `SystemSpawnScript` 6, `SystemUpdateScript` 6; `6` `NiagaraComponent` exports (`2` placed in sandbox maps), `6` `NiagaraSpriteRendererProperties`, `11` `NiagaraSimulationStageGeneric`.
- **Data interfaces:** `ActorComponent` 4, `ArrayFloat4` 5, `Camera` 2, `Curve` 12, `EmitterProperties` 2, `Grid2DCollection` 3, `ParticleRead` 3, `RenderTarget2D` 2, `SkeletalMesh` 1, `StaticMesh` 1, `VectorField` 1 (includes `RenderTarget2D` x2, `Grid2DCollection` x3, `Curve` x12).
- **Blocker:** cooked `NiagaraScript` exports hold VM bytecode in `CachedScriptVM.ByteCode.Data` plus VM IDs; they cannot run on PS4 and are not practically translatable. Plan: re-author equivalent effects in a clean-room CPU sprite particle system (RB-26) driven by captured parameter checklists; sprite-sheet flipbook VFX already ride on R-03.

## 9. Excluded / not-required features

These were checked and deliberately kept out of the backlog; evidence is also in `features.json -> excluded`.

| Feature | Status | Evidence fields | Reason / note |
| --- | --- | --- | --- |
| Nanite virtualized geometry | disabled | `config.renderer_settings` | StaticMesh RenderData still carries NaniteResources and 11 materials set bUsedWithNanite, but the project disables Nanite; standard LOD meshes are the render path (22 meshes have 3-6 LODs). |
| Lumen GI / reflections | disabled | `config.renderer_settings`; `class_probe.ReflectionCapture` | No baked GI or reflection probes in content; lighting is dynamic stylized shading. |
| Ray tracing | disabled | `config.renderer_settings` | 8 materials carry bCastRayTracedShadows usage flag but ray tracing is disabled by config. |
| Virtual Shadow Maps | disabled | `config.renderer_settings` | Shadow maps, if added at all, are classic single-pass maps (RB-19, P2). |
| Static lighting / lightmaps | disabled | `config.renderer_settings`; `class_probe.LightmassImportanceVolume` | 22 materials set bUsedWithStaticLighting, but static lighting is off; no Lightmass exports. |
| Skin cache shaders / skeletal mesh rendering | disabled / absent | `config.renderer_settings`; `class_probe.SkeletalMesh`; `class_probe.Skeleton`; `class_probe.AnimSequence`; `class_probe.AnimMontage`; `class_probe.SkeletalMeshComponent` | No SkeletalMesh, Skeleton, AnimSequence or AnimMontage exports are mounted; only 2 SkeletalMeshComponent exports exist (not used by placed maps). |
| Motion blur | disabled | `config.renderer_settings` | Not part of the post chain. |
| Deferred decals and light functions | disabled / unused | `class_probe.DecalActor`; `class_probe.DecalComponent`; `materials.by_domain` | No DecalActor/DecalComponent exports; only engine default DeferredDecal/LightFunction materials exist (DefaultDeferredDecalMaterial, DefaultLightFunctionMaterial, PreviewShadowIndicatorMaterial). |
| Virtual texture streaming | unused by game content | `textures.virtual_texture_streaming` | Only 6 engine placeholder textures set VirtualTextureStreaming=True; no game textures use virtual textures. |
| Editor/debug engine materials and meshes | excluded from port scope | `materials.by_origin`; `meshes.engine` | Engine editor/landscape/VREditor/TransformGizmo materials and meshes are cooked engine defaults not placed in game maps; exclude from asset conversion. |

## 10. Mapping to the clean-room renderer and PS4 backends

### 10.1 Current dg_render state vs required

Existing design docs: [`docs/architecture/renderer.md`](../architecture/renderer.md) (d04 neutral API and host backends) and [`docs/ps4/renderer_plan.md`](../ps4/renderer_plan.md) (c06 backend plan; RADV Vulkan via ps4-kit is the primary PS4 path, direct GNM via OpenGNM + PSBC is the fallback).

| Capability | Current `src/render/renderer.h` + backends | `src/render/ps4/renderer.h` enum | Gap -> backlog |
| --- | --- | --- | --- |
| 2D quads/triangles, alpha blend | `drawTriangles` / `drawTriangle` / `drawQuad` / `drawRect`; `BlendMode::None/Alpha`; `FilterMode::Nearest/Linear`; `WrapMode::Clamp/Repeat`; `TextureFormat::RGBA8/RGB8`; software golden path | - | Masked/Additive states, scissor/clip, sprite batch + flipbook helper -> RB-03, RB-06, RB-07 |
| 3D depth + mesh pipeline | absent (32-byte 2D `Vertex`; no depth buffer, no 3D projection) | `D24S8` already in `Format` | Depth target, camera/UBO, mesh buffers, LOD/sections -> RB-01, RB-11, RB-12, RB-27 |
| Compressed textures + mips + sRGB + arrays | RGBA8/RGB8 CPU upload only; no samplers/mips/views/arrays | RGBA8/BGRA8 (UNORM+SRGB), BC1, BC3, BC7, RGBA16Float, D24S8; missing BC5, G8, BC6H | Format/upload extension, samplers/sRGB views, 2D-array sampling, streaming budget -> RB-05, RB-08, RB-09, RB-10 |
| Material/shader system | no shader language, pipeline objects or parameters; one texture per draw | shader pipeline is GLSL450 -> SPIR-V -> PSBC `.sb` (c06 section 5) | Material data model, shader library, permutation/binding manifest, cleaner sprite/UI & mesh shaders -> RB-13, RB-14, RB-15, RB-16 |
| Forward lighting | none | - | Light UBO + DefaultLit/unlit shaders; optional shadow pass -> RB-15, RB-18, RB-19 |
| Render targets / passes / post | single 8-bit frame target, no offscreen passes | RGBA16Float exists in `Format` | Pass ordering, HDR target + tonemap/bloom/grade, PP material interface, FXAA, targets, custom-depth stencil, colour goldens -> RB-02, RB-20, RB-21, RB-22, RB-23, RB-24, RB-29 |
| Dynamic textures (font atlas / video) | `updateTexture` full replace exists; no streaming ring | - | Per-frame staging ring + media texture surface -> RB-04, RB-25 |
| Particles / VFX | only static 2D draws; no particle system | - | CPU sprite particle system + additive pipeline -> RB-26 |
| World-space 3D widgets | no render targets; no 3D quads | - | Offscreen UI target + pass-through quad -> RB-23, RB-28 |
| Colour pipeline | pass-through 8-bit RGBA8/RGB8; no sRGB decode/encode | c06 6.3 open caveat: M1 R8G8B8A8_SRGB target vs A8B8G8R8 scanout | sRGB views + linear HDR workspace + golden tests + PS4 A/B validation -> RB-09, RB-29, RB-30 |

### 10.2 c06 milestone mapping

| Milestone (`docs/ps4/renderer_plan.md`) | Content | Backlog items landing here |
| --- | --- | --- |
| M1 | GNM clear + static triangle bring-up (first PS4 frame) | none (c06 scope) |
| M2 | GNM textured triangle + UI quad, sampler/blend control | `RB-14` (sprite/UI shader pair), `RB-30` (PS4 scanout/sRGB A/B) |
| M3 | RADV Vulkan backend on ps4-kit | none (c06 scope; required by RB-01/05/08/09/11/20/23 acceptance) |
| M4 | Renderer foundations: depth, pass graph, mesh buffers, BC1/3/7, mips/samplers, sRGB/linear | 20 items: `RB-01`, `RB-02`, `RB-03`, `RB-04`, `RB-05`, `RB-06`, `RB-07`, `RB-08`, `RB-09`, `RB-10`, `RB-11`, `RB-13`, `RB-15`, `RB-16`, `RB-17`, `RB-18`, `RB-20`, `RB-23`, `RB-27`, `RB-29` |
| M5 | Engine integration, profiling, PS4 optimization | 8 items: `RB-12`, `RB-19`, `RB-21`, `RB-22`, `RB-24`, `RB-25`, `RB-26`, `RB-28` |

### 10.3 Backlog summary (30 items)

| ID | Priority | Milestone | Area | Title | Features |
| --- | --- | --- | --- | --- | --- |
| RB-01 | P0 | M4 | `renderer/api` | Depth-stencil target + 3D camera pipeline | R-01, R-05, R-13 |
| RB-02 | P0 | M4 | `renderer/core` | Render-pass and layer ordering | R-01, R-09 |
| RB-03 | P0 | M4 | `renderer/api` | Scissor/clip rects + UI pipeline state batching | R-02 |
| RB-04 | P0 | M4 | `renderer/api` | Dynamic texture update path (font atlas, video frames) | R-02, R-11 |
| RB-05 | P0 | M4 | `renderer/formats` | Texture format extension: BC5/G8 (+BC6H), arrays/cubes/volumes | R-04 |
| RB-06 | P0 | M4 | `renderer/api` | Masked/alpha-test + additive blend pipeline states | R-03, R-07, R-12 |
| RB-07 | P0 | M4 | `renderer/api` | Sprite vertex format, UV atlas rects and flipbook draw API | R-03 |
| RB-08 | P0 | M4 | `renderer/shaders` | Texture array sampled binding + slice select | R-03, R-04 |
| RB-09 | P0 | M4 | `renderer/api` | Mip/sampler state objects + sRGB texture views | R-04, R-15 |
| RB-10 | P0 | M4 | `renderer/core` | Async texture upload + streaming memory budget | R-04 |
| RB-11 | P0 | M4 | `renderer/api` | Mesh vertex/index buffer resources + vertex layouts | R-05 |
| RB-12 | P0 | M5 | `renderer/integration` | LOD selection + multi-section draw submission | R-05 |
| RB-13 | P0 | M4 | `renderer/materials` | Material instance/parameter data model + shader permutation table | R-06 |
| RB-14 | P0 | M2 | `renderer/shaders` | Clean-room sprite/UI shader pair (masked, translucent, sRGB) | R-06 |
| RB-15 | P0 | M4 | `renderer/shaders` | 3D stylized lit/unlit mesh shader set | R-06, R-08 |
| RB-16 | P0 | M4 | `renderer/core` | Shader permutation build + reflection-driven binding manifest | R-06 |
| RB-17 | P0 | M4 | `renderer/api` | Depth/stencil/cull state + translucency sort keys | R-07 |
| RB-18 | P0 | M4 | `renderer/api` | Forward light UBO/constant layout | R-08 |
| RB-19 | P2 | M5 | `renderer/core` | Optional shadow-map pass | R-08 |
| RB-20 | P1 | M4 | `renderer/post` | HDR RGBA16F target + tonemap/bloom/grade/vignette pass graph | R-09 |
| RB-21 | P1 | M5 | `renderer/post` | Post-process material pass interface | R-09, R-10 |
| RB-22 | P1 | M5 | `renderer/post` | FXAA/AA resolve pass | R-09 |
| RB-23 | P1 | M4 | `renderer/api` | Render-target resource + pass/framebuffer abstraction | R-10, R-14 |
| RB-24 | P1 | M5 | `renderer/post` | Custom depth/stencil pass + RemovePostProcess stencil mask | R-10 |
| RB-25 | P1 | M5 | `renderer/integration` | Media texture surface + chroma-key material path | R-11 |
| RB-26 | P2 | M5 | `renderer/integration` | CPU sprite particle system + VFX catalog parity | R-12 |
| RB-27 | P0 | M4 | `renderer/api` | Camera matrix/viewport uniform contract | R-13 |
| RB-28 | P2 | M5 | `renderer/integration` | World-space UI pass-through | R-14 |
| RB-29 | P0 | M4 | `renderer/tests` | Colour-space golden tests (sRGB decode, linear HDR, encode) | R-02, R-15 |
| RB-30 | P0 | M2 | `ps4/hardware` | PS4 scanout/sRGB format A/B validation | R-15 |

Priorities are derived from the best (lowest) tier of linked features; `RB-19` is deliberately overridden to P2 because classic shadow maps are optional polish even though lighting is P0.

### 10.4 Backlog details and acceptance criteria

#### P0 items

- **RB-01 - Depth-stencil target + 3D camera pipeline** (`M4`, `renderer/api`, features R-01, R-05, R-13): Add a depth-stencil attachment and a 3D view-projection path to the neutral renderer so 3D meshes, world-space sprites and the 2D/UI layer can share one frame. *Acceptance:* depth test/write flags in PipelineDesc; D24S8 target on software and RADV; GNM depth target behind DG_PS4_GNM; mesh test draws depth-correct overlapping triangles in the software golden test.
- **RB-02 - Render-pass and layer ordering** (`M4`, `renderer/core`, features R-01, R-09): Introduce an explicit pass/order model: 3D opaque -> 3D translucent -> flipbook/sprite 2D layer -> post-process chain -> UI, with per-object sort keys for translucent and sprite layers. *Acceptance:* ordered render graph executes passes in documented order; translucent sprite/mesh sorting test in host tests.
- **RB-03 - Scissor/clip rects + UI pipeline state batching** (`M4`, `renderer/api`, features R-02): Add scissor/clip rectangles to PipelineDesc/draw state and batch UI quads by texture/pipeline; UMG panels require clipping and many Image/TextBlock quads per frame. *Acceptance:* scissor rect clipped in software golden; UI batching keeps one pipeline per texture/blend state in capture.
- **RB-04 - Dynamic texture update path (font atlas, video frames)** (`M4`, `renderer/api`, features R-02, R-11): Add an efficient updateTexture path (staging ring / persistent buffer) for per-frame RGBA uploads used by font atlas glyph pages and decoded video frames. *Acceptance:* updateTexture works for both software and RADV staging path; per-frame upload throughput measured on host.
- **RB-05 - Texture format extension: BC5/G8 (+BC6H), arrays/cubes/volumes** (`M4`, `renderer/formats`, features R-04): Extend the format enum and upload paths for PF_BC5 normal maps (78 textures), PF_G8 masks (12), optional PF_BC6H (1 engine LUT), and add 2D-array/cube/volume resource kinds. *Acceptance:* format mapping table extended in docs/ps4/renderer_plan.md; software test decodes BC5/G8 fixtures; RADV pipeline compiles with VK_FORMAT_BC5_UNORM_BLOCK.
- **RB-06 - Masked/alpha-test + additive blend pipeline states** (`M4`, `renderer/api`, features R-03, R-07, R-12): Extend BlendMode/pipeline state with Masked (opacity mask clip + discard), Additive, and any masked two-sided sprite variants; 352 sprites use MI_SpriteMaterialMask and 16 materials are Masked, 7 Additive. *Acceptance:* software golden covers alpha-test and additive; RADV/GNM state tables map each blend mode.
- **RB-07 - Sprite vertex format, UV atlas rects and flipbook draw API** (`M4`, `renderer/api`, features R-03): Add a compact sprite/quad batch path carrying per-vertex UV sub-rect and tint, and a flipbook helper that advances frames/slices from cook-time metadata (BakedRenderData / FrameToSlice). *Acceptance:* flipbook test plays a 24 fps 24-frame flipbook from dumped PaperFlipbook/PaperSprite metadata; one draw call per texture atlas batch.
- **RB-08 - Texture array sampled binding + slice select** (`M4`, `renderer/shaders`, features R-03, R-04): Support Texture2DArray resources and a slice/array index in the sprite/character shader for BaseM_T2DArrayAnimation* and the 5 BCS_TextureArrayFrameMap assets. *Acceptance:* RADV sampled 2D array (VkImageViewType 2D_ARRAY) upload + shader `sampler2DArray`; GNM array texture plan documented for M4 parity.
- **RB-09 - Mip/sampler state objects + sRGB texture views** (`M4`, `renderer/api`, features R-04, R-15): Add sampler objects (filter, wrap, mip bias/LOD) and explicit sRGB view creation for colour textures; 212 textures override Filter, 43/42 override AddressX/Y, 139 set SRGB explicitly. *Acceptance:* sRGB decode verified in software golden; Vulkan sRGB VkImageView + VkSampler created from TextureDesc.
- **RB-10 - Async texture upload + streaming memory budget** (`M4`, `renderer/core`, features R-04): Add deferred/async uploads and an on-demand texture residency policy; estimated cooked Texture2D payload is ~981.8 MiB and 623 textures set NeverStream=True, so the PS4 port needs an explicit budget and residency manifest. *Acceptance:* budget report per level from cook-time JSON; no upload stall longer than one 16.6 ms frame on host benchmark.
- **RB-11 - Mesh vertex/index buffer resources + vertex layouts** (`M4`, `renderer/api`, features R-05): Add persistent vertex/index buffers and a mesh vertex layout (position, normal, tangent, UV, colour) to the neutral backend; current Vertex is a 2D pos+uv+rgba struct. *Acceptance:* software rasterizer draws indexed static mesh with depth; RADV vertex input state compiled for the layout.
- **RB-12 - LOD selection + multi-section draw submission** (`M5`, `renderer/integration`, features R-05): Select a mesh LOD per view (22 meshes ship 3-6 LODs) and submit one draw per material section (25 meshes have 2-8 sections; total LOD0 is 800,187 triangles / 698,959 vertices). *Acceptance:* test scene draws the 10 heaviest game meshes at LOD0 within frame budget; LOD screen-size thresholds honored in integration layer.
- **RB-13 - Material instance/parameter data model + shader permutation table** (`M4`, `renderer/materials`, features R-06): Define a cooked material manifest (parent shader family, blend/depth/two-sided state, MIC parameter overrides, texture slots, MPC links) and derive the shader permutation set from it. *Acceptance:* manifest generated by e09 follow-up tooling for all 163 materials + 175 MICs + 3 MPCs; permutation count and required shader list documented.
- **RB-14 - Clean-room sprite/UI shader pair (masked, translucent, sRGB)** (`M2`, `renderer/shaders`, features R-06): Add sprite and UI GLSL 450 shaders (texture x tint, alpha blend, opacity-mask clip variant, sRGB decode) compiled to SPIR-V and PSBC .sb for the GNM M2 milestone. *Acceptance:* GLSL compiles with glslang -V and PSBC when provisioned; software golden matches direct blend formula.
- **RB-15 - 3D stylized lit/unlit mesh shader set** (`M4`, `renderer/shaders`, features R-06, R-08): Author clean-room mesh shaders for the material families evidenced by cooked metadata: unlit/masked world props, DefaultLit stylized surface (normal map, vertex colour, SRS gradient LUT approximation, directional/point/spot lights). *Acceptance:* shader variants for unlit, masked, default-lit and translucent; visual comparison checklist against reference captures.
- **RB-16 - Shader permutation build + reflection-driven binding manifest** (`M4`, `renderer/core`, features R-06): Extend scripts/compile_shaders.py / build tooling so shader permutations compile deterministically to SPIR-V and PSBC .sb with a JSON manifest of uniform/texture bindings (no ad-hoc offsets). *Acceptance:* manifest lists all pipelines and bindings; CI verifies SPIR-V magic/version and optional --require-psbc.
- **RB-17 - Depth/stencil/cull state + translucency sort keys** (`M4`, `renderer/api`, features R-07): Expose depth test/write, cull/two-sided, opacity clip and custom-depth-write state per pipeline; add sort keys for translucent meshes and 2D sprites. *Acceptance:* state validation matrix in host tests; sort-key ordering unit test.
- **RB-18 - Forward light UBO/constant layout** (`M4`, `renderer/api`, features R-08): Define a fixed-size per-frame light block for directional/point/spot/rect lights plus skylight ambient (76 light actors / 82 components in content; lights are Movable; static lighting and Lumen are disabled). *Acceptance:* light block shared by software and RADV shaders; spot cone/attenuation math covered by a unit test.
- **RB-27 - Camera matrix/viewport uniform contract** (`M4`, `renderer/api`, features R-13): Define per-frame camera uniforms (view-projection, ortho UI matrix, viewport/scissor) and allow 2D UI and 3D world cameras in the same frame; camera rigs/sequences stay in gameplay code. *Acceptance:* two-camera frame test (perspective world + ortho UI); uniform layout shared with GNM user-data CB.
- **RB-29 - Colour-space golden tests (sRGB decode, linear HDR, encode)** (`M4`, `renderer/tests`, features R-02, R-15): Pin the colour contract with golden tests: sRGB texture decode, linear-light blending and post output encode, plus documented pass-through mode for legacy 2D golden images. *Acceptance:* software golden hash updated with documented sRGB policy; test vectors for texture/UI/target combinations.
- **RB-30 - PS4 scanout/sRGB format A/B validation** (`M2`, `ps4/hardware`, features R-15): On hardware resolve c06 section 6.3: compare GNM_FMT_R8G8B8A8_SRGB vs UNORM render targets with A8B8G8R8 scanout against the documented golden, and confirm BC7/BC5 tiling layout on GNM. *Acceptance:* photo/readback comparison recorded on PS4; format decision recorded in docs/ps4/renderer_plan.md.

#### P1 items

- **RB-20 - HDR RGBA16F target + tonemap/bloom/grade/vignette pass graph** (`M4`, `renderer/post`, features R-09): Add linear HDR offscreen rendering and the fixed post chain evidenced by PostProcessVolume settings: exposure, filmic tonemap (Slope/Toe/Shoulder), bloom, colour grading (saturation/contrast/gamma/gain/offset, shadows/midtones, white balance/temp), vignette and grain. *Acceptance:* software golden: HDR triangle -> tonemap -> sRGB8; RADV renders the same pass graph into a linear intermediate.
- **RB-21 - Post-process material pass interface** (`M5`, `renderer/post`, features R-09, R-10): Allow post-process materials (MD_PostProcess) to run as fullscreen passes with scene colour/linear depth/custom depth/stencil inputs, honoring BlendableLocation/Location order and BlendablePriority and blendable weights from volumes. *Acceptance:* pass ordering reproduces LevelLook(5) -> outlines(101) -> fog(126) -> DoF(1000) chain; no-op when no blendables are bound.
- **RB-22 - FXAA/AA resolve pass** (`M5`, `renderer/post`, features R-09): Implement the FXAA (r.AntiAliasingMethod=1) resolve before final sRGB encode; motion blur is disabled (r.DefaultFeature.MotionBlur=False). *Acceptance:* FXAA toggle exposed in renderer config; hash/pixel-diff check on synthetic edge scene.
- **RB-23 - Render-target resource + pass/framebuffer abstraction** (`M4`, `renderer/api`, features R-10, R-14): Add offscreen render targets (RGBA8/RGBA16F/D24S8), framebuffer/render-pass objects and sampling of a render target as a texture; needed by HDR post, 3D widgets and optional VFX render targets. *Acceptance:* createRenderTarget + bind/sample tested on software and RADV; GNM resource path documented for M4+.
- **RB-24 - Custom depth/stencil pass + RemovePostProcess stencil mask** (`M5`, `renderer/post`, features R-10): Add a custom-depth/stencil pre-pass (r.CustomDepth=3) and use its stencil mask to exclude *_RemovePostProcess sprite/T2DArray/widget materials from the world post-process blendables; SRS outlines also consume depth. *Acceptance:* masked objects bypass selected blendables in a test scene; stencil layout documented.
- **RB-25 - Media texture surface + chroma-key material path** (`M5`, `renderer/integration`, features R-11): Wire decoded video frames (85 mp4 sources, 8 MediaTextures) into a per-frame RGBA texture surface sampled by UI/quads, including MD_UI masked chroma-key materials (green ClearColor is used on RunSkill video). *Acceptance:* boot/comic/runskill video frames draw through the same media-texture API; coordinate work with the video decode task.

#### P2 items

- **RB-19 - Optional shadow-map pass** (`M5`, `renderer/core`, features R-08): If stylized shadows are kept, add a single directional/spot shadow-map pass feeding the lighting shader; 12 light components explicitly disable CastShadows and virtual shadow maps are off. *Acceptance:* shadow pass behind a quality flag; no shadow work when disabled.
- **RB-26 - CPU sprite particle system + VFX catalog parity** (`M5`, `renderer/integration`, features R-12): Build a clean-room CPU sprite particle system (billboards, sub-UV animation, curves, additive/alpha blend) to visually replace the 6 Niagara systems whose cooked VM bytecode is not portable; keep flipbook VFX on R-03. *Acceptance:* parameter checklist per Niagara system (spawn rate, lifetime, velocity, colour, subimage); VFX side-by-side review against reference captures.
- **RB-28 - World-space UI pass-through** (`M5`, `renderer/integration`, features R-14): Render a UMG/widget layer into an offscreen RGBA8 target and map it onto a 3D quad with the Widget3DPassThrough-style translucent shader (5 WidgetComponents, 2 on the gameplay map). *Acceptance:* world-space widget test renders text/image into a 3D quad; depends on RB-23.

### 10.5 Suggested implementation order for the first playable frame

1. **Decode + upload path (M4):** `RB-05`, `RB-08`, `RB-09`, `RB-10`, `RB-03`, `RB-06`, `RB-07` - get real BC7/BC5/BC3/BC1/UI textures, sprites, arrays and UI quads drawing correctly in software + RADV goldens.
2. **3D foundation (M4):** `RB-01`, `RB-11`, `RB-17`, `RB-27`, `RB-02`, `RB-12` - depth buffer, camera UBO, mesh buffers, pass ordering, LOD/section submission for the `89` game meshes.
3. **Materials + lighting (M4):** `RB-13`, `RB-14`, `RB-15`, `RB-16`, `RB-18` - material manifest, permutation set, sprite/UI + DefaultLit/unlit mesh shaders, forward light UBO.
4. **Pinned colour contract (M2/M4):** `RB-29`, `RB-30` - sRGB decode/encode goldens and PS4 scanout A/B before locking shader outputs.
5. **Gameplay presentation (M5):** `RB-20`, `RB-23`, `RB-21`, `RB-24`, `RB-22`, `RB-25`, `RB-04` - HDR post chain, render targets, PP blendables, custom depth/stencil, FXAA, media textures.
6. **Polish (M5, P2):** `RB-26`, `RB-28`, `RB-19` - clean-room VFX, world-space UI, optional shadow maps.

## 11. Limitations, blockers and next steps

1. Cooked UE 5.8 Material exports expose Properties and CachedExpressionData references (parent/usage flags/default textures) but no material expression graph; clean-room shader behaviour for each family is inferred from names, domain, blend mode, shading model and usage flags and remains a hypothesis until compared against reference captures.
2. Niagara systems ship cooked VM bytecode (CachedScriptVM.ByteCode.Data) plus VM IDs; the 6 systems cannot execute on PS4 and must be re-authored visually from renderer properties, curves and reference captures.
3. Texture memory estimate sums cooked mip dimensions x format block size for 1,101 of 1,107 Texture2D exports (6 zero-mip virtual-texture placeholders skipped); it excludes Texture2DArray/Cube/Volume/MediaTexture surfaces and allocator/tiling padding and is not a measured GPU allocation.
4. An earlier dump run failed 1 of 4,201 packages with KeyNotFoundException on a UI PSD layout path containing '??'; after rebuilding the probe and writing allpaths.txt explicitly as UTF-8 without BOM, the committed pipeline loads all 4,201 packages / 18,404 exports, matching the a07 census.
5. PositionVertexBuffer.NumVertices did not serialize for 2 of 170 StaticMesh LOD0s (SM_Toilet01, SM_FruitBowl01) in the JSON dump; lod0_verts_reported sums the 168 LOD0s that serialized. Triangle counts are complete from section metadata.
6. The SRGB property is serialized only when false (139 textures); 968 textures omit it and are treated as SRGB=true per the UTexture default. Treat as a hypothesis to confirm during asset conversion.
7. Blueprint/UMG/BCS widget logic and the SRS rendering blueprint are not decompiled here; runtime sequencing, widget animation playback and camera-rig behaviour belong to the gameplay/UI tasks and only static asset counts are evidenced.
8. The build ships only DX11 SM5 shader archives (PCD3D_SM5); they are used as evidence of shader presence and were not copied or reused. Clean-room GLSL -> SPIR-V -> PSBC shaders must be authored for PS4.
9. No PS4 hardware was exercised; PS4 mappings reference docs/ps4/renderer_plan.md milestones (M1-M5) and remain unverified on console.
10. Texture arrays (BCS_TextureArrayFrameMap) are counted by FrameToSlice length; exact slice dimensions and runtime frame timing are not decoded here.

### Concrete next steps after e09

1. **Material manifest follow-up (owner: materials/renderer):** generate a per-material JSON manifest from `facts.material_inventory` + `material_instance_parents` with the clean-room shader family, parameter set, render state and required default textures for all `163` materials / `175` MICs; use it to drive RB-13/RB-16.
2. **Reference captures (owner: whoever has a Windows GPU):** capture Boot, main menu and a representative Sandbox frame to turn the shader/PP hypotheses into pixel-comparison targets (especially Substrate translucency, `M_SRS_BASE` cel shading, `M_PP_LevelLook`, `M_SRS_Outline*`, `M_PostProcess_Drunk`, fog).
3. **Asset conversion contract:** confirm default `SRGB=true` on the `968` textures that omit the flag, decide the BC5/G8/BC6H handling, and produce a per-level residency list under the `~982 MiB` budget (RB-10).
4. **PS4 hardware validation:** run RB-30 (scanout/sRGB) and BC7/BC5 tiling checks on a console/Linux runner as soon as M2 lands; no PS4 claims can be confirmed from this Windows host.
5. **VFX parameter pass (owner: VFX/gameplay):** extract a visual parameter checklist for the `6` Niagara systems and re-author them in the clean-room particle system (RB-26).

## 12. Reproduce and verify

Prerequisites: `C:\dgps4-cache\original` populated by `python bin\ps4-fetch.py ensure`; .NET SDK 10+ and Python 3.12 on PATH. Raw outputs and probe build stay under `C:\dgps4-cache\tools\render_pipeline`.

```powershell
# 1. build the probe (CUE4Parse 1.2.2.202612 NuGet, net10.0)
pwsh tools/rendering/build_probe.ps1
# -> probe: C:\dgps4-cache\tools\render_pipeline\probe\bin\Release\net10.0\ProbeE09.dll (17408 bytes, sha256 0d36904df7a5a9810809de795bcd0a9dbcd6900a8e134a6eaafe5e4098a2b5b2)

# 2. full pipeline: usmap (if missing) -> list -> dumpall -> extract -> collect -> aggregate -> verify
pwsh tools/rendering/run_dump.ps1 -ProbeDll C:\dgps4-cache\tools\render_pipeline\probe\bin\Release\net10.0\ProbeE09.dll
```

Observed on the final run (2026-12-29, this Windows host):

```text
mappings loaded: 11593 types
after mount: files=9998 vfs=2 newMounts=2 unloaded=1
mounted files: 9998, mounted vfs: 2, required keys: 0
wrote 9998 paths to C:\dgps4-cache\tools\render_pipeline\filelist.txt
packages: 4201
dumpall ok=4201 err=0 in 7.3s -> C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl
extracted 70 .ini files to C:\dgps4-cache\tools\render_pipeline\extract
extracted 1 .uproject files to C:\dgps4-cache\tools\render_pipeline\extract
extracted 2 .bin files to C:\dgps4-cache\tools\render_pipeline\shaderfiles
extracted 2 .ushaderbytecode files to C:\dgps4-cache\tools\render_pipeline\shaderfiles
extracted 2 .stinfo files to C:\dgps4-cache\tools\render_pipeline\shaderfiles
wrote analysis/rendering/render_sources.json: 17224 bytes, 5 shader files, 1 other extracted, 5 pak files
wrote analysis/rendering/features.json: 252353 bytes, features=15 (P0=10 P1=3 P2=2 P3=0), backlog=30, excluded=10
checks passed: 1045
ALL CHECKS PASSED
summary: features=15 (P0=10 P1=3 P2=2) backlog=30 excluded=10 packages=4201/4201 ok, exports=18404, materials=163, textures=1107, meshes=170, maps=22
```

Notes for re-runs:

- `run_dump.ps1` writes `allpaths.txt` explicitly as UTF-8 without BOM. An earlier dump run failed 1 of 4,201 packages with `KeyNotFoundException` on a UI PSD layout path containing `??`; after rebuilding the probe and fixing list-path handling, all `4,201` packages load and counts match a07 exactly. The exact root cause of the earlier single-package failure was not isolated further.
- If `game.usmap` is deleted, `run_dump.ps1` regenerates it from `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (step skipped when the file already exists).
- The probe scripts do not need CUE4Parse source or a native build; only the NuGet package referenced by `probe/Probe.csproj`.
- Direct verifier invocation:
```powershell
python tools/rendering/verify_features.py --features analysis/rendering/features.json --sources analysis/rendering/render_sources.json --dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl --filelist C:\dgps4-cache\tools\render_pipeline\filelist.txt --asset-probe analysis/gameplay/asset_probe.json
```
