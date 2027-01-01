# GA_MainGameState_BustBartender ubergraph digest (fix12 agent-46)

- probe sha256: `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`
- asset: `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`
- ubergraph statements: 334
- return sentinel: @8573

## Function entries

- `EventReceived_334C80334531415DF37D4E8B059837AB` -> ExecuteUbergraph @2621
- `OnTimelineFinished_6DCE9B88444703BF4A4526BED5D1E9C7` -> ExecuteUbergraph @3988
- `OnTimelineUpdate_6DCE9B88444703BF4A4526BED5D1E9C7` -> ExecuteUbergraph @4207
- `OnFailed_9DDB310C496DD206FCBDC2B570A3F23B` -> ExecuteUbergraph @4239
- `OnAborted_9DDB310C496DD206FCBDC2B570A3F23B` -> ExecuteUbergraph @4259
- `OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B` -> ExecuteUbergraph @4279
- `OnStarted_9DDB310C496DD206FCBDC2B570A3F23B` -> ExecuteUbergraph @4299
- `EventReceived_344672E54150CD98197E418DAF8970EC` -> ExecuteUbergraph @5625
- `K2_ActivateAbility` -> ExecuteUbergraph @6087
- `EventReceived_D20FDB994A88EB75648139BBB4D9895D` -> ExecuteUbergraph @6796
- `OnPressedAccept` -> ExecuteUbergraph @6828
- `Bust` -> ExecuteUbergraph @6909
- `Result` -> ExecuteUbergraph @7155
- `OnPressed_Event` -> ExecuteUbergraph @7235
- `Start CoinFlip` -> ExecuteUbergraph @7297
- `Start Select Reward Item` -> ExecuteUbergraph @7302
- `OnSelectGoOutBar` -> ExecuteUbergraph @7519
- `OnSelectDrinkCoutinue` -> ExecuteUbergraph @7657
- `Choise Get Special Item` -> ExecuteUbergraph @7795
- `OnPressedRight_Event` -> ExecuteUbergraph @8172
- `OnPressedLeft_Event` -> ExecuteUbergraph @8247
- `Wait Item Select` -> ExecuteUbergraph @8344
- `Wait Check Unhover` -> ExecuteUbergraph @8349
- `Restart Check Unhover` -> ExecuteUbergraph @8354
- `After Reject` -> ExecuteUbergraph @8359
- `PopCoin` -> ExecuteUbergraph @8364

## Functions without an ExecuteUbergraph entry (non-ubergraph bodies)

- `Add SpecialItems` (2 statements)
- `AddRewardByRandom` (4 statements)

## Local call sites (within this class)

- `After Reject` <- @8329 ((shared ubergraph code))
- `Bust` <- @830 ((shared ubergraph code))
- `Bust` <- @6168 ((shared ubergraph code))
- `Choise Get Special Item` <- @5813 ((shared ubergraph code))
- `OnPressedAccept` <- @1521 ((shared ubergraph code))
- `OnPressedAccept` <- @8177 ((shared ubergraph code))
- `PopCoin` <- @5828 ((shared ubergraph code))
- `Restart Check Unhover` <- @8228 ((shared ubergraph code))
- `Result` <- @7282 ((shared ubergraph code))
- `Start CoinFlip` <- @6153 ((shared ubergraph code))
- `Wait Check Unhover` <- @8157 ((shared ubergraph code))

## Functions never called internally

- `EventReceived_334C80334531415DF37D4E8B059837AB`
- `EventReceived_344672E54150CD98197E418DAF8970EC`
- `EventReceived_D20FDB994A88EB75648139BBB4D9895D`
- `OnAborted_9DDB310C496DD206FCBDC2B570A3F23B`
- `OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B`
- `OnFailed_9DDB310C496DD206FCBDC2B570A3F23B`
- `OnPressedLeft_Event`
- `OnPressedRight_Event`
- `OnPressed_Event`
- `OnSelectDrinkCoutinue`
- `OnSelectGoOutBar`
- `OnStarted_9DDB310C496DD206FCBDC2B570A3F23B`
- `OnTimelineFinished_6DCE9B88444703BF4A4526BED5D1E9C7`
- `OnTimelineUpdate_6DCE9B88444703BF4A4526BED5D1E9C7`
- `Start Select Reward Item`
- `Wait Item Select`

## Object constants

