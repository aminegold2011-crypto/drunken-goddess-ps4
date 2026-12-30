### Plugin DLL matrix - prepared baseline (CI prepare_project@8a37e22) vs owner overlay (agent-56/tam04 a794459)

Source export: `taming-unity-export` artifact `18249570915`, run `52768422933`; raw export has 25 DLLs, prepared project 24 (engine module dropped), overlay 24 (no DLL payloads, 24 `.dll.meta` replacements).

| DLL | Bytes | Meta GUID | Raw Ed | Prep Ed/Any | Post Ed/Any | Class / action | Package | Stub (typedefs/methods, IL, empty, MNF) | Refs total (scene/prefab/asset) | Refs by fileID (types) |
|---|---:|---|---|---|---|---|---|---|---|---|
| `Unity.2D.Animation.Runtime.dll` | 38400 | `f68e4d9210748575b7313c5ba1460876` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.2d.animation 10.2.3 | 91/473 (IL 444, empty 205, MNF 0) | 0 (0/0/0) | - |
| `Unity.2D.Common.Runtime.dll` | 17408 | `d462138d8923d273fcf1412cc352d456` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.2d.common 9.1.2 | 39/147 (IL 146, empty 51, MNF 0) | 0 (0/0/0) | - |
| `Unity.2D.SpriteShape.Runtime.dll` | 39936 | `12831dbd5a9e24fd92fe9a125c26ccae` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.2d.spriteshape 10.1.1 | 65/502 (IL 482, empty 196, MNF 0) | 0 (0/0/0) | - |
| `Unity.Burst.Unsafe.dll` | 5120 | `f3e57126236932925e5621371b4cd0c2` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.burst 1.8.30 | 5/38 (IL 38, empty 14, MNF 0) | 0 (0/0/0) | - |
| `Unity.Burst.dll` | 317440 | `f9e6ab31de7e28f8ee6d8bccbf68c30b` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.burst 1.8.30 | 97/3666 (IL 3649, empty 162, MNF 0) | 0 (0/0/0) | - |
| `Unity.Collections.LowLevel.ILSupport.dll` | 3584 | `c88e9feb8b93381fbd709693297e0021` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.collections 2.7.1 | 8/5 (IL 5, empty 1, MNF 0) | 0 (0/0/0) | - |
| `Unity.Collections.dll` | 252416 | `1e2cd6865d5432b3da74f10a8513ff92` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.collections 2.7.1 | 339/3550 (IL 3483, empty 1019, MNF 0) | 0 (0/0/0) | - |
| `Unity.InputSystem.ForUI.dll` | 6656 | `c445df69fc7778a003d6dd4a335bd0d4` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.inputsystem 1.20.0 | 5/47 (IL 47, empty 28, MNF 0) | 0 (0/0/0) | - |
| `Unity.InputSystem.dll` | 531456 | `a7c8ed169960a6d09f38393641221f85` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.inputsystem 1.20.0 | 656/5941 (IL 5822, empty 1559, MNF 0) | 21 (9/0/12) | -1472958050 x10 [UnityEngine.InputSystem.InputActionReference]; 1101929608 x9 [UnityEngine.InputSystem.UI.InputSystemUIInputModule]; 330670497 x2 [UnityEngine.InputSystem.InputActionAsset] |
| `Unity.InternalAPIEngineBridge.001.dll` | 3584 | `2f92b61a7e05d70dfa91c2dffdda434e` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.2d.common 9.1.2 | 4/16 (IL 16, empty 7, MNF 0) | 0 (0/0/0) | - |
| `Unity.Mathematics.dll` | 520704 | `602fd9348eb91a11ff8b03dba11afd47` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.mathematics 1.3.2 | 100/9426 (IL 9426, empty 495, MNF 0) | 0 (0/0/0) | - |
| `Unity.RenderPipeline.Universal.ShaderLibrary.dll` | 6144 | `63b56368cfda4a6094baf9123f30bd22` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.universal 17.0.4 | 20/1 (IL 1, empty 1, MNF 0) | 0 (0/0/0) | - |
| `Unity.RenderPipelines.Core.Runtime.Shared.dll` | 2560 | `c30d19b0196f9d14d49f7f9ec4cc25a0` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.core 17.0.4 | 3/2 (IL 2, empty 1, MNF 0) | 0 (0/0/0) | - |
| `Unity.RenderPipelines.Core.Runtime.dll` | 413184 | `57c9a3e5193e26c4b968cc86e528416d` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.core 17.0.4 | 720/4960 (IL 4561, empty 2118, MNF 0) | 129 (0/127/2) | -1298775899 x64 [UnityEngine.Rendering.UI.DebugUIHandlerIndirectToggle]; -874900598 x13 [UnityEngine.Rendering.UI.DebugUIHandlerIndirectFloatField]; -1244478167 x12 [UnityEngine.Rendering.UI.DebugUIHandlerContainer]; ... |
| `Unity.RenderPipelines.GPUDriven.Runtime.dll` | 100352 | `ccf74b6c97a7d75659a966dc3e4add10` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.core 17.0.4 | 237/952 (IL 896, empty 418, MNF 0) | 0 (0/0/0) | - |
| `Unity.RenderPipelines.Universal.2D.Runtime.dll` | 93184 | `841024f847a9ee126ccc5cbf660ee0d4` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.universal 17.0.4 | 187/1063 (IL 994, empty 402, MNF 0) | 2 (1/0/1) | 1561790554 x1 [UnityEngine.Rendering.Universal.Renderer2DData]; 796348501 x1 [UnityEngine.Rendering.Universal.Light2D] |
| `Unity.RenderPipelines.Universal.Runtime.dll` | 335360 | `c88ab7b37c4f350242674d2efd621c19` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.render-pipelines.universal 17.0.4 | 560/3193 (IL 3175, empty 1258, MNF 0) | 29 (8/0/21) | 938447500 x8 [UnityEngine.Rendering.Universal.UniversalAdditionalCameraData]; 464656391 x1 [UnityEngine.Rendering.Universal.Bloom]; -1142122322 x1 [UnityEngine.Rendering.Universal.ChannelMixer]; 456897975 x1 [UnityEng... |
| `Unity.TextMeshPro.dll` | 135680 | `67dfb1fdfb2b407222eda8e23ac8b724` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.ugui 2.0.0 | 194/1822 (IL 1805, empty 877, MNF 0) | 33 (15/0/18) | 1453722849 x15 [TMPro.TextMeshProUGUI]; -667331979 x9 [TMPro.TMP_FontAsset]; 2108210716 x4 [TMPro.TMP_ColorGradient]; 2019389346 x3 [TMPro.TMP_SpriteAsset]; -395462249 x1 [TMPro.TMP_Settings]; -1936749209 x1 [TMPro.TM... |
| `UnityEngine.UI.dll` | 118784 | `d3e719b59ab71ba3f6b398058c866280` | 0 | 1/1 | 1/1 | upm_package / delete | com.unity.ugui 2.0.0 | 202/1909 (IL 1814, empty 898, MNF 0) | 2632 (2116/516/0) | -765806418 x1280 [UnityEngine.UI.Image]; 708705254 x817 [UnityEngine.UI.Text]; 1392445389 x219 [UnityEngine.UI.Button]; 2109663825 x77 [UnityEngine.UI.Toggle]; -900027084 x72 [UnityEngine.UI.Outline]; 1297475563 x34 [... |
| `System.Runtime.CompilerServices.Unsafe.dll` | 1536 | `8f5abbffcf2903ce2a87297afbb7b1fc` | 0 | 1/1 | 1/1 | empty_stub / delete_recommended | - | 1/0 (IL 0, empty 0, MNF 0) | 0 (0/0/0) | - |
| `__Generated.dll` | 2048 | `cc7e543252cb63203527c9e973a2c818` | 0 | 1/1 | 1/1 | il2cpp_generated / delete_recommended | - | 7/4 (IL 2, empty 1, MNF 0) | 0 (0/0/0) | - |
| `DOTween.dll` | 587264 | `9684ab7ac98f2cc8be57bb5146ddf8ea` | 0 | 1/1 | 1/1 | third_party / keep | - | 203/1196 (IL 1151, empty 23, MNF 44) | 1 (0/0/1) | 16995157 x1 [DG.Tweening.Core.DOTweenSettings] |
| `spine-csharp.dll` | 692224 | `64d63b0eb7497faf6b2257eeb6a1a632` | 0 | 1/1 | 1/1 | third_party / keep | - | 136/1348 (IL 1304, empty 1, MNF 48) | 0 (0/0/0) | - |
| `spine-unity.dll` | 636416 | `ebe353a9e51fc6708625f16edcb81e06` | 0 | 1/1 | 1/1 | third_party / keep | - | 131/974 (IL 874, empty 6, MNF 42) | 55 (29/0/26) | 24781309 x24 [Spine.Unity.SkeletonGraphic]; 1497261852 x13 [Spine.Unity.SpineAtlasAsset]; 106799970 x13 [Spine.Unity.SkeletonDataAsset]; -510174475 x5 [Spine.Unity.SkeletonSubmeshGraphic] |

### Dropped from raw export before the overlay (prepare_project.py DROP_FILES)

| DLL | Bytes | Meta GUID | Class | Raw Ed | Raw refs | Stub |
|---|---:|---|---|---|---:|---|
| `UnityEngine.UnityConsentModule.dll` | 3072 | `9787c21d59084dd58641426c3f092241` | engine_module / delete | 0 | 0 | 5/6 (IL 6, empty 2) |

