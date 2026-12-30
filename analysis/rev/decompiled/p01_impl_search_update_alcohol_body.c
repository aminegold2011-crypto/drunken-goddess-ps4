// Decompiled by Ghidra headless (p01 pipeline): impl_search_update_alcohol_body / p01_impl_search_update_alcohol_body
// Requested address: 0x144e20da0
// Function entry: 0x144e20da0
// Ghidra function: FUN_144e20da0  namespace: Global
// Body addresses: 285
// ---------------------------------------------------------------

void FUN_144e20da0(longlong param_1)

{
  int iVar1;
  int iVar2;
  char cVar3;
  int iVar4;
  longlong lVar5;
  longlong lVar6;
  int iVar7;
  int local_res8;
  int local_resc;
  
  if (((*(char *)(param_1 + 0x1f2) == '\0') && (*(char *)(param_1 + 0x213) == '\0')) &&
     (cVar3 = FUN_141505fd0(param_1 + 0x68), cVar3 != '\0')) {
    lVar5 = FUN_141504aa0(param_1 + 0x68);
    lVar5 = *(longlong *)(lVar5 + 0x340);
    if (DAT_1489189c0 != '\0') {
      if (lVar5 == 0) {
        return;
      }
      thunk_FUN_14141a2b0(lVar5);
    }
    if (lVar5 != 0) {
      if (DAT_1489189c0 != '\0') {
        thunk_FUN_14141a2b0(lVar5);
      }
      iVar1 = *(int *)(param_1 + 0x74);
      iVar2 = *(int *)(param_1 + 0x78);
      lVar6 = FUN_144e03a70();
      if (lVar6 != 0) {
        iVar4 = *(int *)(lVar5 + 0x124) / *(int *)(lVar6 + 0x208) + 1;
        *(int *)(param_1 + 0x74) = iVar4;
        iVar7 = *(int *)(lVar6 + 0x204);
        if (iVar4 < *(int *)(lVar6 + 0x204)) {
          iVar7 = iVar4;
        }
        local_resc = 1;
        if (1 < iVar7) {
          local_resc = iVar7;
        }
        *(int *)(param_1 + 0x74) = local_resc;
        *(int *)(param_1 + 0x78) = local_resc;
        if (iVar1 != local_resc) {
          local_res8 = iVar1;
          FUN_142302eb0(param_1 + 0x90,&local_res8);
        }
        local_resc = *(int *)(param_1 + 0x78);
        if (iVar2 != local_resc) {
          local_res8 = iVar2;
          FUN_142302eb0(param_1 + 0x80,&local_res8);
        }
      }
    }
  }
  return;
}

