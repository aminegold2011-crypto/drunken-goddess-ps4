// Decompiled by Ghidra headless (p01 pipeline): impl_can_use_trick / p01_impl_can_use_trick
// Requested address: 0x144ded680
// Function entry: 0x144ded680
// Ghidra function: FUN_144ded680  namespace: Global
// Body addresses: 441
// ---------------------------------------------------------------

/* WARNING: Function: __security_check_cookie replaced with injection: security_check_cookie */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144ded680(longlong param_1,longlong param_2,undefined1 *param_3)

{
  int iVar1;
  undefined4 uVar2;
  longlong lVar3;
  undefined4 uVar4;
  int iVar5;
  int iVar6;
  undefined8 uVar7;
  undefined4 *puVar8;
  longlong lVar9;
  undefined1 auStack_68 [32];
  undefined1 local_48 [16];
  ulonglong local_38;
  
  local_38 = _DAT_1487eee00 ^ (ulonglong)auStack_68;
  if (param_2 == 0) {
    *param_3 = 1;
  }
  else if (*(char *)(param_2 + 0xa1) == '\0') {
    *param_3 = 2;
  }
  else if (*(char *)(param_2 + 0x130) == '\0') {
    if (*(char *)(param_2 + 0xa2) != '\0') {
      uVar7 = FUN_142f07690();
      uVar7 = FUN_144deed80(uVar7);
      if ((0 < (int)uVar7) && ((int)((ulonglong)uVar7 >> 0x20) == 0)) {
        *param_3 = 8;
      }
    }
    if ((*(longlong *)(param_1 + 0xb0) != 0) &&
       (lVar9 = *(longlong *)(*(longlong *)(param_1 + 0xb0) + 0x340), lVar9 != 0)) {
      iVar1 = *(int *)(lVar9 + 0x124);
      puVar8 = (undefined4 *)FUN_144dcfc10(param_2,local_48,*(undefined4 *)(lVar9 + 300));
      uVar2 = *puVar8;
      uVar4 = FUN_144dce9d0(param_1,param_2);
      iVar5 = FUN_144df1890(uVar2,*(undefined4 *)(param_1 + 0x47c),*(undefined4 *)(param_1 + 0x488),
                            uVar4);
      if (iVar1 < iVar5) {
        *param_3 = 3;
      }
    }
    if ((((*(char *)(param_1 + 0x478) == '\0') || (*(longlong *)(param_1 + 0xb0) == 0)) ||
        (lVar9 = *(longlong *)(*(longlong *)(param_1 + 0xb0) + 0x340), lVar9 == 0)) ||
       (((*(longlong *)(param_1 + 0xb8) == 0 ||
         (lVar3 = *(longlong *)(*(longlong *)(param_1 + 0xb8) + 0x340), lVar3 == 0)) ||
        (*(int *)(lVar3 + 0x124) <= *(int *)(lVar9 + 0x124))))) {
      if (((*(char *)(param_1 + 0x480) == '\0') || (*(int *)(param_1 + 0x48c) == -1)) ||
         (*(int *)(param_2 + 0x34) == *(int *)(param_1 + 0x48c))) {
        if (((*(int *)(param_1 + 0x484) < 1) || (lVar9 = FUN_144df17e0(param_1), lVar9 == 0)) ||
           (iVar1 = *(int *)(lVar9 + 0x238), iVar5 = *(int *)(param_1 + 0x568),
           iVar6 = FUN_144df1b70(param_1), iVar6 <= iVar1 - iVar5)) {
          *param_3 = 0;
        }
        else {
          *param_3 = 6;
        }
      }
      else {
        *param_3 = 5;
      }
    }
    else {
      *param_3 = 4;
    }
  }
  else {
    *param_3 = 7;
  }
}

