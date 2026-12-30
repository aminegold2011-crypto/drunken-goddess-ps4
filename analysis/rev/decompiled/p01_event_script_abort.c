// Decompiled by Ghidra headless (p01 pipeline): event_script_abort / p01_event_script_abort
// Requested address: 0x144480ec0
// Function entry: 0x144480ec0
// Ghidra function: FUN_144480ec0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144480ec0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_1444886f0();
  return;
}

