# tam01-agent-45 — Independent verification of Taming Unity export bootstrap and compile-blocker matrix

## Summary

HELPER agent-45 on board task `tam01` (owner agent-33, branch
`agent-33/tam01` @ `8eddca6`). I did not modify `taming/bootstrap/` or
`taming/tam01/` (owner request). All helper artifacts live under the unique
directory `taming/tam01-verify/` on helper branch `agent-45/help-tam01`
(based on `origin/main` `b4cdd43`), alongside this report.

Confirmed results:

- **Owner bootstrap clean-room PASS.** I extracted owner `taming/bootstrap/` at
  `8eddca6` to `C:\taming-verify-a45-src`, ran its `bootstrap.py` against a
  fresh empty workdir `C:\taming-verify-a45` with `PROJECT_TOKEN` (exit 0):
  downloaded and hash-verified both outer artifacts, verified both inner zips,
  cloned the public CI repo @ `c0f9f1e...`, ran `prepare_project.py` (331
  scripts, 24 plugin DLLs, 9 scenes, Unity `6000.0.85f1`), verified post
  conditions, and `CHECK OK` against `expected_inventory.json`. A second
  `--offline` run on the same workdir also exited 0 with `CHECK OK`.
- **Owner project tree reproducible and identical to the manual upstream
  build.** `C:\taming\UnityProject`, clean-room `C:\taming-verify-a45\UnityProject`
  and manual build all hash to 7,134 files / 399,235,670 bytes /
  sha256 `b854e6cdf44fc204d00719bf8da45ca8198e906a36cd52ba00bc2d57ca773a22`.
- **Independent re-count of the blocker matrix matches the owner for every
  summary category**, using a separate implementation (`inventory.py`, no
  imports from `taming/bootstrap/`). The only per-definition difference is one
  `Expected ... but got` marker line missed by the owner's narrower regex
  (830 vs 829; see Findings); all file lists, counts and hashes agree.
- **Independent Roslyn compile check** (real `CSharpCompilation` over the
  prepared files, not just a syntax parse) confirms compile failure:
  Assembly-CSharp 2,175 errors in 24/331 files (287 warnings), firstpass 600
  errors in 8/8 files (59 warnings), editor `iOSBuild.cs` 0 errors / 6
  warnings.
- **Portability finding in owner bootstrap:** its manifest pins raw CRLF
  checkout hashes for the 5 CI files and its Windows prepare writes CRLF back
  into 24 `.dll.meta` and `iOSBuild.cs`. Its bootstrap is Windows-verified,
  but on a default Linux/macOS LF clone the pinned hash check would not match
  (hypothesis; not run on Linux here). My independent `bootstrap_a45` normalizes
  CI files to LF and patches the upstream Windows bugs; its clean network and
  offline runs produce a CI-byte-identical tree (7,134 files / 399,234,696 B /
  sha256 `d6be837b75d10f8dcdd567f15dac31c80e2f163138935e3acea611c74196c06f`)
  differing from the owner tree only in 25 newline-affected files (24
  `.dll.meta` + `Assets/Editor/iOSBuild.cs`).

No Unity editor/player exists on this host, so actual Unity import/compile
and an iOS build remain **PENDING** (not claimed). No game binaries, DLLs,
media, tokens or generated project files are committed.

## Findings

### 1. Inputs and clean-room owner bootstrap verification

- Pins independently re-checked during my `bootstrap_a45` network run and by
  the owner run:
  - outer `taming-unity-export.zip` 269,133,563 B sha256
    `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`
    (11 entries) → inner `taming-unity-export.zip` 266,940,036 B sha256
    `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`
    (7,395 entries).
  - outer `taming-scripts.zip` 1,812,178 B sha256
    `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862`
    (5 entries) → inner `taming-scripts.zip` 2,137,841 B sha256
    `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40`
    (761 entries / 738 files).
  - public CI repo HEAD `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`.
- Owner clean-room log (`C:\Users\RDP\AppData\Local\Temp\opencode\owner_bootstrap_run.log`,
  exit 0): `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes,
  Unity 6000.0.85f1`; `prepare_project OK: extracted=7136 dropped=3
  plugin_metas_patched=24 library_preserved=False`; `CHECK OK:
  expected_inventory.json matches expected inventory baseline`; `[bootstrap] DONE`.
- Manual `C:\taming\UnityProject` == owner clean-room
  `C:\taming-verify-a45\UnityProject`: both 7,134 files, 399,235,670 bytes,
  sha256 `b854e6cdf44fc204d00719bf8da45ca8198e906a36cd52ba00bc2d57ca773a22`
  (excluding top-level `Library/`), verified with `taming/tam01-verify/inventory.py`.

### 2. Owner bootstrap CRLF/LF portability finding (confirmed observation, hypothesis consequence)

