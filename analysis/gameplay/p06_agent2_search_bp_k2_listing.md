# K2 bytecode linearized listing

Source dump schema: `dgps4.search_bp_bytecode/2`; packages: 11

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Prop/BP_LookPlayerCamera.uasset`

Exports: 0:BP_LookPlayerCamera_C[BlueprintGeneratedClass], 1:Default__BP_LookPlayerCamera_C[BP_LookPlayerCamera_C], 2:ExecuteUbergraph_BP_LookPlayerCamera[Function], 3:ReceiveBeginPlay[Function], 4:ReceiveTick[Function], 5:UserConstructionScript[Function], 6:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 7:SCS_Node_0[SCS_Node], 8:SCS_Node_2[SCS_Node], 9:SimpleConstructionScript_0[SimpleConstructionScript], 10:Plane_GEN_VARIABLE[StaticMeshComponent]

### Function `ExecuteUbergraph_BP_LookPlayerCamera` (statements: 43, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: ReceiveBeginPlay -> L0023 (@1055); ReceiveTick -> L0001 (@10)
```text
  S0000 @0: goto *EntryPoint
  S0001 @10: CallFunc_GetPlayerCameraManager_ReturnValue = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0002 @36: CallFunc_K2_GetActorLocation_ReturnValue = Actor.K2_GetActorLocation()
  S0003 @64: CallFunc_GetCameraLocation_ReturnValue = CallFunc_GetPlayerCameraManager_ReturnValue.GetCameraLocation()
  S0004 @118: CallFunc_ProjectPointOnToPlane_ReturnValue = KismetMathLibrary.ProjectPointOnToPlane(CallFunc_K2_GetActorLocation_ReturnValue, Vector({"X": 0.0, "Y": 0.0, "Z": 0.0}), Vector({"X": 0.0, "Y": 0.0, "Z": 1.0}))
  S0005 @205: CallFunc_ProjectPointOnToPlane_ReturnValue_1 = KismetMathLibrary.ProjectPointOnToPlane(CallFunc_GetCameraLocation_ReturnValue, Vector({"X": 0.0, "Y": 0.0, "Z": 0.0}), Vector({"X": 0.0, "Y": 0.0, "Z": 1.0}))
  S0006 @292: CallFunc_FindLookAtRotation_ReturnValue = KismetMathLibrary.FindLookAtRotation(CallFunc_ProjectPointOnToPlane_ReturnValue_1, CallFunc_ProjectPointOnToPlane_ReturnValue)
  S0007 @338: CallFunc_ComposeRotators_ReturnValue = KismetMathLibrary.ComposeRotators(CallFunc_FindLookAtRotation_ReturnValue, Rotation({"Pitch": 0.0, "Yaw": 90.0, "Roll": 0.0}))
  S0008 @400: CallFunc_K2_SetActorRotation_ReturnValue = Actor.K2_SetActorRotation(CallFunc_ComposeRotators_ReturnValue, false)
  S0009 @430: goto L0041 (@1691)
  S0010 @435: CallFunc_CreateDynamicMaterialInstance_ReturnValue = Plane.CreateDynamicMaterialInstance(0, BaseM_UnLitMasked_RemovePostProcess, 'None')
  S0011 @508: CallFunc_CreateDynamicMaterialInstance_ReturnValue.SetTextureParameterValue('Texture', K2Node_DynamicCast_AsTexture_2D)
  S0012 @562: CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue = K2Node_DynamicCast_AsTexture_2D.Blueprint_GetBuiltTextureSize()
  S0013 @612: CallFunc_Divide_VectorVector_A_ImplicitCast = BlueprintTypeConversions.ConvertFVector3fToFVector3d(CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue)
  S0014 @649: CallFunc_Divide_VectorVector_ReturnValue = KismetMathLibrary.Divide_VectorVector(CallFunc_Divide_VectorVector_A_ImplicitCast, Vector({"X": 1000.0, "Y": 1000.0, "Z": 1000.0}))
  S0015 @711: Plane.SetRelativeScale3D(CallFunc_Divide_VectorVector_ReturnValue)
  S0016 @752: CallFunc_Divide_VectorVector_A_ImplicitCast = BlueprintTypeConversions.ConvertFVector3fToFVector3d(CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue)
  S0017 @789: CallFunc_Divide_VectorVector_ReturnValue = KismetMathLibrary.Divide_VectorVector(CallFunc_Divide_VectorVector_A_ImplicitCast, Vector({"X": 1000.0, "Y": 1000.0, "Z": 1000.0}))
  S0018 @851: KismetMathLibrary.BreakVector(CallFunc_Divide_VectorVector_ReturnValue, CallFunc_BreakVector_X, CallFunc_BreakVector_Y, CallFunc_BreakVector_Z)
  S0019 @897: CallFunc_Multiply_DoubleDouble_ReturnValue = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_BreakVector_Y, 50.0)
  S0020 @943: CallFunc_MakeVector_ReturnValue = KismetMathLibrary.MakeVector(0.0, 0.0, CallFunc_Multiply_DoubleDouble_ReturnValue)
  S0021 @998: Plane.K2_SetRelativeLocation(CallFunc_MakeVector_ReturnValue, false, CallFunc_K2_SetRelativeLocation_SweepHitResult, false)
  S0022 @1050: goto L0041 (@1691)
  S0023 @1055: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0024 @1085: CallFunc_GetFamTableGameLevel_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetFamTableGameLevel()
  S0025 @1135: CallFunc_GetGameLevelData_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetGameLevelData(CallFunc_GetFamTableGameLevel_ReturnValue)
  S0026 @1186: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(CallFunc_GetGameLevelData_ReturnValue)
  S0027 @1215: if (!CallFunc_IsValid_ReturnValue) goto L0041 (@1691)
  S0028 @1229: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0029 @1259: CallFunc_GetFamTableGameLevel_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetFamTableGameLevel()
  S0030 @1309: CallFunc_GetGameLevelData_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetGameLevelData(CallFunc_GetFamTableGameLevel_ReturnValue)
  S0031 @1360: CallFunc_IsValidSoftObjectReference_ReturnValue = KismetSystemLibrary.IsValidSoftObjectReference(CallFunc_GetGameLevelData_ReturnValue.SearchFamTexture)
  S0032 @1411: if (!CallFunc_IsValidSoftObjectReference_ReturnValue) goto L0041 (@1691)
  S0033 @1425: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0034 @1455: CallFunc_GetFamTableGameLevel_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetFamTableGameLevel()
  S0035 @1505: CallFunc_GetGameLevelData_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetGameLevelData(CallFunc_GetFamTableGameLevel_ReturnValue)
  S0036 @1556: CallFunc_LoadAsset_Blocking_ReturnValue = KismetSystemLibrary.LoadAsset_Blocking(CallFunc_GetGameLevelData_ReturnValue.SearchFamTexture)
  S0037 @1607: K2Node_DynamicCast_AsTexture_2D = dynamic_cast<Texture2D>(CallFunc_LoadAsset_Blocking_ReturnValue)
  S0038 @1643: K2Node_DynamicCast_bSuccess = CST_ObjectToBool(K2Node_DynamicCast_AsTexture_2D)
  S0039 @1672: if (!K2Node_DynamicCast_bSuccess) goto L0041 (@1691)
  S0040 @1686: goto L0010 (@435)
  S0041 @1691: return
  S0042 @1693: end_of_script
