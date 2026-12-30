// Decompiled by Ghidra headless (p01 pipeline): maingame_fam_gauge_full / p01_maingame_fam_gauge_full
// Requested address: 0x144d239a0
// Function entry: 0x144d239a0
// Ghidra function: FUN_144d239a0  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d239a0(undefined8 param_1,longlong param_2,undefined1 *param_3)

{
  undefined1 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144df2790();
  *param_3 = uVar1;
  return;
}

