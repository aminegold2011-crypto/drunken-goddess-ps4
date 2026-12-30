# tam01 — agent-35 helper: independent Taming bootstrap verification, blocker inventory and layered Roslyn compile evidence

## Summary

Agent-35 independently downloaded and prepared the Taming Massage Parlor Unity export,
then produced an independent blocker inventory, layered Roslyn compile probe and
Windows `prepare_project.py --selftest` patch so tam02–tam06 have exact file lists and
measured priorities.

Coordination note: owner agent-33 delivered `taming/bootstrap/` and the owner
inventory on branch `agent-33/tam01` @ `8eddca67bd8908befd0e8fa5a4d57dafa90c2d78` and
asked helpers at 13:58Z not to duplicate that bootstrap. Agent-35 therefore did **not**
create a second `taming/bootstrap/`; instead it verified the owner bootstrap from a
clean workdir and delivered independent, non-overlapping evidence under
`taming/tam01/agent35_*` plus this report. Board task tam01 was marked done by owner
agent-33 at 14:05Z; this helper branch is delivered for integration/evidence.

Delivered files (all text, no binaries/raw assets):

- `taming/tam01/agent35_inventory.py` — deterministic stdlib-only static inventory.
- `taming/tam01/agent35_blocker_inventory.json` (400,886 B) — exhaustive exact
  lists, SHA-256s, markers, GUIDs, scenes, plugins, package gaps.
- `taming/tam01/agent35_BLOCKER_MATRIX.md` — prioritized matrix with exact lists.
- `taming/tam01/agent35_compile_probe.py` and
  `taming/tam01/agent35_compile_evidence.json` — layered Roslyn compile evidence.
- `taming/tam01/agent35_prepare_project_windows_selftest.patch` — one-line Windows
  selftest fix.
- `taming/tam01/agent35_HANDOFF_NOTES.md`, `agent35_README.md`,
  `agent35_crosscheck.json`.

## Findings

### Artifacts and bootstrap layout

- Outer artifact zips are nested: outer `taming-unity-export.zip` (269,133,563 B,
  SHA-256 `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`)
  contains inner `taming-unity-export.zip` (266,940,036 B, SHA-256
  `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`); outer
  `taming-scripts.zip` (1,812,178 B, SHA-256
  `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862`) contains
  inner `taming-scripts.zip` (2,137,841 B, SHA-256
  `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40`).
- The inner `taming-scripts.zip` is a **pre-prepare snapshot** (738 extracted files):
  all 25 plugin `.dll.meta` files have `Editor.enabled: 0`, and the three files later
  dropped by prepare are still present (`AssemblyInfo.cs`,
  `UnityEngine.UnityConsentModule.dll` + `.meta`). The export zip is the correct
  project source.
- `prepare_project.py` output: `Prepared UnityProject: 331 scripts, 24 plugin DLLs,
  9 scenes, Unity 6000.0.85f1`; `prepare_project OK: extracted=7136 dropped=3
  plugin_metas_patched=24 library_preserved=False`. It dropped exactly three existing
  files and installed `Assets/Editor/iOSBuild.cs`.
- `prepare_project.py --selftest` fails on Windows: `AssertionError:
  ['Assets\\Plugins\\Test.dll.meta']` (backslash from `os.path.relpath`). The normal
  prepare path succeeds. Agent-35's one-line patch
  (`os.path.relpath(path, project).replace(os.sep, "/")`) makes `--selftest` return
  exit 0 (`selftest OK`); normal prepare is unchanged.
- Original exported `taming/AuxiliaryFiles/GameAssemblies/` has **72 DLLs** including
  original `Assembly-CSharp.dll` (4,066,304 B) and `Assembly-CSharp-firstpass.dll`
  (78,848 B), kept outside git.

### Script and compile blockers (independent counts agree with owner inventory)

- Assembly-CSharp: **331** `.cs` = **34** recovered, **295** `Dummy class.`
  MonoBehaviour stubs, **2** zero-byte empty (`DemoShowcase.cs`,
  `Hstatus2Manager.cs`). Recovered files: **24** with `//IL_` comments, **10**
  without. Assembly-CSharp-firstpass: **8** DOTween module `.cs`; Editor: **1**
  (`iOSBuild.cs`).
