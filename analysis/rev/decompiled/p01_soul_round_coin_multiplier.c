// Decompiled by Ghidra headless (p01 pipeline): soul_round_coin_multiplier / p01_soul_round_coin_multiplier
// Requested address: 0x144d20980
// Function entry: 0x144d20980
// Ghidra function: FUN_144d20980  namespace: Global
// Body addresses: 31
// ---------------------------------------------------------------

void FUN_144d20980(longlong param_1,longlong param_2,undefined4 *param_3)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  *param_3 = *(undefined4 *)(param_1 + 0x2c0);
  return;
}

