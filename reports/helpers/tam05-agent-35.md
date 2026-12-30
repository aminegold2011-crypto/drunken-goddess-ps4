# tam05 — agent-35 helper: custom UI shaders (`UI/HeartSaturation`, `UI/Multiply`) + URP wiring audit

## Summary

Helper slice delivered under `taming/assets/agent35_ui_shaders/` and
`taming/assets/agent35_urp_wiring/` (text only, no `.meta` shipped for the shaders, no raw
media/DLLs committed).

1. **Independent reconstruction of the two game-specific UGUI shaders** whose
   SubShader bodies were replaced by `DummyShaderTextExporter` stubs in the export:
   `Assets/Shader/UI_HeartSaturation.shader` and `Assets/Shader/UI_Multiply.shader`.
   Properties blocks are kept verbatim from the exported stubs (9 / 8 properties). A
   GUID-agnostic, path-keyed, all-or-nothing, idempotent applier
   (`apply_ui_shaders.py --apply`/`--check`), a static verifier (`verify_ui_shaders.py`,
   modes `stub|applied|any`), and a semantic comparator against the owner overlay
   (`compare_with_owner.py`) are included with offline unit tests.
2. **URP wiring audit** (`audit_urp_wiring.py`): read-only, GUID-agnostic audit of
   `GraphicsSettings` → `UniversalRP.asset` → `Renderer2D.asset` → `PostProcessData.asset`,
   `DefaultVolumeProfile.asset`, `UniversalRenderPipelineGlobalSettings.asset`, plugin DLL
   script references, and overlay coverage of the 16 post-process + 2 debug shaders.

Headline findings: the active URP chain resolves end to end and owner agent-52's overlay
covers all 18 referenced URP-animation shader stubs, **but the exported URP global settings
asset is header-only (exporter cannot serialize `[SerializeReference]`) and is not
registered in `GraphicsSettings.m_RenderPipelineGlobalSettingsMap`, and
`DefaultVolumeProfile.asset` is orphaned** — these need a Unity 6000.0.85f1 editor to
regenerate. Unity import/compile/render remains **PENDING** (no Unity editor/license on
agent VMs); every statement below is static evidence or a clearly-labelled source-based
hypothesis.

## Findings

### UI shaders — confirmed from baseline export (`C:\taming\UnityProject`, run 52746669712) and new-export scripts (run 52768422933)

* **Baseline stubs** (`//DummyShaderTextExporter`, `RenderType=Opaque`, LOD 200):
  * `Assets/Shader/UI_HeartSaturation.shader` — 1476 B, sha256
    `9c9bd4712bccd47079ce18f16af6865b62351e86021ffa73d342dcdaf8dc9d9e`, `.meta` GUID
    `cb43dff02dfb3bd459995912d4e0cb52` (old export; new export GUID
    `4523aca8debd76a4cb9ab104615bd50a`); 9 properties (`_MainTex [PerRendererData]`,
    `_Color`, `_Saturation ("Saturation", Range(0,1)) = 1`, `_StencilComp`, `_Stencil`,
    `_StencilOp`, `_StencilWriteMask`, `_StencilReadMask`, `_ColorMask`; canonical contract
    in `apply_ui_shaders.py`).
  * `Assets/Shader/UI_Multiply.shader` — 1423 B, sha256
    `f8bdbc96c69fee46ebc5bd81bc6651af4704cc6dcad1468ba7f3e3bb2a155833`, `.meta` GUID
    `4f09a98a02ed9fa4798104e9cb0ee32e` (new export GUID
    `a2457dd20e8f7394d926c6c35aa25290`); same 8 properties without `_Saturation`.
  * Stub bodies are byte-identical across the two exports; GUIDs are re-randomised, hence
    the scripts never hardcode GUIDs and never overwrite target `.meta` files.
* **Materials**: `Assets/Material/HeartObedience_Mat.mat` (`m_Shader {fileID: 4800000, guid:
  cb43dff0…}`, `_Saturation: 0`, `_Color` white, `_MainTex: {fileID: 0}`, `_ColorMask: 15`,
  `_StencilComp: 8`, stale `_RendererColor`/`_EnableExternalAlpha`/`_ZWrite` not in the
  exported Properties); `Assets/Material/MultiplyMaterial.mat` (`.meta` GUID
  `17e2b3d1eca49e14c9304967eb4d6603`, `_Color` white, no sprite, no `_Saturation`).
