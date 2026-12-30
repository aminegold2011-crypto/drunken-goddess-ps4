// Decompiled by Ghidra headless (p01 pipeline): impl_fam_gauge_full / p01_impl_fam_gauge_full
// Requested address: 0x144df2790
// Function entry: 0x144df2790
// Ghidra function: FUN_144df2790  namespace: Global
// Body addresses: 63
// ---------------------------------------------------------------

/* WARNING: Removing unreachable block (ram,0x000144df27c2) */

ulonglong FUN_144df2790(longlong param_1)

{
  uint uVar1;
  ulonglong uVar2;
  
  if (*(longlong *)(param_1 + 0x2d0) == 0) {
    return (ulonglong)(2 < *(int *)(param_1 + 0x630));
  }
  uVar1 = *(uint *)(*(longlong *)(param_1 + 0x2d0) + 0x1f8);
  uVar2 = (ulonglong)uVar1;
  if ((int)uVar1 < 1) {
    uVar2 = 1;
  }
  return CONCAT71((int7)(uVar2 >> 8),(int)uVar2 <= *(int *)(param_1 + 0x630));
}