```

### Function `ReceiveBeginPlay` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_LookPlayerCamera_C.ExecuteUbergraph_BP_LookPlayerCamera(1055 -> L0023)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ReceiveTick` (statements: 4, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_Event_DeltaSeconds = DeltaSeconds
  S0001 @18: BP_LookPlayerCamera_C.ExecuteUbergraph_BP_LookPlayerCamera(10 -> L0001)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `UserConstructionScript` (statements: 16, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_HasDefaults, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_CreateDynamicMaterialInstance_ReturnValue = Plane.CreateDynamicMaterialInstance(0, BaseM_UnLitMasked_RemovePostProcess, 'None')
  S0001 @73: CallFunc_CreateDynamicMaterialInstance_ReturnValue.SetTextureParameterValue('Texture', Texture)
  S0002 @127: CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue = Texture.Blueprint_GetBuiltTextureSize()
  S0003 @177: CallFunc_Conv_DoubleToVector_ReturnValue = KismetMathLibrary.Conv_DoubleToVector(1000.0)
  S0004 @214: CallFunc_Divide_VectorVector_A_ImplicitCast = BlueprintTypeConversions.ConvertFVector3fToFVector3d(CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue)
  S0005 @251: CallFunc_Divide_VectorVector_ReturnValue = KismetMathLibrary.Divide_VectorVector(CallFunc_Divide_VectorVector_A_ImplicitCast, CallFunc_Conv_DoubleToVector_ReturnValue)
  S0006 @297: Plane.SetRelativeScale3D(CallFunc_Divide_VectorVector_ReturnValue)
  S0007 @338: CallFunc_Conv_DoubleToVector_ReturnValue = KismetMathLibrary.Conv_DoubleToVector(1000.0)
  S0008 @375: CallFunc_Divide_VectorVector_A_ImplicitCast = BlueprintTypeConversions.ConvertFVector3fToFVector3d(CallFunc_Blueprint_GetBuiltTextureSize_ReturnValue)
  S0009 @412: CallFunc_Divide_VectorVector_ReturnValue = KismetMathLibrary.Divide_VectorVector(CallFunc_Divide_VectorVector_A_ImplicitCast, CallFunc_Conv_DoubleToVector_ReturnValue)
  S0010 @458: KismetMathLibrary.BreakVector(CallFunc_Divide_VectorVector_ReturnValue, CallFunc_BreakVector_X, CallFunc_BreakVector_Y, CallFunc_BreakVector_Z)
  S0011 @504: CallFunc_Multiply_DoubleDouble_ReturnValue = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_BreakVector_Y, 50.0)
  S0012 @550: CallFunc_MakeVector_ReturnValue = KismetMathLibrary.MakeVector(0.0, 0.0, CallFunc_Multiply_DoubleDouble_ReturnValue)
  S0013 @605: Plane.K2_SetRelativeLocation(CallFunc_MakeVector_ReturnValue, false, CallFunc_K2_SetRelativeLocation_SweepHitResult, false)
  S0014 @657: return
  S0015 @659: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/InteractObject/BP_ApproachMessage.uasset`

Exports: 0:BP_ApproachMessage_C[BlueprintGeneratedClass], 1:Trigger_GEN_VARIABLE[BoxComponent], 2:Default__BP_ApproachMessage_C[BP_ApproachMessage_C], 3:ExecuteUbergraph_BP_ApproachMessage[Function], 4:ReceiveActorBeginOverlap[Function], 5:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 6:SCS_Node_0[SCS_Node], 7:SCS_Node_1[SCS_Node], 8:SimpleConstructionScript_0[SimpleConstructionScript]

### Function `ExecuteUbergraph_BP_ApproachMessage` (statements: 3, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction)
Event entry points: ReceiveActorBeginOverlap -> L0001 (@10)
```text
  S0000 @0: goto *EntryPoint
  S0001 @10: return
  S0002 @12: end_of_script
```

### Function `ReceiveActorBeginOverlap` (statements: 4, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_Event_OtherActor = OtherActor
  S0001 @18: BP_ApproachMessage_C.ExecuteUbergraph_BP_ApproachMessage(10 -> L0001)
  S0002 @33: return
  S0003 @35: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/InteractObject/BP_InteractObjectReward.uasset`

Exports: 0:Arrow_GEN_VARIABLE[ArrowComponent], 1:SoulAura_Loop_GEN_VARIABLE[AudioComponent], 2:BP_InteractObjectReward_C[BlueprintGeneratedClass], 3:Box_GEN_VARIABLE[BoxComponent], 4:Default__BP_InteractObjectReward_C[BP_InteractObjectReward_C], 5:ApplyFocusOverlay[Function], 6:ApplyHintOutline[Function], 7:BeginFocusExit[Function], 8:CanGetAnyAward[Function], 9:CanInteract[Function], 10:ChobiStopAura[Function], 11:ClearHintOutline[Function], 12:EndFocus[Function], 13:ExecuteUbergraph_BP_InteractObjectReward[Function], 14:HasAnyWardData[Function], 15:HideDialogueForSearch[Function], 16:HideSoul[Function], 17:Interacted[Function], 18:On Confierm Reward[Function], 19:OnAccept[Function], 20:OnEndedDelegate_Event[Function], 21:OnEndSearchMode[Function], 22:OnReject[Function], 23:OnStartSearchMode[Function], 24:ReceiveBeginPlay[Function], 25:ReducePlayerAlcohol[Function], 26:RefreshHintOutline[Function], 27:Remove Widgets[Function], 28:ShowChoiseWidget[Function], 29:ShowDialogueForSearch[Function], 30:StartFocus[Function], 31:Stop Aura[Function], 32:StopSoulLoopSE[Function], 33:UpdateSoulTransform[Function], 34:UserConstructionScript[Function], 35:PF_GHOST_A_GEN_VARIABLE[PaperFlipbookComponent], 36:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 37:SoulRoot_GEN_VARIABLE[SceneComponent], 38:SCS_Node_0[SCS_Node], 39:SCS_Node_1[SCS_Node], 40:SCS_Node_2[SCS_Node], 41:SCS_Node_3[SCS_Node], 42:SCS_Node_4[SCS_Node], 43:SCS_Node_5[SCS_Node], 44:SimpleConstructionScript_0[SimpleConstructionScript]

### Function `ApplyFocusOverlay` (statements: 19, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_GetObjectName_ReturnValue = KismetSystemLibrary.GetObjectName(Source)
  S0001 @37: CallFunc_GetObjectName_ReturnValue_1 = KismetSystemLibrary.GetObjectName(FocusMIDSource)
  S0002 @74: CallFunc_NotEqual_StrStr_ReturnValue = KismetStringLibrary.NotEqual_StrStr(CallFunc_GetObjectName_ReturnValue_1, CallFunc_GetObjectName_ReturnValue)
  S0003 @112: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(FocusMID)
  S0004 @141: CallFunc_Not_PreBool_ReturnValue = KismetMathLibrary.Not_PreBool(CallFunc_IsValid_ReturnValue_1)
  S0005 @170: CallFunc_BooleanOR_ReturnValue = KismetMathLibrary.BooleanOR(CallFunc_Not_PreBool_ReturnValue, CallFunc_NotEqual_StrStr_ReturnValue)
  S0006 @208: if (!CallFunc_BooleanOR_ReturnValue) goto L0010 (@305)
  S0007 @222: CallFunc_CreateDynamicMaterialInstance_ReturnValue = KismetMaterialLibrary.CreateDynamicMaterialInstance(self, Source, 'None', 0)
  S0008 @267: FocusMID = CallFunc_CreateDynamicMaterialInstance_ReturnValue
  S0009 @286: FocusMIDSource = Source
  S0010 @305: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(FocusMID)
  S0011 @334: if (!CallFunc_IsValid_ReturnValue) goto L0016 (@510)
  S0012 @348: CallFunc_GetGameTimeInSeconds_ReturnValue = KismetSystemLibrary.GetGameTimeInSeconds(self)
  S0013 @377: CallFunc_SetScalarParameterValue_Value_ImplicitCast = CST_DoubleToFloat(CallFunc_GetGameTimeInSeconds_ReturnValue)
  S0014 @406: FocusMID.SetScalarParameterValue('FocusStartTime', CallFunc_SetScalarParameterValue_Value_ImplicitCast)
  S0015 @460: FocusMID.SetScalarParameterValue('FocusEndTime', -10000.0)
  S0016 @510: Comp.SetOverlayMaterial(FocusMID, false, 0)
  S0017 @557: return
  S0018 @559: end_of_script
```

### Function `ApplyHintOutline` (statements: 19, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(System Template)
  S0001 @29: CallFunc_BooleanOR_ReturnValue = KismetMathLibrary.BooleanOR(CallFunc_IsValid_ReturnValue_1, bShowHintOutlineWithoutAura)
  S0002 @67: CallFunc_IsValid_ReturnValue_2 = KismetSystemLibrary.IsValid(OutlineActor)
  S0003 @96: CallFunc_BooleanAND_ReturnValue = KismetMathLibrary.BooleanAND(CallFunc_BooleanOR_ReturnValue, CallFunc_IsValid_ReturnValue_2)
  S0004 @134: if (!CallFunc_BooleanAND_ReturnValue) goto L0017 (@596)
  S0005 @148: bHintOutlineActive = true
  S0006 @159: CallFunc_GetObjectName_ReturnValue = KismetSystemLibrary.GetObjectName(FocusMID)
  S0007 @196: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(FocusMID)
  S0008 @225: CallFunc_GetOverlayMaterial_ReturnValue = OutlineActor.StaticMeshComponent.GetOverlayMaterial(false, 0)
  S0009 @295: CallFunc_NotEqual_ObjectObject_ReturnValue = KismetMathLibrary.NotEqual_ObjectObject(CallFunc_GetOverlayMaterial_ReturnValue, Outline Material)
  S0010 @333: CallFunc_GetObjectName_ReturnValue_1 = KismetSystemLibrary.GetObjectName(CallFunc_GetOverlayMaterial_ReturnValue)
  S0011 @370: CallFunc_EqualEqual_StrStr_ReturnValue = KismetStringLibrary.EqualEqual_StrStr(CallFunc_GetObjectName_ReturnValue_1, CallFunc_GetObjectName_ReturnValue)
  S0012 @408: CallFunc_BooleanAND_ReturnValue_1 = KismetMathLibrary.BooleanAND(CallFunc_IsValid_ReturnValue, CallFunc_EqualEqual_StrStr_ReturnValue)
  S0013 @446: CallFunc_Not_PreBool_ReturnValue = KismetMathLibrary.Not_PreBool(CallFunc_BooleanAND_ReturnValue_1)
  S0014 @475: CallFunc_BooleanAND_ReturnValue_2 = KismetMathLibrary.BooleanAND(CallFunc_NotEqual_ObjectObject_ReturnValue, CallFunc_Not_PreBool_ReturnValue)
  S0015 @513: if (!CallFunc_BooleanAND_ReturnValue_2) goto L0017 (@596)
  S0016 @527: OutlineActor.StaticMeshComponent.SetOverlayMaterial(HintOutlineMaterial, false, 0)
  S0017 @596: return
  S0018 @598: end_of_script
```

### Function `BeginFocusExit` (statements: 12, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(FocusMID)
  S0001 @29: if (!CallFunc_IsValid_ReturnValue) goto L0009 (@279)
  S0002 @43: CallFunc_GetGameTimeInSeconds_ReturnValue = KismetSystemLibrary.GetGameTimeInSeconds(self)
  S0003 @72: CallFunc_SetScalarParameterValue_Value_ImplicitCast = CST_DoubleToFloat(CallFunc_GetGameTimeInSeconds_ReturnValue)
  S0004 @101: FocusMID.SetScalarParameterValue('FocusEndTime', CallFunc_SetScalarParameterValue_Value_ImplicitCast)
  S0005 @155: CallFunc_K2_GetScalarParameterValue_ReturnValue = FocusMID.K2_GetScalarParameterValue('ExitDuration')
  S0006 @218: K2Node_VariableSet_FocusExitDuration_ImplicitCast = CST_FloatToDouble(CallFunc_K2_GetScalarParameterValue_ReturnValue)
  S0007 @247: FocusExitDuration = K2Node_VariableSet_FocusExitDuration_ImplicitCast
  S0008 @274: goto L0010 (@306)
  S0009 @279: FocusExitDuration = 0.0
  S0010 @306: return
  S0011 @308: end_of_script
```

### Function `CanGetAnyAward` (statements: 20, class=Function, flags=FUNC_Public, FUNC_HasOutParms, FUNC_BlueprintCallable, FUNC_BlueprintEvent, FUNC_BlueprintPure)
```text
  S0000 @0: push_return L0018 (@416)
  S0001 @5: Temp_int_Loop_Counter_Variable = 0
  S0002 @28: Temp_int_Array_Index_Variable = 0
  S0003 @51: CallFunc_Array_Length_ReturnValue = Default__KismetArrayLibrary.Array_Length(BCS_InteractObject.InteractPointData.RewardEffects)
  S0004 @119: CallFunc_Less_IntInt_ReturnValue = KismetMathLibrary.Less_IntInt(Temp_int_Loop_Counter_Variable, CallFunc_Array_Length_ReturnValue)
  S0005 @157: if (!CallFunc_Less_IntInt_ReturnValue) goto L0013 (@326)
  S0006 @171: Temp_int_Array_Index_Variable = Temp_int_Loop_Counter_Variable
  S0007 @198: push_return L0015 (@342)
  S0008 @203: Default__KismetArrayLibrary.Array_Get(BCS_InteractObject.InteractPointData.RewardEffects, Temp_int_Array_Index_Variable, CallFunc_Array_Get_Item)
  S0009 @271: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(CallFunc_Array_Get_Item)
  S0010 @300: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0011 @310: &Result = true
  S0012 @321: goto L0018 (@416)
  S0013 @326: &Result = false
  S0014 @337: goto L0018 (@416)
  S0015 @342: CallFunc_Add_IntInt_ReturnValue = KismetMathLibrary.Add_IntInt(Temp_int_Loop_Counter_Variable, 1)
  S0016 @384: Temp_int_Loop_Counter_Variable = CallFunc_Add_IntInt_ReturnValue
  S0017 @411: goto L0003 (@51)
  S0018 @416: return
  S0019 @418: end_of_script
```

### Function `CanInteract` (statements: 8, class=Function, flags=FUNC_Public, FUNC_HasOutParms, FUNC_BlueprintCallable, FUNC_BlueprintEvent, FUNC_BlueprintPure)
```text
  S0000 @0: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0001 @30: CallFunc_GetWorldSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0002 @60: CallFunc_IsCanSearch_ReturnValue = CallFunc_GetWorldSubsystem_ReturnValue.IsCanSearch()
  S0003 @102: CallFunc_Not_PreBool_ReturnValue = KismetMathLibrary.Not_PreBool(CallFunc_GetWorldSubsystem_ReturnValue_1.bIsEventScene)
  S0004 @153: CallFunc_BooleanAND_ReturnValue = KismetMathLibrary.BooleanAND(CallFunc_IsCanSearch_ReturnValue, CallFunc_Not_PreBool_ReturnValue)
  S0005 @191: &Result = CallFunc_BooleanAND_ReturnValue
  S0006 @210: return
  S0007 @212: end_of_script
```

### Function `ChobiStopAura` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(6605 -> L0235)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ClearHintOutline` (statements: 9, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: bHintOutlineActive = false
  S0001 @11: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(OutlineActor)
  S0002 @40: if (!CallFunc_IsValid_ReturnValue) goto L0007 (@237)
  S0003 @54: CallFunc_GetOverlayMaterial_ReturnValue = OutlineActor.StaticMeshComponent.GetOverlayMaterial(false, 0)
  S0004 @124: CallFunc_EqualEqual_ObjectObject_ReturnValue = KismetMathLibrary.EqualEqual_ObjectObject(CallFunc_GetOverlayMaterial_ReturnValue, HintOutlineMaterial)
  S0005 @162: if (!CallFunc_EqualEqual_ObjectObject_ReturnValue) goto L0007 (@237)
  S0006 @176: OutlineActor.StaticMeshComponent.SetOverlayMaterial(null, false, 0)
  S0007 @237: return
  S0008 @239: end_of_script
```

### Function `EndFocus` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(891 -> L0042)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ExecuteUbergraph_BP_InteractObjectReward` (statements: 239, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: ChobiStopAura -> L0235 (@6605); EndFocus -> L0042 (@891); Interacted -> L0047 (@1003); On Confierm Reward -> L0121 (@2857); OnAccept -> L0083 (@1946); OnEndedDelegate_Event -> L0171 (@4164); OnEndSearchMode -> L0163 (@4035); OnReject -> L0089 (@2046); OnStartSearchMode -> L0161 (@3985); ReceiveBeginPlay -> L0111 (@2628); ShowChoiseWidget -> L0190 (@4774); ShowDialogueForSearch -> L0185 (@4591); StartFocus -> L0082 (@1941); UpdateSoulTransform -> L0219 (@5923)
```text
  S0000 @0: push_return L0237 (@6620)
  S0001 @5: goto *EntryPoint
  S0002 @15: CallFunc_GetWorldSubsystem_ReturnValue_4 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0003 @45: if (!CallFunc_GetWorldSubsystem_ReturnValue_4.bIsEventScene) goto L0006 (@97)
  S0004 @81: SetCanInteract(false)
  S0005 @96: pop_execution_flow (jump to top of return stack)
  S0006 @97: CallFunc_HasAnyWardData_ReturnValue = HasAnyWardData()
  S0007 @121: if (!CallFunc_HasAnyWardData_ReturnValue) goto L0018 (@439)
  S0008 @135: ApplyHintOutline()
  S0009 @149: if (!bUseAuraEffect) pop_execution_flow
  S0010 @159: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(OutlineActor)
  S0011 @188: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0012 @198: CallFunc_SpawnSystemAttached_ReturnValue = NiagaraFunctionLibrary.SpawnSystemAttached(System Template, OutlineActor.StaticMeshComponent, 'None', Vector({"X": 0.0, "Y": 0.0, "Z": 0.0}), Rotation({"Pitch": 0.0, "Yaw": 0.0, "Roll": 0.0}), 2, false, true, 0, true)
  S0013 @328: SpawnedAuraEffect = CallFunc_SpawnSystemAttached_ReturnValue
  S0014 @347: CallFunc_IsValid_ReturnValue_8 = KismetSystemLibrary.IsValid(SpawnedAuraEffect)
  S0015 @376: if (!CallFunc_IsValid_ReturnValue_8) pop_execution_flow
  S0016 @386: CallFunc_SpawnSystemAttached_ReturnValue.K2_AddLocalOffset(Delta Location, false, CallFunc_K2_AddLocalOffset_SweepHitResult, false)
  S0017 @438: pop_execution_flow (jump to top of return stack)
  S0018 @439: SoulAura_Loop.Deactivate()
  S0019 @475: pop_execution_flow (jump to top of return stack)
  S0020 @476: SoulAura_Loop.SetActive(false, true)
  S0021 @514: pop_execution_flow (jump to top of return stack)
  S0022 @515: CallFunc_Not_PreBool_ReturnValue = KismetMathLibrary.Not_PreBool(BCS_InteractObject.bIsFocused)
  S0023 @544: if (!CallFunc_Not_PreBool_ReturnValue) pop_execution_flow
  S0024 @554: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(OutlineActor)
  S0025 @583: if (!CallFunc_IsValid_ReturnValue_1) pop_execution_flow
  S0026 @593: OutlineActor.StaticMeshComponent.SetOverlayMaterial(null, false, 0)
  S0027 @654: RefreshHintOutline()
  S0028 @668: pop_execution_flow (jump to top of return stack)
  S0029 @669: SoulAura_Loop.SetActive(false, true)
  S0030 @707: pop_execution_flow (jump to top of return stack)
  S0031 @708: goto L0022 (@515)
  S0032 @713: BCS_InteractObject.StartFocus()
  S0033 @723: CanInteract(CallFunc_CanInteract_Result)
  S0034 @746: if (!CallFunc_CanInteract_Result) pop_execution_flow
  S0035 @756: push_return L0040 (@855)
  S0036 @761: CallFunc_IsValid_ReturnValue_2 = KismetSystemLibrary.IsValid(OutlineActor)
  S0037 @790: if (!CallFunc_IsValid_ReturnValue_2) pop_execution_flow
  S0038 @800: ApplyFocusOverlay(Outline Material, OutlineActor.StaticMeshComponent)
  S0039 @854: pop_execution_flow (jump to top of return stack)
  S0040 @855: CallFunc_PlaySE_ReturnValue = BCS_AudioLibrary.PlaySE(self, SearchFocus, 1.0)
  S0041 @890: pop_execution_flow (jump to top of return stack)
  S0042 @891: BCS_InteractObject.EndFocus()
  S0043 @901: BeginFocusExit()
  S0044 @915: CallFunc_RetriggerableDelay_Duration_ImplicitCast = CST_DoubleToFloat(FocusExitDuration)
  S0045 @944: KismetSystemLibrary.RetriggerableDelay(self, CallFunc_RetriggerableDelay_Duration_ImplicitCast, LatentActionInfo{skip=@skip(708->L0031), uuid=-927321356, event='ExecuteUbergraph_BP_InteractObjectReward', target=self})
  S0046 @1002: pop_execution_flow (jump to top of return stack)
  S0047 @1003: CanInteract(CallFunc_CanInteract_Result_1)
  S0048 @1026: CallFunc_CanAcceptInteractInput_ReturnValue = BCS_InteractObject.CanAcceptInteractInput()
  S0049 @1046: CallFunc_BooleanAND_ReturnValue = KismetMathLibrary.BooleanAND(CallFunc_CanInteract_Result_1, CallFunc_CanAcceptInteractInput_ReturnValue)
  S0050 @1084: if (!CallFunc_BooleanAND_ReturnValue) pop_execution_flow
  S0051 @1094: BCS_InteractObject.Interacted()
  S0052 @1104: CallFunc_PlaySE_ReturnValue_1 = BCS_AudioLibrary.PlaySE(self, CheckButton, 1.0)
  S0053 @1139: if (!BCS_InteractObject.InteractPointData.bIsSkipRewardChoiceUI) goto L0058 (@1240)
  S0054 @1162: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0055 @1192: CallFunc_GetWorldSubsystem_ReturnValue.CurrentInteractingObject = self
  S0056 @1225: On Confierm Reward()
  S0057 @1239: pop_execution_flow (jump to top of return stack)
  S0058 @1240: push_return L0079 (@1802)
  S0059 @1245: push_return L0074 (@1666)
  S0060 @1250: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_SoulSubsystem)
  S0061 @1280: CallFunc_GetAssignedSoul_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetAssignedSoul(BCS_InteractObject.InteractPointID)
  S0062 @1331: Soul DataAsset = CallFunc_GetAssignedSoul_ReturnValue
  S0063 @1350: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_SoulSubsystem)
  S0064 @1380: CallFunc_GetSoulIconFlipbook_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.GetSoulIconFlipbook(Soul DataAsset)
  S0065 @1431: CallFunc_SetFlipbook_ReturnValue = PF_GHOST_A.SetFlipbook(CallFunc_GetSoulIconFlipbook_ReturnValue)
  S0066 @1486: UpdateSoulTransform(150.0, 15.0)
  S0067 @1518: ClearHintOutline()
  S0068 @1532: CallFunc_IsValid_ReturnValue_3 = KismetSystemLibrary.IsValid(SpawnedAuraEffect)
  S0069 @1561: if (!CallFunc_IsValid_ReturnValue_3) goto L0071 (@1611)
  S0070 @1575: SpawnedAuraEffect.Deactivate()
  S0071 @1611: BCS_InteractObjectReward.ShowSoulWithFade(PF_GHOST_A)
  S0072 @1630: CallFunc_PlaySE_ReturnValue_2 = BCS_AudioLibrary.PlaySE(self, Soul_Interact, 1.0)
  S0073 @1665: pop_execution_flow (jump to top of return stack)
  S0074 @1666: CallFunc_GetPlayerController_ReturnValue_2 = GameplayStatics.GetPlayerController(self, 0)
  S0075 @1692: Default__WidgetBlueprintLibrary.SetInputMode_GameAndUIEx(CallFunc_GetPlayerController_ReturnValue_2, null, 0, false, true)
  S0076 @1738: CallFunc_GetWorldSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0077 @1768: CallFunc_GetWorldSubsystem_ReturnValue_1.CurrentInteractingObject = self
  S0078 @1801: pop_execution_flow (jump to top of return stack)
  S0079 @1802: Temp_struct_Variable = CBS_ScriptArgs{{}, {}, {}}
  S0080 @1900: CallFunc_RunScript_ReturnValue = CBS_ScriptLibrary.RunScript(self, CS_Search_InteractSoul, self, Temp_struct_Variable)
  S0081 @1940: pop_execution_flow (jump to top of return stack)
  S0082 @1941: goto L0032 (@713)
  S0083 @1946: BCS_InteractObjectReward.ClearChoiceDialogueText()
  S0084 @1956: On Confierm Reward()
  S0085 @1970: CallFunc_IsValid_ReturnValue_5 = KismetSystemLibrary.IsValid(WB Choise)
  S0086 @1999: if (!CallFunc_IsValid_ReturnValue_5) pop_execution_flow
  S0087 @2009: WB Choise.RemoveFromParent()
  S0088 @2045: pop_execution_flow (jump to top of return stack)
  S0089 @2046: BCS_InteractObjectReward.ClearChoiceDialogueText()
  S0090 @2056: Remove Widgets()
  S0091 @2070: CallFunc_GetPlayerController_ReturnValue = GameplayStatics.GetPlayerController(self, 0)
  S0092 @2096: Default__WidgetBlueprintLibrary.SetInputMode_GameAndUIEx(CallFunc_GetPlayerController_ReturnValue, null, 0, false, true)
  S0093 @2142: SetCanInteract(true)
  S0094 @2157: BCS_InteractObjectReward.BroadcastRewardRejected()
  S0095 @2167: CallFunc_GetWorldSubsystem_ReturnValue_5 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0096 @2197: CallFunc_GetWorldSubsystem_ReturnValue_5.CurrentInteractingObject = null
  S0097 @2230: BCS_InteractObjectReward.HideSoulWithFade(PF_GHOST_A)
  S0098 @2249: push_return L0106 (@2451)
  S0099 @2254: ApplyHintOutline()
  S0100 @2268: CallFunc_IsValid_ReturnValue_4 = KismetSystemLibrary.IsValid(SpawnedAuraEffect)
  S0101 @2297: if (!CallFunc_IsValid_ReturnValue_4) goto L0103 (@2348)
  S0102 @2311: SpawnedAuraEffect.Activate(true)
  S0103 @2348: SoulAura_Loop.FadeOut(1.0, 0.0, 0)
  S0104 @2396: KismetSystemLibrary.Delay(self, 1.0, LatentActionInfo{skip=@skip(476->L0020), uuid=85671235, event='ExecuteUbergraph_BP_InteractObjectReward', target=self})
  S0105 @2450: pop_execution_flow (jump to top of return stack)
  S0106 @2451: CallFunc_GetAllWidgetsOfClass_FoundWidgets_2 = []
  S0107 @2462: Default__WidgetBlueprintLibrary.GetAllWidgetsOfClass(self, CallFunc_GetAllWidgetsOfClass_FoundWidgets_2, WB_SearchMode_C, true)
  S0108 @2514: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets_2, 0, CallFunc_Array_Get_Item_3)
  S0109 @2569: CallFunc_Array_Get_Item_3.WB_Coin.End()
  S0110 @2627: pop_execution_flow (jump to top of return stack)
  S0111 @2628: push_return L0119 (@2822)
  S0112 @2633: CallFunc_GetWorldSubsystem_ReturnValue_2 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0113 @2663: bind self.OnStartSearchMode -> K2Node_CreateDelegate_OutputDelegate
  S0114 @2686: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_2.OnStartGamePhase, K2Node_CreateDelegate_OutputDelegate)
  S0115 @2727: CallFunc_GetWorldSubsystem_ReturnValue_2 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0116 @2757: bind self.OnEndSearchMode -> K2Node_CreateDelegate_OutputDelegate_1
  S0117 @2780: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_2.OnEndGamePhase, K2Node_CreateDelegate_OutputDelegate_1)
  S0118 @2821: pop_execution_flow (jump to top of return stack)
  S0119 @2822: PF_GHOST_A.SetVisibility(false, false)
  S0120 @2856: pop_execution_flow (jump to top of return stack)
  S0121 @2857: push_return L0125 (@2935)
  S0122 @2862: CallFunc_GetPlayerController_ReturnValue_1 = GameplayStatics.GetPlayerController(self, 0)
  S0123 @2888: Default__WidgetBlueprintLibrary.SetInputMode_GameAndUIEx(CallFunc_GetPlayerController_ReturnValue_1, null, 0, false, true)
  S0124 @2934: pop_execution_flow (jump to top of return stack)
  S0125 @2935: Temp_int_Loop_Counter_Variable = 0
  S0126 @2958: Temp_int_Array_Index_Variable = 0
  S0127 @2981: CallFunc_Array_Length_ReturnValue = Default__KismetArrayLibrary.Array_Length(BCS_InteractObject.InteractPointData.RewardEffects)
  S0128 @3049: CallFunc_Less_IntInt_ReturnValue = KismetMathLibrary.Less_IntInt(Temp_int_Loop_Counter_Variable, CallFunc_Array_Length_ReturnValue)
  S0129 @3087: if (!CallFunc_Less_IntInt_ReturnValue) pop_execution_flow
  S0130 @3097: Temp_int_Array_Index_Variable = Temp_int_Loop_Counter_Variable
  S0131 @3124: push_return L0138 (@3366)
  S0132 @3129: Default__KismetArrayLibrary.Array_Get(BCS_InteractObject.InteractPointData.RewardEffects, Temp_int_Array_Index_Variable, CallFunc_Array_Get_Item)
  S0133 @3197: bind self.OnEndedDelegate_Event -> K2Node_CreateDelegate_OutputDelegate_4
  S0134 @3220: add_delegate(CallFunc_Array_Get_Item.OnEndedDelegate, K2Node_CreateDelegate_OutputDelegate_4)
  S0135 @3261: Default__KismetArrayLibrary.Array_Get(BCS_InteractObject.InteractPointData.RewardEffects, Temp_int_Array_Index_Variable, CallFunc_Array_Get_Item)
  S0136 @3329: CallFunc_Array_Get_Item.Activate()
  S0137 @3365: pop_execution_flow (jump to top of return stack)
  S0138 @3366: CallFunc_Add_IntInt_ReturnValue = KismetMathLibrary.Add_IntInt(Temp_int_Loop_Counter_Variable, 1)
  S0139 @3408: Temp_int_Loop_Counter_Variable = CallFunc_Add_IntInt_ReturnValue
  S0140 @3435: goto L0127 (@2981)
  S0141 @3440: if (!BCS_InteractObject.InteractPointData.bIsSpendSearchCost) goto L0158 (@3959)
  S0142 @3463: K2Node_MakeStruct_GameplayEventData.EventTag = GameplayTag{'None'}
  S0143 @3517: K2Node_MakeStruct_GameplayEventData.Instigator = null
  S0144 @3537: K2Node_MakeStruct_GameplayEventData.Target = null
  S0145 @3557: K2Node_MakeStruct_GameplayEventData.OptionalObject = self
  S0146 @3577: K2Node_MakeStruct_GameplayEventData.OptionalObject2 = null
  S0147 @3597: K2Node_MakeStruct_GameplayEventData.ContextHandle = GameplayEffectContextHandle{}
  S0148 @3638: K2Node_MakeStruct_GameplayEventData.InstigatorTags = GameplayTagContainer{[]}
  S0149 @3693: K2Node_MakeStruct_GameplayEventData.TargetTags = GameplayTagContainer{[]}
  S0150 @3748: K2Node_MakeStruct_GameplayEventData.EventMagnitude = 0.0
  S0151 @3780: K2Node_MakeStruct_GameplayEventData.TargetData = GameplayAbilityTargetDataHandle{}
  S0152 @3821: CallFunc_GetWorldSubsystem_ReturnValue_3 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_GlobalAbilitySystem)
  S0153 @3851: CallFunc_GetWorldSubsystem_ReturnValue_3.SendGameplayEventToAll(GameplayTag{'Bacchus.Event.InteractReward.Granted'}, K2Node_MakeStruct_GameplayEventData)
  S0154 @3919: SetCanInteract(false)
  S0155 @3934: BCS_InteractObjectReward.BroadcastRewardAcquired()
  S0156 @3944: ClearHintOutline()
  S0157 @3958: pop_execution_flow (jump to top of return stack)
  S0158 @3959: SetCanInteract(true)
  S0159 @3974: BCS_InteractObjectReward.BroadcastRewardRejected()
  S0160 @3984: pop_execution_flow (jump to top of return stack)
  S0161 @3985: KismetSystemLibrary.DelayUntilNextTick(self, LatentActionInfo{skip=@skip(15->L0002), uuid=317000231, event='ExecuteUbergraph_BP_InteractObjectReward', target=self})
  S0162 @4034: pop_execution_flow (jump to top of return stack)
  S0163 @4035: push_return L0168 (@4113)
  S0164 @4040: CallFunc_IsValid_ReturnValue_7 = KismetSystemLibrary.IsValid(SpawnedAuraEffect)
  S0165 @4069: if (!CallFunc_IsValid_ReturnValue_7) pop_execution_flow
  S0166 @4079: SpawnedAuraEffect.K2_DestroyComponent(self)
  S0167 @4112: pop_execution_flow (jump to top of return stack)
  S0168 @4113: SoulAura_Loop.Deactivate()
  S0169 @4149: ClearHintOutline()
  S0170 @4163: pop_execution_flow (jump to top of return stack)
  S0171 @4164: push_return L0173 (@4174)
  S0172 @4169: goto L0141 (@3440)
  S0173 @4174: CallFunc_GetWorldSubsystem_ReturnValue_6 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0174 @4204: CallFunc_GetWorldSubsystem_ReturnValue_6.CurrentInteractingObject = null
  S0175 @4237: CallFunc_IsValid_ReturnValue_6 = KismetSystemLibrary.IsValid(WB Dialoge)
  S0176 @4266: if (!CallFunc_IsValid_ReturnValue_6) pop_execution_flow
  S0177 @4276: WB Dialoge.RemoveFromParent()
  S0178 @4312: CallFunc_GetAllWidgetsOfClass_FoundWidgets_1 = []
  S0179 @4323: Default__WidgetBlueprintLibrary.GetAllWidgetsOfClass(self, CallFunc_GetAllWidgetsOfClass_FoundWidgets_1, WB_SearchMode_C, true)
  S0180 @4375: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets_1, 0, CallFunc_Array_Get_Item_2)
  S0181 @4430: CallFunc_Array_Get_Item_2.WB_Coin.End()
  S0182 @4488: SoulAura_Loop.FadeOut(1.0, 0.0, 0)
  S0183 @4536: KismetSystemLibrary.Delay(self, 1.0, LatentActionInfo{skip=@skip(669->L0029), uuid=572756885, event='ExecuteUbergraph_BP_InteractObjectReward', target=self})
  S0184 @4590: pop_execution_flow (jump to top of return stack)
  S0185 @4591: CallFunc_Create_ReturnValue_1 = Default__WidgetBlueprintLibrary.Create(self, WB_CommonDialogue_ForSearch_C, null)
  S0186 @4644: Default__KismetSystemLibrary.SetStructurePropertyByName(CallFunc_Create_ReturnValue_1, 'InteractPointData', BCS_InteractObject.InteractPointData)
  S0187 @4707: WB Dialoge = CallFunc_Create_ReturnValue_1
  S0188 @4726: CallFunc_AddToPlayerScreen_ReturnValue_1 = WB Dialoge.AddToPlayerScreen(0)
  S0189 @4773: pop_execution_flow (jump to top of return stack)
  S0190 @4774: CallFunc_Create_ReturnValue = Default__WidgetBlueprintLibrary.Create(self, WB_Choise_C, null)
  S0191 @4827: CallFunc_MakeLiteralText_ReturnValue_1 = KismetSystemLibrary.MakeLiteralText(TEXT(table='DA_LocalizeTextData_UI', key='SYS_05BTN_DRK_SOUL_010'))
  S0192 @4913: CallFunc_GetChoiceRejectText_ReturnValue = BCS_InteractObjectReward.GetChoiceRejectText(CallFunc_MakeLiteralText_ReturnValue_1)
  S0193 @4950: KismetSystemLibrary.SetTextPropertyByName(CallFunc_Create_ReturnValue, 'Text_Left', CallFunc_GetChoiceRejectText_ReturnValue)
  S0194 @4991: Temp_text_Variable = TEXT('')
  S0195 @5011: CanGetAnyAward(CallFunc_CanGetAnyAward_Result)
  S0196 @5034: Temp_bool_Variable = CallFunc_CanGetAnyAward_Result
  S0197 @5053: CallFunc_MakeLiteralText_ReturnValue = KismetSystemLibrary.MakeLiteralText(TEXT(table='DA_LocalizeTextData_UI', key='SYS_05BTN_DRK_SOUL_000'))
  S0198 @5139: CallFunc_GetChoiceAcceptText_ReturnValue = BCS_InteractObjectReward.GetChoiceAcceptText(CallFunc_MakeLiteralText_ReturnValue)
  S0199 @5176: KismetSystemLibrary.SetTextPropertyByName(CallFunc_Create_ReturnValue, 'Text_Right', switch(Temp_bool_Variable) { case false: Temp_text_Variable [next=5237?]; case true: CallFunc_GetChoiceAcceptText_ReturnValue [next=5251?]; default: K2Node_Select_Default } end=5260?)
  S0200 @5261: KismetSystemLibrary.SetBoolPropertyByName(CallFunc_Create_ReturnValue, 'UseMoney', false)
  S0201 @5294: CallFunc_Greater_IntInt_ReturnValue = KismetMathLibrary.Greater_IntInt(BCS_InteractObject.InteractPointData.RequiredCoin, 0)
  S0202 @5337: KismetSystemLibrary.SetBoolPropertyByName(CallFunc_Create_ReturnValue, 'UseMoneyRight', CallFunc_Greater_IntInt_ReturnValue)
  S0203 @5378: KismetSystemLibrary.SetIntPropertyByName(CallFunc_Create_ReturnValue, 'UseMoneyCountRight', BCS_InteractObject.InteractPointData.RequiredCoin)
  S0204 @5428: KismetSystemLibrary.SetBoolPropertyByName(CallFunc_Create_ReturnValue, 'bReturnPressesLeft', true)
  S0205 @5461: bind self.OnReject -> K2Node_CreateDelegate_OutputDelegate_2
  S0206 @5484: add_delegate(CallFunc_Create_ReturnValue.OnPressedLeft, K2Node_CreateDelegate_OutputDelegate_2)
  S0207 @5525: bind self.OnAccept -> K2Node_CreateDelegate_OutputDelegate_3
  S0208 @5548: add_delegate(CallFunc_Create_ReturnValue.OnPressedRight, K2Node_CreateDelegate_OutputDelegate_3)
  S0209 @5589: CallFunc_AddToPlayerScreen_ReturnValue = CallFunc_Create_ReturnValue.AddToPlayerScreen(0)
  S0210 @5636: WB Choise = CallFunc_Create_ReturnValue
  S0211 @5655: SoulAura_Loop.SetActive(true, true)
  S0212 @5693: CallFunc_Greater_IntInt_ReturnValue = KismetMathLibrary.Greater_IntInt(BCS_InteractObject.InteractPointData.RequiredCoin, 0)
  S0213 @5736: if (!CallFunc_Greater_IntInt_ReturnValue) pop_execution_flow
  S0214 @5746: CallFunc_GetAllWidgetsOfClass_FoundWidgets = []
  S0215 @5757: Default__WidgetBlueprintLibrary.GetAllWidgetsOfClass(self, CallFunc_GetAllWidgetsOfClass_FoundWidgets, WB_SearchMode_C, true)
  S0216 @5809: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets, 0, CallFunc_Array_Get_Item_1)
  S0217 @5864: CallFunc_Array_Get_Item_1.WB_Coin.Start()
  S0218 @5922: pop_execution_flow (jump to top of return stack)
  S0219 @5923: CallFunc_MakeVector_ReturnValue = KismetMathLibrary.MakeVector(0.0, 0.0, K2Node_CustomEvent_OffsetZ)
  S0220 @5978: CallFunc_Conv_DoubleToVector_ReturnValue = KismetMathLibrary.Conv_DoubleToVector(K2Node_CustomEvent_Distance)
  S0221 @6015: CallFunc_GetPlayerCameraManager_ReturnValue_1 = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0222 @6041: CallFunc_GetCameraLocation_ReturnValue_1 = CallFunc_GetPlayerCameraManager_ReturnValue_1.GetCameraLocation()
  S0223 @6095: CallFunc_GetCameraRotation_ReturnValue = CallFunc_GetPlayerCameraManager_ReturnValue_1.GetCameraRotation()
  S0224 @6149: CallFunc_GetForwardVector_ReturnValue = KismetMathLibrary.GetForwardVector(CallFunc_GetCameraRotation_ReturnValue)
  S0225 @6186: CallFunc_Multiply_VectorVector_ReturnValue = KismetMathLibrary.Multiply_VectorVector(CallFunc_GetForwardVector_ReturnValue, CallFunc_Conv_DoubleToVector_ReturnValue)
  S0226 @6232: CallFunc_Add_VectorVector_ReturnValue = KismetMathLibrary.Add_VectorVector(CallFunc_Multiply_VectorVector_ReturnValue, CallFunc_GetCameraLocation_ReturnValue_1)
  S0227 @6278: CallFunc_Add_VectorVector_ReturnValue_1 = KismetMathLibrary.Add_VectorVector(CallFunc_Add_VectorVector_ReturnValue, CallFunc_MakeVector_ReturnValue)
  S0228 @6324: SoulRoot.K2_SetWorldLocation(CallFunc_Add_VectorVector_ReturnValue_1, false, CallFunc_K2_SetWorldLocation_SweepHitResult, false)
  S0229 @6376: CallFunc_GetPlayerCameraManager_ReturnValue = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0230 @6402: CallFunc_K2_GetComponentLocation_ReturnValue = SoulRoot.K2_GetComponentLocation()
  S0231 @6452: CallFunc_GetCameraLocation_ReturnValue = CallFunc_GetPlayerCameraManager_ReturnValue.GetCameraLocation()
  S0232 @6506: CallFunc_FindLookAtRotation_ReturnValue = KismetMathLibrary.FindLookAtRotation(CallFunc_K2_GetComponentLocation_ReturnValue, CallFunc_GetCameraLocation_ReturnValue)
  S0233 @6552: SoulRoot.K2_SetWorldRotation(CallFunc_FindLookAtRotation_ReturnValue, false, CallFunc_K2_SetWorldRotation_SweepHitResult, false)
  S0234 @6604: pop_execution_flow (jump to top of return stack)
  S0235 @6605: Stop Aura()
  S0236 @6619: pop_execution_flow (jump to top of return stack)
  S0237 @6620: return
  S0238 @6622: end_of_script
```

### Function `HasAnyWardData` (statements: 4, class=Function, flags=FUNC_Public, FUNC_HasOutParms, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_Array_IsNotEmpty_ReturnValue = Default__KismetArrayLibrary.Array_IsNotEmpty(BCS_InteractObject.InteractPointData.RewardEffects)
  S0001 @60: &ReturnValue = CallFunc_Array_IsNotEmpty_ReturnValue
  S0002 @79: return &ReturnValue
  S0003 @89: end_of_script
```

### Function `HideDialogueForSearch` (statements: 5, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(WB Dialoge)
  S0001 @29: if (!CallFunc_IsValid_ReturnValue) goto L0003 (@79)
  S0002 @43: WB Dialoge.RemoveFromParent()
  S0003 @79: return
  S0004 @81: end_of_script
```

### Function `HideSoul` (statements: 3, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BCS_InteractObjectReward.HideSoulWithFade(PF_GHOST_A)
  S0001 @19: return
  S0002 @21: end_of_script
```

### Function `Interacted` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(1003 -> L0047)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `On Confierm Reward` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(2857 -> L0121)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnAccept` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(1946 -> L0083)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnEndedDelegate_Event` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_EndedObject = EndedObject
  S0001 @18: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(4164 -> L0171)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `OnEndSearchMode` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(4035 -> L0163)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnReject` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(2046 -> L0089)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnStartSearchMode` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(3985 -> L0161)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ReceiveBeginPlay` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(2628 -> L0111)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ReducePlayerAlcohol` (statements: 9, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_MainGameSubsystem)
  S0001 @30: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(CallFunc_GetWorldSubsystem_ReturnValue)
  S0002 @59: if (!CallFunc_IsValid_ReturnValue) goto L0007 (@235)
  S0003 @73: CallFunc_Multiply_IntInt_ReturnValue = KismetMathLibrary.Multiply_IntInt(Value, -1)
  S0004 @115: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_MainGameSubsystem)
  S0005 @145: CallFunc_GetWorldSubsystem_ReturnValue.Player.DrinkerStatus.AddCurrentAlcohol(CallFunc_Multiply_IntInt_ReturnValue)
  S0006 @230: goto L0007 (@235)
  S0007 @235: return
  S0008 @237: end_of_script
```

### Function `RefreshHintOutline` (statements: 6, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(OutlineActor)
  S0001 @29: CallFunc_BooleanAND_ReturnValue = KismetMathLibrary.BooleanAND(bHintOutlineActive, CallFunc_IsValid_ReturnValue)
  S0002 @67: if (!CallFunc_BooleanAND_ReturnValue) goto L0004 (@150)
  S0003 @81: OutlineActor.StaticMeshComponent.SetOverlayMaterial(HintOutlineMaterial, false, 0)
  S0004 @150: return
  S0005 @152: end_of_script
```

### Function `Remove Widgets` (statements: 14, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: push_return L0012 (@188)
  S0001 @5: push_return L0009 (@165)
  S0002 @10: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(WB Choise)
  S0003 @39: if (!CallFunc_IsValid_ReturnValue) goto L0005 (@89)
  S0004 @53: WB Choise.RemoveFromParent()
  S0005 @89: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(WB Dialoge)
  S0006 @118: if (!CallFunc_IsValid_ReturnValue_1) pop_execution_flow
  S0007 @128: WB Dialoge.RemoveFromParent()
  S0008 @164: pop_execution_flow (jump to top of return stack)
  S0009 @165: WB Choise = null
  S0010 @176: WB Dialoge = null
  S0011 @187: pop_execution_flow (jump to top of return stack)
  S0012 @188: return
  S0013 @190: end_of_script
```

### Function `ShowChoiseWidget` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(4774 -> L0190)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ShowDialogueForSearch` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(4591 -> L0185)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `StartFocus` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(1941 -> L0082)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `Stop Aura` (statements: 13, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: push_return L0011 (@201)
  S0001 @5: push_return L0006 (@86)
  S0002 @10: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(SpawnedAuraEffect)
  S0003 @39: if (!CallFunc_IsValid_ReturnValue_1) pop_execution_flow
  S0004 @49: SpawnedAuraEffect.Deactivate()
  S0005 @85: pop_execution_flow (jump to top of return stack)
  S0006 @86: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(OutlineActor)
  S0007 @115: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0008 @125: OutlineActor.StaticMeshComponent.SetOverlayMaterial(null, false, 0)
  S0009 @186: ClearHintOutline()
  S0010 @200: pop_execution_flow (jump to top of return stack)
  S0011 @201: return
  S0012 @203: end_of_script
```

### Function `StopSoulLoopSE` (statements: 3, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: SoulAura_Loop.FadeOut(1.0, 0.0, 0)
  S0001 @48: return
  S0002 @50: end_of_script
```

### Function `UpdateSoulTransform` (statements: 5, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_Distance = Distance
  S0001 @18: self.K2Node_CustomEvent_OffsetZ = OffsetZ
  S0002 @36: BP_InteractObjectReward_C.ExecuteUbergraph_BP_InteractObjectReward(5923 -> L0219)
  S0003 @51: return
  S0004 @53: end_of_script
```

### Function `UserConstructionScript` (statements: 5, class=Function, flags=FUNC_Event, FUNC_Public, FUNC_HasDefaults, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: PF_GHOST_A.K2_AddLocalOffset(Effect Offset, false, CallFunc_K2_AddLocalOffset_SweepHitResult, false)
  S0001 @52: CallFunc_Conv_DoubleToVector_ReturnValue = KismetMathLibrary.Conv_DoubleToVector(Effect Scale)
  S0002 @89: PF_GHOST_A.SetRelativeScale3D(CallFunc_Conv_DoubleToVector_ReturnValue)
  S0003 @130: return
  S0004 @132: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Other/BP_WarpPoint.uasset`

Exports: 0:Arrow_GEN_VARIABLE[ArrowComponent], 1:BP_WarpPoint_C[BlueprintGeneratedClass], 2:Default__BP_WarpPoint_C[BP_WarpPoint_C], 3:Camera_GEN_VARIABLE[CameraComponent], 4:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 5:SCS_Node_0[SCS_Node], 6:SCS_Node_2[SCS_Node], 7:SCS_Node_3[SCS_Node], 8:SimpleConstructionScript_0[SimpleConstructionScript]

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.uasset`

Exports: 0:GA_SearchMode_Player_C[BlueprintGeneratedClass], 1:ExecuteUbergraph_GA_SearchMode_Player[Function], 2:K2_ActivateAbility[Function], 3:Default__GA_SearchMode_Player_C[GA_SearchMode_Player_C]

### Function `ExecuteUbergraph_GA_SearchMode_Player` (statements: 10, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction)
Event entry points: K2_ActivateAbility -> L0007 (@133)
```text
  S0000 @0: goto *EntryPoint
  S0001 @10: CallFunc_GetAvatarActorFromActorInfo_ReturnValue = GameplayAbility.GetAvatarActorFromActorInfo()
  S0002 @30: K2Node_DynamicCast_AsBP_Player_Search = dynamic_cast<BP_Player_Search_C>(CallFunc_GetAvatarActorFromActorInfo_ReturnValue)
  S0003 @66: K2Node_DynamicCast_bSuccess = CST_ObjectToBool(K2Node_DynamicCast_AsBP_Player_Search)
  S0004 @95: if (!K2Node_DynamicCast_bSuccess) goto L0008 (@138)
  S0005 @109: Player Search = K2Node_DynamicCast_AsBP_Player_Search
  S0006 @128: goto L0008 (@138)
  S0007 @133: goto L0001 (@10)
  S0008 @138: return
  S0009 @140: end_of_script
```

### Function `K2_ActivateAbility` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_C.ExecuteUbergraph_GA_SearchMode_Player(133 -> L0007)
  S0001 @15: return
  S0002 @17: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player_SearchInteractObject.uasset`

Exports: 0:GA_SearchMode_Player_SearchInteractObject_C[BlueprintGeneratedClass], 1:EventReceived_0C6F902B4AB8CB09E9AD1AB2825F070B[Function], 2:EventReceived_69E738684EF9D676F133AA88164D4CDE[Function], 3:ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject[Function], 4:K2_ActivateAbility[Function], 5:K2_OnEndAbility[Function], 6:OnRejected[Function], 7:OnTargetReady_7169C5C148BE1136BD4FAF97D3C00D7F[Function], 8:Default__GA_SearchMode_Player_SearchInteractObject_C[GA_SearchMode_Player_SearchInteractObject_C]

### Function `EventReceived_0C6F902B4AB8CB09E9AD1AB2825F070B` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_Payload_1 = Payload
  S0001 @18: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(2612 -> L0120)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `EventReceived_69E738684EF9D676F133AA88164D4CDE` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_Payload = Payload
  S0001 @18: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(317 -> L0016)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject` (statements: 124, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: EventReceived_0C6F902B4AB8CB09E9AD1AB2825F070B -> L0120 (@2612); EventReceived_69E738684EF9D676F133AA88164D4CDE -> L0016 (@317); K2_ActivateAbility -> L0110 (@2497); K2_OnEndAbility -> L0109 (@2492); OnRejected -> L0117 (@2559); OnTargetReady_7169C5C148BE1136BD4FAF97D3C00D7F -> L0113 (@2517)
```text
  S0000 @0: push_return L0122 (@2644)
  S0001 @5: goto *EntryPoint
  S0002 @15: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(Current Intractable Object)
  S0003 @44: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0004 @54: Current Intractable Object.EndFocus()
  S0005 @90: CallFunc_IsValid_ReturnValue_3 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0006 @119: if (!CallFunc_IsValid_ReturnValue_3) pop_execution_flow
  S0007 @129: WB Interact Input.End()
  S0008 @165: pop_execution_flow (jump to top of return stack)
  S0009 @166: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(Current Intractable Object)
  S0010 @195: if (!CallFunc_IsValid_ReturnValue_1) pop_execution_flow
  S0011 @205: Current Intractable Object.EndFocus()
  S0012 @241: CallFunc_IsValid_ReturnValue_5 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0013 @270: if (!CallFunc_IsValid_ReturnValue_5) pop_execution_flow
  S0014 @280: WB Interact Input.End()
  S0015 @316: pop_execution_flow (jump to top of return stack)
  S0016 @317: Temp_struct_Variable = K2Node_CustomEvent_Payload
  S0017 @344: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0018 @374: CallFunc_GetWorldSubsystem_ReturnValue.ReduceSearchCount()
  S0019 @406: pop_execution_flow (jump to top of return stack)
  S0020 @407: CallFunc_WaitGameplayEvent_ReturnValue = AbilityTask_WaitGameplayEvent.WaitGameplayEvent(self, GameplayTag{'Bacchus.Event.InteractReward.Granted'}, null, false, true)
  S0021 @458: CallFunc_IsValid_ReturnValue_2 = KismetSystemLibrary.IsValid(CallFunc_WaitGameplayEvent_ReturnValue)
  S0022 @487: if (!CallFunc_IsValid_ReturnValue_2) pop_execution_flow
  S0023 @497: bind self.EventReceived_69E738684EF9D676F133AA88164D4CDE -> K2Node_CreateDelegate_OutputDelegate
  S0024 @520: add_delegate(CallFunc_WaitGameplayEvent_ReturnValue.EventReceived, K2Node_CreateDelegate_OutputDelegate)
  S0025 @561: CallFunc_WaitGameplayEvent_ReturnValue.ReadyForActivation()
  S0026 @593: pop_execution_flow (jump to top of return stack)
  S0027 @594: CallFunc_Create_ReturnValue = Default__WidgetBlueprintLibrary.Create(self, WB_InteractInputButton_C, null)
  S0028 @647: WB Interact Input = CallFunc_Create_ReturnValue
  S0029 @666: CallFunc_AddToPlayerScreen_ReturnValue = WB Interact Input.AddToPlayerScreen(0)
  S0030 @713: pop_execution_flow (jump to top of return stack)
  S0031 @714: CallFunc_IsValid_ReturnValue_4 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0032 @743: if (!CallFunc_IsValid_ReturnValue_4) pop_execution_flow
  S0033 @753: CallFunc_GetInteractActionText_ReturnValue = Current Intractable Object.GetInteractActionText()
  S0034 @803: WB Interact Input.Start(CallFunc_GetInteractActionText_ReturnValue)
  S0035 @848: pop_execution_flow (jump to top of return stack)
  S0036 @849: CallFunc_IsValid_ReturnValue_6 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0037 @878: if (!CallFunc_IsValid_ReturnValue_6) pop_execution_flow
  S0038 @888: WB Interact Input.RemoveFromParent()
  S0039 @924: pop_execution_flow (jump to top of return stack)
  S0040 @925: CallFunc_IsValid_ReturnValue_7 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0041 @954: if (!CallFunc_IsValid_ReturnValue_7) pop_execution_flow
  S0042 @964: WB Interact Input.End()
  S0043 @1000: pop_execution_flow (jump to top of return stack)
  S0044 @1001: CallFunc_IsValid_ReturnValue_8 = KismetSystemLibrary.IsValid(Current Intractable Object)
  S0045 @1030: if (!CallFunc_IsValid_ReturnValue_8) pop_execution_flow
  S0046 @1040: K2Node_DynamicCast_AsBCS_Interact_Object_Reward = dynamic_cast<BCS_InteractObjectReward>(Current Intractable Object)
  S0047 @1076: K2Node_DynamicCast_bSuccess = CST_ObjectToBool(K2Node_DynamicCast_AsBCS_Interact_Object_Reward)
  S0048 @1105: if (!K2Node_DynamicCast_bSuccess) pop_execution_flow
  S0049 @1115: bind self.OnRejected -> K2Node_CreateDelegate_OutputDelegate_1
  S0050 @1138: add_delegate(K2Node_DynamicCast_AsBCS_Interact_Object_Reward.OnRewardRejected, K2Node_CreateDelegate_OutputDelegate_1)
  S0051 @1179: pop_execution_flow (jump to top of return stack)
  S0052 @1180: CallFunc_IsValid_ReturnValue_9 = KismetSystemLibrary.IsValid(WB Interact Input)
  S0053 @1209: if (!CallFunc_IsValid_ReturnValue_9) pop_execution_flow
  S0054 @1219: CallFunc_GetInteractActionText_ReturnValue_1 = K2Node_CustomEvent_InteractObjectReward.GetInteractActionText()
  S0055 @1269: WB Interact Input.Start(CallFunc_GetInteractActionText_ReturnValue_1)
  S0056 @1314: pop_execution_flow (jump to top of return stack)
  S0057 @1315: push_return L0071 (@1680)
  S0058 @1320: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, TargetingSubsystem)
  S0059 @1350: CallFunc_GetTargetingResultsActors_Targets = []
  S0060 @1361: CallFunc_GetGameInstanceSubsystem_ReturnValue.GetTargetingResultsActors(Temp_struct_Variable_1, CallFunc_GetTargetingResultsActors_Targets)
  S0061 @1411: CallFunc_Array_IsNotEmpty_ReturnValue = Default__KismetArrayLibrary.Array_IsNotEmpty(CallFunc_GetTargetingResultsActors_Targets)
  S0062 @1462: if (!CallFunc_Array_IsNotEmpty_ReturnValue) goto L0080 (@1902)
  S0063 @1476: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, TargetingSubsystem)
  S0064 @1506: CallFunc_GetTargetingResultsActors_Targets = []
  S0065 @1517: CallFunc_GetGameInstanceSubsystem_ReturnValue.GetTargetingResultsActors(Temp_struct_Variable_1, CallFunc_GetTargetingResultsActors_Targets)
  S0066 @1567: Default__KismetArrayLibrary.Array_Get(CallFunc_GetTargetingResultsActors_Targets, 0, CallFunc_Array_Get_Item)
  S0067 @1622: CallFunc_NotEqual_ObjectObject_ReturnValue = KismetMathLibrary.NotEqual_ObjectObject(Current Intractable Object, CallFunc_Array_Get_Item)
  S0068 @1660: if (!CallFunc_NotEqual_ObjectObject_ReturnValue) pop_execution_flow
  S0069 @1670: push_return L0084 (@1924)
  S0070 @1675: goto L0002 (@15)
  S0071 @1680: Async Task Targeting.EndTask()
  S0072 @1712: CallFunc_PerformTargetingRequest_ReturnValue = AbilityTask_PerformTargeting.PerformTargetingRequest(self, DT_TargetPreset_Interact, true)
  S0073 @1743: CallFunc_IsValid_ReturnValue_11 = KismetSystemLibrary.IsValid(CallFunc_PerformTargetingRequest_ReturnValue)
  S0074 @1772: if (!CallFunc_IsValid_ReturnValue_11) goto L0078 (@1882)
  S0075 @1786: bind self.OnTargetReady_7169C5C148BE1136BD4FAF97D3C00D7F -> K2Node_CreateDelegate_OutputDelegate_2
  S0076 @1809: add_delegate(CallFunc_PerformTargetingRequest_ReturnValue.OnTargetReady, K2Node_CreateDelegate_OutputDelegate_2)
  S0077 @1850: CallFunc_PerformTargetingRequest_ReturnValue.ReadyForActivation()
  S0078 @1882: Async Task Targeting = CallFunc_PerformTargetingRequest_ReturnValue
  S0079 @1901: pop_execution_flow (jump to top of return stack)
  S0080 @1902: push_return L0082 (@1912)
  S0081 @1907: goto L0009 (@166)
  S0082 @1912: Current Intractable Object = null
  S0083 @1923: pop_execution_flow (jump to top of return stack)
  S0084 @1924: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, TargetingSubsystem)
  S0085 @1954: CallFunc_GetTargetingResultsActors_Targets = []
  S0086 @1965: CallFunc_GetGameInstanceSubsystem_ReturnValue.GetTargetingResultsActors(Temp_struct_Variable_1, CallFunc_GetTargetingResultsActors_Targets)
  S0087 @2015: Default__KismetArrayLibrary.Array_Get(CallFunc_GetTargetingResultsActors_Targets, 0, CallFunc_Array_Get_Item)
  S0088 @2070: K2Node_DynamicCast_AsBCS_Interact_Object = dynamic_cast<BCS_InteractObject>(CallFunc_Array_Get_Item)
  S0089 @2106: K2Node_DynamicCast_bSuccess_1 = CST_ObjectToBool(K2Node_DynamicCast_AsBCS_Interact_Object)
  S0090 @2135: if (!K2Node_DynamicCast_bSuccess_1) pop_execution_flow
  S0091 @2145: Current Intractable Object = K2Node_DynamicCast_AsBCS_Interact_Object
  S0092 @2164: Current Intractable Object.StartFocus()
  S0093 @2200: goto L0031 (@714)
  S0094 @2205: Current Intractable Object.Interacted()
  S0095 @2241: goto L0040 (@925)
  S0096 @2246: CallFunc_IsValid_ReturnValue_10 = KismetSystemLibrary.IsValid(Current Intractable Object)
  S0097 @2275: if (!CallFunc_IsValid_ReturnValue_10) pop_execution_flow
  S0098 @2285: goto L0094 (@2205)
  S0099 @2290: push_return L0020 (@407)
  S0100 @2295: push_return L0102 (@2305)
  S0101 @2300: goto L0072 (@1712)
  S0102 @2305: CallFunc_WaitGameplayEvent_ReturnValue_1 = AbilityTask_WaitGameplayEvent.WaitGameplayEvent(self, GameplayTag{'Bacchus.Input.Interact'}, null, false, true)
  S0103 @2356: CallFunc_IsValid_ReturnValue_12 = KismetSystemLibrary.IsValid(CallFunc_WaitGameplayEvent_ReturnValue_1)
  S0104 @2385: if (!CallFunc_IsValid_ReturnValue_12) pop_execution_flow
  S0105 @2395: bind self.EventReceived_0C6F902B4AB8CB09E9AD1AB2825F070B -> K2Node_CreateDelegate_OutputDelegate_3
  S0106 @2418: add_delegate(CallFunc_WaitGameplayEvent_ReturnValue_1.EventReceived, K2Node_CreateDelegate_OutputDelegate_3)
  S0107 @2459: CallFunc_WaitGameplayEvent_ReturnValue_1.ReadyForActivation()
  S0108 @2491: pop_execution_flow (jump to top of return stack)
  S0109 @2492: goto L0036 (@849)
  S0110 @2497: GA_SearchMode_Player_C.K2_ActivateAbility()
  S0111 @2507: push_return L0099 (@2290)
  S0112 @2512: goto L0027 (@594)
  S0113 @2517: Temp_struct_Variable_1 = K2Node_CustomEvent_TargetingRequestHandle
  S0114 @2544: goto L0057 (@1315)
  S0115 @2549: push_return L0044 (@1001)
  S0116 @2554: goto L0096 (@2246)
  S0117 @2559: CallFunc_EqualEqual_ObjectObject_ReturnValue = KismetMathLibrary.EqualEqual_ObjectObject(Current Intractable Object, K2Node_CustomEvent_InteractObjectReward)
  S0118 @2597: if (!CallFunc_EqualEqual_ObjectObject_ReturnValue) pop_execution_flow
  S0119 @2607: goto L0052 (@1180)
  S0120 @2612: Temp_struct_Variable_2 = K2Node_CustomEvent_Payload_1
  S0121 @2639: goto L0115 (@2549)
  S0122 @2644: return
  S0123 @2646: end_of_script
