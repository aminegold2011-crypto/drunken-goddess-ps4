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
| this snapshot | 177 | 123 | + MemoOutRoutine.MoveNext (13e/22mk -> 0/0), TalkRoutine.MoveNext (16e/7mk -> 0/0) |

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

## Still blocked / not done (visible markers)

- `_003CIssueRoutine_003Ed__122.MoveNext` is an unrecovered switch jump table
  (Cpp2IL: "Indirect jump ... v54 @ rcx_v3", whole body lost; only markers remain).
- `_003CMemoInRoutine_003Ed__174.MoveNext`: localScale/anchoredPosition struct
  initializers were lost by Cpp2IL (`object obj = default; ... (Vector3)(&obj)`);
  cannot invent the pop-in scale/offset values. 1 error remains.
- MemoOutRoutine, LateUpdate, BuildTalkButton, Generate, CanRepeat, TalkRoutine,
  GreetingRoutine, UpdateIdleTalkButton, FadeTalkButton/ShowTalkButton, CanIssue,
  NagBeforeCombo, ResumeRoutine, SayOrder, SayParts, StartFace, CanIssue markers.
