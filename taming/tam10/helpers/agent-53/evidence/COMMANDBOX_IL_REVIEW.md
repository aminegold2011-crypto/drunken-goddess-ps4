# tam10 — independent IL review of `Reception/UI/CommandBox.cs` (agent-53 helper)

## Artifact under review

- File: `Reception/UI/CommandBox.cs` (owner override, 791 lines, 19,701 bytes)
- SHA-256: `f62e95c3726d8e257cc635ff4f42fd7a236fa59986b92a4f521e51e31631d98c`
- Source branch/commit: `origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`
  (`taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/CommandBox.cs`)
- Work-tree copy compared: `C:\taming\work\Reception\UI\CommandBox.cs`, byte-identical
  to the owner branch file (same SHA-256, LF line endings).
- Ground truth used:
  - `C:\taming\il\CommandBox.il.txt` (recovered IL, 5,599 lines, 165,831 bytes,
    SHA-256 `4de11171d5311fc114e95c159daf867663ed86912baa2bfa158cf0f32133d2d6`)
  - `C:\taming\decomp\CommandBox.ilspy.cs` (ILSpy decompile reference, 1,537 lines,
    SHA-256 `0bf9f91dba4e807a8da79e0cf8741c1ebf3d60d132d2d5fbdaba3e34f2044bb7`)
  - per-method raw IL dumps under `C:\taming\a53\cb\*.txt` and
    `C:\taming\a53\HandleEntryClick.clean.txt` (generated with `ilmethod.py` from the
    recovered IL).

## Verdict

**PASS with one minor, non-blocking IL deviation and documented Cpp2IL-damage
hypotheses.** Every control-flow branch, string literal, call order and arithmetic
expression of the 26 methods/properties/nested state machine members was compared
against the recovered IL. The override is a faithful reconstruction of the recovered
CommandBox IL. One defensive null guard in `IsInputLocked` is not present in the
recovered IL (see "Deviation"); the remaining inferences are where Cpp2IL destroyed
the operand and are listed explicitly below.

## Method-by-method ledger

Line numbers are in the 791-line override. "IL" offsets refer to the per-method raw
dumps (which preserve the recovered method-local IL offsets); ILSpy line ranges refer
to `CommandBox.ilspy.cs`.

