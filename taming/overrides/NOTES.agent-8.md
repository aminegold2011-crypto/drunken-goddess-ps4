# ArinRequest.cs — helper WIP notes (agent-8, tam09 round 2)

Candidate: `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinRequest.cs`
Harness: `C:\taming\w8` (388 sources, refs2, compile_real.py). Per-file ArinRequest
counts only; full tree measured after each batch.

## Progress (measured on full 388-source Roslyn compile)

| Snapshot | Errors | Markers | Notes |
|---|---:|---:|---|
| raw388 | 374 | 873 | 8,049 lines |
| WIP @4b858324 | 334 | 309 | prior helper WIP |
| WIP @69d3c1dc | 310 | 290 | CreateText/ClearEntries/BuildEntries + BuildMemo/RefreshMemo |
| WIP @188c6591 | 227 | 174 | 15 clean methods |
| WIP @35effa65 | 212 | 162 | CutRoutine/OnActionPlayed/RequestList/MemoResultRoutine/BuildTalkOptions/TrackPose |
| WIP @ba69210a | 206 | 152 | + UpdateIdleTalkButton, FadeTalkButton |
| @ed8e15c2 | 177 | 123 | + MemoOutRoutine.MoveNext (13e/22mk -> 0/0), TalkRoutine.MoveNext (16e/7mk -> 0/0) |
| @641b7e77 | 118 | 89 | + Generate() (33e/11mk -> 0/0), Generate(string) (20e/18mk -> 0/0), CanRepeat (6e/5mk -> 0/0) |
| this snapshot | 45 | 58 | + BuildTalkButton (73e/31mk -> 0/0); full tree 13934 -> 13605 errors |

## BuildTalkButton reconstruction (this snapshot, 73e/31mk -> 0/0)

Rewrote `BuildTalkButton` (IL 16961..18498; raw388 lines 4266..4836)
from the IL and the surrounding UI conventions. Confirmed structure:
`parent = RageReaction.Instance.arinText.transform.parent as RectTransform`
with early returns; `parent.GetComponent<Graphic>()` else add `Image`
(assign colour); `graphic.raycastTarget = true`; get/add `Button`, set
`transition = Selectable.Transition.None`, `targetGraphic = graphic`,
`interactable = false`, register `onClick` lambda
(`talkShown` -> save `Action action = onTalkClicked`, clear `onTalkClicked`,
`talkShown=false`, `talkGroup.alpha=0`, `shownTalkKey=null`,
`talkHiddenAt=Time.time`, invoke saved action); get/add `ButtonHoverScale`
(`selectable = talkButton`, `hoverScale = 1.05f`); get/add `EventTrigger`,
add two entries (`PointerEnter` sets `talkHovered=true`, `PointerExit` sets
`talkHovered=false`); create `new GameObject("TalkLabel", typeof(RectTransform),
typeof(Text), typeof(CanvasGroup))`, `SetParent(parent,false)`,
`SetAsLastSibling()`, set rect anchors/offsets, `fontSize=30`,
`fontStyle`/`color` from `RageReaction.Instance.arinText`,
`alignment=MiddleCenter`, `raycastTarget=false`; `CanvasGroup` `alpha=0`,
`blocksRaycasts=false`.

Explicit inferences (Cpp2IL-lost operands in raw388; cannot be recovered from
the recovered DLL IL):
- `Image.color` when adding the image: raw388 line 4814 had a lost Color
  operand `(Color)(&obj10)`. Reconstructed as transparent hit-area
  `new Color(0f,0f,0f,0f)` (an alpha-0 `Graphic` still receives raycasts).
- `onClick` invoke: raw388 lost the call target as `Indirect call:
  v16.invoke_impl`; the IL saves `Action action = onTalkClicked` before
  clearing the field, so restored `action?.Invoke()`.
- First `EventTrigger.Entry.eventID`: raw388 cast an unset local to
  `EventTriggerType`; paired lambda sets `talkHovered = true`, so restored
  `PointerEnter` (value 0); second entry is `PointerExit` (value 1 explicit in
  raw388 line 4507).
- RectTransform anchors/offsets: raw388 collapsed all four setters to one
  lost `Vector2` (`float num6`); restored stretch-fill (`anchorMin=zero`,
  `anchorMax=one`, `offsetMin=zero`, `offsetMax=zero`), required for the
  label to render inside the parent bubble.
