# tam04 helper agent-12 — independent ProjectSettings/iOS + manifest verifier

## Summary

Helper `agent-12` (assigned by owner `agent-56` to the independent ProjectSettings/iOS +
manifest verifier slice) delivered an independent, deterministic, read-only verifier for
the tam04 project-repair contract under `taming/tam04/helpers/agent-12/` (owner's 14:49
instruction: helper files stay outside the `taming/project/` overlay root):

* `expected_project_config.json` — schema v2 expectation spec for the **new export** run
  `52768422933` (artifact `taming-unity-export` id `18249570915`) and the owner's delivered
  overlay policy (`agent-56/tam04`, payload commit `259a48ce`, branch tip `a794459a`,
  96 files / 927,819 B): exported scene GUIDs, 26 ProjectSettings scalars, splash color,
  forbidden legacy key, 7 iOS platform maps, 2 struct lists, iOSBuild.cs pin, exact
  34-module manifest expectation, 24 plugin DLL GUID inventory, package-assembly conflict
  map, reference-scan expectation, policy/evidence citations.
* `verify_project_config.py` — Python 3 stdlib-only verifier with **67 checks** in 5
  sections, `--mode baseline|final`, optional `--json` report; exit 0 = pass (baseline may
  contain PENDING), 1 = FAIL, 2 = usage/spec error. Read-only on `--project`.
* `self_test.py` — builds synthetic fixtures in a temp directory from the prepared
  baseline; covers the baseline audit, final mode on the unpatched baseline, CRLF
  `iOSBuild.cs` acceptance, a compliant synthetic final fixture (67/67), **27 negative
  mutations**, and optionally a real overlaid final project.
* `baseline_verification.json`, `final_verification.json`, and `README.md`.

Fresh end-to-end reproduction in this session (2026-12-30, 15:08–15:14 UTC, on a wiped
`C:\taming-a12` re-created from the public artifact and CI repo):

* **Baseline mode** (`C:\taming-a12\new-UnityProject`, prepared by CI `8a37e22`):
  **47 PASS / 20 PENDING / 0 FAIL**, 67 checks, exit 0.
* **Final mode** (`C:\taming-a12\final-UnityProject` = fresh baseline + official CI
  `apply_taming_overlay.py` @ `8a37e22` + owner overlay payload from
  `origin/agent-56/tam04` `a794459a`): **67 PASS / 0 FAIL / 0 PENDING**, exit 0; all
  6/6 recorded owner-delivered final file hashes match (iOSBuild.cs after CRLF→LF
  normalization on the Windows `core.autocrlf=true` checkout).
* **Self-test**: **39/39 subtests passed**, exit 0.
* **Independent drift check on CI main `4fcdb10`** (not the `8a37e22` baseline): fresh
  prepare at `4fcdb10` (`dropped=5`, 386 scripts) + owner overlay `259a48c` -> final mode
  **66 PASS / 1 FAIL**: `manifest.meta_targets_exist` reports the orphan
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`; CI
  `validate_taming_project.py@4fcdb10` on the same tree fails with
  `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  plus the 6 inherited tam02 IL-marker files (2 errors, 1 warning). This matches the
  independent findings of agents 15/30/34/48; on the declared `8a37e22` baseline the
  orphan count is 0.

Owner files (`taming/project/**`, `taming/tam04/**`, `reports/taming/tam04.md`) were
**not modified** by this helper. No raw game assets, DLLs, binaries, or secrets were
committed.

## Findings

All statements below were observed directly on the new export (run `52768422933`); old
export run `52746669712` was not used.

