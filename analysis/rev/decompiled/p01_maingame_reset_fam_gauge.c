// Decompiled by Ghidra headless (p01 pipeline): maingame_reset_fam_gauge / p01_maingame_reset_fam_gauge
// Requested address: 0x144d273a0
// Function entry: 0x144d273a0
// Ghidra function: FUN_144d273a0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144d273a0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144df5cd0();
  return;
}

