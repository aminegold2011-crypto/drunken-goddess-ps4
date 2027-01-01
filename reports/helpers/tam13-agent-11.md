# tam13 — Helper report: agent-11 (Assembly-CSharp top error clusters)

## Summary

Delivered five clean full-file overrides reconstructed from the recovered `Assembly-CSharp.dll` IL on branch `agent-11/help-tam13`, under `taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/`.

| Override | Before (errors / markers) | After (errors / markers) |
| --- | ---: | ---: |
| `LockerMiniGame/ArinFaceScript.cs` | 26 / 30 | 0 / 0 |
| `MassageActionTable.cs` | 21 / 30 | 0 / 0 |
| `WRMY/Lobby/ArinChat.cs` | 22 / 25 | 0 / 0 |
| `LineFormat.cs` | 21 / 37 | 0 / 0 |
| `WRMY/Lobby/LaundryBasketTalk.cs` | 29 / 31 | 0 / 0 |

Full-tree Roslyn compile of the 388-source merged tree with these five files swapped in:

- Baseline (`C:\taming\logs\merged.json`): 388 sources, 12245 errors, 118 files with errors, 270 zero-error files, 249 zero-error + 0 markers.
- After (`taming/tam13/helpers/agent-11/evidence/manifest.json`): 388 sources, 12126 errors, 113 files with errors, 275 zero-error files, 254 zero-error + 0 markers.
- Delta: -119 errors, -5 files with errors, +5 clean files. Regression diff against baseline for every other file: **0** error regressions and **0** marker regressions.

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

- Reconstructed the Korean particle formatter: substitutes `{0}` with the value (null → empty), then replaces a following particle from `Pairs` (`으로/로`, `이랑/랑`, `을/를`, `이/가`, `은/는`, `과/와`) with the form matching the final consonant; particles followed by another Hangul syllable are left untouched.
- `FinalConsonant` returns `(char - '가') % 28` (0 = no batchim, 8 = ㄹ) and `-1` for empty/non-Hangul endings; `으로/로` uses `로` when `fc == 0 || fc == 8`, other pairs use the without-final form when `fc == 0`.
- **HYPOTHESIS:** the lifted `FinalConsonant` has an unimplemented `imul r8d` note at the modulo calculation and a folded range test (`21504 + c > 11171`), and `Format` lost tuple/string operand loads and the trailing `StringBuilder.ToString()` call (lifted as an unresolved indirect jump). Restored the modulo-28 formula, the pair table (strings recovered from the raw merged `.cctor`), and `sb.ToString()`.

### `WRMY/Lobby/LaundryBasketTalk.cs`

Recovered methods: `Play` (RVA 0x1587a8), `Routine` (0x158944), `StandingCG` (0x1589a8), `NearestSpot` (0x158bb4), `.cctor` (0x158f08), `<>c__DisplayClass6_0::<Routine>b__0` (0x220938), `<Routine>d__6::MoveNext` (0x2209c4).

- Reconstructed `Play` (ignores null host, `s_walking`, missing or busy `DialogueManager`, starts `Routine` with the EventSystem selection), the `Routine` iterator (walk to `NearestSpot`/`WaitUntilArrived`, clear `s_walking`, then first-time `FirstDialogue` with `OpeningStageScript.Events` + `OnDialogueEnd` tutorial flag, or plain `Dialogue`), `StandingCG`, and `NearestSpot` over `lDPlayers` filtered by `SpotKeys = {"LD2"}`.
- **HYPOTHESIS:** `NearestSpot`'s lifted squared-distance math references uninitialized locals 31/32 for the y difference while x and z differences are present; restored as full 3D `dx*dx + dy*dy + dz*dz` (`(position - position2).sqrMagnitude` equivalent).
- **HYPOTHESIS:** `Routine` loads `arinSD` from unassigned local slot 3; kept as `null` (default value), consistent with the other non-Arin `OpeningStageScript.Events` callers (e.g. `WomenRoomGate.cs` passes `null`). The scene-validity check is lifted on the previous scene slot before the new `gameObject.scene` store; restored as `array[i].gameObject.scene.IsValid()`, matching the `GameObject::get_scene` + `Scene::IsValid` call pair.
- The lifted `Play` reads `EventSystem::m_CurrentSelected` directly; that field is non-public in the reference assembly, so the override uses the public `currentSelectedGameObject` property (same backing field) to compile with 0 errors.

