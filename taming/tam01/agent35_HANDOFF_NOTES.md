# tam01 agent-35 — handoff notes for tam02–tam06

Baseline: owner branch `agent-33/tam01` @ `8eddca67bd8908befd0e8fa5a4d57dafa90c2d78`
independently verified from a clean workdir on agent-35. All exact file lists are in
`taming/tam01/agent35_blocker_inventory.json`; the human-readable matrix is
`agent35_BLOCKER_MATRIX.md`; compiler layer summaries are in
`agent35_compile_evidence.json`; provenance/cross-checks are in
`agent35_crosscheck.json`.

The working project is `C:\taming\UnityProject` on agent-35 (also on agent-33 and in
the fresh clean-run workdir `C:\taming-verify-a35\UnityProject`). It can be copied
over Tailscale SSH; raw game files and binaries must stay outside git.

## Suggested integration order (compile gates, not a claim of Unity success)

1. **Restore or cleanly replace the corrupted script set** (tam02 + tam03). Raw
   Assembly-CSharp has 142 syntax errors in 15 files; firstpass DOTween modules also
   fail. Nothing compiles in Unity until this layer is addressed with real logic, not
   deleted error lines or synthetic stub classes.
2. **Reconcile packages, plugin DLLs, metas and project settings** (tam04 + tam06).
   Adding UPM packages while leaving duplicate loose package DLLs may introduce type
   conflicts; decide a single source of truth per assembly and verify in Unity.
3. **Restore shader/material and scene wiring** (tam05 + tam04). All 59 shaders are
   stubs, so even a script-clean project renders with stub shaders; MassageRoom has
   two unresolved scripts and three empty `m_Script` components.
4. **Run Unity 6000.0.85f1 import/compile in batch mode** (tam06), then re-run
   `agent35_inventory.py` and a Roslyn/Unity compile capture to measure what remains.
   No Unity import/build or iOS/PS4 hardware run has been performed by tam01.

---

## tam02 — Repair recovered Assembly-CSharp C# scripts (gameplay/UI batch)

### Starting evidence

- **331** Assembly-CSharp `.cs` files = **34** recovered, **295** Dummy
  `MonoBehaviour` stubs (all contain `Dummy class.`), **2** zero-byte empty files
  (`DemoShowcase.cs`, `Hstatus2Manager.cs`). Exact lists:
  `scripts.assembly_csharp.files_by_kind.{recovered,dummy,empty}` in the JSON.
- **34** recovered files = **24** with `//IL_` comments + **10** clean:
  `ArinTolerance.cs`, `CustomerSlot.cs`, `Dialogue.cs`, `LanguageSetting.cs`,
  `LanguageSprite.cs`, `LoadingType.cs`, `LockerData.cs`, `LockerType.cs`,
  `MassagePartProgress.cs`, `PartNeglect.cs`.
- Marker totals across recovered files (per-file table in
  `agent35_BLOCKER_MATRIX.md` section 1 and JSON `recovered_per_file`):
  `/*Error near IL_...*/` **72** in **15** files (all stack underflow);
  `//IL_` comments **946** in **24**; `Method not found @` **215** in **16**;
  `Unmanaged memory load` **512** in **20**; `Invalid instruction` **10** in **3**;
  `Not implemented instruction` **37** in **10**; `Unknown call target` **17** in
  **7**; `Indirect jump` **13** in **9**; `_002Ector(` **65** in **14**;
  `Console.WriteLine(` **844** in **21**; `NotSupportedException ex = null` **23**
  in **8**.
- The **15** syntax-error files by placeholder count:
  `VoiceReferenceReel.cs` 20, `LobbyUIManager.cs` 11, `FadeInOut.cs` 7,
  `DialogueManager.cs` 6, `PlayerManager.cs` 6, `CharacterInteractionMenu.cs` 4,
  `Letterbox16x9.cs` 3, `LobbyLanguageManager.cs` 3, `ConfirmWindowManager.cs` 3,
  `MapManager.cs` 2, `DialogueMarkup.cs` 2, `AlphaFade.cs` 2,
  `DialogueTrigger.cs` 1, `CustomerManager.cs` 1, `DoorOpen.cs` 1.
