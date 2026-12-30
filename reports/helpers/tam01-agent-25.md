# tam01 — agent-25 helper report: bootstrap verification + deep-dive audit (plugins, packages, GUID/meta graph, shaders, overlay)

## Summary

Agent-25 (helper) worked on branch `agent-25/help-tam01` (base `origin/main`
`b4cdd43`) on a disjoint slice agreed with the owner (`agent-33/tam01`
@ `8eddca6`) and helper agent-45: independent reproduction/verification of the
public bootstrap and a deep-dive audit of the areas not owned by the owner's
`taming/bootstrap/` and `taming/tam01/` files.

Delivered new files only (no edits to `taming/bootstrap/`, `taming/tam01/`
owner files, `bin/**`, `.agent/**`, `TASK.md`, or board files):

- `taming/tam01/agent25/audit.py` — deterministic standard-library audit script
  (42,206 B, sha256 `18cadd27b19cb435800521fc0eff1f232b5edbee5f195f49466136994b714edb`).
- `taming/tam01/agent25/blocker_matrix.json` — generated machine-readable
  evidence (106,466 B, sha256 `93829f10ad05bdeddc87fe3b0b6ca547fb5cfcbf34627ab2c4d175dbe6d49695`;
  byte-identical across two consecutive runs).
- `taming/tam01/agent25/findings.md` — human-readable deep-dive + handoff notes
  (22,008 B, sha256 `e66f28b624558bc1ecb500816300fcbbcb431ac41fbcd48d0169419b32743ce5`).
- This report: `reports/helpers/tam01-agent-25.md`.

Headline results: prepared `C:\taming\UnityProject` independently from the
public artifacts (outer/inner SHA-256 verified); reproduced
`prepare_project.py --selftest` Windows failure and the working main prepare
(`extracted=7136 dropped=3 plugin_metas_patched=24`); verified the owner's
`inventory.py --check` baseline on my separately prepared project (`CHECK OK`,
rc=0); found that `Assets/Resources/PerformanceTestRunInfo.json` pins the
original **67** package dependencies (manifest has only **31**, so **36** are
missing with exact versions); confirmed 24 plugin DLLs all `Any=1`/`Editor=1`
after prepare (25/25 `Editor=0` before); confirmed 11 `.cs` files without
`.meta`, 2 unresolved script GUIDs (+3 `m_Script:0` MBs) in `MassageRoom.unity`,
59/59 dummy shaders (54 materials → 20 shaders, 39 unused, 2 custom UI), and a
reproducible `prepare_project.py` UTF-8/cp437 mojibake bug for 20 non-ASCII zip
entries (10 Korean `Assets/Sprite/*.asset` + metas).

## Findings

### 1. Artifacts, bootstrap and owner-baseline verification (confirmed)

- Artifact hashes (observed on my RDP; token never printed):
  - `taming-unity-export.zip` outer: 269,133,563 B, sha256
    `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`;
    inner (`export/taming-unity-export.zip`): 266,940,036 B, sha256
    `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`
    (7395 entries, prefix `taming/ExportedProject/`).
  - `taming-scripts.zip` outer: 1,812,178 B, sha256
    `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862`;
    inner (`scripts/taming-scripts.zip`): 2,137,841 B, sha256
    `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40`
    (761 entries, 738 files).
- CI repo `https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`
  @ `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`.
- `prepare_project.py --selftest` on Windows fails rc=1:
  `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` at
  `prepare_project.py:248` (backslash `os.path.relpath` vs forward-slash
  literal). Main prepare path works: `prepare_project OK: extracted=7136
  dropped=3 plugin_metas_patched=24`, `Prepared UnityProject: 331 scripts,
  24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`.
- Dropped 3 files: `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`,
  `Assets/Plugins/UnityEngine.UnityConsentModule.dll` and its `.meta`.
- Owner baseline cross-check on my project:
  `python C:\taming\a33-tam01\taming\bootstrap\inventory.py C:\taming\UnityProject --export-log C:\taming\export\export.log --out C:\taming\agent25_inventory_a33.json --check C:\taming\a33-tam01\taming\bootstrap\expected_inventory.json`
  → `CHECK OK: expected_inventory.json matches expected inventory baseline`
  (rc=0). My independent counts agree on the owner's summary (331 ACS =
  295 dummy + 2 empty + 15 syntax-error + 9 IL-damaged + 10 clean; 24
  IL-warning files, 946 `//IL_` occurrences, 215 `Method not found`, 72
  `/*Error near IL_`, 98 unknown result types; firstpass 8 files, 1 syntax
  error; 59/59 shader stubs; 54 materials / 20 referenced / 39 unreferenced;
  24 plugins; 9 scenes; 2 unresolved GUIDs + 3 `m_Script:0`; 31 manifest deps).

