# GA_MainGameState_BustBartender ubergraph digest (fix12 agent-46)

- probe sha256: `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`
- asset: `/Game/Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset`
- ubergraph statements: 18
- return sentinel: @401

## Function entries

- `Execute` -> ExecuteUbergraph @182

## Local call sites (within this class)


## Functions never called internally

- `Execute`

## Object constants

- `WidgetBlueprintGeneratedClass:WB_MainGame_C` @ [203]

## Delay latent calls

- @346 Delay(0.5s) resume@26

## Roots / milestones (shortest witness chains)

### Execute @182
- **WB_MainGame_const** @203 [via @182]: `const WidgetBlueprintGeneratedClass:WB_MainGame_C`
  - witness: `call Execute() > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C`
- **objcall_Pop_Coin_UI** @310 [via @182]: `objcall Pop Coin UI`
  - witness: `call Execute() > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI`
- **CalcVictoryCoinReward** @56 [via resume@26]: `set CallFunc_CalcVictoryCoinReward_ReturnValue ; call CalcVictoryCoinReward()`
  - witness: `const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward()`
- **AddCoin_call** @136 [via resume@26]: `call AddCoin()`
  - witness: `const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward() > const Class:BCS_PlayerProgressSubsystem > call AddCoin()`
- **PopCoin_Delay_0_5** @346 [via @182]: `call Delay() ; Delay(0.5s) resume@26`
  - witness: `call Execute() > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI > call Delay() > Delay(0.5s) resume@26`
- latent @346 -> resume@26 after `call Delay() ; Delay(0.5s) resume@26` (via @182)

