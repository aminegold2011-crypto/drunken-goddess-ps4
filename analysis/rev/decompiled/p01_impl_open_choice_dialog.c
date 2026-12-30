// Decompiled by Ghidra headless (p01 pipeline): impl_open_choice_dialog / p01_impl_open_choice_dialog
// Requested address: 0x144e3ae00
// Function entry: 0x144e3ae00
// Ghidra function: FUN_144e3ae00  namespace: Global
// Body addresses: 657
// ---------------------------------------------------------------

void FUN_144e3ae00(longlong *param_1,longlong *param_2,longlong *param_3,longlong param_4,
                  undefined4 param_5)

{
  longlong *plVar1;
  char cVar2;
  longlong lVar3;
  undefined8 uVar4;
  longlong lVar5;
  undefined8 *puVar6;
  longlong lVar7;
  longlong local_38;
  longlong local_30;
  longlong local_28;
  int local_20;
  int local_1c;
  
  lVar3 = FUN_144e378d0(param_2);
  if (lVar3 == 0) {
    return;
  }
  if ((int)param_3[1] == 0) {
    return;
  }
  cVar2 = FUN_141505fd0(param_1 + 0xa7);
  if (cVar2 != '\0') {
    uVar4 = FUN_141504aa0(param_1 + 0xa7);
    cVar2 = FUN_143d8b430(uVar4);
    if (cVar2 != '\0') {
      return;
    }
  }
  lVar3 = *param_2;
  local_38 = 0;
  local_30 = lVar3;
  if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
    thunk_FUN_14141a2b0(lVar3);
  }
  lVar5 = (**(code **)(*param_1 + 0x2c8))(param_1);
  FUN_1425796e0(&local_30);
  if (lVar5 == 0) {
    return;
  }
  local_30 = lVar3;
  if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
    thunk_FUN_14141a2b0(lVar3);
  }
  lVar3 = FUN_143dc77f0(lVar5,&local_30,local_38);
  if (lVar3 != 0) {
    lVar5 = FUN_144cedb90(0);
    if ((*(int *)(lVar5 + 0x38) <= *(int *)(*(longlong *)(lVar3 + 0x10) + 0x38)) &&
       (*(longlong *)
         (*(longlong *)(*(longlong *)(lVar3 + 0x10) + 0x30) + (longlong)*(int *)(lVar5 + 0x38) * 8)
        == lVar5 + 0x30)) goto LAB_144e3af18;
  }
  lVar3 = 0;
LAB_144e3af18:
  if (lVar3 != 0) {
    FUN_144e4f520(lVar3,param_3);
    *(undefined1 *)(lVar3 + 0x588) = 1;
    puVar6 = (undefined8 *)FUN_141304350(&local_38,"HandleChoiceDialogResult");
    FUN_144c9b3c0(lVar3 + 0x568,param_1,*puVar6);
    puVar6 = (undefined8 *)FUN_141304350(&local_38,"HandleChoiceDialogResult");
    FUN_144c9b3c0(lVar3 + 0x578,param_1,*puVar6);
    local_38 = lVar3;
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(lVar3);
    }
    FUN_141502df0(param_1 + 0xa7,&local_38);
    param_1[0xa8] = param_4;
    FUN_144cb7410(param_1,lVar3,0,0,param_5);
    plVar1 = (longlong *)param_1[0x9c];
    if (plVar1 != (longlong *)0x0) {
      (**(code **)(*plVar1 + 0x2b0))(plVar1,0);
    }
    lVar3 = *param_3;
    lVar5 = (longlong)(int)param_3[1] * 0x10 + lVar3;
    local_28 = 0;
    local_20 = 0;
    local_1c = 0;
    for (; lVar3 != lVar5; lVar3 = lVar3 + 0x10) {
      uVar4 = FUN_1411ffd00(lVar3);
      if (local_20 == local_1c) {
        local_20 = FUN_14113f360(0x810,&local_28,&local_1c);
      }
      lVar7 = (longlong)local_20;
      local_20 = local_20 + 1;
      FUN_14115e910(lVar7 * 0x10 + local_28,uVar4);
    }
    FUN_141159940(local_28,local_20);
    if (local_28 != 0) {
      FUN_1411c4430();
    }
  }
  return;
}

