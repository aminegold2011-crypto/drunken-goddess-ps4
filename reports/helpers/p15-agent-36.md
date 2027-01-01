# p15 — agent-36 helper: T12 `SuggestChangeRules` guard decode + Q8 ending native wrappers

## Summary

Independent helper slice on `p15` ("Replace clean-room bar rules/state machine with exact
recovered logic"), branch `agent-36/help-p15` based on `origin/agent-20/p15` @ `edf747b`.
No owner files, other helpers' files, or original game files were modified or committed.

Delivered two non-overlapping reverse-engineering slices:

1. **T12 (`GA_MainGameState_SuggestChangeRules`) fully decoded from the Kismet bytecode**
   (StateProbe `dgps4.state_probe/1` dump of the cooked asset; 28 exports, 26 functions
   including `ExecuteUbergraph`, 224 ubergraph expressions). Complete 25-callable entry
   table, 22 jump/push edges, 68 expression anchors, 46 token offset tables, predicate and
   branch bodies, UI delay chain, control bindings, Accept/Change/OnEndAbility flows and
   the single post-suggestion `ResetFamRuleGauge -> TransitionToNextState` delay chain.
   This supersedes the earlier `confirmed_call_partial_guard` status for T12 and corrects
   the T13 "main path idle" interpretation: the Idle animation is the predicate-FALSE
   skip/no-suggestion branch.
2. **Q8 ending command wrappers** `BCS_ChobiCommand_ShowEnding`, `_HideEnding`,
   `_AchieveEnding` decoded from the shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
   sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B):
   vtable slot-84 dispatch, property offsets/defaults, Show/Hide wait-binding and callback
   plumbing, widget show/hide core calls, AchieveEnding subsystem/entry scan and progress
   call, and class reflection records.

Both slices are backed by a deterministic, stdlib-only probe/verifier:
`tools/gameplay/p15_agent36_t12_ending_probe.py` and derived evidence
`analysis/gameplay/p15_agent36_t12_q8_evidence.json` (no raw exe/asset bytes are committed;
only addresses, hashes, small instruction anchor bytes and derived metadata).

## Findings

### T12 — function entry table (Kismet, confirmed)

Every function export except the `ExecuteUbergraph_*` export was read; 25 exports carry a
`Parameters=[EX_IntConst(Value=NNNN)]` entry and one (`ExecuteUbergraph`) has 224
expressions. Function export names, entry offsets and at-entry Kismet kinds:

```text
#  name                                            entry  at-entry kind / jump
01 Accept                                           5298  EX_Jump -> 1340
02 Change                                           5293  EX_Jump -> 3395
04 K2_ActivateAbility                               5906  EX_Jump -> 5673
05 K2_OnEndAbility                                  5901  EX_Jump -> 4911
06 On Accept Slow                                   5828  EX_Context (Remove WB_Choise)
07 On Pressed Right Fast                            5323  EX_SetArray (GetAllWidgetsOfClass)
08 OnAborted_5A11...                                5233  EX_LetObj (no ubergraph body)
09 OnCompleted_5A11...                              5253  EX_LetObj (no ubergraph body)
10 OnFailed_5A11...                                 5213  EX_LetObj (no ubergraph body)
11 OnFinish_347A...                                  935  EX_PushExecutionFlow -> 1257
12 OnFinish_8EAE...                                 5303  EX_Jump -> 1502
13 OnFinish_A5D0...                                 5912  EX_Jump -> 3910
14 OnFinish_E1EB...                                 5917  EX_Jump -> 5478
15 OnFinished_9BAB...                               2639  EX_PopExecutionFlow
16 OnFinished_AE9C...                               1637  EX_PushExecutionFlow -> 477
17 OnFinished_FFB9...                               2115  EX_PopExecutionFlow
18 OnPlayed_9BAB...                                 2640  EX_PopExecutionFlow
19 OnPlayed_AE9C...                                 2113  EX_PopExecutionFlow
20 OnPlayed_FFB9...                                 2116  EX_PushExecutionFlow -> 277
21 OnPressedRightFast_Event                         5911  EX_PopExecutionFlow
22 OnResumed_9BAB...                                2638  EX_PopExecutionFlow
23 OnResumed_AE9C...                                1636  EX_PopExecutionFlow
24 OnResumed_FFB9...                                2114  EX_PopExecutionFlow
25 OnStarted_5A11...                                5273  EX_LetObj (no ubergraph body)
26 Suggest Rule                                     5823  EX_Jump -> 5308
```