| # | Member (override lines) | Key recovered-IL evidence | Verdict |
|---|---|---|---|
| 1 | `<ApplySelectionDeferred>d__22`: fields, `Current` getters, ctor, `Dispose`, `MoveNext`, `Reset` (17–93) | `MoveNext`: state 0 → `state=-1`, `<>2__current=null`, `state=1`, return true; state 1 → `state=-1`, null-check `_this`, `ApplySelection()`, return false (raw `MoveNext.txt`, IL_0000–IL_00bc). Both `get_Current` return `<>2__current`; `Dispose` is `ret`; `Reset` throws `NotSupportedException` (`IL_002c: throw`). | MATCH |
| 2 | `get_IsInputLocked` (103–117) | IL_0000–IL_015f: `inputLockUntil > Time.time` → true; else `SystemLog.Instance != null`; else `pendingLogs.Count > 0` via `List._size` at +0x18; else false. IL branch at IL_0081 goes to IL_0125 `newobj NullReferenceException` (implicit null check, rendered as `ret`) when `pendingLogs == null`. | **DEVIATION** (minor, see below) |
| 3 | `LockInput(float seconds = -1f)` (119–130) | IL: `num2 = (3f < seconds) ? seconds : 3f; num3 = Time.time + num2; inputLockUntil = max(inputLockUntil, num3)`. Default `-1f` is overridden to 3f; callers pass 4f for `main.wait`; outfit path inlines the same 3f logic. | MATCH |
| 4 | `Awake` (132–138) | `buttonTemplate != null` → `buttonTemplate.SetActive(false)` (IL_0005–IL_0043). Trailing Cpp2IL non-empty-stack warning has no recovered semantic content. | MATCH |
| 5 | `Start` (140–143) | `ShowMenu(MenuRegistry.GetMainMenu(), false)` (IL_0000–IL_0013, `ldc.i4 0` for pushToStack). | MATCH |
| 6 | `Update` (145–210) | `CheckOngoingState()`; `state.isOrgasming` + `Input.anyKeyDown` → `SfxManager.Instance.PlayBack()` then return; `ChoiceUI.Instance.isActive` → Left/Right/Return/KeypadEnter/Z keys do not PlayBack, any other key does (missing method @180433460 = `SfxManager.Instance`, confirmed by ILSpy `sfxManager?.PlayBack()`), return; `state.isBlowjobInProgress` + anyKeyDown → PlayBack, return; `PlayerActionSequencer.Instance.IsBusy` → 8-key guard (Up/Down/Return/KeypadEnter/Z/X/Escape/Mouse1) → PlayBack, return; `!IsInputLocked` → `HandleKeyboardInput()` + Mouse1 `GoBack()`; locked → same 8-key guard → PlayBack. | MATCH |
| 7 | `CheckOngoingState` (212–242) | ChoiceUI active → return; `GameStateManager.Instance == null` → return; `state == null || currentMasturbation > None || isAssShaking || isInSex` → return; `string.IsNullOrEmpty(ongoingCommandId)` vs `CurrentMenu.menuId == "ongoing"`: if ongoing but not showing → `menuStack.Clear(); ShowMenu(GetOngoingMenu(), false)`; if no ongoing but showing → clear + `ShowMenu(GetMainMenu(), false)`. | MATCH |
| 8 | `ShowMenu(MenuDefinition, bool = true)` (244–279) | null menu → return; `pushToStack && CurrentMenu != null` → `menuStack.Push(CurrentMenu)`; `ClearButtons()`; `CurrentMenu = menu`; `SelectedIndex = 0`; loop `i < menu.entries.Count`: `Instantiate(buttonTemplate, buttonContainer)`, `SetActive(true)`, name `"Btn_" + entry.id`, `GetComponent<CommandButton>()` used only if non-null (IL_014d–IL_0165), `CommandRegistry.Get(entry.id)` short-circuit `!= null && isContinuous` (IL_017d–IL_01c1), `SetData(labelKey, costSeconds, isContinuous)`, captured index closure, `OnClick = delegate`, `activeButtons.Add(component)`; then `StartCoroutine(ApplySelectionDeferred())` (factory allocates `d__22(0)` and sets `_this`). | MATCH |
| 9 | `ApplySelectionDeferred()` (281–286) | Factory `new d__22(0); _this = this; return` (ShowMenu IL_02af–IL_02d6). | MATCH |
| 10 | `GoBack` (288–298) | `menuStack.Count > 0` → `SfxManager.Instance?.PlayBack()` → `ShowMenu(menuStack.Pop(), false)`. | MATCH |
| 11 | `ClearButtons` (300–310) | foreach `activeButtons`: element `!= null` → `UnityEngine.Object.Destroy(element.gameObject)`; enumerator `Dispose`; IL damaged from IL_0005 (`Method not found @18101C140`, `dloca 14`, bogus `+0x1C` unmanaged load and mangled tail) and no `List::Clear` call survives. Override uses `foreach` + `Destroy` + `activeButtons.Clear()`. | RECONSTRUCTION (HYPOTHESIS) |
| 12 | `RefreshMainMenuIfShown` (312–318) | `CurrentMenu != null && CurrentMenu.menuId == "main"` → `ShowMenu(GetMainMenu(), false)` (unmanaged load @1829A693C only affects null-check rendering). | MATCH |
| 13 | `HandleKeyboardInput` (320–353) | `activeButtons.Count == 0` → return; UpArrow: `SelectedIndex = ((SelectedIndex - 1 + Count) % Count)`, `ApplySelection()`, `SfxManager.Instance?.PlayCursor()`; DownArrow: `MoveSelection(1)`; Return/KeypadEnter/Z: `0 <= SelectedIndex < Count` → `OnButtonClicked(SelectedIndex)`; Escape/X: `GoBack()`. | MATCH |
| 14 | `HandleMouseInput` (355–361) | `Input.GetMouseButtonDown(1)` → `GoBack()`. | MATCH |
| 15 | `MoveSelection(int)` (363–374) | `Count != 0` → `SelectedIndex = (SelectedIndex + Count + delta) % Count`, `ApplySelection()`, `SfxManager.Instance?.PlayCursor()`. | MATCH |
| 16 | `ConfirmSelection` (376–382) | `0 <= SelectedIndex < Count` → `OnButtonClicked(SelectedIndex)`. | MATCH |
| 17 | `ApplySelection` (384–402) | Loop `i < activeButtons.Count`: `selected = i == SelectedIndex`; `hasAppliedOnce = true`; `instant = !hasAppliedOnce` (always false — quirk preserved from IL); `if (isSelected != selected || !hasAppliedOnce)` → `isSelected = selected; ApplyVisual(selected, instant)`; then `scrollRect != null && 0 <= SelectedIndex < Count` → `ScrollToButton(activeButtons[SelectedIndex])`. | MATCH |
| 18 | `ScrollToButton(CommandButton)` (404–434) | Null guards; `GetComponent<RectTransform>()`; `anchoredPosition`; `rect`; `viewport.rect`; `content.rect`; guard `viewport.height < content.height` else return; `scrollable = contentH - viewportH`; `scrollTop = (1 - verticalNormalizedPosition) * scrollable`; `buttonBottom = rect.height + buttonTop`; if `scrollTop > buttonTop` → `1 - buttonTop/scrollable`; else if `buttonBottom > scrollTop + viewport.height` → `1 - (buttonBottom - viewport.height)/scrollable`. | MATCH except `buttonTop` sign (HYPOTHESIS) |
| 19 | `OnButtonClicked(int)` (436–497) | `index < 0` return; `index >= activeButtons.Count || CurrentMenu == null` return; `index >= entries.Count` return; `PlayerActionSequencer.Instance.IsBusy` (@180433420, +0x20) → `SfxManager.Instance?.PlayBack()` return; `IsInputLocked` → PlayBack return; `ChoiceUI.Instance.isActive` (@1804332D0, +0x58) → PlayBack return; `GameStateManager.Instance.State != null && (state.isBlowjobInProgress [+0x5C] || state.isOrgasming [+0xC7])` → PlayBack return; `SelectedIndex != index` → set + `ApplySelection()`; `SfxManager.Instance.PlayConfirm()` (@180433460); `HandleEntryClick(CurrentMenu.entries[index].id)`. | MATCH |
| 20 | `BlockedByState(GameState, string)` (499–513) | `state != null && state.isAfterOrgasm`: entryId `"main.wait"` → false; `!state.isInSex || entryId != "main.touch"` → true; else false; outside → false. | MATCH |
| 21 | `HandleEntryClick(string)` (515–701) | See detailed breakdown below (ILSpy lines 876–1230, raw IL 868 lines). | MATCH with HYPOTHESES |
| 22 | `HandleOutfitChange(string)` (703–725) | `Split('.')`; `Length >= 3`; `commandId = "outfit." + array[1]`; `int.TryParse(array[2], out result)`; if `CommandExecutor.Instance != null` → `ExecuteOutfit(commandId, (OutfitState)result)`, `menuStack.Clear()`, `ShowMenu(GetMainMenu(), false)`, return; parse fail logs `"[CommandBox]target parsing fail from outfit ID: " + entryId`, wrong shape logs `"[CommandBox] wrong outfit ID: " + entryId` via `Debug.LogError`. | MATCH |
| 23 | `BuildOutfitMenu` (727–758) | `new MenuDefinition("outfit")`; `GameStateManager.Instance != null` and `State != null` → `OutfitTransitionRules.GetPossibleTransitions(state.currentDanaPose, state.currentOutfit)`; foreach transition (enumerator damage @18101C140): id `"outfit." + suffix`, `CommandRegistry.Get(id)`, if non-null entryId `$"outfit.{suffix}.{(int)target}"` (IL string `"outfit.{0}.{1}"` + boxed target) and `new MenuEntry(entryId, commandLabelKey, definition.costSeconds)`, else `Debug.LogWarning("[CommandBox] unregistered outfit command: outfit." + suffix)`; append `new MenuEntry("outfit.cancel", "cmd.cancel", 0)` (MenuEntry ctor call @1803F2F90 lost; consecutive field stores `id`/`labelKey`/`costSeconds=0`). | MATCH (template fields HYPOTHESIS) |
| 24 | `BuildOrderMenu` (760–770) | `new MenuDefinition("order")`; manager && State != null → `entries.AddRange(OrderMenuBuilder.Build(State))`; append `MenuEntry("order.cancel", "cmd.cancel", 0)`. | MATCH |
| 25 | `BuildTouchMenu` (772–782) | `new MenuDefinition("touch")`; manager && State != null → `entries.AddRange(TouchMenuBuilder.Build(State))`; append `MenuEntry("touch.cancel", "cmd.cancel", 0)`. | MATCH |
| 26 | `CommandBox()` (784–790) | `activeButtons = new List<CommandButton>()`, `menuStack = new Stack<MenuDefinition>()`, `inputLockUntil = -1f`, base `MonoBehaviour::.ctor()`. | MATCH |

