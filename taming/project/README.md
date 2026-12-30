# tam04 — Taming Massage Parlor Unity project configuration overlay

Text-only repair overlay for the **Taming Massage Parlor - Arin Demo** Unity
iOS project exported from the original game (task `tam04`, owner `agent-56`,
DG branch `agent-56/tam04`).

This directory is a copy-only overlay root accepted by
`scripts/taming/apply_taming_overlay.py` in the public CI repository
(`aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`): only `Assets/`,
`Packages/` and `ProjectSettings/` are copied; root `README.md` and
`manifest.json` are ignored by the applier. No binaries, no asset files, no
deletions.

## Baseline (exact)

| Item | Value |
| --- | --- |
| Game | The Taming Massage Parlor - Arin Demo (Warumiyo), version 1.0.0 |
| Unity | `6000.0.85f1` (changeset `ee7790f1426a`, `ProjectSettings/ProjectVersion.txt` + CI workflow env) |
| Export source | `taming-unity-export` artifact `18249570915`, workflow run `52768422933` (new ILSpy 11.3 real-script export; not the old run `52746669712`) |
| Artifact outer zip | `taming-unity-export.zip`, 271,248,264 B, sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30` |
| Inner export zip | `taming-unity-export.zip`, 268,010,617 B, sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02` |
| Preparation | `scripts/taming/prepare_project.py` @ CI repo `main` `8a37e22`: `extracted=7194 dropped=4 plugin_metas_patched=24 library_preserved=False` |
| Raw export | 7,194 files under `taming/ExportedProject/`; 398 `.cs` with 329 `.cs.meta` (69 missing, including the dropped `AssemblyInfo.cs`) |
| Prepared layout | 387 `Assembly-CSharp` + 9 `Assembly-CSharp-firstpass` + 1 `Assembly-CSharp-Editor` = 397 `.cs`; 24 plugin DLLs; 9 scenes; 329 existing `.cs.meta` (68 missing) |
| Baseline `ProjectSettings.asset` | 19,866 B, sha256 `852973792a943c8438ad7b7939518031926ff435fad0b83bbc0f7f4f0506ce4e` |
| Baseline `Assets/Scenes/MassageRoom.unity` | 875,343 B, sha256 `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`, 1,506 docs |

The overlay is built for this export run. Asset GUIDs are re-randomized on every
export run, so the `MassageRoom.unity` replacement in particular is only valid
for run `52768422933` (old run's `MassageRoom.unity` sha256 was
`68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`).

## Apply and verify

The CI workflow (`taming-ios.yml`, `OVERLAY_DIR: taming-overrides`) expects the
overlay contents directly under `taming-overrides/`. Copy `Assets/`,
`Packages/` and `ProjectSettings/` from this directory there (root
`README.md`/`manifest.json` are optional and ignored by the applier).

```sh
# CI repo root, after prepare_project.py produced UnityProject/ and overlay is in taming-overrides/
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
# DG repo root (tam04 verifier, static, independent):
python3 taming/tam04/verify_project.py <UnityProject-dir> --overlay taming/project --json-out tam04-verify.json
```

`taming/tam04/build_patch.py <prepared-UnityProject> <overlay-out>` deterministically
regenerates this overlay from a prepared project and refuses any other baseline
(`ProjectSettings.asset` / `MassageRoom.unity` sha256 guards). It is never run
by CI; it documents exactly which bytes are changed.

## File inventory

96 overlay files, 927,819 bytes total (28 replacements + 68 additions); every
path, action, byte count, sha256 and mapped issue is listed in
[`manifest.json`](manifest.json).

| Group | Count | Action |
| --- | --- | --- |
| `ProjectSettings/ProjectSettings.asset` | 1 | replace |
| `ProjectSettings/ProjectVersion.txt` | 1 | replace |
| `Packages/manifest.json` | 1 | replace |
| `Assets/Plugins/*.dll.meta` (24 plugin DLLs) | 24 | replace |
| `Assets/**/*.cs.meta` (generated MonoImporter metas) | 68 | add |
| `Assets/Scenes/MassageRoom.unity` | 1 | replace |

## Issue map (before → after)

Every entry below is also in `manifest.json` under `issues` with the same IDs.