- `BlueprintGeneratedClass:BP_SkillItem_C` @ [3328]
- `BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C` @ [1088]
- `CBS_ScriptAsset:CS_Battle_Win` @ [4429]
- `CBS_ScriptAsset:CS_EVENT_010_00` @ [4410]
- `CurveFloat:CurveFloat_WinItemDrop` @ [3758]
- `WidgetBlueprintGeneratedClass:WB_Choise_C` @ [7795]
- `WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C` @ [6959]
- `WidgetBlueprintGeneratedClass:WB_CoinFlip_C` @ [4963]
- `WidgetBlueprintGeneratedClass:WB_Ending_Kari_C` @ [7519, 7657]
- `WidgetBlueprintGeneratedClass:WB_MainGame_C` @ [1378, 8375]
- `WidgetBlueprintGeneratedClass:WB_MainGame_SelectSkillItem_Hover_C` @ [2438]

## Delay latent calls

- @1687 Delay(3s) resume@1367
- @5982 Delay(2s) resume@1742
- @7100 Delay(2s) resume@15
- @8518 Delay(0.5s) resume@1536

## Roots / milestones (shortest witness chains)

### K2_ActivateAbility @6087
- **MarkFamWon** @4349 [via @6087]: `set CallFunc_MarkFamWon_ReturnValue ; call MarkFamWon()`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon()`
- **RunScriptAsync** @4546 [via @6087]: `call RunScriptAsync()`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win > set Temp_struct_Variable_2 > call RunScriptAsync()`
- **Select_CS_EVENT_010_00** @4410 [via @6087]: `set Temp_object_Variable_1 ; const CBS_ScriptAsset:CS_EVENT_010_00`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00`
- **Select_CS_Battle_Win** @4429 [via @6087]: `set Temp_object_Variable_2 ; const CBS_ScriptAsset:CS_Battle_Win`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win`
- **bIsRecoverCoinFlip_branch** @6117 [via @6087]: `ifnot bIsRecoverCoinFlip -> 6168`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168`
- **WB_CoinFlip_create** @4963 [via @6087]: `const WidgetBlueprintGeneratedClass:WB_CoinFlip_C ; call Create()`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Start CoinFlip > jump->7160 > push 7170 > jump->4963 > const WidgetBlueprintGeneratedClass:WB_CoinFlip_C > call Create()`
- **bind_OnPressed_Event** @7170 [via @6087]: `bind OnPressed_Event`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Start CoinFlip > jump->7160 > push 7170 > jump->4963 > const WidgetBlueprintGeneratedClass:WB_CoinFlip_C > call Create() > set WB CoinFlip > call AddToViewport() > bind OnPressed_Event`
- **localcall_Bust** @6168 [via @6087]: `localcall Bust`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Bust`
- **localcall_Start_CoinFlip** @6153 [via @6087]: `localcall Start CoinFlip`
  - witness: `const Class:BCS_MainGameSubsystem > ifnot bIsRecoverCoinFlip -> 6168 > localcall Start CoinFlip`

### Bust @6909
- **MarkFamWon** @4349 [via @6909]: `set CallFunc_MarkFamWon_ReturnValue ; call MarkFamWon()`
  - witness: `jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon()`
- **RunScriptAsync** @4546 [via @6909]: `call RunScriptAsync()`
  - witness: `jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win > set Temp_struct_Variable_2 > call RunScriptAsync()`
- **Select_CS_EVENT_010_00** @4410 [via @6909]: `set Temp_object_Variable_1 ; const CBS_ScriptAsset:CS_EVENT_010_00`
  - witness: `jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00`
- **Select_CS_Battle_Win** @4429 [via @6909]: `set Temp_object_Variable_2 ; const CBS_ScriptAsset:CS_Battle_Win`
  - witness: `jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win`

### Start CoinFlip @7297
- **WB_CoinFlip_create** @4963 [via @7297]: `const WidgetBlueprintGeneratedClass:WB_CoinFlip_C ; call Create()`
  - witness: `jump->7160 > push 7170 > jump->4963 > const WidgetBlueprintGeneratedClass:WB_CoinFlip_C > call Create()`
- **bind_OnPressed_Event** @7170 [via @7297]: `bind OnPressed_Event`
  - witness: `jump->7160 > push 7170 > jump->4963 > const WidgetBlueprintGeneratedClass:WB_CoinFlip_C > call Create() > set WB CoinFlip > call AddToViewport() > bind OnPressed_Event`