```

### Function `K2_ActivateAbility` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(2497 -> L0110)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `K2_OnEndAbility` (statements: 4, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_Event_bWasCancelled = bWasCancelled
  S0001 @18: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(2492 -> L0109)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `OnRejected` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_InteractObjectReward = InteractObjectReward
  S0001 @18: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(2559 -> L0117)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `OnTargetReady_7169C5C148BE1136BD4FAF97D3C00D7F` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_TargetingRequestHandle = TargetingRequestHandle
  S0001 @18: GA_SearchMode_Player_SearchInteractObject_C.ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject(2517 -> L0113)
  S0002 @33: return
  S0003 @35: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player_StartFromLose.uasset`

Exports: 0:GA_SearchMode_Player_StartFromLose_C[BlueprintGeneratedClass], 1:DecreseFamAlcohol[Function], 2:ExecuteUbergraph_GA_SearchMode_Player_StartFromLose[Function], 3:K2_ActivateAbility[Function], 4:On Intearcted Door To Bar[Function], 5:OnFinish_0C6C2012487C48766F48198991DA00A7[Function], 6:OnFinish_4E29B63D433C4E902A81AE8BDC233AFE[Function], 7:OnFinish_CD3AAC1546A40C7B0952E6B00A9AC9A6[Function], 8:OnFinish_F1DB4C7846646A87071E2B898AF9EB79[Function], 9:Default__GA_SearchMode_Player_StartFromLose_C[GA_SearchMode_Player_StartFromLose_C]