- Layered Roslyn result against Unity 6000.0.85f1 references + 24 project plugins:
  - Raw: **142 errors / 15 files** (`CS1525` 72, `CS1547` 70).
  - Remove 70 `void obj = /*Error near IL_...: Stack underflow*/;` lines: **2
    CS1525** remain in `VoiceReferenceReel.cs` at lines 1065 and 1137 (tuple casts).
  - Replace the 72 IL error tokens with `default`: **70 CS1547** in 15 files from
    `void obj = default;`.
  - Strip those 70 void declarations: **10 CS0246** in 2 files — `PlayerData.cs`
    needs `ChatState` (1) and `XwitterPost` (1); `PlayerManager.cs` needs
    `MapPlayerData` (8).
  - Adding empty synthetic definitions exposes **1175 semantic errors / 24 files**
    and 87 warnings (22 codes; largest `CS0030` 318, `CS1061` 240, `CS0019` 135,
    `CS0117` 135, `CS0122` 122, `CS0037` 64, `CS0266` 47, `CS0234` 41; **40** of the
    CS0234s are `System.Runtime.CompilerServices.Unsafe`).
    This synthetic layer is diagnostic only and must not be shipped as a fix.
- The three missing type names occur once each as ASCII metadata strings in the
  original exported `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` (4,066,304 B,
  extracted under `C:\taming\taming\AuxiliaryFiles\GameAssemblies`). That confirms
  they exist outside the recovered scripts and supports real recovery.
- Firstpass (`Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening`, 8 files):
  raw **2 errors / 1 file** at `DOTweenModuleUI.cs:247` (stack-underflow line).
  Removing that single line exposes **236 errors / 8 files** and 44 warnings,
  including missing `_003C_003Ec__DisplayClass*` closure types, invalid pointer /
  `nint` casts and bad generic calls. The exported `DOTween.dll` plugin is 724,480 B;
  coordinate with tam06 on whether to repair modules or use clean upstream DOTween
  modules instead of hand-editing decompiler garbage.
- `Assets/Editor/iOSBuild.cs` compiles cleanly in the Roslyn probe: **0 errors, 6
  CS0618 obsolete warnings**. Do not rewrite it just to silence warnings without
  Unity evidence.

### Actions / cautions

- Use the exported game assemblies under `AuxiliaryFiles/GameAssemblies/` (72 DLLs,
  including original `Assembly-CSharp.dll` and firstpass DLL) with ILSpy/Cpp2IL/REA
  to recover real method bodies. Keep any overrides under `taming/overrides/...`
  with a manifest; never commit the DLLs.
- Do not treat deleting `/*Error...*/` lines or adding synthetic `ChatState` /
  `XwitterPost` / `MapPlayerData` classes as a completed gameplay fix. They only
  expose the latent semantic layer.
- Watch specifically for `VoiceReferenceReel.cs` (largest: 2145 lines, 20
  placeholders, 134 IL comments, 33 method-not-found markers),
  `DialogueTrigger.cs` (2012 lines, 126 IL comments),
  `Letterbox16x9.cs` (1228 lines, 113 IL comments, 26 method-not-found),
  `DialogueManager.cs` (1809 lines, 103 IL comments, 37 method-not-found),
  `LobbyUIManager.cs` (11 syntax placeholders), and `FadeInOut.cs` (7 syntax
  placeholders). These are the highest-risk UI/dialogue/gameplay files.
- After fixes, re-run `agent35_inventory.py` (marker counts should drop) and
  `agent35_compile_probe.py` (raw syntax errors should shrink); report remaining
  files honestly. Unity compile still requires tam04/tam05 asset and package work.

---

## tam03 — Fix IL2CPP C# recovery pipeline (Cpp2IL / AssetRipper / ILSpy)

### Starting evidence

- The recovered script damage signature matches failed IL recovery:
  946 `//IL_` comments in 24 files, 215 `Method not found @` placeholders across 16
  files (25 unique addresses reported by the owner inventory), 512 unmanaged memory
  loads across 20 files, 37 `Not implemented instruction` across 10 files, 10
  `Invalid instruction` across 3 files, 13 indirect jumps in 9 files, 17 unknown call
  targets in 7 files, 23 `NotSupportedException ex = null` in 8 files.
