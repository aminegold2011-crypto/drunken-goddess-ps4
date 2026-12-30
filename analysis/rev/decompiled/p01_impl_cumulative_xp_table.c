// Decompiled by Ghidra headless (p01 pipeline): impl_cumulative_xp_table / p01_impl_cumulative_xp_table
// Requested address: 0x144e0a7b0
// Function entry: 0x144e0a7b0
// Ghidra function: FUN_144e0a7b0  namespace: Global
// Body addresses: 205
// ---------------------------------------------------------------

longlong * FUN_144e0a7b0(longlong param_1,longlong *param_2,char param_3)

{
  char cVar1;
  int iVar2;
  int iVar3;
  longlong lVar4;
  int iVar5;
  int iVar6;
  
  iVar6 = 0;
  *param_2 = 0;
  param_2[1] = 0;
  if (*(longlong *)(param_1 + 0x2d8) != 0) {
    cVar1 = FUN_144480680();
    iVar5 = 1;
    if (cVar1 != '\0') {
      param_3 = '\0';
    }
    iVar2 = FUN_144e0b670(param_1);
    if (0 < iVar2) {
      do {
        lVar4 = FUN_144e0b130(param_1,iVar5);
        if (lVar4 == 0) {
          return param_2;
        }
        if ((param_3 != '\x01') || (iVar2 = *(int *)(lVar4 + 0xc), iVar2 < 0)) {
          iVar2 = *(int *)(lVar4 + 8);
        }
        iVar3 = (int)param_2[1];
        iVar6 = iVar6 + iVar2;
        if (iVar3 == *(int *)((longlong)param_2 + 0xc)) {
          iVar3 = FUN_14113f360(0x404,param_2,(longlong)param_2 + 0xc);
        }
        iVar5 = iVar5 + 1;
        *(int *)(param_2 + 1) = iVar3 + 1;
        *(int *)(*param_2 + (longlong)iVar3 * 4) = iVar6;
        iVar2 = FUN_144e0b670(param_1);
      } while (iVar5 <= iVar2);
    }
  }
  return param_2;
}

