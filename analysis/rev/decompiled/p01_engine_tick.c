// Decompiled by Ghidra headless (p01 pipeline): engine_tick / p01_engine_tick
// Requested address: 0x14446b0a0
// Function entry: 0x14446b0a0
// Ghidra function: FUN_14446b0a0  namespace: Global
// Body addresses: 4888
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_14446b0a0(longlong param_1)

{
  undefined **ppuVar1;
  ulonglong uVar2;
  double dVar3;
  uint uVar4;
  bool bVar5;
  float fVar6;
  char cVar7;
  char cVar8;
  uint uVar9;
  undefined8 uVar10;
  longlong *plVar11;
  code *pcVar12;
  undefined8 uVar13;
  longlong lVar14;
  undefined8 *puVar15;
  longlong lVar16;
  undefined8 *puVar17;
  longlong *plVar18;
  int iVar19;
  code *pcVar20;
  code *pcVar21;
  longlong lVar22;
  int *piVar23;
  undefined1 *puVar24;
  undefined **ppuVar25;
  int iVar26;
  uint uVar27;
  undefined1 auStack_1c8 [32];
  undefined4 local_1a8;
  undefined1 local_198;
  undefined1 local_197 [7];
  longlong local_190;
  ulonglong local_188;
  undefined8 *local_180;
  longlong local_178;
  undefined8 *local_170;
  ulonglong local_168;
  code *local_158;
  int local_150;
  uint uStack_14c;
  undefined8 uStack_148;
  undefined8 local_140;
  undefined8 uStack_138;
  code *local_130;
  byte local_128;
  undefined8 local_118;
  undefined8 uStack_110;
  undefined4 local_108;
  int iStack_104;
  uint uStack_100;
  uint uStack_fc;
  undefined8 local_f8;
  longlong *local_f0;
  int local_e8;
  uint uStack_e4;
  code *pcStack_e0;
  undefined4 local_d8;
  uint uStack_d4;
  uint uStack_d0;
  uint uStack_cc;
  code *local_b8;
  undefined4 local_b0;
  uint uStack_ac;
  undefined8 uStack_a8;
  undefined8 local_a0;
  undefined8 uStack_98;
  code *local_90;
  code *local_88 [2];
  undefined4 local_78;
  undefined4 uStack_74;
  undefined4 uStack_70;
  undefined4 uStack_6c;
  undefined8 local_68;
  code *local_60;
  byte local_58;
  ulonglong local_48;
  
  local_48 = _DAT_1487eee00 ^ (ulonglong)auStack_1c8;
  local_178 = param_1;
  FUN_1412a5880();
  uVar10 = FUN_1411c4820();
  FUN_1411ca270(uVar10);
  uVar10 = FUN_1411c46d0();
  switchD_144bb1efb::caseD_1(uVar10,0);
  FUN_1430ec8a0();
  if (DAT_1489b4bed == '\0') {
    FUN_143129300(&DAT_1486d2680);
  }
  FUN_141558ee0();
  cVar7 = FUN_1430613b0();
  if (cVar7 != '\0') {
    plVar11 = (longlong *)FUN_14305fad0();
    cVar7 = (**(code **)(*plVar11 + 0x60))(plVar11);
    if (cVar7 != '\0') {
      plVar11 = (longlong *)FUN_14305fad0();
      (**(code **)(*plVar11 + 0x68))(plVar11);
    }
  }
  uVar2 = _DAT_148842e30;
  local_168 = _DAT_148842e30;
  if (_DAT_148808418 == (longlong *)0x0) {
    FUN_1411a80a0();
  }
  (**(code **)(*_DAT_148808418 + 0x78))();
  FUN_14118e5b0(&DAT_148632618);
  uVar10 = FUN_1412cdfb0();
  FUN_1412ca9c0(uVar10,1);
  if ((((DAT_1488140b9 != '\0') && (*(ulonglong *)(param_1 + 0x28) != 0)) &&
      (*(ulonglong *)(param_1 + 0x28) < _DAT_148842e30)) ||
     ((*(double *)(param_1 + 0x20) != 0.0 &&
      (*(double *)(param_1 + 0x20) < *(double *)(param_1 + 0x18))))) {
    FUN_141328630(0,L"FEngineLoop::Tick.Benchmarking");
  }
  (**(code **)(*_DAT_1489a1348 + 0x2e8))();
  FUN_143059270(uVar2);
  local_140 = (undefined1 *)uVar2;
  local_130 = (code *)0x0;
  uStack_148 = &PTR_caseD_6_14692aa40;
  local_158 = (code *)&LAB_1444624f0;
  FUN_144460740(&local_158);
  if (local_158 != (code *)0x0) {
    pcVar12 = (code *)&uStack_148;
    if (local_130 != (code *)0x0) {
      pcVar12 = local_130;
    }
    (**(code **)(*(longlong *)pcVar12 + 0x10))();
  }
  plVar11 = (longlong *)FUN_1428490d0();
  pcVar12 = (code *)(**(code **)(*plVar11 + 0xd0))(plVar11);
  iVar26 = *(int *)(pcVar12 + 0x28);
  iVar19 = 0;
  local_118 = (code *)0x100000000;
  ppuVar1 = (undefined **)(pcVar12 + 0x10);
  iStack_104 = 0;
  uStack_100 = 0;
  if (iVar26 != 0) {
    ppuVar25 = *(undefined ***)(pcVar12 + 0x20);
    if (*(undefined ***)(pcVar12 + 0x20) == (undefined **)0x0) {
      ppuVar25 = ppuVar1;
    }
    uVar9 = *(uint *)ppuVar25;
    uStack_100 = 0;
    while (uVar9 == 0) {
      uStack_100 = uStack_100 + 0x20;
      lVar22 = (longlong)iVar19;
      iVar19 = iVar19 + 1;
      local_118._4_4_ = (uint)((ulonglong)local_118 >> 0x20);
      local_118 = (code *)CONCAT44(local_118._4_4_,iVar19);
      if ((int)(iVar26 + -1 + (iVar26 + -1 >> 0x1f & 0x1fU)) >> 5 < iVar19) goto LAB_14446b2e8;
      uVar9 = *(uint *)((longlong)ppuVar25 + lVar22 * 4 + 4);
    }
    uVar9 = ~(uVar9 - 1) & uVar9;
    local_118 = (code *)CONCAT44(uVar9,(undefined4)local_118);
    uVar2 = (ulonglong)uVar9 * 2 + 1;
    lVar22 = 0x3f;
    if (uVar2 != 0) {
      for (; uVar2 >> lVar22 == 0; lVar22 = lVar22 + -1) {
      }
    }
    iStack_104 = uStack_100 + -1 + (int)lVar22;
    if (iVar26 < iStack_104) {
LAB_14446b2e8:
      iStack_104 = iVar26;
    }
  }
  local_108 = 0xffffffff;
  uVar9 = *(uint *)(pcVar12 + 0x28);
  local_a0 = CONCAT44(iStack_104,0xffffffff);
  uStack_98 = CONCAT44(uStack_fc,uStack_100);
  uStack_100 = -1 << ((byte)uVar9 & 0x1f);
  uVar4 = *(uint *)(pcVar12 + 0x28);
  uVar27 = uVar9 & 0xffffffe0;
  iVar26 = (int)uVar9 >> 5;
  local_b0 = (undefined4)local_118;
  uStack_ac = local_118._4_4_;
  if (uVar9 != uVar4) {
    ppuVar25 = ppuVar1;
    if (*(undefined ***)(pcVar12 + 0x20) != (undefined **)0x0) {
      ppuVar25 = *(undefined ***)(pcVar12 + 0x20);
    }
    uVar9 = uStack_100 & *(uint *)((longlong)ppuVar25 + (longlong)iVar26 * 4);
    while (uVar9 == 0) {
      iVar26 = iVar26 + 1;
      uVar27 = uVar27 + 0x20;
      uVar9 = uVar4;
      if ((int)(((int)(uVar4 - 1) >> 0x1f & 0x1fU) + (uVar4 - 1)) >> 5 < iVar26) goto LAB_14446b394;
      uStack_100 = 0xffffffff;
      uVar9 = *(uint *)((longlong)ppuVar25 + (longlong)iVar26 * 4);
    }
    uVar2 = (ulonglong)(~(uVar9 - 1) & uVar9) * 2 + 1;
    lVar22 = 0x3f;
    if (uVar2 != 0) {
      for (; uVar2 >> lVar22 == 0; lVar22 = lVar22 + -1) {
      }
    }
    uVar9 = (int)lVar22 + -1 + uVar27;
    if ((int)uVar4 < (int)uVar9) {
      uVar9 = uVar4;
    }
  }
LAB_14446b394:
  uStack_110 = ppuVar1;
  uStack_fc = uVar9;
  local_b8 = pcVar12;
  uStack_a8 = ppuVar1;
  local_90 = pcVar12;
  while( true ) {
    piVar23 = (int *)0x0;
    if (((local_a0._4_4_ == uVar9) && (uStack_a8 == ppuVar1)) && (local_b8 == pcVar12)) break;
    local_f0 = (longlong *)0x0;
    local_108 = 0x4692aa40;
    iStack_104 = 1;
    local_118 = (code *)&LAB_144462500;
    uVar10 = *(undefined8 *)(*(longlong *)local_b8 + (longlong)(int)local_a0._4_4_ * 0x10);
    uStack_100 = (uint)uVar10;
    uStack_fc = (uint)((ulonglong)uVar10 >> 0x20);
    lVar22 = FUN_1430e4720();
    if (lVar22 == 0) {
      cVar7 = FUN_1411cd310();
      if ((cVar7 == '\0') && ((DAT_1489b4bec != '\0' || (cVar7 = FUN_1411cd1c0(), cVar7 == '\0'))))
      {
        if (DAT_1489b4c28 == '\0') {
          local_180 = (undefined8 *)0x0;
          FUN_1424bb7c0(&local_180,&local_170,&local_118,&PTR_u_FScene_StartFrame_148707928);
          if (local_170 != (undefined8 *)0x0) {
            LOCK();
            piVar23 = (int *)(local_170 + 4);
            iVar26 = *piVar23;
            *piVar23 = *piVar23 + -1;
            UNLOCK();
            if (iVar26 == 1) {
              (**(code **)*local_170)(local_170,1);
            }
          }
        }
        else {
          FUN_1430e29b0(&DAT_1489b4618,&local_118);
        }
      }
      else {
        uVar10 = FUN_1430e46a0();
        pcVar20 = local_118;
        plVar11 = (longlong *)&local_108;
        if (local_f0 != (longlong *)0x0) {
          plVar11 = local_f0;
        }
        uVar13 = (**(code **)(*plVar11 + 8))();
        (*pcVar20)(uVar13,uVar10);
      }
    }
    else {
      if ((*(byte *)(lVar22 + 0x4d) & 1) == 0) {
        FUN_1430e9140(lVar22);
      }
      local_158 = local_118;
      local_130 = (code *)local_f0;
      local_118 = (code *)0x0;
      local_f0 = (longlong *)0x0;
      uStack_148 = (undefined **)CONCAT44(iStack_104,local_108);
      local_140 = (undefined1 *)CONCAT44(uStack_fc,uStack_100);
      uStack_138 = local_f8;
      local_128 = 2;
      FUN_1430e23d0((longlong)(*(int *)(lVar22 + 0x30) + -1) * 0x20 + *(longlong *)(lVar22 + 0x28),
                    &local_158);
      if ((code *)(&PTR_FUN_146dbad78)[local_128] == FUN_1418df1a0) {
        if (local_158 != (code *)0x0) {
          pcVar20 = (code *)&uStack_148;
          if (local_130 != (code *)0x0) {
            pcVar20 = local_130;
          }
          (**(code **)(*(longlong *)pcVar20 + 0x10))();
        }
      }
      else {
        (*(code *)(&PTR_FUN_146dbad78)[local_128])(&local_158);
      }
    }
    if (local_118 != (code *)0x0) {
      plVar11 = (longlong *)&local_108;
      if (local_f0 != (longlong *)0x0) {
        plVar11 = local_f0;
      }
      (**(code **)(*plVar11 + 0x10))();
    }
    local_a0 = CONCAT44(local_a0._4_4_,(uint)local_a0 & ~uStack_ac);
    FUN_141149f80(&local_b0);
  }
  FUN_1430f1610();
  lVar22 = local_178;
  if (((longlong *)_DAT_1489a1348[0x1af] != (longlong *)0x0) &&
     (lVar14 = (**(code **)(*(longlong *)_DAT_1489a1348[0x1af] + 0x170))(), lVar14 != 0)) {
    uVar10 = (**(code **)(*(longlong *)_DAT_1489a1348[0x1af] + 0x170))();
    cVar7 = FUN_1429fc640(uVar10);
    if (cVar7 != '\0') {
      FUN_143046d40(_DAT_1489a1348,0);
    }
  }
  FUN_141255a10();
  FUN_1425d2b60(_DAT_1489a1348);
  FUN_1413c4d30();
  (**(code **)(*_DAT_148842e50 + 0xa0))();
  local_118 = (code *)0x0;
  uStack_110 = (undefined **)((ulonglong)uStack_110 & 0xffffffff00000000);
  puVar15 = (undefined8 *)FUN_141166460(0x20,&local_118);
  if (puVar15 != (undefined8 *)0x0) {
    *puVar15 = &PTR_FUN_146922b70;
    uVar10 = FUN_141168230();
    puVar15[2] = uVar10;
    *puVar15 = &PTR_FUN_1475556d0;
    puVar15[3] = FUN_1430dc610;
  }
  switchD_144bb1efb::caseD_1(0,&local_118);
  if ((int)uStack_110 == 0) {
LAB_14446b699:
    if (local_118 != (code *)0x0) {
      FUN_1411c4430();
    }
  }
  else if (local_118 != (code *)0x0) {
    (*(code *)**(undefined8 **)local_118)(local_118,0);
    FUN_141179050(&local_118,0,0,0x10);
    uStack_110 = (undefined **)((ulonglong)uStack_110 & 0xffffffff00000000);
    goto LAB_14446b699;
  }
  FUN_1430410b0();
  local_130 = (code *)0x0;
  uStack_148 = &PTR_caseD_6_14692aa80;
  local_140 = &LAB_144460630;
  local_158 = (code *)&LAB_1416713c0;
  FUN_144460e80(&local_158);
  if (local_158 != (code *)0x0) {
    pcVar12 = (code *)&uStack_148;
    if (local_130 != (code *)0x0) {
      pcVar12 = local_130;
    }
    (**(code **)(*(longlong *)pcVar12 + 0x10))();
  }
  if (DAT_148842dd8 == '\0') {
    FUN_143058b20(local_168);
    FUN_1415ca060(1);
  }
  if ((*(int *)(*(longlong *)((longlong)ThreadLocalStoragePointer + (ulonglong)__tls_index * 8) +
               0x132c) < _DAT_148ad1838) && (FUN_1467caa68(&DAT_148ad1838), _DAT_148ad1838 == -1)) {
    if (_DAT_148808418 == (longlong *)0x0) {
      FUN_1411a80a0();
    }
    plVar11 = (longlong *)
              (**(code **)(*_DAT_148808418 + 0xe0))(_DAT_148808418,L"t.IdleWhenNotForeground",1);
    if (plVar11 != (longlong *)0x0) {
      piVar23 = (int *)(**(code **)(*plVar11 + 0x68))(plVar11);
    }
    _DAT_148ad1830 = piVar23;
    _Init_thread_footer(&DAT_148ad1838);
  }
  cVar7 = '\0';
  if ((*_DAT_148ad1830 != 0) && (cVar8 = FUN_141257260(), cVar8 == '\0')) {
    cVar7 = '\x01';
    plVar18 = (longlong *)_DAT_1489a1348[0x256];
    plVar11 = plVar18 + (int)_DAT_1489a1348[599];
    for (; plVar18 != plVar11; plVar18 = plVar18 + 1) {
      cVar8 = FUN_142fa5170(*(undefined8 *)(*plVar18 + 0x2c0));
      if (cVar8 == '\0') {
        cVar7 = '\0';
        goto LAB_14446b79d;
      }
    }
    FUN_14132a630(_DAT_146952cf4);
  }
LAB_14446b79d:
  lVar14 = _DAT_14899e630;
  if (_DAT_1489a0730 != 0.0) {
    if (_DAT_14899e630 != 0) {
      lVar16 = FUN_142fb1980(_DAT_14899e630,0,1);
      fVar6 = _DAT_1489a0730;
      if (_DAT_1489a0730 != *(float *)(lVar16 + 800)) {
        lVar14 = FUN_142fb1980(lVar14,0,1);
        *(float *)(lVar14 + 800) = fVar6;
      }
    }
    _DAT_1489a0730 = 0.0;
  }
  uVar10 = FUN_1411c4810();
  FUN_1411d5480(uVar10);
  FUN_14118e5b0(&DAT_148632630);
  lVar14 = _DAT_148946490;
  if ((_DAT_148946490 != 0) && (cVar7 == '\0')) {
    FUN_14178d490(_DAT_148946490);
    FUN_1417802c0(lVar14);
  }
  pcVar12 = *(code **)(*_DAT_1489a1348 + 0x2e0);
  lVar14 = FUN_141255a10();
  (*pcVar12)(_DAT_1489a1348,(float)*(double *)(lVar14 + 0x20),cVar7);
  lVar14 = FUN_143183720();
  if (lVar14 == 0) {
    cVar8 = FUN_1430613b0();
    if (cVar8 != '\0') {
      plVar11 = (longlong *)FUN_14305fad0();
      (**(code **)(*plVar11 + 0x58))(plVar11,1);
    }
  }
  else {
    uVar10 = FUN_143183720();
    cVar8 = FUN_1431847e0(uVar10,2);
    if (cVar8 != '\0') {
      uVar10 = FUN_143183720();
      cVar8 = FUN_143184710(uVar10,2);
      if (cVar8 != '\0') {
        uVar10 = FUN_143183720();
        FUN_143187670(uVar10);
      }
      plVar11 = _DAT_1489a1348;
      if (_DAT_1489a1348 != (longlong *)0x0) {
        lVar16 = FUN_14282da60(0);
        lVar14 = plVar11[2];
        if ((*(int *)(lVar16 + 0x38) <= *(int *)(lVar14 + 0x38)) &&
           (*(longlong *)(*(longlong *)(lVar14 + 0x30) + (longlong)*(int *)(lVar16 + 0x38) * 8) ==
            lVar16 + 0x30)) {
          FUN_142858c20(plVar11);
        }
      }
    }
    cVar8 = FUN_1430613b0();
    if (cVar8 != '\0') {
      plVar11 = (longlong *)FUN_14305fad0();
      cVar8 = (**(code **)(*plVar11 + 0x68))(plVar11);
      if ((cVar8 == '\0') && (lVar14 = *(longlong *)(_DAT_148946490 + 0x60), lVar14 != 0)) {
        plVar11 = (longlong *)FUN_14305fad0();
        pcVar12 = *(code **)(*plVar11 + 8);
        uVar10 = FUN_143183720();
        uVar10 = FUN_143183c90(uVar10,&local_e8);
        (*pcVar12)(plVar11,lVar14,uVar10);
      }
    }
    FUN_143182d20();
  }
  uVar10 = FUN_142532b70();
  FUN_142540700(uVar10,1);
  FUN_141558ee0();
  if ((_DAT_148946490 != 0) && (cVar7 == '\0')) {
    FUN_14446ab10(lVar22);
    FUN_14179ea60(_DAT_148946490,2);
  }
  puVar24 = (undefined1 *)0x0;
  puVar15 = (undefined8 *)0x0;
  local_180 = (undefined8 *)0x0;
  plVar11 = (longlong *)0x0;
  cVar8 = (**(code **)(*_DAT_1489a1348 + 0x538))();
  if ((((longlong *)_DAT_1489a1348[0x1af] == (longlong *)0x0) ||
      (lVar22 = (**(code **)(*(longlong *)_DAT_1489a1348[0x1af] + 0x170))(), lVar22 == 0)) ||
     (puVar24 = *(undefined1 **)(lVar22 + 0x140), puVar24 == (undefined1 *)0x0)) {
LAB_14446ba11:
    bVar5 = false;
  }
  else {
    if (_DAT_148ad1768 == (int *)0x0) {
      iVar26 = (**(code **)(*_DAT_148ad1760 + 200))();
    }
    else {
      iVar26 = *_DAT_148ad1768;
    }
    if (iVar26 == 0) goto LAB_14446ba11;
    bVar5 = true;
  }
  if (cVar8 == '\0') {
LAB_14446bbcd:
    local_190 = 0;
    local_188 = 0;
    if (!bVar5) goto LAB_14446bc4d;
  }
  else {
    lVar22 = FUN_141255a10();
    dVar3 = *(double *)(lVar22 + 0x20);
    if (puVar24 == (undefined1 *)0x0) goto LAB_14446bbcd;
    cVar8 = FUN_1427f0ec0(puVar24);
    if (cVar8 == '\0') goto LAB_14446bbcd;
    plVar11 = (longlong *)FUN_141199840(0);
    puVar17 = (undefined8 *)FUN_14114e3a0(0x100,0x10);
    if (puVar17 == (undefined8 *)0x0) {
      puVar17 = (undefined8 *)0x0;
    }
    else {
      FUN_141140bd0(puVar17,0);
      *puVar17 = &PTR_FUN_1475550b8;
    }
    uStack_148 = &PTR_FUN_146956cb8;
    uStack_138 = CONCAT44(uStack_110._4_4_,(float)dVar3);
    local_158 = FUN_144462510;
    puVar17[0x18] = FUN_144462510;
    local_130 = (code *)0x0;
    puVar17[0x1d] = 0;
    local_140 = puVar24;
    FUN_14127c060(&uStack_148);
    puVar17[0x1e] = plVar11;
    if (local_158 != (code *)0x0) {
      pcVar12 = (code *)&uStack_148;
      if (local_130 != (code *)0x0) {
        pcVar12 = local_130;
      }
      (**(code **)(*(longlong *)pcVar12 + 0x10))();
    }
    uVar9 = _DAT_148ad17a8;
    if (_DAT_148ad17a0 == 0x400) {
      if (_DAT_14862c060 != 0) goto LAB_14446bb1c;
    }
    else if ((_DAT_148ad17a0 != 0x800) || (_DAT_14862c05c != 0)) {
LAB_14446bb1c:
      uVar9 = _DAT_148ad17a4 | _DAT_148ad17a0;
    }
    FUN_141312b00(uVar9 | 0xff,local_197,&local_198);
    local_1a8 = 0;
    FUN_14114bdd0(puVar17,L"GraphTask",local_197[0],local_198);
    if (puVar17 != (undefined8 *)0x0) {
      LOCK();
      *(int *)(puVar17 + 4) = *(int *)(puVar17 + 4) + 1;
      UNLOCK();
    }
    FUN_141156260(puVar17,0x100);
    puVar15 = puVar17;
    local_180 = puVar17;
    if (!bVar5) goto LAB_14446bbcd;
    (**(code **)(*plVar11 + 0x20))(plVar11,0xffffffff,0);
    FUN_1411a3ab0(plVar11);
    plVar11 = (longlong *)0x0;
    if (puVar17 == (undefined8 *)0x0) goto LAB_14446bbcd;
    puVar15 = (undefined8 *)0x0;
    local_180 = (undefined8 *)0x0;
    LOCK();
    piVar23 = (int *)(puVar17 + 4);
    iVar26 = *piVar23;
    *piVar23 = *piVar23 + -1;
    UNLOCK();
    if (iVar26 != 1) goto LAB_14446bbcd;
    (**(code **)*puVar17)(puVar17,1);
  }
  local_188 = 0;
  local_190 = 0;
  plVar18 = (longlong *)FUN_1427ee440(puVar24,&local_e8);
  if (&local_190 != plVar18) {
    FUN_144460710(local_190,local_188 & 0xffffffff);
    if (local_190 != 0) {
      FUN_1411c4430();
    }
    local_190 = *plVar18;
    *plVar18 = 0;
    local_188 = plVar18[1];
    plVar18[1] = 0;
  }
  FUN_144460710(CONCAT44(uStack_e4,local_e8),(ulonglong)pcStack_e0 & 0xffffffff);
  if (CONCAT44(uStack_e4,local_e8) != 0) {
    FUN_1411c4430();
  }
LAB_14446bc4d:
  if ((_DAT_148946490 != 0) && (cVar7 == '\0')) {
    cVar7 = (**(code **)(*_DAT_1489a1348 + 800))();
    FUN_141558f50(0);
    uVar10 = 5;
    if (cVar7 != '\0') {
      uVar10 = 1;
    }
    FUN_14179ea60(_DAT_148946490,uVar10);
    FUN_141558f50(1);
  }
  if (bVar5) {
    FUN_1427cff80(puVar24,&local_190);
  }
  if (puVar15 != (undefined8 *)0x0) {
    (**(code **)(*plVar11 + 0x20))(plVar11,0xffffffff,0);
    FUN_1411a3ab0(plVar11);
    local_180 = (undefined8 *)0x0;
    LOCK();
    piVar23 = (int *)(puVar15 + 4);
    iVar26 = *piVar23;
    *piVar23 = *piVar23 + -1;
    UNLOCK();
    if (iVar26 == 1) {
      (**(code **)*puVar15)(puVar15,1);
    }
  }
  FUN_1430f5690(&local_e8);
  if (pcStack_e0 != (code *)0x0) {
    piVar23 = (int *)(((longlong)pcStack_e0 - 8U) - (ulonglong)*(uint *)((longlong)pcStack_e0 - 8));
    LOCK();
    iVar26 = *piVar23;
    *piVar23 = *piVar23 + -1;
    UNLOCK();
    if (iVar26 == 1) {
      if (*(longlong *)(piVar23 + 0x10) - (longlong)piVar23 == 0x10000) {
        uVar10 = FUN_1412cc9d0();
        FUN_1412cbb30(uVar10,piVar23);
      }
      else {
        (**(code **)(*_DAT_148842e50 + 0x48))(_DAT_148842e50,piVar23);
      }
    }
  }
  plVar11 = (longlong *)FUN_1428490d0();
  pcVar12 = (code *)(**(code **)(*plVar11 + 0xd0))(plVar11);
  uVar9 = *(uint *)(pcVar12 + 0x28);
  uStack_148 = (undefined **)(pcVar12 + 0x10);
  local_e8 = 0;
  uStack_e4 = 1;
  uStack_d4 = 0;
  uStack_d0 = 0;
  if (uVar9 != 0) {
    pcVar20 = *(code **)(pcVar12 + 0x20);
    if (*(code **)(pcVar12 + 0x20) == (code *)0x0) {
      pcVar20 = (code *)uStack_148;
    }
    uVar4 = *(uint *)pcVar20;
    local_e8 = 0;
    uStack_d0 = 0;
    while (uVar4 == 0) {
      uStack_d0 = uStack_d0 + 0x20;
      lVar22 = (longlong)local_e8;
      local_e8 = local_e8 + 1;
      if ((int)((uVar9 - 1) + ((int)(uVar9 - 1) >> 0x1f & 0x1fU)) >> 5 < local_e8)
      goto LAB_14446be07;
      uVar4 = *(uint *)(pcVar20 + (lVar22 + 1) * 4);
    }
    uStack_e4 = ~(uVar4 - 1) & uVar4;
    uVar2 = (ulonglong)uStack_e4 * 2 + 1;
    lVar22 = 0x3f;
    if (uVar2 != 0) {
      for (; uVar2 >> lVar22 == 0; lVar22 = lVar22 + -1) {
      }
    }
    uStack_d4 = (int)lVar22 + -1 + uStack_d0;
    if ((int)uVar9 < (int)uStack_d4) {
LAB_14446be07:
      uStack_d4 = uVar9;
    }
  }
  local_d8 = 0xffffffff;
  uVar9 = *(uint *)(pcVar12 + 0x28);
  uVar4 = *(uint *)(pcVar12 + 0x28);
  local_140._0_4_ = 0xffffffff;
  local_140._4_4_ = uStack_d4;
  uStack_138 = CONCAT44(uStack_cc,uStack_d0);
  iVar26 = (int)uVar9 >> 5;
  uStack_d0 = -1 << ((byte)uVar9 & 0x1f);
  uVar27 = uVar9 & 0xffffffe0;
  local_150 = local_e8;
  uStack_14c = uStack_e4;
  if (uVar9 != uVar4) {
    pcVar20 = *(code **)(pcVar12 + 0x20);
    if (*(code **)(pcVar12 + 0x20) == (code *)0x0) {
      pcVar20 = pcVar12 + 0x10;
    }
    uVar9 = uStack_d0 & *(uint *)(pcVar20 + (longlong)iVar26 * 4);
    while (uVar9 == 0) {
      iVar26 = iVar26 + 1;
      uVar27 = uVar27 + 0x20;
      uVar9 = uVar4;
      if ((int)(((int)(uVar4 - 1) >> 0x1f & 0x1fU) + (uVar4 - 1)) >> 5 < iVar26) goto LAB_14446bebf;
      uStack_d0 = 0xffffffff;
      uVar9 = *(uint *)(pcVar20 + (longlong)iVar26 * 4);
    }
    uVar2 = (ulonglong)(~(uVar9 - 1) & uVar9) * 2 + 1;
    lVar22 = 0x3f;
    if (uVar2 != 0) {
      for (; uVar2 >> lVar22 == 0; lVar22 = lVar22 + -1) {
      }
    }
    uVar9 = (uVar27 - 1) + (int)lVar22;
    if ((int)uVar4 < (int)uVar9) {
      uVar9 = uVar4;
    }
  }
LAB_14446bebf:
  local_158 = pcVar12;
  local_130 = pcVar12;
  pcStack_e0 = (code *)uStack_148;
  uStack_cc = uVar9;
  while (((local_140._4_4_ != uVar9 || (uStack_148 != (undefined **)(pcVar12 + 0x10))) ||
         (local_158 != pcVar12))) {
    uStack_a8 = &PTR_caseD_6_14692aa40;
    local_90 = (code *)0x0;
    local_b8 = (code *)&LAB_144462580;
    local_a0 = *(undefined8 *)(*(longlong *)local_158 + (longlong)(int)local_140._4_4_ * 0x10);
    lVar22 = FUN_1430e4720();
    if (lVar22 == 0) {
      cVar7 = FUN_1411cd310();
      if ((cVar7 == '\0') && ((DAT_1489b4bec != '\0' || (cVar7 = FUN_1411cd1c0(), cVar7 == '\0'))))
      {
        if (DAT_1489b4c28 == '\0') {
          local_170 = (undefined8 *)0x0;
          FUN_1424bb7c0(&local_170,&local_e8,&local_b8,&PTR_u_FScene_EndFrame_148707908);
          puVar15 = (undefined8 *)CONCAT44(uStack_e4,local_e8);
          if (puVar15 != (undefined8 *)0x0) {
            LOCK();
            piVar23 = (int *)(puVar15 + 4);
            iVar26 = *piVar23;
            *piVar23 = *piVar23 + -1;
            UNLOCK();
            if (iVar26 == 1) {
              (**(code **)*puVar15)(puVar15,1);
            }
          }
        }
        else {
          FUN_1430e29b0(&DAT_1489b4618,&local_b8);
        }
      }
      else {
        uVar10 = FUN_1430e46a0();
        pcVar20 = local_b8;
        pcVar21 = (code *)&uStack_a8;
        if (local_90 != (code *)0x0) {
          pcVar21 = local_90;
        }
        uVar13 = (**(code **)(*(longlong *)pcVar21 + 8))();
        (*pcVar20)(uVar13,uVar10);
      }
    }
    else {
      if ((*(byte *)(lVar22 + 0x4d) & 1) == 0) {
        FUN_1430e9140(lVar22);
      }
      local_88[0] = local_b8;
      local_60 = local_90;
      local_b8 = (code *)0x0;
      local_90 = (code *)0x0;
      local_78 = (undefined4)uStack_a8;
      uStack_74 = uStack_a8._4_4_;
      uStack_70 = (uint)local_a0;
      uStack_6c = local_a0._4_4_;
      local_68 = uStack_98;
      local_58 = 2;
      FUN_1430e23d0((longlong)(*(int *)(lVar22 + 0x30) + -1) * 0x20 + *(longlong *)(lVar22 + 0x28),
                    local_88);
      if ((code *)(&PTR_FUN_146dbad78)[local_58] == FUN_1418df1a0) {
        if (local_88[0] != (code *)0x0) {
          pcVar20 = (code *)&local_78;
          if (local_60 != (code *)0x0) {
            pcVar20 = local_60;
          }
          (**(code **)(*(longlong *)pcVar20 + 0x10))();
        }
      }
      else {
        (*(code *)(&PTR_FUN_146dbad78)[local_58])(local_88);
      }
    }
    if (local_b8 != (code *)0x0) {
      pcVar20 = (code *)&uStack_a8;
      if (local_90 != (code *)0x0) {
        pcVar20 = local_90;
      }
      (**(code **)(*(longlong *)pcVar20 + 0x10))();
    }
    local_140._0_4_ = (uint)local_140 & ~uStack_14c;
    FUN_141149f80(&local_150);
  }
  lVar22 = FUN_141255a10();
  (**(code **)(*_DAT_1489c2270 + 800))(_DAT_1489c2270,(float)*(double *)(lVar22 + 0x20));
  uVar2 = local_168;
  FUN_143059190(local_168);
  puVar15 = local_180;
  if (5 < _DAT_148842e30) {
    lVar22 = FUN_141255a10();
    *(double *)(local_178 + 0x18) = *(double *)(lVar22 + 0x20) + *(double *)(local_178 + 0x18);
  }
  lVar14 = local_178;
  lVar22 = *(longlong *)(local_178 + 0x38);
  uVar10 = FUN_1430e4a70();
  *(undefined8 *)(lVar14 + 0x38) = uVar10;
  FUN_1430f6600(0);
  if (lVar22 != 0) {
    FUN_1430da030(lVar22);
    FUN_144d37880(lVar22,0x10);
  }
  FUN_141441d90();
  uVar10 = FUN_1411688d0();
  lVar22 = FUN_141255a10();
  FUN_14117c2d0(uVar10,(float)*(double *)(lVar22 + 0x20));
  uVar10 = FUN_1411c48b0();
  FUN_1411d5420(uVar10);
  FUN_14305a9f0(_DAT_1489a1348);
  FUN_141558ee0();
  if ((*(int *)(*(longlong *)((longlong)ThreadLocalStoragePointer + (ulonglong)__tls_index * 8) +
               0x132c) < _DAT_148ad1848) && (FUN_1467caa68(&DAT_148ad1848), _DAT_148ad1848 == -1)) {
    FUN_141304350(&DAT_148ad1840,"Media");
    _Init_thread_footer(&DAT_148ad1848);
  }
  uVar10 = _DAT_148ad1840;
  uVar13 = thunk_FUN_1412e57a0();
  plVar11 = (longlong *)FUN_1412e6680(uVar13,uVar10,0);
  if (plVar11 != (longlong *)0x0) {
    (**(code **)(*plVar11 + 0xe8))(plVar11);
  }
  FUN_14118e5b0(&DAT_148632648);
  _DAT_148842e30 = _DAT_148842e30 + 1;
  uStack_148 = &PTR_caseD_6_14692aa40;
  local_130 = (code *)0x0;
  local_158 = (code *)&LAB_144462590;
  local_140 = (undefined1 *)_DAT_148842e30;
  FUN_144460ae0(&local_158);
  if (local_158 != (code *)0x0) {
    pcVar12 = (code *)&uStack_148;
    if (local_130 != (code *)0x0) {
      pcVar12 = local_130;
    }
    (**(code **)(*(longlong *)pcVar12 + 0x10))();
  }
  FUN_143046d40(_DAT_1489a1348,1);
  local_130 = (code *)0x0;
  uStack_148 = &PTR_caseD_6_14692aa40;
  local_140 = (undefined1 *)uVar2;
  local_158 = (code *)&LAB_1444625a0;
  FUN_144460910(&local_158);
  if (local_158 != (code *)0x0) {
    pcVar12 = (code *)&uStack_148;
    if (local_130 != (code *)0x0) {
      pcVar12 = local_130;
    }
    (**(code **)(*(longlong *)pcVar12 + 0x10))();
  }
  FUN_14132ca60(&local_118);
  FUN_144460710(local_190,local_188 & 0xffffffff);
  if (local_190 != 0) {
    FUN_1411c4430();
  }
  if (puVar15 != (undefined8 *)0x0) {
    LOCK();
    piVar23 = (int *)(puVar15 + 4);
    iVar26 = *piVar23;
    *piVar23 = *piVar23 + -1;
    UNLOCK();
    if (iVar26 == 1) {
      (**(code **)*puVar15)(puVar15,1);
    }
  }
}

