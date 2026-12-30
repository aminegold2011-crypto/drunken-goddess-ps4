// Decompiled by Ghidra headless (p01 pipeline): impl_delete_save / p01_impl_delete_save
// Requested address: 0x144e09660
// Function entry: 0x144e09660
// Ghidra function: FUN_144e09660  namespace: Global
// Body addresses: 278
// ---------------------------------------------------------------

undefined1 FUN_144e09660(longlong param_1)

{
  bool bVar1;
  bool bVar2;
  char cVar3;
  
  *(undefined8 *)(param_1 + 0x1b0) = 0;
  *(undefined1 *)(param_1 + 0x1b8) = 0;
  *(undefined8 *)(param_1 + 0x1c8) = 0;
  *(undefined8 *)(param_1 + 0x1c0) = 0;
  *(undefined1 *)(param_1 + 0x1d4) = 0;
  if ((*(char *)(param_1 + 0x418) != '\0') || (*(char *)(param_1 + 0x419) != '\0')) {
    return 0;
  }
  if ((*(char *)(param_1 + 0x3f0) == '\x01') && (cVar3 = FUN_144e0e300(), cVar3 == '\0')) {
    return 0;
  }
  cVar3 = FUN_144480680();
  if ((cVar3 == '\0') && (cVar3 = FUN_14287c260(param_1 + 0x408,0), cVar3 != '\0')) {
    bVar1 = true;
    cVar3 = FUN_14287b720(param_1 + 0x408,0);
    bVar2 = true;
    if (cVar3 == '\0') {
      bVar2 = false;
      goto LAB_144e09707;
    }
  }
  else {
    bVar2 = false;
  }
  bVar1 = bVar2;
  bVar2 = true;
LAB_144e09707:
  *(undefined8 *)(param_1 + 1000) = 0;
  cVar3 = FUN_14287c260(param_1 + 0x3f8,0);
  if (cVar3 == '\0') {
    FUN_144e11540(param_1);
    if (!bVar1) {
      return 0;
    }
  }
  else {
    cVar3 = FUN_14287b720(param_1 + 0x3f8,0);
    if (cVar3 == '\0') {
      return 0;
    }
    FUN_144e11540(param_1);
  }
  if (bVar2) {
    return 1;
  }
  return 0;
}

