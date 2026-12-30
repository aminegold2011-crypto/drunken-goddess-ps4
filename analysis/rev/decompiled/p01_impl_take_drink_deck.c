// Decompiled by Ghidra headless (p01 pipeline): impl_take_drink_deck / p01_impl_take_drink_deck
// Requested address: 0x144df8bf0
// Function entry: 0x144df8bf0
// Ghidra function: FUN_144df8bf0  namespace: Global
// Body addresses: 164
// ---------------------------------------------------------------

longlong FUN_144df8bf0(longlong param_1)

{
  uint uVar1;
  longlong *plVar2;
  int iVar3;
  void *_Dst;
  longlong lVar4;
  
  if (*(int *)(param_1 + 0xd0) == 0) {
    return 0;
  }
  plVar2 = (longlong *)(param_1 + 200);
  lVar4 = *(longlong *)(*plVar2 + -8 + (longlong)*(int *)(param_1 + 0xd0) * 8);
  if ((DAT_1489189c0 != '\0') && (lVar4 != 0)) {
    thunk_FUN_14141a2b0(lVar4);
  }
  uVar1 = *(int *)(param_1 + 0xd0) - 1;
  _Dst = (void *)(*plVar2 + (longlong)(int)uVar1 * 8);
  iVar3 = ~uVar1 + *(int *)(param_1 + 0xd0);
  if (iVar3 != 0) {
    memmove(_Dst,(void *)((longlong)_Dst + 8),(longlong)iVar3 << 3);
  }
  *(int *)(param_1 + 0xd0) = *(int *)(param_1 + 0xd0) + -1;
  FUN_14113fd70(8,8,plVar2,*(undefined4 *)(param_1 + 0xd0),param_1 + 0xd4);
  return lVar4;
}