* **Scene usage** (parsed from `Reception.unity` / `Lobby.unity`):
  * `Reception.unity` Image fileID `2618` on GameObject `4` "Fill" (`StatusHeartsUI`
    `obedienceFillImage`) is the sole user of `HeartObedience_Mat`: `m_Type: 3` (Filled),
    `m_FillMethod: 1` (Horizontal), `m_FillAmount: 0.5`, `m_Color` white, sprite
    `Sprite/heart inside_Obd_0.asset` → `Texture2D/heart inside_Obd.png` 201×169.
  * `Lobby.unity` Image `3914` on GameObject `574` "night" (inactive at export,
    `m_Sprite: {fileID: 0}`, `m_Color {0.58431375, 0.627451, 0.7490196, 1}`, 1920×1080,
    `m_RaycastTarget: 0`) is the sole user of `MultiplyMaterial`.
* **Scripts driving them** (new-export decompiled `Assembly-CSharp`):
  `Reception/UI/StatusHeartsUI.cs` L189 `material.SetFloat("_Saturation", num3)` where
  `num3 = Mathf.Clamp((obedienceLevel - 1) / 29f, 0f, 1f)` → `_Saturation` 0 = greyscale at
  obedience 1, 1 = full colour at 30. `MapManager.cs` L1151–1152 `SetLobbyForClosed()` does
  `night.SetActive(value: true)`, reached from `EnterNightMode()`. Verifier finds both once
  the 388 new-export `.cs` are copied into the project copy (baseline `Assets/Scripts` has
  AssetRipper dummy `.cs`).
* **Sprite alpha** is straight, not premultiplied: 11001 of the 201×169 pixels are `a=0`
  and still carry RGB (e.g. `154,45,151`); opaque mean RGB `(141.0, 59.9, 194.8)`.
* **Project colour space**: `m_ActiveColorSpace: 0` (Gamma). Builtin reference
  `UI-Default.shader` from `builtin_shaders-6000.0.85f1` uses `Blend One OneMinusSrcAlpha`
  + `color.rgb *= color.a`, `UnityCG.cginc` + `UnityUI.cginc`, `v.color * _Color`,
  `(tex2D + _TextureSampleAdd)`.

### Reconstruction choices (original bodies were not exported — hypotheses)

* `UI/HeartSaturation`: `Blend One OneMinusSrcAlpha`, output premultiplied
  (`color.rgb *= color.a`), Rec.601 luma `dot(color.rgb, half3(0.299,0.587,0.114))`,
  `color.rgb = lerp(luma.xxx, color.rgb, saturate(_Saturation))`, clip-rect multiplies
  `color.a`, alpha clip `clip(color.a - 0.001)`.
* `UI/Multiply`: `Blend DstColor Zero`, not premultiplied, no `_Saturation`; clip rect uses
  `color = lerp(half4(1,1,1,1), color, clipMask)` so outside the mask RGB darkening is
  actually suppressed and destination alpha is not attenuated.
* Both: Properties verbatim from stubs, standard UGUI tags/stencil/`Cull Off`/
  `Lighting Off`/`ZWrite Off`/`ZTest [unity_GUIZTestMode]`/`ColorMask [_ColorMask]`, pass
  `Default`, `target 2.0`, `#pragma multi_compile_local _ UNITY_UI_CLIP_RECT` and
  `_ UNITY_UI_ALPHACLIP`, `Fallback "UI/Default"`. Legacy `_RendererColor` etc. are not
  declared (not part of the exported contract).

### Comparison with owner agent-52 overlay (`origin/agent-52/tam05` @ `b4bf4545`)

