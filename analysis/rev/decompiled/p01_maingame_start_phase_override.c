// Decompiled by Ghidra headless (p01 pipeline): maingame_start_phase_override / p01_maingame_start_phase_override
// Requested address: 0x144df8240
// Function entry: 0x144df8240
// Ghidra function: FUN_144df8240  namespace: Global
// Body addresses: 2436
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144df8240(longlong param_1)

{
  byte bVar1;
  bool bVar2;
  char cVar3;
  byte bVar4;
  undefined1 uVar5;
  int iVar6;
  int iVar7;
  longlong lVar8;
  longlong lVar9;
  longlong lVar10;
  undefined8 *puVar11;
  ulonglong uVar12;
  ulonglong uVar13;
  undefined4 uVar14;
  float fVar15;
  undefined1 auStack_1b8 [32];
  undefined4 local_198;
  int *local_190;
  undefined1 local_188 [8];
  longlong local_180;
  undefined4 local_178;
  undefined1 local_174;
  undefined2 local_173;
  undefined1 local_171;
  longlong local_170;
  ulonglong local_168;
  longlong local_160;
  undefined8 local_158;
  longlong local_150;
  ulonglong local_148;
  undefined8 local_138;
  undefined8 local_130;
  undefined8 local_128;
  undefined8 uStack_120;
  undefined8 local_118;
  undefined4 local_110;
  undefined4 local_10c;
  undefined4 local_108;
  undefined4 local_104;
  undefined8 local_100;
  undefined8 local_f8;
  undefined8 local_f0;
  undefined8 local_e8;
  undefined8 local_e0;
  undefined8 local_d8;
  undefined8 uStack_d0;
  undefined8 local_c8;
  undefined4 local_c0;
  undefined4 local_bc;
  undefined4 local_b8;
  undefined4 local_b4;
  undefined8 local_b0;
  undefined8 local_a8;
  undefined8 local_a0;
  undefined8 local_98;
  undefined8 local_90;
  undefined8 local_88;
  undefined8 uStack_80;
  undefined8 local_78;
  undefined4 local_70;
  undefined4 local_6c;
  undefined4 local_68;
  undefined4 local_64;
  undefined8 local_60;
  undefined8 local_58;
  undefined8 local_50;
  ulonglong local_48;
  
  local_48 = _DAT_1487eee00 ^ (ulonglong)auStack_1b8;
  if (*(char *)(param_1 + 0x58) != '\0') {
  }
  if (*(char *)(param_1 + 0x5d0) != '\0') {
  }
  lVar8 = FUN_141504aa0(param_1 + 0x5c8);
  if ((lVar8 != 0) && (*(char *)(lVar8 + 0x110) != '\x04')) {
  }
  *(undefined1 *)(param_1 + 0x66b) = 0;
  *(undefined4 *)(param_1 + 0x2d8) = 0;
  *(undefined4 *)(param_1 + 0x2e8) = 0;
  if (*(int *)(param_1 + 0x2ec) < 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x2ec);
    FUN_1411400d0(4,4,0);
  }
  *(undefined4 *)(param_1 + 0x2f0) = 0xffffffff;
  FUN_141292720(param_1 + 0x328);
  *(undefined1 *)(param_1 + 0x45a) = 0;
  *(undefined4 *)(param_1 + 0x45c) = 0xffffffff;
  if (*(char *)(param_1 + 0x459) != '\0') goto LAB_144df8600;
  lVar8 = FUN_144df1a10(param_1);
  if (lVar8 != 0) {
    if ((*(longlong *)(param_1 + 0xb8) == 0) ||
       (lVar10 = *(longlong *)(*(longlong *)(param_1 + 0xb8) + 0x340), lVar10 == 0)) {
      lVar10 = FUN_144df17e0(param_1);
      if (lVar10 == 0) {
        iVar7 = 1;
      }
      else {
        iVar7 = *(int *)(lVar10 + 0x274) + 1;
      }
      lVar10 = FUN_144df17e0(param_1);
      if ((lVar10 == 0) || (lVar9 = FUN_144e0a880(lVar10), lVar9 == 0)) {
        uVar14 = 0xc;
      }
      else {
        lVar10 = FUN_144e0ab30(lVar10);
        lVar9 = FUN_144de6b00(lVar9,iVar7);
        fVar15 = *(float *)(lVar10 + 0x48);
        iVar7 = *(int *)(lVar9 + 8);
        iVar6 = _finite((double)fVar15);
        if ((iVar6 == 0) || (fVar15 < 0.0)) {
          fVar15 = _DAT_146926338;
        }
        lVar10 = (longlong)ROUND(((double)fVar15 + (double)fVar15) * (double)iVar7 - _DAT_146926380)
                 >> 1;
        uVar14 = (undefined4)lVar10;
        if (lVar10 < 1) {
          uVar14 = 1;
        }
      }
    }
    else {
      uVar14 = *(undefined4 *)(lVar10 + 300);
    }
    cVar3 = FUN_144e35b20(lVar8);
    *(char *)(param_1 + 0x45a) = cVar3;
    if (cVar3 != '\0') {
      *(undefined4 *)(param_1 + 0x45c) = uVar14;
    }
    cVar3 = FUN_144e2e9b0(lVar8);
    if (((cVar3 != '\0') && (lVar8 = FUN_144e03a70(), lVar8 != 0)) &&
       (*(longlong *)(lVar8 + 0x138) != 0)) {
      lVar10 = FUN_1414ae5b0(lVar8 + 0x130);
      if (lVar10 == 0) {
        if (*(longlong *)(lVar8 + 0x138) == 0) goto LAB_144df85dc;
        FUN_1414d5a90(lVar8 + 0x138,0,0);
        lVar10 = FUN_1414ae5b0(lVar8 + 0x130);
      }
      if (lVar10 != 0) {
        lVar8 = FUN_14447c650(0);
        if ((*(int *)(lVar8 + 0x38) <= *(int *)(*(longlong *)(lVar10 + 0x10) + 0x38)) &&
           (*(longlong *)
             (*(longlong *)(*(longlong *)(lVar10 + 0x10) + 0x30) +
             (longlong)*(int *)(lVar8 + 0x38) * 8) == lVar8 + 0x30)) {
          *(undefined1 *)(param_1 + 0x5d0) = 1;
          local_100 = 0;
          local_128 = 0;
          uStack_120 = 0;
          local_f0 = 0;
          local_d8 = 0;
          uStack_d0 = 0;
          local_b0 = 0;
          local_a0 = 0;
          local_88 = 0;
          uStack_80 = 0;
          local_60 = 0;
          local_50 = 0;
          local_138 = 0;
          local_130 = 0;
          local_118 = 0;
          local_110 = 0;
          local_10c = 0x80;
          local_108 = 0xffffffff;
          local_104 = 0;
          local_f8 = 0;
          local_e8 = 0;
          local_e0 = 0;
          local_c8 = 0;
          local_c0 = 0;
          local_bc = 0x80;
          local_b8 = 0xffffffff;
          local_b4 = 0;
          local_a8 = 0;
          local_98 = 0;
          local_90 = 0;
          local_78 = 0;
          local_70 = 0;
          local_6c = 0x80;
          local_68 = 0xffffffff;
          local_64 = 0;
          local_58 = 0;
          local_180 = FUN_14448bba0(param_1,lVar10,0,&local_138);
          if ((DAT_1489189c0 != '\0') && (local_180 != 0)) {
            thunk_FUN_14141a2b0(local_180);
          }
          FUN_141502df0(param_1 + 0x5c8,&local_180);
          FUN_14447ea20(&local_138);
          *(undefined1 *)(param_1 + 0x5d0) = 0;
          cVar3 = FUN_141505fd0(param_1 + 0x5c8);
          if (cVar3 != '\0') {
          }
        }
      }
    }
  }
