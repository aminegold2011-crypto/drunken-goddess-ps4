// Decompiled by Ghidra headless (p01 pipeline): impl_soul_write_save / p01_impl_soul_write_save
// Requested address: 0x144e35e90
// Function entry: 0x144e35e90
// Ghidra function: FUN_144e35e90  namespace: Global
// Body addresses: 677
// ---------------------------------------------------------------

void FUN_144e35e90(longlong param_1,longlong param_2)

{
  int *piVar1;
  undefined8 *puVar2;
  longlong *plVar3;
  longlong *plVar4;
  void *_Src;
  byte bVar5;
  longlong *plVar6;
  int iVar7;
  int iVar8;
  longlong lVar9;
  longlong lVar10;
  byte bVar11;
  int iVar12;
  
  if (param_2 != 0) {
    puVar2 = (undefined8 *)(param_2 + 0x1f0);
    if (puVar2 != (undefined8 *)(param_1 + 0x78)) {
      FUN_14117f2d0(param_2 + 0x228,param_2 + 0x238,param_1 + 0xb0,*(undefined4 *)(param_1 + 0xc0));
      iVar12 = *(int *)(param_1 + 0x80);
      FUN_1414734d0(puVar2,iVar12);
      FUN_14113f800(0x14,4,iVar12,puVar2,param_2 + 0x1f8,param_2 + 0x1fc);
      *(undefined4 *)(param_2 + 0x220) = *(undefined4 *)(param_1 + 0xa8);
      *(undefined4 *)(param_2 + 0x224) = *(undefined4 *)(param_1 + 0xac);
      if (param_2 + 0x200 != param_1 + 0x88) {
        FUN_14117e9b0();
      }
      if (iVar12 != 0) {
        memcpy((void *)*puVar2,*(void **)(param_1 + 0x78),(longlong)iVar12 * 0x14);
      }
    }
    FUN_14122a2e0((longlong *)(param_2 + 0x240),param_1 + 200);
    lVar10 = (longlong)*(int *)(param_2 + 0x248);
    if (*(int *)(param_2 + 0x248) != 0) {
      plVar6 = *(longlong **)(param_1 + 0xe8);
      plVar3 = *(longlong **)(param_2 + 0x240);
      plVar4 = plVar6 + *(int *)(param_1 + 0xf0);
      iVar12 = 0;
      if (plVar6 != plVar4) {
        do {
          if (*plVar6 == *plVar3) {
            bVar11 = 0;
            goto LAB_144e35fba;
          }
          plVar6 = plVar6 + 1;
        } while (plVar6 != plVar4);
      }
      bVar11 = 1;
LAB_144e35fba:
      lVar9 = 0;
      iVar7 = 0;
      do {
        lVar9 = lVar9 + 1;
        iVar8 = iVar7 + 1;
        if (lVar9 < lVar10) {
          plVar4 = *(longlong **)(param_1 + 0xe8);
          do {
            if (plVar4 != plVar4 + *(int *)(param_1 + 0xf0)) {
              plVar6 = plVar4;
              do {
                if (*plVar6 == plVar3[lVar9]) {
                  bVar5 = 0;
                  goto LAB_144e36017;
                }
                plVar6 = plVar6 + 1;
              } while (plVar6 != plVar4 + *(int *)(param_1 + 0xf0));
            }
            bVar5 = 1;
LAB_144e36017:
            if (bVar11 != bVar5) break;
            iVar8 = iVar8 + 1;
            lVar9 = lVar9 + 1;
          } while (lVar9 < lVar10);
        }
        if (bVar11 != 0) {
          if (iVar12 != iVar7) {
            memmove(plVar3 + iVar12,plVar3 + iVar7,(longlong)(iVar8 - iVar7) << 3);
          }
          iVar12 = iVar12 + (iVar8 - iVar7);
        }
        bVar11 = bVar11 ^ 1;
        iVar7 = iVar8;
      } while (lVar9 < lVar10);
      *(int *)(param_2 + 0x248) = iVar12;
    }
    puVar2 = (undefined8 *)(param_2 + 0x250);
    if (puVar2 != (undefined8 *)(param_1 + 0xd8)) {
      iVar12 = *(int *)(param_1 + 0xe0);
      piVar1 = (int *)(param_2 + 0x25c);
      _Src = *(void **)(param_1 + 0xd8);
      *(int *)(param_2 + 600) = iVar12;
      if ((iVar12 == 0) && (*piVar1 == 0)) {
        *piVar1 = 0;
      }
      else {
        FUN_14115d520(8,4,iVar12,*piVar1,puVar2,iVar12,piVar1);
        if (iVar12 != 0) {
          memcpy((void *)*puVar2,_Src,(longlong)iVar12 << 3);
        }
      }
    }
    FUN_14122a2e0(param_2 + 0x260,param_1 + 0x108);
    FUN_14122a2e0(param_2 + 0x270,param_1 + 0x118);
  }
  return;
}