- On this Windows host git has system `core.autocrlf=true`; the CI checkout
  `C:\taming-verify-a45\ci-repo` has CRLF bytes for all 5 pinned files. Owner
  `manifest.json` pins those CRLF hashes, e.g.:
  - `scripts/taming/prepare_project.py`: checkout 12,583 B CRLF sha256
    `4ec511e3f391741e19a9c2b830c59434bf5467eec994f76edc0f57cb67763f74`;
    git blob LF 12,309 B sha256
    `dd3355ba9cb999dbf83bb7657db10b22bfb9b2030b6662b9c2852401cc1fe387`.
  - `scripts/taming/iOSBuild.cs`: checkout 11,539 B CRLF sha256
    `d5ce8f96911780eed7780cfea32d6d26da5c85cdd0ee40d8960c596c6c3b34aa`;
    LF 11,237 B sha256
    `bdd7fc37f16650c5d4b29a6cd66017877676a3382ba64b97afe5a9a4d305bebf`.
- Upstream `prepare_project.py` on Windows (a) fails its own `--selftest`
  with `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` because
  `os.path.relpath` returns backslashes (reproduced), and (b) writes the 24
  patched `.dll.meta` with text-mode `open(..., "w")`, producing CRLF (591 B
  instead of LF 563 B). It also copies CRLF `iOSBuild.cs` (11,539 B vs 11,237 B).
- Consequence in the owner tree: 25 files differ from a CI-byte tree — 24
  `Assets/Plugins/*.dll.meta` (591 B CRLF) and `Assets/Editor/iOSBuild.cs`
  (11,539 B CRLF). Since the owner manifest also pins CRLF CI hashes, its
  check is self-consistent on this Windows host, but **hypothesis**: a default
  Linux/macOS clone (LF checkout) would fail the owner CI file hash check
  before prepare, and its project tree digest would not match the Windows
  digest. Confirmed directly: LF-normalized files produce different pinned
  hashes above.
- My helper `taming/tam01-verify/bootstrap_a45/` avoids both issues without
  touching the CI checkout: it normalizes the 5 CI files to LF before hashing
  and writes a patched copy of `prepare_project.py`
  (`bootstrap_a45/patches/prepare_project_windows.patch`, `os.sep` → `/` in
  selftest, `newline="\n"` for plugin metas). Patched script 12,344 B sha256
  `5ee4fc5e8ffa9d4612363af8fef3e09ce563a2969378d3d34ddf78f1423cffea`.
  Both clean network (`C:\taming-net-a45`) and cached/offline
  (`C:\taming\repro`) runs produced tree sha256
  `d6be837b75d10f8dcdd567f15dac31c80e2f163138935e3acea611c74196c06f`
  (7,134 files / 399,234,696 B), differing from owner tree in exactly 25 files
  (24 `.dll.meta` 591→563 B + `iOSBuild.cs` 11,539→11,237 B). All 8 helper
  unit tests pass.
- `prepare_project.py --selftest` on unpatched upstream:
  exit 1, `AssertionError: ['Assets\\Plugins\\Test.dll.meta']`; normal prepare
  succeeds on Windows. Owner `manifest.json` documents this upstream bug.

### 3. Independent blocker matrix (all confirmed from `C:\taming-verify-a45\UnityProject`)

Schema `taming-tam01-verify-a45/v1` in `taming/tam01-verify/baseline_inventory.json`
(287,601 B, sha256 `e1e0465023c4b7480daeb15e73e03efdff1bad798e9a412c9151a5140caa77ed`).
`--check` rebuilds and matches this baseline byte-for-byte.

| ID | Priority | Count | Blocker | Handoff |
| --- | --- | ---: | --- | --- |
| B1 | P0 | 15 | Assembly-CSharp syntax-invalid IL stack-underflow files | tam02, tam03 |
| B2 | P0 | 9 | Assembly-CSharp parse-valid but IL-damaged semantic files | tam02, tam03 |
| B3 | P0 | 2 | Assembly-CSharp empty files (decompiler failures) | tam03, tam02 |
| B4 | P0 | 295 | Assembly-CSharp `Dummy class.` stubs (no game logic) | tam03, tam02 |
| B5 | P0 | 10 | Assembly-CSharp syntax-clean real scripts (semantic review risk) | tam02 |
| B6 | P0 | 8 | firstpass DOTween modules IL-damaged (1 syntax-invalid) | tam02, tam03 |
| B7 | P0 | 59 | All shaders are `DummyShaderTextExporter` stubs | tam05 |
| B8 | P0 | 2 | `MassageRoom.unity` unresolved MonoBehaviour script GUIDs | tam04, tam05 |
| B9 | P1 | 3 | `MassageRoom.unity` MonoBehaviours with `m_Script: {fileID: 0}` | tam04 |
| B10 | P1 | 11 | Assets missing `.cs.meta` (9 Assembly-CSharp, 1 firstpass, 1 editor) | tam04 |
| B11 | P1 | 31 | `Packages/manifest.json` has only 31 built-in modules; 11 external package groups inferred missing | tam04, tam06 |
| B12 | P1 | 24 | 24 plugin DLLs; raw metas had `Editor: enabled 0`, patched to 1 by prepare | tam04, tam06 |
| B13 | P1 | 0 | ProjectSettings/iOS/URP gaps (not a count blocker; detail recorded) | tam04, tam06 |
| B14 | P2 | 5 | Export log failures: 2 decompile + 3 MonoBehaviour read failures | tam03, tam05 |

