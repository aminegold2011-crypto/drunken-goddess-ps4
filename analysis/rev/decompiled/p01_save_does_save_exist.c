// Decompiled by Ghidra headless (p01 pipeline): save_does_save_exist / p01_save_does_save_exist
// Requested address: 0x144d1d9e0
// Function entry: 0x144d1d9e0
// Ghidra function: FUN_144d1d9e0  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d1d9e0(undefined8 param_1,longlong param_2,undefined1 *param_3)

{
  undefined1 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144e09b70();
  *param_3 = uVar1;
  return;
}

