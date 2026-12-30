// Decompiled by Ghidra headless (p01 pipeline): impl_skill_component_activate / p01_impl_skill_component_activate
// Requested address: 0x144da8760
// Function entry: 0x144da8760
// Ghidra function: FUN_144da8760  namespace: Global
// Body addresses: 295
// ---------------------------------------------------------------

void FUN_144da8760(longlong param_1,int param_2)

{
  longlong *plVar1;
  char cVar2;
  longlong lVar3;
  longlong lVar4;
  longlong lVar5;
  longlong *plVar6;
  longlong local_res8;
  longlong *local_28;
  int local_20;
  
  if ((-1 < param_2) && (param_2 < *(int *)(param_1 + 0xd8))) {
    lVar4 = (longlong)param_2 * 0xa0 + *(longlong *)(param_1 + 0xd0);
    FUN_144dcfff0(lVar4,&local_28,*(undefined4 *)(lVar4 + 0x98));
    plVar1 = local_28 + local_20;
    plVar6 = local_28;
    if (local_28 != plVar1) {
      do {
        lVar4 = *plVar6;
        if (lVar4 != 0) {
          lVar5 = *(longlong *)(param_1 + 0xa8);
          if (lVar5 == 0) {
LAB_144da8809:
            lVar5 = 0;
          }
          else {
            lVar3 = FUN_144ce7a90(0);
            if ((*(int *)(*(longlong *)(lVar5 + 0x10) + 0x38) < *(int *)(lVar3 + 0x38)) ||
               (*(longlong *)
                 (*(longlong *)(*(longlong *)(lVar5 + 0x10) + 0x30) +
                 (longlong)*(int *)(lVar3 + 0x38) * 8) != lVar3 + 0x30)) goto LAB_144da8809;
          }
          local_res8 = lVar5;
          if ((DAT_1489189c0 != '\0') && (lVar5 != 0)) {
            thunk_FUN_14141a2b0(lVar5);
          }
          FUN_141502df0(lVar4 + 100,&local_res8);
          cVar2 = FUN_144d18590();
          if (cVar2 != '\0') {
            FUN_144d18470();
          }
        }
        plVar6 = plVar6 + 1;
      } while (plVar6 != plVar1);
    }
    if (local_28 != (longlong *)0x0) {
      FUN_1411c4430(local_28);
    }
  }
  return;
}

