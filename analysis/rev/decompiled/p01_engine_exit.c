// Decompiled by Ghidra headless (p01 pipeline): engine_exit / p01_engine_exit
// Requested address: 0x144462f70
// Function entry: 0x144462f70
// Ghidra function: FUN_144462f70  namespace: Global
// Body addresses: 885
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144462f70(longlong *param_1)

{
  char cVar1;
  undefined8 uVar2;
  longlong lVar3;
  longlong *plVar4;
  undefined8 *puVar5;
  undefined1 local_res8 [8];
  longlong local_38;
  undefined8 uStack_30;
  undefined1 local_28 [32];
  
  uVar2 = FUN_1411688d0();
  FUN_141178b20(uVar2);
  (**(code **)(*param_1 + 0x10))(param_1);
  DAT_148842e05 = 0;
  _DAT_148838db8 = 0;
  FUN_1411d12d0(&DAT_1487071d0,param_1);
  lVar3 = FUN_143183720();
  if (lVar3 != 0) {
    uVar2 = FUN_143183720();
    cVar1 = FUN_143184710(uVar2,2);
    if (cVar1 != '\0') {
      uVar2 = FUN_143183720();
      FUN_143187450(uVar2,1);
      uVar2 = FUN_143183720();
      FUN_143187670(uVar2);
    }
    FUN_143182d20();
  }
  uVar2 = FUN_142532b70();
  FUN_1425476f0(uVar2);
  lVar3 = param_1[8];
  if (lVar3 != 0) {
    FUN_141151540(*(undefined8 *)(lVar3 + 8));
    FUN_144d37880(lVar3,0x10);
  }
  puVar5 = (undefined8 *)param_1[9];
  param_1[8] = 0;
  if (puVar5 != (undefined8 *)0x0) {
    (**(code **)*puVar5)(puVar5,1);
  }
  param_1[9] = 0;
  if ((longlong *)param_1[10] != (longlong *)0x0) {
    (**(code **)(*(longlong *)param_1[10] + 0x10))();
    local_38 = 0;
    uStack_30 = 0;
    if (param_1 + 10 != &local_38) {
      param_1[10] = 0;
      FUN_1411430f0(param_1 + 0xb,&uStack_30);
    }
    FUN_141151540(uStack_30);
  }
  if (_DAT_14896ceb0 != (longlong *)0x0) {
    (**(code **)(*_DAT_14896ceb0 + 0x50))(_DAT_14896ceb0,1);
    _DAT_14896ceb0 = (longlong *)0x0;
  }
  if (_DAT_14897d458 != (longlong *)0x0) {
    (**(code **)(*_DAT_14897d458 + 0x50))(_DAT_14897d458,1);
    _DAT_14897d458 = (longlong *)0x0;
  }
  FUN_1413c02e0(0xffffffff);
  if (_DAT_1489a1348 != (longlong *)0x0) {
    (**(code **)(*_DAT_1489a1348 + 0x2d0))();
    if (_DAT_1489a1348 != (longlong *)0x0) {
      (**(code **)(*_DAT_1489a1348 + 0x2d8))();
    }
  }
  FUN_1413c02e0(0xffffffff);
  FUN_1413c6450(0);
  cVar1 = FUN_142754950();
  if (cVar1 == '\0') {
    FUN_142f22050();
    plVar4 = (longlong *)FUN_142754590();
    if (plVar4 != (longlong *)0x0) {
      (**(code **)(*plVar4 + 0x20))(plVar4,0,0);
    }
  }
  FUN_142598e80();
  FUN_14179d810(1);
  cVar1 = FUN_142f80b90();
  if (cVar1 != '\0') {
    FUN_142f69700();
  }
  uVar2 = thunk_FUN_1412e57a0();
  puVar5 = (undefined8 *)FUN_141304350(local_res8,"WorldBrowser");
  FUN_1412eb370(uVar2,*puVar5,1);
  FUN_142cf90e0();
  FUN_14316a520();
  FUN_144462320();
  FUN_142c92cb0();
  FUN_14147d300();
  uVar2 = thunk_FUN_1412e57a0();
  puVar5 = (undefined8 *)FUN_141304350(local_res8,"AssetRegistry");
  FUN_1412eb370(uVar2,*puVar5,1);
  FUN_1430f0fc0();
  FUN_14311aac0();
  FUN_142d94be0();
  FUN_14311a820();
  FUN_141248710();
  uVar2 = thunk_FUN_1412e57a0();
  puVar5 = (undefined8 *)FUN_141304350(local_res8,"IoStoreOnDemandCore");
  FUN_1412eb370(uVar2,*puVar5,1);
  if (*(int *)(*(longlong *)((longlong)ThreadLocalStoragePointer + (ulonglong)__tls_index * 8) +
              0x132c) < _DAT_148ad17e8) {
    FUN_1467caa68(&DAT_148ad17e8);
    if (_DAT_148ad17e8 == -1) {
      FUN_141304350(&DAT_148ad17e0,"HotReload");
      _Init_thread_footer(&DAT_148ad17e8);
    }
  }
  plVar4 = (longlong *)FUN_1412e5830(_DAT_148ad17e0);
  if (plVar4 != (longlong *)0x0) {
    (**(code **)(*plVar4 + 0x40))(plVar4);
  }
  FUN_14115eda0(local_28,"UnloadModulesAtShutdown");
  uVar2 = thunk_FUN_1412e57a0();
  FUN_1412eb420(uVar2);
  switchD_1468e8979::caseD_1(local_28);
  FUN_142763ef0();
  FUN_14305f1b0();
  if (_DAT_14880f190 != (longlong *)0x0) {
    (**(code **)(*_DAT_14880f190 + 0x10))();
  }
  if (_DAT_14880f1a0 != (longlong *)0x0) {
    (**(code **)(*_DAT_14880f1a0 + 0x10))();
  }
  FUN_143145400();
  FUN_141153980();
  return;
}