- Two lost statements after `set_alignment` (`Indirect call ... Object+2A8/
  +2C8`): restored `talkLabel.color` is set from `arinText.color` above and
  `raycastTarget = false` per `CreateText` convention.

## Methods reconstructed this snapshot (from `ArinRequest.il.txt`)

- `Generate()` (IL 18648..19600; raw388 lines 5980-6259): rewritten clean.
  `DisplayClass151_0` (current/parts) + `_003CGenerate_003Eb__0`. Flow:
  `BodyPose` null/text null -> false; `text = PoseGroup(current)` (`"2-*"` -> `"2"`);
  `poseOrder = false`; if `fixedOrder == null && trackedPose != null && trackedPose != "3"`
  and `MassageStateManager.Instance.State` non-null: elapsed = `(poseEnterTime -
  State.time) * 60f` vs `poseBudget * 60f - 0.5f` (same expression as `PoseOrderDue`),
  when due: `ClearEntries(); entries.Add(new Entry{part="pose",wanted=1});
  BuildEntries(); requestPose=text; poseOrder=true; return true;`.
  `fixedOrder` branch: local copy, `fixedOrder = null`, `parts =
  GetParts(current)`, predicate `parts != null && parts.Contains(o.part) &&
  HasUnlockedAction(current, o.part)`, on TrueForAll add each `(part,count)` as
  Entry, BuildEntries, requestPose=text, true. Candidate pose list: text=="2" ->
  {"2-1","2-2"}, else {current}; `repeatOrder` branch: local copy, `repeatOrder=null`,
  `CanRepeat(order, poses)` -> same Entry build/true; if `poses.Count == 2 &&
  Random.value < 0.5f` Reverse; foreach pose `Generate(pose)` -> requestPose=text,
  true; else false. Raw's `goto IL_0858; throw new NullReferenceException()` failure
  merge paths are restored as `return false` (same Cpp2IL artifact as clean
  `WillJudge`); the raw `CanRepeat(repeatOrder, ...)` after nulling is restored to
  the local-copy form (raw IL kept the local; Cpp2IL lost the alias).
- `Generate(string pose)` (IL 19603..20577; raw388 lines 6261-6610): build
  `dictionary` part -> `MildestUnlocked(pose, part)` skipping `PartCondition.Instance.IsInPain(part)`
  and null infos. Then `ActionOrderManager.Instance != null`,
  `minutesPerAction = actionCostSeconds / 60f`, `MassageStateManager.Instance.State != null`:
  - `float num6 = State.time / minutesPerAction; num7 = num6 + 0.001f; if (!(6f > num7))`
    (IL `ldc.i4.0 / num3` lost operand `[v717 @ rcx_v10 (System.String)+18]` is
    `MassageState.time` at MassageState+0x18 - same field as PoseOrderDue/TrackPose;
    requires enough remaining time for a 6-action order, matching the 6 total actions
    built below and `ActionOrderManager.IsFull` `SelectedCount >= 6`).
  - `num10 = Math.Ceiling(6f / countPerPartMax)` (`[v1056 @ stack_8 (System.Object)+24]`
    = ArinRequest+0x24 = countPerPartMax; layout from +0x20=partsMax, +0x24=countPerPartMax,
    +0x28=maxRejectChance, +0x50/0x54=memoPosition, +0xB0=entries, checked against
    `this @ rcx+54` -> memoPosition.y and `maxRejectChance` tooltip). Require
    `dictionary.Count >= num10`.
  - Up to 12 attempts: `DisplayClass152_0` order map; keys sorted by weight
    (`IsStiff(key) ? 0f : 1f` + `Random.value * 0.9f`) via
    `_003CGenerate_003Eb__0`; pick count `Random.Range((int)num10, Math.Min(partsMax,
    keys.Count) + 1)` (`+20` = partsMax); first `num14` keys as Entry wanted=1;
    remaining `6 - num14` increments on `list2.FindAll(e => e != null && e.wanted <
    countPerPartMax)` random pick; build `list4` of `dictionary[entry.part]` repeated
    `entry.wanted` times (`[v1262 @ stack_-98 (System.String)+18]` = Entry+0x18 =
    wanted); `percent = MassageRejection.GetPercent(list4, State)`; if
    `percent > maxRejectChance` (`+28` = ArinRequest+0x28) retry; else `ClearEntries();
    entries.AddRange(list2); BuildEntries(); return true;`.