The four `5A11` functions (`OnStarted/OnCompleted/OnAborted/OnFailed`) are
4-expression no-entry stubs with no ubergraph body (BlueprintImplementableEvent no-ops).
`OnFinished_9BAB`/`OnPlayed_9BAB`/`OnResumed_9BAB` and the `AE9C`/`FFB9` pop entries are
pop-only continuations.

### T12 — predicate and branch flow (confirmed from Kismet)

- `K2_ActivateAbility` @5906 -> `Jump 5673`; @5673 `GetWorldSubsystem(BCS_MainGameSubsystem)`;
  @5703 `BCS_MainGameSubsystem::IsFamRuleGaugeFull()` (bool); @5745
  `BooleanOR(CallFunc_IsFamRuleGaugeFull_ReturnValue, this.ForceSuggest)`;
  @5783 `EX_JumpIfNot -> 2641` when FALSE.
- **Predicate FALSE** (gauge not full AND `ForceSuggest` false): @2641
  `PlayFamAnimaiton(Bacchus.Anim.Fam.MainGame.Idle, 0)`, bind `OnPlayed/OnFinished/OnResumed_9BAB`
  (pop-only), `ReadyForActivation`, then @2961 `TransitionToNextState` -> pop. This is the
  skip/no-suggestion branch; it does **not** call `Suggest Rule`, glow, UI, or
  `ResetFamRuleGauge`. The T13 "main path idle" label is therefore a misreading: Idle is
  the predicate-FALSE branch.
- **Predicate TRUE**: @5797 `BCS_FamRuleUILibrary::BeginFamTrickSuggestGlow()`; @5808
  local virtual function `Suggest Rule` (entry 5823 -> `Jump 5308`; @5308
  `PushExecutionFlow 5318`, @5313 `Jump 2972`).
  - `Suggest Rule` body: @2972 `GetWorldSubsystem(BCS_MainGameSubsystem)` -> @3002
    `SelectRandomFamSkillItem()` stored in `this.Fam Skill Data` -> @3093
    `BCS_PlayerProgressSubsystem::MarkFamRuleSuggestSeen()` into `IsFirst` -> @3172
    `GetSuggestedFamSkillPartnerID()` -> MakeMap Bools `{IsFirst}` + Ints
    `{FamSkillID = this.Fam Skill Data.SkillItemID, PartnerFamSkillID}` -> @3354
    `CBS_ScriptLibrary::RunScript(CS_Battle_FamRule_Suggest, null, args)` -> @3394
    `PopExecutionFlow` (resumes 5318) -> @5318 `Jump 2321` -> @2321
    `PlayFamAnimaiton(Bacchus.Anim.Fam.MainGame.Suggest, 0)`, bind
    `OnPlayed_FFB9/OnFinished_FFB9/OnResumed_FFB9`, @2605 `ReadyForActivation`.
