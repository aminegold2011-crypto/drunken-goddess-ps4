// Decompiled by Ghidra headless (p01 pipeline): impl_settings_decide / p01_impl_settings_decide
// Requested address: 0x144cec630
// Function entry: 0x144cec630
// Ghidra function: FUN_144cec630  namespace: Global
// Body addresses: 221
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

longlong FUN_144cec630(char param_1)

{
  longlong lVar1;
  code *local_res10 [3];
  
  if (param_1 == '\0') {
    lVar1 = _DAT_148afc818;
    if (_DAT_148afc818 == 0) {
      local_res10[0] = switchD_144bb1efb::caseD_1;
      FUN_1413ec640(L"/Script/Bacchus",L"BCS_DeveloperSettings_UserSettings",&DAT_148afc818,0,0x340,
                    8,0x10000006,0,L"Game",&LAB_144cef840,FUN_14447e850,local_res10,&LAB_1415f44d0,
                    &LAB_1413a0860);
      return _DAT_148afc818;
    }
  }
  else {
    lVar1 = _DAT_148afc820;
    if (_DAT_148afc820 == 0) {
      FUN_1414edc40(&DAT_148afc820,&PTR_FUN_1478a42f0);
      lVar1 = _DAT_148afc820;
    }
  }
  return lVar1;
}