Owner raw files: `taming/assets/overlay/Assets/Shader/UI_HeartSaturation.shader` 3977 B
sha256 `a04806c059eedf73038589c5a9f70dd6093cf3d9c9afd330d1411ede196fda27`;
`UI_Multiply.shader` 3737 B sha256
`3904a13e802755c62371d66d7cb6a8373ff2a70f3301735a63b0f1444396903e`. Machine-readable
output: `taming/assets/agent35_ui_shaders/evidence/owner_compare.json`.

* **Equivalent**: exported Properties contract (9 / 8 props), shader names, tags, stencil,
  render states, includes, target, pragmas, pass name, vertex color, `tex2D +
  _TextureSampleAdd`, `_Saturation` formula, alpha-clip scaffolding, `Fallback`, Heart
  clip-rect `color.a *= UnityGet2DClipping(...)`, Multiply `Blend DstColor Zero`.
* **Differences (3)**:
  1. Heart blend/output: mine `Blend One OneMinusSrcAlpha` + premultiply vs owner
     `Blend SrcAlpha OneMinusSrcAlpha` straight. RGB is identical for a straight-alpha
     texture over an opaque destination; destination alpha differs
     (`A_out = srcA + dstA*(1-srcA)` vs `srcA² + dstA*(1-srcA)`).
  2. Heart luma: mine Rec.601 `(0.299, 0.587, 0.114)` vs owner Rec.709
     `(0.2126, 0.7152, 0.0722)`; on reference RGB `(141, 60, 195)` luma 86.968 vs 99.609
     → delta `12.641/255` (4.96%).
  3. Multiply clip rect: mine full-colour lerp to multiplicative identity vs owner
     alpha-only `color.a *= UnityGet2DClipping(...)`. Under `Blend DstColor Zero` the
     owner form leaves RGB darkening unclipped and attenuates destination alpha outside
     the mask (`A_out = dstA * clip`). No current project UI enables
     `UNITY_UI_CLIP_RECT` on `MultiplyMaterial` (no RectMask2D ancestor for `night`), so
     this is defensive, not active in `Lobby.unity`.

### URP wiring audit (`taming/assets/agent35_urp_wiring/README.md`, evidence JSONs)

Baseline: `PASS 7 / WARN 2 / FAIL 3 / INFO 2`; with owner overlay
`--overlay-shaders-dir` (`origin/agent-52/tam05` `overlay/Assets/Shader`): `PASS 8 / WARN 2
/ FAIL 2 / INFO 2`.

* **PASS** — `GraphicsSettings` serializedVersion 16, `m_CustomRenderPipeline` →
  `Assets/MonoBehaviour/UniversalRP.asset` (`guid c99836e9…`, fileID 11400000);
  `QualitySettings` `m_CurrentQuality: 5` = Ultra, 6 levels all `customRenderPipeline:
  {fileID: 0}` (inherit GraphicsSettings); `UniversalRP.asset` script `{fileID: -549186028,
  guid c88ab7b3…}` → `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`,
  `k_AssetVersion: 12` = upstream `k_LastVersion`, `m_RendererDataList[0]` (index 0) →
  `Renderer2D.asset` script `{fileID: 1561790554, guid 841024f8…}` → 2D Runtime DLL,
  `blueNoise64LTex` → `LDR_LLL1_0_0.png` 64×64, `bayerMatrixTex` → `BayerMatrix.png` 4×4;
  `Renderer2D.asset` `m_PostProcessData` → `PostProcessData.asset`, both debug shaders
  resolve, `m_RendererFeatures: []`, probe-volume resources null; `PostProcessData.asset`
  16/16 shader fields resolve, 44/44 texture refs unique+exist under `Assets/Texture2D`
  (`smaaAreaTex` → `AreaTex.png` 160×560, `smaaSearchTex` → `SearchTex.png` 64×16,
  `blueNoise16LTex[0]` → `LDR_LLL1_0.png` 16×16, `filmGrainTex[0]` → `Thin01.png`
  512×512), `m_ShaderResourcesVersion: 0`, `m_TexturesResourcesVersion: 0`;
  `DefaultVolumeProfile.asset` (GUID `fbc6bb9cedc4e66449aed81a2974dbf7`) script
  `{fileID: 250344640, guid 57c9a3e5…}` → Core Runtime DLL with 19/19 component assets
  resolving (`Tonemapping`, `MotionBlur`, `WhiteBalance`, `LensDistortion`,
  `ChromaticAberration`, `ColorAdjustments`, `ScreenSpaceLensFlare`, `DepthOfField`,
  `LiftGammaGain`, `PaniniProjection`, `SplitToning`, `ColorLookup`, `ChannelMixer`,
  `ShadowsMidtonesHighlights`, `Vignette`, `FilmGrain`, `ColorCurves`, `Bloom`,
  `ProbeVolumesOptions`).
