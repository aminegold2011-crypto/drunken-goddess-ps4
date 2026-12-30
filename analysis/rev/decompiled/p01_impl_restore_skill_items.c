// Decompiled by Ghidra headless (p01 pipeline): impl_restore_skill_items / p01_impl_restore_skill_items
// Requested address: 0x144e09fe0
// Function entry: 0x144e09fe0
// Ghidra function: FUN_144e09fe0  namespace: Global
// Body addresses: 129
// ---------------------------------------------------------------

undefined8 FUN_144e09fe0(longlong param_1,uint param_2)

{
  int iVar1;
  undefined8 *puVar2;
  longlong lVar3;
  
  if (*(int *)(param_1 + 0x478) != *(int *)(param_1 + 0x4a4)) {
    lVar3 = *(longlong *)(param_1 + 0x4b0);
    if (*(longlong *)(param_1 + 0x4b0) == 0) {
      lVar3 = param_1 + 0x4a8;
    }
    iVar1 = *(int *)(lVar3 + (ulonglong)(*(int *)(param_1 + 0x4b8) - 1U & param_2) * 4);
    if (iVar1 != -1) {
      do {
        lVar3 = *(longlong *)(param_1 + 0x470) + (longlong)iVar1 * 0x18;
        if (*(uint *)(*(longlong *)(param_1 + 0x470) + (longlong)iVar1 * 0x18) == param_2) {
          puVar2 = (undefined8 *)(lVar3 + 8);
          if (lVar3 == 0) {
            puVar2 = (undefined8 *)0x0;
          }
          if (puVar2 == (undefined8 *)0x0) {
            return 0;
          }
          return *puVar2;
        }
        iVar1 = *(int *)(lVar3 + 0x10);
      } while (iVar1 != -1);
    }
  }
  return 0;
}