| ID | File | Issue | Before | After | Status |
| --- | --- | --- | --- | --- | --- |
| TAM04-01 | ProjectSettings.asset | Orientation portrait flags | `allowedAutorotateToPortrait: 1`, `allowedAutorotateToPortraitUpsideDown: 1` | both `0`; landscape left/right remain `1`; `defaultScreenOrientation: 4` (AutoRotation) unchanged | fixed |
| TAM04-02 | ProjectSettings.asset | iOS bundle id / override | `applicationIdentifier: {}`, `overrideDefaultApplicationIdentifier: 0` | `iPhone: com.warumiyo.tamingmassageparlor`, override `1` | fixed |
| TAM04-03 | ProjectSettings.asset | iOS build number | `buildNumber: {}` | `iPhone: 1` | fixed |
| TAM04-04 | ProjectSettings.asset | iOS SDK | `iPhoneSdkVersion: 0` | `988` (`iOSSdkVersion.DeviceSDK`) | fixed |
| TAM04-05 | ProjectSettings.asset | Minimum iOS | `iOSTargetOSVersionString:` empty | `15.0` | fixed |
| TAM04-06 | ProjectSettings.asset | Full screen | `uIRequiresFullScreen: 0` | `1` (`PlayerSettings.iOS.requiresFullScreen`) | fixed |
| TAM04-07 | ProjectSettings.asset | Status bar | `uIStatusBarHidden: 0` | `1` (`PlayerSettings.statusBarHidden`) | fixed |
| TAM04-08 | ProjectSettings.asset | Automatic signing | `appleEnableAutomaticSigning: 0` (NotSet) | `2` (False; `NotSet=0,True=1,False=2`) | fixed |
| TAM04-09 | ProjectSettings.asset | Scripting backend | `scriptingBackend: {}` | `iPhone: 1` (IL2CPP) | fixed |
| TAM04-10 | ProjectSettings.asset | Architecture | `platformArchitecture: {}` | `iPhone: 1` (ARM64) | fixed |
| TAM04-11 | ProjectSettings.asset | IL2CPP config | `il2cppCompilerConfiguration: {}` | `iPhone: 1` (Release) | fixed |
| TAM04-12 | ProjectSettings.asset | Managed stripping | `managedStrippingLevel: {}` | `iPhone: 0` (Disabled) | fixed |
| TAM04-13 | ProjectSettings.asset | API compat per platform | `apiCompatibilityLevelPerPlatform: {}` (top-level 3) | `iPhone: 3` (`NET_Unity_4_8` = `NET_4_6` = 3) | fixed |
| TAM04-14 | ProjectSettings.asset | iOS graphics APIs | `m_BuildTargetGraphicsAPIs: []` | `m_BuildTarget: iOSSupport`, `m_APIs: 10000000` (Metal=16 LE int32), `m_Automatic: 0` | fixed |
| TAM04-15 | ProjectSettings.asset | iOS texture compression | `m_BuildTargetDefaultTextureCompressionFormat: []` | `serializedVersion: 3`, `m_BuildTarget: iOS`, `m_Formats: 03000000` (ASTC=3 LE int32) | fixed |
| TAM04-16 | ProjectVersion.txt | Editor revision line | only `m_EditorVersion: 6000.0.85f1` | adds `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)` | fixed |
| TAM04-17 | Packages/manifest.json | Missing built-in modules | 31 `com.unity.modules.*` | 34 modules = exact original `PerformanceTestRunInfo.json` `Dependencies` module set; adds `accessibility`, `hierarchycore`, `subsystems` @ `1.0.0` | fixed |
| TAM04-18 | Packages/manifest.json | UPM packages vs plugin DLLs | No non-module deps; runtime assemblies shipped as 24 DLLs in `Assets/Plugins` | Colliding UPM packages intentionally not added (see policy below); DOTween/Spine are asset/plugin assemblies | documented |
| TAM04-19 | `Assets/**/*.cs.meta` | Missing script metas | 68 missing (65 `Assembly-CSharp`, 2 firstpass, 1 Editor); 329 existing | 68 deterministic `MonoImporter` metas added; 397/397 `.cs` have metas; 0 GUID collisions across 3,620 metas | fixed |
| TAM04-20 | MassageRoom.unity | Unresolved script GUIDs | comp 1108 (GO 71) guid `dbbf95a7d8276e45c738f588a71798c2` = `MassageDebugTool`; comp 1388 (GO 308) guid `b59dea4edaf6998877c99268e575505e` = `LanguageDebugSwitcher`; both zero-field MBs, absent from sources/DLLs | docs 1108/1388 and their `m_Component` entries removed; GOs 71/308 and sibling components preserved; no stub scripts invented | fixed |
| TAM04-21 | MassageRoom.unity | Scriptless MonoBehaviours | comps 1209 (GO 157), 1333 (GO 268), 1412 (GO 330) have `m_Script: {fileID: 0}`, zero fields | docs + `m_Component` entries removed; GOs and TextMeshPro components 1028/1031/1033 preserved; scene 1,506 → 1,501 docs, 875,343 B → 873,642 B | fixed |
| TAM04-22 | `Assets/Plugins/*.dll.meta` | Editor-disabled plugin metas | Exported metas Editor `enabled: 0` (prepare_project.py already patches to `1`) | 24 metas pinned in overlay: `Any: enabled: 1`, `Editor: enabled: 1`; GUID = `.NET Guid(md5(assemblyName))` verified 24/24 | fixed |
| TAM04-23 | AssemblyInfo/UnityConsentModule | Duplicate exported files | Raw export contains `Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs`, `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs` (no `.meta` exported) and `Assets/Plugins/UnityEngine.UnityConsentModule.dll` + `.meta` | 4 files dropped by `prepare_project.py` `DROP_FILES` before overlay; all 6 potential paths verified absent (copy-only overlay cannot delete) | fixed-by-prepare |
| TAM04-24 | EditorBuildSettings.asset | Scene build list | 9 scenes in order, GUIDs re-randomized in new export | verified 9/9 paths exact order + 9/9 GUIDs == `.unity.meta` guid; not overwritten | verified |
| TAM04-25 | ProjectSettings.asset | Identity/appearance already original | `companyName Warumiyo`, `productName The Taming Massage Parlor - Arin Demo`, `bundleVersion 1.0.0`, `m_ActiveColorSpace 0` (Gamma), `activeInputHandler 2`, `targetDevice 2`, `defaultScreenOrientation 4`, `stripEngineCode 0`, `allowUnsafeCode 1`, `usePlayerLog 1`, splash show/logo `1`, `m_SplashScreenLogoStyle 1` (LightOnDark), splash background `(0.13725491, 0.12156863, 0.1254902, 1)` | unchanged; verified against `iOSBuild.cs` `VerifyConfiguredPlayer` expectations | verified |
| TAM04-26 | Packages/manifest.json | Package policy | original runtime info lists 33 non-module packages | documented policy: keep 24 plugin DLLs (validator requires >= 20, scenes reference DLL GUIDs, copy-only overlay cannot delete DLLs) and list only built-in modules | documented |
| TAM04-27 | C#/shaders | Upstream recovery state | 6 C# files with IL recovery hard markers, 1 zero-byte `_PrivateImplementationDetails_.cs`, 59/59 dummy shaders | out of tam04 scope (tam02/tam05); `.cs.meta` added for zero-byte file; these remain expected preflight failures/warnings until upstream fixes land | upstream |