### OnPressed_Event @7235
- **MarkFamWon** @4349 [via resume@15]: `set CallFunc_MarkFamWon_ReturnValue ; call MarkFamWon()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon()`
- **RunScriptAsync** @4546 [via resume@15]: `call RunScriptAsync()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win > set Temp_struct_Variable_2 > call RunScriptAsync()`
- **Select_CS_EVENT_010_00** @4410 [via resume@15]: `set Temp_object_Variable_1 ; const CBS_ScriptAsset:CS_EVENT_010_00`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00`
- **Select_CS_Battle_Win** @4429 [via resume@15]: `set Temp_object_Variable_2 ; const CBS_ScriptAsset:CS_Battle_Win`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win`
- **localcall_Result** @7282 [via @7235]: `localcall Result`
  - witness: `vcall RemoveFromParent > set WB CoinFlip > localcall Result`
- **CoinFlip_Result_RandomBool** @6919 [via @7235]: `set CallFunc_RandomBool_ReturnValue ; call RandomBool()`
  - witness: `vcall RemoveFromParent > set WB CoinFlip > localcall Result > jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool()`
- **WB_CoinFlipResult_create** @6959 [via @7235]: `const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C ; call Create()`
  - witness: `vcall RemoveFromParent > set WB CoinFlip > localcall Result > jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool() > set CoinFlip Result > const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C > call Create()`
- **Shuffle_false** @95 [via resume@15]: `call Shuffle()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle()`
- **Glass_Restart_objcall** @793 [via resume@15]: `objcall Restart`
  - witness: `const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > set Temp_int_Array_Index_Variable_2 > push 1293 > const Class:BCS_MainGameSubsystem > set CallFunc_IsValid_ReturnValue_8 > const Class:BCS_MainGameSubsystem > set K2Node_DynamicCast_AsBP_Glass > set K2Node_DynamicCast_bSuccess_1 > objcall Restart`
- **Turn_End_event** @875 [via resume@15]: `call SendGameplayEventToAll() ; event Bacchus.Event.Turn.End`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End`
- **ChoiseSkillItem_GiveAbility** @1088 [via resume@15]: `set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue ; const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C ; call GiveAbilityAndActivateOnceWithEventData()`
  - witness: `ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End > call GetAbilitySystemComponentFromActorInfo() > set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue > const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C > call GiveAbilityAndActivateOnceWithEventData()`
- **K2_EndAbility_vcall** @1278 [via resume@15]: `vcall K2_EndAbility`
  - witness: `const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End > call GetAbilitySystemComponentFromActorInfo() > set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue > const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C > call GiveAbilityAndActivateOnceWithEventData() > vcall K2_EndAbility`
- **localcall_Bust** @830 [via resume@15]: `localcall Bust`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust`
- **Delay_2s** @7100 [via @7235]: `call Delay() ; Delay(2s) resume@15`
  - witness: `vcall RemoveFromParent > set WB CoinFlip > localcall Result > jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool() > set CoinFlip Result > const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C > call Create() > call SetBoolPropertyByName() > set CallFunc_AddToPlayerScreen_ReturnValue_4 > call AddToPlayerScreen() > call Delay() > Delay(2s) resume@15`
- latent @7100 -> resume@15 after `call Delay() ; Delay(2s) resume@15` (via @7235)

### Result @7155
- **MarkFamWon** @4349 [via resume@15]: `set CallFunc_MarkFamWon_ReturnValue ; call MarkFamWon()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon()`
- **RunScriptAsync** @4546 [via resume@15]: `call RunScriptAsync()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win > set Temp_struct_Variable_2 > call RunScriptAsync()`
- **Select_CS_EVENT_010_00** @4410 [via resume@15]: `set Temp_object_Variable_1 ; const CBS_ScriptAsset:CS_EVENT_010_00`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00`
- **Select_CS_Battle_Win** @4429 [via resume@15]: `set Temp_object_Variable_2 ; const CBS_ScriptAsset:CS_Battle_Win`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust > jump->6183 > jump->4319 > const Class:BCS_PlayerProgressSubsystem > set CallFunc_MarkFamWon_ReturnValue > call MarkFamWon() > set Temp_bool_Variable > set Temp_object_Variable_1 > const CBS_ScriptAsset:CS_EVENT_010_00 > set Temp_object_Variable_2 > const CBS_ScriptAsset:CS_Battle_Win`
- **CoinFlip_Result_RandomBool** @6919 [via @7155]: `set CallFunc_RandomBool_ReturnValue ; call RandomBool()`
  - witness: `jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool()`