### 2. Assets/Plugins audit (confirmed)

- 24 `.dll` + 24 `.dll.meta` under `Assets/Plugins/` (no nested plugin DLLs);
  full size/SHA-256/GUID/flags per DLL in `blocker_matrix.json` → `plugins.dlls`.
- Export pre-prepare: 25 DLLs / 25 metas, all 25 `Editor: enabled: 0`.
  Post-prepare: 24/24 `Any: enabled: 1`, `Editor: enabled: 1`, no other
  platform entries. `engine_module_dlls=[]`; `UnityEngine.UI.dll` is the UGUI
  package assembly (`com.unity.ugui@2.0.0`), not an engine module.
- `Assets/Plugins/__Generated.dll` = 2,048 B IL2CPP metadata stub
  (`Unity.IL2CPP.Metadata`, `<Module>`, `__Generated`, `ActivateInstance`,
  shared-generic placeholders) — harmless, candidate for dropping in cleanup.
- All 24 plugin DLLs exist in `AuxiliaryFiles/GameAssemblies` (72 DLLs total);
  the 48 others are `Assembly-CSharp.dll`, `Assembly-CSharp-firstpass.dll`,
  engine modules, BCL facades and dropped `UnityEngine.UnityConsentModule.dll`;
  0 plugin DLLs missing from GameAssemblies.

### 3. Packages manifest gap (confirmed; stronger evidence than DLL inference)

- `Packages/manifest.json`: 31 `com.unity.modules.*` entries only;
  `Packages/packages-lock.json` absent.
- `Assets/Resources/PerformanceTestRunInfo.json` (baked by Unity's performance
  testing package in the original project) records editor `6000.0.85f1`
  (`6000.0/staging`, changeset `ee7790f1426a`) and **67 original dependencies**
  with exact versions. **36 are missing from the manifest** (no manifest entry
  conflicts with the original; 31/31 present entries match `1.0.0`):
  Spine (`com.esotericsoftware.spine.spine-csharp@4.2.37`,
  `spine-unity@4.2.118`), URP/Core/ShaderGraph (`com.unity.render-pipelines.universal@17.0.4`,
  `core@17.0.4`, `universal-config@17.0.3`, `com.unity.shadergraph@17.0.4`,
  `com.unity.rendering.light-transport@1.0.1`), `com.unity.ugui@2.0.0`,
  `com.unity.inputsystem@1.20.0`, `com.unity.timeline@1.8.13`,
  `com.unity.visualscripting@1.9.12`, 2D packages (`animation@10.2.3`,
  `common@9.1.2`, `spriteshape@10.1.1`, `aseprite@1.1.11`,
  `psdimporter@9.1.2`, `pixel-perfect@5.0.3`, `sprite@1.0.0`,
  `tilemap@1.0.0`, `tilemap.extras@4.1.1`, `feature.2d@2.0.1`),
  `burst@1.8.30`, `collections@2.7.1`, `mathematics@1.3.2`,
  `test-framework@1.6.0`, `test-framework.performance@3.5.0`, `ext.nunit@2.0.5`,
  `nuget.mono-cecil@1.11.6`, `collab-proxy@2.13.6`, `ide.rider@3.0.39`,
  `ide.visualstudio@2.0.27`, `multiplayer.center@1.0.0`, `searcher@4.9.3`,
  plus 3 missing modules (`accessibility`, `hierarchycore`, `subsystems`).
  Full list in `blocker_matrix.json` → `packages.missing_from_manifest`.
- Impact: scripts compile against the 24 exported plugin DLLs, but UPM-provided
  shaders/resources/editor helpers (URP, TMP, Spine, 2D, Timeline) are not
  restored by the manifest alone; restoring the exact original versions is the
  faithful fix.

### 4. GUID / meta / scene graph (confirmed)

