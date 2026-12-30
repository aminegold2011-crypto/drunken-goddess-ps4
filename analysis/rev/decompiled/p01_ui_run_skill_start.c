// Decompiled by Ghidra headless (p01 pipeline): ui_run_skill_start / p01_ui_run_skill_start
// Requested address: 0x144d2a6e0
// Function entry: 0x144d2a6e0
// Ghidra function: FUN_144d2a6e0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144d2a6e0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144e7e2e0();
  return;
}

