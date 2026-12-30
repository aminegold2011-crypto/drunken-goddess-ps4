// Decompiled by Ghidra headless (p01 pipeline): impl_apply_fam_skill_body / p01_impl_apply_fam_skill_body
// Requested address: 0x144deb9f0
// Function entry: 0x144deb9f0
// Ghidra function: FUN_144deb9f0  namespace: Global
// Body addresses: 401
// ---------------------------------------------------------------

void FUN_144deb9f0(longlong param_1,longlong param_2,longlong param_3)

{
  longlong *plVar1;
  int iVar2;
  longlong lVar3;
  undefined1 local_res8 [8];
  
  *(undefined1 *)(param_1 + 0x6b0) = 0;
  *(undefined8 *)(param_1 + 0x698) = 0;
  *(undefined8 *)(param_1 + 0x6a0) = 0;
  *(undefined1 *)(param_1 + 0x6a8) = 0;
  *(undefined4 *)(param_1 + 0x6ac) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x6b4) = 0xffffffff;
  if (param_2 == 0) {
    return;
  }
  lVar3 = 0;
  if (param_3 != param_2) {
    lVar3 = param_3;
  }
  FUN_144dedb30();
  if (DAT_1489189c0 != '\0') {
    thunk_FUN_14141a2b0(param_2);
  }
  *(longlong *)(param_1 + 0x2b0) = param_2;
  plVar1 = (longlong *)(param_1 + 0x2b8);
  if (DAT_1489189c0 != '\0') {
    thunk_FUN_14141a2b0(param_2);
  }
  iVar2 = *(int *)(param_1 + 0x2c0);
  if (iVar2 == *(int *)(param_1 + 0x2c4)) {
    iVar2 = FUN_14113f360(0x808,plVar1,param_1 + 0x2c4);
  }
  *(int *)(param_1 + 0x2c0) = iVar2 + 1;
  *(longlong *)(*plVar1 + (longlong)iVar2 * 8) = param_2;
  if (DAT_1489189c0 != '\0') {
    thunk_FUN_14141a2b0(param_2);
  }
  if (lVar3 != 0) {
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(lVar3);
    }
    iVar2 = *(int *)(param_1 + 0x2c0);
    if (iVar2 == *(int *)(param_1 + 0x2c4)) {
      iVar2 = FUN_14113f360(0x808,plVar1,param_1 + 0x2c4);
    }
    *(int *)(param_1 + 0x2c0) = iVar2 + 1;
    *(longlong *)(*plVar1 + (longlong)iVar2 * 8) = lVar3;
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(lVar3);
      goto LAB_144debb2e;
    }
  }
  if (lVar3 == 0) {
    FUN_144dcef70(param_2,*(undefined8 *)(param_1 + 0xb8),1);
    return;
  }
LAB_144debb2e:
  FUN_144dd0a40(local_res8);
  FUN_144dcef70(param_2,*(undefined8 *)(param_1 + 0xb8),1);
  FUN_144dcef70(lVar3,*(undefined8 *)(param_1 + 0xb8),1);
  FUN_144dd0a60(local_res8);
  return;
}

