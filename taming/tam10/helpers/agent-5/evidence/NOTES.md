# tam10 helper agent-5 — ActionOrderManager.cs slice notes

## Scope and baseline

- Baseline work file: `C:\taming\work\ActionOrderManager.cs`, sha256 `EB4E7EBA13AE6ADAC04B7F63660B2B4CC96E537F6DC203B94943175163BB2695`,
  58,840 bytes, 2,289 lines (owner agent-9 work file, mtime 2027-01-01 06:32:19Z).
  - Whole file baseline: 10 errors / 49 markers (`C:\taming\c_work_a5.json`, reproduced on this RDP).
  - Baseline slice lines 1964-2289 (owner split raw lines 3326-4023): 0 errors / 0 markers.
    The 10 remaining errors are at lines 174, 177, 190, 225, 228, 340, 451, 457, 528, 1018 (all < 1964,
    owned by other helpers); the 49 markers are likewise outside this slice.
- Assigned member slice: `TryEnterSMNow`, `EnterSMNowRoutine`, `EndSession`, `EndSessionRoutine`,
  `ClearSelection`, `ResetSelectionState`, `ClearOrderTexts`, `RefreshJumpColors`, `CreateSlotLevel`,
  `CanReorder`, `SlotIndexAt`, `GetOrderLabel`, `ShowDropTarget`, `MoveSelected`, `UpdateButtonStates`, `.ctor`.
- Candidate file: `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`, sha256
  `fd996536d2e81eca4666b5ba97cc285330179990284a9119707fb2e25153b628`, 60,642 bytes, 2,298 lines
  (slice starts at line 1964 and runs to EOF).
- IL ground truth: `C:\taming\il\ActionOrderManager.il.txt` (sha256
  `0827a271d64969d6118f74b8361911c775139fb54c04dd3583abba1799ac4b80`).
- ILSpy decompilation: `C:\taming\decomp\ActionOrderManager.ilspy.cs` (sha256
  `62e94ab4326743d9843bdbd04c28a88a2ee87045b8b3520c2b6ec900c8a9aeec`).

## Changes versus baseline (all inside lines 1964+)

1. **TryEnterSMNow** (IL lines 10699-10927)
   - Replaced `!(SMMassage.Instance != null)` with `SMMassage.Instance == null` (IL_0043-005b: ldsfld
     `SMMassage.'<Instance>k__BackingField'`, UnityEngine.Object::op_Inequality with null, branch to ret).
   - Replaced `(object)SleepCutController.Instance != null` with `SleepCutController.Instance != null`
     (IL_01a8-01c5 null check; IL_01cf-01d8 calls `SleepCutController::Refresh(bool)` with `ldc.i4 1`).
     EndSession IL_0108/0169 uses the same `SleepCutController.'<Instance>k__BackingField'`.
   - Documented the three unresolved getter call sites @1805027D0 (SMMassage.Instance), @180502610
     (ActionListPanel.Instance) and @180502850 (SleepCutController.Instance) in comments without using
     the literal missing-call marker string.
   - Verified order and effects: IsConfirming (IL_0203), isEnding (IL_0005), IsRageTalking (IL_0027),
     SMMassage.Instance non-null (IL_0043), ShouldEnter (IL_006f), IsConfirming=true (IL_0095),
     ClearSelection (IL_00a1), bodyPoseController.HideCurrentTargets (IL_00ab-00df),
     ActionListPanel.Instance.Hide (IL_00fd-0137), uiManager.SetNextButtonLocked(true) (IL_0146-018c),
     SleepCutController.Instance.Refresh(true) (IL_01a8-01d8), state machine `<EnterSMNowRoutine>d__79`
     with state=0 / `<>4__this=this` / StartCoroutine (IL_022b-0252, IL_01f0-01fa).
2. **EnterSMNowRoutine / EndSessionRoutine** (IL lines 10929-10963 / 11137-11177)
   - Verified: new `<EnterSMNowRoutine>d__79` / `<EndSessionRoutine>d__81` with state=0 and `<>4__this=this`;
     EndSessionRoutine stores `delay` before returning (IL_0005-0016). Unchanged.