- **WB_CoinFlipResult_create** @6959 [via @7155]: `const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C ; call Create()`
  - witness: `jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool() > set CoinFlip Result > const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C > call Create()`
- **Shuffle_false** @95 [via resume@15]: `call Shuffle()`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle()`
- **Glass_Restart_objcall** @793 [via resume@15]: `objcall Restart`
  - witness: `const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > set Temp_int_Array_Index_Variable_2 > push 1293 > const Class:BCS_MainGameSubsystem > set CallFunc_IsValid_ReturnValue_8 > const Class:BCS_MainGameSubsystem > set K2Node_DynamicCast_AsBP_Glass > set K2Node_DynamicCast_bSuccess_1 > objcall Restart`
- **Turn_End_event** @875 [via resume@15]: `call SendGameplayEventToAll() ; event Bacchus.Event.Turn.End`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End`
- **ChoiseSkillItem_GiveAbility** @1088 [via resume@15]: `set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue ; const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C ; call GiveAbilityAndActivateOnceWithEventData()`
  - witness: `ifnot CoinFlip Result -> 830 > const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End > call GetAbilitySystemComponentFromActorInfo() > set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue > const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C > call GiveAbilityAndActivateOnceWithEventData()`
- **K2_EndAbility_vcall** @1278 [via resume@15]: `vcall K2_EndAbility`
  - witness: `const Class:BCS_MainGameSubsystem > call Shuffle() > set Temp_int_Loop_Counter_Variable > set Temp_int_Array_Index_Variable_2 > const Class:BCS_MainGameSubsystem > set CallFunc_Array_Length_ReturnValue_2 > set CallFunc_Less_IntInt_ReturnValue_2 > ifnot CallFunc_Less_IntInt_ReturnValue_2 -> 845 > const Class:BCS_GlobalAbilitySystem > call SendGameplayEventToAll() > event Bacchus.Event.Turn.End > call GetAbilitySystemComponentFromActorInfo() > set CallFunc_GiveAbilityAndActivateOnceWithEventData_ReturnValue > const BlueprintGeneratedClass:GA_MainGameState_ChoiseSkillItem_C > call GiveAbilityAndActivateOnceWithEventData() > vcall K2_EndAbility`
- **localcall_Bust** @830 [via resume@15]: `localcall Bust`
  - witness: `vcall RemoveFromParent > ifnot CoinFlip Result -> 830 > localcall Bust`
- **Delay_2s** @7100 [via @7155]: `call Delay() ; Delay(2s) resume@15`
  - witness: `jump->6914 > push 6959 > set CallFunc_RandomBool_ReturnValue > call RandomBool() > set CoinFlip Result > const WidgetBlueprintGeneratedClass:WB_CoinFlipResult_C > call Create() > call SetBoolPropertyByName() > set CallFunc_AddToPlayerScreen_ReturnValue_4 > call AddToPlayerScreen() > call Delay() > Delay(2s) resume@15`
- latent @7100 -> resume@15 after `call Delay() ; Delay(2s) resume@15` (via @7155)

### Start Select Reward Item @7302
- **SkillItem_Hovered_event** @6188 [via @7302]: `call WaitGameplayEvent() ; event Bacchus.Event.SkillItem.Hovered`
  - witness: `call SetObjectPropertyByName() > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > call FinishSpawningActor() > set CallFunc_Array_Add_ReturnValue > const CurveFloat:CurveFloat_WinItemDrop > call TimelineFloat() > set CallFunc_IsValid_ReturnValue_4 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Selected > set CallFunc_IsValid_ReturnValue_10 > push 2840 > jump->6188 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Hovered`
- **SkillItem_UnHovered_event** @2840 [via @7302]: `call WaitGameplayEvent() ; event Bacchus.Event.SkillItem.UnHovered`
  - witness: `call MakeTransform() > call FinishSpawningActor() > set CallFunc_Array_Add_ReturnValue > const CurveFloat:CurveFloat_WinItemDrop > call TimelineFloat() > set CallFunc_IsValid_ReturnValue_4 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Selected > set CallFunc_IsValid_ReturnValue_10 > push 2840 > jump->6188 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Hovered > set CallFunc_IsValid_ReturnValue_5 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.UnHovered`