### Function `DecreseFamAlcohol` (statements: 8, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_MainGameSubsystem)
  S0001 @30: DrinkerStatus = CallFunc_GetWorldSubsystem_ReturnValue.Bartender.DrinkerStatus
  S0002 @93: CallFunc_Conv_IntToDouble_ReturnValue = KismetMathLibrary.Conv_IntToDouble(DrinkerStatus.AlcoholCurrent)
  S0003 @152: CallFunc_Multiply_DoubleDouble_ReturnValue = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_Conv_IntToDouble_ReturnValue, 0.1)
  S0004 @198: CallFunc_FTrunc_ReturnValue = KismetMathLibrary.FTrunc(CallFunc_Multiply_DoubleDouble_ReturnValue)
  S0005 @235: DrinkerStatus.SetCurrentAlcohol(CallFunc_FTrunc_ReturnValue, false)
  S0006 @277: return
  S0007 @279: end_of_script
```

### Function `ExecuteUbergraph_GA_SearchMode_Player_StartFromLose` (statements: 85, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: K2_ActivateAbility -> L0075 (@2145); On Intearcted Door To Bar -> L0072 (@2027); OnFinish_0C6C2012487C48766F48198991DA00A7 -> L0045 (@1304); OnFinish_4E29B63D433C4E902A81AE8BDC233AFE -> L0032 (@1010); OnFinish_CD3AAC1546A40C7B0952E6B00A9AC9A6 -> L0014 (@567); OnFinish_F1DB4C7846646A87071E2B898AF9EB79 -> L0002 (@15)
```text
  S0000 @0: push_return L0083 (@2308)
  S0001 @5: goto *EntryPoint
  S0002 @15: CallFunc_GetAllActorsOfClassWithTag_OutActors = []
  S0003 @26: GameplayStatics.GetAllActorsOfClassWithTag(self, BP_WarpPoint_C, 'AfterInteractGlass', CallFunc_GetAllActorsOfClassWithTag_OutActors)
  S0004 @68: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllActorsOfClassWithTag_OutActors, 0, CallFunc_Array_Get_Item)
  S0005 @123: CallFunc_GetTransform_ReturnValue = CallFunc_Array_Get_Item.GetTransform()
  S0006 @173: KismetMathLibrary.BreakTransform(CallFunc_GetTransform_ReturnValue, CallFunc_BreakTransform_Location, CallFunc_BreakTransform_Rotation, CallFunc_BreakTransform_Scale)
  S0007 @219: CallFunc_MakeTransform_ReturnValue = KismetMathLibrary.MakeTransform(CallFunc_BreakTransform_Location, CallFunc_BreakTransform_Rotation, Vector({"X": 1.0, "Y": 1.0, "Z": 1.0}))
  S0008 @290: CallFunc_K2_SetActorTransform_ReturnValue = Player Search.K2_SetActorTransform(CallFunc_MakeTransform_ReturnValue, false, CallFunc_K2_SetActorTransform_SweepHitResult, false)
  S0009 @352: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllActorsOfClassWithTag_OutActors, 0, CallFunc_Array_Get_Item)
  S0010 @407: CallFunc_K2_GetComponentRotation_ReturnValue = CallFunc_Array_Get_Item.Camera.K2_GetComponentRotation()
  S0011 @479: CallFunc_GetController_ReturnValue = Player Search.GetController()
  S0012 @521: CallFunc_GetController_ReturnValue.SetControlRotation(CallFunc_K2_GetComponentRotation_ReturnValue)
  S0013 @566: pop_execution_flow (jump to top of return stack)
  S0014 @567: push_return L0018 (@686)
  S0015 @572: CallFunc_GetPlayerCameraManager_ReturnValue_1 = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0016 @598: CallFunc_GetPlayerCameraManager_ReturnValue_1.StartCameraFade(1.0, 0.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, false)
  S0017 @685: pop_execution_flow (jump to top of return stack)
  S0018 @686: CallFunc_WaitDelay_ReturnValue_2 = AbilityTask_WaitDelay.WaitDelay(self, 1.0)
  S0019 @712: CallFunc_IsValid_ReturnValue_2 = KismetSystemLibrary.IsValid(CallFunc_WaitDelay_ReturnValue_2)
  S0020 @741: if (!CallFunc_IsValid_ReturnValue_2) pop_execution_flow
  S0021 @751: bind self.OnFinish_0C6C2012487C48766F48198991DA00A7 -> K2Node_CreateDelegate_OutputDelegate_1
  S0022 @774: add_delegate(CallFunc_WaitDelay_ReturnValue_2.OnFinish, K2Node_CreateDelegate_OutputDelegate_1)
  S0023 @815: CallFunc_WaitDelay_ReturnValue_2.ReadyForActivation()
  S0024 @847: pop_execution_flow (jump to top of return stack)
  S0025 @848: CallFunc_WaitDelay_ReturnValue = AbilityTask_WaitDelay.WaitDelay(self, 1.0)
  S0026 @874: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(CallFunc_WaitDelay_ReturnValue)
  S0027 @903: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0028 @913: bind self.OnFinish_CD3AAC1546A40C7B0952E6B00A9AC9A6 -> K2Node_CreateDelegate_OutputDelegate_2
  S0029 @936: add_delegate(CallFunc_WaitDelay_ReturnValue.OnFinish, K2Node_CreateDelegate_OutputDelegate_2)
  S0030 @977: CallFunc_WaitDelay_ReturnValue.ReadyForActivation()
  S0031 @1009: pop_execution_flow (jump to top of return stack)
  S0032 @1010: CallFunc_GetAvatarActorFromActorInfo_ReturnValue = GameplayAbility.GetAvatarActorFromActorInfo()
  S0033 @1030: K2Node_DynamicCast_AsBP_Player_Search = dynamic_cast<BP_Player_Search_C>(CallFunc_GetAvatarActorFromActorInfo_ReturnValue)
  S0034 @1066: K2Node_DynamicCast_bSuccess = CST_ObjectToBool(K2Node_DynamicCast_AsBP_Player_Search)
  S0035 @1095: if (!K2Node_DynamicCast_bSuccess) pop_execution_flow
  S0036 @1105: K2Node_DynamicCast_AsBP_Player_Search.End Search Mode()
  S0037 @1141: pop_execution_flow (jump to top of return stack)
  S0038 @1142: CallFunc_WaitDelay_ReturnValue_1 = AbilityTask_WaitDelay.WaitDelay(self, 1.0)
  S0039 @1168: CallFunc_IsValid_ReturnValue_1 = KismetSystemLibrary.IsValid(CallFunc_WaitDelay_ReturnValue_1)
  S0040 @1197: if (!CallFunc_IsValid_ReturnValue_1) pop_execution_flow
  S0041 @1207: bind self.OnFinish_4E29B63D433C4E902A81AE8BDC233AFE -> K2Node_CreateDelegate_OutputDelegate
  S0042 @1230: add_delegate(CallFunc_WaitDelay_ReturnValue_1.OnFinish, K2Node_CreateDelegate_OutputDelegate)
  S0043 @1271: CallFunc_WaitDelay_ReturnValue_1.ReadyForActivation()
  S0044 @1303: pop_execution_flow (jump to top of return stack)
  S0045 @1304: CallFunc_GetPlayerCameraManager_ReturnValue = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0046 @1330: CallFunc_GetPlayerCameraManager_ReturnValue.StartCameraFade(0.0, 1.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, true)
  S0047 @1417: goto L0038 (@1142)
  S0048 @1422: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0049 @1452: CallFunc_GetGameInstanceSubsystem_ReturnValue.DecreaseLP()
  S0050 @1484: DecreseFamAlcohol()
  S0051 @1498: CallFunc_GetGameInstanceSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0052 @1528: CallFunc_AsyncSaveData_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue_1.AsyncSaveData()
  S0053 @1570: pop_execution_flow (jump to top of return stack)
  S0054 @1571: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0055 @1601: CallFunc_GetWorldSubsystem_ReturnValue.ActivateInteractPointsByLose()
  S0056 @1633: pop_execution_flow (jump to top of return stack)
  S0057 @1634: Temp_struct_Variable = CBS_ScriptArgs{{}, {}, {}}
  S0058 @1732: CallFunc_RunScript_ReturnValue = CBS_ScriptLibrary.RunScript(self, CS_Search_StartFromLose, null, Temp_struct_Variable)
  S0059 @1772: pop_execution_flow (jump to top of return stack)
  S0060 @1773: CallFunc_GetWorldSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0061 @1803: CallFunc_IsResumedFromSave_ReturnValue = CallFunc_GetWorldSubsystem_ReturnValue_1.IsResumedFromSave()
  S0062 @1845: if (!CallFunc_IsResumedFromSave_ReturnValue) goto L0048 (@1422)
  S0063 @1859: pop_execution_flow (jump to top of return stack)
  S0064 @1860: push_return L0025 (@848)
  S0065 @1865: CallFunc_WaitDelay_ReturnValue_3 = AbilityTask_WaitDelay.WaitDelay(self, 0.5)
  S0066 @1891: CallFunc_IsValid_ReturnValue_3 = KismetSystemLibrary.IsValid(CallFunc_WaitDelay_ReturnValue_3)
  S0067 @1920: if (!CallFunc_IsValid_ReturnValue_3) pop_execution_flow
  S0068 @1930: bind self.OnFinish_F1DB4C7846646A87071E2B898AF9EB79 -> K2Node_CreateDelegate_OutputDelegate_3
  S0069 @1953: add_delegate(CallFunc_WaitDelay_ReturnValue_3.OnFinish, K2Node_CreateDelegate_OutputDelegate_3)
  S0070 @1994: CallFunc_WaitDelay_ReturnValue_3.ReadyForActivation()
  S0071 @2026: pop_execution_flow (jump to top of return stack)
  S0072 @2027: CallFunc_GetPlayerCameraManager_ReturnValue_2 = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0073 @2053: CallFunc_GetPlayerCameraManager_ReturnValue_2.StartCameraFade(0.0, 1.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, true)
  S0074 @2140: goto L0064 (@1860)
  S0075 @2145: GA_SearchMode_Player_C.K2_ActivateAbility()
  S0076 @2155: push_return L0057 (@1634)
  S0077 @2160: push_return L0054 (@1571)
  S0078 @2165: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0079 @2199: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeLoaded(false)
  S0080 @2236: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0081 @2270: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeVisible(false)
  S0082 @2303: goto L0060 (@1773)
  S0083 @2308: return
  S0084 @2310: end_of_script
