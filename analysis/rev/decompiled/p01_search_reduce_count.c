// Decompiled by Ghidra headless (p01 pipeline): search_reduce_count / p01_search_reduce_count
// Requested address: 0x144d264f0
// Function entry: 0x144d264f0
// Ghidra function: FUN_144d264f0  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144d264f0(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144e1b8d0();
  return;
}

