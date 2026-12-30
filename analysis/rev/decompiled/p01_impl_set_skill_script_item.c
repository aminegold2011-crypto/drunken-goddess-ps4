// Decompiled by Ghidra headless (p01 pipeline): impl_set_skill_script_item / p01_impl_set_skill_script_item
// Requested address: 0x144e7dd50
// Function entry: 0x144e7dd50
// Ghidra function: FUN_144e7dd50  namespace: Global
// Body addresses: 1110
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144e7dd50(longlong param_1,longlong param_2,undefined1 param_3)

{
  uint uVar1;
  ulonglong uVar2;
  undefined1 uVar3;
  longlong lVar4;
  longlong *plVar5;
  undefined8 uVar6;
  undefined1 auStack_158 [32];
  undefined4 local_138;
  longlong local_130;
  longlong local_128;
  undefined8 local_120;
  undefined8 local_118;
  undefined8 uStack_110;
  longlong local_108;
  undefined4 local_100;
  uint local_fc;
  undefined4 local_f8;
  undefined4 local_f4;
  undefined8 local_f0;
  longlong local_e8;
  ulonglong local_e0;
  longlong local_d8;
  undefined8 local_d0;
  undefined8 local_c8;
  undefined8 uStack_c0;
  longlong local_b8;
  undefined4 local_b0;
  uint local_ac;
  undefined4 local_a8;
  undefined4 local_a4;
  undefined8 local_a0;
  longlong local_98;
  ulonglong local_90;
  longlong local_88;
  undefined8 local_80;
  undefined8 local_78;
  undefined8 uStack_70;
  longlong local_68;
  undefined4 local_60;
  uint local_5c;
  undefined4 local_58;
  undefined4 local_54;
  undefined8 local_50;
  longlong local_48;
  ulonglong local_40;
  ulonglong local_38;
  
  local_38 = _DAT_1487eee00 ^ (ulonglong)auStack_158;
  if (param_2 == 0) {
LAB_144e7ddd7:
    lVar4 = 0;
  }
  else {
    uVar1 = *(uint *)(param_2 + 0xc);
    if ((int)uVar1 < _DAT_14891bb08) {
      plVar5 = (longlong *)
               (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
               (ulonglong)(uVar1 & 0xffff) * 0x18);
    }
    else {
      plVar5 = (longlong *)0x0;
    }
    if ((*plVar5 >> 0x20 & 0x10200000U) != 0) goto LAB_144e7ddd7;
    lVar4 = FUN_144e7cd80(param_2 + 0xa8,param_3);
    if (lVar4 == 0) goto LAB_144e7ddd7;
    lVar4 = *(longlong *)(lVar4 + 0x80);
  }
  if ((DAT_1489189c0 != '\0') && (lVar4 != 0)) {
    thunk_FUN_14141a2b0(lVar4);
  }
  *(longlong *)(param_1 + 0x340) = lVar4;
  local_f0 = 0;
  local_118 = 0;
  uStack_110 = 0;
  local_e0 = 0;
  local_c8 = 0;
  uStack_c0 = 0;
  local_a0 = 0;
  local_90 = 0;
  local_78 = 0;
  uStack_70 = 0;
  local_50 = 0;
  local_40 = 0;
  local_128 = 0;
  local_120 = 0;
  local_108 = 0;
  local_100 = 0;
  local_fc = 0x80;
  local_f8 = 0xffffffff;
  local_f4 = 0;
  local_e8 = 0;
  local_d8 = 0;
  local_d0 = 0;
  local_b8 = 0;
  local_b0 = 0;
  local_ac = 0x80;
  local_a8 = 0xffffffff;
  local_a4 = 0;
  local_98 = 0;
  local_88 = 0;
  local_80 = 0;
  local_68 = 0;
  local_60 = 0;
  local_5c = 0x80;
  local_58 = 0xffffffff;
  local_54 = 0;
  local_48 = 0;
  FUN_14447ee20(param_1 + 0x3a0,&local_128);
  local_40 = local_40 & 0xffffffff00000000;
  if (local_48 != 0) {
    FUN_1411c4430();
  }
  uVar2 = local_80 >> 0x20;
  local_80 = local_80 & 0xffffffff00000000;
  if ((int)uVar2 != 0) {
    local_130 = (longlong)&local_80 + 4;
    local_138 = 0;
    FUN_1411400d0(0x14,4,0,&local_88);
  }
  local_58 = 0xffffffff;
  local_54 = 0;
  local_60 = 0;
  if (0x80 < local_5c) {
    local_5c = 0x80;
    FUN_141151160(&local_78,0);
  }
  if (local_68 != 0) {
    FUN_1411c4430();
  }
  if (local_88 != 0) {
    FUN_1411c4430();
  }
  local_90 = local_90 & 0xffffffff00000000;
  if (local_98 != 0) {
    FUN_1411c4430();
  }
  uVar2 = local_d0 >> 0x20;
  local_d0 = local_d0 & 0xffffffff00000000;
  if ((int)uVar2 != 0) {
    local_130 = (longlong)&local_d0 + 4;
    local_138 = 0;
    FUN_1411400d0(0x14,4,0,&local_d8);
  }
  local_a8 = 0xffffffff;
  local_a4 = 0;
  local_b0 = 0;
  if (0x80 < local_ac) {
    local_ac = 0x80;
    FUN_141151160(&local_c8,0);
  }
  if (local_b8 != 0) {
    FUN_1411c4430();
  }
  if (local_d8 != 0) {
    FUN_1411c4430();
  }
  local_e0 = local_e0 & 0xffffffff00000000;
  if (local_e8 != 0) {
    FUN_1411c4430();
  }
  uVar2 = local_120 >> 0x20;
  local_120 = local_120 & 0xffffffff00000000;
  if ((int)uVar2 != 0) {
    local_130 = (longlong)&local_120 + 4;
    local_138 = 0;
    FUN_1411400d0(0x18,4,0,&local_128);
  }
  local_f8 = 0xffffffff;
  local_f4 = 0;
  local_100 = 0;
  if (0x80 < local_fc) {
    local_fc = 0x80;
    FUN_141151160(&local_118,0);
  }
  if (local_108 != 0) {
    FUN_1411c4430();
  }
  if (local_128 != 0) {
    FUN_1411c4430();
  }
  if (param_2 == 0) {
LAB_144e7e09e:
    lVar4 = 0;
  }
  else {
    uVar1 = *(uint *)(param_2 + 0xc);
    if ((int)uVar1 < _DAT_14891bb08) {
      plVar5 = (longlong *)
               (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
               (ulonglong)(uVar1 & 0xffff) * 0x18);
    }
    else {
      plVar5 = (longlong *)0x0;
    }
    if ((*plVar5 >> 0x20 & 0x10200000U) != 0) goto LAB_144e7e09e;
    lVar4 = FUN_144e7cee0(param_2 + 0xf8);
  }
  if ((DAT_1489189c0 != '\0') && (lVar4 != 0)) {
    thunk_FUN_14141a2b0(lVar4);
  }
  *(longlong *)(param_1 + 0x368) = lVar4;
  if (param_2 == 0) {
LAB_144e7e10f:
    *(undefined1 *)(param_1 + 0x37e) = 0;
    if (param_2 != 0) goto LAB_144e7e11b;
  }
  else {
    uVar1 = *(uint *)(param_2 + 0xc);
    if ((int)uVar1 < _DAT_14891bb08) {
      plVar5 = (longlong *)
               (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
               (ulonglong)(uVar1 & 0xffff) * 0x18);
    }
    else {
      plVar5 = (longlong *)0x0;
    }
    if (((*plVar5 >> 0x20 & 0x10200000U) != 0) || (*(char *)(param_2 + 0x120) == '\0'))
    goto LAB_144e7e10f;
    *(undefined1 *)(param_1 + 0x37e) = 1;
LAB_144e7e11b:
    uVar1 = *(uint *)(param_2 + 0xc);
    if ((int)uVar1 < _DAT_14891bb08) {
      plVar5 = (longlong *)
               (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
               (ulonglong)(uVar1 & 0xffff) * 0x18);
    }
    else {
      plVar5 = (longlong *)0x0;
    }
    if ((*plVar5 >> 0x20 & 0x10200000U) == 0) {
      uVar3 = 1;
      goto LAB_144e7e15b;
    }
  }
  uVar3 = 0;
LAB_144e7e15b:
  *(undefined8 *)(param_1 + 0x370) = 0;
  plVar5 = *(longlong **)(param_1 + 0x350);
  *(undefined1 *)(param_1 + 0x37d) = uVar3;
  *(undefined4 *)(param_1 + 0x378) = 0;
  if (plVar5 != (longlong *)0x0) {
    if ((*(longlong *)(param_1 + 0x368) == 0) || (uVar6 = 3, *(char *)(param_1 + 0x490) != '\0')) {
      uVar6 = 1;
    }
    (**(code **)(*plVar5 + 0x2b0))(plVar5,uVar6);
  }
}