```

### Function `K2_ActivateAbility` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(2145 -> L0075)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `On Intearcted Door To Bar` (statements: 4, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_InteractObject = InteractObject
  S0001 @18: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(2027 -> L0072)
  S0002 @33: return
  S0003 @35: end_of_script
```

### Function `OnFinish_0C6C2012487C48766F48198991DA00A7` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(1304 -> L0045)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnFinish_4E29B63D433C4E902A81AE8BDC233AFE` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(1010 -> L0032)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnFinish_CD3AAC1546A40C7B0952E6B00A9AC9A6` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(567 -> L0014)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnFinish_F1DB4C7846646A87071E2B898AF9EB79` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromLose_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromLose(15 -> L0002)
  S0001 @15: return
  S0002 @17: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player_StartFromWin.uasset`

Exports: 0:GA_SearchMode_Player_StartFromWin_C[BlueprintGeneratedClass], 1:ExecuteUbergraph_GA_SearchMode_Player_StartFromWin[Function], 2:K2_ActivateAbility[Function], 3:Default__GA_SearchMode_Player_StartFromWin_C[GA_SearchMode_Player_StartFromWin_C]

### Function `ExecuteUbergraph_GA_SearchMode_Player_StartFromWin` (statements: 29, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: K2_ActivateAbility -> L0026 (@865)
```text
  S0000 @0: push_return L0027 (@870)
  S0001 @5: goto *EntryPoint
  S0002 @15: CallFunc_GetGameInstanceSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0003 @45: CallFunc_AsyncSaveData_ReturnValue = CallFunc_GetGameInstanceSubsystem_ReturnValue.AsyncSaveData()
  S0004 @87: Temp_struct_Variable = CBS_ScriptArgs{{}, {}, {}}
  S0005 @185: CallFunc_RunScript_ReturnValue = CBS_ScriptLibrary.RunScript(self, CS_Search_StartFromWin, null, Temp_struct_Variable)
  S0006 @225: pop_execution_flow (jump to top of return stack)
  S0007 @226: push_return L0017 (@609)
  S0008 @231: CallFunc_K2_SetActorTransform_ReturnValue = Player Search.K2_SetActorTransform(Player Search.Save Spawn Transform, false, CallFunc_K2_SetActorTransform_SweepHitResult, true)
  S0009 @315: CallFunc_GetController_ReturnValue = Player Search.GetController()
  S0010 @357: KismetMathLibrary.BreakTransform(Player Search.Save Spawn Transform, CallFunc_BreakTransform_Location, CallFunc_BreakTransform_Rotation, CallFunc_BreakTransform_Scale)
  S0011 @425: CallFunc_GetController_ReturnValue.SetControlRotation(CallFunc_BreakTransform_Rotation)
  S0012 @470: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0013 @504: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeLoaded(true)
  S0014 @541: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0015 @575: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeVisible(true)
  S0016 @608: pop_execution_flow (jump to top of return stack)
  S0017 @609: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0018 @639: CallFunc_GetWorldSubsystem_ReturnValue.ActivateInteractPointsByWin()
  S0019 @671: CallFunc_GetWorldSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_MainGameSubsystem)
  S0020 @701: CallFunc_GetWorldSubsystem_ReturnValue_1.Bartender.DrinkerStatus.SetCurrentAlcohol(0, false)
  S0021 @783: CallFunc_GetGameInstanceSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)
  S0022 @813: CallFunc_GetGameInstanceSubsystem_ReturnValue_1.AdvanceClearedRoundIndex()
  S0023 @845: goto L0002 (@15)
  S0024 @850: GA_SearchMode_Player_C.K2_ActivateAbility()
  S0025 @860: goto L0007 (@226)
  S0026 @865: goto L0024 (@850)
  S0027 @870: return
  S0028 @872: end_of_script
