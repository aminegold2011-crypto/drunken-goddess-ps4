# tam13 ΓÇö Helper report: agent-11 (Assembly-CSharp top error clusters)

## Summary

Delivered ten clean full-file overrides reconstructed from the recovered `Assembly-CSharp.dll` IL on branch `agent-11/help-tam13`, under `taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/`.

| Override | Before (errors / markers) | After (errors / markers) |
| --- | ---: | ---: |
| `LockerMiniGame/ArinFaceScript.cs` | 26 / 30 | 0 / 0 |
| `MassageActionTable.cs` | 21 / 30 | 0 / 0 |
| `WRMY/Lobby/ArinChat.cs` | 22 / 25 | 0 / 0 |
| `LineFormat.cs` | 21 / 37 | 0 / 0 |
| `WRMY/Lobby/LaundryBasketTalk.cs` | 29 / 31 | 0 / 0 |
| `TMPro/Examples/Benchmark04.cs` | 6 / 12 | 0 / 0 |
| `TMPro/Examples/TMP_UiFrameRateCounter.cs` | 1 / 10 | 0 / 0 |
| `WRMY/Lobby/MapHitArea.cs` | 10 / 31 | 0 / 0 |
| `SoundManager.cs` | 2 / 18 | 0 / 0 |
| `Reception/Controllers/StrainResolver.cs` | 11 / 38 | 0 / 0 |

Full-tree Roslyn compile of the 388-source merged tree with these ten files swapped in:

- Baseline (`C:\taming\logs\merged.json`): 388 sources, 12245 errors, 118 files with errors, 270 zero-error files, 249 zero-error + 0 markers.
- After (`taming/tam13/helpers/agent-11/evidence/manifest.json`): 388 sources, 12096 errors, 108 files with errors, 280 zero-error files, 259 zero-error + 0 markers.
- Delta: -149 errors, -10 files with errors, +10 clean files. Regression diff against baseline for every other file: **0** error regressions and **0** marker regressions.

No files outside `taming/tam13/helpers/agent-11/` and this report were touched; none of tam12's four marker files were edited.

## Findings

- IL source: `C:\taming\il\Assembly-CSharp.dll`, SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (3,726,848 bytes). This matches the DLL copies reported by a12/a15/a18/a38 (the `2B28D3...` hash mentioned earlier in chat is stale).
- IL was dumped with ilspycmd 11.3.0.10298 (`-il -t <type>`), C# compared against the merged decompile; full-tree compile used Roslyn csc 9.0.321 through `C:\taming\tools\compile_real.py` with the calibrated refs (`refs2`, 167 references).
- The recovered IL is Cpp2IL-lifted and contains systematic artifacts: explicit `newobj NullReferenceException` null checks, `(byte)(int)ex != 0` returns, dropped field-store tokens, uninitialized locals, raw `List<T>._size/_items` access, and Cpp2IL placeholder notes. These were replaced with equivalent idiomatic C# without changing observable behavior.

### `LockerMiniGame/ArinFaceScript.cs`

Recovered methods: `.ctor`, `Events` (RVA 0x13105c), `Apply` (0x131138), `Num` (0x1315c4), `Load` (0x131654), `ParseLine` (0x131a1c), and `<>c__DisplayClass2_0::<Events>b__0` (0x20dfa0).

- Restored CSV face-table parser (`Load`/`ParseLine`: quoted-field escaping via doubled `""`, CR skipping, header `"Face"`/`"Column"` validation, empty-row skipping), expression selection (`Apply`: slash options `blush|contempt|contempt2|question`, `Close` mapped to 7), `Num` expression-count helper, and the `Events` closure.
- Kept the nested public closure type `_003C_003Ec__DisplayClass2_0` with public fields `faces`/`look` and internal `_003CEvents_003Eb__0`, plus public `Load`/`Apply` signatures, because `LockerMiniGame/ArinLobbyFlow.cs:1597` references those members.
- **HYPOTHESIS:** the lifted `Apply` IL drops the bool local writes for `blush` (IL_02ec) and `contempt` (IL_02d9/IL_02e7) even though those locals are later passed to `ArinController.SetExpression(int, int, int, bool isBlushing, bool isContempt)`; restored both as `true` from the parameter names and the preceding string comparisons.

