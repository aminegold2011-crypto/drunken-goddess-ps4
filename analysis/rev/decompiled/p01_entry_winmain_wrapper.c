// Decompiled by Ghidra headless (p01 pipeline): entry_winmain_wrapper / p01_entry_winmain_wrapper
// Requested address: 0x14446c5c0
// Function entry: 0x14446c5c0
// Ghidra function: FUN_14446c5c0  namespace: Global
// Body addresses: 164
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4
FUN_14446c5c0(undefined8 param_1,undefined8 param_2,undefined8 param_3,undefined8 param_4)

{
  undefined4 uVar1;
  longlong lVar2;
  undefined8 uVar3;
  
  uVar3 = 0;
  uVar1 = FUN_144464d10();
  if (DAT_148ad184c == '\0') {
    DAT_148ad184c = '\x01';
    FUN_1415b8bc0();
    FUN_141325cc0();
    if (_DAT_148838da8 != (undefined8 *)0x0) {
      FUN_14127f8c0();
      if (_DAT_148838da8 != (undefined8 *)0x0) {
        (**(code **)*_DAT_148838da8)(_DAT_148838da8,1,param_3,param_4,uVar3);
      }
      _DAT_148838da8 = (undefined8 *)0x0;
    }
    lVar2 = FUN_1412cdfb0();
    if (lVar2 != 0) {
      uVar3 = FUN_1412cdfb0();
      FUN_1412d9060(uVar3);
    }
    FUN_141217130();
    FUN_1412170b0();
    switchD_144bb1efb::caseD_1();
  }
  if (DAT_148ad1700 != '\0') {
    Sleep(0xffffffff);
  }
  return uVar1;
}