- **Played/Suggest UI chain** (`OnPlayed_FFB9` entry 2116 -> `Push 277`):
  - @2121 `GetFamTrickSuggestUIDelay(0.2)` -> `AbilityTask_WaitDelay::WaitDelay` ->
    `OnFinish_E1EB` (entry 5917 -> `Jump 5478`): @5478
    `WidgetBlueprintLibrary::Create(WB_MainGame_SuggestFamRule_C)`,
    `SetObjectPropertyByName("Skill Item Data", this.Fam Skill Data)`,
    `this.WB_Skill = widget`, `AddToPlayerScreen(0)`, @5638
    `ShowSuggestPartnerDialog(widget, 244.0)`.
  - @277 `GetFamTrickSuggestUIDelay(0.4)` -> `WaitDelay` -> `OnFinish_A5D0`
    (entry 5912 -> `Jump 3910`): if `IsValid(this.WB_Choise)` -> pop (early return);
    otherwise create `WB_Choise_C`; @4007 `SetTextPropertyByName("Text_Left",
    SYS_05BTN_ING_050)`; @4119 `SetTextPropertyByName("Text_Right", SYS_05BTN_ING_051)`;
    @4231 `SetBoolPropertyByName("IsNoLoop", true)`; `WB_Choise = widget`;
    `WB_Choise.MuteLeftHandSE = true`;
    `WB_Choise.Update Use Money Count(GetFamRuleChangeCost())`; `AddToPlayerScreen(0)`.
  - Control bindings in `OnFinish_A5D0`: @4498/@4521 `OnPressedLeft -> Change`; @4562/@4585
    `OnPressedRightFast -> Accept`; @4626/@4649 `OnPressedRight -> On Accept Slow`;
    push 4691: `GetAllWidgetsOfClass(WB_MainGame_C)` -> `Array_Get(0)` -> local virtual
    `Pop Coin UI`; push 4846: bind `OnPressedRightFast -> On Pressed Right Fast`
    (entry 5323 `EX_SetArray`: `GetAllWidgetsOfClass(WB_MainGame_C)` -> `Array_Get(0)` ->
    `Pop Coin UI`). Two separate `OnPressedRightFast` bind sites (@4562 macro target
    `Accept`, @4846 macro target `On Pressed Right Fast`) are present in the Kismet.
- **Accept** entry 5298 -> `Jump 1340`: @1340 `AbilityTask_WaitDelay::WaitDelay(0.5)` ->
  `OnFinish_347A` (entry 935 -> `Push 1257`): @940
  `PlayFamAnimaiton(Bacchus.Anim.Fam.MainGame.Suggest.Yes, 0)`, bind
  `OnPlayed/OnFinished/OnResumed_AE9C`, `ReadyForActivation`; @1257
  `GetWorldSubsystem(BCS_MainGameSubsystem)` -> @1287 `.ApplyFamSkill(this.Fam Skill Data)`
  -> @1328 `PlayFamTrickActivateGlow`.
- **OnFinished_AE9C** entry 1637 -> `Push 477`; body @1740
  `CBS_AsyncAction_RunScript::RunScriptAsync(CS_Battle_FamRule_CutIn)` (empty maps), bind
  `OnStarted/OnCompleted/OnAborted/OnFailed_5A11` (no-op stubs), @2076 `Activate()`,
  `PopExecutionFlow` -> @477: `WaitDelay(0.9)`; @503 `IsValid`; @532
  `JumpIfNot -> 642`; @546 bind `OnFinish_8EAE`; @569 `AddMulticastDelegate`; @610
  `ReadyForActivation`; @642 `GetWorldSubsystem(BCS_MainGameSubsystem).Board` cast to
  `BP_Board_C`; on success `Map_Find(SkillDataMap, Fam Skill Data, out=true)` and
  `Board."Change Rule Icon Right"(Fam Skill Data)`. Note: @642 executes immediately after
  launching the 0.9 s timer, not after the timer fires; the timer completion runs
  `OnFinish_8EAE`.