### `MassageActionTable.cs`

Recovered methods: `EnsureLoaded` (RVA 0x6b0e0), `LoadSelfActions` (0x6b430), `ParseFloat` (0x6b694), `GetActions` (0x6b704), `Find` (0x6b8b8), `GetMaxLevel` (0x6baac), `GetPoses` (0x6bb38), `GetParts` (0x6bc84), `GetAllParts` (0x6bdfc), and `<>c__DisplayClass8_0::<Find>b__0` (0x1c88cc).

- Restored `Resources.Load<TextAsset>("MassageActions")` / `"SelfActions"` CSV loading through `LanguageManager.ParseCsv`, per `pose|part` running `number` counts, `maxCountByPart`, invariant `float.TryParse`, and the public lookup/enumeration APIs used by `ActionListPanel.cs` and `SelfActions.cs`.
- **HYPOTHESIS:** the lifted IL lost the `MassageActionInfo` field-store tokens in `EnsureLoaded` (IL_024d stfld masquerades as `String::_stringLength`; several values are popped) and in `LoadSelfActions` (IL_00e8..IL_01d5). Assignments follow the five stored values per row and the `MassageActionInfo` layout (`pose`, `part`, `key`, `level`, `number`; self actions: `pose="*"`, `part="self"`, `key=col0`, `level=0`, `number=Count+1`, `ejaculation/m/unlockM=col1..3`).
- **HYPOTHESIS:** lifted IL lowered `List<T>`/`Dictionary` enumeration to unresolved `GetEnumerator` calls; restored to `foreach` with identical predicates.

### `WRMY/Lobby/ArinChat.cs`

Recovered methods: `Next` (RVA 0x14db24), `Talk` (0x14ddec), `Main` (0x14de18), `AffectionEvents` (0x14dfa8), `LoadColumn` (0x14e054), `ApplyWentHome` (0x14e340), `.cctor` (0x14e428), `<>c__DisplayClass16_0::<AffectionEvents>b__0` (0x21fc30), `<>c__DisplayClass17_0::<LoadColumn>b__0` (0x21fe24).

- Restored chat selection (`Next`/`Talk`/`Main`), affection-column CSV loading (`AffectionEvents`/`LoadColumn`), affection clamping to 0..100 with `FertilityCycle.ScaleAffection` and `LobbyUIManager.OnBarChanged`, and `ApplyWentHome` state updates (`lastMassageResult="F"`, visit scheduling, etc.).
- **HYPOTHESIS:** in `Next` the lifted IL drops the `Pick` field-store initializers; restored from the sequenced string/kind constants: `"Arin/chat_enough"` + `Monologue`, `"Arin/chat_limit"` + `LimitChoice`, `"Chat/Arin/went_home"` + `WentHome`. The low-affection test is the native lowering `!(10f < affection) && 10f - affection != 0f`, restored as `affection < 10f` semantics for non-NaN input.
- **HYPOTHESIS:** lifted `.cctor` only stores constant 80 into `Vector2Int WentHomeVisitDays`; restored as `new Vector2Int(80, 80)` because `ApplyWentHome` loads `WentHomeVisitDays.y` and adds 1 for `Random.Range(x, y + 1)`. Callers only read this field (`ArinChat.cs` uses `.x`/`.y`).

### `LineFormat.cs`

Recovered methods: `Format` (RVA 0x61dbc), `Starts` (0x62424), `IsHangul` (0x624e8), `FinalConsonant` (0x625c8), `.cctor` (0x62718).

