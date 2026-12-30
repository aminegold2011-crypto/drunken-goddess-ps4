// Decompiled by Ghidra headless (p01 pipeline): impl_add_fam_rule_gauge / p01_impl_add_fam_rule_gauge
// Requested address: 0x144deb110
// Function entry: 0x144deb110
// Ghidra function: FUN_144deb110  namespace: Global
// Body addresses: 117
// ---------------------------------------------------------------

void FUN_144deb110(longlong param_1,int param_2)

{
  undefined4 uVar1;
  longlong lVar2;
  uint uVar3;
  ulonglong uVar4;
  ulonglong uVar5;
  
  if (param_2 < 1) {
    return;
  }
  if (*(longlong *)(param_1 + 0x2d0) == 0) {
    uVar3 = 3;
  }
  else {
    uVar3 = *(uint *)(*(longlong *)(param_1 + 0x2d0) + 0x1f8);
  }
  if ((int)uVar3 < 1) {
    uVar3 = 1;
  }
  uVar5 = (longlong)*(int *)(param_1 + 0x630) + (longlong)*(int *)(param_1 + 0x634) +
          (longlong)param_2;
  lVar2 = uVar5 - (longlong)(int)uVar3;
  if (lVar2 < 0) {
    lVar2 = 0;
  }
  uVar1 = 0x7fffffff;
  if (lVar2 < 0x7fffffff) {
    uVar1 = (int)lVar2;
  }
  *(undefined4 *)(param_1 + 0x634) = uVar1;
  uVar4 = (ulonglong)uVar3;
  if ((longlong)uVar5 < (longlong)(int)uVar3) {
    uVar4 = uVar5 & 0xffffffff;
  }
  FUN_144df71f0(param_1,uVar4);
  return;
}

