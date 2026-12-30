// Decompiled by Ghidra headless (p01 pipeline): maingame_bartender_fam_gauge / p01_maingame_bartender_fam_gauge
// Requested address: 0x144d24f40
// Function entry: 0x144d24f40
// Ghidra function: FUN_144d24f40  namespace: Global
// Body addresses: 259
// ---------------------------------------------------------------

void FUN_144d24f40(undefined8 param_1,longlong param_2)

{
  void *_Src;
  longlong lVar1;
  void *local_28;
  ulonglong local_20;
  void *local_18;
  int local_10;
  undefined4 local_c;
  
  local_28 = (void *)0x0;
  local_20 = 0;
  FUN_14149d620();
  if (*(longlong *)(param_2 + 0x20) == 0) {
    *(undefined8 *)(param_2 + 0x88) = *(undefined8 *)(*(longlong *)(param_2 + 0x88) + 0x18);
    FUN_1414d5580(param_2,&local_28);
  }
  else {
    FUN_1414d5550(param_2,*(undefined8 *)(param_2 + 0x18),&local_28);
  }
  _Src = local_28;
  local_18 = (void *)0x0;
  *(ulonglong *)(param_2 + 0x20) =
       (ulonglong)(*(longlong *)(param_2 + 0x20) != 0) + *(longlong *)(param_2 + 0x20);
  lVar1 = (longlong)(int)local_20;
  local_10 = (int)local_20;
  if ((int)local_20 == 0) {
    local_c = 0;
  }
  else {
    FUN_14115d520(8,8,local_20 & 0xffffffff,0,&local_18,(int)local_20,&local_c);
    memcpy(local_18,_Src,lVar1 << 3);
  }
  FUN_144df2fa0(param_1,&local_18);
  if (local_28 != (void *)0x0) {
    FUN_1411c4430();
  }
  return;
}

