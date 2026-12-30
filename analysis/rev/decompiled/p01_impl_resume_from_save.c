// Decompiled by Ghidra headless (p01 pipeline): impl_resume_from_save / p01_impl_resume_from_save
// Requested address: 0x144e1e040
// Function entry: 0x144e1e040
// Ghidra function: FUN_144e1e040  namespace: Global
// Body addresses: 1103
// ---------------------------------------------------------------

ulonglong FUN_144e1e040(longlong *param_1)

{
  undefined4 uVar1;
  undefined4 uVar2;
  undefined4 uVar3;
  undefined4 uVar4;
  int iVar5;
  void *pvVar6;
  char cVar7;
  int iVar8;
  undefined4 uVar9;
  longlong lVar10;
  ulonglong uVar11;
  longlong lVar12;
  undefined8 uVar13;
  longlong lVar14;
  longlong lVar15;
  int local_res10;
  int local_res14;
  void *local_60;
  int local_58;
  undefined4 local_54;
  undefined8 local_50;
  undefined1 local_48;
  void *local_40;
  int local_38;
  undefined4 local_34;
  undefined1 local_30;
  undefined1 local_2f;
  
  lVar10 = FUN_144e1a2a0();
  uVar11 = 0;
  if ((((lVar10 == 0) || (uVar11 = *(ulonglong *)(lVar10 + 0x3d8), uVar11 == 0)) ||
      (*(int *)(uVar11 + 0x28) < 7)) ||
     ((*(char *)(uVar11 + 0x280) == '\0' ||
      (uVar11 = (**(code **)(*param_1 + 0x2e8))(param_1), (char)uVar11 != '\0')))) {
    return uVar11 & 0xffffffffffffff00;
  }
  lVar12 = FUN_144e1a2a0(param_1);
  lVar14 = 0;
  lVar10 = *(longlong *)(lVar12 + 0x3d8);
  cVar7 = *(char *)(lVar10 + 0x281);
  uVar1 = *(undefined4 *)(lVar10 + 0x284);
  uVar2 = *(undefined4 *)(lVar10 + 0x288);
  uVar3 = *(undefined4 *)(lVar10 + 0x28c);
  uVar4 = *(undefined4 *)(lVar10 + 0x290);
  local_60 = (void *)0x0;
  local_58 = *(int *)(lVar10 + 0x2a0);
  lVar15 = (longlong)local_58;
  pvVar6 = *(void **)(lVar10 + 0x298);
  if (local_58 == 0) {
    local_54 = 0;
  }
  else {
    FUN_14115d520(0x10,4,local_58,0,&local_60,local_58,&local_54);
    memcpy(local_60,pvVar6,lVar15 << 4);
  }
  local_50 = *(undefined8 *)(lVar10 + 0x2a8);
  local_48 = *(undefined1 *)(lVar10 + 0x2b0);
  local_40 = (void *)0x0;
  local_38 = *(int *)(lVar10 + 0x2c0);
  lVar15 = (longlong)local_38;
  pvVar6 = *(void **)(lVar10 + 0x2b8);
  if (local_38 == 0) {
    local_34 = 0;
  }
  else {
    FUN_14115d520(0x14,4,local_38,0,&local_40,local_38,&local_34);
    memcpy(local_40,pvVar6,lVar15 * 0x14);
  }
  local_30 = *(undefined1 *)(lVar10 + 0x2c8);
  local_2f = *(undefined1 *)(lVar10 + 0x2c9);
  lVar10 = FUN_142f07690(param_1);
  if (lVar10 != 0) {
    uVar13 = FUN_142f07690(param_1);
    lVar10 = FUN_144d49b10(uVar13);
    if (lVar10 != 0) {
      *(undefined2 *)(param_1 + 0x3e) = 0x101;
      iVar8 = FUN_144e0a7a0(lVar12);
      if (cVar7 == '\0') {
        iVar8 = iVar8 + 1;
      }
      *(int *)(lVar12 + 0x26c) = iVar8;
      *(undefined1 *)((longlong)param_1 + 0x1f2) = 1;
      if ((*(longlong *)(lVar10 + 0xb8) != 0) &&
         (*(longlong *)(*(longlong *)(lVar10 + 0xb8) + 0x340) != 0)) {
        iVar8 = *(int *)(lVar12 + 0x274);
        if (cVar7 == '\0') {
          if (iVar8 < 0) {
            iVar8 = 0;
          }
          iVar8 = iVar8 + 1;
        }
        else if (iVar8 < 1) {
          iVar8 = 1;
        }
        uVar9 = FUN_144df1330(lVar10,iVar8);
        FUN_144daafa0(*(undefined8 *)(*(longlong *)(lVar10 + 0xb8) + 0x340),uVar9);
      }
      if ((*(longlong *)(lVar10 + 0xb0) != 0) &&
         (lVar15 = *(longlong *)(*(longlong *)(lVar10 + 0xb0) + 0x340), lVar15 != 0)) {
        FUN_144dab010(lVar15,uVar1,0);
      }
      if ((*(longlong *)(lVar10 + 0xb8) != 0) &&
         (lVar15 = *(longlong *)(*(longlong *)(lVar10 + 0xb8) + 0x340), lVar15 != 0)) {
        FUN_144dab010(lVar15,uVar2,0);
      }
      iVar8 = *(int *)((longlong)param_1 + 0x74);
      iVar5 = (int)param_1[0xf];
      *(undefined4 *)((longlong)param_1 + 0x74) = uVar4;
      *(undefined4 *)(param_1 + 0xf) = uVar3;
      FUN_144e200f0(param_1,cVar7,0);
      *(undefined1 *)((longlong)param_1 + 0x1f1) = 0;
      cVar7 = (**(code **)(*param_1 + 0x2e8))(param_1);
      if (cVar7 != '\0') {
        *(undefined1 *)((longlong)param_1 + 0x211) = local_30;
        *(undefined1 *)((longlong)param_1 + 0x212) = local_2f;
        if (iVar8 != *(int *)((longlong)param_1 + 0x74)) {
          local_res10 = iVar8;
          local_res14 = *(int *)((longlong)param_1 + 0x74);
          FUN_142302eb0(param_1 + 0x12,&local_res10);
        }
        if (iVar5 != (int)param_1[0xf]) {
          local_res10 = iVar5;
          local_res14 = (int)param_1[0xf];
          FUN_142302eb0(param_1 + 0x10,&local_res10);
        }
        if (*(longlong *)(lVar10 + 0xb0) == 0) {
          lVar15 = 0;
        }
        else {
          lVar15 = *(longlong *)(*(longlong *)(lVar10 + 0xb0) + 0x340);
          if ((DAT_1489189c0 != '\0') && (lVar15 != 0)) {
            thunk_FUN_14141a2b0(lVar15);
          }
        }
        if (((*(longlong *)(lVar10 + 0xb8) != 0) &&
            (lVar14 = *(longlong *)(*(longlong *)(lVar10 + 0xb8) + 0x340), DAT_1489189c0 != '\0'))
           && (lVar14 != 0)) {
          thunk_FUN_14141a2b0(lVar14);
        }
        FUN_144e1d560(*(undefined8 *)(lVar10 + 0x2a8),lVar15,lVar14);
        if (lVar15 != 0) {
          FUN_144dab010(lVar15,uVar1,0);
        }
        if (lVar14 != 0) {
          FUN_144dab010(lVar14,uVar2,0);
        }
        *(undefined1 *)((longlong)param_1 + 0x1f2) = 0;
        uVar11 = 1;
        *(undefined1 *)(lVar12 + 0x41c) = 0;
        *(undefined1 *)(lVar12 + 0x1b7) = 0;
        goto LAB_144e1e335;
      }
      *(int *)((longlong)param_1 + 0x74) = iVar8;
      *(int *)(param_1 + 0xf) = iVar5;
      *(undefined1 *)((longlong)param_1 + 0x1f2) = 0;
      *(undefined1 *)(param_1 + 0x3e) = 0;
    }
  }
  uVar11 = 0;
LAB_144e1e335:
  if (local_40 != (void *)0x0) {
    FUN_1411c4430();
  }
  if (local_60 != (void *)0x0) {
    FUN_1411c4430();
  }
  return uVar11;
}