Patched `Assets/Scenes/MassageRoom.unity`: 873,642 B, sha256
`21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.

## Package / plugin decision

`Assets/Resources/PerformanceTestRunInfo.json` from the original runtime lists
67 package dependencies: 34 `com.unity.modules.*` (all now in
`Packages/manifest.json`, byte-for-byte the same module name set) and 33
non-module packages (URP/Core/ShaderGraph 17.0.4, universal-config 17.0.3, ugui
2.0.0, inputsystem 1.20.0, 2d.*, burst 1.8.30, collections 2.7.1, mathematics
1.3.2, spine-csharp 4.2.37, spine-unity 4.2.118, searcher 4.9.3, etc.).

The AssetRipper export instead ships 24 managed plugin DLLs under
`Assets/Plugins/` (DOTween, spine-csharp, spine-unity, UnityEngine.UI,
Unity.TextMeshPro, Unity.InputSystem(+ForUI), URP/Core/2D/Burst/Collections/
Mathematics runtime assemblies, `__Generated`, etc.) and the 9 scenes contain
thousands of `m_Script` references resolved through the `.dll.meta` GUIDs.
`validate_taming_project.py` hard-requires >= 20 plugin DLLs, forbids
Editor-disabled plugin metas, and the overlay contract is copy-only (cannot
delete DLLs). Adding the matching UPM packages would put a second assembly with
the same name next to each DLL (e.g. `UnityEngine.UI` from `UnityEngine.UI.dll`
and from `com.unity.ugui`) and break compilation with duplicate assembly/type
errors. The export manifest is therefore repaired to the exact original list of
34 built-in modules only; the 33 non-module packages remain documented evidence
for a later slice if the plugin DLLs are ever replaced by real package sources.

Helper evidence about deleting the 19-21 "stub" plugin DLLs and remapping scene
`m_Script` GUIDs to package assemblies is **not** part of this overlay: it is
infeasible under the copy-only overlay + `plugin_dlls >= 20` preflight rule and
would require a separate upstream decision.

## Script GUID formula for generated `.cs.meta`

The 68 added `.cs.meta` files use the same deterministic `MonoImporter` meta
format as the 329 exported metas (`fileFormatVersion: 2`, `guid`,
`timeCreated: 1798640797`, `licenseType: Free`, `MonoImporter serializedVersion:
2`, zero `executionOrder`, `icon: {fileID: 0}`), with LF line endings.

GUID = lowercase hex of `.NET Guid(md5(assemblyName + namespace + className))`
(byte-swapped first three fields, i.e. `md5(utf8)` bytes 0-3, 4-5, 6-7
reversed). This formula was validated against all 329 existing `.cs.meta` files
in this export with **0 mismatches**. For multi-type files the first declared
type in the file is used; the zero-byte compiler-generated
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs` has no type
declaration and uses its file stem as the type token. All 68 computed GUIDs are
unique, collide with none of the 3,552 pre-existing meta GUIDs, and are
referenced by no scene/prefab.