```

### Function `K2_ActivateAbility` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: GA_SearchMode_Player_StartFromWin_C.ExecuteUbergraph_GA_SearchMode_Player_StartFromWin(865 -> L0026)
  S0001 @15: return
  S0002 @17: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Player/BP_Player_Search.uasset`

Exports: 0:Arrow1_GEN_VARIABLE[ArrowComponent], 1:AbilitySystem[BCS_AbilitySystemComponent], 2:BP_Player_Search_C[BlueprintGeneratedClass], 3:Default__BP_Player_Search_C[BP_Player_Search_C], 4:CollisionCylinder[CapsuleComponent], 5:CharMoveComp[CharacterMovementComponent], 6:EnhancedInputActionDelegateBinding_0[EnhancedInputActionDelegateBinding], 7:End Search Mode[Function], 8:ExecuteUbergraph_BP_Player_Search[Function], 9:InpActEvt_IA_Interact_K2Node_EnhancedInputActionEvent_0[Function], 10:InpActEvt_IA_Look_K2Node_EnhancedInputActionEvent_1[Function], 11:InpActEvt_IA_Move_K2Node_EnhancedInputActionEvent_2[Function], 12:On Serach Exhaused[Function], 13:On Start Search[Function], 14:OnChangeSearchableCount[Function], 15:ReceiveBeginPlay[Function], 16:Reset Talk Last[Function], 17:SetupCommon[Function], 18:SetupLight[Function], 19:Start Event Phase[Function], 20:Start Search Phase[Function], 21:Talk Last Search Turn[Function], 22:GameplayCamera_GEN_VARIABLE[GameplayCameraComponent], 23:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 24:SCS_Node_0[SCS_Node], 25:SCS_Node_1[SCS_Node], 26:SCS_Node_2[SCS_Node], 27:SCS_Node_3[SCS_Node], 28:SteamNativeBridge[SIB_SteamNativeInputBridge], 29:SimpleConstructionScript_0[SimpleConstructionScript], 30:CharacterMesh0[SkeletalMeshComponent], 31:SpotLight_GEN_VARIABLE[SpotLightComponent]

