// Decompiled by Ghidra headless (p01 pipeline): maingame_setup_drink_deck / p01_maingame_setup_drink_deck
// Requested address: 0x144d29d40
// Function entry: 0x144d29d40
// Ghidra function: FUN_144d29d40  namespace: Global
// Body addresses: 26
// ---------------------------------------------------------------

void FUN_144d29d40(undefined8 param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144df7710();
  return;
}