3. **EndSession** (IL lines 10965-11135)
   - Verified `if (!isEnding)` guard, isEnding=true, IsConfirming=true, ResetSelectionState, ClearOrderTexts,
     SetHighlight(-1, null) (IL_002c-003a; ldloca 12 is the default Nullable<Color>), bodyPoseController
     HideCurrentTargets, ActionListPanel.Instance.Hide, uiManager.SetNextButtonLocked(true),
     SleepCutController.Instance.Refresh(true), then `<EndSessionRoutine>d__81` state/this/delay and
     StartCoroutine (IL_0187-0139). Unchanged.
4. **ClearSelection** (IL 11179-11202), **ResetSelectionState** (IL 11204-11287),
   **ClearOrderTexts** (IL 11289-11368)
   - Verified: ClearSelection (ResetSelectionState, ClearOrderTexts, SetHighlight(-1, null));
     ResetSelectionState (selectedKeys.Clear inlined at IL_0005-0079, timeGaugeUI.ClearPreview if
     non-null, UpdateButtonStates, RefreshRejectChance); ClearOrderTexts (loop orderTexts, non-null ->
     SetKey("", ""), then RefreshJumpColors at IL_0077-007d). Unchanged.
5. **RefreshJumpColors** (IL lines 11370-11807)
   - Added IL mapping comments; verified early return order: `orderTextColors == null` (IL_0466-047b)
     before `SRouteMassage.IsOn` (IL_0005-0012); `infos = GetInfos(selectedKeys)` stored into
     `<RefreshJumpColors>d__85_0.infos` display-class field (IL_001c-0039); `MassageIndices(infos)`
     (IL_003e-004c); `ConvertAll((int i) => infos[i])` (IL_0055-007b; lambda b__0 at IL lines 550-576);
     loop over orderTexts.Length (IL_04ad); text = orderTexts[i] != null ? GetComponent<Text>() : null
     (IL_00a9-0124) with null skip (IL_0129-0140); `list.IndexOf(i)` (IL_0145-0152); IsJump branch with
     rejectHighlightColor (IL_0156-01c3); else orderTextColors[i] (IL_01c8-0202); `text.color = color`
     (elided set_color indirect call at IL_0207-0214); slotLevels null check (IL_0219-0262);
     flag = !MRouteMassage.IsOn && i < infos.Count && infos[i] != null && !infos[i].IsSelf
     (IL_028b-034a); `gameObject.SetActive(flag)` (IL_034f-036e);
     `text2.text = infos[i].level.ToString()` (IL_038f-03c1; field offset decimal 40 = 0x28 =
     MassageActionInfo.level, matching field order pose/part/key/level in MassageActionInfo.cs);
     `text2.color = IntensityBadge.ColorFor(infos[i].level)` (IL_03ec-0446).
   - **HYPOTHESIS (index only)**: IL_01c8-0202 loads `orderTextColors` and emits an "Unmanaged memory
     load" recovery note without a recovered element address. Index `i` is inferred from the identical
     damaged access shape at the `orderTextColors` initializer (IL_02c9-032c, where the work file line
     1300 uses `orderTextColors[i] = color`). No alternative index expression is indicated by the IL.