### `HandleEntryClick` detail (override lines 515–701)

- ILSpy lines 876–1230; raw IL `HandleEntryClick.clean.txt` (868 lines).
- Preamble: `PlayerActionSequencer.Instance != null && IsBusy` → return; state from `GameStateManager.Instance` (may be null); if `state != null && (isBlowjobInProgress || isOrgasming) && entryId != "main.masturbate"` → `SfxManager.Instance?.PlayBack()` (IL_0d4e/0d1c/0d20) return; `Debug.Log("[CommandBox] click: " + entryId)`.
- Switch: string switch compiled to a Roslyn FNV-1a string-hash switch; call target @180552BE0 is lost, but all nine case constants in the IL equal `FNV-1a(caseString)` exactly (table below), so the case mapping is proven, not guessed:
  - `main.outfit` (3388498797): `BlockedByState(state, "main.outfit")` → PlayBack + return; else `ShowMenu(BuildOutfitMenu())`.
  - `main.touch` (4074256421): `BlockedByState(state, "main.touch")` → PlayBack + return; else `ShowMenu(BuildTouchMenu())`.
  - `main.order` (4248324906): `ShowMenu(BuildOrderMenu())` directly — **no BlockedByState check** (IL confirms).
  - `touch.cancel` (2633399888), `order.cancel` (1912448349), `outfit.cancel` (980729970): `GoBack()`.
  - `main.wait` (3037181223): `BlockedByState(state, "main.wait")` → PlayBack + return; else: `CommandExecutor.Instance?.TryRunFellatioCompanionRound("main.wait")` (@180433310); if `!state.isAfterOrgasm && !state.dildoAttached && !state.vibeAttached` → `delta = RoundToInt((float)arousal * 5f / 6f) - arousal` (missing @180405B20, see hypotheses) then `ChangeArousal(delta)`, `state.orgasm = state.orgasm * 5f / 6f`; `num = Random.Range(0, 3)`; `key = num == 0 ? "wait.tick" : $"wait.tick.alt{num}"` (IL `"wait.tick.alt{0}"`, missing `il2cpp_value_box`); `text = LangManager.T(key)`; if `text.StartsWith("[")` → `text = LangManager.T("wait.tick")`; if `!text.StartsWith("[")` → `SystemLog.Log(text, 1)` (IL_0612); `TurnManager.Instance?.EndTurn(ReceptionInitializer.WaitSeconds(state.totalTimeSeconds))` (@18041E330; IL_065e WaitSeconds returns int32, IL_066f EndTurn(float32)); `LockInput(4f)`; return.
  - `main.masturbate` (1550257394): `CommandExecutor.Instance` (@180433310) non-null → `TryRunFellatioCompanionRound("order.player_masturbate")` + `ExecuteMisc("order.player_masturbate")`; `LockInput()`; return.
  - `main.quit` (1435502297): `TurnManager.Instance` (@18041E330) non-null → `QuitGame()`; return.