Prepared tree and asset facts:

- Unity `6000.0.85f1`; `Assets/` contains 7,115 total files = 3,563 non-meta
  + 3,552 `.meta`; 3,552 unique GUIDs, 0 duplicates; 11 files without `.meta`,
  all `.cs`.
- YAML GUID scan: 1,690 YAML files, 9,317 references = 9,275 resolved + 40
  built-in (`e000...` ×28, `f000...` ×12) + 2 unresolved non-builtin, both in
  `Assets/Scenes/MassageRoom.unity`:
  - line 20189 guid `dbbf95a7d8276e45c738f588a71798c2`, MB `&1108` on GO `&71`
    `ActionOrder`;
  - line 28468 guid `b59dea4edaf6998877c99268e575505e`, MB `&1388` on GO `&308`
    `Debug`.
  - No other YAML/Material unresolved non-builtin GUIDs. `export.log` reports
    `Script ID is invalid` for `MassageDebugTool` and `LanguageDebugSwitcher`
    (correlation is hypothesis, owner's PathID mapping evidence is in
    `taming/tam01/BLOCKERS.md`).
- Scenes: 9 build scenes in `EditorBuildSettings.asset`, all files + `.meta`
  present, GUIDs match, 0 missing/unlisted scenes. Doc/MonoBehaviour counts:
  OpeningTitle 31/11, StartMenu 753/246, Opening 98/26, Lobby 4530/1298,
  MassageRoom 1506/483, Reception 2795/187, DateSkip 525/144,
  LockerMiniGame 331/98, ChangingRoomMiniGame 700/194.
  All 3 `m_Script: {fileID: 0}` refs are in MassageRoom: MB `&1209` GO `&157`
  `Text_Rage (1)`, MB `&1333` GO `&268` `Text_Rage`, MB `&1412` GO `&330`
  `Text_Rage (1)`. 34 prefabs scanned: 0 missing/unresolved script refs.
- Missing `.cs.meta` (11 exact): `Assets/Editor/iOSBuild.cs`,
  `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs`,
  and under `Assets/Scripts/Assembly-CSharp/`: `ArinTolerance.cs`,
  `CustomerSlot.cs`, `Dialogue.cs`, `LoadingType.cs`, `LockerData.cs`,
  `LockerType.cs`, `MassagePartProgress.cs`, `PartNeglect.cs`,
  `PlayerData.cs`.
- Shaders/materials: 59 `.shader` + 59 `.meta`; **59/59 are
  `//DummyShaderTextExporter` stubs** (0 real). 54 `.mat` reference 20 distinct
  shaders, 0 unresolved; 39 shaders unreferenced by materials. Top referenced:
  `Spine_Skeleton` 13, `TextMeshPro_Mobile_Distance Field` 12,
  `TextMeshPro_Distance Field` 6, `TextMeshPro_Sprite` 3, and 2 each for
  `Spine_Blend Modes_Skeleton PMA Multiply`, TMP SDF-HDRP LIT/UNLIT, TMP
  SDF-URP Lit; `UI_HeartSaturation` and `UI_Multiply` are game-specific
  (1 material each).
- Plugins: 24 DLLs in `Assets/Plugins` (5,029,376 B), all 24 byte-identical to
  the same-named DLLs in `AuxiliaryFiles/GameAssemblies` (72 DLLs,
  12,161,024 B). `Assembly-CSharp.dll` is 4,066,304 B sha256
  `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`.
  In the raw inner export all 24 plugin `.dll.meta` have `Editor: enabled 0`;
  after `prepare_project.py` all 24 are `Editor: 1`, `Any: 1`, empty
  `defineConstraints`, `isExplicitlyReferenced: 0`, `validateReferences: 0`,
  `scriptingRuntimeVersion: 0`, `isPreloaded: 0`. 3 dropped files absent
  (`Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`,
  `Assets/Plugins/UnityEngine.UnityConsentModule.dll` and its `.meta`).
- Packages: `Packages/manifest.json` has only 31 built-in
  `com.unity.modules.*`; no `packages-lock.json`. Script text evidence:
  `UnityEngine.UI` 77 occurrences/20 files, `TMPro` 35/32, `DG.Tweening` 68/8,
  `Spine` 3/2, `UnityEngine.EventSystems` 1/1, `UnityEngine.Audio` 1/1.
  11 inferred missing package groups from DLL/shader/meta evidence: UGUI, TMP,
  Input System, URP, Core RP, Burst, Collections, Mathematics, 2D Animation,
  2D SpriteShape (all high) and 2D Common (medium).
