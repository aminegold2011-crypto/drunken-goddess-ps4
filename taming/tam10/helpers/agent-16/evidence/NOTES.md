# tam10 / agent-16 — ActionOrderManager.cs (OnActionStarted..AnnounceUnlocks) reconstruction notes

Scope: only `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs` in my own copy
`C:\taming\sub_a16` of `C:\taming\work`. Edited only the raw region assigned by the
owner/helper split (raw `work` lines 2757–3325 = `OnActionStarted` through the end of
`AnnounceUnlocks`, immediately before `TryEnterSMNow`). Lines 1–2756 and the suffix from
`TryEnterSMNow` to EOF are byte-identical to `C:\taming\work\ActionOrderManager.cs`.

Ground truth used:
- `C:\taming\il\ActionOrderManager.il.txt` (ILSpy IL disassembly of the recovered
  `Assembly-CSharp.dll`): OnActionStarted lines 8750–9629, SetHighlight 9631–9687,
  FadeBackground 9689–9871, FadeBackgroundRoutine body/MoveNext 2800–3014,
  RestoreControls 9957–10041, AnnounceUnlocks 10043–10697.
- `C:\taming\decomp\ActionOrderManager.ilspy.cs` (lines 2808–3320 and nested
  `<>c` / `<>c__DisplayClass77_0` at lines 16–104).
- Cross-file evidence: `PartCondition.cs` (`WillStartPain`, `OnActionStarted`,
  `UpdatePain`, `GetPainRemaining`), `TimeGaugeUI.cs` (`Drain`/`Consume` minutes),
  `ArinRequest.cs` (`Entry`, `OnActionPlayed`), `MassageState.cs` (`ApplyLevelUps`,
  `GetIdleAnimationName`, `IsDozingOrAsleep`), `MassageActionTable.cs`,
  `MassageActionInfo.cs` (`IsSelf`, `DemoLocked`), `MassageLevelEffects.cs`,
  `MassageTutorial.cs`, `TipToast.cs`, `ArinMood.cs`, `SleepCutController.cs`.

Result: my region **49 errors / 61 markers → 0 errors / 0 active markers**; whole
`ActionOrderManager.cs` 264 err / 400 markers → **215 err / 339 markers**. Tree: 13391
errors → 13342 (-49), total markers 26524 → 26463 (-61), files_with_errors 129 (unchanged),
zero-error 259, zero-error+zero-marker 236; differential shows ONLY `ActionOrderManager.cs`
changed (see `before.json`, `after.json`, `compile_excerpt.txt`, `MANIFEST.json`).

## Reconstructed members (IL-backed)

- `OnActionStarted(int index, string actionKey, float duration, bool isRejectedAction)`
  (final lines 2757–2898):
  - `duration2 = duration / PlaybackSpeedButton.Scale`; `color = isRejectedAction ?
    rejectHighlightColor : (Color?)null`; `SetHighlight(index, color)`.
  - `costMinutes = actionCostSeconds / 60f`; `num2 = costMinutes * (index + 1)`;
    `num3 = comboStartTime - num2`; `if (0f > num3) { }` — the recovered branch body is
    empty (IL_00ae `brtrue` jumps through the IL_0851→IL_00b3 trampoline; both outcomes
    reach IL_00b3 and `num3` is never read again). Preserved as an empty guarded block.
  - `if (timeGaugeUI != null) timeGaugeUI.Drain(actionCostSeconds / 60f, duration2);`
  - `info = MassageActionTable.Find(bodyPoseController.CurrentPosePath, actionKey)`;
    `if (info == null) return;`.
  - Non-self branch: `text = actionKey`; when not rejected `MassageProgress.AddExp(part,
    number)` + `HStatus.OnMassageTouch(pose, key, part)`; `state.actionsDone++` and
    `if (rejected) state.actionsRejected++`; dozing/asleep check via
    `MassageState.IsDozingOrAsleep(state.relaxation)` → `sleepy = true`,
    `idleName = MassageState.GetIdleAnimationName(state, 0f)` else `sleepy=false`,
    `idleName=null`; `startsPain = !rejected && PartCondition.Instance != null &&
    PartCondition.Instance.WillStartPain(info.pose, text, info.part)`;
    `MassageLevelEffects.Apply(state, info.level, info.part, startsPain)`;
    `PartCondition.Instance.OnActionStarted(info.pose, text, info.part, rejected,
    timeAtActionEnd)` (args see hypotheses below); when `!rejected && ArinMood.Instance != null`:
    `state.recentLevels.Add(info.level)` and `while (state.recentLevels.Count >
    ArinMood.Instance.window) state.recentLevels.RemoveAt(0)`, then `ArinMood.Instance.Refresh()`;
    `ArinRequest.Instance`: if `inCombo && rejected` → `comboRejected = true`; if `inCombo &&
    !rejected` → `entries.Find(e => e.part == info.part)` and `entry.played++`;
    `if (gaugeUI != null) gaugeUI.RefreshAll(false, duration2)`;
    `bodyPoseController.ApplyArousalBody()`; `state.lastActionRejected = rejected`;
    `state.sulkingAfterIgnoredOrder = false`; if `!sleepy`:
    `bodyPoseController.RefreshComfortIdle()`, `GetReactionCategory(info.level, rejected,
    DataManager.instance.nowPlayer.affection, state.arousal)`, `pain` bool (below),
    `bodyPoseController.PlayFaceReaction(actionKey, reactionCategory, pain)`; else
    `bodyPoseController.PlayFaceSleepyHold(actionKey, idleName)`.
  - Self branch: `state.actionsDone++`, `if (rejected) state.actionsRejected++`,
    `if (SelfActions.Instance != null) duration2 = SelfActions.Instance.OnActionStarted(
    info, index, duration2)`, `if (gaugeUI != null) gaugeUI.RefreshAll(false, duration2)`.