- Default (no case matched, IL_078e+):
  - `outfit.` prefix: `CommandExecutor.Instance?.TryRunFellatioCompanionRound(entryId)`; `HandleOutfitChange(entryId)`; inline 3f lock (`max(inputLockUntil, Time.time + 3f)` — identical to `LockInput()`); return.
  - `order.` prefix: `CommandExecutor.Instance` non-null → `TryRunFellatioCompanionRound(entryId)` + `ExecuteOrder(entryId)`; `LockInput()`; `menuStack.Clear(); ShowMenu(GetMainMenu(), false)`; return.
  - `touch.` prefix: `CommandExecutor.Instance` non-null → `TryRunFellatioCompanionRound(entryId)` + `ExecuteTouch(entryId)`; `LockInput()`; clear + main; return.
  - `ongoing.stop_boob` / `ongoing.stop_pussy` / `ongoing.stop_nipple`: `CommandExecutor.Instance?.StopMasturbationPart(entryId)`; `LockInput()`; clear + main; return.
  - `ongoing.stop`: `CommandExecutor.Instance?.StopOngoingCommand()`; `LockInput()`; clear + main; return.
  - Fallback: `menuEntry = CurrentMenu != null ? CurrentMenu.entries.Find(x => x.id == entryId) : null` (IL predicate `<HandleEntryClick>b__0` = `e.id == entryId`; ILSpy's null-`e` NRE branch is Cpp2IL's implicit check on `e.id`); if `menuEntry != null && menuEntry.costSeconds > 0` → `TurnManager.Instance?.EndTurn(menuEntry.costSeconds)` + `LockInput()`; then clear + main; return.
