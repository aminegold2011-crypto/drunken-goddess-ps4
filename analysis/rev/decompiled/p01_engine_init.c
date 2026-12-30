// Decompiled by Ghidra headless (p01 pipeline): engine_init / p01_engine_init
// Requested address: 0x144463a20
// Function entry: 0x144463a20
// Ghidra function: FUN_144463a20  namespace: Global
// Body addresses: 2115
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined8 FUN_144463a20(longlong param_1)

{
  code *pcVar1;
  double dVar2;
  undefined4 uVar3;
  undefined4 uVar4;
  char cVar5;
  undefined8 uVar6;
  undefined8 uVar7;
  size_t sVar8;
  longlong lVar9;
  longlong *plVar10;
  undefined1 *puVar11;
  undefined8 *puVar12;
  undefined8 uVar13;
  longlong *plVar14;
  wchar_t *pwVar15;
  LARGE_INTEGER local_res8;
  undefined1 local_res10 [8];
  undefined *puVar16;
  ulonglong uVar17;
  wchar_t *local_178;
  undefined4 uStack_170;
  undefined4 uStack_16c;
  undefined1 local_158 [24];
  wchar_t *local_140;
  undefined8 local_138;
  undefined8 local_128;
  undefined8 uStack_120;
  undefined1 local_118 [8];
  undefined8 local_110;
  double local_108;
  undefined8 local_100;
  undefined8 local_f8;
  undefined8 local_f0;
  undefined8 local_e8;
  undefined8 local_e0;
  undefined4 local_d8;
  undefined4 uStack_d4;
  undefined4 uStack_d0;
  undefined4 uStack_cc;
  undefined4 local_c8;
  undefined1 local_c0 [24];
  longlong *local_a8 [2];
  longlong *local_98;
  
  FUN_14115eda0(local_c0,"FEngineLoop::Init");
  uVar7 = _DAT_148838dc0;
  uVar6 = FUN_1411e5940(&local_178);
  FUN_1412c1de0(local_a8,_DAT_1469263f0,uVar6,1,uVar7);
  FUN_1412d0400(local_a8);
  if (local_178 != (wchar_t *)0x0) {
    (**(code **)(*(longlong *)local_178 + 0x10))(local_178,&local_res8);
  }
  uVar7 = FUN_1411e5940(&local_178);
  FUN_1412c9800(local_a8,_DAT_1469263cc,uVar7);
  if (local_178 != (wchar_t *)0x0) {
    (**(code **)(*(longlong *)local_178 + 0x10))(local_178,&local_res8);
  }
  uVar4 = _DAT_146952cf4;
  uVar3 = _DAT_14692631c;
  switchD_144bb1efb::caseD_1(10,_DAT_146952cf4,_DAT_14692631c);
  FUN_14115eda0(local_158,"Create GEngine");
  uVar7 = 0;
  puVar16 = &DAT_148842f10;
  local_140 = (wchar_t *)0x0;
  local_138 = 0;
  FUN_141287620(_DAT_148838da8,L"/Script/Engine.Engine",L"GameEngine",&local_140,&DAT_148842f10);
  uStack_120 = 0;
  local_128 = 0;
  if ((int)local_138 == 0) {
    local_178 = L"";
LAB_144463b77:
    sVar8 = wcslen(local_178);
    uStack_170 = (undefined4)sVar8;
  }
  else {
    uStack_170 = 0;
    local_178 = local_140;
    if (local_140 != (wchar_t *)0x0) goto LAB_144463b77;
  }
  uVar6 = FUN_14282da60(0);
  uVar17 = 0;
  lVar9 = FUN_141500b40(uVar6,0,&local_178,&local_128,(ulonglong)puVar16 & 0xffffffff00000000,0);
  if (lVar9 == 0) {
    pwVar15 = L"";
    if ((int)local_138 != 0) {
      pwVar15 = local_140;
    }
    FUN_14125b430("D:\\build\\++UE5\\Sync\\Engine\\Source\\Runtime\\Launch\\Private\\LaunchEngineLoop.cpp"
                  ,0x12a9,"Failed to load Game Engine class \'%ls\'.",pwVar15);
  }
  local_res8.QuadPart = 0;
  uVar6 = FUN_141456240();
  _DAT_1489a1348 = (longlong *)FUN_14138b180(uVar6,lVar9,0,0,0,uVar17 & 0xffffffffffffff00,0,0);
  if (local_140 != (wchar_t *)0x0) {
    FUN_1411c4430();
  }
  switchD_1468e8979::caseD_1(local_158);
  switchD_144bb1efb::caseD_1(0xb,uVar4,uVar3);
  cVar5 = FUN_1430613b0();
  if (cVar5 != '\0') {
    plVar10 = (longlong *)FUN_14305fad0();
    (**(code **)(*plVar10 + 0x18))(plVar10);
  }
  lVar9 = FUN_143183720();
  if (lVar9 != 0) {
    uVar6 = FUN_143183720();
    FUN_143186e60(uVar6);
  }
  FUN_14115eda0(local_158,"GEngine->ParseCommandline()");
  FUN_143053de0(_DAT_1489a1348);
  switchD_1468e8979::caseD_1(local_158);
  switchD_144bb1efb::caseD_1(0xc,uVar4,uVar3);
  FUN_14115eda0(local_158,"InitTime");
  QueryPerformanceCounter(&local_res8);
  dVar2 = (double)local_res8.QuadPart * _DAT_14880ba50 + _DAT_1469263e0;
  puVar11 = (undefined1 *)FUN_141255a10();
  local_118[0] = *puVar11;
  local_110 = *(undefined8 *)(puVar11 + 8);
  local_100 = *(undefined8 *)(puVar11 + 0x18);
  local_f8 = *(undefined8 *)(puVar11 + 0x20);
  local_f0 = *(undefined8 *)(puVar11 + 0x28);
  local_e8 = *(undefined8 *)(puVar11 + 0x30);
  local_e0 = *(undefined8 *)(puVar11 + 0x38);
  local_d8 = *(undefined4 *)(puVar11 + 0x40);
  uStack_d4 = *(undefined4 *)(puVar11 + 0x44);
  uStack_d0 = *(undefined4 *)(puVar11 + 0x48);
  uStack_cc = *(undefined4 *)(puVar11 + 0x4c);
  local_c8 = *(undefined4 *)(puVar11 + 0x50);
  local_108 = dVar2;
  FUN_14125df60(local_118);
  *(undefined8 *)(param_1 + 0x28) = 0;
  *(undefined8 *)(param_1 + 0x20) = 0;
  *(undefined8 *)(param_1 + 0x18) = 0;
  QueryPerformanceCounter(&local_res8);
  *(DWORD *)(param_1 + 0x30) = local_res8.s.LowPart;
  lVar9 = FUN_141255a10();
  *(longlong *)(param_1 + 0x28) = (longlong)(*(double *)(param_1 + 0x20) / *(double *)(lVar9 + 8));
  switchD_1468e8979::caseD_1(local_158);
  uVar6 = FUN_1411e5940(&local_178);
  FUN_1412c9800(local_a8,_DAT_14694ed94,uVar6);
  if (local_178 != (wchar_t *)0x0) {
    (**(code **)(*(longlong *)local_178 + 0x10))(local_178,&local_res8);
  }
  FUN_14115eda0(local_158,"GEngine->Init");
  (**(code **)(*_DAT_1489a1348 + 0x2c0))(_DAT_1489a1348,param_1);
  switchD_1468e8979::caseD_1(local_158);
  FUN_14115eda0(local_158,"FCoreDelegates::OnPostEngineInit");
  FUN_14118e5b0(&DAT_148632510);
  uVar6 = FUN_1412ae030();
  FUN_14118e5b0(uVar6);
  switchD_1468e8979::caseD_1(local_158);
  uVar6 = FUN_1411e5940(&local_178);
  FUN_1412c9800(local_a8,_DAT_146952f20,uVar6);
  if (local_178 != (wchar_t *)0x0) {
    (**(code **)(*(longlong *)local_178 + 0x10))(local_178,&local_res8);
  }
  cVar5 = FUN_1411a9340();
  if (cVar5 != '\0') {
    FUN_14115eda0(local_158,"SessionService etc");
    if (DAT_148842df1 == '\0') {
      puVar12 = (undefined8 *)FUN_141304350(&local_res8,"SessionServices");
      uVar6 = *puVar12;
      uVar13 = thunk_FUN_1412e57a0();
      plVar10 = (longlong *)FUN_1412e66a0(uVar13,uVar6);
      plVar14 = (longlong *)(**(code **)(*plVar10 + 0x48))(plVar10,&local_178);
      plVar10 = (longlong *)(param_1 + 0x50);
      if (plVar10 != plVar14) {
        *plVar10 = *plVar14;
        *plVar14 = 0;
        FUN_1411430f0(param_1 + 0x58,plVar14 + 1);
      }
      FUN_141151540(CONCAT44(uStack_16c,uStack_170));
      if ((longlong *)*plVar10 != (longlong *)0x0) {
        (**(code **)(*(longlong *)*plVar10 + 8))();
      }
    }
    lVar9 = FUN_144d37810(0x10);
    if (lVar9 == 0) {
      uVar6 = 0;
    }
    else {
      uVar6 = FUN_142833430(lVar9);
    }
    *(undefined8 *)(param_1 + 0x40) = uVar6;
    lVar9 = FUN_144d37810(0x38);
    if (lVar9 == 0) {
      uVar6 = 0;
    }
    else {
      uVar6 = FUN_142f30ed0(lVar9);
    }
    *(undefined8 *)(param_1 + 0x48) = uVar6;
    switchD_1468e8979::caseD_1(local_158);
  }
  FUN_14115eda0(&local_178,
                "IProjectManager::Get().LoadModulesForProject(ELoadingPhase::PostEngineInit)");
  plVar10 = (longlong *)FUN_141369050();
  cVar5 = (**(code **)(*plVar10 + 0x18))(plVar10,8);
  if (cVar5 != '\0') {
    plVar10 = (longlong *)FUN_141368fd0();
    cVar5 = (**(code **)(*plVar10 + 0x20))(plVar10,8);
    if (cVar5 != '\0') {
      switchD_1468e8979::caseD_1(&local_178);
      FUN_1412b8b90();
      uVar6 = FUN_1412cdfb0();
      FUN_1412c8e20(uVar6,0);
      FUN_14115eda0(local_158,"GEngine->Start()");
      (**(code **)(*_DAT_1489a1348 + 0x2c8))();
      switchD_1468e8979::caseD_1(local_158);
      switchD_144bb1efb::caseD_1(0xd,uVar4,uVar3);
      lVar9 = FUN_143183720();
      if (lVar9 == 0) {
LAB_14446403f:
        cVar5 = FUN_1430613b0();
        if (cVar5 != '\0') {
          FUN_14115eda0(local_158,"WaitForMovieToFinish");
          plVar10 = (longlong *)FUN_14305fad0();
          (**(code **)(*plVar10 + 0x58))(plVar10,0);
          goto LAB_14446406d;
        }
      }
      else {
        uVar6 = FUN_143183720();
        cVar5 = FUN_143184710(uVar6,2);
        if (cVar5 == '\0') goto LAB_14446403f;
        FUN_14115eda0(local_158,"WaitForEngineLoadingScreenToFinish");
        uVar6 = FUN_143183720();
        FUN_143187450(uVar6,1);
        uVar6 = FUN_143183720();
        FUN_143187670(uVar6);
LAB_14446406d:
        switchD_1468e8979::caseD_1(local_158);
      }
      switchD_144bb1efb::caseD_1();
      puVar12 = (undefined8 *)FUN_141304350(local_res10,"Media");
      uVar6 = *puVar12;
      uVar13 = thunk_FUN_1412e57a0();
      plVar10 = (longlong *)FUN_1412e6680(uVar13,uVar6,0);
      if (plVar10 != (longlong *)0x0) {
        pcVar1 = *(code **)(*plVar10 + 0xd0);
        local_res8.QuadPart = FUN_144d37810(8);
        if ((undefined8 *)local_res8.QuadPart == (undefined8 *)0x0) {
          local_res8.QuadPart = 0;
        }
        else {
          *(undefined ***)local_res8.s = &PTR_FUN_147553628;
        }
        FUN_14206df60(&local_178,&local_res8);
        (*pcVar1)(plVar10,&local_178);
        FUN_141151540(CONCAT44(uStack_16c,uStack_170));
      }
      switchD_144bb1efb::caseD_1(0xe,uVar4,uVar3);
      DAT_148842e05 = 1;
      FUN_142f4dbf0(1,3);
      switchD_144bb1efb::caseD_1(0xf,uVar4,uVar3);
      puVar12 = (undefined8 *)FUN_141166460(0x20,&DAT_1488430a0);
      if (puVar12 != (undefined8 *)0x0) {
        *puVar12 = &PTR_FUN_146922b70;
        uVar6 = FUN_141168230();
        puVar12[2] = uVar6;
        *puVar12 = &PTR_FUN_146937348;
        puVar12[3] = &LAB_1444636a0;
      }
      uVar6 = FUN_1411c4820();
      FUN_1411d3be0(uVar6);
      FUN_143115170();
      FUN_14115eda0(local_158,"FCoreDelegates::OnFEngineLoopInitComplete");
      FUN_14118e5b0(&DAT_148632540);
      switchD_1468e8979::caseD_1(local_158);
      FUN_143119230();
      FUN_1412b7870(0xb);
      uVar6 = FUN_1411c4820();
      FUN_1411cac60(uVar6);
      uVar6 = FUN_1411c46d0();
      switchD_144bb1efb::caseD_1(uVar6);
      goto LAB_1444641f3;
    }
  }
  FUN_1412b7560(L"One or more modules failed PostEngineInit");
  switchD_1468e8979::caseD_1(&local_178);
  uVar7 = 1;
LAB_1444641f3:
  FUN_1412c87b0(local_a8);
  if (local_98 != (longlong *)0x0) {
    (**(code **)(*local_98 + 0x10))(local_98,&local_res8);
  }
  if (local_a8[0] != (longlong *)0x0) {
    (**(code **)(*local_a8[0] + 0x10))(local_a8[0],&local_res8);
  }
  switchD_1468e8979::caseD_1(local_c0);
  FUN_1412e6d70();
  return uVar7;
}

