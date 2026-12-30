// Decompiled by Ghidra headless (p01 pipeline): ui_settings_decide / p01_ui_settings_decide
// Requested address: 0x144d1d860
// Function entry: 0x144d1d860
// Ghidra function: FUN_144d1d860  namespace: Global
// Body addresses: 43
// ---------------------------------------------------------------

void FUN_144d1d860(longlong param_1,longlong param_2)

{
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  if (*(longlong *)(param_1 + 0x5d8) == 0) {
    return;
  }
  FUN_144e95890(*(longlong *)(param_1 + 0x5d8),1);
  return;
}