6. **CreateSlotLevel** (IL lines 11809-12318)
   - Added IL evidence comments; verified `new GameObject("IntensityNumber", typeof(RectTransform),
     typeof(Text), typeof(Outline))` (IL_0005-0269), `gameObject.transform as RectTransform`
     (IL_02b3-0337), `SetParent(slot, false)` (IL_033c-0349), font / fontSize = slotLevelFontSize /
     fontStyle = 1 Bold (IL_041b-0424) / alignment = 2 UpperRight (IL_0429-0432) / horizontalOverflow =
     1 Overflow / verticalOverflow = 1 Overflow (IL_043c-0453) / raycastTarget = false (IL_0475-047e),
     Outline get + effectColor/effectDistance (IL_0483-04dd), gameObject.SetActive(false) and
     return component (IL_04e7-04f9). size float = slotLevelFontSize * 1.4f at IL_038c-039a (local 21).
   - **BLOCKER (literal values only)**: IL_0352, IL_0364, IL_0371, IL_0383 and IL_03a2 all pass local 52
     (Vector2, locals declaration line 11872) to set_pivot / set_anchorMax / set_anchorMin /
     set_anchoredPosition / set_sizeDelta. Local 52 is never stored in the recovered IL, and local 21
     (`(float)slotLevelFontSize * 1.4f`) is never consumed after IL_039a. The code values
     `new Vector2(1f, 1f)` x3, `Vector2.zero`, `new Vector2(num, num)` are explicitly labelled
     HYPOTHESES in the file and are not claimed to be IL-derived.
   - **BLOCKER (literal values only)**: IL_04cc passes `ldloca 56` to `Shadow::set_effectColor(Color)`;
     local 56 is declared `object` (locals declaration line 11876) and never stored. IL_04d9 passes the
     unstored Vector2 local 52 to `Shadow::set_effectDistance(Vector2)`. Code values
     `new Color(0f, 0f, 0f, 0.85f)` and `new Vector2(1f, -1f)` are explicitly labelled HYPOTHESES.
     (The separate work-tree file IntensityBadge.cs uses the same two values, but it was neither used as
     IL ground truth nor modified.)
7. **CanReorder** (IL lines 12320-12476)
   - Verified condition order: SRouteMassage.IsOn (IL_016f), IsConfirming (IL_0005), IsRageTalking
     (IL_0026), MassageTutorial.IsGuiding (IL_003d), index < 0 (IL_0054), selectedKeys null guard
     (IL_0071-0090, Cpp2IL NRE block), index >= selectedKeys.Count returns false (IL_009a-00b4), final
     `selectedKeys.Count >= 2` (IL_00be-015a; the bitwise compare formula was evaluated for sizes
     0,1,2,3,4 -> false,false,true,true,true). Unchanged.
8. **SlotIndexAt** (IL lines 12478-12722)
   - Verified loop over orderTexts, per-element null check (IL_005b-0079), transform.parent cast to
     RectTransform (IL_00bb-013c), RectTransformUtility.RectangleContainsScreenPoint(rect,
     screenPosition, eventCamera) (IL_0177-0188), then `int num = selectedKeys.Count - 1;
     if (i >= num) return num; return i;` (IL_01c5-020b, 0263-0274), and -1 when no slot hits
     (IL_0210-021d). Unchanged.
9. **GetOrderLabel** (IL lines 12724-12843)
   - **Fixed baseline damage**: baseline contained `goto IL_00ee; return (Text)(object)new
     NullReferenceException();` (Cpp2IL mapped the implicit null-guard throw block to a returned
     exception object) plus duplicated null checks.
   - Replaced with IL-faithful logic: `if (index < 0) return null` (IL_00f0-0103 -> IL_00ee);
     `if (index >= orderTexts.Length || orderTexts[index] == null) return null` (IL_002e-0041 ->
     IL_00ee, IL_0054-007a UnityEngine.Object::op_Inequality -> IL_00ee); `return
     orderTexts[index].GetComponent<Text>()` (IL_00d3-00ed). The IL_0094/00ad guards reach the
     IL_010d NRE block, which in clean C# is the natural NullReferenceException when `orderTexts` is
     null, not a returned exception instance.
10. **ShowDropTarget** (IL lines 12845-12865)
    - Verified SetHighlight(index, null) at IL_0000-000e (`ldloca 2` where local 2 is object/default
      Nullable<Color>). Unchanged.
11. **MoveSelected** (IL lines 12867-13073)
    - Verified early returns (from == to IL_01fd; from < 0 IL_0005; to < 0 IL_0022; from >= Count
      IL_004e; to >= Count IL_0072), `item = selectedKeys[from]`, RemoveAt(from), Insert(to, item),
      loop `0..selectedKeys.Count` with orderTexts[i] != null -> SetKey("action_" + selectedKeys[i], ""),
      then RefreshJumpColors, UpdateButtonStates, RefreshRejectChance (IL_01e1-01f3). Unchanged.
