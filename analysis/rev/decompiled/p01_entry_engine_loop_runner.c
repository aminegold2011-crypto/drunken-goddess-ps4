// Decompiled by Ghidra headless (p01 pipeline): entry_engine_loop_runner / p01_entry_engine_loop_runner
// Requested address: 0x1444636c0
// Function entry: 0x1444636c0
// Ghidra function: FUN_1444636c0  namespace: Global
// Body addresses: 794
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_1444636c0(undefined8 param_1)

{
  undefined4 uVar1;
  int iVar2;
  undefined8 uVar3;
  undefined8 *puVar4;
  undefined8 uVar5;
  undefined *puVar6;
  wchar_t *_Source;
  LARGE_INTEGER local_res10;
  longlong *local_98 [2];
  wchar_t *local_88;
  int local_80;
  undefined1 local_78 [16];
  longlong *local_68 [2];
  longlong *local_58;
  
  uVar3 = FUN_1412e5480();
  FUN_1412eb8a0(uVar3,L"Starting",2,0xffffffff);
  FUN_1411b8770(local_78,2);
  _DAT_148842e58 = GetCurrentThreadId();
  DAT_148842e70 = 1;
  switchD_144bb1efb::caseD_1("DefaultMain");
  uVar3 = FUN_1412aeb60();
  FUN_14118e5b0(uVar3);
  uVar3 = FUN_1412b3620(&local_res10);
  puVar4 = (undefined8 *)FUN_1412ba8e0(uVar3,local_98);
  if (*(int *)(puVar4 + 1) == 0) {
    puVar6 = &DAT_146922a20;
  }
  else {
    puVar6 = (undefined *)*puVar4;
  }
  uVar3 = thunk_FUN_1412aa310();
  uVar1 = FUN_1412ab930(uVar3);
  FUN_1411756b0(&local_88,L"unreal-v%i-%s.dmp",uVar1,puVar6);
  _Source = L"";
  if (local_80 != 0) {
    _Source = local_88;
  }
  wcscpy((wchar_t *)&DAT_14880e120,_Source);
  if (local_88 != (wchar_t *)0x0) {
    FUN_1411c4430(local_88);
  }
  if (local_98[0] != (longlong *)0x0) {
    FUN_1411c4430();
  }
  uVar3 = FUN_1412e5480();
  FUN_1412eb800(uVar3,L"Initializing",0xffffffff);
  FUN_1412e5be0();
  iVar2 = FUN_1444679b0(&PTR_PTR_148707830,param_1);
  if (iVar2 == 0) {
    iVar2 = FUN_144465c70(&PTR_PTR_148707830,param_1);
    uVar3 = _DAT_148838dc0;
    if (iVar2 == 0) {
      iVar2 = 0;
      if (DAT_148842e0a == '\0') {
        uVar5 = FUN_1411f0880(local_98,L"EngineInit",L"EngineInit_Loading",L"Loading...");
        FUN_1412c1de0(local_68,_DAT_1469263f0,uVar5,1,uVar3);
        FUN_1412d0400(local_68);
        if (local_98[0] != (longlong *)0x0) {
          (**(code **)(*local_98[0] + 0x10))(local_98[0],&local_res10);
        }
        uVar3 = FUN_1411e5940(local_98);
        FUN_1412c9800(local_68,_DAT_146a0f4ec,uVar3);
        if (local_98[0] != (longlong *)0x0) {
          (**(code **)(*local_98[0] + 0x10))(local_98[0],&local_res10);
        }
        uVar3 = FUN_1411e5940(local_98);
        FUN_1412c9800(local_68,_DAT_146952f08,uVar3);
        if (local_98[0] != (longlong *)0x0) {
          (**(code **)(*local_98[0] + 0x10))(local_98[0],&local_res10);
        }
        iVar2 = FUN_144463a20(&PTR_PTR_148707830);
        FUN_1412c87b0(local_68);
        if (local_58 != (longlong *)0x0) {
          (**(code **)(*local_58 + 0x10))(local_58,&local_res10);
        }
        if (local_68[0] != (longlong *)0x0) {
          (**(code **)(*local_68[0] + 0x10))(local_68[0],&local_res10);
        }
        QueryPerformanceCounter(&local_res10);
        switchD_144bb1efb::caseD_1("Tick loop starting");
        FUN_1412a8e60();
        uVar3 = FUN_1412e5480();
        FUN_1412eb8a0(uVar3,L"Ticking loop",3,0xffffffff);
        if (DAT_148842dd8 != '\0') goto LAB_1444639b6;
        while (DAT_148842e0a == '\0') {
          FUN_14446b0a0(&PTR_PTR_148707830);
        }
      }
    }
    else {
      FUN_1444628a0(&DAT_148707890);
    }
  }
  else {
    FUN_1444628a0(&DAT_148707890);
  }
  if (DAT_148842dd8 == '\0') {
    FUN_1412b7560(L"EngineExit() was called");
    FUN_144462f70(&PTR_PTR_148707830);
  }
LAB_1444639b6:
  FUN_1411b98b0(local_78);
  return iVar2;
}