## MassageRoom.unity repair evidence

In run `52768422933` the file has 1,506 YAML documents and exactly 5 orphan
`MonoBehaviour` documents (class 114): 1108 (GameObject 71) with unresolved
GUID `dbbf95a7d8276e45c738f588a71798c2`, 1388 (GameObject 308) with unresolved
GUID `b59dea4edaf6998877c99268e575505e`, and 1209/1333/1412 (GameObjects
157/268/330, all named `Text_Rage*`) with `m_Script: {fileID: 0}`. Each orphan
has only the 9 base serialized fields (zero game data) and is referenced only
from its GameObject's `m_Component` list. Neither `MassageDebugTool` nor
`LanguageDebugSwitcher` exists as a source file in the export (or zip) and the
exported `Assembly-CSharp.dll` (1,040 TypeDefs) contains neither name, while the
old runtime's `path_id_map.json` listed both as MonoScript entries. The overlay
removes the 5 orphan documents and their 5 `m_Component` entries only:
1,506 → 1,501 docs, 875,343 → 873,642 B, sha256
`21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.
GameObjects 71/308/157/268/330 and all sibling components (1106, 1107, 1109,
1110, 375, 504, 1028, 580, 1031, 626, 1033) remain, all local `{fileID: N}`
references resolve, and the scene has no unresolved GUIDs or scriptless
`MonoBehaviour`s. The change is reversible from the baseline export.

## Verification status (Windows agent VM, no Unity editor)

Run on a fresh copy of the prepared new-export project (`C:\taming\new-UnityProject`)
at 2026-12-30:

* `apply_taming_overlay.py` run 1: `overlay OK: files=96 bytes=927819`, actions
  add=68 replace=28; run 2: same files/hashes, actions replace=96; full project
  tree digest identical before/after run 2 (7,259 files, 406,099,791 B) =
  idempotent.
* `validate_taming_project.py` before: `hard_marker_files=6
  hard_marker_occurrences=18 dummy_cs=0 zero_byte=1 missing_cs_meta=68
  dummy_shaders=59` (3 warnings including 68 missing metas, 1 error = 6 upstream
  IL-marker files). After: `missing_cs_meta=0`, `manifest_dependencies=34`,
  warnings 2 (zero-byte file + 59 dummy shaders), same 1 error (6 upstream
  hard-marker files owned by tam02).
* `taming/tam04/verify_project.py`: **PASS, 95 checks, 0 failures** — all
  ProjectSettings values, manifest, 24 plugin metas, 397/397 `.cs.meta` + GUID
  uniqueness/formula, 9 build scenes + GUIDs + reference integrity, MassageRoom
  structure, dropped files absent, overlay bytes match project.
* **Console/editor PENDING:** actual Unity 6000.0.85f1 import, script compile
  and `iOSBuild.PrepareProject` (`[iOSBuild] Verified configured iOS PlayerSettings.`)
  must run on the macOS CI runner after tam02/tam05 fixes remove the 6 hard-marker
  files and real shaders. No hardware/CI PASS is claimed here.
