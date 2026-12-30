# tam02 - agent-21 helper report: Assembly-CSharp gameplay/UI/lobby/TMPro slice

## Summary

HELPER slice on branch `agent-21/help-tam02` against the **NEW** IL-recovery export baseline from run **52768422933** (`taming-scripts` artifact 18248389564, `taming-unity-export` artifact 18249570915; recovered `Assembly-CSharp.dll` sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`) and owner checkpoint 3 (`720b2fe`).

Delivered **12 full-file C# overrides** under `taming/overrides/Assets/Scripts/Assembly-CSharp/` plus `taming/overrides/MANIFEST.agent-21.json` and compact evidence in `taming/tam02/helpers/agent-21/compile_evidence.json`.

All 12 files now compile with **0 errors / 0 markers** in the shared Roslyn harness (per-file counts from `integ_a21_2.json` / `integ_a21_2.log`):

| File (under `Assets/Scripts/Assembly-CSharp/`) | cp3 errors / markers | error codes before | after | Override sha256 (first 16) |
|---|---:|---|---:|---|
| `Reception/Controllers/OutfitTurnEffects.cs` | 3 / 14 | CS0019 x3 | 0 / 0 | `60b50a90f6a808a0` |
| `Reception/Controllers/LangManager.cs` | 2 / 31 | CS0019 x2 | 0 / 0 | `c930175d9736677f` |
| `Reception/Data/ExpressionTokens.cs` | 11 / 11 | CS0030 x11 | 0 / 0 | `4c0d51fc9a38b9de` |
| `Reception/UI/HoverHintIcon.cs` | 5 / 8 | CS0030 x5 | 0 / 0 | `8b11d9c64345cf6f` |
| `LockerMiniGame/HintBubble.cs` | 4 / 10 | CS0019 x1, CS0030 x2, CS1510 x1 | 0 / 0 | `37a529ff66b817d5` |
| `OpeningManager.cs` | 5 / 20 | CS0030 x5 | 0 / 0 | `722b0d5a16629dfa` |
| `Reception/Controllers/GuestStep3FaceOverlay.cs` | 10 / 16 | CS0023 x4, CS0030 x2, CS0266 x4 | 0 / 0 | `29128e81034262df` |
| `WRMY/Lobby/LobbyPhaseDisplay.cs` | 8 / 12 | CS0019 x3, CS0030 x5 | 0 / 0 | `575c2b0b3db23a51` |
| `WRMY/Lobby/MapBreathing.cs` | 10 / 4 | CS0019 x1, CS0030 x1, CS0165 x3, CS0266 x3, CS1061 x2 | 0 / 0 | `2fecbdaab2b8d676` |
| `WRMY/Lobby/DialogueSideLayout.cs` | 13 / 12 | CS0019 x1, CS0023 x2, CS0030 x2, CS0266 x8 | 0 / 0 | `1b1c0fc2fa2c9546` |
| `TMPro/Examples/TeleType.cs` | 5 / 22 | CS0019 x4, CS0030 x1 | 0 / 0 | `a2e36bb86ec66484` |
| `TMPro/Examples/TextConsoleSimulator.cs` | 5 / 25 | CS0019 x3, CS0030 x2 | 0 / 0 | `62c432f44c85d37a` |

**Honesty caveat:** 11 files are `repaired_verified` (clean compile with real bodies rebuilt from IL and explicit inferences listed below). `Reception/Controllers/OutfitTurnEffects.cs` is marked `repaired_compile_clean_logic_unresolved`: its `Get(outfit, tier)` per-outfit switch jump table was lost by Cpp2IL and **was not recovered** (blocker documented below; the method returns `null` after a preserved range guard).

## Findings

### Method / evidence base

- Recovered IL was disassembled from the only local original binary, `C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll` (sha256 above), with `ilspycmd 11.3.0.10298` into `C:\taming\out\acs.il` and per-type `C:\taming\out\<Type>.il.txt`. No original native Windows/IL2CPP game executable is present in the local export.
- Baseline per-file error codes were parsed from the owner checkpoint-3 compile log `C:\taming\out\integ_cp3.log`; before counts/sha256 from `taming/tam02/evidence/compile_integrated_pass3.json` and `manifest.csv`.
- Working tree: `C:\taming\integ` (raw 388 `.cs` + repo overrides + repo `wip_partial` + these 12 repaired files). The 12 repo override files are byte-identical copies of the compiled `C:\taming\integ` files (hashes in manifest).

### Key reconstructions (confirmed from IL / scene data)

- **`ExpressionTokens`**: recovered IL assigns all six ctor parameters directly (raw emitted `default(T)` locals for mouth/blush/despise) and `HeadOnly(head)` returns `new ExpressionTokens(head, null, null, null, null, null)` (raw VT/native-pointer corruption).
- **`HoverHintIcon`**: serialized defaults confirmed from `ExportedProject/Assets/Scenes/Reception.unity` lines 71943-71946: `normalAlpha: 0.45`, `hoverAlpha: 1`, `attractColor: {r: 1, g: 0.85, b: 0.3, a: 1}`, `attractCycleSeconds: 1.2`. Update attract pulse: `cycle=Mathf.Max(0.1f, attractCycleSeconds)`, `t=(Mathf.Sin(Time.time*2f*Mathf.PI/cycle)+1f)*0.5f`, `Color.Lerp(baseColor, attractColor, t)`.
- **`LangManager`**: singleton guard destroys duplicate GameObject; `PlayerPrefs.GetInt("Language", (int)defaultLanguage)`; missing-language warning `"[LangManager] '{0}' No langauage data. Trying default setting."` (typo preserved from IL) then fallback to `defaultLanguage`; `RebuildCache()` and `OnLanguageChanged` invoke; `Get` returns `CurrentData.Get(key)` or `"[" + key + "]"`; `T` trims and falls back. Recovered IL has **no** `PlayerPrefs.SetInt` in `SetLanguage`.
- **`HintBubble`**: `SeenKey`/`LockerFound` conditions (`Done` uses `seenTutorials.Contains(seenKey)` or `lockerFoundDay >= 0`); Awake forces CanvasGroup hidden/non-blocking and registers `MarkSeen` on `target.onClick` for SeenKey; OnDestroy removes listener; MarkSeen adds seenKey and calls `DataManager.instance.AutoSave()`; Update target alpha only when `Player != null && !Done`, `requireActive` active (when set), and `dialogueBlocker` not activeInHierarchy; fade step based on `Time.unscaledDeltaTime`; mark swing on `Time.unscaledTime`.
- **`OpeningManager`**: Start ensures/adds `OpeningCuts`, builds cuts, either Invoke `OpeningDialogue` after 1s when `!playIntro` or ensures/adds `OpeningIntro` and plays it with `OpeningDialogue` callback. Dialogue line callback: `intro.OnDialogueLine`, `cuts.OnLine`, line 0 -> `soundManager.BGM.clip = soundManager.bgmClips[0]; Play()` if `BGM != null && !BGM.isPlaying` and any clips; line 4 -> `StartCoroutine(fadeInOut.FadeIn())`; line 23 -> `bgmClips[1]` + Play if length > 1. Dialogue end: activates `cut_4`, `SetAnimation(0, "animation", false)`, starts `PlayDoorOpenSE` when `doorOpenSE != null`, Invokes `LoadLobbyScene` after `lobbyLoadDelay`. `PlayDoorOpenSE` waits `doorOpenSEDelay` (if > 0), plays `doorOpenSE` on `SE ?? soundManager.SE`; `LoadLobbyScene` calls `fadeInOut.FadeOutAndLoadScene("Scenes/Lobby")`; `FadeInImage` loops `elapsedTime += Time.deltaTime` while `duration > elapsedTime` then alpha 1.
- **`GuestStep3FaceOverlay`**: Awake auto-finds `GameObject.Find("Guest_step3")` and forces sortingOrder 1101 on all SpriteRenderers of the 6 `AllFaces` children. Update finds first occupied guest with `route1Status == GuestRoute1Status.AtCounter`, tracks previous slot/exposure and 3s WTF window (`wtfUntil = Time.time + 3f` on new exposure), applies face priority: F gender -> `GuestFace_wtf_F`, `pendingReturnAfterMyDick` -> `GuestFace_Cum`, `isInBlowjob || isBlowjobInProgress` -> `GuestFace_Bj`, `actionState == GuestActionState.MyDick` -> `GuestFace_MyDick`, `isAfterOrgasm || vibeMeltdown` -> `GuestFace_wtf`, `isExposed` -> `wtfUntil > Time.time ? GuestFace_wtf : GuestFace_hot`, else `null`. SetFace toggles activeSelf, reapplies sortingOrder, logs `"[Step3Face] " + child.name + " ON"`. Scene `Reception.unity` `Guest_step3` (fileID 781) has the 6 matching child faces including `GuestFace_wtf_F`.
- **`MapBreathing`**: Awake caches `_rt = transform as RectTransform`, random phase, `GetComponentsInChildren<Graphic>(true)` excluding `exclude`, get-or-add `BreathingMesh` per remaining Graphic; Update computes `angle = 2*PI*(Time.time/period + _phase)`, `factor = Mathf.Sin(angle)*(amplitude*0.5f)+1f`, calls `Set(_rt, rect.yMin, factor)`; OnDisable resets `Set(_rt, 0f, 1f)`.
- **`DialogueSideLayout`**: static `Begin/End`, parts `ArinBox/NormalBox/NarrationBox/NameText` + `DialogueText`, disables `DialogueBlocker/Key_setsumei` guide (remembering prior state), shifts x by `boxShiftX` (default 170f), LateUpdate reapply, Restore resets positions and guide state.
- **`LobbyPhaseDisplay`**: PhaseKeys `lobby.phase.open/closing/after`, auto-wires dateText/visitText from `LobbyUIManager` and `line4` from `Line/4`, corner-based Left/Right relative to `phaseText.transform.parent.parent`, gap capture/follow math, visitGap=15f, phase font-size shrink-to-fit (min 10) against `_phaseBaseSize`, chapter scale-to-fit (`rect.width/preferredWidth`), `_shopState` clamp + `PlayerPrefs.GetInt("Language", 1)` cache invalidation, `LockerTexts.Get` and `DataManager.GetCurrentFont()`.
- **`TeleType` / `TextConsoleSimulator`**: Cpp2IL bad casts removed; logic matches recovered IL and canonical TMP sample (TeleType exact label01/label02 strings preserved from raw ctor; `TextWrappingModes.Normal`, `TextAlignmentOptions.Top`, 1s/1s/1s label swap, 0.05s cadence; TextConsoleSimulator `TMPro_EventManager.TEXT_CHANGED_EVENT` add/remove, `hasTextChanged`, Character count loop with `visibleCount > totalVisibleCharacters`, word reveal using `wordInfo[word-1].lastCharacterIndex + 1` and 0.1s cadence).

### Inferred items and residual risks (explicit)

- **UNRESOLVED (`OutfitTurnEffects.Get`)**: Cpp2IL lost the original per-outfit switch jump table (`Unmanaged memory load [v43 @ rdx_v1+481130+outfit*4]` + `Indirect jump v45`; raw file has placeholder `object value 6442450944L`). Implemented range guard `if (outfit > OutfitState.Off) return null;` plus `return null` matching the only reachable return in recovered IL. Callers treat `null` as neutral (arousal +0, orgasm multiplier 1f), but the real per-outfit `TurnEffect` rows (arousalPerTurn/orgasmMultiplier/suspicionMultiplier/exposureArousal/exposureObedience by outfit/tier) are **not recovered**. Blocked on matching native binary or original-format `Assembly-CSharp.dll`/`global-metadata.dat` (not in local export) or runtime capture in the original build.
- **`OutfitTurnEffects.GetPoseSuspicionMultiplier`**: Cpp2IL lost compare opcodes on locals 9/11/12; reconstructed sequential equality chain: B/B1/B2 -> 2f; A/A1 -> 1f; C/C1 with `Top1Bot2(0)`/`Top1Bot1(1)` -> 1f, `Top1Bot0(2)` -> 3f, `Top0Bot2(3)` -> 3f, `Top0Bot1(4)` -> 4f, `Top0Bot0(5)` -> 5f, `Off(6)` -> 10f; other combinations -> 1f. `TurnEffect..ctor` assigns `exposureArousal = exposureA; exposureObedience = exposureO` (raw IL loads uninitialized locals 4/5, treated as Cpp2IL argument-recovery bug).
- **Missing call targets reconstructed from context**: `@1803B1560` -> `Mathf.Sin` (HoverHintIcon.Update pulse, HintBubble.Update swing); `@181F44CD0` -> `Mathf.Abs` (HintBubble.Update fade snap); `@181B31120` -> `AudioSource.set_clip` (OpeningManager.OpeningDialogue line 0/23); `Quaternion.Euler(0, 0, z)` axis order in HintBubble.Update.
- **`HoverHintIcon.OnPointerEnter`**: `hovering = true` inferred; the only recovered bool store is `ldc.i4 257` to `attractDone`, and no explicit `hovering = true` store survives in IL, but `hovering` is read in Update/OnPointerExit and otherwise never set true. Setting it in OnPointerEnter is required for the state machine.
- **`MapBreathing.Update`**: `bottom = rect.yMin` passed to `BreathingMesh.Set(_rt, bottom, factor)` is inferred (raw local/argument lost; raw IL shows `_rt.rect`/`yMin`). Note `WRMY/Lobby/BreathingMesh.cs` itself remains a raw Cpp2IL-corrupted file outside this slice and was not modified.
- **`GuestStep3FaceOverlay.Update`**: `gender == GuestGender.F` -> `GuestFace_wtf_F` inferred; raw branch yielded `null`, IL retains the `GuestFace_wtf_F` literal in a dead branch, and `Reception.unity` `Guest_step3` has the `GuestFace_wtf_F` child.
- **`OpeningManager` iterators**: nested state-machine classes rewritten as clean iterators whose state transitions match recovered `MoveNext` IL.
- All 12 files were verified by Roslyn compile only; no Unity Editor/player runtime execution was performed in this helper slice.

## Changes

Added (all text, no game assets/binaries):

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/OutfitTurnEffects.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/LangManager.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Data/ExpressionTokens.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/HoverHintIcon.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/HintBubble.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/OpeningManager.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestStep3FaceOverlay.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/LobbyPhaseDisplay.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapBreathing.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/DialogueSideLayout.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TeleType.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TextConsoleSimulator.cs`
- `taming/overrides/MANIFEST.agent-21.json` (schema `tam02-slice-manifest-v1`, per-file hashes/sha/errors/methods/inferences/confidence/unresolved)
- `taming/tam02/helpers/agent-21/compile_evidence.json`
- `reports/helpers/tam02-agent-21.md` (this report)

No files owned by other helpers/owner were edited. No raw game assets, DLLs, `.exe`, media or binaries were committed.

## Verification

Commands executed and observed results:

1. Frozen baseline / integrated tree:
   - Owner checkpoint 3 compile (`C:\taming\out\integ_cp3.json` / `taming/tam02/evidence/compile_integrated_pass3.json`): `rc=1`, `sources=388`, `refs=239`, `errors=16424`, `files_with_errors=265`, `files_zero_error=123`, `files_zero_error_zero_markers=94`.
   - `python C:\taming\tools\build_integ.py` -> `raw_cs=388 integ_cs=388 manifest_rows=388 miss=0 sha_mismatch=0`; raw sha mismatch vs checkpoint manifest `0`.
2. Intermediate compile (`C:\taming\out\integ_a21_1.json`): `errors=16368`, `files_with_errors=259`, `files_zero_error=129`, `files_zero_error_zero_markers=101`.
3. Final compile (`C:\taming\out\integ_a21_2.json`, log `integ_a21_2.log`):
   - Command: `python taming\tam02\compile_real.py --src C:\taming\integ --log C:\taming\out\integ_a21_2.log --json C:\taming\out\integ_a21_2.json --out-dll C:\taming\out\integ_a21_2.dll --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll`
   - Result: `rc=1` (overall tree still has 253 files with errors outside slice), `sources=388`, `refs=239`, `errors=16343`, `files_with_errors=253`, `files_zero_error=135`, `files_zero_error_zero_markers=107`.
   - Slice delta vs cp3: **-81 errors** (all 81 baseline errors of these 12 files), **+12 zero-error files**, **+13 clean files**.
4. Per-file check with `python C:\taming\tools\errs.py C:\taming\out\integ_a21_2.json C:\taming\out\integ_a21_2.log`: all 12 slice files report `errors= 0 markers= 0` (no compiler diagnostics logged against any of the 12 paths).
5. Repo override hash check: all 12 repo override files are byte-identical to the versions in `C:\taming\integ` used for `integ_a21_2`, and their sha256 values match `MANIFEST.agent-21.json` / `compile_evidence.json` (verified after copy; `before_total_errors=81 after=0`).
6. IL evidence files present in `C:\taming\out\`: `OutfitTurnEffects.il.txt`, `LangManager.il.txt`, `ExpressionTokens.il.txt`, `HoverHintIcon.il.txt`, `HintBubble.il.txt`, `OpeningManager.il.txt`, `GuestStep3FaceOverlay.il.txt`, `LobbyPhaseDisplay.il.txt`, `MapBreathing.il.txt`, `DialogueSideLayout.il.txt`, `TeleType.il.txt`, `TextConsoleSimulator.il.txt`.

## Handoff / Next steps

- Owner agent-59: merge branch `agent-21/help-tam02` (or copy the 12 files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` plus `MANIFEST.agent-21.json` / report / evidence), then rerun `build_deliverables.py` and the integrated compile. **Important:** 8 of these files (`OpeningManager.cs`, `LockerMiniGame/HintBubble.cs`, `Reception/Controllers/LangManager.cs`, `Reception/UI/HoverHintIcon.cs`, `TMPro/Examples/TeleType.cs`, `TMPro/Examples/TextConsoleSimulator.cs`, `WRMY/Lobby/LobbyPhaseDisplay.cs`, `WRMY/Lobby/MapBreathing.cs`) have stale partial copies in checkpoint-3 `taming/tam02/wip_partial/`; these overrides supersede them and `build_deliverables.py` regenerates overrides/wip from a freshly integrated tree, so do not reuse the old `C:\taming\integ`/`integ_cp3` tree without re-applying these 12 files.
- Remaining unresolved logic in this slice: `Reception/Controllers/OutfitTurnEffects.cs` `Get(outfit, tier)` per-outfit switch table (lost jump table in Cpp2IL output). Next probe: obtain the matching native IL2CPP binary or original-format `Assembly-CSharp.dll`/global-metadata and decompile the switch table at the address in `OutfitTurnEffects.il.txt`, or capture runtime `TurnEffect` values per outfit/tier from the original game. Until then keep the file flagged `repaired_compile_clean_logic_unresolved`; do not present its `Get` as recovered effects data.
- Runtime validation (Unity 6000.0.85f1 scene playback/inferred targets: HoverHintIcon pulse, MapBreathing bottom, HintBubble swing/Euler axis, GuestStep3 F face, OpeningManager BGM clip binding) remains PENDING — compile evidence only; no hardware/Editor player run was possible in this slice.
