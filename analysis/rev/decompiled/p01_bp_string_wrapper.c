// Decompiled by Ghidra headless (p01 pipeline): bp_string_wrapper / p01_bp_string_wrapper
// Requested address: 0x140f9cbc0
// Function entry: 0x140f9cbc0
// Ghidra function: FUN_140f9cbc0  namespace: Global
// Body addresses: 19
// ---------------------------------------------------------------

undefined8 FUN_140f9cbc0(void)

{
  wchar_t wVar1;
  undefined4 uVar2;
  wchar_t *pwVar3;
  ushort uVar4;
  wchar_t *pwStack_18;
  int iStack_10;
  bool bStack_c;
  undefined3 uStack_b;
  
  pwVar3 = L"ExecuteUbergraph";
  uVar4 = 0;
  wVar1 = u_ExecuteUbergraph_146962dc0[0];
  while (wVar1 != L'\0') {
    pwVar3 = pwVar3 + 1;
    uVar4 = uVar4 | wVar1;
    wVar1 = *pwVar3;
  }
  _bStack_c = CONCAT31(uStack_b,(uVar4 & 0xff80) != 0);
  iStack_10 = (int)((longlong)(pwVar3 + -0xa34b16e0) >> 1);
  pwStack_18 = L"ExecuteUbergraph";
  if (iStack_10 == 0) {
    uRam00000001488f5aa0 = 0;
    return 0x1488f5aa0;
  }
  uVar2 = FUN_141302d10(L"ExecuteUbergraph",&iStack_10);
  FUN_14130fb70(0x1488f5aa0,&pwStack_18,1,uVar2);
  return 0x1488f5aa0;
}

