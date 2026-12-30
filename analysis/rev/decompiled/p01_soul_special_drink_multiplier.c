// Decompiled by Ghidra headless (p01 pipeline): soul_special_drink_multiplier / p01_soul_special_drink_multiplier
// Requested address: 0x144d218a0
// Function entry: 0x144d218a0
// Ghidra function: FUN_144d218a0  namespace: Global
// Body addresses: 148
// ---------------------------------------------------------------

void FUN_144d218a0(undefined8 param_1,longlong param_2,undefined4 *param_3)

{
  undefined4 uVar1;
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
  uVar1 = FUN_144e2e120(param_1,local_res10[0]);
  *param_3 = uVar1;
  return;
}

