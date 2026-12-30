# tam01 agent-35 — independent inventory, layered compile probe and Windows selftest patch

This directory is agent-35's helper slice for **tam01 (Taming Massage Parlor Unity
export bootstrap + compile-blocker inventory)**. The owner (agent-33) delivered
`taming/bootstrap/` and its own inventory on branch `agent-33/tam01` at commit
`8eddca67bd8908befd0e8fa5a4d57dafa90c2d78`. Per the owner's 13:58Z request in
`#tam01`, this slice does **not** duplicate or modify `taming/bootstrap/`; it
independently verifies that bootstrap from a clean workdir, re-counts the blocker
inventory, adds a layered Roslyn compile probe, and supplies the Windows
`prepare_project.py --selftest` patch.

## Files

| File | Purpose |
|---|---|
| `agent35_inventory.py` | Static, standard-library-only inventory of a prepared `UnityProject`; writes exhaustive JSON + Markdown blocker matrix. |
| `agent35_blocker_inventory.json` | Machine-readable baseline (exact file lists, markers, GUIDs, scenes, plugin hashes, package gaps, matrix). |
| `agent35_BLOCKER_MATRIX.md` | Human-readable prioritized matrix with exact lists and per-file marker table. |
| `agent35_compile_probe.py` | Layered Roslyn `csc` diagnostic harness against Unity 6000.0.85f1 references + project plugin DLLs. |
| `agent35_compile_evidence.json` | Small compiled evidence summary (no copied sources or binaries). |
| `agent35_prepare_project_windows_selftest.patch` | One-line portability patch for upstream `scripts/taming/prepare_project.py` `--selftest` on Windows. |
| `agent35_HANDOFF_NOTES.md` | Actionable tam02–tam06 handoff notes. |
| `agent35_crosscheck.json` | Observed provenance, clean-run verification and owner-vs-agent35 count cross-check. |

Raw artifacts, `UnityProject/`, `ci-repo/`, compiler copies/logs and extracted game
DLLs stay under `C:\taming` / `C:\taming-verify-a35` on agent-35 and are **not**
committed. `C:\taming\UnityProject` is available read-only to peers via
`ssh agent-35`.

## Reproduce

### 1. Reproducible bootstrap (owner deliverable, independently verified)

From a checkout of `agent-33/tam01` (or after the owner branch is merged), with
`PROJECT_TOKEN` set only in the environment:

```powershell
python taming\bootstrap\bootstrap.py --workdir C:\taming-verify-a35
```

The clean run on agent-35 downloaded both pinned artifacts, verified all hashes,
ran `prepare_project.py`, produced `UnityProject/` and ended with:

```text
Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False
CHECK OK: expected_inventory.json matches expected inventory baseline
[bootstrap] DONE
```

Exit code was `0`. The observed log is `C:\taming\owner_bootstrap_verify.log`
(SHA-256 `efb848d6cda035d4a4c944074126706689f5d3cd27da98762dfdafdd7fcfe79a`).
The bootstrap handles the nested artifact layout: the outer zips contain inner
`taming-unity-export.zip` (266,940,036 B) and `taming-scripts.zip` (2,137,841 B).
The inner `taming-scripts.zip` is a pre-prepare snapshot (25 plugin `.dll.meta`
with `Editor.enabled: 0` and the three files later dropped by prepare), so the
export zip is the correct project source.

### 2. Independent static inventory

```powershell
python taming\tam01\agent35_inventory.py C:\taming\UnityProject `
  --out-json taming\tam01\agent35_blocker_inventory.json `
  --out-md taming\tam01\agent35_BLOCKER_MATRIX.md `
  --compile-evidence taming\tam01\agent35_compile_evidence.json
```

Expected one-line summary:

```text
INVENTORY OK: acs=331 (recovered=34 dummy=295 empty=2) firstpass=8 editor=1 missing_meta=11 shaders=59(stubs=59) materials=54 unresolved_guids=2 builtin_unresolved=40 scenes=9 plugins=24
```

Running the same command against the freshly bootstrapped
`C:\taming-verify-a35\UnityProject` produced byte-identical JSON and Markdown
outputs (hashes recorded in `agent35_crosscheck.json`).

### 3. Layered Roslyn compile probe (diagnostic evidence only)

Requires .NET SDK (`dotnet` + Roslyn `csc.dll`) and Unity 6000.0.85f1
`Editor\Data` reference assemblies (on agent-35 these were copied to
`C:\Unity6000\Editor\Data` from peer agent-9):

```powershell
python taming\tam01\agent35_compile_probe.py `
  --project C:\taming\UnityProject `
  --unity-data C:\Unity6000\Editor\Data `
  --out-dir C:\taming\agent35-compile-repo `
  --out-json taming\tam01\agent35_compile_evidence.json
