// Decompiled by Ghidra headless (p01 pipeline): impl_pay_fam_rule_cost / p01_impl_pay_fam_rule_cost
// Requested address: 0x144df3310
// Function entry: 0x144df3310
// Ghidra function: FUN_144df3310  namespace: Global
// Body addresses: 372
// ---------------------------------------------------------------

int FUN_144df3310(longlong param_1)

{
  longlong lVar1;
  int iVar2;
  longlong lVar3;
  ulonglong uVar4;
  ulonglong uVar5;
  undefined1 local_res8 [8];
  undefined4 local_res10 [2];
  longlong local_res18 [2];
  
  iVar2 = FUN_144df1400();
  if (0 < iVar2) {
    lVar3 = FUN_144df17e0(param_1);
    if (lVar3 != 0) {
      uVar5 = (longlong)*(int *)(lVar3 + 0x238) + (longlong)-iVar2;
      uVar4 = 0x7fffffff;
      if ((longlong)uVar5 < 0x7fffffff) {
        uVar4 = uVar5;
      }
      uVar5 = 0x80000000;
      if (-0x80000000 < (longlong)uVar4) {
        uVar5 = uVar4 & 0xffffffff;
      }
      thunk_FUN_144e12820(lVar3,uVar5);
    }
  }
  *(int *)(param_1 + 0x678) = *(int *)(param_1 + 0x678) + 1;
  local_res18[0] = 0;
  local_res8[0] = 0;
  local_res10[0] = 0xffffffff;
  lVar3 = FUN_144df6270(param_1,local_res18,local_res8,local_res10,
                        *(longlong *)(param_1 + 0x688) != 0);
  if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
    thunk_FUN_14141a2b0(lVar3);
  }
  lVar1 = local_res18[0];
  *(longlong *)(param_1 + 0x698) = lVar3;
  if ((DAT_1489189c0 != '\0') && (local_res18[0] != 0)) {
    thunk_FUN_14141a2b0(local_res18[0]);
  }
  *(longlong *)(param_1 + 0x6a0) = lVar1;
  *(undefined1 *)(param_1 + 0x6a8) = local_res8[0];
  *(undefined4 *)(param_1 + 0x6ac) = local_res10[0];
  *(undefined4 *)(param_1 + 0x6b4) = *(undefined4 *)(param_1 + 0x37c);
  *(undefined1 *)(param_1 + 0x6b0) = 1;
  if ((DAT_1489189c0 != '\0') && (*(longlong *)(param_1 + 0x698) != 0)) {
    thunk_FUN_14141a2b0();
  }
  *(undefined8 *)(param_1 + 0x680) = *(undefined8 *)(param_1 + 0x698);
  if ((DAT_1489189c0 != '\0') && (*(longlong *)(param_1 + 0x6a0) != 0)) {
    thunk_FUN_14141a2b0();
  }
  *(undefined8 *)(param_1 + 0x688) = *(undefined8 *)(param_1 + 0x6a0);
  *(undefined1 *)(param_1 + 0x690) = *(undefined1 *)(param_1 + 0x6a8);
  *(undefined4 *)(param_1 + 0x694) = *(undefined4 *)(param_1 + 0x6ac);
  return iVar2;
}