### Function `End Search Mode` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(4532 -> L0192)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `ExecuteUbergraph_BP_Player_Search` (statements: 278, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: End Search Mode -> L0192 (@4532); InpActEvt_IA_Interact_K2Node_EnhancedInputActionEvent_0 -> L0268 (@6746); InpActEvt_IA_Look_K2Node_EnhancedInputActionEvent_1 -> L0215 (@5233); InpActEvt_IA_Move_K2Node_EnhancedInputActionEvent_2 -> L0260 (@6546); On Serach Exhaused -> L0223 (@5433); On Start Search -> L0191 (@4527); OnChangeSearchableCount -> L0231 (@5671); ReceiveBeginPlay -> L0181 (@4229); Reset Talk Last -> L0239 (@5959); Start Event Phase -> L0241 (@5969); Start Search Phase -> L0240 (@5964); Talk Last Search Turn -> L0235 (@5730)
```text
  S0000 @0: push_return L0276 (@6930)
  S0001 @5: goto *EntryPoint
  S0002 @15: push_return L0006 (@40)
  S0003 @20: push_return L0008 (@52)
  S0004 @25: if (!Temp_bool_Has_Been_Initd_Variable_1) goto L0016 (@108)
  S0005 @39: pop_execution_flow (jump to top of return stack)
  S0006 @40: Temp_bool_Whether_the_gate_is_currently_open_or_close_Variable = true
  S0007 @51: pop_execution_flow (jump to top of return stack)
  S0008 @52: if (!Temp_bool_IsClosed_Variable_1) goto L0010 (@67)
  S0009 @66: pop_execution_flow (jump to top of return stack)
  S0010 @67: Temp_bool_IsClosed_Variable_1 = true
  S0011 @78: if (!false) goto L0014 (@96)
  S0012 @84: Temp_bool_Whether_the_gate_is_currently_open_or_close_Variable = false
  S0013 @95: pop_execution_flow (jump to top of return stack)
  S0014 @96: Temp_bool_Whether_the_gate_is_currently_open_or_close_Variable = true
  S0015 @107: pop_execution_flow (jump to top of return stack)
  S0016 @108: Temp_bool_Has_Been_Initd_Variable_1 = true
  S0017 @119: if (!false) pop_execution_flow
  S0018 @121: Temp_bool_IsClosed_Variable_1 = true
  S0019 @132: pop_execution_flow (jump to top of return stack)
  S0020 @133: CallFunc_LoadClassAsset_Blocking_ReturnValue = KismetSystemLibrary.LoadClassAsset_Blocking(Search Mode UI Class)
  S0021 @162: CallFunc_Conv_SoftClassReferenceToClass_ReturnValue = KismetSystemLibrary.Conv_SoftClassReferenceToClass(Search Mode UI Class)
  S0022 @191: K2Node_ClassDynamicCast_AsUser_Widget = meta_cast<UserWidget>(CallFunc_Conv_SoftClassReferenceToClass_ReturnValue)
  S0023 @227: K2Node_ClassDynamicCast_bSuccess = CST_ObjectToBool(K2Node_ClassDynamicCast_AsUser_Widget)
  S0024 @256: CallFunc_Create_ReturnValue = Default__WidgetBlueprintLibrary.Create(self, K2Node_ClassDynamicCast_AsUser_Widget, null)
  S0025 @309: Serach Mode UI = CallFunc_Create_ReturnValue
  S0026 @328: CallFunc_AddToPlayerScreen_ReturnValue = CallFunc_Create_ReturnValue.AddToPlayerScreen(0)
  S0027 @375: pop_execution_flow (jump to top of return stack)
  S0028 @376: CallFunc_GetAllActorsOfClassWithTag_OutActors = []
  S0029 @387: GameplayStatics.GetAllActorsOfClassWithTag(self, BP_WarpPoint_C, 'AfterInteractGlass', CallFunc_GetAllActorsOfClassWithTag_OutActors)
  S0030 @429: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllActorsOfClassWithTag_OutActors, 0, CallFunc_Array_Get_Item)
  S0031 @484: CallFunc_GetTransform_ReturnValue_1 = CallFunc_Array_Get_Item.GetTransform()
  S0032 @534: KismetMathLibrary.BreakTransform(CallFunc_GetTransform_ReturnValue_1, CallFunc_BreakTransform_Location, CallFunc_BreakTransform_Rotation, CallFunc_BreakTransform_Scale)
  S0033 @580: CallFunc_MakeTransform_ReturnValue = KismetMathLibrary.MakeTransform(CallFunc_BreakTransform_Location, CallFunc_BreakTransform_Rotation, Vector({"X": 1.0, "Y": 1.0, "Z": 1.0}))
  S0034 @651: CallFunc_K2_SetActorTransform_ReturnValue = Actor.K2_SetActorTransform(CallFunc_MakeTransform_ReturnValue, false, CallFunc_K2_SetActorTransform_SweepHitResult, false)
  S0035 @691: CallFunc_GetController_ReturnValue = Pawn.GetController()
  S0036 @711: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllActorsOfClassWithTag_OutActors, 0, CallFunc_Array_Get_Item)
  S0037 @766: CallFunc_K2_GetComponentRotation_ReturnValue = CallFunc_Array_Get_Item.Camera.K2_GetComponentRotation()
  S0038 @838: CallFunc_GetController_ReturnValue.SetControlRotation(CallFunc_K2_GetComponentRotation_ReturnValue)
  S0039 @883: pop_execution_flow (jump to top of return stack)
  S0040 @884: push_return L0044 (@1003)
  S0041 @889: CallFunc_GetPlayerCameraManager_ReturnValue_1 = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0042 @915: CallFunc_GetPlayerCameraManager_ReturnValue_1.StartCameraFade(1.0, 0.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, false)
  S0043 @1002: pop_execution_flow (jump to top of return stack)
  S0044 @1003: KismetSystemLibrary.Delay(self, 1.0, LatentActionInfo{skip=@skip(1058->L0046), uuid=-1686275996, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0045 @1057: pop_execution_flow (jump to top of return stack)
  S0046 @1058: CallFunc_GetPlayerCameraManager_ReturnValue_2 = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0047 @1084: CallFunc_GetPlayerCameraManager_ReturnValue_2.StartCameraFade(0.0, 1.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, true)
  S0048 @1171: KismetSystemLibrary.Delay(self, 0.5, LatentActionInfo{skip=@skip(1226->L0050), uuid=-313628471, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0049 @1225: pop_execution_flow (jump to top of return stack)
  S0050 @1226: End Search Mode()
  S0051 @1240: pop_execution_flow (jump to top of return stack)
  S0052 @1241: CallFunc_GetAllActorsOfClass_OutActors = []
  S0053 @1252: GameplayStatics.GetAllActorsOfClass(self, BP_SRS_Fog_C, CallFunc_GetAllActorsOfClass_OutActors)
  S0054 @1281: CallFunc_Array_IsValidIndex_ReturnValue = Default__KismetArrayLibrary.Array_IsValidIndex(CallFunc_GetAllActorsOfClass_OutActors, 0)
  S0055 @1337: if (!CallFunc_Array_IsValidIndex_ReturnValue) pop_execution_flow
  S0056 @1347: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllActorsOfClass_OutActors, 0, CallFunc_Array_Get_Item_1)
  S0057 @1402: Fog = CallFunc_Array_Get_Item_1
  S0058 @1421: pop_execution_flow (jump to top of return stack)
  S0059 @1422: CallFunc_GetStreamingLevel_ReturnValue_5 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0060 @1456: CallFunc_GetStreamingLevel_ReturnValue_5.SetShouldBeLoaded(false)
  S0061 @1493: CallFunc_GetStreamingLevel_ReturnValue_5 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0062 @1527: CallFunc_GetStreamingLevel_ReturnValue_5.SetShouldBeVisible(false)
  S0063 @1560: pop_execution_flow (jump to top of return stack)
  S0064 @1561: CallFunc_GetWorldSubsystem_ReturnValue_1 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0065 @1591: if (!CallFunc_GetWorldSubsystem_ReturnValue_1.bIsEventScene) goto L0068 (@1642)
  S0066 @1627: Start Event Phase()
  S0067 @1641: pop_execution_flow (jump to top of return stack)
  S0068 @1642: Start Search Phase()
  S0069 @1656: pop_execution_flow (jump to top of return stack)
  S0070 @1657: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0071 @1687: CallFunc_EqualEqual_IntInt_ReturnValue = KismetMathLibrary.EqualEqual_IntInt(CallFunc_GetWorldSubsystem_ReturnValue.MaxSearchCount, 1)
  S0072 @1743: if (!CallFunc_EqualEqual_IntInt_ReturnValue) pop_execution_flow
  S0073 @1753: Talk Last Search Turn()
  S0074 @1767: pop_execution_flow (jump to top of return stack)
  S0075 @1768: if (!true) pop_execution_flow
  S0076 @1770: Temp_bool_IsClosed_Variable = true
  S0077 @1781: pop_execution_flow (jump to top of return stack)
  S0078 @1782: CallFunc_GetWorldSubsystem_ReturnValue_2 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0079 @1812: if (!CallFunc_GetWorldSubsystem_ReturnValue_2.bIsEventScene) goto L0093 (@2233)
  S0080 @1848: SetupCommon()
  S0081 @1862: CallFunc_GetWorldSubsystem_ReturnValue_3 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0082 @1892: bind self.On Serach Exhaused -> K2Node_CreateDelegate_OutputDelegate_4
  S0083 @1915: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_3.OnSearchExhausted, K2Node_CreateDelegate_OutputDelegate_4)
  S0084 @1956: CallFunc_GetStreamingLevel_ReturnValue_2 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0085 @1990: CallFunc_GetStreamingLevel_ReturnValue_2.SetShouldBeLoaded(true)
  S0086 @2027: CallFunc_GetStreamingLevel_ReturnValue_2 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0087 @2061: CallFunc_GetStreamingLevel_ReturnValue_2.SetShouldBeVisible(true)
  S0088 @2094: CallFunc_GetStreamingLevel_ReturnValue_4 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0089 @2128: CallFunc_GetStreamingLevel_ReturnValue_4.SetShouldBeLoaded(false)
  S0090 @2165: CallFunc_GetStreamingLevel_ReturnValue_4 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_MainGame')
  S0091 @2199: CallFunc_GetStreamingLevel_ReturnValue_4.SetShouldBeVisible(false)
  S0092 @2232: pop_execution_flow (jump to top of return stack)
  S0093 @2233: push_return L0112 (@2807)
  S0094 @2238: push_return L0115 (@2836)
  S0095 @2243: SetupCommon()
  S0096 @2257: CallFunc_GetWorldSubsystem_ReturnValue_5 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0097 @2287: Is Won = CallFunc_GetWorldSubsystem_ReturnValue_5.bIsWon
  S0098 @2328: Temp_class_Variable = GA_SearchMode_Player_StartFromLose_C
  S0099 @2347: Temp_class_Variable_1 = GA_SearchMode_Player_StartFromWin_C
  S0100 @2366: CallFunc_GetWorldSubsystem_ReturnValue_5 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0101 @2396: Temp_bool_Variable_1 = CallFunc_GetWorldSubsystem_ReturnValue_5.bIsWon
  S0102 @2437: CallFunc_K2_GiveAbilityAndActivateOnce_ReturnValue = BCS_SearchModeCharacter.AbilitySystem.K2_GiveAbilityAndActivateOnce(switch(Temp_bool_Variable_1) { case false: Temp_class_Variable [next=2516?]; case true: Temp_class_Variable_1 [next=2530?]; default: K2Node_Select_Default } end=2539?, 0, -1)
  S0103 @2550: CallFunc_LoadClassAsset_Blocking_ReturnValue_1 = KismetSystemLibrary.LoadClassAsset_Blocking(Search Mode UI Class)
  S0104 @2579: CallFunc_Conv_SoftClassReferenceToClass_ReturnValue_1 = KismetSystemLibrary.Conv_SoftClassReferenceToClass(Search Mode UI Class)
  S0105 @2608: K2Node_ClassDynamicCast_AsUser_Widget_1 = meta_cast<UserWidget>(CallFunc_Conv_SoftClassReferenceToClass_ReturnValue_1)
  S0106 @2644: K2Node_ClassDynamicCast_bSuccess_1 = CST_ObjectToBool(K2Node_ClassDynamicCast_AsUser_Widget_1)
  S0107 @2673: CallFunc_Create_ReturnValue_1 = Default__WidgetBlueprintLibrary.Create(self, K2Node_ClassDynamicCast_AsUser_Widget_1, null)
  S0108 @2726: Serach Mode UI = CallFunc_Create_ReturnValue_1
  S0109 @2745: CallFunc_AddToPlayerScreen_ReturnValue_1 = CallFunc_Create_ReturnValue_1.AddToPlayerScreen(0)
  S0110 @2792: SetupLight()
  S0111 @2806: pop_execution_flow (jump to top of return stack)
  S0112 @2807: if (!Is Won) pop_execution_flow
  S0113 @2817: Reset Talk Last()
  S0114 @2831: goto L0070 (@1657)
  S0115 @2836: CallFunc_GetWorldSubsystem_ReturnValue_4 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0116 @2866: bind self.On Serach Exhaused -> K2Node_CreateDelegate_OutputDelegate_3
  S0117 @2889: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_4.OnSearchExhausted, K2Node_CreateDelegate_OutputDelegate_3)
  S0118 @2930: CallFunc_GetWorldSubsystem_ReturnValue_4 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0119 @2960: bind self.OnChangeSearchableCount -> K2Node_CreateDelegate_OutputDelegate_2
  S0120 @2983: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_4.OnSearchCountChanged, K2Node_CreateDelegate_OutputDelegate_2)
  S0121 @3024: GameplayStatics.LoadStreamLevelBySoftObjectPtr(self, soft:"/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam.LV_Sandbox_SearchMode_Fam", true, false, LatentActionInfo{skip=@skip(1422->L0059), uuid=-1977760738, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0122 @3165: pop_execution_flow (jump to top of return stack)
  S0123 @3166: Temp_bool_Has_Been_Initd_Variable = true
  S0124 @3177: pop_execution_flow (jump to top of return stack)
  S0125 @3178: Temp_bool_Has_Been_Initd_Variable = true
  S0126 @3189: goto L0075 (@1768)
  S0127 @3194: if (!Temp_bool_Has_Been_Initd_Variable) goto L0125 (@3178)
  S0128 @3208: pop_execution_flow (jump to top of return stack)
  S0129 @3209: if (!Temp_bool_IsClosed_Variable) goto L0131 (@3224)
  S0130 @3223: pop_execution_flow (jump to top of return stack)
  S0131 @3224: Temp_bool_IsClosed_Variable = true
  S0132 @3235: pop_execution_flow (jump to top of return stack)
  S0133 @3236: Temp_bool_IsClosed_Variable = false
  S0134 @3247: goto L0123 (@3166)
  S0135 @3252: KismetMathLibrary.BreakVector2D(Temp_struct_Variable, CallFunc_BreakVector2D_X, CallFunc_BreakVector2D_Y)
  S0136 @3289: CallFunc_Multiply_DoubleDouble_A_ImplicitCast = CST_FloatToDouble(BCS_SearchModeCharacter.CameraRotationSpeedRate)
  S0137 @3318: CallFunc_Multiply_DoubleDouble_ReturnValue_1 = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_Multiply_DoubleDouble_A_ImplicitCast, CallFunc_BreakVector2D_X)
  S0138 @3364: CallFunc_AddControllerYawInput_Val_ImplicitCast = CST_DoubleToFloat(CallFunc_Multiply_DoubleDouble_ReturnValue_1)
  S0139 @3393: AddControllerYawInput(CallFunc_AddControllerYawInput_Val_ImplicitCast)
  S0140 @3416: KismetMathLibrary.BreakVector2D(Temp_struct_Variable, CallFunc_BreakVector2D_X, CallFunc_BreakVector2D_Y)
  S0141 @3453: CallFunc_Multiply_DoubleDouble_ReturnValue = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_BreakVector2D_Y, -1.0)
  S0142 @3499: CallFunc_Multiply_DoubleDouble_B_ImplicitCast = CST_FloatToDouble(BCS_SearchModeCharacter.CameraRotationSpeedRate)
  S0143 @3528: CallFunc_Multiply_DoubleDouble_ReturnValue_2 = KismetMathLibrary.Multiply_DoubleDouble(CallFunc_Multiply_DoubleDouble_ReturnValue, CallFunc_Multiply_DoubleDouble_B_ImplicitCast)
  S0144 @3574: CallFunc_AddControllerPitchInput_Val_ImplicitCast = CST_DoubleToFloat(CallFunc_Multiply_DoubleDouble_ReturnValue_2)
  S0145 @3603: AddControllerPitchInput(CallFunc_AddControllerPitchInput_Val_ImplicitCast)
  S0146 @3626: pop_execution_flow (jump to top of return stack)
  S0147 @3627: push_return L0129 (@3209)
  S0148 @3632: goto L0127 (@3194)
  S0149 @3637: CallFunc_PlaySE_ReturnValue = BCS_AudioLibrary.PlaySE(self, SC_MainGame_Serach_FootStep, 1.0)
  S0150 @3672: push_return L0157 (@3835)
  S0151 @3677: CallFunc_Not_PreBool_ReturnValue_1 = KismetMathLibrary.Not_PreBool(Temp_bool_Variable)
  S0152 @3706: Temp_bool_Variable = CallFunc_Not_PreBool_ReturnValue_1
  S0153 @3725: if (!Temp_bool_Variable) goto L0154 (@3739)
  S0154 @3739: CallFunc_Conv_BoolToInt_ReturnValue_1 = KismetMathLibrary.Conv_BoolToInt(Temp_bool_Variable)
  S0155 @3776: CallFunc_PlaySE_ReturnValue.SetIntParameter('IsRight', CallFunc_Conv_BoolToInt_ReturnValue_1)
  S0156 @3834: pop_execution_flow (jump to top of return stack)
  S0157 @3835: CallFunc_Not_PreBool_ReturnValue = KismetMathLibrary.Not_PreBool(Is Won)
  S0158 @3864: CallFunc_Conv_BoolToInt_ReturnValue = KismetMathLibrary.Conv_BoolToInt(CallFunc_Not_PreBool_ReturnValue)
  S0159 @3901: CallFunc_PlaySE_ReturnValue.SetIntParameter('Type', CallFunc_Conv_BoolToInt_ReturnValue)
  S0160 @3959: pop_execution_flow (jump to top of return stack)
  S0161 @3960: push_return L0172 (@4126)
  S0162 @3965: push_return L0164 (@3975)
  S0163 @3970: goto L0003 (@20)
  S0164 @3975: if (!Temp_bool_Whether_the_gate_is_currently_open_or_close_Variable) pop_execution_flow
  S0165 @3985: push_return L0170 (@4071)
  S0166 @3990: CallFunc_GetVelocity_ReturnValue = GetVelocity()
  S0167 @4022: CallFunc_Vector_IsNearlyZero_ReturnValue = KismetMathLibrary.Vector_IsNearlyZero(CallFunc_GetVelocity_ReturnValue, 0.0001)
  S0168 @4056: if (!CallFunc_Vector_IsNearlyZero_ReturnValue) goto L0149 (@3637)
  S0169 @4070: pop_execution_flow (jump to top of return stack)
  S0170 @4071: KismetSystemLibrary.Delay(self, 0.5, LatentActionInfo{skip=@skip(15->L0002), uuid=2069086370, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0171 @4125: pop_execution_flow (jump to top of return stack)
  S0172 @4126: push_return L0174 (@4136)
  S0173 @4131: goto L0003 (@20)
  S0174 @4136: Temp_bool_Whether_the_gate_is_currently_open_or_close_Variable = false
  S0175 @4147: pop_execution_flow (jump to top of return stack)
  S0176 @4148: Serach Mode UI.RemoveFromParent()
  S0177 @4184: pop_execution_flow (jump to top of return stack)
  S0178 @4185: CallFunc_IsValid_ReturnValue = KismetSystemLibrary.IsValid(Serach Mode UI)
  S0179 @4214: if (!CallFunc_IsValid_ReturnValue) pop_execution_flow
  S0180 @4224: goto L0176 (@4148)
  S0181 @4229: CallFunc_GetTransform_ReturnValue = Actor.GetTransform()
  S0182 @4257: Save Spawn Transform = CallFunc_GetTransform_ReturnValue
  S0183 @4284: bind self.On Start Search -> K2Node_CreateDelegate_OutputDelegate
  S0184 @4307: CallFunc_GetWorldSubsystem_ReturnValue_7 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0185 @4337: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_7.OnStartGamePhase, K2Node_CreateDelegate_OutputDelegate)
  S0186 @4378: bind self.End Search Mode -> K2Node_CreateDelegate_OutputDelegate_1
  S0187 @4401: CallFunc_GetWorldSubsystem_ReturnValue_6 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0188 @4431: add_delegate(CallFunc_GetWorldSubsystem_ReturnValue_6.OnEndGamePhase, K2Node_CreateDelegate_OutputDelegate_1)
  S0189 @4472: KismetSystemLibrary.Delay(self, 1.0, LatentActionInfo{skip=@skip(1241->L0052), uuid=-1360742559, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0190 @4526: pop_execution_flow (jump to top of return stack)
  S0191 @4527: goto L0064 (@1561)
  S0192 @4532: push_return L0202 (@4782)
  S0193 @4537: push_return L0204 (@4923)
  S0194 @4542: push_return L0213 (@5200)
  S0195 @4547: SpotLight.SetVisibility(false, false)
  S0196 @4581: SetActorTickEnabled(false)
  S0197 @4596: Temp_struct_Variable_1 = ModifyContextOptions{bitfield(None, None), bitfield(None, None), bitfield(None, None)}
  S0198 @4658: CallFunc_GetPlayerController_ReturnValue = GameplayStatics.GetPlayerController(self, 0)
  S0199 @4684: CallFunc_GetLocalPlayerSubSystemFromPlayerController_ReturnValue = SubsystemBlueprintLibrary.GetLocalPlayerSubSystemFromPlayerController(CallFunc_GetPlayerController_ReturnValue, EnhancedInputLocalPlayerSubsystem)
  S0200 @4722: CallFunc_GetLocalPlayerSubSystemFromPlayerController_ReturnValue.RemoveMappingContext(IMC_Search, Temp_struct_Variable_1)
  S0201 @4777: goto L0178 (@4185)
  S0202 @4782: GameplayStatics.UnloadStreamLevelBySoftObjectPtr(self, soft:"/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam.LV_Sandbox_SearchMode_Fam", LatentActionInfo{skip=-1, uuid=-1315114674, event='ExecuteUbergraph_BP_Player_Search', target=self}, false)
  S0203 @4922: pop_execution_flow (jump to top of return stack)
  S0204 @4923: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Lose')
  S0205 @4957: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeLoaded(false)
  S0206 @4994: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Lose')
  S0207 @5028: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeVisible(false)
  S0208 @5061: CallFunc_GetStreamingLevel_ReturnValue_1 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0209 @5095: CallFunc_GetStreamingLevel_ReturnValue_1.SetShouldBeLoaded(false)
  S0210 @5132: CallFunc_GetStreamingLevel_ReturnValue_1 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0211 @5166: CallFunc_GetStreamingLevel_ReturnValue_1.SetShouldBeVisible(false)
  S0212 @5199: pop_execution_flow (jump to top of return stack)
  S0213 @5200: BCS_SearchModeCharacter.AbilitySystem.ClearAllAbilities()
  S0214 @5232: pop_execution_flow (jump to top of return stack)
  S0215 @5233: CallFunc_Conv_InputActionValueToAxis2D_ReturnValue = EnhancedInputLibrary.Conv_InputActionValueToAxis2D(K2Node_EnhancedInputActionEvent_ActionValue_1)
  S0216 @5270: Temp_struct_Variable = CallFunc_Conv_InputActionValueToAxis2D_ReturnValue
  S0217 @5297: Temp_real_Variable = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_ElapsedTime_1)
  S0218 @5326: Temp_real_Variable = Temp_real_Variable
  S0219 @5353: Temp_real_Variable_1 = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_TriggeredTime_1)
  S0220 @5382: Temp_real_Variable_1 = Temp_real_Variable_1
  S0221 @5409: Temp_object_Variable = K2Node_EnhancedInputActionEvent_SourceAction_1
  S0222 @5428: goto L0135 (@3252)
  S0223 @5433: if (!Is Won) pop_execution_flow
  S0224 @5443: CallFunc_GetPlayerCameraManager_ReturnValue = GameplayStatics.GetPlayerCameraManager(self, 0)
  S0225 @5469: CallFunc_GetPlayerCameraManager_ReturnValue.StartCameraFade(0.0, 1.0, 0.5, LinearColor{0.0, 0.0, 0.0, 0.0}, false, true)
  S0226 @5556: push_return L0229 (@5616)
  S0227 @5561: KismetSystemLibrary.Delay(self, 0.5, LatentActionInfo{skip=@skip(376->L0028), uuid=-1056144768, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0228 @5615: pop_execution_flow (jump to top of return stack)
  S0229 @5616: KismetSystemLibrary.Delay(self, 1.0, LatentActionInfo{skip=@skip(884->L0040), uuid=2025799872, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0230 @5670: pop_execution_flow (jump to top of return stack)
  S0231 @5671: CallFunc_EqualEqual_IntInt_ReturnValue_1 = KismetMathLibrary.EqualEqual_IntInt(K2Node_CustomEvent_NewValue, 1)
  S0232 @5705: if (!CallFunc_EqualEqual_IntInt_ReturnValue_1) pop_execution_flow
  S0233 @5715: Talk Last Search Turn()
  S0234 @5729: pop_execution_flow (jump to top of return stack)
  S0235 @5730: goto L0147 (@3627)
  S0236 @5735: CallFunc_GetWorldSubsystem_ReturnValue_8 = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_GlobalAbilitySystem)
  S0237 @5765: CallFunc_GetWorldSubsystem_ReturnValue_8.SendGameplayEventToAll(GameplayTag{'Bacchus.Input.Interact'}, GameplayEventData{GameplayTag{'None'}, null, null, null, null, GameplayEffectContextHandle{}, GameplayTagContainer{[]}, GameplayTagContainer{[]}, 0.0, GameplayAbilityTargetDataHandle{}})
  S0238 @5958: pop_execution_flow (jump to top of return stack)
  S0239 @5959: goto L0133 (@3236)
  S0240 @5964: goto L0078 (@1782)
  S0241 @5969: push_return L0020 (@133)
  S0242 @5974: SetupLight()
  S0243 @5988: SetupCommon()
  S0244 @6002: CallFunc_GetStreamingLevel_ReturnValue_3 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0245 @6036: CallFunc_GetStreamingLevel_ReturnValue_3.SetShouldBeLoaded(true)
  S0246 @6073: CallFunc_GetStreamingLevel_ReturnValue_3 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Fog_Seach_Win')
  S0247 @6107: CallFunc_GetStreamingLevel_ReturnValue_3.SetShouldBeVisible(true)
  S0248 @6140: GameplayStatics.LoadStreamLevelBySoftObjectPtr(self, soft:"/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam.LV_Sandbox_SearchMode_Fam", true, false, LatentActionInfo{skip=-1, uuid=-287173272, event='ExecuteUbergraph_BP_Player_Search', target=self})
  S0249 @6281: pop_execution_flow (jump to top of return stack)
  S0250 @6282: CallFunc_GetActorForwardVector_ReturnValue = Actor.GetActorForwardVector()
  S0251 @6310: KismetMathLibrary.BreakVector2D(Temp_struct_Variable_2, CallFunc_BreakVector2D_X_1, CallFunc_BreakVector2D_Y_1)
  S0252 @6347: CallFunc_AddMovementInput_ScaleValue_ImplicitCast_1 = CST_DoubleToFloat(CallFunc_BreakVector2D_Y_1)
  S0253 @6376: AddMovementInput(CallFunc_GetActorForwardVector_ReturnValue, CallFunc_AddMovementInput_ScaleValue_ImplicitCast_1, false)
  S0254 @6409: goto L0161 (@3960)
  S0255 @6414: CallFunc_GetActorRightVector_ReturnValue = Actor.GetActorRightVector()
  S0256 @6442: KismetMathLibrary.BreakVector2D(Temp_struct_Variable_2, CallFunc_BreakVector2D_X_1, CallFunc_BreakVector2D_Y_1)
  S0257 @6479: CallFunc_AddMovementInput_ScaleValue_ImplicitCast = CST_DoubleToFloat(CallFunc_BreakVector2D_X_1)
  S0258 @6508: AddMovementInput(CallFunc_GetActorRightVector_ReturnValue, CallFunc_AddMovementInput_ScaleValue_ImplicitCast, false)
  S0259 @6541: goto L0250 (@6282)
  S0260 @6546: CallFunc_Conv_InputActionValueToAxis2D_ReturnValue_1 = EnhancedInputLibrary.Conv_InputActionValueToAxis2D(K2Node_EnhancedInputActionEvent_ActionValue_2)
  S0261 @6583: Temp_struct_Variable_2 = CallFunc_Conv_InputActionValueToAxis2D_ReturnValue_1
  S0262 @6610: Temp_real_Variable_4 = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_ElapsedTime_2)
  S0263 @6639: Temp_real_Variable_4 = Temp_real_Variable_4
  S0264 @6666: Temp_real_Variable_5 = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_TriggeredTime_2)
  S0265 @6695: Temp_real_Variable_5 = Temp_real_Variable_5
  S0266 @6722: Temp_object_Variable_2 = K2Node_EnhancedInputActionEvent_SourceAction_2
  S0267 @6741: goto L0255 (@6414)
  S0268 @6746: CallFunc_Conv_InputActionValueToBool_ReturnValue = EnhancedInputLibrary.Conv_InputActionValueToBool(K2Node_EnhancedInputActionEvent_ActionValue)
  S0269 @6775: Temp_bool_Variable_2 = CallFunc_Conv_InputActionValueToBool_ReturnValue
  S0270 @6794: Temp_real_Variable_2 = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_ElapsedTime)
  S0271 @6823: Temp_real_Variable_2 = Temp_real_Variable_2
  S0272 @6850: Temp_real_Variable_3 = CST_FloatToDouble(K2Node_EnhancedInputActionEvent_TriggeredTime)
  S0273 @6879: Temp_real_Variable_3 = Temp_real_Variable_3
  S0274 @6906: Temp_object_Variable_1 = K2Node_EnhancedInputActionEvent_SourceAction
  S0275 @6925: goto L0236 (@5735)
  S0276 @6930: return
  S0277 @6932: end_of_script
```

