// Decompiled by Ghidra headless (p01 pipeline): game_phase_start_thunk / p01_game_phase_start_thunk
// Requested address: 0x144d2a620
// Function entry: 0x144d2a620
// Ghidra function: FUN_144d2a620  namespace: Global
// Body addresses: 47
// ---------------------------------------------------------------

void FUN_144d2a620(longlong *param_1,longlong param_2,undefined1 *param_3)

{
  undefined1 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = (**(code **)(*param_1 + 0x2f0))();
  *param_3 = uVar1;
  return;
}