## Changes

Added under `taming/tam13/helpers/agent-11/`:

- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs` (sha256 `16f5ecae84c57571cb580fefd42ce38610a2dcaa2e7430ad83074ef63c5a9f3f`)
- `Assets/Scripts/Assembly-CSharp/MassageActionTable.cs` (sha256 `6a9685a203ffb82b637dce35b4f3181f3104277de5c2f4320d2f84b22c1a0797`)
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ArinChat.cs` (sha256 `8baeac183dd934913c24a63f7eeb3665625457a2162111ba168fdeb81265e2e1`)
- `Assets/Scripts/Assembly-CSharp/LineFormat.cs` (sha256 `ed4856cf835d9d1d1d7065821e804978c90e552e0da74f496470da15c31919b2`)
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/LaundryBasketTalk.cs` (sha256 `8918a265e030846e65301fa9448fb69b92e16082f09ddf14eb11c8cb54bac80c`)
- `evidence/manifest.json` — baseline/after totals, per-file counts and hashes, zero-regression list.
- `README.md` — integration pointer for owner a59.

No original binaries, media, or game assets were committed. No other repo files were modified.

## Verification

1. Per-file static scan on the five repo files: 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`; 0 `new NullReferenceException` artifacts.
2. Full-tree compile command:

```powershell
python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_batch `
  --log C:\taming\logs\batch_trial.log --json C:\taming\logs\batch_trial.json `
  --csc "C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll"
```

Observed output:

```text
{"rc": 1, "sources": 388, "refs": 167, "errors": 12126, "files_with_errors": 113, "files_zero_error": 275, "files_zero_error_zero_markers": 254}
LockerMiniGame/ArinFaceScript.cs errors 0 markers 0
MassageActionTable.cs errors 0 markers 0
WRMY/Lobby/ArinChat.cs errors 0 markers 0
LineFormat.cs errors 0 markers 0
WRMY/Lobby/LaundryBasketTalk.cs errors 0 markers 0
regressions [] 0
```

3. Regression diff compared every baseline `per_file_errors` and `per_file_markers` entry against the new JSON: 0 increases in any other file.
4. Trial tree retained at `C:\taming\trial_batch`; raw logs at `C:\taming\logs\batch_trial.{json,log}`, baseline at `C:\taming\logs\merged.json`, IL dumps at `C:\taming\logs\{afs,arinchat,laundry,lineformat,mat}.il.txt`.

## Handoff / Next steps

- Owner a59: integrate the five files from `taming/tam13/helpers/agent-11/Assets/Scripts/Assembly-CSharp/` into the tam13 override tree / report; rerun the tam13 validation harness and inspect the `HYPOTHESIS` comments above (ArinFaceScript blush/contempt booleans, LineFormat modulo/particle table, LaundryBasketTalk y-distance/arinSD/scene check, ArinChat `WentHomeVisitDays` y value).
- No blockers remain for these five files. Unclaimed candidates still open for further helpers if wanted: `Reception/Controllers/GameStateManager.cs` (24 errors), `WRMY/Lobby/ChatTable.cs` (76 errors), `LockerMiniGame/TimerGauge.cs` (51 errors); `ChangingRoomManager.cs` was intentionally dropped as too large (6486 lines, 232 markers, ILSpy crash on `AddTrigger`).
- Integration validation already confirmed on the assistant's side that swapping these files into `C:\taming\trial_batch` introduces no regressions anywhere else in the 388-source tree.
