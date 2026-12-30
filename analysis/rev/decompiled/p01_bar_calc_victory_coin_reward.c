// Decompiled by Ghidra headless (p01 pipeline): bar_calc_victory_coin_reward / p01_bar_calc_victory_coin_reward
// Requested address: 0x144d1ca70
// Function entry: 0x144d1ca70
// Ghidra function: FUN_144d1ca70  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d1ca70(undefined8 param_1,longlong param_2,undefined4 *param_3)

{
  undefined4 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144ded2b0();
  *param_3 = uVar1;
  return;
}

