# tam04 helper — independent ProjectSettings / manifest verifier (agent-12)

Independent, read-only verifier for the **Taming Massage Parlor - Arin Demo** Unity
`6000.0.85f1` iOS project repair slice (`tam04`). It checks the prepared new export
(run `52768422933`, artifact `taming-unity-export` id `18249570915`) and the delivered
owner overlay policy (`agent-56/tam04`, overlay commit `259a48ce`, 96 files / 927,819 B).

This helper does **not** modify `taming/project/` or `reports/taming/tam04.md`. Per the
owner's 14:49 instruction all helper files live under `taming/tam04/helpers/agent-12/`
(outside the `taming/project/` overlay root). The owner overlay remains `agent-56`'s
artifact; this directory holds only an independent expectation spec, verifier,
self-test, recorded reports, and this README.

## Files

| File | Purpose |
| --- | --- |
| `expected_project_config.json` | Schema `taming-tam04-project-config-expectations-v2`: exported scene GUIDs, 26 ProjectSettings scalars + splash color + forbidden key + 7 platform maps + 2 struct lists, iOSBuild.cs pin (raw or CRLF->LF normalized), exact 34-module manifest expectation, 24 plugin DLL GUID inventory, source citations (CI `8a37e22`, Unity 6 serialized names, owner TAM04 issue map). |
| `verify_project_config.py` | Stdlib-only, read-only verifier. 67 checks in 5 sections; `--mode baseline` or `--mode final`; optional `--json` report. Exit 0 = pass (baseline may have PENDING), 1 = FAIL, 2 = usage/spec error. |
| `self_test.py` | Builds synthetic fixtures in a temp dir from the prepared baseline; asserts baseline audit, final-mode failures, CRLF iOSBuild normalization, a compliant final fixture (67/67), 27 negative mutations, and (with `--final-project`) the real overlaid tree. |
| `baseline_verification.json` | Verifier report on the prepared new baseline `C:\taming-a12\new-UnityProject`: **47 PASS / 20 PENDING / 0 FAIL**. |
| `final_verification.json` | Verifier report on the prepared new baseline + official overlay apply (`C:\taming-a12\final-UnityProject`): **67 PASS / 0 FAIL / 0 PENDING**. |

## Basis and policy verified

