// Decompiled by Ghidra headless (p01 pipeline): impl_drink_status_would_bust / p01_impl_drink_status_would_bust
// Requested address: 0x144dab4b0
// Function entry: 0x144dab4b0
// Ghidra function: FUN_144dab4b0  namespace: Global
// Body addresses: 77
// ---------------------------------------------------------------

bool FUN_144dab4b0(longlong param_1)

{
  int iVar1;
  int iVar2;
  
  iVar1 = *(int *)(param_1 + 300);
  iVar2 = FUN_144daa870();
  iVar2 = *(int *)(param_1 + 0x124) + iVar2;
  if (iVar2 < 0) {
    iVar2 = 0;
  }
  return iVar1 <= iVar2;
}

