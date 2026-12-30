// Decompiled by Ghidra headless (p01 pipeline): maingame_take_drink_deck / p01_maingame_take_drink_deck
// Requested address: 0x144d2a7d0
// Function entry: 0x144d2a7d0
// Ghidra function: FUN_144d2a7d0  namespace: Global
// Body addresses: 44
// ---------------------------------------------------------------

void FUN_144d2a7d0(undefined8 param_1,longlong param_2,undefined8 *param_3)

{
  undefined8 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144df8bf0();
  *param_3 = uVar1;
  return;
}