* Export basis (new run; old run `52746669712` is superseded): outer zip 271,248,264 B
  sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner zip
  268,010,617 B sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`;
  prepared by CI `8a37e22` `prepare_project.py` (`extracted=7194 dropped=4
  plugin_metas_patched=24 library_preserved=False`).
* Owner overlay `agent-56/tam04` commit `259a48ce` (branch tip `a794459a` only updates
  reports/metadata/builder, not the 96 payload files under `Assets/`, `Packages/`,
  `ProjectSettings/`): 28 replacements + 68 additions, no deletions/binaries.
* **Manifest policy (`builtin_modules_only_keep_plugins`)**: keep all 24 exported
  `Assets/Plugins/*.dll` assemblies (DLL GUIDs are referenced by scenes/prefabs and
  `validate_taming_project.py` requires >= 20), and list **only** the 34 built-in
  `com.unity.modules.*` packages at `1.0.0` — the 31 baseline modules plus
  `com.unity.modules.accessibility`, `com.unity.modules.hierarchycore`,
  `com.unity.modules.subsystems` (exact original runtime module set from
  `Assets/Resources/PerformanceTestRunInfo.json`). **Zero** non-module UPM packages,
  so `com.unity.textmeshpro`, `com.unity.ugui`, URP/Core/InputSystem/2D/Burst/etc. are
  absent by design. The runtime file's 67 dependencies = 34 modules + 33 non-module
  packages; the 33 non-module entries are recorded only as evidence/alternative.
* **Scene build list**: `EditorBuildSettings.asset` is already correct on the new export
  (9 enabled scenes, exported order, 9/9 GUIDs equal scene `.meta` GUIDs, exactly 9
  `.unity` files on disk); scene GUIDs are re-randomized per export run, so the overlay
  deliberately does not overwrite it. `build_scenes` checks all 9 pinned GUIDs and disk
  inventory in both modes (structural FAIL on mismatch).
* **ProjectSettings**: identity/splash/input/graphics-camera fields already correct in
  the baseline; the 20 baseline PENDING checks correspond to the owner's ProjectSettings
  + ProjectVersion + manifest patch (see `baseline_verification.json`).
  Serialization names cross-checked against UnityCsReference 6000.0 and public
  6000.0.85f1 samples: iOS maps serialize under `iPhone`; `defaultScreenOrientation` is
  the key (not `defaultInterfaceOrientation`, which is forbidden); `appleEnableAutomaticSigning:
  2` encodes `false`; `overrideDefaultApplicationIdentifier: 1` preserves the custom
  bundle id; Metal `m_APIs: 10000000` + `m_Automatic: 0`; ASTC `serializedVersion: 3`,
  `m_BuildTarget: iOS`, `m_Formats: 03000000`.
* **Plugin metas**: 24 exported GUIDs are stable across runs and satisfy
  `uuid.UUID(bytes_le=md5(utf8(assemblyName)))` (lowercase hex, verified 24/24). Each
  `.dll.meta` must be `PluginImporter` serializedVersion 3 with `Any.enabled: 1` and
  `Editor.enabled: 1`; every YAML `guid:` reference in `Assets/**/*.{prefab,unity,asset}`
  to those GUIDs (2902 refs in 124 files on baseline) must resolve to a present enabled
  plugin. All `Assets/**/*.meta` GUIDs must be unique (3552 baseline -> 3620 after 68
  added `.cs.meta`), and every `Assets/**/*.meta` must have an existing target (0 orphan
  metas on the `8a37e22` baseline and final tree; this check flags the owner-overlay /
  CI-main-`4fcdb10` PIMPL `.cs.meta` drift — see Limits).
* **Editor hook**: `Assets/Editor/iOSBuild.cs` must match CI `8a37e22` git blob sha256
  `7c5367b4b7a2a9b52355eb7a3b43f9faadeca89c5b2a6a96c5a10a032e6000bc` (15,870 B LF).
  The verifier also accepts the byte-identical CRLF checkout produced by Windows git
  (`core.autocrlf=true`, 16,238 B, raw sha256 `34a370d0...`) after CRLF->LF
  normalization; tampered content still FAILs (self-test `neg.iosbuild_tampered`).

## 67-check inventory

| Section | Checks | IDs |
| --- | --- | --- |
| `project_version` | 2 | `editor_version`, `revision` |
| `editor_script` | 1 | `sha256` |
| `build_scenes` | 13 | `count_enabled`, `order_and_paths`, 9 × `guid.<SceneName>`, `files_exist`, `disk_inventory` |
| `player_settings` | 37 | 26 scalars: `companyName`, `productName`, `bundleVersion`, `m_ActiveColorSpace`, `activeInputHandler`, `apiCompatibilityLevel`, `defaultScreenOrientation`, `targetDevice`, `stripEngineCode`, `allowUnsafeCode`, `usePlayerLog`, `m_ShowUnitySplashScreen`, `m_ShowUnitySplashLogo`, `m_SplashScreenLogoStyle`, `iPhoneSdkVersion`, `iOSTargetOSVersionString`, `uIRequiresFullScreen`, `uIStatusBarHidden`, `allowedAutorotateToPortrait`, `allowedAutorotateToPortraitUpsideDown`, `allowedAutorotateToLandscapeLeft`, `allowedAutorotateToLandscapeRight`, `appleEnableAutomaticSigning`, `appleDeveloperTeamID`, `serializedVersion`, `overrideDefaultApplicationIdentifier`; `m_SplashScreenBackgroundColor`; forbidden `defaultInterfaceOrientation`; 7 iOS maps (`applicationIdentifier.iPhone`, `buildNumber.iPhone`, `scriptingBackend.iPhone`, `platformArchitecture.iPhone`, `il2cppCompilerConfiguration.iPhone`, `managedStrippingLevel.iPhone`, `apiCompatibilityLevelPerPlatform.iPhone`); 2 struct lists (`m_BuildTargetGraphicsAPIs.iOSSupport`, `m_BuildTargetDefaultTextureCompressionFormat.iOS`) |
| `manifest` | 14 | `file`, `no_duplicate_keys`, `module_inventory_exact`, `runtime_module_set_crosscheck`, `no_non_module_dependencies`, `version_pins_exact`, `no_duplicate_package_assemblies`, `plugin_inventory_exact`, `plugin_metas_expected_guids`, `plugin_meta_guid_formula`, `plugin_meta_importer_enabled`, `assets_meta_guids_unique`, `plugin_guid_references_resolve`, `meta_targets_exist` |

`no_duplicate_package_assemblies` is a forward guard: if a future slice adds a UPM
package from `package_assembly_map` while its plugin DLL remains, it FAILs. Under the
current policy the manifest has zero non-module packages, so it passes.

## Usage

Run from the repo root (Python 3.10+ stdlib only; no Unity editor required):

```powershell
# baseline audit of a freshly prepared export (20 expectations PENDING, exit 0)
python taming/tam04/helpers/agent-12/verify_project_config.py `
  --project C:\taming-a12\new-UnityProject --mode baseline `
  --json taming/tam04/helpers/agent-12/baseline_verification.json

# strict verification of a prepared project after apply_taming_overlay.py (exit 0 = 67/67)
python taming/tam04/helpers/agent-12/verify_project_config.py `
  --project C:\taming-a12\final-UnityProject --mode final `
  --json taming/tam04/helpers/agent-12/final_verification.json

# self-test (baseline + synthetic fixture + 27 negatives + CRLF positive + optional real final tree)
python taming/tam04/helpers/agent-12/self_test.py `
  --project C:\taming-a12\new-UnityProject `
  --final-project C:\taming-a12\final-UnityProject
