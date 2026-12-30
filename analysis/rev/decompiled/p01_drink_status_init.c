// Decompiled by Ghidra headless (p01 pipeline): drink_status_init / p01_drink_status_init
// Requested address: 0x144cf8b00
// Function entry: 0x144cf8b00
// Ghidra function: FUN_144cf8b00  namespace: Global
// Body addresses: 277
// ---------------------------------------------------------------

void FUN_144cf8b00(undefined8 param_1,longlong param_2)

{
  undefined4 local_res10 [2];
  undefined4 local_res20 [2];
  undefined4 local_18;
  undefined4 uStack_14;
  
  local_res20[0] = 0;
  FUN_14149dd00();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_res20);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_res20);
  }
  local_res10[0] = 0;
  FUN_14149dd00();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_res10);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_res10);
  }
  local_18 = 0x7fffffff;
  uStack_14 = 0x80000000;
  FUN_1414bb700();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_18);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_18);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144daa7f0(param_1,local_res20[0],local_res10[0],CONCAT44(uStack_14,local_18));
  return;
}