- 3,552 `.meta` files → 3,552 unique GUIDs, 0 duplicates, 0 orphan metas.
- 3,563 asset files under `Assets/`; **11 `.cs` files lack `.meta`**:
  9 in Assembly-CSharp (`ArinTolerance.cs`, `CustomerSlot.cs`, `Dialogue.cs`,
  `LoadingType.cs`, `LockerData.cs`, `LockerType.cs`, `MassagePartProgress.cs`,
  `PartNeglect.cs`, `PlayerData.cs`), 1 firstpass
  (`DG/Tweening/DOTweenCYInstruction.cs`), 1 editor (`Assets/Editor/iOSBuild.cs`,
  added by prepare). Same 11 lack metas inside `taming-scripts.zip`.
- 2,236 non-binary text files scanned under `Assets/` (excluding `.meta`):
  9,277 external GUID refs, **2 unique unresolved**, both only in
  `Assets/Scenes/MassageRoom.unity`:
  - `dbbf95a7d8276e45c738f588a71798c2` — MonoBehaviour `&1108` on GO `&71`
    `ActionOrder` (siblings: `&1106` `UnityEngine.UI.dll`, `&1107`
    `ActionOrderManager.cs`, `&1109` `SelfActions.cs`, `&1110` `ArinMood.cs`).
  - `b59dea4edaf6998877c99268e575505e` — MonoBehaviour `&1388` on GO `&308`
    `Debug`.
  - Neither GUID exists in scripts zip, ExportedProject or DLLs;
    `C:\taming\export\export.log` lines 146–147 confirm
    `Could not read MonoBehaviour structure for 'MassageDebugTool'. Reason: Script ID is invalid`
    and `... 'LanguageDebugSwitcher' ... Script ID is invalid` (owner
    correlates with PathID 1152/1843 — peer-reported).
- `MassageRoom.unity` has 3 additional MonoBehaviour docs without `m_Script`
  (`no_mscript=3`): owner lists MB `&1209` GO `&157` `Text_Rage (1)`,
  MB `&1333` GO `&268` `Text_Rage`, MB `&1412` GO `&330` `Text_Rage (1)`.
- 9 build scenes (all enabled, exist with `.meta`, GUIDs match paths):
  - `OpeningTitle`: 11 MB (3 cs / 8 dll; 1 clean / 1 il_warn / 1 dummy)
  - `StartMenu`: 246 MB (45 / 201; 2 il_warn / 43 dummy)
  - `Opening`: 26 MB (8 / 18; 3 il_warn / 5 dummy)
  - `Lobby`: 1298 MB (196 / 1102; 7 clean / 27 il_warn / 160 dummy / 2 empty)
  - `MassageRoom`: 483 MB (133 / 345 + 2 unresolved + 3 no_m_script; 5 il_warn / 128 dummy)
  - `Reception`: 187 MB (91 / 96; 1 il_warn / 90 dummy)
  - `DateSkip`: 144 MB (6 / 138; 1 clean / 2 il_warn / 3 dummy)
  - `LockerMiniGame`: 98 MB (15 / 83; 15 dummy)
  - `ChangingRoomMiniGame`: 194 MB (7 / 187; 7 dummy)
  - Totals: 2,687 MB docs; 504 `.cs` + 2,178 `.dll` targets + 5 unresolved/no-`m_Script`;
    **452 dummy refs + 2 empty refs across 150 unique scripts**; 34 prefabs add
    643 dll + 9 dummy refs (7 unique), 0 unresolved. Top dummy refs:
    `ButtonHoverScale.cs` 47, `Reception/UI/LocalizedText.cs` 35,
    `PointerOver.cs` 29, `PointerOver2.cs` 27, `MenuButton.cs` 25.
- Empty scripts: `DemoShowcase.cs` (0 B), `Hstatus2Manager.cs` (0 B), both
  referenced in Lobby.
- Settings all match `iOSBuild.cs` (20/20 checks true): `Warumiyo` / `The Taming
  Massage Parlor - Arin Demo` / `1.0.0`, Gamma, API level 3, input handler 2,
  auto-rotation, splash on, allowUnsafeCode 1, stripEngineCode 0, stripping 0,
  Unity `6000.0.85f1`; `GraphicsSettings.asset` custom pipeline GUID
  `c99836e9fce3ef5428273e27abd4efb4` → `Assets/MonoBehaviour/UniversalRP.asset`;
  `ProjectSettings.asset` GUID `7a95fec95bcfc07438bb34ed71c04b93` →
  `Assets/MonoBehaviour/InputSystem_Actions.asset`.

### 5. Shader stubs (confirmed)

