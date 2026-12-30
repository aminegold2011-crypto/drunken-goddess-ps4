// Decompiled by Ghidra headless (p01 pipeline): event_command_execute_thunk / p01_event_command_execute_thunk
// Requested address: 0x144c55110
// Function entry: 0x144c55110
// Ghidra function: FUN_144c55110  namespace: Global
// Body addresses: 31
// ---------------------------------------------------------------

void FUN_144c55110(longlong *param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
                    /* WARNING: Could not recover jumptable at 0x000144c55128. Too many branches */
                    /* WARNING: Treating indirect jump as call */
  (**(code **)(*param_1 + 0x2a0))();
  return;
}