- ProjectSettings: company `Warumiyo`, product
  `The Taming Massage Parlor - Arin Demo`, `bundleVersion 1.0.0`,
  `applicationIdentifier: {}`, `activeInputHandler: 2`, `m_ActiveColorSpace: 0`,
  `apiCompatibilityLevel: 3`, `scriptingBackend: {}`,
  `apiCompatibilityLevelPerPlatform: {}`, `defaultInterfaceOrientation`
  absent. `GraphicsSettings.m_CustomRenderPipeline` guid
  `c99836e9fce3ef5428273e27abd4efb4` resolves to
  `Assets/MonoBehaviour/UniversalRP.asset`; `m_RenderPipelineGlobalSettingsMap: {}`.
- `export.log` (from the outer export artifact): 2 decompile failures —
  `06000171 Hstatus2Manager.CollectRows` and
  `060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0` (the 2
  empty scripts); 3 MonoBehaviour read failures —
  `UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings`
  (`[SerializeReference]` unsupported), `MassageDebugTool` and
  `LanguageDebugSwitcher` (`Script ID is invalid`).
- Scripts artifact vs project: inner `taming-scripts.zip` has 738 files: 711
  byte-identical to project files, 24 changed (the 24 `.dll.meta`: artifact LF
  563 B → project CRLF 591 B with `Editor: 1`), 3 absent in project (the 3
  dropped files), and 6,399 project files not present in the scripts artifact.

### 4. Script classification and IL-warning root cause

Assembly-CSharp (331 `.cs` = 1,243,320 B): **295 `Dummy class.` stubs**
(795,043 B), **2 empty** (0 B: `DemoShowcase.cs`, `Hstatus2Manager.cs`), **15
syntax-invalid IL** (398,451 B), **9 parse-valid IL-damaged semantic**
(47,074 B), **10 clean/semantic-risk** (2,752 B). Marker totals (regex
definitions in `inventory.py`): `//IL_` 946 occurrences/24 files,
`Expected ... but got` 830/24, `Unknown result type` 98/17, `Error near IL_`
72/15, `Stack underflow` 72/15, `void` locals 70/15, `Method not found @`
215/16, `Unmanaged memory load` 512/20, `unsafe` 42/14, `ldftn` 10/3,
`_002Ector` 65/14. Dummy files contain zero markers.

**15 syntax-invalid files** (72 `/*Error near IL_... Stack underflow*/`
markers = 70 `void <name> = ...;` statements + 2 casted tuple assignments in
`VoiceReferenceReel.cs` L1065/L1137). Every one has Roslyn syntax errors
(CS1525 ×72 + CS1547 ×70 across the 15; 2,030 total Roslyn errors):

| File | Bytes | `//IL_` | Error near IL_ | `void` locals | Tuple casts | Roslyn errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `AlphaFade.cs` | 1488 | 6 | 2 | 2 | 0 | 8 |
| `CharacterInteractionMenu.cs` | 29594 | 45 | 4 | 4 | 0 | 176 |
| `ConfirmWindowManager.cs` | 5419 | 1 | 3 | 3 | 0 | 30 |
| `CustomerManager.cs` | 15850 | 28 | 1 | 1 | 0 | 90 |
| `DialogueManager.cs` | 57871 | 103 | 6 | 6 | 0 | 283 |
| `DialogueMarkup.cs` | 12032 | 62 | 2 | 2 | 0 | 56 |
| `DialogueTrigger.cs` | 63330 | 126 | 1 | 1 | 0 | 287 |
| `DoorOpen.cs` | 1751 | 1 | 1 | 1 | 0 | 6 |
| `FadeInOut.cs` | 18286 | 30 | 7 | 7 | 0 | 52 |
| `Letterbox16x9.cs` | 37537 | 113 | 3 | 3 | 0 | 209 |
| `LobbyLanguageManager.cs` | 7729 | 11 | 3 | 3 | 0 | 27 |
| `LobbyUIManager.cs` | 15982 | 53 | 11 | 11 | 0 | 93 |
| `MapManager.cs` | 37509 | 95 | 2 | 2 | 0 | 221 |
| `PlayerManager.cs` | 18172 | 49 | 6 | 6 | 0 | 102 |
| `VoiceReferenceReel.cs` | 75901 | 134 | 20 | 18 | 2 | 390 |

Root cause (confirmed by markers and Roslyn): the decompiler emitted an
invalid `void`-typed local (or invalid cast of a tuple) where its IL stack
analysis failed. The 15 files exactly match the 15 Roslyn syntax-error files
in both my marker classifier and the owner's syntax parse, and match the 15
Roslyn syntax-error files in my full compile (`roslyn_syntax_matches_markers:
true`).

