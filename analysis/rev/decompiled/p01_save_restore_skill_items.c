// Decompiled by Ghidra headless (p01 pipeline): save_restore_skill_items / p01_save_restore_skill_items
// Requested address: 0x144d275f0
// Function entry: 0x144d275f0
// Ghidra function: FUN_144d275f0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144d275f0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144e11630();
  return;
}

