// Decompiled by Ghidra headless (p01 pipeline): impl_select_random_fam_skill / p01_impl_select_random_fam_skill
// Requested address: 0x144df6c00
// Function entry: 0x144df6c00
// Ghidra function: FUN_144df6c00  namespace: Global
// Body addresses: 313
// ---------------------------------------------------------------

longlong FUN_144df6c00(longlong param_1)

{
  longlong lVar1;
  undefined1 uVar2;
  longlong lVar3;
  undefined4 uVar4;
  undefined1 local_res8 [8];
  undefined4 local_res10 [2];
  longlong local_res18 [2];
  
  local_res10[0] = 0xffffffff;
  local_res18[0] = 0;
  local_res8[0] = 0;
  if (((*(char *)(param_1 + 0x6b0) == '\0') ||
      (*(int *)(param_1 + 0x6b4) != *(int *)(param_1 + 0x37c))) ||
     (lVar1 = *(longlong *)(param_1 + 0x698), lVar1 == 0)) {
    *(undefined1 *)(param_1 + 0x6b0) = 0;
    *(undefined8 *)(param_1 + 0x698) = 0;
    *(undefined8 *)(param_1 + 0x6a0) = 0;
    *(undefined1 *)(param_1 + 0x6a8) = 0;
    *(undefined4 *)(param_1 + 0x6ac) = 0xffffffff;
    *(undefined4 *)(param_1 + 0x6b4) = 0xffffffff;
    lVar1 = FUN_144df6270(param_1,local_res18,local_res8,local_res10,0);
    lVar3 = local_res18[0];
    uVar2 = local_res8[0];
    uVar4 = local_res10[0];
  }
  else {
    lVar3 = *(longlong *)(param_1 + 0x6a0);
    uVar2 = *(undefined1 *)(param_1 + 0x6a8);
    uVar4 = *(undefined4 *)(param_1 + 0x6ac);
    *(undefined8 *)(param_1 + 0x6a0) = 0;
    *(undefined1 *)(param_1 + 0x6a8) = 0;
    *(undefined4 *)(param_1 + 0x6ac) = 0xffffffff;
    *(undefined1 *)(param_1 + 0x6b0) = 0;
    *(undefined8 *)(param_1 + 0x698) = 0;
    *(undefined4 *)(param_1 + 0x6b4) = 0xffffffff;
  }
  if ((DAT_1489189c0 != '\0') && (lVar1 != 0)) {
    thunk_FUN_14141a2b0(lVar1);
  }
  *(longlong *)(param_1 + 0x680) = lVar1;
  if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
    thunk_FUN_14141a2b0(lVar3);
  }
  *(longlong *)(param_1 + 0x688) = lVar3;
  *(undefined1 *)(param_1 + 0x690) = uVar2;
  *(undefined4 *)(param_1 + 0x694) = uVar4;
  return lVar1;
}

