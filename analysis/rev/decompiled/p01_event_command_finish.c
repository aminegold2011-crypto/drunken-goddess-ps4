// Decompiled by Ghidra headless (p01 pipeline): event_command_finish / p01_event_command_finish
// Requested address: 0x1444817c0
// Function entry: 0x1444817c0
// Ghidra function: FUN_1444817c0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_1444817c0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144486980();
  return;
}

