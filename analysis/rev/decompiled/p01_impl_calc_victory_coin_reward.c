// Decompiled by Ghidra headless (p01 pipeline): impl_calc_victory_coin_reward / p01_impl_calc_victory_coin_reward
// Requested address: 0x144ded2b0
// Function entry: 0x144ded2b0
// Ghidra function: FUN_144ded2b0  namespace: Global
// Body addresses: 308
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144ded2b0(longlong param_1)

{
  char cVar1;
  int iVar2;
  int iVar3;
  longlong lVar4;
  int iVar5;
  double dVar6;
  undefined1 in_XMM2 [16];
  undefined1 auVar7 [16];
  
  if ((*(longlong *)(param_1 + 0xb8) == 0) ||
     (lVar4 = *(longlong *)(*(longlong *)(param_1 + 0xb8) + 0x340), lVar4 == 0)) {
    iVar3 = 0;
  }
  else {
    iVar3 = *(int *)(lVar4 + 0x124);
  }
  if ((*(longlong *)(param_1 + 0xb0) == 0) ||
     (lVar4 = *(longlong *)(*(longlong *)(param_1 + 0xb0) + 0x340), lVar4 == 0)) {
    iVar5 = 0;
  }
  else {
    iVar5 = *(int *)(lVar4 + 0x124);
  }
  lVar4 = FUN_144df17e0(param_1);
  if ((lVar4 == 0) || (lVar4 = FUN_144e0a880(lVar4), lVar4 == 0)) {
    iVar2 = 2;
  }
  else {
    iVar2 = *(int *)(lVar4 + 0x54);
  }
  if (iVar2 < 0) {
    iVar2 = 0;
  }
  lVar4 = (longlong)iVar2 * (longlong)(iVar5 + iVar3);
  cVar1 = FUN_144df26b0(param_1);
  if (cVar1 != '\0') {
    iVar3 = FUN_144daa4d0(*(undefined8 *)(*(longlong *)(param_1 + 0xb8) + 0x340));
    if (*(longlong *)(param_1 + 0x2d0) == 0) {
      iVar5 = 5;
    }
    else {
      iVar5 = *(int *)(*(longlong *)(param_1 + 0x2d0) + 0xf0);
      if (iVar5 < 0) {
        iVar5 = 0;
      }
    }
    lVar4 = (longlong)iVar5 * (longlong)iVar3 + lVar4;
  }
  auVar7._8_8_ = 0;
  auVar7._0_8_ = (double)lVar4;
  auVar7 = roundpd(in_XMM2,auVar7,1);
  dVar6 = auVar7._0_8_;
  if (_DAT_14695a190 <= auVar7._0_8_) {
    dVar6 = _DAT_14695a190;
  }
  if (dVar6 <= 0.0) {
    dVar6 = 0.0;
  }
  FUN_144deb5f0(param_1,(int)dVar6);
  return;
}

