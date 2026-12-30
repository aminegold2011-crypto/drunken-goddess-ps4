// Decompiled by Ghidra headless (p01 pipeline): engine_preinit_prestartup / p01_engine_preinit_prestartup
// Requested address: 0x1444679b0
// Function entry: 0x1444679b0
// Ghidra function: FUN_1444679b0  namespace: Global
// Body addresses: 11953
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Removing unreachable block (ram,0x000144468305) */
/* WARNING: Type propagation algorithm not settling */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_1444679b0(longlong param_1,LARGE_INTEGER param_2)

{
  undefined4 *puVar1;
  code *pcVar2;
  short *_Src;
  longlong ******pppppplVar3;
  ulonglong uVar4;
  undefined1 uVar5;
  char cVar6;
  byte bVar7;
  byte bVar8;
  char cVar9;
  char cVar10;
  int iVar11;
  undefined4 uVar12;
  DWORD DVar13;
  undefined8 uVar14;
  undefined8 *puVar15;
  undefined8 uVar16;
  undefined8 *puVar17;
  longlong lVar18;
  size_t sVar19;
  longlong *plVar20;
  longlong *plVar21;
  undefined8 *puVar22;
  wchar_t *pwVar23;
  longlong *******ppppppplVar24;
  int iVar25;
  LARGE_INTEGER LVar26;
  wchar_t *pwVar27;
  undefined *puVar28;
  longlong *******ppppppplVar29;
  undefined4 *puVar30;
  wchar_t **ppwVar31;
  undefined1 uVar32;
  LPCRITICAL_SECTION lpCriticalSection;
  uint uVar33;
  int *piVar34;
  undefined4 uVar35;
  longlong lVar36;
  int iVar37;
  int iVar38;
  bool bVar39;
  undefined1 auStack_368 [32];
  wchar_t **local_348;
  longlong local_340;
  longlong local_338;
  char local_328;
  char local_327;
  char local_326;
  char local_325;
  char local_324 [4];
  wchar_t *local_320;
  undefined8 local_318;
  wchar_t *local_310;
  undefined8 local_308;
  undefined1 local_300 [24];
  undefined1 local_2e8 [4];
  uint local_2e4;
  LARGE_INTEGER local_2e0;
  int local_2d8;
  wchar_t *local_2c8;
  longlong lStack_2c0;
  undefined1 local_2b8;
  wchar_t *local_2a8;
  longlong lStack_2a0;
  wchar_t **local_298;
  char **local_290;
  undefined4 local_288;
  undefined4 uStack_284;
  longlong *******ppppppplStack_280;
  undefined4 local_278;
  undefined4 uStack_274;
  undefined4 uStack_270;
  undefined4 uStack_26c;
  uint local_268;
  wchar_t *local_258;
  int iStack_250;
  undefined4 uStack_24c;
  longlong local_248;
  undefined8 local_240;
  longlong local_238;
  undefined8 local_230;
  longlong *local_228 [2];
  undefined8 *local_218;
  int local_210;
  longlong local_208;
  undefined8 local_200;
  wchar_t *local_1f8;
  undefined4 local_1f0;
  undefined8 local_1e8;
  undefined4 local_1e0;
  char *local_1d8;
  char *local_1d0;
  char *local_1c8;
  char *local_1c0;
  undefined8 *local_1b8;
  int local_1b0;
  longlong local_1a8;
  wchar_t *local_1a0;
  int local_198;
  int local_194;
  longlong local_190;
  undefined8 local_188;
  longlong *******local_180;
  undefined8 local_178;
  undefined *local_170;
  undefined8 local_168;
  longlong local_160;
  longlong local_158;
  longlong local_150 [3];
  longlong *local_138;
  undefined8 **local_130;
  char *local_128;
  char *local_120;
  char *local_118;
  char *local_110;
  char **local_108;
  longlong *local_100;
  undefined1 local_f8 [24];
  undefined1 local_e0 [24];
  longlong *******local_c8;
  undefined8 local_c0;
  longlong *******ppppppplStack_b8;
  undefined8 local_b0;
  wchar_t *pwStack_a8;
  longlong *******local_a0;
  undefined8 local_98;
  undefined8 local_90;
  undefined4 local_88;
  undefined4 uStack_84;
  undefined4 uStack_80;
  undefined4 uStack_7c;
  undefined4 local_78;
  ulonglong local_68;
  
  local_68 = _DAT_1487eee00 ^ (ulonglong)auStack_368;
  iVar37 = 0;
  local_2e4 = 0;
  uVar33 = 0;
  local_1a8 = param_1;
  FUN_1412b7870(0);
  FUN_14115eda0(local_f8,"FEngineLoop::PreInitPreStartupScreen");
  uVar14 = FUN_1412cdfb0();
  FUN_1412d78d0(uVar14);
  cVar6 = FUN_1412d38c0(param_2.QuadPart,L"statnamedevents");
  if (cVar6 != '\0') {
    _DAT_148842e78 = _DAT_148842e78 + 1;
  }
  cVar6 = FUN_1412d38c0(param_2.QuadPart,L"verbosenamedevents");
  if (cVar6 != '\0') {
    _DAT_148842e78 = _DAT_148842e78 + 1;
    DAT_148842e7c = 1;
  }
  FUN_1413292f0();
  FUN_1411d38e0();
  FUN_141329fa0();
  FUN_141329180();
  cVar6 = FUN_1412946f0(param_2.QuadPart);
  if (cVar6 == '\0') goto LAB_14446a7fb;
  local_170 = (undefined *)0x0;
  local_168 = 0;
  FUN_14115eda0(&local_288,"LaunchSetGameName");
  cVar6 = FUN_1444648f0(param_2.QuadPart,&local_170);
  if (cVar6 == '\0') {
    switchD_1468e8979::caseD_1(&local_288);
  }
  else {
    switchD_1468e8979::caseD_1(&local_288);
    switchD_144bb1efb::caseD_1(param_2.QuadPart);
    switchD_144bb1efb::caseD_1();
    FUN_14115eda0(&local_288,"LLM Init");
    switchD_1468e8979::caseD_1(&local_288);
    FUN_14115eda0(&local_288,"InitTaggedStorage");
    switchD_1468e8979::caseD_1(&local_288);
    FUN_1412bc510(&DAT_148651b48,&local_2e0,switchD_144bb1efb::caseD_1);
    FUN_1412bc510(&DAT_148632630,&local_2e0,FUN_14446c5a0);
    FUN_14115eda0(&local_288,"CreateConsoleOutputDevice");
    puVar15 = (undefined8 *)FUN_1415c0350();
    puVar17 = _DAT_148ad17f0;
    if (_DAT_148ad17f0 != (undefined8 *)0x0) {
      puVar22 = (undefined8 *)*_DAT_148ad17f0;
      _DAT_148ad17f0 = puVar15;
      (*(code *)*puVar22)(puVar17,1);
      puVar15 = _DAT_148ad17f0;
    }
    _DAT_148ad17f0 = puVar15;
    switchD_1468e8979::caseD_1(&local_288);
    uVar14 = FUN_1412842c0();
    cVar6 = FUN_1412d38c0(uVar14,L"stdout");
    if (cVar6 != '\0') {
      FUN_144464270();
    }
    FUN_1412d38c0(param_2.QuadPart,L"UTF8Output");
    FUN_141329180();
    FUN_14115eda0(local_300,"Fix up the relative project path");
    cVar6 = FUN_1412d0dc0();
    if (cVar6 != '\0') {
      FUN_1412cf230(&local_258);
      cVar6 = FUN_1412c9ea0(&local_258);
      if (cVar6 == '\0') {
        pwVar27 = L"";
        if (iStack_250 != 0) {
          pwVar27 = local_258;
        }
        FUN_14119db20(L"Project file not found: %s\n",pwVar27);
        uVar14 = FUN_1412e5370();
        uVar16 = FUN_141317000();
        FUN_14115ec10(&local_320,uVar16);
        FUN_1412e5930(uVar14,&local_310,u_PUKEY_GODDESS_SHOT_TRICK_14874f120,&local_320);
        if (local_320 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        if (1 < (int)local_308) {
          FUN_1412d7c30(&local_310);
          uVar14 = FUN_1412842c0();
          FUN_14115ec10(&local_2e0,uVar14);
          pwVar27 = L"";
          if ((int)local_308 != 0) {
            pwVar27 = local_310;
          }
          puVar28 = &DAT_146922a20;
          if ((int)local_168 != 0) {
            puVar28 = local_170;
          }
          FUN_1411782d0(&local_2e0,puVar28,pwVar27,0);
          LVar26.QuadPart = (LONGLONG)&DAT_146922a20;
          if (local_2d8 != 0) {
            LVar26.s = local_2e0.s;
          }
          FUN_1412946f0(LVar26.QuadPart);
          param_2.QuadPart = FUN_1412842c0();
          if ((undefined *)local_2e0.QuadPart != (undefined *)0x0) {
            FUN_1411c4430();
          }
        }
        if (local_310 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
      }
      if (local_258 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
    }
    switchD_1468e8979::caseD_1(local_300);
    local_180 = (longlong *******)0x0;
    local_178 = 0;
    if ((u_PUKEY_GODDESS_SHOT_TRICK_14874f120[0] != L'\0') &&
       (iVar11 = FUN_1411a8eb0(u_PUKEY_GODDESS_SHOT_TRICK_14874f120,L"None"), iVar11 != 0)) {
      uVar14 = FUN_14119ff30();
      FUN_14115f9e0(&local_180,uVar14);
    }
    FUN_14115eda0(&local_288,"Init Output Devices");
    _DAT_148843f48 = FUN_1415c2d00();
    _DAT_148838dc0 = (wchar_t **)thunk_FUN_141197270();
    FUN_14118e5b0(&DAT_1486324f8);
    switchD_1468e8979::caseD_1(&local_288);
    FUN_14123b6f0(&local_320);
    if ((int)local_318 == 0) {
      FUN_14122a0f0(&local_320);
      FUN_14115eda0(&local_288,"BeginPreInitTextLocalization");
      FUN_1411f38a0();
      switchD_1468e8979::caseD_1(&local_288);
      FUN_14115eda0(&local_288,"PreInitShaderLibrary");
      FUN_143115290();
      switchD_1468e8979::caseD_1(&local_288);
      FUN_14115eda0(&local_288,"LaunchCheckForFileOverride");
      bVar7 = FUN_1444643b0(param_2.QuadPart,local_2e8);
      local_268 = (uint)(bVar7 ^ 1);
      switchD_1468e8979::caseD_1(&local_288);
      FUN_14115eda0(&local_288,"IFileManager::Get().ProcessCommandLineOptions");
      puVar17 = (undefined8 *)FUN_1411b0700();
      (**(code **)*puVar17)(puVar17);
      switchD_1468e8979::caseD_1(&local_288);
      FUN_14115eda0(&local_288,"InitializeNewAsyncIO");
      uVar14 = FUN_1411c4810();
      FUN_1411cc930(uVar14);
      switchD_1468e8979::caseD_1(&local_288);
      FUN_1412b7870(1);
      if (DAT_148b007c8 != '\0') {
        if (((u_PUKEY_GODDESS_SHOT_TRICK_14874f120[0] != L'\0') &&
            (iVar11 = FUN_1411a8eb0(u_PUKEY_GODDESS_SHOT_TRICK_14874f120,L"None"), iVar11 != 0)) &&
           (cVar6 = FUN_1412d0dc0(), cVar6 == '\0')) {
          lVar18 = FUN_1412d5510(&local_2a8);
          sVar19 = wcslen(u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
          iVar11 = (int)sVar19 + 1;
          if ((*(int *)(lVar18 + 8) != 0) || (iVar25 = 1, iVar11 == 0)) {
            iVar25 = 0;
          }
          FUN_141158d00(&local_320,lVar18,iVar11 + iVar25);
          FUN_141174930(&local_320,u_PUKEY_GODDESS_SHOT_TRICK_14874f120,sVar19 & 0xffffffff);
          if (local_2a8 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
          uVar14 = FUN_1411c4810();
          plVar20 = (longlong *)FUN_1411c81b0(uVar14);
          pwVar27 = L"";
          if ((int)local_318 != 0) {
            pwVar27 = local_320;
          }
          cVar6 = (**(code **)(*plVar20 + 0x118))(plVar20,pwVar27);
          if (cVar6 == '\0') {
            FUN_141163df0(&local_298,&local_320,L"Game");
            uVar14 = FUN_1411c4810();
            plVar20 = (longlong *)FUN_1411c81b0(uVar14);
            ppwVar31 = (wchar_t **)&DAT_146922a20;
            if ((int)local_290 != 0) {
              ppwVar31 = local_298;
            }
            cVar6 = (**(code **)(*plVar20 + 0x118))(plVar20,ppwVar31);
            if (cVar6 != '\0') {
              if (local_298 != (wchar_t **)0x0) {
                FUN_1411c4430();
              }
              if (local_320 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              FUN_1411fdf60(&local_2a8,u_PUKEY_GODDESS_SHOT_TRICK_14874f120);
              plVar20 = (longlong *)FUN_14115ef40(local_e0,&local_2a8);
              uVar14 = FUN_1411f0880(&local_2c8,L"LaunchEngineLoop",L"RequiresGamePrefix",
                                     L"Error: UnrealEditor does not append \'Game\' to the passed in game name.\nYou must use the full name.\nYou specified \'{0}\', use \'{0}Game\'."
                                    );
              plVar21 = (longlong *)FUN_1411e5ad0(&local_288,uVar14,1);
              local_1f8 = (wchar_t *)CONCAT44(local_1f8._4_4_,4);
              FUN_1411e58c0(&local_1e8,plVar20);
              local_298 = &local_1f8;
              local_290 = &local_1d8;
              uVar14 = FUN_141439220(&local_320,&local_298);
              local_160 = *plVar21;
              local_158 = plVar21[1];
              if (local_158 != 0) {
                LOCK();
                *(int *)(local_158 + 8) = *(int *)(local_158 + 8) + 1;
                UNLOCK();
              }
              FUN_1411fcb60(local_228,&local_160,uVar14);
              FUN_1411599f0(local_320,local_318 & 0xffffffff);
              if (local_320 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              if (local_1e8 != (wchar_t *)0x0) {
                (**(code **)(*(longlong *)local_1e8 + 0x10))(local_1e8,&local_298);
              }
              FUN_141151540(plVar21[1]);
              plVar20 = (longlong *)*plVar20;
              if (plVar20 != (longlong *)0x0) {
                (**(code **)(*plVar20 + 0x10))(plVar20,&local_298);
              }
              FUN_1412d35b0(0,local_228);
              if (local_228[0] != (longlong *)0x0) {
                (**(code **)(*local_228[0] + 0x10))(local_228[0],&local_298);
              }
              if (local_2c8 != (wchar_t *)0x0) {
                (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
              }
              local_268 = CONCAT31(local_268._1_3_,1);
              if (local_2a8 != (wchar_t *)0x0) {
                (**(code **)(*(longlong *)local_2a8 + 0x10))(local_2a8,&local_298);
              }
              goto LAB_144468113;
            }
            if (local_298 != (wchar_t **)0x0) {
              FUN_1411c4430();
            }
          }
          if (local_320 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
        }
        local_268 = (uint)(bVar7 ^ 1);
      }
LAB_144468113:
      _DAT_148842e58 = GetCurrentThreadId();
      DAT_148842e70 = 1;
      FUN_141329c50(1);
      FUN_141329a90(0xffffffffffffffff);
      FUN_141329fb0();
      local_325 = '\0';
      local_208 = 0;
      local_200 = 0;
      local_327 = '\0';
      local_324[0] = '\0';
      local_326 = '\0';
      FUN_14446c3d0(&local_218,param_2.QuadPart,0);
      FUN_14446c3d0(&local_1b8,param_2.QuadPart,1);
      local_298 = (wchar_t **)CONCAT44(local_298._4_4_,3);
      FUN_1444632f0(&local_160,&local_218,&local_1b8,&local_298);
      local_1d8 = &local_325;
      local_190 = 0;
      local_1d0 = &local_327;
      local_188 = 0;
      local_1c8 = &local_326;
      local_238 = 0;
      local_1c0 = local_324;
      local_230 = 0;
      local_138 = &local_190;
      local_248 = 0;
      local_130 = &local_1b8;
      local_128 = &local_325;
      local_120 = local_324;
      local_118 = &local_327;
      local_110 = &local_326;
      local_108 = &local_1d8;
      local_100 = &local_208;
      local_240 = 0;
      local_310 = (wchar_t *)0x0;
      local_308 = (wchar_t *)0x0;
      local_2e0.s = param_2.s;
      cVar6 = FUN_1412d9c10(&local_2e0,&local_310,0,0);
      uVar4 = local_230;
      while (local_230 = uVar4, cVar6 != '\0') {
        pwVar27 = L"";
        if ((int)local_308 != 0) {
          pwVar27 = local_310;
        }
        if (*pwVar27 == L'-') {
          FUN_141179210(&local_310,&local_320,1);
          iVar11 = (int)local_240;
          if ((int)local_240 == local_240._4_4_) {
            iVar11 = FUN_14113f360(0x810,&local_248,(longlong)&local_240 + 4);
          }
          lVar18 = (longlong)iVar11;
          local_240 = CONCAT44(local_240._4_4_,iVar11 + 1);
          *(undefined8 *)(local_248 + lVar18 * 0x10) = 0;
          *(wchar_t **)(local_248 + lVar18 * 0x10) = local_320;
          local_320 = (wchar_t *)0x0;
          *(int *)(local_248 + 8 + lVar18 * 0x10) = (int)local_318;
          *(undefined4 *)(local_248 + 0xc + lVar18 * 0x10) = local_318._4_4_;
          local_318 = 0;
        }
        else {
          local_230._0_4_ = (int)uVar4;
          local_230._4_4_ = (int)(uVar4 >> 0x20);
          bVar39 = (int)local_230 == local_230._4_4_;
          iVar11 = (int)local_230;
          if (bVar39) {
            iVar11 = FUN_14113f360(0x810,&local_238,(longlong)&local_230 + 4);
          }
          lVar18 = (longlong)iVar11;
          local_230 = CONCAT44(local_230._4_4_,iVar11 + 1);
          *(undefined8 *)(local_238 + lVar18 * 0x10) = 0;
          *(wchar_t **)(local_238 + lVar18 * 0x10) = local_310;
          local_310 = (wchar_t *)0x0;
          *(int *)(local_238 + 8 + lVar18 * 0x10) = (int)local_308;
          *(undefined4 *)(local_238 + 0xc + lVar18 * 0x10) = local_308._4_4_;
          local_308 = (wchar_t *)0x0;
        }
        cVar6 = FUN_1412d9c10(&local_2e0,&local_310,0,0);
        uVar4 = local_230;
      }
      if (local_310 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      if (((*local_1d8 == '\0') && (*local_1d0 == '\0')) &&
         ((*local_1c8 == '\0' && (*local_1c0 == '\0')))) {
        lVar36 = (longlong)(int)local_230 * 0x10 + local_238;
        for (lVar18 = local_238; lVar18 != lVar36; lVar18 = lVar18 + 0x10) {
          cVar6 = FUN_141166a80(lVar18,L"Commandlet",10,1);
          if (cVar6 != '\0') {
            puVar17 = (undefined8 *)FUN_14117d180(lVar18,local_228);
            local_2c8 = (wchar_t *)*puVar17;
            iVar11 = *(int *)(puVar17 + 1) + -1;
            if (*(int *)(puVar17 + 1) == 0) {
              iVar11 = 0;
            }
            lStack_2a0 = CONCAT44(lStack_2a0._4_4_,iVar11);
            lStack_2c0 = lStack_2a0;
            local_2a8 = local_2c8;
            FUN_1444616a0(&local_138,&local_2c8);
            if (local_228[0] != (longlong *)0x0) {
              FUN_1411c4430();
            }
            break;
          }
        }
        if (local_325 == '\0') {
          lVar36 = (longlong)(int)local_240 * 0x10 + local_248;
          lVar18 = local_248;
          if (local_248 != lVar36) {
            do {
              cVar6 = FUN_14117b870(lVar18,L"RUN=",4,1);
              if (cVar6 != '\0') {
                FUN_141179210(lVar18,&local_320,4);
                FUN_14117d200(&local_320);
                cVar6 = FUN_141166a80(&local_320,L"Commandlet",10,1);
                if (cVar6 == '\0') {
                  FUN_141161ee0(&local_320,L"Commandlet",10);
                }
                local_2a8 = local_320;
                iVar11 = (int)local_318 + -1;
                if ((int)local_318 == 0) {
                  iVar11 = 0;
                }
                lStack_2a0 = CONCAT44(lStack_2a0._4_4_,iVar11);
                local_2c8 = local_320;
                lStack_2c0 = lStack_2a0;
                FUN_1444616a0(&local_138,&local_2c8);
                if (local_320 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
                break;
              }
              lVar18 = lVar18 + 0x10;
            } while (lVar18 != lVar36);
            goto LAB_14446853e;
          }
          goto LAB_144468549;
        }
      }
      else {
LAB_14446853e:
        if (local_325 == '\0') {
LAB_144468549:
          if ((int)local_298 != 3) {
            bVar39 = true;
            puVar15 = local_1b8 + (longlong)local_1b0 * 2;
            local_320 = (wchar_t *)0x0;
            local_318 = 0;
            puVar17 = local_1b8;
            if (local_1b8 == puVar15) {
LAB_1444685cd:
              pwVar27 = L"";
            }
            else {
              do {
                if (bVar39) {
                  bVar39 = false;
                }
                else {
                  FUN_141161ee0(&local_320,&DAT_146925788,1);
                }
                iVar11 = *(int *)(puVar17 + 1) + -1;
                if (*(int *)(puVar17 + 1) == 0) {
                  iVar11 = 0;
                }
                FUN_141161ee0(&local_320,*puVar17,iVar11);
                puVar17 = puVar17 + 2;
              } while (puVar17 != puVar15);
              pwVar27 = local_320;
              if ((int)local_318 == 0) goto LAB_1444685cd;
            }
            FUN_1412946f0(pwVar27);
            if (local_320 != (wchar_t *)0x0) {
              FUN_1411c4430();
            }
            puVar17 = local_218;
            if (local_210 != 0) {
              bVar7 = FUN_144461800(&local_328,local_218);
              iVar11 = 0;
              do {
                bVar7 = bVar7 ^ 1;
                iVar25 = iVar11;
                do {
                  iVar25 = iVar25 + 1;
                  if (local_210 <= iVar25) break;
                  bVar8 = FUN_144461800(&local_328,puVar17 + (longlong)iVar25 * 2);
                } while (bVar7 == (bVar8 ^ 1));
                iVar38 = iVar25 - iVar11;
                if (bVar7 == 0) {
                  FUN_141159940(puVar17 + (longlong)iVar11 * 2,iVar38);
                }
                else {
                  if (iVar37 != iVar11) {
                    memmove(puVar17 + (longlong)iVar37 * 2,puVar17 + (longlong)iVar11 * 2,
                            (longlong)iVar38 << 4);
                  }
                  iVar37 = iVar37 + iVar38;
                }
                iVar11 = iVar25;
              } while (iVar25 < local_210);
              uVar33 = local_2e4;
              local_210 = iVar37;
            }
            bVar39 = false;
            if ((int)local_298 - 1U < 2) {
              puVar17 = (undefined8 *)FUN_1412cf230(&local_2c8);
              if (*(int *)(puVar17 + 1) == 0) {
                puVar28 = &DAT_146922a20;
              }
              else {
                puVar28 = (undefined *)*puVar17;
              }
              FUN_1411af280(&local_258,puVar28);
              if (local_2c8 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              puVar17 = (undefined8 *)FUN_1412cf230(&local_2c8);
              if (iStack_250 == *(int *)(puVar17 + 1)) {
                if (1 < iStack_250) {
                  iVar37 = FUN_1411a8eb0(local_258,*puVar17);
                  bVar39 = iVar37 != 0;
                }
              }
              else {
                bVar39 = *(int *)(puVar17 + 1) + iStack_250 != 1;
              }
              if (local_2c8 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
              if (bVar39) {
                FUN_1412d7c30(&local_258);
              }
              if (local_258 != (wchar_t *)0x0) {
                FUN_1411c4430();
              }
            }
          }
        }
      }
      puVar17 = (undefined8 *)0x0;
      DAT_1488140b9 = '\0';
      uVar14 = FUN_1412842c0();
      cVar6 = FUN_1412d38c0(uVar14,L"Deterministic");
      if (cVar6 == '\0') {
        uVar14 = FUN_1412842c0();
        cVar9 = FUN_1412d38c0(uVar14,L"UseFixedTimeStep");
        if (cVar9 != '\0') goto LAB_144468788;
        uVar32 = 0;
      }
      else {
LAB_144468788:
        uVar32 = 1;
      }
      lVar18 = FUN_141255a10();
      local_c0 = *(undefined8 *)(lVar18 + 8);
      ppppppplStack_b8 = *(longlong ********)(lVar18 + 0x10);
      local_b0 = *(code **)(lVar18 + 0x18);
      pwStack_a8 = *(wchar_t **)(lVar18 + 0x20);
      local_a0 = *(longlong ********)(lVar18 + 0x28);
      local_98 = *(undefined8 *)(lVar18 + 0x30);
      local_90 = *(undefined8 *)(lVar18 + 0x38);
      local_88 = *(undefined4 *)(lVar18 + 0x40);
      uStack_84 = *(undefined4 *)(lVar18 + 0x44);
      uStack_80 = *(undefined4 *)(lVar18 + 0x48);
      uStack_7c = *(undefined4 *)(lVar18 + 0x4c);
      local_78 = *(undefined4 *)(lVar18 + 0x50);
      local_c8 = (longlong *******)CONCAT71((int7)((ulonglong)local_c8 >> 8),uVar32);
      FUN_14125df60(&local_c8);
      uVar12 = 0;
      if ((cVar6 == '\0') && (DAT_1488140b9 == '\0')) {
        uVar14 = FUN_1412842c0();
        DAT_1488140b8 = FUN_1412d38c0(uVar14,L"FixedSeed");
        if (DAT_1488140b8 != '\0') goto LAB_144468869;
        QueryPerformanceCounter(&local_2e0);
        uVar12 = local_2e0.s.LowPart;
        QueryPerformanceCounter(&local_2e0);
        uVar35 = local_2e0.s.LowPart;
      }
      else {
LAB_144468869:
        DAT_1488140b8 = '\x01';
        uVar35 = uVar12;
      }
      srand(uVar12);
      FUN_1411a40c0(uVar35);
      if ((((DAT_148b007c8 == '\0') && (u_PUKEY_GODDESS_SHOT_TRICK_14874f120[0] != L'\0')) &&
          (iVar37 = FUN_1411a8eb0(u_PUKEY_GODDESS_SHOT_TRICK_14874f120,L"None"), iVar37 != 0)) &&
         (cVar6 = FUN_1412d0dc0(), cVar6 == '\0')) {
        puVar15 = (undefined8 *)FUN_14136b870(local_228);
        if (*(int *)(puVar15 + 1) == 0) {
          puVar28 = &DAT_146922a20;
        }
        else {
          puVar28 = (undefined *)*puVar15;
        }
        FUN_1411756b0(&local_258,L"%s.%s",u_PUKEY_GODDESS_SHOT_TRICK_14874f120,puVar28);
        pwVar27 = L"";
        if (iStack_250 != 0) {
          pwVar27 = local_258;
        }
        puVar15 = (undefined8 *)FUN_1412d3e60(&local_2c8);
        if (*(int *)(puVar15 + 1) == 0) {
          local_1f8 = L"";
        }
        else {
          local_1f8 = (wchar_t *)*puVar15;
        }
        puVar15 = puVar17;
        if (local_1f8 != (wchar_t *)0x0) {
          puVar15 = (undefined8 *)wcslen(local_1f8);
        }
        local_1f0 = SUB84(puVar15,0);
        puVar15 = puVar17;
        local_1e8 = pwVar27;
        if (pwVar27 != (wchar_t *)0x0) {
          puVar15 = (undefined8 *)wcslen(pwVar27);
        }
        local_1e0 = SUB84(puVar15,0);
        FUN_1412c6290(&local_2a8,&local_1f8,2);
        if (local_2c8 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        if (local_258 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        if (local_228[0] != (longlong *)0x0) {
          FUN_1411c4430();
        }
        FUN_1412d7c30(&local_2a8);
        if (local_2a8 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
      }
      uVar14 = FUN_1411c4810();
      plVar20 = (longlong *)FUN_1411c81b0(uVar14);
      FUN_14115eda0(local_300,"PlatformFileChainElement->InitializeAfterProjectFilePath");
      for (; plVar20 != (longlong *)0x0;
          plVar20 = (longlong *)(**(code **)(*plVar20 + 0x60))(plVar20)) {
        (**(code **)(*plVar20 + 0x30))(plVar20);
      }
      switchD_1468e8979::caseD_1(local_300);
      cVar6 = FUN_1412d0dc0();
      if (cVar6 != '\0') {
        FUN_1412cf230(local_228);
        FUN_1412ca430(&local_2a8,local_228);
        FUN_1412d7c30(&local_2a8);
        if (local_2a8 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        if (local_228[0] != (longlong *)0x0) {
          FUN_1411c4430();
        }
      }
      cVar6 = FUN_1412d0dc0();
      if (cVar6 != '\0') {
        FUN_14115eda0(local_300,"IProjectManager::Get().LoadProjectFile");
        plVar20 = (longlong *)FUN_141369050();
        pcVar2 = *(code **)(*plVar20 + 0x10);
        uVar14 = FUN_1412cf230(&local_2c8);
        cVar6 = (*pcVar2)(plVar20,uVar14);
        if (local_2c8 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
        local_268 = local_268 & 0xff;
        if (cVar6 == '\0') {
          local_268 = 1;
        }
        plVar20 = (longlong *)FUN_141369050();
        cVar6 = (**(code **)(*plVar20 + 0xb0))(plVar20);
        if (cVar6 == '\0') {
LAB_144468ade:
          bVar39 = false;
        }
        else {
          local_2e4 = 1;
          uVar33 = 1;
          uVar14 = FUN_1412c98a0(&local_2c8);
          cVar6 = FUN_1412c8ad0(uVar14);
          if (cVar6 == '\0') goto LAB_144468ade;
          bVar39 = true;
          local_2e4 = 1;
        }
        if (((uVar33 & 1) != 0) && (local_2e4 = uVar33 & 0xfffffffe, local_2c8 != (wchar_t *)0x0)) {
          FUN_1411c4430();
        }
        if (bVar39) {
          uVar14 = thunk_FUN_1412e57a0();
          pwVar27 = (wchar_t *)FUN_141199b70();
          puVar22 = (undefined8 *)FUN_1412c98a0(&local_2c8);
          ppppppplStack_b8 = (longlong *******)0x146939c40;
          local_b0 = (code *)CONCAT44(local_b0._4_4_,8);
          local_c8 = (longlong *******)*puVar22;
          puVar15 = (undefined8 *)(ulonglong)(*(int *)(puVar22 + 1) - 1);
          if (*(int *)(puVar22 + 1) == 0) {
            puVar15 = puVar17;
          }
          local_c0 = CONCAT44(local_c0._4_4_,(int)puVar15);
          puVar15 = puVar17;
          pwStack_a8 = pwVar27;
          if (pwVar27 != (wchar_t *)0x0) {
            puVar15 = (undefined8 *)wcslen(pwVar27);
          }
          local_a0 = (longlong *******)CONCAT44(local_a0._4_4_,(int)puVar15);
          FUN_1412c6290(&local_258,&local_c8,3);
          pwVar27 = L"";
          if (iStack_250 != 0) {
            pwVar27 = local_258;
          }
          FUN_1412e26d0(uVar14,pwVar27,0);
          if (local_258 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
          if (local_2c8 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
        }
        if (1 < _DAT_148ad1828) {
          plVar20 = (longlong *)FUN_141369050();
          (**(code **)(*plVar20 + 0x20))(plVar20,&DAT_148ad1810,&DAT_148ad1820);
        }
        switchD_1468e8979::caseD_1(local_300);
      }
      if ((u_PUKEY_GODDESS_SHOT_TRICK_14874f120[0] != L'\0') &&
         (iVar37 = FUN_1411a8eb0(u_PUKEY_GODDESS_SHOT_TRICK_14874f120,L"None"), iVar37 != 0)) {
        pwStack_a8 = (wchar_t *)FUN_141199b70();
        local_c8 = local_180;
        ppppppplStack_b8 = (longlong *******)0x146939c40;
        local_b0 = (code *)CONCAT44(local_b0._4_4_,8);
        puVar15 = (undefined8 *)(ulonglong)((int)local_178 - 1);
        if ((int)local_178 == 0) {
          puVar15 = puVar17;
        }
        local_c0 = CONCAT44(local_c0._4_4_,(int)puVar15);
        puVar15 = puVar17;
        if (pwStack_a8 != (wchar_t *)0x0) {
          puVar15 = (undefined8 *)wcslen(pwStack_a8);
        }
        local_a0 = (longlong *******)CONCAT44(local_a0._4_4_,(int)puVar15);
        FUN_1412c6290(&local_320,&local_c8,3);
        pwVar27 = L"";
        if ((int)local_318 != 0) {
          pwVar27 = local_320;
        }
        FUN_1413161c0(pwVar27);
        uVar14 = thunk_FUN_1412e57a0();
        pwVar27 = L"";
        if ((int)local_318 != 0) {
          pwVar27 = local_320;
        }
        switchD_144bb1efb::caseD_1(uVar14,pwVar27);
        FUN_1444645a0();
        if (local_320 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
      }
      uVar14 = FUN_1411a8260();
      FUN_14115ec10(local_228,uVar14);
      FUN_14115ec10(&local_2a8,L"/Engine");
      switchD_144bb1efb::caseD_1(&local_2a8,local_228);
      if (local_2a8 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      if (local_228[0] != (longlong *)0x0) {
        FUN_1411c4430();
      }
      puVar22 = (undefined8 *)FUN_1412d3e60(&local_2c8);
      local_1e0 = 7;
      local_1f8 = (wchar_t *)*puVar22;
      puVar15 = (undefined8 *)(ulonglong)(*(int *)(puVar22 + 1) - 1);
      if (*(int *)(puVar22 + 1) == 0) {
        puVar15 = puVar17;
      }
      local_1f0 = SUB84(puVar15,0);
      local_1e8 = L"Shaders";
      FUN_1412c6290(local_150,&local_1f8,2);
      if (local_2c8 != (wchar_t *)0x0) {
        FUN_1411c4430();
      }
      cVar6 = FUN_1412c8ad0(local_150);
      if (cVar6 != '\0') {
        FUN_14115ec10(&local_2a8,L"/Project");
        switchD_144bb1efb::caseD_1(&local_2a8,local_150);
        if (local_2a8 != (wchar_t *)0x0) {
          FUN_1411c4430();
        }
      }
      FUN_14115eda0(local_300,"FTaskGraphInterface::Startup");
      uVar12 = FUN_141324110();
      FUN_141154580(uVar12);
      plVar20 = (longlong *)FUN_14114a430();
      (**(code **)(*plVar20 + 0x40))(plVar20,1);
      switchD_1468e8979::caseD_1(local_300);
      cVar6 = FUN_1411a9340();
      if (cVar6 != '\0') {
        FUN_14115eda0(local_300,"Init FQueuedThreadPool\'s");
        uVar12 = 0x20000;
        if (local_327 != '\0') {
          uVar12 = 0x100000;
        }
        local_298 = (wchar_t **)CONCAT44(local_298._4_4_,uVar12);
        puVar15 = (undefined8 *)FUN_1411cdb90(0x6d00,0x80);
        if (puVar15 != (undefined8 *)0x0) {
          local_a0 = (longlong *******)0x0;
          ppppppplStack_b8 = (longlong *******)&PTR_FUN_146926198;
          local_b0 = FUN_143149f00;
          local_c8 = (longlong *******)&LAB_141fffa90;
          FUN_1411b85a0(puVar15);
          lVar18 = 6;
          plVar20 = puVar15 + 0x10;
          *puVar15 = &PTR_caseD_13_1475535a0;
          lpCriticalSection = (LPCRITICAL_SECTION)(puVar15 + 0x245);
          do {
            *plVar20 = 0;
            lVar18 = lVar18 + -1;
            lpCriticalSection[-0x6e].LockCount = 0;
            lpCriticalSection[-0x6e].RecursionCount = 0;
            FUN_141141290(&lpCriticalSection[-0x6b].OwningThread);
            InitializeCriticalSectionAndSpinCount(lpCriticalSection + -1,4000);
            InitializeCriticalSectionAndSpinCount(lpCriticalSection,4000);
            lpCriticalSection[1].DebugInfo = (PRTL_CRITICAL_SECTION_DEBUG)0x0;
            lpCriticalSection[1].LockCount = 0;
            lpCriticalSection[1].RecursionCount = 0;
            lpCriticalSection[1].OwningThread = (HANDLE)0x0;
            lpCriticalSection[1].LockSemaphore = (HANDLE)0x0;
            *(undefined4 *)&lpCriticalSection[1].SpinCount = 0xffffffff;
            *(undefined4 *)((longlong)&lpCriticalSection[1].SpinCount + 4) = 0x20;
            DVar13 = TlsAlloc();
            *(DWORD *)&lpCriticalSection[1].SpinCount = DVar13;
            lVar36 = FUN_144d37810(0x2018);
            if (lVar36 == 0) {
              lVar36 = 0;
            }
            else {
              lVar36 = FUN_1411422a0(lVar36,0);
            }
            *(undefined4 *)(lVar36 + 0x2008) = 0;
            *plVar20 = lVar36;
            plVar20 = plVar20 + 0x240;
            lpCriticalSection[-0x6e].LockCount = (int)lVar36;
            lpCriticalSection[-0x6e].RecursionCount = (int)((ulonglong)lVar36 >> 0x20);
            lpCriticalSection = (LPCRITICAL_SECTION)&lpCriticalSection[0x73].LockCount;
          } while (lVar18 != 0);
          uVar12 = (int)local_298;
          puVar15[0xd90] = &DAT_1487f7780;
          puVar15[0xd92] = local_c8;
          puVar15[0xd97] = 0;
          if (local_c8 != (longlong *******)0x0) {
            ppppppplVar29 = (longlong *******)&ppppppplStack_b8;
            if (local_a0 != (longlong *******)0x0) {
              ppppppplVar29 = local_a0;
            }
            (*(code *)**ppppppplVar29)();
          }
          *(undefined4 *)(puVar15 + 0xd98) = 0;
          *(undefined2 *)((longlong)puVar15 + 0x6cc4) = 0;
          *(undefined1 *)((longlong)puVar15 + 0x6cc6) = 0;
          puVar17 = puVar15;
          if (local_c8 != (longlong *******)0x0) {
            ppppppplVar29 = (longlong *******)&ppppppplStack_b8;
            if (local_a0 != (longlong *******)0x0) {
              ppppppplVar29 = local_a0;
            }
            (*(code *)(*ppppppplVar29)[2])();
          }
        }
        _DAT_14880f190 = puVar17;
        _DAT_14880f1a0 = (undefined8 *)FUN_1411bbfb0();
        local_348 = (wchar_t **)0x147553d70;
        (**(code **)*_DAT_14880f1a0)(_DAT_14880f1a0,2,uVar12,4);
        switchD_1468e8979::caseD_1(local_300);
      }
      pwVar27 = (wchar_t *)0x0;
      FUN_1412b7870(2);
      switchD_144bb1efb::caseD_1();
      FUN_1412b7870(3);
      FUN_14115eda0(local_300,"LoadCoreModules");
      FUN_1414d03f0();
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"CoreUObject");
      lVar18 = FUN_1412e6680(uVar14,*puVar17,0);
      cVar6 = (char)local_268;
      if (lVar18 == 0) {
        cVar6 = '\x01';
      }
      switchD_1468e8979::caseD_1(local_300);
      uVar14 = FUN_1412842c0();
      cVar9 = FUN_1412d38c0(uVar14,L"DumpEarlyConfigReads");
      local_328 = cVar9;
      uVar14 = FUN_1412842c0();
      local_2b8 = FUN_1412d38c0(uVar14,L"DumpEarlyPakFileReads");
      uVar14 = FUN_1412842c0();
      local_2e8[0] = FUN_1412d38c0(uVar14,L"ForceQuitAfterEarlyReads");
      if (cVar9 != '\0') {
        switchD_144bb1efb::caseD_1();
      }
      FUN_143050880();
      _DAT_148838db8 = _DAT_148ad17f0;
      FUN_14117b8e0();
      FUN_141288cd0();
      FUN_14115eda0(local_300,"LoadPreInitModules");
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"Engine");
      FUN_1412e6680(uVar14,*puVar17,0);
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"Renderer");
      FUN_1412e6680(uVar14,*puVar17,0);
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"AnimGraphRuntime");
      FUN_1412e6680(uVar14,*puVar17,0);
      if (DAT_1489c3af4 == '\0') {
        thunk_FUN_1412e57a0();
        puVar17 = (undefined8 *)FUN_141304350(&local_2e0,"SlateRHIRenderer");
        uVar14 = *puVar17;
        uVar16 = thunk_FUN_1412e57a0();
        FUN_1412e66a0(uVar16,uVar14);
      }
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"Landscape");
      FUN_1412e6680(uVar14,*puVar17,0);
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"RHICore");
      FUN_1412e6680(uVar14,*puVar17,0);
      uVar14 = thunk_FUN_1412e57a0();
      puVar17 = (undefined8 *)FUN_141304720(&local_2e0,L"RenderCore");
      FUN_1412e6680(uVar14,*puVar17,0);
      switchD_1468e8979::caseD_1(local_300);
      FUN_1412bc510(&DAT_148632738,&local_2e0,switchD_144bb1efb::caseD_1);
      FUN_1412bc510(&DAT_148632750,&local_2e0,switchD_144bb1efb::caseD_1);
      FUN_1412bc510(&DAT_148632768,&local_2e0,switchD_144bb1efb::caseD_1);
      FUN_1412bc510(&DAT_148632780,&local_2e0,switchD_144bb1efb::caseD_1);
      if (local_327 != '\0') {
        uVar14 = FUN_1411f0880(&local_2c8,L"Engine",L"EditorNotSupported",
                               L"Editor not supported in this mode.");
        FUN_1412d35b0(0,uVar14);
        if (local_2c8 != (wchar_t *)0x0) {
          (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
        }
        FUN_141328630(0,L"FEngineLoop::PreInitPreStartupScreen.bHasEditorToken");
        cVar6 = '\x01';
      }
      FUN_14115eda0(&local_288,"AppInit");
      if (cVar6 == '\0') {
        cVar6 = FUN_144461db0();
        if (cVar6 == '\0') {
          switchD_1468e8979::caseD_1(&local_288);
        }
        else {
          switchD_1468e8979::caseD_1(&local_288);
          uVar14 = FUN_1412842c0();
          cVar6 = FUN_1412d38c0(uVar14,L"NoLogThread");
          if (cVar6 == '\0') {
            uVar14 = FUN_1412cdfb0();
            FUN_1412dc340(uVar14);
          }
          cVar6 = FUN_1411a9340();
          if (cVar6 != '\0') {
            FUN_14115eda0(local_300,"GIOThreadPool->Create");
            _DAT_14880f198 = (undefined8 *)FUN_1411bbfb0();
            uVar12 = FUN_14119e400();
            local_348 = (wchar_t **)0x147553f78;
            (**(code **)*_DAT_14880f198)(_DAT_14880f198,uVar12,0x18000,1);
            switchD_1468e8979::caseD_1(local_300);
          }
          uVar35 = _DAT_146952cf4;
          uVar12 = _DAT_14692631c;
          switchD_144bb1efb::caseD_1(1,_DAT_146952cf4,_DAT_14692631c);
          FUN_14115eda0(local_300,"System settings and cvar init");
          FUN_142f09040(&PTR_PTR_1486caa90,local_327);
          local_2e0.QuadPart = 0;
          puVar28 = &DAT_146922a20;
          if (_DAT_148842f18 != 0) {
            puVar28 = _DAT_148842f10;
          }
          local_348 = (wchar_t **)0x0;
          FUN_1412a50a0(L"/Script/Engine.RendererSettings",puVar28,0x4000000,0);
          local_2e0.QuadPart = 0;
          puVar28 = &DAT_146922a20;
          if (_DAT_148842f18 != 0) {
            puVar28 = _DAT_148842f10;
          }
          local_348 = (wchar_t **)0x0;
          FUN_1412a50a0(L"/Script/Engine.RendererOverrideSettings",puVar28,0x4000000,0);
          local_2e0.QuadPart = 0;
          puVar28 = &DAT_146922a20;
          if (_DAT_148842f18 != 0) {
            puVar28 = _DAT_148842f10;
          }
          local_348 = (wchar_t **)0x0;
          FUN_1412a50a0(L"/Script/Engine.StreamingSettings",puVar28,0x4000000,0);
          local_2e0.QuadPart = 0;
          puVar28 = &DAT_146922a20;
          if (_DAT_148842f18 != 0) {
            puVar28 = _DAT_148842f10;
          }
          local_348 = (wchar_t **)0x0;
          FUN_1412a50a0(L"/Script/Engine.GarbageCollectionSettings",puVar28,0x4000000,0);
          local_2e0.QuadPart = 0;
          puVar28 = &DAT_146922a20;
          if (_DAT_148842f18 != 0) {
            puVar28 = _DAT_148842f10;
          }
          local_348 = (wchar_t **)0x0;
          FUN_1412a50a0(L"/Script/Engine.NetworkSettings",puVar28,0x4000000,0);
          if ((local_324[0] == '\0') && (local_325 == '\0')) {
            FUN_142895750(1);
          }
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"InitScalabilitySystem");
          FUN_142d84d40();
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"InitializeCVarsForActiveDeviceProfile");
          FUN_1427e29c0(0,0,0);
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"Scalability::LoadState");
          if ((local_327 == '\0') || (puVar28 = &DAT_148842f40, _DAT_148842f48 < 2)) {
            puVar28 = &DAT_148842fd0;
          }
          FUN_142d86590(puVar28);
          switchD_1468e8979::caseD_1(local_300);
          cVar6 = FUN_1411ac6b0();
          if (cVar6 != '\0') {
            DAT_1489b4bed = 1;
          }
          FUN_14115eda0(local_300,"LoadConsoleVariablesFromINI");
          FUN_14128b600();
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"Platform Initialization");
          FUN_141325950();
          FUN_1415adc30();
          FUN_141321420();
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"AutoRTFM");
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"InitDerivedData");
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(local_300,"InitIoDispatcher");
          FUN_14123b9a0();
          switchD_1468e8979::caseD_1(local_300);
          uVar14 = thunk_FUN_1412e57a0();
          puVar17 = (undefined8 *)FUN_141304350(&local_2e0,"IoStoreOnDemandCore");
          FUN_1412e6680(uVar14,*puVar17,0);
          if (_DAT_148838db8 != (undefined8 *)0x0) {
            puVar28 = &DAT_146922a20;
            if (_DAT_148842fc8 != 0) {
              puVar28 = _DAT_148842fc0;
            }
            FUN_14115f9e0(_DAT_148838db8 + 2,puVar28);
          }
          switchD_144bb1efb::caseD_1(2,uVar35,uVar12);
          pwVar23 = (wchar_t *)FUN_144d37810(0x60);
          ppwVar31 = _DAT_148838dc0;
          if (pwVar23 == (wchar_t *)0x0) {
            pwVar23 = pwVar27;
            uVar33 = local_2e4;
          }
          else {
            uVar33 = local_2e4 | 2;
            local_2e4 = uVar33;
            uVar14 = FUN_1411f0880(&local_2c8,L"EngineLoop",L"EngineLoop_Initializing",
                                   L"Initializing...");
            local_348 = ppwVar31;
            FUN_1412c1de0(pwVar23,_DAT_1469263f0,uVar14,1);
            FUN_1412d0400(pwVar23);
          }
          lVar18 = local_1a8;
          *(wchar_t **)(local_1a8 + 0x90) = pwVar23;
          if (((uVar33 & 2) != 0) && (local_2e4 = uVar33 & 0xfffffffd, local_2c8 != (wchar_t *)0x0))
          {
            (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
          }
          ppwVar31 = *(wchar_t ***)(lVar18 + 0x90);
          local_298 = ppwVar31;
          cVar6 = FUN_1413175e0();
          if (cVar6 == '\0') {
            FUN_141328630(0,L"FEngineLoop::PreInitPreStartupScreen.CommandLineCommands");
          }
          uVar5 = DAT_148842e03;
          uVar32 = DAT_148842e02;
          cVar6 = DAT_148842df1;
          local_198 = 0;
          local_1a0 = pwVar27;
          local_194 = local_198;
          if ((((*local_1d8 == '\0') && (*local_1d0 == '\0')) && (*local_1c8 == '\0')) &&
             (*local_1c0 == '\0')) {
            DAT_148842e02 = 1;
            DAT_148842e03 = 1;
            DAT_148842df1 = 1;
            for (puVar17 = local_218; puVar17 != local_218 + (longlong)local_210 * 2;
                puVar17 = puVar17 + 2) {
              _Src = (short *)*puVar17;
              if (*_Src != 0x2d) {
                iVar37 = *(int *)(puVar17 + 1);
                local_310 = (wchar_t *)0x0;
                local_308 = (wchar_t *)CONCAT44(local_308._4_4_,iVar37);
                if (iVar37 == 0) {
                  local_308 = (wchar_t *)0x0;
                }
                else {
                  local_338 = (longlong)&local_308 + 4;
                  local_348 = &local_310;
                  local_340 = CONCAT44(local_340._4_4_,iVar37);
                  FUN_14115d520(2,2,iVar37,0);
                  memcpy(local_310,_Src,(longlong)iVar37 * 2);
                }
                cVar10 = FUN_141166a80(&local_310,L"Commandlet",10,1);
                if (cVar10 == '\0') {
                  FUN_141161ee0(&local_310,L"Commandlet",10);
                }
                if ((int)local_308 == 0) {
                  local_258 = L"";
LAB_1444698da:
                  sVar19 = wcslen(local_258);
                  iStack_250 = (int)sVar19;
                }
                else {
                  iStack_250 = 0;
                  local_258 = local_310;
                  if (local_310 != (wchar_t *)0x0) goto LAB_1444698da;
                }
                uVar14 = FUN_1413dfda0(0);
                lStack_2c0 = CONCAT44(uStack_24c,iStack_250);
                local_348 = (wchar_t **)0x1475541d8;
                local_2c8 = local_258;
                lVar18 = FUN_1414ff5c0(uVar14,&local_2c8,0,3);
                if (lVar18 != 0) {
                  iVar37 = (int)local_308 + -1;
                  if ((int)local_308 == 0) {
                    iVar37 = 0;
                  }
                  FUN_1411624c0(&local_1a0,local_310,iVar37);
                }
                if (local_310 != (wchar_t *)0x0) {
                  FUN_1411c4430();
                }
                ppwVar31 = local_298;
                break;
              }
            }
          }
          DAT_148842df1 = cVar6;
          DAT_148842e02 = uVar32;
          DAT_148842e03 = uVar5;
          if (1 < local_198) {
            local_2a8 = local_1a0;
            iVar37 = local_198 + -1;
            if (local_198 == 0) {
              iVar37 = 0;
            }
            lStack_2a0 = CONCAT44(lStack_2a0._4_4_,iVar37);
            local_2c8 = local_1a0;
            lStack_2c0 = lStack_2a0;
            FUN_1444616a0(&local_138,&local_2c8);
          }
          if (((*local_1d8 == '\0') && (*local_1d0 == '\0')) &&
             ((*local_1c8 == '\0' && (*local_1c0 == '\0')))) {
            local_326 = '\x01';
            for (puVar17 = local_218; puVar17 != local_218 + (longlong)local_210 * 2;
                puVar17 = puVar17 + 2) {
              if (*(short *)*puVar17 != 0x2d) {
                FUN_14115f950(&local_208);
                break;
              }
            }
            DAT_148842e02 = 1;
            DAT_148842e03 = 0;
          }
          if (((_DAT_148ad17f8 == 0) && (local_327 == '\0')) &&
             ((local_326 == '\0' && (local_324[0] == '\0')))) {
            FUN_14115eda0(local_300,"InitializeStdOutDevice");
            FUN_144464270();
            switchD_1468e8979::caseD_1(local_300);
          }
          FUN_14115eda0(local_300,"IPlatformFeaturesModule::Get()");
          if (_DAT_14896fff8 == (undefined8 *)0x0) {
            lVar18 = FUN_14131d840();
            if (lVar18 != 0) {
              puVar17 = (undefined8 *)FUN_141304720(&local_2e0,lVar18);
              uVar14 = *puVar17;
              uVar16 = thunk_FUN_1412e57a0();
              _DAT_14896fff8 = (undefined8 *)FUN_1412e66a0(uVar16,uVar14);
              goto LAB_144469a9c;
            }
            _DAT_14896fff8 = (undefined8 *)FUN_144d37810(8);
            if (_DAT_14896fff8 == (undefined8 *)0x0) {
              _DAT_14896fff8 = (undefined8 *)0x0;
            }
            else {
              *_DAT_14896fff8 = &PTR_FUN_146f0feb8;
            }
          }
          else {
LAB_144469a9c:
          }
          switchD_1468e8979::caseD_1(local_300);
          FUN_14115eda0(&local_288,"InitGamePhys");
          cVar6 = FUN_142c7ea00();
          if (cVar6 == '\0') {
LAB_14446a6e5:
            switchD_1468e8979::caseD_1(&local_288);
          }
          else {
            switchD_1468e8979::caseD_1(&local_288);
            cVar6 = FUN_1413216e0();
            if (cVar6 != '\0') {
              uVar14 = FUN_1412842c0();
              cVar6 = FUN_1412d38c0(uVar14,L"Multiprocess");
              if (cVar6 == '\0') {
                FUN_14115eda0(local_300,"FPlatformProcess::CleanShaderWorkingDirectory");
                ppppppplVar24 = (longlong *******)FUN_1430fd440();
                uStack_284 = 1;
                local_288 = 0;
                local_278 = 0xffffffff;
                ppppppplVar29 = ppppppplVar24 + 2;
                uStack_274 = 0;
                uStack_270 = 0;
                ppppppplStack_280 = ppppppplVar29;
                if (*(int *)(ppppppplVar24 + 5) != 0) {
                  FUN_141149f80(&local_288);
                }
                iVar37 = *(int *)(ppppppplVar24 + 5);
                local_c0 = CONCAT44(uStack_284,local_288);
                local_b0 = (code *)CONCAT44(uStack_274,local_278);
                pwStack_a8 = (wchar_t *)CONCAT44(uStack_26c,uStack_270);
                local_1e8 = (wchar_t *)CONCAT44(iVar37,-1 << ((byte)iVar37 & 0x1f));
                ppppppplStack_b8 = ppppppplStack_280;
                local_c8 = ppppppplVar24;
                local_a0 = ppppppplVar24;
                while( true ) {
                  lVar18 = (longlong)local_b0._4_4_;
                  if (((local_b0._4_4_ == iVar37) && (ppppppplStack_b8 == ppppppplVar29)) &&
                     (local_c8 == ppppppplVar24)) break;
                  pppppplVar3 = *local_c8;
                  uVar14 = FUN_141317000();
                  lVar36 = FUN_14115ec10(&local_2c8,uVar14);
                  iVar25 = *(int *)(pppppplVar3 + lVar18 * 5 + 3);
                  iVar38 = 0;
                  iVar11 = iVar25 + -1;
                  if (iVar25 == 0) {
                    iVar11 = 0;
                  }
                  if ((*(int *)(lVar36 + 8) == 0) && (iVar11 + 1 != 0)) {
                    iVar38 = 1;
                  }
                  FUN_141158d00(&local_320,lVar36,iVar11 + 1 + iVar38);
                  FUN_141174930(&local_320,pppppplVar3[lVar18 * 5 + 2],iVar11);
                  if (local_2c8 != (wchar_t *)0x0) {
                    FUN_1411c4430();
                  }
                  plVar20 = (longlong *)FUN_1411b0700();
                  pwVar27 = L"";
                  if ((int)local_318 != 0) {
                    pwVar27 = local_320;
                  }
                  (**(code **)(*plVar20 + 0x100))(plVar20,&local_310,pwVar27);
                  FUN_1412c6260(&local_320,0);
                  iVar11 = (int)local_318;
                  if (iVar11 == (int)local_308) {
                    if (iVar11 < 2) {
                      bVar39 = false;
                    }
                    else {
                      iVar11 = FUN_1411a8eb0(local_320,local_310);
                      bVar39 = iVar11 != 0;
                    }
                  }
                  else {
                    bVar39 = iVar11 + (int)local_308 != 1;
                  }
                  if (bVar39) {
                    plVar20 = (longlong *)FUN_1411b0700();
                    pwVar27 = L"";
                    if ((int)local_308 != 0) {
                      pwVar27 = local_310;
                    }
                    (**(code **)(*plVar20 + 0x60))(plVar20,pwVar27,0,1);
                  }
                  if (local_310 != (wchar_t *)0x0) {
                    FUN_1411c4430();
                  }
                  if (local_320 != (wchar_t *)0x0) {
                    FUN_1411c4430();
                  }
                  local_b0 = (code *)CONCAT44(local_b0._4_4_,(uint)local_b0 & ~local_c0._4_4_);
                  FUN_141149f80(&local_c0);
                }
                FUN_14118ee00();
                switchD_1468e8979::caseD_1(local_300);
                ppwVar31 = local_298;
                cVar9 = local_328;
              }
            }
            piVar34 = (int *)&DAT_00000008;
            FUN_1412049e0();
            FUN_141785280(0);
            FUN_1429330c0();
            cVar6 = FUN_14125e290();
            if (cVar6 != '\0') {
              local_348 = (wchar_t **)&DAT_148842f10;
              local_328 = '\0';
              FUN_141284ab0(_DAT_148838da8,L"Audio",L"UseAudioThread",&local_328);
              FUN_142598d50(local_328);
            }
            uVar14 = FUN_1411fe4f0();
            FUN_14121a0d0(uVar14);
            if ((local_326 == '\0') && (local_327 == '\0')) {
              FUN_1415356a0();
              FUN_141785420();
            }
            else {
              cVar6 = FUN_1411a9340();
              if (cVar6 != '\0') {
                uVar14 = FUN_1412842c0();
                cVar6 = FUN_1412d38c0(uVar14,L"RenderOffScreen");
                if (cVar6 == '\0') {
                  FUN_14115eda0(local_300,"FPlatformSplash::Show()");
                  FUN_1415cdd20();
                  switchD_1468e8979::caseD_1(local_300);
                }
              }
              FUN_14115eda0(&local_288,"FSlateApplication::Create()");
              FUN_14177c220();
              switchD_1468e8979::caseD_1(&local_288);
            }
            switchD_144bb1efb::caseD_1(3,uVar35,uVar12);
            uVar14 = FUN_1411e5940(&local_2c8);
            FUN_1412c9800(ppwVar31,_DAT_1469698b0,uVar14);
            if (local_2c8 != (wchar_t *)0x0) {
              (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
            }
            uVar14 = FUN_1413ac2d0();
            ppppppplStack_b8 = (longlong *******)&PTR_FUN_146926198;
            local_a0 = (longlong *******)0x0;
            local_b0 = FUN_144460640;
            local_c8 = (longlong *******)&LAB_1416713c0;
            FUN_1413af600(uVar14,&local_c8);
            FUN_14115eda0(local_300,"FShaderParametersMetadataRegistration::CommitAll()");
            FUN_14310d930();
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(local_300,"FShaderTypeRegistration::CommitAll()");
            FUN_1430e0160();
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(local_300,"FUniformBufferStruct::InitializeStructs()");
            FUN_143112800();
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(local_300,"PreInitHMDDevice()");
            FUN_144465900();
            switchD_1468e8979::caseD_1(local_300);
            FUN_1412b7870(6);
            uVar14 = FUN_1411f0880(&local_2c8,L"LaunchEngineLoop",L"InitializingRHI",
                                   L"Initializing Render Hardware Interface...");
            FUN_1412c9800(ppwVar31,_DAT_1469698b0,uVar14);
            if (local_2c8 != (wchar_t *)0x0) {
              (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
            }
            FUN_14115eda0(local_300,"RHIInit");
            FUN_1431454f0(local_327);
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(local_300,"PipelineStateCacheInit");
            FUN_143160b80();
            switchD_1468e8979::caseD_1(local_300);
            FUN_14129ff70(&local_328,L"Initializing Render Settings");
            FUN_14115eda0(local_300,"RenderUtilsInit");
            FUN_1430ef3f0();
            switchD_1468e8979::caseD_1(local_300);
            FUN_1412a12a0(&local_328);
            FUN_14115eda0(&local_288,"FShaderCodeLibrary::InitForRuntime");
            FUN_143112280(_DAT_1489c2300);
            switchD_1468e8979::caseD_1(&local_288);
            FUN_14115eda0(local_300,"FShaderPipelineCache::Initialize");
            FUN_143112740(_DAT_1489c2300);
            switchD_1468e8979::caseD_1(local_300);
            local_348 = (wchar_t **)&DAT_148842fc0;
            local_328 = '\0';
            FUN_141284ab0(_DAT_148838da8,L"CookedEditorSettings",L"bSupportCookedEditor",&local_328)
            ;
            cVar6 = local_328;
            bVar7 = switchD_1468e84b9::caseD_5();
            FUN_1430f07e0((uint)bVar7 * 2 | (uint)(cVar6 != '\0'));
            FUN_14115eda0(local_300,"GetRendererModule");
            FUN_1428490d0();
            switchD_1468e8979::caseD_1(local_300);
            cVar6 = FUN_1430fd5b0();
            if (cVar6 != '\0') {
              FUN_14129ff70(&local_328,L"Initializing Shader Types");
              FUN_14115eda0(local_300,"InitializeShaderTypes");
              FUN_143100ce0();
              switchD_1468e8979::caseD_1(local_300);
              FUN_1412a12a0(&local_328);
            }
            FUN_1412b7870(7);
            uVar14 = FUN_1411f0880(&local_2c8,L"LaunchEngineLoop",L"CompileGlobalShaderMap",
                                   L"Compiling Global Shaders...");
            FUN_1412c9800(ppwVar31,_DAT_146a1f578,uVar14);
            if (local_2c8 != (wchar_t *)0x0) {
              (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
            }
            cVar6 = FUN_1430fd520();
            if (cVar6 != '\0') {
              FUN_14115eda0(&local_288,"CompileGlobalShaderMap");
              FUN_142d77770(0);
              if (DAT_148842e0a != '\0') goto LAB_14446a6e5;
              switchD_1468e8979::caseD_1(&local_288);
            }
            uVar14 = FUN_1411e5940(&local_2c8);
            FUN_1412c9800(ppwVar31,_DAT_1469698b0,uVar14);
            if (local_2c8 != (wchar_t *)0x0) {
              (**(code **)(*(longlong *)local_2c8 + 0x10))(local_2c8,&local_298);
            }
            FUN_14115eda0(local_300,"CreateMoviePlayer");
            FUN_14305ef40();
            switchD_1468e8979::caseD_1(local_300);
            cVar6 = FUN_1430613b0();
            if (cVar6 != '\0') {
              FUN_14115eda0(local_300,"FPreLoadScreenManager::Create");
              FUN_143182950();
              FUN_143183720();
              switchD_1468e8979::caseD_1(local_300);
            }
            FUN_14115eda0(local_300,"PostInitRHI");
            local_340 = (longlong)&local_308 + 4;
            local_310 = (wchar_t *)0x0;
            local_308 = (wchar_t *)0x0;
            local_348 = (wchar_t **)&local_308;
            FUN_14113f800(4,4,0x5e,&local_310);
            puVar30 = (undefined4 *)&DAT_148633088;
            lVar18 = 0;
            do {
              *(undefined4 *)((longlong)local_310 + lVar18) = *puVar30;
              puVar1 = puVar30 + 0xc;
              puVar30 = puVar30 + 0x18;
              *(undefined4 *)((longlong)local_310 + lVar18 + 4) = *puVar1;
              lVar18 = lVar18 + 8;
            } while ((longlong)puVar30 < 0x148634228);
            FUN_143146100(&local_310);
            if ((*(int *)(*(longlong *)
                           ((longlong)ThreadLocalStoragePointer + (ulonglong)__tls_index * 8) +
                         0x132c) < _DAT_1488100e4) &&
               (FUN_1467caa68(&DAT_1488100e4), _DAT_1488100e4 == -1)) {
              uVar14 = FUN_1412842c0();
              DAT_1488100e3 = FUN_1412d38c0(uVar14,L"nullrhi");
              _Init_thread_footer(&DAT_1488100e4);
            }
            if (((DAT_148842df1 == '\0') || (DAT_148842e00 != '\0')) && (DAT_1488100e3 == '\0')) {
              FUN_14311f730(&local_328,_DAT_1489c2300);
              switchD_144bb1efb::caseD_1(&local_328);
              local_a0 = (longlong *******)0x0;
              ppppppplStack_b8 = (longlong *******)&PTR_caseD_6_14692aa80;
              local_b0 = FUN_144460600;
              local_c8 = (longlong *******)&LAB_1416713c0;
              FUN_144460cb0(&local_c8);
              if (local_c8 != (longlong *******)0x0) {
                ppppppplVar29 = (longlong *******)&ppppppplStack_b8;
                if (local_a0 != (longlong *******)0x0) {
                  ppppppplVar29 = local_a0;
                }
                (*(code *)(*ppppppplVar29)[2])();
              }
            }
            if (local_310 != (wchar_t *)0x0) {
              FUN_1411c4430();
            }
            switchD_1468e8979::caseD_1(local_300);
            FUN_1430e9490();
            switchD_144bb1efb::caseD_1(4,uVar35,uVar12);
            if (DAT_148842df1 != '\0') {
              FUN_14115eda0(&local_288,"LoadModulesForProject(ELoadingPhase::PostSplashScreen)");
              plVar20 = (longlong *)FUN_141369050();
              cVar6 = (**(code **)(*plVar20 + 0x18))(plVar20,2);
              if (cVar6 != '\0') {
                plVar20 = (longlong *)FUN_141368fd0();
                cVar6 = (**(code **)(*plVar20 + 0x20))(plVar20,2);
                if (cVar6 != '\0') {
                  switchD_1468e8979::caseD_1(&local_288);
                  lVar18 = local_1a8;
                  goto LAB_14446a629;
                }
              }
              goto LAB_14446a6e5;
            }
            if (DAT_1489c3af4 == '\0') {
              thunk_FUN_1412e57a0();
              puVar17 = (undefined8 *)FUN_141304350(&local_298,"SlateRHIRenderer");
              uVar14 = *puVar17;
              uVar16 = thunk_FUN_1412e57a0();
              plVar20 = (longlong *)FUN_1412e5740(uVar16,uVar14);
              ppwVar31 = &local_2c8;
              uVar33 = local_2e4 | 8;
            }
            else {
              thunk_FUN_1412e57a0();
              puVar17 = (undefined8 *)FUN_141304350(&local_2e0,"SlateNullRenderer");
              uVar14 = *puVar17;
              uVar16 = thunk_FUN_1412e57a0();
              plVar20 = (longlong *)FUN_1412e66a0(uVar16,uVar14);
              ppwVar31 = &local_2a8;
              uVar33 = local_2e4 | 4;
            }
            puVar17 = (undefined8 *)(**(code **)(*plVar20 + 0x40))(plVar20,ppwVar31);
            lVar36 = puVar17[1];
            pwVar27 = (wchar_t *)*puVar17;
            if (lVar36 != 0) {
              piVar34 = (int *)(lVar36 + 8);
              LOCK();
              *piVar34 = *piVar34 + 1;
              UNLOCK();
            }
            if ((uVar33 & 8) != 0) {
              FUN_141151540(lStack_2c0);
            }
            if ((uVar33 & 4) != 0) {
              FUN_141151540(lStack_2a0);
            }
            if (lVar36 != 0) {
              piVar34 = (int *)(lVar36 + 8);
              LOCK();
              *piVar34 = *piVar34 + 1;
              UNLOCK();
            }
            FUN_14115eda0(local_300,"CurrentSlateApp.InitializeRenderer");
            plVar20 = _DAT_148946490;
            lVar18 = *_DAT_148946490;
            if (lVar36 != 0) {
              LOCK();
              *piVar34 = *piVar34 + 1;
              UNLOCK();
            }
            local_2a8 = pwVar27;
            lStack_2a0 = lVar36;
            (**(code **)(lVar18 + 0x1b8))(plVar20,&local_2a8,0);
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(local_300,"FEngineFontServices::Create");
            FUN_142f69280();
            switchD_1468e8979::caseD_1(local_300);
            FUN_14115eda0(&local_288,"LoadModulesForProject(ELoadingPhase::PostSplashScreen)");
            plVar20 = (longlong *)FUN_141369050();
            cVar6 = (**(code **)(*plVar20 + 0x18))(plVar20,2);
            if (cVar6 == '\0') {
LAB_14446a5ad:
              switchD_1468e8979::caseD_1(&local_288);
              FUN_141151540(lVar36);
              FUN_141151540(lVar36);
            }
            else {
              plVar20 = (longlong *)FUN_141368fd0();
              cVar6 = (**(code **)(*plVar20 + 0x20))(plVar20,2);
              if (cVar6 == '\0') goto LAB_14446a5ad;
              switchD_1468e8979::caseD_1(&local_288);
              FUN_14115eda0(&local_288,"PlayFirstPreLoadScreen");
              lVar18 = FUN_143183720();
              if (lVar18 != 0) {
                FUN_14115eda0(local_300,
                              "PlayFirstPreLoadScreen - FPreLoadScreenManager::Get()->Initialize");
                uVar14 = FUN_143183720();
                FUN_143184880(uVar14,pwVar27);
                switchD_1468e8979::caseD_1(local_300);
                uVar14 = FUN_143183720();
                cVar6 = FUN_1431847e0(uVar14,0);
                if (cVar6 != '\0') {
                  uVar14 = FUN_143183720();
                  FUN_143186ef0(uVar14,0);
                }
              }
              switchD_1468e8979::caseD_1(&local_288);
              lVar18 = local_1a8;
              if (lVar36 != 0) {
                LOCK();
                *(int *)(lVar36 + 8) = *(int *)(lVar36 + 8) + 1;
                UNLOCK();
              }
              uVar14 = *(undefined8 *)(local_1a8 + 0xa0);
              *(wchar_t **)(local_1a8 + 0x98) = pwVar27;
              *(longlong *)(local_1a8 + 0xa0) = lVar36;
              FUN_141151540(uVar14);
              FUN_141151540(lVar36);
              FUN_141151540(lVar36);
LAB_14446a629:
              *(undefined1 *)(lVar18 + 0x61) = local_2b8;
              *(undefined1 *)(lVar18 + 0x62) = local_2e8[0];
              *(char *)(lVar18 + 0x65) = local_327;
              *(char *)(lVar18 + 0x60) = cVar9;
              *(undefined1 *)(lVar18 + 99) = 0;
              *(char *)(lVar18 + 0x66) = local_326;
              if (local_326 == '\0') {
LAB_14446a692:
LAB_14446a695:
                uVar32 = 0;
                iVar37 = (int)local_200;
              }
              else {
                iVar37 = (int)local_200 + -1;
                if ((int)local_200 == 0) {
                  iVar37 = 0;
                }
                if (iVar37 == 0) goto LAB_14446a695;
                local_340 = CONCAT44(local_340._4_4_,0xffffffff);
                local_348 = (wchar_t **)((ulonglong)local_348 & 0xffffffff00000000);
                iVar37 = FUN_141167500(&local_208,&DAT_1469372b0,1,1);
                if (iVar37 != -1) goto LAB_14446a692;
                uVar32 = 1;
                iVar37 = (int)local_200;
              }
              iVar11 = iVar37 + -1;
              *(undefined1 *)(lVar18 + 0x68) = uVar32;
              *(undefined1 *)(lVar18 + 0x67) = uVar32;
              if (iVar37 == 0) {
                iVar11 = 0;
              }
              FUN_1411624c0(lVar18 + 0x70,local_208,iVar11);
              iVar37 = (int)local_188 + -1;
              if ((int)local_188 == 0) {
                iVar37 = 0;
              }
              FUN_1411624c0(lVar18 + 0x80,local_190,iVar37);
              FUN_141509810();
            }
          }
          if (local_1a0 != (wchar_t *)0x0) {
            FUN_1411c4430();
          }
        }
      }
      else {
        FUN_144462060();
        switchD_1468e8979::caseD_1(&local_288);
      }
      if (local_150[0] != 0) {
        FUN_1411c4430();
      }
      FUN_141159940(local_248,local_240 & 0xffffffff);
      if (local_248 != 0) {
        FUN_1411c4430();
      }
      FUN_141159940(local_238,local_230 & 0xffffffff);
      if (local_238 != 0) {
        FUN_1411c4430();
      }
      if (local_190 != 0) {
        FUN_1411c4430();
      }
      if (local_160 != 0) {
        FUN_1411c4430();
      }
      FUN_141159940(local_1b8,local_1b0);
      if (local_1b8 != (undefined8 *)0x0) {
        FUN_1411c4430();
      }
      FUN_141159940(local_218,local_210);
      if (local_218 != (undefined8 *)0x0) {
        FUN_1411c4430();
      }
      if (local_208 != 0) {
        FUN_1411c4430();
      }
    }
    else {
      FUN_14122a0f0(&local_320);
    }
    if (local_180 != (longlong *******)0x0) {
      FUN_1411c4430();
    }
  }
  if (local_170 != (undefined *)0x0) {
    FUN_1411c4430();
  }
LAB_14446a7fb:
  switchD_1468e8979::caseD_1(local_f8);
  FUN_1412e6df0();
}

