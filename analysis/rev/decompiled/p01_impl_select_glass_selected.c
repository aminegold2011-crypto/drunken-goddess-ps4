// Decompiled by Ghidra headless (p01 pipeline): impl_select_glass_selected / p01_impl_select_glass_selected
// Requested address: 0x144d6ede0
// Function entry: 0x144d6ede0
// Ghidra function: FUN_144d6ede0  namespace: Global
// Body addresses: 979
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144d6ede0(longlong param_1,undefined8 **param_2)

{
  char cVar1;
  uint uVar2;
  undefined8 **ppuVar3;
  undefined8 uVar4;
  undefined8 uVar5;
  longlong *plVar6;
  longlong lVar7;
  undefined8 uVar8;
  undefined8 *puVar9;
  undefined8 uVar10;
  longlong *plVar11;
  int iVar12;
  undefined4 uVar13;
  undefined1 auStack_d8 [32];
  undefined8 *local_b8;
  int local_b0;
  undefined8 **local_a8;
  longlong *local_a0;
  int local_98;
  undefined8 local_90;
  undefined8 local_88;
  undefined1 local_80 [8];
  undefined8 *local_78;
  int local_70;
  byte local_48;
  ulonglong local_38;
  
  local_38 = _DAT_1487eee00 ^ (ulonglong)auStack_d8;
  if ((*(char *)(param_1 + 0xca) != '\0') && (param_2 != (undefined8 **)0x0)) {
    uVar2 = *(uint *)((longlong)param_2 + 0xc);
    if ((int)uVar2 < _DAT_14891bb08) {
      plVar6 = (longlong *)
               (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar2 >> 0x10) * 8) +
               (ulonglong)(uVar2 & 0xffff) * 0x18);
    }
    else {
      plVar6 = (longlong *)0x0;
    }
    if ((*plVar6 >> 0x20 & 0x10200000U) == 0) {
      plVar11 = *(longlong **)(param_1 + 0xb8);
      plVar6 = plVar11 + *(int *)(param_1 + 0xc0);
      for (; plVar11 != plVar6; plVar11 = plVar11 + 1) {
        if (((undefined8 **)*plVar11 != (undefined8 **)0x0) && ((undefined8 **)*plVar11 == param_2))
        {
          ppuVar3 = *(undefined8 ***)(param_1 + 0xa0);
          cVar1 = *(char *)(param_1 + 0x98);
          *(undefined1 *)(param_1 + 0xca) = 0;
          FUN_144d6df80(param_1,CONCAT71((int7)((ulonglong)plVar6 >> 8),1));
          if (param_2[0x5c] == (undefined8 *)0x0) {
            uVar13 = 0;
          }
          else {
            uVar13 = *(undefined4 *)((longlong)param_2[0x5c] + 0x34);
          }
          lVar7 = thunk_FUN_144d616a0(param_1);
          if (lVar7 != 0) {
            FUN_144487b70(lVar7,uVar13);
          }
          if ((cVar1 == '\0') || (lVar7 = FUN_1424009c0(param_2), lVar7 == 0)) goto LAB_144d6f17f;
          if ((DAT_1489189c0 != '\0') && (ppuVar3 != (undefined8 **)0x0)) {
            thunk_FUN_14141a2b0(ppuVar3);
          }
          local_90 = 0;
          local_a8 = ppuVar3;
          if ((DAT_1489189c0 != '\0') && (ppuVar3 != (undefined8 **)0x0)) {
            thunk_FUN_14141a2b0(ppuVar3);
          }
          FUN_141502df0(&local_90,&local_a8);
          if (DAT_1489189c0 != '\0') {
            thunk_FUN_14141a2b0(param_2);
          }
          local_88 = 0;
          local_a8 = param_2;
          if (DAT_1489189c0 != '\0') {
            thunk_FUN_14141a2b0(param_2);
          }
          FUN_141502df0(&local_88,&local_a8);
          uVar8 = FUN_142fb0e70(lVar7);
          uVar5 = local_88;
          uVar4 = local_90;
          local_a0 = (longlong *)0x0;
          local_98 = 0;
          puVar9 = (undefined8 *)FUN_141166460(0x28,&local_a0);
          if (puVar9 != (undefined8 *)0x0) {
            *puVar9 = &PTR_FUN_146922b70;
            uVar10 = FUN_141168230();
            puVar9[2] = uVar10;
            *puVar9 = &PTR_FUN_147938950;
            puVar9[3] = uVar4;
            puVar9[4] = uVar5;
          }
          local_70 = 0;
          local_b8 = (undefined8 *)0x0;
          local_78 = (undefined8 *)0x0;
          local_b0 = 0;
          puVar9 = (undefined8 *)0x0;
          iVar12 = 0;
          if ((local_98 != 0) && (local_a0 != (longlong *)0x0)) {
            local_a8 = &local_b8;
            (**(code **)(*local_a0 + 0x40))(local_a0,&local_a8);
            puVar9 = local_b8;
            iVar12 = local_b0;
          }
          local_b0 = 0;
          local_b8 = (undefined8 *)0x0;
          if (local_70 == 0) {
LAB_144d6f080:
            if (local_78 != (undefined8 *)0x0) {
              FUN_1411c4430(local_78);
            }
          }
          else if (local_78 != (undefined8 *)0x0) {
            (**(code **)*local_78)(local_78,0);
            FUN_141179050(&local_78,0,0,0x10);
            local_70 = 0;
            goto LAB_144d6f080;
          }
          local_78 = puVar9;
          local_70 = iVar12;
          if (local_b0 == 0) {
LAB_144d6f0c6:
            if (local_b8 != (undefined8 *)0x0) {
              FUN_1411c4430();
            }
          }
          else if (local_b8 != (undefined8 *)0x0) {
            (**(code **)*local_b8)(local_b8,0);
            FUN_141179050(&local_b8,0,0,0x10);
            local_b0 = 0;
            goto LAB_144d6f0c6;
          }
          local_48 = 1;
          FUN_142f430e0(uVar8,local_80,&local_78);
          if ((code *)(&PTR_caseD_1_146d86370)[local_48] == FUN_141510ec0) {
            if (local_70 != 0) {
              if (local_78 == (undefined8 *)0x0) goto LAB_144d6f143;
              (**(code **)*local_78)(local_78,0);
              FUN_141179050(&local_78,0,0,0x10);
              local_70 = 0;
            }
            if (local_78 != (undefined8 *)0x0) {
              FUN_1411c4430();
            }
          }
          else {
            (*(code *)(&PTR_caseD_1_146d86370)[local_48])(&local_78);
          }
LAB_144d6f143:
          if (local_98 != 0) {
            if (local_a0 == (longlong *)0x0) goto LAB_144d6f17f;
            (**(code **)*local_a0)(local_a0,0);
            FUN_141179050(&local_a0,0,0,0x10);
            local_98 = 0;
          }
          if (local_a0 != (longlong *)0x0) {
            FUN_1411c4430();
          }
LAB_144d6f17f:
          FUN_144d56700(param_1);
        }
      }
    }
  }
}