- **SkillItem_Selected_event** @7332 [via @7302]: `call WaitGameplayEvent() ; event Bacchus.Event.SkillItem.Selected`
  - witness: `set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass() > call SetBoolPropertyByName() > call SetObjectPropertyByName() > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > call FinishSpawningActor() > set CallFunc_Array_Add_ReturnValue > const CurveFloat:CurveFloat_WinItemDrop > call TimelineFloat() > set CallFunc_IsValid_ReturnValue_4 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Selected`
- **BP_SkillItem_spawn** @3328 [via @7302]: `const BlueprintGeneratedClass:BP_SkillItem_C ; call BeginDeferredActorSpawnFromClass()`
  - witness: `push 7322 > push 7332 > jump->6375 > push 6395 > vcall Add SpecialItems > const Class:BCS_MainGameSubsystem > set CallFunc_K2_GetActorLocation_ReturnValue > set CallFunc_Add_VectorVector_ReturnValue_1 > set CallFunc_Add_VectorVector_ReturnValue_2 > set Item Location > jump->3179 > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass()`
- **spawn_IsReady_true** @3372 [via @7302]: `call SetBoolPropertyByName()`
  - witness: `push 7332 > jump->6375 > push 6395 > vcall Add SpecialItems > const Class:BCS_MainGameSubsystem > set CallFunc_K2_GetActorLocation_ReturnValue > set CallFunc_Add_VectorVector_ReturnValue_1 > set CallFunc_Add_VectorVector_ReturnValue_2 > set Item Location > jump->3179 > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass() > call SetBoolPropertyByName()`
- **spawn_SkillItemData** @3405 [via @7302]: ``
  - witness: `push 7332 > jump->6375 > push 6395 > vcall Add SpecialItems > const Class:BCS_MainGameSubsystem > set CallFunc_K2_GetActorLocation_ReturnValue > set CallFunc_Add_VectorVector_ReturnValue_1 > set CallFunc_Add_VectorVector_ReturnValue_2 > set Item Location > jump->3179 > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass() > call SetBoolPropertyByName()`
- **FinishSpawningActor** @3650 [via @7302]: `call FinishSpawningActor()`
  - witness: `set CallFunc_K2_GetActorLocation_ReturnValue > set CallFunc_Add_VectorVector_ReturnValue_1 > set CallFunc_Add_VectorVector_ReturnValue_2 > set Item Location > jump->3179 > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass() > call SetBoolPropertyByName() > call SetObjectPropertyByName() > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > call FinishSpawningActor()`
- **TimelineFloat_WinItemDrop** @3758 [via @7302]: `const CurveFloat:CurveFloat_WinItemDrop ; call TimelineFloat()`
  - witness: `set Item Location > jump->3179 > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > const BlueprintGeneratedClass:BP_SkillItem_C > call BeginDeferredActorSpawnFromClass() > call SetBoolPropertyByName() > call SetObjectPropertyByName() > set CallFunc_Add_VectorVector_ReturnValue > set CallFunc_MakeTransform_ReturnValue > call MakeTransform() > call FinishSpawningActor() > set CallFunc_Array_Add_ReturnValue > const CurveFloat:CurveFloat_WinItemDrop > call TimelineFloat()`

### Wait Item Select @8344
- **SkillItem_Selected_event** @7332 [via @8344]: `call WaitGameplayEvent() ; event Bacchus.Event.SkillItem.Selected`
  - witness: `jump->7332 > call WaitGameplayEvent() > event Bacchus.Event.SkillItem.Selected`