- **OnFinish_8EAE** entry 5303 -> `Jump 1502` (the only path from the suggestion flow to
  `ResetFamRuleGauge` / `TransitionToNextState`):
  - @1502 `Multiply_DoubleDouble(0.041667, 4)` = 0.166668 -> @1577
    `KismetSystemLibrary::Delay(duration, LatentActionInfo SkipOffset=15)`
  - resume @15 `Multiply_DoubleDouble(2, 0.041667)` = 0.083334 -> @90
    `KismetSystemLibrary::Delay(duration, SkipOffset=149)`
  - resume @149 `LowEntryExtendedStandardLibrary::DelayFrames(2, SkipOffset=204)`
  - resume @204 `GetWorldSubsystem(BCS_MainGameSubsystem)` -> @234
    `BCS_MainGameSubsystem::ResetFamRuleGauge()` -> @266
    `BCS_MainGameStateAbility::TransitionToNextState()` -> @276 `PopExecutionFlow`.
  - Fast path: Accept -> WaitDelay(0.5) -> Suggest.Yes anim -> OnFinished_AE9C ->
    RunScriptAsync(CutIn) + WaitDelay(0.9) -> OnFinish_8EAE -> 0.166668 s -> 0.083334 s ->
    2 frames -> ResetFamRuleGauge -> TransitionToNextState.
- **Change** entry 5293 -> `Jump 3395`: @3425 `PayFamRuleChangeCost()` (return stored in
  `CallFunc_PayFamRuleChangeCost_ReturnValue`; no other consumer found in the ubergraph);
  @3505/@3555 `GetFamRuleChangeCost()` ->
  `WB_Choise.Update Use Money Count(cost)`; @3710 `GetCoin()`; @3760
  `Less_IntInt(GetCoin, GetFamRuleChangeCost)`; @3798 `JumpIfNot -> 3848`; when coin <
  cost @3812 `WB_Choise."Disable Press Left"()`; @3848 `WB_Skill.RemoveFromParent()`;
  @3884 `BCS_FamRuleUILibrary::NotifyFamTrickSuggestChanged()`; local virtual `Suggest Rule`
  (re-rolls a new skill/partner and replays the Suggest animation).
- **On Accept Slow** entry 5828 (`EX_Context`): @5828 `WB_Choise.RemoveFromParent()`;
  @5864 `WB_Skill.RemoveFromParent()`; pop.
- **K2_OnEndAbility** entry 5901 -> `Jump 4911`: @4941
  `BCS_MainGameSubsystem::AddCurrentTurn(1)`; @5008
  `BCS_GlobalAbilitySystem::SendGameplayEventToAll(EventData{EventTag =
  Bacchus.Event.CoolOff.Finish})`; @5201
  `BCS_FamRuleUILibrary::EndFamTrickSuggestGlow()`.

### Q8 — ending native command wrappers (confirmed from shipping exe)

**Dispatch.** Exec dispatch is vtable **slot 84** (index 84, byte offset `0x2a0`), `rcx =
command object`, bool return in `al`. Base `BCS_ChobiCommand` (registration
`0x144cbeda0`, vtable `0x14785dfa8`) inherits `CBS_Command` slot-84 body `0x144486700`
(returns true). Overrides and wait-notifier:

| Class | exec VA | vtable | slot-84 entry | wait-complete |
|---|---|---|---|---|
| `BCS_ChobiCommand_ShowEnding` | `0x144d86610` | `0x147881858` | `0x2a0` | callback `0x144d86940` -> `0x144d56700` |
| `BCS_ChobiCommand_HideEnding` | `0x144d7f010` | `0x147865fc0` | `0x2a0` | callback `0x144d7f1f0` -> `0x144d56700` |
| `BCS_ChobiCommand_AchieveEnding` | `0x144d72190` | `0x14785e2c8` | `0x2a0` | none |

`BCS_ChobiCommand` slot 85 overrides base (`0x144d563a0`), slot 92 wait notifier
`0x144d56700`. All three ending wrappers return `bool`; Show/Hide return `true` only when
the wait binding is installed, AchieveEnding always returns `false`.

**Property layouts and defaults (ctors).**

`BCS_ChobiCommand_ShowEnding` — reg `0x144cd3a70` (221 B), slot `0x148afb028`, record file
offset `0x7866850`, ctor `0x144d86520`:

