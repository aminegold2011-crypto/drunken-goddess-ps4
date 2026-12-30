// Decompiled by Ghidra headless (p01 pipeline): event_select_glass_selected / p01_event_select_glass_selected
// Requested address: 0x144ce3cc0
// Function entry: 0x144ce3cc0
// Ghidra function: FUN_144ce3cc0  namespace: Global
// Body addresses: 133
// ---------------------------------------------------------------

void FUN_144ce3cc0(undefined8 param_1,longlong param_2)

{
  undefined8 local_res10;
  
  local_res10 = 0;
  FUN_14149e3e0();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_res10);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_res10);
  }
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  FUN_144d6ede0(param_1,local_res10);
  return;
}