**9 parse-valid IL-damaged semantic files** (no stack-underflow syntax
errors, 145 Roslyn errors total; markers show bad stack types, bogus
`_002Ector`, missing methods, unmanaged loads, etc.):

| File | Bytes | Roslyn errors | `//IL_` | Expected | Unknown | MNF | `_002Ector` | Unmanaged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ArinBlinkController.cs` | 5066 | 18 | 2 | 2 | 0 | 3 | 1 | 3 |
| `ArinBlinkControllerSC.cs` | 4169 | 11 | 2 | 2 | 0 | 3 | 1 | 3 |
| `ArinController.cs` | 6975 | 20 | 21 | 19 | 2 | 0 | 0 | 9 |
| `ChapterTitle.cs` | 4179 | 14 | 3 | 3 | 0 | 0 | 0 | 2 |
| `DataManager.cs` | 10015 | 28 | 13 | 12 | 1 | 4 | 1 | 4 |
| `DateSkipDebug.cs` | 1570 | 1 | 3 | 2 | 1 | 0 | 0 | 0 |
| `GameCalendar.cs` | 2168 | 17 | 17 | 12 | 5 | 0 | 0 | 3 |
| `LobbyMenuButton.cs` | 1376 | 5 | 3 | 2 | 1 | 0 | 0 | 0 |
| `PlayerData.cs` | 11556 | 31 | 25 | 21 | 0 | 1 | 6 | 14 |

**10 clean/semantic-risk files** (0 Roslyn errors, no IL markers; all small
type/config helpers, 2,752 B total): `ArinTolerance.cs` (121 B),
`CustomerSlot.cs` (385), `Dialogue.cs` (205), `LanguageSetting.cs` (205),
`LanguageSprite.cs` (1118), `LoadingType.cs` (141), `LockerData.cs` (295),
`LockerType.cs` (49), `MassagePartProgress.cs` (130), `PartNeglect.cs` (103).

**8 firstpass DOTween files** (all 8 IL-warn; 176 `//IL_`, 152 `Expected ...
but got`, 19 `Unknown result type`, 281 MNF, 8 `_002Ector`, 59 unmanaged
markers; 600 Roslyn errors/8 files): only `DOTweenModuleUI.cs` L247 has a
syntax error (`void obj4 = /*Error near IL_00ce: Stack underflow*/;`, 2
Roslyn errors); per file:

| File | Bytes | Roslyn errors | `//IL_` | Error near IL_ | Expected | Unknown | MNF | `_002Ector` | Unmanaged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `DG/Tweening/DOTweenCYInstruction.cs` | 3115 | 8 | 3 | 0 | 3 | 0 | 0 | 0 | 1 |
| `DG/Tweening/DOTweenModuleAudio.cs` | 4355 | 15 | 5 | 0 | 3 | 0 | 9 | 0 | 3 |
| `DG/Tweening/DOTweenModulePhysics.cs` | 17971 | 82 | 29 | 0 | 28 | 1 | 37 | 3 | 6 |
| `DG/Tweening/DOTweenModulePhysics2D.cs` | 14373 | 54 | 12 | 0 | 11 | 1 | 34 | 3 | 6 |
| `DG/Tweening/DOTweenModuleSprite.cs` | 5544 | 29 | 17 | 0 | 14 | 3 | 9 | 0 | 7 |
| `DG/Tweening/DOTweenModuleUI.cs` | 43161 | 225 | 38 | 1 | 32 | 4 | 142 | 2 | 12 |
| `DG/Tweening/DOTweenModuleUnityVersion.cs` | 29609 | 143 | 57 | 0 | 48 | 8 | 36 | 0 | 14 |
| `DG/Tweening/DOTweenModuleUtils.cs` | 10070 | 44 | 15 | 0 | 13 | 2 | 14 | 0 | 10 |

**Editor `iOSBuild.cs`**: 11,539 B CRLF sha256 `d5ce8f96...3b34aa` (LF 11,237 B
sha256 `bdd7fc37...05bebf`). Roslyn compile with 126 Unity 6000 managed +
netstandard 2.1 references: `emit_success=True`, 0 errors, 6 warnings
(CS0618), so this file compiles cleanly as an editor script.

### 5. Roslyn compile results (independent tool `taming/tam01-verify/roslyn_tool/`)

Roslyn 4.11.0 on .NET 8, compiles real source files rather than only parsing.
Summaries are in `taming/tam01-verify/evidence/roslyn_assembly_csharp*.json`.