| Offset | Property | Type | Default | Notes |
|---|---|---|---|---|
| `+0x98` | `Image` | `InstancedStruct` (16 B) | empty | resolved by `0x144484390(&Image, this, UTexture2D::StaticClass 0x142f1e400)` (impl `0x144484570`); result must be non-null and pass Texture2D class check |
| `+0xa8` | `Heading` | `FText` (16 B) | empty | passed by pointer to widget show |
| `+0xb8` | `Voice` | `FText` (16 B) | empty | passed by pointer |
| `+0xc8` | `Name` | `FText` (16 B) | empty | passed by pointer |
| `+0xd8` | `FadeSeconds` | float | `0.5` (`0x3f000000`) | ctor store at `0x144d8656a` |
| `+0xdc` | `Layout` | enum byte | `0` | `EBCS_EndingLayout` |
| `+0xe0` | `Zoom` | float | `1.0` (`0x3f800000`) | |
| `+0xe4` | `FocusX` | float | `0.5` | converted to double via `cvtps2pd` at `0x144d86869` with `FocusY` |
| `+0xe8` | `FocusY` | float | `0.5` | |
| `+0xec` | `Wait` | bool | `true` | |
| `+0xf0` | `ActiveWidget` | object ptr | null | bound widget while waiting |
| `+0xf8` | wait delegate handle (private, not reflected) | qword | 0 | |

Exec flow: (1) if `ActiveWidget` and handle are set, unbind
`0x141176cc0(ActiveWidget+0x380, handle)`, zero both; (2) resolve `Image` texture, return
false on failure; (3) widget lookup: settings singleton `0x144cee190` (+0x118 lazy init via
`0x1413ee610`), key built by `0x144b64f60([singleton+0x118]+0x388)`, widget lookup by name
`0x144d61f60(out, key, "ShowEnding")`, must be a `UserWidget` (`0x143dbe0a0`); (4) world =
`this->vtable[0x170]` GetWorld, look up/create (`0x144d61d40` with weak ref; fallback
`0x144d61c90` + `0x143dc4f40(widget, 0)`), must be `BCS_EndingWidget`
(`0x144ce8290`); (5) call widget show `0x144d99e70(widget, texture, &Heading[+0xa8],
&Voice[+0xb8], &Name[+0xc8], FadeSeconds[+0xd8], (u8)Layout[+0xdc], Zoom[+0xe0],
&(double pair from [+0xe4]/[+0xe8]))` — direct rel32 call at `0x144d868c4`; (6) wait:
if `Wait[+0xec]==0` return false; if widget instant flag `[widget+0x3b4]!=0` return false;
else `ActiveWidget[+0xf0]=widget`, `0x144d563d0(this, 0.0)`, create delegate binding
`0x144485b40(widget+0x380, &handle, this, 0x144d86940)`, store handle `[+0xf8]`, return
true; (7) callback `0x144d86940`: if both set unbind `0x141176cc0`, zero both, tail-jump
`0x144d56700` (wait-complete notifier).

`BCS_ChobiCommand_HideEnding` — reg `0x144cc3ac0` (221 B), slot `0x148afa530`, record
`0x7849400`, ctor `0x144d7ef80`:

| Offset | Property | Type | Default | Notes |
|---|---|---|---|---|
| `+0x98` | `FadeSeconds` | float | `0.0` | passed in `xmm1` at `0x144d7f16a` |
| `+0x9c` | `KeepBackSeconds` | float | `0.0` | passed in `xmm2` at `0x144d7f15f` |
| `+0xa0` | `Wait` | bool | `true` | |
| `+0xa8` | `ActiveWidget` | object ptr | null | |
| `+0xb0` | wait delegate handle (private) | qword | 0 | |