* **FAIL 1 — global settings not registered**: `m_RenderPipelineGlobalSettingsMap: {}`.
* **FAIL 2 — global settings asset truncated**: `Assets/MonoBehaviour/
  UniversalRenderPipelineGlobalSettings.asset` is 426 B / 14 lines, header + `m_Script`
  `{fileID: 474283971, guid c88ab7b3…}` + `m_Name` only; missing all six expected fields
  (`m_Settings`, `m_AssetVersion`, `m_RenderingLayerNames`, `m_ValidRenderingLayers`,
  `m_ObsoleteDefaultVolumeProfile`, `apvScenesData`) and no `m_List`/`rid:`
  SerializeReference entries. Root cause confirmed by `C:\taming\export\export.log` L141:
  `Could not read MonoBehaviour structure for
  UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings. Reason:
  UnityEngine.Rendering.RenderPipelineGraphicsSettingsCollection.m_List uses the
  [SerializeReference] attribute, which is currently not supported.`
* **FAIL 3 — shaders stubbed in baseline**: all 59 `Assets/Shader/*.shader` are
  `DummyShaderTextExporter` stubs, including all 16 `PostProcessData` shaders and both
  `Renderer2D` debug shaders (`DebugReplacement`, `HDRDebugView`). With the owner overlay
  all 18 are covered (`uncovered_by_overlay: []`, `renderer2d_debug_uncovered: []`) →
  check flips to PASS.
* **WARN 1 — `UniversalRP.asset m_RendererType: 1`** (`UniversalRenderer`) although the
  default renderer data is 2D `Renderer2D.asset`. In 6000.0/staging `m_RendererType` is
  only read by legacy upgrade paths (`OnAfterDeserialize` when `k_AssetVersion < 5`,
  L1750; editor `UpgradeAsset` when `k_AssetPreviousVersion < 5`, L1843); asset is
  version 12, runtime uses `m_RendererDataList[m_DefaultRendererIndex]`. Metadata drift.
* **WARN 2 — `DefaultVolumeProfile.asset` is orphaned**: 0 references to its GUID in any
  `.asset/.unity/.prefab/.mat`; `UniversalRP.asset m_VolumeProfile: {fileID: 0}`; URP 17
  reads the default profile from `URPDefaultVolumeProfileSettings` inside the global
  settings asset, which is missing here.
* **INFO** — `m_ActiveColorSpace: 0` (Gamma); scenes reference URP DLL MonoScript fileIDs
  (`Universal.Runtime:938447500` ×1 in all 7 scenes; `Universal.2D.Runtime:796348501` ×1
  in `OpeningTitle.unity`); `Packages/manifest.json` lists only 31 `com.unity.modules.*`
  entries while URP/Core/2D/UGUI/TMP/InputSystem ship as DLLs under `Assets/Plugins`.
* **Source-based risk (hypothesis, PENDING Unity)**: per `Unity-Technologies/Graphics`
  `6000.0/staging` head `52dcb5726277b769559de8bf0155f7b021bea913` (citations in
  `evidence/upstream_source_notes.md`), `GraphicsSettings.TryGetRenderPipelineSettings<T>`
  returns null without a registered asset holding a setting of type `T`
  (`GraphicsSettings.RenderPipelineGlobalSettings.bindings.cs` L144–162). The
  `UniversalRenderPipeline` constructor dereferences `GetRenderPipelineSettings<
  UniversalRenderPipelineRuntimeShaders>()` (L215–216), runtime textures (L213) and
  `<URPDefaultVolumeProfileSettings>()` (L247–248). Editor-only `Ensure()`/`Initialize()`
  (`UniversalRenderPipelineGlobalSettings.cs` L235–269) would register the truncated asset
  via `CoreUtils.LoadAllAssets<...>().FirstOrDefault()` and call `UpgradeAsset` only if
  `m_AssetVersion != 8`; missing YAML fields could be restored by C# initializers
  (`m_Settings = new()`, `m_AssetVersion = k_LastVersion = 8`) but the settings list would
  still be empty. Whether Unity 6000.0.85f1 auto-repairs or throws at pipeline
  construction is not verified without the editor.

