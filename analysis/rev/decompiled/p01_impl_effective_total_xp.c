// Decompiled by Ghidra headless (p01 pipeline): impl_effective_total_xp / p01_impl_effective_total_xp
// Requested address: 0x144e0ad70
// Function entry: 0x144e0ad70
// Ghidra function: FUN_144e0ad70  namespace: Global
// Body addresses: 95
// ---------------------------------------------------------------

void FUN_144e0ad70(longlong param_1,ulonglong param_2)

{
  int iVar1;
  char cVar2;
  undefined1 uVar3;
  
  cVar2 = FUN_144480680();
  if (cVar2 != '\0') {
    FUN_144e07f00(param_1,param_2 & 0xffffffffffffff00);
    return;
  }
  cVar2 = FUN_144480680();
  if ((((cVar2 != '\0') || (*(longlong *)(param_1 + 0x2d0) == 0)) ||
      (iVar1 = *(int *)(*(longlong *)(param_1 + 0x2d0) + 0x120), iVar1 < 2)) ||
     (uVar3 = 1, *(int *)(param_1 + 0x19c) != iVar1)) {
    uVar3 = *(undefined1 *)(param_1 + 0x254);
  }
  FUN_144e07f00(param_1,uVar3);
  return;
}

