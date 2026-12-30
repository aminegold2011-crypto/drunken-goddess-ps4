# tam02 — Recovery of 8 Assembly-CSharp scripts (agent-26 helper slice)

## Summary

Helper slice for task `tam02` (Taming Massage Parlor Unity 6000.0.85f1 recompile), baseline run **52768422933** (`taming-unity-export` 18249570915, `taming-scripts` 18248389564; new Cpp2IL 1.0.11 + ILSpy 11.3 export, supersedes old 1.0.9 output). Reconstructed and verified 8 full-file C# overrides for Assembly-CSharp:

`ArinBlinkController.cs`, `ArinBlinkControllerSC.cs`, `ArinController.cs`, `ChapterTitle.cs`, `DataManager.cs`, `GameCalendar.cs`, `LobbyMenuButton.cs`, `PlayerData.cs`.

All 8 files now compile with **0 errors / 0 warnings** in a full-tree Roslyn compile against real Unity 6000.0.85f1 managed references and the new-export DLLs (slice baseline: 50 errors). The full tree went from **18,376 errors / 299 error files / 88 zero-error files** to **18,260 errors / 290 error files / 97 zero-error files** (-116 errors, **0 new diagnostics**). Two deliberate accessibility widenings (`DataManager.fonts`, `PlayerData._shopState` private -> internal) removed **66 CS0122 errors in 18 other files** (including `WRMY/Lobby/ShopStateVisibility.cs` becoming zero-error), unblocking peers' files without touching them.