## Changes

Added (no existing files modified, no other agents' work touched, no raw binaries/media,
no `.meta` shipped for the two shader overlays):

* `taming/assets/agent35_ui_shaders/`
  * `UI_HeartSaturation.shader` (5268 B, sha256 `7fb7bb0b04dab621b0f19931e0cb8af259fe29af3fa81bf7fb36a8c91fbcfc7b`)
  * `UI_Multiply.shader` (4932 B, sha256 `49ce7f7b0e7eacd16e28e20a296fc4ed17cedebe2024927feaf42aff8a41850d`)
  * `apply_ui_shaders.py` (`--project`, `--apply`/`--check`, `--source-dir`, `--json-out`; validates stub + Properties contract + `.meta`/material `m_Shader` fileID 4800000 + GUID match, refuses non-stub targets, all-or-nothing, re-evaluates idempotence)
  * `verify_ui_shaders.py` (`--mode stub|applied|any`; static semantics with comments stripped, material values, scene material refs, optional `script_usage` INFO/PASS)
  * `compare_with_owner.py`, `test_agent35_ui_shaders.py`, `README.md`, `manifest.json`
  * `evidence/`: `check_baseline.json`, `apply_run1.json`, `apply_run2.json`, `tree_diff.json`, `verify_baseline_stub.json`, `verify_applied.json`, `verify_applied_real_scripts.json`, `owner_compare.json`
* `taming/assets/agent35_urp_wiring/`
  * `audit_urp_wiring.py` (`--project`, `--overlay-shaders-dir`, `--json-out`, `--strict`), `test_urp_audit.py`, `README.md`, `manifest.json`
  * `evidence/`: `urp_audit_baseline.json`, `urp_audit_with_owner_overlay.json`, `upstream_source_notes.md`
* `reports/helpers/tam05-agent-35.md` (this report)

## Verification

All commands run on Windows with Python 3.12; no Unity editor involved.

* `apply_ui_shaders.py --project C:\taming\UnityProject --check` → `ok=True`, both targets
  `stub`, `written=0`.
* Full project copy (`C:\Users\RDP\AppData\Local\Temp\opencode\a35_ui_test`, 7134 files,
  399,235,670 B):
  * `--apply` run 1 → `ok=True written=2 unchanged=0` (`apply_run1.json`),
  * `--apply` run 2 → `ok=True written=0 unchanged=2` (idempotent, `apply_run2.json`),
  * `verify_ui_shaders.py --mode applied` → `PASS 7 / FAIL 0 / INFO 1 / SKIP 0`
    (`script_usage` INFO on dummy scripts), then after robocopy of the 388 new-export
    scripts into `Assets/Scripts/Assembly-CSharp` → `PASS 8 / FAIL 0 / INFO 0` with
    `script_usage` finding `Reception/UI/StatusHeartsUI.cs` and `MapManager.cs`
    (`verify_applied_real_scripts.json`).
  * Tree diff baseline vs patched (`evidence/tree_diff.json`): 7134 vs 7134 files, **2
    changed, 0 added, 0 removed, 0 `.meta` changed** — only the two `.shader` files.
* `verify_ui_shaders.py --project C:\taming\UnityProject --mode stub` → `PASS 5 / FAIL 0 /
  INFO 2`.
* `test_agent35_ui_shaders.py -v` → **10/10 OK** (0.3 s): check/apply/idempotence and
  `.meta` untouched, CLI mode flip, tampered stub Properties, unexpected non-stub body,
  material GUID mismatch, missing `.meta`, tampered deliverable, compare semantics for
  Heart and Multiply.
