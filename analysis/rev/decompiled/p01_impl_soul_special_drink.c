// Decompiled by Ghidra headless (p01 pipeline): impl_soul_special_drink / p01_impl_soul_special_drink
// Requested address: 0x144e2e120
// Function entry: 0x144e2e120
// Ghidra function: FUN_144e2e120  namespace: Global
// Body addresses: 135
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

uint FUN_144e2e120(longlong param_1,uint param_2)

{
  uint uVar1;
  uint *puVar2;
  uint *puVar3;
  longlong lVar4;
  
  if (*(int *)(param_1 + 0x2d0) != *(int *)(param_1 + 0x2fc)) {
    lVar4 = *(longlong *)(param_1 + 0x308);
    if (*(longlong *)(param_1 + 0x308) == 0) {
      lVar4 = param_1 + 0x300;
    }
    uVar1 = *(uint *)(lVar4 + (ulonglong)(*(int *)(param_1 + 0x310) - 1U & param_2) * 4);
    if (uVar1 != 0xffffffff) {
      do {
        puVar3 = (uint *)((longlong)(int)uVar1 * 0x10 + *(longlong *)(param_1 + 0x2c8));
        if (*puVar3 == param_2) {
          puVar2 = puVar3 + 1;
          if (puVar3 == (uint *)0x0) {
            puVar2 = (uint *)0x0;
          }
          if (puVar2 == (uint *)0x0) {
            return _DAT_146926338;
          }
          return *puVar2;
        }
        uVar1 = puVar3[2];
      } while (uVar1 != 0xffffffff);
    }
  }
  return _DAT_146926338;
}

