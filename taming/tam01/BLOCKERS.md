# tam01 — Taming Massage Parlor Unity export: prioritized blocker matrix

Generated from the prepared project at `C:\taming\UnityProject` (reproducible via `python taming\bootstrap\bootstrap.py --workdir <dir>`) on 2026-12-30 by agent-33 (tam01 owner).

- **Inputs (pinned in `taming/bootstrap/manifest.json`):** `taming-unity-export` artifact id 18239028385 (outer 269,133,563 B sha256 `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`, inner 266,940,036 B sha256 `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`); `taming-scripts` id 18239772951 (outer 1,812,178 B sha256 `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862`, inner 2,137,841 B sha256 `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40`); public CI repo commit `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` (`prepare_project.py` sha256 `4ec511e3f391741e19a9c2b830c59434bf5467eec994f76edc0f57cb67763f74`).
- **Machine-readable companion:** `taming/tam01/inventory.json` (schema `taming-tam01-inventory-v1`; every per-file row, hash, counter, scene doc, material/shader and exact file list used below). Pinned baseline checked by the bootstrap: `taming/bootstrap/expected_inventory.json`.
- **Prepared project counts:** 7115 files under `Assets/` (3552 `.meta`, 3552 unique GUIDs, 0 duplicate GUIDs); 11 assets without `.meta` (all `.cs`); Unity 6000.0.85f1; 9 scenes in `EditorBuildSettings.asset`; 24 plugin DLLs; 59 shaders; 54 materials; 34 prefabs.
- **Labels:** counts/lists below are **confirmed** from the prepared files unless marked **hypothesis** or **PENDING**.

## 0. At-a-glance matrix

| Priority | ID | Blocker | Count | Exact files | Primary handoff |
|---|---|---|---:|---|---|
| P0 | B1 | Assembly-CSharp `.cs` with hard syntax errors (`Error near IL_...`; Roslyn 142 errors: CS1547 ×70 + CS1525 ×72) | 15 / 331 | §1.1 | tam02 (repair), tam03 (IL source) |
| P0 | B2 | Assembly-CSharp non-dummy scripts compile but have IL-decompiler damage (`//IL_` warnings, method-not-found, stack-underflow) | 9 | §1.2 | tam02 / tam03 |
| P0 | B3 | Assembly-CSharp scripts that are completely empty (`0` bytes; decompiler crashed in export.log) | 2 | §1.3 | tam03 (recover), tam02 |
| P0 | B4 | Assembly-CSharp Dummy-class stubs (placeholder types, no game logic; 795,043 of 1,243,320 bytes) | 295 / 331 | §1.4 + App. A | tam03 (recover), tam02 (integrate) |
| P0 | B5 | Non-dummy Assembly-CSharp scripts that are syntactically clean but unreviewed (semantic risk) | 10 | §1.5 | tam02 |
| P0 | B6 | Assembly-CSharp-firstpass DOTween `.cs` files with IL damage; 1 has a syntax error at `DOTweenModuleUI.cs:247`; 281 method-not-found occurrences | 8 files (all 8 IL-warn) | §1.6 | tam02 / tam03 |
| P0 | B7 | Shaders are all `DummyShaderTextExporter` stub bodies (all 59 have `.meta`; 54 materials reference 20 of them; 39 unreferenced) | 59 | §2 | tam05 |
| P0 | B8 | `MassageRoom.unity` MonoBehaviour refs with unresolved script GUIDs | 2 (`&1108`, `&1388`) | §3.1 | tam04 (GUID/meta), tam05 |
| P1 | B9 | `MassageRoom.unity` MonoBehaviours with `m_Script: {fileID: 0}` | 3 (`&1209`, `&1333`, `&1412`) | §3.2 | tam04 |
| P1 | B10 | `.cs` assets missing `.cs.meta` (9 Assembly-CSharp + 1 firstpass + 1 editor `iOSBuild.cs`) | 11 | §4 | tam04 |
| P1 | B11 | `Packages/manifest.json` lists only 31 built-in `com.unity.modules.*`; no `packages-lock.json`; 16 external assembly/package groups evidenced only by bundled DLLs (10 UPM packages + 3 Asset Store packages + 3 runtime/helper assemblies) | 16 groups / 24 DLLs | §5 | tam04 (manifest), tam06 (CI) |
| P1 | B12 | Plugin import settings: 24 DLL `.meta` all `Any: 1`, `Editor: 1` only after `prepare_project.py` patch; no iOS-specific override | 24 | §6 | tam04 / tam06 |
| P1 | B13 | ProjectSettings/iOS build config gaps (`applicationIdentifier {}`, `scriptingBackend {}`, `apiCompatibilityLevelPerPlatform {}`, missing `defaultInterfaceOrientation`, etc.) and empty `m_RenderPipelineGlobalSettingsMap` | — | §7 | tam04 / tam06 |
| P2 | B14 | Export-tool failures recorded in `export.log` (2 decompile failures, 3 MonoBehaviour structure failures incl. URP global settings) | 5 | §8 | tam03 (decompile), tam05 (URP) |
| P2 | B15 | `prepare_project.py --selftest` fails on Windows (`os.path.relpath` backslashes); normal prepare path passes | 1 | §8.2 | tam06 (CI) |

## 1. Assembly-CSharp scripts (`Assets/Scripts/Assembly-CSharp`, 331 `.cs`)

Classification is deterministic from file contents (`taming/bootstrap/inventory.py`):
`dummy_stub` = contains `Dummy class.`; `empty_decompile_failed` = 0-byte/whitespace; `non_dummy_syntax_error` = contains `Error near IL_`; `non_dummy_il_damaged` = contains `//IL_` warnings or `Method not found @`; `non_dummy_clean_or_semantic_risk` = otherwise. Roslyn `CSharpSyntaxTree.ParseText` over the same 331 files independently found **15 files / 142 syntax errors** (CS1547 ×70, CS1525 ×72), matching the 15 `Error near IL_` files and 72 markers.

| Category | Files | Bytes | Notes |
|---|---:|---:|---|
| `non_dummy_syntax_error` | 15 | 398451 | does not parse; blocks compilation |
| `non_dummy_il_damaged` | 9 | 47074 | parses, but IL warnings/method-not-found indicate wrong or missing code |
| `empty_decompile_failed` | 2 | 0 | no source recovered |
| `non_dummy_clean_or_semantic_risk` | 10 | 2752 | parses clean, still needs semantic review/handoff |
| `dummy_stub` | 295 | 795043 | placeholder `Dummy class.`; no original logic |
| **Total** | **331** | **1243320** | |

IL-damage counters across Assembly-CSharp: `//IL_` warnings **946** in **24** files; `Method not found @` **215** in **16** files (**25** unique metadata addresses); `Expected X, but got` **829** in **24** files; `Unknown result type` **98** in **17** files; bogus `.ctor` as `_002Ector` **14** files; `Console.WriteLine("Unmanaged memory load/store/write")` markers **20** files. Dummy stubs also contain the unmanaged-memory/IL warnings (the counters above cover all 331 files); §1.1–§1.2 show non-dummy rows per file.

### 1.1 Syntax-error files (15 files, 72 `Error near IL_...` markers → 142 Roslyn errors)

70 of the 72 markers are bogus `void <name> = /*Error near IL_xxxx: Stack underflow*/;` local declarations (CS1547 + CS1525); the other 2 are casted tuple declarations in `VoiceReferenceReel.cs` lines 1065 and 1137 (`(string, Func<IEnumerator>) tuple = ((string, Func<IEnumerator>))/*Error...*/;` → CS1525 only). Roslyn total: 142 errors = CS1547 ×70 + CS1525 ×72.

| # | File | Markers | Marker lines (line IL_offset) | Roslyn errors | IL warn | MNF | Exp/got | Unknown | Bogus ctor | Unmanaged | Ref'd |
|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `AlphaFade.cs` | 2 | L31 IL_0055; L71 IL_010d | 4 | 6 | 0 | 6 | 0 | 0 | 0 | 1 |
| 2 | `CharacterInteractionMenu.cs` | 4 | L625 IL_0192; L666 IL_0196; L892 IL_0155; L895 IL_0175 | 8 | 45 | 15 | 40 | 5 | 2 | 31 | 1 |
| 3 | `ConfirmWindowManager.cs` | 3 | L78 IL_0093; L106 IL_003b; L165 IL_002d | 6 | 1 | 0 | 1 | 0 | 3 | 1 | 1 |
| 4 | `CustomerManager.cs` | 1 | L424 IL_00d5 | 2 | 28 | 7 | 25 | 3 | 0 | 60 | 1 |
| 5 | `DialogueManager.cs` | 6 | L425 IL_04f9; L868 IL_0aa3; L1465 IL_033b; L1512 IL_0121; L1630 IL_00a0; L1743 IL_01fd | 12 | 103 | 37 | 94 | 9 | 5 | 68 | 3 |
| 6 | `DialogueMarkup.cs` | 2 | L365 IL_01f3; L371 IL_01a1 | 4 | 62 | 5 | 50 | 12 | 0 | 8 | 0 |
| 7 | `DialogueTrigger.cs` | 1 | L54 IL_0096 | 2 | 126 | 37 | 113 | 11 | 13 | 32 | 2 |
| 8 | `DoorOpen.cs` | 1 | L32 IL_0055 | 2 | 1 | 0 | 1 | 0 | 0 | 1 | 7 |
| 9 | `FadeInOut.cs` | 7 | L77 IL_00d5; L96 IL_0192; L104 IL_01d7; L298 IL_00d5; L317 IL_0192; L325 IL_01d7; L608 IL_008a | 14 | 30 | 15 | 27 | 1 | 5 | 0 | 7 |
| 10 | `Letterbox16x9.cs` | 3 | L300 IL_0302; L766 IL_0288; L1177 IL_0274 | 6 | 113 | 26 | 103 | 6 | 5 | 31 | 0 |
| 11 | `LobbyLanguageManager.cs` | 3 | L251 IL_0409; L260 IL_0463; L262 IL_0477 | 6 | 11 | 5 | 9 | 2 | 0 | 4 | 1 |
| 12 | `LobbyUIManager.cs` | 11 | L79 IL_0029; L81 IL_0041; L111 IL_0029; L113 IL_0041; L145 IL_0077; L195 IL_0212; L203 IL_0247; L347 IL_02cc; L396 IL_0464; L427 IL_0018; L429 IL_0030 | 22 | 53 | 7 | 48 | 2 | 1 | 23 | 1 |
| 13 | `MapManager.cs` | 2 | L241 IL_0421; L395 IL_07d5 | 4 | 95 | 10 | 74 | 20 | 2 | 64 | 1 |
| 14 | `PlayerManager.cs` | 6 | L142 IL_01e4; L161 IL_0250; L170 IL_02c2; L175 IL_02e4; L525 IL_00ab; L530 IL_00d7 | 12 | 49 | 7 | 44 | 4 | 6 | 11 | 1 |
| 15 | `VoiceReferenceReel.cs` | 20 | L216 IL_0383; L339 IL_087a; L345 IL_08a0; L451 IL_00ff; L594 IL_005d; L620 IL_01cc; L630 IL_0254; L710 IL_00c8; L721 IL_0150; L991 IL_04dc; L1003 IL_0584; L1065 IL_07f9; L1137 IL_0a58; L1183 IL_0c41; L1213 IL_0c6f; L1233 IL_0bd4; L1245 IL_025a; L1249 IL_02a2; L1393 IL_0036; L1566 IL_021a | 38 | 134 | 33 | 119 | 13 | 14 | 140 | 0 |

