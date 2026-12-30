// Decompiled by Ghidra headless (p01 pipeline): impl_drink_status_init / p01_impl_drink_status_init
// Requested address: 0x144daa7f0
// Function entry: 0x144daa7f0
// Ghidra function: FUN_144daa7f0  namespace: Global
// Body addresses: 69
// ---------------------------------------------------------------

void FUN_144daa7f0(longlong param_1,undefined4 param_2,undefined4 param_3,undefined8 param_4)

{
  int iVar1;
  
  *(undefined4 *)(param_1 + 300) = param_2;
  *(undefined4 *)(param_1 + 0x1d0) = param_2;
  *(undefined4 *)(param_1 + 0x18c) = param_3;
  *(undefined4 *)(param_1 + 0x1d4) = param_3;
  *(undefined8 *)(param_1 + 400) = param_4;
  iVar1 = FUN_141ea8830((int)param_4,(int)((ulonglong)param_4 >> 0x20));
  *(int *)(param_1 + 0x18c) = *(int *)(param_1 + 0x18c) + iVar1;
  return;
}

