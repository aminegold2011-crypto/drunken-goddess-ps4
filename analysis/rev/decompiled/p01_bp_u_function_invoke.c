// Decompiled by Ghidra headless (p01 pipeline): bp_u_function_invoke / p01_bp_u_function_invoke
// Requested address: 0x1413ee620
// Function entry: 0x1413ee620
// Ghidra function: FUN_1413ee620  namespace: Global
// Body addresses: 170
// ---------------------------------------------------------------

void FUN_1413ee620(longlong param_1,undefined8 param_2,longlong param_3,undefined8 param_4)

{
  longlong lVar1;
  undefined8 uVar2;
  bool bVar3;
  longlong lVar4;
  
  lVar1 = *(longlong *)(param_1 + 0x20);
  lVar4 = FUN_1414331e0(0);
  if (lVar4 != 0) {
    if ((*(int *)(lVar1 + 0x38) < *(int *)(lVar4 + 0x38)) ||
       (*(longlong *)(*(longlong *)(lVar1 + 0x30) + (longlong)*(int *)(lVar4 + 0x38) * 8) !=
        lVar4 + 0x30)) {
      bVar3 = false;
    }
    else {
      bVar3 = true;
    }
    if (bVar3) {
      param_2 = FUN_1414f3530(param_2,lVar1);
    }
  }
  uVar2 = *(undefined8 *)(param_3 + 0x90);
  *(longlong *)(param_3 + 0x90) = param_1;
  (**(code **)(param_1 + 0xd8))(param_2,param_3,param_4);
  *(undefined8 *)(param_3 + 0x90) = uVar2;
  return;
}