12. **UpdateButtonStates** (IL lines 13075-13245)
    - Verified reloadButton != null -> interactable = selectedKeys.Count > 0 &&
      !MassageTutorial.IsGuiding (IL_002e-0093), confirmButton != null -> interactable =
      selectedKeys.Count >= 6 (IL_00d4-015e; compare formula evaluated false for sizes <= 5 and true
      for >= 6), then static event backing field non-null -> invoke (IL_0171-01a2).
    - Note: recovered IL names the field-like event backing field `SelectionChanged`; current work file
      declares `m_SelectionChanged` with custom add/remove accessors (outside this slice; left
      untouched to avoid cross-slice changes). Unchanged in this slice.
13. **.ctor** (IL lines 13247-13345)
    - Verified init order and constants: orderTexts = new LocalizedText[6], orderBackgrounds = new
      Image[6], confirmDelay = 0.3, actionCostSeconds = 40, rejectWaitSecondsPerAction = 1.5,
      rejectHighlightColor / rejectChanceSafeColor = default(Color), warning/danger thresholds = 40/70,
      rejectChanceWarningColor = default(Color), highlightFadeDuration = 0.25, slotLevelFontSize = 20,
      slotLevelOffset from `ldc.i8 3240099840` = LE bytes `00 00 20 c1 00 00 00 00` = floats
      (-10.0f, 0.0f) -> `new Vector2(-10f, 0f)`, defaultHighlightColor = default(Color),
      selectedKeys = new List<string>(), backgroundFadeRoutines = new Coroutine[6],
      highlightedIndex = -1, base MonoBehaviour ctor (IL_00eb-00f0).
    - Changed `default` to `default(Color)` (no behavior change) and added comments. Noted
      IL_0096-009f `ldc.i8 3229614080` (-4.0f) followed by `pop`: a dead literal with no field store.

## Verification

- Compile command:
  `python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\sub_a5 --log C:\taming\sub_a5.log --json C:\taming\sub_a5.json`
  - Candidate: rc=1 (expected; other files are still damaged), sources=388, refs=167, errors=13137,
    files_with_errors=129, files_zero_error=259, files_zero_error_zero_markers=237.
  - Baseline (untouched `C:\taming\work`): identical totals (13137 / 129 / 259 / 237).
  - ActionOrderManager.cs: 10 errors / 49 markers in both baseline and candidate.
  - Per-file error map and per-file marker map are identical between baseline and candidate (`{}` diffs).
  - All 10 candidate errors are at lines 174, 177, 190, 225, 228, 340, 451, 457, 528, 1018 (all
    outside this slice, which starts at line 1964). No compiler warning or error in lines >= 1964.
  - Marker scan in the slice (`//IL_`, `NoteDecompilerIssue`, missing-call marker string): 0 occurrences.
- Recursive file hash diff between `C:\taming\work` and `C:\taming\sub_a5`: only `ActionOrderManager.cs` differs.
- No DLLs, binaries or game assets are included in the commit.

## Owner work-tree drift note

While this slice was being verified, agent-9's `C:\taming\work\ActionOrderManager.cs` changed from
`EB4E7EBA13AE6ADAC04B7F63660B2B4CC96E537F6DC203B94943175163BB2695` (06:32:19Z) to
`2DDCA3487603BADE930B41941DCE8896950833ED2F05289134EF615683AC4810` (06:41:39Z). Fetching the newer
file over ssh/scp timed out (agent-9 unreachable on port 22 at that moment). This candidate is based on
`EB4E7EBA` and edits only members inside lines 1964-2298, so the owner can merge the slice members
(`TryEnterSMNow`..`.ctor`) member-by-member into the latest work file.

## Summary of hypotheses and blockers

- HYPOTHESIS: `RefreshJumpColors` fallback `orderTextColors[i]` index (strong inference from the
  parallel initializer at IL_02c9-032c; element load itself elided at IL_01e5-0202).
- BLOCKER (IL-unrecoverable literals): `CreateSlotLevel` assigns 5 Vector2 values and Outline
  effectColor/effectDistance from IL locals that are never stored (IL_0352/0364/0371/0383/03a2/04cc/04d9).
  Values are explicitly marked HYPOTHESES in code; all non-literal control flow in that method is IL-backed.