### Function `InpActEvt_IA_Interact_K2Node_EnhancedInputActionEvent_0` (statements: 7, class=Function, flags=FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_EnhancedInputActionEvent_ActionValue = ActionValue
  S0001 @18: self.K2Node_EnhancedInputActionEvent_ElapsedTime = ElapsedTime
  S0002 @36: self.K2Node_EnhancedInputActionEvent_TriggeredTime = TriggeredTime
  S0003 @54: self.K2Node_EnhancedInputActionEvent_SourceAction = SourceAction
  S0004 @72: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(6746 -> L0268)
  S0005 @87: return
  S0006 @89: end_of_script
```

### Function `InpActEvt_IA_Look_K2Node_EnhancedInputActionEvent_1` (statements: 7, class=Function, flags=FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_EnhancedInputActionEvent_ActionValue_1 = ActionValue
  S0001 @18: self.K2Node_EnhancedInputActionEvent_ElapsedTime_1 = ElapsedTime
  S0002 @36: self.K2Node_EnhancedInputActionEvent_TriggeredTime_1 = TriggeredTime
  S0003 @54: self.K2Node_EnhancedInputActionEvent_SourceAction_1 = SourceAction
  S0004 @72: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5233 -> L0215)
  S0005 @87: return
  S0006 @89: end_of_script
```

### Function `InpActEvt_IA_Move_K2Node_EnhancedInputActionEvent_2` (statements: 7, class=Function, flags=FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_EnhancedInputActionEvent_ActionValue_2 = ActionValue
  S0001 @18: self.K2Node_EnhancedInputActionEvent_ElapsedTime_2 = ElapsedTime
  S0002 @36: self.K2Node_EnhancedInputActionEvent_TriggeredTime_2 = TriggeredTime
  S0003 @54: self.K2Node_EnhancedInputActionEvent_SourceAction_2 = SourceAction
  S0004 @72: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(6546 -> L0260)
  S0005 @87: return
  S0006 @89: end_of_script
```

### Function `On Serach Exhaused` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5433 -> L0223)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `On Start Search` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(4527 -> L0191)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `OnChangeSearchableCount` (statements: 5, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_CustomEvent_OldValue = OldValue
  S0001 @18: self.K2Node_CustomEvent_NewValue = NewValue
  S0002 @36: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5671 -> L0231)
  S0003 @51: return
  S0004 @53: end_of_script
```

### Function `ReceiveBeginPlay` (statements: 3, class=Function, flags=FUNC_Event, FUNC_Protected, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(4229 -> L0181)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `Reset Talk Last` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5959 -> L0239)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `SetupCommon` (statements: 14, class=Function, flags=FUNC_Public, FUNC_HasDefaults, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: push_return L0012 (@360)
  S0001 @5: push_return L0010 (@325)
  S0002 @10: CallFunc_GetPlayerController_ReturnValue_1 = GameplayStatics.GetPlayerController(self, 0)
  S0003 @36: CallFunc_GetPlayerController_ReturnValue_1.Possess(self)
  S0004 @69: CallFunc_GetPlayerController_ReturnValue = GameplayStatics.GetPlayerController(self, 0)
  S0005 @95: Temp_struct_Variable = ModifyContextOptions{bitfield(None, None), bitfield(None, None), bitfield(None, None)}
  S0006 @157: CallFunc_GetLocalPlayerSubSystemFromPlayerController_ReturnValue = SubsystemBlueprintLibrary.GetLocalPlayerSubSystemFromPlayerController(CallFunc_GetPlayerController_ReturnValue, EnhancedInputLocalPlayerSubsystem)
  S0007 @195: CallFunc_GetLocalPlayerSubSystemFromPlayerController_ReturnValue.AddMappingContext(IMC_Search, 1, Temp_struct_Variable)
  S0008 @255: CallFunc_K2_GiveAbilityAndActivateOnce_ReturnValue = BCS_SearchModeCharacter.AbilitySystem.K2_GiveAbilityAndActivateOnce(GA_SearchMode_Player_SearchInteractObject_C, 0, -1)
  S0009 @324: pop_execution_flow (jump to top of return stack)
  S0010 @325: SpotLight.SetVisibility(true, false)
  S0011 @359: pop_execution_flow (jump to top of return stack)
  S0012 @360: return
  S0013 @362: end_of_script
```

### Function `SetupLight` (statements: 13, class=Function, flags=FUNC_Public, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: CallFunc_GetStreamingLevel_ReturnValue_1 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Light_MainGame_Backup')
  S0001 @34: CallFunc_GetStreamingLevel_ReturnValue_1.SetShouldBeLoaded(false)
  S0002 @71: CallFunc_GetStreamingLevel_ReturnValue_1 = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Light_MainGame_Backup')
  S0003 @105: CallFunc_GetStreamingLevel_ReturnValue_1.SetShouldBeVisible(false)
  S0004 @138: CallFunc_GetWorldSubsystem_ReturnValue = SubsystemBlueprintLibrary.GetWorldSubsystem(self, BCS_SearchModeSubsystem)
  S0005 @168: if (!CallFunc_GetWorldSubsystem_ReturnValue.bIsEventScene) goto L0007 (@209)
  S0006 @204: goto L0011 (@347)
  S0007 @209: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Light_Search_Backup')
  S0008 @243: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeLoaded(true)
  S0009 @280: CallFunc_GetStreamingLevel_ReturnValue = GameplayStatics.GetStreamingLevel(self, 'LV_Sandbox_MainGame_Light_Search_Backup')
  S0010 @314: CallFunc_GetStreamingLevel_ReturnValue.SetShouldBeVisible(true)
  S0011 @347: return
  S0012 @349: end_of_script
```

### Function `Start Event Phase` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5969 -> L0241)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `Start Search Phase` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5964 -> L0240)
  S0001 @15: return
  S0002 @17: end_of_script
```

### Function `Talk Last Search Turn` (statements: 3, class=Function, flags=FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: BP_Player_Search_C.ExecuteUbergraph_BP_Player_Search(5730 -> L0235)
  S0001 @15: return
  S0002 @17: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Search/Rabbit/BP_InteractObject_Rabbit.uasset`

Exports: 0:BP_InteractObject_Rabbit_C[BlueprintGeneratedClass], 1:InteractBox[BoxComponent], 2:Default__BP_InteractObject_Rabbit_C[BP_InteractObject_Rabbit_C], 3:HideCoinPanel[Function], 4:ShowCoinPanel[Function], 5:SmokeFlipbook[PaperFlipbookComponent], 6:MemoSprite[PaperSpriteComponent], 7:RabbitSprite[PaperSpriteComponent], 8:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 9:SCS_Node_0[SCS_Node], 10:SimpleConstructionScript_0[SimpleConstructionScript]

### Function `HideCoinPanel` (statements: 18, class=Function, flags=FUNC_Public, FUNC_HasDefaults, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: push_return L0016 (@445)
  S0001 @5: CallFunc_GetAllWidgetsOfClass_FoundWidgets = []
  S0002 @16: Default__WidgetBlueprintLibrary.GetAllWidgetsOfClass(self, CallFunc_GetAllWidgetsOfClass_FoundWidgets, WB_SearchMode_C, true)
  S0003 @68: Temp_int_Loop_Counter_Variable = 0
  S0004 @91: Temp_int_Array_Index_Variable = 0
  S0005 @114: CallFunc_Array_Length_ReturnValue = Default__KismetArrayLibrary.Array_Length(CallFunc_GetAllWidgetsOfClass_FoundWidgets)
  S0006 @173: CallFunc_Less_IntInt_ReturnValue = KismetMathLibrary.Less_IntInt(Temp_int_Loop_Counter_Variable, CallFunc_Array_Length_ReturnValue)
  S0007 @211: if (!CallFunc_Less_IntInt_ReturnValue) pop_execution_flow
  S0008 @221: Temp_int_Array_Index_Variable = Temp_int_Loop_Counter_Variable
  S0009 @248: push_return L0013 (@371)
  S0010 @253: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets, Temp_int_Array_Index_Variable, CallFunc_Array_Get_Item)
  S0011 @312: CallFunc_Array_Get_Item.WB_Coin.End()
  S0012 @370: pop_execution_flow (jump to top of return stack)
  S0013 @371: CallFunc_Add_IntInt_ReturnValue = KismetMathLibrary.Add_IntInt(Temp_int_Loop_Counter_Variable, 1)
  S0014 @413: Temp_int_Loop_Counter_Variable = CallFunc_Add_IntInt_ReturnValue
  S0015 @440: goto L0005 (@114)
  S0016 @445: return
  S0017 @447: end_of_script
```

### Function `ShowCoinPanel` (statements: 18, class=Function, flags=FUNC_Public, FUNC_HasDefaults, FUNC_BlueprintCallable, FUNC_BlueprintEvent)
```text
  S0000 @0: push_return L0016 (@445)
  S0001 @5: CallFunc_GetAllWidgetsOfClass_FoundWidgets = []
  S0002 @16: Default__WidgetBlueprintLibrary.GetAllWidgetsOfClass(self, CallFunc_GetAllWidgetsOfClass_FoundWidgets, WB_SearchMode_C, true)
  S0003 @68: Temp_int_Loop_Counter_Variable = 0
  S0004 @91: Temp_int_Array_Index_Variable = 0
  S0005 @114: CallFunc_Array_Length_ReturnValue = Default__KismetArrayLibrary.Array_Length(CallFunc_GetAllWidgetsOfClass_FoundWidgets)
  S0006 @173: CallFunc_Less_IntInt_ReturnValue = KismetMathLibrary.Less_IntInt(Temp_int_Loop_Counter_Variable, CallFunc_Array_Length_ReturnValue)
  S0007 @211: if (!CallFunc_Less_IntInt_ReturnValue) pop_execution_flow
  S0008 @221: Temp_int_Array_Index_Variable = Temp_int_Loop_Counter_Variable
  S0009 @248: push_return L0013 (@371)
  S0010 @253: Default__KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets, Temp_int_Array_Index_Variable, CallFunc_Array_Get_Item)
  S0011 @312: CallFunc_Array_Get_Item.WB_Coin.Start()
  S0012 @370: pop_execution_flow (jump to top of return stack)
  S0013 @371: CallFunc_Add_IntInt_ReturnValue = KismetMathLibrary.Add_IntInt(Temp_int_Loop_Counter_Variable, 1)
  S0014 @413: Temp_int_Loop_Counter_Variable = CallFunc_Add_IntInt_ReturnValue
  S0015 @440: goto L0005 (@114)
  S0016 @445: return
  S0017 @447: end_of_script
```

## Package `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Volume/BP_SendEventVolume.uasset`

Exports: 0:BP_SendEventVolume_C[BlueprintGeneratedClass], 1:Box_GEN_VARIABLE[BoxComponent], 2:Default__BP_SendEventVolume_C[BP_SendEventVolume_C], 3:ComponentDelegateBinding_0[ComponentDelegateBinding], 4:BndEvt__BP_SendEventVolume_Box_K2Node_ComponentBoundEvent_0_ComponentBeginOverlapSignature__DelegateSignature[Function], 5:ExecuteUbergraph_BP_SendEventVolume[Function], 6:DefaultSceneRoot_GEN_VARIABLE[SceneComponent], 7:SCS_Node_0[SCS_Node], 8:SCS_Node_1[SCS_Node], 9:SimpleConstructionScript_0[SimpleConstructionScript]

### Function `BndEvt__BP_SendEventVolume_Box_K2Node_ComponentBoundEvent_0_ComponentBeginOverlapSignature__DelegateSignature` (statements: 9, class=Function, flags=FUNC_HasOutParms, FUNC_BlueprintEvent)
```text
  S0000 @0: self.K2Node_ComponentBoundEvent_OverlappedComponent = OverlappedComponent
  S0001 @18: self.K2Node_ComponentBoundEvent_OtherActor = OtherActor
  S0002 @36: self.K2Node_ComponentBoundEvent_OtherComp = OtherComp
  S0003 @54: self.K2Node_ComponentBoundEvent_OtherBodyIndex = OtherBodyIndex
  S0004 @72: self.K2Node_ComponentBoundEvent_bFromSweep = bFromSweep
  S0005 @90: self.K2Node_ComponentBoundEvent_SweepResult = &SweepResult
  S0006 @108: BP_SendEventVolume_C.ExecuteUbergraph_BP_SendEventVolume(68 -> L0007)
  S0007 @123: return
  S0008 @125: end_of_script
```

### Function `ExecuteUbergraph_BP_SendEventVolume` (statements: 18, class=Function, flags=FUNC_Final, FUNC_UbergraphFunction, FUNC_HasDefaults)
Event entry points: BndEvt__BP_SendEventVolume_Box_K2Node_ComponentBoundEvent_0_ComponentBeginOverlapSignature__DelegateSignature -> L0007 (@68)
```text
  S0000 @0: push_return L0016 (@135)
  S0001 @5: goto *EntryPoint
  S0002 @15: BCS_ChobiLibrary.SendChobiEvent(self, GameplayTag{'Bacchus.Event.Script.Event010.00'})
  S0003 @53: pop_execution_flow (jump to top of return stack)
  S0004 @54: if (!false) pop_execution_flow
  S0005 @56: Temp_bool_IsClosed_Variable = true
  S0006 @67: pop_execution_flow (jump to top of return stack)
  S0007 @68: push_return L0010 (@88)
  S0008 @73: if (!Temp_bool_Has_Been_Initd_Variable) goto L0014 (@119)
  S0009 @87: pop_execution_flow (jump to top of return stack)
  S0010 @88: if (!Temp_bool_IsClosed_Variable) goto L0012 (@103)
  S0011 @102: pop_execution_flow (jump to top of return stack)
  S0012 @103: Temp_bool_IsClosed_Variable = true
  S0013 @114: goto L0002 (@15)
  S0014 @119: Temp_bool_Has_Been_Initd_Variable = true
  S0015 @130: goto L0004 (@54)
  S0016 @135: return
  S0017 @137: end_of_script
```

