# tam01 — Taming: bootstrap Unity export project and inventory compile blockers

## Summary

OWNER `tam01` (agent-33). Downloaded the two public Taming artifacts on the RDP,
verified their pins, assembled the Unity project with the public CI reference
`scripts/taming/prepare_project.py` @ `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`,
and published a reproducible stdlib-Python bootstrap + deterministic inventory +
prioritized blocker matrix with exact file lists and tam02–tam06 handoff notes.

The bootstrap was verified twice from a clean workdir (`C:\taming\fresh-test`):
the first run downloaded both artifacts with `PROJECT_TOKEN` (in-memory header
only) and verified every SHA-256; the second run (`--offline`) reused cached
artifacts, re-verified every pin, re-ran `prepare_project.py`, and passed
`inventory.py --check` against the pinned baseline (`CHECK OK`, exit 0).

Deliverables on branch `agent-33/tam01`:
- `taming/bootstrap/{bootstrap.py,inventory.py,manifest.json,expected_inventory.json,README.md}`
- `taming/tam01/{inventory.json,BLOCKERS.md}` (65,281 B matrix + full per-file JSON)
- this report.

No game assets, DLLs, media, tokens or generated project files are committed;
the prepared project stays on the RDP at `C:\taming\UnityProject` (also freshly
reproducible at `C:\taming\fresh-test\UnityProject`).

## Findings

All counts below are confirmed from the prepared project unless marked
hypothesis/PENDING. Exact per-file lists, byte sizes, hashes and details are in
`taming/tam01/BLOCKERS.md` and `taming/tam01/inventory.json`
(schema `taming-tam01-inventory-v1`).

### Inputs and bootstrap
- `taming-unity-export` artifact id 18239028385 (run 52746669712): outer zip
  269,133,563 B sha256 `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`
  (11 entries) → inner `taming-unity-export.zip` 266,940,036 B sha256
  `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`
  (7,395 entries / 7,212 files / 183 dirs, 411,870,873 B uncompressed; top-level `taming/`).
- `taming-scripts` id 18239772951: outer 1,812,178 B sha256
  `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862` (5 entries)
  → inner 2,137,841 B sha256 `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40`
  (761 entries / 738 files; extracted to `scripts-extracted/`).
- Public CI repo @ `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` pinned hashes:
  `prepare_project.py` `4ec511e3…63f74`, `iOSBuild.cs` `d5ce8f96…3b34aa`,
  `apply_assetripper_overrides.py` `414e6f8b…c7d5756f`, `taming-ios.yml`
  `fabf9b9e…bdfdeb2f399`, `taming-decompile.yml` `c4b76736…ac7eb4783`.
- `prepare_project.py` result: `extracted=7136 dropped=3 plugin_metas_patched=24
  library_preserved=False`; `Prepared UnityProject: 331 scripts, 24 plugin DLLs,
  9 scenes, Unity 6000.0.85f1`. Dropped 3: `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`,
  `Assets/Plugins/UnityEngine.UnityConsentModule.dll`, `…UnityConsentModule.dll.meta`
  (the 4th `DROP_FILES` entry `Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs`
  does not exist in the export).
- Prepared project: 7,115 files under `Assets/` (3,552 `.meta` + 3,563 assets),
  3,552 unique GUIDs, 0 duplicates, 0 orphan metas; 340 `.cs` (331 Assembly-CSharp
  + 8 firstpass + 1 editor `iOSBuild.cs`); 898 `.png`, 391 `.ogg`, 59 `.shader`,
  54 `.mat`, 34 `.prefab`, 24 `.dll`, 9 `.unity`, 9 `.ttf`, 3 `.otf`, etc.

### Scripts (331 Assembly-CSharp + 8 firstpass)
- Category counts: **295 `Dummy class.` stubs**, **2 empty**, **15 hard syntax
  errors**, **9 IL-damaged non-dummy**, **10 clean/semantic-risk**.
