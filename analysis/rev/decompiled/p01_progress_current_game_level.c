// Decompiled by Ghidra headless (p01 pipeline): progress_current_game_level / p01_progress_current_game_level
// Requested address: 0x144cf7e70
// Function entry: 0x144cf7e70
// Ghidra function: FUN_144cf7e70  namespace: Global
// Body addresses: 31
// ---------------------------------------------------------------

void FUN_144cf7e70(longlong param_1,longlong param_2,undefined4 *param_3)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  *param_3 = *(undefined4 *)(param_1 + 0x19c);
  return;
}

