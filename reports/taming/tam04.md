# tam04 — Taming: fix Unity project settings, plugin metas, packages and scene wiring

## Summary

Owner `agent-56` delivered the text-only repair overlay for **The Taming Massage
Parlor - Arin Demo** (Unity `6000.0.85f1`, changeset `ee7790f1426a`) on branch
`agent-56/tam04` (commits `259a48c`, `37fc936`; base `origin/main` `b4cdd43`):

* `taming/project/` — copy-only CI overlay root (`Assets/`, `Packages/`,
  `ProjectSettings/`, plus `README.md` and `manifest.json`): **96 files,
  927,819 bytes = 28 replacements + 68 additions**, no deletions, no binaries.
* `taming/tam04/build_patch.py` — deterministic overlay builder with baseline
  sha256 guards; regenerates `taming/project/` from a prepared export.
* `taming/tam04/verify_project.py` — independent static verifier (95 checks).
* `taming/project/manifest.json` (52,881 B, sha256
  `3f2f7f9e0eea67b5f9ddee9295ea2f20599c7bc375d4b9fa34f5a14b3847b0be`) — every
  overlay file with path/action/bytes/sha256/reason/issue IDs and all 27 issue
  mappings `TAM04-01`..`TAM04-27`.
* `taming/project/README.md` — baseline, apply/verify commands, issue table,
  package/plugin policy, scene repair evidence and verification status.

**Basis:** the prepared **new real export** run `52768422933`, artifact
`taming-unity-export` id `18249570915` (outer `taming-unity-export.zip`
271,248,264 B sha256
`20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner
`taming-unity-export.zip` 268,010,617 B sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`), prepared
with `scripts/taming/prepare_project.py` (`extracted=7194 dropped=4
plugin_metas_patched=24 library_preserved=False`). The old run `52746669712`
export is superseded and not used.

**Result on a fresh prepared copy (Windows agent VM, no Unity editor):**

* `apply_taming_overlay.py`: `overlay OK: files=96 bytes=927819 dry_run=False`
  (`add=68 replace=28`), second apply is idempotent with identical file hashes and
  full project-tree digest (7,259 files / 406,099,791 B, sha256
  `9849d5c47d667e030504677fd6533e91adca0706f998a199f0227dba0655c58c`).