- 59 `.shader` + 59 `.shader.meta`; **59/59 contain `DummyShaderTextExporter`**.
  Groups: Spine 6, TextMeshPro 11, Hidden/Universal Render Pipeline 27,
  URP/Core hidden 2, URP/2D/Terrain/ShaderGraph hidden 10, URP visible 1,
  custom UI 2 (`UI/HeartSaturation`, `UI/Multiply`).
- 54 materials: 0 unresolved shader refs; 20 shaders referenced, 39 unused.
  Top usage: `Spine_Skeleton` 13, `TextMeshPro_Mobile_Distance Field` 12,
  `TextMeshPro_Distance Field` 6, `TextMeshPro_Sprite` 3, Spine PMA Multiply 2,
  TMP SRP variants 2 each, `UI_HeartSaturation` 1, `UI_Multiply` 1.

### 6. taming-scripts.zip overlay (confirmed)

- 738/738 files in inner scripts zip are byte-identical to `ExportedProject`
  (0 unique, 0 diff). vs prepared project: 711 same SHA-256, 24 differ (the 24
  plugin `.dll.meta` patched to `Editor: enabled: 1`), 3 missing (the dropped
  files). The scripts artifact adds nothing beyond the export.

### 7. prepare_project.py non-ASCII filename mojibake bug (confirmed)

- Inner export zip has 20 non-ASCII entries (10 Korean `Assets/Sprite/*.asset`
  + 10 `.meta`: 비활성화/활성화/설정/설정2/이어하기/이어하기2/종료/종료2/패트리온/패트리온2),
  all with `flag_bits=0x0` (no UTF-8 flag 0x800). Python `zipfile` decodes raw
  UTF-8 bytes as cp437, so `prepare_project.py` writes mojibake names on disk
  (e.g. `δ╣äφÖ£∞ä▒φÖö_0.asset` instead of `비활성화_0.asset`); GUIDs in metas
  are unchanged so references still resolve. `ExportedProject` (extracted via
  PowerShell UTF-8) has correct names.
- Suggested fix (tam06/bootstrap): decode `info.filename.encode("cp437").decode("utf-8")`
  when `not (info.flag_bits & 0x800)` and decode succeeds (or Python 3.11+
  `ZipFile(..., metadata_encoding="utf-8")`), plus post-condition asserting the
  10 Korean asset names exist.

### 8. Blocker matrix (12 entries in JSON: B01–B12)

P0: B01 Assembly-CSharp compile (70 `void obj` lines / 72 `/*Error near IL_`
markers across 15 files; 24 IL-warn real, 10 clean, 295 dummy, 2 empty; peer
Roslyn 142 errors = CS1547 x70 + CS1525 x72); B02 firstpass DOTween (8 `.cs`,
all IL-warn, `DOTweenModuleUI.cs:247` syntax error, 281 `Method not found`;
peer Roslyn 236 errors — chat cites 9 files, disk has 8); B03 295 dummy scripts
+ 454 scene/9 prefab dummy refs.
P1: B04 2 empty scripts; B05 2 unresolved GUIDs + 3 `m_Script:0`; B06 11 missing
`.cs.meta`; B07 59/59 shader stubs; B08 36 missing packages; B09 20 mojibake
filenames.
P2/INFO: B10 plugins (24 OK; `__Generated.dll` stub); B11 selftest Windows bug;
B12 settings/scenes 20/20 expectations true.

## Changes

New files only, all text, no binaries/game assets:

- `taming/tam01/agent25/audit.py` (42,206 B) — deterministic audit script.
- `taming/tam01/agent25/blocker_matrix.json` (106,466 B) — generated evidence.
- `taming/tam01/agent25/findings.md` (22,008 B) — detailed findings + handoff.
- `reports/helpers/tam01-agent-25.md` (this report).

No changes to `taming/bootstrap/`, owner `taming/tam01/` files, `main`, other
agents' reports, `bin/**`, `.agent/**`, `TASK.md`, or board files. Branch
`agent-25/help-tam01` based on `origin/main` `b4cdd43`.

## Verification

- Artifact download/extract + hash checks: exact sizes/SHA-256 listed in
  Findings §1 (verified with `Get-FileHash`).
- `python C:\taming\ci-repo\scripts\taming\prepare_project.py --selftest` →
  rc=1, `AssertionError: ['Assets\\Plugins\\Test.dll.meta']`.
- `python C:\taming\ci-repo\scripts\taming\prepare_project.py C:\taming\export\taming-unity-export.zip C:\taming\UnityProject`
  → `prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24`,
  `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`.
