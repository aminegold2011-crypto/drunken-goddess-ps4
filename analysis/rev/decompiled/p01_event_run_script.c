// Decompiled by Ghidra headless (p01 pipeline): event_run_script / p01_event_run_script
// Requested address: 0x1444804a0
// Function entry: 0x1444804a0
// Ghidra function: FUN_1444804a0  namespace: Global
// Body addresses: 152
// ---------------------------------------------------------------

/* WARNING: Removing unreachable block (ram,0x000144480526) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_1444804a0(undefined8 param_1)

{
  undefined8 *puVar1;
  undefined8 local_18;
  undefined8 local_10;
  
  FUN_14115ec10(&local_18,L"RunScript");
  if (_DAT_148ad24c0 == _DAT_148ad24c4) {
    _DAT_148ad24c0 = FUN_14113f360(0x810,&DAT_148ad24b8,&DAT_148ad24c4);
  }
  puVar1 = (undefined8 *)((longlong)_DAT_148ad24c0 * 0x10 + _DAT_148ad24b8);
  _DAT_148ad24c0 = _DAT_148ad24c0 + 1;
  *puVar1 = 0;
  *puVar1 = local_18;
  *(undefined4 *)(puVar1 + 1) = (undefined4)local_10;
  *(undefined4 *)((longlong)puVar1 + 0xc) = local_10._4_4_;
  local_10 = 0;
  local_18 = 0;
  thunk_FUN_144486310(param_1);
  return;
}