Roslyn per-file error IDs (CS1547/CS1525): `VoiceReferenceReel.cs` 38 (CS1525×20, CS1547×18); `LobbyUIManager.cs` 22 (CS1525×11, CS1547×11); `FadeInOut.cs` 14 (CS1525×7, CS1547×7); `DialogueManager.cs` 12 (CS1525×6, CS1547×6); `PlayerManager.cs` 12 (CS1525×6, CS1547×6); `CharacterInteractionMenu.cs` 8 (CS1525×4, CS1547×4); `ConfirmWindowManager.cs` 6 (CS1525×3, CS1547×3); `Letterbox16x9.cs` 6 (CS1525×3, CS1547×3); `LobbyLanguageManager.cs` 6 (CS1525×3, CS1547×3); `AlphaFade.cs` 4 (CS1525×2, CS1547×2); `DialogueMarkup.cs` 4 (CS1525×2, CS1547×2); `MapManager.cs` 4 (CS1525×2, CS1547×2); `CustomerManager.cs` 2 (CS1525×1, CS1547×1); `DialogueTrigger.cs` 2 (CS1525×1, CS1547×1); `DoorOpen.cs` 2 (CS1525×1, CS1547×1)

### 1.2 IL-damaged non-dummy files (9 files; parse clean, semantically damaged)

| # | File | Bytes | IL warn | MNF | Exp/got | Unknown | Bogus ctor | Unmanaged | Ref'd |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `ArinBlinkController.cs` | 5066 | 2 | 3 | 2 | 0 | 1 | 3 | 1 |
| 2 | `ArinBlinkControllerSC.cs` | 4169 | 2 | 3 | 2 | 0 | 1 | 3 | 6 |
| 3 | `ArinController.cs` | 6975 | 21 | 0 | 19 | 2 | 0 | 9 | 1 |
| 4 | `ChapterTitle.cs` | 4179 | 3 | 0 | 3 | 0 | 0 | 2 | 1 |
| 5 | `DataManager.cs` | 10015 | 13 | 4 | 12 | 1 | 1 | 4 | 5 |
| 6 | `DateSkipDebug.cs` | 1570 | 3 | 0 | 2 | 1 | 0 | 0 | 1 |
| 7 | `GameCalendar.cs` | 2168 | 17 | 0 | 12 | 5 | 0 | 3 | 0 |
| 8 | `LobbyMenuButton.cs` | 1376 | 3 | 0 | 2 | 1 | 0 | 0 | 6 |
| 9 | `PlayerData.cs` | 11556 | 25 | 1 | 21 | 0 | 6 | 14 | 0 |

### 1.3 Empty decompile-failed files (2 files)

Both are 0 bytes and are listed in `export.log` as decompiler failures (see §8.1):

| File | Bytes | export.log failure | Ref'd |
|---|---:|---|---:|
| `DemoShowcase.cs` | 0 | `Error decompiling @060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0` | 1 |
| `Hstatus2Manager.cs` | 0 | `Error decompiling @06000171 Hstatus2Manager.CollectRows` | 1 |

### 1.4 Dummy-class stubs (295 of 331 files; exact list in Appendix A and `inventory.json` → `scripts.assembly_csharp.files`)

All 295 contain `Dummy class.` (placeholder type bodies without original logic). Folder distribution:

| Folder | Stub files | Bytes |
|---|---:|---:|
| `(root)` | 98 | 259241 |
| `Lobby/DateSkip` | 3 | 8167 |
| `LockerMiniGame` | 24 | 65255 |
| `Reception/Controllers` | 31 | 84617 |
| `Reception/Data` | 15 | 40801 |
| `Reception/UI` | 18 | 48902 |
| `Reception/Utils` | 17 | 46244 |
| `TMPro` | 3 | 8153 |
| `TMPro/Examples` | 28 | 76204 |
| `WRMY` | 3 | 8123 |
| `WRMY/Legal` | 5 | 13589 |
| `WRMY/Lobby` | 47 | 127597 |
| `WRMY/Opening` | 3 | 8150 |
| **Total** | **295** | **795043** |

Most-referenced dummy stubs from scenes/prefabs (repairing these first unblocks scene logic visually): `ButtonHoverScale.cs` ×47, `Reception/UI/LocalizedText.cs` ×35, `PointerOver.cs` ×32, `PointerOver2.cs` ×27, `MenuButton.cs` ×25, `LocalizedText.cs` ×22, `TargetManager.cs` ×17, `GaugeBar.cs` ×15, `SetActive.cs` ×14, `LockerMiniGame/LockerText.cs` ×11, `LocalizedFont.cs` ×10, `LockerMiniGame/FitOneLine.cs` ×7, `WRMY/Lobby/BlockedSpot.cs` ×6, `TargetGroupFader.cs` ×5, `WRMY/Lobby/MapHitArea.cs` ×5, `WRMY/Lobby/StandingFace.cs` ×5, `LockerMiniGame/MazePath.cs` ×4.

### 1.5 Clean / semantic-risk non-dummy files (10 files)

These have no dummy marker, no `Error near IL_`, no `//IL_` and no method-not-found markers; they still require review against the original assembly/metadata because decompiled semantics can be wrong without lexical warnings.

| # | File | Bytes | Lines | SHA-256 (first 16) | Ref'd |
|---:|---|---:|---:|---|---:|
| 1 | `ArinTolerance.cs` | 121 | 12 | `bfad6f2742671711` | 0 |
| 2 | `CustomerSlot.cs` | 385 | 25 | `8c1e4b32a5140ae8` | 0 |
| 3 | `Dialogue.cs` | 205 | 16 | `8e3c794d503f1d0f` | 0 |
| 4 | `LanguageSetting.cs` | 205 | 14 | `5d3cd6b09838e64d` | 1 |
| 5 | `LanguageSprite.cs` | 1118 | 50 | `8197ec1a80fc91e0` | 1 |
| 6 | `LoadingType.cs` | 141 | 12 | `1b90c8883db27226` | 0 |
| 7 | `LockerData.cs` | 295 | 22 | `57f2b48aebfd5e0a` | 0 |
| 8 | `LockerType.cs` | 49 | 6 | `2a69187c5b096549` | 0 |
| 9 | `MassagePartProgress.cs` | 130 | 12 | `b5948139a0ffc130` | 0 |
| 10 | `PartNeglect.cs` | 103 | 10 | `297aeaec144bb249` | 0 |

### 1.6 Assembly-CSharp-firstpass (`Assets/Plugins/Assembly-CSharp-firstpass`, 8 `.cs` = DOTween modules)

All 8 files have IL warnings; `DOTweenModuleUI.cs` has 1 syntax-error marker at line 247 and 142 method-not-found occurrences (281 method-not-found across the 8 files). Roslyn firstpass: 1 file / 2 errors (CS1547 + CS1525 at `DOTweenModuleUI.cs:247`).

| File | Bytes | Syntax markers | Marker lines | IL warn | MNF | Exp/got | Unknown | Bogus ctor | Unmanaged |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `DG/Tweening/DOTweenCYInstruction.cs` | 3115 | 0 | — | 3 | 0 | 3 | 0 | 0 | 1 |
| `DG/Tweening/DOTweenModuleAudio.cs` | 4355 | 0 | — | 5 | 9 | 3 | 0 | 0 | 3 |
| `DG/Tweening/DOTweenModulePhysics.cs` | 17971 | 0 | — | 29 | 37 | 22 | 1 | 3 | 6 |
| `DG/Tweening/DOTweenModulePhysics2D.cs` | 14373 | 0 | — | 12 | 34 | 11 | 1 | 3 | 6 |
| `DG/Tweening/DOTweenModuleSprite.cs` | 5544 | 0 | — | 17 | 9 | 14 | 3 | 0 | 7 |
| `DG/Tweening/DOTweenModuleUI.cs` | 43161 | 1 | L247 IL_00ce | 38 | 142 | 32 | 4 | 2 | 12 |
| `DG/Tweening/DOTweenModuleUnityVersion.cs` | 29609 | 0 | — | 57 | 36 | 48 | 8 | 0 | 14 |
| `DG/Tweening/DOTweenModuleUtils.cs` | 10070 | 0 | — | 15 | 14 | 13 | 2 | 0 | 10 |

`DOTweenModuleUI.cs:247` context: `void obj4 = /*Error near IL_00ce: Stack underflow*/;` inside an unmanaged-memory block.

### 1.7 Script reference coverage from scenes + prefabs

Scanned 9 scenes + 34 prefabs: **173 distinct Assembly-CSharp scripts referenced** (dummy_stub 150, empty_decompile_failed 2, non_dummy_clean_or_semantic_risk 2, non_dummy_il_damaged 7, non_dummy_syntax_error 12), **158 never referenced**; 0 prefab MonoBehaviour missing/unresolved script refs. DLL MonoScript references: `UnityEngine.UI.dll` ×2632, `Unity.RenderPipelines.Core.Runtime.dll` ×127, `spine-unity.dll` ×29, `Unity.TextMeshPro.dll` ×15, `Unity.InputSystem.dll` ×9, `Unity.RenderPipelines.Universal.Runtime.dll` ×8, `Unity.RenderPipelines.Universal.2D.Runtime.dll` ×1.

