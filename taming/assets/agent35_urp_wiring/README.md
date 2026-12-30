# Agent-35 URP wiring audit (`tam05` helper)

Static audit of the exported Unity project's URP / 2D renderer wiring, produced from
the pristine baseline export (`C:\taming\UnityProject`, old export run 52746669712).
Read-only, GUID-agnostic, no Unity editor required. Companion to
`../agent35_ui_shaders/` (the two custom UI shaders).

**Headline:** the active render pipeline chain resolves end to end
(`GraphicsSettings` → `UniversalRP.asset` → `Renderer2D.asset` → `PostProcessData.asset`,
all 16 post-process shaders + 44 textures + 2 debug shaders resolve, URP asset version 12
matches 6000.0/staging), **but two export defects block a clean URP boot until repaired
in a Unity 6000.0.85f1 editor:**

1. **URP global settings asset is truncated** (`Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset`,
   426 bytes / 14 lines, header only). `export.log` line 141 says the exporter could not
   read it because `RenderPipelineGraphicsSettingsCollection.m_List` uses
   `[SerializeReference]`. All six serialized URP fields (`m_Settings`, `m_AssetVersion`,
   `m_RenderingLayerNames`, `m_ValidRenderingLayers`, `m_ObsoleteDefaultVolumeProfile`,
   `apvScenesData`) are absent, so there are no `IRenderPipelineGraphicsSettings`
   entries (including `URPDefaultVolumeProfileSettings`, runtime shaders, runtime textures).
2. **The global settings asset is not registered**:
   `ProjectSettings/GraphicsSettings.asset` has `m_RenderPipelineGlobalSettingsMap: {}`.

Additionally (WARN / follow-up):

* `DefaultVolumeProfile.asset` (GUID `fbc6bb9cedc4e66449aed81a2974dbf7`, 1 `VolumeProfile`
  + 19 component assets under `Assets/MonoBehaviour/`) is **orphaned** — no asset, scene,
  prefab or material references its GUID, `UniversalRP.asset` has `m_VolumeProfile: {fileID: 0}`,
  and the only place URP 17 reads the default profile is
  `URPDefaultVolumeProfileSettings` inside the (missing) global settings.
* Every shader referenced by the URP assets is still a `DummyShaderTextExporter` stub in
  the baseline: 16/16 shaders in `PostProcessData.asset` + 2/2 `Renderer2D` debug shaders
  (the baseline has 59 `.shader` files, all 59 stubs). Owner agent-52's overlay supplies
  non-stub bodies for all 18 (verified with `--overlay-shaders-dir`).
* `UniversalRP.asset` has `m_RendererType: 1` (`RendererType.UniversalRenderer`) while its
  default renderer data is the 2D `Renderer2D.asset` (`Renderer2DData` script from
  `Unity.RenderPipelines.Universal.2D.Runtime.dll`). Runtime selection uses
  `m_RendererDataList[m_DefaultRendererIndex]`; in 6000.0/staging `m_RendererType` is only
  read by legacy upgrade paths (`OnAfterDeserialize` when `k_AssetVersion < 5`,
  `UniversalRenderPipelineAsset.cs` L1750; editor-only `UpgradeAsset` when
  `k_AssetPreviousVersion < 5`, L1843), and this asset is `k_AssetVersion: 12`, so this
  is metadata drift, not a runtime failure.
* `Assets/Plugins/Unity.RenderPipelines.{Universal.Runtime,Universal.2D.Runtime,Core.Runtime}.dll`
  are exported plugin assemblies and `Packages/manifest.json` lists only built-in
  `com.unity.modules.*` (no URP/Core/2D/UGUI/TMP/InputSystem packages). Scenes reference
  URP MonoScripts through these DLL `.meta` GUIDs (`938447500` in all 7 scenes, `796348501`
  in `OpeningTitle.unity`). Whether Unity resolves those DLL MonoScript fileIDs on import,
  and how adding the official URP package interacts with the plugin DLLs (duplicate
  assemblies/types), is **PENDING** Unity import — see recommendation 6.

## Baseline audit result (`evidence/urp_audit_baseline.json`)

`agent35 audit_urp_wiring: {'PASS': 7, 'WARN': 2, 'FAIL': 3, 'INFO': 2}`

