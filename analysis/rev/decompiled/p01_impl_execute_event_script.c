// Decompiled by Ghidra headless (p01 pipeline): impl_execute_event_script / p01_impl_execute_event_script
// Requested address: 0x144db09c0
// Function entry: 0x144db09c0
// Ghidra function: FUN_144db09c0  namespace: Global
// Body addresses: 365
// ---------------------------------------------------------------

longlong * FUN_144db09c0(longlong param_1,undefined8 param_2,undefined8 param_3,undefined8 param_4)

{
  longlong lVar1;
  int iVar2;
  longlong *plVar3;
  byte bVar4;
  byte bVar5;
  int iVar6;
  longlong *plVar7;
  int iVar8;
  int iVar9;
  longlong *local_res8;
  longlong *local_38 [2];
  
  plVar7 = (longlong *)FUN_144dac5a0(param_2,param_3,param_4);
  iVar6 = *(int *)(param_1 + 0x38);
  local_res8 = (longlong *)(param_1 + 0x30);
  if (iVar6 != 0) {
    lVar1 = *local_res8;
    iVar9 = 0;
    bVar4 = FUN_141505fd0(lVar1);
    iVar8 = 0;
    do {
      iVar2 = iVar8;
      do {
        iVar2 = iVar2 + 1;
        if (iVar6 <= iVar2) break;
        bVar5 = FUN_141505fd0(lVar1 + (longlong)iVar2 * 8);
      } while (bVar4 == bVar5);
      if (bVar4 != 0) {
        if (iVar9 != iVar8) {
          memmove((void *)(lVar1 + (longlong)iVar9 * 8),(void *)(lVar1 + (longlong)iVar8 * 8),
                  (longlong)(iVar2 - iVar8) << 3);
        }
        iVar9 = iVar9 + (iVar2 - iVar8);
      }
      bVar4 = bVar4 ^ 1;
      iVar8 = iVar2;
    } while (iVar2 < iVar6);
    *(int *)(local_res8 + 1) = iVar9;
  }
  plVar3 = local_res8;
  if (plVar7 != (longlong *)0x0) {
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(plVar7);
    }
    local_res8 = (longlong *)0x0;
    local_38[0] = plVar7;
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(plVar7);
    }
    FUN_141502df0(&local_res8,local_38);
    iVar6 = (int)plVar3[1];
    if (iVar6 == *(int *)((longlong)plVar3 + 0xc)) {
      iVar6 = FUN_14113f360(0x408,plVar3);
    }
    *(int *)(plVar3 + 1) = iVar6 + 1;
    *(longlong **)(*plVar3 + (longlong)iVar6 * 8) = local_res8;
  }
  (**(code **)(*plVar7 + 0x2a0))(plVar7);
  return plVar7;
}

