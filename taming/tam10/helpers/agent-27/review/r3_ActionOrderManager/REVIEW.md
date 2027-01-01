# tam10 round 3 - independent IL cross-review of ActionOrderManager.cs (agent-27)

## Scope

Independent cross-review of the ActionOrderManager methods assigned to agent-27
in round 3: `SelectAction`, `Reload`, `Confirm`, `GetPlayableKeys`, `GetInfos`,
`MassageIndices`, `RefreshRejectChance` (owner candidate lines 1153-1447), plus
verification of the iterator-factory / `GetOrderLabel` fixes delivered by
agent-29 on `agent-29/help-tam10` @ `f5370204`.

Reviewed artifacts (verbatim copies in this directory, LF/CRLF hashes as stored):

| artifact | bytes | sha256 |
|---|---|---|
| owner-shape candidate `ActionOrderManager.cs` (from agent-16 388-source tree `C:\taming\pull\int_a16`, identical to owner work copy and agent-29's pre-fix copy) | 52617 | `2ddca3487603bade930b41941dce8896950833ed2f05289134ef615683ac4810` |
| agent-29 fixed `ActionOrderManager.cs` (`taming/tam10/helpers/agent-29/...`) | 53313 | `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927` |
| IL ground truth | - | `C:\taming\il\ActionOrderManager.il.txt` (13395 lines, generated from recovered `Assembly-CSharp.dll` 3,724,800 B) |
| raw C# decomp (for cross-check only) | - | `C:\taming\decomp\ActionOrderManager.ilspy.cs` |

> Note: `origin/agent-9/tam10` is still at `7a5a3db5` (06:37Z) and does not
> contain `ActionOrderManager.cs`; the candidate hash `2ddca348...` was
> reproduced independently here and matches agent-16 and agent-29 copies.

## Method-by-method verdicts

| method | owner lines | IL lines (RVA) | verdict |
|---|---|---|---|
| `SelectAction` | 1153-1196 | 6923-7174 (0x34050) | PASS |
| `Reload` | 1198-1210 | 7177-7234 (0x342e8) | PASS |
| `Confirm` | 1212-1316 | 7237-7976 (0x34374) | PASS |
| `GetPlayableKeys` | 1318-1331 | 7979-8098 (0x34c28) | PASS |
| `GetInfos` | 1333-1349 | 8101-8217 (0x34d68) | PASS |
| `MassageIndices` | 1351-1367 | 8220-8324 (0x34e84) | PASS (see note 6) |
| `RefreshRejectChance` | 1369-1446 | 8327-8629 | PASS with 2 disclosed HYPOTHESIS items |

### 1. SelectAction - PASS

- SRouteMassage branch (`get_IsOn` IL 7166, `OnPick(string)` IL 7161-7163),
  `list.Count >= 6 || IsRageTalking` (`get_IsRageTalking` IL 6984),
  `timeGaugeUI.Reserve` IL 7017, `selectedKeys.Add` / `orderTexts[i].SetKey`
  (`"action_" + actionKey`), `RefreshJumpColors`, `UpdateButtonStates`,
  `RefreshRejectChance`, and the `Count >= 6` hide block all match owner.
- Lost call `@180502610` (IL 7132/7149): this is the dropped
  `ActionListPanel.Instance` getter inside the null check preceding
  `ActionListPanel::Hide()` (IL 7153-7155 `ldloc 15; call Hide()`). Owner's
  `if (ActionListPanel.Instance != null) ActionListPanel.Instance.Hide();`
  (lines 1191-1194) is the consistent reconstruction; `ActionListPanel.Instance`
  and `Hide()` exist in the tree.

### 2. Reload - PASS

- `MassageTutorial.IsGuiding` (IL 7227), `ResetSelectionState`, `ClearOrderTexts`,
  `SetHighlight(-1, null)` (IL 7193-7202), `bodyPoseController != null`
  (IL 7205-7215), then `ldc.r4 0.0` + `ShowCurrentTargets(float32)` at IL
  7221-7222. Owner's `ShowCurrentTargets(0f)` (line 1207) is an exact match
  (the ILSpy no-arg rendering was a decompiler omission; the tree signature is
  `public void ShowCurrentTargets(float delay = 0f)`).

### 3. Confirm - PASS

- Rejection predicate: IL computes `loc51 = (percent < roll)` and
  `loc53 = ((percent - roll) == 0)`; then `loc31 = !loc51`, `loc54 = !loc53`,
  `loc41 = loc54 & loc31` = `(percent != roll) && (percent >= roll)` =
  `percent > roll`; `loc42 = !loc41`, `brtrue IL_03b1` skips the block when
  false (IL 7474-7518). Owner's `if (percent > roll)` (line 1240) is CORRECT;
  the ILSpy `percent < roll` rendering was inverted.
- Rejected branch assignments: `rejectIndex = infoIndex` (IL 7590-7595),
  `rageContext = massageContext` (IL 7596-7597), `keys = range`
  (IL 7598-7599), `RageReaction.RejectedPart = infos[infoIndex].part`
  (IL 7901-7903), `arg = range[range.Count - 1]` (IL 7904-7912). All match
  owner lines 1242-1256.
- Rejected log: format string and 3-arg `String::Format` at IL 7576-7582;
  `arg` is the non-boxed first operand (IL 7909-7912); the two boxed operands
  are Cpp2IL-lost (`Unknown call target operand "il2cpp_value_box"` IL 7576,
  7913). Owner passes `percent` (float) and `leftoverActionCount` (int), which
  are the only variables matching the format specifiers `{1:0.0}` and `{2}`.
- Caught branch: `SelfActions.Instance` Unity `op_Inequality` check (IL
  7604-7612), `PlanCombo(DisplayClass64_0.infos)` (IL 7619-7622);
  `num < 0` skip and `rejectIndex < 0 || num < rejectIndex` body condition
  (IL 7623-7651) match owner line 1264 exactly. `caughtIndex = num`,
  `rejectIndex = -1`, `keys = range2`, `rageContext2 = null` (loc16 = null at
  IL 7687-7696) match owner lines 1266-1275. Rejected/normal path:
  `loc16 = loc14` = `rageContext` at IL 7700-7702 / 7596-7597, matching
  `rageContext2 = rageContext` (owner line 1260).
- `SelfActions.SetComboKeys(keys)`: IL 7709-7711 uses a raw reference check
  (`ldsfld; ldc.i4.0; ceq; brtrue` IL 7929-7936), matching owner's
  `if ((object)SelfActions.Instance != null)` (line 1281) rather than Unity's
  overloaded `!=`.
- `bodyPoseController != null` Unity check IL 7716-7726; `timeGaugeUI.Commit`
  math IL 7746-7766; `HideCurrentTargets()` IL 7769-7771;
  `ActionListPanel.Instance != null` (lost getter @180502610 IL 7787-7792) ->
  `Hide()`; `uiManager.SetNextButtonLocked(true)` IL 7812-7815;
  `IsConfirming = true` IL 7819-7821; `comboStartTime = state.time`
  IL 7832-7840; `ArinRequest.Instance` raw reference check IL 7953-7960 ->
  `BeginCombo()` IL 7843-7844. All match owner lines 1281-1313.
- `SleepCutController.Instance.Refresh()`: IL 7940-7945 does a raw reference
  null check, then IL 7824-7826 loads `Instance`, loads `ldc.i4 1` and calls
  `Refresh(bool)`. Owner's `(object)SleepCutController.Instance != null` +
  `Refresh()` (lines 1303-1305) compiles to `Refresh(true)` because the tree
  signature is `public void Refresh(bool restoreTargets = true)` - semantically
  and instruction-wise identical to the IL.
- Inlined `ConfirmRoutine` construction IL 7849-7868 stores keys=loc15,
  leftoverActionCount=loc13, rejectIndex=loc12, rageContext=loc16,
  caughtIndex=loc10 into `d__69` then `StartCoroutine` (IL 7866-7868). Owner's
  call `ConfirmRoutine(keys, leftoverActionCount, rejectIndex, rageContext2,
  caughtIndex)` (line 1313) passes the same five values; the standalone factory
  stub IL 8632-8693 leaves locals `[5]`/`[6]` unassigned, which was agent-29's
  real defect #1 (fixed in `cb1c89c8...` by assigning the parameters).
- Early zero-playable path IL 7872-7886 (`ResetSelectionState`,
  `ClearOrderTexts`, `SetHighlight(-1, null)`) matches owner lines 1219-1224.

### 4. GetPlayableKeys - PASS

- `timeGaugeUI != null` guard, `CountAffordable(actionCostSeconds / 60f,
  selectedKeys.Count)` (IL 8051), else `selectedKeys.Count`,
  `selectedKeys.GetRange(0, count)` (IL 8094). Matches owner lines 1318-1331.

### 5. GetInfos - PASS

- `bodyPoseController != null` guard (IL 8130-8136), `CurrentPosePath`
  (IL 8142), foreach once over `keys` (enumerator lost at `@18101C140`,
  IL 8146/8195-8205), `MassageActionTable::Find(currentPosePath, key)`
  (IL 8151-8153) and `list.Add` when non-null (IL 8155-8176). Matches owner
  lines 1333-1349.

### 6. MassageIndices - PASS (note)

- Loop `i < infos.Count`, `info = infos[i]`, null -> break, `!info.IsSelf` ->
  `list.Add(i)` (IL 8245-8300; `get_IsSelf` IL 8271). Matches owner lines
  1351-1367.
- Note: the IL `info == null` branch targets `IL_00c1` which Cpp2IL renders as
  `newobj NullReferenceException; stloc; ldloc; ret` (same mis-rendered-throw
  pattern as `GetOrderLabel`); ILSpy renders the branch as `break`. Owner's
  `break` is the only type-sound non-throwing reading and matches the
  decompiler CFG. `infos == null` naturally NREs on `infos.Count`, matching the
  IL null check. Residual uncertainty is low and affects only defensive
  behaviour.

### 7. RefreshRejectChance - PASS with 2 HYPOTHESIS items

- Flag/allInfos logic IL 8382-8437: when `selectedKeys.Count > 0`,
  `flag2 = !MRouteMassage.IsOn` and `GetPlayableKeys()`/`GetInfos()` always run
  regardless of `IsOn`; when count == 0, `allInfos = null`, `flag2 = false`.
  Matches owner lines 1371-1390 exactly.
- `SelfActions.Instance` raw reference check (IL 8611-8618) ->
  `RefreshDetectChance(allInfos)` (IL 8434-8437); owner line 1391-1394 uses
  `(object)SelfActions.Instance != null` - exact.
- `rejectChanceText` guard, `SetActive(flag2)`, early return (IL 8442-8468);
  `MassageIndices` -> `ConvertAll` (closure `DisplayClass68_0.b__0`) ->
  `GetAwakeActions(actions, MassageStateManager.Instance.State, out awakeIndex)`
  (IL 8470-8494); percent = 0 when empty else `GetPercent(awakeActions,
  MassageStateManager.Instance.State)` (IL 8497-8523, 8620-8628);
  `LanguageManager.GetText("reject_chance_label")` (IL 8528-8530). Matches
  owner lines 1395-1419.
- **HYPOTHESIS 1** (owner lines 1420-1421): lost call `@1803EDE40` plus a
  boxed value feeding `string.Format("{0} : {1}%", text, boxed)` (IL 8531-8540).
  Owner uses `Mathf.RoundToInt(percent)`. Searching all `il\*.il.txt` for
  `1803EDE40` yields only this single note string in `ActionOrderManager.il.txt`
  line 8531; the peer DLLs on hand are the Cpp2IL dummy `Assembly-CSharp.dll`
  (3,724,800 B), not the original IL2CPP binary, so the call target cannot be
  resolved from shipped artifacts available here. Correctly flagged in-source.
- **HYPOTHESIS 2** (owner lines 1423-1439): branch structure IL 8548-8575 is
  exactly `percent < rejectChanceDangerThreshold ? (percent <
  rejectChanceWarningThreshold ? safe : warning) : red`; the `Color` loads into
  temp loc43 were lost by Cpp2IL before `Graphic::set_color`. Owner maps
  safe/warning/`Color.red`, flagged in-source. Field initializers verified
  against ctor IL 13284-13288 (`rejectChanceWarningThreshold = 40`,
  `rejectChanceDangerThreshold = 70`) and owner lines 2059-2060 match exactly,
  confirming the warning/danger ordering assumed by the branch mapping.
- Font refresh IL 8578-8598 (`GetCurrentFont`, null check, `set_font`) matches
  owner lines 1441-1445.

## Agent-29 fixes independently verified

Diff owner `2ddca348...` -> agent-29 `cb1c89c8...` changes only:

1. `ConfirmRoutine` factory (owner lines 1455-1460) stored `default` into
   `obj.rageContext` / `obj.caughtIndex`; fixed to store the `rageContext` and
   `caughtIndex` parameters. Confirmed against IL: `Confirm()`'s inlined
   construction writes real values to `d__69::rageContext` (loc16, IL 7858-7860)
   and `d__69::caughtIndex` (loc10, IL 7863-7865); `ConfirmRoutine` MoveNext
   forwards both into `DisplayClass69_0` and `AfterSequenceRoutine`. The
   standalone factory IL 8632-8693 locals `[5]`/`[6]` are unassigned Cpp2IL
   recovery artifacts. Without the fix `caughtIndex` was always 0 and
   `rageContext` always null.
2. `GetOrderLabel` (owner line 1997) `return (Text)(object)new
   NullReferenceException();` -> `throw new NullReferenceException();`. IL
   12724-12843 ends `newobj NullReferenceException::.ctor(); stloc 10; ldloc 10;
   ret` - the same mis-rendered implicit throw pattern documented for `Reset()`
   in `ActionOrderManager.il.txt` (IL 1380-1390). Returning the exception object
   would throw `InvalidCastException` at runtime.
3. Constructor comment for the four Color fields whose ctor IL leaves Color
   temp local `[3]` uninitialized (IL 13278-13306) - owner's `default` values
   retained with a HYPOTHESIS comment; initializer numbers verified above.

No other textual differences in the file (2070 -> 2078 lines: 6 code lines +
comments).

## Independent compile verification (this RDP, 2027-01-01)

Harness: `C:\taming\tools\compile_real.py`, 167 refs from `C:\taming\unityrefs\refs2`,
388 sources copied from agent-16 tree (`pull\int_a16`).

```
1) python C:\taming\tools\compile_real.py --src C:\taming\pull\int_a16 --log C:\taming\a27_r3_int.log --json C:\taming\a27_r3_int.json
   -> rc=1 sources=388 refs=167 errors=13127 files_with_errors=128 files_zero_error=260 files_zero_error_zero_markers=238
   -> total markers=26122; ActionOrderManager.cs 0 errors / 0 markers
   -> all 12 tam10 targets (AOM, CommandDefinition, MTimingBar, CommandRegistry, WomenRoomGate, DanaController, CharacterInteractionMenu, ArinIdleTalk, ConfirmWindowManager, DanaVoiceManager, OrderMenuBuilder, CommandBox): 0 errors / 0 markers

2) python C:\taming\tools\compile_real.py --src C:\taming\pull\a27_fixed_check --log C:\taming\a27_r3_fix.log --json C:\taming\a27_r3_fix.json
   (same 388 tree with ActionOrderManager.cs replaced by agent-29 fixed cb1c89c8...)
   -> rc=1 sources=388 refs=167 errors=13127 files_with_errors=128 files_zero_error=260 files_zero_error_zero_markers=238
   -> total markers=26122; ActionOrderManager.cs 0 errors / 0 markers
   -> per_code identical; per_file_errors identical after path-prefix normalization (128 entries); per_file_markers identical (388 entries)
```

`rc=1` is expected (128 other files still carry baseline errors). The fixed AOM
introduces zero new diagnostics and removes none (it was already 0/0);
regression delta = 0 on all 387 other files.

## Limitations / residual items

- Original IL2CPP binary (`GameAssembly.dll` for the Taming build) is not
  available on the inspected peers (only the Cpp2IL dummy `Assembly-CSharp.dll`
  3,724,800 B); lost-call RVAs (`@1803EDE40`, `@180502610`, `@18101C140`,
  `@180502690`, `@180502790`, `@180502810`, `@1805027D0`, `@1804E8E70`) cannot
  be binary-resolved here. Items above are documented as HYPOTHESIS where the
  value is inferred.
- Owner should push `ActionOrderManager.cs` on `origin/agent-9/tam10` with
  agent-29's fixes applied (`cb1c89c8...`), not the raw `2ddca348...` candidate
  (which still contains the two real defects). The final verification gate must
  re-run on the owner-pushed file and on the full combined tree.
