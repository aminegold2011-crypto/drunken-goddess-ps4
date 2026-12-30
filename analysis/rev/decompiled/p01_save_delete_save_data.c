// Decompiled by Ghidra headless (p01 pipeline): save_delete_save_data / p01_save_delete_save_data
// Requested address: 0x144d1d8a0
// Function entry: 0x144d1d8a0
// Ghidra function: FUN_144d1d8a0  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d1d8a0(undefined8 param_1,longlong param_2,undefined1 *param_3)

{
  undefined1 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144e09660();
  *param_3 = uVar1;
  return;
}