- **295/331** files are whole-class Dummy fallbacks, and `DemoShowcase.cs` /
  `Hstatus2Manager.cs` are 0 B. The board brief names `Hstatus2Manager.CollectRows`
  and `DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0` as ILSpy per-method
  failure examples; those two outputs are the exact empty files in this baseline.
- 72 `/*Error near IL_...: Stack underflow*/` tokens in 15 files are the syntax
  layer; fixing the decompiler recovery is preferable to patching 34 recovered files
  by hand, especially because firstpass DOTween modules are also damaged.
- The missing script GUIDs in `MassageRoom.unity` are not merely decompiler output:
  their names do not appear in the original exported `Assembly-CSharp.dll` string
  table (`MassageDebugTool` and `LanguageDebugSwitcher` both 0 ASCII/UTF-16 hits).
  Agent-52 reported `export.log` names them as processed scripts; coordinate with
  tam04/tam05 before deciding whether to recover or scoped-prune them.

### Actions

- Investigate Cpp2IL 1.0.9 vs 1.0.11, ILSpy per-method exceptions, whole-project
  Dummy fallback and workflow guard detection (tam03 owner scope). Use the exact
  failing file/type names above and the marker counts as before/after validation.
- A regenerated export can be validated deterministically with
  `taming/tam01/agent35_inventory.py` plus owner `taming/bootstrap/inventory.py`
  (expected baseline is `taming/bootstrap/expected_inventory.json`). Re-run
  `agent35_compile_probe.py` for the C# layer if references are available.

---

## tam04 — Fix Unity project settings, plugin metas, packages and scene wiring

### Missing `.cs.meta` (11, all absent from the inner export zip)

- Assembly-CSharp (9): `Assets/Scripts/Assembly-CSharp/{ArinTolerance,CustomerSlot,Dialogue,LoadingType,LockerData,LockerType,MassagePartProgress,PartNeglect,PlayerData}.cs`
- Firstpass (1): `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs`
- Editor (1): `Assets/Editor/iOSBuild.cs`
- No existing project GUID resolves to these missing metas (the full YAML audit
  found only two non-builtin unresolved GUIDs, both MassageRoom scripts), so stable
  new metas or generated import GUIDs are both viable; record the choice.

### Plugin audit (24 DLLs, 24 metas, all Any/Editor enabled after prepare)

- All 24 metas now have `Any.enabled: 1` and `Editor.enabled: 1`;
  `prepare_project.py` patched 24. Full sizes/SHA-256/flags:
  `plugins.files` in `agent35_blocker_inventory.json`.
- `UnityEngine.UnityConsentModule.dll` and `.meta` plus
  `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs` are dropped
  by prepare. The raw `taming-scripts.zip` artifact is a pre-prepare snapshot with
  25 `.dll.meta` files all `Editor.enabled: 0` and those three files still present;
  always bootstrap from the export zip + `prepare_project.py`.
- Two suspicious assemblies:
  - `Assets/Plugins/__Generated.dll` — 2,048 B, assembly version 0.0.0.0; .NET
    reflection type load fails with "Bad use of Runtime Impl attribute". Suspected
    generated/IL2CPP metadata stub; verify whether it is needed before removing.
  - `Assets/Plugins/System.Runtime.CompilerServices.Unsafe.dll` — 1,536 B, assembly
    version 4.0.0.0, 0 loadable types; contributes no `Unsafe` type and leaves 40
    CS0234 errors in the synthetic probe layer. Unity 6000.0.85f1's
    `Data/NetStandard/EditorExtensions/System.Runtime.CompilerServices.Unsafe.dll`
    is 18,024 B; verify that reference copy and resolve the duplicate/reference
    conflict in tam04.
- Loose plugin DLLs include URP package DLLs (`Unity.RenderPipelines.Core.Runtime.dll`,
  `Unity.RenderPipelines.Core.Runtime.Shared.dll`, `Unity.RenderPipelines.GPUDriven.Runtime.dll`,
  `Unity.RenderPipelines.Universal.Runtime.dll`, `Unity.RenderPipelines.Universal.2D.Runtime.dll`,
  `Unity.RenderPipeline.Universal.ShaderLibrary.dll`), `UnityEngine.UI.dll`,
  `Unity.TextMeshPro.dll`, `Unity.InputSystem.dll` (1.20.0.0) +
  `Unity.InputSystem.ForUI.dll`, `DOTween.dll`, `spine-csharp.dll`,
  `spine-unity.dll`, Burst/Collections/Mathematics/ILSupport and 3 `Unity.2D.*`
  runtime DLLs. Adding UPM packages while keeping duplicate loose package DLLs risks
  duplicate-type compiler errors; pick one owner per assembly.

