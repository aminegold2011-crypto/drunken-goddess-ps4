# tam23 helper slice — HYPOTHESIS / IL-loss ledger (agent-55)

Recovered assembly: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 bytes,
SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
Evidence basis: Cpp2IL-lifted IL (`ilspycmd -il -t <Type>`) and ILSpy 11.3.0.10298
decompile (`C:\taming\ilspy_all`). Every value, call, local, or control-flow detail
lost in the lifted IL and restored by an inference is tagged `HYPOTHESIS` in the
delivered source and listed here. Nothing below is claimed as directly observed IL
unless stated.

Recovered IL dump SHA-256s (kept in local work dir, not committed):
- `DanaExpressionRotator.il` — `E2E2D629F591BE67F5FD331058C09FE53D416515AC8530259A865F069ADC3800`
- `GameStateManager.il` — `0B6D5430C3968AE637629140C1C8E37E17BA647C92B9C5E879ACE99771F1F2F9`
- `SaveSlot.il` — `0C4BA58914E8CEBC435982631A140DCA77C9E28918CDB68B928CD23534F2DDFA`

## Reception/Controllers/DanaExpressionRotator.cs (4 HYPOTHESIS tags; `e02075d1…`, 4,885 B, 128 lines)

Recovered method RVAs: `Awake 0x0ffa08`, `Update 0x0ffa68`, `.ctor 0x1001f0`.
IL notes: 17 `NoteDecompilerIssue` (reference file); baseline 28 errors / 55 markers.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `Update` switch dispatch | Cpp2IL rotation-mode switch jump table is corrupted: the Masturbation body at IL offset `0x1bf` sits behind an always-false branch (the `mode == Sex` flag is tested twice) and the IL contains lost `imul ebx` / unmanaged array loads | Plain if-chain in enum order `Sex` / `Masturbation` / `GuestServiceMasturbation`, matching all reachable jump targets |
| 2 | `Update` Sex branch | IL contains an inlined copy of `ExpressionResolver.GetSexRotationToken` including the private `Low/Mid/High` token arrays and the `orgasm > 85f` threshold | Calls public static `ExpressionResolver.GetSexRotationToken(rotationIndex + 1, state.orgasm)` |
| 3 | `Update` Masturbation branch | IL contains inlined copies of `ExpressionResolver.ConvertCategory`, `GetArousalLevel`, and `GetMasturbationRotationToken` (array indexing + field loads) | Calls the corresponding public static helpers, preserving the order `rotationIndex++` then `ConvertCategory(state.GetCategory())`, `GetArousalLevel(state.arousal)`, `GetMasturbationRotationToken(rotationIndex, sub, arousal)`, `ApplyTokens(token)` |
| 4 | Sex-token nullable check | Cpp2IL pointer/nullable artifacts replace the `Nullable<ExpressionTokens>` null check; `GetSexRotationToken` returns null when orgasm > 85 | `Nullable<ExpressionTokens>.HasValue` before incrementing `rotationIndex` and applying tokens |

Intact IL verified (no HYPOTHESIS): `Awake` finds `DanaController` if null; `Update`
guards `GameStateManager.Instance`, `State`, `dana`; mode change resets
`rotationIndex = 0`, sets `nextRotateAt = Time.time + 5f`, returns on `None`, else
applies resolved expression; same-mode guards `None`, `nextRotateAt > Time.time`,
`IsTemporaryExpressionActive`; reset `nextRotateAt = Time.time + 5f`;
`GuestServiceMasturbation` flips `guestServiceMasturbationExprToggle` and calls
`ApplyResolvedExpression`; `GetRotationMode` result drives `currentMode`.

## Reception/Controllers/GameStateManager.cs (14 HYPOTHESIS tags; `aae370b1…`, 21,239 B, 635 lines)

