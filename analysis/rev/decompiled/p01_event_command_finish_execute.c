// Decompiled by Ghidra headless (p01 pipeline): event_command_finish_execute / p01_event_command_finish_execute
// Requested address: 0x144cf74d0
// Function entry: 0x144cf74d0
// Ghidra function: FUN_144cf74d0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144cf74d0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144db0d10();
  return;
}