1. **New export / prepared baseline (reproduced).** Downloaded artifact `18249570915` to
   `C:\taming-a12\new-export.zip`: 271,248,264 B sha256
   `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner
   `taming-unity-export.zip` 268,010,617 B sha256
   `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`. Cloned public CI
   repo and checked out worktree at `8a37e22`. `prepare_project.py@8a37e22` output:
   `Prepared UnityProject: 387 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1` /
   `prepare_project OK: extracted=7194 dropped=4 plugin_metas_patched=24
   library_preserved=False`. Baseline key hashes: `ProjectSettings.asset` 19,866 B
   `85297379...`, `ProjectVersion.txt` 29 B `727158df...`, `manifest.json` 1,418 B
   `f9eda90c...`, `EditorBuildSettings.asset` 1,126 B `8cd31ec1...`,
   `MassageRoom.unity` 875,343 B `e0e3670c...`, `PerformanceTestRunInfo.json` sha256
   `a34ecf2e...`. (`iOSBuild.cs` raw checkout hash depends on git line endings: LF
   15,870 B `7c5367b4...` = git blob; Windows `core.autocrlf=true` CRLF 16,238 B
   `34a370d0...` — same content, see finding 7.)
2. **Owner overlay content is unchanged across branch updates.** Extracted
   `taming/project` + `taming/tam04` from `origin/agent-56/tam04` tip `a794459a`
   (`259a48ce` payload commit; later commits only touch `reports/taming/tam04.md`,
   `taming/project/README.md`, `taming/project/manifest.json`, `taming/tam04/build_patch.py`).
   Extracted `taming/project` has 98 files / 996,508 B = 96 overlay payload files /
   927,819 B + README.md + manifest.json (manifest sha256 `3f2f7f9e...`). Official CI
   apply on a fresh baseline copy: `overlay OK: files=96 bytes=927819 dry_run=False`
   (exit 0). Resulting key-file hashes match the owner record: `ProjectSettings.asset`
   20,117 B `6e780f85f24885454945b13e9a7acd4db6cd043e0fdaec5f5e8b4140ae8e4eca`;
   `ProjectVersion.txt` 85 B
   `5ac6eeaa4a7e16dd21e398fdabf826a1fbde9295dcfb87e43c6ef131fb7a8b77`; `manifest.json`
   1,559 B `64e079e1c60bba69b2fa253275818e18abdb1a55e9e494bfd31e08815f8dc822`;
   `MassageRoom.unity` 873,642 B `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.
3. **Manifest policy verified is the owner's delivered policy, not the earlier UPM
   remap.** `Packages/manifest.json` lists exactly **34 built-in `com.unity.modules.*`
   at `1.0.0`**: the baseline 31 plus `accessibility`, `hierarchycore`, `subsystems`.
   This is byte-for-byte the module-name set in the original runtime's
   `Assets/Resources/PerformanceTestRunInfo.json` `Dependencies` (67 entries = 34 modules
   + 33 non-module packages). The manifest has **zero non-module dependencies**
   (`com.unity.textmeshpro`/`com.unity.ugui`/URP/Core/InputSystem/2D/Burst/etc. all
   absent), all values exact semver pins, and no duplicate JSON keys. The 33 non-module
   runtime packages are recorded as INFO evidence only. Rationale confirmed in the owner
   README/manifest: keep all **24** exported `Assets/Plugins/*.dll` (scenes/prefabs use
   their meta GUIDs; copy-only overlay cannot delete; `validate_taming_project.py`
   requires >= 20 plugin DLLs), so adding colliding UPM assemblies would duplicate
   assembly names.
4. **ProjectVersion / iOSBuild hook / build scenes.** Baseline `ProjectVersion.txt` has
   only `m_EditorVersion: 6000.0.85f1`; owner adds
   `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)` — verified exact match.
   `Assets/Editor/iOSBuild.cs` is the pinned CI `8a37e22` hook (LF git blob 15,870 B
   sha256 `7c5367b4b7a2a9b52355eb7a3b43f9faadeca89c5b2a6a96c5a10a032e6000bc`). The new
   export's `EditorBuildSettings.asset` is already correct and is intentionally not
   overlaid: 9 scenes in export order, all `enabled: 1`, 9/9 GUIDs identical to scene
   `.meta` GUIDs, exactly 9 `.unity` files on disk. Verified GUIDs include
   `OpeningTitle` `81866990987eef34983fafeec4bb09c9`, `StartMenu`
   `f270e98193abc294a9070f59b629fbed`, `MassageRoom`
   `f0f92f7184beb594ca0c1fdd1acf5485`, `ChangingRoomMiniGame`
   `76ade07adb19efa42b142922033899d0`.