Exec flow: clear prior binding; widget lookup requires `[singleton+0x118]` and
`[singleton+0x118+0x390]` non-null, lookup name `"HideEnding"`, must be `UserWidget`;
world lookup (no creation fallback) must resolve to `BCS_EndingWidget`; call
`0x144d99770(widget, FadeSeconds[+0x98], KeepBackSeconds[+0x9c])` (direct call at
`0x144d7f172`); wait predicate same as Show (`Wait != 0 && [widget+0x3b4]==0`), bind
callback `0x144d7f1f0` at `0x144d7f1c2`, handle `[+0xb0]`; callback clears and tail-jumps
`0x144d56700`. With default `FadeSeconds=0` the widget hide is instant (`[widget+0x3b4]=1`)
so the default HideEnding returns false.

`BCS_ChobiCommand_AchieveEnding` — reg `0x144cbf500` (221 B), slot `0x148af9f00`, record
`0x783fce8`, ctor `0x144d72160`:

| Offset | Property | Type | Default |
|---|---|---|---|
| `+0x98` | `EndingID` | int32 | `0` (ctor `0x144d72175`) |

Exec flow: `this->GetWorld()` via vtable `[0x170]` (call site `0x144d721ae`); game
instance `[world+0x228]`; subsystem collection `[gameInstance+0x100]`; resolve
`BCS_PlayerProgressSubsystem` (StaticClass `0x144cfba40`) and
`BCS_AchievementSubsystem` (StaticClass `0x144cbf6b0`) via `0x142f072e0`; both must be
non-null. `EndingID = dword[this+0x98]`; if `<= 0` skip scan. Copy
`BCS_AchievementSubsystem` TArray (`data=[ach+0x68]`, `count=[ach+0x70]`, element size
`0x38`) with `0x14115d520`/`0x144cc7d10`; scan copy for an entry with
`byte[entry+0x18] == 0` and `dword[entry+0x20] == EndingID`; free copy with `0x144cc7f10`.
**Only if** a matching entry is found, call `BCS_PlayerProgressSubsystem::AchieveEnding`
(`0x144e051a0`, direct call at `0x144d72391`) which appends `EndingID` to progress
`TArray`s (`+0x158` and the collection at `[progress+0x3d8]` / `+0x168`), invokes
`0x14211c740(progress+0xe0, EndingID)`, sets dirty byte `[progress+0x41a]` and broadcasts
delegates. Wrapper always returns false.

**Widget wait internals observed.** `0x144d99e70` (show) and `0x144d99770` (hide) both
compute `[widget+0x3b4] = (FadeSeconds <= 0)`; hide sets `[widget+0x3a8]=max(FadeSeconds,0)`,
`[widget+0x3b0]=max(KeepBackSeconds,0)`, `[widget+0x3b8]=3` when KeepBack > 0 else `2`,
computes end time and broadcasts widget delegate container `+0x380` immediately when
instant. Delegate container is `widget+0x380`.

**Binding helpers.** `0x144485b40(container, out_handle, object, callback)` creates a
small UObject delegate (size `0x28`, vtable `0x14756c100`, object at `+0x18`, callback at
`+0x20`) and returns the handle used for `0x141176cc0(container, handle)` unbind;
`0x144d563d0(this, 0.0)` resets wait state; `0x144d56700` is the wait-complete notifier.

**Related (not decoded in this slice, for agent-52).**
`BCS_ChobiCommand_StartSearchMode`: reg `0x144cde530` (221 B), slot `0x148afbd60`, record
`0x78846f8`; cooked usmap properties `Win` Bool, `EventScene` Bool.

### Confidence, hypotheses and non-claims

- **Confirmed by direct observation:** T12 Kismet expressions, function entry table, jump
  edges, 68 anchors and token offsets from the StateProbe dump; Q8 exe anchors (37
  function window hashes, 22 instruction-byte patterns, 5 rel32 call sites, 5 vtables / 13
  slots), property offsets/defaults from ctors, slot-84 dispatch, wait predicates and
  callbacks, AchieveEnding scan predicate, class reflection records.
