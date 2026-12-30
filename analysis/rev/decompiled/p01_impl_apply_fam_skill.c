// Decompiled by Ghidra headless (p01 pipeline): impl_apply_fam_skill / p01_impl_apply_fam_skill
// Requested address: 0x144deb9c0
// Function entry: 0x144deb9c0
// Ghidra function: FUN_144deb9c0  namespace: Global
// Body addresses: 34
// ---------------------------------------------------------------

void FUN_144deb9c0(longlong param_1,longlong param_2)

{
  if ((param_2 == 0) || (param_2 != *(longlong *)(param_1 + 0x680))) {
    FUN_144deb9f0(param_1,param_2,0);
    return;
  }
  FUN_144deb9f0(param_1,param_2,*(undefined8 *)(param_1 + 0x688));
  return;
}

