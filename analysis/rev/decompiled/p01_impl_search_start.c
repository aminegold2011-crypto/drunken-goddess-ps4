// Decompiled by Ghidra headless (p01 pipeline): impl_search_start / p01_impl_search_start
// Requested address: 0x144e200f0
// Function entry: 0x144e200f0
// Ghidra function: FUN_144e200f0  namespace: Global
// Body addresses: 787
// ---------------------------------------------------------------

void FUN_144e200f0(longlong *param_1,char param_2,char param_3)

{
  char cVar1;
  longlong lVar2;
  undefined8 *puVar3;
  longlong *plVar4;
  int iVar5;
  longlong *plVar6;
  longlong lVar7;
  uint uVar8;
  longlong lVar9;
  longlong local_res8;
  longlong local_res20;
  
  if (((*(char *)((longlong)param_1 + 0x1f1) == '\0') &&
      (*(undefined1 *)(param_1 + 0x3e) = 0, param_3 == '\0')) &&
     (lVar2 = FUN_144e1a2a0(), lVar2 != 0)) {
    *(undefined1 *)(lVar2 + 0x41c) = 0;
    *(undefined1 *)(param_1 + 0x19) = 0;
  }
  else {
    *(char *)(param_1 + 0x19) = param_3;
    if (param_3 != '\0') {
      *(undefined4 *)(param_1 + 0xf) = 1;
      goto LAB_144e203d6;
    }
  }
  *(char *)(param_1 + 0xe) = param_2;
  if (((*(char *)((longlong)param_1 + 0x1f1) == '\0') &&
      (lVar2 = FUN_142f07690(param_1), lVar2 != 0)) &&
     ((lVar2 = FUN_142f07690(param_1), *(longlong *)(lVar2 + 0x228) != 0 &&
      (lVar2 = FUN_144de9ec0(), lVar2 != 0)))) {
    puVar3 = (undefined8 *)FUN_141304720(&local_res8,L"SEARCH_COUNT");
    FUN_144dd9de0(lVar2,*puVar3,1);
    if (param_2 == '\0') {
      puVar3 = (undefined8 *)FUN_141304720(&local_res8,L"TOILET_SEARCH");
      FUN_144dd9de0(lVar2,*puVar3,1);
    }
  }
  FUN_142f07690(param_1);
  lVar2 = FUN_144d49b10();
  if (lVar2 != 0) {
    lVar2 = *(longlong *)(lVar2 + 0xb0);
    if (DAT_1489189c0 != '\0') {
      if (lVar2 != 0) {
        thunk_FUN_14141a2b0();
      }
      if ((DAT_1489189c0 != '\0') && (lVar2 != 0)) {
        thunk_FUN_14141a2b0();
      }
    }
    local_res8 = 0;
    local_res20 = lVar2;
    if ((DAT_1489189c0 != '\0') && (lVar2 != 0)) {
      thunk_FUN_14141a2b0(lVar2);
    }
    FUN_141502df0(&local_res8,&local_res20);
    param_1[0xd] = local_res8;
    if (((((char)param_1[0xe] == '\0') && ((char)param_1[0x3e] == '\0')) &&
        (cVar1 = FUN_141505fd0(param_1 + 0xd), cVar1 != '\0')) &&
       (lVar2 = FUN_141504aa0(param_1 + 0xd), *(longlong *)(lVar2 + 0x340) != 0)) {
      lVar2 = FUN_141504aa0(param_1 + 0xd);
      FUN_144dab010(*(undefined8 *)(lVar2 + 0x340),0,0);
    }
    FUN_144e20da0(param_1);
    cVar1 = FUN_141505fd0(param_1 + 0xd);
    if (cVar1 != '\0') {
      lVar2 = FUN_141504aa0(param_1 + 0xd);
      lVar2 = *(longlong *)(lVar2 + 0x340);
      if (DAT_1489189c0 != '\0') {
        if (lVar2 == 0) goto LAB_144e203d6;
        thunk_FUN_14141a2b0(lVar2);
      }
      if (lVar2 != 0) {
        if (DAT_1489189c0 != '\0') {
          thunk_FUN_14141a2b0(lVar2);
        }
        plVar6 = (longlong *)(lVar2 + 0xd0);
        uVar8 = *(int *)(lVar2 + 0xd8) - 1;
        if (-1 < (int)uVar8) {
          lVar9 = (longlong)(int)uVar8 << 4;
          do {
            lVar7 = *plVar6 + lVar9;
            plVar4 = (longlong *)FUN_141504aa0(lVar7);
            if (((param_1 == plVar4) || (*(longlong *)(lVar7 + 8) == 0)) ||
               (lVar7 = thunk_FUN_141505d20(lVar7,1), lVar7 == 0)) {
              iVar5 = ~uVar8 + *(int *)(lVar2 + 0xd8);
              if (1 < iVar5) {
                iVar5 = 1;
              }
              if (iVar5 != 0) {
                memmove((void *)(lVar9 + *plVar6),
                        (void *)((longlong)(*(int *)(lVar2 + 0xd8) - iVar5) * 0x10 + *plVar6),
                        (longlong)iVar5 << 4);
              }
              *(int *)(lVar2 + 0xd8) = *(int *)(lVar2 + 0xd8) + -1;
              FUN_14113fd70(0x10,4,plVar6,*(undefined4 *)(lVar2 + 0xd8),lVar2 + 0xdc);
            }
            lVar9 = lVar9 + -0x10;
            uVar8 = uVar8 - 1;
          } while (-1 < (int)uVar8);
        }
        puVar3 = (undefined8 *)FUN_141304350(&local_res8,"OnUpdateAlcohol");
        FUN_144c9b3c0(plVar6,param_1,*puVar3);
      }
    }
  }
LAB_144e203d6:
                    /* WARNING: Could not recover jumptable at 0x000144e203e5. Too many branches */
                    /* WARNING: Treating indirect jump as call */
  (**(code **)(*param_1 + 0x2f0))(param_1);
  return;
}

