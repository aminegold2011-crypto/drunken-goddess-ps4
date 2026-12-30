// Decompiled by Ghidra headless (p01 pipeline): maingame_add_fam_rule_gauge / p01_maingame_add_fam_rule_gauge
// Requested address: 0x144d1b7f0
// Function entry: 0x144d1b7f0
// Ghidra function: FUN_144d1b7f0  namespace: Global
// Body addresses: 131
// ---------------------------------------------------------------

void FUN_144d1b7f0(undefined8 param_1,longlong param_2)

{
  undefined4 local_res10 [2];
  
  local_res10[0] = 0;
  FUN_14149dd00();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_res10);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_res10);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144deb110(param_1,local_res10[0]);
  return;
}