- **Not disassembled in this slice:** native bodies of T12-called helpers
  (`IsFamRuleGaugeFull`, `GetFamTrickSuggestUIDelay`, `PayFamRuleChangeCost`,
  `SelectRandomFamSkillItem`, `MarkFamRuleSuggestSeen`, `GetSuggestedFamSkillPartnerID`,
  `PlayFamAnimaiton`, `RunScript`/`RunScriptAsync`). Their names, ordering and argument
  structure are confirmed from Kismet; their native semantics are not claimed here.
- **Hypothesis:** `AchievementSubsystem` entry `byte[+0x18] == 0` most plausibly means
  "not yet achieved/unlocked". The exact predicate and offset are confirmed; the semantic
  label is a hypothesis.
- **Not searched:** writers/callers of `ForceSuggest`; widget show/hide animation internals
  beyond the wait/instant fields (owned by Q8 consumer/UI tasks); C++ runtime integration
  of these findings (owner agent-20).

## Changes

Added only these three helper files (no owner or peer files edited):

- `tools/gameplay/p15_agent36_t12_ending_probe.py` — 53,702 bytes, sha256
  `f062d5e2ec26474fa061bc1616219d7d68b4e4da390215bce3a431982ce28ef1`.
  Stdlib-only PE32+ mapper (no capstone/pefile dependency), exe anchor verifier, Kismet
  T12 derive/validate functions with frozen canonical digest, modes `--emit` and
  `--check` (`--exe`, `--kismet`, `--out`, `--evidence`, `--require-exe`,
  `--require-kismet`).
- `analysis/gameplay/p15_agent36_t12_q8_evidence.json` — 67,091 bytes, sha256
  `fccd0266ecdcaa271fdee282ba7680ef55c0421a59cc64044812d73c79d967f1`.
  Derived evidence only (schema `dgps4.p15_agent36.t12_ending/1`, tool version `1.0.0`):
  environment source hashes, T12 derived projection + summary and Q8 semantics + exe
  anchor snapshot. No raw dump, exe bytes, or game assets.
- `reports/helpers/p15-agent-36.md` — this report.

Frozen digests in the evidence/tool:

- Shipping exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  size 151,393,064 bytes.
- StateProbe Kismet dump sha256
  `2b86906a461c049f08b4a983900b803c505b30c63fb950d6b36e2ca2160640e5`, 182,122 bytes,
  schema `dgps4.state_probe/1`; asset file
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.uasset`, package
  `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules`.
- T12 derived canonical-JSON sha256
  `8b956f9a5d699ed1905d4fac752b92a9bd013e19bad3ae04a21488660b915829`
  (25 functions, 25 entry states, 22 jump edges, 68 anchors, 46 tokens).

## Verification

Commands run from `C:\dgps4-a36\repo` on Windows with Python 3 (UTF-8 mode):

```powershell
$exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
$kis = "$env:TEMP\opencode\p15_a36_suggest_k.json"

python -X utf8 tools\gameplay\p15_agent36_t12_ending_probe.py --emit --exe $exe --kismet $kis --out analysis\gameplay\p15_agent36_t12_q8_evidence.json
# WROTE analysis\gameplay\p15_agent36_t12_q8_evidence.json (67091 bytes)
# RESULT=PASS failures=0

python -X utf8 tools\gameplay\p15_agent36_t12_ending_probe.py --check --exe $exe --kismet $kis --require-exe --require-kismet
# NOTE: exe anchors OK: functions=37 patterns=22 calls=5 vtables=5 slots=13
# NOTE: kismet re-derivation OK: exports=28 functions=26 bool_exprs=224 anchors=68/68 jump_edges=22 tokens=46
# SUMMARY checks=40 passed=40 failed=0 exe=live kismet=live
# RESULT=PASS

