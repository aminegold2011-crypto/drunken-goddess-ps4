// Decompiled by Ghidra headless (p01 pipeline): entry_guarded_main_call / p01_entry_guarded_main_call
// Requested address: 0x144464d10
// Function entry: 0x144464d10
// Ghidra function: FUN_144464d10  namespace: Global
// Body addresses: 361
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_144464d10(undefined8 param_1)

{
  int iVar1;
  char cVar2;
  char cVar3;
  undefined4 uVar4;
  undefined8 uVar5;
  int local_res8 [2];
  LPWSTR in_stack_00000028;
  int local_18 [4];
  
  _set_invalid_parameter_handler(FUN_1444642d0);
  _DAT_148890ee8 = param_1;
  if (in_stack_00000028 == (LPWSTR)0x0) {
    in_stack_00000028 = GetCommandLineW();
    cVar2 = FUN_14446a870();
    if (cVar2 != '\0') {
      in_stack_00000028 = L"";
      if (_DAT_148ad1858 != 0) {
        in_stack_00000028 = _DAT_148ad1850;
      }
    }
  }
  cVar2 = FUN_1412d38c0(in_stack_00000028,L"unattended");
  if (cVar2 != '\0') {
    SetErrorMode(0x8003);
  }
  cVar2 = FUN_1412d38c0(in_stack_00000028,L"crashreports");
  if (cVar2 != '\0') {
    DAT_14880e114 = 1;
  }
  local_res8[0] = 0;
  local_18[0] = 0;
  FUN_1412dcb10(in_stack_00000028,L"-processaffinity=",local_res8,0);
  FUN_1412dcb10(in_stack_00000028,L"-processaffinityphysical=",local_18,0);
  if (local_res8[0] == 0) {
    if (local_18[0] == 0) goto LAB_144464dee;
    uVar5 = 1;
    iVar1 = local_18[0];
  }
  else {
    uVar5 = 0;
    iVar1 = local_res8[0];
  }
  FUN_141329550(iVar1,uVar5);
LAB_144464dee:
  cVar2 = FUN_1412d38c0(in_stack_00000028,L"noexceptionhandler");
  FUN_1412d38c0(in_stack_00000028,L"IgnoreDebugger");
  cVar3 = FUN_1412d38c0(in_stack_00000028,L"noinnerexception");
  if (((cVar3 != '\0') || (DAT_1488140b9 != '\0')) || (cVar2 != '\0')) {
    DAT_148707820 = 0;
  }
  if ((DAT_148842dd8 == '\0') && (cVar2 == '\0')) {
    DAT_148842e09 = 1;
    uVar4 = FUN_1444639e0(in_stack_00000028);
    DAT_148842e09 = 0;
  }
  else {
    uVar4 = FUN_1444636c0(in_stack_00000028);
  }
  return uVar4;
}