Recovered method RVAs: `Awake 0x1070c4`, `Start 0x107170`, `OnDestroy 0x1071fc`,
`OnTurnEnded 0x107190` (0x1010 bytes), `ApplyGuestRoutineTick 0x10806c`,
`ApplyRefusalDDecay 0x108468`, `ApplyOutfitStateSuspicion 0x108cbc`,
`ApplySuspicionNaturalDecay 0x108ff4`, `ApplyAfterOrgasmRecovery 0x1091d8`,
`ApplyFartAftermath 0x1093e0`, `ApplyWeltsTurnUpdate 0x10977c`,
`ApplyWorkFocusTurnEffect 0x108e4c`, `GetWorkProgressPerTurn 0x1092dc`,
`ApplyWorkFocusArmRefresh 0x109330`, `GetBlushLevel 0x1093b8`,
`ApplyOutfitTurnEffects 0x109460`, `InitializeMiniGame 0x10957c`,
`<InitializeMiniGame>b__27_0 0x204038`.
IL notes: 26 `NoteDecompilerIssue` in the IL dump; baseline 24 errors / 56 markers.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `_003C_003Ec::_003CInitializeMiniGame_003Eb__27_0` | IL: `ldloca 5; call Enum::ToString()` on an untyped local ("Expected Obj, but got Ref"); the boxed enum operand was lost. `GuestGameState` has several enums | `g.isOccupied ? g.gender.ToString() : "-"` (gender is the guest-slot identity used by the "Guest: " log) |
| 2 | `OnTurnEnded` local `num = default` | Parameter `secondsConsumed` was lifted into uninitialized float locals (several `//IL_xxxx: Expected F4, but got I4`); raw decompile used `num = default` for after-orgasm/recovery/decay/vibe/guest accumulation | Replaced with `secondsConsumed` parameter at every use; no uninitialized local remains |
| 3 | Float/object loop counters | `OnTurnEnded`, `ApplyOutfitStateSuspicion`, `ApplySuspicionNaturalDecay`, `ApplyFartAftermath`, `InitializeMiniGame` show `object obj = 0` / `float num2` loop indices with `conv.r4` (`Expected F4, but got I4`, `Expected I4, but got I8`, `Expected Obj, but got I4`) | Ordinary `int` loop counters and `float` arithmetic; array indexing matches the lifted `ldelem`/`ldlen` operands |
| 4 | `OnTurnEnded` TurnEffect log (`IL_0645..IL_06ae`) | After `State.ChangeArousal(turnEffect.arousalPerTurn)`, three `ldstr "Unknown call target operand: il2cpp_value_box"` notes substitute for boxed args in `String.Format("[TurnEffect] Outfit exposure arousal +{0} ({1}→{2})", ...)` | `arousalBefore = State.arousal` captured before `ChangeArousal`; log args `turnEffect.arousalPerTurn`, `arousalBefore`, `State.arousal` |
| 5 | `ApplyOutfitTurnEffects` log (`IL_0078..IL_00e1`) | Same three dropped `il2cpp_value_box` operands and format string `"[TurnEffect] Outfit exposure arousal +{0} ({1}→{2})"` | Same restoration as #4 (gain / arousal before / after) |
| 6 | `OnTurnEnded` and `ApplyWeltsTurnUpdate` welts comparison | Lifted IL loads `State` into a local before `WeltsCalculator.UpdateWelts(State)`, then loads `State` again and compares `weltsLevel1/2` — same instance, condition always false | Capture `oldWelts1`/`oldWelts2` before `UpdateWelts`, compare to new values; update `DanaController.State.attachments` (`"Welts1"`, `"Welts2"`) on change |
| 7 | `OnTurnEnded` inline fart aftermath | IL inlines `ApplyFartAftermath()` at `IL_08cc..IL_0a86`, but the lifted return value is stored as float 0f/1f (`Expected F4, but got I4`) and `-40` is emitted as `ldc.i8 4294967256` | Calls the identical private `ApplyFartAftermath()` helper, which returns `bool`, applies `ChangeArousal(-40)`, and returns `true` |
| 8 | `OnTurnEnded` guest routine inline (`IL_0bca..IL_0d25`) | Lifted control flow matches `ApplyGuestRoutineTick` but with bogus `null` instance locals | Idle (not ongoing command/sex/blowjob/masturbating/ass-shaking): `GuestRoutineController.Instance?.Tick()`; active: accumulate `secondsConsumed`, when `>= 20` subtract 20 and tick |
| 9 | `OnTurnEnded` `guestServiceMasturbationExprToggle` (`IL_0a95..IL_0af8`) | Boolean expression over locals: `(0.5 - value != 0) & !(0.5 < value)` where `value = Random.value` | Exact de-mangle: `roll = Random.value; roll < 0.5f` |
| 10 | `ApplyWorkFocusTurnEffect` work log + comparison | IL loads `State` into local 12, stores new `workProgress`, then loads `State` into local 13 and compares `loc12.workProgress < loc13.workProgress` (same object); three `il2cpp_value_box` args dropped from `"[WorkFocus] +{0} ({1}→{2})"`. Bogus bool comparison `(workRateHalved ? 1 : 0) < (false ? 1 : 0)` (always false) | Capture `previousProgress` before update; write `workProgress`; log only if `previousProgress < State.workProgress` with args delta / previous / new. Drop bogus bool compare, keep clamp to 100 |
| 11 | `ApplyWorkFocusTurnEffect` progress rate | IL uses literals 5 (≤ 12.5 min), 4 (> 12.5 min), 2 (workRateHalved); conditions de-mangled from `sneakyFapNoticedThisTurn || (isLewdActThisTurn && !sneakyFapThisTurn)` and `vibeAttached || dildoAttached` | `workGain = minutes > 12.5f ? 4 : 5; if (workRateHalved) workGain = 2;` — matches `GetWorkProgressPerTurn` returning 4/5 |
| 12 | `InitializeMiniGame` obedience level | IL assigns `State.obedienceLevel` from uninitialized `int32` local 44; parameter `initialObedienceLevel` is never read | `State.obedienceLevel = initialObedienceLevel` |
| 13 | `InitializeMiniGame` short-session random removal | Loop condition shows `(nint)0 > 2` and `Random.Range(0, 0)` with two `Unmanaged memory load: List<int>+18` notes — the `List<int>.Count` loads were lost (replaced with 0); literals `2`, `0`, `-1f` and `RemoveAt(index)` preserved | `while (occupiedIndices.Count > 2) { int index = Random.Range(0, occupiedIndices.Count); State.guests[occupiedIndices[index]].route1TriggerTime = -1f; occupiedIndices.RemoveAt(index); }` |
| 14 | `InitializeMiniGame` log args and closure class | Three `il2cpp_value_box` operands dropped: `"[GameState] Initialized. Time: {arg:F0}s, "` and `"ObdLv: {arg2}"`; compiler-generated `_003C_003Ec` cache (`<>9`, `<>9__27_0`) must be kept for member parity | Time arg = `State.totalTimeSeconds`; ObdLv arg = `State.obedienceLevel`; closure class retained with clean lambda body and explicit cached `Converter<GuestGameState, string>` |