- Reconstructed the Korean particle formatter: substitutes `{0}` with the value (null ΓåÆ empty), then replaces a following particle from `Pairs` (`∞£╝δí£/δí£`, `∞¥┤δ₧æ/δ₧æ`, `∞¥ä/δÑ╝`, `∞¥┤/Ω░Ç`, `∞¥Ç/δèö`, `Ω│╝/∞ÖÇ`) with the form matching the final consonant; particles followed by another Hangul syllable are left untouched.
- `FinalConsonant` returns `(char - 'Ω░Ç') % 28` (0 = no batchim, 8 = πä╣) and `-1` for empty/non-Hangul endings; `∞£╝δí£/δí£` uses `δí£` when `fc == 0 || fc == 8`, other pairs use the without-final form when `fc == 0`.
- **HYPOTHESIS:** the lifted `FinalConsonant` has an unimplemented `imul r8d` note at the modulo calculation and a folded range test (`21504 + c > 11171`), and `Format` lost tuple/string operand loads and the trailing `StringBuilder.ToString()` call (lifted as an unresolved indirect jump). Restored the modulo-28 formula, the pair table (strings recovered from the raw merged `.cctor`), and `sb.ToString()`.

### `WRMY/Lobby/LaundryBasketTalk.cs`

Recovered methods: `Play` (RVA 0x1587a8), `Routine` (0x158944), `StandingCG` (0x1589a8), `NearestSpot` (0x158bb4), `.cctor` (0x158f08), `<>c__DisplayClass6_0::<Routine>b__0` (0x220938), `<Routine>d__6::MoveNext` (0x2209c4).

- Reconstructed `Play` (ignores null host, `s_walking`, missing or busy `DialogueManager`, starts `Routine` with the EventSystem selection), the `Routine` iterator (walk to `NearestSpot`/`WaitUntilArrived`, clear `s_walking`, then first-time `FirstDialogue` with `OpeningStageScript.Events` + `OnDialogueEnd` tutorial flag, or plain `Dialogue`), `StandingCG`, and `NearestSpot` over `lDPlayers` filtered by `SpotKeys = {"LD2"}`.
- **HYPOTHESIS:** `NearestSpot`'s lifted squared-distance math references uninitialized locals 31/32 for the y difference while x and z differences are present; restored as full 3D `dx*dx + dy*dy + dz*dz` (`(position - position2).sqrMagnitude` equivalent).
- **HYPOTHESIS:** `Routine` loads `arinSD` from unassigned local slot 3; kept as `null` (default value), consistent with the other non-Arin `OpeningStageScript.Events` callers (e.g. `WomenRoomGate.cs` passes `null`). The scene-validity check is lifted on the previous scene slot before the new `gameObject.scene` store; restored as `array[i].gameObject.scene.IsValid()`, matching the `GameObject::get_scene` + `Scene::IsValid` call pair.
- The lifted `Play` reads `EventSystem::m_CurrentSelected` directly; that field is non-public in the reference assembly, so the override uses the public `currentSelectedGameObject` property (same backing field) to compile with 0 errors.

### `TMPro/Examples/Benchmark04.cs`

Recovered methods: `Start` (RVA 0xbd324), `.ctor` (0xbd620).

- Reconstructed the TextMesh Pro public `Benchmark04` sample: `m_Transform = transform`, `lineHeight = 0`, `orthoSize = Camera.main.orthographicSize = Screen.height / 2f`, `ratio = Screen.width / Screen.height`, loop `i = MinPointSize..MaxPointSize += Steps`, only `SpawnType == 0` spawns, early return once `lineHeight > orthoSize * 2f`, creates `"Text - " + i + " Pts"`, places it at `m_Transform.position + (ratio * -orthoSize * 0.975f, orthoSize * 0.975f - lineHeight, 0)`, adds `TextMeshPro`, pivot `(0, 0.5)`, `NoWrap`, `extraPadding`, `isOrthographic`, `fontSize = i`, text `i + " pts - Lorem ipsum dolor sit..."`, white `Color32`, `lineHeight += i`.
- **HYPOTHESIS:** the lifted IL folded the width/height division, the 0.975f placement constants, the pivot `Vector2(0, 0.5f)` and the Color32 operands into uninitialized locals / placeholder loads; restored from the intact upstream `TMP Examples & Extras` package source (`Benchmark04.cs`, public TextMesh Pro sample) cross-checked against the surviving IL call sequence, and matching the current package's `textWrappingMode`/`TextWrappingModes.NoWrap` API.