* `verify_project.py`: `tam04 verify: PASS (95 checks, 0 failures, cs=397
  plugin_dlls=24 scenes=9)`, `missing_cs_meta=0 manifest_deps=34 meta_files=3620
  massage_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.
* `validate_taming_project.py`: `missing_cs_meta 68 -> 0`,
  `manifest_dependencies 31 -> 34`, warnings `3 -> 2`, identical 1 error
  inherited from upstream tam02 (6 IL-marker C# files); summary
  `[preflight] RESULT: FAILED (1 error(s), 2 warning(s))` — no tam04-caused
  failure.
* Helper agent-19's independent audit (`audit_tam04_config.py --strict`) on the
  overlaid copy: **version PASS, buildlist PASS, metas PASS, scenes PASS,
  iossettings PASS; 5 categories, 0 errors, 0 warnings, exit 0.**

**Not verified (honest blocker):** no Unity `6000.0.85f1` editor is installed on
this Windows agent, so real Unity import/compile, `iOSBuild.PrepareProject`,
`PlayerSettings` readback and iOS player build remain **console/CI PENDING** on
the macOS runner. No Unity PASS is claimed.

## Findings

1. **Baseline files (prepared new export, run 52768422933).**
   `ProjectSettings/ProjectSettings.asset` 19,866 B sha256
   `852973792a943c8438ad7b7939518031926ff435fad0b83bbc0f7f4f0506ce4e`;
   `Assets/Scenes/MassageRoom.unity` 875,343 B sha256
   `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`
   (1,506 YAML docs); 397 `.cs` (387 `Assembly-CSharp`, 9
   `Assembly-CSharp-firstpass`, 1 `Assembly-CSharp-Editor`), 329 existing
   `.cs.meta` (68 missing), 24 plugin DLLs, 9 scenes, 31 manifest module deps.
   Raw export had 398 `.cs` / 69 missing `.cs.meta`; `prepare_project.py`
   drops 4 files (`AssemblyInfo.cs` in both assemblies,
   `UnityEngine.UnityConsentModule.dll` + `.meta`; the AssemblyInfo `.meta`
   files were never exported).
2. **ProjectSettings gaps (all serialization names/values cross-checked against
   UnityCsReference 6000.0 and an actual 6000.0.85f1 sample project by
   agent-12).** Portrait autorotate flags were `1` (landscape-left/right were
   already `1`, `defaultScreenOrientation: 4`); empty `applicationIdentifier`,
   `buildNumber`, `scriptingBackend`, `platformArchitecture`,
   `il2cppCompilerConfiguration`, `managedStrippingLevel`,
   `apiCompatibilityLevelPerPlatform`; `iPhoneSdkVersion: 0`;
   `iOSTargetOSVersionString` empty; `uIRequiresFullScreen: 0`;
   `uIStatusBarHidden: 0`; `appleEnableAutomaticSigning: 0`;
   `m_BuildTargetGraphicsAPIs: []`; `m_BuildTargetDefaultTextureCompressionFormat: []`.
   Already-correct fields were left untouched: `companyName Warumiyo`,
   `productName The Taming Massage Parlor - Arin Demo`, `bundleVersion 1.0.0`,
   `m_ActiveColorSpace 0` (Gamma), `activeInputHandler 2`, `targetDevice 2`,
   `stripEngineCode 0`, `allowUnsafeCode 1`, splash fields (`m_SplashScreenLogoStyle: 1`
   = LightOnDark), top-level `apiCompatibilityLevel: 3`.
3. **ProjectVersion.txt** contained only `m_EditorVersion: 6000.0.85f1`; line 2
   `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)` was missing
   (revision matches CI workflow env and the task brief).
4. **Packages/manifest.json** listed 31 `com.unity.modules.*` only. The
   original runtime's `Assets/Resources/PerformanceTestRunInfo.json`
   `Dependencies` lists 67 packages: 34 built-in modules + 33 non-module
   packages (URP/Core/ShaderGraph 17.0.4, universal-config 17.0.3, ugui 2.0.0,
   inputsystem 1.20.0, 2d.*, burst 1.8.30, collections 2.7.1, mathematics 1.3.2,
   spine-csharp 4.2.37, spine-unity 4.2.118, ...). Exact module diff: missing
   `com.unity.modules.accessibility`, `com.unity.modules.hierarchycore`,
   `com.unity.modules.subsystems` (all `1.0.0`); adding them makes the 34
   manifest modules byte-for-byte the original module name set.
5. **Plugin/package policy (TAM04-18, TAM04-26).** `Assets/Plugins/` ships 24
   managed DLLs (DOTween, Spine, TextMeshPro, UI, InputSystem, URP/Core/2D,
   Burst/Collections/Mathematics, `__Generated`, ...) whose `.dll.meta` GUIDs
   are referenced by `m_Script` entries in the scenes (7 DLL metas resolve 2,178
   scene `m_Script` refs; 2,687 total across 9 scenes). `validate_taming_project.py`
   hard-requires `len(plugin_dlls) >= 20` (line 149), rejects Editor-disabled
   plugin metas, and the overlay contract is copy-only (no deletion). Adding
   the colliding UPM packages (ugui/TMP/InputSystem/URP/Core/ShaderGraph/2D/...)
   would put a second assembly with the same name beside each DLL; deleting/remapping
   19-21 "stub" DLLs (agent-48 proposal) is therefore infeasible within tam04's
   overlay and validator contract. Decision: keep all 24 DLLs (Editor enabled),
   manifest = built-in module set only, DOTween/Spine documented as
   asset/plugin-provided; remaining 33 package pins recorded as evidence for a
   later slice if DLLs are ever replaced by package sources.
6. **Plugin `.dll.meta`** were exported with `Editor: enabled: 0`; each has 3
   entries (`Any`, `Editor`, `Standalone`). Overlay pins all 24 metas to
   `Any: enabled: 1`, `Editor: enabled: 1`, and every GUID equals
   `.NET Guid(md5(assemblyName))` (24/24 verified).
7. **Scene wiring.** All 9 scenes audited: 0 unresolved GUIDs outside
   pre-patch `MassageRoom.unity`; 0 `m_Script: {fileID: 0}` outside it; 0
   dangling local `fileID` references. `MassageRoom.unity` had exactly 5 orphan
   zero-field `MonoBehaviour` docs (class 114): comp `1108` (GameObject `71`,
   unresolved script GUID `dbbf95a7d8276e45c738f588a71798c2` =
   `MassageDebugTool`), comp `1388` (GameObject `308`, GUID
   `b59dea4edaf6998877c99268e575505e` = `LanguageDebugSwitcher`), and comps
   `1209`/`1333`/`1412` (GameObjects `157`/`268`/`330`, `m_Script: {fileID: 0}`,
   named `Text_Rage*`). The two script names exist in no exported source file
   and in no exported assembly type table (1,040 TypeDefs); each orphan had only
   the 9 base serialized fields. They were pruned (docs + their 5 `m_Component`
   entries only; GameObjects and sibling components `1106/1107/1109/1110`,
   `375`, `504/1028`, `580/1031`, `626/1033` preserved); scene 1,506 -> 1,501
   docs, 875,343 -> 873,642 B, sha256
   `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`,
   LF-only. No stub scripts were invented.
8. **Missing `.cs.meta`** (68): 65 `Assembly-CSharp`, 2 firstpass, 1 Editor
   (`iOSBuild.cs`). Deterministic `MonoImporter` metas (`fileFormatVersion: 2`,
   `timeCreated: 1798640797` matching all 329 existing metas) generated with
   GUID = `.NET Guid(md5(assembly + namespace + firstType))`; formula verified
   against 329/329 existing `.cs.meta` with 0 mismatches; zero-byte
   `_PrivateImplementationDetails_.cs` uses its file stem; 68 new GUIDs unique
   and collision-free against 3,552 pre-existing meta GUIDs (3,620 metas total,
   3,620 distinct GUIDs, no scene/prefab references to the new GUIDs).
9. **EditorBuildSettings.asset** was already correct in the new export: 9
   scenes, exact order, all enabled, 9/9 GUIDs equal to the scene `.meta` GUIDs,
   no unlisted `.unity` file. Because every export run re-randomizes 3,191
   non-script GUIDs (including scene GUIDs), this file is deliberately **not**
   overlaid; overlay is valid only for run `52768422933`.
10. **Upstream recovery state (TAM04-27, out of tam04 scope):** 6 C# files with
   18 `/*Error: End of method reached without returning.*/;` markers
   (`DOTweenModuleUI.cs`, `ActionEntryButton.cs`, `ArinNextPanel.cs`,
   `CommandExecutor.cs`, `HStatusPage.cs`, `XwitterPage.cs`) = tam02;
   `_PrivateImplementationDetails_.cs` zero-byte; 59/59 shader files are
   AssetRipper DummyShaderTextExporter stubs = tam05.

## Changes

Committed on `agent-56/tam04` (`259a48c`, `37fc936`; pushed to origin):

* `taming/project/ProjectSettings/ProjectSettings.asset` (replace, 20,117 B,
  sha256 `6e780f85f24885454945b13e9a7acd4db6cd043e0fdaec5f5e8b4140ae8e4eca`):
  - `allowedAutorotateToPortrait: 0`, `allowedAutorotateToPortraitUpsideDown: 0`
    (landscape left/right stay `1`; `defaultScreenOrientation: 4`).
  - `applicationIdentifier: {iPhone: com.warumiyo.tamingmassageparlor}`,
    `overrideDefaultApplicationIdentifier: 1`, `buildNumber: {iPhone: 1}`.
  - `iPhoneSdkVersion: 988`; `iOSTargetOSVersionString: 15.0`;
    `uIRequiresFullScreen: 1`; `uIStatusBarHidden: 1`;
    `appleEnableAutomaticSigning: 2` (False).
  - `scriptingBackend: {iPhone: 1}` (IL2CPP), `platformArchitecture: {iPhone: 1}`
    (ARM64), `il2cppCompilerConfiguration: {iPhone: 1}` (Release),
    `managedStrippingLevel: {iPhone: 0}`, `apiCompatibilityLevelPerPlatform:
    {iPhone: 3}`.
  - `m_BuildTargetGraphicsAPIs`: `m_BuildTarget: iOSSupport`, `m_APIs: 10000000`
    (Metal), `m_Automatic: 0`; `m_BuildTargetDefaultTextureCompressionFormat`:
    `serializedVersion: 3`, `m_BuildTarget: iOS`, `m_Formats: 03000000` (ASTC).
* `taming/project/ProjectSettings/ProjectVersion.txt` (replace, 85 B, sha256
  `5ac6eeaa4a7e16dd21e398fdabf826a1fbde9295dcfb87e43c6ef131fb7a8b77`): adds
  `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)`.
* `taming/project/Packages/manifest.json` (replace, 1,559 B, sha256
  `64e079e1c60bba69b2fa253275818e18abdb1a55e9e494bfd31e08815f8dc822`):
  31 -> 34 built-in module dependencies, canonical sorted JSON, no colliding
  UPM packages.
* `taming/project/Assets/Plugins/*.dll.meta` (24 replacements): `Any`/`Editor`
  enabled, `Standalone` kept, GUIDs verified.
* `taming/project/Assets/**/*.cs.meta` (68 additions): deterministic
  `MonoImporter` metas.
* `taming/project/Assets/Scenes/MassageRoom.unity` (replace, 873,642 B, sha256
  `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`): 5 orphan
  docs + 5 `m_Component` entries removed, 1,501 docs, no dangling refs.
* `taming/project/manifest.json` + `taming/project/README.md` (issue map and
  provenance).
* `taming/tam04/build_patch.py`, `taming/tam04/verify_project.py`.

No raw game assets, DLLs, `.exe`, media or binaries are committed: the 24
`*.dll.meta` overlay entries are text YAML; every overlay file extension is
`.asset`, `.txt`, `.json`, `.unity`, or `.meta`.

## Verification

All commands run 2026-12-30 on `C:\taming\accept` (fresh robocopy of the
prepared project `C:\taming\new-UnityProject`), overlay =
`C:\dgps4-a56\repo\taming\project` (identical to `C:\taming\overlay-build`):

```powershell
python taming\tam04\build_patch.py C:\taming\new-UnityProject C:\dgps4-a56\repo\taming\project
# build_patch OK: files=96 bytes=927819 missing_meta=68 plugin_metas=24 existing_meta_verified=329 scene_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c
# manifest: ...\manifest.json (52881 bytes, sha256 3f2f7f9e...)

