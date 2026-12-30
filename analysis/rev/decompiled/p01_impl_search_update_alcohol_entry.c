// Decompiled by Ghidra headless (p01 pipeline): impl_search_update_alcohol_entry / p01_impl_search_update_alcohol_entry
// Requested address: 0x144e1b430
// Function entry: 0x144e1b430
// Ghidra function: thunk_FUN_144e20da0  namespace: Global
// Body addresses: 5
// ---------------------------------------------------------------

void thunk_FUN_144e20da0(longlong param_1)

{
  int iVar1;
  int iVar2;
  char cVar3;
  int iVar4;
  longlong lVar5;
  longlong lVar6;
  int iVar7;
  int iStackX_8;
  int iStackX_c;
  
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
        iStackX_c = 1;
        if (1 < iVar7) {
          iStackX_c = iVar7;
        }
        *(int *)(param_1 + 0x74) = iStackX_c;
        *(int *)(param_1 + 0x78) = iStackX_c;
        if (iVar1 != iStackX_c) {
          iStackX_8 = iVar1;
          FUN_142302eb0(param_1 + 0x90,&iStackX_8);
        }
        iStackX_c = *(int *)(param_1 + 0x78);
        if (iVar2 != iStackX_c) {
          iStackX_8 = iVar2;
          FUN_142302eb0(param_1 + 0x80,&iStackX_8);
        }
      }
    }
  }
  return;
}

