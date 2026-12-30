// Decompiled by Ghidra headless (p01 pipeline): game_phase_end_impl / p01_game_phase_end_impl
// Requested address: 0x144dd6b60
// Function entry: 0x144dd6b60
// Ghidra function: FUN_144dd6b60  namespace: Global
// Body addresses: 42
// ---------------------------------------------------------------

undefined1 FUN_144dd6b60(longlong param_1)

{
  undefined1 local_res8 [32];
  
  if (*(char *)(param_1 + 0x58) == '\0') {
    return 0;
  }
  *(undefined1 *)(param_1 + 0x58) = 0;
  FUN_142302eb0(param_1 + 0x48,local_res8);
  return 1;
}