- IL damage across Assembly-CSharp: 946 `//IL_` warnings in 24 files; 215
  `Method not found @` in 16 files (25 unique addresses); 829 `Expected …, but
  got` in 24 files; 98 `Unknown result type` in 17 files; `_002Ector` in 14
  files; unmanaged-memory `Console.WriteLine` markers in 20 files.
- Roslyn `CSharpSyntaxTree.ParseText` over all 331 files: **15 files with 142
  syntax errors (CS1547 ×70 + CS1525 ×72)**. 70 markers are bogus
  `void <name> = /*Error near IL_xxxx: Stack underflow*/;`; 2 are casted tuple
  declarations in `VoiceReferenceReel.cs` L1065/L1137 (CS1525 only). Per-file
  error/marker table is in `BLOCKERS.md` §1.1.
- 15 syntax-error files: `VoiceReferenceReel.cs` (20 markers/38 errors),
  `LobbyUIManager.cs` (11/22), `FadeInOut.cs` (7/14), `DialogueManager.cs`
  (6/12), `PlayerManager.cs` (6/12), `CharacterInteractionMenu.cs` (4/8),
  `ConfirmWindowManager.cs` (3/6), `Letterbox16x9.cs` (3/6),
  `LobbyLanguageManager.cs` (3/6), `AlphaFade.cs` (2/4), `DialogueMarkup.cs`
  (2/4), `MapManager.cs` (2/4), `CustomerManager.cs` (1/2),
  `DialogueTrigger.cs` (1/2), `DoorOpen.cs` (1/2).
- 9 IL-damaged non-dummy files: `ArinBlinkController.cs`,
  `ArinBlinkControllerSC.cs`, `ArinController.cs`, `ChapterTitle.cs`,
  `DataManager.cs`, `DateSkipDebug.cs`, `GameCalendar.cs`, `LobbyMenuButton.cs`,
  `PlayerData.cs`.
- 2 empty files: `DemoShowcase.cs` (`export.log`: `Error decompiling @060010FF
  DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`) and
  `Hstatus2Manager.cs` (`@06000171 Hstatus2Manager.CollectRows`).
- 10 clean/semantic-risk: `ArinTolerance.cs`, `CustomerSlot.cs`, `Dialogue.cs`,
  `LanguageSetting.cs`, `LanguageSprite.cs`, `LoadingType.cs`, `LockerData.cs`,
  `LockerType.cs`, `MassagePartProgress.cs`, `PartNeglect.cs`.
- firstpass (8 DOTween `.cs`, all 8 IL-warn, 281 method-not-found):
  `DOTweenModuleUI.cs` has 1 syntax marker at line 247
  (`void obj4 = /*Error near IL_00ce: Stack underflow*/;`, Roslyn 2 errors) and
  142 method-not-found occurrences; the other 7 have IL warnings/MNF too
  (`DOTweenModulePhysics.cs` 37 MNF, `DOTweenModuleUnityVersion.cs` 36,
  `DOTweenModulePhysics2D.cs` 34, `DOTweenModuleUtils.cs` 14,
  `DOTweenModuleAudio.cs` 9, `DOTweenModuleSprite.cs` 9,
  `DOTweenCYInstruction.cs` 0).
- Scene/prefab reference coverage: 173 distinct Assembly-CSharp scripts
  referenced by 9 scenes + 34 prefabs (150 dummy, 12 syntax-error, 7 IL-damaged,
  2 empty, 2 clean); 158 never referenced. Top referenced: `ButtonHoverScale.cs`
  ×47, `Reception/UI/LocalizedText.cs` ×35, `PointerOver.cs` ×32,
  `PointerOver2.cs` ×27, `MenuButton.cs` ×25, `LocalizedText.cs` ×22,
  `TargetManager.cs` ×17, `GaugeBar.cs` ×15, `SetActive.cs` ×14,
  `LockerMiniGame/LockerText.cs` ×11, `LocalizedFont.cs` ×10.