- Damaged block IL_08f0–IL_09a3: the raw IL has `ldnull; ldloc predicate; call List<MenuEntry>::Find` at IL_0961–IL_0966 and an instance call `TurnManager::EndTurn(float32)` on the null-checked result at IL_0999. ILSpy renders it as `((TurnManager)(object)((List<MenuEntry>)null).Find(match))?.EndTurn(...)`. The only coherent reconstruction is the missing `TurnManager.Instance` static getter (@18041E330-style lost getter) with its null check; both null/non-null paths converge at IL_0bbd (`LockInput()`), while `menuEntry == null` / `costSeconds <= 0` jump to IL_0bcd (skip `LockInput`). Override matches this control flow. `TurnManager.EndTurn` exists only as `EndTurn(float secondsToConsume)` (`Reception/Controllers/TurnManager.cs:34`), so passing int `costSeconds` matches the `float32` call.

## Deviation (minor, non-blocking)

`IsInputLocked`, override line 113:

```csharp
return SystemLog.Instance.pendingLogs != null && SystemLog.Instance.pendingLogs.Count > 0;
```

Recovered IL (`get_IsInputLocked.txt` IL_005c–IL_0132 and IL_0138–IL_0155): after `SystemLog.Instance != null`, the IL loads `pendingLogs`, tests it for null, and on null branches to IL_0125 (`newobj NullReferenceException` — Cpp2IL's implicit null check for the following `pendingLogs.Count` access). So the original does **not** have the `pendingLogs != null &&` guard; it would throw `NullReferenceException` if `pendingLogs` were null.

Impact: non-blocking in practice — `pendingLogs` is a `readonly` field assigned `new List<PendingLog>()` in the `SystemLog()` constructor (`Reception/UI/SystemLog.cs:39,257`), so a normally constructed `SystemLog.Instance` never has null `pendingLogs`. Recommended strict-IL fix (owner's call, not applied by agent-53 per owner's "review only" instruction):

```csharp
return SystemLog.Instance.pendingLogs.Count > 0;
```

## Hypotheses / Cpp2IL-damage inferences (all labelled, none invented as fact)

1. **`ScrollToButton` `buttonTop` sign** (line 410): IL loads `anchoredPosition.y` through an unmanaged-memory load `[181F44D70]` and the unary-negate opcode does not survive; ILSpy emits a nonsense `obj`. Override uses `buttonTop = 0f - anchoredPosition.y`. HYPOTHESIS for the sign; the remaining rect/scroll formulas are literal IL.
2. **`ClearButtons` loop + clear** (lines 300–310): enumerator/get-enumerator call is damaged (`Method not found @18101C140`, `dloca 14`); the tail block is Cpp2IL garbage and the `List<CommandButton>::Clear()` call is not visible. Override uses `foreach` over `activeButtons`, skips null elements, destroys `gameObject`, then `activeButtons.Clear()`. Matches the surviving loop item check (`op_Inequality` null) and `Destroy(Component::get_gameObject())` calls; `Clear()` is a HYPOTHESIS required to avoid stale buttons (and consistent with `activeButtons` being rebuilt in `ShowMenu`).
3. **`HandleEntryClick` `Mathf.RoundToInt`** (line 573): missing call @180405B20 with stack `(float)arousal * 5f / 6f` followed by `sub state.arousal`. `Mathf.RoundToInt(float)` returning int is the only natural target; HYPOTHESIS for the target identity, arithmetic shape and `* 5f / 6f` are literal IL.
4. **`HandleEntryClick` `wait.tick.alt{num}`** (line 583): IL `il2cpp_value_box` target missing; IL string `"wait.tick.alt{0}"`, Random.Range(0,3) and key selection (`num == 0 ? "wait.tick" : alt`) are literal IL. Interpolated-string boxing is the natural C# shape.
5. **`HandleEntryClick` fallback Find/TurnManager block** (lines 620–667): IL_08c7–IL_09a3 has the lost `TurnManager.Instance` getter + `Find` receiver garbling described above; control-flow targets (IL_0bbd vs IL_0bcd) and `menuEntry != null && costSeconds > 0` condition are literal IL.
6. **`BuildOutfitMenu` enumerator + `MenuEntry` ctor** (lines 727–758): `Method not found @18101C140` (enumerator) and `@1803F2F90` (MenuEntry ctor; ILSpy shows the three fields `id`/`labelKey`/`costSeconds` stored consecutively); transition field mapping (`commandLabelKey`, `commandIdSuffix`, `target`) is from the public `OutfitTransitionRules.Transition` type definition and the IL field-access order; entry id format `"outfit.{0}.{1}"` is literal IL. HYPOTHESIS limited to reconstructed field/enumerator plumbing.
7. **Lost static getters in Cpp2IL** (used consistently by the override): @180433460 = `SfxManager.Instance`; @180433310 = `CommandExecutor.Instance`; @180433420 = `PlayerActionSequencer.Instance`; @1804332D0 = `ChoiceUI.Instance`; @18041E250 = `GameStateManager.Instance`; @18041E330 = `TurnManager.Instance`. Confirmed for the ones ILSpy renders as backing-field/property accesses or `?.` patterns; all referenced members exist with the expected accessor (`IsBusy`, `isActive`, `State`, `EndTurn`, `QuitGame`, `PlayBack`, `PlayConfirm`, `PlayCursor`, `TryRunFellatioCompanionRound`, `ExecuteMisc`, `ExecuteOrder`, `ExecuteTouch`, `StopMasturbationPart`, `StopOngoingCommand`, `ExecuteOutfit`).

## String-switch hash verification (FNV-1a)

Roslyn compiles a `switch` over string literals to a hash switch using the FNV-1a variant
(`hash = 2166136261; for each char: hash = (hash ^ c) * 16777619`). All nine constants
in `HandleEntryClick` match exactly (script: `commandbox_hash_switch.py`):

```
main.outfit      3388498797   main.touch       4074256421
main.order       4248324906   touch.cancel     2633399888
main.wait        3037181223   main.masturbate  1550257394
order.cancel     1912448349   outfit.cancel     980729970
main.quit        1435502297
```

The IL branch structure also guards each arm with `entryId == "<literal>"` (`op_Equality`),
so the mapping constant → literal → override case is fully verified.

## Conclusion

- No functional defect found in `Reception/UI/CommandBox.cs`.
- One minor textual IL deviation in `IsInputLocked` (extra `pendingLogs != null` guard;
  harmless with the current `SystemLog` constructor) — recommended strict fix supplied
  above for the owner to apply if exact IL parity is desired.
- All Cpp2IL-damaged points are labelled HYPOTHESIS/RECONSTRUCTION in source/evidence
  and documented above; no placeholder/stub/marker text exists in the override
  (0 Roslyn errors, 0 active markers, independently compiled in the owner tree).
