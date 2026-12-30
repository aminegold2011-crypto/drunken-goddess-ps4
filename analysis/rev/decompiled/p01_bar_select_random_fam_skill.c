// Decompiled by Ghidra headless (p01 pipeline): bar_select_random_fam_skill / p01_bar_select_random_fam_skill
// Requested address: 0x144d279a0
// Function entry: 0x144d279a0
// Ghidra function: FUN_144d279a0  namespace: Global
// Body addresses: 44
// ---------------------------------------------------------------

void FUN_144d279a0(undefined8 param_1,longlong param_2,undefined8 *param_3)

{
  undefined8 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144df6c00();
  *param_3 = uVar1;
  return;
}

