// Decompiled by Ghidra headless (p01 pipeline): game_phase_start_impl / p01_game_phase_start_impl
// Requested address: 0x144dd6b90
// Function entry: 0x144dd6b90
// Ghidra function: FUN_144dd6b90  namespace: Global
// Body addresses: 408
// ---------------------------------------------------------------

undefined8 FUN_144dd6b90(longlong *param_1)

{
  longlong *plVar1;
  int iVar2;
  void *_Src;
  bool bVar3;
  longlong lVar4;
  longlong lVar5;
  longlong lVar6;
  undefined8 *puVar7;
  longlong *plVar8;
  undefined1 local_res8 [8];
  longlong *local_18;
  undefined8 local_10;
  
  if ((char)param_1[0xb] != '\0') {
    return 0;
  }
  *(undefined1 *)(param_1 + 0xb) = 1;
  lVar4 = FUN_142f07690();
  lVar5 = FUN_144cfb830(0);
  if (DAT_1489189c0 == '\0') {
LAB_144dd6bfd:
    if (lVar5 != 0) {
LAB_144dd6c02:
      lVar6 = FUN_142ee49d0(0);
      if (lVar6 != 0) {
        if ((*(int *)(lVar5 + 0x38) < *(int *)(lVar6 + 0x38)) ||
           (*(longlong *)(*(longlong *)(lVar5 + 0x30) + (longlong)*(int *)(lVar6 + 0x38) * 8) !=
            lVar6 + 0x30)) {
          bVar3 = false;
        }
        else {
          bVar3 = true;
        }
        if (bVar3) goto LAB_144dd6c34;
      }
    }
  }
  else {
    if (lVar5 != 0) {
      thunk_FUN_14141a2b0(lVar5);
    }
    if (DAT_1489189c0 == '\0') goto LAB_144dd6bfd;
    if (lVar5 != 0) {
      thunk_FUN_14141a2b0(lVar5);
      goto LAB_144dd6c02;
    }
  }
  lVar5 = 0;
LAB_144dd6c34:
  puVar7 = (undefined8 *)FUN_142f041a0(lVar4 + 0x9e8,lVar5);
  if (puVar7 == (undefined8 *)0x0) {
    local_10._0_4_ = 0;
    local_18 = (longlong *)0x0;
    local_10 = 0;
  }
  else {
    iVar2 = *(int *)(puVar7 + 1);
    _Src = (void *)*puVar7;
    local_18 = (longlong *)0x0;
    if (iVar2 < 0) {
                    /* WARNING: Subroutine does not return */
      FUN_141173e50(iVar2);
    }
    local_10 = CONCAT44(local_10._4_4_,iVar2);
    if (iVar2 == 0) {
      local_10 = 0;
      local_10._0_4_ = 0;
    }
    else {
      FUN_14115d520(8,8,iVar2,0,&local_18,iVar2,(longlong)&local_10 + 4);
      memcpy(local_18,_Src,(longlong)iVar2 << 3);
    }
  }
  plVar1 = local_18 + (int)local_10;
  for (plVar8 = local_18; plVar8 != plVar1; plVar8 = plVar8 + 1) {
    if ((longlong *)*plVar8 != param_1) {
      (**(code **)(*(longlong *)*plVar8 + 0x2f8))();
    }
  }
  if (local_18 != (longlong *)0x0) {
    FUN_1411c4430(local_18);
  }
  FUN_142302eb0(param_1 + 7,local_res8);
  return 1;
}

