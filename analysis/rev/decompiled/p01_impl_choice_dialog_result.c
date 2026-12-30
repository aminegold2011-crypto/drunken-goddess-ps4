// Decompiled by Ghidra headless (p01 pipeline): impl_choice_dialog_result / p01_impl_choice_dialog_result
// Requested address: 0x144e39df0
// Function entry: 0x144e39df0
// Ghidra function: FUN_144e39df0  namespace: Global
// Body addresses: 148
// ---------------------------------------------------------------

void FUN_144e39df0(longlong param_1,undefined4 param_2)

{
  undefined8 uVar1;
  longlong *plVar2;
  
  uVar1 = *(undefined8 *)(param_1 + 0x540);
  plVar2 = (longlong *)FUN_141504aa0(param_1 + 0x538);
  if (plVar2 != (longlong *)0x0) {
    (**(code **)(*plVar2 + 0x5c8))(plVar2,0,0);
  }
  *(undefined8 *)(param_1 + 0x538) = 0;
  plVar2 = *(longlong **)(param_1 + 0x4e0);
  if (plVar2 != (longlong *)0x0) {
    (**(code **)(*plVar2 + 0x2b0))(plVar2,1);
  }
  *(undefined8 *)(param_1 + 0x540) = 0;
  FUN_144d19200(param_1,uVar1,param_2);
  return;
}

