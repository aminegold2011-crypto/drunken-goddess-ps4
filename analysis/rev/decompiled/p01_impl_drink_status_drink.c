// Decompiled by Ghidra headless (p01 pipeline): impl_drink_status_drink / p01_impl_drink_status_drink
// Requested address: 0x144da9a40
// Function entry: 0x144da9a40
// Ghidra function: FUN_144da9a40  namespace: Global
// Body addresses: 266
// ---------------------------------------------------------------

undefined1 FUN_144da9a40(longlong param_1,longlong *param_2,longlong *param_3)

{
  undefined1 uVar1;
  longlong lVar2;
  undefined8 uVar3;
  longlong local_28;
  undefined4 local_20;
  undefined4 local_1c;
  longlong local_18;
  undefined4 local_10;
  undefined4 local_c;
  
  lVar2 = *(longlong *)(param_1 + 0xb0);
  uVar3 = 0;
  if (lVar2 == 0) {
    lVar2 = FUN_142629a30();
    if (lVar2 == 0) goto LAB_144da9ab2;
  }
  lVar2 = FUN_144d49b10(lVar2);
  if ((((lVar2 != 0) && (*(longlong *)(lVar2 + 0xb8) != 0)) &&
      (*(longlong *)(*(longlong *)(lVar2 + 0xb8) + 0x340) == param_1)) &&
     (*(longlong *)(lVar2 + 0xb0) != 0)) {
    uVar3 = *(undefined8 *)(*(longlong *)(lVar2 + 0xb0) + 0x340);
  }
LAB_144da9ab2:
  uVar1 = FUN_144dab130(param_1,uVar3);
  local_28 = *param_3;
  *param_3 = 0;
  local_20 = (undefined4)param_3[1];
  local_1c = *(undefined4 *)((longlong)param_3 + 0xc);
  param_3[1] = 0;
  local_18 = *param_2;
  *param_2 = 0;
  local_10 = (undefined4)param_2[1];
  local_c = *(undefined4 *)((longlong)param_2 + 0xc);
  param_2[1] = 0;
  uVar1 = FUN_144da9b50(param_1,&local_18,&local_28,uVar1);
  if (*param_2 != 0) {
    FUN_1411c4430();
  }
  if (*param_3 != 0) {
    FUN_1411c4430();
  }
  return uVar1;
}

