// Decompiled by Ghidra headless (p01 pipeline): impl_add_coin_body / p01_impl_add_coin_body
// Requested address: 0x144e12820
// Function entry: 0x144e12820
// Ghidra function: FUN_144e12820  namespace: Global
// Body addresses: 282
// ---------------------------------------------------------------

void FUN_144e12820(longlong param_1,int param_2,char param_3)

{
  int iVar1;
  int iVar2;
  longlong lVar3;
  undefined8 uVar4;
  undefined8 *puVar5;
  int iVar6;
  int local_res8;
  int local_resc;
  undefined1 local_res10 [8];
  
  if (*(longlong *)(param_1 + 0x2d0) == 0) {
    iVar2 = 0x7fffffff;
  }
  else {
    iVar2 = *(int *)(*(longlong *)(param_1 + 0x2d0) + 0xe4);
  }
  iVar1 = *(int *)(param_1 + 0x238);
  if (param_2 < iVar2) {
    iVar2 = param_2;
  }
  iVar6 = 0;
  if (0 < iVar2) {
    iVar6 = iVar2;
  }
  if (iVar1 != iVar6) {
    *(int *)(param_1 + 0x238) = iVar6;
    local_res8 = iVar1;
    local_resc = iVar6;
    FUN_142302eb0(param_1 + 0x40,&local_res8);
    lVar3 = FUN_142f057b0(param_1);
    if (lVar3 != 0) {
      uVar4 = FUN_142f057b0(param_1);
      lVar3 = FUN_144de9ec0(uVar4);
      if (lVar3 != 0) {
        if ((0 < iVar1) && (iVar6 == 0)) {
          puVar5 = (undefined8 *)FUN_141304720(&local_res8,L"COIN_ZERO");
          FUN_144dd9de0(lVar3,*puVar5,1);
        }
        if ((param_3 != '\0') && (iVar1 < iVar6)) {
          puVar5 = (undefined8 *)FUN_141304720(&local_res8,L"COIN_EARNED");
          FUN_144dd9de0(lVar3,*puVar5,iVar6 - iVar1);
        }
      }
    }
    if (*(char *)(param_1 + 0x41a) == '\0') {
      *(undefined1 *)(param_1 + 0x41a) = 1;
      local_res10[0] = 1;
      FUN_142302eb0(param_1 + 0xb0,local_res10);
    }
  }
  return;
}

