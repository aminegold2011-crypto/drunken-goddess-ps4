// Decompiled by Ghidra headless (p01 pipeline): impl_run_skill_start / p01_impl_run_skill_start
// Requested address: 0x14448bba0
// Function entry: 0x14448bba0
// Ghidra function: FUN_14448bba0  namespace: Global
// Body addresses: 104
// ---------------------------------------------------------------

void FUN_14448bba0(undefined8 param_1,undefined8 param_2,undefined8 param_3,undefined8 param_4)

{
  longlong lVar1;
  undefined8 local_18 [2];
  
  lVar1 = FUN_14448bac0();
  if (lVar1 != 0) {
    local_18[0] = 0;
    FUN_14448cfc0(lVar1,param_1,param_2,param_3,local_18,param_4);
  }
  return;
}

