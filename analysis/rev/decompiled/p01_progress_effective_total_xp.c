// Decompiled by Ghidra headless (p01 pipeline): progress_effective_total_xp / p01_progress_effective_total_xp
// Requested address: 0x144d1f550
// Function entry: 0x144d1f550
// Ghidra function: FUN_144d1f550  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d1f550(undefined8 param_1,longlong param_2,undefined4 *param_3)

{
  undefined4 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144e0ad70();
  *param_3 = uVar1;
  return;
}