Referenced non-dummy scripts (23; fix/verify these before the unreferenced ones): `DoorOpen.cs` (non_dummy_syntax_error ×7), `FadeInOut.cs` (non_dummy_syntax_error ×7), `ArinBlinkControllerSC.cs` (non_dummy_il_damaged ×6), `LobbyMenuButton.cs` (non_dummy_il_damaged ×6), `DataManager.cs` (non_dummy_il_damaged ×5), `DialogueManager.cs` (non_dummy_syntax_error ×3), `DialogueTrigger.cs` (non_dummy_syntax_error ×2), `AlphaFade.cs` (non_dummy_syntax_error ×1), `ArinBlinkController.cs` (non_dummy_il_damaged ×1), `ArinController.cs` (non_dummy_il_damaged ×1), `ChapterTitle.cs` (non_dummy_il_damaged ×1), `CharacterInteractionMenu.cs` (non_dummy_syntax_error ×1), `ConfirmWindowManager.cs` (non_dummy_syntax_error ×1), `CustomerManager.cs` (non_dummy_syntax_error ×1), `DateSkipDebug.cs` (non_dummy_il_damaged ×1), `DemoShowcase.cs` (empty_decompile_failed ×1), `Hstatus2Manager.cs` (empty_decompile_failed ×1), `LanguageSetting.cs` (non_dummy_clean_or_semantic_risk ×1), `LanguageSprite.cs` (non_dummy_clean_or_semantic_risk ×1), `LobbyLanguageManager.cs` (non_dummy_syntax_error ×1), `LobbyUIManager.cs` (non_dummy_syntax_error ×1), `MapManager.cs` (non_dummy_syntax_error ×1), `PlayerManager.cs` (non_dummy_syntax_error ×1).

## 2. Shaders (59 stubs) and materials (54)

- **59 `.shader` files** exist, all 59 contain the AssetRipper `DummyShaderTextExporter` marker and a generic vertex/fragment stub body (sample verified: `Assets/Shader/UI_Multiply.shader`). The original HLSL/ShaderLab bodies were not exported. **59/59 have `.meta`** and **0 non-dummy shaders** were found.
- **54 `.mat` files**: all 54 `m_Shader` GUIDs resolve to `Assets/Shader/*` (**0 unresolved**). **20 shaders are referenced by materials**, **39 have 0 material references**.
- Materials in scene/prefab data may also reference shaders by GUID; material inventory is in `inventory.json` → `shaders.materials` / `shaders.items`.

### 2.1 Shaders referenced by materials (20; priority order by material reference count)

| # | Material refs | Shader file | Shader name | Bytes | SHA-256 (first 16) |
|---:|---:|---|---|---:|---|
| 1 | 13 | `Assets/Shader/Spine_Skeleton.shader` | `Spine/Skeleton` | 2309 | `f40d5852f9545ff7` |
| 2 | 12 | `Assets/Shader/TextMeshPro_Mobile_Distance Field.shader` | `TextMeshPro/Mobile/Distance Field` | 2821 | `72281b9caa3374d7` |
| 3 | 6 | `Assets/Shader/TextMeshPro_Distance Field.shader` | `TextMeshPro/Distance Field` | 4375 | `27d1a0d6e7e727e2` |
| 4 | 3 | `Assets/Shader/TextMeshPro_Sprite.shader` | `TextMeshPro/Sprite` | 1590 | `e1740b1100b2c0d8` |
| 5 | 2 | `Assets/Shader/Spine_Blend Modes_Skeleton PMA Multiply.shader` | `Spine/Blend Modes/Skeleton PMA Multiply` | 2400 | `e9d69a4ff35d80ba` |
| 6 | 2 | `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader` | `TextMeshPro/SRP/TMP_SDF-HDRP LIT` | 3076 | `83639a3257581444` |
| 7 | 2 | `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader` | `TextMeshPro/SRP/TMP_SDF-HDRP UNLIT` | 3077 | `09e591ed98923c63` |
| 8 | 2 | `Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader` | `TextMeshPro/SRP/TMP_SDF-URP Lit` | 3473 | `303079f7727397f6` |
| 9 | 1 | `Assets/Shader/Spine_SkeletonGraphic Additive.shader` | `Spine/SkeletonGraphic Additive` | 2814 | `6e2e1db20a2296f8` |
| 10 | 1 | `Assets/Shader/Spine_SkeletonGraphic Multiply.shader` | `Spine/SkeletonGraphic Multiply` | 2814 | `875e4aefbbf949ae` |
| 11 | 1 | `Assets/Shader/Spine_SkeletonGraphic Screen.shader` | `Spine/SkeletonGraphic Screen` | 2812 | `27e734d9bc52ff8b` |
| 12 | 1 | `Assets/Shader/Spine_SkeletonGraphic.shader` | `Spine/SkeletonGraphic` | 2805 | `9c23d44004fde696` |
| 13 | 1 | `Assets/Shader/TextMeshPro_Distance Field (Surface).shader` | `TextMeshPro/Distance Field (Surface)` | 3423 | `0c23476e9f9bf881` |
| 14 | 1 | `Assets/Shader/TextMeshPro_Mobile_Distance Field (Surface).shader` | `TextMeshPro/Mobile/Distance Field (Surface)` | 2427 | `cafb4d1fa200b94f` |
| 15 | 1 | `Assets/Shader/TextMeshPro_Mobile_Distance Field - 2 Pass.shader` | `TextMeshPro/Mobile/Distance Field - 2 Pass` | 2830 | `a5b55e2df3d68666` |
| 16 | 1 | `Assets/Shader/TextMeshPro_Mobile_Distance Field - Masking.shader` | `TextMeshPro/Mobile/Distance Field - Masking` | 3080 | `0b286b37b4140678` |
| 17 | 1 | `Assets/Shader/TextMeshPro_Mobile_Distance Field Overlay.shader` | `TextMeshPro/Mobile/Distance Field Overlay` | 2829 | `605dc76b16a7dca3` |
| 18 | 1 | `Assets/Shader/UI_HeartSaturation.shader` | `UI/HeartSaturation` | 1476 | `9c9bd4712bccd470` |
| 19 | 1 | `Assets/Shader/UI_Multiply.shader` | `UI/Multiply` | 1423 | `f8bdbc96c69fee46` |
| 20 | 1 | `Assets/Shader/Universal Render Pipeline_2D_Sprite-Lit-Default.shader` | `Universal Render Pipeline/2D/Sprite-Lit-Default` | 1517 | `6925ae643aa69b78` |

### 2.2 Shaders with 0 material references (39; exact paths)