| Check | Status | Key observed values |
|---|---|---|
| `files_present` | PASS | all 8 config/asset files present |
| `color_space` | INFO | `m_ActiveColorSpace: 0` → Gamma |
| `graphics_custom_render_pipeline` | PASS | `GraphicsSettings` serializedVersion 16; `m_CustomRenderPipeline: {fileID: 11400000, guid: c99836e9fce3ef5428273e27abd4efb4, type: 2}` → `Assets/MonoBehaviour/UniversalRP.asset` |
| `quality_levels` | PASS | `m_CurrentQuality: 5` = **Ultra**; 6 levels (Very Low…Ultra), all `customRenderPipeline: {fileID: 0}` → inherit GraphicsSettings default (valid) |
| `global_settings_registered` | **FAIL** | `m_RenderPipelineGlobalSettingsMap: {}`; no `UnityEngine.Rendering.Universal.UniversalRenderPipeline` entry |
| `urp_asset_wiring` | PASS | script `{fileID: -549186028, guid: c88ab7b3…, type: 3}` → `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`; `k_AssetVersion: 12` (= `k_LastVersion` 12 in 6000.0/staging); `m_RendererDataList[0]` → `Renderer2D.asset` whose script → 2D Runtime DLL; `m_DefaultRendererIndex: 0`; textures `blueNoise64LTex` → `LDR_LLL1_0_0.png` 64×64, `bayerMatrixTex` → `BayerMatrix.png` 4×4 |
| `urp_renderer_type_metadata` | WARN | `m_RendererType: 1` vs 2D renderer data; runtime uses renderer list index |
| `renderer2d_wiring` | PASS | script `{fileID: 1561790554, guid: 841024f8…}` → 2D Runtime DLL; debug shaders resolve (`DebugReplacement`, `HDRDebugView`, both stubs in baseline); `m_PostProcessData` → `PostProcessData.asset`; `m_RendererFeatures: []`; `probeVolumeResources` all null |
| `postprocess_shader_refs` | **FAIL** (baseline) / PASS with owner overlay | 16/16 fields resolve to files under `Assets/Shader/`, all 16 stubs in baseline; + 2 Renderer2D debug shader stubs. With `--overlay-shaders-dir` pointing at owner overlay: `uncovered_by_overlay: []`, `renderer2d_debug_uncovered: []` |
| `postprocess_texture_and_version_wiring` | PASS | 44/44 texture refs unique + exist under `Assets/Texture2D/`; `m_ShaderResourcesVersion: 0`, `m_TexturesResourcesVersion: 0`; SMAA `AreaTex.png` 160×560, `SearchTex.png` 64×16, first `blueNoise16LTex` `LDR_LLL1_0.png` 16×16, first film grain `Thin01.png` 512×512 |
| `default_volume_profile_components` | PASS | `DefaultVolumeProfile.asset` script `{fileID: 250344640, guid: 57c9a3e5…}` → `Unity.RenderPipelines.Core.Runtime.dll`; 19 component assets resolve (`Tonemapping`, `MotionBlur`, `WhiteBalance`, `LensDistortion`, `ChromaticAberration`, `ColorAdjustments`, `ScreenSpaceLensFlare`, `DepthOfField`, `LiftGammaGain`, `PaniniProjection`, `SplitToning`, `ColorLookup`, `ChannelMixer`, `ShadowsMidtonesHighlights`, `Vignette`, `FilmGrain`, `ColorCurves`, `Bloom`, `ProbeVolumesOptions`), each script in the exported URP/Core runtime DLLs |
| `default_volume_profile_referenced` | WARN | `referencing_assets: []`; `UniversalRP.asset` `m_VolumeProfile: {fileID: 0}` |
| `global_settings_asset_complete` | **FAIL** | 426 B / 14 lines; `top_level_fields_present: []`; missing all 6 expected fields; no `m_SettingsList`/`rid:` SerializeReference entries; script ref `{fileID: 474283971, guid: c88ab7b3…}` resolves to URP runtime DLL |
| `plugin_dll_script_refs_in_scenes` | INFO | `Universal.Runtime:938447500` in 7 scenes; `Universal.2D.Runtime:796348501` in `OpeningTitle.unity` — PENDING Unity resolution |

With owner overlay (`evidence/urp_audit_with_owner_overlay.json`):
`PASS 8, WARN 2, FAIL 2, INFO 2`; only `global_settings_registered` and
`global_settings_asset_complete` remain FAIL.

## Why the truncated global settings matter (source-based hypothesis, PENDING Unity)

`evidence/upstream_source_notes.md` has exact file/line quotes
(`Unity-Technologies/Graphics@6000.0/staging`, head `52dcb572…`, plus UnityCsReference
6000.0). Summary:

* `GraphicsSettings.TryGetRenderPipelineSettings<T>()` returns `null` unless the current
  pipeline has a registered global-settings asset that contains a setting of type `T`
  (`GraphicsSettings.RenderPipelineGlobalSettings.bindings.cs` L144–162).
* `UniversalRenderPipeline`'s constructor reads
  `GraphicsSettings.GetRenderPipelineSettings<UniversalRenderPipelineRuntimeTextures>()`
  (L213), `<UniversalRenderPipelineRuntimeShaders>()` (L215, dereferenced at L216) and
  `<URPDefaultVolumeProfileSettings>()` (L247, `.volumeProfile` dereferenced at L248).
  With an empty map and no `m_Settings` entries, these return `null`.
* In the editor, `UniversalRenderPipelineAsset.EnsureGlobalSettings()` calls
  `UniversalRenderPipelineGlobalSettings.Ensure()` (`UniversalRenderPipelineAsset.cs`
  L760–765). `Ensure()` (`UniversalRenderPipelineGlobalSettings.cs` L239) first tries
  `Assets/UniversalRenderPipelineGlobalSettings.asset` (absent in this project), then
  `CoreUtils.LoadAllAssets<UniversalRenderPipelineGlobalSettings>().FirstOrDefault()`
  (finds the truncated asset at `Assets/MonoBehaviour/…`), registers it and only runs
  `UpgradeAsset` if `m_AssetVersion != 8`. Missing YAML fields rely on C# field
  initializers at deserialization (`m_Settings = new()`, `m_AssetVersion = 8`), so the
  settings list would still be empty. Whether Unity auto-repairs/repopulates it or the
  pipeline fails at construction **cannot be verified without Unity 6000.0.85f1** → PENDING.
