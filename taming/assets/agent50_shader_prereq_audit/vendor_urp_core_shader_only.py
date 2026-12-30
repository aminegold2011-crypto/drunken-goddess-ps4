#!/usr/bin/env python3
"""Vendor the shader-only embedded URP/Core package subset for the tam05 overlay.

Deterministic helper for tam04/tam05 overlay owners. Copies/fetches ONLY
package.json + .hlsl files for:
  * com.unity.render-pipelines.core          17.0.4  (60 files)
  * com.unity.render-pipelines.universal     17.0.4  (65 files)
  * com.unity.render-pipelines.universal-config 17.0.3 (2 files)
into <project>/Packages/<name>/ so Unity treats them as embedded packages.
No .cs, no .asmdef, no .meta files are produced: the 24 precompiled plugin
DLLs in Assets/Plugins remain the runtime assemblies.

Provenance: https://github.com/Unity-Technologies/Graphics ref 6000.0 (staging),
package.json version 17.0.4 / unity 6000.0. Every .hlsl file is sha256-pinned
below (see recommended_manifest_additions.json for the same table + evidence).

Usage:
  python vendor_urp_core_shader_only.py --project C:\\path\\UnityProject
  python vendor_urp_core_shader_only.py --project C:\\path\\UnityProject --check

Exit codes: 0 ok, 1 sha mismatch / missing on --check, 2 download failure.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
import urllib.request
from pathlib import Path

REF = "6000.0"
BASE_URL = "https://raw.githubusercontent.com/Unity-Technologies/Graphics/6000.0/staging/"

PACKAGES = {
    'com.unity.render-pipelines.core': {
        "version": '17.0.4',
        "package_json_text": '{\r\n  "name": "com.unity.render-pipelines.core",\r\n  "version": "17.0.4",\r\n  "unity": "6000.0",\r\n  "displayName": "Scriptable Render Pipeline Core",\r\n  "description": "Shader-library-only embedded subset of Unity SRP Core 17.0.4 (Unity 6000.0 Graphics staging). No C# assemblies: runtime remains in Assets/Plugins precompiled DLLs."\r\n}\r\n',
        "files": {
            'Runtime/Lighting/ProbeVolume/DecodeSH.hlsl': 'f3076129b5c7589c7dfd2f6e970cb031ea6094d1fe5353ae6f5adc07373a3815',
            'Runtime/Lighting/ProbeVolume/ProbeVolume.hlsl': '15065811ab31760954f1bc8dde683882e7eda0dc6c97011a7ccaeb80f299c2e5',
            'Runtime/Lighting/ProbeVolume/ShaderVariablesProbeVolumes.cs.hlsl': 'c8354aba69d89ef3be341fd146e2eb3e0948bde74d1f0575b8dce9ef2968d2b6',
            'Runtime/PostProcessing/HDROutputDefines.cs.hlsl': '3dd321933c72d252725b87607edac0efc911e15f33ab94451c4eab705ec47099',
            'Runtime/PostProcessing/LensFlareDataSRP.cs.hlsl': '356c16ff2dd10a54d94ea45ef528eb946e45c597b4498294b72d4b330847d522',
            'Runtime/PostProcessing/LensFlareOcclusionPermutation.cs.hlsl': 'faaca66a3da96b85122186e2aff1b30530d990a61f52296ae66cd1bd5c811bd5',
            'Runtime/PostProcessing/Shaders/FSRCommon.hlsl': '395727f6d8f0fbd9d84003f9fcf85f40bc25bb1ed60e534c40d2b301df96bb49',
            'Runtime/PostProcessing/Shaders/LensFlareCommon.hlsl': '77177e8431315c4fab9867b13995d2fc7396158877d879978a7a92afe1865855',
            'Runtime/PostProcessing/Shaders/LensFlareScreenSpaceCommon.hlsl': 'd85bbf7e265e597a45fbc10c433d66b1eb0bc2cd457d7c6851cded4221dba352',
            'Runtime/PostProcessing/Shaders/ffx/ffx_a.hlsl': 'a215aca7fa35969988141b97ce3b29a78d54ecb733c70989c80b01e40722b95c',
            'Runtime/PostProcessing/Shaders/ffx/ffx_fsr1.hlsl': '22f8bd6c2236d0150e6f3ebf445278f4e5f4421383c0626affb1e5b7b6af903f',
            'Runtime/ShaderLibrary/Sampling/Hammersley.cs.hlsl': '04f63398fba53a8e6e3377d15ce57440a4f30966bced9025cbe201d84cdb7d85',
            'Runtime/Utilities/Blit.hlsl': 'a7e9c074019f1daf484f039ea319da996fbc3e4abb37a935953fcf817fb5934c',
            'Runtime/Utilities/BlitColorAndDepth.hlsl': '28dafee215943d141be96b1ac05b9cc6c9e8bbe70c31ec4f6af9f03a4b9bb8b0',
            'ShaderLibrary/ACES.hlsl': '7e7978f40993e90c34c29ba3cbda505a64ed5d2e7920907b247e5ff335522c94',
            'ShaderLibrary/API/D3D11.hlsl': 'dc9362fc3f1f495735681247bbca47d304d08b2a7252772d71037bad9a8b70dc',
            'ShaderLibrary/API/FoveatedRendering_Metal.hlsl': 'ce559157c19b6e8a61a0b9fe3e60ab541848fa256cbd7eb00699995a99e2c259',
            'ShaderLibrary/API/GLCore.hlsl': 'b969e702b5ed398036f1539b2bc3e6293701d13b84fb862b31da98f2fff87e41',
            'ShaderLibrary/API/GLES3.hlsl': '3be0f69084d94b1c40d327ce554b5f83e927e61bb9cb5f56d35dae39bf572602',
            'ShaderLibrary/API/Metal.hlsl': 'ad2ea4c9a5081350f8e4c70f70c25186c47497b70f34a76257a50e9f97a9f218',
            'ShaderLibrary/API/Switch.hlsl': 'a5c3676af63d5a5ac08977b392a2b1b09928938f396d5c7fa9ff1fc48667a8d9',
            'ShaderLibrary/API/Switch2.hlsl': 'd9a25983634c677901d972d7f3b69d1c20bf430a8856c74cefe45e7b4ae7224f',
            'ShaderLibrary/API/Validate.hlsl': '3134db504d40f1a1fbf300af43fbf8c7ba62937dab96e873c998b20546be9b0d',
            'ShaderLibrary/API/Vulkan.hlsl': 'e4e9558be11646a03dae3d91d41a407ee546bd65cdec1ab35dc67da3299f337c',
            'ShaderLibrary/API/WebGPU.hlsl': 'c175504ba82912a22031213b5b81fcb2896f0db13f4697ebd44ee8e0b72db541',
            'ShaderLibrary/AmbientProbe.hlsl': 'c34711410eddad9de1f189ced4e711d02c0245cfb8dd3bb93d06944ad8d5aa54',
            'ShaderLibrary/BSDF.hlsl': 'c19e8362b94a9e9ecdb2b422706b825b2f9599220d29c97f29d7801b1e53eb83',
            'ShaderLibrary/Color.hlsl': '21ec6ebfa1ae02cce8b4966e669ddd0d437dd4c89422712e6b48d1ee3cf18c3e',
            'ShaderLibrary/Common.hlsl': '9ee9a26c9d8245aa7b2a8c44f2d92ccdc055f86be9e366bdbd9d217d831e3acd',
            'ShaderLibrary/CommonDeprecated.hlsl': '44745d7cebaa271e6aef262d55db3debcbe26117a1929a21459cac5f62dd2cdd',
            'ShaderLibrary/CommonLighting.hlsl': '88a3da8d877f2d5f4406ae621b2eb3a3761bdd3a687906ef77dd7d48d583f028',
            'ShaderLibrary/CommonMaterial.hlsl': '1025efb7d34f4f73864944624490684ca11e5d35dfa5435895d7bd6d2d640b74',
            'ShaderLibrary/Debug.hlsl': 'b98556d3ee6d2be7dafaca88ebe7e5764c4de4c146d08568568a862090527046',
            'ShaderLibrary/DebugMipmapStreaming.hlsl': '47dc63086ba665147ef4633d21f6a900367b97576aab203f1ea0a483a83ac455',
            'ShaderLibrary/DebugMipmapStreamingMacros.hlsl': 'e5062897f2e34f61da4260804bd2fda337bb0e0a22c9ba020089521886c7bab1',
            'ShaderLibrary/DynamicScaling.hlsl': 'c164f4ec318a8aef241e4917a03890773d53b77fe21531f28d8ffa7901e7fab1',
            'ShaderLibrary/DynamicScalingClamping.hlsl': '5ddd7c916537b74608af51ad688985ac6e1d12ac7d984fa6b901a31a73aeb2ee',
            'ShaderLibrary/EntityLighting.hlsl': '7a13ea784c5f57c5483ba55fb16958aa9c6ac933d6398cd503718ee1b50e8aa0',
            'ShaderLibrary/Filtering.hlsl': '6b8e0ad9d70cf4af4b43ccb0a068172db524397b48596cd0bebac8b9ba4110c5',
            'ShaderLibrary/FoveatedRendering.hlsl': '188d904bfd6357f0e6bf5ecefb6839030a552ce8b72c427ad11e9b6720f31ed1',
            'ShaderLibrary/FoveatedRenderingKeywords.hlsl': 'a62e7ef2c463b3e3c9f03565ecc67da01163400cb16683f4fed387340a0a3486',
            'ShaderLibrary/GlobalSamplers.hlsl': 'f8db3219070a49de17e423bbfa2839becbecbd614c02f4888b39396f8e5d90db',
            'ShaderLibrary/HDROutput.hlsl': '226a4a25a9be2828bc3620e6276864b94244112639988297c949dc788cc5037e',
            'ShaderLibrary/ImageBasedLighting.hlsl': '0fb6c5f7d1ad7102700211aee6a060eac7c8b1d181d19f637a64ac10b229e007',
            'ShaderLibrary/Macros.hlsl': 'bc2fcddd337b4f18ff6b1f89b5c487f9b974d18e9d4eac4f1da63ca1e2914816',
            'ShaderLibrary/MetaPass.hlsl': 'f36f7105fcae2519561d50853f8e188e04255ced43535b8977d5fd1b0e2b2bc7',
            'ShaderLibrary/Packing.hlsl': 'df21b00c1457ce5c8c1ae6069fb4e6e4b4e15b3334ece98a28b7d2e8f302082e',
            'ShaderLibrary/Random.hlsl': '4d788edda5d92cb119ae7fe19e47965338979997e64d8df701ae6df1175d0be7',
            'ShaderLibrary/Sampling/Fibonacci.hlsl': '142f2411b6854a4d68077fda893c3ac90ec13f9a94fe429b2bac8ab7d9cd0048',
            'ShaderLibrary/Sampling/Hammersley.hlsl': '69ec8e738afd4641c24976fbe8f07da1cdea6ef012ff21daef4f573ad56f7f88',
            'ShaderLibrary/Sampling/Sampling.hlsl': 'd7e890aee6984117561f87a05a6d6ec89c5dc9989fac00f547b04bcab6523df5',
            'ShaderLibrary/ScreenCoordOverride.hlsl': '8b244dbb92a478cf748b296fb2c77447517468fab3857b1be0357bf1dc8deccc',
            'ShaderLibrary/Shadow/ShadowSamplingTent.hlsl': '77e2d61fdcfa891d5164653d6e0b3fd0666987189aa9d67a826209c457144a9b',
            'ShaderLibrary/SpaceTransforms.hlsl': 'bd0c174c2300eec9baf99bddc5b003e34082766950d86e8d3746df7e8693acfa',
            'ShaderLibrary/SphericalHarmonics.hlsl': 'a55afb8fffcbc918b1ab607be74cce0b5be995b9a743e76c93677d76b999dd97',
            'ShaderLibrary/TextureXR.hlsl': '9c51eac26211d6e5be1b01f3fbc4c656d8f60f19c48f3481f7976b34002f53ff',
            'ShaderLibrary/UnityDOTSInstancing.hlsl': '7e09ccf4267412c30ee60271f1149c045a783938e7681e8b33a1d13e46b96b65',
            'ShaderLibrary/UnityInstancing.hlsl': '2edb4ed8a69277a5a7f94f00dd323b5d594f9737b2761af99e943809a4c54862',
            'ShaderLibrary/Version.hlsl': '7712221f6a5d67235080a7e5a11b83b2a51c641f1b6cee4b73a702af33adde59',
        },
    },
    'com.unity.render-pipelines.universal': {
        "version": '17.0.4',
        "package_json_text": '{\r\n  "name": "com.unity.render-pipelines.universal",\r\n  "version": "17.0.4",\r\n  "unity": "6000.0",\r\n  "displayName": "Universal Render Pipeline",\r\n  "description": "Shader-library-only embedded subset of URP 17.0.4 (Unity 6000.0 Graphics staging). No C# assemblies: runtime remains in Assets/Plugins precompiled DLLs."\r\n}\r\n',
        "files": {
            'ShaderLibrary/AmbientOcclusion.hlsl': 'ca4eb8189f5db08f839e768a1fa1e4c3a198addf6d06e60a9d5ebbc8dd08ed36',
            'ShaderLibrary/BRDF.hlsl': '1e8427056b0ab3046adf753d72fc3afee3d54c335e38a4d1069e6eedb0f78075',
            'ShaderLibrary/Clustering.hlsl': '9e7887889903a63c1cc9ced314aabff82712664dbdfa14faa60edcb439b61bdf',
            'ShaderLibrary/Core.hlsl': 'd2a0d8fc95539837ec612e768f80284df0a50aca39a50e1d5e91a827dad4f0c0',
            'ShaderLibrary/DBuffer.hlsl': '8b0fa67deb613f74f9baaec694a154ccf51bf5c1aac3df69a7431922797d6a83',
            'ShaderLibrary/DOTS.hlsl': '424a623118393c12bf4191ed1873c1d88fc66c9afa74e7488782271a25cc9e0f',
            'ShaderLibrary/Debug/DebugViewEnums.cs.hlsl': '184b6b5970cbd3f6c52a20ba8181584f62137a141af73c2609443d0e3649d5e7',
            'ShaderLibrary/Debug/Debugging2D.hlsl': '2d71b561ef1ea35c5e2e697c9945aefc9eec17dafb4c6a22830eb552ba39d715',
            'ShaderLibrary/Debug/Debugging3D.hlsl': '59a9d66505bea7985df2b6f3b39d8860339aff48b138b48901a6d394f1256678',
            'ShaderLibrary/Debug/DebuggingCommon.hlsl': '98b99e2cb1490186c1041eab8ca20ca88160746937c3c58b03fb52d202726030',
            'ShaderLibrary/Debug/DebuggingFullscreen.hlsl': '7977d699c0141c050f698a6e9d3d4b13685fbf3cb67914751264f306bde941be',
            'ShaderLibrary/DecalInput.hlsl': '7d05a2431d8b2c2aa633c617ac149fdbe6f74d3e773e34944dcfb93146d39036',
            'ShaderLibrary/DeclareDepthTexture.hlsl': 'f30ee21e8f8bf01944bd558cae67c388b426115c5e7de2edc58d526ad9bee48b',
            'ShaderLibrary/Deprecated.hlsl': '5b6c0b3a2e9ad8f6285f30aed67952de8e4431524f14c326c574dbc7502a2d21',
            'ShaderLibrary/GlobalIllumination.hlsl': '072e9862550c8b6daac4adef5fdddfddb969a0a391b9aee849173ac2c6920f67',
            'ShaderLibrary/Input.hlsl': '2d6acc42177e51decb6933af61e6f4b56565a3e1697060120f4c7d52b4f82bdd',
            'ShaderLibrary/LODCrossFade.hlsl': '95fea0c28560e3f0355cdc35c98558296fa870c154c916a3939945779ebd874e',
            'ShaderLibrary/LightCookie/LightCookie.hlsl': '2660a79e9653764b9567923994fbc83d52b3ee16a574471e7c729293870bf772',
            'ShaderLibrary/LightCookie/LightCookieInput.hlsl': 'e548590c9f8bc05d04853a56830688fb4327ea4166673d76cfb3f2dee20cc962',
            'ShaderLibrary/LightCookie/LightCookieTypes.hlsl': 'e72f8359e539e3a69dcd3b772fe27587830e883a5e9c73b1a183c95d5f3562fb',
            'ShaderLibrary/Lighting.hlsl': 'e537487af94a66d46b1456fd0431c7edaab226df66dd1e3637bd84434b181951',
            'ShaderLibrary/MetaInput.hlsl': 'b136d7a0686fc53e872759a911cbcd318fa3bc97ee70a1f17e6e34dba9d95eae',
            'ShaderLibrary/ProbeVolumeVariants.hlsl': '6f194470c6b45a98a651a5d61bb982c43e05536f70deac6e06f5921d7591f678',
            'ShaderLibrary/RealtimeLights.hlsl': 'de581ad5bea94c57e723cffa2c3b6d18bb79ac7b15889d7f325a32442b34d246',
            'ShaderLibrary/RenderingLayers.hlsl': 'a7ba8c8f4504a3b2aee358787ad3612b5394095de5c44398ae05d29bb6fa24a9',
            'ShaderLibrary/ShaderTypes.cs.hlsl': 'f48eb2e6338da6e9aef933f1b42533b459308f728cde48dac8fa5cfa21f53bad',
            'ShaderLibrary/ShaderVariablesFunctions.deprecated.hlsl': '87423aab757b97e99f1b8905d7980c527aac8134efe2f9ca66cbecbddf5e0c24',
            'ShaderLibrary/ShaderVariablesFunctions.hlsl': 'b76aff0ed3773c02c824c35527156c630097747bc5784731473cbf2d8f8ce25f',
            'ShaderLibrary/Shadows.deprecated.hlsl': '3294bf6448a0724a251634502ebe135e1e2b8b4e2e31e423cc2c3cd5979d82b8',
            'ShaderLibrary/Shadows.hlsl': 'b459ec72515e7edd4c0ad49f6a266fd3f479149bf0fc501f0ad9f3a72c7d7e98',
            'ShaderLibrary/SurfaceData.hlsl': '789c20cdfaa4f9578770e999d75adec5dbd337d93d5718056013636ed19af039',
            'ShaderLibrary/SurfaceInput.hlsl': '245362e43921bbd9bb8a346f88636c8d93e1f3e0e2322082247543edd38c12ef',
            'ShaderLibrary/UnityGBuffer.hlsl': '2c6be8a06278495f3c1732779712f815c6a1f7dd1803cfeba684662c6295f8a7',
            'ShaderLibrary/UnityInput.hlsl': '891980d4a828e843a053c16277040c24145e613ef0a6d626fc61017db19a2ef2',
            'ShaderLibrary/UnityTypes.hlsl': 'c63be00e04bf36eb4455df64f722f0423979005ff0c3b78f2599ca92ca0a9140',
            'ShaderLibrary/UniversalDOTSInstancing.hlsl': '71aa2633c1b9314cac16fa3d1e2fc49797b9a47796ce706c27a7fd933f22691c',
            'ShaderLibrary/UniversalMetaPass.hlsl': 'a95a0a8e5edfe1c27235f421711bc3025cb0ab7bacd9676b88851bb403b68cc1',
            'Shaders/2D/Include/CombinedShapeLightShared.hlsl': 'e57fb24c83d1e23952bc9634e047e02cd5250c8004d1c3e1a1664c2986030ee6',
            'Shaders/2D/Include/Core2D.hlsl': '4ebe275e7fb5684521f6f9cbea4afbe4fdd7b48207a42db5f808c3485c3929d4',
            'Shaders/2D/Include/InputData2D.hlsl': 'e9b36d53aea8815238f881cad0e7f3290d36f12504a1b1fdb89b17499729d368',
            'Shaders/2D/Include/LightingUtility.hlsl': '22e017b1d3b535838e8faeed3ecc55bae593eb7f37d419af0f7eef9ca86a9edc',
            'Shaders/2D/Include/NormalsRenderingShared.hlsl': '3c50991c17decb35efd8c20e55f667e93788f177cb3d151f4c347f5e45a96211',
            'Shaders/2D/Include/ShadowProjectVertex.hlsl': 'af949d1a83da83b5a45f17c71f7b6ca9597e88f5164b37ad6c01156cb0350623',
            'Shaders/2D/Include/ShapeLightShared.hlsl': '0dd8186a8091562b59dfb3758f8431f889c28a6d06277b8a52d1f47d9f6f0c97',
            'Shaders/2D/Include/ShapeLightVariables.hlsl': '3a8c4921bff815c829acdf2d5a9bd12fc6d5574a43562ed95140dbdf284a27c9',
            'Shaders/2D/Include/SurfaceData2D.hlsl': '647a9f479db2463236480a3a816e8d25f944e2cab55e77d78ecf89c1e5972439',
            'Shaders/DepthOnlyPass.hlsl': 'e85742944bcb2d9fdc03a742e70232021dde254338dca18020ea0c71b1a04826',
            'Shaders/PostProcessing/Common.hlsl': 'f4841f0e7293f94881be782de97b2cf98b6190e97f7452f35100a8eeae6ca6d8',
            'Shaders/PostProcessing/FXAA3_11.hlsl': '73a0ed1ce6d4e9f5cb60e786d3cffd5846a893d12dfc1c859e300ee267a6876c',
            'Shaders/PostProcessing/SubpixelMorphologicalAntialiasing.hlsl': '588ff4924b4d57dfcb541a236557239464f34170b8c6a2c2f967e147674c3eb9',
            'Shaders/PostProcessing/TemporalAA.hlsl': 'b9c7613044fecf244be7929e90d42f086056857e75404799f67faaf3b0e2405e',
            'Shaders/SimpleLitInput.hlsl': 'ef96887af6b709ce1fc55e9bc08a34658ce89dde8cd783d23514dba8d4b9d010',
            'Shaders/SimpleLitMetaPass.hlsl': '78c7c7f792892642f133915c4e7d7738a9faf056187e3ad718bf9b2ecc69250e',
            'Shaders/Terrain/TerrainDetailLitInput.hlsl': '1f7cd3ff2d7cbfee1fb2898714f85bbe0748fddced34c27bc4d89a829f5f46d7',
            'Shaders/Terrain/TerrainDetailLitPasses.hlsl': 'de061257de7ca14271f2517ccfc8073ba2150de079403ee74a8f5b0e80390d50',
            'Shaders/Terrain/TerrainLitDepthNormalsPass.hlsl': 'fd4fc34377ddc56eb0dc08601d672f77f218f0dfaede01e082ccd3d47e09123d',
            'Shaders/Terrain/TerrainLitInput.hlsl': '23f7b720ee3d3b29b6c21d0fc094db5e0ce65fd0901aea76b38e79c266a2ba1a',
            'Shaders/Terrain/TerrainLitPasses.hlsl': 'd1107fb1d2dd63c49e88bb4d698d7c1929d401071d06dce9f7686642defcbc2e',
            'Shaders/Terrain/WavingGrassDepthNormalsPass.hlsl': '454e698227a7eefceed148d6d2acb1052e07400bb48594f4b96de30a221f4505',
            'Shaders/Terrain/WavingGrassInput.hlsl': '2c6e7212dc7797f861f1aea1ca576f0c3f443daaab73a96994ea6ad4f6ba1e4f',
            'Shaders/Terrain/WavingGrassPasses.hlsl': '2594247959d09d4c9e8e0f171d34e0109681ae55f4e38d515f8f275ad388eb1d',
            'Shaders/UnlitInput.hlsl': '69520851f4d1ad8b99fcbe667f63f3bf75a515c5513c69dbacc0412c0d67966b',
            'Shaders/Utils/CopyDepthPass.hlsl': '07003753fa1c4725b2a730bd9d6756a34262ab27c06944981373e8d1ebd7d71a',
            'Shaders/XR/XRMirrorView.hlsl': 'b7f4202bc86f56dc6f89fcf9ab5a4dd52335d0b25c050875cd0be388afc14437',
        },
    },
    'com.unity.render-pipelines.universal-config': {
        "version": '17.0.3',
        "package_json_text": '{\r\n  "name": "com.unity.render-pipelines.universal-config",\r\n  "version": "17.0.3",\r\n  "unity": "6000.0",\r\n  "displayName": "Universal Render Pipeline Config",\r\n  "description": "Generated ShaderConfig.cs.hlsl subset of URP Config 17.0.3 (Unity 6000.0 Graphics staging)."\r\n}\r\n',
        "files": {
            'Runtime/ShaderConfig.cs.hlsl': '386f4b4362ac4b158b3b87c94d571e12ddb22d078a6016cd2eebd64df098c9a4',
        },
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def http_get(url: str, timeout: int = 45, retries: int = 3) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "agent50-tam05-vendor"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed: {last}")


def vendor(project: Path, check_only: bool = False) -> int:
    failures = 0
    written = 0
    verified = 0
    skipped = 0
    for pkg, spec in sorted(PACKAGES.items()):
        root = project / "Packages" / pkg
        pj_bytes = spec["package_json_text"].encode("utf-8")
        pj_path = root / "package.json"
        if check_only:
            if not pj_path.is_file() or pj_path.read_bytes() != pj_bytes:
                print(f"MISMATCH {pj_path}")
                failures += 1
            else:
                verified += 1
        else:
            root.mkdir(parents=True, exist_ok=True)
            if not pj_path.is_file() or pj_path.read_bytes() != pj_bytes:
                pj_path.write_bytes(pj_bytes)
                written += 1
            else:
                verified += 1
        for rel, expected in sorted(spec["files"].items()):
            dest = root / rel
            if dest.is_file():
                got = sha256_bytes(dest.read_bytes())
                if got == expected:
                    verified += 1
                    continue
                if check_only:
                    print(f"MISMATCH {dest} sha256 {got} != {expected}")
                    failures += 1
                    continue
                print(f"WARN {dest} sha256 {got[:12]} != pinned {expected[:12]} (refetching)")
            if check_only:
                print(f"MISSING {dest}")
                failures += 1
                continue
            url = f"{BASE_URL}Packages/{pkg}/{rel}"
            try:
                raw = http_get(url)
            except Exception as exc:  # noqa: BLE001
                print(f"FAIL {url}: {exc}")
                return 2
            got = sha256_bytes(raw)
            if got != expected:
                print(f"SHA_MISMATCH {url}: got {got} expected {expected}")
                return 1
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            written += 1
    mode = "check" if check_only else "vendor"
    print(f"vendor_pkg_{mode}: verified={verified} written={written} failures={failures}")
    return 1 if failures else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Vendor shader-only URP/Core packages into a Unity project")
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--check", action="store_true", help="verify existing files only (no network)")
    args = ap.parse_args(argv)
    if not args.project.is_dir():
        print(f"project dir not found: {args.project}")
        return 2
    return vendor(args.project, args.check)


if __name__ == "__main__":
    sys.exit(main())
