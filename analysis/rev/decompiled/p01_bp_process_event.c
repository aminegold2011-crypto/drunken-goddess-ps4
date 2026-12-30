// Decompiled by Ghidra headless (p01 pipeline): bp_process_event / p01_bp_process_event
// Requested address: 0x1414cf160
// Function entry: 0x1414cf160
// Ghidra function: FUN_1414cf160  namespace: Global
// Body addresses: 1030
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Function: __chkstk replaced with injection: alloca_probe */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_1414cf160(longlong *param_1,longlong param_2,undefined4 *param_3)

{
  short sVar1;
  ushort uVar2;
  longlong lVar3;
  code *pcVar4;
  uint uVar5;
  ulonglong uVar6;
  ulonglong uVar7;
  longlong *plVar8;
  int iVar9;
  void *pvVar10;
  void *pvVar11;
  undefined1 *puVar12;
  undefined1 *puVar13;
  undefined1 *puVar14;
  longlong *plVar15;
  longlong lVar16;
  undefined1 local_138 [32];
  undefined8 local_118;
  undefined1 uStack_109;
  undefined4 local_108 [2];
  longlong local_100;
  undefined **local_f8 [5];
  longlong local_d0;
  longlong local_90;
  longlong local_78 [3];
  longlong local_60;
  byte local_57;
  ulonglong local_48;
  
  puVar14 = local_138;
  local_48 = _DAT_1487eee00 ^ (ulonglong)local_108;
  uVar5 = *(uint *)((longlong)param_1 + 0xc);
  lVar16 = 0;
  if ((int)uVar5 < _DAT_14891bb08) {
    plVar15 = (longlong *)
              (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar5 >> 0x10) * 8) +
              (ulonglong)(uVar5 & 0xffff) * 0x18);
  }
  else {
    plVar15 = (longlong *)0x0;
  }
  if ((*plVar15 >> 0x20 & 0x10200000U) == 0) {
    if ((*(uint *)(param_2 + 0xb0) & 0x400) == 0) {
      uVar5 = *(uint *)(param_2 + 0x68);
    }
    else {
      uVar5 = (**(code **)(*param_1 + 600))(param_1,param_2,0);
      if ((uVar5 & 1) != 0) {
        local_118 = 0;
        (**(code **)(*param_1 + 0x260))(param_1,param_2,param_3,0);
      }
      uVar5 = uVar5 & 2;
    }
    puVar14 = local_138;
    if (uVar5 != 0) {
      if (*(longlong *)(param_2 + 200) != 0) {
        local_108[0] = *(undefined4 *)(param_2 + 0xd0);
        param_2 = *(longlong *)(param_2 + 200);
        param_3 = local_108;
      }
      pvVar10 = (void *)0x0;
      if ((*(uint *)(param_2 + 0xb0) & 0x8000) != 0) {
        pvVar10 = (void *)(**(code **)(**(longlong **)(param_2 + 0x20) + 0x390))
                                    (*(longlong **)(param_2 + 0x20),param_1,param_2);
      }
      local_100 = *(longlong *)((longlong)ThreadLocalStoragePointer + (ulonglong)__tls_index * 8);
      if ((*(uint *)(local_100 + 0xc10) & 1) == 0) {
        *(uint *)(local_100 + 0xc10) = *(uint *)(local_100 + 0xc10) | 1;
        FUN_14124e1c0(local_100 + 0xbd0,0,0);
        FUN_1467cab8c(&LAB_1467fc670);
      }
      puVar12 = local_138;
      pvVar11 = pvVar10;
      puVar14 = local_138;
      if (pvVar10 == (void *)0x0) {
        iVar9 = *(int *)(param_2 + 0x58);
        if (iVar9 == 0) {
          pvVar11 = (void *)0x0;
        }
        else {
          sVar1 = *(short *)(param_2 + 0x5c);
          if (sVar1 < 0x11) {
            uVar6 = (longlong)(iVar9 + 0xf) + 0xf;
            if (uVar6 <= (ulonglong)(longlong)(iVar9 + 0xf)) {
              uVar6 = 0xffffffffffffff0;
            }
            puVar12 = local_138 + -(uVar6 & 0xfffffffffffffff0);
            pvVar11 = (void *)((longlong)&local_100 + -(uVar6 & 0xfffffffffffffff0));
          }
          else {
            uVar7 = (ulonglong)(int)(((int)sVar1 - 1U) + iVar9);
            uVar6 = uVar7 + 0xf;
            if (uVar6 <= uVar7) {
              uVar6 = 0xffffffffffffff0;
            }
            puVar12 = local_138 + -(uVar6 & 0xfffffffffffffff0);
            pvVar11 = (void *)((longlong)local_108 +
                               (longlong)sVar1 + -(uVar6 & 0xfffffffffffffff0) + -1 &
                              (longlong)(int)~((int)sVar1 - 1U));
          }
        }
        uVar2 = *(ushort *)(param_2 + 0xb6);
        iVar9 = iVar9 - (uint)uVar2;
        puVar14 = puVar12;
        if (iVar9 != 0) {
          *(undefined8 *)(puVar12 + -8) = 0x1414cf362;
          memset((void *)((longlong)pvVar11 + (ulonglong)uVar2),0,(longlong)iVar9);
        }
      }
      uVar2 = *(ushort *)(param_2 + 0xb6);
      if (uVar2 != 0) {
        *(undefined8 *)(puVar14 + -8) = 0x1414cf37c;
        memcpy(pvVar11,param_3,(ulonglong)uVar2);
      }
      *(undefined8 *)(puVar14 + 0x28) = *(undefined8 *)(param_2 + 0x50);
      *(undefined8 *)(puVar14 + 0x20) = 0;
      *(undefined8 *)(puVar14 + -8) = 0x1414cf39c;
      FUN_1414c3280(local_f8,param_1,param_2,pvVar11);
      if ((*(uint *)(param_2 + 0xb0) & 0x400000) != 0) {
        plVar15 = local_78;
        for (lVar3 = *(longlong *)(param_2 + 0x50);
            (lVar3 != 0 && ((char)*(ulonglong *)(lVar3 + 0x38) < '\0'));
            lVar3 = *(longlong *)(lVar3 + 0x18)) {
          puVar13 = puVar14;
          if ((*(ulonglong *)(lVar3 + 0x38) >> 8 & 1) != 0) {
            puVar13 = puVar14 + -0x30;
            plVar8 = (longlong *)((ulonglong)(puVar14 + 0xf) & 0xfffffffffffffff0);
            plVar8[1] = (longlong)*(int *)(lVar3 + 0x44) + (longlong)param_3;
            *plVar8 = lVar3;
            if (*plVar15 == 0) {
              *plVar15 = (longlong)plVar8;
            }
            else {
              *(longlong **)(*plVar15 + 0x10) = plVar8;
              plVar15 = (longlong *)(*plVar15 + 0x10);
              puVar13 = puVar14 + -0x30;
            }
          }
          puVar14 = puVar13;
        }
        if (*plVar15 != 0) {
          *(undefined8 *)(*plVar15 + 0x10) = 0;
        }
      }
      if (pvVar10 == (void *)0x0) {
        for (plVar15 = *(longlong **)(param_2 + 0xc0); plVar15 != (longlong *)0x0;
            plVar15 = (longlong *)plVar15[0xc]) {
          if ((*(uint *)(plVar15 + 7) >> 9 & 1) == 0) {
            pcVar4 = *(code **)(*plVar15 + 0x150);
            *(undefined8 *)(puVar14 + -8) = 0x1414cf46b;
            (*pcVar4)(plVar15);
          }
          else {
            iVar9 = *(int *)((longlong)plVar15 + 0x34);
            lVar3 = plVar15[6];
            pvVar11 = (void *)(*(int *)((longlong)plVar15 + 0x44) + local_d0);
            *(undefined8 *)(puVar14 + -8) = 0x1414cf455;
            memset(pvVar11,0,(longlong)iVar9 * (longlong)(int)lVar3);
          }
        }
      }
      if (*(ushort *)(param_2 + 0xb8) != 0xffff) {
        lVar16 = (longlong)param_3 + (ulonglong)*(ushort *)(param_2 + 0xb8);
      }
      *(undefined8 *)(puVar14 + -8) = 0x1414cf49b;
      FUN_1413ee620(param_2,param_1,local_f8,lVar16);
      if (pvVar10 == (void *)0x0) {
        for (plVar15 = *(longlong **)(param_2 + 0x80); plVar15 != (longlong *)0x0;
            plVar15 = (longlong *)plVar15[0xb]) {
          iVar9 = *(int *)((longlong)plVar15 + 0x34) * (int)plVar15[6];
          lVar16 = (longlong)*(int *)((longlong)plVar15 + 0x44);
          if ((int)(uint)*(ushort *)(param_2 + 0xb6) < *(int *)((longlong)plVar15 + 0x44) + iVar9) {
            if (((ulonglong)plVar15[7] >> 0x24 & 1) == 0) {
              lVar16 = lVar16 + local_d0;
              pcVar4 = *(code **)(*plVar15 + 0x138);
              *(undefined8 *)(puVar14 + -8) = 0x1414cf4e8;
              (*pcVar4)(plVar15,lVar16);
            }
          }
          else if (((ulonglong)plVar15[7] >> 8 & 1) == 0) {
            pvVar10 = (void *)(local_d0 + lVar16);
            *(undefined8 *)(puVar14 + -8) = 0x1414cf506;
            memcpy((void *)(lVar16 + (longlong)param_3),pvVar10,(longlong)iVar9);
          }
        }
      }
      local_f8[0] = &PTR_FUN_1469c2578;
      *(longlong *)(local_100 + 0xbc0) = local_60;
      if (local_60 != 0) {
        *(byte *)(local_60 + 0xa1) = *(byte *)(local_60 + 0xa1) | local_57;
      }
      if (local_90 != 0) {
        *(undefined8 *)(puVar14 + -8) = 0x1414cf54e;
        FUN_1411c4430();
      }
      *(undefined8 *)(puVar14 + -8) = 0x1414cf557;
      FUN_1412c22c0(local_f8);
    }
  }
  *(undefined **)(puVar14 + -8) = &UNK_1414cf566;
}