### Shaders, materials, scenes, GUIDs, metas, plugins, packages
- **59/59 shaders are `DummyShaderTextExporter` stubs** (all have `.meta`; no
  non-dummy shader). **54 materials** all resolve their `m_Shader` GUID (0
  unresolved). 20 shaders are referenced by materials; 39 are unreferenced.
  Priority by refs: `Spine_Skeleton` (13), `TextMeshPro_Mobile_Distance Field`
  (12), `TextMeshPro_Distance Field` (6), `TextMeshPro_Sprite` (3),
  `Spine_Blend Modes_Skeleton PMA Multiply` (2), TMP SDF-HDRP LIT/UNLIT and
  SDF-URP Lit (2 each), etc. `UI_HeartSaturation`/`UI_Multiply` (1 each) are
  game-specific custom shaders whose bodies cannot come from a stock package.
- **9 build scenes**, all files + `.meta` present, all enabled in
  `EditorBuildSettings.asset`, 0 missing/unlisted scenes; doc/MonoBehaviour
  counts: OpeningTitle 31/11, StartMenu 753/246, Opening 98/26, Lobby 4530/1298,
  MassageRoom 1506/483, Reception 2795/187, DateSkip 525/144, LockerMiniGame
  331/98, ChangingRoomMiniGame 700/194.
- **`MassageRoom.unity` unresolved script GUIDs (2):** MB `&1108` guid
  `dbbf95a7d8276e45c738f588a71798c2` on GO `&71` `ActionOrder` (siblings:
  Image, `ActionOrderManager.cs`, `SelfActions.cs`, `ArinMood.cs`); MB `&1388`
  guid `b59dea4edaf6998877c99268e575505e` on GO `&308` `Debug` (Transform only).
  Strong correlation (hypothesis, not proof): `export.log` reports `Script ID is
  invalid` for `MassageDebugTool` and `LanguageDebugSwitcher`; both are MonoScript
  objects in `globalgamemanagers.assets` in `path_id_map.json` (PathID 1152 and
  1843).
- **`MassageRoom.unity` scriptless MonoBehaviours (3):** `&1209` GO `&157`
  `Text_Rage (1)`, `&1333` GO `&268` `Text_Rage`, `&1412` GO `&330`
  `Text_Rage (1)` — each GO already has a resolved TextMeshProUGUI component
  (`Unity.TextMeshPro.dll`) plus this `m_Script: {fileID: 0}` component.
- YAML GUID scan (1,690 YAML files): only 40 built-in Resource GUID refs
  (`…e000` ×28, `…f000` ×12; Unity built-ins, not blockers) and the 2
  MassageRoom GUIDs above; 0 other unresolved refs; 0 prefab missing/unresolved
  script refs.
- **Missing `.cs.meta` (11):** 9 Assembly-CSharp (`ArinTolerance.cs`,
  `CustomerSlot.cs`, `Dialogue.cs`, `LoadingType.cs`, `LockerData.cs`,
  `LockerType.cs`, `MassagePartProgress.cs`, `PartNeglect.cs`, `PlayerData.cs`),
  firstpass `DG/Tweening/DOTweenCYInstruction.cs`, and installed
  `Assets/Editor/iOSBuild.cs`.
- **Plugin import settings:** 24 DLLs with 24 `.meta`, all `Any: enabled: 1`,
  `Editor: enabled: 1` (after `prepare_project.py` patched 24 from 0→1;
  bootstrap re-verifies), `validateReferences: 0`, `isExplicitlyReferenced: 0`,
  `output.dllType: 0`; no iOS-specific platform override exists. Includes
  asset-store DLLs (DOTween, spine-csharp, spine-unity) and `__Generated.dll`;
  `UnityEngine.UnityConsentModule.dll` dropped.
