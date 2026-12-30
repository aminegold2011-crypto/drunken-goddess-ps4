// Decompiled by Ghidra headless (p01 pipeline): drink_status_drink / p01_drink_status_drink
// Requested address: 0x144cf70e0
// Function entry: 0x144cf70e0
// Ghidra function: FUN_144cf70e0  namespace: Global
// Body addresses: 433
// ---------------------------------------------------------------

void FUN_144cf70e0(undefined8 param_1,longlong param_2,undefined1 *param_3)

{
  void *pvVar1;
  undefined1 uVar2;
  longlong lVar3;
  void *local_58;
  ulonglong local_50;
  void *local_48;
  ulonglong local_40;
  void *local_38;
  int local_30;
  undefined4 local_2c;
  void *local_28;
  int local_20;
  undefined4 local_1c;
  
  local_48 = (void *)0x0;
  local_40 = 0;
  FUN_14149d620();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_48);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_48);
  }
  local_58 = (void *)0x0;
  local_50 = 0;
  FUN_14149d620();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_58);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_58);
  }
  pvVar1 = local_58;
  local_38 = (void *)0x0;
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  lVar3 = (longlong)(int)local_50;
  local_30 = (int)local_50;
  if ((int)local_50 == 0) {
    local_2c = 0;
  }
  else {
    FUN_14115d520(4,4,local_50 & 0xffffffff,0,&local_38,(int)local_50,&local_2c);
    memcpy(local_38,pvVar1,lVar3 << 2);
  }
  pvVar1 = local_48;
  lVar3 = (longlong)(int)local_40;
  local_28 = (void *)0x0;
  local_20 = (int)local_40;
  if ((int)local_40 == 0) {
    local_1c = 0;
  }
  else {
    FUN_14115d520(8,8,local_40 & 0xffffffff,0,&local_28,(int)local_40,&local_1c);
    memcpy(local_28,pvVar1,lVar3 << 3);
  }
  uVar2 = FUN_144da9a40(param_1,&local_28,&local_38);
  *param_3 = uVar2;
  if (local_58 != (void *)0x0) {
    FUN_1411c4430();
  }
  if (local_48 != (void *)0x0) {
    FUN_1411c4430();
  }
  return;
}