* Regardless of the exact failure mode, the exported file cannot contain the project's
  original `URPDefaultVolumeProfileSettings`/runtime shader settings, so the project must
  be treated as **not wired for URP runtime until the editor regenerates the asset**.

## Recommended repair (in Unity 6000.0.85f1, not done by this overlay)

1. Open the project with the matching URP 17 / Core 17 packages available for
   Unity 6000.0.85f1 (see `Packages/manifest.json` gap in tam04/agent-50 scope) and let
   Unity import. Do **not** hand-edit the global settings YAML: its `m_Settings.m_List`
   uses `[SerializeReference]` rid entries (`- rid: … type: {class:…, ns:…, asm:…}`) that
   cannot be safely synthesized statically.
2. Regenerate URP Global Settings: either delete the truncated
   `Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset` and let URP create
   `Assets/UniversalRenderPipelineGlobalSettings.asset` (URP's `defaultPath`), or use
   **Project Settings → Graphics → URP Global Settings** to assign/create it. Verify the
   file now has `m_Settings.m_List` entries, `m_AssetVersion: 8`, and
   `GraphicsSettings.m_RenderPipelineGlobalSettingsMap` contains
   `UnityEngine.Rendering.Universal.UniversalRenderPipeline: {fileID: 11400000, guid: <global settings guid>, type: 2}`.
3. In the URP Global Settings default volume profile field, assign the existing
   `Assets/MonoBehaviour/DefaultVolumeProfile.asset` (GUID `fbc6bb9cedc4e66449aed81a2974dbf7`)
   so the 19 authored volume component overrides are used instead of a new empty profile.
4. Optional metadata cleanup: set `UniversalRP.asset` `m_RendererType` to `2`
   (`_2DRenderer`) to match `Renderer2D.asset`, or leave as-is if the editor preserves it
   (runtime uses `m_RendererDataList[0]`).
5. Ensure the owner overlay's shader bodies for the 16 `PostProcessData` shaders + 2
   `Renderer2D` debug shaders are applied before importing/building (audit
   `--overlay-shaders-dir` confirms all 18 are covered by `origin/agent-52/tam05`'s
   `overlay/Assets/Shader`), and apply `agent35_ui_shaders` (or owner's UI shaders) for the
   two custom UI shaders.
6. Resolve the scripting setup: baseline has URP/Core/2D/UGUI/TMP/InputSystem as
   precompiled DLLs under `Assets/Plugins` with no package entries in
   `Packages/manifest.json`; scenes reference URP MonoScripts via those DLL GUIDs
   (`938447500`, `796348501`). Installing the official URP package adds another copy of
   the same assemblies/types (and different script GUIDs), so either keep the DLL-based
   setup (and verify Unity resolves the DLL MonoScript fileIDs) or switch fully to package
   sources and remap script references. This must be tested in Unity and is outside the
   read-only audit.

## Files & usage

* `audit_urp_wiring.py` — the audit (`--project <root>`, optional
  `--overlay-shaders-dir <owner overlay Assets/Shader>`, `--json-out <file>`, `--strict`
  to exit 1 on any FAIL). Default exit 0.
* `test_urp_audit.py` — 4 offline unit tests on a synthetic mini project
  (`python test_urp_audit.py -v`, 4/4 OK): detects the 3 baseline FAILs, overlay coverage
  flips `postprocess_shader_refs` to PASS (and reports a missing overlay shader as
  uncovered), repaired fixture flips global-settings checks to PASS, CLI/JSON/strict
  behaviour.
* `evidence/urp_audit_baseline.json`, `evidence/urp_audit_with_owner_overlay.json`
* `evidence/upstream_source_notes.md`

```powershell
python audit_urp_wiring.py --project C:\taming\UnityProject --json-out evidence\urp_audit_baseline.json
python audit_urp_wiring.py --project C:\taming\UnityProject `
  --overlay-shaders-dir <extracted owner overlay>/Assets/Shader `
  --json-out evidence\urp_audit_with_owner_overlay.json
python test_urp_audit.py -v
```

## Limitations / PENDING

* No Unity 6000.0.85f1 editor/license on agent VMs: import, shader compilation, URP
  pipeline construction and rendered frames were not observed. All "will fail"/"impact"
  statements are source-based hypotheses clearly marked as such.
* Upstream source is `6000.0/staging` head (`52dcb572…`), not guaranteed identical to the
  bundled URP 17.0.x in 6000.0.85f1; API names/behaviour checked, line numbers indicative.
* The audit only covers the old baseline export in `C:\taming\UnityProject`; new-export
  assets (run 52768422933) were not available on disk except recovered scripts, which are
  GUID-re-randomised but otherwise share the same exporter.