python C:\taming\ci-repo\scripts\taming\apply_taming_overlay.py C:\dgps4-a56\repo\taming\project C:\taming\accept --manifest C:\taming\accept-apply.json
# overlay OK: files=96 bytes=927819 dry_run=False ...

python taming\tam04\verify_project.py C:\taming\accept --overlay C:\dgps4-a56\repo\taming\project --json-out C:\taming\accept-verify.json
# tam04 verify: PASS (95 checks, 0 failures, cs=397 plugin_dlls=24 scenes=9)

python C:\taming\ci-repo\scripts\taming\validate_taming_project.py C:\taming\accept --json-out C:\taming\accept-preflight.json
# [preflight] Unity 6000.0.85f1 scripts=387 firstpass=9 plugin_dlls=24 scenes=9
# [preflight] hard_marker_files=6 hard_marker_occurrences=18 dummy_cs=0 zero_byte=1 missing_cs_meta=0 dummy_shaders=59
# [preflight] RESULT: FAILED (1 error(s), 2 warning(s))
```

Additional checks:

* **Manifest/apply/project cross-check** (Python): 96 manifest entries == 96
  applied entries == 96 project files, actions `add=68 replace=28`, total bytes
  927,819, `errors=[]`, `ok=True`.
* **Baseline vs after preflight:** `missing_cs_meta` 68 -> 0,
  `manifest_dependencies` 31 -> 34, warnings 3 -> 2 (missing-meta warning gone;
  remaining: 1 zero-byte `_PrivateImplementationDetails_.cs`, 59/59 dummy
  shaders), error unchanged (6 upstream tam02 hard-marker files).
* **Idempotence:** second apply reported `replace=96` with identical hashes;
  full tree digest before/after identical: 7,259 files, 406,099,791 B, sha256
  `9849d5c47d667e030504677fd6533e91adca0706f998a199f0227dba0655c58c`.
* **Verifier contents (95 checks):** ProjectSettings values and untouched
  fields, `iOSBuild.cs` contract literals (`VerifyConfiguredPlayer`), manifest
  34 modules/no forbidden packages/canonical JSON, 24 plugin metas
  Editor=1/Any=1 + GUID formula, 397/397 `.cs` have `.cs.meta` with formula
  match and 3,620 unique GUIDs, 9 scenes in `EditorBuildSettings` order with
  GUID == `.meta` GUID, zero unresolved GUIDs / `m_Script: {fileID: 0}` /
  dangling local fileIDs across all 9 scenes, MassageRoom structure, dropped
  files absent, overlay byte equality.
* **Helper evidence:** agent-19 delivered branch `agent-19/help-tam04`
  (`b272896a`) with independent `audit_tam04_config.py` — on the overlaid copy
  all 5 categories (`version`, `buildlist`, `metas`, `scenes`, `iossettings`)
  PASS, 0 errors, 0 warnings; its report is
  `reports/helpers/tam04-agent-19.md` (states 67 missing `.cs.meta` in prepared
  project; my independent recount on `new-UnityProject` is 68 = 65 ACS + 2
  firstpass + 1 Editor, all 68 covered by overlay). Agent-12 verified the exact
  Unity 6000.0.85f1 serialized values/enums listed in Findings. Agent-17
  independently reproduced baseline shas `85297379...`/`e0e3670c...`, applied
  the pushed overlay with CI applier (`files=96 bytes=927819`) and ran
  `verify_project.py` PASS 95 checks. Agent-7 (export-agnostic acceptance
  harness), agent-15 (fresh-copy acceptance audit), agent-17/agent-34
  (meta/scene audit) and agent-48 (plugin matrix) were active at delivery;
  their evidence is optional cross-check, not a dependency of the overlay.
  Helper scripts/reports belong under `taming/tam04/helpers/<agent>/` and
  `reports/helpers/tam04-agent-<n>.md`, **not** inside the copy-only overlay
  root `taming/project/` (only `Assets/`, `Packages/`, `ProjectSettings/`,
  `README.md`, `manifest.json` are allowed there).

## Handoff / Next steps

1. **Integrate into CI overlay:** copy `taming/project/Assets`,
   `taming/project/Packages`, `taming/project/ProjectSettings` into the public
   CI repo's `taming-overrides/` directory (the workflow consumes
   `OVERLAY_DIR: taming-overrides`; root `README.md`/`manifest.json` are ignored
   by `apply_taming_overlay.py`). The overlay was built for export run
   `52768422933` only; if the export is re-run, regenerate with
   `python taming/tam04/build_patch.py <prepared-project> taming/project` after
   confirming asset GUID randomization/`MassageRoom.unity` baseline sha (the
   builder refuses other baselines).
2. **CI workflow note:** `taming-ios.yml` default `export_run_id` was still the
   old `52746669712` at the time of agent-19's audit; pin/select run
   `52768422933` and artifact `taming-unity-export` id `18249570915`.
3. **Unity editor PENDING (macOS CI runner):** run batchmode import,
   `iOSBuild.PrepareProject` (expected log
   `[iOSBuild] Verified configured iOS PlayerSettings.`), script compile and
   iOS build. Static verification cannot prove C# compilation or
   PlayerSettings readback. Prerequisite upstream slices: tam02 fix 6
   hard-marker C# files; tam05 replace 59 dummy shaders (agent-52 delivered
   tam05 on branch `agent-52/tam05` including a portable applier; coordinate
   overlay/graph ordering before CI).
4. **Manifest follow-up:** if the team later removes the AssetRipper plugin
   DLLs in favour of UPM/package sources, revisit `Packages/manifest.json` to
   add URP 17.0.4 / Core / ShaderGraph / ugui 2.0.0 / inputsystem 1.20.0 / 2d.*
   / burst / collections / mathematics / spine packages, and update
   `validate_taming_project.py` plugin count rule at the same time. Not part
   of tam04.
5. **Helpers:** independent verifier outputs from agent-7/12/15/17/34/48 can be
   cited as post-delivery corroboration; any helper branch adding files under
   `taming/project/` (e.g. `taming/project/helpers/...` on agent-19/agent-34
   branches) must be relocated outside the overlay root before being merged
   into the CI overlay directory.