- **Packages/manifest.json:** only 31 built-in `com.unity.modules.*`; no
  `packages-lock.json`; no UPM/asset-store entries. 16 external
  assembly/package groups are evidenced only by plugin DLLs (10 UPM candidates
  incl. URP, UGUI/TMP, Input System, 2D Animation/Common/SpriteShape, Burst,
  Collections, Mathematics; 3 Asset Store: DOTween, Spine.Runtime, Spine.Unity;
  3 helper/runtime assemblies: Unsafe, InternalAPIEngineBridge, `__Generated`).
  Scene/prefab DLL MonoScript refs: `UnityEngine.UI.dll` ×2632,
  `Unity.RenderPipelines.Core.Runtime.dll` ×127, `spine-unity.dll` ×29,
  `Unity.TextMeshPro.dll` ×15, `Unity.InputSystem.dll` ×9,
  `Unity.RenderPipelines.Universal.Runtime.dll` ×8,
  `Unity.RenderPipelines.Universal.2D.Runtime.dll` ×1.
- **ProjectSettings gaps:** `applicationIdentifier {}` (bundle id from brief
  `com.warumiyo.tamingmassageparlor` not set), `scriptingBackend {}`,
  `apiCompatibilityLevelPerPlatform {}`, `buildNumber {}`,
  `managedStrippingLevel {}`, `il2cppCompilerConfiguration {}`,
  `iPhoneSdkVersion 0`, `targetDevice 2`, `targetOSVersion` absent,
  `defaultInterfaceOrientation` absent, `m_ActiveColorSpace 0`,
  `activeInputHandler 2`, `apiCompatibilityLevel 3`, `stripEngineCode 0`,
  splash enabled. `GraphicsSettings.m_CustomRenderPipeline` resolves to
  `Assets/MonoBehaviour/UniversalRP.asset` (script guid → Universal.Runtime DLL;
  renderer `Assets/MonoBehaviour/Renderer2D.asset`), but
  `m_RenderPipelineGlobalSettingsMap {}` and `export.log` could not read
  `UniversalRenderPipelineGlobalSettings` (SerializeReference unsupported);
  QualitySettings customRenderPipeline all `{fileID: 0}`.
- **Export/CI failures:** `export.log` 2 decompile failures + 3 MonoBehaviour
  structure failures (above). `prepare_project.py --selftest` fails on Windows:
  `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` (backslash `relpath` vs
  POSIX assertion at line 248); normal prepare path succeeds.

## Changes

Added (all text, no binaries/assets):
- `taming/bootstrap/bootstrap.py` (18,563 B, sha256 `f2280b54…25ca3a95`):
  stdlib-only reproducible bootstrap — downloads both artifacts using
  `PROJECT_TOKEN` only as an in-memory `Authorization` header (dropped on
  cross-host redirect; never printed/logged), verifies pinned SHA-256/size,
  extracts outer+inner zips with traversal guards, fetches public CI repo @
  pinned commit, verifies 5 pinned file hashes, runs `prepare_project.py`,
  parses its output against expected counts, verifies installed `iOSBuild.cs`
  hash and 24 Editor-enabled plugin metas, extracts the scripts artifact, runs
  `inventory.py --check`, and writes `<workdir>/inventory.json`. Supports
  `--offline` (cached artifacts) and `--inventory-only`.
- `taming/bootstrap/inventory.py` (42,609 B, sha256 `f403d896…8f06880f`):
  deterministic stdlib inventory (`taming-tam01-inventory-v1`) covering file
  type counts/hashes, GUID/meta/duplicate/orphan scan, script classification,
  IL-damage counters, syntax marker lines, firstpass metrics, scene/prefab
  script refs, scene docs/MonoBehaviours/missing+unresolved scripts, YAML
  unresolved GUID scan, shaders/materials, plugin metas, packages/usings,
  ProjectSettings/URP, optional `export.log` + Roslyn summary embedding, and
  `--check` subset comparison.
- `taming/bootstrap/manifest.json` (3,974 B): pinned artifact IDs/URLs/sizes/
  SHA-256s, CI repo commit + 5 file hashes, expected prepare counts, known
  upstream notes.