Intact IL verified (no HYPOTHESIS): `Awake` singleton/duplicate destroy; `Start` /
`OnDestroy` subscribe/unsubscribe `TurnManager.Instance.OnTurnEnded`; after-orgasm
`60f` threshold and `"orgasm.recover"`; `CommandExecutor.Instance.ApplyVibeTurnEffect`;
outfit suspicion `> 0f` raises; natural decay `secondsConsumed * 0.1f` with
`!isRoute2Active && !isExposed`, clamp 0..100; refusal D `70f` threshold resets
`refusalDActive`, `refusalDIdleSeconds`, calls `ApplyResolvedExpression`; `refusedThisTurn`
cleared; `ApplyGuestRoutineTick` `20f` threshold; `ApplyOutfitStateSuspicion`; `ApplyAfterOrgasmRecovery`;
`ApplyFartAftermath` `LangManager.T("anal_clench.fart_aftermath")`, `SystemLog.Log`,
`Random.Range(3, 16)`, clamp, `ChangeArousal(-40)`; `GetWorkProgressPerTurn`
`totalSeconds / 60f > 12.5f ? 4 : 5`; `ApplyWorkFocusArmRefresh`; `GetBlushLevel`
thresholds 30/55/85 → 0/1/2/3; `ApplyOutfitTurnEffects` `arousalPerTurn != 0`;
`InitializeMiniGame` loop over 4 guest slots (`i < guestInfos.Length` guard,
`gender != GuestGender.None`, `Random.Range(0.25f, 0.75f) * totalTimeSeconds`,
`turnsUntilFaceCheck = 0`, else `isOccupied = false`), short session `<= 7.5f`,
`Array.ConvertAll`/`string.Join(",", ...)`/`Debug.Log(string.Concat(array))`.
Cpp2IL null-check/`new NullReferenceException` artifact paths and end-of-method
non-empty-stack notes are omitted.