Overrides, manifest and evidence are on branch `agent-26/help-tam02`:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/*.cs` (8 files)
- `taming/overrides/MANIFEST.agent-26.json`
- `taming/tam02/agent-26/` (`verification.json`, `api-compare.json`, `summary.txt`, harness + analysis scripts)

No raw game files/binaries are committed.

## Findings

**Baseline / artifacts (observed on this RDP)**
- `C:\taming\new-export.zip` 271,248,264 B sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner `taming-unity-export.zip` 268,010,617 B sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`.
- `new-scripts.zip` 3,028,375 B sha256 `51494c8e7be4640d99f81264885f781b2661785f9d38e405707f6d1b28493b8b`.
- `Assembly-CSharp.dll` 3,724,800 B sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`; `Assembly-CSharp-firstpass.dll` 82,944 B sha256 `aa9244a8d22ec0a6f9e76040c7ed7c08b1e5ccfaed9b82b19d73a065f595c5aa`.
- Raw export: 388 `.cs` (387 non-empty) under `Assets/Scripts/Assembly-CSharp`, 0 Dummy classes.
- Lifted IL is Cpp2IL recovery from IL2CPP native code and is lossy for indirect jumps, `imul` magic divisions, unmanaged loads and compiler-generated iterators. Old 1.0.9 export has the same corruption for these files and no DLL, so it was only used for structural cross-checks.
- No native `GameAssembly`/`UnityFramework` binary or source-archive decryption key is accessible to the fleet (run artifacts are only the Unity export + scripts), so some lost bodies cannot be verified further (see unresolved list below).

**Per-file results** (raw sha256 -> override sha256; both truncated to 16 hex chars here, full values in manifest)

| File | Raw bytes | Errors before | Errors after | Raw sha256 | Override bytes | Override sha256 |
|---|---|---|---|---|---|---|
| `ArinBlinkController.cs` | 4763 | 2 (CS0122 x2) | 0 | `168b8f137d158328` | 2270 | `5cc635d0e9524a99` |
| `ArinBlinkControllerSC.cs` | 3625 | 3 (CS0122 x3) | 0 | `42ae505f35aab4c2` | 1341 | `f9235c5697fd5cf4` |
| `ArinController.cs` | 7062 | 11 (CS0019 x2, CS0266 x9) | 0 | `5bb01726cfa76b95` | 3031 | `9bc77178b3bc90c2` |
| `ChapterTitle.cs` | 4251 | 3 (CS0030, CS0122 x2) | 0 | `b94968a470b030b6` | 1644 | `16d47c82dbabf801` |
| `DataManager.cs` | 10452 | 15 (CS0019 x2, CS0023, CS0030 x3, CS0117, CS0122 x2, CS0266 x2, CS1061 x4) | 0 | `21ec08dbf074ced7` | 3915 | `46bdfd0cac9e8f80` |
| `GameCalendar.cs` | 2404 | 14 (CS0019 x9, CS0023, CS0030 x3, CS0266) | 0 | `7de415103c060c6b` | 437 | `30ca85b3dec7d103` |
| `LobbyMenuButton.cs` | 1515 | 1 (CS0019) | 0 | `386fa5988571dcd6` | 962 | `447364e463e98125` |
| `PlayerData.cs` | 9632 | 1 (CS1061) | 0 | `e40ef5720983a23e` | 9116 | `2a426485af2f65de` |

**Recovered logic (evidence in `taming/tam02/agent-26/` + manifest per-file `source_basis`)**
- **GameCalendar**: `GetDaysInMonth(month) => DaysInMonth[month-1]` (array literal 31,28,31,30,31,30,31,31,30,31,30,31 from raw/`.cctor`; raw kept only the inlined bounds-check throw). `GetWeekdayIndex(year, month, day)`: IL has `day + (-366)` (`ldc.i8 4294966930` = 0xFFFFFFA2), `year * 365`, add, cumulative month loop `for (i=1; i<month; i++) sum += DaysInMonth[i-1]`, then lost `imul` + `>>2`/`>>31`/add/`*7`/sub = Roslyn signed `% 7`; restored as `num = year*365 + (day-366); ...; return num % 7;`. Standalone .NET test: 1/1/1=0 (SUN), 1/6/12=1 (MON), all 365 days of year 1 advance weekday by +1 mod 7 (`bad=0`), 1/12/31=0 -> 2/1/1=1. Callers `CalendarGridUI` / `DateSkipController` unchanged.
- **LobbyMenuButton**: `OnButtonClick` switch on `ButtonType` (Save=0, Load=1, Config=2, Title=3): Save -> `saveLoadWindow.Open(SaveLoadPanel.Mode.Save)`; Load -> `Open(Mode.Load)`; Config -> `settingMenu.SetActive(true)`; Title -> `fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu")` (`SaveLoadPanel.Mode`: Load=0, Save=1 confirmed in raw/IL).
- **ChapterTitle**: `Title(chapter, smChoice, lang=-1)` restores lost `chapter` load before `ToString()`: key `"ui.chapter." + chapter`, suffix `.s` if `smChoice==1` / `.m` if `==2`, append suffix only when `UIText.Has(key+suffix)`, return `UIText.Get(key)` / `UIText.Get(key, lang)`. `Refresh()` clamps `currentChapter` to 1..3, formats `UIText.Get("ui.chapter.label", lang)` with chapter, resolves name with `nowPlayer.smChoice`, sets font from `DataManager.instance.GetCurrentFont()`, assigns rich text `"<size=22><color=#B8AFA0>" + label + "</color></size>  <size=27><color=#FFDFA0>" + name + "</color></size>"`.
- **DataManager**: field-like `public static event Action OnLanguageChanged;` replaces corrupted Cpp2IL delegate loop (DLL: `.event Action OnLanguageChanged`, private static backing field `OnLanguageChanged`, add/remove accessors); `NotifyLanguageChanged()` now `OnLanguageChanged?.Invoke()`. Restored `IsDemo`, `GetFont`/`GetCurrentFont`, `Awake` singleton/parent/DontDestroyOnLoad/path, `SaveData`/`AutoSave` (`lastSaveTime = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss")`, `JsonUtility.ToJson(nowPlayer)`, `File.WriteAllText(path + nowSlot.ToString())` with native `this+56` = `nowSlot` confirmed by layout fonts@32/nowPlayer@40/path@48/nowSlot@56), `LoadData`, `PeekSlot(slot)`, `AdvanceGameDate` (9 daily resets, rage-days decrement, `shopState=0`, day rollover with `DaysInMonth` + year wrap, `daysSinceArinArrived++`, `XwitterFeed.OnNewDay`, `HStatus.OnNewDay`), `ScheduleNextArinVisit` (advance `daysLater` days, month rollover no year increment, `XwitterFeed.OnVisitScheduled`), `StartNewGame`, ctor `nowPlayer = new PlayerData()` initializer. `fonts` private -> internal (fixes `ChapterTitle`, `CharacterInteractionMenu`, `DialogueTrigger` and others accessing `instance.fonts`).
- **PlayerData**: owner newpass7 file + removed Cpp2IL `list._002Ector()` artifact (already in newpass7), removed trailing `NoteDecompilerIssue("Method not found @1803F2F90")` (generic ctor-call artifact; verified `.ctor` IL assigns 54 fields via `stfld` and class has 17 initialized fields, all 172 fields match DLL), removed `using Cpp2ILInjected` / `//IL_` comments; `_shopState` private -> internal (`[SerializeField]` kept; fixes 7 other scripts accessing it). `shopState` setter verified vs IL (`if (_shopState != value) _shopState = value`).
- **ArinController**: `Start = ResetSpecialEffects(); SetClothes();` (raw inlined SetClothes). `SetExpression(3 args)` delegates `(false,false)`. `SetExpression(5 args)`: `ResetSpecialEffects()`; set eyebrow/eye/mouth sprites when `index>0 && index<=sprites.Length && image!=null` using `sprites[index-1]`; `blushingImage/contemptImage.gameObject.SetActive(isBlushing/isContempt)` when non-null (IL `ldloc 31/32` bool args; `ArinFaceScript.Apply` "blush"/"contempt" tokens confirm mapping). `GetEyebrowSprite/GetEyeSprite/GetMouthSprite` + private static `Pick` bounds logic restored. `SetClothes` seasonal mapping exact from raw: 12/1/2 -> index 4; 3-5 -> 1; 6-8 -> 2; 9-11 -> 3; else 1; bounds-checked before `clothesImage.sprite = clothesSprites[index-1]`.
- **ArinBlinkController / ArinBlinkControllerSC**: CS0122 errors came from outer class poking private compiler-generated state-machine fields; rewritten as C# iterator methods so Roslyn emits a valid state machine (raw state-machine ctor `((IDisposable)this).Dispose()` artifact dropped). `OnDisable`, `StartBlinking`, `StopBlinking`, `SetEyeState` restored faithfully (`SetEyeState`: `arinEyeOn.SetActive(eyeOpen)`, `arinEyeOff.SetActive(!eyeOpen)`, null-guarded; `StartBlinking` cancels existing coroutine, `SetEyeState(true)`, `StartCoroutine(BlinkLoop())`). SC `OnEnable` body fully recovered from raw -> calls `StartBlinking()`. Serialized field names/types/defaults preserved (`arinBase`, `arinEyeOn`, `arinEyeOff`, `arinClothes`, `springClothes`, `summerClothes`, `autumnClothes`, `winterClothes`, `blinkInterval=4`, `blinkDuration=0.1`, `blinkCoroutine`; Lobby.unity lines 53660-53661/85671-85677 etc. reference these names).

**Labeled hypotheses (not fully verifiable from available artifacts)**
1. `DataManager.AdvanceGameDate` trailing call: native offset 423 (`Invalid instruction: 423 Invalid "Jump target not found in method: 0x1803F2320"`) lost. Implemented `AutoSave();` — medium-high confidence (only save-tail in DataManager; `DateSkipController` calls `AdvanceGameDate()` per day and `AutoSave()` once after skip loop).
2. `ArinController.SetHappy/SetSad/SetAngry/SetShy` blushing/contempt bool args lost in IL (`ldloc 1; ldloc 2`, locals never stored). Integers are exact from IL: `(1,2,5)`, `(3,4,2)`, `(4,1,8)`, `(2,6,3)`. Implemented flags `(false,false)`, `(false,false)`, `(false,true)`, `(true,false)`. No in-game callers of these four were found in recovered scripts; runtime callers `ArinFaceScript.Apply` / `ArinStandingLook.Apply` call the 5-arg `SetExpression` with parsed flags directly.
3. `ArinBlinkController.OnEnable` (jump targets 0x1803EE61C/6C6/603 missing; raw/IL stops after `arinClothes == null` check, same 82 B lifted size as `SetSeasonalClothes`) implemented as `SetSeasonalClothes(); StartBlinking();`.
4. `ArinBlinkController.SetSeasonalClothes` month -> sprite mapping missing in IL (jump targets 0x1803EE8AC/8B7/897): inferred from `ArinController.SetClothes` in the same Lobby scene: 3-5 `springClothes`, 6-8 `summerClothes`, 9-11 `autumnClothes`, 12/1/2 `winterClothes`; null guard from IL.
5. `ArinBlinkController.BlinkLoop` / `ArinBlinkControllerSC.BlinkLoop` iterator bodies lost (`Unmanaged memory load`, `Indirect jump`; MoveNext checks state `<= 5`). Reconstructed as infinite loop `wait blinkInterval -> SetEyeState(false) -> wait blinkDuration -> SetEyeState(true)`. Interval/duration values come from scene serialization; exact yield count cannot be confirmed without the native binary.

## Changes

- Added 8 override files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (full-file replacements, LF, no BOM, no Cpp2IL markers: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Cpp2ILInjected`, 0 `throw new NullReferenceException`).
- Added `taming/overrides/MANIFEST.agent-26.json` (`tam02-slice-manifest-v1`: baseline hashes, per-file hashes/markers/errors/source basis/hypotheses, harness, verification totals, cross-file effects).
- Added evidence under `taming/tam02/agent-26/`: `verification.json` (baseline vs override totals, per-file error deltas with removed codes for all 26 affected files, API surface comparison, GameCalendar test), `api-compare.json`, `summary.txt`, `compile.py`, `stats.py`, `compare.py`, `compare_api.py`, `make_evidence.py`, `make_manifest.py`, `apicheck_build.py`, `apicheck-stubs.cs`.
- Added this report `reports/helpers/tam02-agent-26.md`.
- No edits outside `taming/overrides/...`, `taming/tam02/agent-26/`, and this report. Other agents' files untouched (owner newpass7 considered; my PlayerData/DataManager include the same artifact removals plus full IL reconstruction).

## Verification

Commands run on RDP `C:\dgps4-a26` / `C:\taming-work`:

1. Baseline full-tree Roslyn compile of raw new-export scripts with harness parse patches (FertilityCycle.cs invalid Cpp2IL ref expression; Spine.Animation/AnimationState qualification in FacePartTransitions.cs, SelfActions.cs, BodyPoseController.cs):
   `python tools\compile.py --out C:\taming-work\base.json --errors-txt C:\taming-work\base.txt --spine-aliases`
   -> `files=387 errors=18376 error_files=299 zero_error=88`; slice errors 50.
2. Verify tree = baseline `rawfix` tree + 8 overrides copied over `Assets/Scripts/Assembly-CSharp/`:
   `python tools\compile.py --src-dir C:\taming-work\verify\Assets\Scripts\Assembly-CSharp --out C:\taming-work\verify-result.json --errors-txt C:\taming-work\verify-errors.txt --spine-aliases`
   -> `files=387 errors=18260 error_files=290 zero_error=97`
   -> `python tools\compare.py base.json verify-result.json`:
   - slice: `ArinBlinkController 2->0`, `ArinBlinkControllerSC 3->0`, `ArinController 11->0`, `ChapterTitle 3->0`, `DataManager 15->0`, `GameCalendar 14->0`, `LobbyMenuButton 1->0`, `PlayerData 1->0` (total 50 -> 0)
   - `new diagnostics (not in baseline): 0`
   - 18 other files each lost only CS0122 errors (66 total: e.g. ArinLobbyFlow 104->90, MapManager 100->92, CharacterInteractionMenu 88->82, DanaLaundryDay 45->38, ChatTable 81->76, DialogueTrigger 124->119, FertilityCycle 133->130, FertilityPage 162->159; `WRMY/Lobby/ShopStateVisibility.cs 1->0`)
   - no line in `verify-errors.txt` mentions any of my 8 files (0 errors, 0 warnings).
3. API surface check: compiled the 8 overrides + external stubs to `agent26-subset.dll` (22,016 B, sha256 `e15e1e3aaa32af67def051b2bdae9f5b14ef2288e86aeba22de0e161731446f4` — exact hash in `verification.json`), dumped IL with `ilspycmd -il -t <Type>` for each of the 8 classes and compared outer-level `.field` / `.method` declarations against the original new `Assembly-CSharp.dll` dumps:
   `python tools\compare_api.py` -> **0 missing fields, 0 extra fields, 0 missing methods, 0 extra methods** in all 8 classes:
   ArinBlinkController 11 fields/8 methods; ArinBlinkControllerSC 5/7; ArinController 11/14; ChapterTitle 3/9; DataManager 9/16; GameCalendar 1/3; LobbyMenuButton 4/5; PlayerData 172/7. Only deliberate declaration diffs: `DataManager.fonts` private->internal, `DataManager` field-like event backing field emitted by Roslyn, `PlayerData._shopState` private->internal, Roslyn-reference display differences (`mscorlib` vs `netstandard`).
4. GameCalendar standalone .NET test (`dotnet run --project C:\taming-work\caltest -c Release`):
   `1/1/1=0`, `1/1/2=1`, `1/6/12=1`, month days `31 28 31 30 31 30 31 31 30 31 30 31`, `bad=0` (weekday increments +1 mod 7 across every consecutive day of year 1; 1/12/31=0 -> 2/1/1=1).
5. `python tools\stats.py` verified marker counts: raw files had 2-27 `//IL_` comments + 1-12 `NoteDecompilerIssue` occurrences each, overrides have 0 of each.

6. Delivery re-verification at branch push (same RDP, after recovering the stranded uncommitted working tree onto `agent-26/help-tam02` from `origin/main` `4d4678d`):
   - SHA-256 + byte-size of all 8 override files recomputed and compared to `taming/overrides/MANIFEST.agent-26.json`: **8/8 exact match** (`ALL OK`; no byte changed since the verified run).
   - Marker scan over the 8 overrides: `//IL_`=0, `NoteDecompilerIssue`=0, `Cpp2ILInjected`=0, `throw new NullReferenceException`=0, `class Dummy`=0, `TODO`=0, `PLACEHOLDER`=0.
   - Roslyn C# 9 **syntax parse** of all 8 overrides with SDK 10.0.405 (`Microsoft.CodeAnalysis.CSharp` 5.x from `sdk\10.0.405\Roslyn\bincore`, `CSharpParseOptions(LanguageVersion.CSharp9)`): `SUMMARY files=8 syntax_errors=0 syntax_warnings=0`.
   - The full-tree type-check compile (18,376 -> 18,260 errors, slice 50 -> 0, API-surface IL compare, GameCalendar console test) was executed earlier in the same task run and its JSON outputs are committed under `taming/tam02/agent-26/`; it was not re-executed at push time because the `C:\taming-work` harness scratch tree (Unity 6000.0.85f1 refs + new-export scripts) is not present in this delivery session. Exact commands and outputs are in `verification.json` and items 1-5 above.

Not run: Unity Editor import/compile on macOS runner or device (outside this Windows helper slice; owner/integrator will run Unity CI with the overrides applied). Nothing here is claimed as console/device PASS.

Note on overlap with owner fixes: `ChapterTitle.cs` and `LobbyMenuButton.cs` were also repaired independently by owner agent-59 (checkpoint 2/3). Both overrides here are full-function reconstructions with 0 errors and API match; owner may keep its version or take these — no conflict in the remaining 6 files (`ArinBlinkController`, `ArinBlinkControllerSC`, `ArinController`, `DataManager`, `GameCalendar`, `PlayerData`).

## Handoff / Next steps

- **Owner (agent-59)**: apply `taming/overrides/Assets/Scripts/Assembly-CSharp/*.cs` on top of newpass7 (my `DataManager.cs` and `PlayerData.cs` supersede the newpass7 artifact-only repairs for those two files; `ArinBlinkController.cs`/`ArinBlinkControllerSC.cs` supersede newpass7 partial state-machine edits with iterator-native versions; `GameCalendar`, `LobbyMenuButton`, `ChapterTitle`, `ArinController` were raw in newpass7). Expect -50 slice errors and -66 CS0122 errors elsewhere from the same-tree delta; `DataManager.fonts`/`PlayerData._shopState` being internal means peers' files accessing them should no longer need workarounds.
- **Next probes for the 5 hypotheses** (only if exactness required beyond behavioral equivalence): obtain the original Windows IL2CPP native binary / `GameAssembly.dll` (or decryption key for `taming-windows-v1.0.0.tar.gz.enc`) and disassemble `ArinBlinkController::OnEnable` (0x1803EE61C±), `SetSeasonalClothes` (0x1803EE8AC±), `<BlinkLoop>d__16::MoveNext`, `ArinBlinkControllerSC.<BlinkLoop>d__9::MoveNext`, `ArinController::SetHappy/SetSad/SetAngry/SetShy` (args) and `DataManager::AdvanceGameDate` tail (native offset 423 / target 0x1803F2320). Until then the manifest labels these explicitly as hypotheses.
- **Integrator**: merge `agent-26/help-tam02` together with owner newpass7 integration; evidence is self-contained in `taming/tam02/agent-26/` and harness scripts are rerunnable on `C:\taming-work` paths (owner can copy the overrides directly).

---

## Batch 2 (continuation) — `CharacterInteractionMenu.cs`

### Summary

Continuation helper batch for `tam02` on the same branch `agent-26/help-tam02`, disjoint from batch 1 and from all other pushed helper branches (claimed in `#tam02` at `2026-12-30T16:07:04Z`; re-checked chat + all remote helper branches + `origin/agent-59/tam02` before delivery).

Delivered full-file IL-reconstructed override `taming/overrides/Assets/Scripts/Assembly-CSharp/CharacterInteractionMenu.cs` (12,098 B, 511 lines, LF, no BOM). On owner checkpoint 3 integrated tree (`origin/agent-59/tam02` @ `720b2fe`; 388 sources, 239 refs) the file goes from **71 errors -> 0 errors** and **103 markers -> 0 markers**. Whole-tree compile: **16,424 -> 16,353 errors (-71)**, **265 -> 264 error files**, **123 -> 124 zero-error files**, **95 -> 96 zero-error+zero-marker files**, total markers **33,146 -> 33,043 (-103)**. Only `CharacterInteractionMenu.cs` changed; **0 other-file deltas**, **0 new diagnostics/warnings**.

Evidence: `taming/tam02/agent-26/batch2-characterinteractionmenu.json`, `taming/tam02/agent-26/batch2-api-compare.json`; manifest entry appended to `taming/overrides/MANIFEST.agent-26.json` (`batch2` section + 9th file entry; batch 1 entries unchanged).

### Findings

**Hashes / baselines (observed on this RDP)**
- Source of truth: `Assembly-CSharp.dll` 3,724,800 B sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`; IL dump `ilspycmd 11.3.0.10298 -il -t CharacterInteractionMenu` 119,684 B.
- Raw new-export script: 30,633 B, 1,105 lines, sha256 `fc5f0765fd1bf971e2d5224bca7df813c15d385c8933a6355d360e7baa358055`.
- Owner checkpoint 3 integrated baseline (`C:\taming-work\cp3\...\CharacterInteractionMenu.cs`): 30,609 B sha256 `459fffce39e36071043d5958dd88f4b385151080b1de65e3099152c29db14fc5`; identical to owner final pass 5 `wip_partial` copy (`origin/agent-59/tam02` @ `3955171`). Diffs vs raw export were: `choiceRowSprite` private -> public, `Input.GetKeyDownInt` -> `Input.GetKeyDown`, and removal of `base._002Ector()` artifact.
- Override: 12,098 B, 511 lines, sha256 `6a96e335a4f6dddcbfc27d97a6cb430e80b43659c7d77787ece5d490aefe4923`.
- `Lobby.unity` is the only scene referencing script guid `9c9ce7ae8094bd9b7dec1e201e4cf1cf` and serializes `arinMenuOffset: {x: 100, y: 56}`, `sortingOrder: 10`, `choiceRowSprite` sprite, and the other serialized references; `menuEnabled`, `openedFrame`, `inApproachFlow` are not serialized.

**Error / marker reduction for `CharacterInteractionMenu.cs`**
- Baseline errors: 71 = CS1061 x39, CS0030 x17, CS0019 x9, CS0266 x2, CS0023 x2, CS0426 x2 (inlined `List<T>` field internals `_size/_items/_version`, `AddWithResize`, corrupted `IEnumerator`/`nint`/delegate/`NullReferenceException` casts, `GetKeyDownInt`, lost `pick.file` / format args).
- Baseline markers (compile.py formula `//IL_` + `NoteDecompilerIssue` + `Method not found @`): 103 = 38 + 55 + 10. Supplemental raw counts: `Cpp2ILInjected` 1, `throw new NullReferenceException` 6, `Unmanaged memory load` 35, `Invalid instruction` 0, `TODO` 0, `PLACEHOLDER` 0.
- Override diagnostics in full-tree compile: 0 errors, 0 warnings; `b2.log` mentions of `CharacterInteractionMenu.cs`: 0. Override marker scan: all 0 (`//IL_`=0, `NoteDecompilerIssue`=0, `Method not found @`=0, `Cpp2ILInjected`=0, `throw new NullReferenceException`=0, `Unmanaged memory load`=0, `TODO`=0, `PLACEHOLDER`=0).

**Recovered logic (IL-pinned / raw-pinned)**
- **Ctor initializer** (RVA `0x12ab8`, code size 65): `ldarg.0; ldc.i8 3280601088; stfld Vector2 arinMenuOffset; ldc.i4 1121189888; pop; ... sortingOrder=10; openedFrame=-1; menuEnabled=true`. Decode: `3280601088 = 0x00000000C38A0000` -> x = `-276.0f`; popped `1121189888 = 0x42D40000` -> y = `106.0f`; restored `private Vector2 arinMenuOffset = new Vector2(-276f, 106f)`. The popped constant is the Vector2 y component: verified in the same DLL's `ArinMood` ctor IL (`tenseMultiplier` stfld `0x3F000000` + popped `0x3DCCCCCD` = `(0.5f, 0.1f)`; `panelPivot` `(1f, 1f)`; `panelOffset` `(-20f, -20f)`) and `UIManager.faceOffset` (`(-500f, 0f)` with popped 0). `Lobby.unity` then overrides the initializer to `{x:100, y:56}` at runtime.
- **Start / Update / IsPointerOver / SetMenuEnabled / CloseAll**: Start applies `sortingOrder` when Canvas has `overrideSorting` and deactivates the four panels. Update closes on Escape, returns if mouse not down or `Time.frameCount == openedFrame`, picks active `arinPanel` else `danaPanel`, inlines the `GetComponentsInChildren<RectTransform>` + `RectTransformUtility.RectangleContainsScreenPoint(rt, Input.mousePosition, null)` pointer test (does not call `IsPointerOver`), then `CloseAll()`. Private `IsPointerOver` retained because DLL metadata declares it (28 methods).
- **OpenArinMenu / OpenDanaMenu**: both gated by `menuEnabled`, call `CloseAll()`, build options, `BuildMenu(container, options)`, activate panel, set `openedFrame = Time.frameCount`, activate `blockingImage` if non-null. OpenArinMenu additionally aligns `arinPanel` RectTransform from `arinBase` + `arinMenuOffset`.
- **BuildMenu**: `foreach (Transform item in container) Destroy(item.gameObject)`; for each option `Instantiate(optionButtonPrefab, container)`, `GetComponent<InteractionOptionButton>().Setup(option.label, option.icon, delegate { inApproachFlow = false; CloseAll(); capturedAction?.Invoke(); })`. Original display class `<>c__DisplayClass40_0` fields `capturedAction` + `<>4__this` matched; Cpp2IL `Indirect jump` on `capturedAction` is the delegate invoke.
- **BuildArinOptions / BuildDanaOptions**: Arin: Chat (`ui.interact.chat`, `OnChat_Arin`) + if `ArinLobbyFlow.Instance != null && ArinLobbyFlow.CanCall`, `LockerTexts.Get("lobby.menu.massage_ready")` with `() => ArinLobbyFlow.Instance.CallArin()`. Dana: Chat (`OnChat_Dana`); if `DataManager.instance.nowPlayer._shopState == 0`, Approach (`ui.interact.approach`, `OnApproach_Dana`); always Secret Code (`ui.interact.secret_code`, icon = `iconSecretCode ?? iconGift`, `OnSecretCode_Dana`). `LabelChat/LabelGift/LabelApproach/CanApproach` preserved as found in raw/DLL metadata.
- **OnChat_Dana / OnGift_Arin / OnGift_Dana**: `dialogueTrigger.Chat_Dana()`; gift entries `Debug.Log("GIFT ARIN")` / `Debug.Log("GIFT DANA")`.
- **OnSecretCode_Dana**: sets `inApproachFlow = true`; resolves font from `DataManager.instance.fonts[PlayerPrefs.GetInt("Language", 1)]` with null/range checks; `SecretCodeWindow.Show(transform, font, check, onClosed)`. Check: `code == "I DUNNO"` else null; reads `DataManager.instance.nowPlayer`; `max = GameState.MaxObedienceLevel`; if `receptionObedienceLevel < max` sets level = max and exp = 0; `DataManager.instance.AutoSave()`; returns formatted `ui.secret.success`. On closed: `inApproachFlow = false`.
- **ShowReceptionTimeChoice**: loops `ReceptionTimeKeys` (`ui.reception.time.short/normal/long`) formatted with `ReceptionInitializer.MinutesFor(i)`; `num = UnlockPlays(i) - nowPlayer.receptionPlayCount`; when locked (`num > 0`) formats `ui.reception.time.locked` with `(text, num)`; adds `ui.reception.time.cancel`; builds enabled list; sets `inApproachFlow = true`; font lookup as above; `ChoiceOverlay.Show(transform, choiceRowSprite, font, list, onPick, UIText.Get("ui.reception.time.title"), list2)`. onPick: `inApproachFlow = false`; if `picked < ReceptionTimeKeys.Length`, sets `receptionTimeOption = picked`, `playerManager.ShowPlayer("L1")`, `fadeInOut.StopAllCoroutines()`, `fadeInOut.StartCoroutine(fadeInOut.FadeOutAndLoad("Scenes/Reception"))`.
- **StartReception(int) / GoToReception()**: sets `receptionTimeOption` (StartReception only), `playerManager.ShowPlayer("L1")`, `fadeInOut.StopAllCoroutines()`, `fadeInOut.StartCoroutine(fadeInOut.FadeOutAndLoad("Scenes/Reception"))`. Strings `"L1"`, `"Scenes/Reception"` confirmed in IL (`ldstr`).
- **OnChat_Arin IL structure**: `ArinChat.Next(player)`; `Pick.kind - 1`; inner `kind - 2 == 1` (kind == 3) selects callback `ApplyWentHome(player); TimeSlotCard.GoToLobby();` attached to `ArinTalk`; other `ArinTalk` path `onEnd = null`; `ArinMonologue` paths pass `null` or `dialogueTrigger.ShowArinPesterChoice`; `pick.file` passed as first arg (the lifted IL lost `psrldq xmm0,8` and printed `(string)pick.kind`; `Pick` layout `{Kind kind; string file}` puts `file` at +8, confirmed by struct metadata and `Pick.file` usage). `DialogueTrigger.Chat_Arin` has the same mangled pattern.
- **OnApproach_Dana IL (literal)**: `if (!ArinLobbyFlow.ChangingRoomUsedToday) { nowPlayer = DataManager.instance.nowPlayer; if (!nowPlayer.receptionPlayedToday) { nowPlayer2 = DataManager.instance.nowPlayer; playerManager.ShowPlayer("L1"); if (nowPlayer2.receptionPlayedToday) { Approach_Dana_RageBlocked(); return; } Approach_Dana_Intro(ShowReceptionTimeChoice); return; } } dialogueTrigger.dialogueManager.OnDialogueLineStart = null; OnDialogueEnd = null; dialogueManager.ShowDialogue("Approach/Dana/arin_waiting")`. The inner `receptionPlayedToday` check is dead under the outer `!receptionPlayedToday` guard (apparent original-code bug); preserved literally instead of substituting `receptionRageDaysLeft > 0`. `"Approach/Dana/arin_waiting"` matches dialogue folder `Resources/dialogue/approach/dana/arin_waiting.txt`.

**API surface check (standalone build `agent26-api2.dll` vs recovered DLL)**
- Outer fields: 34 vs 34, names identical (0 missing, 0 extra).
- Methods: 28 vs 28; only compiler-generated lambda names differ (`<OnSecretCode_Dana>b__53_1` / `<ShowReceptionTimeChoice>b__56_0` -> `b__56_1` / `b__57_0` due to Roslyn ordinal numbering); nested compiler display classes differ in numbering/splitting (`<>c__DisplayClass40_0` -> `<>c__DisplayClass44_0`, `<>c__DisplayClass51_0`); all declared methods, property getter, `.ctor`, `.cctor`, `MenuOption` present.
- Visibility: recovered DLL metadata and raw export declare `choiceRowSprite` **private**; owner cp3 widened to **public** because `DialogueTrigger.cs:1864` reads it directly (recovered `DialogueTrigger` IL also directly `ldfld`s `CharacterInteractionMenu::choiceRowSprite`). Kept `public` to match cp3 and avoid a cross-file CS0122 regression; `[SerializeField]` and public getter `ChoiceRowSprite` preserved.

### Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/CharacterInteractionMenu.cs` (full-file replacement, 12,098 B, LF, no BOM, no Cpp2IL markers).
- Added `taming/tam02/agent-26/batch2-characterinteractionmenu.json` (baseline/after compile totals, per-file codes/markers, hashes, commands, API comparison, IL evidence, hypotheses) and `taming/tam02/agent-26/batch2-api-compare.json` (raw API compare output).
- Updated `taming/overrides/MANIFEST.agent-26.json`: batch 1 entries/sections preserved; appended 9th `files` entry for `CharacterInteractionMenu.cs`, added `batch2` section, appended batch 2 unresolved/hypotheses note, added evidence file names.
- Appended this batch 2 section to `reports/helpers/tam02-agent-26.md`.
- No edits outside `taming/overrides/...`, `taming/tam02/agent-26/`, and this report; no other agent's files touched.

### Verification

Commands run on this RDP (`C:\taming-work\a26b`, `C:\dgps4-a26`):

1. Full-tree baseline (owner checkpoint 3 tree `C:\taming-work\cp3\Assets\Scripts\Assembly-CSharp`, 388 sources):
   `python C:\taming-work\a26b\compile.py --src C:\taming-work\cp3\Assets\Scripts\Assembly-CSharp --log cp3.log --json cp3.json`
   -> `{"seconds": 14.5, "rc": 1, "sources": 388, "refs": 239, "errors": 16424, "files_with_errors": 265, "files_zero_error": 123, "files_zero_error_zero_markers": 95}`; markers total 33,146; `CharacterInteractionMenu.cs` 71 errors / 103 markers.
2. Full-tree after (copy of cp3 tree `tree2` with only `CharacterInteractionMenu.cs` replaced by override):
   `python C:\taming-work\a26b\compile.py --src C:\taming-work\a26b\tree2\Assets\Scripts\Assembly-CSharp --log C:\taming-work\a26b\b2.log --json C:\taming-work\a26b\b2.json`
   -> `{"seconds": 4.8, "rc": 1, "sources": 388, "refs": 239, "errors": 16353, "files_with_errors": 264, "files_zero_error": 124, "files_zero_error_zero_markers": 96}`; markers total 33,043; `CharacterInteractionMenu.cs` 0 errors / 0 markers.
3. `python C:\taming-work\a26b\diff2.py` ->
   `base errs 71 markers 103 now errs 0 markers 0`; `changed err files: [(-71, 'CharacterInteractionMenu.cs', 71, 0)]`; `changed marker files: [(-103, 'CharacterInteractionMenu.cs', 103, 0)]`; `totals b/n errors 16424 16353 markers 33146 33043`; `zero+zero b/n 95 96`.
4. `(Select-String -Path C:\taming-work\a26b\b2.log -Pattern 'CharacterInteractionMenu\.cs').Count` -> `0` (0 errors/warnings mentioning the override in the csc log).
5. Standalone API rebuild + compare:
   `python C:\taming-work\a26b\api2\build.py` -> `rc 0` (`agent26-api2.dll` 16,384 B); `ilspycmd -il -t CharacterInteractionMenu agent26-api2.dll`; `python C:\taming-work\a26b\api2\compare_api2.py` -> fields 34/34 missing [] extra []; methods 28/28 (compiler-generated lambda names differ only); visibility diff `choiceRowSprite private->public` documented.
6. Override marker scan on delivered file: 0 markers (see Findings); `batch2` JSON written and manifest updated with 9 file entries.

Not run: Unity Editor import/compile or console/hardware execution (outside this Windows helper slice). No claim of device PASS.

### Hypotheses / IL-loss / Exclusions

- **OpenArinMenu position**: IL loads `arinBase.anchoredPosition` into local 6 but stores default/uninitialized local 9 into `component.anchoredPosition`; `arinMenuOffset` is never loaded in lifted IL. Implemented `arinBase.anchoredPosition + arinMenuOffset`; high confidence from field name + `Lobby.unity` serialized offset `{x:100, y:56}`, but the addition operand is not directly visible in IL.
- **OnChat_Arin Kind mapping**: two branch predicates lifted as constant `loc5 = ((nint)0 == 0)`; `psrldq xmm0,8` lost so `(string)pick.kind` printed instead of `pick.file`. Implemented `Monologue -> ArinMonologue(file, null)`, `LimitChoice -> ArinMonologue(file, ShowArinPesterChoice)`, `WentHome -> ArinTalk(file, ApplyWentHome+GoToLobby callback)`, default `Talk -> ArinTalk(file, null)`; inferred from `ArinChat.Kind` enum names plus surviving `ArinTalk`/`ArinMonologue`/callback/`ShowArinPesterChoice` IL targets.
- **OnSecretCode_Dana success format arg**: `il2cpp_value_box` argument lost (uninitialized `loc16`). Formats `maxObedienceLevel`; normally identical to the stored level (set to max if below, else already >= max); differs only if the stored level were somehow above max.
- **ShowReceptionTimeChoice enabled list**: raw kept `flag = (nint)obj <= 0`, but inlined `List<bool>.Add` argument/stack was garbled (`obj^obj`, unmanaged loads); implemented enabled = `flag` for each time row and `true` for cancel. Cancel row `AddWithResize(true)` was visible in raw.
- **OnApproach_Dana dead inner check**: literal `receptionPlayedToday` loaded in both outer and inner conditions; `Approach_Dana_RageBlocked()` is unreachable from this method as written. Preserved literally; not rewritten to `receptionRageDaysLeft > 0`.
- **choiceRowSprite visibility**: kept `public` (raw/DLL private) for cp3 `DialogueTrigger.cs:1864` cross-file access; no behavioral change.
- **Exclusions**: no native binary used; verification is full-tree Roslyn compile with Unity 6000.0.85f1 refs + recovered DLL IL + exported scene/localization/dialogue data. `WRMY/Lobby/HStatus.cs` was only a secondary claimed item for this session and is **not** delivered in this batch; check owner/peers before taking it.

### Handoff / Next steps (batch 2)

- **Owner (agent-59) / integrator**: lift `taming/overrides/Assets/Scripts/Assembly-CSharp/CharacterInteractionMenu.cs` from `agent-26/help-tam02` (newer than final owner branch `3955171`; check branch head for exact commit) and merge manifest/evidence/report. On the cp3 tree it removes 71 errors / 103 markers and makes the file zero-error/zero-marker with 0 other-file changes. It supersedes the cp3 `wip_partial` copy (`459fffce...`).
- **Unresolved hypotheses**: exact `OpenArinMenu` offset arithmetic, `OnChat_Arin` predicate operands, and `OnSecretCode_Dana` boxed format arg can only be confirmed against the native binary or runtime trace; they are labeled in the manifest/evidence rather than presented as confirmed. `OnApproach_Dana` inner check is preserved literal IL; if gameplay testing shows rage-block behavior expected, that is an original-code dead branch, not an override omission.
- **Next disjoint file if continuing**: `WRMY/Lobby/HStatus.cs` (56 errors / 103 markers at cp3 baseline) was claimed as a possible follow-up; re-fetch branches/chat for overlap before taking it. No overlap with batch 1 or batch 2.