- `CanRepeat(order, poses)` (IL 20580..20842; raw388 lines 6612-6705): same time
  guard as Generate(string): `State.time / minutesPerAction + 0.001f >= 6f`
  (`[v90 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+18]` = MassageState.time
  +0x18); then for each pose in `poses`: `DisplayClass153_0` (pose, parts =
  `GetParts(pose)`), `order.TrueForAll(locals._003CCanRepeat_003Eb__0)` ->
  returns true on first pose whose parts all pass the predicate
  (`parts != null && parts.Contains(o.part) && !(PartCondition.Instance != null &&
  PartCondition.Instance.IsInPain(o.part)) && MildestUnlocked(pose, o.part) != null`,
  clean display-class method already used).

## Methods reconstructed this snapshot (from `ArinRequest.il.txt`)

- `_003CMemoOutRoutine_003Ed__176.MoveNext` (IL lines 4554..5159; class fields
  `memo` RectTransform, `memoGroup` CanvasGroup, `dimRoutine` Coroutine,
  `active` bool, `<obeyed>5__4` bool, `<start>5__2` float, `<t>5__3` float):
  rewritten state machine states 0..3. Initial guard: `_003C_003E4__this == null`,
  `memo == null`, `memo.gameObject == null || !memo.gameObject.activeSelf` -> return
  false. `obeyed` -> pop phase with `<t>` = 0; else fade phase. Pop: while
  `<t> < 0.2f` `vector = Vector3.one * Mathf.Sin(t / 0.2f * PI);
  memo.localScale = vector; yield null`, then `memo.localScale = vector;
  yield WaitForSeconds(0.5f)` (`ldc.r4 0.5` in IL), then fade. Fade: stop
  `dimRoutine` if non-null, `<start> = memoGroup.alpha`, `<t> = 0`;
  while `<t> < 0.35f` (IL `ldc.r4 0.35`): if `active` return false; `num = t/0.35f`
  clamped to [0,1] (IL `0f > num`, `num > 1f` branches); `memoGroup.alpha =
  (0f - start) * num + start` (lerp, IL `sub`/`mul`/`add`); yield null; then if
  `active` return false; `memoGroup.alpha = 0f`;
  `memo.gameObject.SetActive(false)`; return false. The `Vector3.one *
  Mathf.Sin(x * PI)` pop curve is the minimal evidence-consistent reading of the
  IL (lost call `@1803B1560` + `Il2CppClass<Vector3>+B8`; same pattern as clean
  `TimeGaugeUI.ShakeRoutine` reconstruction `Mathf.Sin(t * 70f) * amp * decay`),
  and `localScale` assignment `(Vector3)(&vector)` IL matches the local struct;
  documented as inference for the lost callee.
- `_003CTalkRoutine_003Ed__142.MoveNext` (IL lines 9130..9660; fields
  `<options>5__2` List<(string key, Func<IEnumerator> run)>,
  `<rage>5__3` RageReaction): states 0..2. State 0: `options =
  BuildTalkOptions(); rage = RageReaction.Instance;` if `options.Count > 0 &&
  rage != null`: build `List<string>` of `LanguageManager.GetText(option.key)`
  for each option, append `LanguageManager.GetText("talk_choice_close")`,
  `_current = rage.AskChoicesText(list, null)` (IL `ldnull` second arg),
  state=1. State 1: if `rage.LastChoiceIndex < 0` goto Finish; if
  `LastChoiceIndex >= options.Count` goto Finish; `run = options[idx].run`;
  `_current = run(); state=2`. State 2 -> Finish; Finish: `flowRoutine = null`;
  return false. Removed 16 errors + 7 markers (`List` internals
  `_size/_items/_version/AddWithResize` + tuple cast placeholders replaced with
  normal List ops from IL `get_Count`/`get_Item`/`Add`/`ldfld Count`).

## Methods reconstructed this snapshot (from `ArinRequest.il.txt`)

- `UpdateIdleTalkButton` (IL lines 15846..16185 + lambda IL 25094..25127):
  condition `flowRoutine == null && !IsSaying && CanIssue() && (uiManager == null ||
  !uiManager.IsChangingPose) && RageReaction.Instance != null &&
  RageReaction.Instance.arinText != null &&
  string.IsNullOrEmpty(RageReaction.Instance.arinText.text) &&
  BuildTalkOptions().Count > 0`; then if !talkShown build lambda
  `() => Restart(new TalkRoutine(0){this})`, ensure talkButton via BuildTalkButton,
  if talkButton != null set talkKey/onTalkClicked/talkShown/idleTalkShown; else if
  idleTalkShown clear talkShown/onTalkClicked. Note: `list.Count > 0` sense is
  inferred from the Cpp2IL lifted flag pattern (xor/and/clt/clt/ceq on `_size`).
