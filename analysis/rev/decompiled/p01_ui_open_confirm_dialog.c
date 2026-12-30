// Decompiled by Ghidra headless (p01 pipeline): ui_open_confirm_dialog / p01_ui_open_confirm_dialog
// Requested address: 0x144d25c30
// Function entry: 0x144d25c30
// Ghidra function: FUN_144d25c30  namespace: Global
// Body addresses: 417
// ---------------------------------------------------------------

void FUN_144d25c30(undefined8 param_1,longlong param_2)

{
  undefined4 uVar1;
  undefined8 uVar2;
  longlong **pplVar3;
  undefined4 local_res10 [4];
  longlong local_res20;
  undefined8 local_38;
  longlong local_30;
  longlong *local_28 [2];
  
  local_30 = 0;
  FUN_14149e3e0();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_30);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_30);
  }
  FUN_1411e5940(local_28);
  *(undefined8 *)(param_2 + 0x38) = 0;
  *(undefined8 *)(param_2 + 0x40) = 0;
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_28);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_28);
  }
  local_38 = 0;
  pplVar3 = local_28;
  if (*(longlong ***)(param_2 + 0x38) != (longlong **)0x0) {
    pplVar3 = *(longlong ***)(param_2 + 0x38);
  }
  FUN_14149e1d0();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_38);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_38);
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
  uVar2 = local_38;
  uVar1 = local_res10[0];
  local_res20 = local_30;
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  if ((DAT_1489189c0 != '\0') && (local_30 != 0)) {
    thunk_FUN_14141a2b0();
  }
  FUN_144e3b0a0(param_1,&local_res20,pplVar3,uVar2,uVar1);
  if (local_28[0] != (longlong *)0x0) {
    (**(code **)(*local_28[0] + 0x10))(local_28[0],&local_res20);
  }
  return;
}