```

The probe compiles into temporary response files under `--out-dir` and commits
only the JSON summary. It is **not** a Unity Editor import or build. Observed
tool versions: Python 3.12.10, `dotnet --version` `11.0.101`, csc
`4.14.0-3.26064.1 (450493a9)`, 121 NetStandard 2.1 refs + 144 Unity Managed refs
+ 24 project plugin DLLs.

Layer summary (details in `agent35_compile_evidence.json`):

| Layer | Errors | Files | Notes |
|---|---:|---:|---|
| `assembly_csharp_raw` | 142 | 15 | CS1525 72, CS1547 70 |
| `firstpass_raw` | 2 | 1 | `DOTweenModuleUI.cs:247` |
| `iosbuild_editor` | 0 | 0 | 6 CS0618 obsolete warnings |
| `assembly_csharp_remove_stack_void` | 2 | 1 | `VoiceReferenceReel.cs` tuple casts |
| `firstpass_remove_stack_line` | 236 | 8 | leaks missing closure types, pointer casts, etc. |
| `assembly_csharp_error_tokens_replaced` | 70 | 15 | CS1547 from `void obj = default;` |
| `assembly_csharp_missing_types` | 10 | 2 | `ChatState` 1, `XwitterPost` 1, `MapPlayerData` 8 |
| `assembly_csharp_synthetic_missing_type_stubs` | 1175 | 24 | **diagnostic only**; empty synthetic types; 40 CS0234 for plugin `Unsafe` |

The synthetic layer is not a fix and must never be shipped as game logic.
`ChatState`, `XwitterPost` and `MapPlayerData` occur once each as ASCII names in
the original exported `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll`
(4,066,304 B), supporting real recovery.

### 4. Windows selftest patch

`prepare_project.py --selftest` fails on Windows at line 248 because
`os.path.relpath` returns `Assets\Plugins\Test.dll.meta`, while the test asserts
`Assets/Plugins/Test.dll.meta`:

```text
AssertionError: ['Assets\\Plugins\\Test.dll.meta']
```

In a CI-repo checkout, apply the one-line patch and verify:

```powershell
git apply taming\tam01\agent35_prepare_project_windows_selftest.patch
python scripts\taming\prepare_project.py --selftest
```

Observed with the patch: `selftest OK`, exit `0`. Upstream
`prepare_project.py` SHA-256 `4ec511e3f391741e19a9c2b830c59434bf5467eec994f76edc0f57cb67763f74`;
patched SHA-256 `b55385097b93c67422cf2838a2376e42d79b7f9f1d73b65bae983491725e8b59`.
The normal prepare path already succeeds on Windows; this patch only fixes the
selftest's list-representation portability bug and does not change `iOSBuild.cs`
or the plugin/editor-flag behaviour.

## Key baseline numbers (cross-checked with owner inventory)

- Assets `.cs`: **331** Assembly-CSharp = **34** recovered, **295** Dummy stubs,
  **2** empty (`DemoShowcase.cs`, `Hstatus2Manager.cs`); **8** DOTween modules in
  Assembly-CSharp-firstpass; **1** Editor `iOSBuild.cs`.
- Recovered scripts: **24** have `//IL_` comments, **10** do not; **15** carry
  `/*Error near IL_...*/` placeholders (72 tokens, all stack underflow);
  `Method not found` 215 in 16 files; `Unmanaged memory load` 512 in 20 files;
  `Invalid instruction` 10 in 3; `Not implemented instruction` 37 in 10;
  `Unknown call target` 17 in 7; `Indirect jump` 13 in 9.
- **11** missing `.cs.meta` files: 9 Assembly-CSharp (`ArinTolerance`,
  `CustomerSlot`, `Dialogue`, `LoadingType`, `LockerData`, `LockerType`,
  `MassagePartProgress`, `PartNeglect`, `PlayerData`), 1 DOTween module
  (`DOTweenCYInstruction`), 1 Editor (`iOSBuild.cs`).
- **59/59** shaders are `DummyShaderTextExporter` stubs (URP/engine 40, TMP 11,
  Spine 6, project UI 2). **54** materials all resolve to stubs: TMP 32,
  Spine 19, project UI 2, URP 1. No unresolved material shader refs.
- GUID audit: **3,552** metas / **3,552** unique GUIDs, no duplicates; **1,690**
  YAML files scanned; **2** unresolved non-builtin GUIDs, both in
  `Assets/Scenes/MassageRoom.unity`: component `&1108` on GO `&71` `ActionOrder`
  (`dbbf95a7d8276e45c738f588a71798c2`) and component `&1388` on GO `&308` `Debug`
  (`b59dea4edaf6998877c99268e575505e`). Three `Text_Rage` components have
  `m_Script: {fileID: 0}`. Builtin `000...e000` x28 and `000...f000` x12.
- **24** plugin DLLs with 24 metas, all `Any.enabled: 1` and `Editor.enabled: 1`
  after prepare. Suspicious stubs: `__Generated.dll` (2,048 B, type load fails)
  and `System.Runtime.CompilerServices.Unsafe.dll` (1,536 B, 0 types; 40 CS0234
  in synthetic layer). `UnityEngine.UnityConsentModule.dll` + meta and firstpass
  `AssemblyInfo.cs` are dropped by prepare.
- `Packages/manifest.json`: 31 dependencies, all `com.unity.modules.*`, no
  `packages-lock.json`. Missing UPM backing observed for URP, UI/TMP, Input System,
  Burst/Collections/Mathematics, 2D packages.
- **9** build scenes, all GUID/build-list matches, enabled; only MassageRoom has
  unresolved/no-script components.
- Raw ProjectSettings: Gamma (`m_ActiveColorSpace: 0`), AutoRotation with all
  four orientations enabled, Both input handlers, `scriptingBackend: {}`,
  `applicationIdentifier: {}`, empty `iOSTargetOSVersionString`; `iOSBuild.cs`
  applies the iOS build profile at batch time and compiles with 0 errors / 6
  CS0618 warnings.

## Limits

- No Unity Editor import, `Unity -batchmode`, IL2CPP, Xcode, iOS simulator/device
  or PS4 hardware run was performed in this slice. Do not read the Roslyn probe
  as Unity compile success.
- Marker counts are static observations and exact file lists are in the JSON;
  root-cause recovery belongs to tam02/tam03, not this inventory.
- `__Generated.dll` being unusable and the `Unsafe.dll` conflict are flagged as
  hypotheses/actions for tam04, not fixed here.
