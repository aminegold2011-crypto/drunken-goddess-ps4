// Decompiled by Ghidra headless (p01 pipeline): save_request_initial / p01_save_request_initial
// Requested address: 0x144d27160
// Function entry: 0x144d27160
// Ghidra function: FUN_144d27160  namespace: Global
// Body addresses: 36
// ---------------------------------------------------------------

void FUN_144d27160(longlong param_1,longlong param_2)

{
  char cVar1;
  longlong lVar2;
  longlong lVar3;
  undefined8 uVar4;
  longlong lStackX_8;
  undefined4 uStack_58;
  undefined8 uStack_54;
  undefined8 uStack_4c;
  undefined4 uStack_44;
  longlong lStack_40;
  undefined8 uStack_38;
  undefined8 uStack_30;
  undefined1 uStack_28;
  undefined4 uStack_27;
  undefined2 uStack_23;
  undefined1 uStack_21;
  longlong lStack_20;
  undefined8 uStack_18;
  undefined2 uStack_10;
  undefined4 uStack_e;
  undefined2 uStack_a;
  
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  if (*(longlong *)(param_1 + 0x3d8) != 0) {
    return;
  }
  lStackX_8 = FUN_144d0b220(0);
  if ((DAT_1489189c0 != '\0') && (lStackX_8 != 0)) {
    thunk_FUN_14141a2b0(lStackX_8);
  }
  lVar2 = FUN_14287b1f0(&lStackX_8);
  if (lVar2 != 0) {
    lVar3 = FUN_144d0b220(0);
    if ((*(int *)(lVar3 + 0x38) <= *(int *)(*(longlong *)(lVar2 + 0x10) + 0x38)) &&
       (*(longlong *)
         (*(longlong *)(*(longlong *)(lVar2 + 0x10) + 0x30) + (longlong)*(int *)(lVar3 + 0x38) * 8)
        == lVar3 + 0x30)) goto LAB_144e09406;
  }
  lVar2 = 0;
LAB_144e09406:
  if ((DAT_1489189c0 == '\0') || (lVar2 == 0)) {
    *(longlong *)(param_1 + 0x3d8) = lVar2;
    if (lVar2 == 0) {
      return;
    }
  }
  else {
    thunk_FUN_14141a2b0(lVar2);
    *(longlong *)(param_1 + 0x3d8) = lVar2;
  }
  uStack_58 = 0x100;
  uStack_44 = 0;
  uStack_27 = 0;
  uStack_54 = 0;
  uStack_4c = 0;
  uStack_23 = 0;
  uStack_21 = 0;
  uStack_e = 0;
  uStack_a = 0;
  lStack_40 = 0;
  uStack_38 = 0;
  uStack_30 = 0;
  uStack_28 = 0;
  lStack_20 = 0;
  uStack_18 = 0;
  uStack_10 = 0;
  FUN_144e04bc0(lVar2 + 0x280,&uStack_58);
  if (lStack_20 != 0) {
    FUN_1411c4430();
  }
  if (lStack_40 != 0) {
    FUN_1411c4430();
  }
  *(undefined1 *)(param_1 + 0x41c) = 0;
  FUN_144e09d30(param_1);
  lVar2 = FUN_144e0b130(param_1,*(undefined4 *)(param_1 + 0x24c));
  if (lVar2 != 0) {
    FUN_144e05e50(param_1,lVar2);
  }
  cVar1 = FUN_144e06510(param_1,0);
  if (cVar1 != '\0') {
    uVar4 = FUN_142f057b0(param_1);
    FUN_144e124c0(uVar4);
  }
  return;
}