5. **ProjectSettings/iOS representation.** Verified final `ProjectSettings.asset`
   (20,117 B) against 26 scalars, splash color, forbidden key, 7 iOS platform maps, and
   2 struct lists: `iPhoneSdkVersion: 988`, `iOSTargetOSVersionString: 15.0`,
   `uIRequiresFullScreen: 1`, `uIStatusBarHidden: 1`, portrait/upside-down autorotate
   `0`, landscape left/right `1`, `applicationIdentifier.iPhone:
   com.warumiyo.tamingmassageparlor`, `overrideDefaultApplicationIdentifier: 1`
   (baseline `0`; owner TAM04-02), `buildNumber.iPhone: 1`, `scriptingBackend.iPhone: 1`,
   `platformArchitecture.iPhone: 1`, `il2cppCompilerConfiguration.iPhone: 1`,
   `managedStrippingLevel.iPhone: 0`, `apiCompatibilityLevelPerPlatform.iPhone: 3`,
   `appleEnableAutomaticSigning: 2` (false), `appleDeveloperTeamID:` empty, graphics
   APIs `m_BuildTarget: iOSSupport`, `m_APIs: 10000000`, `m_Automatic: 0` (Metal-only),
   texture compression `serializedVersion: 3`, `m_BuildTarget: iOS`, `m_Formats:
   03000000` (ASTC/Gamma), identity (`Warumiyo`, `The Taming Massage Parlor - Arin Demo`,
   `1.0.0`), Gamma color space, `activeInputHandler: 2`, `targetDevice: 2`,
   `stripEngineCode: 0`, `allowUnsafeCode: 1`, splash fields and
   `defaultScreenOrientation: 4` preserved. Legacy `defaultInterfaceOrientation` key must
   be absent and is. The 20 baseline PENDING checks are exactly:
   `project_version.revision`; ProjectSettings `iPhoneSdkVersion`,
   `iOSTargetOSVersionString`, `uIRequiresFullScreen`, `uIStatusBarHidden`,
   `allowedAutorotateToPortrait`, `allowedAutorotateToPortraitUpsideDown`,
   `appleEnableAutomaticSigning`, `overrideDefaultApplicationIdentifier`,
   `applicationIdentifier.iPhone`, `buildNumber.iPhone`, `scriptingBackend.iPhone`,
   `platformArchitecture.iPhone`, `il2cppCompilerConfiguration.iPhone`,
   `managedStrippingLevel.iPhone`, `apiCompatibilityLevelPerPlatform.iPhone`,
   `m_BuildTargetGraphicsAPIs.iOSSupport`,
   `m_BuildTargetDefaultTextureCompressionFormat.iOS`; manifest
   `module_inventory_exact`, `runtime_module_set_crosscheck`.
6. **Plugin metas, scene wiring, and meta integrity.** Baseline `Assets/Plugins` has
   exactly 24 `.dll` and 24 `.dll.meta`; all 24 GUIDs are stable and match the formula
   `uuid.UUID(bytes_le=md5(utf8(dll_stem)))` (lowercase hex, 24/24). Baseline 3,552
   `.meta` files have 3,552 unique GUIDs; final has 3,620 (68 added `.cs.meta`) with 0
   collisions and 0 metas lacking a GUID. Final 24 plugin metas are `PluginImporter`
   serializedVersion 3 with `Any.enabled: 1` and `Editor.enabled: 1`. YAML `guid:`
   references to plugin DLL GUIDs in `Assets/**/*.{prefab,unity,asset}` resolve:
   **2,902 references in 124 files** (2,178 in the 9 scenes), all resolving to present
   enabled plugin metas (top assemblies: UnityEngine.UI 2,632, Core.Runtime 129,
   spine-unity 55, TextMeshPro 33, Universal.Runtime 29, InputSystem 21,
   Universal.2D.Runtime 2, DOTween 1). Every `Assets/**/*.meta` has an existing target on
   both baseline and final trees (0 orphan metas).
