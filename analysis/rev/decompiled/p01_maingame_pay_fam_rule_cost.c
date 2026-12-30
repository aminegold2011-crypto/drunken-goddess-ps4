// Decompiled by Ghidra headless (p01 pipeline): maingame_pay_fam_rule_cost / p01_maingame_pay_fam_rule_cost
// Requested address: 0x144d26100
// Function entry: 0x144d26100
// Ghidra function: FUN_144d26100  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d26100(undefined8 param_1,longlong param_2,undefined4 *param_3)

{
  undefined4 uVar1;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar1 = FUN_144df3310();
  *param_3 = uVar1;
  return;
}