- `FadeTalkButton` (IL lines 16421..16958): existing raw already had the outline but
  with lifted `Mathf.MoveTowards` arithmetic (`Unmanaged memory load [181F44CD0]`
  marker + `obj & 0` + Unsafe.As compares). Rewrote as two explicit
  `if (!(step < Mathf.Abs(diff))) target else sign*step+current` blocks (the IL
  inlines the sign/step/min arithmetic of MoveTowards; no call opcode exists),
  and final `talkButton.interactable = text != null && shownTalkKey == text;`.
  Removed 2 markers, 1 CS0019 + 1 CS1510.

## Methods reconstructed this snapshot (from `ArinRequest.il.txt`)

- `_003CCutRoutine_003Ed__135.MoveNext`: state machine rewritten (states 0..3).
  Removed 5 markers (Method not found @180512670, Unmanaged memory load
  [v121 @ rax_v39+20], 2x il2cpp_value_box). `Session.arousal < hushHighArousal`
  from MassageState field layout (+0x20 = arousal) + tooltip; `request_cut_{choice}_{arg}`
  and `request_cut_player_{choice}` boxed ints restored from IL `Format` args.
- `OnActionPlayed`: fixed mangled `inCombo & rejected` -> `if (inCombo && rejected)`;
  Predicate<Entry> lambda cast fixed (display class `<OnActionPlayed>b__0` IL).
- `RequestList`: `entries.ConvertAll(Converter<Entry,string>)` using `_003C_003Ec.<RequestList>b__156_0`,
  `List<string>` Count/indexer/RemoveAt restored (IL `get_Item`/`RemoveAt`).
- `_003CMemoResultRoutine_003Ed__175.MoveNext`: state dispatch rewritten (states 0..4:
  MemoOutRoutine(false) -> poll dimRoutine -> WaitForSeconds(0.35) -> if(!active)
  MemoOutRoutine(obeyed) -> IsShowingResult=false).
- `BuildTalkOptions`: clean version — `talk_choice_hush` when active&&!inCombo,
  `talk_choice_resume` ResumeRoutine when hushed, PoseResumeRoutine when
  active&&poseOrder&&poseOrderNagged (IL branches 15643..15824).
- `TrackPose`: removed 7 markers. [1829A6F9A] is a metadata literal load (dead guard).
  Both `Method not found @180512670` + load at `+18` on MassageState = `Session.time`
  (MassageState layout: 0x14 totalTime, 0x18 time; PoseOrderDue uses
  `poseEnterTime - State.time`). `poseBudget = Session.time / parts` (1->3, 2->2, else 1).

## Still blocked / not done (measured on the current candidate, 45e/58mk)

- `LateUpdate` (42e/7mk): Cpp2IL pseudo-IL has lost struct operands
  (`&num17..20`), a lost native call `@18101C140`, lost `memoPosition`
  components, and `Unsafe.As`-style lifted comparisons; several control-flow
  merges throw artificial `NullReferenceException`s. Reconstructing it exactly
  requires recovering the lost native callee/operands, so it is left untouched
  rather than guessed. `SubPoseTogglePill.All`, `SubPoseTogglePill.OwnerVisible`,
  `Transform.TransformPoint/InverseTransformPoint`, and the final
  `memo.anchoredPosition` assignment are visible in the IL, but the numeric
  expressions are not reliably recoverable.
- `CanIssue` (0e/20mk), `CancelForNext` (0e/6mk), `OnControlsRestored` (0e/6mk):
  compile but contain `NoteDecompilerIssue` markers for lost members/calls.
- `MoveNext` iterator state machines: `MoveNext@2068` 0e/5mk, `MoveNext@312`
  0e/5mk, `MoveNext@2544` 0e/2mk, `MoveNext@991` 0e/2mk, `MoveNext@1575` 0e/1mk,
  `MoveNext@1819` 0e/1mk, `MoveNext@2323` 0e/1mk, `MoveNext@1168` 1e/0mk,
  `MoveNext@623` 2e/2mk.
- `_003CIssueRoutine_003Ed__122.MoveNext` switch jump table and
  `_003CMemoInRoutine_003Ed__174.MoveNext` struct initializers remain lost in
  the recovered IL (see prior notes above).
