# Scene3D Inventory — Wave 5 real-port 3D content census

Generated from `analysis/models/scene3d_inventory.json` by `tools/rendering/build_scene3d_inventory_doc.py` (do not edit by hand; run the generator).

- Schema: `dgps4.scene3d_inventory.v1`
- Generator: `tools/rendering/build_scene3d_inventory.py` v1.0.0
- Authority: original Windows UE 5.8 shipping build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` + cooked `.uasset`/`.umap` under `C:\dgps4-cache\original`) via the ProbeE09 CUE4Parse render dump, the e05 model/flipbook/material conversion cache, and the p79 GNM material map. No clean-room guesses or placeholder assets are included.
- Every item in the JSON maps to a cooked package and, where converted, to the real derived payload path + sha256. Binary payloads live in the derived cache (`DGPS4_MODELS_CACHE`, default `C:/dgps4-cache/analysis/models`) and are never committed.

## 1. Overview

| Asset family | Count | Second metric | Count |
|---|---|---|---|
| Meshes (static mesh assets) | 89 | GLB converted | 89 |
| Materials (all classes) | 305 | converted parameter JSON (Material + MIC) | 263 |
|   Material | 104 | blend/shading/domain recorded | 104 |
|   MaterialInstanceConstant | 159 | parent chain + params recorded | 159 |
|   MaterialFunction | 42 | no cooked payload (not_applicable) | 0 |
| Flipbooks (PaperFlipbook) | 74 | animated WebP converted | 74 |
| Sprites (PaperSprite) | 527 | texture links resolved | 527 |
| Referenced textures (unique) | 245 | converted payload in texture inventory | 238 |
| Movies (original h264) | 85 | in video inventory | 85 |
| Fam animation data assets | 83 | comic movies | 73 |
|   flipbook-pair animation data assets | 10 | Fam trick cut-in entries | 9 |
| Chobi asset table entries | 9 | Fam mouth lipsync clips | 11 |
| Camera rigs | 11 | camera shakes | 2 |
| Level sequences | 2 | maps | 22 |
| Map actors | 514 | map components | 836 |
| Map lights | 80 | map camera components | 11 |
| Map post-process volumes | 9 | map MIDs | 44 |
| Skeletal meshes (game exports) | 0 | AnimSequence exports | 0 |


Converted payload bytes verified against the models cache: **390,283,138 (390.28 MB)** (GLB 251,159,712 (251.16 MB), WebP 138,630,354 (138.63 MB), material JSON 493,072 (493.1 KB)).

Explicit gaps/caveats recorded: **16** (blocker_external_hardware: 1, confirmed_finding: 3, confirmed_gap: 4, documented_caveat: 7, measured_divergence: 1). See section 12.

### Reproduction / validation

```powershell
python tools/rendering/build_scene3d_inventory.py --build --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>
python tools/rendering/build_scene3d_inventory.py --validate --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>
python tools/rendering/build_scene3d_inventory.py --check --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>
python tools/rendering/build_scene3d_inventory_doc.py --check
```

Derived inputs (not committed): the render dump comes from `tools/rendering/build_probe.ps1` + `tools/rendering/run_dump.ps1` (ProbeE09 / CUE4Parse); the models cache comes from `python tools/e05_models/run_e05_models.py --mode all`; the p79 map is `analysis/rendering/material_gnm_map.json` from p79 (agent-13), supplied to the builder via `--p79-map` or `DGPS4_P79_MAP`.

## 2. Skeletons and 3D animation — confirmed absent

**Conclusion:** The shipped game has no skeletal 3D character content: zero game SkeletalMesh/Skeleton/PhysicsAsset/AnimSequence/AnimMontage/AnimBlueprint/BlendSpace exports; all 89 static-mesh GLBs have skins=0, animations=0 and no JOINTS_0/WEIGHTS_0 attributes (no skin weights or bones). The two SkeletalMeshComponent exports have no SkeletalMesh assigned. Character/Fam/cut-in animation is 2D Paper2D (74 PaperFlipbook assets, 527 PaperSprite assets) and media (85 movies, 11 comic-movie data assets) driven by 83 BCS_FamAnimationDataAsset assets and PaperZDAnimationComponent/Chobi commands. 3D motion comes from camera rigs/shakes, LevelSequences (LS_GlassShuffle, LS_PukePlayer), curve assets, widget animations and map component transforms, not skeletal animation.

| Class | Game exports | Engine exports |
|---|---|---|
| SkeletalMesh | 0 | 0 |
| Skeleton | 0 | 0 |
| PhysicsAsset | 0 | 0 |
| SkeletalMeshLODSettings | 0 | 0 |
| AnimSequence | 0 | 0 |
| AnimMontage | 0 | 0 |
| AnimBlueprint | 0 | 0 |
| BlendSpace | 0 | 0 |
| SkeletalMeshComponent | 2 | 0 |
| PaperFlipbook | 74 | 0 |
| PaperFlipbookComponent | 55 | 0 |
| PaperFlipbookActor | 11 | 0 |
| PaperSprite | 527 | 1 |
| PaperSpriteComponent | 18 | 0 |
| PaperZDAnimationComponent | 4 | 0 |
| PaperZDAnimSequence | 0 | 0 |
| BCS_FamAnimationDataAsset | 83 | 0 |
| CameraRigAsset | 11 | 0 |
| CameraShakeAsset | 2 | 0 |
| LevelSequence | 2 | 0 |
| MovieScene | 79 | 0 |
| WidgetAnimation | 77 | 0 |
| CurveFloat | 19 | 1 |
| CurveVector | 8 | 0 |
| CurveLinearColor | 5 | 0 |
| CurveLinearColorAtlas | 2 | 0 |
| NiagaraSystem | 6 | 0 |


- GLB audit across 89 converted meshes: skins=0, animations=0, attribute sets per mesh: NORMAL×89, POSITION×89, TANGENT×89, TEXCOORD_0×89, TEXCOORD_1×89, TEXCOORD_2×89, TEXCOORD_3×89, TEXCOORD_4×89, TEXCOORD_5×89, TEXCOORD_6×89, TEXCOORD_7×89, _UE_COLOR_0×89.
- `SkeletalMeshComponent` game exports: 2 (0 with an assigned SkeletalMesh); `PaperZDAnimationComponent` game exports: 4; `WidgetAnimation` packages: 77 (UMG UI-owned, not 3D); `MovieScene` packages: 79; `LevelSequence` packages: 2.
- Implication for the port: there is **no skeletal 3D content to convert** (no bones, skin weights, physics assets or animation clips). Character/cut-in animation is 2D PaperFlipbook + Paper2D sprites + h264 movies, composed with camera rigs, LevelSequences, curve assets, UMG widget animations and runtime Blueprint motion. This is a confirmed finding, not an extraction gap.

### Cross-references

| Cross-check | Result |
|---|---|
| camera_rigs_and_shakes_and_level_sequences | cameras |
| fam_animation_assets | cutins.fam_animation_data_assets |
| flipbooks | flipbooks.items |
| movies | movies.items |
| sprites | sprites.items |


## 3. Meshes (89 static mesh assets)

All 89 cooked `StaticMesh` assets are converted to real GLB payloads and byte-verified in the models cache (`payload_checks.all_ok=True`, 89 checked). None are skeletal; none carry Nanite data.

| Mesh metric | Value |
|---|---|
| GLB files | 89 |
| GLB total bytes | 251,159,712 (251.16 MB) |
| glTF version(s) | 2.0 |
| Generator | SharpGLTF 1.0.0+5153478a209ca2e276d8092f7166ff9d7ae4974f |
| Scenes / nodes / meshes | 89 / 89 / 89 |
| Primitives | 121 |
| Vertices (GLB accessors) | 639,322 |
| Indices | 1,681,509 |
| Triangles (GLB) | 560,503 |
| Raw LOD0 triangles (all LODs) | 730,392 |
| Raw all-LOD triangles | 907,184 |
| Materials / textures / images in GLB | 121 / 213 / 213 |
| Skins / animations | 0 / 0 |
| Index types | uint16, uint32 |
| Extensions used / required | [] / [] |
| Raw LOD count histogram | 1 LOD: 85 meshes, 4 LOD: 2 meshes, 5 LOD: 2 meshes |
| Multi-LOD meshes | SM_Dice_1, SM_Dices_DND_D20, SM_FruitBowl01, SM_Toilet01 |
| Bounds vs model_inventory | 89/89 match |
| GLB vs inventory triangle mismatches | 0 |
| GLB vs inventory vertex deltas | 29 |
| Meshes with BodySetup | 89/89 |
| Material slots | {"engine_default": 14, "game_inventory": 109, "null": 2} |
| Total sockets | 27 |


### 3.1 Material slot resolution and caveats

- Slot resolution across all meshes: {'engine_default': 14, 'game_inventory': 109, 'null': 2}. 14 slots reference the engine default `/Engine/EngineMaterials/WorldGridMaterial` and 2 slots are serialized null.
- Null slots: SM_CenterBottle03:lambert1, SM_SideBottle01:lambert3.
- Engine-default slots by asset: /Engine/EngineMaterials/WorldGridMaterial (14); meshes: SM_BoardLiquid_Wave, SM_DrinkPlane, SM_ReliefFront01, SM_ReliefFront02, SM_ReliefLeaf01, SM_ReliefLeaf02, SM_ReliefSide01, SM_ReliefSide02L, SM_ReliefSide02R, SM_ReliefSide03, SM_ReliefSide04, SM_TableMat, SM_Wall03, SM_lightplane_A.
- Non-LOD0 selection (`bSkipLod` policy in CUE4Parse Highest quality): SM_FruitBowl01 uses raw LOD 3 of 5 (6,952 tris vs LOD0 55,620); SM_Toilet01 uses raw LOD 4 of 5 (8,082 tris vs LOD0 129,303).
- GLB vertex count is lower than the DTO inventory count for 29 meshes (total delta -5,262; GLB 639,322 vs DTO 644,584). Triangle/index counts, slots and bounds still match — tracked as a measured divergence in gaps (section 12).

### 3.2 All 89 meshes

| Mesh | Tris | GLB verts | DTO verts | Prims | GLB bytes | LODs | LOD0 tris | Slots | Sockets | GLB LOD idx | GLB output (under models cache) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Bone_1 | 17,670 | 52,194 | 52,996 | 1 | 8,736,548 (8.74 MB) | 1 | 17,670 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Bone/Bone_1.glb |
| Bone_14 | 34,416 | 101,101 | 103,240 | 1 | 14,096,648 (14.10 MB) | 1 | 34,416 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Bone/Bone_14.glb |
| Book_wldobay_Mid | 2,440 | 1,570 | 1,570 | 1 | 3,881,640 (3.88 MB) | 1 | 2,440 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/Book_wldobay_Mid.glb |
| Book_wldodgk_Mid | 2,508 | 1,461 | 1,461 | 1 | 3,886,508 (3.89 MB) | 1 | 2,508 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/Book_wldodgk_Mid.glb |
| Book_wleheey_Mid | 3,228 | 2,188 | 2,188 | 1 | 3,923,440 (3.92 MB) | 1 | 3,228 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/Book_wleheey_Mid.glb |
| Book_wleidix_Mid | 2,478 | 1,483 | 1,483 | 1 | 3,758,316 (3.76 MB) | 1 | 2,478 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/Book_wleidix_Mid.glb |
| British_Old_Empire_Money_16th_-_Set | 5,056 | 5,372 | 5,372 | 1 | 4,033,088 (4.03 MB) | 1 | 5,056 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/British_Old_Empire_Money_16th_-_Set.glb |
| Mesh_Stylized_Mushroom_HoneyCap | 942 | 573 | 573 | 1 | 2,855,908 (2.86 MB) | 1 | 942 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Meshes/Mesh_Stylized_Mushroom_HoneyCap.glb |
| Shape_Plane | 32 | 25 | 25 | 1 | 5,436 (5.4 KB) | 1 | 32 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Map/Demo/Shape_Plane.glb |
| SM_Backroom01 | 116 | 232 | 232 | 2 | 4,221,760 (4.22 MB) | 1 | 116 | game_inventory:2 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Backroom01.glb |
| SM_Board01 | 1,038 | 830 | 830 | 1 | 811,148 (811.1 KB) | 1 | 1,038 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Board01.glb |
| SM_BoardLiquid_Wave | 720 | 436 | 436 | 1 | 57,512 (57.5 KB) | 1 | 720 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_BoardLiquid_Wave.glb |
| SM_BoardTube01 | 288 | 195 | 195 | 1 | 738,076 (738.1 KB) | 1 | 288 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_BoardTube01.glb |
| SM_Bottle6 | 1,772 | 975 | 975 | 1 | 1,875,756 (1.88 MB) | 1 | 1,772 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/MagicPotion/Meshes/SM_Bottle6.glb |
| SM_bottle_object_13 | 4,092 | 3,079 | 3,079 | 1 | 894,412 (894.4 KB) | 1 | 4,092 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/StaticMeshes/SM_bottle_object_13.glb |
| SM_Broom | 18,694 | 13,130 | 13,162 | 1 | 4,633,020 (4.63 MB) | 1 | 18,694 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Broom.glb |
| SM_cakestand_object_1 | 7,920 | 4,983 | 4,983 | 1 | 588,232 (588.2 KB) | 1 | 7,920 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/CakeStand/StaticMesh/SM_cakestand_object_1.glb |
| SM_Candle01 | 1,358 | 742 | 742 | 1 | 415,624 (415.6 KB) | 1 | 1,358 | game_inventory:1 | 1 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Candle01.glb |
| SM_Candle1 | 19,096 | 9,738 | 9,738 | 1 | 2,115,888 (2.12 MB) | 1 | 19,096 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Candle1.glb |
| SM_Candle2 | 19,378 | 10,225 | 10,225 | 1 | 2,087,272 (2.09 MB) | 1 | 19,378 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Candle2.glb |
| SM_Candle7 | 26,354 | 13,535 | 13,535 | 1 | 3,932,344 (3.93 MB) | 1 | 26,354 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Candle7.glb |
| SM_Cauldron2 | 7,168 | 4,120 | 4,120 | 1 | 4,175,756 (4.18 MB) | 1 | 7,168 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Cauldron2.glb |
| SM_Ceilingarch01 | 834 | 850 | 850 | 2 | 5,111,808 (5.11 MB) | 1 | 834 | game_inventory:2 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Ceilingarch01.glb |
| SM_CenterBottle01 | 2 | 4 | 4 | 1 | 301,228 (301.2 KB) | 1 | 2 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_CenterBottle01.glb |
| SM_CenterBottle02 | 8 | 12 | 12 | 1 | 302,152 (302.2 KB) | 1 | 8 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_CenterBottle02.glb |
| SM_CenterBottle03 | 8 | 12 | 12 | 1 | 3,856 (3.9 KB) | 1 | 8 | null:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_CenterBottle03.glb |
| SM_ChainShelf01 | 19,028 | 11,624 | 11,624 | 1 | 2,356,876 (2.36 MB) | 1 | 19,028 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ChainShelf01.glb |
| SM_Chest1_A | 6,270 | 4,684 | 4,684 | 1 | 3,621,264 (3.62 MB) | 1 | 6,270 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Chest1_A.glb |
| SM_Counterchair01 | 406 | 362 | 362 | 1 | 941,120 (941.1 KB) | 1 | 406 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Counterchair01.glb |
| SM_Dice_1 | 1,612 | 1,297 | 1,297 | 2 | 154,680 (154.7 KB) | 4 | 1,612 | game_inventory:2 | 6 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Meshes/SM_Dice_1.glb |
| SM_Dices_DND_D20 | 4,612 | 3,398 | 3,399 | 2 | 399,632 (399.6 KB) | 4 | 4,612 | game_inventory:2 | 20 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Meshes/SM_Dices_DND_D20.glb |
| SM_Door01 | 9,358 | 5,704 | 5,704 | 1 | 1,568,312 (1.57 MB) | 1 | 9,358 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Door01.glb |
| SM_Door02 | 692 | 818 | 847 | 1 | 1,709,488 (1.71 MB) | 1 | 692 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Door02.glb |
| SM_Door03 | 2,100 | 1,786 | 1,799 | 1 | 1,489,736 (1.49 MB) | 1 | 2,100 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Door03.glb |
| SM_DrinkPlane | 2 | 4 | 4 | 1 | 6,540 (6.5 KB) | 1 | 2 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Drink/SM_DrinkPlane.glb |
| SM_Floor01 | 28 | 44 | 44 | 1 | 31,024 (31.0 KB) | 1 | 28 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Floor01.glb |
| SM_forceps_01 | 824 | 923 | 923 | 1 | 107,280 (107.3 KB) | 1 | 824 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/SM_forceps_01.glb |
| SM_forceps_02 | 348 | 412 | 412 | 1 | 49,236 (49.2 KB) | 1 | 348 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/SM_forceps_02.glb |
| SM_FruitBowl01 | 6,952 | 5,508 | 5,508 | 8 | 14,278,252 (14.28 MB) | 5 | 55,620 | game_inventory:8 | 0 | 3 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_FruitBowl01.glb |
| SM_Goblet1 | 10,688 | 6,761 | 6,761 | 1 | 4,369,772 (4.37 MB) | 1 | 10,688 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Goblet1.glb |
| SM_GodRays | 64 | 128 | 128 | 1 | 16,764 (16.8 KB) | 1 | 64 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/SM_GodRays.glb |
| SM_GothicKnight01 | 28,578 | 16,782 | 16,782 | 4 | 10,291,724 (10.29 MB) | 1 | 28,578 | game_inventory:5 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_GothicKnight01.glb |
| SM_GothicKnight_Sword01 | 1,560 | 1,474 | 1,474 | 1 | 1,529,656 (1.53 MB) | 1 | 1,560 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_GothicKnight_Sword01.glb |
| SM_Gramophone01 | 11,758 | 9,423 | 9,429 | 1 | 3,287,860 (3.29 MB) | 1 | 11,758 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Gramophone01.glb |
| SM_Hourglass01 | 44,230 | 30,597 | 30,598 | 6 | 9,951,544 (9.95 MB) | 1 | 44,230 | game_inventory:6 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Hourglass01.glb |
| SM_Knife1 | 3,684 | 2,512 | 2,515 | 1 | 2,677,640 (2.68 MB) | 1 | 3,684 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Knife1.glb |
| SM_Lamp01 | 900 | 1,029 | 1,054 | 1 | 1,305,912 (1.31 MB) | 1 | 900 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Lamp01.glb |
| SM_lightplane_A | 2 | 4 | 4 | 1 | 6,556 (6.6 KB) | 1 | 2 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_lightplane_A.glb |
| SM_Locker01 | 18,336 | 10,412 | 10,412 | 1 | 2,972,048 (2.97 MB) | 1 | 18,336 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Locker01.glb |
| SM_Mirror01 | 12 | 24 | 24 | 1 | 5,284 (5.3 KB) | 1 | 12 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Mirror01.glb |
| SM_OvalMirrorFrame01 | 35,257 | 103,483 | 105,140 | 2 | 14,443,012 (14.44 MB) | 1 | 35,257 | game_inventory:2 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/StaticMeshes/SM_OvalMirrorFrame01.glb |
| SM_Parchment | 4,424 | 2,455 | 2,455 | 1 | 4,076,604 (4.08 MB) | 1 | 4,424 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Meshes/SM_Parchment.glb |
| SM_Partition01 | 68 | 122 | 122 | 1 | 1,083,916 (1.08 MB) | 1 | 68 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Partition01.glb |
| SM_Picture01 | 92 | 184 | 184 | 1 | 2,248,076 (2.25 MB) | 1 | 92 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture01.glb |
| SM_Picture02 | 204 | 272 | 272 | 1 | 2,899,416 (2.90 MB) | 1 | 204 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture02.glb |
| SM_Picture03 | 164 | 280 | 280 | 1 | 2,900,040 (2.90 MB) | 1 | 164 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture03.glb |
| SM_Picture04 | 100 | 200 | 200 | 1 | 2,891,012 (2.89 MB) | 1 | 100 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture04.glb |
| SM_Picture05 | 180 | 216 | 216 | 1 | 2,460,676 (2.46 MB) | 1 | 180 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture05.glb |
| SM_Picture06 | 180 | 320 | 338 | 1 | 2,471,896 (2.47 MB) | 1 | 180 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture06.glb |
| SM_Picture07 | 180 | 256 | 256 | 1 | 2,464,988 (2.46 MB) | 1 | 180 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture07.glb |
| SM_Picture08 | 140 | 232 | 232 | 1 | 2,173,764 (2.17 MB) | 1 | 140 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture08.glb |
| SM_Picture09 | 828 | 672 | 672 | 1 | 2,637,852 (2.64 MB) | 1 | 828 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture09.glb |
| SM_Picture10 | 236 | 424 | 474 | 1 | 2,195,084 (2.20 MB) | 1 | 236 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Picture10.glb |
| SM_Pillar01 | 3,616 | 2,647 | 2,647 | 1 | 1,924,492 (1.92 MB) | 1 | 3,616 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Pillar01.glb |
| SM_Pillararch01 | 584 | 624 | 624 | 1 | 901,784 (901.8 KB) | 1 | 584 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Pillararch01.glb |
| SM_Pillararch02 | 592 | 638 | 638 | 1 | 903,400 (903.4 KB) | 1 | 592 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Pillararch02.glb |
| SM_ReliefFront01 | 10,000 | 14,615 | 14,658 | 1 | 1,644,608 (1.64 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefFront01.glb |
| SM_ReliefFront02 | 9,999 | 13,058 | 13,107 | 1 | 1,476,444 (1.48 MB) | 1 | 9,999 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefFront02.glb |
| SM_ReliefLeaf01 | 10,000 | 14,504 | 14,534 | 1 | 1,632,620 (1.63 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefLeaf01.glb |
| SM_ReliefLeaf02 | 10,000 | 14,825 | 14,864 | 1 | 1,667,288 (1.67 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefLeaf02.glb |
| SM_ReliefSide01 | 10,000 | 15,314 | 15,358 | 1 | 1,720,088 (1.72 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefSide01.glb |
| SM_ReliefSide02L | 10,000 | 14,791 | 14,827 | 1 | 1,663,592 (1.66 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefSide02L.glb |
| SM_ReliefSide02R | 10,000 | 14,812 | 14,857 | 1 | 1,665,884 (1.67 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefSide02R.glb |
| SM_ReliefSide03 | 10,000 | 12,369 | 12,388 | 1 | 1,402,028 (1.40 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefSide03.glb |
| SM_ReliefSide04 | 10,000 | 11,700 | 11,716 | 1 | 1,329,780 (1.33 MB) | 1 | 10,000 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_ReliefSide04.glb |
| SM_Shelf01 | 31,054 | 23,721 | 23,822 | 2 | 3,648,552 (3.65 MB) | 1 | 31,054 | game_inventory:2 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Shelf01.glb |
| SM_SideBottle01 | 2 | 4 | 4 | 1 | 2,892 (2.9 KB) | 1 | 2 | null:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_SideBottle01.glb |
| SM_Sink01 | 7,650 | 5,244 | 5,263 | 2 | 2,576,096 (2.58 MB) | 1 | 7,650 | game_inventory:2 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Sink01.glb |
| SM_Sofa01 | 5,190 | 3,670 | 3,671 | 1 | 2,577,120 (2.58 MB) | 1 | 5,190 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Sofa01.glb |
| SM_Table01 | 80 | 134 | 136 | 1 | 1,069,608 (1.07 MB) | 1 | 80 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Table01.glb |
| SM_TableMat | 2 | 4 | 4 | 1 | 6,484 (6.5 KB) | 1 | 2 | engine_default:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_TableMat.glb |
| SM_Toilet01 | 8,082 | 5,570 | 5,570 | 1 | 1,393,948 (1.39 MB) | 5 | 129,303 | game_inventory:1 | 0 | 4 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Toilet01.glb |
| SM_TreasureBox01 | 1,797 | 1,359 | 1,359 | 1 | 2,022,268 (2.02 MB) | 1 | 1,797 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_TreasureBox01.glb |
| SM_Wall01 | 752 | 1,244 | 1,259 | 3 | 5,721,048 (5.72 MB) | 1 | 752 | game_inventory:3 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Wall01.glb |
| SM_Wall02 | 100 | 174 | 175 | 3 | 4,961,868 (4.96 MB) | 1 | 100 | game_inventory:3 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Wall02.glb |
| SM_Wall03 | 1,190 | 2,127 | 2,153 | 5 | 6,753,760 (6.75 MB) | 1 | 1,190 | engine_default:1, game_inventory:5 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_Wall03.glb |
| SM_WallCandle02 | 7,772 | 5,623 | 5,623 | 1 | 2,676,920 (2.68 MB) | 1 | 7,772 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Mesh/SM_WallCandle02.glb |
| StaticMesh | 7,960 | 5,238 | 5,238 | 3 | 11,577,544 (11.58 MB) | 1 | 7,960 | game_inventory:5 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/StaticMesh.glb |
| Syringe_low | 2,368 | 1,422 | 1,422 | 1 | 2,721,684 (2.72 MB) | 1 | 2,368 | game_inventory:1 | 0 | 0 | meshes/gltf/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Mesh/Syringe_low.glb |


Per-mesh details in `analysis/models/scene3d_inventory.json` → `meshes.items[]`: `raw_lods[]` (section ranges, collision/shadow flags, max deviation), `material_slots[]` (slot name, material ref, resolution), `sockets[]`, `body_setups[]`, `bounds`, `glb` (per-primitive accessor counts, bin bytes, material names) and `payload_check` (exists/bytes/sha256 against the cache).

## 4. Materials (305 entries: 104 Material + 159 MaterialInstanceConstant + 42 MaterialFunction)

Every cooked material-family asset is listed. `Material` and `MaterialInstanceConstant` entries have converted parameter JSON payloads in the models cache (263 payloads, 493,072 (493.1 KB)); the 42 `MaterialFunction` entries are graph helper functions with no cooked instance payload (`not_applicable`). Each interface material is joined to p79's `analysis/rendering/material_gnm_map.json` (GNM pass/blend/cull/depth/sampler hints, category, fidelity level, parent material, function names, texture refs).

### 4.1 Aggregates

| Material aggregate | Value |
|---|---|
| By class | {"Material": 104, "MaterialFunction": 42, "MaterialInstanceConstant": 159} |
| Effective blend modes | {"BLEND_Additive": 7, "BLEND_Masked": 47, "BLEND_Opaque": 174, "BLEND_TranslucentGreyTransmittance": 35} |
| Effective shading models | {"MSM_DefaultLit": 180, "MSM_Unlit": 83} |
| Effective material domains | {"MD_PostProcess": 61, "MD_Surface": 188, "MD_UI": 14} |
| Two-sided effective | 31 |
| p79 join | 263/263 interface materials; MaterialFunctions joined 42; missing 0 |


**p79 category (16 categories adopted)**

| Key | Count |
|---|---|
| adv_stylized_default_lit | 67 |
| fab_pbr_default_lit | 32 |
| postprocess_gameplay | 31 |
| srs_material_attributes_masked | 29 |
| postprocess_srs_outline_library | 25 |
| translucent_unlit_effects | 19 |
| unlit_opaque_props | 13 |
| ui_umg_3d_materials | 12 |
| masked_unlit_cutouts | 10 |
| chroma_key_media | 6 |
| postprocess_debug_calibration | 5 |
| additive_unlit_effects | 4 |
| paper2d_sprite_flipbook | 4 |
| srs_material_attributes_translucent | 3 |
| t2darray_animation | 2 |
| translucent_lit_glass | 1 |

**p79 fidelity level**

| Key | Count |
|---|---|
| approximate_reconstruction_required | 113 |
| approximate_pbr_reconstruction | 32 |
| blocked_on_hdr_scene_and_depth_mrt | 31 |
| blocked_zero_direct_references_and_no_postprocess | 25 |
| high_for_state_approximate_for_math | 19 |
| implementable_ui_approximate_effects | 12 |
| high_for_state_and_unlit | 10 |
| blocked_on_video_decode | 6 |
| blocked_no_postprocess_and_debug_only | 5 |
| high_for_state_and_texture | 4 |
| high_for_state_approximate_for_falloff | 4 |
| blocked_on_array_texture_upload | 2 |

**GNM blend enable (p79)**

| Key | Count |
|---|---|
| false | 221 |
| true | 42 |

**GNM cull mode (p79)**

| Key | Count |
|---|---|
| GNM_CULL_BACK | 157 |
| GNM_CULL_NONE | 106 |

**GNM depth write (p79)**

| Key | Count |
|---|---|
| true | 155 |
| false | 108 |


Material extraction issues: `unresolved_parents=0`, `missing_raw_exports=0`, `raw_material_index_size=337`. `MaterialInstanceDynamic` is runtime-only (44 map MID objects; parent resolved via section 11.6) and is not part of the 305 hosted material assets.

### 4.2 Material list

| Material | Class | Blend | Shading | Domain | 2-sided | p79 category | p79 fidelity | GNM depth/cull | Tex refs | JSON bytes | Parent | JSON output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BaseM_ChromaKey | Material | BLEND_Masked | MSM_Unlit | MD_Surface | no | chroma_key_media | blocked_on_video_decode | True/GNM_CULL_BACK | 6 | 2377 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_ChromaKey.json |
| BaseM_ChromaKeySimple | Material | BLEND_Masked | MSM_Unlit | MD_UI | no | chroma_key_media | blocked_on_video_decode | False/GNM_CULL_NONE | 3 | 1286 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_ChromaKeySimple.json |
| BaseM_OverlayOutline | Material | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 621 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_OverlayOutline.json |
| BaseM_OverlayOutline_FocusGlow | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 2384 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_OverlayOutline_FocusGlow.json |
| BaseM_OverlayOutline_SoulGlow | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 1996 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_OverlayOutline_SoulGlow.json |
| BaseM_SpriteMaterial | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | paper2d_sprite_flipbook | high_for_state_and_texture | False/GNM_CULL_NONE | 3 | 1350 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_SpriteMaterial.json |
| BaseM_SpriteMaterial_DisableDepthTest | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | paper2d_sprite_flipbook | high_for_state_and_texture | False/GNM_CULL_NONE | 3 | 1382 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_SpriteMaterial_DisableDepthTest.json |
| BaseM_SpriteMaterial_DisableDepthTest_CustomDepth | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | paper2d_sprite_flipbook | high_for_state_and_texture | False/GNM_CULL_NONE | 3 | 1430 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_SpriteMaterial_DisableDepthTest_CustomDepth.json |
| BaseM_T2DArrayAnimation | Material | BLEND_TranslucentGreyTransmittance | MSM_DefaultLit | MD_UI | no | t2darray_animation | blocked_on_array_texture_upload | False/GNM_CULL_NONE | 3 | 1183 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_T2DArrayAnimation.json |
| BaseM_T2DArrayAnimation_RemovePostProcess_CustomDepth | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | t2darray_animation | blocked_on_array_texture_upload | False/GNM_CULL_BACK | 3 | 1276 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_T2DArrayAnimation_RemovePostProcess_CustomDepth.json |
| BaseM_UnLitMasked_RemovePostProcess | Material | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 3 | 1149 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_UnLitMasked_RemovePostProcess.json |
| BaseM_Widget3DPassThrough_RemovePostProcess | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_BACK | 3 | 1449 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_Widget3DPassThrough_RemovePostProcess.json |
| BaseM_Widget3DPassThrough_RemovePostProcess_CustomDepth | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_BACK | 3 | 1531 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/BaseM_Widget3DPassThrough_RemovePostProcess_CustomDepth.json |
| Bone_1 | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 8 | 1880 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Bone/Material/Bone_1.json |
| Bone_14 | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 8 | 1899 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Bone/Material/Bone_14.json |
| MP_Logo_Video_Mat | Material | BLEND_Opaque | MSM_DefaultLit | MD_UI | no | chroma_key_media | blocked_on_video_decode | False/GNM_CULL_NONE | 3 | 959 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/MP_Logo_Video_Mat.json |
| M_AuraEffect | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 4 | 1491 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AnimeAuraVFX/Materials/M_AuraEffect.json |
| M_AuraEffectNoise | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 4 | 1640 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AnimeAuraVFX/Materials/M_AuraEffectNoise.json |
| M_BOTTLE_Aura | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 3 | 958 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Drink/Texture/M_BOTTLE_Aura.json |
| M_Basic_Wall | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 704 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Map/Demo/M_Basic_Wall.json |
| M_BoardEye | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 658 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/ScoreBoard/M_BoardEye.json |
| M_BoardEyeHalo | Material | BLEND_Additive | MSM_Unlit | MD_Surface | yes | additive_unlit_effects | high_for_state_approximate_for_falloff | False/GNM_CULL_NONE | 0 | 1758 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/ScoreBoard/M_BoardEyeHalo.json |
| M_BoardEye_Stylized | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 5337 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/ScoreBoard/M_BoardEye_Stylized.json |
| M_BoardLiquid | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 3 | 2433 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/M_BoardLiquid.json |
| M_BoardLiquidBubble | Material | BLEND_Masked | MSM_Unlit | MD_Surface | no | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_BACK | 0 | 657 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/BoardLiquid/M_BoardLiquidBubble.json |
| M_Book_wldobay_Mid | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 10 | 2434 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/M_Book_wldobay_Mid.json |
| M_Book_wldodgk_Mid | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 10 | 2434 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/M_Book_wldodgk_Mid.json |
| M_Book_wleheey_Mid | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 10 | 2434 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/M_Book_wleheey_Mid.json |
| M_Book_wleidix_Mid | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 10 | 2434 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/M_Book_wleidix_Mid.json |
| M_BurnPBake | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | ui_umg_3d_materials | implementable_ui_approximate_effects | True/GNM_CULL_BACK | 0 | 624 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/BurnFX/M_BurnPBake.json |
| M_CenterLowBottle_Front01 | Material | BLEND_TranslucentGreyTransmittance | MSM_DefaultLit | MD_Surface | no | translucent_lit_glass | approximate_reconstruction_required | False/GNM_CULL_BACK | 3 | 1035 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/M_CenterLowBottle_Front01.json |
| M_DefaultPreset | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 6 | 2963 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/Master/M_DefaultPreset.json |
| M_EVE110_KeyFade | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 3 | 1169 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/KeyItem/M_EVE110_KeyFade.json |
| M_Event000_FamWave | Material | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 3 | 1298 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_000/M_Event000_FamWave.json |
| M_EventScript | Material | BLEND_Opaque | MSM_DefaultLit | MD_UI | no | chroma_key_media | blocked_on_video_decode | False/GNM_CULL_NONE | 3 | 929 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Event/M_EventScript.json |
| M_FIREE | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 3 | 1691 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/Master_Materials/M_FIREE.json |
| M_Fog | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 1839 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Fog/M_Fog.json |
| M_Fog_PostTranslucent | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 1668 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Fog/M_Fog_PostTranslucent.json |
| M_FontGlow | Material | BLEND_TranslucentGreyTransmittance | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 0 | 655 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Font/M_FontGlow.json |
| M_FrozenMirror | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 4 | 2442 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/M_FrozenMirror.json |
| M_GodRay | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 3 | 1185 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/M_GodRay.json |
| M_LightShaftCone | Material | BLEND_Additive | MSM_Unlit | MD_Surface | yes | additive_unlit_effects | high_for_state_approximate_for_falloff | False/GNM_CULL_NONE | 0 | 757 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/M_LightShaftCone.json |
| M_MagicPotionBase | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 8 | 2035 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/MagicPotion/Materials/M_MagicPotionBase.json |
| M_Mat_Circle | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 3 | 1195 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Glass/M_Mat_Circle.json |
| M_OpacityMask0 | Material | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 476 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/M_OpacityMask0.json |
| M_Outline | Material | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 476 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/M_Outline.json |
| M_PP_ChobiDofBlur | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 633 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/M_PP_ChobiDofBlur.json |
| M_PP_LevelLook | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 6 | 8721 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/M_PP_LevelLook.json |
| M_PP_NegaPulse | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 817 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/M_PP_NegaPulse.json |
| M_PP_RadialBlur | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 593 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/M_PP_RadialBlur.json |
| M_PP_SRSCelOutline | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 8 | 11266 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/M_PP_SRSCelOutline.json |
| M_Plastic_and_Metal | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 848 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/Master_Materials/M_Plastic_and_Metal.json |
| M_PostProcessFrost | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 3 | 1092 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/ScreenFX/Essentials/Materials/M_PostProcessFrost.json |
| M_PostProcess_Drunk | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 9 | 2591 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/M_PostProcess_Drunk.json |
| M_SRS_BASE | Material | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 4 | 5324 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/BaseMaterials/M_SRS_BASE.json |
| M_SRS_BASE_CelShader | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 8 | 10755 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/M_SRS_BASE_CelShader.json |
| M_SRS_BASE_Translucent | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | srs_material_attributes_translucent | approximate_reconstruction_required | False/GNM_CULL_BACK | 6 | 6715 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/BaseMaterials/M_SRS_BASE_Translucent.json |
| M_SRS_LC_Calibration | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_debug_calibration | blocked_no_postprocess_and_debug_only | False/GNM_CULL_NONE | 3 | 1564 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Misc/M_SRS_LC_Calibration.json |
| M_SRS_Outline01 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline01.json |
| M_SRS_Outline02 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline02.json |
| M_SRS_Outline03 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline03.json |
| M_SRS_Outline04 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2435 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline04.json |
| M_SRS_Outline05 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline05.json |
| M_SRS_Outline06 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline06.json |
| M_SRS_Outline07 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline07.json |
| M_SRS_Outline08 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline08.json |
| M_SRS_Outline09 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline09.json |
| M_SRS_Outline10 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline10.json |
| M_SRS_Outline11 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline11.json |
| M_SRS_Outline12 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline12.json |
| M_SRS_Outline13 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline13.json |
| M_SRS_Outline14 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline14.json |
| M_SRS_Outline15 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline15.json |
| M_SRS_Outline16 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline16.json |
| M_SRS_Outline17 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline17.json |
| M_SRS_Outline18 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline18.json |
| M_SRS_Outline19 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline19.json |
| M_SRS_Outline20 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline20.json |
| M_SRS_Outline21 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline21.json |
| M_SRS_Outline22 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline22.json |
| M_SRS_Outline23 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline23.json |
| M_SRS_Outline24 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2435 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline24.json |
| M_SRS_Outline25 | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_srs_outline_library | blocked_zero_direct_references_and_no_postprocess | False/GNM_CULL_NONE | 0 | 2470 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Outlines/M_SRS_Outline25.json |
| M_SRS_Warning | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_debug_calibration | blocked_no_postprocess_and_debug_only | False/GNM_CULL_NONE | 3 | 1664 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Misc/M_SRS_Warning.json |
| M_SkillCard | Material | BLEND_Masked | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 3 | 1103 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/Material/M_SkillCard.json |
| M_SkillCardBurn | Material | BLEND_TranslucentGreyTransmittance | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 4 | 2436 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/Material/M_SkillCardBurn.json |
| M_SkillCardUse | Material | BLEND_TranslucentGreyTransmittance | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 3 | 1102 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/Material/M_SkillCardUse.json |
| M_Stylized_DefaultLit | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 5107 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AdvStylizedFramework/Materials/M_Stylized_DefaultLit.json |
| M_Stylized_DefaultLit_Mask | Material | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 4 | 5725 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/M_Stylized_DefaultLit_Mask.json |
| M_UI_BurnFireField | Material | BLEND_Additive | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 4 | 2007 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnFireField.json |
| M_UI_BurnParticle | Material | BLEND_Additive | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 0 | 466 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnParticle.json |
| M_UI_BurnStreak | Material | BLEND_Additive | MSM_DefaultLit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 0 | 466 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnStreak.json |
| M_bottle02 | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 12 | 2851 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Materials/M_bottle02.json |
| M_cakestand | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 431 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/CakeStand/StaticMesh/M_cakestand.json |
| M_surgical_tools_02 | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 487 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/M_surgical_tools_02.json |
| Material_Mushroom | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 6 | 3247 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Materials/Material_Mushroom.json |
| Old_British_Empire_Coins | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 6 | 1896 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/Old_British_Empire_Coins.json |
| PP_ColorBasedOutlines | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 1943 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/ColorBasedOutlines/PP_ColorBasedOutlines.json |
| PP_GradientBG | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 983 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AdvStylizedFramework/Materials/PP/PP_GradientBG.json |
| PP_Outline | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 827 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AdvStylizedFramework/Materials/PP/PP_Outline.json |
| PP_RunSkill | Material | BLEND_Opaque | MSM_DefaultLit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 540 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/PP_RunSkill.json |
| Syringe_Mat | Material | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 6 | 1833 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Matereal/Syringe_Mat.json |
| T_DrinkDeck_Smoke_Mat | Material | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 4 | 1258 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Smoke/T_DrinkDeck_Smoke_Mat.json |
| bottlelight | Material | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 623 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/bottlelight.json |
| MF_ColorBanding | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_DFAO | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_ES2_ES3_1_ErrorMessage | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_FakeDirectionLight | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_FamMouthOverlay | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_RimLights | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_ApplyGradient | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_AttributeReader | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_MetallicSwitch_V1 | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_MetallicSwitch_V3 | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_SceneTexture_LightColor | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_SRS_SceneTexture_Lighting | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_TangentToWorldSpace_SRS | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| MF_TriplanarMapping | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_AttributeConverter | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_CameraAlignedTexture | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_Contrast_BW | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_DefaultInputs | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_DefaultInputs_Translucent | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_DefaultTextureMapping | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_GetSkyLightColor | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_IfInRange_V3 | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_KeepN | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MF_CelShader | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MF_Fog | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MF_Outliner | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MaskBoundsFeathered | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MaskCustomDepth | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MaskSkySphere | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MaterialAttributes | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_MetallicShading | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_NormalStrength | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_PatternFix | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_PrimaryBoundsFeathering | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_Replace-1 | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_ScaleV1 | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_SelectMin | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_SmoothContrast_BW | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_SwitchV3onInt | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_TranslucentMaterial | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_TranslucentMaterialAttributes | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| SRS_WorldPositionFromDepth | MaterialFunction | - | - | - | no | - | - | - | 0 | - | - | - |
| Instance_MushroomsMat6-10 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 2085 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Materials/Instance_MushroomsMat6-10.json |
| MI_Apple01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1695 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Apple01.json |
| MI_Banana01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1703 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Banana01.json |
| MI_Banana02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1703 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Banana02.json |
| MI_Board01 | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1400 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Board01.json |
| MI_BoardEyeHalo | MaterialInstanceConstant | BLEND_Additive | MSM_Unlit | MD_Surface | yes | additive_unlit_effects | high_for_state_approximate_for_falloff | False/GNM_CULL_NONE | 0 | 1821 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/ScoreBoard/MI_BoardEyeHalo.json |
| MI_BoardEye_P1_R1 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 5535 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/ScoreBoard/MI_BoardEye_P1_R1.json |
| MI_BoardLiquid_Fam | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1612 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_BoardLiquid_Fam.json |
| MI_BoardLiquid_Player | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1616 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_BoardLiquid_Player.json |
| MI_Boot_Fam_ChromaKey | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_UI | no | chroma_key_media | blocked_on_video_decode | False/GNM_CULL_NONE | 0 | 836 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.json |
| MI_BottleLight_Event000 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 642 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/MI_BottleLight_Event000.json |
| MI_Bowl01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1687 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Bowl01.json |
| MI_BrickWall01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1815 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_BrickWall01.json |
| MI_Broom | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1643 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Broom.json |
| MI_Candle01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1506 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Candle01.json |
| MI_Candle1 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1667 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Candle1.json |
| MI_Candle2 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1667 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Candle2.json |
| MI_Candle7 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1667 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Candle7.json |
| MI_Cauldron2 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1691 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Cauldron2.json |
| MI_Ceiling02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1948 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Ceiling02.json |
| MI_Ceiling03 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1946 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Ceiling03.json |
| MI_Ceilingarch01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1955 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Ceilingarch01.json |
| MI_Ceilingbeam01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2026 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Ceilingbeam01.json |
| MI_ChainShelf01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1539 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_ChainShelf01.json |
| MI_Chest1 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1655 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Chest1.json |
| MI_ConcreteWall01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1698 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_ConcreteWall01.json |
| MI_ConcreteWall02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1822 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_ConcreteWall02.json |
| MI_Counterchair01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1671 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Counterchair01.json |
| MI_Door01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2285 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Door01.json |
| MI_Door02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2214 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Door02.json |
| MI_Door03 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2055 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Door03.json |
| MI_Door04 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2219 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Door04.json |
| MI_EVE110_KeyFade_Gold | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 1051 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/KeyItem/MI_EVE110_KeyFade_Gold.json |
| MI_EVE110_KeyFade_Silver | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 1061 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/KeyItem/MI_EVE110_KeyFade_Silver.json |
| MI_Fam_Movie | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | no | chroma_key_media | blocked_on_video_decode | True/GNM_CULL_BACK | 3 | 1599 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/MI_Fam_Movie.json |
| MI_Floor01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1142 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Floor01.json |
| MI_FontGlow_Outline | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 0 | 847 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Font/MI_FontGlow_Outline.json |
| MI_FontGlow_Outline_BlackBelt | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_UI | no | ui_umg_3d_materials | implementable_ui_approximate_effects | False/GNM_CULL_NONE | 0 | 861 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Font/MI_FontGlow_Outline_BlackBelt.json |
| MI_GKnight_Body01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1680 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_GKnight_Body01.json |
| MI_GKnight_Glove01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1696 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_GKnight_Glove01.json |
| MI_GKnight_Helmet01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1704 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_GKnight_Helmet01.json |
| MI_GKnight_Pants01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1692 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_GKnight_Pants01.json |
| MI_GKnight_sword01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1728 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_GKnight_sword01.json |
| MI_Goblet1 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1667 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Goblet1.json |
| MI_Godray | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 1007 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/MI_Godray.json |
| MI_Gold | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | yes | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_NONE | 1 | 1063 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/MI_Gold.json |
| MI_Gramophone01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1851 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Gramophone01.json |
| MI_Grape01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1695 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Grape01.json |
| MI_HourglassGlass01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1883 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassGlass01.json |
| MI_HourglassHolder01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1876 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassHolder01.json |
| MI_HourglassPoles01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1868 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassPoles01.json |
| MI_HourglassSand01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1563 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassSand01.json |
| MI_HourglassWood01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1874 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassWood01.json |
| MI_HourglassWoodenbase01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1923 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_HourglassWoodenbase01.json |
| MI_Ice | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 1 | 1394 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/MI_Ice.json |
| MI_KEY_I_00_SilverKey | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 902 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Key/MI_KEY_I_00_SilverKey.json |
| MI_KEY_I_01_GoldKey | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 892 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Key/MI_KEY_I_01_GoldKey.json |
| MI_KEY_I_02_GoddessKey | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 907 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Key/MI_KEY_I_02_GoddessKey.json |
| MI_Knife1 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1655 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Knife1.json |
| MI_Lamp01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1628 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Lamp01.json |
| MI_LightShaftCone_Event000 | MaterialInstanceConstant | BLEND_Additive | MSM_Unlit | MD_Surface | yes | additive_unlit_effects | high_for_state_approximate_for_falloff | False/GNM_CULL_NONE | 0 | 699 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/MI_LightShaftCone_Event000.json |
| MI_Locker01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1840 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Locker01.json |
| MI_Mat_Circle | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_BACK | 0 | 753 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Glass/MI_Mat_Circle.json |
| MI_Mirror | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1972 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Materials/MI_Mirror.json |
| MI_Mirror01_Frozen | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 936 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Mirror01_Frozen.json |
| MI_Orange01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1703 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Orange01.json |
| MI_OvalMirrorFrame | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2087 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Materials/MI_OvalMirrorFrame.json |
| MI_OverlayOutline_Focus_Glow | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 2691 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Focus_Glow.json |
| MI_OverlayOutline_Focus_Glow_Gray | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 837 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Focus_Glow_Gray.json |
| MI_OverlayOutline_Focus_Glow_Mirror | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 624 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Focus_Glow_Mirror.json |
| MI_OverlayOutline_Hint_SoulGlow_M2 | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 2259 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Hint_SoulGlow_M2.json |
| MI_OverlayOutline_Hint_SoulGlow_M2_Gray | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 718 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Hint_SoulGlow_M2_Gray.json |
| MI_OverlayOutline_Hint_SoulGlow_M2_Mirror | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | yes | translucent_unlit_effects | high_for_state_approximate_for_math | False/GNM_CULL_NONE | 0 | 624 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Hint_SoulGlow_M2_Mirror.json |
| MI_OverlayOutline_Red | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | yes | masked_unlit_cutouts | high_for_state_and_unlit | True/GNM_CULL_NONE | 0 | 760 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Red.json |
| MI_PP_LevelLook_L2 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 8294 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L2.json |
| MI_PP_LevelLook_L2_Search | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 802 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L2_Search.json |
| MI_PP_LevelLook_L3 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 9032 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L3.json |
| MI_PP_LevelLook_L3_Search | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 2461 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L3_Search.json |
| MI_PP_LevelLook_L4 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 9158 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L4.json |
| MI_PP_LevelLook_L4_Search | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 1552 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/LevelLook/MI_PP_LevelLook_L4_Search.json |
| MI_PP_SRSOutline | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 10509 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/MI_PP_SRSOutline.json |
| MI_PP_SRSOutline_Search | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 10358 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/MI_PP_SRSOutline_Search.json |
| MI_Parchment | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 1691 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Materials/MI_Parchment.json |
| MI_Pear01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1687 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Pear01.json |
| MI_Picture01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1627 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Picture01.json |
| MI_Picture02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1632 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Picture02.json |
| MI_Picture03 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1632 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Picture03.json |
| MI_Picture05 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1632 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Picture05.json |
| MI_Picture06 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1490 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Picture06.json |
| MI_Pillar01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1619 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Pillar01.json |
| MI_Pillararch01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2337 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Pillararch01.json |
| MI_Plastic_1 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 1 | 1021 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/MI_Plastic_1.json |
| MI_Plastic_Matte | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 1 | 1008 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/MI_Plastic_Matte.json |
| MI_Plastic_White | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | fab_pbr_default_lit | approximate_pbr_reconstruction | True/GNM_CULL_BACK | 0 | 846 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Fab_Asset/Dices/Materials/MI_Plastic_White.json |
| MI_Plum01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1687 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Plum01.json |
| MI_PostProcess_Drunk_00 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 763 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/MI_PostProcess_Drunk_00.json |
| MI_PostProcess_Drunk_01 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 767 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/MI_PostProcess_Drunk_01.json |
| MI_PostProcess_Drunk_02 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 639 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/MI_PostProcess_Drunk_02.json |
| MI_PostProcess_Drunk_03 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 837 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/MI_PostProcess_Drunk_03.json |
| MI_PostProcess_Drunk_04 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 634 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/Other/MI_PostProcess_Drunk_04.json |
| MI_SPECIALART_000 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1046 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_SPECIALART_000.json |
| MI_SPECIALART_010 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1046 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_SPECIALART_010.json |
| MI_SPECIALART_020 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1046 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_SPECIALART_020.json |
| MI_SPECIALART_Blank | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1145 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_SPECIALART_Blank.json |
| MI_SRS_BASE | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 3 | 1271 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_BASE.json |
| MI_SRS_BASE_CelShader | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 539 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/MI_SRS_BASE_CelShader.json |
| MI_SRS_BASE_Translucent | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | srs_material_attributes_translucent | approximate_reconstruction_required | False/GNM_CULL_BACK | 4 | 1755 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_BASE_Translucent.json |
| MI_SRS_Env_Door01 | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 993 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Door01.json |
| MI_SRS_Env_Lamp | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 993 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Lamp.json |
| MI_SRS_Env_Pillar01 | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1150 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Pillar01.json |
| MI_SRS_Env_Pillarach | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1178 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Pillarach.json |
| MI_SRS_Env_Shelf | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1128 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Shelf.json |
| MI_SRS_Env_ShelfFence | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1035 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_ShelfFence.json |
| MI_SRS_Env_Table | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1000 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Table.json |
| MI_SRS_Env_Wall01_Brick | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1171 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Wall01_Brick.json |
| MI_SRS_Env_Wall01_Concrete | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1186 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Wall01_Concrete.json |
| MI_SRS_Env_Wall01_Wood | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1149 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Env_Wall01_Wood.json |
| MI_SRS_InsufficientQuality_Fog_Warning | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_debug_calibration | blocked_no_postprocess_and_debug_only | False/GNM_CULL_NONE | 0 | 1070 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Misc/MI_SRS_InsufficientQuality_Fog_Warning.json |
| MI_SRS_InsufficientQuality_Warning | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_debug_calibration | blocked_no_postprocess_and_debug_only | False/GNM_CULL_NONE | 0 | 1050 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Misc/MI_SRS_InsufficientQuality_Warning.json |
| MI_SRS_ProjectSetting_Warning | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_debug_calibration | blocked_no_postprocess_and_debug_only | False/GNM_CULL_NONE | 0 | 503 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Materials/Private/Misc/MI_SRS_ProjectSetting_Warning.json |
| MI_SRS_Prop_Book_Blue | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1524 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Book_Blue.json |
| MI_SRS_Prop_Book_Red | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1524 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Book_Red.json |
| MI_SRS_Prop_Candle | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 2378 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Candle.json |
| MI_SRS_Prop_Dice20_Blue | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 2 | 1130 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Dice20_Blue.json |
| MI_SRS_Prop_Dice20_Gold | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 2 | 1152 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Dice20_Gold.json |
| MI_SRS_Prop_Dice_Black | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 2 | 1130 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Dice_Black.json |
| MI_SRS_Prop_Dice_White | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 2 | 1130 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Dice_White.json |
| MI_SRS_Prop_ItemStand1 | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 2 | 1591 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_ItemStand1.json |
| MI_SRS_Prop_Knife | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 2360 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Knife.json |
| MI_SRS_Prop_Knight_Body | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1521 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Knight_Body.json |
| MI_SRS_Prop_Knight_Glove | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1542 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Knight_Glove.json |
| MI_SRS_Prop_Knight_Helmet | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1553 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Knight_Helmet.json |
| MI_SRS_Prop_Knight_Pants | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1537 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Knight_Pants.json |
| MI_SRS_Prop_Sword | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1080 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Sword.json |
| MI_SRS_Prop_Syringe | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1568 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_Syringe.json |
| MI_SRS_Prop_TableMat | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 840 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_Prop_TableMat.json |
| MI_SRS_ScoreBoard | MaterialInstanceConstant | BLEND_Masked | MSM_DefaultLit | MD_Surface | no | srs_material_attributes_masked | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1143 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_ScoreBoard.json |
| MI_SRS_ScoreBoardTube | MaterialInstanceConstant | BLEND_TranslucentGreyTransmittance | MSM_Unlit | MD_Surface | no | srs_material_attributes_translucent | approximate_reconstruction_required | False/GNM_CULL_BACK | 0 | 1146 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/NewShader/MI_SRS_ScoreBoardTube.json |
| MI_Shelf01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1165 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Shelf01.json |
| MI_ShelfFence01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1327 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_ShelfFence01.json |
| MI_Sink01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1629 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Sink01.json |
| MI_Sink_details01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1693 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Sink_details01.json |
| MI_Sofa01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1662 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Sofa01.json |
| MI_SpotSource_Event000 | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 629 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/GodRay/MI_SpotSource_Event000.json |
| MI_SpriteMaterialMask | MaterialInstanceConstant | BLEND_Masked | MSM_Unlit | MD_Surface | yes | paper2d_sprite_flipbook | high_for_state_and_texture | True/GNM_CULL_NONE | 1 | 982 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Shared/BaseMaterial/MI_SpriteMaterialMask.json |
| MI_Table01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 2636 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Table01.json |
| MI_Tiles01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1942 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Tiles01.json |
| MI_Toilet01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1955 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Toilet01.json |
| MI_Toilet_Wall01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1907 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Toilet_Wall01.json |
| MI_TreasureBox01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1659 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_TreasureBox01.json |
| MI_Wall02 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1660 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Wall02.json |
| MI_Wall03 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1928 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_Wall03.json |
| MI_WallCandle01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 1 | 1872 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_WallCandle01.json |
| MI_WoodWall01 | MaterialInstanceConstant | BLEND_Opaque | MSM_DefaultLit | MD_Surface | no | adv_stylized_default_lit | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 1966 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Enviroment/Prop/Material/MI_WoodWall01.json |
| PP_FrostScreenFX | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 581 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/PP_FrostScreenFX.json |
| PP_GradientBG_Blue | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 820 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/AdvStylizedFramework/Materials/PP/PP_GradientBG_Blue.json |
| PP_RunSkill_Inst | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_PostProcess | no | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | False/GNM_CULL_NONE | 0 | 562 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/PostProcess/PP_RunSkill_Inst.json |
| bottlelight_Inst | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 850 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/bottlelight_Inst.json |
| bottlelight_InstSearch | MaterialInstanceConstant | BLEND_Opaque | MSM_Unlit | MD_Surface | no | unlit_opaque_props | approximate_reconstruction_required | True/GNM_CULL_BACK | 0 | 838 | - | materials/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/bottlelight_InstSearch.json |


For MaterialFunction rows, blend/shading/domain/GNM fields are those of the p79 function record when present; they carry no converted JSON payload. Exact UE material-graph bytecode/HLSL was not extracted (confirmed gap, section 12).

## 5. Referenced textures

The inventory joins every texture reference from materials, MICs, sprites and p79 to the texture inventory: **245 unique textures** are referenced, 238 have converted payloads (162,702,742 (162.70 MB)) and 7 are skipped in the texture inventory (unresolved: 0). The underlying texture inventory has 1138 entries (1128 extracted, 10 skipped).

| Reference role | Occurrences |
|---|---|
| p79_texture_ref | 614 |
| mic_texture_parameter | 278 |
| material_texture_parameter | 146 |
| material_referenced_default | 140 |


### 5.1 Referenced but skipped textures (runtime media helpers)

| Texture | Class | Status | Refs | Roles |
|---|---|---|---|---|
| /Game/Bacchus/Art/Character/Player/Media/T2DArray_Empty | Texture2DArray | skipped | 12 | {"material_referenced_default": 2, "material_texture_parameter": 4, "p79_texture_ref": 6} |
| /Game/Bacchus/Art/UI/Boot/MT_Boot_Fam | MediaTexture | skipped | 2 | {"mic_texture_parameter": 1, "p79_texture_ref": 1} |
| /Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video | MediaTexture | skipped | 6 | {"material_referenced_default": 1, "material_texture_parameter": 2, "p79_texture_ref": 3} |
| /Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_00 | MediaTexture | skipped | 7 | {"material_referenced_default": 1, "material_texture_parameter": 1, "mic_texture_parameter": 1, "p79_texture_ref": 4} |
| /Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_01 | MediaTexture | skipped | 7 | {"material_referenced_default": 2, "material_texture_parameter": 1, "p79_texture_ref": 4} |
| /Game/Bacchus/Movie/Event/MT_EventScript | MediaTexture | skipped | 5 | {"material_referenced_default": 1, "material_texture_parameter": 2, "p79_texture_ref": 2} |
| /Game/Bacchus/Movie/Logo/MP_Logo_Video | MediaTexture | skipped | 5 | {"material_referenced_default": 1, "material_texture_parameter": 2, "p79_texture_ref": 2} |


These are `MediaTexture` (live MediaPlayer output surfaces) and `Texture2DArray` entries; they have no standalone PNG payload and are resolved on PS4 through the media/video path, not as static textures.

### 5.2 Referenced converted textures

| Texture | Class | Format | Size | PNG bytes | Refs | Converted filename |
|---|---|---|---|---|---|---|
| /Engine/EngineMaterials/FlatNormal | Texture2D | PF_BC5 | 16x16 | 102 B | 32 | Engine/Content/EngineMaterials/FlatNormal.png |
| /Engine/EngineMaterials/Good64x64TilingNoiseHighFreq | Texture2D | PF_G8 | 64x64 | 4,241 (4.2 KB) | 6 | Engine/Content/EngineMaterials/Good64x64TilingNoiseHighFreq.png |
| /Engine/EngineResources/Black | Texture2D | PF_DXT1 | 32x32 | 119 B | 3 | Engine/Content/EngineResources/Black.png |
| /Engine/EngineResources/DefaultTexture | Texture2D | PF_DXT1 | 128x128 | 19,722 (19.7 KB) | 29 | Engine/Content/EngineResources/DefaultTexture.png |
| /Engine/EngineResources/WhiteSquareTexture | Texture2D | PF_DXT1 | 32x32 | 120 B | 14 | Engine/Content/EngineResources/WhiteSquareTexture.png |
| /Engine/Functions/Engine_MaterialFunctions02/ExampleContent/Textures/LowResBlurredNoise | Texture2D | PF_G8 | 64x64 | 2,070 (2.1 KB) | 4 | Engine/Content/Functions/Engine_MaterialFunctions02/ExampleContent/Textures/LowResBlurredNoise.png |
| /Engine/Functions/Engine_MaterialFunctions02/PivotPainter2/Black_1x1_EXR_Texture | Texture2D | PF_FloatRGBA | 1x1 | 84 B | 10 | Engine/Content/Functions/Engine_MaterialFunctions02/PivotPainter2/Black_1x1_EXR_Texture.png |
| /Game/_Fab/AdvStylizedFramework/Textures/Common/T_1x1_White | Texture2D | PF_B8G8R8A8 | 1x1 | 84 B | 16 | _Fab/AdvStylizedFramework/Textures/Common/T_1x1_White.png |
| /Game/_Fab/AdvStylizedFramework/Textures/Common/T_FakeReflection_Mask | Texture2D | PF_DXT1 | 256x256 | 17,729 (17.7 KB) | 34 | _Fab/AdvStylizedFramework/Textures/Common/T_FakeReflection_Mask.png |
| /Game/_Fab/AdvStylizedFramework/Textures/Common/T_ItemPlate | Texture2D | PF_DXT1 | 512x512 | 649,103 (649.1 KB) | 2 | _Fab/AdvStylizedFramework/Textures/Common/T_ItemPlate.png |
| /Game/_Fab/AdvStylizedFramework/Textures/Common/T_Pattern_11_Mask | Texture2D | PF_DXT1 | 1024x1024 | 10,692 (10.7 KB) | 2 | _Fab/AdvStylizedFramework/Textures/Common/T_Pattern_11_Mask.png |
| /Game/_Fab/AdvStylizedFramework/Textures/Common/T_Pattern_Wave_Normal | Texture2D | PF_BC5 | 32x32 | 622 B | 2 | _Fab/AdvStylizedFramework/Textures/Common/T_Pattern_Wave_Normal.png |
| /Game/_Fab/AnimeAuraVFX/Curves/CA_Default | CurveLinearColorAtlas | PF_FloatRGBA | 256x1 | 270 B | 10 | _Fab/AnimeAuraVFX/Curves/CA_Default.png |
| /Game/_Fab/ExampleContent/Effects/Textures/T_WaterNormal | Texture2D | PF_BC5 | 128x128 | 26,943 (26.9 KB) | 5 | _Fab/ExampleContent/Effects/Textures/T_WaterNormal.png |
| /Game/_Fab/GKnight/Textures/Body/T_GothicKnight_Body_D | Texture2D | PF_DXT1 | 1024x1024 | 931,276 (931.3 KB) | 4 | _Fab/GKnight/Textures/Body/T_GothicKnight_Body_D.png |
| /Game/_Fab/GKnight/Textures/Body/T_GothicKnight_Body_N | Texture2D | PF_BC5 | 1024x1024 | 1,235,532 (1.24 MB) | 4 | _Fab/GKnight/Textures/Body/T_GothicKnight_Body_N.png |
| /Game/_Fab/GKnight/Textures/Gloves/T_GothicKnight_Glove_D | Texture2D | PF_DXT1 | 1024x1024 | 796,305 (796.3 KB) | 4 | _Fab/GKnight/Textures/Gloves/T_GothicKnight_Glove_D.png |
| /Game/_Fab/GKnight/Textures/Gloves/T_GothicKnight_Glove_N | Texture2D | PF_BC5 | 1024x1024 | 935,248 (935.2 KB) | 4 | _Fab/GKnight/Textures/Gloves/T_GothicKnight_Glove_N.png |
| /Game/_Fab/GKnight/Textures/Helmet/T_GothicKnight_Helmet_D | Texture2D | PF_DXT1 | 1024x1024 | 576,983 (577.0 KB) | 4 | _Fab/GKnight/Textures/Helmet/T_GothicKnight_Helmet_D.png |
| /Game/_Fab/GKnight/Textures/Helmet/T_GothicKnight_Helmet_N | Texture2D | PF_BC5 | 1024x1024 | 826,883 (826.9 KB) | 4 | _Fab/GKnight/Textures/Helmet/T_GothicKnight_Helmet_N.png |
| /Game/_Fab/GKnight/Textures/Pants/T_GothicKnight_Pants_D | Texture2D | PF_DXT1 | 1024x1024 | 1,084,677 (1.08 MB) | 4 | _Fab/GKnight/Textures/Pants/T_GothicKnight_Pants_D.png |
| /Game/_Fab/GKnight/Textures/Pants/T_GothicKnight_Pants_N | Texture2D | PF_BC5 | 1024x1024 | 1,201,348 (1.20 MB) | 4 | _Fab/GKnight/Textures/Pants/T_GothicKnight_Pants_N.png |
| /Game/_Fab/GKnight/Textures/WP_GothicSword/T_GothicKnight_Sword_D | Texture2D | PF_DXT1 | 512x2048 | 402,941 (402.9 KB) | 4 | _Fab/GKnight/Textures/WP_GothicSword/T_GothicKnight_Sword_D.png |
| /Game/_Fab/GKnight/Textures/WP_GothicSword/T_GothicKnight_Sword_N | Texture2D | PF_BC5 | 512x2048 | 735,496 (735.5 KB) | 2 | _Fab/GKnight/Textures/WP_GothicSword/T_GothicKnight_Sword_N.png |
| /Game/_Fab/MagicPotion/Textures/T_MagicPotion_BaseColor | Texture2D | PF_DXT5 | 1024x1024 | 756,725 (756.7 KB) | 5 | _Fab/MagicPotion/Textures/T_MagicPotion_BaseColor.png |
| /Game/_Fab/MagicPotion/Textures/T_MagicPotion_Emissive | Texture2D | PF_DXT1 | 1024x1024 | 202,462 (202.5 KB) | 5 | _Fab/MagicPotion/Textures/T_MagicPotion_Emissive.png |
| /Game/_Fab/MagicPotion/Textures/T_MagicPotion_OcclusionRoughnessMetallic | Texture2D | PF_DXT1 | 1024x1024 | 835,793 (835.8 KB) | 4 | _Fab/MagicPotion/Textures/T_MagicPotion_OcclusionRoughnessMetallic.png |
| /Game/_Fab/ScreenFX/Essentials/Textures/Frost/T_Frost | Texture2D | PF_DXT1 | 3840x2160 | 11,041,545 (11.04 MB) | 10 | _Fab/ScreenFX/Essentials/Textures/Frost/T_Frost.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient | Texture2D | PF_B8G8R8A8 | 512x1 | 99 B | 87 | _Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_Smooth | Texture2D | PF_G8 | 512x1 | 102 B | 22 | _Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_Smooth.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_SmoothFlipped | Texture2D | PF_B8G8R8A8 | 512x1 | 125 B | 16 | _Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_SmoothFlipped.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_Stripes2 | Texture2D | PF_G8 | 512x1 | 88 B | 10 | _Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_Stripes2.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Misc/T_calibration_mode_instructions_srs | Texture2D | PF_B8G8R8A8 | 572x413 | 39,338 (39.3 KB) | 5 | _Fab/StylizedRenderingSystem/Textures/Misc/T_calibration_mode_instructions_srs.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Misc/T_incorrect_project_setting_warning | Texture2D | PF_DXT5 | 572x264 | 46,823 (46.8 KB) | 6 | _Fab/StylizedRenderingSystem/Textures/Misc/T_incorrect_project_setting_warning.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Misc/T_insufficient_quality_setting_fog_warning | Texture2D | PF_B8G8R8A8 | 572x241 | 35,212 (35.2 KB) | 2 | _Fab/StylizedRenderingSystem/Textures/Misc/T_insufficient_quality_setting_fog_warning.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Misc/T_insufficient_quality_setting_warning | Texture2D | PF_B8G8R8A8 | 572x241 | 36,652 (36.7 KB) | 2 | _Fab/StylizedRenderingSystem/Textures/Misc/T_insufficient_quality_setting_warning.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Patterns/T_SRS_P_GridLines | Texture2D | PF_DXT1 | 128x128 | 11,143 (11.1 KB) | 2 | _Fab/StylizedRenderingSystem/Textures/Patterns/T_SRS_P_GridLines.png |
| /Game/_Fab/StylizedRenderingSystem/Textures/Patterns/T_SRS_P_NoPattern | Texture2D | PF_DXT1 | 16x16 | 102 B | 35 | _Fab/StylizedRenderingSystem/Textures/Patterns/T_SRS_P_NoPattern.png |
| /Game/_Fab/ToonShader/Textures/T_CloudNoise | Texture2D | PF_DXT1 | 1024x1024 | 1,089,587 (1.09 MB) | 5 | _Fab/ToonShader/Textures/T_CloudNoise.png |
| /Game/Bacchus/Art/bb3894f3e9c831c2 | Texture2D | PF_DXT5 | 1920x1080 | 414,815 (414.8 KB) | 4 | Bacchus/Art/bb3894f3e9c831c2.png |
| /Game/Bacchus/Art/Effect/Glass/T_MAT_CIRCLE | Texture2D | PF_DXT5 | 800x800 | 19,282 (19.3 KB) | 5 | Bacchus/Art/Effect/Glass/T_MAT_CIRCLE.png |
| /Game/Bacchus/Art/Effect/Smoke/T_DrinkDeck_Smoke | Texture2D | PF_DXT5 | 512x512 | 178,502 (178.5 KB) | 4 | Bacchus/Art/Effect/Smoke/T_DrinkDeck_Smoke.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Base_color | Texture2D | PF_DXT1 | 1024x1024 | 6,522 (6.5 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Base_color.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Metallic | Texture2D | PF_DXT1 | 1024x1024 | 6,520 (6.5 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Metallic.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Mixed_AO | Texture2D | PF_DXT1 | 1024x1024 | 431,681 (431.7 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Mixed_AO.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Normal_DirectX | Texture2D | PF_BC5 | 1024x1024 | 14,002 (14.0 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Normal_DirectX.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 851,494 (851.5 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/bottle_pack/Textures/T_bottles_2_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Dices/Textures/T_FireNoise_Mask | Texture2D | PF_DXT1 | 512x512 | 226,740 (226.7 KB) | 12 | Bacchus/Art/Enviroment/Fab_Asset/Dices/Textures/T_FireNoise_Mask.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Dices/Textures/T_Plastic_Normal | Texture2D | PF_BC5 | 256x256 | 182,202 (182.2 KB) | 6 | Bacchus/Art/Enviroment/Fab_Asset/Dices/Textures/T_Plastic_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_Mirror_baseColor | Texture2D | PF_DXT1 | 1024x1024 | 6,520 (6.5 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_Mirror_baseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_Mirror_normal | Texture2D | PF_BC5 | 1024x1024 | 146,805 (146.8 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_Mirror_normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_OvalMirrorFrame_baseColor | Texture2D | PF_DXT1 | 1024x1024 | 869,486 (869.5 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_OvalMirrorFrame_baseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_OvalMirrorFrame_normal | Texture2D | PF_BC5 | 1024x1024 | 1,309,129 (1.31 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/OvalMirrorFrame/Textures/T_OvalMirrorFrame_usdz_OvalMirrorFrame_normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 840,329 (840.3 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,293,293 (1.29 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_OcclusionRoughnessMetallic | Texture2D | PF_DXT1 | 1024x1024 | 737,609 (737.6 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_1-5_OcclusionRoughnessMetallic.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 863,211 (863.2 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_Normal | Texture2D | PF_BC5 | 1024x1024 | 998,642 (998.6 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_OcclusionRoughnessMetallic | Texture2D | PF_DXT1 | 1024x1024 | 581,204 (581.2 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/StylizedMushrooms/Textures/Texture_UE4_Mushrooms_6-10_Textures_OcclusionRoughnessMetallic.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Base_color | Texture2D | PF_DXT1 | 1024x1024 | 1,089,136 (1.09 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Base_color.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Normal_DirectX | Texture2D | PF_BC5 | 1024x1024 | 1,464,615 (1.46 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Normal_DirectX.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 788,129 (788.1 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_14_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Base_color | Texture2D | PF_DXT1 | 1024x1024 | 1,223,678 (1.22 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Base_color.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Normal_DirectX | Texture2D | PF_BC5 | 1024x1024 | 1,546,177 (1.55 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Normal_DirectX.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 749,616 (749.6 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Bone_1_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_AO | Texture2D | PF_DXT1 | 1024x1024 | 586,211 (586.2 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_AO.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,191,580 (1.19 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,602,086 (1.60 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 359,838 (359.8 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldobay_Mid_2K_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_AO | Texture2D | PF_DXT1 | 1024x1024 | 638,228 (638.2 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_AO.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,010,019 (1.01 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,687,457 (1.69 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 281,672 (281.7 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wldodgk_Mid_2K_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_AO | Texture2D | PF_DXT1 | 1024x1024 | 546,334 (546.3 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_AO.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,154,168 (1.15 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,585,025 (1.59 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 393,797 (393.8 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleheey_Mid_2K_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_AO | Texture2D | PF_DXT1 | 1024x1024 | 585,650 (585.6 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_AO.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,093,003 (1.09 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,553,281 (1.55 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_Roughness | Texture2D | PF_DXT1 | 1024x1024 | 285,522 (285.5 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Book_wleidix_Mid_2K_Roughness.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Old_British_Empire_Coins_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,380,135 (1.38 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Old_British_Empire_Coins_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Old_British_Empire_Coins_Normal_OpenGL | Texture2D | PF_BC5 | 1024x1024 | 1,698,709 (1.70 MB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Old_British_Empire_Coins_Normal_OpenGL.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Syringe_low_Syringe_Mat_BaseColor | Texture2D | PF_DXT1 | 1024x1024 | 1,216,904 (1.22 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Syringe_low_Syringe_Mat_BaseColor.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/Texture/Syringe_low_Syringe_Mat_Normal | Texture2D | PF_BC5 | 1024x1024 | 1,113,582 (1.11 MB) | 7 | Bacchus/Art/Enviroment/Fab_Asset/Texture/Syringe_low_Syringe_Mat_Normal.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_C | Texture2D | PF_DXT1 | 1024x1024 | 786,298 (786.3 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_N | Texture2D | PF_BC5 | 1024x1024 | 1,487,517 (1.49 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_ORM | Texture2D | PF_DXT1 | 1024x1024 | 443,651 (443.7 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Broom_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_C | Texture2D | PF_DXT1 | 1024x1024 | 323,481 (323.5 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_N | Texture2D | PF_BC5 | 1024x1024 | 6,552 (6.6 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_ORM | Texture2D | PF_DXT1 | 1024x1024 | 484,916 (484.9 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle1_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_C | Texture2D | PF_DXT1 | 1024x1024 | 311,951 (312.0 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_N | Texture2D | PF_BC5 | 1024x1024 | 6,608 (6.6 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_ORM | Texture2D | PF_DXT1 | 1024x1024 | 411,335 (411.3 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle2_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_C | Texture2D | PF_DXT1 | 1024x1024 | 475,961 (476.0 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_N | Texture2D | PF_BC5 | 1024x1024 | 854,486 (854.5 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_ORM | Texture2D | PF_DXT1 | 1024x1024 | 636,857 (636.9 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Candle7_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_C | Texture2D | PF_DXT1 | 1024x1024 | 869,194 (869.2 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_N | Texture2D | PF_BC5 | 1024x1024 | 1,611,339 (1.61 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_ORM | Texture2D | PF_DXT1 | 1024x1024 | 939,773 (939.8 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Cauldron2_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_C | Texture2D | PF_DXT1 | 1024x1024 | 976,001 (976.0 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_N | Texture2D | PF_BC5 | 1024x1024 | 1,677,356 (1.68 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_ORM | Texture2D | PF_DXT1 | 1024x1024 | 130,491 (130.5 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Chest1_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_C | Texture2D | PF_DXT1 | 1024x1024 | 551,591 (551.6 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_N | Texture2D | PF_BC5 | 1024x1024 | 1,593,450 (1.59 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_ORM | Texture2D | PF_DXT1 | 1024x1024 | 1,132,206 (1.13 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Goblet1_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_C | Texture2D | PF_DXT1 | 1024x1024 | 919,662 (919.7 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_N | Texture2D | PF_BC5 | 1024x1024 | 544,878 (544.9 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_ORM | Texture2D | PF_DXT1 | 1024x1024 | 676,329 (676.3 KB) | 4 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Knife1_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_C | Texture2D | PF_DXT1 | 1024x1024 | 885,073 (885.1 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_N | Texture2D | PF_BC5 | 1024x1024 | 2,339,162 (2.34 MB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_ORM | Texture2D | PF_DXT1 | 1024x1024 | 445,607 (445.6 KB) | 2 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_Parchment_ORM.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_C | Texture2D | PF_DXT1 | 1024x1024 | 6,520 (6.5 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_C.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_N | Texture2D | PF_BC5 | 1024x1024 | 6,519 (6.5 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_N.png |
| /Game/Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_ORM | Texture2D | PF_DXT1 | 1024x1024 | 6,520 (6.5 KB) | 5 | Bacchus/Art/Enviroment/Fab_Asset/TortureFurnitureProps/Textures/T_PlaceHolder_ORM.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Apple01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,002,122 (1.00 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Apple01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Apple01_N | Texture2D | PF_BC5 | 1024x1024 | 891,950 (892.0 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Apple01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Banana01_C | Texture2D | PF_DXT1 | 1024x1024 | 341,735 (341.7 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Banana01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Banana01_N | Texture2D | PF_BC5 | 1024x1024 | 759,256 (759.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Banana01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Banana02_C | Texture2D | PF_DXT1 | 1024x1024 | 234,798 (234.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Banana02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Banana02_N | Texture2D | PF_BC5 | 1024x1024 | 608,275 (608.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Banana02_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Board01_C | Texture2D | PF_DXT5 | 1024x1024 | 637,542 (637.5 KB) | 6 | Bacchus/Art/Enviroment/Prop/Texture/T_Board01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_BoardLiquid_FlowNoise | Texture2D | PF_DXT1 | 256x256 | 33,282 (33.3 KB) | 9 | Bacchus/Art/Enviroment/Prop/Texture/T_BoardLiquid_FlowNoise.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Bowl01_C | Texture2D | PF_DXT1 | 1024x1024 | 236,815 (236.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Bowl01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Bowl01_N | Texture2D | PF_BC5 | 1024x1024 | 694,105 (694.1 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Bowl01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_BrickWall01_C | Texture2D | PF_DXT1 | 1024x1024 | 738,951 (739.0 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_BrickWall01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_BrickWall01_N | Texture2D | PF_BC5 | 1024x1024 | 2,261,330 (2.26 MB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_BrickWall01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceiling02_C | Texture2D | PF_DXT1 | 1024x1024 | 1,296,656 (1.30 MB) | 6 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceiling02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceiling02_N | Texture2D | PF_BC5 | 1024x1024 | 1,685,564 (1.69 MB) | 6 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceiling02_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingarch01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,090,822 (1.09 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingarch01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingarch01_N | Texture2D | PF_BC5 | 1024x1024 | 1,918,493 (1.92 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingarch01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingbeam01_C | Texture2D | PF_DXT1 | 1024x1024 | 748,507 (748.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingbeam01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingbeam01_N | Texture2D | PF_BC5 | 1024x1024 | 779,467 (779.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Ceilingbeam01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_CenterLowBottle_Front01 | Texture2D | PF_DXT5 | 1024x1024 | 249,580 (249.6 KB) | 5 | Bacchus/Art/Enviroment/Prop/Texture/T_CenterLowBottle_Front01.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ChainShelf01_C | Texture2D | PF_DXT1 | 1024x1024 | 412,675 (412.7 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_ChainShelf01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ChainShelf01_N | Texture2D | PF_BC5 | 1024x1024 | 447,325 (447.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_ChainShelf01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,204,961 (1.20 MB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall02_C | Texture2D | PF_DXT1 | 1024x1024 | 691,029 (691.0 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall02_N | Texture2D | PF_BC5 | 1024x1024 | 148,629 (148.6 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_ConcreteWall02_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Counterchair01_C | Texture2D | PF_DXT1 | 1024x1024 | 383,343 (383.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Counterchair01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Counterchair01_N | Texture2D | PF_BC5 | 1024x1024 | 323,251 (323.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Counterchair01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Door01_C | Texture2D | PF_DXT1 | 1024x1024 | 385,960 (386.0 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Door01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Door01_N | Texture2D | PF_BC5 | 1024x1024 | 374,194 (374.2 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Door01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Door02_C | Texture2D | PF_DXT1 | 1024x1024 | 512,638 (512.6 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Door02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Door02_N | Texture2D | PF_BC5 | 1024x1024 | 853,262 (853.3 KB) | 6 | Bacchus/Art/Enviroment/Prop/Texture/T_Door02_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Door03_C | Texture2D | PF_DXT1 | 1024x1024 | 240,296 (240.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Door03_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Floor01_C | Texture2D | PF_DXT1 | 1024x1024 | 7,607 (7.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Floor01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Gramophone01_C | Texture2D | PF_DXT1 | 1024x1024 | 786,292 (786.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Gramophone01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Gramophone01_N | Texture2D | PF_BC5 | 1024x1024 | 1,111,478 (1.11 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Gramophone01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Grape01_C | Texture2D | PF_DXT1 | 1024x1024 | 513,460 (513.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Grape01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Grape01_N | Texture2D | PF_BC5 | 1024x1024 | 161,777 (161.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Grape01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassGlass01_C | Texture2D | PF_DXT1 | 1024x1024 | 6,522 (6.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassGlass01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassGlass01_N | Texture2D | PF_BC5 | 1024x1024 | 701,914 (701.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassGlass01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassHolder01_C | Texture2D | PF_DXT1 | 1024x1024 | 559,761 (559.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassHolder01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassHolder01_N | Texture2D | PF_BC5 | 1024x1024 | 12,048 (12.0 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassHolder01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassPoles01_C | Texture2D | PF_DXT1 | 1024x1024 | 423,996 (424.0 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassPoles01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassPoles01_N | Texture2D | PF_BC5 | 1024x1024 | 6,815 (6.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassPoles01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassSand01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,119,742 (1.12 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassSand01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassSand01_N | Texture2D | PF_BC5 | 1024x1024 | 1,980,062 (1.98 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassSand01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWood01_C | Texture2D | PF_DXT1 | 1024x1024 | 482,679 (482.7 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWood01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWood01_N | Texture2D | PF_BC5 | 1024x1024 | 7,861 (7.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWood01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWoodenbase01_C | Texture2D | PF_DXT1 | 1024x1024 | 482,579 (482.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWoodenbase01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWoodenbase01_N | Texture2D | PF_BC5 | 1024x1024 | 6,870 (6.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_HourglassWoodenbase01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Lamp01_C | Texture2D | PF_DXT1 | 1024x1024 | 600,454 (600.5 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Lamp01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Lamp01_N | Texture2D | PF_BC5 | 1024x1024 | 416,795 (416.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Lamp01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Locker01_C | Texture2D | PF_DXT1 | 1024x1024 | 648,091 (648.1 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Locker01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Locker01_N | Texture2D | PF_BC5 | 1024x1024 | 831,793 (831.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Locker01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_MAT_BASE | Texture2D | PF_DXT1 | 2160x792 | 1,522,926 (1.52 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_MAT_BASE.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_MI_Candle01_C | Texture2D | PF_DXT1 | 512x512 | 31,801 (31.8 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_MI_Candle01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_MI_Candle01_N | Texture2D | PF_BC5 | 512x512 | 232,079 (232.1 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_MI_Candle01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Orange01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,351,349 (1.35 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Orange01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Orange01_N | Texture2D | PF_BC5 | 1024x1024 | 1,982,742 (1.98 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Orange01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pear01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,038,104 (1.04 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Pear01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pear01_N | Texture2D | PF_BC5 | 1024x1024 | 1,530,198 (1.53 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Pear01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,098,215 (1.10 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture01_N | Texture2D | PF_BC5 | 1024x1024 | 929,403 (929.4 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture02_C | Texture2D | PF_DXT1 | 1024x1024 | 1,198,964 (1.20 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture02_N | Texture2D | PF_BC5 | 1024x1024 | 1,427,968 (1.43 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture02_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture03_C | Texture2D | PF_DXT1 | 1024x1024 | 1,174,417 (1.17 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture03_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture03_N | Texture2D | PF_BC5 | 1024x1024 | 1,067,554 (1.07 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture03_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture05_C | Texture2D | PF_DXT1 | 1024x1024 | 793,213 (793.2 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture05_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture05_N | Texture2D | PF_BC5 | 1024x1024 | 1,095,908 (1.10 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture05_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture06_C | Texture2D | PF_DXT1 | 1024x1024 | 1,119,232 (1.12 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture06_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Picture06_N | Texture2D | PF_BC5 | 1024x1024 | 1,206,735 (1.21 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Picture06_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pillar01_C | Texture2D | PF_DXT1 | 1024x1024 | 528,548 (528.5 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Pillar01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pillar01_N | Texture2D | PF_BC5 | 1024x1024 | 836,229 (836.2 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Pillar01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pillararch01_C | Texture2D | PF_DXT1 | 1024x1024 | 241,949 (241.9 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Pillararch01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Pillararch01_N | Texture2D | PF_BC5 | 1024x1024 | 432,252 (432.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Pillararch01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Plum01_C | Texture2D | PF_DXT1 | 1024x1024 | 601,632 (601.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Plum01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Plum01_N | Texture2D | PF_BC5 | 1024x1024 | 370,666 (370.7 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Plum01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Shelf01_C | Texture2D | PF_DXT1 | 1024x1024 | 422,139 (422.1 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Shelf01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_ShelfFence01_C | Texture2D | PF_DXT1 | 1024x1024 | 357,004 (357.0 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_ShelfFence01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sink01_C | Texture2D | PF_DXT1 | 1024x1024 | 637,242 (637.2 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sink01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sink01_N | Texture2D | PF_BC5 | 1024x1024 | 6,590 (6.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sink01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sink_details01_C | Texture2D | PF_DXT1 | 1024x1024 | 345,181 (345.2 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sink_details01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sink_details01_N | Texture2D | PF_BC5 | 1024x1024 | 660,390 (660.4 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sink_details01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sofa01_C | Texture2D | PF_DXT1 | 1024x1024 | 287,140 (287.1 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sofa01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Sofa01_N | Texture2D | PF_BC5 | 1024x1024 | 1,489,209 (1.49 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Sofa01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_000 | Texture2D | PF_DXT1 | 1920x1080 | 2,431,526 (2.43 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_000.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_010 | Texture2D | PF_DXT1 | 1920x1080 | 2,269,321 (2.27 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_010.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_020 | Texture2D | PF_DXT1 | 1920x1080 | 2,616,264 (2.62 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_SPECIALART_020.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Table01_C | Texture2D | PF_DXT1 | 1024x1024 | 402,935 (402.9 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_Table01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Table01_N | Texture2D | PF_BC5 | 1024x1024 | 463,914 (463.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Table01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Tiles01_C | Texture2D | PF_DXT1 | 1024x1024 | 299,625 (299.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Tiles01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Tiles01_N | Texture2D | PF_BC5 | 1024x1024 | 781,560 (781.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Tiles01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Toilet01_C | Texture2D | PF_DXT1 | 1024x1024 | 15,915 (15.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Toilet01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Toilet01_N | Texture2D | PF_BC5 | 1024x1024 | 578,365 (578.4 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Toilet01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Toilet_Wall01_C | Texture2D | PF_DXT1 | 1024x1024 | 927,906 (927.9 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Toilet_Wall01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Toilet_Wall01_N | Texture2D | PF_BC5 | 1024x1024 | 6,519 (6.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Toilet_Wall01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_TreasureBox01_C | Texture2D | PF_DXT1 | 1024x1024 | 707,269 (707.3 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_TreasureBox01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_TreasureBox01_N | Texture2D | PF_BC5 | 1024x1024 | 885,438 (885.4 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_TreasureBox01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_Wall02_C | Texture2D | PF_DXT1 | 1024x1024 | 967,517 (967.5 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_Wall02_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_WallCandle01_C | Texture2D | PF_DXT1 | 1024x1024 | 1,073,755 (1.07 MB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_WallCandle01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_WallCandle01_N | Texture2D | PF_BC5 | 1024x1024 | 743,591 (743.6 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_WallCandle01_N.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_WoodWall01_C | Texture2D | PF_DXT1 | 1024x1024 | 239,978 (240.0 KB) | 4 | Bacchus/Art/Enviroment/Prop/Texture/T_WoodWall01_C.png |
| /Game/Bacchus/Art/Enviroment/Prop/Texture/T_WoodWall01_N | Texture2D | PF_BC5 | 1024x1024 | 649,147 (649.1 KB) | 2 | Bacchus/Art/Enviroment/Prop/Texture/T_WoodWall01_N.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Blobs_L4 | Texture2D | PF_B8G8R8A8 | 480x270 | 156,801 (156.8 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Blobs_L4.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Grain | Texture2D | PF_G8 | 1024x1024 | 538,836 (538.8 KB) | 21 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Grain.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_Identity | Texture2D | PF_B8G8R8A8 | 512x512 | 2,425 (2.4 KB) | 6 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_Identity.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L2_BG | Texture2D | PF_B8G8R8A8 | 512x512 | 2,573 (2.6 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L2_BG.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L2_Fam | Texture2D | PF_B8G8R8A8 | 512x512 | 2,573 (2.6 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L2_Fam.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L3_BG | Texture2D | PF_B8G8R8A8 | 512x512 | 2,508 (2.5 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L3_BG.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L3_Fam | Texture2D | PF_B8G8R8A8 | 512x512 | 2,484 (2.5 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L3_Fam.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L4_BG | Texture2D | PF_B8G8R8A8 | 512x512 | 76,190 (76.2 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L4_BG.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L4_Fam | Texture2D | PF_B8G8R8A8 | 512x512 | 54,674 (54.7 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_LUT_L4_Fam.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Screen_L3 | Texture2D | PF_G8 | 480x270 | 15,416 (15.4 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Screen_L3.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Smoke_L2 | Texture2D | PF_BC7 | 960x540 | 254,267 (254.3 KB) | 30 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Smoke_L2.png |
| /Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Smoke_L3 | Texture2D | PF_BC7 | 960x540 | 257,579 (257.6 KB) | 3 | Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Smoke_L3.png |
| /Game/Bacchus/Art/PostProcess/Noise/T2D_ColorNoise | Texture2DArray | PF_DXT1 | 1280x720 | 1,788,655 (1.79 MB) | 4 | Bacchus/Art/PostProcess/Noise/T2D_ColorNoise/layer_000.png |
| /Game/Bacchus/Art/Prop/Drink/Texture/T_BOTTLE_Aura | Texture2D | PF_DXT5 | 1500x1500 | 372,781 (372.8 KB) | 5 | Bacchus/Art/Prop/Drink/Texture/T_BOTTLE_Aura.png |
| /Game/Bacchus/Art/Prop/Key/T_KEY_I_00_SilverKey | Texture2D | PF_DXT5 | 900x1600 | 91,655 (91.7 KB) | 4 | Bacchus/Art/Prop/Key/T_KEY_I_00_SilverKey.png |
| /Game/Bacchus/Art/Prop/Key/T_KEY_I_01_GoldKey | Texture2D | PF_DXT5 | 900x1600 | 108,016 (108.0 KB) | 4 | Bacchus/Art/Prop/Key/T_KEY_I_01_GoldKey.png |
| /Game/Bacchus/Art/Prop/Key/T_KEY_I_02_GoddessKey | Texture2D | PF_DXT5 | 900x1600 | 149,298 (149.3 KB) | 2 | Bacchus/Art/Prop/Key/T_KEY_I_02_GoddessKey.png |
| /Game/Bacchus/Art/Prop/Skill/BurnFX/T_FireNoise | Texture2D | PF_B8G8R8A8 | 256x256 | 122,728 (122.7 KB) | 5 | Bacchus/Art/Prop/Skill/BurnFX/T_FireNoise.png |
| /Game/Bacchus/Art/Shared/BaseMaterial/FILTER_FAM_Light | Texture2D | PF_DXT5 | 3840x2160 | 74,393 (74.4 KB) | 6 | Bacchus/Art/Shared/BaseMaterial/FILTER_FAM_Light.png |
| /Game/Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_060_Wave | Texture2D | PF_BC7 | 3584x2048 | 821,149 (821.1 KB) | 6 | Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_060_Wave.png |
| /Game/Bacchus/Gameplay/MainGame/Other/T_DrunkPostProcessMask | Texture2D | PF_DXT1 | 3840x2160 | 772,647 (772.6 KB) | 5 | Bacchus/Gameplay/MainGame/Other/T_DrunkPostProcessMask.png |
| /Paper2D/PlaceholderTextures/DummySpriteTexture | Texture2D | PF_DXT5 | 128x128 | 3,951 (4.0 KB) | 37 | Engine/Plugins/2D/Paper2D/Content/PlaceholderTextures/DummySpriteTexture.png |


## 6. Flipbooks (74 PaperFlipbook assets)

All 74 cooked `PaperFlipbook` assets match `analysis/flipbooks/flipbook_manifest.json` (74 entries, 0 cross-check failures) and the 74 raw `PaperFlipbook` exports. Each has an animated WebP payload in the models cache (74 converted, 138,630,354 (138.63 MB)), sourced from 1762 frames across 77 atlas pages (1,495,966,620 (1.50 GB) of original atlas bytes).

| Flipbook metric | Value |
|---|---|
| Groups | {"fam": 61, "ui": 13} |
| Categories | {"effect_fire": 3, "effect_trick": 5, "fam_character": 15, "fam_event_010": 6, "fam_trick": 9, "ghost": 13, "ghost_menu": 13, "prop_coinflip": 5, "prop_glass": 4, "rabbit": 1} |
| FPS histogram | {"12/1": 2, "15/1": 9, "24/1": 61, "40/1": 1, "60/1": 1} |
| Frames total | 1762 |
| Unique frame pixel hashes | 624 |
| Atlas pages / bytes | 77 / 1,495,966,620 (1.50 GB) |
| Loop true / false | 37 / 37 |
| WebP payloads | 74 (138,630,354 (138.63 MB)) |


First frame group/category split shows Fam character/event animation versus UI ghost/menu, effects, props and rabbit flipbooks; the WebP files are the real converted frame sequences (frame rectangle, canvas, fps rational and loop flag preserved per asset).

| Flipbook | Group | Category | Frames | FPS | Loop | Duration ms | Atlas/canvas | WebP bytes | WebP output |
|---|---|---|---|---|---|---|---|---|---|
| FP_FAM_RESULT_A_TYPEA_01_BACK | fam | fam_character | 20 | 24 (24/1) | yes | 833 | 1920x1080 | 1,504,580 (1.50 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEA_01_BACK.webp |
| FP_FAM_RESULT_A_TYPEA_01_FRONT | fam | fam_character | 20 | 24 (24/1) | yes | 833 | 1920x1080 | 1,294,686 (1.29 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEA_01_FRONT.webp |
| FP_FAM_RESULT_A_TYPEB_01_BACK | fam | fam_character | 20 | 15 (15/1) | yes | 1333 | 1920x1080 | 1,538,702 (1.54 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEB_01_BACK.webp |
| FP_FAM_RESULT_A_TYPEB_01_FRONT | fam | fam_character | 20 | 15 (15/1) | yes | 1333 | 1920x1080 | 1,317,714 (1.32 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEB_01_FRONT.webp |
| FP_FAM_RESULT_A_TYPEC_01_BACK | fam | fam_character | 4 | 15 (15/1) | yes | 267 | 1920x1080 | 302,086 (302.1 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEC_01_BACK.webp |
| FP_FAM_RESULT_A_TYPEC_01_FRONT | fam | fam_character | 4 | 15 (15/1) | yes | 267 | 1920x1080 | 261,728 (261.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEC_01_FRONT.webp |
| PF_COINFLIP_A_1212 | fam | prop_coinflip | 18 | 24 (24/1) | no | 750 | 1000x1000 | 447,728 (447.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/CoinFlip/Animation/PF_COINFLIP_A_1212.webp |
| PF_COINFLIP_A_1212_0 | fam | prop_coinflip | 18 | 60 (60/1) | no | 300 | 1000x1000 | 447,728 (447.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/CoinFlip/Animation/PF_COINFLIP_A_1212_0.webp |
| PF_COINFLIP_A_1212_1 | fam | prop_coinflip | 18 | 40 (40/1) | no | 450 | 1000x1000 | 447,728 (447.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/CoinFlip/Animation/PF_COINFLIP_A_1212_1.webp |
| PF_COINFLIP_A_1212_2 | fam | prop_coinflip | 18 | 24 (24/1) | no | 750 | 1000x1000 | 447,728 (447.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/CoinFlip/Animation/PF_COINFLIP_A_1212_2.webp |
| PF_COINFLIP_A_1212_3 | fam | prop_coinflip | 18 | 12 (12/1) | no | 1500 | 1000x1000 | 447,728 (447.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/CoinFlip/Animation/PF_COINFLIP_A_1212_3.webp |
| PF_FAM_CHEERS_A_TYPEA | fam | fam_character | 24 | 24 (24/1) | no | 1000 | 1920x1080 | 4,577,028 (4.58 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_CHEERS_A_TYPEA.webp |
| PF_FAM_PUKE_A_01_BACK | fam | fam_character | 33 | 24 (24/1) | no | 1375 | 1920x1080 | 1,911,086 (1.91 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_PUKE_A_01/PF_FAM_PUKE_A_01_BACK.webp |
| PF_FAM_PUKE_A_01_FRONT | fam | fam_character | 33 | 24 (24/1) | no | 1375 | 1920x1080 | 172,868 (172.9 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_PUKE_A_01/PF_FAM_PUKE_A_01_FRONT.webp |
| PF_FAM_PUKE_A_02_BACK | fam | fam_character | 37 | 24 (24/1) | no | 1542 | 1920x1080 | 3,316,354 (3.32 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_PUKE_A_02/PF_FAM_PUKE_A_02_BACK.webp |
| PF_FAM_PUKE_A_02_BACK_Event_010_00 | fam | fam_event_010 | 1 | 24 (24/1) | no | 42 | 2560x1440 | 128,056 (128.1 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_BACK_Event_010_00.webp |
| PF_FAM_PUKE_A_02_BACK_Event_010_01 | fam | fam_event_010 | 1 | 24 (24/1) | no | 42 | 1920x1080 | 96,594 (96.6 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_BACK_Event_010_01.webp |
| PF_FAM_PUKE_A_02_BACK_Event_010_02 | fam | fam_event_010 | 27 | 24 (24/1) | no | 1125 | 1920x1080 | 2,339,276 (2.34 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_BACK_Event_010_02.webp |
| PF_FAM_PUKE_A_02_FRONT | fam | fam_character | 37 | 24 (24/1) | no | 1542 | 1920x1080 | 215,112 (215.1 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_PUKE_A_02/PF_FAM_PUKE_A_02_FRONT.webp |
| PF_FAM_PUKE_A_02_FRONT_Event_010_00 | fam | fam_event_010 | 1 | 24 (24/1) | no | 42 | 1920x1080 | 7,246 (7.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_FRONT_Event_010_00.webp |
| PF_FAM_PUKE_A_02_FRONT_Event_010_01 | fam | fam_event_010 | 1 | 24 (24/1) | no | 42 | 1920x1080 | 7,250 (7.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_FRONT_Event_010_01.webp |
| PF_FAM_PUKE_A_02_FRONT_Event_010_02 | fam | fam_event_010 | 27 | 24 (24/1) | no | 1125 | 1920x1080 | 157,692 (157.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_FRONT_Event_010_02.webp |
| PF_FAM_STANDBY_A_TYPEC_02_BACK | fam | fam_character | 6 | 15 (15/1) | yes | 400 | 1920x1080 | 371,532 (371.5 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_STANDBY_A_TYPEC_02/PF_FAM_STANDBY_A_TYPEC_02_BACK.webp |
| PF_FAM_STANDBY_A_TYPEC_02_FRONT | fam | fam_character | 6 | 15 (15/1) | yes | 400 | 1920x1080 | 299,378 (299.4 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_STANDBY_A_TYPEC_02/PF_FAM_STANDBY_A_TYPEC_02_FRONT.webp |
| PF_FAM_TRICK_TYPE-BOTTLE | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 720x720 | 1,934,226 (1.93 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-BOTTLE.webp |
| PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 4,198,130 (4.20 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE.webp |
| PF_FAM_TRICK_TYPE-BOTTLE-CARD | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 6,522,830 (6.52 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-CARD.webp |
| PF_FAM_TRICK_TYPE-BOTTLE-RULE | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 4,477,266 (4.48 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-RULE.webp |
| PF_FAM_TRICK_TYPE-CARD | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 720x720 | 3,551,412 (3.55 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-CARD.webp |
| PF_FAM_TRICK_TYPE-CARD-CARD | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 7,248,960 (7.25 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-CARD-CARD.webp |
| PF_FAM_TRICK_TYPE-RULE | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 1,981,526 (1.98 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-RULE.webp |
| PF_FAM_TRICK_TYPE-RULE-CARD | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 6,548,184 (6.55 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-CARD.webp |
| PF_FAM_TRICK_TYPE-RULE-RULE | fam | fam_trick | 42 | 24 (24/1) | no | 1750 | 1280x720 | 4,396,564 (4.40 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-RULE.webp |
| PF_FAM_WIN_A_TYPEA_BACK | fam | fam_character | 32 | 24 (24/1) | no | 1333 | 1920x1080 | 6,214,262 (6.21 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_WIN_A_TYPEA/PF_FAM_WIN_A_TYPEA_BACK.webp |
| PF_FAM_WIN_A_TYPEA_FRONT | fam | fam_character | 32 | 24 (24/1) | no | 1333 | 1920x1080 | 3,173,696 (3.17 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/PF_FAM_WIN_A_TYPEA/PF_FAM_WIN_A_TYPEA_FRONT.webp |
| PF_FIRE_A_TYPEA_LOOP | fam | effect_fire | 24 | 24 (24/1) | yes | 1000 | 700x700 | 10,388 (10.4 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Fire/Animation/PF_FIRE_A_TYPEA_LOOP.webp |
| PF_FIRE_A_TYPEB_LOOP1 | fam | effect_fire | 24 | 24 (24/1) | yes | 1000 | 700x700 | 74,236 (74.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Fire/Animation/PF_FIRE_A_TYPEB_LOOP1.webp |
| PF_FIRE_A_TYPEB_OUT | fam | effect_fire | 27 | 24 (24/1) | no | 1125 | 700x700 | 65,398 (65.4 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/Fire/Animation/PF_FIRE_A_TYPEB_OUT.webp |
| PF_GHOST_A | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 2,020,052 (2.02 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A.webp |
| PF_GHOST_A_00_GoldKey | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 2,430,476 (2.43 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_00_GoldKey.webp |
| PF_GHOST_A_00_GoldKey_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 319,112 (319.1 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_00_GoldKey_Menu.webp |
| PF_GHOST_A_00_SilverKey | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 1,725,626 (1.73 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_00_SilverKey.webp |
| PF_GHOST_A_00_SilverKey_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 254,228 (254.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_00_SilverKey_Menu.webp |
| PF_GHOST_A_01_NormalTrick | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 2,536,598 (2.54 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_NormalTrick.webp |
| PF_GHOST_A_01_NormalTrick_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 276,962 (277.0 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_NormalTrick_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_050 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 3,687,098 (3.69 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_050.webp |
| PF_GHOST_A_01_SpecialTrick_050_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 360,194 (360.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_050_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_060 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 4,256,858 (4.26 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_060.webp |
| PF_GHOST_A_01_SpecialTrick_060_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 391,304 (391.3 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_060_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_070 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 3,772,556 (3.77 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_070.webp |
| PF_GHOST_A_01_SpecialTrick_070_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 368,414 (368.4 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_070_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_080 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 3,455,066 (3.46 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_080.webp |
| PF_GHOST_A_01_SpecialTrick_080_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 350,054 (350.1 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_080_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_090 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 4,019,480 (4.02 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_090.webp |
| PF_GHOST_A_01_SpecialTrick_090_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 387,740 (387.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_090_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_100 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 3,907,208 (3.91 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_100.webp |
| PF_GHOST_A_01_SpecialTrick_100_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 377,510 (377.5 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_100_Menu.webp |
| PF_GHOST_A_01_SpecialTrick_110 | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 4,023,506 (4.02 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_01_SpecialTrick_110.webp |
| PF_GHOST_A_01_SpecialTrick_110_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 383,666 (383.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_01_SpecialTrick_110_Menu.webp |
| PF_GHOST_A_02_PassiveNormal | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 2,257,202 (2.26 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_02_PassiveNormal.webp |
| PF_GHOST_A_02_PassiveNormal_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 332,594 (332.6 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_02_PassiveNormal_Menu.webp |
| PF_GHOST_A_02_PassiveSpecial | fam | ghost | 24 | 24 (24/1) | yes | 1000 | 1116x1116 | 5,355,800 (5.36 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation/PF_GHOST_A_02_PassiveSpecial.webp |
| PF_GHOST_A_02_PassiveSpecial_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 464,756 (464.8 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_02_PassiveSpecial_Menu.webp |
| PF_GHOST_A_Menu | ui | ghost_menu | 24 | 24 (24/1) | yes | 1000 | 256x256 | 304,742 (304.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_Menu.webp |
| PF_GLASS_A_TYPEA_LOOP | fam | prop_glass | 12 | 24 (24/1) | yes | 500 | 1200x1200 | 93,818 (93.8 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Glass/Animation/PF_GLASS_A_TYPEA_LOOP.webp |
| PF_GLASS_A_TYPEA_SELECT | fam | prop_glass | 9 | 24 (24/1) | no | 375 | 1200x1200 | 201,540 (201.5 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Glass/Animation/PF_GLASS_A_TYPEA_SELECT.webp |
| PF_GLASS_A_TYPEA_START | fam | prop_glass | 28 | 24 (24/1) | no | 1167 | 1200x1200 | 248,228 (248.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Glass/Animation/PF_GLASS_A_TYPEA_START.webp |
| PF_GLASS_A_TYPEB | fam | prop_glass | 24 | 24 (24/1) | no | 1000 | 1200x1200 | 271,776 (271.8 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Prop/Glass/Animation/PF_GLASS_A_TYPEB.webp |
| PF_RabbitSmoke_Temp | fam | rabbit | 6 | 12 (12/1) | no | 500 | 384x384 | 66,164 (66.2 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Rabbit/PF_RabbitSmoke_Temp.webp |
| PF_TRICKEFFECT_CONFUSE_A | fam | effect_trick | 35 | 15 (15/1) | no | 2333 | 1000x1000 | 16,575,670 (16.58 MB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_CONFUSE_A.webp |
| PF_TRICKEFFECT_FIRE_A | fam | effect_trick | 35 | 24 (24/1) | no | 1458 | 1280x960 | 189,716 (189.7 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_FIRE_A.webp |
| PF_TRICKEFFECT_HAMMER_A | fam | effect_trick | 12 | 24 (24/1) | no | 500 | 1024x768 | 94,528 (94.5 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_HAMMER_A.webp |
| PF_TRICKEFFECT_SMOKE_A | fam | effect_trick | 23 | 15 (15/1) | no | 1533 | 1024x768 | 186,820 (186.8 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_SMOKE_A.webp |
| PF_TRICKEFFECT_THUNDER_A | fam | effect_trick | 25 | 15 (15/1) | no | 1667 | 1024x768 | 228,606 (228.6 KB) | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Effect/TrickEffect/Animation/PF_TRICKEFFECT_THUNDER_A.webp |


## 7. Sprites (527 PaperSprite assets)

All 527 cooked `PaperSprite` assets are inventoried with their source texture links ({'extracted': 527}). 525 are referenced by flipbooks; the remaining 2 are map-placed article sprites. Each sprite carries its render vertices/UVs, pixels-per-unreal-unit, default material and resolved texture payload metadata.

| Sprite metric | Value |
|---|---|
| Sprites | 527 |
| Unique textures | 527 |
| Texture status | {"extracted": 527} |
| Used by flipbooks | 525 |
| Total render vertices | 3162 |
| Source dimensions | 256x256, 340x340, 384x384, 700x700, 1200x1200, 1440x1440, 1500x1500, 2000x1500, 2000x2000, 2560x1440, 3840x2160 |


Sprite materials: `MI_SpriteMaterialMask` (352), `TranslucentUnlitSpriteMaterial` (175).

Sprites not used by any flipbook (2): `S_RabbitMemo_Temp`, `S_Rabbit_Temp` — `S_RabbitMemo_Temp`/`S_Rabbit_Temp` are placed by `BP_InteractObject_Rabbit_C` in `LV_Sandbox_MainGame_InteractObject` (MemoSprite components, 8 placements; see scene usage).

## 8. Movies (85 original MP4 payloads)

Authoritative original movies come from `analysis/video/video_inventory.json`: 85 MP4 payloads, 484,012,981 (484.01 MB), 354.183 s total, 8,811 video frames; video codecs {'h264': 85}, audio {'aac': 84} (with audio: 84). `analysis/bundle/manifest.json` separately lists 85 generic preview encodes (118,386,369 (118.39 MB)); the cross-check is documented in section 12.

| Category | Movies |
|---|---|
| Fam | 54 |
| Event | 14 |
| Player | 14 |
| Logo | 3 |


| Movie | Category | Relative path | Bytes | Duration s | Resolution | Video | FPS | Frames | Audio | SHA256 prefix |
|---|---|---|---|---|---|---|---|---|---|---|
| T_EVENT_010_090 | Event | Event/T_EVENT_010_090.mp4 | 1265876 | 1.083 | 1320x600 | h264 | 24/1 | 26 | yes | 6a3a400293abac59 |
| T_EVENT_030_030 | Event | Event/T_EVENT_030_030.mp4 | 2474057 | 2.333 | 2560x1440 | h264 | 24/1 | 56 | yes | f2a1a415c49a8fa3 |
| T_FAM_BOW_A | Fam | Fam/T_FAM_BOW_A.mp4 | 1337362 | 1.417 | 2560x1440 | h264 | 24/1 | 34 | yes | 42b292570dba8ed3 |
| T_FAM_CHEERS_A_TYPEA | Fam | Fam/T_FAM_CHEERS_A_TYPEA.mp4 | 872272 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | a88c02d55c54de1a |
| T_FAM_CHEERS_A_TYPEA_Still | Fam | Fam/T_FAM_CHEERS_A_TYPEA_Still.mp4 | 167588 | 0.25 | 2560x1440 | h264 | 24/1 | 6 | yes | 2a28e738437ea391 |
| T_FAM_CHEERS_A_TYPEB | Fam | Fam/T_FAM_CHEERS_A_TYPEB.mp4 | 1694745 | 1.292 | 2560x1440 | h264 | 24/1 | 31 | yes | 8569671be8253345 |
| T_FAM_CHEERS_A_TYPEC_01 | Fam | Fam/T_FAM_CHEERS_A_TYPEC_01.mp4 | 736539 | 1.292 | 2560x1440 | h264 | 24/1 | 31 | yes | 39408cbabea623a0 |
| T_FAM_CHEERS_A_TYPEC_02 | Fam | Fam/T_FAM_CHEERS_A_TYPEC_02.mp4 | 2168780 | 3.417 | 2560x1440 | h264 | 24/1 | 82 | yes | 744596e0f823c507 |
| T_FAM_DRINK_A_KEY | Fam | Fam/T_FAM_DRINK_A_KEY.mp4 | 1745972 | 2.875 | 2560x1440 | h264 | 24/1 | 69 | yes | 59ea48dd7ed1aee4 |
| T_FAM_DRINK_A_TYPEA_01 | Fam | Fam/T_FAM_DRINK_A_TYPEA_01.mp4 | 1665921 | 3.292 | 2560x1440 | h264 | 24/1 | 79 | yes | 8774ff1e404065ee |
| T_FAM_DRINK_A_TYPEA_02 | Fam | Fam/T_FAM_DRINK_A_TYPEA_02.mp4 | 3004057 | 3.583 | 2560x1440 | h264 | 24/1 | 86 | yes | 0e2d0940d804cb22 |
| T_FAM_DRINK_A_TYPEC_01 | Fam | Fam/T_FAM_DRINK_A_TYPEC_01.mp4 | 2141252 | 3.5 | 2560x1440 | h264 | 24/1 | 84 | yes | d7405d8f010600f1 |
| T_FAM_DRINK_A_TYPEC_02 | Fam | Fam/T_FAM_DRINK_A_TYPEC_02.mp4 | 4298431 | 4.333 | 2560x1440 | h264 | 24/1 | 104 | yes | 6771c1e090c5ae4b |
| T_FAM_DRINK_B_TYPEA_01 | Fam | Fam/T_FAM_DRINK_B_TYPEA_01.mp4 | 1632619 | 2.625 | 2560x1440 | h264 | 24/1 | 63 | yes | eb7adb8881b8b7bf |
| T_FAM_DRINK_B_TYPEA_02 | Fam | Fam/T_FAM_DRINK_B_TYPEA_02.mp4 | 3339472 | 2.917 | 2560x1440 | h264 | 24/1 | 70 | yes | 70384216a55a1fa9 |
| T_FAM_PUKE_A_03 | Fam | Fam/T_FAM_PUKE_A_03.mp4 | 801813 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | 3c9dba5e4e8649fb |
| T_FAM_PUKE_A_04 | Fam | Fam/T_FAM_PUKE_A_04.mp4 | 5667964 | 4.958 | 2560x1440 | h264 | 24/1 | 119 | yes | 3a70791d9f99ea7a |
| T_FAM_PUKE_A_05 | Fam | Fam/T_FAM_PUKE_A_05.mp4 | 1397664 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | 513c5bed017805d9 |
| T_FAM_PUKE_A_06 | Fam | Fam/T_FAM_PUKE_A_06.mp4 | 6652345 | 5.5 | 2560x1440 | h264 | 24/1 | 132 | yes | 6afe502c1bd64b13 |
| T_FAM_RESULT_A_TYPEA_02 | Fam | Fam/T_FAM_RESULT_A_TYPEA_02.mp4 | 657395 | 0.542 | 2560x1440 | h264 | 24/1 | 13 | yes | 5a88cc69cd871a03 |
| T_FAM_RESULT_A_TYPEB_02 | Fam | Fam/T_FAM_RESULT_A_TYPEB_02.mp4 | 662842 | 0.542 | 2560x1440 | h264 | 24/1 | 13 | yes | 41645e1d015a57dd |
| T_FAM_RESULT_A_TYPEC | Fam | Fam/T_FAM_RESULT_A_TYPEC.mp4 | 1248177 | 0.958 | 2560x1440 | h264 | 24/1 | 23 | yes | 095e44872a298e70 |
| T_FAM_RULE_CUTIN | Fam | Fam/T_FAM_RULE_CUTIN.mp4 | 653707 | 1.75 | 1920x1080 | h264 | 24/1 | 42 | no | 0e528c17f39fa611 |
| T_FAM_SHUFFLE_A_TYPEB | Fam | Fam/T_FAM_SHUFFLE_A_TYPEB.mp4 | 386738 | 0.958 | 2560x1440 | h264 | 24/1 | 23 | yes | 4dbe4eb3af2cea12 |
| T_FAM_STANDBY_A_TYPEA_01 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01.mp4 | 1173679 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | c77b64ebd81599fd |
| T_FAM_STANDBY_A_TYPEA_02 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02.mp4 | 1159096 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 712aa5a0bb424fed |
| T_FAM_STANDBY_A_TYPEA_03 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03.mp4 | 1171285 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 5fb7627a7a7e55b1 |
| T_FAM_STANDBY_A_TYPEA_04 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04.mp4 | 1177780 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | a206a26248aca9d3 |
| T_FAM_STANDBY_A_TYPEA_05 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05.mp4 | 1163532 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 3db242294c66b1c2 |
| T_FAM_STANDBY_A_TYPEA_06 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_06/T_FAM_STANDBY_A_TYPEA_06.mp4 | 1154477 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 6382c2179cab7aca |
| T_FAM_STANDBY_A_TYPEA_07 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_07/T_FAM_STANDBY_A_TYPEA_07.mp4 | 1175997 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 16807239bcbaf6be |
| T_FAM_STANDBY_A_TYPEA_08 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_08/T_FAM_STANDBY_A_TYPEA_08.mp4 | 1153131 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | feb3d96ce6bc100b |
| T_FAM_STANDBY_A_TYPEA_09 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_09/T_FAM_STANDBY_A_TYPEA_09.mp4 | 1172375 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 3a52f824a11631b9 |
| T_FAM_STANDBY_A_TYPEA_10 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_10/T_FAM_STANDBY_A_TYPEA_10.mp4 | 1163172 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 8adf64d37391d9cb |
| T_FAM_STANDBY_A_TYPEA_11 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_11/T_FAM_STANDBY_A_TYPEA_11.mp4 | 1173026 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | af1cb7cafd478d92 |
| T_FAM_STANDBY_A_TYPEA_12 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_12/T_FAM_STANDBY_A_TYPEA_12.mp4 | 1159482 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 1a526e63742e1428 |
| T_FAM_STANDBY_A_TYPEA_13 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_13/T_FAM_STANDBY_A_TYPEA_13.mp4 | 1164650 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 32c6b798b5d3d4e2 |
| T_FAM_STANDBY_A_TYPEA_14 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_14/T_FAM_STANDBY_A_TYPEA_14.mp4 | 1165009 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 6847ded76f0e4ddc |
| T_FAM_STANDBY_A_TYPEA_15 | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_15/T_FAM_STANDBY_A_TYPEA_15.mp4 | 1153097 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | b158f87f2012b52e |
| T_FAM_STANDBY_A_TYPEA_CLOSE | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_CLOSED/T_FAM_STANDBY_A_TYPEA_CLOSE.mp4 | 119088 | 0.083 | 2560x1440 | h264 | 24/1 | 2 | yes | 17b30a96ab8f9c8b |
| T_FAM_STANDBY_A_TYPEA_MABATAKI | Fam | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_MABATAKI/T_FAM_STANDBY_A_TYPEA_MABATAKI.mp4 | 1224923 | 2 | 2560x1440 | h264 | 24/1 | 48 | yes | 6e6e557340fda60d |
| T_FAM_STANDBY_A_TYPEB | Fam | Fam/T_FAM_STANDBY_A_TYPEB.mp4 | 969718 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | 44ea0ca393b451ae |
| T_FAM_STANDBY_A_TYPEB_02 | Fam | Fam/T_FAM_STANDBY_A_TYPEB_02.mp4 | 616555 | 0.5 | 2560x1440 | h264 | 24/1 | 12 | yes | a1ed7ff216484ef4 |
| T_FAM_STANDBY_A_TYPEC_01 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_01.mp4 | 181107 | 0.25 | 2560x1440 | h264 | 24/1 | 6 | yes | 3d593767e357f879 |
| T_FAM_STANDBY_A_TYPEC_03 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_03.mp4 | 240028 | 0.25 | 2560x1440 | h264 | 24/1 | 6 | yes | 1ab84de1f6a5b087 |
| T_FAM_STANDBY_A_TYPEC_04 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_04.mp4 | 1458898 | 1.958 | 2560x1440 | h264 | 24/1 | 47 | yes | 5231e9d746a703b7 |
| T_FAM_STANDBY_A_TYPEC_05 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_05.mp4 | 283240 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | b03ad888834b99a5 |
| T_FAM_STANDBY_A_TYPEC_06 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_06.mp4 | 226454 | 0.792 | 2560x1440 | h264 | 24/1 | 19 | yes | afbd447ee9a35be3 |
| T_FAM_STANDBY_A_TYPEC_07 | Fam | Fam/T_FAM_STANDBY_A_TYPEC_07.mp4 | 445146 | 1 | 2560x1440 | h264 | 24/1 | 24 | yes | b57ec5a2016607b6 |
| T_FAM_SUGGEST_A_TYPEA | Fam | Fam/T_FAM_SUGGEST_A_TYPEA.mp4 | 709064 | 0.583 | 2560x1440 | h264 | 24/1 | 14 | yes | d524beb303ccfd04 |
| T_FAM_SUGGEST_A_TYPEB | Fam | Fam/T_FAM_SUGGEST_A_TYPEB.mp4 | 703331 | 0.583 | 2560x1440 | h264 | 24/1 | 14 | yes | ac0b8899b035db4d |
| T_FAM_SUGGEST_A_TYPEC | Fam | Fam/T_FAM_SUGGEST_A_TYPEC.mp4 | 724570 | 0.583 | 2560x1440 | h264 | 24/1 | 14 | yes | 2ae894c2eac8229d |
| T_FAM_WIN_A_TYPEB | Fam | Fam/T_FAM_WIN_A_TYPEB.mp4 | 596718 | 0.5 | 2560x1440 | h264 | 24/1 | 12 | yes | ea65e16e4970bb07 |
| T_FAM_YES_A_TYPEA | Fam | Fam/T_FAM_YES_A_TYPEA.mp4 | 505347 | 0.333 | 2560x1440 | h264 | 24/1 | 8 | yes | de40e2c7e154a76c |
| T_FAM_YES_A_TYPEB | Fam | Fam/T_FAM_YES_A_TYPEB.mp4 | 503078 | 0.333 | 2560x1440 | h264 | 24/1 | 8 | yes | fc51cc76f9c265b7 |
| T_FAM_YES_A_TYPEC | Fam | Fam/T_FAM_YES_A_TYPEC.mp4 | 511319 | 0.333 | 2560x1440 | h264 | 24/1 | 8 | yes | a7b9ed01332bb415 |
| T_PLAYER_BELL_A | Player | Player/T_PLAYER_BELL_A.mp4 | 4152010 | 3.375 | 2560x1440 | h264 | 24/1 | 81 | yes | 291c38577da441e9 |
| T_PLAYER_BLOODVOMIT_A | Player | Player/T_PLAYER_BLOODVOMIT_A.mp4 | 1718512 | 2.875 | 2560x1440 | h264 | 24/1 | 69 | yes | 37360541f9bbad9d |
| T_PLAYER_COINTOSS_A_01 | Player | Player/T_PLAYER_COINTOSS_A_01.mp4 | 1544395 | 1.25 | 2560x1440 | h264 | 24/1 | 30 | yes | 5714769d2890cb96 |
| T_PLAYER_DOPING_A | Player | Player/T_PLAYER_DOPING_A.mp4 | 3583731 | 4.167 | 2560x1440 | h264 | 24/1 | 100 | yes | e9ca76c8e5f60cd4 |
| T_PLAYER_HAMMER_A | Player | Player/T_PLAYER_HAMMER_A.mp4 | 2949340 | 3.375 | 2560x1440 | h264 | 24/1 | 81 | yes | 364720e8caf67f04 |
| T_PLAYER_ICEPICK_A | Player | Player/T_PLAYER_ICEPICK_A.mp4 | 3158951 | 3.375 | 2560x1440 | h264 | 24/1 | 81 | yes | 85df1c6510dd74af |
| T_PLAYER_LIGHTER_A | Player | Player/T_PLAYER_LIGHTER_A.mp4 | 3855999 | 3.375 | 2560x1440 | h264 | 24/1 | 81 | yes | 5381c2562da23afa |
| T_PLAYER_PRAY_A | Player | Player/T_PLAYER_PRAY_A.mp4 | 5277344 | 4.125 | 2560x1440 | h264 | 24/1 | 99 | yes | 662158c2c55f3909 |
| T_PLAYER_PRAY_SOUL_A | Player | Player/T_PLAYER_PRAY_SOUL_A.mp4 | 4340857 | 4.125 | 2560x1440 | h264 | 24/1 | 99 | yes | dd2eabd41324c7f2 |
| T_PLAYER_PUKEYKISS_A | Player | Player/T_PLAYER_PUKEYKISS_A.mp4 | 13224699 | 12.25 | 2560x1440 | h264 | 24/1 | 294 | yes | e61e76d50eb8a04a |
| T_PLAYER_RESETSHOT_A | Player | Player/T_PLAYER_RESETSHOT_A.mp4 | 4355082 | 5.958 | 2560x1440 | h264 | 24/1 | 143 | yes | 357a18d0d3ebbe4b |
| T_PLAYER_TWOHAND_A | Player | Player/T_PLAYER_TWOHAND_A.mp4 | 5650481 | 5.958 | 2560x1440 | h264 | 24/1 | 143 | yes | be4a5dea7ff653b0 |
| T_PRERENDER_CORRIDO | Event | Event/T_PRERENDER_CORRIDO.mp4 | 6482153 | 3.967 | 1920x1080 | h264 | 30/1 | 119 | yes | 748f7bb746c95422 |
| T_PRERENDER_CRIME | Player | Player/T_PRERENDER_CRIME.mp4 | 11957809 | 6.233 | 1920x1080 | h264 | 30/1 | 187 | yes | beb29909f55c7ecd |
| T_PRERENDER_DOOR_OPEN | Event | Event/T_PRERENDER_DOOR_OPEN.mp4 | 3223201 | 3 | 1920x1080 | h264 | 30/1 | 90 | yes | a5c596a9afea5a39 |
| T_PRERENDER_OP_EN | Logo | Logo/T_PRERENDER_OP_EN.mp4 | 83715183 | 40.542 | 1920x1080 | h264 | 24/1 | 973 | yes | 3fa300817f7a1131 |
| T_PRERENDER_OP_JP | Logo | Logo/T_PRERENDER_OP_JP.mp4 | 83685215 | 40.542 | 1920x1080 | h264 | 24/1 | 973 | yes | d71372d4e483d77f |
| T_PRERENDER_OP_SC | Logo | Logo/T_PRERENDER_OP_SC.mp4 | 53918832 | 40.542 | 1920x1080 | h264 | 24/1 | 973 | yes | a9d4badb1d4dcdb2 |
| T_PRERENDER_PAINFUL | Event | Event/T_PRERENDER_PAINFUL.mp4 | 21125210 | 10.033 | 1920x1080 | h264 | 30/1 | 301 | yes | 1340b9d7fbf1937b |
| T_PRERENDER_PUKEY | Event | Event/T_PRERENDER_PUKEY.mp4 | 4305618 | 2.333 | 1920x1080 | h264 | 30/1 | 70 | yes | c53ab00dba65f151 |
| T_PRERENDER_PUKEY_CORRIDO | Event | Event/T_PRERENDER_PUKEY_CORRIDO.mp4 | 4628199 | 2.333 | 1920x1080 | h264 | 30/1 | 70 | yes | 49c3fc0f35199594 |
| T_PRERENDER_PUNISHMENT | Player | Player/T_PRERENDER_PUNISHMENT.mp4 | 11977261 | 6.467 | 1920x1080 | h264 | 30/1 | 194 | yes | 2558c247aa12f41f |
| T_PRERENDER_TITLE | Event | Event/T_PRERENDER_TITLE.mp4 | 3344485 | 3.767 | 1920x1080 | h264 | 30/1 | 113 | yes | 779cd44b41ca62ec |
| T_PRERENDER_TOILET_STAIRS | Event | Event/T_PRERENDER_TOILET_STAIRS.mp4 | 8685704 | 4.633 | 1920x1080 | h264 | 30/1 | 139 | yes | 05781f159ea25125 |
| T_PRERENDER_TOILET_STAIRS_DEATH | Event | Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4 | 15337586 | 9 | 1920x1080 | h264 | 30/1 | 270 | yes | 8733676c27c29815 |
| T_SPECIALART_000 | Event | Event/T_SPECIALART_000.mp4 | 6974345 | 6 | 1920x1080 | h264 | 24/1 | 144 | yes | ca2b81125e81fe4c |
| T_SPECIALART_010 | Event | Event/T_SPECIALART_010.mp4 | 11856031 | 10.042 | 1920x1080 | h264 | 24/1 | 241 | yes | beb0d990c87c7f88 |
| T_SPECIALART_020 | Event | Event/T_SPECIALART_020.mp4 | 11255570 | 10.042 | 1920x1080 | h264 | 24/1 | 241 | yes | cb4b068a8b886f09 |
| T_SPECIALART_030 | Event | Event/T_SPECIALART_030.mp4 | 13557218 | 6 | 1920x1080 | h264 | 24/1 | 144 | yes | 0325a1b54d84ca00 |


## 9. Cut-ins, Fam animation data, Chobi tables and mouths

### 9.1 BCS_FamAnimationDataAsset (83)

83 cooked data assets: {'comicMovie': 73, 'flipbookPair': 10}. 72 are in `analysis/gameplay/fam_animations.json` (backends {'flipbook': 10, 'media': 62}; phases {'Bow': 1, 'Cheer': 5, 'Drink': 9, 'Event_010': 3, 'Idle': 15, 'Puke': 6, 'Result': 7, 'STANDBY': 17, 'Shuffle': 1, 'Suggest': 6, 'Win': 2}); the remaining {'comicMovie': 11} are comic-movie cut-in assets not present in that table. Movie resolution: 73/73 resolved (unresolved 0); flipbook pairs: 10/10 resolved.

| Data asset | Kind | In fam_animations.json | Backend | Resolved | Target | Media source package |
|---|---|---|---|---|---|---|
| DA_ComicMovie_Corrido | comicMovie | no (extra cut-in) | - | yes | movie: T_PRERENDER_CORRIDO (Event/T_PRERENDER_CORRIDO.mp4) | /Game/Bacchus/Movie/Event/T_PRERENDER_CORRIDO |
| DA_ComicMovie_EV010_090 | comicMovie | no (extra cut-in) | - | yes | movie: T_EVENT_010_090 (Event/T_EVENT_010_090.mp4) | /Game/Bacchus/Movie/Event/T_EVENT_010_090 |
| DA_ComicMovie_EV030_030 | comicMovie | no (extra cut-in) | - | yes | movie: T_EVENT_030_030 (Event/T_EVENT_030_030.mp4) | /Game/Bacchus/Movie/Event/T_EVENT_030_030 |
| DA_ComicMovie_Painful | comicMovie | no (extra cut-in) | - | yes | movie: T_PRERENDER_PAINFUL (Event/T_PRERENDER_PAINFUL.mp4) | /Game/Bacchus/Movie/Event/T_PRERENDER_PAINFUL |
| DA_ComicMovie_PlayerBloodVomit | comicMovie | no (extra cut-in) | - | yes | movie: T_PLAYER_BLOODVOMIT_A (Player/T_PLAYER_BLOODVOMIT_A.mp4) | /Game/Bacchus/Movie/Player/T_PLAYER_BLOODVOMIT_A |
| DA_ComicMovie_PukeyCorrido | comicMovie | no (extra cut-in) | - | yes | movie: T_PRERENDER_PUKEY_CORRIDO (Event/T_PRERENDER_PUKEY_CORRIDO.mp4) | /Game/Bacchus/Movie/Event/T_PRERENDER_PUKEY_CORRIDO |
| DA_ComicMovie_SpecialArt000 | comicMovie | no (extra cut-in) | - | yes | movie: T_SPECIALART_000 (Event/T_SPECIALART_000.mp4) | /Game/Bacchus/Movie/Event/T_SPECIALART_000 |
| DA_ComicMovie_SpecialArt010 | comicMovie | no (extra cut-in) | - | yes | movie: T_SPECIALART_010 (Event/T_SPECIALART_010.mp4) | /Game/Bacchus/Movie/Event/T_SPECIALART_010 |
| DA_ComicMovie_SpecialArt020 | comicMovie | no (extra cut-in) | - | yes | movie: T_SPECIALART_020 (Event/T_SPECIALART_020.mp4) | /Game/Bacchus/Movie/Event/T_SPECIALART_020 |
| DA_ComicMovie_SpecialArt030 | comicMovie | no (extra cut-in) | - | yes | movie: T_SPECIALART_030 (Event/T_SPECIALART_030.mp4) | /Game/Bacchus/Movie/Event/T_SPECIALART_030 |
| DA_ComicMovie_Title | comicMovie | no (extra cut-in) | - | yes | movie: T_PRERENDER_TITLE (Event/T_PRERENDER_TITLE.mp4) | /Game/Bacchus/Movie/Event/T_PRERENDER_TITLE |
| DA_FamAnim_Bow_A_01 | comicMovie | yes | media | yes | movie: T_FAM_BOW_A (Fam/T_FAM_BOW_A.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_BOW_A |
| DA_FamAnim_Cheer_A_00 | comicMovie | yes | media | yes | movie: T_FAM_CHEERS_A_TYPEA (Fam/T_FAM_CHEERS_A_TYPEA.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEA |
| DA_FamAnim_Cheer_A_00_1frame | comicMovie | yes | media | yes | movie: T_FAM_CHEERS_A_TYPEA_Still (Fam/T_FAM_CHEERS_A_TYPEA_Still.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEA_Still |
| DA_FamAnim_Cheer_B_00 | comicMovie | yes | media | yes | movie: T_FAM_CHEERS_A_TYPEB (Fam/T_FAM_CHEERS_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEB |
| DA_FamAnim_Cheer_C_00 | comicMovie | yes | media | yes | movie: T_FAM_CHEERS_A_TYPEC_01 (Fam/T_FAM_CHEERS_A_TYPEC_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEC_01 |
| DA_FamAnim_Cheer_C_01 | comicMovie | yes | media | yes | movie: T_FAM_CHEERS_A_TYPEC_02 (Fam/T_FAM_CHEERS_A_TYPEC_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEC_02 |
| DA_FamAnim_Drink_A_Key | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_KEY (Fam/T_FAM_DRINK_A_KEY.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_KEY |
| DA_FamAnim_Drink_Final_C_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEC_02 (Fam/T_FAM_DRINK_A_TYPEC_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEC_02 |
| DA_FamAnim_Drink_Strong_A_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEA_02 (Fam/T_FAM_DRINK_A_TYPEA_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEA_02 |
| DA_FamAnim_Drink_Strong_B_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_B_TYPEA_02 (Fam/T_FAM_DRINK_B_TYPEA_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_B_TYPEA_02 |
| DA_FamAnim_Drink_Strong_C_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEC_02 (Fam/T_FAM_DRINK_A_TYPEC_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEC_02 |
| DA_FamAnim_Drink_Weak_A_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEA_01 (Fam/T_FAM_DRINK_A_TYPEA_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEA_01 |
| DA_FamAnim_Drink_Weak_A_00_NoVoice | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEA_01 (Fam/T_FAM_DRINK_A_TYPEA_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEA_01 |
| DA_FamAnim_Drink_Weak_B_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_B_TYPEA_01 (Fam/T_FAM_DRINK_B_TYPEA_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_B_TYPEA_01 |
| DA_FamAnim_Drink_Weak_C_00 | comicMovie | yes | media | yes | movie: T_FAM_DRINK_A_TYPEC_01 (Fam/T_FAM_DRINK_A_TYPEC_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_DRINK_A_TYPEC_01 |
| DA_FamAnim_Event_010_00 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_PUKE_A_02_FRONT_Event_010_00 + PF_FAM_PUKE_A_02_BACK_Event_010_00 | - |
| DA_FamAnim_Event_010_01 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_PUKE_A_02_FRONT_Event_010_01 + PF_FAM_PUKE_A_02_BACK_Event_010_01 | - |
| DA_FamAnim_Event_010_02 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_PUKE_A_02_FRONT_Event_010_02 + PF_FAM_PUKE_A_02_BACK_Event_010_02 | - |
| DA_FamAnim_Idle_A_00 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_01 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01 |
| DA_FamAnim_Idle_A_01 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_02 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02 |
| DA_FamAnim_Idle_A_02 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_03 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03 |
| DA_FamAnim_Idle_A_03 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_04 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04 |
| DA_FamAnim_Idle_A_04 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_05 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05 |
| DA_FamAnim_Idle_B_00 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEB (Fam/T_FAM_STANDBY_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB_01 |
| DA_FamAnim_Idle_B_01 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEB_02 (Fam/T_FAM_STANDBY_A_TYPEB_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB_02 |
| DA_FamAnim_Idle_C_01 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_01 (Fam/T_FAM_STANDBY_A_TYPEC_01.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_01 |
| DA_FamAnim_Idle_C_02 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_STANDBY_A_TYPEC_02_FRONT + PF_FAM_STANDBY_A_TYPEC_02_BACK | - |
| DA_FamAnim_Idle_C_03 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_03 (Fam/T_FAM_STANDBY_A_TYPEC_03.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_03 |
| DA_FamAnim_Idle_C_04 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_04 (Fam/T_FAM_STANDBY_A_TYPEC_04.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_04 |
| DA_FamAnim_Idle_C_05 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_05 (Fam/T_FAM_STANDBY_A_TYPEC_05.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_05 |
| DA_FamAnim_Idle_C_06 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_06 (Fam/T_FAM_STANDBY_A_TYPEC_06.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_06 |
| DA_FamAnim_Idle_C_06_Loop | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_06 (Fam/T_FAM_STANDBY_A_TYPEC_06.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_06 |
| DA_FamAnim_Idle_C_07 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_07 (Fam/T_FAM_STANDBY_A_TYPEC_07.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_07 |
| DA_FamAnim_Puke_00 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_PUKE_A_01_FRONT + PF_FAM_PUKE_A_01_BACK | - |
| DA_FamAnim_Puke_01 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_PUKE_A_02_FRONT + PF_FAM_PUKE_A_02_BACK | - |
| DA_FamAnim_Puke_02 | comicMovie | yes | media | yes | movie: T_FAM_PUKE_A_03 (Fam/T_FAM_PUKE_A_03.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_PUKE_A_03 |
| DA_FamAnim_Puke_03 | comicMovie | yes | media | yes | movie: T_FAM_PUKE_A_04 (Fam/T_FAM_PUKE_A_04.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_PUKE_A_04 |
| DA_FamAnim_Puke_04 | comicMovie | yes | media | yes | movie: T_FAM_PUKE_A_05 (Fam/T_FAM_PUKE_A_05.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_PUKE_A_05 |
| DA_FamAnim_Puke_05 | comicMovie | yes | media | yes | movie: T_FAM_PUKE_A_06 (Fam/T_FAM_PUKE_A_06.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_PUKE_A_06 |
| DA_FamAnim_Result_A_00 | comicMovie | yes | media | yes | movie: T_FAM_RESULT_A_TYPEA_02 (Fam/T_FAM_RESULT_A_TYPEA_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_RESULT_A_TYPEA_02 |
| DA_FamAnim_Result_A_01 | flipbookPair | yes | flipbook | yes | flipbooks: FP_FAM_RESULT_A_TYPEA_01_FRONT + FP_FAM_RESULT_A_TYPEA_01_BACK | - |
| DA_FamAnim_Result_B_00 | comicMovie | yes | media | yes | movie: T_FAM_RESULT_A_TYPEB_02 (Fam/T_FAM_RESULT_A_TYPEB_02.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_RESULT_A_TYPEB_02 |
| DA_FamAnim_Result_B_01 | flipbookPair | yes | flipbook | yes | flipbooks: FP_FAM_RESULT_A_TYPEB_01_FRONT + FP_FAM_RESULT_A_TYPEB_01_BACK | - |
| DA_FamAnim_Result_C_00 | comicMovie | yes | media | yes | movie: T_FAM_RESULT_A_TYPEC (Fam/T_FAM_RESULT_A_TYPEC.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_RESULT_A_TYPEC |
| DA_FamAnim_Result_C_01 | flipbookPair | yes | flipbook | yes | flipbooks: FP_FAM_RESULT_A_TYPEC_01_FRONT + FP_FAM_RESULT_A_TYPEC_01_BACK | - |
| DA_FamAnim_Result_Final_C_00 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEC_07 (Fam/T_FAM_STANDBY_A_TYPEC_07.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEC_07 |
| DA_FamAnim_STANDBY_A_TYPEA_01 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_01 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01 |
| DA_FamAnim_STANDBY_A_TYPEA_02 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_02 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02 |
| DA_FamAnim_STANDBY_A_TYPEA_03 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_03 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03 |
| DA_FamAnim_STANDBY_A_TYPEA_04 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_04 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04 |
| DA_FamAnim_STANDBY_A_TYPEA_05 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_05 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05 |
| DA_FamAnim_STANDBY_A_TYPEA_06 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_06 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_06/T_FAM_STANDBY_A_TYPEA_06.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_06/T_FAM_STANDBY_A_TYPEA_06 |
| DA_FamAnim_STANDBY_A_TYPEA_07 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_07 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_07/T_FAM_STANDBY_A_TYPEA_07.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_07/T_FAM_STANDBY_A_TYPEA_07 |
| DA_FamAnim_STANDBY_A_TYPEA_08 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_08 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_08/T_FAM_STANDBY_A_TYPEA_08.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_08/T_FAM_STANDBY_A_TYPEA_08 |
| DA_FamAnim_STANDBY_A_TYPEA_09 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_09 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_09/T_FAM_STANDBY_A_TYPEA_09.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_09/T_FAM_STANDBY_A_TYPEA_09 |
| DA_FamAnim_STANDBY_A_TYPEA_10 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_10 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_10/T_FAM_STANDBY_A_TYPEA_10.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_10/T_FAM_STANDBY_A_TYPEA_10 |
| DA_FamAnim_STANDBY_A_TYPEA_11 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_11 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_11/T_FAM_STANDBY_A_TYPEA_11.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_11/T_FAM_STANDBY_A_TYPEA_11 |
| DA_FamAnim_STANDBY_A_TYPEA_12 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_12 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_12/T_FAM_STANDBY_A_TYPEA_12.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_12/T_FAM_STANDBY_A_TYPEA_12 |
| DA_FamAnim_STANDBY_A_TYPEA_13 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_13 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_13/T_FAM_STANDBY_A_TYPEA_13.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_13/T_FAM_STANDBY_A_TYPEA_13 |
| DA_FamAnim_STANDBY_A_TYPEA_14 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_14 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_14/T_FAM_STANDBY_A_TYPEA_14.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_14/T_FAM_STANDBY_A_TYPEA_14 |
| DA_FamAnim_STANDBY_A_TYPEA_15 | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_15 (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_15/T_FAM_STANDBY_A_TYPEA_15.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_15/T_FAM_STANDBY_A_TYPEA_15 |
| DA_FamAnim_STANDBY_A_TYPEA_CLOSE | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_CLOSE (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_CLOSED/T_FAM_STANDBY_A_TYPEA_CLOSE.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_CLOSED/T_FAM_STANDBY_A_TYPEA_CLOSE |
| DA_FamAnim_STANDBY_A_TYPEA_MABATAKI | comicMovie | yes | media | yes | movie: T_FAM_STANDBY_A_TYPEA_MABATAKI (Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_MABATAKI/T_FAM_STANDBY_A_TYPEA_MABATAKI.mp4) | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_MABATAKI/T_FAM_STANDBY_A_TYPEA_MABATAKI |
| DA_FamAnim_Shuffle_A_00 | comicMovie | yes | media | yes | movie: T_FAM_SHUFFLE_A_TYPEB (Fam/T_FAM_SHUFFLE_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_SHUFFLE_A_TYPEB |
| DA_FamAnim_Suggest_A_00 | comicMovie | yes | media | yes | movie: T_FAM_SUGGEST_A_TYPEA (Fam/T_FAM_SUGGEST_A_TYPEA.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_SUGGEST_A_TYPEA |
| DA_FamAnim_Suggest_B_00 | comicMovie | yes | media | yes | movie: T_FAM_SUGGEST_A_TYPEB (Fam/T_FAM_SUGGEST_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_SUGGEST_A_TYPEB |
| DA_FamAnim_Suggest_C_00 | comicMovie | yes | media | yes | movie: T_FAM_SUGGEST_A_TYPEC (Fam/T_FAM_SUGGEST_A_TYPEC.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_SUGGEST_A_TYPEC |
| DA_FamAnim_Suggest_Yes_A_00 | comicMovie | yes | media | yes | movie: T_FAM_YES_A_TYPEA (Fam/T_FAM_YES_A_TYPEA.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_YES_A_TYPEA |
| DA_FamAnim_Suggest_Yes_B_00 | comicMovie | yes | media | yes | movie: T_FAM_YES_A_TYPEB (Fam/T_FAM_YES_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_YES_A_TYPEB |
| DA_FamAnim_Suggest_Yes_C_00 | comicMovie | yes | media | yes | movie: T_FAM_YES_A_TYPEC (Fam/T_FAM_YES_A_TYPEC.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_YES_A_TYPEC |
| DA_FamAnim_Win_00 | flipbookPair | yes | flipbook | yes | flipbooks: PF_FAM_WIN_A_TYPEA_FRONT + PF_FAM_WIN_A_TYPEA_BACK | - |
| DA_FamAnim_Win_01 | comicMovie | yes | media | yes | movie: T_FAM_WIN_A_TYPEB (Fam/T_FAM_WIN_A_TYPEB.mp4) | /Game/Bacchus/Movie/Fam/T_FAM_WIN_A_TYPEB |


### 9.2 Fam trick cut-in table (9 entries)

`/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamTrickCutIn` (BCS_FamTrickCutInDataAsset): 9 entries, all resolved = True.

| Key | Short key | Raw asset path | Flipbook | Frames | FPS | Loop | WebP bytes | WebP output |
|---|---|---|---|---|---|---|---|---|
| EBCS_FamTrickCutIn::Bottle | Bottle | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-BOTTLE.PF_FAM_TRICK_TYPE-BOTTLE | PF_FAM_TRICK_TYPE-BOTTLE | 42 | 24 | no | 1934226 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-BOTTLE.webp |
| EBCS_FamTrickCutIn::BottleBottle | BottleBottle | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE.PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE | PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE | 42 | 24 | no | 4198130 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE.webp |
| EBCS_FamTrickCutIn::BottleCard | BottleCard | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-CARD.PF_FAM_TRICK_TYPE-BOTTLE-CARD | PF_FAM_TRICK_TYPE-BOTTLE-CARD | 42 | 24 | no | 6522830 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-CARD.webp |
| EBCS_FamTrickCutIn::BottleRule | BottleRule | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-RULE.PF_FAM_TRICK_TYPE-BOTTLE-RULE | PF_FAM_TRICK_TYPE-BOTTLE-RULE | 42 | 24 | no | 4477266 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-BOTTLE-RULE.webp |
| EBCS_FamTrickCutIn::Card | Card | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-CARD.PF_FAM_TRICK_TYPE-CARD | PF_FAM_TRICK_TYPE-CARD | 42 | 24 | no | 3551412 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-CARD.webp |
| EBCS_FamTrickCutIn::CardCard | CardCard | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-CARD-CARD.PF_FAM_TRICK_TYPE-CARD-CARD | PF_FAM_TRICK_TYPE-CARD-CARD | 42 | 24 | no | 7248960 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-CARD-CARD.webp |
| EBCS_FamTrickCutIn::Rule | Rule | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-RULE.PF_FAM_TRICK_TYPE-RULE | PF_FAM_TRICK_TYPE-RULE | 42 | 24 | no | 1981526 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-RULE.webp |
| EBCS_FamTrickCutIn::RuleCard | RuleCard | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-CARD.PF_FAM_TRICK_TYPE-RULE-CARD | PF_FAM_TRICK_TYPE-RULE-CARD | 42 | 24 | no | 6548184 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-CARD.webp |
| EBCS_FamTrickCutIn::RuleRule | RuleRule | /Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-RULE.PF_FAM_TRICK_TYPE-RULE-RULE | PF_FAM_TRICK_TYPE-RULE-RULE | 42 | 24 | no | 4396564 | flipbooks/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/DOUBLE/PF_FAM_TRICK_TYPE-RULE-RULE.webp |


### 9.3 Chobi asset table (9 entries, 8 resolved + 1 test placeholder)

`/Game/Bacchus/ChobiScript/DA_ChobiAssetTable` (BCS_ChobiAssetTable): 9 entries; raw export count 9, `data/gameplay/chobi_assets.json` count 9, raw matches data JSON = True.

| Key | Asset path | Resolved | Kind | Detail |
|---|---|---|---|---|
| Bacchus.Chobi.Asset.CameraRig.ShakeX | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisX | yes | camera_rig | camera rig CR_CameraShake_OnlyAxisX nodes=1 |
| Bacchus.Chobi.Asset.CameraRig.ShakeY | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisY | yes | camera_rig | camera rig CR_CameraShake_OnlyAxisY nodes=1 |
| Bacchus.Chobi.Asset.CameraRig.ShakeZ | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisZ | yes | camera_rig | camera rig CR_CameraShake_OnlyAxisZ nodes=1 |
| Bacchus.Chobi.Asset.Curve.Test | /Game/Bacchus/EventScript/OLD/Event/Test/CurveVector_CameraOffset_Drink | yes | curve_vector | curve_vector: CurveVector |
| Bacchus.Chobi.Asset.Effect.Test | /Game/Bacchus/Art/Effect/NS_Firefly_Fam | yes | niagara_system | niagara_system: NiagaraDataInterfaceCurve, NiagaraDataInterfaceParticleRead, NiagaraDataInterfaceVectorField, NiagaraEmitter, NiagaraScript, NiagaraSpriteRendererProperties, NiagaraSystem |
| Bacchus.Chobi.Asset.Flipbook.Test | /Game/Bacchus/Art/Character/Fam/Animation/PF_FAM_CHEERS_A_TYPEA | yes | paper_flipbook | flipbook PF_FAM_CHEERS_A_TYPEA frames=24 fps=24 |
| Bacchus.Chobi.Asset.Image.Test | /Game/Bacchus/Art/Comic/Test/T_Comic_Test_00 | NO | - | no cooked package found (leftover test-only key) |
| Bacchus.Chobi.Asset.PlayerAnim.Test | /Game/Bacchus/Art/Character/Player/Media/T2DArray_Player_Cheer | yes | texture | texture Bacchus/Art/Character/Player/Media/T2DArray_Player_Cheer/layer_000.png (1920x1080) |
| Bacchus.Chobi.Asset.Sequence.Test | /Game/Bacchus/Art/LevelSequence/LS_PukePlayer | yes | level_sequence | level sequence LS_PukePlayer |


### 9.4 Fam mouth lipsync table (11 clips)

`/Game/Bacchus/Art/Character/Fam/Mouth/DA_FamMouthTable` (BCS_FamMouthDataAsset): 11 clips (raw 11); all media resolved = True; all overlay textures resolved = True. Fam mouth overlay clips are lip-sync image strips composited over Fam character movies using rectangle/offset data per frame; texture refs point at 2D overlay textures in analysis/textures/texture_inventory.json.

| Clip | Frames | FPS | Media source | Movie | Movie path | Bytes | Movie resolved | Overlay texture | Texture resolved |
|---|---|---|---|---|---|---|---|---|---|
| CHEERS_A_TYPEA_Still | 1 | 24 | /Game/Bacchus/Movie/Fam/T_FAM_CHEERS_A_TYPEA_Still | T_FAM_CHEERS_A_TYPEA_Still | Fam/T_FAM_CHEERS_A_TYPEA_Still.mp4 | 167588 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_01_A2 | True |
| STANDBY_A_TYPEA_01 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01 | T_FAM_STANDBY_A_TYPEA_01 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01.mp4 | 1173679 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_01_A2 | True |
| STANDBY_A_TYPEA_02 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02 | T_FAM_STANDBY_A_TYPEA_02 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_02/T_FAM_STANDBY_A_TYPEA_02.mp4 | 1159096 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_02_A2 | True |
| STANDBY_A_TYPEA_03 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03 | T_FAM_STANDBY_A_TYPEA_03 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_03/T_FAM_STANDBY_A_TYPEA_03.mp4 | 1171285 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_03_A2 | True |
| STANDBY_A_TYPEA_04 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04 | T_FAM_STANDBY_A_TYPEA_04 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_04/T_FAM_STANDBY_A_TYPEA_04.mp4 | 1177780 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_04_A2 | True |
| STANDBY_A_TYPEA_05 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05 | T_FAM_STANDBY_A_TYPEA_05 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_05/T_FAM_STANDBY_A_TYPEA_05.mp4 | 1163532 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_05_A2 | True |
| STANDBY_A_TYPEA_06 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_06/T_FAM_STANDBY_A_TYPEA_06 | T_FAM_STANDBY_A_TYPEA_06 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_06/T_FAM_STANDBY_A_TYPEA_06.mp4 | 1154477 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_06_A2 | True |
| STANDBY_A_TYPEA_08 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_08/T_FAM_STANDBY_A_TYPEA_08 | T_FAM_STANDBY_A_TYPEA_08 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_08/T_FAM_STANDBY_A_TYPEA_08.mp4 | 1153131 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_08_A2 | True |
| STANDBY_A_TYPEA_09 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_09/T_FAM_STANDBY_A_TYPEA_09 | T_FAM_STANDBY_A_TYPEA_09 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_09/T_FAM_STANDBY_A_TYPEA_09.mp4 | 1172375 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_09_A2 | True |
| STANDBY_A_TYPEA_10 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_10/T_FAM_STANDBY_A_TYPEA_10 | T_FAM_STANDBY_A_TYPEA_10 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_10/T_FAM_STANDBY_A_TYPEA_10.mp4 | 1163172 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_10_A2 | True |
| STANDBY_A_TYPEA_13 | 48 | 24 | /Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_13/T_FAM_STANDBY_A_TYPEA_13 | T_FAM_STANDBY_A_TYPEA_13 | Fam/STANDBY_A_TYPEA_20261014/T_FAM_STANDBY_A_TYPEA_13/T_FAM_STANDBY_A_TYPEA_13.mp4 | 1164650 | yes | /Game/Bacchus/Art/Character/Fam/Mouth/T_FamMouth_STANDBY_A_TYPEA_13_A2 | True |


### 9.5 BCS_ChobiCommand_* script command census

Raw export census across all game packages: 157 command classes, 2854 serialized command instances (static cook-data counts, not runtime call frequencies). Media/cut-in relevant command counts:

| Command | Instances |
|---|---|
| PlaySearchFamAnim | 309 |
| PlayFamAnim | 95 |
| ChangeComicImage | 58 |
| StartComic | 16 |
| PlayMovie | 13 |
| PlayPlayerAnim | 11 |
| PlayFullscreenMovie | 9 |
| PlayFamAnimNoVoice | 6 |
| WaitFullscreenMovie | 4 |
| HideFullscreenMovie | 3 |
| ShowComicFlipbook | 3 |
| PlayFamAnimKeepCamera | 2 |
| PlaySkillMovie | 2 |
| PlayStaffRoll | 2 |
| PreloadFamAnim | 2 |
| PreloadMovie | 2 |
| StartComicNoSkip | 2 |
| WaitMovieTime | 2 |
| PauseMovie | 1 |
| PlayFamTrickCutIn | 1 |
| PlayFullscreenFlipbook | 1 |
| PlaySequence | 1 |
| PreloadFamTrickCutIn | 1 |
| StopFullscreenFlipbook | 1 |
| StopMovie | 1 |


## 10. Cameras, camera rigs and LevelSequences

Raw class census across the 4201-package dump (game exports): `CameraComponent` 7, `CineCameraComponent` 1, `GameplayCameraComponent` 4, `BCS_FaceCameraComponent` 6, `CameraRigAsset` 11, `CameraShakeAsset` 2, `LevelSequence` 2, `MovieScene` 79 (most are UMG widget animations), `MediaPlayer` 7, `MediaTexture` 7, `FileMediaSource` 85. MovieScene count includes UI widget animations (MovieScene assets under UI/widget packages); only LevelSequence assets are level sequencer scenes (LS_GlassShuffle, LS_PukePlayer).

### 10.1 Camera rigs (11)

| Camera rig | Asset path | Nodes | Connections | Blendable params | Param defs | Node classes | Root node |
|---|---|---|---|---|---|---|---|
| CR_CameraShake_OnlyAxisX | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisX | 1 | 0 | 0 | 0 | {"CameraShakeCameraNode": 1} | {'class': 'CameraShakeCameraNode', 'name': 'CR_CameraShake_OnlyAxisX:CameraShakeCameraNode_0'} |
| CR_CameraShake_OnlyAxisY | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisY | 1 | 0 | 0 | 0 | {"CameraShakeCameraNode": 1} | {'class': 'CameraShakeCameraNode', 'name': 'CR_CameraShake_OnlyAxisY:CameraShakeCameraNode_0'} |
| CR_CameraShake_OnlyAxisY_Slow | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisY_Slow | 1 | 0 | 0 | 0 | {"CameraShakeCameraNode": 1} | {'class': 'CameraShakeCameraNode', 'name': 'CR_CameraShake_OnlyAxisY_Slow:CameraShakeCameraNode_0'} |
| CR_CameraShake_OnlyAxisZ | /Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisZ | 1 | 0 | 0 | 0 | {"CameraShakeCameraNode": 1} | {'class': 'CameraShakeCameraNode', 'name': 'CR_CameraShake_OnlyAxisZ:CameraShakeCameraNode_0'} |
| CR_FirstPerson_MainGame | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_MainGame | 7 | 2 | 2 | 2 | {"ArrayCameraNode": 1, "AttachToPlayerPawnCameraNode": 1, "FieldOfViewCameraNode": 1, "FilmbackCameraNode": 1, "OffsetCameraNode": 3} | {'class': 'ArrayCameraNode', 'name': 'CR_FirstPerson_MainGame:ArrayCameraNode_1'} |
| CR_FirstPerson_MainGame_Far | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_MainGame_Far | 2 | 0 | 0 | 0 | {"CameraRigCameraNode": 1, "SmoothBlendCameraNode": 1} | {'class': 'CameraRigCameraNode', 'name': 'CR_FirstPerson_MainGame_Far:CameraRigCameraNode_0'} |
| CR_FirstPerson_MainGame_Far_BeforeStart | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_MainGame_Far_BeforeStart | 2 | 0 | 0 | 0 | {"CameraRigCameraNode": 1, "SmoothBlendCameraNode": 1} | {'class': 'CameraRigCameraNode', 'name': 'CR_FirstPerson_MainGame_Far_BeforeStart:CameraRigCameraNode_0'} |
| CR_FirstPerson_MainGame_Near | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_MainGame_Near | 2 | 0 | 0 | 0 | {"CameraRigCameraNode": 1, "SmoothBlendCameraNode": 1} | {'class': 'CameraRigCameraNode', 'name': 'CR_FirstPerson_MainGame_Near:CameraRigCameraNode_0'} |
| CR_FirstPerson_MainGame_WatchBoard | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_MainGame_WatchBoard | 5 | 0 | 0 | 0 | {"ArrayCameraNode": 1, "CameraRigCameraNode": 1, "OffsetCameraNode": 1, "PopBlendCameraNode": 2} | {'class': 'ArrayCameraNode', 'name': 'CR_FirstPerson_MainGame_WatchBoard:ArrayCameraNode_0'} |
| CR_FirstPerson_Search | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_Search | 6 | 0 | 0 | 0 | {"ArrayCameraNode": 1, "AutoFocusCameraNode": 1, "BoomArmCameraNode": 1, "FieldOfViewCameraNode": 1, "PopBlendCameraNode": 1, "SetRotationCameraNode": 1} | {'class': 'ArrayCameraNode', 'name': 'CR_FirstPerson_Search:ArrayCameraNode_0'} |
| CR_FirstPerson_Search_Toilet | /Game/Bacchus/Gameplay/Camera/CR_FirstPerson_Search_Toilet | 4 | 0 | 0 | 0 | {"ArrayCameraNode": 1, "CameraRigCameraNode": 1, "OffsetCameraNode": 1, "PopBlendCameraNode": 1} | {'class': 'ArrayCameraNode', 'name': 'CR_FirstPerson_Search_Toilet:ArrayCameraNode_1'} |


### 10.2 Camera shakes (2)

| Camera shake | Asset path | Nodes | Node classes |
|---|---|---|---|
| CameraShake_Common | /Game/Bacchus/Gameplay/Camera/CameraShake/CameraShake_Common | - | {"PerlinNoiseLocationShakeCameraNode": 1} |
| CameraShake_CommonSlow | /Game/Bacchus/Gameplay/Camera/CameraShake/CameraShake_CommonSlow | - | {"PerlinNoiseLocationShakeCameraNode": 1} |


### 10.3 LevelSequences (2)

| LevelSequence | Asset path | Director class | Display rate | Playback range | Tick resolution | Bindings | Binding refs | Embedded cameras | Camera cut track |
|---|---|---|---|---|---|---|---|---|---|
| LS_GlassShuffle | /Game/Bacchus/Art/LevelSequence/LS_GlassShuffle | LS_GlassShuffle_DirectorBP_C | {'Numerator': 30} | {"Value": {"LowerBound": {"Type": "Inclusive", "Value": {"Value": 0}}, "UpperBound": {"Type": "Exclusive", "Value": {"Value": 28000}}}} | {'Numerator': 24000} | 4 | 4 | - | - |
| LS_PukePlayer | /Game/Bacchus/Art/LevelSequence/LS_PukePlayer | LS_PukePlayer_DirectorBP_C | {'Numerator': 60} | {"Value": {"LowerBound": {"Type": "Inclusive", "Value": {"Value": 0}}, "UpperBound": {"Type": "Exclusive", "Value": {"Value": 240000}}}} | {'Numerator': 24000} | 2 | 2 | [{'class': 'CineCameraActor', 'name': 'CineCameraActor_1', 'properties': {'bReplayRewindable': True}}] | {'class': 'MovieSceneCameraCutTrack', 'name': 'LS_PukePlayer:MovieScene_0.MovieSceneCameraCutTrack_0', 'section_count': 1} |


**LS_GlassShuffle track sections:** section classes {"MovieScene3DAttachSection": 3, "MovieScene3DTransformSection": 4, "MovieSceneDoubleSection": 3, "MovieSceneEventTriggerSection": 1, "MovieSceneSpawnSection": 4}; track classes {"MovieScene3DAttachTrack": 3, "MovieScene3DTransformTrack": 4, "MovieSceneDoubleTrack": 3, "MovieSceneEventTrack": 1, "MovieSceneSpawnTrack": 4}; possessables 4; top-level tracks 1.

| Binding GUID | Track classes | Tracks |
|---|---|---|
| 12314B9B-46D3B687-9B122D88-86B6A0CB | MovieSceneSpawnTrack, MovieScene3DTransformTrack, MovieScene3DAttachTrack, MovieSceneDoubleTrack | 4 |
| 47738017-4B459711-BFC09887-DC0FE7A2 | MovieSceneSpawnTrack, MovieScene3DTransformTrack, MovieScene3DAttachTrack, MovieSceneDoubleTrack | 4 |
| 7C67C781-4CFF765E-36546C9F-5B8BE398 | MovieSceneSpawnTrack, MovieScene3DTransformTrack, MovieScene3DAttachTrack, MovieSceneDoubleTrack | 4 |
| 8F8D92A2-4E022196-31AB4D98-AFAEDB61 | MovieSceneSpawnTrack, MovieScene3DTransformTrack | 2 |


**LS_PukePlayer track sections:** section classes {"MovieScene3DTransformSection": 1, "MovieSceneAudioSection": 1, "MovieSceneCameraCutSection": 1, "MovieSceneCameraShakeSection": 7, "MovieSceneEventTriggerSection": 1, "MovieSceneFadeSection": 1, "MovieSceneFloatSection": 3, "MovieSceneSpawnSection": 1}; track classes {"MovieScene3DTransformTrack": 1, "MovieSceneAudioTrack": 1, "MovieSceneCameraCutTrack": 1, "MovieSceneCameraShakeTrack": 1, "MovieSceneEventTrack": 1, "MovieSceneFadeTrack": 1, "MovieSceneFloatTrack": 3, "MovieSceneSpawnTrack": 1}; possessables 2; top-level tracks 3.

| Binding GUID | Track classes | Tracks |
|---|---|---|
| 05A0A3C0-4FD909A5-D5072EA6-AE36D2D8 | MovieSceneFloatTrack, MovieSceneFloatTrack, MovieSceneFloatTrack | 3 |
| A023D162-4B995CBC-16E59ABA-74983364 | MovieScene3DTransformTrack, MovieSceneSpawnTrack, MovieSceneCameraShakeTrack | 3 |


### 10.4 Camera components placed in maps

| Map | Actor | Actor class | Component | Component class | Camera type | World location | Camera asset ref |
|---|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame | BP_WarpPoint_C_0 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [1.5955, -137.9325, 254.5763] | - |
| LV_Sandbox_MainGame_GamePlay | BP_PL0000_C_0 | BP_Drinker_Player_C | GameplayCamera | GameplayCameraComponent | GameplayCameraComponent | [0, -20, 170] | {"CameraAsset": {"asset_path": "/Game/Bacchus/Gameplay/Camera/CA_PlayerCamera", "ref": "CA_PlayerCamera", "type": "CameraAsset"}, "Parameters": {"SerialSize": 2 |
| LV_Sandbox_MainGame_GamePlay | BP_Player_Search_C_1 | BP_Player_Search_C | GameplayCamera | GameplayCameraComponent | GameplayCameraComponent | [0, 0, 159.0011] | {"CameraAsset": {"asset_path": "/Game/Bacchus/Gameplay/Camera/CA_PlayerCamera", "ref": "CA_PlayerCamera", "type": "CameraAsset"}, "Parameters": {"SerialSize": 2 |
| LV_Sandbox_MainGame_GamePlay | Actor_3 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [-1410.8485, -633.3198, -410] | - |
| LV_Sandbox_MainGame_GamePlay | BP_WarpPoint_C_1 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [0, 0, 229.0011] | - |
| LV_Sandbox_MainGame_GamePlay | BP_WarpPoint_C_2 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [808.923, -181.3398, 235] | - |
| LV_Sandbox_MainGame_GamePlay | BP_WarpPoint_C_3 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [609.7372, -66.3397, 325] | - |
| LV_Sandbox_MainGame_GamePlay | BP_WarpPoint_C_4 | BP_WarpPoint_C | Camera | CameraComponent | CameraComponent | [539.5514, 17.6603, 159.0011] | - |
| LV_Sandbox_MainGame_InteractObject | BP_InteractObjectReward_C_10 | BP_InteractObjectReward_C | KeyImagePivot | BCS_FaceCameraComponent | BCS_FaceCameraComponent | [-80.0232, -155, 154.1407] | - |
| LV_Sandbox_MainGame_InteractObject | BP_InteractObjectReward_C_13 | BP_InteractObjectReward_C | KeyImagePivot | BCS_FaceCameraComponent | BCS_FaceCameraComponent | [91.4832, -136.4271, 143.5407] | - |
| LV_Sandbox_MainGame_InteractObject | BP_InteractObjectReward_C_3 | BP_InteractObjectReward_C | KeyImagePivot | BCS_FaceCameraComponent | BCS_FaceCameraComponent | [-96.683, -128.591, 139.734] | - |


## 11. Scene composition — 22 cooked maps

All 22 cooked maps are resolved directly from the render dump: 21 game maps and 1 engine entry map (`/Engine/Maps/Entry`), grouped as {'boot': 1, 'engine_entry': 1, 'main_game_persistent_world': 1, 'main_game_streaming_level': 19}. Totals: 514 actors, 836 components, 80 lights, 11 camera components, 9 post-process volumes, 44 MaterialInstanceDynamic objects, 38 engine-primitive placements.

### 11.1 Aggregate scene metrics

| Scene metric | Value |
|---|---|
| Actors | 514 |
| Components | 836 |
| StaticMeshComponents | 357 = 315 inventory GLB + 38 engine primitives + 4 no mesh ref + 0 unresolved |
| PaperFlipbookComponents | 46 = 22 resolved + 24 no source ref + 0 unresolved |
| PaperSpriteComponents | 16 = 16 resolved + 0 no source + 0 unresolved |
| SkeletalMeshComponents | 1 (with SkeletalMesh assigned: 0) |
| Niagara / Widget / PostProcess / Audio components | 2 / 2 / 9 / 22 |
| Lights | {"directional": 5, "point": 12, "rect": 3, "sky": 4, "spot": 56, "total": 80} |
| Camera components | {"BCS_FaceCameraComponent": 3, "CameraComponent": 6, "GameplayCameraComponent": 2, "total": 11} |
| Post-process volumes | 9 (9 with settings), 9 components (4 with settings), custom blendable unique assets 2 |
| MIDs | 44 total, 44 parents resolved, 40/40 texture params resolved |
| Blueprint templates | actor templates {'path_index': 101} unresolved 0; component templates {'path_index': 368} unresolved 0 |
| Attachment chains | unresolved attach parents 0, cycles 0, socket attachments 3/3 resolved |
| Streaming | 19/19 links resolved across 1 persistent world(s) (5 always-loaded, 14 dynamic, 1 locked) |
| Engine primitive placements | {"/Engine/BasicShapes/Cone": 1, "/Engine/BasicShapes/Cube": 1, "/Engine/BasicShapes/Cylinder": 1, "/Engine/BasicShapes/Plane": 32, "/Engine/EngineMeshes/Sphere": 3} |
| Usage counts | {"engine_mesh_placements": 38, "flipbooks_placed": 3, "materials_referenced": 126, "meshes_placed": 87, "other_assets_referenced": 3, "sprites_placed": 2} |


### 11.2 Map composition table (22 maps)

| Map | Group | Actors | Comps | SM inv/eng/noref | FB res/noref | Sprites | Lights total(types) | Cameras | PP volumes | PP comps | MIDs | Streaming |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Boot | boot | 3 | 2 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | persistent |
| Entry | engine_entry | 2 | 1 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | persistent |
| LV_Sandbox_MainGame | main_game_persistent_world | 4 | 17 | 0/1/0 | 0/2 | 0 | 0 (0s/0p/0d/0k/0r) | 1 | 0 | 0 | 0 | persistent |
| LV_Sandbox_MainGame_Collision | main_game_streaming_level | 1 | 0 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Env | main_game_streaming_level | 118 | 153 | 111/2/3 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 36 | streamed by LV_Sandbox_MainGame:LevelStreamingAlwaysLoaded |
| LV_Sandbox_MainGame_Fog_Event000 | main_game_streaming_level | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Fog_MainGame | main_game_streaming_level | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Fog_Seach_Lose | main_game_streaming_level | 3 | 12 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 1 | 1 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Fog_Seach_Win | main_game_streaming_level | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_GamePlay | main_game_streaming_level | 16 | 81 | 11/10/0 | 3/1 | 0 | 4 (1s/3p/0d/0k/0r) | 7 | 0 | 0 | 2 | streamed by LV_Sandbox_MainGame:LevelStreamingAlwaysLoaded |
| LV_Sandbox_MainGame_InteractObject | main_game_streaming_level | 52 | 188 | 16/6/0 | 8/21 | 16 | 0 (0s/0p/0d/0k/0r) | 3 | 0 | 0 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingAlwaysLoaded |
| LV_Sandbox_MainGame_Light_Event000 | main_game_streaming_level | 42 | 53 | 17/5/0 | 0/0 | 0 | 15 (14s/0p/1d/0k/0r) | 0 | 2 | 1 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Light_MainGame | main_game_streaming_level | 24 | 32 | 9/3/0 | 0/0 | 0 | 9 (7s/0p/1d/1k/0r) | 0 | 1 | 1 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Light_MainGame_Backup | main_game_streaming_level | 22 | 30 | 9/4/0 | 0/0 | 0 | 6 (4s/0p/1d/1k/0r) | 0 | 1 | 1 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Light_Search | main_game_streaming_level | 38 | 48 | 15/3/0 | 0/0 | 0 | 16 (14s/0p/1d/1k/0r) | 0 | 2 | 1 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Light_Search_Backup | main_game_streaming_level | 38 | 48 | 15/3/0 | 0/0 | 0 | 16 (12s/2p/1d/1k/0r) | 0 | 2 | 1 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_MainGame_Prop | main_game_streaming_level | 112 | 112 | 102/0/1 | 9/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingAlwaysLoaded |
| LV_Sandbox_MainGame_Sequencer | main_game_streaming_level | 1 | 0 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_Opening_Env | main_game_streaming_level | 3 | 2 | 2/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingAlwaysLoaded |
| LV_Sandbox_Opening_Light | main_game_streaming_level | 15 | 14 | 0/0/0 | 0/0 | 0 | 14 (4s/7p/0d/0k/3r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_Opening_Prop | main_game_streaming_level | 11 | 10 | 8/0/0 | 2/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 0 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |
| LV_Sandbox_SearchMode_Fam | main_game_streaming_level | 3 | 6 | 0/1/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 | 1 | streamed by LV_Sandbox_MainGame:LevelStreamingDynamic |


Per-map details in `scene.items[]`: `actors[]` (name, class, template ref, properties, components with local/world transforms, mesh/flipbook/sprite/material refs), `mids[]`, `world`, `world_settings`, `persistent_level`, `streaming_levels`, `streamed_by` and `summary`. World transforms are statically composed from serialized Relative* values merged with Blueprint templates (actor templates 101, component templates 368, 0 unresolved) and AttachParent chains (0 unresolved, 0 cycles).

### 11.3 Bar/title/opening scene notes

**Title / boot / persistent world:**

| Map | Actors | Comps | Actor classes | SM engine | FB no-ref | Cameras | Streaming |
|---|---|---|---|---|---|---|---|
| Boot | 3 | 2 | BCS_WorldSettings:1, BP_TitleMediaSound_C:1, Boot_C:1 | 0 | 0 | 0 | n/a |
| Entry | 2 | 1 | BCS_WorldSettings:1, PlayerStart:1 | 0 | 0 | 0 | n/a |
| LV_Sandbox_MainGame | 4 | 17 | BCS_WorldSettings:1, BP_BT0000_C:1, BP_WarpPoint_C:1, LV_Sandbox_MainGame_C:1 | 1 | 2 | 1 | persistent |


- `Boot` is a tiny title/menu map: `Boot_C` + `BP_TitleMediaSound_C` + `BCS_WorldSettings` (3 actors, 2 components, no renderables, no lights, no cameras). Title media playback is driven by the title UMG/media scripts (p10/p61) and the Boot map's media sound component; it is not a 3D lit scene.
- `Entry` (`/Engine/Maps/Entry`) holds only `BCS_WorldSettings` + `PlayerStart`; it is the engine default entry map, not game art.
- `LV_Sandbox_MainGame` is the persistent main-game world (4 actors, 17 components, 19 streaming levels, 1 CameraComponent and 1 engine plane / 2 no-ref flipbooks that carry the background transition); the playable bar environment lives in the 19 streamed `LV_Sandbox_MainGame_*` levels below.

**Opening sequence levels (`LV_Sandbox_Opening_*`)**

| Map | Actors | Comps | SM inv/eng/noref | FB res/noref | Sprites | Lights | Cameras | PP vols | MIDs |
|---|---|---|---|---|---|---|---|---|---|
| LV_Sandbox_Opening_Env | 3 | 2 | 2/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 |
| LV_Sandbox_Opening_Light | 15 | 14 | 0/0/0 | 0/0 | 0 | 14 (4s/7p/0d/0k/3r) | 0 | 0 | 0 |
| LV_Sandbox_Opening_Prop | 11 | 10 | 8/0/0 | 2/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 |


**Main-game streamed levels (`LV_Sandbox_MainGame_*`)**

| Map | Actors | Comps | SM inv/eng/noref | FB res/noref | Sprites | Lights | Cameras | PP vols | MIDs |
|---|---|---|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_Collision | 1 | 0 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 |
| LV_Sandbox_MainGame_Env | 118 | 153 | 111/2/3 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 36 |
| LV_Sandbox_MainGame_Fog_Event000 | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 |
| LV_Sandbox_MainGame_Fog_MainGame | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 |
| LV_Sandbox_MainGame_Fog_Seach_Lose | 3 | 12 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 1 | 1 |
| LV_Sandbox_MainGame_Fog_Seach_Win | 2 | 9 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 1 |
| LV_Sandbox_MainGame_GamePlay | 16 | 81 | 11/10/0 | 3/1 | 0 | 4 (1s/3p/0d/0k/0r) | 7 | 0 | 2 |
| LV_Sandbox_MainGame_InteractObject | 52 | 188 | 16/6/0 | 8/21 | 16 | 0 (0s/0p/0d/0k/0r) | 3 | 0 | 1 |
| LV_Sandbox_MainGame_Light_Event000 | 42 | 53 | 17/5/0 | 0/0 | 0 | 15 (14s/0p/1d/0k/0r) | 0 | 2 | 0 |
| LV_Sandbox_MainGame_Light_MainGame | 24 | 32 | 9/3/0 | 0/0 | 0 | 9 (7s/0p/1d/1k/0r) | 0 | 1 | 0 |
| LV_Sandbox_MainGame_Light_MainGame_Backup | 22 | 30 | 9/4/0 | 0/0 | 0 | 6 (4s/0p/1d/1k/0r) | 0 | 1 | 0 |
| LV_Sandbox_MainGame_Light_Search | 38 | 48 | 15/3/0 | 0/0 | 0 | 16 (14s/0p/1d/1k/0r) | 0 | 2 | 0 |
| LV_Sandbox_MainGame_Light_Search_Backup | 38 | 48 | 15/3/0 | 0/0 | 0 | 16 (12s/2p/1d/1k/0r) | 0 | 2 | 0 |
| LV_Sandbox_MainGame_Prop | 112 | 112 | 102/0/1 | 9/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 |
| LV_Sandbox_MainGame_Sequencer | 1 | 0 | 0/0/0 | 0/0 | 0 | 0 (0s/0p/0d/0k/0r) | 0 | 0 | 0 |


Bar-area / gameplay map highlights (derived from the table above):

- `LV_Sandbox_MainGame_Env`: 118 actors / 153 components, 111 converted bar meshes + 2 engine planes + 3 no-ref components, 36 MIDs, no lights/cameras (separate light levels).
- `LV_Sandbox_MainGame_GamePlay` (board/drinker gameplay): 16 actors / 81 components, 11 inventory meshes + 10 engine planes, 3/4 flipbook components resolved, 7 camera components (5 CameraComponent + 2 GameplayCameraComponent), 4 lights, 2 MIDs, 3 socket attachments.
- `LV_Sandbox_MainGame_Prop`: 112 actors, 102 converted prop meshes (+1 runtime-assigned), 9 resolved flipbook props, no lights.
- `LV_Sandbox_MainGame_InteractObject`: 52 actors, 8 resolved + 21 no-ref flipbook components (Fam search/memo visuals), 16 sprite components (`S_RabbitMemo_Temp`), 3 face cameras (`BCS_FaceCameraComponent`).
- `LV_Sandbox_MainGame_Light_MainGame`: 9 lights (spot 7, point 0, directional 1, sky 1, rect 0), 1 PP volumes, 1 PP components.
- `LV_Sandbox_MainGame_Light_Event000`: 15 lights (spot 14, point 0, directional 1, sky 0, rect 0), 2 PP volumes, 1 PP components.
- `LV_Sandbox_MainGame_Light_Search`: 16 lights (spot 14, point 0, directional 1, sky 1, rect 0), 2 PP volumes, 1 PP components.
- `LV_Sandbox_MainGame_Light_MainGame_Backup`: 6 lights (spot 4, point 0, directional 1, sky 1, rect 0), 1 PP volumes, 1 PP components.
- `LV_Sandbox_MainGame_Light_Search_Backup`: 16 lights (spot 12, point 2, directional 1, sky 1, rect 0), 2 PP volumes, 1 PP components.
- `LV_Sandbox_Opening_Light`: 14 lights (spot 4, point 7, directional 0, sky 0, rect 3), 0 PP volumes, 0 PP components.

### 11.4 Lighting

Light components by map (from serialized `*LightComponent` placement; directional/sky lights carry no location, spot/point/rect lights carry world transforms in `scene.items[].actors[].components[]`):

| Map | Total | Spot | Point | Directional | Sky | Rect |
|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_GamePlay | 4 | 1 | 3 | 0 | 0 | 0 |
| LV_Sandbox_MainGame_Light_Event000 | 15 | 14 | 0 | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Light_MainGame | 9 | 7 | 0 | 1 | 1 | 0 |
| LV_Sandbox_MainGame_Light_MainGame_Backup | 6 | 4 | 0 | 1 | 1 | 0 |
| LV_Sandbox_MainGame_Light_Search | 16 | 14 | 0 | 1 | 1 | 0 |
| LV_Sandbox_MainGame_Light_Search_Backup | 16 | 12 | 2 | 1 | 1 | 0 |
| LV_Sandbox_Opening_Light | 14 | 4 | 7 | 0 | 0 | 3 |


Fleet light total: 80 = 56 spot + 12 point + 5 directional + 4 sky + 3 rect.

### 11.5 Post-process volumes and custom blendables

| Map | Actor | Actor class | Component | Class | Priority | Blend radius | Has settings | Weighted blendables |
|---|---|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_Fog_Event000 | BP_SRS_Fog_C_0 | BP_SRS_Fog_C | PostProcess | PostProcessComponent | - | 0 | yes | Main (postprocess_gameplay) w=1 |
| LV_Sandbox_MainGame_Fog_MainGame | BP_SRS_Fog_C_0 | BP_SRS_Fog_C | PostProcess | PostProcessComponent | - | 0 | yes | Main (postprocess_gameplay) w=1 |
| LV_Sandbox_MainGame_Fog_Seach_Lose | BP_SRS_Fog_C_0 | BP_SRS_Fog_C | PostProcess | PostProcessComponent | - | 0 | yes | Main (postprocess_gameplay) w=1 |
| LV_Sandbox_MainGame_Fog_Seach_Win | BP_SRS_Fog_C_0 | BP_SRS_Fog_C | PostProcess | PostProcessComponent | - | 0 | yes | Main (postprocess_gameplay) w=1 |
| LV_Sandbox_MainGame_Light_Event000 | BP_StylizedRenderingSystem_C_1 | BP_StylizedRenderingSystem_C | PostProcess | PostProcessComponent | - | 0 | no | - |
| LV_Sandbox_MainGame_Light_MainGame | BP_StylizedRenderingSystem_C_1 | BP_StylizedRenderingSystem_C | PostProcess | PostProcessComponent | - | 0 | no | - |
| LV_Sandbox_MainGame_Light_MainGame_Backup | BP_StylizedRenderingSystem_C_1 | BP_StylizedRenderingSystem_C | PostProcess | PostProcessComponent | - | 0 | no | - |
| LV_Sandbox_MainGame_Light_Search | BP_StylizedRenderingSystem_C_1 | BP_StylizedRenderingSystem_C | PostProcess | PostProcessComponent | - | 0 | no | - |
| LV_Sandbox_MainGame_Light_Search_Backup | BP_StylizedRenderingSystem_C_1 | BP_StylizedRenderingSystem_C | PostProcess | PostProcessComponent | - | 0 | no | - |


Custom post-process blendable assets referenced by map volumes:

| Map | Actor | Asset | Path | Class | Weight | Underlying material | p79 category | p79 fidelity |
|---|---|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_Fog_Seach_Lose | PostProcessVolume_0 | DA_PPDark_SearchLose | /Game/Bacchus/Art/PostProcess/DA_PPDark_SearchLose | BCS_PostProcessDarkBlendable | 1 | M_PostProcess_Drunk | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt |
| LV_Sandbox_MainGame_Light_MainGame | PostProcessVolume_0 | DA_PPDark_MainGame | /Game/Bacchus/Art/PostProcess/DA_PPDark_MainGame | BCS_PostProcessDarkBlendable | 0.98 | M_PostProcess_Drunk | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt |
| LV_Sandbox_MainGame_Light_MainGame_Backup | PostProcessVolume_0 | DA_PPDark_MainGame | /Game/Bacchus/Art/PostProcess/DA_PPDark_MainGame | BCS_PostProcessDarkBlendable | 0.98 | M_PostProcess_Drunk | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt |


### 11.6 MaterialInstanceDynamic (44)

44 MID objects across maps; parents resolved 44/44; texture parameters resolved 40/40. Per map: {"LV_Sandbox_MainGame_Env": 36, "LV_Sandbox_MainGame_Fog_Event000": 1, "LV_Sandbox_MainGame_Fog_MainGame": 1, "LV_Sandbox_MainGame_Fog_Seach_Lose": 1, "LV_Sandbox_MainGame_Fog_Seach_Win": 1, "LV_Sandbox_MainGame_GamePlay": 2, "LV_Sandbox_MainGame_InteractObject": 1, "LV_Sandbox_SearchMode_Fam": 1}.

| Map | MID | Outer type | Owner actor | Owner component | Parent | p79 category | p79 fidelity | Texture params | Scalar params | Vector params |
|---|---|---|---|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_0 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_1 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_10 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_11 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_2 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_3 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_4 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_5 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_6 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_7 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_8 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_9 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_2 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_34 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_35 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_36 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_37 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_38 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_39 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_4 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_40 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_41 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_42 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_43 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_44 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_46 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_47 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_48 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_49 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_50 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_51 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_52 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_53 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_54 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_55 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Env | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | StaticMeshActor_56 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_Fog_Event000 | Main | BP_SRS_Fog_C | BP_SRS_Fog_C_0 | - | M_Fog | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | 0 | 8 | 7 |
| LV_Sandbox_MainGame_Fog_MainGame | Main | BP_SRS_Fog_C | BP_SRS_Fog_C_0 | - | M_Fog | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | 0 | 8 | 7 |
| LV_Sandbox_MainGame_Fog_Seach_Lose | Main | BP_SRS_Fog_C | BP_SRS_Fog_C_0 | - | M_Fog | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | 0 | 8 | 7 |
| LV_Sandbox_MainGame_Fog_Seach_Win | Main | BP_SRS_Fog_C | BP_SRS_Fog_C_0 | - | M_Fog | postprocess_gameplay | blocked_on_hdr_scene_and_depth_mrt | 0 | 8 | 7 |
| LV_Sandbox_MainGame_GamePlay | MID_BaseM_UnLitMasked_RemovePostProcess_0 | StaticMeshComponent | StaticMeshActor_0 | RuleIcon_Left | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_GamePlay | MID_BaseM_UnLitMasked_RemovePostProcess_0 | StaticMeshComponent | StaticMeshActor_0 | RuleIcon_Right | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_MainGame_InteractObject | MID_BaseM_UnLitMasked_RemovePostProcess_1 | BP_CommonProp_C | BP_CommonProp_C_0 | - | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |
| LV_Sandbox_SearchMode_Fam | MID_BaseM_UnLitMasked_RemovePostProcess_0 | StaticMeshComponent | BP_LookPlayerCamera_C_1 | Plane | BaseM_UnLitMasked_RemovePostProcess | masked_unlit_cutouts | high_for_state_and_unlit | 1 | 0 | 0 |


### 11.7 Actor class census across all maps

| Actor class | Placements |
|---|---|
| StaticMeshActor | 293 |
| SpotLight | 55 |
| BP_CommonProp_C | 37 |
| BCS_WorldSettings | 22 |
| BP_InteractObjectReward_C | 21 |
| PaperFlipbookActor | 11 |
| PointLight | 9 |
| PostProcessVolume | 9 |
| BP_InteractObject_Rabbit_C | 8 |
| BP_WarpPoint_C | 6 |
| BP_StylizedRenderingSystem_C | 5 |
| DirectionalLight | 5 |
| BP_SRS_Fog_C | 4 |
| SkyLight | 4 |
| BP_LPCandle_C | 3 |
| RectLight | 3 |
| Actor | 1 |
| BP_ApproachMessage_C | 1 |
| BP_BT0000_C | 1 |
| BP_Board_C | 1 |
| BP_DrinkBoard_C | 1 |
| BP_DrinkPlacementHandler_C | 1 |
| BP_Drinker_Player_C | 1 |
| BP_Event000_DoorMessage_C | 1 |
| BP_Event000_PassageBlock_C | 1 |
| BP_GrassPlacementHandler_C | 1 |
| BP_LookPlayerCamera_C | 1 |
| BP_Player_Search_C | 1 |
| BP_SendEventVolume_C | 1 |
| BP_TitleMediaSound_C | 1 |
| Boot_C | 1 |
| LV_Sandbox_MainGame_C | 1 |
| LV_Sandbox_MainGame_GamePlay_C | 1 |
| LV_Sandbox_MainGame_InteractObject_C | 1 |
| PlayerStart | 1 |


| Component class | Placements |
|---|---|
| StaticMeshComponent | 357 |
| BoxComponent | 78 |
| SceneComponent | 74 |
| SpotLightComponent | 56 |
| PaperFlipbookComponent | 46 |
| MaterialInstanceDynamic | 44 |
| ArrowComponent | 29 |
| AudioComponent | 21 |
| PaperSpriteComponent | 16 |
| PointLightComponent | 12 |
| BillboardComponent | 9 |
| BodySetup | 9 |
| BrushComponent | 9 |
| Model | 9 |
| PostProcessComponent | 9 |
| TimelineComponent | 7 |
| CameraComponent | 6 |
| DirectionalLightComponent | 5 |
| BCS_AbilitySystemComponent | 4 |
| SkyLightComponent | 4 |
| BCS_FaceCameraComponent | 3 |
| CapsuleComponent | 3 |
| RectLightComponent | 3 |
| BCS_DrinkerInitializeComponent | 2 |
| BCS_DrinkerSkillComponent | 2 |
| BCS_DrinkerStatusComponent | 2 |
| BCS_MediaPlayerHandler | 2 |
| GameplayCameraComponent | 2 |
| NiagaraComponent | 2 |
| PaperZDAnimationComponent | 2 |
| SIB_SteamNativeInputBridge | 2 |
| WidgetComponent | 2 |
| BCS_FamLipSyncComponent | 1 |
| ChaosDebugDrawComponent | 1 |
| CharacterMovementComponent | 1 |
| MediaSoundComponent | 1 |
| SkeletalMeshComponent | 1 |


Socket attachments resolved via parent mesh sockets:

| Map | Actor | Component | Class | Attach parent | Socket | World location |
|---|---|---|---|---|---|---|
| LV_Sandbox_MainGame_GamePlay | StaticMeshActor_1 | PF_FIRE_A_TYPEA | PaperFlipbookComponent | StaticMeshComponent0 | Effect | [-1292.6634, -682.7153, -413.5786] |
| LV_Sandbox_MainGame_GamePlay | StaticMeshActor_2 | PF_FIRE_A_TYPEA | PaperFlipbookComponent | StaticMeshComponent0 | Effect | [-1308.17, -707.1527, -412.5882] |
| LV_Sandbox_MainGame_GamePlay | StaticMeshActor_3 | PF_FIRE_A_TYPEA | PaperFlipbookComponent | StaticMeshComponent0 | Effect | [-1300.4767, -694.811, -409.2594] |


## 12. Gaps, caveats and blockers

| # | Gap id | Area | Classification |
|---|---|---|---|
| G1 | skeletal_3d_content_absent | skeletons_animations | confirmed_finding |
| G2 | glb_vertex_count_delta_vs_dto_inventory | meshes | measured_divergence |
| G3 | glb_lod_selection_policy | meshes | documented_caveat |
| G4 | material_graph_and_shader_bytecode_not_recovered | materials | confirmed_gap |
| G5 | mesh_material_slot_engine_defaults_and_nulls | materials | documented_caveat |
| G6 | referenced_textures_skipped_in_texture_inventory | textures | confirmed_gap |
| G7 | map_engine_raw_material_overrides_outside_inventory | scene_composition | documented_caveat |
| G8 | map_components_without_serialized_asset_ref | scene_composition | confirmed_gap |
| G9 | engine_primitive_placements_not_converted | scene_composition | documented_caveat |
| G10 | runtime_blueprint_motion_not_baked | scene_composition | documented_caveat |
| G11 | movie_scene_and_widget_animation_scope | cameras_sequences | confirmed_finding |
| G12 | comic_movie_data_assets_outside_fam_anims_table | cutins | confirmed_finding |
| G13 | bundle_manifest_video_preview_encodes | movies | documented_caveat |
| G14 | texture_payload_validation_owned_by_texture_tasks | textures | documented_caveat |
| G15 | console_gnm_rendering_pending | renderer | blocker_external_hardware |
| G16 | chobi_asset_table_test_placeholder_unresolved | cutins | confirmed_gap |


### G1. `skeletal_3d_content_absent` (confirmed_finding)

The shipped UE5.8 game contains zero skeletal 3D assets: raw render dump has 0 game exports of SkeletalMesh, Skeleton, PhysicsAsset, AnimSequence, AnimMontage, AnimBlueprint, BlendSpace and SkeletalMeshLODSettings. All 89 converted static-mesh GLBs have skins=0, animations=0 and no JOINTS_n/WEIGHTS_n attributes. The two SkeletalMeshComponent exports (one live component + CDO/template) have no SkeletalMesh assigned. There are no skin weights, bones, skeletons or 3D animation clips to convert; character/cut-in animation is 2D PaperFlipbook/Paper2D + h264 movies + camera rigs/LevelSequences.

**Next probe:** None required for static content; optional runtime check that no SkeletalMesh is loaded dynamically via p50 UObject census.

```json
{
 "glb_animations_total": 0,
 "glb_attribute_presence": {
  "NORMAL": 89,
  "POSITION": 89,
  "TANGENT": 89,
  "TEXCOORD_0": 89,
  "TEXCOORD_1": 89,
  "TEXCOORD_2": 89,
  "TEXCOORD_3": 89,
  "TEXCOORD_4": 89,
  "TEXCOORD_5": 89,
  "TEXCOORD_6": 89,
  "TEXCOORD_7": 89,
  "_UE_COLOR_0": 89
 },
 "glb_skins_total": 0,
 "skeletal_class_counts": {
  "AnimBlueprint": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "AnimMontage": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "AnimSequence": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "BlendSpace": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "PhysicsAsset": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "SkeletalMesh": {
   "engine_exports": 0,
   "game_exports": 0
  },
  "Skeleton": {
   "engine_exports": 0,
   "game_exports": 0
  }
 },
 "skeletal_mesh_components": [
  {
   "export_name": "CharacterMesh0",
   "has_skeletal_mesh": false,
   "package": "/Game/Bacchus/Gameplay/Search/Player/BP_Player_Search"
  },
  {
   "export_name": "CharacterMesh0",
   "has_skeletal_mesh": false,
   "package": "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_GamePlay"
  }
 ]
}
```

### G2. `glb_vertex_count_delta_vs_dto_inventory` (measured_divergence)

29 of 89 GLB payloads have a lower vertex count than the CUE4Parse DTO/raw vertex count recorded in analysis/models/model_inventory.json (GLB total 639322 vs DTO total 644584). Index/triangle counts, material slots and bounds match; the delta is a vertex-welding/deduplication effect in the SharpGLTF export path or DTO accessor accounting, not missing triangles. Hypothesis: GLB export re-welds vertices with identical attribute tuples; confirming requires comparing per-primitive accessor counts with CUE4Parse FStaticMeshLODResources.

**Next probe:** Instrument tools/e05_models ModelProbe to log DTO vertex stream length per primitive and compare with GLB POSITION accessor count for these meshes.

```json
{
 "items": [
  {
   "delta": -802,
   "glb_vertices": 52194,
   "inventory_vertices": 52996,
   "name": "Bone_1"
  },
  {
   "delta": -2139,
   "glb_vertices": 101101,
   "inventory_vertices": 103240,
   "name": "Bone_14"
  },
  {
   "delta": -32,
   "glb_vertices": 13130,
   "inventory_vertices": 13162,
   "name": "SM_Broom"
  },
  {
   "delta": -1,
   "glb_vertices": 3398,
   "inventory_vertices": 3399,
   "name": "SM_Dices_DND_D20"
  },
  {
   "delta": -29,
   "glb_vertices": 818,
   "inventory_vertices": 847,
   "name": "SM_Door02"
  },
  {
   "delta": -13,
   "glb_vertices": 1786,
   "inventory_vertices": 1799,
   "name": "SM_Door03"
  },
  {
   "delta": -6,
   "glb_vertices": 9423,
   "inventory_vertices": 9429,
   "name": "SM_Gramophone01"
  },
  {
   "delta": -1,
   "glb_vertices": 30597,
   "inventory_vertices": 30598,
   "name": "SM_Hourglass01"
  },
  {
   "delta": -3,
   "glb_vertices": 2512,
   "inventory_vertices": 2515,
   "name": "SM_Knife1"
  },
  {
   "delta": -25,
   "glb_vertices": 1029,
   "inventory_vertices": 1054,
   "name": "SM_Lamp01"
  },
  {
   "delta": -1657,
   "glb_vertices": 103483,
   "inventory_vertices": 105140,
   "name": "SM_OvalMirrorFrame01"
  },
  {
   "delta": -18,
   "glb_vertices": 320,
   "inventory_vertices": 338,
   "name": "SM_Picture06"
  },
  {
   "delta": -50,
   "glb_vertices": 424,
   "inventory_vertices": 474,
   "name": "SM_Picture10"
  },
  {
   "delta": -43,
   "glb_vertices": 14615,
   "inventory_vertices": 14658,
   "name": "SM_ReliefFront01"
  },
  {
   "delta": -49,
   "glb_vertices": 13058,
   "inventory_vertices": 13107,
   "name": "SM_ReliefFront02"
  },
  {
   "delta": -30,
   "glb_vertices": 14504,
   "inventory_vertices": 14534,
   "name": "SM_ReliefLeaf01"
  },
  {
   "delta": -39,
   "glb_vertices": 14825,
   "inventory_vertices": 14864,
   "name": "SM_ReliefLeaf02"
  },
  {
   "delta": -44,
   "glb_vertices": 15314,
   "inventory_vertices": 15358,
   "name": "SM_ReliefSide01"
  },
  {
   "delta": -36,
   "glb_vertices": 14791,
   "inventory_vertices": 14827,
   "name": "SM_ReliefSide02L"
  },
  {
   "delta": -45,
   "glb_vertices": 14812,
   "inventory_vertices": 14857,
   "name": "SM_ReliefSide02R"
  },
  {
   "delta": -19,
   "glb_vertices": 12369,
   "inventory_vertices": 12388,
   "name": "SM_ReliefSide03"
  },
  {
   "delta": -16,
   "glb_vertices": 11700,
   "inventory_vertices": 11716,
   "name": "SM_ReliefSide04"
  },
  {
   "delta": -101,
   "glb_vertices": 23721,
   "inventory_vertices": 23822,
   "name": "SM_Shelf01"
  },
  {
   "delta": -19,
   "glb_vertices": 5244,
   "inventory_vertices": 5263,
   "name": "SM_Sink01"
  },
  {
   "delta": -1,
   "glb_vertices": 3670,
   "inventory_vertices": 3671,
   "name": "SM_Sofa01"
  },
  {
   "delta": -2,
   "glb_vertices": 134,
   "inventory_vertices": 136,
   "name": "SM_Table01"
  },
  {
   "delta": -15,
   "glb_vertices": 1244,
   "inventory_vertices": 1259,
   "name": "SM_Wall01"
  },
  {
   "delta": -1,
   "glb_vertices": 174,
   "inventory_vertices": 175,
   "name": "SM_Wall02"
  },
  {
   "delta": -26,
   "glb_vertices": 2127,
   "inventory_vertices": 2153,
   "name": "SM_Wall03"
  }
 ],
 "mismatch_count": 29,
 "total_delta": -5262
}
```

### G3. `glb_lod_selection_policy` (documented_caveat)

CUE4Parse EMeshQuality.Highest selected the first LOD whose bSkipLod is false, which is not always raw LOD index 0. Meshes affected: SM_FruitBowl01, SM_Toilet01. These GLBs match the model_inventory triangle count but not raw LOD0; lower-detail LODs are intentionally skipped by bSkipLod. Raw LOD triangle counts for every LOD are preserved in meshes.items[].raw_lods.

**Next probe:** None for a single-LOD renderer; if a lower LOD is ever required, add an explicit LOD override in ModelProbe and re-export.

```json
[
 {
  "glb_triangles": 6952,
  "model_inventory_triangles": 6952,
  "name": "SM_FruitBowl01",
  "raw_lod_triangles": [
   55620,
   27809,
   13905,
   6952,
   3477
  ],
  "triangles_lod_index": 3
 },
 {
  "glb_triangles": 8082,
  "model_inventory_triangles": 8082,
  "name": "SM_Toilet01",
  "raw_lod_triangles": [
   129303,
   64651,
   32325,
   16163,
   8082
  ],
  "triangles_lod_index": 4
 }
]
```

### G4. `material_graph_and_shader_bytecode_not_recovered` (confirmed_gap)

305 material-family entries are inventoried: 104 Material + 159 MaterialInstanceConstant with converted parameter JSONs (263 payloads) and 42 MaterialFunction entries with no cooked parameter payload (not_applicable). The UE material graph node bytecode, HLSL translation and compiled shader bytecode were not extracted; p79's material_gnm_map.json joins 263/263 interface materials with GNM pass/blend/depth/cull/sampler/lighting hints and fidelity_level, but MaterialFunction internals and exact texture-sampling math remain renderer-authoring work.

**Next probe:** p79/GNM shader authoring from p79 hints + material parameter JSONs; use p23/p61 GNM probe renders to validate each category on OpenGNM.

```json
{
 "by_class": {
  "Material": 104,
  "MaterialFunction": 42,
  "MaterialInstanceConstant": 159
 },
 "by_p79_category": {
  "additive_unlit_effects": 4,
  "adv_stylized_default_lit": 67,
  "chroma_key_media": 6,
  "fab_pbr_default_lit": 32,
  "masked_unlit_cutouts": 10,
  "paper2d_sprite_flipbook": 4,
  "postprocess_debug_calibration": 5,
  "postprocess_gameplay": 31,
  "postprocess_srs_outline_library": 25,
  "srs_material_attributes_masked": 29,
  "srs_material_attributes_translucent": 3,
  "t2darray_animation": 2,
  "translucent_lit_glass": 1,
  "translucent_unlit_effects": 19,
  "ui_umg_3d_materials": 12,
  "unlit_opaque_props": 13
 },
 "by_p79_fidelity_level": {
  "approximate_pbr_reconstruction": 32,
  "approximate_reconstruction_required": 113,
  "blocked_no_postprocess_and_debug_only": 5,
  "blocked_on_array_texture_upload": 2,
  "blocked_on_hdr_scene_and_depth_mrt": 31,
  "blocked_on_video_decode": 6,
  "blocked_zero_direct_references_and_no_postprocess": 25,
  "high_for_state_and_texture": 4,
  "high_for_state_and_unlit": 10,
  "high_for_state_approximate_for_falloff": 4,
  "high_for_state_approximate_for_math": 19,
  "implementable_ui_approximate_effects": 12
 },
 "material_functions_without_payload": [
  "MF_ColorBanding",
  "MF_DFAO",
  "MF_ES2_ES3_1_ErrorMessage",
  "MF_FakeDirectionLight",
  "MF_FamMouthOverlay",
  "MF_RimLights",
  "MF_SRS_ApplyGradient",
  "MF_SRS_AttributeReader",
  "MF_SRS_MetallicSwitch_V1",
  "MF_SRS_MetallicSwitch_V3",
  "MF_SRS_SceneTexture_LightColor",
  "MF_SRS_SceneTexture_Lighting",
  "MF_TangentToWorldSpace_SRS",
  "MF_TriplanarMapping",
  "SRS_AttributeConverter",
  "SRS_CameraAlignedTexture",
  "SRS_Contrast_BW",
  "SRS_DefaultInputs",
  "SRS_DefaultInputs_Translucent",
  "SRS_DefaultTextureMapping",
  "SRS_GetSkyLightColor",
  "SRS_IfInRange_V3",
  "SRS_KeepN",
  "SRS_MF_CelShader",
  "SRS_MF_Fog",
  "SRS_MF_Outliner",
  "SRS_MaskBoundsFeathered",
  "SRS_MaskCustomDepth",
  "SRS_MaskSkySphere",
  "SRS_MaterialAttributes",
  "SRS_MetallicShading",
  "SRS_NormalStrength",
  "SRS_PatternFix",
  "SRS_PrimaryBoundsFeathering",
  "SRS_Replace-1",
  "SRS_ScaleV1",
  "SRS_SelectMin",
  "SRS_SmoothContrast_BW",
  "SRS_SwitchV3onInt",
  "SRS_TranslucentMaterial",
  "SRS_TranslucentMaterialAttributes",
  "SRS_WorldPositionFromDepth"
 ],
 "material_issues": {
  "raw_material_index_size": 337
 },
 "p79_join": {
  "interface_materials_total": 263,
  "joined_interface_materials": 263,
  "joined_material_functions": 42,
  "present": true
 }
}
```

### G5. `mesh_material_slot_engine_defaults_and_nulls` (documented_caveat)

Material slots across 89 meshes: {'engine_default': 14, 'game_inventory': 109, 'null': 2}. 2 slots are serialized null (no material asset) and 14 slots point at the engine default /Engine/EngineMaterials/WorldGridMaterial which is outside the 305 game material inventory. The renderer must choose a fallback material for these slots; no authored material payload exists for them in the game content.

**Next probe:** Decide renderer fallback (WorldGridMaterial checker or default gray) with p79; slot names preserved for overrides.

```json
{
 "engine_default_slots": [
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_BoardLiquid_Wave",
   "slot": "defaultMat"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_DrinkPlane",
   "slot": "lambert1"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefFront01",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefFront02",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefLeaf01",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefLeaf02",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefSide01",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefSide02L",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefSide02R",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefSide03",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_ReliefSide04",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_TableMat",
   "slot": "Material_0"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_Wall03",
   "slot": "lambert1"
  },
  {
   "material": {
    "asset_path": "/Engine/EngineMaterials/WorldGridMaterial",
    "class": "Material",
    "name": "WorldGridMaterial",
    "raw_path": "/Engine/EngineMaterials/WorldGridMaterial.0"
   },
   "mesh": "SM_lightplane_A",
   "slot": "lambert1"
  }
 ],
 "null_slots": [
  {
   "mesh": "SM_CenterBottle03",
   "slot": "lambert1"
  },
  {
   "mesh": "SM_SideBottle01",
   "slot": "lambert3"
  }
 ]
}
```

### G6. `referenced_textures_skipped_in_texture_inventory` (confirmed_gap)

245 unique textures are referenced by scene3d materials/MICs/sprites/p79; 238 have converted payloads in analysis/textures/texture_inventory.json and 7 are skipped there (MediaTexture/Texture2DArray/virtual or unsupported texture kinds). These are runtime media/UI helper textures (movie output / media array / logo video), not missing static albedo. 7 listed with roles in evidence.

**Next probe:** Resolve through p24/p62 MediaTexture/Texture2DArray path or bind live MediaPlayer output on PS4; do not substitute placeholder textures.

```json
{
 "skipped_referenced_textures": [
  {
   "asset_path": "/Game/Bacchus/Movie/Logo/MP_Logo_Video",
   "roles": {
    "material_referenced_default": 1,
    "material_texture_parameter": 2,
    "p79_texture_ref": 2
   },
   "status": "skipped",
   "texture": "MP_Logo_Video"
  },
  {
   "asset_path": "/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video",
   "roles": {
    "material_referenced_default": 1,
    "material_texture_parameter": 2,
    "p79_texture_ref": 3
   },
   "status": "skipped",
   "texture": "MP_MainGame_Runskill_Video"
  },
  {
   "asset_path": "/Game/Bacchus/Art/UI/Boot/MT_Boot_Fam",
   "roles": {
    "mic_texture_parameter": 1,
    "p79_texture_ref": 1
   },
   "status": "skipped",
   "texture": "MT_Boot_Fam"
  },
  {
   "asset_path": "/Game/Bacchus/Movie/Event/MT_EventScript",
   "roles": {
    "material_referenced_default": 1,
    "material_texture_parameter": 2,
    "p79_texture_ref": 2
   },
   "status": "skipped",
   "texture": "MT_EventScript"
  },
  {
   "asset_path": "/Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_00",
   "roles": {
    "material_referenced_default": 1,
    "material_texture_parameter": 1,
    "mic_texture_parameter": 1,
    "p79_texture_ref": 4
   },
   "status": "skipped",
   "texture": "MT_MainGame_Fam_00"
  },
  {
   "asset_path": "/Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_01",
   "roles": {
    "material_referenced_default": 2,
    "material_texture_parameter": 1,
    "p79_texture_ref": 4
   },
   "status": "skipped",
   "texture": "MT_MainGame_Fam_01"
  },
  {
   "asset_path": "/Game/Bacchus/Art/Character/Player/Media/T2DArray_Empty",
   "roles": {
    "material_referenced_default": 2,
    "material_texture_parameter": 4,
    "p79_texture_ref": 6
   },
   "status": "skipped",
   "texture": "T2DArray_Empty"
  }
 ]
}
```

### G7. `map_engine_raw_material_overrides_outside_inventory` (documented_caveat)

3 map material-override references point at engine raw materials (present in the raw render dump under /Engine/...) that are not part of the 305 game material inventory (e.g. /Engine/EngineDebugMaterials/BlackUnlitMaterial and /Engine/BasicShapes/BasicShapeMaterial). They are utility/editor materials on preview/helper components, not bar art.

**Next probe:** Renderer handles engine debug/basic-shape materials as engine fallbacks (unlit black / basic gray); no game-art payload to convert.

```json
[
 {
  "actor": "StaticMeshActor_3",
  "component": "StaticMeshComponent0",
  "map": "LV_Sandbox_MainGame_Env",
  "material": {
   "asset_path": "/Engine/EngineDebugMaterials/BlackUnlitMaterial",
   "class": "Material",
   "engine_asset_in_raw": true,
   "in_material_inventory": false,
   "kind": "engine_raw_asset",
   "name": "BlackUnlitMaterial",
   "raw_asset_class": "Material",
   "raw_asset_in_raw": true,
   "resolved": false
  },
  "slot_index": 0
 },
 {
  "actor": "StaticMeshActor_0",
  "component": "ForCustomDepth_Back",
  "map": "LV_Sandbox_MainGame_GamePlay",
  "material": {
   "asset_path": "/Engine/BasicShapes/BasicShapeMaterial",
   "class": "Material",
   "engine_asset_in_raw": true,
   "in_material_inventory": false,
   "kind": "engine_raw_asset",
   "name": "BasicShapeMaterial",
   "raw_asset_class": "Material",
   "raw_asset_in_raw": true,
   "resolved": false
  },
  "slot_index": 0
 },
 {
  "actor": "StaticMeshActor_0",
  "component": "ForCustomDepth_Front",
  "map": "LV_Sandbox_MainGame_GamePlay",
  "material": {
   "asset_path": "/Engine/BasicShapes/BasicShapeMaterial",
   "class": "Material",
   "engine_asset_in_raw": true,
   "in_material_inventory": false,
   "kind": "engine_raw_asset",
   "name": "BasicShapeMaterial",
   "raw_asset_class": "Material",
   "raw_asset_in_raw": true,
   "resolved": false
  },
  "slot_index": 0
 }
]
```

### G8. `map_components_without_serialized_asset_ref` (confirmed_gap)

28 serialized map components have no asset reference in the cooked map (by kind: {'flipbook': 24, 'static_mesh': 4}). These are Blueprint components whose mesh/flipbook/sprite is assigned at runtime by construction scripts or gameplay data (e.g. board drink meshes, Fam flipbook fronts/backs, trick/prop visuals). Their world transforms and class are resolved but the runtime-bound asset cannot be recovered from the map alone.

**Next probe:** Recover Blueprint construction-script bindings (p23/p50 live UObject snapshots) or attach runtime-discovered mesh/flipbook names keyed by map/actor/component.

```json
{
 "by_kind": {
  "flipbook": 24,
  "static_mesh": 4
 },
 "by_property": {
  "SourceFlipbook": 24,
  "StaticMesh": 4
 },
 "components": [
  {
   "actor": "BP_BT0000_C_1",
   "actor_class": "BP_BT0000_C",
   "component": "PaperFlipbook_Back",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_BT0000_C_1",
   "actor_class": "BP_BT0000_C",
   "component": "PaperFlipbook_Front",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame",
   "property": "SourceFlipbook"
  },
  {
   "actor": "StaticMeshActor_383",
   "actor_class": "StaticMeshActor",
   "component": "StaticMeshComponent0",
   "component_class": "StaticMeshComponent",
   "kind": "static_mesh",
   "map": "LV_Sandbox_MainGame_Env",
   "property": "StaticMesh"
  },
  {
   "actor": "StaticMeshActor_60",
   "actor_class": "StaticMeshActor",
   "component": "StaticMeshComponent0",
   "component_class": "StaticMeshComponent",
   "kind": "static_mesh",
   "map": "LV_Sandbox_MainGame_Env",
   "property": "StaticMesh"
  },
  {
   "actor": "StaticMeshActor_62",
   "actor_class": "StaticMeshActor",
   "component": "StaticMeshComponent0",
   "component_class": "StaticMeshComponent",
   "kind": "static_mesh",
   "map": "LV_Sandbox_MainGame_Env",
   "property": "StaticMesh"
  },
  {
   "actor": "BP_PL0000_C_0",
   "actor_class": "BP_Drinker_Player_C",
   "component": "PaperFlipbook",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_GamePlay",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_0",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_1",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_10",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_11",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_12",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_13",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_14",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_15",
   "actor_class": "BP_InteractObjectReward_C",
   "component": "PF_GHOST_A",
   "component_class": "PaperFlipbookComponent",
   "kind": "flipbook",
   "map": "LV_Sandbox_MainGame_InteractObject",
   "property": "SourceFlipbook"
  },
  {
   "actor": "BP_InteractObjectReward_C_16",
   "actor_class": "BP_InteractObjectReward_C",
   "
... (truncated for doc; full evidence in analysis/models/scene3d_inventory.json → gaps[].evidence)
```

### G9. `engine_primitive_placements_not_converted` (documented_caveat)

38 static mesh components across maps place /Engine/BasicShapes and other engine primitive meshes (5 distinct assets) that are not among the 89 converted game GLBs. They are structure/helper primitives (planes, cubes, spheres, custom-depth planes) and keep their full world transforms and material overrides in scene.items.

**Next probe:** Generate the small set of engine primitive meshes procedurally in the renderer (cube/plane/sphere) or export them separately; do not substitute for game meshes.

```json
{
 "by_asset": {
  "/Engine/BasicShapes/Cone": {
   "asset_path": "/Engine/BasicShapes/Cone",
   "engine_asset_in_raw": true,
   "maps": [
    "LV_Sandbox_MainGame_Light_Event000"
   ],
   "name": "Cone",
   "placement_count": 1,
   "placements": [
    {
     "actor": "StaticMeshActor_18",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Light_Event000"
    }
   ]
  },
  "/Engine/BasicShapes/Cube": {
   "asset_path": "/Engine/BasicShapes/Cube",
   "engine_asset_in_raw": true,
   "maps": [
    "LV_Sandbox_MainGame_Env"
   ],
   "name": "Cube",
   "placement_count": 1,
   "placements": [
    {
     "actor": "StaticMeshActor_3",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Env"
    }
   ]
  },
  "/Engine/BasicShapes/Cylinder": {
   "asset_path": "/Engine/BasicShapes/Cylinder",
   "engine_asset_in_raw": true,
   "maps": [
    "LV_Sandbox_MainGame_Light_Event000"
   ],
   "name": "Cylinder",
   "placement_count": 1,
   "placements": [
    {
     "actor": "StaticMeshActor_19",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Light_Event000"
    }
   ]
  },
  "/Engine/BasicShapes/Plane": {
   "asset_path": "/Engine/BasicShapes/Plane",
   "engine_asset_in_raw": true,
   "maps": [
    "LV_Sandbox_MainGame",
    "LV_Sandbox_MainGame_Env",
    "LV_Sandbox_MainGame_GamePlay",
    "LV_Sandbox_MainGame_InteractObject",
    "LV_Sandbox_MainGame_Light_Event000",
    "LV_Sandbox_MainGame_Light_MainGame",
    "LV_Sandbox_MainGame_Light_MainGame_Backup",
    "LV_Sandbox_MainGame_Light_Search",
    "LV_Sandbox_MainGame_Light_Search_Backup",
    "LV_Sandbox_SearchMode_Fam"
   ],
   "name": "Plane",
   "placement_count": 32,
   "placements": [
    {
     "actor": "BP_BT0000_C_1",
     "component": "PlaneMovie",
     "map": "LV_Sandbox_MainGame"
    },
    {
     "actor": "StaticMeshActor_21",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Env"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "EyeHalo_Center",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "EyeHalo_Left",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "EyeHalo_Right",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "ForCustomDepth_Back",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "ForCustomDepth_Front",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "RuleIcon_Left",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "StaticMeshActor_0",
     "component": "RuleIcon_Right",
     "map": "LV_Sandbox_MainGame_GamePlay"
    },
    {
     "actor": "BP_InteractObjectReward_C_10",
     "component": "KeyImage",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "BP_InteractObjectReward_C_13",
     "component": "KeyImage",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "BP_InteractObjectReward_C_3",
     "component": "KeyImage",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "StaticMeshActor_13",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "StaticMeshActor_15",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "StaticMeshActor_17",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_InteractObject"
    },
    {
     "actor": "StaticMeshActor_4",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Light_Event000"
    },
    {
     "actor": "StaticMeshActor_5",
     "component": "StaticMeshComponent0",
     "map": "LV_Sandbox_MainGame_Light_Event000"
    },
    {
     "actor": "S
... (truncated for doc; full evidence in analysis/models/scene3d_inventory.json → gaps[].evidence)
```

### G10. `runtime_blueprint_motion_not_baked` (documented_caveat)

World transforms are recovered statically: serialized RelativeLocation/RelativeRotation/RelativeScale3D merged with Blueprint templates (Template export index) and composed along AttachParent chains, including resolved StaticMesh sockets (3/3 candle PF_FIRE sockets). Blueprint Construction Script / UserConstructionScript math, TimelineComponents (7 serialized), game-state animation and camera-rig runtime evaluation are not applied. Actor/component transforms are the serialized defaults at cook time.

**Next probe:** Capture live component world transforms from the running game via p50/p27 ueintrospect snapshots (bar_round) and diff against serialized world transforms.

```json
{
 "attachment_summary": {
  "attach_cycles": 0,
  "socket_attachments": 3,
  "socket_attachments_resolved": 3,
  "unresolved_attach_parents": 0
 },
 "level_actor_list_mismatches": {
  "mismatch_maps": 0
 },
 "timeline_components_in_maps": 7,
 "transform_note": "World transforms are derived from serialized component RelativeLocation/RelativeRotation/RelativeScale3D merged with Blueprint templates (Template export index) and composed along AttachParent chains in UE row-vector convention (local * parent_world); when AttachSocketName resolves to a socket on the parent StaticMesh (recorded on meshes[].sockets), the socket relative transform is inserted (socket_local * parent_world) before the child local transform. Runtime Blueprint construction-script/timeline motion is not applied.",
 "unresolved_templates": {
  "actor_templates": {
   "path_index": 101
  },
  "actor_templates_unresolved": 0,
  "component_templates": {
   "path_index": 368
  },
  "component_templates_unresolved": 0
 }
}
```

### G11. `movie_scene_and_widget_animation_scope` (confirmed_finding)

Raw dump has 79 game MovieScene exports and 77 WidgetAnimation packages (UMG UI animations), but only 2 LevelSequence assets. Only LevelSequence packages are 3D level sequences (LS_GlassShuffle, LS_PukePlayer), inventoried with bindings/tracks/embedded cameras in cameras.level_sequences. Widget animations are UI-owned (p10/p61 path) and not 3D scene cameras.

**Next probe:** UI animation ownership stays with p10/p61; 3D camera rigs need runtime playback values captured (camera rig graph nodes are inventoried statically).

```json
{
 "camera_rig_count": 11,
 "camera_shake_count": 2,
 "level_sequences": [
  "/Game/Bacchus/Art/LevelSequence/LS_GlassShuffle",
  "/Game/Bacchus/Art/LevelSequence/LS_PukePlayer"
 ],
 "movie_scene_package_count": 79,
 "widget_animation_package_count": 77
}
```

### G12. `comic_movie_data_assets_outside_fam_anims_table` (confirmed_finding)

83 BCS_FamAnimationDataAsset exports exist: {'comicMovie': 73, 'flipbookPair': 10}. 72 are in analysis/gameplay/fam_animations.json (fam_animations_json_count=72); the extra 11 DA_ComicMovie_* comic-movie data assets {'comicMovie': 11} are not in that table but resolve 73/73 to original movies in video_inventory.json.

**Next probe:** p09/p40 owns script-to-Fam animation sequencing; this inventory maps the asset payloads each DA points at.

```json
{
 "chobi_asset_table_resolved": "8/9",
 "fam_animations_json_backends": {
  "flipbook": 10,
  "media": 62
 },
 "fam_mouth_resolution": {
  "media": true,
  "textures": true
 },
 "fam_trick_cut_in_resolved": true,
 "flipbook_pair_resolution": {
  "both_resolved": 10
 },
 "movie_resolution": {
  "aliases_via_companion": [
   "DA_FamAnim_Idle_B_00"
  ],
  "resolved": 73,
  "unresolved": 0
 },
 "not_in_fam_animations_json_by_kind": {
  "comicMovie": 11
 }
}
```

### G13. `bundle_manifest_video_preview_encodes` (documented_caveat)

analysis/bundle/manifest.json lists 85 generic video/movie_NN.mp4 entries that are separate 1280x720 preview encodes from the downloadable asset bundle, not the original cooked movie payloads. The authoritative original h264 movies are the 85 entries in analysis/video/video_inventory.json (484,012,981 B). Only the 85 count matches; bytes/sha256 intentionally differ.

**Next probe:** Use analysis/video/video_inventory.json / p55 video pipeline for original cut-ins; bundle preview encodes remain release-bundle assets only.

```json
{
 "audio_codecs": {
  "aac": 84
 },
 "bundle_manifest_cross_check": {
  "authoritative": false,
  "bundle_entry_names_generic": true,
  "bundle_total_bytes": 118386369,
  "count_match": true,
  "pak_video_inventory_total_bytes": 484012981,
  "reason": "analysis/bundle/manifest.json is a separate downloadable asset-bundle manifest (generic movie_00.mp4..movie_84.mp4, 1280x720 preview encodes, 118,386,369 B). It is not the authoritative original movie payload: original cooked pak entries are inventoried in analysis/video/video_inventory.json (85 movies, 484,012,981 B, full-resolution native h264 sizes/hashes). Only the 85-entry count cross-checks; byte sizes and sha256 intentionally differ.",
  "total_bytes_match": false,
  "video_inventory_summary_total_bytes": 484012981
 },
 "bundle_manifest_video_bytes": 118386369,
 "bundle_manifest_video_count": 85,
 "movie_count": 85,
 "total_bytes": 484012981,
 "total_duration_seconds": 354.183,
 "total_video_frames": 8811,
 "video_codecs": {
  "h264": 85
 },
 "with_audio": 84
}
```

### G14. `texture_payload_validation_owned_by_texture_tasks` (documented_caveat)

scene3d_inventory maps every referenced texture to its converted filename/sha256/bytes from analysis/textures/texture_inventory.json (p24/p62 validated all extracted payloads gold/golden). The build/validate run verifies converted mesh GLB, flipbook WebP and material JSON files in the models cache byte-for-byte; texture payload binary re-hashing remains in tools/textures validate_texture_upload.py to avoid duplicating multi-GB reads.

**Next probe:** Run tools/textures texture upload validation (p62) in CI; scene3d validation verifies reference table only.

```json
{
 "inventory_extracted": 1128,
 "inventory_skipped": 10,
 "referenced_converted_bytes": 162702742,
 "referenced_extracted": 238
}
```

### G15. `console_gnm_rendering_pending` (blocker_external_hardware)

No PS4 console execution evidence exists for scene rendering: this inventory is host-side static/content validation. GNM material hints come from p79 (analysis/rendering/material_gnm_map.json); actual GNM draw submission of map compositions requires the OpenGNM renderer (p23/p61) and console test hardware. Console status: PENDING.

**Next probe:** Feed scene.items maps[].actors[].components[] transforms + meshes.items GLB/material bindings into OpenGNM host probe, then console CI.

```json
{
 "p79_joined_interface_materials": 263
}
```

### G16. `chobi_asset_table_test_placeholder_unresolved` (confirmed_gap)

1 of 9 DA_ChobiAssetTable entries does not resolve to a cooked asset: key Bacchus.Chobi.Asset.Image.Test -> /Game/Bacchus/Art/Comic/Test/T_Comic_Test_00. No package for that path exists in the 4201-package render dump and no texture inventory entry matches it; it is a leftover test-only table key (every other key is also suffixed .Test) with no cooked payload. The other 8 entries resolve (3 camera shakes, CurveVector, NiagaraSystem, PaperFlipbook, Texture2DArray, LevelSequence). No game runtime behavior should depend on the missing test image; if it does, the lookup must fail gracefully rather than substitute a placeholder texture.

**Next probe:** Confirm via p09/p40 EventScript traces whether any script references Bacchus.Chobi.Asset.Image.Test at runtime; if yes, capture the missing asset name from a live game run.

```json
{
 "entries_resolved": 8,
 "entries_total": 9,
 "unresolved": [
  {
   "asset_path": "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00",
   "key": "Bacchus.Chobi.Asset.Image.Test",
   "target": {
    "resolved": false
   }
  }
 ]
}
```

## 13. Provenance and source hashes

### Committed source inputs (sha256)

| File | Bytes | SHA256 |
|---|---|---|
| `analysis/bundle/manifest.json` | 1111625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `analysis/flipbooks/flipbook_fragment.json` | 98510 | `0ccae13a6c0c147c71508790977d7b66abeb79857afa745418a1c2e83b9fbea6` |
| `analysis/flipbooks/flipbook_manifest.json` | 449221 | `1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243` |
| `analysis/gameplay/fam_animations.json` | 3088333 | `08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c` |
| `analysis/models/model_inventory.json` | 2180785 | `4a3829c93b5d3ab3f539ffd1b59225562aa5824f76b9dea24747ba86c124adb4` |
| `analysis/rendering/features.json` | 252353 | `d9a7bcc7b8e938925ef8e5657e49703ff5cfe314ad92d21227d46f1a4b74bd24` |
| `analysis/rendering/render_sources.json` | 17224 | `b9b673a738823a4937634abfaa0a0e04d06ef0ee867c2474ba3f247ed60e106b` |
| `analysis/textures/texture_fragment.json` | 843707 | `13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80` |
| `analysis/textures/texture_inventory.json` | 2333902 | `d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f` |
| `analysis/video/video_inventory.json` | 491557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` |
| `data/gameplay/chobi_assets.json` | 1506 | `c9e5d0a2da09c11a5ec6b3417b85f1984a6a83602879df1a6216ded3435c73db` |
| `data/gameplay/fam_mouth_table.json` | 13822 | `7adb5747c8fd1989f803cbcaf15a2abe0a70d5dabb0d93de3da47233f8baa20c` |
| `data/gameplay/level_looks.json` | 2491 | `84ecc5dbd6f5c38e9c1d93de1dc1ca6cf6f69addcbb2add019b009f404a9f215` |


### External derived inputs (not committed)

| Input | Label | Present | Bytes | SHA256 | Details |
|---|---|---|---|---|---|
| material_gnm_map | material_gnm_map | True | 3124300 | 092cae85a9b905c6e2cdd67ca829b46101e79a37eee488f647d9f183969b1c27 | {'material_functions': 44, 'materials': 263} |
| models_cache | DGPS4_MODELS_CACHE | True | - | - | {'verified_bytes': {'glb': 251159712, 'material_json': 493072, 'webp': 138630354}, 'verified_payloads': {'glb': 89, 'material_json': 263, 'webp': 74}} |
| raw_dump | raw_dump | True | 31573881 | e7e4d88bf1395974c83a38e07d3a8c77ac3381dc9eba4a75a416532abda66873 | {'engine_exports': 585, 'engine_packages': 381, 'exports': 18404, 'game_exports': 17819, 'game_packages': 3820, 'packages': 4201} |


### Reproduction commands

- `build`: `python tools/rendering/build_scene3d_inventory.py --build --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>`
- `determinism_check`: `python tools/rendering/build_scene3d_inventory.py --check --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>`
- `doc`: `python tools/rendering/build_scene3d_inventory_doc.py --check`
- `validate`: `python tools/rendering/build_scene3d_inventory.py --validate --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>`

Upstream inputs:

- material_gnm_map: p79 (agent-13) material_gnm_map.json (schema dgps4.material_gnm_map/1; committed on branch agent-13/p79 at analysis/rendering/material_gnm_map.json, resolved via --p79-map / DGPS4_P79_MAP or that committed path)
- models_cache: produced by tools/e05_models/run_e05_models.py --mode all
- raw_dump: produced by tools/rendering/build_probe.ps1 + tools/rendering/run_dump.ps1 (ProbeE09, CUE4Parse 1.2.2.202612, 4201 packages)

The models cache root is machine-specific (`DGPS4_MODELS_CACHE`); the committed JSON records relative payload paths under that cache, byte sizes and sha256 digests. `--validate` re-hashes every referenced GLB/WebP/material JSON when the cache is present.
