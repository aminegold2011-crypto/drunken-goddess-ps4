// Decompiled by Ghidra headless (p01 pipeline): impl_init_drink_deck / p01_impl_init_drink_deck
// Requested address: 0x144df1ee0
// Function entry: 0x144df1ee0
// Ghidra function: FUN_144df1ee0  namespace: Global
// Body addresses: 270
// ---------------------------------------------------------------

void FUN_144df1ee0(longlong param_1,longlong param_2)

{
  int *piVar1;
  longlong *plVar2;
  int iVar3;
  longlong lVar4;
  undefined8 *puVar5;
  int iVar6;
  undefined8 *puVar7;
  
  plVar2 = (longlong *)(param_1 + 200);
  piVar1 = (int *)(param_1 + 0xd4);
  *(undefined4 *)(param_1 + 0xd0) = 0;
  if (*(int *)(param_1 + 0xd4) != 0) {
    FUN_1411400d0(8,8,0,plVar2,0,piVar1);
  }
  puVar5 = *(undefined8 **)(param_2 + 0x28);
  puVar7 = puVar5 + (longlong)*(int *)(param_2 + 0x30) * 2;
  for (; puVar5 != puVar7; puVar5 = puVar5 + 2) {
    iVar6 = 0;
    if (0 < *(int *)(puVar5 + 1)) {
      do {
        lVar4 = FUN_144df2a60(param_1,*puVar5);
        if (lVar4 != 0) {
          if (DAT_1489189c0 != '\0') {
            thunk_FUN_14141a2b0(lVar4);
          }
          iVar3 = *(int *)(param_1 + 0xd0);
          if (iVar3 == *piVar1) {
            iVar3 = FUN_14113f360(0x808,plVar2,piVar1);
          }
          *(int *)(param_1 + 0xd0) = iVar3 + 1;
          *(longlong *)(*plVar2 + (longlong)iVar3 * 8) = lVar4;
          if (DAT_1489189c0 != '\0') {
            thunk_FUN_14141a2b0(lVar4);
          }
        }
        iVar6 = iVar6 + 1;
      } while (iVar6 < *(int *)(puVar5 + 1));
    }
  }
  return;
}