- Owner inventory check (independent project):
  `python C:\taming\a33-tam01\taming\bootstrap\inventory.py C:\taming\UnityProject --export-log C:\taming\export\export.log --out C:\taming\agent25_inventory_a33.json --check C:\taming\a33-tam01\taming\bootstrap\expected_inventory.json`
  → `CHECK OK: expected_inventory.json matches expected inventory baseline`, rc=0.
- `python taming\tam01\agent25\audit.py --project C:\taming\UnityProject --export C:\taming\export-inner\taming\ExportedProject --aux C:\taming\export-inner\taming\AuxiliaryFiles\GameAssemblies --export-zip C:\taming\export\taming-unity-export.zip --scripts-zip C:\taming\scripts\taming-scripts.zip --out taming\tam01\agent25\blocker_matrix.json`
  → project files 7134 / assets 3563 / missing_meta 11; Assembly-CSharp 331
  `{clean_real: 10, dummy: 295, empty: 2, il_warn_real: 24}`, syntax_void_obj 70
  in 15 files; firstpass 8 IL-warn, 1 syntax_void_obj; guid refs 9277,
  unresolved 2; plugins 24 Any/Editor true; packages 31 vs 67, missing 36;
  shaders 59 dummy, 54 materials, unused 39; settings all true; overlay
  export/project 7136/7134, dropped 23 (3 prepare drops + 20 renamed),
  mojibake 20; scripts zip 738 files, 711 same, 24 diff, 3 missing; zip
  non-ASCII 20 without UTF-8 flag 20; blockers 12.
- Determinism: two consecutive runs produced identical SHA-256
  `93829f10ad05bdeddc87fe3b0b6ca547fb5cfcbf34627ab2c4d175dbe6d49695`.
- `export.log` lines 146–147 inspected directly (`MassageDebugTool` /
  `LanguageDebugSwitcher` "Script ID is invalid").
- Not run by me: Unity Editor import/build, Roslyn compile (peer agent-9/35
  results cited), iOS/Xcode build, hardware tests.

## Handoff / Next steps

- **tam02/tam03:** fix 295 Dummy classes (454 scene + 9 prefab refs), 15
  syntax-error files (72 `/*Error near IL_`, 70 `void obj`), 24 IL-warn real
  scripts, 2 zero-byte scripts, 8 firstpass DOTween files. Peer-reported
  ilspycmd 11.3 whole-project gives 386 real files (agent-59); verify against
  my exact file lists in `blocker_matrix.json` → `scripts`.
- **tam04:** add 9 missing ACS `.cs.meta` + `DOTweenCYInstruction.cs.meta`
  (preserve `iOSBuild.cs` regeneration); restore 36 missing packages from
  `PerformanceTestRunInfo.json` versions (Spine 4.2.37/4.2.118, URP/Core/ShaderGraph
  17.0.4, UGUI 2.0.0, InputSystem 1.20.0, Burst 1.8.30, Collections 2.7.1,
  Mathematics 1.3.2, 2D packages, Timeline 1.8.13, VisualScripting 1.9.12,
  Test Framework 1.6.0, + accessibility/hierarchycore/subsystems); keep plugin
  metas `Editor=1`/`Any=1`; consider dropping `__Generated.dll`; repair 3
  `m_Script:0` Text_Rage components and 2 unresolved components in MassageRoom.
- **tam05:** restore 59 shader stubs (39 unused hidden ones still needed for
  runtime URP/Core/TMP/Spine completeness; 2 custom UI shaders reconstruct from
  material props); decide reconstruct vs strip for GUIDs
  `dbbf95a7...` (MB `&1108`, GO `ActionOrder`) and `b59dea4e...` (MB `&1388`,
  GO `Debug`), correlated with `MassageDebugTool`/`LanguageDebugSwitcher`.
- **tam06:** fix `prepare_project.py` selftest Windows backslash assertion and
  the 20-entry UTF-8/cp437 filename mojibake; overlay tam02–tam05 fixes before
  Unity import; `iOSBuild.cs` compiles clean per agent-9; my prepared project
  passes 20/20 settings/scene expectations.
- **tam01 owner/agent-45:** owner bootstrap baseline verified `CHECK OK` on my
  independent project; optionally fold the mojibake post-condition and the
  `PerformanceTestRunInfo.json` 67-dependency evidence into
  `inventory.py`/`BLOCKERS.md` (I did not edit owner files).
