// Decompiled by Ghidra headless (p01 pipeline): impl_calc_drink_deck_bonus / p01_impl_calc_drink_deck_bonus
// Requested address: 0x144decde0
// Function entry: 0x144decde0
// Ghidra function: FUN_144decde0  namespace: Global
// Body addresses: 1111
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144decde0(longlong param_1,int *param_2,int *param_3,int *param_4,int *param_5)

{
  longlong *plVar1;
  ulonglong uVar2;
  uint uVar3;
  uint uVar4;
  longlong lVar5;
  int *piVar6;
  int *piVar7;
  char cVar8;
  uint *puVar9;
  int iVar10;
  undefined1 *puVar11;
  int iVar12;
  longlong lVar13;
  undefined1 *puVar14;
  int iVar15;
  longlong *plVar16;
  double dVar17;
  undefined1 auVar18 [16];
  undefined1 auVar19 [16];
  float fVar20;
  float fVar21;
  undefined1 auStack_178 [32];
  undefined8 local_158;
  int local_148 [2];
  int local_140;
  uint uStack_13c;
  uint *puStack_138;
  int local_130;
  int iStack_12c;
  int iStack_128;
  undefined4 uStack_124;
  int *local_120;
  int *local_118;
  longlong local_110;
  longlong *local_108;
  int local_100;
  uint uStack_fc;
  uint *puStack_f8;
  uint local_f0;
  int iStack_ec;
  undefined8 uStack_e8;
  longlong *local_e0;
  longlong local_d8;
  int local_d0;
  undefined4 local_cc;
  uint local_c8 [4];
  uint *local_b8;
  int local_b0;
  undefined4 local_ac;
  undefined4 local_a8;
  int local_a4;
  undefined1 local_a0 [8];
  undefined1 *local_98;
  int local_90;
  ulonglong local_88;
  
  local_88 = _DAT_1487eee00 ^ (ulonglong)auStack_178;
  iVar15 = 0;
  *param_2 = 0;
  iVar10 = 0;
  *param_3 = 0;
  *param_4 = 0;
  iVar12 = 0;
  *param_5 = 0;
  lVar13 = 0;
  plVar16 = *(longlong **)(param_1 + 200);
  puVar14 = (undefined1 *)0x0;
  local_118 = param_5;
  local_d8 = 0;
  plVar1 = plVar16 + *(int *)(param_1 + 0xd0);
  local_d0 = 0;
  local_cc = 0;
  local_b8 = (uint *)0x0;
  local_b0 = 0;
  local_ac = 0x80;
  local_a8 = 0xffffffff;
  local_a4 = 0;
  local_98 = (undefined1 *)0x0;
  local_90 = 0;
  local_120 = param_4;
  local_110 = param_1;
  if (plVar16 != plVar1) {
    do {
      lVar5 = *plVar16;
      if (lVar5 != 0) {
        *param_2 = *param_2 + *(int *)(lVar5 + 0x4c);
        if (*(char *)(lVar5 + 0x48) != '\0') {
          *param_3 = *param_3 + 1;
        }
        uVar3 = *(uint *)(lVar5 + 0x4c);
        if (iVar10 != iVar12) {
          puVar11 = local_a0;
          if (puVar14 != (undefined1 *)0x0) {
            puVar11 = puVar14;
          }
          uVar4 = *(uint *)(puVar11 + (ulonglong)(iVar15 - 1U & uVar3) * 4);
          while (uVar4 != 0xffffffff) {
            puVar9 = (uint *)((longlong)(int)uVar4 * 0x10 + lVar13);
            if (*puVar9 == uVar3) {
              if (puVar9 != (uint *)0x0) goto LAB_144decf71;
              break;
            }
            uVar4 = puVar9[2];
          }
        }
        FUN_1411ede50(&local_d8,&local_140);
        puVar9 = puStack_138;
        if (puStack_138 != (undefined4 *)0x0) {
          *puStack_138 = *(undefined4 *)(lVar5 + 0x4c);
          puStack_138[1] = 0;
          puStack_138[2] = 0xffffffff;
        }
        local_148[0] = local_140;
        local_158 = 0;
        cVar8 = FUN_1419ef860(&local_d8,uVar3,puStack_138,local_148);
        lVar13 = (longlong)local_148[0];
        if (cVar8 == '\0') {
          FUN_1419ded60(&local_d8,uVar3,puVar9,local_148[0]);
        }
        puVar9 = (uint *)(lVar13 * 0x10 + local_d8);
LAB_144decf71:
        puVar9[1] = puVar9[1] + 1;
        lVar13 = local_d8;
        puVar14 = local_98;
        iVar10 = local_d0;
        iVar12 = local_a4;
        iVar15 = local_90;
      }
      plVar16 = plVar16 + 1;
    } while (plVar16 != plVar1);
  }
  iVar10 = local_b0;
  piVar7 = local_118;
  piVar6 = local_120;
  uStack_13c = 1;
  iStack_12c = 0;
  iStack_128 = 0;
  local_140 = 0;
  puStack_138 = local_c8;
  if (local_b0 != 0) {
    puVar9 = local_c8;
    if (local_b8 != (uint *)0x0) {
      puVar9 = local_b8;
    }
    uVar3 = *puVar9;
    local_140 = 0;
    iStack_128 = 0;
    while (uVar3 == 0) {
      iStack_128 = iStack_128 + 0x20;
      lVar13 = (longlong)local_140;
      local_140 = local_140 + 1;
      if ((int)(local_b0 + -1 + (local_b0 + -1 >> 0x1f & 0x1fU)) >> 5 < local_140) {
        iStack_12c = local_b0;
        goto LAB_144ded04f;
      }
      uVar3 = puVar9[lVar13 + 1];
    }
    uStack_13c = -uVar3 & uVar3;
    uVar2 = (ulonglong)uStack_13c * 2 + 1;
    lVar13 = 0x3f;
    if (uVar2 != 0) {
      for (; uVar2 >> lVar13 == 0; lVar13 = lVar13 + -1) {
      }
    }
    iStack_12c = (int)lVar13 + -1 + iStack_128;
    if (local_b0 < iStack_12c) {
      iStack_12c = local_b0;
    }
  }
LAB_144ded04f:
  local_f0 = 0xffffffff;
  iStack_ec = iStack_12c;
  uStack_e8 = CONCAT44(uStack_124,iStack_128);
  local_100 = local_140;
  uStack_fc = uStack_13c;
  local_130 = -1 << ((byte)local_b0 & 0x1f);
  local_108 = &local_d8;
  local_e0 = &local_d8;
  iStack_12c = local_b0;
  puStack_f8 = puStack_138;
  while( true ) {
    lVar13 = local_110;
    if (((iStack_ec == iVar10) && (puStack_f8 == local_c8)) && (local_108 == &local_d8)) break;
    iVar12 = *(int *)(*local_108 + 4 + (longlong)iStack_ec * 0x10);
    if (iVar12 < *piVar6) {
      iVar12 = *piVar6;
    }
    local_f0 = local_f0 & ~uStack_fc;
    *piVar6 = iVar12;
    FUN_141149f80(&local_100);
  }
  *piVar7 = *piVar7 + *param_2;
  iVar10 = *piVar7 + *param_3 * 4 + *param_3;
  *piVar7 = iVar10;
  if (*piVar6 == 2) {
    iVar10 = (int)((double)iVar10 * _DAT_1469fbcd0);
  }
  else if (*piVar6 == 3) {
    iVar10 = iVar10 * 2;
  }
  iVar12 = 0;
  if (0 < iVar10) {
    iVar12 = iVar10;
  }
  *piVar7 = iVar12;
  if (0 < iVar12) {
    fVar21 = *(float *)(local_110 + 0x398);
    iVar10 = _finite((double)fVar21);
    if ((iVar10 == 0) || (fVar21 < 0.0)) {
      fVar21 = _DAT_146926338;
    }
    fVar20 = *(float *)(lVar13 + 0x3a0);
    iVar10 = _finite((double)fVar20);
    if ((iVar10 == 0) || (fVar20 < 0.0)) {
      fVar20 = _DAT_146926338;
    }
    auVar18._0_8_ = (double)fVar20;
    auVar18._8_8_ = 0;
    auVar19._8_8_ = 0;
    auVar19._0_8_ = (double)iVar12 * (double)fVar21 * auVar18._0_8_;
    auVar19 = roundpd(auVar18,auVar19,1);
    dVar17 = auVar19._0_8_;
    if (_DAT_14695a190 <= auVar19._0_8_) {
      dVar17 = _DAT_14695a190;
    }
    if (dVar17 <= 0.0) {
      dVar17 = 0.0;
    }
    iVar12 = (int)dVar17;
  }
  *piVar7 = iVar12;
  local_90 = 0;
  if (local_98 != (undefined1 *)0x0) {
    FUN_1411c4430();
  }
  FUN_141188830(&local_d8);
}