python -X utf8 tools\gameplay\p15_agent36_t12_ending_probe.py --check --exe C:\nonexistent\missing.exe
# NOTE: exe anchors SKIPPED (no --exe / original cache)
# NOTE: kismet re-derivation SKIPPED (no --kismet state_probe dump)
# SUMMARY checks=36 passed=36 failed=0 exe=skipped kismet=skipped
# RESULT=PASS

python -X utf8 tools\gameplay\p15_agent36_t12_ending_probe.py --check
# NOTE: exe anchors OK: functions=37 patterns=22 calls=5 vtables=5 slots=13
# NOTE: kismet re-derivation SKIPPED (no --kismet state_probe dump)
# SUMMARY checks=36 passed=36 failed=0 exe=live kismet=skipped
# RESULT=PASS
```

Tamper test: a temporary copy of the evidence with
`t12.derived.entry_states[0].entry_offset` changed from `5298` to `999` was checked with
both original sources disabled; the probe returned exit code `1` with
`FAIL: t12 stored-derived invariants: t12 derived canonical sha256 ad38eb3e... != 8b956f9a...`
and `FAIL: t12.derived_canonical_sha256 mismatch` (`SUMMARY checks=36 passed=34 failed=2`,
`RESULT=FAIL`), confirming offline tamper detection.

Offline `--check` deliberately skips live exe/kismet anchoring when those sources are
absent (explicit `SKIPPED` notes) but still validates the frozen derived digest, semantic
structure and stored anchor snapshot.

No C++ runtime tests were added or changed by this slice; this report does not claim p15
acceptance beyond the T12/Q8 decode and probe verification above.

## Handoff / Next steps

- **Agent-20 (owner):** update `analysis/gameplay/bar_state_machine_recovered.json` T12
  status from `confirmed_call_partial_guard` to the full Kismet guard/branch flow above,
  and correct the T13 "main path idle" note (Idle is the predicate-FALSE skip branch).
  Use the decoded WaitDelay ordering and the single delay chain
  (`0.166668 s -> 0.083334 s -> 2 frames -> ResetFamRuleGauge -> TransitionToNextState`) as
  the exact post-suggestion transition sequence. This helper made no owner-file edits.
- **Agent-48 (Q8 consumer):** wire the ShowEnding/HideEnding/AchieveEnding property tables
  and return/wait semantics into `src/gameplay/native_script_effects.*` as appropriate:
  ShowEnding default `FadeSeconds=0.5`, `Wait=true`, returns wait-bool (false if
  `Wait=false` or widget instant); HideEnding default `FadeSeconds=0`, `KeepBackSeconds=0`,
  `Wait=true` (instant by default, so returns false unless caller supplies positive
  FadeSeconds); AchieveEnding exposes only `EndingID` (int32, default 0), returns false,
  and calls `BCS_PlayerProgressSubsystem::AchieveEnding` only when a matching
  `BCS_AchievementSubsystem` entry has `byte[+0x18]==0` and `dword[+0x20]==EndingID`.
- **Agent-52:** StartSearchMode class registration/slot/record pointers above are available
  for the Q3/StartSearchMode slice; I did not decode its exec body.
- **Explicit remaining probes:** disassemble the T12 native helpers
  (`IsFamRuleGaugeFull`, `GetFamTrickSuggestUIDelay`, `PayFamRuleChangeCost`,
  `SelectRandomFamSkillItem`, `MarkFamRuleSuggestSeen`, `GetSuggestedFamSkillPartnerID`)
  if exact costs/delays or distributions are needed by the runtime; xref `ForceSuggest`
  writers; confirm the achievement-entry `+0x18` semantic label; decode widget
  show/hide animations only if the renderer/UI task requires them.
- **Reproduce:** generate a fresh StateProbe JSON for `GA_MainGameState_SuggestChangeRules.uasset`
  with `tools/gameplay/state_probe` and rerun the `--emit`/`--check` commands above. The
  StateProbe JSON used here is the temp file
  `%TEMP%\opencode\p15_a36_suggest_k.json` (sha256 `2b86906a...`); it is intentionally not
  committed.