LAB_144df85dc:
  lVar8 = FUN_144df17e0(param_1);
  if (lVar8 != 0) {
    bVar1 = *(byte *)(param_1 + 0x45a);
    bVar4 = FUN_144e09330(lVar8);
    *(byte *)(param_1 + 0x45a) = bVar4 | bVar1;
  }
LAB_144df8600:
  FUN_144df2400(param_1);
  if (*(char *)(param_1 + 0x459) == '\0') {
    lVar8 = FUN_144df17e0(param_1);
    if (lVar8 != 0) {
      FUN_144e06a30(lVar8);
    }
    if (*(char *)(param_1 + 0x459) == '\0') {
      *(undefined4 *)(param_1 + 0x644) = 0;
      if ((*(longlong *)(param_1 + 0xb8) != 0) &&
         (lVar8 = *(longlong *)(*(longlong *)(param_1 + 0xb8) + 0x340), lVar8 != 0)) {
        FUN_144dab010(lVar8,0,0);
      }
    }
  }
  FUN_144df8000(param_1);
  *(undefined1 *)(param_1 + 0x378) = 0;
  *(undefined4 *)(param_1 + 0x398) = 0x3f800000;
  *(undefined4 *)(param_1 + 0x3a0) = 0x3f800000;
  *(undefined4 *)(param_1 + 0x39c) = 0x3f800000;
  local_173 = 0;
  local_171 = 0;
  local_178 = 0x3f800000;
  local_174 = 0;
  local_170 = 0;
  local_168 = 0;
  local_160 = 0;
  local_158 = 0;
  local_150 = 0;
  local_148 = 0;
  FUN_144dea530(param_1 + 0x3a8,&local_178);
  lVar8 = local_150;
  FUN_14447db50(local_150,local_148 & 0xffffffff);
  if (lVar8 != 0) {
    FUN_1411c4430(lVar8);
  }
  if (local_160 != 0) {
    FUN_1411c4430();
  }
  lVar8 = local_170;
  FUN_144cee7c0(local_170,local_168 & 0xffffffff);
  if (lVar8 != 0) {
    FUN_1411c4430(lVar8);
  }
  *(undefined8 *)(param_1 + 0x3e0) = 0;
  *(undefined8 *)(param_1 + 1000) = 0;
  *(undefined4 *)(param_1 + 0x3f0) = 0;
  *(undefined8 *)(param_1 + 0x460) = 0;
  *(undefined8 *)(param_1 + 0x63c) = 0;
  *(undefined4 *)(param_1 + 0x638) = 1;
  *(undefined4 *)(param_1 + 0x634) = 0;
  *(undefined4 *)(param_1 + 0x400) = 0;
  if (*(int *)(param_1 + 0x404) != 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x404);
    FUN_1411400d0(8,8,0);
  }
  lVar8 = param_1 + 0x408;
  bVar2 = 1 < *(int *)(param_1 + 0x450);
  if (!bVar2) {
    FUN_141432a10(lVar8);
  }
  *(undefined4 *)(param_1 + 0x410) = 0;
  if (*(int *)(param_1 + 0x414) != 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x414);
    FUN_1411400d0(0xc,4,0,lVar8);
  }
  *(undefined4 *)(param_1 + 0x438) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x43c) = 0;
  *(undefined4 *)(param_1 + 0x430) = 0;
  if ((*(int *)(param_1 + 0x434) < 0) || (0x80 < *(int *)(param_1 + 0x434))) {
    *(undefined4 *)(param_1 + 0x434) = 0x80;
    FUN_141151160(param_1 + 0x418,0);
  }
  if (bVar2) {
    *(undefined4 *)(param_1 + 0x450) = 1;
    FUN_1412900a0(lVar8);
  }
  iVar7 = *(int *)(param_1 + 0x48c);
  *(undefined4 *)(param_1 + 0x48c) = 0xffffffff;
  if (iVar7 != -1) {
    FUN_142302eb0(param_1 + 0x468,local_188);
  }
  FUN_144df5da0(param_1);
  FUN_144deda10(param_1);
  FUN_144ded950(param_1);
  if ((*(char *)(param_1 + 0x459) == '\0') && (lVar8 = FUN_144df17e0(param_1), lVar8 != 0)) {
    if (*(char *)(lVar8 + 0x1b5) == '\0') {
      FUN_144e0ffa0(lVar8);
    }
    FUN_144e08260(lVar8);
    *(undefined1 *)(lVar8 + 0x1b5) = 0;
  }
  lVar8 = param_1 + 0x128;
  bVar2 = 1 < *(int *)(param_1 + 0x170);
  if (!bVar2) {
    FUN_141432a10(lVar8);
  }
  *(undefined4 *)(param_1 + 0x130) = 0;
  if (*(int *)(param_1 + 0x134) != 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x134);
    FUN_1411400d0(0xc,4,0,lVar8);
  }
  *(undefined4 *)(param_1 + 0x158) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x15c) = 0;
  *(undefined4 *)(param_1 + 0x150) = 0;
  if ((*(int *)(param_1 + 0x154) < 0) || (0x80 < *(int *)(param_1 + 0x154))) {
    *(undefined4 *)(param_1 + 0x154) = 0x80;
    FUN_141151160(param_1 + 0x138,0);
  }
  if (bVar2) {
    *(undefined4 *)(param_1 + 0x170) = 1;
    FUN_1412900a0(lVar8);
  }
  lVar8 = param_1 + 0x178;
  bVar2 = 1 < *(int *)(param_1 + 0x1c0);
  if (!bVar2) {
    FUN_14117d500(lVar8);
  }
  *(undefined4 *)(param_1 + 0x180) = 0;
  if (*(int *)(param_1 + 0x184) != 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x184);
    FUN_1411400d0(0x10,4,0,lVar8);
  }
  *(undefined4 *)(param_1 + 0x1a8) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x1ac) = 0;
  *(undefined4 *)(param_1 + 0x1a0) = 0;
  if ((*(int *)(param_1 + 0x1a4) < 0) || (0x80 < *(int *)(param_1 + 0x1a4))) {
    *(undefined4 *)(param_1 + 0x1a4) = 0x80;
    FUN_141151160(param_1 + 0x188,0);
  }
  if (bVar2) {
    *(undefined4 *)(param_1 + 0x1c0) = 1;
    FUN_141176410(lVar8);
  }
  FUN_144df5cd0(param_1);
  cVar3 = *(char *)(param_1 + 0x459);
  lVar8 = FUN_144df17e0(param_1);
  *(undefined1 *)(param_1 + 0x669) = 0;
  *(char *)(param_1 + 0x66a) = cVar3;
  if (cVar3 == '\0') {
    if (((*(char *)(param_1 + 0x458) == '\0') && (lVar8 != 0)) &&
       (cVar3 = FUN_144e0c2a0(lVar8), cVar3 != '\0')) {
      uVar5 = 1;
    }
    else {
      uVar5 = 0;
    }
    *(undefined1 *)(param_1 + 0x668) = uVar5;
  }
  FUN_144dedb30(param_1);
  *(undefined4 *)(param_1 + 0x208) = 0;
  if (*(int *)(param_1 + 0x20c) != 0) {
    local_198 = 0;
    local_190 = (int *)(param_1 + 0x20c);
    FUN_1411400d0(8,8,0);
  }
  FUN_144df5b30(param_1);
  FUN_144df5a90(param_1);
  *(undefined8 *)(param_1 + 0x698) = 0;
  *(undefined8 *)(param_1 + 0x6a0) = 0;
  *(undefined4 *)(param_1 + 0x66c) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x670) = 0;
  *(undefined4 *)(param_1 + 0x674) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x678) = 0;
  *(undefined1 *)(param_1 + 0x6b0) = 0;
  *(undefined1 *)(param_1 + 0x6a8) = 0;
  *(undefined4 *)(param_1 + 0x6ac) = 0xffffffff;
  *(undefined4 *)(param_1 + 0x6b4) = 0xffffffff;
  if (*(char *)(param_1 + 0x459) == '\0') {
    FUN_144debb90(param_1);
  }
  else {
    lVar8 = FUN_144df1a10();
    if (lVar8 != 0) {
      *(float *)(param_1 + 0x398) = *(float *)(lVar8 + 0x2c0) * *(float *)(param_1 + 0x398);
    }
    lVar8 = FUN_144df17e0(param_1);
    if (lVar8 != 0) {
      FUN_144e0bd50(lVar8);
    }
  }
  if (((*(longlong *)(param_1 + 0xb0) != 0) &&
      (*(longlong *)(*(longlong *)(param_1 + 0xb0) + 0x340) != 0)) &&
     (lVar8 = FUN_144df17e0(param_1), lVar8 != 0)) {
    iVar7 = thunk_FUN_144e07e80(lVar8);
    uVar12 = (longlong)iVar7 - (longlong)*(int *)(param_1 + 0x644);
    uVar13 = uVar12 & 0xffffffff;
    if ((longlong)uVar12 < 0) {
      uVar13 = 0;
    }
    FUN_144daafa0(*(undefined8 *)(*(longlong *)(param_1 + 0xb0) + 0x340),uVar13);
  }
  cVar3 = FUN_144dd6b90(param_1);
  if ((cVar3 != '\0') && (*(char *)(param_1 + 0x459) == '\0')) {
    FUN_141292720(param_1 + 0x5d8);
    lVar8 = FUN_142f07690(param_1);
    if ((lVar8 != 0) &&
       ((lVar8 = FUN_142f07690(param_1), *(longlong *)(lVar8 + 0x228) != 0 &&
        (lVar8 = FUN_144de9ec0(), lVar8 != 0)))) {
      puVar11 = (undefined8 *)FUN_141304720(&local_180,L"MATCH_COUNT");
      FUN_144dd9de0(lVar8,*puVar11,1);
      lVar10 = FUN_144df17e0(param_1);
      if (lVar10 != 0) {
        uVar14 = *(undefined4 *)(lVar10 + 0x19c);
        puVar11 = (undefined8 *)FUN_141304720(&local_180,L"MAX_LEVEL");
        FUN_144ddb730(lVar8,*puVar11,uVar14);
      }
    }
  }
}