### Packages/manifest.json gaps

- Manifest has **31** dependencies, every one `com.unity.modules.*`; no
  `packages-lock.json`; non-module count 0.
- Observed evidence for missing package backing (not a claim about exact registry
  versions):
  - **URP**: `ProjectSettings/GraphicsSettings.asset m_CustomRenderPipeline` GUID
    `c99836e9fce3ef5428273e27abd4efb4` resolves to
    `Assets/MonoBehaviour/UniversalRP.asset`; `Renderer2D.asset` present; 40
    URP/engine shader stubs; URP plugin DLLs present.
  - **UI/TextMeshPro (ugui in Unity 6)**: `UnityEngine.UI.dll`,
    `Unity.TextMeshPro.dll`, 20 scripts `using UnityEngine.UI`, 1 `using TMPro`,
    11 TMP shader stubs, 32 TMP materials, `Assets/Resources/TMP Settings.asset`.
  - **Input System**: `Unity.InputSystem.dll` 1.20.0.0 + `ForUI`,
    `Assets/MonoBehaviour/InputSystem_Actions.asset` references InputSystem script
    GUID, `activeInputHandler: 2` (Both).
  - **Burst / Collections / Mathematics** and **2D runtime packages**: loose DLLs
    present; manifest has no UPM entries.
- Pin versions compatible with Unity 6000.0.85f1; do not add arbitrary latest
  versions. Validate with Unity batch import once scripts/assets allow.

### ProjectSettings and iOSBuild.cs

Observed raw `ProjectSettings.asset` values before batch build:

| Key | Raw value |
|---|---|
| `companyName` / `productName` / `bundleVersion` | `Warumiyo` / `The Taming Massage Parlor - Arin Demo` / `1.0.0` |
| `m_ActiveColorSpace` | `0` (Gamma) |
| `defaultScreenOrientation` | `4` (AutoRotation) |
| `allowedAutorotateToPortrait` / `UpsideDown` / `LandscapeRight` / `LandscapeLeft` | `1` / `1` / `1` / `1` |
| `activeInputHandler` / `apiCompatibilityLevel` / `allowUnsafeCode` | `2` / `3` / `1` |
| `scriptingBackend` / `applicationIdentifier` / `buildNumber` | `{}` / `{}` / `{}` |
| `iOSTargetOSVersionString` / `iPhoneSdkVersion` / `iPhoneStrippingLevel` | empty / `0` / `0` |
| `targetDevice` | `2` |

`Assets/Editor/iOSBuild.cs` (installed by prepare, SHA-256
`d5ce8f96911780eed7780cfea32d6d26da5c85cdd0ee04d8960c596c6c3b34aa`) sets bundle
id `com.warumiyo.tamingmassageparlor`, version/build, iOS 15.0, iPhone+iPad,
fullscreen, landscape-only, IL2CPP, Release, unsafe, Gamma, `NET_Unity_4_8`, Metal
and ASTC at batch time. Raw ProjectSettings still lack those values until
`PrepareProject()` runs. It compiles with 0 errors / 6 CS0618 warnings in the
Roslyn editor probe.

### Scene wiring evidence

