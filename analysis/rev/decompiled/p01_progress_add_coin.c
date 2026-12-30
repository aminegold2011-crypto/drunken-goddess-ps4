// Decompiled by Ghidra headless (p01 pipeline): progress_add_coin / p01_progress_add_coin
// Requested address: 0x144d1b310
// Function entry: 0x144d1b310
// Ghidra function: FUN_144d1b310  namespace: Global
// Body addresses: 167
// ---------------------------------------------------------------

void FUN_144d1b310(longlong param_1,longlong param_2)

{
  ulonglong uVar1;
  ulonglong uVar2;
  int local_res8 [2];
  
  local_res8[0] = 0;
  FUN_14149dd00();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_res8);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_res8);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  uVar2 = (longlong)*(int *)(param_1 + 0x238) + (longlong)local_res8[0];
  uVar1 = 0x7fffffff;
  if ((longlong)uVar2 < 0x7fffffff) {
    uVar1 = uVar2;
  }
  uVar2 = 0x80000000;
  if (-0x80000000 < (longlong)uVar1) {
    uVar2 = uVar1 & 0xffffffff;
  }
  thunk_FUN_144e12820(param_1,uVar2);
  return;
}

