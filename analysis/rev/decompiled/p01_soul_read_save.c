// Decompiled by Ghidra headless (p01 pipeline): soul_read_save / p01_soul_read_save
// Requested address: 0x144d26460
// Function entry: 0x144d26460
// Ghidra function: FUN_144d26460  namespace: Global
// Body addresses: 133
// ---------------------------------------------------------------

void FUN_144d26460(undefined8 param_1,longlong param_2)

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
  FUN_144e31ec0(param_1,local_res10);
  return;
}