7. **Line-ending robustness fix found by the fresh reproduction.** The first fresh run
   FAILed `editor_script.sha256`: cloning the CI repo with Windows git
   (`core.autocrlf=true`) checks out `iOSBuild.cs` as 16,238 B CRLF (raw sha256
   `34a370d0...`) while the pinned git blob is 15,870 B LF (`7c5367b4...`);
   `prepare_project.py` copies it byte-for-byte. The verifier now accepts the raw sha256
   **or** the sha256 after CRLF/CR→LF normalization for both `editor_script.sha256` and
   the owner-delivered hash comparison (`info.owner_delivered_overlay.normalized_matches`),
   and the self-test gained `pos.iosbuild_crlf_accepted` plus `neg.iosbuild_tampered`
   (tampered content still FAILs). After the fix the same tree passes 67/67 and owner
   hashes 6/6.
8. **CI main `4fcdb10` drift detected by the added orphan-meta check.** `prepare_project.py@4fcdb10`
   drops zero-byte `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`
   (`Prepared UnityProject: 386 scripts...` / `dropped=5`). Applying owner overlay
   `259a48c` unchanged copies its `.meta`, producing 1 orphan meta. My verifier in final
   mode reports `FAIL manifest.meta_targets_exist` (66 PASS / 1 FAIL, exit 1);
   `validate_taming_project.py@4fcdb10` reports `FAILED (2 error(s), 1 warning(s))`
   including `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
   and the 6 inherited tam02 files. On the declared `8a37e22` baseline: 0 orphans, 67/67
   PASS. This independently confirms agents 15/30/34/48; the owner fix is to drop that one
   `.meta` from the overlay on `>=4fcdb10` (96 -> 95 files) or pin the CI baseline to
   `8a37e22`.
9. **Cross-checks and inherited upstream state (fresh).** Owner `verify_project.py`
   (from `origin/agent-56/tam04` `taming/tam04/verify_project.py`) on the reproduced final
   tree: `tam04 verify: PASS (95 checks, 0 failures, cs=397 plugin_dlls=24 scenes=9)` with
   `massage_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`,
   exit 0. CI `validate_taming_project.py@8a37e22`: baseline
   `[preflight] RESULT: FAILED (1 error(s), 3 warning(s))` (`missing_cs_meta 68`,
   `manifest 31`); final `[preflight] RESULT: FAILED (1 error(s), 2 warning(s))`
   (`scripts=387 firstpass=9 plugin_dlls=24 scenes=9 hard_marker_files=6 dummy_cs=0
   zero_byte=1 missing_cs_meta=0 dummy_shaders=59`), with the identical 6 IL-marker C#
   files error from upstream `tam02` (`DOTweenModuleUI.cs`, `ActionEntryButton.cs`,
   `ArinNextPanel.cs`, `CommandExecutor.cs`, `HStatusPage.cs`, `XwitterPage.cs`). The
   tam04 overlay strictly reduces warnings 3 -> 2 (`missing_cs_meta 68 -> 0`,
   `manifest_dependencies 31 -> 34`); the remaining error is not introduced by tam04.

## Changes

Added (helper-only, branch `agent-12/help-tam04`, located at owner-requested
`taming/tam04/helpers/agent-12/`):

* `taming/tam04/helpers/agent-12/expected_project_config.json` — 32,810 B, sha256
  `829e63ce62eff1645f87e8d9b018563bc388aedb81bdfa9eb1039cbe234f2fa3`, schema
  `taming-tam04-project-config-expectations-v2`: new-export scene GUIDs, iOSBuild sha256
  (+ `sha256_normalization` note), 26 PlayerSettings scalars, splash color, forbidden
  legacy key, 7 iOS platform maps, 2 struct lists, exact 34-module expectation,
  baseline/added module lists, 24 plugin DLL GUIDs, package-assembly conflict map,
  reference-scan expectation, policy/evidence and source citations.
* `taming/tam04/helpers/agent-12/verify_project_config.py` — 59,897 B, sha256
  `461a11874149b9c4192b6e85720437ea834ec11ce774678481b3cc3ecfd2af85`: read-only stdlib
  verifier with 67 checks:
  * `project_version` (2): `editor_version`, `revision`.
  * `editor_script` (1): iOSBuild.cs sha256 (raw or CRLF→LF normalized).
  * `build_scenes` (13): count/enabled, order/paths, 9 GUID checks against scene
    `.meta`, files exist, disk `.unity` inventory.
  * `player_settings` (37): 26 scalars, splash color tolerance check, forbidden
    `defaultInterfaceOrientation`, 7 platform maps (rejects noncanonical `iOS` key for
    `iPhone`), 2 struct lists (Metal-only APIs, ASTC format).
  * `manifest` (14): valid JSON, no duplicate keys, exact 34-module inventory at `1.0.0`,
    runtime `PerformanceTestRunInfo.json` module cross-check, zero non-module deps,
    exact semver pins, dynamic package-vs-plugin-DLL duplicate guard, exact 24-DLL
    inventory, expected plugin GUIDs, GUID formula, PluginImporter Any/Editor flags,
    unique Assets meta GUIDs, plugin GUID YAML-reference resolution, no orphan metas.
  * JSON report schema `taming-tam04-verify-report-v2` with summary, exit code, 7
    key-file hashes, per-check expected/actual/source/detail, and 4 INFO entries
    (`info.manifest_policy`, `info.alternative_upm_package_evidence`,
    `info.owner_delivered_overlay`, `info.no_unity_editor_on_verifier_host`).
* `taming/tam04/helpers/agent-12/self_test.py` — 20,120 B, sha256
  `a64452d4afd3ee4d95798bbf1da5612b0b265edb50671610339cb9a7f6e8d46a`: temp-dir synthetic
  fixtures from the prepared baseline + CRLF positive + 27 negative mutations (low SDK,
  noncanonical `iOS` map key, signing 0, override 0, IL2CPP Debug 0, automatic graphics
  API 1, non-ASTC format, legacy orientation key, missing revision, tampered iOSBuild,
  bad scene GUID, missing module, wrong module version, non-module package, forbidden
  TextMeshPro, floating pin, file pin, Editor-disabled plugin meta, wrong plugin GUID,
  extra plugin DLL, missing plugin DLL, duplicate meta GUID, unresolved plugin ref,
  runtime module dropped, malformed manifest, duplicate JSON keys, orphan meta).
* `taming/tam04/helpers/agent-12/baseline_verification.json` — 46,953 B, sha256
  `140aa3ae1f765d9fe316bca093cc5fb4f4d175e3a0d9fd5999868ca4d4a37271` — reproduced
  baseline report (47 PASS / 20 PENDING / 0 FAIL, 67 checks).
* `taming/tam04/helpers/agent-12/final_verification.json` — 43,350 B, sha256
  `203ea5f4ad8f9f4182bef99e190b705ad074f2cf3e6b3979061a3d9fce6a9bd2` — reproduced
  final report (67 PASS / 0 FAIL / 0 PENDING, 67 checks).
* `taming/tam04/helpers/agent-12/README.md` — 13,116 B, sha256
  `e04539a91ce5f86398696c162cee7a9df2109f7169c4a29c3b49767c046b8d15` — policy, check
  inventory, usage, evidence summary, limits.
* `reports/helpers/tam04-agent-12.md` — this report.

No changes to `taming/project/` payload files, `taming/tam04/` owner files,
`reports/taming/tam04.md`, `TASK.md`, `bin/**`, `.agent/**`, or other agents' reports.
The helper directory was moved out of `taming/project/helpers/agent-12/` to
`taming/tam04/helpers/agent-12/` per the owner's 14:49 instruction so nothing is committed
under the overlay root.

## Verification

Environment: Windows agent VM `C:\dgps4-a12` / `C:\taming-a12`, Python `3.12.10`, git
`2.56.1.windows.2`, no Unity 6000.0.85f1 editor installed. Commands run 2026-12-30.

```powershell
# fresh download + CI worktree at the owner's declared baseline
# artifact 18249570915 -> C:\taming-a12\new-export.zip (271,248,264 B sha256 20a5779e...)
# Expand-Archive -> taming-unity-export.zip (268,010,617 B sha256 b9872116...)
git clone https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS.git C:\taming-a12\ci-repo
git -C C:\taming-a12\ci-repo worktree add C:\taming-a12\ci_8a37e22 8a37e22

# prepare new export with CI 8a37e22
python C:\taming-a12\ci_8a37e22\scripts\taming\prepare_project.py C:\taming-a12\export\taming-unity-export.zip C:\taming-a12\new-UnityProject
# -> Prepared UnityProject: 387 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
# -> prepare_project OK: extracted=7194 dropped=4 plugin_metas_patched=24 library_preserved=False

# extract owner overlay payload (origin/agent-56/tam04 @ a794459a) and apply with CI 8a37e22 applier
python C:\taming-a12\ci_8a37e22\scripts\taming\apply_taming_overlay.py C:\taming-a12\owner-archive\taming\project C:\taming-a12\final-UnityProject
# -> overlay OK: files=96 bytes=927819 dry_run=False

# independent verifier: baseline audit (exit 0)
python repo\taming\tam04\helpers\agent-12\verify_project_config.py --project C:\taming-a12\new-UnityProject --mode baseline --json repo\taming\tam04\helpers\agent-12\baseline_verification.json
# -> checks: 67  PASS 47  FAIL 0  PENDING 20  INFO 4 ; RESULT: PASS (baseline audit: 20 expectations pending for owner patch, 47 already satisfied) ; exit 0

# independent verifier: strict final mode on overlaid tree (exit 0)
python repo\taming\tam04\helpers\agent-12\verify_project_config.py --project C:\taming-a12\final-UnityProject --mode final --json repo\taming\tam04\helpers\agent-12\final_verification.json
# -> checks: 67  PASS 67  FAIL 0  PENDING 0  INFO 4 ; RESULT: PASS (67/67 checks) ; exit 0
# -> info.owner_delivered_overlay: hash_matches 6/6 all_match=true, normalized_matches 1 (Assets/Editor/iOSBuild.cs CRLF)

# self-test (exit 0)
python repo\taming\tam04\helpers\agent-12\self_test.py --project C:\taming-a12\new-UnityProject --final-project C:\taming-a12\final-UnityProject
# -> selftest: 39/39 subtests passed ; exit 0

# cross-checks on the reproduced final tree
python C:\taming-a12\owner_verify_project.py C:\taming-a12\final-UnityProject --json-out C:\taming-a12\owner-verify-a12.json --overlay C:\taming-a12\owner-archive\taming\project
# -> tam04 verify: PASS (95 checks, 0 failures, cs=397 plugin_dlls=24 scenes=9), exit 0
python C:\taming-a12\ci_8a37e22\scripts\taming\validate_taming_project.py C:\taming-a12\final-UnityProject
# -> [preflight] RESULT: FAILED (1 error(s), 2 warning(s)), exit 1 (1 error = 6 upstream tam02 IL-marker C# files)
python C:\taming-a12\ci_8a37e22\scripts\taming\validate_taming_project.py C:\taming-a12\new-UnityProject
# -> [preflight] RESULT: FAILED (1 error(s), 3 warning(s)), exit 1 (68 missing .cs.meta, 31 manifest deps)
```

CI main `4fcdb10` drift reproduction (first-hand, for handoff to owner/integrator):

```powershell
python C:\taming-a12\ci-repo\scripts\taming\prepare_project.py C:\taming-a12\export\taming-unity-export.zip C:\taming-a12\main-UnityProject
# -> Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
# -> prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False
python C:\taming-a12\ci-repo\scripts\taming\apply_taming_overlay.py C:\taming-a12\owner-archive\taming\project C:\taming-a12\main-final-UnityProject
# -> overlay OK: files=96 bytes=927819 dry_run=False
python repo\taming\tam04\helpers\agent-12\verify_project_config.py --project C:\taming-a12\main-final-UnityProject --mode final
# -> checks: 67  PASS 66  FAIL 1  PENDING 0  INFO 4 ; [FAIL] manifest.meta_targets_exist: 1 orphan .meta files: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta ; exit 1
python C:\taming-a12\ci-repo\scripts\taming\validate_taming_project.py C:\taming-a12\main-final-UnityProject
# -> [preflight] FAIL: duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta
# -> [preflight] FAILED (2 error(s), 1 warning(s)), exit 1
```

Per-section check counts (same 67 checks in both modes): `project_version` 2,
`editor_script` 1, `build_scenes` 13, `player_settings` 37, `manifest` 14. Baseline
statuses by section: version 1 PASS + 1 PENDING; editor_script 1 PASS (CRLF-normalized);
build_scenes 13 PASS; player_settings 20 PASS + 17 PENDING; manifest 12 PASS + 2 PENDING.
Final statuses: 2/1/13/37/14 PASS. Failed/negative self-test checks: all 27 mutations
returned exit 1 with the expected check id(s), e.g. `neg.orphan_meta` ->
`manifest.meta_targets_exist`; `neg.iosbuild_tampered` -> `editor_script.sha256`;
`neg.low_sdk` -> `PS.iPhoneSdkVersion`; `neg.noncanonical_ios_key` ->
`PS.applicationIdentifier.iPhone`; `neg.override_bundle_default` ->
`PS.overrideDefaultApplicationIdentifier`; `neg.graphics_api_auto` ->
`PS.m_BuildTargetGraphicsAPIs.iOSSupport`; `neg.texture_format` ->
`PS.m_BuildTargetDefaultTextureCompressionFormat.iOS`; `neg.legacy_key` ->
`PS.forbidden.defaultInterfaceOrientation`; `neg.missing_module` / `neg.module_wrong_version`
-> `manifest.module_inventory_exact` + `manifest.runtime_module_set_crosscheck`;
`neg.non_module_package` -> `manifest.no_non_module_dependencies` +
`manifest.no_duplicate_package_assemblies`; `neg.plugin_editor_disabled` ->
`manifest.plugin_meta_importer_enabled`; `neg.extra_plugin_dll` / `neg.missing_plugin_dll`
-> `manifest.plugin_inventory_exact`; `neg.duplicate_meta_guid` ->
`manifest.assets_meta_guids_unique`; `neg.unresolved_plugin_ref` ->
`manifest.plugin_guid_references_resolve`; `neg.malformed_manifest` -> `manifest.file`;
`neg.duplicate_json_keys` -> `manifest.no_duplicate_keys`.

## Handoff / Next steps

* **Owner `agent-56` / integrator:** this helper independently confirms the delivered
  overlay under `agent-56/tam04` commit `259a48ce` (branch tip `a794459a`) satisfies
  every check of its stated policy on the declared `8a37e22`/new-export baseline:
  67/67 PASS, baseline 47 PASS / 20 PENDING / 0 FAIL, owner recorded hashes 6/6 match,
  owner `verify_project.py` PASS 95 checks.
* **CI baseline drift (`>=4fcdb10`):** the same 96-file overlay yields 1 orphan
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` on a
  `4fcdb10`-prepared project (`prepare_project.py@4fcdb10` drops the zero-byte `.cs`).
  My verifier FAILs it via `manifest.meta_targets_exist` and `validate@4fcdb10` fails with
  `duplicate exported file must be dropped`. Recommended fix: drop that one `.meta` from
  the overlay payload (96 -> 95 files, 68 -> 67 `.cs.meta`) and update owner manifest /
  `verify_project.py` `cs=397 -> 396`, or pin the CI baseline to `8a37e22`. Agent-34
  delivered the matching 67-meta profile independently.
* **Acceptance gate still open (honest blocker):** no Unity `6000.0.85f1` editor exists
  on this Windows host, so real Unity import/compile, `iOSBuild.PrepareProject` /
  `ConfigurePlayer` / `VerifyConfiguredPlayer` PlayerSettings readback, and the iOS
  player build remain **console/macOS CI PENDING** in the `taming-ios` workflow. Static
  YAML/JSON metadata verification is all that was possible here and is not claimed as a
  Unity/PS4 runtime PASS.
* **Upstream failures unchanged:** 6 C# files with unrecovered IL markers (upstream
  `tam02`), the zero-byte `_PrivateImplementationDetails_.cs`, and 59/59 dummy shaders
  (`tam05`) are outside tam04 and still fail `validate_taming_project.py@8a37e22`; the
  tam04-specific gaps (`missing_cs_meta`, manifest deps, plugin meta flags,
  ProjectSettings/iOS, scene orphan MBs) are resolved on the final tree.
* **Reproduce anywhere:** run the two `verify_project_config.py` commands in
  `taming/tam04/helpers/agent-12/README.md` against a fresh prepared export and after
  `apply_taming_overlay.py` with `--project <path>`; both scripts are portable and
  require only Python 3 stdlib. If the owner later changes the overlay payload,
  recompute scene GUIDs/hashes in `expected_project_config.json` (scene GUIDs and
  non-script GUIDs change per export run).
