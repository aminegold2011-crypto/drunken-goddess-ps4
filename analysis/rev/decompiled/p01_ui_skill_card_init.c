// Decompiled by Ghidra headless (p01 pipeline): ui_skill_card_init / p01_ui_skill_card_init
// Requested address: 0x144d356d0
// Function entry: 0x144d356d0
// Ghidra function: FUN_144d356d0  namespace: Global
// Body addresses: 484
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144d356d0(undefined8 param_1,longlong param_2)

{
  ulonglong uVar1;
  uint uVar2;
  longlong *plVar3;
  undefined1 auStack_108 [32];
  undefined4 local_e8;
  longlong local_e0;
  undefined4 local_d8;
  undefined1 local_d4 [12];
  longlong local_c8 [2];
  longlong *local_b8 [2];
  undefined2 local_a8;
  longlong local_a0;
  undefined8 local_98;
  undefined1 local_90 [16];
  longlong local_80;
  undefined8 local_78;
  undefined8 uStack_70;
  longlong local_60;
  undefined4 local_58;
  undefined8 local_50;
  undefined8 local_48;
  undefined8 uStack_40;
  undefined8 local_38;
  ulonglong local_28;
  
  local_28 = _DAT_1487eee00 ^ (ulonglong)auStack_108;
  local_c8[0] = 0;
  local_c8[1] = 0;
  FUN_1411e5940(local_b8);
  local_78 = _DAT_14692ab90;
  uStack_70 = _UNK_14692ab98;
  local_48 = 0;
  uStack_40 = 0;
  local_a8 = 0;
  local_a0 = 0;
  local_98 = 0;
  local_80 = 0;
  local_60 = 0;
  local_58 = 0;
  local_50 = 0;
  local_38 = 0;
  *(undefined8 *)(param_2 + 0x38) = 0;
  *(undefined8 *)(param_2 + 0x40) = 0;
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_c8);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_c8);
  }
  local_d8 = 0;
  plVar3 = local_c8;
  if (*(longlong **)(param_2 + 0x38) != (longlong *)0x0) {
    plVar3 = *(longlong **)(param_2 + 0x38);
  }
  FUN_14149dd00();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_d8);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_d8);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144e94da0(param_1,plVar3,local_d8);
  local_58 = 0;
  if (local_60 != 0) {
    FUN_1411c4430();
  }
  FUN_144cf4ca0(&local_a0,0,local_98 & 0xffffffff);
  uVar1 = local_98 >> 0x20;
  local_98 = local_98 & 0xffffffff00000000;
  if ((int)uVar1 != 0) {
    local_e0 = (longlong)&local_98 + 4;
    local_e8 = 0;
    FUN_1411400d0(0x30,8,0,&local_a0);
  }
  uVar2 = local_78._4_4_;
  uStack_70 = 0xffffffff;
  local_78 = (ulonglong)local_78._4_4_ << 0x20;
  if (0x80 < uVar2) {
    local_78 = 0x8000000000;
    FUN_141151160(local_90,0);
  }
  if (local_80 != 0) {
    FUN_1411c4430();
  }
  if (local_a0 != 0) {
    FUN_1411c4430();
  }
  if (local_b8[0] != (longlong *)0x0) {
    (**(code **)(*local_b8[0] + 0x10))(local_b8[0],local_d4);
  }
  if (local_c8[0] != 0) {
    FUN_1411c4430();
  }
}

