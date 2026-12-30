// Decompiled by Ghidra headless (p01 pipeline): impl_build_search_assignments / p01_impl_build_search_assignments
// Requested address: 0x144e2a3f0
// Function entry: 0x144e2a3f0
// Ghidra function: FUN_144e2a3f0  namespace: Global
// Body addresses: 689
// ---------------------------------------------------------------

longlong * FUN_144e2a3f0(longlong param_1,longlong *param_2,undefined1 param_3)

{
  char cVar1;
  undefined8 uVar2;
  bool bVar3;
  char cVar4;
  int iVar5;
  longlong lVar6;
  longlong *plVar7;
  longlong lVar8;
  longlong lVar9;
  longlong lVar10;
  undefined8 local_res8;
  uint in_stack_ffffffffffffff98;
  longlong local_48;
  undefined8 local_40;
  longlong local_38;
  longlong local_30;
  
  iVar5 = rand();
  local_res8 = CONCAT44(iVar5,iVar5);
  FUN_144e2c080(param_1,param_2,param_3,&local_res8);
  lVar6 = *(longlong *)(param_1 + 400);
  lVar9 = 0;
  if (lVar6 != 0) {
    FUN_141402360(lVar6);
    lVar9 = lVar6;
  }
  local_res8 = 0;
  lVar6 = FUN_144e291f0(param_1,0,0x40,0,in_stack_ffffffffffffff98 & 0xffffff00,0,0);
  if ((DAT_1489189c0 != '\0') && (lVar6 != 0)) {
    thunk_FUN_14141a2b0(lVar6);
  }
  lVar10 = param_1 + 0x140;
  *(longlong *)(param_1 + 400) = lVar6;
  bVar3 = 1 < *(int *)(param_1 + 0x188);
  if (!bVar3) {
    FUN_144c6a610(lVar10);
  }
  *(undefined4 *)(param_1 + 0x148) = 0;
  if (*(int *)(param_1 + 0x14c) != 0) {
    FUN_1411400d0(0x14,4,0,lVar10,0,(int *)(param_1 + 0x14c));
  }
  *(undefined4 *)(param_1 + 0x170) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x174) = 0;
  *(undefined4 *)(param_1 + 0x168) = 0;
  if ((*(int *)(param_1 + 0x16c) < 0) || (0x80 < *(int *)(param_1 + 0x16c))) {
    *(undefined4 *)(param_1 + 0x16c) = 0x80;
    FUN_141151160(param_1 + 0x150,0);
  }
  if (bVar3) {
    *(undefined4 *)(param_1 + 0x188) = 1;
    FUN_144e32f80(lVar10);
  }
  lVar8 = *param_2;
  lVar6 = lVar8 + (longlong)(int)param_2[1] * 0xc;
  for (; lVar8 != lVar6; lVar8 = lVar8 + 0xc) {
    local_30 = lVar8 + 4;
    local_38 = lVar8;
    FUN_144e27e50(lVar10,&local_res8,&local_38,0);
  }
  lVar10 = *param_2;
  local_48 = 0;
  local_40 = 0;
  lVar6 = lVar10 + (longlong)(int)param_2[1] * 0xc;
  for (; lVar10 != lVar6; lVar10 = lVar10 + 0xc) {
    uVar2 = *(undefined8 *)(lVar10 + 4);
    if ((*(char *)(param_1 + 0x3c0) == '\0') ||
       (cVar1 = *(char *)(param_1 + 0x3c1), cVar4 = FUN_144480680(), cVar1 != cVar4)) {
      FUN_144e29da0(param_1);
    }
    plVar7 = (longlong *)FUN_144c67fe0(param_1 + 800,uVar2);
    if ((plVar7 != (longlong *)0x0) && (lVar8 = *plVar7, lVar8 != 0)) {
      iVar5 = (int)local_40;
      if ((int)local_40 == local_40._4_4_) {
        iVar5 = FUN_14113f360(0x808,&local_48,(longlong)&local_40 + 4);
      }
      local_40 = CONCAT44(local_40._4_4_,iVar5 + 1);
      *(longlong *)(local_48 + (longlong)iVar5 * 8) = lVar8;
    }
  }
  FUN_144e30f80(param_1,*(undefined8 *)(param_1 + 400),&local_48,0);
  if (lVar9 != 0) {
    FUN_144e33a40(param_1,lVar9);
  }
  if (local_48 != 0) {
    FUN_1411c4430();
  }
  if (lVar9 != 0) {
    FUN_1414d0a20(lVar9);
  }
  return param_2;
}