### `TMPro/Examples/TMP_UiFrameRateCounter.cs`

Recovered methods: `Awake` (RVA 0xc3960), `Start` (0xc3ac8), `Update` (0xc3af4), `Set_FrameCounter_Position` (0xc3d04), `.ctor` (0xc3f34).

- Reconstructed the frame-counter UI component: `Awake` enabled guard, `Application.targetFrameRate = 1000`, `"Frame Counter"` object with `RectTransform` + `TextMeshProUGUI`, `Resources.Load` of `LiberationSans SDF` font/material, `NoWrap`, `fontSize = 36`, `isOverlay`, `Set_FrameCounter_Position(AnchorPosition)`; `Start` sets `m_LastInterval`/`m_Frames`; `Update` re-anchors on change, increments frames, and after `UpdateInterval` computes fps/ms, chooses the colour tag (`fps > 30f` yellow, `fps < 10f` red, else green), `SetText(tag + fpsLabel, fps, ms)`, resets interval/frames; `Set_FrameCounter_Position` switch for the four anchor enum cases with `TextAlignmentOptions` 257/1025/260/1028.
- **HYPOTHESIS:** the lifted IL lost the `30f`/`10f`/`0.00001f` float constants (folded to 0) and collapsed every `new Vector2(...)` in `Set_FrameCounter_Position` into one uninitialized local. Colour thresholds follow the game's own sibling `TMP_FrameRateCounter.cs` and the public TMP example (`fps > 30f` yellow, `fps < 10f` red, else green; note the current needle-mirror upstream `TMP_UiFrameRateCounter` has a dead `fps < 30 -> yellow` branch which contradicts the IL); pivot/anchors/anchoredPosition values (0,1 / 0,0 / 1,1 / 1,0; 0.01/0.99 vs 0.99/0.01; 0,1 / 0,0 / 1,1 / 1,0) restored from the upstream sample.

### `WRMY/Lobby/MapHitArea.cs`

Recovered methods: `OnPopulateMesh` (RVA 0x16181c), `IsRaycastLocationValid` (0x161834), `.ctor` (0x161b60).

- Reconstructed the polygon raycast filter (`[RequireComponent(typeof(CanvasRenderer))]`, `Graphic`, `ICanvasRaycastFilter`): `OnPopulateMesh` clears the `VertexHelper`; `IsRaycastLocationValid` returns true for null or fewer-than-3 `points`, converts `screenPoint` to local space via `RectTransformUtility.ScreenPointToLocalPointInRectangle`, then runs the edge-crossing parity loop (`(pi.y > p.y) != (pj.y > p.y)` and `p.x < (pj.x - pi.x) * (p.y - pi.y) / (pj.y - pi.y) + pi.x`, toggling `inside`), returning the parity.
- **HYPOTHESIS:** the lifter replaced the float point/localPoint operands with constant 0 and an uninitialized local (reading `Vector2[]` elements at offsets +0x20 x / +0x24 y); restored as the standard point-in-polygon ray cast matching those offsets, comparisons and toggles. The always-throwing lifted null check after the array assignment is dropped.

### `SoundManager.cs`

