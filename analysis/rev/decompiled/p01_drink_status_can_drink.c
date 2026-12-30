// Decompiled by Ghidra headless (p01 pipeline): drink_status_can_drink / p01_drink_status_can_drink
// Requested address: 0x144cf6d30
// Function entry: 0x144cf6d30
// Ghidra function: FUN_144cf6d30  namespace: Global
// Body addresses: 40
// ---------------------------------------------------------------

void FUN_144cf6d30(longlong param_1,longlong param_2,undefined8 param_3)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  *(bool *)param_3 = *(int *)(param_1 + 0x124) < *(int *)(param_1 + 300);
  return;
}