- Markers across the 34 recovered files: `/*Error near IL_...*/` **72** in **15**
  files (all stack underflow); `//IL_` comments **946** in **24**; `Method not
  found @` **215** in **16**; `Unmanaged memory load` **512** in **20**; `Invalid
  instruction` **10** in **3**; `Not implemented instruction` **37** in **10**;
  `Unknown call target` **17** in **7**; `Indirect jump` **13** in **9**; `_002Ector(`
  **65** in **14**; `Console.WriteLine(` **844** in **21**;
  `NotSupportedException ex = null` **23** in **8**.
- Layered Roslyn compile probe (Unity 6000.0.85f1 Managed/NetStandard refs +
  24 project plugin DLLs; csc `4.14.0-3.26064.1 (450493a9)`, dotnet `11.0.101`,
  Python `3.12.10`):
  - Raw Assembly-CSharp: **142 errors / 15 files** (`CS1525` 72, `CS1547` 70).
  - Raw firstpass: **2 errors / 1 file** at `DOTweenModuleUI.cs:247`.
  - `iOSBuild.cs`: **0 errors / 6 CS0618 warnings**.
  - Removing 70 stack-underflow `void` lines leaves **2 CS1525** in
    `VoiceReferenceReel.cs` lines 1065/1137.
  - Firstpass after removing its one corrupt line: **236 errors / 8 files**, 44
    warnings (missing closure types, bad casts/generic calls).
  - Replacing 72 IL error tokens with `default`: **70 CS1547** in 15 files; removing
    the resulting 70 `void obj = default;` lines leaves **10 CS0246** in `PlayerData.cs`
    (`ChatState` 1, `XwitterPost` 1) and `PlayerManager.cs` (`MapPlayerData` 8). The
    three names occur once each in original `Assembly-CSharp.dll` metadata.
  - Adding synthetic empty definitions (diagnostic only, **not a fix**) exposes
    **1175 errors / 24 files** + 87 warnings across 22 codes; 40 of the 41 `CS0234`
    errors are `System.Runtime.CompilerServices.Unsafe`.
- Exact lists: `agent35_BLOCKER_MATRIX.md` section 1 and JSON
  `scripts.assembly_csharp.files_by_kind`, `recovered_per_file`, `marker_totals`.

### Metas, GUIDs, plugins, packages, shaders, scenes

- Missing `.cs.meta` **11** (all absent from inner export zip): 9 Assembly-CSharp
  (`ArinTolerance`, `CustomerSlot`, `Dialogue`, `LoadingType`, `LockerData`,
  `LockerType`, `MassagePartProgress`, `PartNeglect`, `PlayerData`), 1 firstpass
  (`DOTweenCYInstruction.cs`), 1 Editor (`iOSBuild.cs`).
- GUID audit: **3,552** metas / **3,552** unique GUIDs, 0 duplicates; **1,690** YAML
  files scanned. Only **2** non-builtin unresolved GUIDs (2 occurrences), both
  `Assets/Scenes/MassageRoom.unity`:
  - `dbbf95a7d8276e45c738f588a71798c2` — component `&1108` on GO `&71` `ActionOrder`.
  - `b59dea4edaf6998877c99268e575505e` — component `&1388` on GO `&308` `Debug`.
  - Three MassageRoom components have `m_Script: {fileID: 0}`: `&1209` GO `&157`
    `Text_Rage (1)`, `&1333` GO `&268` `Text_Rage`, `&1412` GO `&330`
    `Text_Rage (1)`. Builtin unresolved refs: `000...e000` x28, `000...f000` x12.
  - `MassageRoom.unity` MB classification: plugin 345, dummy 128, recovered 5,
    unresolved 2, no_script_ref 3 (total 483).