- **Assembly-CSharp**: 331 files, 71 refs (the 72 `GameAssemblies` DLLs minus
  `Assembly-CSharp.dll`), defines empty, lang Preview: `emit_success=False`,
  **2,175 errors in 24 files**, 287 warnings. Top error IDs: CS1501 ×844,
  CS0030 ×318, CS1061 ×225, CS0122 ×178, CS0019 ×135, CS0117 ×135, CS1525 ×72,
  CS1547 ×70, CS0037 ×64, CS0266 ×47, CS0246 ×30, CS0023 ×16, CS0103 ×14,
  CS0177 ×6, CS0104 ×4, CS0426 ×4, CS0131 ×3, CS0119 ×2, CS0165 ×2, and 1 each
  CS0191/CS1073/CS1510/CS1661/CS1678/CS8172. Warnings dominated by CS0649 ×105,
  CS8500 ×76, CS0219 ×51, CS0169 ×35, CS0162 ×11, CS0414 ×9. CS0246 missing
  names: `MapPlayerData` ×19, `XwitterPost` ×3, `ChatState` ×2,
  display-class artifacts `_003C_003Ec__DisplayClass24_0` ×2 and
  `_003C_003Ec__DisplayClass24_1/24_3/34_0/35_0` ×1 each. Per-file errors:
  syntax-invalid 15 files = 2,030 (table above), semantic-only 9 files = 145
  (table above), clean 10 = 0. Per-file syntax-error set exactly equals the
  marker's 15-file set.
- **Assembly-CSharp-firstpass**: 8 files, 70 refs (minus AC and firstpass
  DLLs): `emit_success=False`, **600 errors in 8 files**, 59 warnings. IDs:
  CS1501 ×344, CS0030 ×100, CS0246 ×84, CS0117 ×17, CS0019 ×12, CS0122 ×12,
  CS1061 ×8, CS0144 ×6, CS0023 ×5, CS0103 ×4, CS0426 ×4, CS0123/CS1510/CS1525/CS1547
  ×1 each. The syntax-error set (`DOTweenModuleUI.cs`) matches markers. Note:
  this 600 differs from the 236 errors/8 files agent-35 reported with exact
  Unity 6000 managed reference assemblies in fleet chat; error counts depend
  on the reference set (here `GameAssemblies` includes the real
  AssetRipper/IL2CPP-recovered DLLs, so member/type errors are larger than a
  syntax-only parse). This is not a contradiction of the syntax population
  (1 syntax-error file, 2 syntax errors), and I did not re-run agent-35's
  reference set.
- **Assembly-CSharp-Editor** (`iOSBuild.cs`): 1 file, 126 refs (Unity
  6000 managed `UnityEngine` + netstandard 2.1): `emit_success=True`, 0
  errors, 6 CS0618 warnings. (Do not point `--refs` at the top-level
  `Managed` directory; it duplicates `UnityEngine.dll` and yields CS0433.)

## Changes

Added under `taming/tam01-verify/` only (owner's `taming/bootstrap/` and
`taming/tam01/` untouched; pre-existing `agent-kit/bin/fleet-board.py` tweak
remains stashed, not committed):

- `taming/tam01-verify/bootstrap_a45/bootstrap.py` (35,790 B, sha256
  `1ee0690b03877658631c146b093c4df64e34e17d64a24156742447193bd03f72`):
  independent stdlib bootstrap with LF-normalized CI hashes, Windows patch,
  full-extract/scripts-extract, post-condition checks, tree digest, report.
- `taming/tam01-verify/bootstrap_a45/patches/prepare_project_windows.patch`
  (754 B, sha256 `86263362f03787354febeee288b037c695d68f280685098c0a475aadab69fe9f`):
  fixes `os.sep` selftest path and LF newline for plugin metas.
- `taming/tam01-verify/bootstrap_a45/test_bootstrap.py` (5,110 B): 8 unit
  tests, all pass.
- `taming/tam01-verify/bootstrap_a45/README.md` (7,342 B): pins, usage,
  offline/check-only commands, output layout, Windows patch notes.
- `taming/tam01-verify/inventory.py` (60,111 B, sha256
  `8236e02adfbcbdbcf32b537b18c0fb549910eb951962bc28296c00fc053740e7`):
  independent stdlib inventory/verifier; covers tree digest, meta/missing-meta,
  script classification + markers + per-file Roslyn merge, GUID/YAML scan,
  build scenes/prefabs/script refs, shaders/materials, plugins/GameAssemblies,
  packages/usings/URP evidence, ProjectSettings, export.log, CI checkout
  hashes, scripts-artifact diff, blockers B1–B14, `--check` full-JSON diff.
- `taming/tam01-verify/test_inventory.py` (5,719 B): 7 unit tests, all pass.
- `taming/tam01-verify/baseline_inventory.json` (287,601 B, sha256
  `e1e0465023c4b7480daeb15e73e03efdff1bad798e9a412c9151a5140caa77ed`):
  generated baseline checked by `--check`.