Recovered methods: `Start` (RVA 0xb9248), `Update` (0xb930c), `SetBgmVolume` (0xb9514), `SetSeVolume` (0xb9564), `SetVoiceVolume` (0xb9580), `PlayBGM(int)` (0xb959c), `PlayBGM(AudioClip)` (0xb9620), `StopBGM` (0xb9648), `PauseBGM` (0xb9660), `ResumeBGM` (0xb9678), `PlaySE(int)` (0xb9690), `OnConfirmButtonClick` (0xb9714), `PlayComputerBGM` (0xb97b4), `PlayLobbyBGM` (0xb9810), `.ctor` (0xb98e4).

- Reconstructed the audio manager: `Start` loads `PlayerPrefs` `"BGM"`/`"SE"`/`"Voice"` (default 0.5f) into `bgmVolume` and the three `AudioSource.volume`s; `Update` moves `duck` toward 0.5f at 3.3333333f/s while `Voice.isPlaying` else toward 1f at 1.25f/s via `Mathf.MoveTowards(duck, target, Time.unscaledDeltaTime * speed)` and sets `BGM.volume = duck * bgmVolume * bgmFade`; setters and `PlayBGM`/`PlaySE`/`Stop`/`Pause`/`Resume` wrappers; `OnConfirmButtonClick` persists the three values and `PlayerPrefs.Save()`; `PlayComputerBGM` plays `bgmClips[7]` when `Length > 7`; `PlayLobbyBGM` picks `(shopState == 2) ? 1 : 2` (same idiom as `MapManager.cs:910`) and plays if in range.
- **HYPOTHESIS:** each `Play*` method has an unresolved native call at `0x181B31120` just before `AudioSource.Play()`, restored as the `AudioSource.clip` setter with the bounds-checked clip. The lifted `Update` lost the `Mathf` move operands (comparisons against 0 with an uninitialized object local); restored as `Mathf.MoveTowards`. The lifted `PlayComputerBGM` lost the element load after the `Length > 7` guard, restored as `bgmClips[7]`. Always-true constant placeholder branches were omitted.

### `Reception/Controllers/StrainResolver.cs`

Recovered methods: `TryStrain` (RVA 0x11bd38), `GetSuccessProbability` (0x11c1f4).

- Reconstructed the strain roll: `GetSuccessProbability` computes `distance = threshold.strainTier - currentTier` and maps `distance < 0 -> 0.5f`, `distance == 0 -> 0.25f`, `distance == 1 -> 0.1f`, else `0.05f`; `TryStrain` rolls `Random.value`, succeeds when `chance > roll`, logs `"[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}"` through `string.Format` + `Debug.Log`, and calls `ReceptionSfxManager.Instance.MarkStrainSuccess()` when successful and the instance exists.
- **HYPOTHESIS:** the lifted `GetSuccessProbability`/`TryStrain` lost both predicate registers (reads the same uninitialized flag twice and renders the last test as `(distance - 1) == 1`) while keeping the subtraction and all four float constants; restored as the monotonic tier ladder above. The four boxed log arguments dropped by the lifter are restored as `distance, chance, roll, success` in the format's own order. `TryStrain` reads the 64-bit `refuseTier`/`strainTier` pair and shifts right by 32 to obtain `strainTier` (consistent with `ReactionThreshold` layout).

## Changes

Added under `taming/tam13/helpers/agent-11/`:

- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs` (sha256 `16f5ecae84c57571cb580fefd42ce38610a2dcaa2e7430ad83074ef63c5a9f3f`)
- `Assets/Scripts/Assembly-CSharp/MassageActionTable.cs` (sha256 `6a9685a203ffb82b637dce35b4f3181f3104277de5c2f4320d2f84b22c1a0797`)
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ArinChat.cs` (sha256 `8baeac183dd934913c24a63f7eeb3665625457a2162111ba168fdeb81265e2e1`)
- `Assets/Scripts/Assembly-CSharp/LineFormat.cs` (sha256 `ed4856cf835d9d1d1d7065821e804978c90e552e0da74f496470da15c31919b2`)
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/LaundryBasketTalk.cs` (sha256 `8918a265e030846e65301fa9448fb69b92e16082f09ddf14eb11c8cb54bac80c`)
- `Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs` (sha256 `96d9f490089182fb30d5e4f01d7326524c582d790417b4e86184afd196d29ce9`)
- `Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_UiFrameRateCounter.cs` (sha256 `854e4d32a612a64b1241b3def829a521be0a58e9ae8362f1eaff74b34857d856`)
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapHitArea.cs` (sha256 `02e9085363409ca0de667d48b2a1a29aad0d96bff700a39b67340fbe7cd1f2c9`)
- `Assets/Scripts/Assembly-CSharp/SoundManager.cs` (sha256 `1f50009ff39079f8928a91f8857dd51df9da97e0efbd8915d8deae76a7258c8d`)
- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/StrainResolver.cs` (sha256 `00b5ab430b365cb0e206391a7234af11941f999c812cb4fc0af30ff68222ef79`)
- `evidence/manifest.json` ΓÇö baseline/after totals, per-file counts and hashes, zero-regression list.
- `README.md` ΓÇö integration pointer for owner a59.

No original binaries, media, or game assets were committed. No other repo files were modified.

## Verification

1. Per-file static scan on the ten repo files: 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`; 0 `new NullReferenceException` artifacts.
2. Full-tree compile command:

```powershell
python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_batch `
  --log C:\taming\logs\batch_trial.log --json C:\taming\logs\batch_trial.json `
  --csc "C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll"
```

Observed output:

```text
{"rc": 1, "sources": 388, "refs": 167, "errors": 12096, "files_with_errors": 108, "files_zero_error": 280, "files_zero_error_zero_markers": 259}
LockerMiniGame/ArinFaceScript.cs errors 0 markers 0
MassageActionTable.cs errors 0 markers 0
WRMY/Lobby/ArinChat.cs errors 0 markers 0
LineFormat.cs errors 0 markers 0
WRMY/Lobby/LaundryBasketTalk.cs errors 0 markers 0
TMPro/Examples/Benchmark04.cs errors 0 markers 0
TMPro/Examples/TMP_UiFrameRateCounter.cs errors 0 markers 0
WRMY/Lobby/MapHitArea.cs errors 0 markers 0
SoundManager.cs errors 0 markers 0
Reception/Controllers/StrainResolver.cs errors 0 markers 0
regressions [] 0
```

3. Regression diff compared every baseline `per_file_errors` and `per_file_markers` entry against the new JSON: 0 increases in any other file.
4. Trial tree retained at `C:\taming\trial_batch`; raw logs at `C:\taming\logs\batch_trial.{json,log}`, baseline at `C:\taming\logs\merged.json`, IL dumps at `C:\taming\logs\{afs,arinchat,laundry,lineformat,mat,bench04,maphit,uifps,soundmgr,strain}.il.txt`.

## Handoff / Next steps

- Owner a59: integrate the ten files from `taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/` into the tam13 override tree / report; rerun the tam13 validation harness and inspect the `HYPOTHESIS` comments above (ArinFaceScript blush/contempt booleans, LineFormat modulo/particle table, LaundryBasketTalk y-distance/arinSD/scene check, ArinChat `WentHomeVisitDays` y value, Benchmark04/TMP_UiFrameRateCounter float constants and anchor vectors restored from the upstream TMP sample, MapHitArea point-in-polygon operands, SoundManager `MoveTowards`/clip index, StrainResolver probability ladder and log argument order).
- No blockers remain for these ten files. Unclaimed candidates still open for further helpers if wanted: `Reception/Controllers/GameStateManager.cs` (24 errors), `WRMY/Lobby/ChatTable.cs` (76 errors), `LockerMiniGame/TimerGauge.cs` (51 errors); `ChangingRoomManager.cs` was intentionally dropped as too large (6486 lines, 232 markers, ILSpy crash on `AddTrigger`).
- Integration validation already confirmed on the assistant's side that swapping these files into `C:\taming\trial_batch` introduces no regressions anywhere else in the 388-source tree.