### EventReceived_344672E54150CD98197E418DAF8970EC @5625
- **K2_EndAbility_vcall** @2423 [via resume@1536 > resume@1367 > resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **localcall_PopCoin** @5828 [via @5625]: `localcall PopCoin`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall PopCoin`
- **localcall_Choise_Get_Special_Item** @5813 [via @5625]: `localcall Choise Get Special Item`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall Choise Get Special Item`
- **localcall_OnPressedAccept** @1521 [via resume@1536 > resume@1367]: `localcall OnPressedAccept`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI > localcall OnPressedAccept`
- **BP_SkillItem_spawn** @5652 [via @5625]: `set K2Node_DynamicCast_AsBP_Skill_Item_1`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1`
- **bIsSpecial_branch** @5755 [via @5625]: `ifnot bIsSpecial -> 5828`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828`
- **WB_Choise_create** @7795 [via @5625]: `const WidgetBlueprintGeneratedClass:WB_Choise_C ; call Create()`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall Choise Get Special Item > const WidgetBlueprintGeneratedClass:WB_Choise_C > call Create()`
- **WB_MainGame_const** @8375 [via @5625]: `const WidgetBlueprintGeneratedClass:WB_MainGame_C`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall PopCoin > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C`
- **objcall_Pop_Coin_UI** @8482 [via @5625]: `objcall Pop Coin UI`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall PopCoin > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI`
- **objcall_Out_Coin_UI** @1485 [via resume@1536 > resume@1367]: `objcall Out Coin UI`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI`
- **CalcVictoryCoinReward** @1596 [via resume@1536]: `set CallFunc_CalcVictoryCoinReward_ReturnValue ; call CalcVictoryCoinReward()`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward()`
- **AddCoin_call** @1646 [via resume@1536]: `call AddCoin()`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward() > call AddCoin()`
- **PopCoin_Delay_0_5** @8518 [via @5625]: `call Delay() ; Delay(0.5s) resume@1536`
  - witness: `set Temp_struct_Variable_3 > set K2Node_DynamicCast_AsBP_Skill_Item_1 > set K2Node_DynamicCast_bSuccess_2 > set Selected SkillItem > ifnot bIsSpecial -> 5828 > localcall PopCoin > setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI > call Delay() > Delay(0.5s) resume@1536`
- **Delay_3s** @1687 [via resume@1536]: `call Delay() ; Delay(3s) resume@1367`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward() > call AddCoin() > call Delay() > Delay(3s) resume@1367`
- **Delay_2s** @5982 [via resume@1536 > resume@1367]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI > localcall OnPressedAccept > push 6077 > set CallFunc_IsValid_ReturnValue_9 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @8518 -> resume@1536 after `call Delay() ; Delay(0.5s) resume@1536` (via @5625)
- latent @1687 -> resume@1367 after `call Delay() ; Delay(3s) resume@1367` (via resume@1536)
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via resume@1536 > resume@1367)

### Choise Get Special Item @7795
- **WB_Choise_create** @7795 [via @7795]: `const WidgetBlueprintGeneratedClass:WB_Choise_C ; call Create()`
  - witness: `const WidgetBlueprintGeneratedClass:WB_Choise_C > call Create()`

### OnPressedLeft_Event @8247
- **K2_EndAbility_vcall** @2423 [via resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **Delay_2s** @5982 [via @8247]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `push 8293 > vcall K2_DestroyActor > jump->3103 > set CallFunc_IsValid_ReturnValue_3 > vcall RemoveFromParent > localcall After Reject > jump->6077 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via @8247)

### OnPressedRight_Event @8172
- **K2_EndAbility_vcall** @2423 [via resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **localcall_OnPressedAccept** @8177 [via @8172]: `localcall OnPressedAccept`
  - witness: `push 8192 > localcall OnPressedAccept`
- **Delay_2s** @5982 [via @8172]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `push 8192 > localcall OnPressedAccept > push 6077 > set CallFunc_IsValid_ReturnValue_9 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via @8172)

### PopCoin @8364
- **K2_EndAbility_vcall** @2423 [via resume@1536 > resume@1367 > resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **localcall_OnPressedAccept** @1521 [via resume@1536 > resume@1367]: `localcall OnPressedAccept`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI > localcall OnPressedAccept`
- **WB_MainGame_const** @8375 [via @8364]: `const WidgetBlueprintGeneratedClass:WB_MainGame_C`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C`
- **objcall_Pop_Coin_UI** @8482 [via @8364]: `objcall Pop Coin UI`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI`
- **objcall_Out_Coin_UI** @1485 [via resume@1536 > resume@1367]: `objcall Out Coin UI`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI`
- **CalcVictoryCoinReward** @1596 [via resume@1536]: `set CallFunc_CalcVictoryCoinReward_ReturnValue ; call CalcVictoryCoinReward()`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward()`
- **AddCoin_call** @1646 [via resume@1536]: `call AddCoin()`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward() > call AddCoin()`
- **PopCoin_Delay_0_5** @8518 [via @8364]: `call Delay() ; Delay(0.5s) resume@1536`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Pop Coin UI > call Delay() > Delay(0.5s) resume@1536`
- **Delay_3s** @1687 [via resume@1536]: `call Delay() ; Delay(3s) resume@1367`
  - witness: `const Class:BCS_PlayerProgressSubsystem > const Class:BCS_MainGameSubsystem > set CallFunc_CalcVictoryCoinReward_ReturnValue > call CalcVictoryCoinReward() > call AddCoin() > call Delay() > Delay(3s) resume@1367`
- **Delay_2s** @5982 [via resume@1536 > resume@1367]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `setarray CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 > const WidgetBlueprintGeneratedClass:WB_MainGame_C > objcall Out Coin UI > localcall OnPressedAccept > push 6077 > set CallFunc_IsValid_ReturnValue_9 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @8518 -> resume@1536 after `call Delay() ; Delay(0.5s) resume@1536` (via @8364)
- latent @1687 -> resume@1367 after `call Delay() ; Delay(3s) resume@1367` (via resume@1536)
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via resume@1536 > resume@1367)

