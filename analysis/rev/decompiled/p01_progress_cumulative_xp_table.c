// Decompiled by Ghidra headless (p01 pipeline): progress_cumulative_xp_table / p01_progress_cumulative_xp_table
// Requested address: 0x144d1eac0
// Function entry: 0x144d1eac0
// Ghidra function: FUN_144d1eac0  namespace: Global
// Body addresses: 211
// ---------------------------------------------------------------

void FUN_144d1eac0(undefined8 param_1,longlong param_2,longlong *param_3)

{
  longlong *plVar1;
  undefined1 local_res10 [8];
  longlong local_18 [2];
  
  local_res10[0] = 0;
  FUN_141430fa0();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,local_res10);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),local_res10);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  plVar1 = (longlong *)FUN_144e0a7b0(param_1,local_18,local_res10[0]);
  if (param_3 != plVar1) {
    if (*param_3 != 0) {
      FUN_1411c4430();
    }
    *param_3 = *plVar1;
    *plVar1 = 0;
    *(int *)(param_3 + 1) = (int)plVar1[1];
    *(undefined4 *)((longlong)param_3 + 0xc) = *(undefined4 *)((longlong)plVar1 + 0xc);
    plVar1[1] = 0;
  }
  if (local_18[0] != 0) {
    FUN_1411c4430();
  }
  return;
}

