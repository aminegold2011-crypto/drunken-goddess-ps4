// Decompiled by Ghidra headless (p01 pipeline): event_command_execute / p01_event_command_execute
// Requested address: 0x144481480
// Function entry: 0x144481480
// Ghidra function: FUN_144481480  namespace: Global
// Body addresses: 31
// ---------------------------------------------------------------

void FUN_144481480(longlong *param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
                    /* WARNING: Could not recover jumptable at 0x000144481498. Too many branches */
                    /* WARNING: Treating indirect jump as call */
  (**(code **)(*param_1 + 0x2c0))();
  return;
}

