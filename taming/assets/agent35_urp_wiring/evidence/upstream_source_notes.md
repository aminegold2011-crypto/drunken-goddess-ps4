# Upstream source citations used by the URP wiring audit

Reference fetched 2026-12-30:

* Unity Graphics (`Unity-Technologies/Graphics`), branch `6000.0/staging`, head commit
  `52dcb5726277b769559de8bf0155f7b021bea913` (2026-11-23). Local copies in
  `C:\taming-tools\unity-ref\`. The branch head can be newer than the URP package
  bundled with Unity 6000.0.85f1; these citations are for API/behaviour structure, not
  byte-for-byte package identity.
* Unity C# reference (`Unity-Technologies/UnityCsReference`), branch `6000.0`,
  `Runtime/Export/Graphics/GraphicsSettings.RenderPipelineGlobalSettings.bindings.cs`.
* Builtin shaders `builtin_shaders-6000.0.85f1.zip` (for the UI shader slice, not URP).

## GraphicsSettings lookup (runtime + editor)

`GraphicsSettings.RenderPipelineGlobalSettings.bindings.cs`:

* L144 `public static T GetRenderPipelineSettings<T>()` calls
  `TryGetRenderPipelineSettings<T>(out var settings); return settings;`
* L151-162 `TryGetRenderPipelineSettings<T>`: `settings = null; if
  (!TryGetCurrentRenderPipelineGlobalSettings(out RenderPipelineGlobalSettings asset))
  return false; if (asset.TryGet(typeof(T), out var baseSettings)) settings =
  baseSettings as T; return settings != null;`
* `Internal_GetCurrentRenderPipelineGlobalSettings()` returns
  `Internal_GetSettingsForRenderPipeline(currentRenderPipeline.pipelineTypeFullName)` —
  i.e. only settings reachable through the registered global-settings asset/map.

Consequence: an empty `m_RenderPipelineGlobalSettingsMap` (or a global-settings asset
whose `m_Settings` list has no `URPDefaultVolumeProfileSettings` entry) makes
`GetRenderPipelineSettings<URPDefaultVolumeProfileSettings>()` return `null`.

## Editor-side Ensure (does not run in players)

`Packages/com.unity.render-pipelines.universal/Runtime/UniversalRenderPipelineGlobalSettings.cs`:

* L24 `[SerializeField] RenderPipelineGraphicsSettingsContainer m_Settings = new();`
* L31 `internal const int k_LastVersion = 8;`
* L35 `internal int m_AssetVersion = k_LastVersion;`
* L239 `Ensure`: reads `GraphicsSettings.GetSettingsForRenderPipeline<UniversalRenderPipeline>()`;
  calls `RenderPipelineGlobalSettingsUtils.TryEnsure<...>(ref currentInstance, defaultPath,
  canCreateNewAsset)`; if `!currentInstance.IsAtLastVersion()` calls
  `UpgradeAsset(currentInstance.GetInstanceID())` + `AssetDatabase.SaveAssetIfDirty`.
* L258 `Initialize`: creates `URPDefaultVolumeProfileSettings` via
  `GetOrCreateGraphicsSettings<URPDefaultVolumeProfileSettings>(this)` and assigns
  `GetOrCreateDefaultVolumeProfile(...)` (creates `Assets/DefaultVolumeProfile.asset` if null).
* The whole `Ensure`/`Initialize` block is inside `#if UNITY_EDITOR` (and
  `RenderPipelineGlobalSettingsUtils.cs` is wrapped in `#if UNITY_EDITOR` at L1).

`Packages/com.unity.render-pipelines.core/Runtime/RenderPipeline/RenderPipelineGlobalSettingsUtils.cs`:

* L111 `AssetDatabase.LoadAssetAtPath<TGlobalSetting>(defaultPath)`
* L117 `CoreUtils.LoadAllAssets<TGlobalSetting>().FirstOrDefault()`
* L123 `Create<TGlobalSetting>(defaultPath)` when `canCreateNewAsset`
* L138 `EditorGraphicsSettings.SetRenderPipelineGlobalSettingsAsset<TRenderPipeline>(instance)`

`Packages/com.unity.render-pipelines.universal/Runtime/Data/UniversalRenderPipelineAsset.cs`:

* L760-765 `EnsureGlobalSettings()` calls `base.EnsureGlobalSettings();` then under
  `#if UNITY_EDITOR` `UniversalRenderPipelineGlobalSettings.Ensure();`
* L266-285 `enum RendererType { Custom, UniversalRenderer, _2DRenderer }` (0/1/2).
* `m_RendererType` occurrences in the downloaded URP sources: L455 declaration,
  L1750 (inside `OnAfterDeserialize`, guarded by `if (k_AssetVersion < 5)`),
  L1843 (inside editor-only `UpgradeAsset`, guarded by `k_AssetPreviousVersion < 5`).
  Runtime renderer selection elsewhere uses `m_RendererDataList` (e.g.
  `UniversalRenderPipeline.cs` does not read `m_RendererType`).

## Runtime pipeline constructor dereferences settings

`Packages/com.unity.render-pipelines.universal/Runtime/UniversalRenderPipeline.cs`:

```
211: m_GlobalSettings = UniversalRenderPipelineGlobalSettings.instance;
213: runtimeTextures = GraphicsSettings.GetRenderPipelineSettings<UniversalRenderPipelineRuntimeTextures>();
215: var shaders = GraphicsSettings.GetRenderPipelineSettings<UniversalRenderPipelineRuntimeShaders>();
216: Blitter.Initialize(shaders.coreBlitPS, shaders.coreBlitColorAndDepthPS);
247: var defaultVolumeProfileSettings = GraphicsSettings.GetRenderPipelineSettings<URPDefaultVolumeProfileSettings>();
248: VolumeManager.instance.Initialize(defaultVolumeProfileSettings.volumeProfile, asset.volumeProfile);
```

These lines only show that the runtime expects the settings entries to exist. Whether
the exported project's truncated global-settings asset is auto-repaired by editor
Ensure()/UpgradeAsset() on import is **not** verifiable without the Unity 6000.0.85f1
editor — marked PENDING in the audit.

## Exporter evidence (old export project)

`C:\taming\export\export.log` L141:

```
Import : Could not read MonoBehaviour structure for `UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings`. Reason: UnityEngine.Rendering.RenderPipelineGraphicsSettingsCollection.m_List uses the [SerializeReference] attribute, which is currently not supported.
```

The exported `Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset` is 426
bytes / 14 lines: header fields + `m_Script` + `m_Name` only (audit detail
`top_level_fields_present: []`).