* `compare_with_owner.py --owner-dir C:\taming-tools\owner-tam05 --json-out
  evidence\owner_compare.json` → equivalence/difference sets above; raw-byte sha256
  recorded.
* `audit_urp_wiring.py --project C:\taming\UnityProject --json-out
  evidence\urp_audit_baseline.json` → `PASS 7 / WARN 2 / FAIL 3 / INFO 2`; with
  `--overlay-shaders-dir C:\taming-tools\owner-overlay-extract\taming\assets\overlay\Assets\Shader`
  → `PASS 8 / WARN 2 / FAIL 2 / INFO 2`.
* `test_urp_audit.py -v` → **4/4 OK** (synthetic mini project: baseline defects detected,
  overlay coverage incl. negative case, repaired fixture flips global-settings checks to
  PASS, CLI JSON/`--strict`).
* Manifests: `agent35_ui_shaders/manifest.json` 15 files 120,847 B; `agent35_urp_wiring/
  manifest.json` 6 files 107,920 B (sha256 per file; `__pycache__` excluded).
* **Not verified / PENDING**: Unity 6000.0.85f1 import, ShaderLab/HGSL compile, URP
  pipeline construction, rendered frames. No Unity editor/license available on this VM.

## Handoff / Next steps

1. **Owner agent-52**: owner overlay is already the integration default and passes the
   owner verifier on both exports. My independent files are an alternative/comparison, not
   a replacement. `apply_ui_shaders.py` will not overwrite an owner-applied target. If the
   owner wants to fold in my choices: (a) Multiply clip-rect lerp-to-identity is the
   mathematically correct form under `Blend DstColor Zero` and safe to adopt; (b) Heart
   Rec.601 luma and `One OneMinusSrcAlpha`+premultiply remain competing hypotheses — keep
   the owner's version unless visual comparison in Unity against the original iOS build
   says otherwise; if swapping blend, change both `Blend` and `color.rgb *= color.a`
   together. The original bodies were not exported and cannot be recovered from the stub.
2. **URP global settings repair (agent-50 / integrator)**: in Unity 6000.0.85f1, after the
   missing packages from tam04 are resolved, do **not** hand-write the global settings YAML
   (`[SerializeReference]` rid list). Either delete the truncated
   `Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset` and let URP create
   `Assets/UniversalRenderPipelineGlobalSettings.asset`, or use Project Settings → Graphics
   → URP Global Settings to assign/create it; assign the existing
   `Assets/MonoBehaviour/DefaultVolumeProfile.asset` (GUID `fbc6bb9cedc4e66449aed81a2974dbf7`)
   as default volume profile; confirm `m_Settings.m_List` entries, `m_AssetVersion: 8`, and
   `GraphicsSettings.m_RenderPipelineGlobalSettingsMap` mapping
   `UnityEngine.Rendering.Universal.UniversalRenderPipeline` to the settings asset GUID.
   Re-run `python audit_urp_wiring.py --project <project> --overlay-shaders-dir <overlay
   Assets/Shader> --strict` and expect 0 FAIL.
3. **Scripting setup caveat (agent-50/45)**: baseline ships URP/Core/2D/UGUI/TMP/InputSystem
   as precompiled DLLs under `Assets/Plugins` with only `com.unity.modules.*` in
   `Packages/manifest.json`; scenes reference DLL MonoScript fileIDs (`938447500` ×7 scenes,
   `796348501` in `OpeningTitle.unity`). Adding official URP packages introduces duplicate
   assemblies/types and different script GUIDs — validate in Unity before switching. Unity
   resolution of these DLL fileIDs is PENDING editor import.
4. **Unity verification gate**: run a 6000.0.85f1 batchmode import/compile and a rendered
   check of `Reception.unity` (heart fill at obedience 1 vs 30) and `Lobby.unity` night
   overlay (`night` activated by `MapManager.SetLobbyForClosed`); also inspect the exported
   Lobby Canvas root RectTransform scale oddity (`m_LocalScale {0,0,0}`) flagged in the UI
   shader README. No console/hardware or GUI claim is made by this slice.
