// Decompiled by Ghidra headless (p01 pipeline): impl_level_params / p01_impl_level_params
// Requested address: 0x144e0b060
// Function entry: 0x144e0b060
// Ghidra function: FUN_144e0b060  namespace: Global
// Body addresses: 201
// ---------------------------------------------------------------

longlong * FUN_144e0b060(undefined8 param_1,longlong *param_2,undefined4 param_3)

{
  longlong lVar1;
  longlong *plVar2;
  bool bVar3;
  longlong local_28;
  ulonglong local_20;
  longlong local_18;
  undefined4 local_10;
  
  lVar1 = FUN_144e0b130(param_1,param_3);
  bVar3 = lVar1 == 0;
  if (bVar3) {
    local_28 = 0;
    plVar2 = &local_28;
    local_20 = 0;
  }
  else {
    plVar2 = (longlong *)FUN_144e03bd0(&local_18,lVar1);
  }
  *param_2 = 0;
  *param_2 = *plVar2;
  *plVar2 = 0;
  lVar1 = local_28;
  *(int *)(param_2 + 1) = (int)plVar2[1];
  *(undefined4 *)((longlong)param_2 + 0xc) = *(undefined4 *)((longlong)plVar2 + 0xc);
  plVar2[1] = 0;
  if (bVar3) {
    FUN_144d0d7d0(local_28,local_20 & 0xffffffff);
    if (lVar1 != 0) {
      FUN_1411c4430(lVar1);
    }
  }
  if (!bVar3) {
    FUN_144d0d7d0(local_18,local_10);
    if (local_18 != 0) {
      FUN_1411c4430();
    }
  }
  return param_2;
}