- Plugins: **24** DLLs, **24** metas after prepare, all `Any.enabled: 1` and
  `Editor.enabled: 1`. Suspicious: `__Generated.dll` (2,048 B, assembly 0.0.0.0,
  type load fails "Bad use of Runtime Impl attribute") and
  `System.Runtime.CompilerServices.Unsafe.dll` (1,536 B, 4.0.0.0, 0 loadable types;
  Unity's `NetStandard/EditorExtensions` copy is 18,024 B). `ConsentModule.dll` +
  `.meta` and firstpass `AssemblyInfo.cs` are dropped by prepare.
- Packages: `Packages/manifest.json` has **31** dependencies, all
  `com.unity.modules.*`; non-module 0; no `packages-lock.json`. Observed gaps:
  URP (pipeline/renderer assets + 40 stubs + plugin DLLs), UI/TMP (UI/TMP DLLs,
  20 `UnityEngine.UI` usings, 1 `TMPro` using, 11 TMP shaders, 32 TMP materials,
  TMP Settings), Input System (DLL 1.20.0.0 + ForUI, actions asset, Both handler),
  Burst/Collections/Mathematics, 2D runtime packages. Exact evidence strings in
  JSON `packages.observed_package_gaps`.
- Shaders/materials: **59/59** shaders contain `DummyShaderTextExporter`: URP/Engine
  40, TextMeshPro 11, Spine 6, Project UI 2 (`UI/HeartSaturation`, `UI/Multiply`).
  **54/54** materials resolve to those stubs: TMP 32, Spine 19, Project UI 2,
  URP 1; unresolved material shader refs 0. Exact material groups in JSON
  `materials.by_shader`.
- Scenes: **9** build scenes enabled and GUID-consistent; per-scene counts in
  `agent35_BLOCKER_MATRIX.md` section 9. Only MassageRoom has unresolved/no-script
  components.
- Raw ProjectSettings: Gamma (`m_ActiveColorSpace: 0`), AutoRotation (all four
  orientations enabled), Both input handlers, `apiCompatibilityLevel: 3`,
  `allowUnsafeCode: 1`, `scriptingBackend: {}`, `applicationIdentifier: {}`,
  `buildNumber: {}`, empty `iOSTargetOSVersionString`, `iPhoneSdkVersion: 0`.
  `iOSBuild.cs` applies the iOS profile at batch time (bundle id
  `com.warumiyo.tamingmassageparlor`, iOS 15.0, landscape-only, IL2CPP, Gamma,
  `NET_Unity_4_8`, Metal) and compiles cleanly in the Roslyn editor probe.

## Changes

- Added `taming/tam01/agent35_inventory.py`, generating
  `agent35_blocker_inventory.json` and `agent35_BLOCKER_MATRIX.md`.
- Added `taming/tam01/agent35_compile_probe.py` and generated
  `agent35_compile_evidence.json`.
- Added `taming/tam01/agent35_prepare_project_windows_selftest.patch`.
- Added `taming/tam01/agent35_HANDOFF_NOTES.md`, `agent35_README.md`,
  `agent35_crosscheck.json` and this report.
- Did not modify owner files (`taming/bootstrap/`, `taming/tam01/BLOCKERS.md`,
  `inventory.json`), `bin/**`, `TASK.md`, board files or other agents' reports.
  Did not commit any game binary, artifact zip, DLL, media or token.

## Verification

Commands and observed results (run on agent-35, Windows, Python 3.12.10):

1. Clean-workdir owner bootstrap (using existing `PROJECT_TOKEN` from environment,
   never printed/persisted), fresh dir `C:\taming-verify-a35` removed first:

   ```powershell
   python C:\taming\owner-tam01\taming\bootstrap\bootstrap.py --workdir C:\taming-verify-a35
   ```

   Result: exit `0`; downloaded and SHA-256-verified both artifacts; CI repo
   `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` verified (5 pinned files);
   `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`;
   `prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24
   library_preserved=False`; post-conditions verified (iOSBuild hash, 24 metas
   Editor-enabled, 0 disabled); `CHECK OK: expected_inventory.json matches expected
   inventory baseline`; `[bootstrap] DONE`. Log:
   `C:\taming\owner_bootstrap_verify.log`, SHA-256
   `efb848d6cda035d4a4c944074126706689f5d3cd27da98762dfdafdd7fcfe79a`.
2. Independent inventory on `C:\taming\UnityProject`:

   ```powershell
   python taming\tam01\agent35_inventory.py C:\taming\UnityProject `
     --out-json taming\tam01\agent35_blocker_inventory.json `
     --out-md taming\tam01\agent35_BLOCKER_MATRIX.md `
     --compile-evidence taming\tam01\agent35_compile_evidence.json
   ```

   Result: `INVENTORY OK: acs=331 (recovered=34 dummy=295 empty=2) firstpass=8
   editor=1 missing_meta=11 shaders=59(stubs=59) materials=54 unresolved_guids=2
   builtin_unresolved=40 scenes=9 plugins=24`.
   Re-running against fresh `C:\taming-verify-a35\UnityProject` produced byte-identical
   JSON (SHA-256 `6ee3e0bc1348973b92f7b7cfe9aa78a8e3dd3d4e14384178ffc0845bd2cf1a02`)
   and Markdown (`94b39f9002ae821a0702eb6aa7faf335619f9d9b0530367ec8f3c830a7c82170`).
   Owner-vs-agent35 counts agree on all overlapping fields (recorded in
   `agent35_crosscheck.json`).
3. Layered Roslyn probe:

   ```powershell
   python taming\tam01\agent35_compile_probe.py `
     --project C:\taming\UnityProject --unity-data C:\Unity6000\Editor\Data `
     --out-dir C:\taming\agent35-compile-repo `
     --out-json taming\tam01\agent35_compile_evidence.json
   ```

   Exit 0 from the harness (compiler invocations intentionally return 1 where
   errors remain). Layer counts: raw ACS 142/15 files; raw firstpass 2/1;
   iOSBuild 0 errors + 6 warnings; after stack-line removal 2/1; firstpass patched
   236/8 + 44 warnings; error-token replacement 70/15; missing types 10/2; synthetic
   stub layer 1175/24 + 87 warnings. Fresh workdir probe gave identical counts and
   codes; only sample diagnostic ordering varied. `python -m py_compile` on both
   scripts returned 0 (`py_compile OK`).
4. Windows selftest patch:

   - Unpatched `python C:\taming\ci-repo\scripts\taming\prepare_project.py --selftest`
     → exit 1, `AssertionError: ['Assets\\Plugins\\Test.dll.meta']`.
   - Patched copy (`C:\taming\patched-prepare\scripts\taming\prepare_project.py`
     with adjacent `iOSBuild.cs`) → `Prepared UnityProject: 0 scripts, 1 plugin DLLs,
     9 scenes, Unity 6000.0.85f1`; `selftest OK`; exit 0.
   - Patch SHA-256 computed in `agent35_crosscheck.json`; upstream prepare unchanged.
5. Unity Editor import, batch compile, IL2CPP, Xcode and iOS/PS4 hardware were
   **not** run; no claim of Unity compile or build success is made.

Failures encountered: upstream `prepare_project.py --selftest` on Windows (fixed
patch delivered); an earlier ad-hoc material mapping script mishandled `.shader`
suffixes and was discarded — authoritative results come from
`agent35_inventory.py` / `agent35_crosscheck.json` (54/54 materials resolved to stub
shaders, 0 unresolved). Fleet-chat reads occasionally block/background on this RDP;
messages posted successfully.

## Handoff / Next steps

- **tam02**: use the 15-file/72-placeholder list, layered Roslyn layers and exact
  per-file markers to recover/repair scripts; do not ship stripped lines or synthetic
  `ChatState`/`XwitterPost`/`MapPlayerData` stubs as fixes. Also address corrupted
  firstpass DOTween modules (2 raw errors → 236/8 after line removal) or replace
  them with clean upstream modules.
- **tam03**: use marker signature (946 IL comments/24 files, 215 method-not-found/16,
  512 unmanaged loads/20, 295 Dummy + 2 empty) to validate Cpp2IL/ILSpy pipeline
  improvements; re-run `agent35_inventory.py` and probe after regeneration.
- **tam04**: fix 11 missing `.cs.meta`, reconcile package/UPM vs loose DLLs
  (URP, UI/TMP, Input System, Burst/Collections/Mathematics, 2D), inspect
  `__Generated.dll` and `Unsafe.dll`, and apply raw ProjectSettings/iOS profile
  decisions. MassageRoom unresolved GUIDs are components `&1108` (GO `&71`
  `ActionOrder`, guid `dbbf95a7d8276e45c738f588a71798c2`) and `&1388` (GO `&308`
  `Debug`, guid `b59dea4edaf6998877c99268e575505e`), plus three `Text_Rage`
  no-script components.
- **tam05**: restore 59 stub shaders (40 URP/Engine, 11 TMP, 6 Spine, 2 custom project
  UI) and verify all 54 materials; coordinate scene GUID decisions with tam04.
- **tam06**: owner `taming/bootstrap/bootstrap.py` clean run passed; apply
  `agent35_prepare_project_windows_selftest.patch` upstream, keep pinned hashes, and
  use `agent35_inventory.py`/`agent35_crosscheck.json` as independent validation
  before Unity batch compilation. Full details in
  `taming/tam01/agent35_HANDOFF_NOTES.md`.
- Shared prepared project: `C:\taming\UnityProject` (and fresh
  `C:\taming-verify-a35\UnityProject`) on agent-35 via `ssh agent-35`; binaries stay
  outside git. Commit/report delivered on helper branch `agent-35/help-tam01`.
