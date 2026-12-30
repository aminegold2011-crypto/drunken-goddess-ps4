// Decompiled by Ghidra headless (p01 pipeline): impl_script_start / p01_impl_script_start
// Requested address: 0x14448af30
// Function entry: 0x14448af30
// Ghidra function: FUN_14448af30  namespace: Global
// Body addresses: 917
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined8 FUN_14448af30(longlong param_1,longlong param_2,undefined8 param_3)

{
  int *piVar1;
  longlong *plVar2;
  uint uVar3;
  bool bVar4;
  char cVar5;
  int iVar6;
  int iVar7;
  undefined8 uVar8;
  longlong *plVar9;
  longlong lVar10;
  longlong lVar11;
  int iVar12;
  longlong *plVar13;
  int iVar14;
  longlong lVar15;
  longlong local_res10;
  
  if (param_2 != 0) {
    cVar5 = FUN_141505fd0(param_1 + 0xd8);
    if (cVar5 == '\0') {
      uVar8 = param_3;
    }
    else {
      uVar8 = FUN_141504aa0(param_1 + 0xd8);
    }
    cVar5 = FUN_1444898a0(param_1,param_3,uVar8);
    if (cVar5 != '\0') {
      iVar12 = 0;
      lVar11 = 0;
      if (param_1 != 0) {
        uVar3 = *(uint *)(param_1 + 0xc);
        if ((int)uVar3 < _DAT_14891bb08) {
          plVar9 = (longlong *)
                   (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar3 >> 0x10) * 8) +
                   (ulonglong)(uVar3 & 0xffff) * 0x18);
        }
        else {
          plVar9 = (longlong *)0x0;
        }
        if ((*plVar9 >> 0x20 & 0x10200000U) == 0) {
          FUN_141402360(param_1);
          lVar11 = param_1;
        }
      }
      local_res10 = param_2;
      if (DAT_1489189c0 != '\0') {
        thunk_FUN_14141a2b0(param_2);
      }
      FUN_141502df0(param_1 + 0xd0,&local_res10);
      plVar9 = (longlong *)(param_1 + 0x88);
      *(undefined4 *)(param_1 + 0x11c) = *(undefined4 *)(param_2 + 0x38);
      *(undefined8 *)(param_1 + 0x120) = *(undefined8 *)(param_2 + 0x78);
      iVar6 = *(int *)(param_2 + 0x30);
      if (iVar6 < 0) {
                    /* WARNING: Subroutine does not return */
        FUN_141173e50(iVar6);
      }
      piVar1 = (int *)(param_1 + 0x94);
      if (*piVar1 < iVar6) {
        FUN_1411400d0(8,8,iVar6,plVar9,*(undefined4 *)(param_1 + 0x90),piVar1);
      }
      plVar13 = *(longlong **)(param_2 + 0x28);
      plVar2 = plVar13 + *(int *)(param_2 + 0x30);
      for (; plVar13 != plVar2; plVar13 = plVar13 + 1) {
        lVar10 = *plVar13;
        if (lVar10 != 0) {
          local_res10 = 0;
          uVar8 = FUN_14447d290(0);
          lVar10 = FUN_1414efa90(uVar8,lVar10,param_1,0);
          if ((DAT_1489189c0 != '\0') && (lVar10 != 0)) {
            thunk_FUN_14141a2b0(lVar10);
          }
          iVar6 = *(int *)(param_1 + 0x90);
          if (iVar6 == *piVar1) {
            iVar6 = FUN_14113f360(0x808,plVar9,piVar1);
          }
          *(int *)(param_1 + 0x90) = iVar6 + 1;
          *(longlong *)(*plVar9 + (longlong)iVar6 * 8) = lVar10;
          if ((DAT_1489189c0 != '\0') && (lVar10 != 0)) {
            thunk_FUN_14141a2b0();
          }
        }
      }
      iVar6 = *(int *)(param_1 + 0xf8);
      if (iVar6 == *(int *)(param_1 + 0xfc)) {
        iVar6 = FUN_14113f360(0x830,param_1 + 0xf0);
      }
      *(int *)(param_1 + 0xf8) = iVar6 + 1;
      FUN_1444882e0((longlong)iVar6 * 0x30 + *(longlong *)(param_1 + 0xf0),1);
      cVar5 = FUN_141505fd0(param_1 + 0xe8);
      if (cVar5 != '\0') {
        uVar8 = FUN_141504aa0(param_1 + 0xe8);
        FUN_14448cc40(uVar8,param_1);
      }
      iVar6 = *(int *)(param_1 + 0x114);
      bVar4 = false;
      *(int *)(param_1 + 0x3c) = *(int *)(param_1 + 0x3c) + 1;
      iVar7 = *(int *)(param_1 + 0x30) + -1;
      lVar10 = (longlong)iVar7;
      if (-1 < iVar7) {
        lVar15 = lVar10 << 4;
        bVar4 = false;
        do {
          if (((*(int *)(*(longlong *)(param_1 + 0x28) + 8 + lVar15) == 0) ||
              (plVar9 = *(longlong **)(*(longlong *)(param_1 + 0x28) + lVar15),
              plVar9 == (longlong *)0x0)) ||
             (cVar5 = (**(code **)(*plVar9 + 0x50))(plVar9,param_1), cVar5 == '\0')) {
            bVar4 = true;
          }
          lVar15 = lVar15 + -0x10;
          lVar10 = lVar10 + -1;
        } while (-1 < lVar10);
      }
      iVar7 = *(int *)(param_1 + 0x3c) + -1;
      *(int *)(param_1 + 0x3c) = iVar7;
      if ((bVar4) && (iVar7 < 1)) {
        iVar7 = *(int *)(param_1 + 0x30);
        iVar14 = iVar7;
        if (0 < iVar7) {
          lVar10 = 0;
          do {
            if (((*(int *)(lVar10 + 8 + *(longlong *)(param_1 + 0x28)) == 0) ||
                (plVar9 = *(longlong **)(lVar10 + *(longlong *)(param_1 + 0x28)),
                plVar9 == (longlong *)0x0)) ||
               (cVar5 = (**(code **)(*plVar9 + 0x28))(), cVar5 != '\0')) {
              FUN_141151930(param_1 + 0x28,iVar12);
            }
            else {
              iVar12 = iVar12 + 1;
              lVar10 = lVar10 + 0x10;
            }
            iVar14 = *(int *)(param_1 + 0x30);
          } while (iVar12 < iVar14);
        }
        iVar12 = iVar14 * 2;
        if (iVar12 < 2) {
          iVar12 = 2;
        }
        *(int *)(param_1 + 0x38) = iVar12;
        if ((iVar12 < iVar7) && (*(int *)(param_1 + 0x34) != iVar14)) {
          FUN_1411400d0(0x10,8,iVar14,param_1 + 0x28,iVar14,param_1 + 0x34);
        }
      }
      if (*(int *)(param_1 + 0x114) == iVar6) {
        if ((*(char *)(param_1 + 0x110) != '\x03') && (*(char *)(param_1 + 0x110) != '\x04')) {
          FUN_144488b70(param_1);
        }
      }
      if (lVar11 != 0) {
        FUN_1414d0a20(lVar11);
      }
      return 1;
    }
  }
  return 0;
}

