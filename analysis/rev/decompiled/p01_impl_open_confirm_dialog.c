// Decompiled by Ghidra headless (p01 pipeline): impl_open_confirm_dialog / p01_impl_open_confirm_dialog
// Requested address: 0x144e3b0a0
// Function entry: 0x144e3b0a0
// Ghidra function: FUN_144e3b0a0  namespace: Global
// Body addresses: 450
// ---------------------------------------------------------------

void FUN_144e3b0a0(longlong *param_1,longlong *param_2,undefined8 param_3,longlong param_4,
                  undefined4 param_5)

{
  char cVar1;
  longlong lVar2;
  undefined8 uVar3;
  longlong lVar4;
  code *pcVar5;
  code *local_48;
  undefined4 uStack_40;
  undefined4 uStack_3c;
  longlong local_38 [2];
  undefined4 local_28;
  undefined4 uStack_24;
  undefined4 uStack_20;
  undefined4 uStack_1c;
  
  lVar2 = FUN_144d93580(param_2);
  if (lVar2 == 0) {
    return;
  }
  cVar1 = FUN_141505fd0(param_1 + 0xa5);
  if (cVar1 != '\0') {
    uVar3 = FUN_141504aa0(param_1 + 0xa5);
    cVar1 = FUN_143d8b430(uVar3);
    if (cVar1 != '\0') {
      return;
    }
  }
  lVar2 = *param_2;
  local_48 = (code *)0x0;
  local_38[0] = lVar2;
  if ((DAT_1489189c0 != '\0') && (lVar2 != 0)) {
    thunk_FUN_14141a2b0(lVar2);
  }
  lVar4 = (**(code **)(*param_1 + 0x2c8))(param_1);
  FUN_1425796e0(local_38);
  if (lVar4 == 0) {
    return;
  }
  local_38[0] = lVar2;
  if ((DAT_1489189c0 != '\0') && (lVar2 != 0)) {
    thunk_FUN_14141a2b0(lVar2);
  }
  pcVar5 = (code *)FUN_143dc77f0(lVar4,local_38,local_48);
  if (pcVar5 != (code *)0x0) {
    lVar2 = FUN_144d0ce60(0);
    if ((*(int *)(lVar2 + 0x38) <= *(int *)(*(longlong *)(pcVar5 + 0x10) + 0x38)) &&
       (*(longlong *)
         (*(longlong *)(*(longlong *)(pcVar5 + 0x10) + 0x30) + (longlong)*(int *)(lVar2 + 0x38) * 8)
        == lVar2 + 0x30)) goto LAB_144e3b1ab;
  }
  pcVar5 = (code *)0x0;
LAB_144e3b1ab:
  if (pcVar5 != (code *)0x0) {
    FUN_144e7b100(pcVar5,param_3);
    uStack_40 = 0;
    local_48 = FUN_144e39e90;
    local_28 = 0x44e39e90;
    uStack_24 = 1;
    uStack_20 = 0;
    uStack_1c = uStack_3c;
    FUN_144d92ca0(pcVar5 + 0x560,&local_48,param_1,&local_28);
    local_48 = pcVar5;
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(pcVar5);
    }
    FUN_141502df0(param_1 + 0xa5,&local_48);
    param_1[0xa6] = param_4;
    FUN_144cb7410(param_1,pcVar5,0,0,param_5);
  }
  return;
}

