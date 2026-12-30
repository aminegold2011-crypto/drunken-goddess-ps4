# p06 helper (agent-2) — U12 Kismet bytecode + Blueprint side of U05/U18

## Summary

Slice completed: disassembled and linearized the **Blueprints/gameplay abilities** in the
search flow (`11` cooked packages, `74` functions, `1,228` Kismet expressions) directly
from the shipping UE 5.8 cooked `.uasset` files, using mappings generated from the
shipping executable. This resolves **g03 U12** ("Blueprint Kismet bytecode not
disassembled") for the search packages and supplies the Blueprint-side answer for
**U05** (rabbit reward/memo) and **U18** (no-DataAsset rewards).

Key outcomes:

- `BP_InteractObjectReward` does **not** grant rewards from `Interacted` or
  `On Confierm Reward`. It binds each `InteractPointData.RewardEffects[i].OnEndedDelegate`
  to `OnEndedDelegate_Event` and calls `Activate()`. The grant event
  (`Bacchus.Event.InteractReward.Granted`) is sent **only** from the
  `OnEndedDelegate_Event -> @3440` block, gated by `InteractPointData.bIsSpendSearchCost`.
  An empty `RewardEffects` array (or an effect that never fires `OnEndedDelegate`) means
  no `Granted` event, no `BroadcastRewardAcquired`, and no cleanup from that path.
- `Interacted` emits `RunScript(self, CS_Search_InteractSoul, self, CBS_ScriptArgs{{},{},{}})`
  at `@1802` on the non-`bIsSkipRewardChoiceUI` path. The decoded script calls
  `ShowDialogueForSearch` and `ShowChoiseWidget` on the same actor. The choice widget
  wires `OnPressedLeft -> OnReject`, `OnPressedRight -> OnAccept`; `OnAccept` calls
  `On Confierm Reward`, whose only action is to activate the reward effects.
- `GA_SearchMode_Player_SearchInteractObject`: the `Bacchus.Event.InteractReward.Granted`
  gameplay event is what calls `SearchModeSubsystem.ReduceSearchCount()`
  (`@317 -> @374`). `Bacchus.Input.Interact` calls `Current.Interacted()` and ends the
  interact-button widget. `K2_OnEndAbility` only removes the input-button widget; it
  does **not** call `EndFocus()` in Blueprint.
- `BP_Player_Search` selects `GA_SearchMode_Player_StartFromLose_C` when
  `SearchModeSubsystem.bIsWon == false` and `GA_SearchMode_Player_StartFromWin_C` when
  true (`@2233` `K2_GiveAbilityAndActivateOnce(...)`, `0`, `-1`).
- `CS_Search_Rabbit` has **no once-per-rabbit gate**: every completed execution adds
  `+50` coin. The `RabbitHasMemo` condition only guards the memo pop-up
  (`ShowBlackBelt` + `ShowRabbitMemo`), together with `ChallengeMode` negated.
  `BP_InteractObject_Rabbit` has no ubergraph at all, only `ShowCoinPanel`/`HideCoinPanel`
  loops over `WB_SearchMode_C` widgets.
- Blueprint-only reward actors: no serialized default `InteractPointData` exists on the
  `BP_InteractObjectReward_C` CDO. The Blueprint reads `BCS_InteractObject.InteractPointData`
  for every reward predicate/loop, so a null/empty `RewardEffects` produces focus/hint
  behavior but no grant event through this Blueprint path.

The native C++ parent class implementations (`BCS_InteractObjectReward`,
`BCS_InteractObject_Rabbit`, `BCS_SearchModeCharacter`, gameplay ability base,
native script executor and `RabbitHasMemo` condition) were **not** decompiled in this
helper slice and remain other agents' coverage.

## Findings

All offsets below are K2 bytecode byte offsets into the named `ExecuteUbergraph_*`
function, taken from
[`analysis/gameplay/p06_agent2_search_bp_k2_listing.md`](../../analysis/gameplay/p06_agent2_search_bp_k2_listing.md).
`Lxxxx` labels are statement-index labels from the linearizer; `@offset` is the
bytecode offset. Full per-function call/variable/constant/edge summaries are in
[`analysis/gameplay/p06_agent2_search_bp_summary.json`](../../analysis/gameplay/p06_agent2_search_bp_summary.json),
schema `dgps4.search_bp_bytecode_summary/2`.

### 1. Class hierarchy and serialized CDO defaults

Parents were read from `UStruct.SuperStruct` on each `BlueprintGeneratedClass` export,
not inferred from names:

| Blueprint class | Native / BP parent |
|---|---|
| `BP_LookPlayerCamera_C` | `/Script/Engine.Actor` |
| `BP_ApproachMessage_C` | `/Script/Bacchus.BCS_ApproachMessageActor` |
| `BP_InteractObjectReward_C` | `/Script/Bacchus.BCS_InteractObjectReward` |
| `BP_WarpPoint_C` | `/Script/Engine.Actor` |
| `BP_SendEventVolume_C` | `/Script/Engine.Actor` |
| `BP_InteractObject_Rabbit_C` | `/Script/Bacchus.BCS_InteractObject_Rabbit` |
| `BP_Player_Search_C` | `/Script/Bacchus.BCS_SearchModeCharacter` |
| `GA_SearchMode_Player_C` | `/Script/Bacchus.BCS_GameplayAbility` |
| `GA_SearchMode_Player_SearchInteractObject_C` | `/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C` |
| `GA_SearchMode_Player_StartFromLose_C` | `/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C` |
| `GA_SearchMode_Player_StartFromWin_C` | `/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C` |

Confirmed CDO values (serialized properties only):

- `BP_InteractObjectReward_C`: `System Template=NiagaraSystem'/Game/Bacchus/Art/NS_AnimeAura_Noise_Hard_Blue.NS_AnimeAura_Noise_Hard_Blue'`;
  `Delta Location=(0,0,0)`; `Outline Material=MaterialInstanceConstant'/Game/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Focus_Glow.MI_OverlayOutline_Focus_Glow'`;
  `Effect Offset=(0,0,0)`; `Effect Scale=0.1`; `HintOutlineMaterial=MaterialInstanceConstant'/Game/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Hint_SoulGlow_M2.MI_OverlayOutline_Hint_SoulGlow_M2'`;
  `InteractActionText="確認（仮）"` (literal, not a localization key);
  `FocusScale=1`; `FocusLiftHeight=5`; plus `UberGraphFrame`. No serialized
  `InteractPointData`, `bIsSkipRewardChoiceUI`, `bUseAuraEffect` or `OutlineActor`
  overrides on this CDO.
- `BP_InteractObject_Rabbit_C`: components `InteractBox` (BoxComponent, root),
  `RabbitSprite`/`MemoSprite` (PaperSpriteComponent), `SmokeFlipbook`
  (PaperFlipbookComponent); `Script=/Game/Bacchus/EventScript/Search/CS_Search_Rabbit.CS_Search_Rabbit`;
  `FocusSound=SoundWave'/Game/Bacchus/Audio/SE/SearchFocus.SearchFocus'`;
  `InteractSound=SoundWave'/Game/Bacchus/Audio/SE/CheckButton.CheckButton'`;
  `InteractActionText=""` (empty); no serialized `InteractPointData`.
- `BP_Player_Search_C`: `Timer Check Distance`; `Save Spawn Transform`;
  `Search Mode UI Class=/Game/Bacchus/Art/UI/SeachMode/WB_SearchMode.WB_SearchMode_C`;
  `Is Won=True`; `AbilitySystem`; `SearchModeCharacterDataAsset=/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.Data_PlayerSearch`;
  `SteamNativeBridge`; `Mesh` (`CharacterMesh0`); `CharacterMovement`; `CapsuleComponent`;
  `RootComponent=CapsuleComponent'...:CollisionCylinder'`.
- `BP_LookPlayerCamera_C`: `Texture=Texture2D'/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_STAND/T_FAM_STAND1_I_TYPEA.T_FAM_STAND1_I_TYPEA'`;
  `PrimaryActorTick`; components `DefaultSceneRoot`, `Plane` (StaticMeshComponent).
- `BP_ApproachMessage_C`: only `UberGraphFrame`; components `DefaultSceneRoot`,
  `Trigger` (BoxComponent).
- `BP_SendEventVolume_C`: only `UberGraphFrame`; components `DefaultSceneRoot`, `Box`
  (BoxComponent).
- `BP_WarpPoint_C`: CDO exists with zero serialized properties; components
  `DefaultSceneRoot`, `Arrow`, `Camera`; no functions.
- All three `GA_SearchMode_Player*` CDOs serialize only `UberGraphFrame`.

### 2. U12 — `BP_InteractObjectReward` Kismet

Event wrapper functions jump into `ExecuteUbergraph_BP_InteractObjectReward`
(`239` statements). Entry map:

| Wrapper | Byte offset | Statement label |
|---|---:|---:|
| `ChobiStopAura` | 6605 | L0235 |
| `EndFocus` | 891 | L0042 |
| `Interacted` | 1003 | L0047 |
| `On Confierm Reward` | 2857 | L0121 |
| `OnAccept` | 1946 | L0083 |
| `OnEndedDelegate_Event` | 4164 | L0171 |
| `OnEndSearchMode` | 4035 | L0163 |
| `OnReject` | 2046 | L0089 |
| `OnStartSearchMode` | 3985 | L0161 |
| `ReceiveBeginPlay` | 2628 | L0111 |
| `ShowChoiseWidget` | 4774 | L0190 |
| `ShowDialogueForSearch` | 4591 | L0185 |
| `StartFocus` | 1941 | L0082 |
| `UpdateSoulTransform` | 5923 | L0219 |

Helper functions: `CanInteract` (`IsCanSearch() && !bIsEventScene`, calling
`BCS_SearchModeSubsystem.IsCanSearch()` and reading `bIsEventScene`);
`HasAnyWardData` (`Array_IsNotEmpty(InteractPointData.RewardEffects)`);
`CanGetAnyAward` (loops `RewardEffects`, returns true on first `IsValid` element);
`ReducePlayerAlcohol(Value)` = `BCS_MainGameSubsystem.Player.DrinkerStatus.AddCurrentAlcohol(Value * -1)`;
`UpdateSoulTransform(Distance, OffsetZ)` = camera location + camera forward *
`Distance` + `(0,0,OffsetZ)` written to `SoulRoot` world location, then
`SoulRoot.SetWorldRotation(FindLookAtRotation(SoulRoot location, camera location))`.

Focus / outline helpers (confirmed bytecode):

- `ApplyFocusOverlay(Source, Comp)`: recreates `FocusMID` with
  `CreateDynamicMaterialInstance(self, Source, 'None', 0)` if `FocusMID` invalid or
  source object name changed; sets scalar `FocusStartTime=GetGameTimeInSeconds(self)` and
  `FocusEndTime=-10000`; applies `Comp.SetOverlayMaterial(FocusMID, false, 0)`.
- `BeginFocusExit`: if `FocusMID` valid, sets `FocusEndTime=GetGameTimeInSeconds(self)`,
  reads scalar `ExitDuration` into `FocusExitDuration`, else `FocusExitDuration=0.0`.
- `StartFocus` (`@1941`): calls parent `BCS_InteractObject.StartFocus()`, returns if
  `CanInteract()` false, then if `OutlineActor` valid calls
  `ApplyFocusOverlay(Outline Material, OutlineActor.StaticMeshComponent)` and
  `PlaySE(SearchFocus, 1.0)`.
- `EndFocus` (`@891`): calls parent `BCS_InteractObject.EndFocus()`, `BeginFocusExit()`,
  `RetriggerableDelay(FocusExitDuration)` with latent skip `@708 -> @515` (L0022); at
  `@515` if `!bIsFocused` and `OutlineActor` valid: clear overlay material, call
  `RefreshHintOutline()`, `SoulAura_Loop.SetActive(false, true)`.
- `ApplyHintOutline`: gate `(IsValid(System Template) || bShowHintOutlineWithoutAura) && IsValid(OutlineActor)`;
  sets `bHintOutlineActive=true`; if current overlay source name is not `FocusMID` and
  not already `HintOutlineMaterial`, applies `HintOutlineMaterial`.
- `ClearHintOutline`: sets `bHintOutlineActive=false`; if `OutlineActor` valid and
  current overlay material is `HintOutlineMaterial`, clears it to null.
- `RefreshHintOutline`: if `bHintOutlineActive && IsValid(OutlineActor)`, reapplies
  `HintOutlineMaterial`.
- `Stop Aura` (`@6605` via `ChobiStopAura`): deactivates `SpawnedAuraEffect` if valid,
  clears overlay on `OutlineActor` if valid, `ClearHintOutline()`. `StopSoulLoopSE`
  calls `SoulAura_Loop.FadeOut(1.0, 0.0, 0)`.

Lifecycle:

- `ReceiveBeginPlay` (`@2628`): binds `BCS_SearchModeSubsystem.OnStartGamePhase ->
  OnStartSearchMode` and `OnEndGamePhase -> OnEndSearchMode`; then
  `PF_GHOST_A.SetVisibility(false, false)` (`@2822`).
- `OnStartSearchMode` (`@3985`): `DelayUntilNextTick` with latent skip
  `@15 -> @15` (L0002). At `@15`: if `bIsEventScene` then `SetCanInteract(false)` and
  return. Otherwise if `HasAnyWardData()`: `ApplyHintOutline()`, and if
  `bUseAuraEffect && IsValid(OutlineActor)` calls
  `SpawnSystemAttached(System Template, OutlineActor.StaticMeshComponent, 'None', (0,0,0), (0,0,0), 2, false, true, 0, true)`,
  stores `SpawnedAuraEffect`, and `AddLocalOffset(Delta Location)`. If
  `HasAnyWardData()` false: `SoulAura_Loop.Deactivate()` (`@439`).
- `OnEndSearchMode` (`@4035`): destroys `SpawnedAuraEffect` if valid
  (`K2_DestroyComponent(self)`), `SoulAura_Loop.Deactivate()`, `ClearHintOutline()`.

`Interacted` (`@1003`) and the soul/choice path:

1. Gate `CanInteract() && BCS_InteractObject.CanAcceptInteractInput()` (`@1003-@1084`);
   return if false.
2. Parent `BCS_InteractObject.Interacted()`, then
   `PlaySE(CheckButton, 1.0)` (`@1094`, `@1104`).
3. If `InteractPointData.bIsSkipRewardChoiceUI` (`@1139`, jump-not to `@1240`):
   sets `SearchModeSubsystem.CurrentInteractingObject = self`, calls
   `On Confierm Reward()`, returns. No soul/UI/script work.
4. Otherwise (`@1240`): pushes return `@1666` and `@1802`; gets
   `SoulSubsystem.GetAssignedSoul(InteractPointID)` -> `Soul DataAsset`;
   `GetSoulIconFlipbook(Soul DataAsset)` -> `PF_GHOST_A.SetFlipbook(...)`;
   `UpdateSoulTransform(150.0, 15.0)`; `ClearHintOutline()`; if `SpawnedAuraEffect`
   valid `Deactivate()`; `BCS_InteractObjectReward.ShowSoulWithFade(PF_GHOST_A)`;
   `PlaySE(Soul_Interact, 1.0)`.
5. At `@1666`: `SetInputMode_GameAndUIEx(PlayerController, null, 0, false, true)`,
   `SearchModeSubsystem.CurrentInteractingObject = self`.
6. At `@1802`: builds `CBS_ScriptArgs{{},{},{}}` and calls
   `CBS_ScriptLibrary.RunScript(self, CS_Search_InteractSoul, self, Temp_struct_Variable)`.

Choice widgets / accept / reject:

- `ShowDialogueForSearch` (`@4591`): `WidgetBlueprintLibrary.Create(self, WB_CommonDialogue_ForSearch_C, null)`
  -> `SetStructurePropertyByName(widget, 'InteractPointData', InteractPointData)` ->
  `WB Dialoge = widget` -> `AddToPlayerScreen(0)`.
- `ShowChoiseWidget` (`@4774`): creates `WB_Choise_C`; sets:
  - `Text_Left = GetChoiceRejectText(TEXT(table='DA_LocalizeTextData_UI', key='SYS_05BTN_DRK_SOUL_010'))`
  - `Text_Right = CanGetAnyAward ? GetChoiceAcceptText(TEXT(table='DA_LocalizeTextData_UI', key='SYS_05BTN_DRK_SOUL_000')) : TEXT('')`
  - `UseMoney=false`; `UseMoneyRight = (InteractPointData.RequiredCoin > 0)`;
    `UseMoneyCountRight = InteractPointData.RequiredCoin`; `bReturnPressesLeft=true`
  - binds `WB_Choise.OnPressedLeft -> OnReject`, `OnPressedRight -> OnAccept`
  - `AddToPlayerScreen(0)`, stores `WB Choise`, `SoulAura_Loop.SetActive(true, true)`
  - if `RequiredCoin > 0`, finds `WB_SearchMode_C` widgets, gets `[0]`, calls
    `WB_Coin.Start()` (`@5746-@5864`).
- `OnAccept` (`@1946`): `BCS_InteractObjectReward.ClearChoiceDialogueText()`;
  `On Confierm Reward()`; if `WB Choise` valid, `RemoveFromParent()`.
- `On Confierm Reward` (`@2857`): sets input `GameAndUI`; at `@2935` initializes loop
  counter/index; loops `InteractPointData.RewardEffects` by `Array_Length`/`Less_IntInt`;
  for each element: binds `element.OnEndedDelegate -> OnEndedDelegate_Event`
  (`@3197-@3220`), fetches element again, calls `element.Activate()` (`@3329`); loop
  increments and returns to `@2981`. It does **not** call any grant function directly.
- `OnEndedDelegate_Event` (`@4164`): wrapper stores `EndedObject`; ubergraph pushes return
  `@4174` then `goto @3440`. At `@3440`:
  - if `InteractPointData.bIsSpendSearchCost` is true: builds `GameplayEventData` with
    `OptionalObject=self`; calls
    `BCS_GlobalAbilitySystem.SendGameplayEventToAll(GameplayTag{'Bacchus.Event.InteractReward.Granted'}, EventData)`;
    `SetCanInteract(false)`; `BCS_InteractObjectReward.BroadcastRewardAcquired()`;
    `ClearHintOutline()`.
  - if false: `SetCanInteract(true)`; `BCS_InteractObjectReward.BroadcastRewardRejected()`.
  - cleanup at `@4174`: `SearchModeSubsystem.CurrentInteractingObject = null`; if
    `WB Dialoge` valid `RemoveFromParent()`; `GetAllWidgetsOfClass(WB_SearchMode_C, true)[0].WB_Coin.End()`;
    `SoulAura_Loop.FadeOut(1.0, 0.0, 0)`; `Delay(1.0)` with latent skip `@669 -> @29`
    (L0029) which calls `SoulAura_Loop.SetActive(false, true)`.
- `OnReject` (`@2046`): `ClearChoiceDialogueText()`; `Remove Widgets()` (removes
  `WB Choise`/`WB Dialoge` if valid and nulls them); `SetInputMode_GameAndUIEx`;
  `SetCanInteract(true)`; `BroadcastRewardRejected()`;
  `SearchModeSubsystem.CurrentInteractingObject = null`;
  `HideSoulWithFade(PF_GHOST_A)`; `ApplyHintOutline()`; if `SpawnedAuraEffect` valid
  `Activate(true)`; `SoulAura_Loop.FadeOut(1.0, 0.0, 0)`; `Delay(1.0)` latent skip
  `@476 -> @20` (`SoulAura_Loop.SetActive(false, true)`). Return-stack target `@2451`
  gets `WB_SearchMode_C` widgets `[0]` and calls `WB_Coin.End()` immediately.
  Note: this rejection path sends no `InteractReward.Granted` and does not call
  `BroadcastRewardAcquired`.

Consequences / edge cases confirmed from bytecode:

- If `RewardEffects` is empty, `On Confierm Reward` completes without activating
  anything, so no `OnEndedDelegate_Event` callback occurs; the reward is neither
  granted nor rejected, `WB Choise` was already removed by `OnAccept`, and no
  `ReduceSearchCount` event is sent. (If a reward effect is valid and active but its
  `OnEndedDelegate` never fires, the same no-grant/no-cleanup state results.)
- If `bIsSpendSearchCost` is false, the delegate callback takes the reject branch
  (`SetCanInteract(true)`, `BroadcastRewardRejected`) and still performs the cleanup
  block, but does not send the `Granted` event.
- `Remove Widgets` calls `WB Choise.RemoveFromParent()`, `WB Dialoge.RemoveFromParent()`
  when valid, then nulls both references.

`UserConstructionScript`: `PF_GHOST_A.K2_AddLocalOffset(Effect Offset, ...)` and
`PF_GHOST_A.SetRelativeScale3D(Conv_DoubleToVector(Effect Scale))`.

### 3. Cross-check of decoded `CS_Search_InteractSoul` / `CS_Search_Rabbit` / start scripts

Cross-checked against peer artifact
[`analysis/gameplay/event_scripts_decoded.json`](../../analysis/gameplay/event_scripts_decoded.json)
(126 assets decoded, 0 errors). This helper did not modify that artifact or the owner's
`docs/gameplay/search_rules_recovered.md` / `analysis/gameplay/search_rules_recovered.json`.

- `CS_Search_InteractSoul` (`/Game/Bacchus/EventScript/Search/CS_Search_InteractSoul`):
  8 execution commands in order: four comments, `BCS_ChobiCommand_ChoiceDialogue_0`
  with `Voice.Path=/Game/Bacchus/Audio/SE/TextType_SOUL.TextType_SOUL`, comment,
  `CBS_Command_CallFunction_0 {FunctionName:"ShowDialogueForSearch"}`,
  `CBS_Command_CallFunction_1 {FunctionName:"ShowChoiseWidget"}`. This matches the
  Blueprint `Interacted` path exactly: the choice dialogue is the script's only job;
  `OnAccept`/`OnReject` are driven by the widget delegate buttons wired in
  `ShowChoiseWidget`.
- `CS_Search_Rabbit` (`/Game/Bacchus/EventScript/Search/CS_Search_Rabbit`):
  18 root entries in execution order:
  comments; `BCS_ChobiCommand_Achievement_2 {AchievementId:"TROPHY_32"}`;
  `BCS_ChobiCommand_PlaySE_2 {Sound:/Game/Bacchus/Audio/SE/TrickCardVanish.TrickCardVanish}`;
  `CBS_Command_CallFunction_6 {FunctionName:"PlayVanish"}`; `Wait 0.7`;
  `CallFunction ShowCoinPanel`; `Wait 0.4`; `BCS_ChobiCommand_AddCoin_2 {Amount:50}`;
  `Wait 1.0`; `CallFunction HideCoinPanel`; comments; then
  `CBS_Command_If_2` with conditions
  `BCS_ChobiCondition_ChallengeMode_0 {bNegate:true}` and `RabbitHasMemo` (no negation),
  and then-commands
  `ShowBlackBelt {Text: table=DA_LocalizeTextData_UI, key=SYS_BAR_DISCOVERYUSAGI}`,
  `Wait 2.0`, comment, `PlaySE /Game/Bacchus/Audio/SE/Memo_Open.Memo_Open`,
  `ShowRabbitMemo`.
  There is **no condition around `AddCoin 50`**. Every execution of the script grants
  +50 coin (once per script execution) and triggers `TROPHY_32`, `PlayVanish`, coin
  panel UI, and then the memo popup only when `!(ChallengeMode) && RabbitHasMemo`.
  The BP side has no gate (no ubergraph; only coin-panel loops).
- `CS_Search_StartFromWin`: two entries: comment and
  `BCS_ChobiCommand_ResetDepthOfField_1 {Duration:0.1}`.
- `CS_Search_StartFromLose`: root entries include `Dialogue`,
  `WarpPlayer {Point:"Lose"}`, `ResetCameraOffset`, `ResetDepthOfField {Duration:0}`,
  `If_0` (condition `SearchResumed` with `bNegate:true`, i.e. runs when **not** resumed:
  `HideSubLevel Light_MainGame_Backup`, `HideSubLevel Fog_MainGame`,
  `ShowSubLevel Light_Search_Backup (MaxWaitSeconds 5)`, `Wait 0.3`,
  `PlaySequence LS_PukePlayer`, `ShowLevelUp`), `ShowSubLevel Fog_Seach_Lose
  (MaxWaitSeconds 5)`, `If_1` (condition `SearchResumed {bNegate:true}` ->
  `FadeIn {Duration:0.5}`).
  This is a cross-check only; native command/condition executors were not re-probed in
  this slice.

### 4. `GA_SearchMode_Player*` Blueprints

`GA_SearchMode_Player` (`10` statements): `K2_ActivateAbility` (`@133` L0007) gets
avatar via `GetAvatarActorFromActorInfo()`, dynamic-casts to `BP_Player_Search_C`,
stores `Player Search`; cast failure returns.

`GA_SearchMode_Player_SearchInteractObject` (`124` statements) entry map:

| Wrapper | Byte offset | Statement label |
|---|---:|---:|
| `EventReceived_0C6F...` (`Bacchus.Input.Interact`) | 2612 | L0120 |
| `EventReceived_69E7...` (`Bacchus.Event.InteractReward.Granted`) | 317 | L0016 |
| `K2_ActivateAbility` | 2497 | L0110 |
| `K2_OnEndAbility` | 2492 | L0109 |
| `OnRejected` | 2559 | L0117 |
| `OnTargetReady_7169...` | 2517 | L0113 |

- `K2_ActivateAbility` (`@2497`): calls parent `GA_SearchMode_Player_C.K2_ActivateAbility()`;
  creates `WB_InteractInputButton_C`, stores `WB Interact Input`, `AddToPlayerScreen(0)`;
  starts `AbilityTask_PerformTargeting.PerformTargetingRequest(self, DT_TargetPreset_Interact, true)`
  (binds `OnTargetReady`); creates two `WaitGameplayEvent` tasks:
  `Bacchus.Event.InteractReward.Granted` -> `EventReceived_69E7...`,
  `Bacchus.Input.Interact` -> `EventReceived_0C6F...`; all `ReadyForActivation()`.
- `Granted` handler (`@317` -> `@374`): calls
  `BCS_SearchModeSubsystem.ReduceSearchCount()`.
- `Interact` handler (`@2612` -> `@2549` -> `@2205`): if `Current Intractable Object`
  valid calls `Interacted()`; then at `@925` if `WB Interact Input` valid calls `End()`;
  at `@1001` if current object valid and can dynamic-cast to `BCS_InteractObjectReward`,
  binds its `OnRewardRejected` to `OnRejected`.
- `OnTargetReady` (`@2517` -> `@1315`): calls `TargetingSubsystem.GetTargetingResultsActors`.
  - If non-empty: takes `[0]`; if `Current Intractable Object != [0]`, calls old
    `EndFocus()` and `WB Interact Input.End()`; dynamic-casts `[0]` to
    `BCS_InteractObject`; on success sets `Current Intractable Object`, calls
    `StartFocus()`, jumps to `@714` which calls `WB Interact Input.Start(GetInteractActionText())`.
    Then via return stack `@1680`: `AsyncTaskTargeting.EndTask()`, starts a new
    `PerformTargetingRequest(DT_TargetPreset_Interact, true)`, binds `OnTargetReady`
    and `ReadyForActivation()`, stores `Async Task Targeting`. If cast fails, it pops
    the return and leaves the previous `Current Intractable Object` reference in place
    (edge case; expected targeting actors are `BCS_InteractObject`).
  - If empty (`@1902`): runs unfocus block (`@166`: old `EndFocus()`, `WB End()`),
    then at `@1912` sets `Current Intractable Object = null` and restarts targeting.
- `OnRejected` (`@2559`): if `Current Intractable Object == InteractObjectReward`
  (argument), jumps to `@1180`, which if `WB Interact Input` valid calls
  `Start(reward.GetInteractActionText())`.
- `K2_OnEndAbility` (`@2492` -> `@849`): if `WB Interact Input` valid calls
  `RemoveFromParent()`. No `EndFocus()` call exists on this Blueprint path.
- Note `Current Intractable Object` spelling is as serialized; the same actor variable
  is used across this ability.

`GA_SearchMode_Player_StartFromWin` (`29` statements, `K2_ActivateAbility` `@865` L0026):
- calls parent `GA_SearchMode_Player_C.K2_ActivateAbility()`;
- `@226`: `Player Search.K2_SetActorTransform(Save Spawn Transform, false, hit, true)`
  (sweep true); gets controller, breaks saved transform rotation, sets controller
  control rotation; loads/shows `LV_Sandbox_MainGame_Fog_Seach_Win`;
- `@609`: `SearchModeSubsystem.ActivateInteractPointsByWin()`;
  `BCS_MainGameSubsystem.Bartender.DrinkerStatus.SetCurrentAlcohol(0, false)`;
  `BCS_PlayerProgressSubsystem.AdvanceClearedRoundIndex()`;
- `@15`: `BCS_PlayerProgressSubsystem.AsyncSaveData()`;
  `RunScript(self, CS_Search_StartFromWin, null, CBS_ScriptArgs{{},{},{}})`.

`GA_SearchMode_Player_StartFromLose` (`85` statements) entry map:

| Wrapper | Byte offset | Statement label |
|---|---:|---:|
| `K2_ActivateAbility` | 2145 | L0075 |
| `On Intearcted Door To Bar` | 2027 | L0072 |
| `OnFinish_0C6C...` | 1304 | L0045 |
| `OnFinish_4E29...` | 1010 | L0032 |
| `OnFinish_CD3AAC...` | 567 | L0014 |
| `OnFinish_F1DB...` | 15 | L0002 |

- `K2_ActivateAbility` (`@2145`): parent activate; hides/unloads
  `LV_Sandbox_MainGame_Fog_MainGame`; then `@1773` tests
  `SearchModeSubsystem.IsResumedFromSave()`. If **not** resumed, jumps `@1422`:
  `BCS_PlayerProgressSubsystem.DecreaseLP()`, `DecreseFamAlcohol()`,
  `BCS_PlayerProgressSubsystem.AsyncSaveData()`. Both branches then execute `@1571`
  `ActivateInteractPointsByLose()`, and `@1634`
  `RunScript(self, CS_Search_StartFromLose, null, CBS_ScriptArgs{{},{},{}})`.
- `DecreseFamAlcohol()` (`@0` helper): gets
  `BCS_MainGameSubsystem.Bartender.DrinkerStatus`, computes
  `FTrunc(Conv_IntToDouble(AlcoholCurrent) * 0.1)` and calls
  `SetCurrentAlcohol(value, false)`. **This is a multiply by 0.1 in the bytecode, not
  a multiply by 0.9**; report the formula literally.
- Fade/wait/warp sub-flows:
  - `OnFinish_F1DB...` (`@15`): `GetAllActorsOfClassWithTag(BP_WarpPoint_C, 'AfterInteractGlass')`,
    gets `[0]` transform, breaks it, makes transform with scale `(1,1,1)`, calls
    `Player Search.K2_SetActorTransform(..., false, hit, false)`, sets controller
    rotation to the warp point `Camera` component rotation.
  - `OnFinish_CD3AAC...` (`@567`): `StartCameraFade(1.0, 0.0, 0.5, black, false, false)`,
    then chains a `WaitDelay(1.0)`.
  - `OnFinish_4E29...` (`@1010`): casts avatar to `BP_Player_Search_C` and calls
    `End Search Mode()`, then chains `WaitDelay(1.0)`.
  - `OnFinish_0C6C...` (`@1304`): `StartCameraFade(0.0, 1.0, 0.5, black, false, true)`,
    then `goto @1142` (`WaitDelay(1.0)` binding `OnFinish_4E29...`).
  - `On Intearcted Door To Bar` (`@2027`): `StartCameraFade(0.0, 1.0, 0.5, black, false, true)`,
    then `goto @1860` (`WaitDelay(0.5)` binding `OnFinish_F1DB...`).

### 5. `BP_Player_Search` and `BP_SearchMode` flow

`ExecuteUbergraph_BP_Player_Search` (`278` statements) entry map:

| Wrapper | Byte offset | Statement label |
|---|---:|---:|
| `End Search Mode` | 4532 | L0192 |
| `InpActEvt_IA_Interact_...` | 6746 | L0268 |
| `InpActEvt_IA_Look_...` | 5233 | L0215 |
| `InpActEvt_IA_Move_...` | 6546 | L0260 |
| `On Serach Exhaused` | 5433 | L0223 |
| `On Start Search` | 4527 | L0191 |
| `OnChangeSearchableCount` | 5671 | L0231 |
| `ReceiveBeginPlay` | 4229 | L0181 |
| `Reset Talk Last` | 5959 | L0239 |
| `Start Event Phase` | 5969 | L0241 |
| `Start Search Phase` | 5964 | L0240 |
| `Talk Last Search Turn` | 5730 | L0235 |

- `ReceiveBeginPlay` (`@4229`): `Save Spawn Transform = GetTransform()`;
  binds `BCS_SearchModeSubsystem.OnStartGamePhase -> On Start Search`, and
  `OnEndGamePhase -> End Search Mode`; `Delay(1.0)` with latent skip
  `@1241 -> @52`. At `@52` (after delay): gets all `BP_SRS_Fog_C` actors, stores first
  in `Fog` if valid; `GetStreamingLevel('LV_Sandbox_MainGame_Fog_MainGame')` ->
  `SetShouldBeLoaded(false)`, `SetShouldBeVisible(false)`; if `bIsEventScene` calls
  `Start Event Phase()` else `Start Search Phase()`; then at `@1657` if
  `SearchModeSubsystem.MaxSearchCount == 1` calls `Talk Last Search Turn()`.
- `Start Search Phase` (`@5964` -> `@1782`):
  - Event-scene branch (`bIsEventScene` true, `@1848`): `SetupCommon()`, binds
    `OnSearchExhausted -> On Serach Exhaused`, loads/shows
    `LV_Sandbox_MainGame_Fog_Seach_Win`, hides/unloads
    `LV_Sandbox_MainGame_Fog_MainGame`.
  - Normal branch (`@2233`): pushes return `@2807` and `@2836`; `SetupCommon()`;
    reads `subsystem.bIsWon` into `Is Won`;
    `K2_GiveAbilityAndActivateOnce` on `BCS_SearchModeCharacter.AbilitySystem` with
    select `bIsWon ? GA_SearchMode_Player_StartFromWin_C : GA_SearchMode_Player_StartFromLose_C`
    and args `(0, -1)` (bytecode uses switch on `Temp_bool_Variable_1 = subsystem.bIsWon`,
    case false `Temp_class_Variable = GA_SearchMode_Player_StartFromLose_C`, case true
    `Temp_class_Variable_1 = GA_SearchMode_Player_StartFromWin_C`); loads
    `Search Mode UI Class` via `LoadClassAsset_Blocking` / `Conv_SoftClassReferenceToClass`,
    meta-casts to `UserWidget`, creates widget, stores `Serach Mode UI`,
    `AddToPlayerScreen(0)`; `SetupLight()`; then returns through `@2836`: binds
    `OnSearchExhausted -> On Serach Exhaused`, `OnSearchCountChanged ->
    OnChangeSearchableCount`, calls
    `LoadStreamLevelBySoftObjectPtr('/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam.LV_Sandbox_SearchMode_Fam', true, false)`
    with latent skip `@1422 -> @59` (after load hides
    `LV_Sandbox_MainGame_Fog_MainGame`), and through `@2807`: if `Is Won` then
    `Reset Talk Last()`; `goto @1657` (`MaxSearchCount == 1 -> Talk Last Search Turn`).
    (Both the immediate return path and latent resume path land at `@1657`, so the
    single-count check can be reached more than once depending on latent completion
    ordering.)
- `Start Event Phase` (`@5969`): pushes return `@133`; `SetupLight()`; `SetupCommon()`;
  loads/shows `LV_Sandbox_MainGame_Fog_Seach_Win`; `LoadStreamLevelBySoftObjectPtr(Fam, true, false)`
  (latent with skip `-1`); pops to `@133`:
  `LoadClassAsset_Blocking(Search Mode UI Class)`, `Conv_SoftClassReferenceToClass`,
  `meta_cast<UserWidget>`, `Create(self, class, null)`, store `Serach Mode UI`,
  `AddToPlayerScreen(0)`.
- `SetupCommon`: `PlayerController.Possess(self)`; adds `IMC_Search` mapping context
  with priority `1` via `EnhancedInputLocalPlayerSubsystem.AddMappingContext(IMC_Search, 1, ...)`;
  gives/activates `GA_SearchMode_Player_SearchInteractObject_C` via
  `AbilitySystem.K2_GiveAbilityAndActivateOnce(..., 0, -1)`; `SpotLight.SetVisibility(true, false)`.
- `SetupLight`: unloads/hides `LV_Sandbox_MainGame_Light_MainGame_Backup`; if
  `!bIsEventScene`, loads/shows `LV_Sandbox_MainGame_Light_Search_Backup`.
- Input handlers:
  - `IA_Look` (`@5233` -> `@3252`): `BreakVector2D(Axis2D)` -> X,Y;
    `AddControllerYawInput(CameraRotationSpeedRate * X)`;
    `AddControllerPitchInput((Y * -1.0) * CameraRotationSpeedRate)` (float/double
    conversion nodes in bytecode).
  - `IA_Move` (`@6546` -> `@6282`): `BreakVector2D` -> X,Y;
    `AddMovementInput(GetActorForwardVector(), Y)` then
    `AddMovementInput(GetActorRightVector(), X)` (scale cast double->float).
  - `IA_Interact` (`@6746` -> `@5735`): converts action value to bool (stored in a temp
    variable but not used further), then
    `BCS_GlobalAbilitySystem.SendGameplayEventToAll('Bacchus.Input.Interact', GameplayEventData default)`.
- `OnChangeSearchableCount` (`@5671`): if `NewValue == 1` calls
  `Talk Last Search Turn()`.
- `On Serach Exhaused` (`@5433`): if `!Is Won` pops/returns. If `Is Won`:
  `StartCameraFade(0.0, 1.0, 0.5, black, false, true)`, `Delay(0.5)` with latent skip
  `@376 -> @28` (warp to `BP_WarpPoint_C` tagged `'AfterInteractGlass'`, transform with
  scale `(1,1,1)`, controller rotation from warp point `Camera`), then
  `Delay(1.0)` latent skip `@884 -> @40` (`StartCameraFade(1.0, 0.0, 0.5, black, false, false)`),
  `Delay(1.0)` latent skip `@1058 -> @46` (`StartCameraFade(0.0, 1.0, 0.5, black, false, true)`),
  `Delay(0.5)` latent skip `@1226 -> @50` (`End Search Mode()`).
- `End Search Mode` (`@4532`): hides `SpotLight`; `SetActorTickEnabled(false)`;
  removes `IMC_Search` from `EnhancedInputLocalPlayerSubsystem`; pushes return
  `@4782` (`UnloadStreamLevelBySoftObjectPtr(Fam)`), `@4923` (hide/unload
  `LV_Sandbox_MainGame_Fog_Seach_Lose` and `_Win`), `@5200`
  (`AbilitySystem.ClearAllAbilities()`); at `@4185` if `Serach Mode UI` valid,
  `Serach Mode UI.RemoveFromParent()` (`@4148`); then pops through the three cleanup
  returns.
- `Talk Last Search Turn` (`@5730` -> `@3627`): `PlaySE(SC_MainGame_Serach_FootStep, 1.0)`;
  toggles `Temp_bool_Variable`, `SetIntParameter('IsRight', Conv_BoolToInt(...))`;
  `SetIntParameter('Type', Conv_BoolToInt(!Is Won))`; then a K2 gate-latched macro
  with `Vector_IsNearlyZero(GetVelocity(), 0.0001)`, `Delay(0.5)` with latent skip
  `@15 -> @2`, gate/state cleanup at `@20/@52/@4126/@4136` (macro expansion; no
  additional gameplay effect).

### 6. U05 — Rabbit Blueprint + script side

- `BP_InteractObject_Rabbit` has **2 functions only**, `HideCoinPanel` and
  `ShowCoinPanel` (18 statements each, identical control flow):
  `GetAllWidgetsOfClass(self, FoundWidgets, WB_SearchMode_C, true)`;
  loop counter `0..Array_Length-1`: `Array_Get(item)` -> `item.WB_Coin.End()` (hide) or
  `item.WB_Coin.Start()` (show); increment and loop; return.
- No `ExecuteUbergraph`, no focus/outline/reward code in the Rabbit Blueprint; those
  come from native `BCS_InteractObject_Rabbit` / `BCS_InteractObjectReward`.
- CDO sets `Script=CS_Search_Rabbit`, `FocusSound=SearchFocus`,
  `InteractSound=CheckButton`, `InteractActionText=""`.
- Decoded script (peer artifact) confirms the pay/memo sequence above. The only
  condition is `If_2`: `ChallengeMode {bNegate:true}` AND `RabbitHasMemo`, guarding
  `ShowBlackBelt`/`Wait 2.0`/`PlaySE Memo_Open`/`ShowRabbitMemo`. **No once-per-rabbit
  guard exists in the Blueprint or decoded script**; `AddCoin 50` is unconditional in
  the root command list. Whether `RabbitHasMemo` is false or true, +50 is paid before
  the condition; whether `AddCoin` or the native condition/executor deduplicates across
  repeated interactions (e.g. via script state) is outside this slice and must be
  answered in `BCS_ChobiCondition_RabbitHasMemo` / native `RunScript` / state code.

### 7. U18 — no-DataAsset Reward actors (Blueprint side)

- `BP_InteractObjectReward_C` CDO has no serialized `InteractPointData` (the list above
  is complete). In Blueprint, every reward predicate and loop dereferences
  `BCS_InteractObject.InteractPointData`:
  - `HasAnyWardData` = `Array_IsNotEmpty(InteractPointData.RewardEffects)`.
  - `CanGetAnyAward` loops `RewardEffects` and checks `IsValid`.
  - `Interacted` reads `InteractPointData.bIsSkipRewardChoiceUI`; false/absent path
    always runs `CS_Search_InteractSoul` via literal object constant (not the CDO
    `Script` reference). Thus a reward actor with no DataAsset still shows the soul
    and choice widget/script when interacted.
  - `ShowChoiseWidget` reads `InteractPointData.RequiredCoin`: with no data, `RequiredCoin`
    is 0, so `UseMoneyRight=false`, `UseMoneyCountRight=0`, `WB_Coin.Start()` is not
    called, and `Text_Right` uses `CanGetAnyAward` (false with no effects) -> empty.
  - `On Confierm Reward` loops `Array_Length(RewardEffects)`; zero elements -> no
    delegate binding/Activate, no `OnEndedDelegate_Event`, no `Granted` event, no
    `BroadcastRewardAcquired`, no rejection broadcast. (Cleanup in this state runs only
    if another path calls it.)
- If a map instance assigns a DataAsset with empty `RewardEffects`, the same
  zero-iteration behavior applies; if it assigns an actor instance whose
  `InteractPointData` is null, Blueprint array/struct reads depend on native default
  or null-safe handling in the parent, which this Bytecode dump cannot establish.
- Therefore, in the Blueprint, there is **no fallback grant path** for a no-DataAsset
  reward actor: grant/acquire requires at least one valid `RewardEffects` element whose
  `Activate()` ends and triggers `OnEndedDelegate` with `bIsSpendSearchCost == true`.

### 8. Other search Blueprints

- `BP_SendEventVolume` (`18` statements, one entry
  `BndEvt__..._ComponentBeginOverlapSignature...` `@68` L0007): the K2 gate is a
  one-shot; first overlap reaches `@15`:
  `BCS_ChobiLibrary.SendChobiEvent(self, GameplayTag{'Bacchus.Event.Script.Event010.00'})`;
  gate closes (`@56`/`@103` `Temp_bool_IsClosed_Variable=true`) so later overlaps
  return. The event tag is a literal in bytecode, not a serialized CDO property.
- `BP_ApproachMessage`: `ExecuteUbergraph` has only `goto *EntryPoint; return` at
  `@10` (3 statements); `ReceiveActorBeginOverlap` wrapper stores `OtherActor` and
  jumps to that empty return. Components are `DefaultSceneRoot` + `Trigger`
  (BoxComponent); parent is `BCS_ApproachMessageActor`.
- `BP_LookPlayerCamera`: parent `Actor`; `UserConstructionScript` (16 statements) and
  `BeginPlay` (`@1055`) build an MID on `Plane` with `BaseM_UnLitMasked_RemovePostProcess`,
  set `Texture` parameter, set relative scale = `BuiltTextureSize / 1000`, and relative
  location Z = `(BuiltTextureSize.Y / 1000) * 50` (compile-time constant 1000,
  `50.0`); `BeginPlay` sources the texture from
  `BCS_PlayerProgressSubsystem.GetFamTableGameLevel()` ->
  `GetGameLevelData(level)` -> `SearchFamTexture` (soft ref, `IsValid`/`IsValidSoftObjectReference`/
  `LoadAsset_Blocking`/cast `Texture2D`). Tick (`@10`): projects actor location and
  camera location onto plane `Z=0` via `ProjectPointOnToPlane(p, (0,0,0), (0,0,1))`,
  `FindLookAtRotation(cameraProj, actorProj)` (note argument order in bytecode:
  `FindLookAtRotation(cameraProjected, actorProjected)`), `ComposeRotators(lookrot,
  (Pitch=0, Yaw=90, Roll=0))`, sets actor rotation. CDO default texture is
  `T_FAM_STAND1_I_TYPEA`.
- `BP_WarpPoint`: no functions; CDO exists with no serialized properties; components
  `DefaultSceneRoot`, `Arrow`, `Camera`.

## Changes

New files on branch `agent-2/help-p06` (no edits to main, `bin/**`, `TASK.md`,
`.agent/**`, `board/tasks.json`, `skills/**`, or other agents' reports):

| File | Purpose |
|---|---|
| `tools/ue5/search_bp_dump/SearchBpDump.csproj` | .NET 10 CUE4Parse dumper project (`CUE4Parse` 1.2.2.202612; `GAME_UE5_8`; mappings generated from shipping executable, usmap sha256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`) |
| `tools/ue5/search_bp_dump/Program.cs` | `--filter` repeatable, `--bp-only`, `--list-only`; emits schema `dgps4.search_bp_bytecode/2` with `StatementIndex`, `struct_fields` (`UStruct.SuperStruct`, `UClass.ClassDefaultObject`), CDO properties, K2 bytecode, errors. Build: 0 warnings, 0 errors |
| `tools/gameplay/k2_bytecode_printer.py` | Linearizes K2 bytecode with statement labels and byte offsets; resolves jumps, `EX_SkipOffsetConst` latent skips, `EX_PushExecutionFlow` returns, `EX_SwitchValue` cases; emits per-function calls, virtual calls, entry map, constants, locals, instance variables, per-statement `statement_edges`; writes listing and `dgps4.search_bp_bytecode_summary/2` JSON |
| `analysis/gameplay/p06_agent2_search_bp_summary.json` | Compact derived summary of all 11 search packages / 74 functions (369,033 bytes; sha256 `467d18eb94cfe5c86baddfb90f1d4ccee42a751e9c883acb67c3d68640ea1786`) |
| `analysis/gameplay/p06_agent2_search_bp_k2_listing.md` | Human-readable linearized K2 listing for all 74 functions (122,843 bytes; sha256 `332169da3f0a1a98b8b5302f9a55abe918f2e4f2d6fd66d6fd7557567998d658`) |
| `tools/gameplay/verify_search_bp_k2.py` | Deterministic invariant checker (169 checks) over the committed summary (and optionally the raw dump hash); passes 169/0 |
| `reports/helpers/p06-agent-2.md` | This report |

Raw derived dump (`C:\Users\RDP\AppData\Local\Temp\opencode\search_bp_bytecode_raw.json`,
1,710,569 bytes, sha256 `d16794208a602afddda77c1e5996263c82e6c6fd56a65bb2b750ca6974c26dfc`)
is intentionally **not** committed (kept in temp; reproducible from originals with the
committed dumper + printer). No `.uasset`, `.exe`, or original game files are committed.

## Verification

All commands run from `C:\dgps4-a2\repo` (PowerShell, with
`$env:PYTHONIOENCODING='utf-8'` for non-ASCII strings):

1. Build dumper (clean, `Release`, net10.0):
   `dotnet build tools/ue5/search_bp_dump/SearchBpDump.csproj -c Release`
   -> `Build succeeded. 0 Warning(s) 0 Error(s)`.
2. Dump 11 search packages:
   `dotnet run --project tools/ue5/search_bp_dump -c Release --no-build -- --bp-only --bp-out C:\Users\RDP\AppData\Local\Temp\opencode\search_bp_bytecode_raw.json --filter "Gameplay/Search/InteractObject/BP_" --filter "Gameplay/Search/Rabbit/BP_" --filter "Gameplay/Search/Player/BP_Player_Search" --filter "Gameplay/Search/Player/Ability/GA_SearchMode" --filter "Gameplay/Search/Other/BP_" --filter "Gameplay/Prop/BP_LookPlayerCamera" --filter "Gameplay/Volume/BP_SendEventVolume"`
   -> `[bp] packages=11 functions=74 bytecode_exprs=1228 wrote ... (1710569 chars, sha256=d16794208a602afddda77c1e5996263c82e6c6fd56a65bb2b750ca6974c26dfc)`;
   no errors (`error_count=0`, `errors=[]`); schema `dgps4.search_bp_bytecode/2`,
   `egame=GAME_UE5_8`.
3. Generate committed derived artifacts:
   `python tools/gameplay/k2_bytecode_printer.py C:\Users\RDP\AppData\Local\Temp\opencode\search_bp_bytecode_raw.json --listing-out C:\Users\RDP\AppData\Local\Temp\opencode\k2_full_listing.md --summary-out analysis\gameplay\p06_agent2_search_bp_summary.json`
   -> listing 74 functions; summary schema `dgps4.search_bp_bytecode_summary/2`,
   11 packages, 74 functions, source dump sha256 matches above. Listing copied to
   `analysis/gameplay/p06_agent2_search_bp_k2_listing.md`; hashes recorded above.
4. Invariant verification:
   `python tools/gameplay/verify_search_bp_k2.py --raw C:\Users\RDP\AppData\Local\Temp\opencode\search_bp_bytecode_raw.json`
   -> exit code `0`; `Summary: 169 passed, 0 failed`.
   Checks cover: schema/hashes/counts, all 11 `SuperStruct` parents, all CDO defaults
   listed above, every event entry offset/label, key control-flow edges (including
   delayed latent skips and switch offsets), per-function call/virtual-call/constant
   sets, reward grant semantics and cleanup, Player_Search start/input/end flow,
   all GA ubergraph entries and behaviors, Rabbit coin loops, SendEventVolume tag and
   one-shot gate, ApproachMessage empty overlap, LookPlayerCamera material/rotation/
   texture formula, and the only unresolved statement targets (nested `EX_SwitchValue`
   internals at reward offsets `5237/5251/5260` and player offsets `2516/2530/2539`,
   both in `K2Node_Select` bytecode). The switch internals do not affect the resolved
   default/true/false edges documented above.
5. Cross-check decoded scripts (read-only against peer artifact):
   a small read-only dump of `analysis/gameplay/event_scripts_decoded.json` (0 errors,
   126 assets) confirmed the command/condition sequences for `CS_Search_InteractSoul`,
   `CS_Search_Rabbit`, `CS_Search_StartFromWin`, and `CS_Search_StartFromLose` listed in
   Findings §3. (Decoded artifact is from agent-1/peers; not rebuilt in this slice.)
6. Supplemental check (not committed): widget search dump produced
   `search_bp_widgets_raw.json` (14 packages, 64 functions, 493 expressions,
   sha256 `66c39109ef539325987c90016b683d802119d13d16dc2aaf0597008894b7f63f`);
   the search-flow findings above rely on the 11 committed search packages, not on the
   supplemental widget dump.

## Handoff / Next steps

- **U12 status:** search Blueprint K2 bytecode is now disassembled and linearized for
  the 11 search packages (74 functions). Remaining U12-adjacent items for the owner:
  the widget packages (`WB_Choise`, `WB_Coin`, `WB_CommonDialogue_ForSearch`,
  `WB_InteractInputButton`, `WB_SearchMode`, etc.) if UI-internal behavior is needed;
  a supplemental widget dump exists in temp from this helper if useful.
- **U05 next probe:** confirm whether `BCS_ChobiCondition_RabbitHasMemo` or the native
  script executor keeps any once-per-rabbit state; the BP + decoded script show
  `AddCoin 50` runs unconditionally on every script execution and `TROPHY_32` fires
  before the condition. Also decompile native `BCS_InteractObject_Rabbit` focus/script
  dispatch and `BCS_ChobiCommand_AddCoin`/`ShowRabbitMemo` to close the runtime side.
- **U18 next probe:** inspect native `BCS_InteractObjectReward` / `BCS_InteractObject`
  defaults and null-handling for actors with no `InteractPointData`; Blueprint confirms
  there is no BP fallback script/grant and zero-iteration `RewardEffects` behavior. The
  native `OnEndedDelegate` / `Activate()` implementations for concrete reward effects
  (e.g. coin/key item effects) remain to be mapped to know which effects ever fire
  `OnEndedDelegate`.
- **Grant path integration:** the `Bacchus.Event.InteractReward.Granted` event is the
  bridge to `SearchModeSubsystem.ReduceSearchCount()` in
  `GA_SearchMode_Player_SearchInteractObject`. The native `BCS_GlobalAbilitySystem` and
  `BCS_SearchModeSubsystem` implementations remain other agents' scope; the Blueprint
  literals and offsets above are ready to cite in `search_rules_recovered.md`.
- **StartFromLose cross-check:** bytecode shows `DecreseFamAlcohol` as
  `SetCurrentAlcohol(FTrunc(AlcoholCurrent * 0.1), false)`; owner should reconcile that
  literal formula with native `SetCurrentAlcohol` semantics and with the decoded
  `SearchResumed {bNegate:true}` conditions before finalizing search rules.
- Report/helper branch: `agent-2/help-p06`; deliver via
  `python bin\ps4-git.py deliver 2 p06 "..."`, then
  `python bin\fleet-board.py validate p06 --agent 2 --helper` and
  `python bin\fleet-board.py helper-done p06 --agent 2 --note "..."`.
