// Decompiled by Ghidra headless (p01 pipeline): impl_effective_required_coin / p01_impl_effective_required_coin
// Requested address: 0x144e2d9e0
// Function entry: 0x144e2d9e0
// Ghidra function: FUN_144e2d9e0  namespace: Global
// Body addresses: 152
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_144e2d9e0(undefined8 param_1,longlong param_2)

{
  int iVar1;
  longlong lVar2;
  int iVar3;
  double dVar4;
  undefined1 in_XMM3 [16];
  undefined1 auVar5 [16];
  float fVar6;
  
  if (param_2 == 0) {
    return 0;
  }
  lVar2 = FUN_144e2dc40();
  if (lVar2 == 0) {
    fVar6 = _DAT_146926338;
  }
  else {
    lVar2 = FUN_144e0ab30(lVar2);
    fVar6 = *(float *)(lVar2 + 0x40);
  }
  iVar3 = *(int *)(param_2 + 0xf0);
  if (iVar3 < 0) {
    iVar3 = 0;
  }
  iVar1 = _finite((double)fVar6);
  if ((iVar1 == 0) || (fVar6 < 0.0)) {
    fVar6 = _DAT_146926338;
  }
  auVar5._8_8_ = 0;
  auVar5._0_8_ = (double)iVar3 * (double)fVar6;
  auVar5 = roundpd(in_XMM3,auVar5,1);
  dVar4 = auVar5._0_8_;
  if (_DAT_14695a190 <= auVar5._0_8_) {
    dVar4 = _DAT_14695a190;
  }
  if (dVar4 <= 0.0) {
    dVar4 = 0.0;
  }
  return (int)dVar4;
}