### OnPressedAccept @6828
- **K2_EndAbility_vcall** @2423 [via resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **Delay_2s** @5982 [via @6828]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `push 6077 > set CallFunc_IsValid_ReturnValue_9 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via @6828)

### EventReceived_334C80334531415DF37D4E8B059837AB @2621

### After Reject @8359
- **K2_EndAbility_vcall** @2423 [via resume@1742]: `vcall K2_EndAbility`
  - witness: `push 2246 > set Temp_int_Loop_Counter_Variable_2 > set Temp_int_Array_Index_Variable_1 > set CallFunc_Array_Length_ReturnValue_1 > set CallFunc_Less_IntInt_ReturnValue_1 > ifnot CallFunc_Less_IntInt_ReturnValue_1 -> 2204 > vcall StartCameraFade > const Class:BCS_SearchModeSubsystem > call Start() > vcall K2_EndAbility`
- **Delay_2s** @5982 [via @8359]: `call Delay() ; Delay(2s) resume@1742`
  - witness: `jump->6077 > push 5843 > jump->6062 > ifnot Temp_bool_Has_Been_Initd_Variable -> 6037 > ifnot Temp_bool_IsClosed_Variable -> 5858 > set Temp_bool_IsClosed_Variable > vcall StartCameraFade > call Delay() > Delay(2s) resume@1742`
- latent @5982 -> resume@1742 after `call Delay() ; Delay(2s) resume@1742` (via @8359)

### OnSelectGoOutBar @7519
- **WB_Ending_Kari_create** @7519 [via @7519]: `const WidgetBlueprintGeneratedClass:WB_Ending_Kari_C ; call Create()`
  - witness: `const WidgetBlueprintGeneratedClass:WB_Ending_Kari_C > call Create()`

### OnSelectDrinkCoutinue @7657
- **WB_Ending_Kari_create** @7657 [via @7657]: `const WidgetBlueprintGeneratedClass:WB_Ending_Kari_C ; call Create()`
  - witness: `const WidgetBlueprintGeneratedClass:WB_Ending_Kari_C > call Create()`

### EventReceived_D20FDB994A88EB75648139BBB4D9895D @6796
- **BP_SkillItem_spawn** @6653 [via @6796]: `set K2Node_DynamicCast_AsBP_Skill_Item`
  - witness: `set Temp_struct_Variable_1 > jump->6653 > set K2Node_DynamicCast_AsBP_Skill_Item`
- **WB_MainGame_SelectSkillItem_Hover** @2438 [via @6796]: `const WidgetBlueprintGeneratedClass:WB_MainGame_SelectSkillItem_Hover_C ; call Create()`
  - witness: `set Temp_struct_Variable_1 > jump->6653 > set K2Node_DynamicCast_AsBP_Skill_Item > set K2Node_DynamicCast_bSuccess > jump->2438 > const WidgetBlueprintGeneratedClass:WB_MainGame_SelectSkillItem_Hover_C > call Create()`

### Wait Check Unhover @8349

### Restart Check Unhover @8354

### OnStarted_9DDB310C496DD206FCBDC2B570A3F23B @4299

### OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B @4279

### OnAborted_9DDB310C496DD206FCBDC2B570A3F23B @4259

### OnFailed_9DDB310C496DD206FCBDC2B570A3F23B @4239

### OnTimelineFinished_6DCE9B88444703BF4A4526BED5D1E9C7 @3988

### OnTimelineUpdate_6DCE9B88444703BF4A4526BED5D1E9C7 @4207