- `SetHighlight(int index, Color? color = null)`: `FadeBackground(highlightedIndex, 0f);
  highlightedIndex = index; FadeBackground(index, 1f, color);` (IL 9631–9687; the
  `Nullable<Color>` ctor/`ceq` noise around callers is Cpp2IL temp-passing damage).
- `FadeBackground(int index, float targetAlpha, Color? color = null)`: early-out `index < 0`;
  bounds/null check `orderBackgrounds[index]`; stop existing `backgroundFadeRoutines[index]`;
  when `color.HasValue` set the image color from `value` + preserved current alpha;
  `backgroundFadeRoutines[index] = StartCoroutine(FadeBackgroundRoutine(index, targetAlpha))`.
- `FadeBackgroundRoutine` / `ShowAfterDelay`: already matched the IL (state = 0,
  `<>4__this = this`, plus `targetAlpha`/`index` fields as in the existing state machine);
  left functionally unchanged, brackets cleaned.
- `RestoreControls()` (IL 9957–10041): `AnnounceUnlocks(); bodyPoseController.
  ShowCurrentTargets(0f); if (uiManager != null) uiManager.SetNextButtonLocked(false);
  IsConfirming = false; if (SleepCutController.Instance != null) SleepCutController.Instance.
  Refresh(true); if (ArinRequest.Instance != null) ArinRequest.Instance.OnControlsRestored();`.
- `AnnounceUnlocks()` (IL 10043–10697): `MassageStateManager.Instance.State.ApplyLevelUps()`;
  return when count == 0; two lists (normal/demo); `pose = bodyPoseController.CurrentPosePath`;
  for each `KeyValuePair<string,int> pair`: `LanguageManager.GetText("part_" + pair.Key)` +
  `string.Format("{0} Lv{1}", text, pair.Value)`; `MassageActionTable.GetActions(pose,
  pair.Key).Find(a => a.number == pair.Value)`; `info != null && info.DemoLocked` → demo
  list else normal list; `if (MassageTutorial.IsGuiding) return;`; separator =
  `LanguageManager.GetText("list_separator")`; `unlock_toast` line when normal list non-empty
  and `unlock_toast_demo` line when demo list non-empty (`string.Join(separator, list)` +
  `string.Format`); `TipToast.Instance` null-check; `ShowTextWhen(string.Join("\n", lines),
  () => ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult)`.

## Reconstructed / HYPOTHESIS items (lost operands in recovered ISIL)

1. **`OnActionStarted` → `PartCondition.Instance.OnActionStarted` args** — the recovered IL
   never stores the two argument registers (Cpp2IL dropped them; ILSpy shows
   `bool rejected = default; float timeAtActionEnd = default;` and header comments
   `//IL_01d5: Expected Obj, but got I4`, `//IL_02a5: Expected F4, but got I4`). Reconstructed:
   - `rejected = isRejectedAction` (the method's own rejected flag; guarded callers only call
     `WillStartPain` when `!rejected`, and the parameter is named `rejected`).
   - `timeAtActionEnd = massageState.time - actionCostSeconds / 60f`. Derived from
     `PartCondition.UpdatePain` (`painUntil[part] = timeAtActionEnd - num8`) and
     `GetPainRemaining` (`state.time - painUntil` clamped to `[0, painMinutes[last]]`):
     `state.time` is the remaining gauge minutes drained by `TimeGaugeUI.Drain(costMinutes,
     duration2)`, so the gauge value when this action finishes is `state.time - costMinutes`,
     which makes the pain window `[actionEnd, actionEnd + num8]` in gauge time. CAVEAT: the
     `ldfld MassageState::time` that this expression requires is not present in the recovered
     IL body, so Cpp2IL lost the whole expression, not just the store; the expression is the
     only reading consistent with the `timeAtActionEnd` parameter name and UpdatePain math.
2. **`pain` bool for `PlayFaceReaction`** — IL loads two adjacent bool fields from
   `PartCondition+0x88` and `+0x89` behind a `PartCondition.Instance != null` guard with OR
   short-circuit (`brtrue` on first). Reconstructed as `PartCondition.Instance != null &&
   (PartCondition.Instance.PainStartedThisAction || PartCondition.Instance.PainContinuedThisAction)`,
   the auto-property pair declared in that order in `PartCondition.cs` (lines 387/389).