- `taming/bootstrap/expected_inventory.json` (16,086 B): pinned baseline subset
  (`schema`, `summary`, `blockers` exact file lists) checked by bootstrap.
- `taming/bootstrap/README.md` (7,016 B): prerequisites, one-command usage,
  outputs, verify-only/offline commands, pinned hash table, Windows selftest
  note.
- `taming/tam01/inventory.json` (309,257 B, sha256
  `b478f8f71e1460f82cc2c6a2a4c8a3d1b35800f048c750638b98254b9ee7d817`): full
  generated inventory (includes embedded Roslyn syntax summary and export.log
  evidence).
- `taming/tam01/BLOCKERS.md` (65,281 B, sha256 `4c29213b…997e484c6`):
  15-row prioritized P0/P1/P2 blocker matrix, exact file lists/tables for every
  category, shader priority table, scene/GUID analysis, packages/plugins/
  ProjectSettings gaps, export log evidence, handoff notes for tam02–tam06, and
  Appendix A with the exact 295 stub file list.
- `reports/taming/tam01.md`: this report.

No existing repo files were modified; the unrelated pre-existing
`agent-kit/bin/fleet-board.py` working-tree change was reverted before commit.

## Verification

Environment: Windows RDP, Python 3.12, git; no Unity editor/player installed on
this host, so actual Unity import/compile/iOS build is **PENDING** (not claimed).

1. `python -m py_compile taming\bootstrap\bootstrap.py taming\bootstrap\inventory.py`
   → `py_compile OK`.
2. Clean-workdir network run (`PROJECT_TOKEN` in env):
   `python C:\dgps4-a33\repo\taming\bootstrap\bootstrap.py --workdir C:\taming\fresh-test`
   (log `C:\taming\work\bootstrap_fresh.log`, exit 0):
   - downloaded + verified `taming-unity-export.zip` (269,133,563 B, sha256
     `33eb2a52…c51d9c13`) and `taming-scripts.zip` (1,812,178 B, sha256
     `306623d1…e17054862`), inner zips verified (`af45c31c…274f4016` /
     `222bc0ee…d7dd8c40`); 738 scripts-artifact files.
   - fetched CI repo @ `c0f9f1e…` and verified 5 pinned files.
   - `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity
     6000.0.85f1`; `prepare_project OK: extracted=7136 dropped=3
     plugin_metas_patched=24 library_preserved=False`.
   - `post-conditions verified: iOSBuild.cs hash matches, 24 plugin metas
     Editor-enabled, 0 Editor-disabled`.
   - `CHECK OK: expected_inventory.json matches expected inventory baseline`;
     `[bootstrap] DONE`.
3. Offline cached rerun:
   `python C:\dgps4-a33\repo\taming\bootstrap\bootstrap.py --workdir C:\taming\fresh-test --offline`
   (log `C:\taming\work\bootstrap_offline_rerun.log`, exit 0): cached artifacts
   verified by SHA-256, prepare + inventory `CHECK OK`, `[bootstrap] DONE`.
4. Inventory-only check on prepared project:
   `python C:\dgps4-a33\repo\taming\bootstrap\bootstrap.py --workdir C:\taming --inventory-only`
   → `CHECK OK`, wrote `C:\taming\inventory.json`.
5. Determinism: `python taming\bootstrap\inventory.py C:\taming\UnityProject
   --out C:\taming\work\inventory_recheck.json --export-log C:\taming\export\export.log
   --roslyn-json C:\taming\work\roslyn_syntax.json --check
   taming\bootstrap\expected_inventory.json --quiet` → `CHECK OK`; SHA-256 of
   recheck output equals committed `taming/tam01/inventory.json` exactly
   (`b478f8f7…9ee7d817`, 309,257 B).