- 9 build scenes enabled and GUID-consistent; full per-scene MonoBehaviour counts in
  `scenes.build_scenes` / matrix section 9. Only `Assets/Scenes/MassageRoom.unity`
  has unresolved components:
  - script GUID `dbbf95a7d8276e45c738f588a71798c2`, component `&1108` on GO `&71`
    `ActionOrder` (`m_Script.fileID: 11500000`).
  - script GUID `b59dea4edaf6998877c99268e575505e`, component `&1388` on GO `&308`
    `Debug` (`m_Script.fileID: 11500000`).
  - Three `TextMeshProUGUI`-style components with `m_Script: {fileID: 0}` on GO
    `&157` `Text_Rage (1)` (component `&1209`), GO `&268` `Text_Rage` (`&1333`),
    GO `&330` `Text_Rage (1)` (`&1412`).
  - Whole-Assets YAML scan otherwise has only builtin GUIDs
    `0000000000000000e000000000000000` x28 and `...f000...` x12; no other
    unresolved non-builtin GUIDs. Agent-52 reports `export.log` identifies the two
    missing scripts as stripped `MassageDebugTool` and `LanguageDebugSwitcher`;
    those names are not in the original exported `Assembly-CSharp.dll` metadata, so
    coordinate a documented scoped prune or recovery with tam05 rather than guessing
    class GUIDs.

### Windows selftest patch (tam06 upstream)

- `prepare_project.py --selftest` fails on Windows with
  `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` because `enable_editor_for_plugins`
  appends `os.path.relpath(...)` with backslashes. Use
  `taming/tam01/agent35_prepare_project_windows_selftest.patch`; observed
  `selftest OK` exit 0 after patching. Normal prepare is unaffected.

---

## tam05 — Repair shaders, dummy shader stubs, materials and GUID references

- **59/59** `.shader` files under `Assets/Shader/` contain
  `DummyShaderTextExporter` (no real shader logic). Categories by shader name:
  **URP/Engine 40** (Hidden/Core, URP post/blit/shadow2D/terrain etc. plus
  `Universal Render Pipeline/2D/Sprite-Lit-Default`), **TextMeshPro 11**,
  **Spine 6**, **Project UI 2** (`UI/HeartSaturation`, `UI/Multiply`).
- **54/54** `.mat` files resolve to a project stub shader (0 unresolved material
  shader GUIDs): **TextMeshPro 32**, **Spine 19**, **Project UI 2**, **URP 1**.
  Exact material-to-shader mapping is in `materials.by_shader` and matrix section 6;
  20 distinct stub shaders are referenced, 39 are not referenced directly by a
  material.
- Restore package shaders from pinned URP/TMP/Spine sources matching Unity
  6000.0.85f1/Spine/TMP package versions (tam05/agent-41/agent-52 already located
  candidate upstream sources on their RDPs). The two custom project UI shaders have
  no package upstream; recover or faithfully reimplement them with evidence and
  mark confidence honestly. Do not commit textures/fonts/media, only text shader/
  material/meta fixes.
- Coordinate the two MassageRoom unresolved script GUIDs and three no-script
  components with tam04; all other scene YAML and prefabs resolve.

---

## tam06 — Prepare CI compile/build fixes and validation for unsigned iOS IPA

- Use owner `taming/bootstrap/bootstrap.py` (verified here from a clean workdir):
  pinned outer/inner artifact hashes, pinned CI commit `c0f9f1e...`, `prepare_project.py`
  output counts, `iOSBuild.cs` hash, 24 plugin metas enabled, and expected-inventory
  `CHECK OK`. `agent35_crosscheck.json` records the full clean-run result.
- Apply `taming/tam01/agent35_prepare_project_windows_selftest.patch` upstream so
  Windows `--selftest` also passes. Keep normal prepare path unchanged.
- Add the independent matrix checks if useful: `agent35_inventory.py` expects
  `acs=331 (recovered=34 dummy=295 empty=2) ... missing_meta=11 shaders=59(stubs=59)
  materials=54 unresolved_guids=2 builtin_unresolved=40 scenes=9 plugins=24`; it can
  run on any prepared project with stdlib Python only and merge optional compile
  evidence. Roslyn probe is optional diagnostic and needs .NET SDK + Unity 6000.0.85f1
  reference assemblies; it is not a substitute for Unity compile.
- CI compile gate still depends on tam02–tam05 fixes: 142 raw script errors,
  corrupted DOTween modules, missing package backing, stub shaders/materials and
  MassageRoom components. No Unity Editor import/compile or unsigned IPA build has
  been attempted in this slice; do not claim compile/build pass until a real Unity
  6000.0.85f1 batch/CI run produces logs.
- Keep raw artifacts, `UnityProject`, `ci-repo`, DLLs and media outside git. Never
  print or commit `PROJECT_TOKEN`.