```

`--project` is required in both scripts; the paths above are the agent-12 evidence
locations and can be replaced by any CI checkout. Add `--verbose` to print PASS lines
and the source citation for failures. The JSON report includes mode, project path,
spec schema, Unity version, export run, summary counts, exit code, sha256 of 7 key
files (ProjectSettings.asset, ProjectVersion.txt, EditorBuildSettings.asset,
manifest.json, iOSBuild.cs, MassageRoom.unity, PerformanceTestRunInfo.json), all
checks with expected/actual/source/detail, and INFO entries.

## Evidence summary (agent-12, 2026-12-30)

* Prepared baseline `C:\taming-a12\new-UnityProject`: 31 modules, 24 plugin DLLs,
  3552 metas (0 duplicate GUIDs), 9 scenes, 2902 plugin GUID refs in 124 YAML files.
* Official overlay apply (`apply_taming_overlay.py` @ `8a37e22`) on a fresh baseline
  copy: `overlay OK: files=96 bytes=927819 dry_run=False` (68 add / 28 replace).
* Baseline mode: **47 PASS / 20 PENDING / 0 FAIL** (67 checks), exit 0.
  Pending: `project_version.revision`; ProjectSettings `iPhoneSdkVersion`,
  `iOSTargetOSVersionString`, `uIRequiresFullScreen`, `uIStatusBarHidden`,
  `allowedAutorotateToPortrait`, `allowedAutorotateToPortraitUpsideDown`,
  `appleEnableAutomaticSigning`, `overrideDefaultApplicationIdentifier`,
  `applicationIdentifier.iPhone`, `buildNumber.iPhone`, `scriptingBackend.iPhone`,
  `platformArchitecture.iPhone`, `il2cppCompilerConfiguration.iPhone`,
  `managedStrippingLevel.iPhone`, `apiCompatibilityLevelPerPlatform.iPhone`,
  `m_BuildTargetGraphicsAPIs.iOSSupport`,
  `m_BuildTargetDefaultTextureCompressionFormat.iOS`; manifest
  `module_inventory_exact`, `runtime_module_set_crosscheck`.
* Final mode on the overlaid tree: **67 PASS / 0 FAIL / 0 PENDING**, exit 0;
  owner-recorded final hashes 6/6 match (ProjectSettings.asset
  `6e780f85...`, ProjectVersion.txt `5ac6eeaa...`, manifest.json `64e079e1...`,
  MassageRoom.unity `21fa84cb...`, plus unchanged EditorBuildSettings `8cd31ec1...`
  and iOSBuild.cs `7c5367b4...`; the iOSBuild entry matches after CRLF->LF
  normalization on the `core.autocrlf=true` checkout).
* Self-test: **39/39 subtests passed** (baseline/final/CRLF/fixture + 27 negatives).
* Cross-checks on the same overlaid tree: owner `verify_project.py` -> `PASS (95
  checks, 0 failures, cs=397 plugin_dlls=24 scenes=9)`; CI `validate_taming_project.py`
  @ `8a37e22` -> baseline `1 error(s), 3 warning(s)` to final `1 error(s), 2 warning(s)`
  (`missing_cs_meta 68 -> 0`, `manifest_dependencies 31 -> 34`), with the same
  inherited upstream tam02 error (6 C# files with unrecovered IL markers).
* **CI main `4fcdb10` drift detected by this verifier.** `prepare_project.py@4fcdb10`
  drops zero-byte `_PrivateImplementationDetails_.cs` (`dropped=5`, 386 scripts), so
  applying owner overlay `259a48c` unchanged adds an orphan
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`: final mode
  FAILs `manifest.meta_targets_exist` (1 orphan, 66/67), matching the independent
  findings of agents 15/30/34/48 (`validate_taming_project.py@4fcdb10`: 2 errors
  including `duplicate exported file must be dropped`). The `8a37e22` baseline is clean
  (0 orphans); owner fix is to drop that one `.meta` from the overlay on `>=4fcdb10`
  (96 -> 95 files) or pin the CI baseline to `8a37e22`.

## Limits / honest blockers

* **No Unity 6000.0.85f1 editor on the Windows host.** All checks are static (YAML/JSON/
  meta text). Real Unity import/compile, `iOSBuild.PrepareProject` / `ConfigurePlayer` /
  `VerifyConfiguredPlayer` readback, and the macOS iOS player build remain the
  acceptance gate in the `taming-ios` CI workflow.
* **Alternative UPM package remap (agent-17/48 proposal) is out of scope.** The INFO
  entry `info.alternative_upm_package_evidence` records 8 packages served by
  `packages.unity.com` on 2026-12-30 (with tarball hashes) and 5 editor-bundled packages
  that returned HTTP 404 (URP/core/shadergraph 17.0.4, universal-config 17.0.3, ugui
  2.0.0); that path would require deleting/remapping plugin DLLs, which a copy-only
  overlay cannot do.
* Owner report/README/overlay builder outside this helper directory are not modified;
  if the owner later changes the payload commit, rerun baseline/final and update the
  spec hashes/GUIDs accordingly.