- `Assets/Shader/Hidden_CoreSRP_CoreCopy.shader` (`Hidden/CoreSRP/CoreCopy`, 736 B)
- `Assets/Shader/Hidden_Core_FallbackError.shader` (`Hidden/Core/FallbackError`, 738 B)
- `Assets/Shader/Hidden_Light2D.shader` (`Hidden/Light2D`, 829 B)
- `Assets/Shader/Hidden_Shader Graph_FallbackError.shader` (`Hidden/Shader Graph/FallbackError`, 746 B)
- `Assets/Shader/Hidden_Shadow2DShadowGeometry.shader` (`Hidden/Shadow2DShadowGeometry`, 812 B)
- `Assets/Shader/Hidden_Shadow2DShadowSprite.shader` (`Hidden/Shadow2DShadowSprite`, 1202 B)
- `Assets/Shader/Hidden_Shadow2DUnshadowGeometry.shader` (`Hidden/Shadow2DUnshadowGeometry`, 814 B)
- `Assets/Shader/Hidden_Shadow2DUnshadowSprite.shader` (`Hidden/Shadow2DUnshadowSprite`, 1204 B)
- `Assets/Shader/Hidden_ShadowProjected2D.shader` (`Hidden/ShadowProjected2D`, 807 B)
- `Assets/Shader/Hidden_TerrainEngine_Details_UniversalPipeline_BillboardWavingDoublePass.shader` (`Hidden/TerrainEngine/Details/UniversalPipeline/BillboardWavingDoublePass`, 1278 B)
- `Assets/Shader/Hidden_TerrainEngine_Details_UniversalPipeline_Vertexlit.shader` (`Hidden/TerrainEngine/Details/UniversalPipeline/Vertexlit`, 1101 B)
- `Assets/Shader/Hidden_TerrainEngine_Details_UniversalPipeline_WavingDoublePass.shader` (`Hidden/TerrainEngine/Details/UniversalPipeline/WavingDoublePass`, 1269 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Bloom.shader` (`Hidden/Universal Render Pipeline/Bloom`, 751 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_BokehDepthOfField.shader` (`Hidden/Universal Render Pipeline/BokehDepthOfField`, 763 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_CameraMotionBlur.shader` (`Hidden/Universal Render Pipeline/CameraMotionBlur`, 762 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_CopyDepth.shader` (`Hidden/Universal Render Pipeline/CopyDepth`, 755 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Debug_DebugReplacement.shader` (`Hidden/Universal Render Pipeline/Debug/DebugReplacement`, 768 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Edge Adaptive Spatial Upsampling.shader` (`Hidden/Universal Render Pipeline/Edge Adaptive Spatial Upsampling`, 778 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_FallbackError.shader` (`Hidden/Universal Render Pipeline/FallbackError`, 797 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_FinalPost.shader` (`Hidden/Universal Render Pipeline/FinalPost`, 755 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_GaussianDepthOfField.shader` (`Hidden/Universal Render Pipeline/GaussianDepthOfField`, 766 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_LensFlareDataDriven.shader` (`Hidden/Universal Render Pipeline/LensFlareDataDriven`, 765 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_LensFlareScreenSpace.shader` (`Hidden/Universal Render Pipeline/LensFlareScreenSpace`, 766 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_LutBuilderHdr.shader` (`Hidden/Universal Render Pipeline/LutBuilderHdr`, 759 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_LutBuilderLdr.shader` (`Hidden/Universal Render Pipeline/LutBuilderLdr`, 759 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_PaniniProjection.shader` (`Hidden/Universal Render Pipeline/PaniniProjection`, 762 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Sampling.shader` (`Hidden/Universal Render Pipeline/Sampling`, 754 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Scaling Setup.shader` (`Hidden/Universal Render Pipeline/Scaling Setup`, 759 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_Stop NaN.shader` (`Hidden/Universal Render Pipeline/Stop NaN`, 754 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_SubpixelMorphologicalAntialiasing.shader` (`Hidden/Universal Render Pipeline/SubpixelMorphologicalAntialiasing`, 901 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_TemporalAA.shader` (`Hidden/Universal Render Pipeline/TemporalAA`, 756 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_UberPost.shader` (`Hidden/Universal Render Pipeline/UberPost`, 754 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_XR_XRMirrorView.shader` (`Hidden/Universal Render Pipeline/XR/XRMirrorView`, 761 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_XR_XRMotionVector.shader` (`Hidden/Universal Render Pipeline/XR/XRMotionVector`, 763 B)
- `Assets/Shader/Hidden_Universal Render Pipeline_XR_XROcclusionMesh.shader` (`Hidden/Universal Render Pipeline/XR/XROcclusionMesh`, 764 B)
- `Assets/Shader/Hidden_Universal_BlitHDROverlay.shader` (`Hidden/Universal/BlitHDROverlay`, 744 B)
- `Assets/Shader/Hidden_Universal_CoreBlit.shader` (`Hidden/Universal/CoreBlit`, 738 B)
- `Assets/Shader/Hidden_Universal_CoreBlitColorAndDepth.shader` (`Hidden/Universal/CoreBlitColorAndDepth`, 751 B)
- `Assets/Shader/Hidden_Universal_HDRDebugView.shader` (`Hidden/Universal/HDRDebugView`, 742 B)

### 2.3 Materials (54 `.mat`, all shader refs resolved)

Exact list: `Assets/Material/HeartObedience_Mat.mat`, `Assets/Material/Moneygraphy-Rounded Atlas Material.mat`, `Assets/Material/MultiplyMaterial.mat`, `Assets/Material/Onani_Material.mat`, `Assets/Material/SkeletonGraphicAdditive.mat`, `Assets/Material/SkeletonGraphicDefault.mat`, `Assets/Material/SkeletonGraphicMultiply.mat`, `Assets/Material/SkeletonGraphicScreen.mat`, `Assets/Material/Sleep_Body1_Material.mat`, `Assets/Material/Sleep_Body2-1_Boobs_Material.mat`, `Assets/Material/Sleep_Body2-1_Face_Material.mat`, `Assets/Material/Sprite-Lit-Default.mat`, `Assets/Material/TMPro_Sprite.mat`, `Assets/Material/TextMeshPro_Sprite.mat`, `Assets/Material/TextMeshPro_Sprite_0.mat`, `Assets/Material/arin_1_Material.mat`, `Assets/Material/arin_2-1_Material.mat`, `Assets/Material/arin_2-2_Material.mat`, `Assets/Material/arin_3_Material.mat`, `Assets/Material/arin_Hand_Material.mat`, `Assets/Material/arin_title_Material.mat`, `Assets/Material/cut_4_Material.mat`, `Assets/Material/cut_face2_Material-Multiply.mat`, `Assets/Material/cut_face2_Material-Multiply_0.mat`, `Assets/Material/cut_face2_Material.mat`, `Assets/Material/cut_face2_Material_0.mat`, `Assets/Resources/fonts & materials/Anton SDF - Drop Shadow.mat`, `Assets/Resources/fonts & materials/Anton SDF - Outline.mat`, `Assets/Resources/fonts & materials/Anton SDF - Sunny Days.mat`, `Assets/Resources/fonts & materials/Anton SDF Material.mat`, `Assets/Resources/fonts & materials/Bangers SDF - Drop Shadow - 2 Pass.mat`, `Assets/Resources/fonts & materials/Bangers SDF - Drop Shadow.mat`, `Assets/Resources/fonts & materials/Bangers SDF - Outline.mat`, `Assets/Resources/fonts & materials/Bangers SDF Glow.mat`, `Assets/Resources/fonts & materials/Bangers SDF Logo - URP.mat`, `Assets/Resources/fonts & materials/Bangers SDF Logo.mat`, `Assets/Resources/fonts & materials/Bangers SDF Material.mat`, `Assets/Resources/fonts & materials/Electronic Highway Sign SDF Material.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF - Drop Shadow.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF - Outline.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF - Overlay.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF - Soft Mask.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF Material.mat`, `Assets/Resources/fonts & materials/LiberationSans SDF Material_0.mat`, `Assets/Resources/fonts & materials/Oswald Bold SDF Material.mat`, `Assets/Resources/fonts & materials/Roboto-Bold SDF - Drop Shadow.mat`, `Assets/Resources/fonts & materials/Roboto-Bold SDF - HDRP Unlit.mat`, `Assets/Resources/fonts & materials/Roboto-Bold SDF - Surface.mat`, `Assets/Resources/fonts & materials/Roboto-Bold SDF - URP.mat`, `Assets/Resources/fonts & materials/Roboto-Bold SDF Material.mat`, `Assets/Resources/fonts & materials/Unity Atlas Material.mat`, `Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Bloom.mat`, `Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Outline.mat`.

## 3. Scenes, `MassageRoom.unity` script refs, and unresolved GUID scan

### 3.1 `MassageRoom.unity` unresolved script GUIDs (2 — blocker)

| MonoBehaviour fileID | m_Script fileID | Unresolved GUID | GameObject | Other components on GameObject |
|---|---:|---|---|---|
| `&1108` | 11500000 | `dbbf95a7d8276e45c738f588a71798c2` | `&71` `ActionOrder` | `&1106` Image (UnityEngine.UI.dll), `&1107` `ActionOrderManager.cs`, `&1109` `SelfActions.cs`, `&1110` `ArinMood.cs` |
| `&1388` | 11500000 | `b59dea4edaf6998877c99268e575505e` | `&308` `Debug` | `&375` Transform only |

**Correlation (strong, not proof of GUID mapping):** `export.log` reports `Could not read MonoBehaviour structure for `MassageDebugTool`. Reason: Script ID is invalid` and the same for `LanguageDebugSwitcher`. Both names exist as MonoScript entries in `full/AuxiliaryFiles/path_id_map.json` under `globalgamemanagers.assets`: `MassageDebugTool` PathID **1152**, `LanguageDebugSwitcher` PathID **1843**. No `.cs` file, no plugin DLL type, and no other YAML file references either GUID. Whether `&1108` = `MassageDebugTool` and `&1388` = `LanguageDebugSwitcher` is **hypothesis** pending IL2CPP metadata/type-tree confirmation (tam03/tam04); the GUIDs and fileIDs are confirmed.

### 3.2 `MassageRoom.unity` MonoBehaviours with `m_Script: {fileID: 0}` (3 — missing script refs)

| MonoBehaviour fileID | GameObject | Other components on GameObject |
|---|---|---|
| `&1209` | `&157` `Text_Rage (1)` | RectTransform `&813`, CanvasRenderer `&504`, TMPUGUI `&1028` (`Unity.TextMeshPro.dll`, guid `67dfb1fdfb2b407222eda8e23ac8b724`) |
| `&1333` | `&268` `Text_Rage` | RectTransform `&922`, CanvasRenderer `&580`, TMPUGUI `&1031` |
| `&1412` | `&330` `Text_Rage (1)` | RectTransform `&979`, CanvasRenderer `&626`, TMPUGUI `&1033` |

Each `Text_Rage*` GameObject carries both a resolved TextMeshProUGUI component and a second, scriptless MonoBehaviour (likely a custom text/rage component stripped by the exporter). No GUID is available to identify it; it will appear as `Missing (Mono Script)` on import.

### 3.3 Build scene list (9 scenes, all enabled in `EditorBuildSettings.asset`, all files + metas present)

| # | Path | GUID | Bytes | Docs | MonoBehaviours | Missing script refs | Unresolved script refs |
|---:|---|---|---:|---:|---:|---:|---:|
| 0 | `Assets/Scenes/OpeningTitle.unity` | `d9b15371df2f2f54995c67710d190a89` | 19740 | 31 | 11 | 0 | 0 |
| 1 | `Assets/Scenes/StartMenu.unity` | `9386d107655eab24d9e075ebbf32ae47` | 456945 | 753 | 246 | 0 | 0 |
| 2 | `Assets/Scenes/Opening.unity` | `99bed115b8b5dca47b1420ff946f6223` | 59920 | 98 | 26 | 0 | 0 |
| 3 | `Assets/Scenes/Lobby.unity` | `a22dcdef18c0bbe47bef7f82199cae07` | 2586918 | 4530 | 1298 | 0 | 0 |
| 4 | `Assets/Scenes/MassageRoom.unity` | `d4df2639a328d494aad3936ff55ae6bd` | 875343 | 1506 | 483 | 3 | 2 |
| 5 | `Assets/Scenes/Reception.unity` | `2eaf52467ed5fa045a7bd9b7f435e269` | 1984365 | 2795 | 187 | 0 | 0 |
| 6 | `Assets/Scenes/DateSkip.unity` | `420c0e25abd928c49b77e80ecebc5275` | 280674 | 525 | 144 | 0 | 0 |
| 7 | `Assets/LockerMiniGame/Scenes/LockerMiniGame.unity` | `8d3d1d149a2dc1d429595eafaafe1ad0` | 180681 | 331 | 98 | 0 | 0 |
| 8 | `Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity` | `87a7155c21be0524096976f0aa0c1b98` | 379814 | 700 | 194 | 0 | 0 |

Unlisted `.unity` files on disk: none. Missing scene files: none. Scene metas missing: none. All other 7 scenes have 0 missing/unresolved script refs.

### 3.4 Unresolved GUID scan (1,690 YAML files scanned)

Meta summary: **3552 `.meta` files, 3552 unique GUIDs, 0 duplicates**, 0 orphan metas. YAML GUID refs that do not resolve: **40 builtin-placeholder refs** (Unity built-in GUIDs `0000000000000000e000000000000000` ×28 and `0000000000000000f000000000000000` ×12 — these are Unity built-in resources, **not** missing project assets) and **2 non-builtin refs across 2 GUIDs** (the two `MassageRoom.unity` script GUIDs above).

| YAML file | Builtin `e000` | Builtin `f000` | Non-builtin |
|---|---:|---:|---|
| `Assets/GameObject/DebugUIPanel.prefab` | 0 | 1 | — |
| `Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity` | 1 | 1 | — |
| `Assets/LockerMiniGame/Scenes/LockerMiniGame.unity` | 1 | 1 | — |
| `Assets/Scenes/DateSkip.unity` | 1 | 1 | — |
| `Assets/Scenes/Lobby.unity` | 1 | 1 | — |
| `Assets/Scenes/MassageRoom.unity` | 14 | 2 | `b59dea4edaf6998877c99268e575505e` ×1, `dbbf95a7d8276e45c738f588a71798c2` ×1 |
| `Assets/Scenes/Opening.unity` | 1 | 1 | — |
| `Assets/Scenes/OpeningTitle.unity` | 1 | 1 | — |
| `Assets/Scenes/Reception.unity` | 5 | 2 | — |
| `Assets/Scenes/StartMenu.unity` | 3 | 1 | — |

## 4. Missing `.cs.meta` files (11 assets without `.meta`)

All 11 missing-meta assets are `.cs` files (0 non-`.cs` assets lack `.meta`; 0 orphan `.meta`). When Unity imports the project it will mint new random GUIDs for these scripts. None of the currently-present YAML files reference these 11 scripts by GUID (the only unresolved YAML GUIDs are the two MassageRoom script GUIDs in §3.1), so import will succeed, but any deterministic GUID plan or future reference must account for them.

| # | Missing `.cs.meta` target | Group |
|---:|---|---|
| 1 | `Assets/Editor/iOSBuild.cs` | Editor (installed by prepare_project.py; no meta intentionally) |
| 2 | `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs` | Assembly-CSharp-firstpass |
| 3 | `Assets/Scripts/Assembly-CSharp/ArinTolerance.cs` | Assembly-CSharp |
| 4 | `Assets/Scripts/Assembly-CSharp/CustomerSlot.cs` | Assembly-CSharp |
| 5 | `Assets/Scripts/Assembly-CSharp/Dialogue.cs` | Assembly-CSharp |
| 6 | `Assets/Scripts/Assembly-CSharp/LoadingType.cs` | Assembly-CSharp |
| 7 | `Assets/Scripts/Assembly-CSharp/LockerData.cs` | Assembly-CSharp |
| 8 | `Assets/Scripts/Assembly-CSharp/LockerType.cs` | Assembly-CSharp |
| 9 | `Assets/Scripts/Assembly-CSharp/MassagePartProgress.cs` | Assembly-CSharp |
| 10 | `Assets/Scripts/Assembly-CSharp/PartNeglect.cs` | Assembly-CSharp |
| 11 | `Assets/Scripts/Assembly-CSharp/PlayerData.cs` | Assembly-CSharp |

## 5. Packages / manifest gaps

- `Packages/manifest.json`: **31 dependencies**, all built-in `com.unity.modules.*` (`com.unity.modules.ai`, `com.unity.modules.androidjni`, `com.unity.modules.animation`, `com.unity.modules.assetbundle`, `com.unity.modules.audio`, `com.unity.modules.cloth`, `com.unity.modules.director`, `com.unity.modules.imageconversion`, `com.unity.modules.imgui`, `com.unity.modules.jsonserialize`, `com.unity.modules.particlesystem`, `com.unity.modules.physics`, `com.unity.modules.physics2d`, `com.unity.modules.screencapture`, `com.unity.modules.terrain`, `com.unity.modules.terrainphysics`, `com.unity.modules.tilemap`, `com.unity.modules.ui`, `com.unity.modules.uielements`, `com.unity.modules.umbra`, `com.unity.modules.unityanalytics`, `com.unity.modules.unitywebrequest`, `com.unity.modules.unitywebrequestassetbundle`, `com.unity.modules.unitywebrequestaudio`, `com.unity.modules.unitywebrequesttexture`, `com.unity.modules.unitywebrequestwww`, `com.unity.modules.vehicles`, `com.unity.modules.video`, `com.unity.modules.vr`, `com.unity.modules.wind`, `com.unity.modules.xr`). **No `Packages/packages-lock.json`.** No UPM packages, no scoped registries, no asset-store packages declared.
- Script `using` namespaces scanned in 339 `.cs` files (Assembly-CSharp + firstpass): `UnityEngine` ×329, `System` ×36, `UnityEngine.UI` ×20, `System.Runtime.CompilerServices` ×20, `System.Collections.Generic` ×13, `System.Collections` ×10, `System.Diagnostics` ×9, `WRMY.Lobby` ×7, `DG.Tweening.Core` ×7, `DG.Tweening.Plugins.Options` ×7, `LockerMiniGame` ×5, `UnityEngine.Events` ×4, `DG.Tweening.Plugins` ×4, `DG.Tweening.Plugins.Core` ×4, `DG.Tweening.Plugins.Core.PathCore` ×3, `System.Text` ×2, `UnityEngine.SceneManagement` ×2, `DG.Tweening.Core.Enums` ×2, `Reception.Controllers` ×1, `Reception.Data` ×1, `System.IO` ×1, `System.Threading` ×1, `UnityEngine.EventSystems` ×1, `UnityEngine.Rendering` ×1, `TMPro` ×1, `System.Text.RegularExpressions` ×1, `Spine` ×1, `Spine.Unity` ×1, `UnityEngine.Audio` ×1, `System.Globalization` ×1, `System.Runtime.InteropServices` ×1, `System.Threading.Tasks` ×1, `System.Reflection` ×1, `UnityEngine.Scripting` ×1.
- Scene/prefab DLL MonoScript refs show the runtime dependency on the bundled DLLs: `UnityEngine.UI.dll` ×2632, `Unity.RenderPipelines.Core.Runtime.dll` ×127, `spine-unity.dll` ×29, `Unity.TextMeshPro.dll` ×15, `Unity.InputSystem.dll` ×9, `Unity.RenderPipelines.Universal.Runtime.dll` ×8, `Unity.RenderPipelines.Universal.2D.Runtime.dll` ×1.
- **External package/asset-store groups evidenced by plugin DLLs but absent from `manifest.json` (16):**

The package/source names below are **inferred** from the DLL filenames (not found in the project); 10 are UPM package candidates, 3 are Asset Store packages (DOTween/Spine), and 3 are runtime/helper assemblies rather than UPM packages.

| # | Inferred package / source | Evidenced by plugin DLL(s) | In manifest | Notes |
|---:|---|---|---|---|
| 1 | `asset-store:Demigiant.DOTween` | `DOTween.dll` | no | DOTween.dll (+ DOTween module sources in firstpass) |
| 2 | `asset-store:Spine.Runtime` | `spine-csharp.dll` | no | spine-csharp.dll |
| 3 | `asset-store:Spine.Unity` | `spine-unity.dll` | no | spine-unity.dll; scene DLL refs ×29; 20+ Spine shaders/materials |
| 4 | `assetripper-generated-stub` | `__Generated.dll` | no | __Generated.dll; AssetRipper generated stub assembly, not a real package |
| 5 | `com.unity.2d.animation` | `Unity.2D.Animation.Runtime.dll` | no | DLL present; 0 scene/prefab DLL MonoScript refs |
| 6 | `com.unity.2d.common` | `Unity.2D.Common.Runtime.dll` | no | DLL present; 0 scene/prefab DLL MonoScript refs |
| 7 | `com.unity.2d.spriteshape` | `Unity.2D.SpriteShape.Runtime.dll` | no | DLL present; 0 scene/prefab DLL MonoScript refs |
| 8 | `com.unity.burst` | `Unity.Burst.Unsafe.dll`, `Unity.Burst.dll` | no | DLLs present; 0 scene/prefab DLL MonoScript refs |
| 9 | `com.unity.collections` | `Unity.Collections.LowLevel.ILSupport.dll`, `Unity.Collections.dll` | no | DLLs present; 0 scene/prefab DLL MonoScript refs |
| 10 | `com.unity.collections-or-mscorlib` | `System.Runtime.CompilerServices.Unsafe.dll` | no | System.Runtime.CompilerServices.Unsafe.dll; runtime shim, not a UPM package name |
| 11 | `com.unity.inputsystem` | `Unity.InputSystem.ForUI.dll`, `Unity.InputSystem.dll` | no | Input System; scene DLL refs ×9; ProjectSettings activeInputHandler=2 |
| 12 | `com.unity.mathematics` | `Unity.Mathematics.dll` | no | DLL present; 0 scene/prefab DLL MonoScript refs |
| 13 | `com.unity.render-pipelines.core` | `Unity.RenderPipelines.Core.Runtime.Shared.dll`, `Unity.RenderPipelines.Core.Runtime.dll` | no | core RP runtime; scene DLL refs ×127 |
| 14 | `com.unity.render-pipelines.universal` | `Unity.RenderPipeline.Universal.ShaderLibrary.dll`, `Unity.RenderPipelines.GPUDriven.Runtime.dll`, `Unity.RenderPipelines.Universal.2D.Runtime.dll`, `Unity.RenderPipelines.Universal.Runtime.dll` | no | URP runtime + 2D + shader library + GPU driven; scene DLL refs ×9; GraphicsSettings custom RP points to Assets/MonoBehaviour/UniversalRP.asset |
| 15 | `com.unity.ugui` | `Unity.TextMeshPro.dll`, `UnityEngine.UI.dll` | no | UGUI + TextMeshPro; scenes use UnityEngine.UI.dll ×2632 and Unity.TextMeshPro.dll ×15 |
| 16 | `unity-internal-engine-bridge` | `Unity.InternalAPIEngineBridge.001.dll` | no | Unity.InternalAPIEngineBridge.001.dll; Unity internal bridge, not a UPM package name |

**Impact (confirmed):** the scripts/scenes compile against DLLs in `Assets/Plugins/` only; restoring official UPM packages (matching Unity 6000.0.85f1) is required for the iOS/editor build to have engine module assemblies and for real shaders to replace the 59 stubs, but adding them alongside the current DLLs risks duplicate assemblies — tam04/tam06 must reconcile per package.

## 6. Plugin import settings (`Assets/Plugins`, 24 DLL + 24 `.dll.meta`)

All 24 `.dll.meta` files have identical import flags: **`Any: enabled: 1`** and **`Editor: enabled: 1`**; `validateReferences: 0`, `isExplicitlyReferenced: 0`, `output.dllType: 0`; **no iOS-specific platform override block** exists in any meta. Before `prepare_project.py` patched them, all 24 had `Editor: enabled: 0` (AssetRipper marks managed plugins player-only). `prepare_project.py` reported `plugin_metas_patched=24`; the bootstrap re-verifies 24 Editor-enabled and 0 Editor-disabled.

Dropped from the export by `prepare_project.py` (3): `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`, `Assets/Plugins/UnityEngine.UnityConsentModule.dll`, `Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta` (a fourth `DROP_FILES` entry, `Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs`, is absent from the export).

| # | DLL path | Bytes | SHA-256 (first 16) | Any | Editor |
|---:|---|---:|---|---:|---:|
| 1 | `Assets/Plugins/DOTween.dll` | 724480 | `30b772655c01e565` | 1 | 1 |
| 2 | `Assets/Plugins/System.Runtime.CompilerServices.Unsafe.dll` | 1536 | `eac4d9bf423b035e` | 1 | 1 |
| 3 | `Assets/Plugins/Unity.2D.Animation.Runtime.dll` | 38400 | `51dcbb4438db9eb2` | 1 | 1 |
| 4 | `Assets/Plugins/Unity.2D.Common.Runtime.dll` | 17408 | `2b555364e45c4d15` | 1 | 1 |
| 5 | `Assets/Plugins/Unity.2D.SpriteShape.Runtime.dll` | 39424 | `8a1681945417ac04` | 1 | 1 |
| 6 | `Assets/Plugins/Unity.Burst.Unsafe.dll` | 5120 | `ae41b57edd39353a` | 1 | 1 |
| 7 | `Assets/Plugins/Unity.Burst.dll` | 317440 | `9e0a6a55bf100333` | 1 | 1 |
| 8 | `Assets/Plugins/Unity.Collections.LowLevel.ILSupport.dll` | 3584 | `dd71fb7317f86e5d` | 1 | 1 |
| 9 | `Assets/Plugins/Unity.Collections.dll` | 251904 | `4e62eebc0b6b01ce` | 1 | 1 |
| 10 | `Assets/Plugins/Unity.InputSystem.ForUI.dll` | 6144 | `e58788fe7e746c8d` | 1 | 1 |
| 11 | `Assets/Plugins/Unity.InputSystem.dll` | 531456 | `cabf777e6b2e6704` | 1 | 1 |
| 12 | `Assets/Plugins/Unity.InternalAPIEngineBridge.001.dll` | 3584 | `be62ac51d7f1229f` | 1 | 1 |
| 13 | `Assets/Plugins/Unity.Mathematics.dll` | 520704 | `6a8e722b1b882fea` | 1 | 1 |
| 14 | `Assets/Plugins/Unity.RenderPipeline.Universal.ShaderLibrary.dll` | 6144 | `20302137012447df` | 1 | 1 |
| 15 | `Assets/Plugins/Unity.RenderPipelines.Core.Runtime.Shared.dll` | 2560 | `6e346e4116ab269e` | 1 | 1 |
| 16 | `Assets/Plugins/Unity.RenderPipelines.Core.Runtime.dll` | 413184 | `e20eb63968f938a0` | 1 | 1 |
| 17 | `Assets/Plugins/Unity.RenderPipelines.GPUDriven.Runtime.dll` | 100352 | `b6bd330f5b2dc549` | 1 | 1 |
| 18 | `Assets/Plugins/Unity.RenderPipelines.Universal.2D.Runtime.dll` | 93184 | `f5fe6562a7380830` | 1 | 1 |
| 19 | `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll` | 335360 | `a35401540e799220` | 1 | 1 |
| 20 | `Assets/Plugins/Unity.TextMeshPro.dll` | 135680 | `b4d9cffa5d00a02a` | 1 | 1 |
| 21 | `Assets/Plugins/UnityEngine.UI.dll` | 118272 | `231178ff6896f87c` | 1 | 1 |
| 22 | `Assets/Plugins/__Generated.dll` | 2048 | `7b2b095200926dac` | 1 | 1 |
| 23 | `Assets/Plugins/spine-csharp.dll` | 656896 | `211fbcc551798b9a` | 1 | 1 |
| 24 | `Assets/Plugins/spine-unity.dll` | 704512 | `19856ce3165fff1b` | 1 | 1 |

**PENDING (not testable on this Windows host):** iOS player inclusion of each managed plugin (no Unity 6000.0.85f1 iOS player installed here). `Any: 1` means included on all platforms including iOS by default; whether each DLL is a real player assembly or an editor-only/engine-conflicting module must be validated in the Unicode/iOS build.

## 7. ProjectSettings, URP and iOS build configuration gaps

Observed values in `ProjectSettings/ProjectSettings.asset` (`inventory.json` → `project_settings`):

| Key | Observed value | Gap / note |
|---|---|---|
| Unity version (`ProjectVersion.txt`) | `6000.0.85f1` | matches brief (changeset ee7790f1426a per brief) |
| `companyName` / `productName` / `bundleVersion` | `Warumiyo` / `The Taming Massage Parlor - Arin Demo` / `1.0.0` | matches brief |
| `applicationIdentifier` | `{}` | empty; brief bundle id `com.warumiyo.tamingmassageparlor` must be set for iOS (likely by iOSBuild.cs/CI) |
| `iPhoneSdkVersion` / `targetDevice` / `targetOSVersion` | `0` / `2` / `(key absent)` | iPhone SDK 0; targetDevice 2 (iPhone+iPad); targetOSVersion absent |
| `allowedAutorotateToPortrait` / PortraitUpsideDown / LandscapeRight / LandscapeLeft | `1` / `1` / `1` / `1` | all 4 enabled |
| `defaultInterfaceOrientation` | `(key absent)` | key absent; set explicitly for iOS |
| `m_ActiveColorSpace` / `activeInputHandler` | `0` / `2` | 0 = Gamma; 2 = Both (Input System + legacy) |
| `scriptingBackend` / `apiCompatibilityLevelPerPlatform` | `{}` / `{}` | empty maps; brief says IL2CPP x64 for iOS; `apiCompatibilityLevel`=3 |
| `stripEngineCode` / `managedStrippingLevel` / `il2cppCompilerConfiguration` | `0` / `{}` / `{}` | empty maps; stripEngineCode=0 |
| `m_ShowUnitySplashScreen` | `1` | splash enabled |
| `GraphicsSettings.m_CustomRenderPipeline` | guid `c99836e9fce3ef5428273e27abd4efb4` → `Assets/MonoBehaviour/UniversalRP.asset` | resolves; URP asset script guid `c88ab7b37c4f350242674d2efd621c19` → `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`; renderer list ['cbecf1481503ca749a8fcaa803a1deb4'] → ['Assets/MonoBehaviour/Renderer2D.asset'] |
| `GraphicsSettings.m_RenderPipelineGlobalSettingsMap` | `{} (empty)` | empty set; export.log could not read `UniversalRenderPipelineGlobalSettings` (SerializeReference) |
| `QualitySettings.customRenderPipeline` values | {fileID: 0} | all level overrides disabled (0) |

Additional confirmed gaps: `applicationIdentifier` has no iOS entry, `scriptingBackend` has no iOS IL2CPP entry, `buildNumber`/`managedStrippingLevel`/`il2cppCompilerConfiguration` maps are empty, and no `packages-lock.json` pins Unity package versions. `EditorBuildSettings.asset` lists all 9 scenes enabled (correct paths/GUIDs in §3.3).

## 8. Export tool and CI-script failures (evidence)

### 8.1 `export.log` (from `taming-unity-export` artifact, 15,598 B)

Decompile failures (produce the 2 empty scripts in §1.3):

- `Error decompiling @06000171 Hstatus2Manager.CollectRows`
- `Error decompiling @060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`

MonoBehaviour structure read failures:

- `UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings` — UnityEngine.Rendering.RenderPipelineGraphicsSettingsCollection.m_List uses the [SerializeReference] attribute, which is currently not supported.
- `MassageDebugTool` — Script ID is invalid
- `LanguageDebugSwitcher` — Script ID is invalid

Also confirmed from the summary/metadata: export job `taming` (mode `dump`, profile `full-project`) ran 2026-12-30T12:12:47Z→12:15:27Z, 7210 files / 411,854,330 bytes, 1 job success, 0 failed. `full/AuxiliaryFiles/path_id_map.json` lists `MassageDebugTool` (PathID 1152) and `LanguageDebugSwitcher` (PathID 1843) as `MonoScript` objects in `globalgamemanagers.assets` (§3.1).

### 8.2 `prepare_project.py --selftest` on Windows (upstream CI bug)

Running `python scripts/taming/prepare_project.py --selftest` on this Windows RDP fails with `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` because `os.path.relpath()` returns backslashes while the selftest asserts the POSIX path `Assets/Plugins/Test.dll.meta`. The **normal** prepare path (run by `bootstrap.py`) succeeds on Windows. This is an upstream portability bug for tam06/CI, not a bootstrap blocker.

## 9. Handoff notes (tam02–tam06)

Cross-cutting ordering: **tam03** (recover real IL/source and fix exporter) feeds **tam02** (repair/compile); **tam04** (project wiring/metas/packages) and **tam05** (real shaders/materials) unblock the iOS player; **tam06** validates the end-to-end CI build. Nothing here is a clean-room rewrite: every non-dummy script, scene, material and metadata item above is from the public artifacts.

### tam02 — C# repair / compile

1. **Hard compile blockers first:** fix the 15 Assembly-CSharp syntax-error files in §1.1 (72 `Error near IL_...` markers) and firstpass `DOTweenModuleUI.cs:247`. These 16 files alone stop compilation of both assemblies. The markers are invalid `void <local> = /*Error...*/;` declarations; mechanical repair gets syntax green but **semantics remain unverified** because each marker encodes an unresolved stack-underflow value.
2. **IL-damaged non-dummy (9 files, §1.2):** `ArinBlinkController.cs`, `ArinBlinkControllerSC.cs`, `ArinController.cs`, `ChapterTitle.cs`, `DataManager.cs`, `DateSkipDebug.cs`, `GameCalendar.cs`, `LobbyMenuButton.cs`, `PlayerData.cs` — these parse but carry 2–25 IL warnings each and method-not-found placeholders. Prioritize `DataManager.cs` (5 refs) and `ArinBlinkControllerSC.cs` (6 refs) / `LobbyMenuButton.cs` (6 refs) because scenes use them.
3. **Clean/semantic-risk (10 files, §1.5):** audit against original behavior; 2 are scene-referenced (`LanguageSetting.cs`, `LanguageSprite.cs`).
4. **Empty (2 files, §1.3):** `DemoShowcase.cs`, `Hstatus2Manager.cs` cannot be repaired without recovered source (tam03); do not invent logic.
5. **Dummy stubs (295 files, §1.4/App. A):** syntax repair cannot restore game logic. Start with the referenced stubs (§1.4 list: `ButtonHoverScale.cs` ×47, `Reception/UI/LocalizedText.cs` ×35, `PointerOver.cs` ×32, `PointerOver2.cs` ×27, `MenuButton.cs` ×25, `LocalizedText.cs` ×22, `TargetManager.cs` ×17, `GaugeBar.cs` ×15, `SetActive.cs` ×14, `LockerMiniGame/LockerText.cs` ×11, `LocalizedFont.cs` ×10) once tam03 recovers bodies; 158 of the 331 scripts are not referenced by any scene/prefab.
6. Cross-check: our Roslyn syntax parse (15 files/142 errors) agrees with agent-9's exact Unity-reference compile reported in fleet chat (142 errors/15 files Assembly-CSharp; 236 errors/9 files firstpass). Per-file hashes are in `inventory.json`.

### tam03 — decompile / IL recovery pipeline

1. **Dummy stubs:** 295/331 scripts are 0-logic stubs (795043 bytes); root cause is the export's script decompilation. Fix the AssetRipper/Cpp2IL/decompiler pipeline or export with full IL2CPP metadata so real bodies are produced; then diff against §1.4 and our hashes.
2. **Method-not-found addresses:** 215 `Method not found @<addr>` occurrences in 16 non-dummy Assembly-CSharp files map to **25 unique addresses**: `180002430`, `180002780`, `18032B9C0`, `18032B9E0`, `18032C370`, `18032C750`, `18032C950`, `1803320F0`, `180335080`, `1803B14AC`, `1803EDE40`, `1803F2F90`, `180405B20`, `18089AE80`, `18089B880`, `180C5F930`, `180C6BDF0`, `180ED5740`, `180F3EF30`, `181007A10`, `18101C140`, `18103A5D0`, `18106E1E0`, `18149E770`, `181B31120`. Firstpass has 281 occurrences (142 in `DOTweenModuleUI.cs`). Resolve these against IL2CPP `global-metadata.dat`/method definitions.
3. **Empty scripts:** `Hstatus2Manager.cs` failure `@06000171 Hstatus2Manager.CollectRows` and `DemoShowcase.cs` failure `@060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0` (export.log). Fix decompiler crash for those methods (IndexOutOfRangeException / Sequence contains no elements) and re-export.
4. **Missing MonoScript types:** `MassageDebugTool` (PathID 1152) and `LanguageDebugSwitcher` (PathID 1843) exist in `globalgamemanagers.assets` but have no exported `.cs`/DLL type; correlate with MassageRoom `&1108`/`&1388` (§3.1) and check IL2CPP metadata for their definitions.
5. **IL warnings/stack underflows:** 946 `//IL_` warnings and 829 `Expected ..., but got` / 98 `Unknown result type` occurrences indicate the exporter's simulated stack was lost; capturing/resolving this in the pipeline removes both the 72 hard syntax errors and the 9 damaged files in one class of fix.

### tam04 — ProjectSettings / metas / packages / scene wiring

1. **Missing `.cs.meta` (11 files, §4):** generate deterministic `.cs.meta` files (fresh GUIDs) for the 9 Assembly-CSharp scripts, firstpass `DOTweenCYInstruction.cs`, and `Assets/Editor/iOSBuild.cs`; verify import has no new unresolved GUIDs. (Chat split observed: agent-48 taking missing `.cs.meta` + MassageRoom GUIDs, agent-58 taking ProjectSettings/manifest/metas/build list.)
2. **MassageRoom scene wiring (§3.1/§3.2):** resolve or explicitly stub the 2 unresolved script GUIDs (`dbbf95a7d8276e45c738f588a71798c2` on `ActionOrder` `&71`, component `&1108`; `b59dea4edaf6998877c99268e575505e` on `Debug` `&308`, component `&1388`) and the 3 scriptless `Text_Rage` MonoBehaviours (`&1209`, `&1333`, `&1412`). Do not invent behavior: if the source types are `MassageDebugTool`/`LanguageDebugSwitcher` (hypothesis), recover their real definitions via tam03 or disable/remove the components with explicit evidence.
3. **Packages/manifest.json (§5):** 31 built-in modules only, no lockfile; 16 external assembly/package groups (10 UPM + 3 Asset Store + 3 helper assemblies) are evidenced solely by 24 plugin DLLs. Decide per package whether to restore the official UPM package for Unity 6000.0.85f1 (URP, UGUI/TMP, Input System, 2D, Burst, Collections, Mathematics) vs keep bundled DLLs; remove/avoid duplicate assemblies. DOTween and Spine are Asset Store packages not in UPM (their DLLs + firstpass sources must stay).
4. **Plugin metas (§6):** keep `Editor: enabled: 1` for all 24 (otherwise Assembly-CSharp cannot reference plugins); review whether engine modules should remain under `Assets/Plugins` once UPM packages are added, and verify iOS player inclusion. Note `__Generated.dll` and `UnityEngine.UnityConsentModule.dll` was dropped.
5. **ProjectSettings (§7):** set iOS identifier `com.warumiyo.tamingmassageparlor`, `scriptingBackend` IL2CPP, `targetOSVersion`, `defaultInterfaceOrientation`, build number; populate/validate `m_RenderPipelineGlobalSettingsMap` (or accept URP default with evidence); confirm all 9 scenes stay enabled in `EditorBuildSettings.asset`.

### tam05 — shaders / materials / GUIDs

1. **All 59 `.shader` files are `DummyShaderTextExporter` stubs** (generic vertex/fragment body; `.meta` present). Replace with real shaders, priority by material refs (§2.1): `Spine_Skeleton` (13), `TextMeshPro_Mobile_Distance Field` (12), `TextMeshPro_Distance Field` (6), `TextMeshPro_Sprite` (3), `Spine_Blend Modes_Skeleton PMA Multiply` (2), `TMP_SDF-HDRP LIT/UNLIT` and `TMP_SDF-URP Lit` (2 each), `Spine_SkeletonGraphic` (+Additive/Multiply/Screen, 1 each), `UI_HeartSaturation`, `UI_Multiply`, `URP_2D_Sprite-Lit-Default` (1 each), and the 7 single-ref TMP Mobile/Distance variants. 39 shaders are unreferenced by materials (§2.1–2.2) but may still be referenced by scene/prefab data or URP/Spine runtime — cover them too.
2. **Sources:** URP, TextMeshPro and Spine official shader sources matching Unity 6000.0.85f1 / plugin versions can replace most stubs (confirm package versions from DLL metadata or tam04); `UI_HeartSaturation.shader` and `UI_Multiply.shader` are game-specific and must be recovered/reconstructed from original material/shader evidence, not guessed. Preserve shader `.meta` GUIDs so all 54 materials (and scene/prefab refs) keep resolving.
3. **GUIDs:** all 54 material `m_Shader` GUIDs resolve (0 unresolved); all 59 shaders have unique `.meta` GUIDs (0 duplicate GUIDs among 3552 metas). Do not regenerate shader GUIDs. Confirm the `UniversalRenderPipelineGlobalSettings` gap (§7/§8.1) does not break URP variant stripping.

### tam06 — CI / iOS build validation

1. **Pinned CI reference:** repo `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS` @ `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`; hashes of `prepare_project.py`, `iOSBuild.cs`, `apply_assetripper_overrides.py`, `.github/workflows/taming-ios.yml`, `taming-decompile.yml` are pinned in `taming/bootstrap/manifest.json`; `bootstrap.py` re-verifies them.
2. **Windows selftest bug (§8.2):** fix `assert patched == ["Assets/Plugins/Test.dll.meta"]` to compare normalized POSIX paths (use `.replace(os.sep, '/')` or `PurePosixPath`). Normal path works on Windows.
3. **Unity version:** `6000.0.85f1` (changeset ee7790f1426a per brief; not verified here — no Unity editor on this Windows host). CI needs matching Unity iOS modules + macOS runner for player build; everything in this report is **PENDING** for actual Unity import/iOS compile until a macOS/Unity CI run shows logs.
4. **Expected build blockers to assert in CI:** 15 Assembly-CSharp + 1 firstpass syntax errors (§1.1/§1.6) and 295 dummy stubs block a meaningful player until tam02/tam03 land; 59 stub shaders compile as placeholder exports but render nothing (§2); 2 unresolved GUIDs + 3 missing scripts in MassageRoom (§3.1/§3.2); 11 missing `.cs.meta` (§4); packages manifest lacks URP/UGUI/TMP/InputSystem/2D/Burst/Collections/Mathematics (§5); plugin metas have no iOS platform override (§6); ProjectSettings lacks bundle id/IL2CPP maps/orientation (§7); no `Library/` (fresh bootstrap runs import from scratch).
5. **Reusable artifacts:** `C:\taming\UnityProject` on agent-33 (and reproducible anywhere via `python taming\bootstrap\bootstrap.py --workdir <dir>` with `PROJECT_TOKEN` or cached artifacts + `--offline`); the `--check` baseline is `taming/bootstrap/expected_inventory.json`.

## 10. Verification summary (agent-33, 2026-12-30)

- `python taming\bootstrap\bootstrap.py --workdir C:\taming\fresh-test` (fresh dir, `PROJECT_TOKEN` download path): downloaded both artifacts with pinned SHA-256, extracted, fetched CI repo @c0f9f1e, ran `prepare_project.py` (`extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False`; `331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`), `CHECK OK: expected_inventory.json matches expected inventory baseline`, exit 0.
- `python taming\bootstrap\bootstrap.py --workdir C:\taming\fresh-test --offline` (cached artifacts, no network): all pins re-verified, prepare + inventory `CHECK OK`, exit 0.
- `python taming\bootstrap\inventory.py C:\taming\UnityProject --out C:\taming\work\inventory.json --export-log C:\taming\export\export.log --roslyn-json C:\taming\work\roslyn_syntax.json --quiet`: 309,521 B JSON; `CHECK OK` against `taming/bootstrap/expected_inventory.json`.
- Roslyn syntax trees (parsed on this RDP): Assembly-CSharp 331 files, 15 with errors, 142 errors (CS1547 ×70, CS1525 ×72); firstpass 8 files, 1 with errors (2 errors, `DOTweenModuleUI.cs:247`).
- `MassageRoom.unity`: 1506 docs, 365 GameObjects, 483 MonoBehaviours, 1138 component refs resolved; 2 unresolved GUIDs, 3 scriptless MonoBehaviours (documented above). All 9 scenes present with metas and enabled in build settings.
- `inventory.py --check`: 0 mismatches (exact counts + exact blocker file lists pinned).

## Appendix A — exact list of 295 `Dummy class.` stub files (Assembly-CSharp)

Relative to `Assets/Scripts/Assembly-CSharp/`. Each file contains `Dummy class.` (verified by `inventory.py`); byte size and SHA-256 per file are in `inventory.json` → `scripts.assembly_csharp.files`.

**Root (98):** `ActionEntryButton.cs`, `ActionListPanel.cs`, `ActionOrderManager.cs`, `ArinHonorific.cs`, `ArinIdleTalk.cs`, `ArinMood.cs`, `ArinNextPanel.cs`, `ArinRequest.cs`, `ArinSlapManager.cs`, `BodyPoseController.cs`, `BraPeekSlider.cs`, `BubbleLine.cs`, `ButtonHoverScale.cs`, `ButtonLabelDim.cs`, `ChatController.cs`, `DropdownSample.cs`, `EnvMapAnimator.cs`, `FaceController.cs`, `FacePartTransitions.cs`, `FaceZoom.cs`, `GambleRoulette.cs`, `GaugeBar.cs`, `HoverTooltip.cs`, `Hstatus1Manager.cs`, `IntensityBadge.cs`, `InteractionOptionButton.cs`, `LanguageDefault.cs`, `LanguageSettings.cs`, `LineFormat.cs`, `LinkManager.cs`, `LocalizationFonts.cs`, `LocalizedFont.cs`, `LocalizedText.cs`, `LogSystem.cs`, `LogoVoice.cs`, `M1Massage.cs`, `MRouteMassage.cs`, `MSGInfoController.cs`, `MTimingBar.cs`, `MassageActionTable.cs`, `MassageEnding.cs`, `MassageGaugeUI.cs`, `MassageLevelEffects.cs`, `MassageModeUI.cs`, `MassageProgress.cs`, `MassageRejection.cs`, `MassageState.cs`, `MassageStateManager.cs`, `MassageTutorial.cs`, `MeasureManager.cs`, `MenuButton.cs`, `ModeRuleHint.cs`, `OpeningManager.cs`, `OptionButtons.cs`, `OrderSlotDrag.cs`, `PCManager.cs`, `PCPowerToggle.cs`, `PainFlash.cs`, `PartCondition.cs`, `PlaybackSpeedButton.cs`, `PointerOver.cs`, `PointerOver2.cs`, `PointerOver3.cs`, `PointerOver4.cs`, `PoseChangeTalk.cs`, `ProfileManager.cs`, `PussyCutNarration.cs`, `RageReaction.cs`, `ResultPanel.cs`, `RoundedSprite.cs`, `S1Massage.cs`, `SMBarController.cs`, `SMChoiceIcon.cs`, `SMMassage.cs`, `SMPointsBox.cs`, `SRouteMassage.cs`, `SaveLoadPanel.cs`, `SaveSlot.cs`, `SelfActions.cs`, `SensitivesManager.cs`, `SetActive.cs`, `SleepCutActionTable.cs`, `SleepCutController.cs`, `SoundManager.cs`, `SpineClipRaycastFilter.cs`, `StartManager.cs`, `StatusText.cs`, `SubPoseTogglePill.cs`, `TargetGroupFader.cs`, `TargetManager.cs`, `TimeGaugeUI.cs`, `TipToast.cs`, `TooltipPanel.cs`, `TutorialPopup.cs`, `UIManager.cs`, `UISlideController.cs`, `UIText.cs`, `VibrationAnimation.cs`

**`Lobby/DateSkip/` (3):** `CalendarGridUI.cs`, `DateSkipController.cs`, `DateSkipSidePanel.cs`

**`LockerMiniGame/` (24):** `ArinFaceScript.cs`, `ArinLobbyFlow.cs`, `ArinStandingLook.cs`, `ChangingRoomManager.cs`, `ComicCutPopup.cs`, `FitOneLine.cs`, `HintBubble.cs`, `LobbyLockerDoors.cs`, `LockerCutscene.cs`, `LockerEntryDoor.cs`, `LockerFlow.cs`, `LockerGameManager.cs`, `LockerHotspot.cs`, `LockerLobbyReturn.cs`, `LockerOutOfOrderSign.cs`, `LockerSkill.cs`, `LockerText.cs`, `LockerTexts.cs`, `LockerUiFx.cs`, `MazePath.cs`, `PointerInput.cs`, `ScrewView.cs`, `TimerGauge.cs`, `WomenRoomGate.cs`

**`Reception/Controllers/` (31):** `CommandExecutor.cs`, `CommandRegistry.cs`, `DanaArmSelector.cs`, `DanaAssShakeVisual.cs`, `DanaBikuBlink.cs`, `DanaController.cs`, `DanaExpressionRotator.cs`, `DanaWorkVibrate.cs`, `ExpressionResolver.cs`, `GameStateManager.cs`, `GuestController.cs`, `GuestRoutineController.cs`, `GuestStep3FaceOverlay.cs`, `LangManager.cs`, `MenuRegistry.cs`, `OngoingCommandRunner.cs`, `OrderMenuBuilder.cs`, `OutfitCoverRules.cs`, `OutfitTransitionRules.cs`, `OutfitTurnEffects.cs`, `PlayerActionSequencer.cs`, `PlayerController.cs`, `PoseOutfitMapper.cs`, `ReceptionDebugInitializer.cs`, `ReceptionInitializer.cs`, `SfxManager.cs`, `StrainResolver.cs`, `SuspicionCalc.cs`, `TouchMenuBuilder.cs`, `TouchRefuseCoverRules.cs`, `TurnManager.cs`

**`Reception/Data/` (15):** `CommandDefinition.cs`, `DanaPoseState.cs`, `ExpressionTokens.cs`, `GameState.cs`, `GuestGameState.cs`, `GuestSlotState.cs`, `LanguageData.cs`, `MenuDefinition.cs`, `OutfitHelper.cs`, `PoseGroup.cs`, `ReactionThreshold.cs`, `TouchEffectTable.cs`, `TouchPermissionTable.cs`, `TouchPoseInfo.cs`, `WeltsCalculator.cs`

**`Reception/UI/` (18):** `ChoiceButton.cs`, `ChoiceUI.cs`, `CommandBox.cs`, `CommandButton.cs`, `ExpFullPulse.cs`, `FirstVisitGuideUI.cs`, `GuestInfoRow.cs`, `GuestInfoTable.cs`, `HeartGauge.cs`, `HoverHintIcon.cs`, `LocalizedImage.cs`, `LocalizedText.cs`, `ObedienceLevelHint.cs`, `StatusHeartsUI.cs`, `SystemLog.cs`, `SystemLogEntry.cs`, `TopInfoUI.cs`, `TransparencyToggle.cs`

**`Reception/Utils/` (17):** `BlinkLoop.cs`, `DanaDebugUI.cs`, `DanaVoiceManager.cs`, `GameObjectUtils.cs`, `GuestDebugUI.cs`, `LangTester.cs`, `MultiToggle.cs`, `PingPongLoop.cs`, `PlayerDebugUI.cs`, `PoseGroupParser.cs`, `ReceptionBgmManager.cs`, `ReceptionSfxManager.cs`, `Sequence.cs`, `SequenceDemo.cs`, `SingleSlot.cs`, `SystemLogTester.cs`, `TurnManagerDebugUI.cs`

**`TMPro/` (3):** `TMP_DigitValidator.cs`, `TMP_PhoneNumberValidator.cs`, `TMP_TextEventHandler.cs`

**`TMPro/Examples/` (28):** `Benchmark01.cs`, `Benchmark01_UGUI.cs`, `Benchmark02.cs`, `Benchmark03.cs`, `Benchmark04.cs`, `CameraController.cs`, `ObjectSpin.cs`, `ShaderPropAnimator.cs`, `SimpleScript.cs`, `SkewTextExample.cs`, `TMP_ExampleScript_01.cs`, `TMP_FrameRateCounter.cs`, `TMP_TextEventCheck.cs`, `TMP_TextInfoDebugTool.cs`, `TMP_TextSelector_A.cs`, `TMP_TextSelector_B.cs`, `TMP_UiFrameRateCounter.cs`, `TMPro_InstructionOverlay.cs`, `TeleType.cs`, `TextConsoleSimulator.cs`, `TextMeshProFloatingText.cs`, `TextMeshSpawner.cs`, `VertexColorCycler.cs`, `VertexJitter.cs`, `VertexShakeA.cs`, `VertexShakeB.cs`, `VertexZoom.cs`, `WarpTextExample.cs`

**`WRMY/` (3):** `Achievements.cs`, `GameVersion.cs`, `VersionLabel.cs`

**`WRMY/Legal/` (5):** `BuyFullVersionMenu.cs`, `CreditsMenu.cs`, `LicenseButtonHover.cs`, `LicenseMenu.cs`, `TitleLanguageSelector.cs`

**`WRMY/Lobby/` (47):** `AnalPulse.cs`, `ArinChat.cs`, `BlockedSpot.cs`, `BlockedSpotLink.cs`, `BreathingMesh.cs`, `ChatStage.cs`, `ChatStageBox.cs`, `ChatTable.cs`, `ChoiceOverlay.cs`, `DanaLaundryDay.cs`, `DialogueSideLayout.cs`, `EEPRoomTooltip.cs`, `EroUnlocks.cs`, `FertilityCycle.cs`, `FertilityIcon.cs`, `FertilityPage.cs`, `FertilityPulse.cs`, `HStatus.cs`, `HStatusPage.cs`, `HintTooltip.cs`, `LaundryBasketTalk.cs`, `LobbyCuts.cs`, `LobbyEasterEggs.cs`, `LobbyPhaseDisplay.cs`, `LobbyToast.cs`, `LockedHint.cs`, `MapBreathing.cs`, `MapClickGuard.cs`, `MapHitArea.cs`, `MeasureBody.cs`, `MeasureDatabasePage.cs`, `MeasureDetailPage.cs`, `OpeningStageScript.cs`, `PCDebugUnlock.cs`, `ProfileArinLook.cs`, `PropHover.cs`, `SecretCodeWindow.cs`, `SensitivityPage.cs`, `ShopStateVisibility.cs`, `SpeakerFocus.cs`, `StandingFace.cs`, `StartButtonGlow.cs`, `TimeSlotCard.cs`, `UITextLabel.cs`, `XwitterFeed.cs`, `XwitterIconBadge.cs`, `XwitterPage.cs`

**`WRMY/Opening/` (3):** `OpeningCuts.cs`, `OpeningIntro.cs`, `PlayerNameEntry.cs`