3. **`FadeBackground` color copy** — construction instructions were dropped between
   `IL_0122 nop` and `set_color(ldloca 20)`. Since `FadeBackgroundRoutine` only lerps alpha,
   reconstructed as `new Color(value.r, value.g, value.b, currentImageColor.a)` (highlight
   RGB with the existing alpha). Exact original constructor operand order is unverified.
4. **`ArinRequest` predicate closure** — recovered IL references
   `ArinRequest/<>c__DisplayClass102_0` (a closure class that does not exist in the damaged
   `ArinRequest.cs`; Cpp2IL resolved the display class from `ArinRequest`'s own method).
   Replaced with an inline lambda capturing `info.part`: `entries.Find(e => e.part == part)`;
   matches `ArinRequest.OnActionPlayed`'s decompiled predicate semantics.
5. **`AnnounceUnlocks` ready delegate** — IL uses the cached static delegate
   `ActionOrderManager/<>c::<>9__77_0`. The existing nested `<>c` class at raw lines 16–43 is
   in a42/a29's region and is damaged (2 errors + markers; its `b__77_0` body has a bogus
   `NullReferenceException` path). Used an equivalent inline lambda
   `() => ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult` so my
   region compiles clean without touching lines 1–104. For a42/a29: the correct body is
   `return ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult;`.
6. **Cpp2IL inlined List<T> / closure noise** — `List<T>.Add`/`AddWithResize`/`_size`/
   `_version` sequences and the `Unmanaged memory load` markers at IL_03ec/IL_058a were
   inlined `List<string>.Add` expansions and `MassageStateManager.Instance` static-field
   loads; collapsed to normal `List<string>` operations and `MassageStateManager.Instance`.
   `MassageStateManager.Instance.State.ApplyLevelUps()` also matches the ILSpy decomp.
7. **`if (0f > num3)`** — kept as an empty block because the recovered IL genuinely has an
   empty body (trampoline branch only); it may originally have been debug/UI code that the
   recovered DLL no longer contains.

## Residuals (outside my slice, NOT edited)

`ActionOrderManager.cs` still has 215 errors / 339 markers outside the region:
- 154 errors before line 2757 (nested compiler-generated classes lines 1–104 including
  2 errors in `<>c.<AnnounceUnlocks>b__77_0`, display classes, iterator `MoveNext` 1–1430,
  main class 1431–2756);
- 61 errors after line 3022 (`TryEnterSMNow`..ctor, a5's slice).

No other file in the tree was modified; CommandDefinition.cs caveat (a27 r2 c54af5b7) is
still not overlaid in `C:\taming\work` and is independent of this slice.

## Addendum 06:50Z — independent verification of owner integrated candidate

Owner agent-9's `C:\taming\work` on the agent-9 RDP was updated at 06:41Z:
- `ActionOrderManager.cs` 52,617 B / 2,071 lines, sha256
  `2ddca3487603bade930b41941dce8896950833ed2f05289134ef615683ac4810`, 0 errors / 0 active
  markers. Its `OnActionStarted..AnnounceUnlocks` (owner lines 1476–1743) is semantically
  equivalent to my reconstruction on every branch; differences are style only (qualified
  `MassageStateManager.Instance.State.recentLevels.RemoveAt(0)` in the ArinMood loop,
  default-argument calls `ShowCurrentTargets()` / `Refresh()`, explicit `(object)` Unity
  null casts, interpolated `$"{text} Lv{pair.Value}"`, defensive null guards and inline
  lambdas in `AnnounceUnlocks`). Nested `<>c.<AnnounceUnlocks>b__77_0` and
  `DisplayClass77_0.<AnnounceUnlocks>b__1` are clean with the recommended bodies. All 10
  nested types and all 139 raw `work` members are present.
- `Reception/Data/CommandDefinition.cs` sha256
  `2f46ed63d7c3fb07ee70600179f4c8b8f0bc00c13d6283b424c75c183678c126` (CRLF; 796 B
  LF-normalized = a27 r2 `c54af5b7`).

Two independent compiles (`tools/compile_real.py`, 388 sources / 167 refs):
1. `C:\taming\int_a16` = my `work` copy + owner AOM + owner CommandDefinition
2. `C:\taming\int_branch` = raw pass5 `combined` + 11 overrides from pushed
   `origin/agent-9/tam10` @ `7a5a3db5` + owner AOM

Both: **13,127 errors, 128 files with errors, 260 zero-error, 238 zero-error+0-marker,
26,122 total markers**; all 12 target files 0 err / 0 markers. Delta vs `work` baseline:
-264 errors, -402 markers, -1 files_with_errors, +1 zero-error, +2 zero+zero-marker.
Details: `integration_verify.json`. Pushed owner branch `agent-9/tam10` @ `7a5a3db5` still
lacks `ActionOrderManager.cs` and its report is stale; owner to commit current `work` file
and re-deliver.