- `taming/tam01-verify/evidence/roslyn_assembly_csharp.json` (36,416 B, sha256
  `514ecf247e560df42757f213772af906bbd1544876c31e31967d02065300696c`),
  `roslyn_assembly_csharp_firstpass.json` (17,380 B, sha256
  `9ea46829b2f04a6c482e4cb04e6aa81faa514729c03d8f1c766ad1fb5dcf630c`),
  `roslyn_assembly_csharp_editor.json` (656 B, sha256
  `729dc8192939d1464422617c28fbddbe1c133e1e240cec152ad4aa2ce9d68eff`):
  Roslyn summaries with per-file/per-id detail (no full source or binaries).
- `taming/tam01-verify/roslyn_tool/{RoslynCheck.csproj,Program.cs,.gitignore}`
  (478 B / 8,727 B / 10 B): reproducible Roslyn 4.11.0 checker (`dotnet build`
  then run with `--sources`, `--refs`, `--exclude-ref`); `bin/` and `obj/`
  ignored.
- `reports/helpers/tam01-agent-45.md`: this report.

Definition note on the 829 vs 830 difference: owner `inventory.py` counts
`Expected [A-Za-z0-9]+, but got` (829); my regex counts
`//IL_...: Expected\b` (830). The single extra line is
`Assets/Scripts/Assembly-CSharp/VoiceReferenceReel.cs:1880`
`//IL_0939: Expected native int or pointer, but got O` (the spaces in the
expected type fail the owner's narrower character class). In firstpass the
same narrower regex reports 146 vs my 152 (6 `Expected native int or pointer,
but got O` lines in `DOTweenModulePhysics.cs`, all IL-stack-type warnings).
These are the same warning population under two regexes, not a source-tree
discrepancy.

## Verification

All commands run from `C:\dgps4-a45` on Windows with Python 3.12 and .NET 8.

1. Owner bootstrap clean-room (read-only extraction of
   `origin/agent-33/tam01` into `C:\taming-verify-a45-src`):
   `python C:\taming-verify-a45-src\taming\bootstrap\bootstrap.py --workdir C:\taming-verify-a45`
   → exit 0 (20.2 s), log `owner_bootstrap_run.log`:
   `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`,
   `prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False`,
   `CHECK OK: expected_inventory.json matches expected inventory baseline`,
   `[bootstrap] DONE`. Offline rerun
   `python C:\taming-verify-a45-src\taming\bootstrap\bootstrap.py --workdir C:\taming-verify-a45 --offline`
   → exit 0, `CHECK OK`.
2. Tree digests:
   `inventory.tree_digest(Path(r"C:\taming\UnityProject"))` ==
   `inventory.tree_digest(Path(r"C:\taming-verify-a45\UnityProject"))` ==
   `{'files': 7134, 'bytes': 399235670, 'sha256': 'b854e6cdf44fc204d00719bf8da45ca8198e906a36cd52ba00bc2d57ca773a22'}`.
3. Independent bootstrap (`bootstrap_a45`):
   - `python repo\taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming-net-a45`
     (network, fresh dir, `PROJECT_TOKEN` in env) → exit 0; outer/inner hashes
     verified, CI `c0f9f1e...`, selftest OK, `Prepared UnityProject: 331
     scripts, 24 plugin DLLs, 9 scenes`, tree `7134 / 399234696 /
     d6be837b75d10f8dcdd567f15dac31c80e2f163138935e3acea611c74196c06f`.
   - `python repo\taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming\repro`
     (cached/offline) → exit 0, same tree.
   - `python repo\taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming\repro --check-only`
     → `[check] artifacts + inner zips + ci-repo + tools hashes OK`,
     `[check-only] ok=True tree_matches_recorded_report=True`, exit 0.
   - `python -m unittest discover -s repo\taming\tam01-verify\bootstrap_a45 -p "test_*.py"`
     → `Ran 8 tests ... OK`.
   - `python C:\taming\ci-repo\scripts\taming\prepare_project.py --selftest`
     → exit 1, `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` (upstream
     bug reproduced; patched helper copy passes selftest).
4. Independent inventory:
   `python repo\taming\tam01-verify\inventory.py --project C:\taming-verify-a45\UnityProject --inner-export-zip C:\taming-verify-a45\export\taming-unity-export.zip --scripts-zip C:\taming-verify-a45\scripts\taming-scripts.zip --export-log C:\taming-verify-a45\export\export.log --ci-repo C:\taming-verify-a45\ci-repo --roslyn-dir repo\taming\tam01-verify\evidence --out repo\taming\tam01-verify\baseline_inventory.json`
   → exit 0. Re-run with `--check`:
   `CHECK OK: inventory matches baseline (baseline_inventory.json)` exit 0.
   Summary: `Assembly-CSharp total=331 dummy=295 empty=2 syntax_invalid_il=15
   il_damaged_semantic=9 clean=10`; firstpass total=8 il_warn=8
   syntax_invalid_il=1; shaders 59 dummy_stub=59 materials=54 unresolved=0;
   GUID scan 1,690 files / 9,317 refs / 9,275 resolved / 40 builtin / 2
   unresolved non-builtin; scenes build=9 missing_script=3 unresolved_script=2;
   plugins dlls=24 editor_enabled=24 gameassemblies=72 identical=24; packages
   manifest_deps=31 inferred_missing=11; scripts artifact entries=738
   identical=711 changed=24 absent=3 project_only=6399.
   `python -m unittest discover -s repo\taming\tam01-verify -p "test_*.py"`
   → `Ran 7 tests ... OK`.
5. Roslyn compile:
   `dotnet build repo\taming\tam01-verify\roslyn_tool\RoslynCheck.csproj -c Release`
   → 0 warnings, 0 errors. Three runs against
   `C:\taming-verify-a45\UnityProject` with refs from extracted
   `GameAssemblies` (72 DLLs) for AC/firstpass and
   `C:\taming\refs\unity6000-managed\UnityEngine` +
   `C:\taming\refs\unity6000-netstandard-ref\2.1.0` for editor →
   - `Assembly-CSharp: files=331 refs=71 emit_success=False errors=2175 error_files=24 warnings=287`
   - `Assembly-CSharp-firstpass: files=8 refs=70 emit_success=False errors=600 error_files=8 warnings=59`
   - `Assembly-CSharp-Editor: files=1 refs=126 emit_success=True errors=0 error_files=0 warnings=6`
6. Owner inventory cross-check: owner `taming/tam01/inventory.json` summary
   counts for 295/2/15/9/10, 24 IL-warning files/946, 16 MNF files/215/25
   unique addresses, 15 error-near-IL files/72, 17 unknown-result files/98,
   14 `_002Ector` files/65, 20 unmanaged files/512, 59/59 shaders, 54
   materials/0 unresolved, 9 scenes, 2 unresolved GUIDs, 3 missing script
   refs, 24 plugins, 31 manifest deps all agree; the 829 vs 830
   `expected_got` definition difference is explained above.
7. `git -C repo status --short` before commit listed only the new text files
   under `taming/tam01-verify/`; `__pycache__` removed and ignored; no
   owner files modified; no binaries committed. Actual Unity import/compile
   and iOS build were not run (no Unity editor/player on this host) and are
   not claimed.

## Handoff / Next steps

- **Owner/counterpart action (recommended, not applied to owner files):**
  consider adopting LF normalization + the Windows `newline="\n"` patch from
  `taming/tam01-verify/bootstrap_a45` (or documenting that owner
  `bootstrap.py` is Windows/CRLF-only) so the pinned CI hashes and tree digest
  are portable across Linux/macOS runners. Owner's Windows-verified results
  are valid as-is on this host. Note the 829 vs 830 regex definition in the
  owner inventory if exact marker parity is desired.
- **tam02/tam03:** start with the 15 syntax-invalid files (72 CS1525 + 70
  CS1547 syntax errors; 2,030 total compile errors in those 15 files) and
  firstpass `DOTweenModuleUI.cs:247`; then the 9 semantic IL-damaged
  files (145 Roslyn errors). Recover the 295 dummy stubs + 2 empty scripts
  from the real `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll`
  (4,066,304 B sha256 `7b7b0ce3...bd732abf`), not by inventing logic.
- **tam04:** generate deterministic `.cs.meta` for the exact 11 missing files;
  resolve MassageRoom's 2 unresolved GUIDs (`dbbf95a7...` on ActionOrder,
  `b59dea4e...` on Debug) and 3 `m_Script: {fileID: 0}` Text_Rage components;
  keep the 24 plugin metas `Editor: 1`; reconcile the 31-builtin-only
  `Packages/manifest.json` with the 11 DLL-evidenced package groups; fill iOS
  ProjectSettings/URP global settings gaps (B13 has no count; see details).
- **tam05:** replace 59 dummy shaders preserving `.meta` GUIDs; priority by
  material refs is `Spine_Skeleton` (13), TMP Mobile Distance Field (12), TMP
  Distance Field (6), TMP Sprite (3), then TMP SRP/TMP HDRP and game-specific
  `UI_HeartSaturation`/`UI_Multiply` (must come from real evidence, not
  guesses).
- **tam06:** fix/pin the upstream CI `prepare_project.py` Windows selftest
  (`os.path.relpath` backslash) and CRLF text-mode writes; pin LF hashes or
  normalize before hashing; keep the artifact pins and 14-day retention
  caveat documented.
- **Board state:** coordinator released the agent-45 helper ref on `tam01` at
  14:05:44 UTC (`task already done; stale helper ref released`) before this
  verification was finished. These artifacts and this report are pushed on
  `agent-45/help-tam01` for traceability; owner `taming/bootstrap/` and
  `taming/tam01/` remain the canonical tam01 deliverables.