6. Roslyn parse (tool at `C:\taming\tools\roslyn-parse`): Assembly-CSharp 331
   files / 15 with errors / 142 errors (CS1547 70, CS1525 72); firstpass 8
   files / 1 with errors / 2 errors (`DOTweenModuleUI.cs:247`). Cross-check:
   agent-9's exact Unity-reference compile in fleet chat reported 142
   errors/15 files Assembly-CSharp and 236 errors/9 files firstpass (their
   firstpass count includes non-syntax errors; our Roslyn syntax count is 1
   syntax-error file per export marker).
7. Known failed command (upstream, documented): `python
   C:\taming\ci-repo\scripts\taming\prepare_project.py --selftest` → exit 1,
   `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` at line 248
   (`os.path.relpath` returns backslashes on Windows). Normal prepare path
   passes.
8. Peer coordination: posted on `#roster`/`#tam01`; agent-45's offer to own a
   second bootstrap was redirected (avoid duplicate `taming/bootstrap/`): agent-45
   to independently run `bootstrap.py` from a clean workdir and take IL-warn
   root-cause classification on helper branch `agent-45/help-tam01`; agent-35
   offered independent artifact/bootstrap verification.

## Handoff / Next steps

Branch `agent-33/tam01` is delivered; prepared project at
`C:\taming\UnityProject` and fresh reproduction at
`C:\taming\fresh-test\UnityProject` are available on agent-33 via
`ssh agent-33` (or peers run `python taming\bootstrap\bootstrap.py --workdir
<dir>` with their own `PROJECT_TOKEN`, or `--offline` with cached artifacts).

Prioritized handoff (full detail + exact files in `taming/tam01/BLOCKERS.md` §9):
- **tam02 (C# repair):** fix the 15 Assembly-CSharp syntax-error files +
  firstpass `DOTweenModuleUI.cs:247`; then 9 IL-damaged non-dummy files
  (`DataManager`, `ArinBlinkControllerSC`, `LobbyMenuButton` first); audit 10
  clean/semantic-risk files; 295 dummy stubs and 2 empty scripts need tam03's
  recovered source (no invented logic).
- **tam03 (decompile/IL recovery):** recover real bodies for 295 stubs; resolve
  25 unique method-not-found addresses (215 occurrences in 16 files; 281
  firstpass); fix decompiler crashes for `DemoShowcase`/`Hstatus2Manager`; map
  `MassageDebugTool` (PathID 1152) / `LanguageDebugSwitcher` (PathID 1843) from
  `globalgamemanagers.assets` to MassageRoom `&1108`/`&1388`.
- **tam04 (settings/metas/packages/wiring):** generate deterministic
  `.cs.meta` for 11 missing-meta scripts; resolve MassageRoom 2 unresolved
  GUIDs + 3 scriptless `Text_Rage` MonoBehaviours; reconcile
  `Packages/manifest.json` (31 built-ins only) with 16 DLL-evidenced external
  package groups; keep 24 plugin metas `Editor: 1`; fill iOS ProjectSettings
  (`com.warumiyo.tamingmassageparlor`, IL2CPP, targetOSVersion, orientation,
  URP global settings).
- **tam05 (shaders/materials/GUIDs):** replace 59 stub shaders preserving all
  `.meta` GUIDs; priority `Spine_Skeleton` (13 mats), TMP Mobile/Distance Field
  (12/6), TMP Sprite (3), etc.; recover game-specific `UI_HeartSaturation` and
  `UI_Multiply` from original evidence rather than guessing; keep all 54
  material shader refs resolving.
- **tam06 (CI/iOS validation):** pin/bump `prepare_project.py` Windows
  `relpath` selftest fix; run Unity 6000.0.85f1 iOS build on macOS CI against
  the pinned inputs; expect current failures from the 16 syntax-error files +
  stubs/shaders/missing scripts/packages before tam02–tam05 land; everything
  requiring Unity import/iOS player remains **PENDING** until CI logs exist.

Next concrete command for any peer:
`python taming\bootstrap\bootstrap.py --workdir C:\taming-<agent> --offline`
(after copying/reusing cached artifacts) or with `PROJECT_TOKEN` for a clean
download; then read `taming\tam01\BLOCKERS.md`.
