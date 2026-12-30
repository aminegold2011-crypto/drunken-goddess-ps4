# tam04 — agent-19 helper: build list, 9-scene reference integrity, ProjectVersion revision, CI cross-check

## Summary

HELPER slice for `tam04` on branch `agent-19/help-tam04` (base `b4cdd43`), delivered
under `taming/project/helpers/agent-19/` only. No changes to `taming/project/` root,
other helper directories, or `reports/taming/`.

Basis is the **new real export** (ILSpy 11.3 run **52768422933**): `taming-unity-export`
artifact 18249570915, outer zip sha256
`20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30` (271,248,264 B);
inner `taming-unity-export.zip` sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`;
`prepare_project.py` from public CI repo
`aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS` @
`4fcdb108046176bd626e7ed0981ce727f546e13f` produced `C:\taming\UnityProject`
(386 Assembly-CSharp scripts, 9 firstpass scripts, 1 Editor script, 24 plugin DLLs,
9 scenes, 7190 files / 387.3 MB).

Confirmed findings (all observed on the new export):

1. `ProjectSettings/ProjectVersion.txt` has only `m_EditorVersion: 6000.0.85f1`
   (29 B) and is missing line 2 `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)`.
   **Patched by this slice** (`apply_agent19_patch.py`; 85 B, LF, idempotent).
2. `ProjectSettings/EditorBuildSettings.asset` is **already correct** on the new export:
   9 entries, all `enabled: 1`, in `prepare_project.EXPECTED_SCENES` order, every
   build-list `guid` equals its scene `.meta` guid, all 9 files+metas exist, no other
   `.unity` file exists. No edit needed (sha unchanged `8cd31ec1…`). The applier can
   repair stale-guid / disabled drift on other exports.
3. Project-wide `.meta` GUIDs: 3552 `.meta` files with GUID, 3552 distinct GUIDs,
   **0 duplicate GUIDs**. 67 prepared `.cs` files have no `.cs.meta` (64
   Assembly-CSharp, 2 firstpass, 1 `Assets/Editor/iOSBuild.cs`) — raw export has 69
   (388 ACS / 10 firstpass / 0 Editor), the 2 dropped `.cs` without metas account for
   the difference. Owned by agent-34; reported as warning only.
4. All 9 scenes: **2687 `m_Script` references**; 504 resolve to `.cs.meta`, 2178 to
   plugin `.dll.meta` (6 DLLs), and **5 are unresolved — all in `MassageRoom.unity`**:
   2 unknown GUIDs (`dbbf95a7d8276e45c738f588a71798c2` doc `&1108` GameObject `&71`
   `ActionOrder`; `b59dea4edaf6998877c99268e575505e` doc `&1388` GameObject `&308`
   `Debug`) and 3 `m_Script: {fileID: 0}` docs (`&1209` GO `&157` `Text_Rage (1)`,
   `&1333` GO `&268` `Text_Rage`, `&1412` GO `&330` `Text_Rage (1)`). None of these
   GUIDs exist as files in `Assets/`. This matches agent-34's independent finding;
   fix is in agent-34's slice, not duplicated here.
5. Non-scene YAML assets (1681 files scanned for `guid:` tokens): **0 unresolved
   non-builtin GUIDs**; only Unity builtin resource GUIDs
   `0000000000000000e000000000000000` / `0000000000000000f000000000000000` occur.
   `preloadedAssets` has no unresolved GUIDs.
6. CI cross-check (`crosscheck_ci.py`, `ok=True errors=0 notes=4`):
   * `iOSBuild.cs`: 36/36 expected call/property snippets present; constants match
     (`com.warumiyo.tamingmassageparlor`, `1.0.0`, build `1`, min OS `15.0`,
     product/company names, `ExpectedSceneCount = 9`).
   * UnityCsReference branch `6000.0`: **52/52 API/enum-surface checks pass**,
     including the reflection-resolved internal `SetDefaultTextureCompressionFormat`
     / `GetDefaultTextureCompressionFormat`, `NamedBuildTarget.iOS`,
     `BuildPlayerOptions.targetGroup`, `XcodeBuildConfig.Release`,
     `UnityLogoStyle.LightOnDark`, `iOSSdkVersion.DeviceSDK=988`,
     `iOSTargetDevice.iPhoneAndiPad=2`. No API blocker found.
   * `prepare_project.py`: `DROP_FILES` (4 bases) all exist in the export zip;
     25 plugin DLLs + 25 metas in zip, all 25 metas `Editor: enabled: 0`; after
     prepare, 24 DLLs + 24 metas, all 24 `Editor: enabled: 1`; installed
     `Assets/Editor/iOSBuild.cs` sha256 equals CI source (`34a370d0…`).
   * `taming-ios.yml`: 14/14 expected invocations, log markers, Info.plist checks
     and `validate_taming_project.py` call present. Note: its default `export_run_id`
     input is still the old Dummy-heavy run **52746669712** — dispatch must pass
     `52768422933` (CI repo fix) or update the default.
7. Baseline `ProjectSettings.asset` vs every value `iOSBuild.ConfigurePlayer()` /
   `VerifyConfiguredPlayer()` sets: **17/37 serialized expectations pass, 20 fail**
   (all in owner/agent-12 scope; audited only): `allowedAutorotateToPortrait` (1 vs 0),
   `allowedAutorotateToPortraitUpsideDown` (1 vs 0), `iPhoneSdkVersion` (0 vs 988),
   `iOSTargetOSVersionString` (empty vs 15.0), `uIRequiresFullScreen` (0 vs 1),
   `uIStatusBarHidden` (0 vs 1), `appleEnableAutomaticSigning` (0 vs 2 = False),
   empty maps `applicationIdentifier.iPhone` (`com.warumiyo.tamingmassageparlor`),
   `buildNumber.iPhone` (`1`), `scriptingBackend.iPhone` (`1`),
   `platformArchitecture.iPhone` (`1`), `il2cppCompilerConfiguration.iPhone` (`1`),
   `managedStrippingLevel.iPhone` (`0`), `apiCompatibilityLevelPerPlatform.iPhone`
   (`3`), empty `m_BuildTargetGraphicsAPIs` (`iOSSupport` / `10000000` / `0`),
   empty `m_BuildTargetDefaultTextureCompressionFormat` (`serializedVersion 3` /
   `iOS` / `03000000`). Values already matching: companyName, productName,
   bundleVersion, defaultScreenOrientation 4, landscape autorotate L/R,
   m_ActiveColorSpace 0, targetDevice 2, stripEngineCode 0, allowUnsafeCode 1,
   usePlayerLog 1, apiCompatibilityLevel 3, splash screen keys (show/showUnityLogo/
   logoStyle 1/background RGBA), activeInputHandler 2.
8. `validate_taming_project.py` hardening gaps (not fixed here, CI repo is external):
   it checks build-list paths/files/metas but **not** `EditorBuildSettings guid ==
   scene .meta guid` (lines 109–126), and checks `m_EditorVersion` only, not
   `m_EditorVersionWithRevision` (lines 82–91). Agent-7's acceptance harness can
   call `audit_tam04_config.py --only version,buildlist --strict` for both.

Not in this slice (owned elsewhere): MassageRoom 5 orphan refs + 67 missing
`.cs.meta` (agent-34); `ProjectSettings.asset` iOS serialization (owner/agent-12);
plugin DLL/meta matrix & manifest (agent-48/owner); 59 dummy shaders (tam05). No
Unity editor run was performed on a19; this is static/script evidence.

## Findings

### F1. ProjectVersion.txt

* Before: 29 B, sha256 `727158df9c30d6c5e6c248e55c937b06249dea33fabdd1434f9b600e6e92a640`,
  content `m_EditorVersion: 6000.0.85f1\n`.
* After: 85 B, sha256 `5ac6eeaa4a7e16dd21e398fdabf826a1fbde9295dcfb87e43c6ef131fb7a8b77`,
  content:
  ```
  m_EditorVersion: 6000.0.85f1
  m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)
  ```
* Changeset `ee7790f1426a` is the Unity 6000.0.85f1 revision (matches
  agent-12's independent finding and Unity 6000.0.85f1 install metadata used by
  other fleet agents).

### F2. EditorBuildSettings.asset (new export)

File sha256 `8cd31ec1dd8269dc53befce479e9b60a48c8dd512dde9292f7c55da946c5e5fd`
(1126 B), unchanged by this slice. All entries `enabled: 1`, in order:

| # | Scene path | GUID (= scene .meta GUID) |
| --- | --- | --- |
| 0 | `Assets/Scenes/OpeningTitle.unity` | `81866990987eef34983fafeec4bb09c9` |
| 1 | `Assets/Scenes/StartMenu.unity` | `f270e98193abc294a9070f59b629fbed` |
| 2 | `Assets/Scenes/Opening.unity` | `dd5ad5bee51939345b48618922a3b788` |
| 3 | `Assets/Scenes/Lobby.unity` | `374aafc5e550abd48ae18d30b6d411af` |
| 4 | `Assets/Scenes/MassageRoom.unity` | `f0f92f7184beb594ca0c1fdd1acf5485` |
| 5 | `Assets/Scenes/Reception.unity` | `86bfca19d40502542a0dc586172078f7` |
| 6 | `Assets/Scenes/DateSkip.unity` | `53fa2c47ff45a4c43afb37dc1253a539` |
| 7 | `Assets/LockerMiniGame/Scenes/LockerMiniGame.unity` | `d80d0544719e2fc4ea5b3142ff3d1825` |
| 8 | `Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity` | `76ade07adb19efa42b142922033899d0` |

All 9 files and `.meta` files exist; the set of `.unity` files under `Assets/` is
exactly these 9 (no unlisted scene). Order equals `prepare_project.EXPECTED_SCENES`
and `validate_taming_project.EXPECTED_SCENES`; the export zip's
`EditorBuildSettings.asset` has the same order. Note the GUIDs are randomized per
export (new run differs from old run 52746669712): any EBS overlay from the old
export is stale and must not be applied.

### F3. Meta GUIDs and missing .cs.meta

* 3552 `.meta` files with a GUID, 3552 distinct, 0 duplicates.
* Prepared project missing `.cs.meta`: 67 (64 `Assets/Scripts/Assembly-CSharp/`,
  2 `Assets/Plugins/Assembly-CSharp-firstpass/` = `Cpp2ILInjected/Cpp2ILHelpers.cs`
  and `DG/Tweening/DOTweenCYInstruction.cs`, 1 `Assets/Editor/iOSBuild.cs`).
* Raw export zip: 398 `.cs` (388 ACS, 10 firstpass), 69 without `.cs.meta`
  (66 ACS, 3 firstpass incl. firstpass `Properties/AssemblyInfo.cs`). prepare_project
  drops two `.cs` that had no meta (`AssemblyInfo.cs` firstpass,
  `_PrivateImplementationDetails_.cs` ACS) and installs `iOSBuild.cs`, yielding
  396 `.cs` and 67 missing. Directory `.cs.meta` absence is not counted (dirs get
  metas on Unity import). Agent-34 owns generation.

### F4. 9-scene m_Script reference integrity

| Scene | Docs | m_Script | → .cs | → .dll | unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| `Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity` | 700 | 194 | 7 | 187 | 0 |
| `Assets/LockerMiniGame/Scenes/LockerMiniGame.unity` | 331 | 98 | 15 | 83 | 0 |
| `Assets/Scenes/DateSkip.unity` | 525 | 144 | 6 | 138 | 0 |
| `Assets/Scenes/Lobby.unity` | 4530 | 1298 | 196 | 1102 | 0 |
| `Assets/Scenes/MassageRoom.unity` | 1506 | 483 | 133 | 345 | **5** |
| `Assets/Scenes/Opening.unity` | 98 | 26 | 8 | 18 | 0 |
| `Assets/Scenes/OpeningTitle.unity` | 31 | 11 | 3 | 8 | 0 |
| `Assets/Scenes/Reception.unity` | 2795 | 187 | 91 | 96 | 0 |
| `Assets/Scenes/StartMenu.unity` | 753 | 246 | 45 | 201 | 0 |
| **Total** | **11269** | **2687** | **504** | **2178** | **5** |

Resolved DLL targets (per-scene counts aggregate): `UnityEngine.UI.dll` 2116,
`spine-unity.dll` 29, `Unity.TextMeshPro.dll` 15, `Unity.InputSystem.dll` 9,
`Unity.RenderPipelines.Universal.Runtime.dll` 8,
`Unity.RenderPipelines.Universal.2D.Runtime.dll` 1. All 504 `.cs` references use
`fileID: 11500000`.

Unresolved (all `Assets/Scenes/MassageRoom.unity`, `114:MonoBehaviour`, base
9-field docs only):

* doc `&1108`, GO `&71` `ActionOrder`, `m_Script` guid `dbbf95a7d8276e45c738f588a71798c2`
  (no `.meta` with this GUID in project).
* doc `&1388`, GO `&308` `Debug`, `m_Script` guid `b59dea4edaf6998877c99268e575505e`.
* doc `&1209`, GO `&157` `Text_Rage (1)`, `m_Script: {fileID: 0}`.
* doc `&1333`, GO `&268` `Text_Rage`, `m_Script: {fileID: 0}`.
* doc `&1412`, GO `&330` `Text_Rage (1)`, `m_Script: {fileID: 0}`.

These are exactly the 5 orphan MonoBehaviour docs agent-34 is removing/remapping
(agent-34's `fix_meta_scene.py` output sha256 `9f6ce057…`). No other scene has any
unresolved script reference.

### F5. Non-scene YAML GUID scan

1681 non-`.unity` YAML assets (`.prefab`, `.asset`, `.mat`, `.controller`, `.anim`,
etc.) scanned for `guid:` tokens: zero unresolved non-builtin GUIDs. Builtin
`0000000000000000e000000000000000` / `…f000…` are accepted. No unresolved
`preloadedAssets` entries in `ProjectSettings.asset`.

### F6. CI script cross-check details

* CI file sha256s @ `4fcdb108…`: `iOSBuild.cs`
  `34a370d0919953d7eb0805507fa5c4681e480e5fd99c488fbdb72713c5765225`,
  `prepare_project.py` `103d2ffbd00ebf08a499f889a6dc2841501dd4a368dafe41ecee25b783ece021`,
  `validate_taming_project.py` `22e9f088457010e60412e170fea663c99e775ec14be694b6908561d9c7068b9f`,
  `apply_taming_overlay.py` `3e5e1fc9cef146b13a985145ce275fbeae3b0b38133c21d7f7efab2db42c4573`,
  `taming-ios.yml` `227255d1b6cf938d636f6b47c5cc6465f7f5e18a9906f09e309cfac4d4a1bdda`.
* `prepare_project.py`: expected scenes == 9; `EXPECTED_UNITY_VERSION=6000.0.85f1`;
  `EDITOR_SCRIPT_TARGET=Assets/Editor/iOSBuild.cs`; `EXPORT_PREFIX=taming/ExportedProject/`;
  export zip has 7194 files under prefix; `AssemblyInfo.cs` files in zip are exactly
  the 2 expected; `UnityConsentModule` entries are exactly the 2 expected
  (`.dll` + `.dll.meta`); none of the 4 dropped bases (or `.meta`) remain after
  prepare; installed `iOSBuild.cs` sha matches CI.
* `iOSBuild.cs`: 36/36 source snippets found (PlayerSettings setters + verifier
  expectations, reflection texture-compression setter, `AssetDatabase.SaveAssets`,
  workflow log markers `Verified configured iOS PlayerSettings.` and
  `Exported Xcode project:`). `PlayerSettings.graphicsJobs = false` and
  `appleDeveloperTeamID = ""` are set but not covered by `VerifyConfiguredPlayer`;
  not modeled as serialized expectations.
* `taming-ios.yml`: expects `iOSBuild.PrepareProject` then `iOSBuild.Build`;
  defaults bundle id `com.warumiyo.tamingmassageparlor`, version `1.0.0`, build `1`,
  `IOS_TARGET_OS: "15.0"`; verifies Info.plist `CFBundleIdentifier`, version/build,
  min OS, forces `UIInterfaceOrientationLandscapeRight`/`LandscapeLeft`,
  `UIRequiresFullScreen true`, `UIStatusBarHidden true`; runs
  `apply_taming_overlay.py` and `validate_taming_project.py`. **Default
  `export_run_id` is still `52746669712`** (old run) — CI dispatch must override or
  the default should be updated to `52768422933`.
* `validate_taming_project.py` gaps listed in Summary item 8.

### F7. UnityCsReference 6000.0 API evidence

Files fetched from `Unity-Technologies/UnityCsReference` branch `6000.0`:
`Editor/Mono/PlayerSettings.bindings.cs`, `PlayerSettingsIOS.bindings.cs`,
`EditorUserBuildSettings.bindings.cs`, `BuildPipeline.bindings.cs`,
`PlayerSettingsSplashScreen.bindings.cs`, `PlayerSettingsSplashScreen.cs`,
`EditorBuildSettings.bindings.cs`, `NamedBuildTarget.cs`. 52/52 literal API/enum
checks passed (see `evidence/ci_crosscheck.json` `csref.checks`), including numeric
serialization values used by `audit_tam04_config.py` (`AutoRotation=4`, `IL2CPP=1`,
`Release=1`, `Disabled=0`, `NET_4_6=3`, `ASTC=3`, `DeviceSDK=988`,
`iPhoneAndiPad=2`, `AutomaticallySignValueFalse=2`, `ARM64=1`,
`LightOnDark=1`, `XcodeBuildConfig.Release=1`).

## Changes

All new files (text only, no binaries/game assets), under
`taming/project/helpers/agent-19/`:

* `audit_tam04_config.py` — deterministic audit (categories `version`, `buildlist`,
  `metas`, `scenes`, `iossettings`; JSON evidence; `--strict` exit code).
* `apply_agent19_patch.py` — idempotent patch applier (ProjectVersion revision line;
  EditorBuildSettings guid/enabled drift repair; `--check`; refuses non-6000.0.85f1).
* `patches/ProjectSettings/ProjectVersion.txt` — canonical patched file (85 B).
* `crosscheck_ci.py` — CI `prepare_project.py` / `iOSBuild.cs` /
  `validate_taming_project.py` / `taming-ios.yml` / UnityCsReference cross-check.
* `README.md` — slice scope, files, usage, ownership boundaries.
* `evidence/baseline_audit.json` — audit of pristine prepared baseline.
* `evidence/after_agent19_patch_full_audit.json` — audit after agent-19 patch.
* `evidence/apply_result_positive.json` — before/after sha256 + byte counts.
* `evidence/ci_crosscheck.json` — cross-check output.
* `evidence/negative_tests.txt` — negative-test transcript (renamed from `.log` because `.gitignore` ignores `*.log`).
* `reports/helpers/tam04-agent-19.md` — this report.

Nothing outside `taming/project/helpers/agent-19/` and `reports/helpers/` was
modified.

## Verification

Environment: Windows, Python 3.12.10, git 2.56.1. Commands run from
`C:\dgps4-a19`; baseline `C:\taming\UnityProject` was left untouched, positive test
on copy `C:\taming\UnityProject-agent19`, negative tests on copy
`C:\taming\UnityProject-negative`.

1. Fresh preparation:
   ```
   python C:\taming\ci-repo\scripts\taming\prepare_project.py C:\taming\export-new\taming-unity-export.zip C:\taming\UnityProject
   ```
   Output: `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`;
   `prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False`.
2. Baseline audit:
   ```
   python repo\taming\project\helpers\agent-19\audit_tam04_config.py C:\taming\UnityProject --json-out repo\taming\project\helpers\agent-19\evidence\baseline_audit.json
   ```
   `version FAIL errors=1` (missing revision line), `buildlist PASS errors=0`,
   `metas PASS errors=0 warnings=1` (67 missing `.cs.meta`), `scenes FAIL errors=5`
   (MassageRoom), `iossettings FAIL errors=20` (17/37 checks pass). Total errors 26,
   warnings 1 — 6 version/buildlist errors are this slice's target; the rest belong
   to other owners.
3. Positive patch + idempotency on copy:
   ```
   python repo\taming\project\helpers\agent-19\apply_agent19_patch.py C:\taming\UnityProject-agent19 --check
   # changed=True (check=True), exit 1
   python repo\taming\project\helpers\agent-19\apply_agent19_patch.py C:\taming\UnityProject-agent19 --json-out C:\taming\apply_result.json
   # ProjectVersion.txt CHANGED 727158df9c30d6c5 -> 5ac6eeaa4a7e16dd; EditorBuildSettings.asset UNCHANGED 8cd31ec1dd8269dc; changed=True, exit 0
   python repo\taming\project\helpers\agent-19\apply_agent19_patch.py C:\taming\UnityProject-agent19 --check
   # ProjectVersion.txt UNCHANGED 5ac6eeaa4a7e16dd (already canonical); changed=False, exit 0
   python repo\taming\project\helpers\agent-19\audit_tam04_config.py C:\taming\UnityProject-agent19 --only version,buildlist --strict
   # version PASS errors=0; buildlist PASS errors=0; exit 0
   ```
   `C:\taming\UnityProject-agent19\ProjectSettings\ProjectVersion.txt` now 85 B,
   two lines, LF. `EditorBuildSettings.asset` byte-identical to baseline.
   Full post-patch audit saved to `evidence/after_agent19_patch_full_audit.json`:
   `version PASS`, `buildlist PASS`, `metas PASS` (warning 67 missing cs meta),
   `iossettings FAIL 20`, `scenes FAIL 5` (unchanged other-owner items).
4. Negative tests (`C:\taming\negative_tests.log` → `evidence/negative_tests.txt`):
   * NEG1 wrong Unity version (`2022.3.0f1`): audit `version FAIL errors=2`, exit 1;
     applier refuses with exit 2 (`refusing to patch another Unity version`).
   * NEG2 build-list drift (OpeningTitle guid changed, StartMenu `enabled: 0`):
     audit `buildlist FAIL errors=2` (guid mismatch + enabled=0), exit 1;
     `apply --check` exit 1; real apply repairs both; post-audit version+buildlist
     PASS exit 0.
   * NEG3 duplicate `.meta` GUID (`DuplicateProbe.unity.meta` copy): audit
     `metas FAIL errors=1` listing both assets, exit 1.
   * NEG4 unresolved GUID appended to `Assets/GameObject/DebugUIBitField.prefab`:
     audit `scenes FAIL errors=6` incl. `non-scene asset … references unresolved
     GUID deadbeef…`, exit 1. All mutations reverted on the negative copy.
5. CI cross-check:
   ```
   python repo\taming\project\helpers\agent-19\crosscheck_ci.py --project C:\taming\UnityProject --ci-repo C:\taming\ci-repo --export-zip C:\taming\export-new\taming-unity-export.zip --csref-dir C:\taming --json-out repo\taming\project\helpers\agent-19\evidence\ci_crosscheck.json
   ```
   Output: `ok=True errors=0 notes=4`; export 7194 files; zip_dlls 25→project 24;
   metas enabled 24/24; editor_script_match=True; counts
   `{'scripts_cs': 386, 'firstpass_cs': 9, 'editor_cs': 1, 'all_cs': 396, 'scenes': 9, 'missing_cs_meta': 67}`;
   iOSBuild calls 36/36; workflow checks 14/14 (default_run_id 52746669712);
   UnityCsReference API checks 52/52. Exit 0.
6. `git status` in `repo/` shows only `taming/project/helpers/agent-19/` and
   `reports/helpers/tam04-agent-19.md` added; no binaries, no original game files.

## Handoff / Next steps

* Owner agent-56 / integration: run
  `apply_agent19_patch.py <prepared project>` in the tam04 patch pipeline (or copy
  `patches/ProjectSettings/ProjectVersion.txt`) and gate with
  `audit_tam04_config.py <project> --only version,buildlist --strict`. On the new
  export this changes only `ProjectVersion.txt`; `EditorBuildSettings.asset` stays
  byte-identical, so no build-list overlay should be carried over from the old run.
* Agent-7: `taming/project/helpers/agent-19/` is on branch `agent-19/help-tam04`
  (consumed via `git fetch origin agent-19/help-tam04`). Reusable API:
  `audit_tam04_config.py --only version,buildlist --strict` (exit 1 on stale EBS
  GUID/order/enabled or missing revision), plus `crosscheck_ci.py` for CI contract.
* Agent-34: the 5 MassageRoom refs and 67 missing `.cs.meta` remain for your fix;
  after applying your `fix_meta_scene.py`, `audit_tam04_config.py --only scenes`
  should show 2682 m_Script with 0 unresolved (1501 docs after removing the 5
  orphan docs, 5 fewer m_Script references and m_Component entries) — re-run to
  confirm.
* Owner/agent-12: 20 `ProjectSettings.asset` serialized expectations still differ
  from `iOSBuild.cs` (listed in Summary item 7); after patching ProjectSettings.asset
  run `audit_tam04_config.py <project> --only iossettings --strict` to confirm 37/37.
* CI repo maintainers: update `taming-ios.yml` default `export_run_id` from
  `52746669712` to `52768422933`, and consider hardening
  `validate_taming_project.py` to check EBS guid == scene `.meta` guid and the
  `m_EditorVersionWithRevision` line (agent-19 audit already enforces both).
* No Unity editor import/build or iOS hardware run was done on a19; all evidence
  above is from deterministic static scripts against the new export and CI sources.
