// Decompiled by Ghidra headless (p01 pipeline): search_resume_from_save / p01_search_resume_from_save
// Requested address: 0x144d27630
// Function entry: 0x144d27630
// Ghidra function: FUN_144d27630  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d27630(undefined8 param_1,longlong param_2,undefined1 *param_3)

{
  undefined1 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144e1e040();
  *param_3 = uVar1;
  return;
}

