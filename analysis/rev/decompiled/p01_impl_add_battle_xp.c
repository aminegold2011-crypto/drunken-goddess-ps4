// Decompiled by Ghidra headless (p01 pipeline): impl_add_battle_xp / p01_impl_add_battle_xp
// Requested address: 0x144e05570
// Function entry: 0x144e05570
// Ghidra function: FUN_144e05570  namespace: Global
// Body addresses: 665
// ---------------------------------------------------------------

undefined8 * FUN_144e05570(longlong param_1,undefined8 *param_2,int param_3)

{
  undefined1 uVar1;
  undefined4 uVar2;
  int iVar3;
  longlong lVar4;
  undefined8 *puVar5;
  int iVar6;
  longlong lVar7;
  undefined4 uVar8;
  undefined8 uVar9;
  undefined4 local_res8;
  undefined4 local_resc;
  int local_res18 [2];
  int local_res20;
  int local_res24;
  longlong local_58;
  undefined4 local_50;
  undefined8 local_48 [2];
  
  iVar3 = *(int *)(param_1 + 600);
  *(undefined4 *)(param_1 + 600) = 0;
  if (param_3 < 0) {
    param_3 = 0;
  }
  if ((param_3 < 1) || (*(longlong *)(param_1 + 0x2d8) == 0)) {
    if ((iVar3 != 0) && (*(char *)(param_1 + 0x41a) == '\0')) {
      *(undefined1 *)(param_1 + 0x41a) = 1;
      local_res18[0] = CONCAT31(local_res18[0]._1_3_,1);
      FUN_142302eb0(param_1 + 0xb0,local_res18);
    }
    *param_2 = 0;
    param_2[1] = 0;
    return param_2;
  }
  lVar7 = (longlong)*(int *)(param_1 + 0x250) + (longlong)param_3;
  uVar2 = 0x7fffffff;
  if (lVar7 < 0x7fffffff) {
    uVar2 = (int)lVar7;
  }
  *(undefined4 *)(param_1 + 0x250) = uVar2;
  iVar3 = FUN_144e0ad70();
  local_res18[0] = iVar3;
  FUN_142302eb0(param_1 + 0x158,local_res18);
  uVar1 = FUN_144e0aad0(param_1);
  iVar3 = FUN_144e07fb0(param_1,iVar3,uVar1);
  uVar9 = 0;
  uVar2 = 0;
  uVar8 = 0;
  if (*(int *)(param_1 + 0x24c) < iVar3) {
    lVar7 = FUN_144e0b130(param_1);
    local_res8 = *(undefined4 *)(param_1 + 0x24c);
    *(int *)(param_1 + 0x24c) = iVar3;
    lVar4 = FUN_144e0b130(param_1,iVar3);
    if (lVar4 != 0) {
      local_res18[0] = *(int *)(param_1 + 0x244);
      iVar3 = *(int *)(param_1 + 0x248);
      FUN_144e05e50(param_1,lVar4);
      iVar6 = *(int *)(param_1 + 0x248);
      iVar3 = iVar6 - iVar3;
      if (iVar3 < 0) {
        iVar3 = 0;
      }
      if (iVar3 + local_res18[0] < iVar6) {
        iVar6 = iVar3 + local_res18[0];
      }
      iVar3 = 0;
      if (0 < iVar6) {
        iVar3 = iVar6;
      }
      *(int *)(param_1 + 0x244) = iVar3;
      if (local_res18[0] != iVar3) {
        local_res20 = local_res18[0];
        local_res24 = iVar3;
        FUN_142302eb0(param_1 + 0xc0,&local_res20);
      }
      if (lVar7 != 0) {
        puVar5 = (undefined8 *)FUN_144e03bf0(&local_58,lVar7,lVar4);
        if (local_48 != puVar5) {
          FUN_144d0d7d0(0,0);
          uVar9 = *puVar5;
          *puVar5 = 0;
          uVar2 = *(undefined4 *)(puVar5 + 1);
          uVar8 = *(undefined4 *)((longlong)puVar5 + 0xc);
          puVar5[1] = 0;
        }
        FUN_144d0d7d0(local_58,local_50);
        if (local_58 != 0) {
          FUN_1411c4430();
        }
      }
    }
    local_resc = *(undefined4 *)(param_1 + 0x24c);
    FUN_142302eb0(param_1 + 0x148,&local_res8);
  }
  if (*(char *)(param_1 + 0x41a) == '\0') {
    *(undefined1 *)(param_1 + 0x41a) = 1;
    local_res18[0] = CONCAT31(local_res18[0]._1_3_,1);
    FUN_142302eb0(param_1 + 0xb0,local_res18);
  }
  *param_2 = uVar9;
  *(undefined4 *)(param_2 + 1) = uVar2;
  *(undefined4 *)((longlong)param_2 + 0xc) = uVar8;
  FUN_144d0d7d0(0,0);
  return param_2;
}