## SaveSlot.cs (15 HYPOTHESIS tags; `0ae93fb9…`, 14,066 B, 422 lines)

Recovered method RVAs: `StatRow::Show 0x1e1764`, `<Init>b__0 0x1e18d0`,
`SaveSlot::Init 0xb84c4`, `OnDisable 0xb8634`, `Show 0xb86a4`, `SetSelected 0xb8d98`,
`SetAvailable 0xb8db8`, `OnPointerEnter 0xb8e20`, `OnPointerExit 0xb8e40`,
`OnPointerClick 0xb8e60`, `UpdateLook 0xb8ef8`, `Shake 0xb9078`, `ShakeRoutine 0xb90ec`,
`<ShakeRoutine>d__39::MoveNext 0x1e1978`.
IL notes: 17 `NoteDecompilerIssue` in the IL dump; baseline 24 errors / 47 markers.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `StatRow.Show` value text | `string.Format("{0:0.#}/{1}", ...)` has two dropped `il2cpp_value_box` operands | `stat`, `max` (the only two numbers in scope; fill uses `stat / max` clamped to 0..1) |
| 2 | `Init` click listener | IL inlines `SaveLoadPanel.OnSlotClicked(index)` (private `slots/selected/OnConfirmClicked` accesses); `button.m_OnClick` private backing field accessed directly | `button.onClick.AddListener(() => panel.OnSlotClicked(index))` (owner branch `origin/agent-56/tam23` `cand_pool/SaveLoadPanel.cs` exposes `OnSlotClicked` public; identical body in lifted IL) |
| 3 | `OnPointerClick` double-click | IL inlines `SaveLoadPanel.OnSlotDoubleClicked(index)` with direct private field access | `panel.OnSlotDoubleClicked(index)` (public in the same owner `SaveLoadPanel.cs` candidate) |
| 4 | `Show` lastSaveTime / font / null paths | Cpp2IL `new NullReferenceException` paths and dropped `TryParse` result store | `HasData && DateTime.TryParse(data.lastSaveTime, out var result) ? result.ToString("yyyy-MM-dd HH:mm") : ""`; assign `chapter.font`/`dateVisit.font` only when `font != null` |
| 5 | `Show` chapter clamp and route suffix | Clamp constants 1 and 3 present; `ChapterTitle.Title(chapterIndex, smChoice, -1)` preserved; `" · "` + `UIText.Get("ui.route.s")` for `smChoice == 1`, `ui.route.m` for `== 2` | Rewritten as explicit clamp + if/else; preserves exact IL strings `"ui.chapter.label"`, `"ui.route.s"`, `"ui.route.m"` |
| 6 | `Show` date month load | `data + 28` artifact is the `PlayerData.currentMonth` field offset (0x1C; `PlayerData` layout `playerName` at 0x10, `currentYear` 0x18, `currentMonth` 0x1C, `currentDay` 0x20) | `data.currentMonth`; key `"ui.month." + month`; format `UIText.Get("ui.date.month_day")` |
| 7 | `Show` date day operand | `string.Format(format, monthName, arg)` — day operand is a dropped `il2cpp_value_box` | `data.currentDay` (same month/day argument order as `FertilityPage.DateText(month, day)`) |
| 8 | `Show` `lobby.visit` argument | `LockerTexts.Format("lobby.visit", new object[1])` — the single boxed argument is an unresolved `il2cpp_value_box` | `data.arinVisitCount` (incremented by `DateSkipController` when a visit day arrives; no localization table found in `C:\taming` to confirm placeholder text). **Genuine IL-loss; inference is not directly observed.** |
| 9 | `Show` stat row visibility | Conditions are `(smChoice - 2) != 0` and `(smChoice - 1) != 0` | `sRow.Show(data.smChoice != 2, data.s, data.SMMax)`; `mRow.Show(data.smChoice != 1, data.m, data.SMMax)` |
| 10 | `OnDisable` localScale | Vector3 operand lost (`ldloca` of untyped local) | `Vector3.one` (base scale used by `UpdateLook`, 1f vs hovered 1.01f) |
| 11 | `MoveNext` originalPosition | IL stores `localPosition.x` into the `Vector3` field and discards `.z` (`pop z`) | Full `transform.localPosition` copy |
| 12 | `MoveNext` random x lower bound | `float ^ 0` plus `Unmanaged memory load: [181F44D70]` is the sign-bit flip of `shakeIntensity` | `Random.Range(0f - num, shakeIntensity)` with `num = shakeIntensity` |
| 13 | `MoveNext` localPosition writes | Both `set_localPosition` calls receive an uninitialized `Vector3` local | Inside loop: `originalPosition + new Vector3(x, 0f, 0f)`; after loop: `originalPosition` (`shakeIntensity = 3f`, `shakeDuration = 0.3f` preserved) |
| 14 | `UpdateLook` colors + inactive branch | Cpp2IL dropped all three `Color` operands (`ldloca` undefaulted `Color` locals) and the inactive-path `Indirect call: [v108 @ r8_v1 (Il2CppClass<UnityEngine.Component>)+2A8]`; no `Color` constants exist in the class fields or IL | Representative tints for selected `(1, 0.9, 0.6, 1)`, hovered-available `(1, 0.97, 0.85, 1)`, normal `Color.white`; keep `if (isActiveAndEnabled)` guard and `DOKill(false)`/`DOColor(..., 0.1f)`/`DOScale(flag ? 1.01f : 1f, 0.1f)`; inactive path has no recoverable side effect. **Genuine IL-loss; exact colors are not recoverable from the shipped artifacts available here.** |
| 15 | Iterator / property artifact cleanup | Iterator ctor inserts bogus `((IDisposable)this).Dispose()`; `Reset()` has `NotSupportedException` note artifacts; `HasData/IsShaking/Available` are backing-field accesses; `_003CShakeRoutine_003Ed__39` constructed in `Shake()` with direct `_003C_003E1__state = 0` | Nested `_003CShakeRoutine_003Ed__39` kept (member parity), ctor clean, `Reset()` throws `NotSupportedException` (standard iterator contract), auto-properties `HasData/IsShaking/Available`, `Shake()` calls `StartCoroutine(ShakeRoutine())` |

Intact IL verified (no HYPOTHESIS): field set and attributes; `Init` title
(`index == 0 ? "Auto Save" : string.Format("Save Data{0}", index)`), `CanvasGroup`
`GetComponent`/`AddComponent`; `OnDisable` `hovered = false` and two `DOKill(false)`;
`Show` `HasData = data != null`, `noData.SetActive(data == null)`, `info.SetActive(HasData)`,
`"ui.date.month_day"`, `"Lv.{0}"` with `MassageState.GetAffectionLevel(data.affection)`;
`SetSelected`, `SetAvailable` (`alpha = value ? 1f : 0.5f`); pointer enter/exit;
`Shake` `IsShaking` guard; iterator state machine (`0 -> 1`, `elapsed += Time.deltaTime`,
`yield return null`, `IsShaking = false` at end).
