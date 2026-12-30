// Decompiled by Ghidra headless (p01 pipeline): impl_bartender_fam_gauge / p01_impl_bartender_fam_gauge
// Requested address: 0x144df2fa0
// Function entry: 0x144df2fa0
// Ghidra function: FUN_144df2fa0  namespace: Global
// Body addresses: 267
// ---------------------------------------------------------------

void FUN_144df2fa0(longlong param_1,longlong *param_2)

{
  longlong *plVar1;
  char cVar2;
  int iVar3;
  longlong *plVar4;
  longlong lVar5;
  uint uVar6;
  ulonglong uVar7;
  int iVar8;
  int iVar9;
  ulonglong uVar10;
  undefined4 uVar11;
  
  plVar4 = (longlong *)*param_2;
  plVar1 = plVar4 + (int)param_2[1];
  iVar8 = 0;
  for (; plVar4 != plVar1; plVar4 = plVar4 + 1) {
    iVar3 = iVar8 + 1;
    if (*plVar4 == 0) {
      iVar3 = iVar8;
    }
    iVar8 = iVar3;
  }
  cVar2 = FUN_141505fd0(param_1 + 0x63c);
  if (cVar2 == '\0') {
    iVar3 = 1;
  }
  else {
    iVar3 = *(int *)(param_1 + 0x638);
  }
  if (iVar8 < 0) {
    iVar8 = 0;
  }
  iVar9 = 0x7fffffff;
  if ((longlong)iVar8 * (longlong)iVar3 < 0x7fffffff) {
    iVar9 = (int)((longlong)iVar8 * (longlong)iVar3);
  }
  if (0 < iVar9) {
    if (*(longlong *)(param_1 + 0x2d0) == 0) {
      uVar6 = 3;
    }
    else {
      uVar6 = *(uint *)(*(longlong *)(param_1 + 0x2d0) + 0x1f8);
    }
    if ((int)uVar6 < 1) {
      uVar6 = 1;
    }
    uVar10 = (longlong)iVar9 +
             (longlong)*(int *)(param_1 + 0x630) + (longlong)*(int *)(param_1 + 0x634);
    lVar5 = uVar10 - (longlong)(int)uVar6;
    if (lVar5 < 0) {
      lVar5 = 0;
    }
    uVar11 = 0x7fffffff;
    if (lVar5 < 0x7fffffff) {
      uVar11 = (undefined4)lVar5;
    }
    *(undefined4 *)(param_1 + 0x634) = uVar11;
    uVar7 = (ulonglong)uVar6;
    if ((longlong)uVar10 < (longlong)(int)uVar6) {
      uVar7 = uVar10 & 0xffffffff;
    }
    FUN_144df71f0(param_1,uVar7);
  }
  if (*param_2 != 0) {
    FUN_1411c4430();
  }
  return;
}

