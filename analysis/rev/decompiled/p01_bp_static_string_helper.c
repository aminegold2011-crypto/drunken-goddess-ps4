// Decompiled by Ghidra headless (p01 pipeline): bp_static_string_helper / p01_bp_static_string_helper
// Requested address: 0x141304720
// Function entry: 0x141304720
// Ghidra function: FUN_141304720  namespace: Global
// Body addresses: 170
// ---------------------------------------------------------------

undefined8 * FUN_141304720(undefined8 *param_1,ushort *param_2)

{
  ushort uVar1;
  undefined4 uVar2;
  ushort *puVar3;
  ushort uVar4;
  undefined4 local_18;
  undefined4 uStack_14;
  int iStack_10;
  bool bStack_c;
  undefined3 uStack_b;
  
  uVar4 = 0;
  puVar3 = param_2;
  if (param_2 != (ushort *)0x0) {
    uVar1 = *param_2;
    while (uVar1 != 0) {
      puVar3 = puVar3 + 1;
      uVar4 = uVar4 | uVar1;
      uVar1 = *puVar3;
    }
  }
  _bStack_c = CONCAT31(uStack_b,(uVar4 & 0xff80) != 0);
  iStack_10 = (int)((longlong)puVar3 - (longlong)param_2 >> 1);
  uStack_14 = (undefined4)((ulonglong)param_2 >> 0x20);
  local_18 = SUB84(param_2,0);
  if (iStack_10 == 0) {
    *param_1 = 0;
    return param_1;
  }
  uVar2 = FUN_141302d10(param_2,&iStack_10);
  FUN_14130fb70(param_1,&local_18,1,uVar2);
  return param_1;
}

