// Decompiled by Ghidra headless (p01 pipeline): engine_preinit_poststartup / p01_engine_preinit_poststartup
// Requested address: 0x144465c70
// Function entry: 0x144465c70
// Ghidra function: FUN_144465c70  namespace: Global
// Body addresses: 7465
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144465c70(longlong param_1)

{
  short *psVar1;
  LPCRITICAL_SECTION p_Var2;
  undefined1 uVar3;
  void *_Src;
  code *pcVar4;
  bool bVar5;
  undefined4 uVar6;
  undefined4 uVar7;
  undefined *puVar8;
  char cVar9;
  DWORD DVar10;
  int iVar11;
  undefined4 uVar12;
  int iVar13;
  uint uVar14;
  HMODULE pHVar15;
  longlong lVar16;
  HANDLE hFile;
  longlong *plVar17;
  undefined8 *puVar18;
  undefined8 uVar19;
  longlong lVar20;
  wchar_t **ppwVar21;
  size_t sVar22;
  FILE *_File;
  longlong *plVar23;
  longlong lVar24;
  longlong lVar25;
  ulonglong uVar26;
  wchar_t *pwVar27;
  wchar_t *pwVar28;
  undefined1 uVar29;
  wchar_t *pwVar30;
  undefined1 auStack_2e8 [32];
  wchar_t **local_2c8;
  ulonglong local_2c0;
  short *local_2b8;
  undefined8 local_2b0;
  char local_2a8;
  undefined1 local_2a7 [7];
  wchar_t *local_2a0;
  undefined8 local_298;
  char local_290 [8];
  wchar_t *local_288;
  ulonglong uStack_280;
  undefined1 local_278;
  undefined1 local_277;
  undefined1 local_276;
  char local_275;
  char local_274;
  longlong local_270;
  wchar_t *local_268;
  ulonglong uStack_260;
  wchar_t *local_258;
  ulonglong uStack_250;
  ulonglong local_238 [2];
  wchar_t *local_228;
  int local_220;
  undefined4 local_21c;
  undefined1 local_218 [24];
  undefined *local_200;
  undefined1 local_1f8 [24];
  undefined1 local_1e0 [24];
  undefined1 local_1c8 [144];
  undefined1 local_138 [8];
  undefined8 local_130;
  undefined8 local_128;
  undefined4 local_120;
  undefined1 local_118;
  undefined8 local_110;
  undefined8 local_108;
  undefined8 uStack_100;
  longlong local_f8;
  longlong local_e8 [3];
  longlong *local_d0;
  wchar_t *local_b8;
  undefined8 local_b0;
  wchar_t *local_a8;
  undefined4 local_a0;
  wchar_t *local_98;
  undefined4 local_90;
  undefined4 local_8c;
  undefined8 local_88;
  undefined4 local_80;
  wchar_t *local_78;
  undefined4 local_70;
  ulonglong local_68;
  
  local_68 = _DAT_1487eee00 ^ (ulonglong)auStack_2e8;
  local_238[0] = local_238[0] & 0xffffffff00000000;
  FUN_14115eda0(local_1e0,"FEngineLoop::PreInitPostStartupScreen");
  if (DAT_148842e0a != '\0') goto LAB_144466385;
  pHVar15 = GetModuleHandleW((LPCWSTR)0x0);
  lVar16 = ImageNtHeader(pHVar15);
  if (lVar16 == 0) {
    hFile = GetStdHandle(0xfffffff5);
    DVar10 = GetFileType(hFile);
    DAT_148ad16fc = DVar10 == 2;
  }
  else {
    DAT_148ad16fc = *(short *)(lVar16 + 0x5c) == 3;
  }
  local_228 = (wchar_t *)0x0;
  local_278 = *(undefined1 *)(param_1 + 0x62);
  local_220 = *(int *)(param_1 + 0x78);
  lVar16 = (longlong)local_220;
  uVar29 = *(undefined1 *)(param_1 + 0x60);
  uVar3 = *(undefined1 *)(param_1 + 0x61);
  _Src = *(void **)(param_1 + 0x70);
  local_2a8 = *(char *)(param_1 + 99);
  local_275 = *(char *)(param_1 + 0x65);
  local_290[0] = *(char *)(param_1 + 0x66);
  local_274 = *(char *)(param_1 + 0x68);
  local_2a7[0] = uVar3;
  local_276 = uVar29;
  if (local_220 == 0) {
    local_21c = 0;
  }
  else {
    local_2b8 = (short *)&local_21c;
    local_2c8 = &local_228;
    local_2c0 = CONCAT44(local_2c0._4_4_,local_220);
    FUN_14115d520(2,2,local_220,0);
    memcpy(local_228,_Src,lVar16 * 2);
  }
  pwVar30 = L"";
  if (*(int *)(param_1 + 0x88) == 0) {
    local_200 = &DAT_146922a20;
  }
  else {
    local_200 = *(undefined **)(param_1 + 0x80);
  }
  local_270 = *(longlong *)(param_1 + 0x90);
  FUN_14442e280(&local_288);
  if (DAT_148842df1 == '\0') {
    FUN_14115eda0(local_1f8,"PreInitPostStartupScreen_StartupGraphics");
    lVar16 = *(longlong *)(param_1 + 0xa0);
    uVar26 = *(ulonglong *)(param_1 + 0x98);
    if (lVar16 != 0) {
      LOCK();
      *(int *)(lVar16 + 8) = *(int *)(lVar16 + 8) + 1;
      UNLOCK();
      LOCK();
      *(int *)(lVar16 + 8) = *(int *)(lVar16 + 8) + 1;
      UNLOCK();
    }
    local_238[0] = uVar26;
    FUN_14115eda0(&local_258,"LoadModulesForProject(ELoadingPhase::PreEarlyLoadingScreen)");
    plVar17 = (longlong *)FUN_141369050();
    cVar9 = (**(code **)(*plVar17 + 0x18))(plVar17,3);
    if (cVar9 == '\0') {
LAB_144466304:
      switchD_1468e8979::caseD_1(&local_258);
      FUN_141151540(lVar16);
      FUN_141151540(lVar16);
      goto LAB_14446631d;
    }
    plVar17 = (longlong *)FUN_141368fd0();
    cVar9 = (**(code **)(*plVar17 + 0x20))(plVar17,3);
    if (cVar9 == '\0') goto LAB_144466304;
    switchD_1468e8979::caseD_1(&local_258);
    if ((local_288 != (wchar_t *)0x0) &&
       (cVar9 = (**(code **)(*(longlong *)local_288 + 0x170))(), cVar9 == '\0')) {
      local_2a0 = (wchar_t *)0x0;
      local_298 = (wchar_t *)((ulonglong)local_298 & 0xffffffff00000000);
      puVar18 = (undefined8 *)FUN_141166460(0x20,&local_2a0);
      if (puVar18 != (undefined8 *)0x0) {
        *puVar18 = &PTR_FUN_146922b70;
        *(char *)((longlong)puVar18 + 10) = local_2a8;
        *(undefined1 *)((longlong)puVar18 + 0xb) = local_278;
        *(undefined1 *)(puVar18 + 1) = uVar29;
        *(undefined1 *)((longlong)puVar18 + 9) = uVar3;
        uVar19 = FUN_141168230();
        puVar18[2] = uVar19;
        *puVar18 = &PTR_FUN_147554758;
        puVar18[3] = FUN_144465580;
      }
      if ((int)local_298 != 0) {
        if (local_2a0 == (wchar_t *)0x0) {
LAB_144465fbf:
          if (((int)local_298 == 0) || (local_2a0 == (wchar_t *)0x0)) goto LAB_144465fed;
          (*(code *)**(undefined8 **)local_2a0)(local_2a0,0);
          FUN_141179050(&local_2a0,0,0,0x10);
        }
        else {
          cVar9 = (**(code **)(*(longlong *)local_2a0 + 0x30))();
          if (cVar9 == '\0') {
            goto LAB_144465fbf;
          }
          FUN_141163240(&DAT_1487071d0,1);
          if (((int)local_298 != 0) && (local_2a0 != (wchar_t *)0x0)) {
            (**(code **)(*(longlong *)local_2a0 + 0x38))(local_2a0,&local_268);
          }
          if (_DAT_1487071d8 == _DAT_1487071dc) {
            _DAT_1487071d8 = FUN_14113f360(0x810,&DAT_1487071d0,&DAT_1487071dc);
          }
          lVar20 = _DAT_1487071d0;
          lVar24 = (longlong)_DAT_1487071d8;
          _DAT_1487071d8 = _DAT_1487071d8 + 1;
          *(undefined8 *)(_DAT_1487071d0 + lVar24 * 0x10) = 0;
          *(undefined4 *)(lVar20 + 8 + lVar24 * 0x10) = 0;
          *(wchar_t **)(lVar20 + lVar24 * 0x10) = local_2a0;
          local_2a0 = (wchar_t *)0x0;
          *(int *)(lVar20 + 8 + lVar24 * 0x10) = (int)local_298;
        }
        local_298 = (wchar_t *)((ulonglong)local_298 & 0xffffffff00000000);
      }
LAB_144465fed:
      if (local_2a0 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      uVar26 = local_238[0];
    }
    bVar5 = false;
    FUN_14129ff70(&local_277,L"Play Preload Screen");
    FUN_14115eda0(local_218,"PlayFirstPreLoadScreen");
    lVar20 = FUN_143183720();
    if (lVar20 != 0) {
      FUN_14115eda0(&local_258,"PlayFirstPreLoadScreen - FPreLoadScreenManager::Get()->Initialize");
      uVar19 = FUN_143183720();
      FUN_143184880(uVar19,uVar26);
      uVar19 = FUN_143183720();
      cVar9 = FUN_1431847e0(uVar19,1);
      if (cVar9 == '\0') {
        uVar19 = FUN_143183720();
        cVar9 = FUN_1431847e0(uVar19,2);
        if (cVar9 != '\0') goto LAB_144466078;
      }
      else {
LAB_144466078:
        bVar5 = true;
      }
      uVar19 = FUN_143183720();
      cVar9 = FUN_1431847e0(uVar19,1);
      if (cVar9 != '\0') {
        lVar20 = FUN_143183720();
        local_2a0 = (wchar_t *)0x0;
        local_298 = (wchar_t *)((ulonglong)local_298 & 0xffffffff00000000);
        puVar18 = (undefined8 *)FUN_141166460(0x20,&local_2a0);
        if (puVar18 != (undefined8 *)0x0) {
          *puVar18 = &PTR_FUN_146922b70;
          uVar19 = FUN_141168230();
          puVar18[2] = uVar19;
          *puVar18 = &PTR_FUN_1470616c0;
        }
        if ((int)local_298 != 0) {
          if (local_2a0 == (wchar_t *)0x0) {
LAB_14446616c:
            if (((int)local_298 == 0) || (local_2a0 == (wchar_t *)0x0)) goto LAB_14446619a;
            (*(code *)**(undefined8 **)local_2a0)(local_2a0,0);
            FUN_141179050(&local_2a0,0,0,0x10);
          }
          else {
            cVar9 = (**(code **)(*(longlong *)local_2a0 + 0x30))();
            if (cVar9 == '\0') {
              goto LAB_14446616c;
            }
            FUN_141163240(lVar20 + 0x18,1);
            if (((int)local_298 != 0) && (local_2a0 != (wchar_t *)0x0)) {
              (**(code **)(*(longlong *)local_2a0 + 0x38))(local_2a0,&local_268);
            }
            iVar11 = *(int *)(lVar20 + 0x20);
            if (iVar11 == *(int *)(lVar20 + 0x24)) {
              iVar11 = FUN_14113f360(0x810,lVar20 + 0x18);
            }
            lVar25 = (longlong)iVar11;
            lVar24 = *(longlong *)(lVar20 + 0x18);
            *(int *)(lVar20 + 0x20) = iVar11 + 1;
            *(undefined8 *)(lVar24 + lVar25 * 0x10) = 0;
            *(undefined4 *)(lVar24 + 8 + lVar25 * 0x10) = 0;
            *(wchar_t **)(lVar24 + lVar25 * 0x10) = local_2a0;
            local_2a0 = (wchar_t *)0x0;
            *(int *)(lVar24 + 8 + lVar25 * 0x10) = (int)local_298;
          }
          local_298 = (wchar_t *)((ulonglong)local_298 & 0xffffffff00000000);
        }
LAB_14446619a:
        if (local_2a0 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        uVar19 = FUN_143183720();
        FUN_143186ef0(uVar19,1);
      }
      switchD_1468e8979::caseD_1(&local_258);
    }
    cVar9 = FUN_1430613b0();
    if ((cVar9 != '\0') && (!bVar5)) {
      FUN_14115eda0(&local_258,"GetMoviePlayer()->SetupLoadingScreenFromIni");
      plVar17 = (longlong *)FUN_14305fad0();
      (**(code **)(*plVar17 + 0x78))(plVar17);
      switchD_1468e8979::caseD_1(&local_258);
    }
    cVar9 = FUN_1430613b0();
    if (cVar9 != '\0') {
      plVar17 = (longlong *)FUN_14305fad0();
      cVar9 = (**(code **)(*plVar17 + 0x30))(plVar17);
      if (cVar9 != '\0') {
        FUN_14115eda0(&local_b8,"EarlyStartupMovie");
        plVar17 = (longlong *)FUN_14305fad0();
        pcVar4 = *(code **)(*plVar17 + 8);
        lVar20 = FUN_143183720();
        if (lVar20 == 0) {
          uStack_260 = 0;
          ppwVar21 = &local_268;
          local_2a0 = (wchar_t *)0x0;
        }
        else {
          uVar19 = FUN_143183720();
          ppwVar21 = (wchar_t **)FUN_143183c90(uVar19,&local_258);
          local_2a0 = *ppwVar21;
        }
        uVar26 = local_238[0];
        local_298 = ppwVar21[1];
        ppwVar21[1] = (wchar_t *)0x0;
        *ppwVar21 = (wchar_t *)0x0;
        (*pcVar4)(plVar17,uVar26,&local_2a0);
        if (lVar20 == 0) {
          FUN_141151540(uStack_260);
        }
        else {
          FUN_141151540(uStack_250);
        }
        plVar17 = (longlong *)FUN_14305fad0();
        (**(code **)(*plVar17 + 0x38))(plVar17);
        switchD_1468e8979::caseD_1(&local_b8);
      }
    }
    switchD_1468e8979::caseD_1(local_218);
    FUN_1412a12a0(&local_277);
    FUN_141151540(lVar16);
    FUN_141151540(lVar16);
    switchD_1468e8979::caseD_1(local_1f8);
    uVar29 = local_276;
LAB_144466404:
    if (((local_288 == (wchar_t *)0x0) ||
        (cVar9 = (**(code **)(*(longlong *)local_288 + 0x170))(), cVar9 != '\0')) ||
       (cVar9 = (**(code **)(*(longlong *)local_288 + 0x168))(), cVar9 == '\0')) {
      if (((_DAT_148843038 != 0) && (_DAT_148843030 != (longlong *)0x0)) &&
         ((cVar9 = (**(code **)(*_DAT_148843030 + 0x30))(), cVar9 != '\0' &&
          (cVar9 = switchD_1468e84b9::caseD_13(), cVar9 != '\0')))) {
        FUN_14115eda0(local_218,"MountPaksAfterEarlyStartupScreen");
        puVar18 = (undefined8 *)FUN_1412d3f50(&local_258);
        if (*(int *)(puVar18 + 1) == 0) {
          local_b8 = L"";
        }
        else {
          local_b8 = (wchar_t *)*puVar18;
        }
        uVar12 = 0;
        if (local_b8 != (wchar_t *)0x0) {
          sVar22 = wcslen(local_b8);
          uVar12 = (undefined4)sVar22;
        }
        local_b0 = CONCAT44(local_b0._4_4_,uVar12);
        local_a8 = L"InstalledContent";
        local_a0 = 0x10;
        local_98 = u_PUKEY_GODDESS_SHOT_TRICK_14874f120;
        sVar22 = wcslen(u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
        local_90 = (undefined4)sVar22;
        local_88 = L"Content";
        local_78 = L"Paks";
        local_80 = 7;
        local_70 = 4;
        FUN_1412c6290(&local_268,&local_b8,5);
        if (local_258 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        puVar18 = (undefined8 *)FUN_1412d3f50(&local_258);
        if (*(int *)(puVar18 + 1) == 0) {
          local_b8 = L"";
        }
        else {
          local_b8 = (wchar_t *)*puVar18;
        }
        uVar12 = 0;
        if (local_b8 != (wchar_t *)0x0) {
          sVar22 = wcslen(local_b8);
          uVar12 = (undefined4)sVar22;
        }
        local_b0 = CONCAT44(local_b0._4_4_,uVar12);
        local_a8 = L"InstalledContent";
        local_a0 = 0x10;
        FUN_1412c6290(local_238,&local_b8,2);
        FUN_14118aca0(local_238);
        if (local_238[0] != 0) {
          FUN_1411c4430();
        }
        if (local_258 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        local_2a0 = (wchar_t *)0x0;
        local_298 = (wchar_t *)0x0;
        iVar11 = FUN_14113f360(0x810,&local_2a0,(longlong)&local_298 + 4);
        pwVar27 = local_268;
        ppwVar21 = (wchar_t **)(local_2a0 + (longlong)iVar11 * 8);
        local_298 = (wchar_t *)CONCAT44(local_298._4_4_,iVar11 + 1);
        *ppwVar21 = (wchar_t *)0x0;
        psVar1 = (short *)((longlong)ppwVar21 + 0xc);
        lVar16 = (longlong)(int)uStack_260;
        *(int *)(ppwVar21 + 1) = (int)uStack_260;
        if ((int)uStack_260 == 0) {
          psVar1[0] = 0;
          psVar1[1] = 0;
        }
        else {
          local_2c0 = CONCAT44(local_2c0._4_4_,(int)uStack_260);
          local_2c8 = ppwVar21;
          local_2b8 = psVar1;
          FUN_14115d520(2,2,uStack_260 & 0xffffffff,0);
          memcpy(*ppwVar21,pwVar27,lVar16 * 2);
        }
        plVar17 = (longlong *)0x0;
        if (_DAT_148843038 != 0) {
          plVar17 = _DAT_148843030;
        }
        (**(code **)(*plVar17 + 0x48))(plVar17,&local_2a0);
        plVar17 = (longlong *)FUN_141368fd0();
        (**(code **)(*plVar17 + 8))(plVar17);
        plVar17 = (longlong *)FUN_141368fd0();
        (**(code **)(*plVar17 + 0x20))(plVar17,3);
        FUN_141159940(local_2a0,(ulonglong)local_298 & 0xffffffff);
        if (local_2a0 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        if (local_268 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        switchD_1468e8979::caseD_1(local_218);
      }
      FUN_144462c80(uVar29,local_2a7[0],local_278);
      if (local_2a8 != '\0') {
        FUN_14115eda0(local_218,"ReapplyCVarsFromIniAfterEarlyStartupScreen");
        FUN_1412b6ba0();
        FUN_1412a8af0();
        switchD_1468e8979::caseD_1(local_218);
      }
      FUN_14115eda0(local_218,"FShaderCodeLibrary::OpenLibrary");
      uVar19 = FUN_1412d3e10(&local_258);
      FUN_14115ec10(&local_2a0,u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
      FUN_1431137e0(&local_2a0,uVar19,0);
      if (local_2a0 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      if (local_258 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      FUN_1411950f0(&local_2a0);
      uVar26 = (ulonglong)(int)local_298;
      pwVar28 = local_2a0 + uVar26 * 8;
      pwVar27 = local_2a0;
      if (local_2a0 != pwVar28) {
        do {
          local_b8 = *(wchar_t **)pwVar27;
          local_a8 = u_PUKEY_GODDESS_SHOT_TRICK_14874f120;
          iVar11 = *(int *)(pwVar27 + 4) + -1;
          if (*(int *)(pwVar27 + 4) == 0) {
            iVar11 = 0;
          }
          local_b0 = CONCAT44(local_b0._4_4_,iVar11);
          sVar22 = wcslen(u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
          local_a0 = (undefined4)sVar22;
          local_98 = L"Content";
          local_90 = 7;
          FUN_1412c6290(local_238,&local_b8,3);
          FUN_14115ec10(&local_268,u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
          FUN_1431137e0(&local_268,local_238,0);
          if (local_268 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
          if (local_238[0] != 0) {
            FUN_1411c4430();
          }
          pwVar27 = pwVar27 + 8;
        } while (pwVar27 != pwVar28);
        uVar26 = (ulonglong)local_298 & 0xffffffff;
      }
      FUN_141159940(local_2a0,uVar26);
      if (local_2a0 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      FUN_143114200(_DAT_1489c2300);
      switchD_1468e8979::caseD_1(local_218);
    }
    FUN_141204c30();
    FUN_1413b4140();
    uVar19 = FUN_1411e5940(&local_258);
    lVar16 = local_270;
    uVar12 = _DAT_1469698b0;
    FUN_1412c9800(local_270,_DAT_1469698b0,uVar19);
    if (local_258 != (wchar_t *)0x0) {
      (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
    }
    FUN_14115eda0(local_218,"LoadAssetRegistryModule");
    FUN_14129ff70(local_2a7,L"Loading AssetRegistry");
    uVar19 = thunk_FUN_1412e57a0();
    puVar18 = (undefined8 *)FUN_141304350(&local_268,"AssetRegistry");
    FUN_1412e6680(uVar19,*puVar18,0);
    FUN_1412a12a0(local_2a7);
    switchD_1468e8979::caseD_1(local_218);
    FUN_1414781c0();
    uVar7 = _DAT_146952cf4;
    uVar6 = _DAT_14692631c;
    switchD_144bb1efb::caseD_1(5,_DAT_146952cf4,_DAT_14692631c);
    FUN_1412b7870(8);
    FUN_14129ff70(local_2a7,L"Initializing UObject Classes");
    local_238[0] = 0;
    FUN_1414cf7c0(0,1);
    FUN_1412a12a0(local_2a7);
    uVar19 = FUN_1411fe4f0();
    FUN_14121a0d0(uVar19);
    FUN_1412b7870(9);
    switchD_144bb1efb::caseD_1(6,uVar7,uVar6);
    FUN_14115eda0(local_218,"FPackageLocalizationManager::Get().PerformLazyInitialization()");
    uVar19 = FUN_1413ac2d0();
    FUN_1413b2e10(uVar19);
    switchD_1468e8979::caseD_1(local_218);
    FUN_14115eda0(local_218,"InitDefaultMaterials etc");
    FUN_142a29b20();
    switchD_144bb1efb::caseD_1();
    switchD_144bb1efb::caseD_1();
    switchD_1468e8979::caseD_1(local_218);
    FUN_141151540(uStack_280);
    FUN_14115eda0(local_218,"IStreamingManager::Get()");
    FUN_14274a980();
    switchD_1468e8979::caseD_1(local_218);
    uVar19 = FUN_1411e5940(&local_258);
    FUN_1412c9800(lVar16,uVar12,uVar19);
    if (local_258 != (wchar_t *)0x0) {
      (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
    }
    uVar19 = thunk_FUN_1412e57a0();
    FUN_1412ea040(uVar19);
    switchD_144bb1efb::caseD_1(7,uVar7,uVar6);
    uVar19 = FUN_1411e5940(&local_258);
    FUN_1412c9800(lVar16,_DAT_1469263cc,uVar19);
    if (local_258 != (wchar_t *)0x0) {
      (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
    }
    FUN_14115eda0(local_1f8,"LoadStartupCoreModules");
    cVar9 = FUN_144464ec0(param_1);
    if (cVar9 == '\0') {
      switchD_1468e8979::caseD_1(local_1f8);
      goto LAB_144466335;
    }
    switchD_1468e8979::caseD_1(local_1f8);
    uVar19 = FUN_1411e5940(&local_258);
    FUN_1412c9800(lVar16,_DAT_1469263cc,uVar19);
    if (local_258 != (wchar_t *)0x0) {
      (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
    }
    FUN_14115eda0(local_1f8,
                  "IProjectManager::Get().LoadModulesForProject(ELoadingPhase::PreLoadingScreen)");
    plVar17 = (longlong *)FUN_141369050();
    cVar9 = (**(code **)(*plVar17 + 0x18))(plVar17,4);
    if (cVar9 == '\0') {
LAB_144467997:
      switchD_1468e8979::caseD_1(local_1f8);
    }
    else {
      plVar17 = (longlong *)FUN_141368fd0();
      cVar9 = (**(code **)(*plVar17 + 0x20))(plVar17,4);
      if (cVar9 == '\0') goto LAB_144467997;
      switchD_1468e8979::caseD_1(local_1f8);
      cVar9 = FUN_1430613b0();
      if (cVar9 != '\0') {
        plVar17 = (longlong *)FUN_14305fad0();
        cVar9 = (**(code **)(*plVar17 + 0x68))(plVar17);
        if (cVar9 == '\0') {
          FUN_14115eda0(local_218,"FPreLoadScreenManager::Get()->Initialize etc");
          lVar20 = *(longlong *)(_DAT_148946490 + 0x60);
          if (lVar20 != 0) {
            lVar24 = FUN_143183720();
            if (lVar24 == 0) {
              plVar17 = (longlong *)FUN_14305fad0();
              local_258 = (wchar_t *)0x0;
              uStack_250 = 0;
              (**(code **)(*plVar17 + 8))(plVar17,lVar20,&local_258);
            }
            else {
              uVar19 = FUN_143183720();
              cVar9 = FUN_1431847e0(uVar19,2);
              if (cVar9 == '\0') {
                plVar17 = (longlong *)FUN_14305fad0();
                pcVar4 = *(code **)(*plVar17 + 8);
                uVar19 = FUN_143183720();
                uVar19 = FUN_143183c90(uVar19,&local_258);
                (*pcVar4)(plVar17,lVar20,uVar19);
                lVar16 = local_270;
              }
              else {
                uVar19 = FUN_143183720();
                FUN_143184880(uVar19,lVar20);
              }
            }
          }
          switchD_1468e8979::caseD_1(local_218);
        }
      }
      FUN_14115eda0(local_218,"FPlatformApplicationMisc::PostInit");
      switchD_144bb1efb::caseD_1();
      switchD_1468e8979::caseD_1(local_218);
      uVar19 = FUN_1411e5940(&local_258);
      FUN_1412c9800(lVar16,uVar12,uVar19);
      if (local_258 != (wchar_t *)0x0) {
        (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
      }
      cVar9 = FUN_1430613b0();
      if (cVar9 != '\0') {
        plVar17 = (longlong *)FUN_14305fad0();
        cVar9 = (**(code **)(*plVar17 + 0x68))(plVar17);
        if (cVar9 == '\0') {
          FUN_14115eda0(local_218,"PlayFirstPreLoadScreen etc");
          lVar20 = FUN_143183720();
          if (lVar20 == 0) {
LAB_144466c70:
            plVar17 = (longlong *)FUN_14305fad0();
            (**(code **)(*plVar17 + 0x48))(plVar17);
          }
          else {
            uVar19 = FUN_143183720();
            cVar9 = FUN_1431847e0(uVar19,2);
            if (cVar9 == '\0') goto LAB_144466c70;
            uVar19 = FUN_143183720();
            FUN_143186ef0(uVar19,2);
            uVar19 = FUN_143183720();
            FUN_143187450(uVar19,0);
          }
          switchD_1468e8979::caseD_1(local_218);
        }
      }
      FUN_14115eda0(local_218,"PlatformHandleSplashScreen etc");
      cVar9 = FUN_1430613b0();
      if (cVar9 != '\0') {
        plVar17 = (longlong *)FUN_14305fad0();
        (**(code **)(*plVar17 + 0x68))(plVar17);
      }
      switchD_1468e8979::caseD_1(local_218);
      FUN_1412bc510(&DAT_148651b30,&local_268,FUN_1430f17a0);
      FUN_1412bc510(&DAT_148651b48,&local_268,FUN_1430f56c0);
      FUN_14115eda0(local_1f8,"LoadStartupModules");
      cVar9 = FUN_1444652b0(param_1);
      if (cVar9 == '\0') {
        switchD_1468e8979::caseD_1(local_1f8);
        goto LAB_144466335;
      }
      switchD_1468e8979::caseD_1(local_1f8);
      if (DAT_14891bb2c != '\0') {
        FUN_1413c02e0(0xffffffff);
        FUN_14115eda0(local_218,"CloseDisregardForGC");
        FUN_1414c80c0(&DAT_14891bb00);
        switchD_1468e8979::caseD_1(local_218);
      }
      FUN_1413c30e0();
      FUN_1414b3c90();
      plVar17 = (longlong *)FUN_142b05750();
      local_270 = 0;
      cVar9 = (**(code **)(*plVar17 + 0x2a0))(plVar17,0);
      if (cVar9 != '\0') {
        local_288 = (wchar_t *)0x0;
        uStack_280 = uStack_280 & 0xffffffff00000000;
        puVar18 = (undefined8 *)FUN_141166460(0x20,&local_288);
        if (puVar18 != (undefined8 *)0x0) {
          *puVar18 = &PTR_FUN_146922b70;
          uVar19 = FUN_141168230();
          puVar18[2] = uVar19;
          *puVar18 = &PTR_FUN_146922bc8;
          puVar18[3] = FUN_144464330;
        }
        FUN_1412b8dc0(&local_288);
      }
      uVar19 = FUN_1411e5940(&local_258);
      FUN_1412c9800(lVar16,uVar12,uVar19);
      if (local_258 != (wchar_t *)0x0) {
        (**(code **)(*(longlong *)local_258 + 0x10))(local_258,local_238);
      }
      if (local_275 == '\0') {
        if (local_290[0] != '\0') {
          if (local_274 == '\0') goto LAB_144467894;
          FUN_141163df0(&local_2a0,&local_228,L"Commandlet");
          if ((int)local_298 == 0) {
            local_288 = L"";
LAB_1444677fc:
            sVar22 = wcslen(local_288);
            uVar12 = (undefined4)sVar22;
          }
          else {
            uVar12 = 0;
            local_288 = local_2a0;
            if (local_2a0 != (wchar_t *)0x0) goto LAB_1444677fc;
          }
          uStack_280 = CONCAT44(uStack_280._4_4_,uVar12);
          uVar19 = FUN_1413dfda0(0);
          local_2c8 = (wchar_t **)0x1475541d8;
          local_258 = local_288;
          uStack_250 = uStack_280;
          lVar16 = FUN_1414ff5c0(uVar19,&local_258,0,3);
          if (local_2a0 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
          if (lVar16 != 0) {
            FUN_141163df0(&local_288,&local_228,L"Commandlet");
            if ((int)uStack_280 != 0) {
              pwVar30 = local_288;
            }
            FUN_14125b430("D:\\build\\++UE5\\Sync\\Engine\\Source\\Runtime\\Launch\\Private\\LaunchEngineLoop.cpp"
                          ,0x10b3,
                          "You probably meant to call a commandlet. Please use the full name %ls.",
                          pwVar30);
            if (local_288 != (wchar_t *)0x0) {
              FUN_1411c4430();
            }
          }
          goto LAB_144467894;
        }
        if (local_220 == 0) {
          local_288 = L"";
LAB_144466e2d:
          sVar22 = wcslen(local_288);
          uVar12 = (undefined4)sVar22;
        }
        else {
          uVar12 = 0;
          local_288 = local_228;
          if (local_228 != (wchar_t *)0x0) goto LAB_144466e2d;
        }
        uStack_280 = CONCAT44(uStack_280._4_4_,uVar12);
        uVar19 = FUN_1413dfda0(0);
        local_2c8 = (wchar_t **)0x147554b98;
        local_258 = local_288;
        uStack_250 = uStack_280;
        lVar16 = FUN_1414ff5c0(uVar19,&local_258,0,3);
        if (lVar16 == 0) {
LAB_144466e96:
          for (pwVar27 = local_228; pwVar27 != local_228 + local_220; pwVar27 = pwVar27 + 1) {
            if (*pwVar27 == L'.') {
              iVar11 = (int)((longlong)pwVar27 - (longlong)local_228 >> 1);
              if (iVar11 != -1) {
                uVar19 = thunk_FUN_1412e57a0();
                iVar13 = local_220 + -1;
                if (local_220 == 0) {
                  iVar13 = 0;
                }
                if (iVar11 < iVar13) {
                  iVar13 = iVar11;
                }
                iVar11 = 0;
                if (0 < iVar13) {
                  iVar11 = iVar13;
                }
                pwVar27 = L"";
                if (local_220 != 0) {
                  pwVar27 = local_228;
                }
                FUN_1411647d0(&local_288,pwVar27,iVar11);
                pwVar27 = L"";
                if ((int)uStack_280 != 0) {
                  pwVar27 = local_288;
                }
                puVar18 = (undefined8 *)FUN_141304720(&local_268,pwVar27);
                FUN_1412e6680(uVar19,*puVar18,0);
                if (local_288 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
                if (local_220 == 0) {
                  local_288 = L"";
LAB_144466f5b:
                  sVar22 = wcslen(local_288);
                  uVar12 = (undefined4)sVar22;
                }
                else {
                  uVar12 = 0;
                  local_288 = local_228;
                  if (local_228 != (wchar_t *)0x0) goto LAB_144466f5b;
                }
                uStack_280 = CONCAT44(uStack_280._4_4_,uVar12);
                uVar19 = FUN_1413dfda0(0);
                local_2c8 = (wchar_t **)0x1475541d8;
                local_258 = local_288;
                uStack_250 = uStack_280;
                lVar16 = FUN_1414ff5c0(uVar19,&local_258,0,3);
                if (lVar16 != 0) goto LAB_144466f9f;
              }
              break;
            }
          }
          if ((_DAT_148838db8 != (longlong *)0x0) && (DAT_148842e07 == '\0')) {
            (**(code **)(*_DAT_148838db8 + 0x58))(_DAT_148838db8,1);
          }
          if (local_220 != 0) {
            pwVar30 = local_228;
          }
          FUN_1411756b0(&local_288,L"Failed to find commandlet class %s",pwVar30);
          FUN_1412b7560(&local_288);
          if (local_288 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
        }
        else {
          lVar20 = FUN_1413dfda0(0);
          if ((*(int *)(*(longlong *)(lVar16 + 0x10) + 0x38) < *(int *)(lVar20 + 0x38)) ||
             (*(longlong *)
               (*(longlong *)(*(longlong *)(lVar16 + 0x10) + 0x30) +
               (longlong)*(int *)(lVar20 + 0x38) * 8) != lVar20 + 0x30)) goto LAB_144466e96;
LAB_144466f9f:
          if (DAT_148ad16fc == '\0') {
            if ((_DAT_148838db8 != (longlong *)0x0) && (DAT_148842e07 == '\0')) {
              (**(code **)(*_DAT_148838db8 + 0x58))(_DAT_148838db8,1);
            }
          }
          else {
            if ((_DAT_148838db8 != (longlong *)0x0) &&
               (cVar9 = (**(code **)(*_DAT_148838db8 + 0x68))(), cVar9 != '\0')) {
              uVar19 = FUN_1412cdfb0();
              FUN_1412d4af0(uVar19,_DAT_148838db8);
            }
            FUN_1413292f0();
          }
          _File = (FILE *)__acrt_iob_func(1);
          setvbuf(_File,(char *)0x0,4,0);
          if (*(longlong *)(lVar16 + 0x118) == 0) {
            FUN_1413ee610(lVar16);
          }
          lVar20 = *(longlong *)(lVar16 + 0x118);
          if (DAT_148842e0a == '\0') {
            DAT_148842e02 = (byte)(*(uint *)(lVar20 + 0x78) >> 1) & 1;
            DAT_148842e03 = *(byte *)(lVar20 + 0x78) & 1;
            if ((*(uint *)(lVar20 + 0x78) & 4) == 0) {
              if ((*(uint *)(lVar20 + 0x78) & 8) == 0) {
                uVar19 = FUN_1412cdfb0();
                FUN_1412d4af0(uVar19,_DAT_148838db8);
              }
              if (*(longlong *)(lVar16 + 0x118) == 0) {
                FUN_1413ee610(lVar16);
              }
              plVar17 = *(longlong **)(lVar16 + 0x118);
              pcVar4 = *(code **)(*plVar17 + 0x2a8);
              FUN_14115ec10(&local_288,local_200);
              (*pcVar4)(plVar17,&local_288);
              if (local_288 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              if (_DAT_1489a1348 == (longlong *)0x0) {
                local_2a0 = (wchar_t *)0x0;
                local_298 = (wchar_t *)0x0;
                local_2c8 = (wchar_t **)&DAT_148842f10;
                FUN_141287620(_DAT_148838da8,L"/Script/Engine.Engine",L"GameEngine",&local_2a0);
                uStack_280 = 0;
                local_288 = (wchar_t *)0x0;
                if ((int)local_298 == 0) {
                  local_268 = L"";
LAB_144467139:
                  sVar22 = wcslen(local_268);
                  uVar12 = (undefined4)sVar22;
                }
                else {
                  uVar12 = 0;
                  local_268 = local_2a0;
                  if (local_2a0 != (wchar_t *)0x0) goto LAB_144467139;
                }
                uStack_260 = CONCAT44(uStack_260._4_4_,uVar12);
                uVar19 = FUN_14238a220(0);
                local_2c0 = 0;
                local_258 = local_288;
                uStack_250 = uStack_280;
                local_288 = local_268;
                uStack_280 = uStack_260;
                local_2c8 = (wchar_t **)((ulonglong)local_2c8 & 0xffffffff00000000);
                lVar20 = FUN_141500b40(uVar19,0,&local_288,&local_258);
                if (lVar20 == 0) {
                  pwVar27 = L"";
                  if ((int)local_298 != 0) {
                    pwVar27 = local_2a0;
                  }
                  FUN_14125b430("D:\\build\\++UE5\\Sync\\Engine\\Source\\Runtime\\Launch\\Private\\LaunchEngineLoop.cpp"
                                ,0xfcb,"Failed to load Engine class \'%ls\'.",pwVar27);
                }
                local_270 = 0;
                uVar19 = FUN_141456240();
                local_2b0 = 0;
                local_2b8 = (short *)0x0;
                local_2c0 = local_2c0 & 0xffffffffffffff00;
                local_2c8 = (wchar_t **)0x0;
                _DAT_1489a1348 = (longlong *)FUN_14138b180(uVar19,lVar20,0,0);
                FUN_143053de0(_DAT_1489a1348);
                (**(code **)(*_DAT_1489a1348 + 0x2c0))(_DAT_1489a1348,param_1);
                if (local_2a0 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
              }
              FUN_14118e5b0(&DAT_148632510);
              uVar19 = FUN_1412ae030();
              FUN_14118e5b0(uVar19);
              plVar17 = (longlong *)FUN_141369050();
              (**(code **)(*plVar17 + 0x18))(plVar17,8);
              plVar17 = (longlong *)FUN_141368fd0();
              (**(code **)(*plVar17 + 0x20))(plVar17,8);
              FUN_1412b8b90();
              uVar19 = FUN_1412cdfb0();
              FUN_1412c8e20(uVar19,0);
              uVar19 = FUN_141284240();
              FUN_141292b40(uVar19);
              local_270 = 0;
              uVar19 = FUN_141456240();
              local_238[0] = 0;
              FUN_1414ec840(uVar19,
                            L"NewObject with empty name can\'t be used to create default subobjects (inside of UObject derived class constructor) as it produces inconsistent object names. Use ObjectInitializer.CreateDefaultSubobject<> instead."
                           );
              FUN_1414e9aa0(local_138,lVar16);
              local_108 = 0;
              uStack_100 = 0;
              local_128 = 0;
              local_120 = 0;
              local_110 = 0;
              local_118 = 0;
              local_130 = uVar19;
              plVar17 = (longlong *)FUN_1414fdda0(local_138);
              if (local_f8 != 0) {
                plVar23 = local_e8;
                if (local_d0 != (longlong *)0x0) {
                  plVar23 = local_d0;
                }
                (**(code **)(*plVar23 + 0x10))();
              }
              uVar14 = *(uint *)((longlong)plVar17 + 0xc);
              if ((int)uVar14 < _DAT_14891bb08) {
                lVar20 = *(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar14 >> 0x10) * 8) +
                         (ulonglong)(uVar14 & 0xffff) * 0x18;
              }
              else {
                lVar20 = 0;
              }
              FUN_14144c3f0(lVar20,0x40000000);
              FUN_1413c4e20();
              puVar8 = local_200;
              FUN_1414580b0(plVar17,local_200);
              FUN_1412fd240();
              _DAT_148842df8 = lVar16;
              FUN_14118e5b0(&DAT_148632558);
              local_270 = plVar17[3];
              FUN_1413126a0(&local_270,&local_2a0);
              pwVar27 = L"";
              if ((int)local_298 != 0) {
                pwVar27 = local_2a0;
              }
              FUN_1411756b0(&local_288,L"Running %s",pwVar27);
              pwVar27 = L"";
              if ((int)uStack_280 != 0) {
                pwVar27 = local_288;
              }
              uVar19 = FUN_1412e5480();
              local_2c8 = (wchar_t **)CONCAT71(local_2c8._1_7_,3);
              FUN_1412e0120(&local_200,uVar19,pwVar27,0);
              if (local_288 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              if (local_2a0 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              pcVar4 = *(code **)(*plVar17 + 0x2a0);
              FUN_14115ec10(&local_288,puVar8);
              uVar14 = (*pcVar4)(plVar17,&local_288);
              if (local_288 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              FUN_1412e09e0(&local_200);
              FUN_14118e5b0(&DAT_148632570);
              _DAT_148842df8 = 0;
              FUN_1412fd240();
              local_270 = plVar17[3];
              FUN_1413126a0(&local_270,&local_288);
              if ((int)uStack_280 != 0) {
                pwVar30 = local_288;
              }
              FUN_1411756b0(&local_2a0,L"Commandlet %s finished execution (result %d)",pwVar30,
                            uVar14);
              FUN_1412b7560(&local_2a0);
              if (local_2a0 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              if (local_288 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              lVar16 = _DAT_148838dc0;
              if ((*(byte *)(plVar17 + 0xf) & 0x10) != 0) {
                local_268 = (wchar_t *)0x0;
                uStack_260 = 0;
                local_2a0 = (wchar_t *)0x0;
                p_Var2 = (LPCRITICAL_SECTION)(_DAT_148838dc0 + 0x38);
                local_298 = (wchar_t *)0x0;
                EnterCriticalSection(p_Var2);
                FUN_141271990(&local_268,lVar16 + 0x28);
                if (p_Var2 != (LPCRITICAL_SECTION)0x0) {
                  LeaveCriticalSection(p_Var2);
                }
                lVar16 = _DAT_148838dc0;
                p_Var2 = (LPCRITICAL_SECTION)(_DAT_148838dc0 + 0x38);
                EnterCriticalSection(p_Var2);
                FUN_141271990(&local_2a0,lVar16 + 0x18);
                if (p_Var2 != (LPCRITICAL_SECTION)0x0) {
                  LeaveCriticalSection(p_Var2);
                }
                if (((int)uStack_260 != 0) || ((int)local_298 != 0)) {
                  if (DAT_148842e06 == '\0') {
                    uVar19 = FUN_1412842c0();
                    cVar9 = FUN_1412d38c0(uVar19,L"DUMPALLWARNINGS");
                    if (cVar9 != '\0') {
                      goto LAB_144467554;
                    }
                    iVar11 = 0x32;
                  }
                  else {
LAB_144467554:
                    iVar11 = (int)local_298 + (int)uStack_260;
                  }
                  local_b8 = (wchar_t *)0x0;
                  local_b0 = 0;
                  local_98 = (wchar_t *)0x0;
                  local_90 = 0;
                  local_8c = 0x80;
                  local_88 = (wchar_t *)0xffffffff;
                  local_78 = (wchar_t *)0x0;
                  local_70 = 0;
                  FUN_144462d20(&local_b8,iVar11);
                  pwVar27 = local_268 + (longlong)(int)uStack_260 * 8;
                  for (pwVar30 = local_268; pwVar30 != pwVar27; pwVar30 = pwVar30 + 8) {
                    local_2a8 = '\0';
                    FUN_14117fb60(&local_b8,local_238,pwVar30,&local_2a8);
                    if (local_2a8 == '\0') {
                      if (iVar11 < (int)local_b0 - local_88._4_4_) break;
                    }
                  }
                  FUN_144462d20(&local_b8,iVar11);
                  pwVar27 = local_2a0 + (longlong)(int)local_298 * 8;
                  for (pwVar30 = local_2a0; pwVar30 != pwVar27; pwVar30 = pwVar30 + 8) {
                    local_2a8 = '\0';
                    FUN_14117fb60(&local_b8,local_238,pwVar30,&local_2a8);
                    if (local_2a8 == '\0') {
                      if (iVar11 < (int)local_b0 - local_88._4_4_) break;
                    }
                  }
                  local_70 = 0;
                  if (local_78 != (wchar_t *)0x0) {
                    FUN_1411c4430();
                  }
                  FUN_1411888c0(&local_b8);
                }
                local_2c8 = (wchar_t **)&DAT_148842f10;
                local_290[0] = '\0';
                FUN_141284ab0(_DAT_148838da8,L"Core.System",L"EnsureCommandletOnError",local_290);
                FUN_141159940(local_2a0,(ulonglong)local_298 & 0xffffffff);
                if (local_2a0 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
                FUN_141159940(local_268,uStack_260 & 0xffffffff);
                if (local_268 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
              }
              if ((((*(byte *)(plVar17 + 0xf) & 0x80) == 0) && (uVar14 == 0)) &&
                 (uVar14 = 0, 0 < *(int *)(_DAT_148838dc0 + 0x30))) {
                uVar14 = 1;
              }
              FUN_1413c4e20();
              FUN_14131e0d0(local_1c8);
              if ((*(byte *)(plVar17 + 0xf) & 0x40) == 0) {
                uVar19 = FUN_1412842c0();
                cVar9 = FUN_1412d38c0(uVar19,L"fastexit");
                if (cVar9 == '\0') goto LAB_144466335;
              }
              FUN_141328690(1,uVar14 & 0xff,0);
            }
            else {
              FUN_1412b7560(L"Tried to run commandlet in non-editor build");
            }
          }
        }
      }
      else {
LAB_144467894:
        if (DAT_148842e0a == '\0') {
          switchD_144bb1efb::caseD_1(8,uVar7,uVar6);
          uVar19 = FUN_1412842c0();
          cVar9 = FUN_1412d38c0(uVar19,L"DUMPMOVIE");
          if (cVar9 == '\0') {
            if ((_DAT_148842e0c != 0) || (DAT_148842e7d != '\0')) goto LAB_1444678fd;
            DAT_14862de28 = 1;
          }
          else {
            _DAT_148842e0c = -1;
LAB_1444678fd:
            DAT_14862de28 = 0;
          }
          *(undefined8 *)(param_1 + 0x38) = 0;
          uVar19 = FUN_1428df7e0();
          FUN_1428e60b0(uVar19);
          cVar9 = FUN_1430fd520();
          if (cVar9 != '\0') {
            FUN_142d8b180(_DAT_1486d255c,0);
          }
          FUN_1430ea5d0();
          FUN_14115eda0(local_218,"RunSmokeTests");
          uVar19 = FUN_141284240();
          FUN_141292b40(uVar19);
          switchD_1468e8979::caseD_1(local_218);
          switchD_144bb1efb::caseD_1(9,uVar7,uVar6);
          FUN_1444628a0(param_1 + 0x60);
        }
        else {
          if (_DAT_1489a1348 != (longlong *)0x0) {
            (**(code **)(*_DAT_1489a1348 + 0x2d0))();
          }
          FUN_144462320();
        }
      }
    }
  }
  else {
    FUN_142f69280();
    FUN_14115eda0(local_1f8,"LoadModulesForProject(ELoadingPhase::PreEarlyLoadingScreen)");
    plVar17 = (longlong *)FUN_141369050();
    cVar9 = (**(code **)(*plVar17 + 0x18))(plVar17,3);
    if (cVar9 != '\0') {
      plVar17 = (longlong *)FUN_141368fd0();
      cVar9 = (**(code **)(*plVar17 + 0x20))(plVar17,3);
      if (cVar9 != '\0') {
        switchD_1468e8979::caseD_1(local_1f8);
        goto LAB_144466404;
      }
    }
LAB_14446631d:
    switchD_1468e8979::caseD_1(local_1f8);
    FUN_141151540(uStack_280);
  }
LAB_144466335:
  if (local_228 != (wchar_t *)0x0) {
    FUN_1411c4430();
  }
LAB_144466385:
  switchD_1468e8979::caseD_1(local_1e0);
  FUN_1412e6db0();
}

