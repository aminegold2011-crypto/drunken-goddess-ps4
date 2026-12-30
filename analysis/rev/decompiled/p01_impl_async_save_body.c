// Decompiled by Ghidra headless (p01 pipeline): impl_async_save_body / p01_impl_async_save_body
// Requested address: 0x144e06510
// Function entry: 0x144e06510
// Ghidra function: FUN_144e06510  namespace: Global
// Body addresses: 1294
// ---------------------------------------------------------------

undefined8 FUN_144e06510(longlong *param_1,undefined1 param_2)

{
  char cVar1;
  int iVar2;
  longlong lVar3;
  longlong lVar4;
  longlong *plVar5;
  undefined8 *puVar6;
  undefined8 uVar7;
  undefined4 uVar8;
  int iVar9;
  longlong *plVar10;
  longlong local_res8;
  
  if (param_1[0x7b] != 0) goto LAB_144e06615;
  local_res8 = FUN_144d0b220(0);
  if ((DAT_1489189c0 != '\0') && (local_res8 != 0)) {
    thunk_FUN_14141a2b0(local_res8);
  }
  lVar3 = FUN_14287b1f0(&local_res8);
  if (lVar3 == 0) {
LAB_144e0658f:
    lVar3 = 0;
  }
  else {
    lVar4 = FUN_144d0b220(0);
    if ((*(int *)(*(longlong *)(lVar3 + 0x10) + 0x38) < *(int *)(lVar4 + 0x38)) ||
       (*(longlong *)
         (*(longlong *)(*(longlong *)(lVar3 + 0x10) + 0x30) + (longlong)*(int *)(lVar4 + 0x38) * 8)
        != lVar4 + 0x30)) goto LAB_144e0658f;
  }
  if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
    thunk_FUN_14141a2b0(lVar3);
  }
  param_1[0x7b] = lVar3;
  if ((char)param_1[0x7e] == '\0') {
    if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
      thunk_FUN_14141a2b0(lVar3);
    }
    lVar3 = param_1[0x7b];
    param_1[0x7c] = lVar3;
  }
  else {
    if ((DAT_1489189c0 != '\0') && (lVar3 != 0)) {
      thunk_FUN_14141a2b0(lVar3);
    }
    lVar3 = param_1[0x7b];
    param_1[0x7d] = lVar3;
  }
  if (lVar3 == 0) {
    return 0;
  }
LAB_144e06615:
  FUN_144e09d30(param_1);
  plVar10 = (longlong *)param_1[0x5c];
  plVar5 = plVar10 + (int)param_1[0x5d];
  for (; plVar10 != plVar5; plVar10 = plVar10 + 1) {
    lVar3 = *plVar10;
    if ((lVar3 != 0) && (*(int *)(lVar3 + 0x34) != 0)) {
      FUN_1411db2a0(param_1[0x7b] + 0x98,lVar3 + 0x34);
    }
  }
  lVar4 = (longlong)*(int *)((longlong)param_1 + 0x23c) + (longlong)(int)param_1[0x48];
  lVar3 = 0x7fffffff;
  if (lVar4 < 0x7fffffff) {
    lVar3 = lVar4;
  }
  uVar8 = 0x80000000;
  if (-0x80000000 < lVar3) {
    uVar8 = (int)lVar3;
  }
  *(undefined4 *)(param_1[0x7b] + 0x1bc) = uVar8;
  *(int *)(param_1[0x7b] + 0x1c0) = (int)param_1[0x48];
  *(int *)(param_1[0x7b] + 0x1c4) = (int)param_1[0x47];
  *(undefined4 *)(param_1[0x7b] + 0x1c8) = *(undefined4 *)((longlong)param_1 + 0x244);
  *(int *)(param_1[0x7b] + 0x2c) = (int)param_1[0x4e];
  *(undefined4 *)(param_1[0x7b] + 0x30) = *(undefined4 *)((longlong)param_1 + 0x19c);
  *(undefined4 *)(param_1[0x7b] + 0x34) = *(undefined4 *)((longlong)param_1 + 0x274);
  *(int *)(param_1[0x7b] + 0x38) = (int)param_1[0x3b];
  *(undefined4 *)(param_1[0x7b] + 0x3c) = *(undefined4 *)((longlong)param_1 + 0x1dc);
  *(char *)(param_1[0x7b] + 0x40) = (char)param_1[0x3c];
  *(undefined4 *)(param_1[0x7b] + 0x44) = *(undefined4 *)((longlong)param_1 + 0x1e4);
  *(undefined1 *)(param_1[0x7b] + 0x1b1) = *(undefined1 *)((longlong)param_1 + 0x25c);
  *(undefined1 *)(param_1[0x7b] + 0x1b2) = *(undefined1 *)((longlong)param_1 + 0x25d);
  lVar3 = FUN_144e09c70(param_1);
  if (lVar3 != 0) {
    *(int *)(lVar3 + 0x1b4) = (int)param_1[0x4c];
  }
  *(undefined4 *)(param_1[0x7b] + 0x28) = 0x13;
  lVar3 = FUN_144e0b870(param_1);
  if (lVar3 != 0) {
    FUN_144e35e90(lVar3,param_1[0x7b]);
  }
  lVar3 = (**(code **)(*param_1 + 0x170))(param_1);
  if ((((lVar3 != 0) && (plVar5 = (longlong *)FUN_144db9a00(lVar3), plVar5 != (longlong *)0x0)) &&
      (cVar1 = (**(code **)(*plVar5 + 0x2e8))(plVar5), cVar1 != '\0')) &&
     (((char)plVar5[0x19] == '\0' && (*(char *)((longlong)param_1 + 0x41c) == '\0')))) {
    FUN_144e20ec0(plVar5,param_1[0x7b] + 0x280);
  }
  FUN_141189300(param_1[0x7b] + 0x48,param_1 + 0x50);
  iVar9 = *(int *)((longlong)param_1 + 0x27c) + (int)param_1[0x4f];
  iVar2 = 5;
  if (iVar9 < 5) {
    iVar2 = iVar9;
  }
  iVar9 = 0;
  if (0 < iVar2) {
    iVar9 = iVar2;
  }
  *(int *)(param_1[0x7b] + 0x1cc) = iVar9;
  *(undefined4 *)(param_1[0x7b] + 0x1d0) = *(undefined4 *)((longlong)param_1 + 0x24c);
  *(int *)(param_1[0x7b] + 0x1d4) = (int)param_1[0x4a];
  *(undefined1 *)(param_1[0x7b] + 0x1d8) = *(undefined1 *)((longlong)param_1 + 0x254);
  *(int *)(param_1[0x7b] + 0x1dc) = (int)param_1[0x4b];
  FUN_141189300(param_1[0x7b] + 0xb8,param_1 + 0x67);
  FUN_141189300(param_1[0x7b] + 0x108,param_1 + 0x71);
  puVar6 = (undefined8 *)FUN_1412b3620(&local_res8);
  *(undefined8 *)(param_1[0x7b] + 0x1e8) = *puVar6;
  lVar3 = param_1[0x7b];
  if (lVar3 != 0) {
    *(undefined4 *)(lVar3 + 0xb0) = 0;
    if (*(int *)(lVar3 + 0xb4) != 0) {
      FUN_1411400d0(4,4,0,lVar3 + 0xa8,0,(int *)(lVar3 + 0xb4));
    }
    plVar10 = (longlong *)param_1[0x60];
    plVar5 = plVar10 + (int)param_1[0x61];
    for (; plVar10 != plVar5; plVar10 = plVar10 + 1) {
      lVar3 = *plVar10;
      if ((lVar3 != 0) && (*(int *)(lVar3 + 0x34) != 0)) {
        lVar4 = param_1[0x7b];
        iVar2 = *(int *)(lVar4 + 0xb0);
        if (iVar2 == *(int *)(lVar4 + 0xb4)) {
          iVar2 = FUN_14113f360(0x404,lVar4 + 0xa8);
        }
        *(int *)(lVar4 + 0xb0) = iVar2 + 1;
        *(undefined4 *)(*(longlong *)(lVar4 + 0xa8) + (longlong)iVar2 * 4) =
             *(undefined4 *)(lVar3 + 0x34);
      }
    }
  }
  plVar5 = param_1 + 0x81;
  if ((char)param_1[0x7e] != '\x01') {
    plVar5 = param_1 + 0x7f;
  }
  FUN_144e0e6a0(param_1,plVar5,param_1[0x7b],param_2);
  if ((char)param_1[0x7e] == '\x01') {
    uVar7 = FUN_144e09c70(param_1);
    FUN_144e0e6a0(param_1,param_1 + 0x7f,uVar7,0);
  }
  FUN_144e0e3f0(param_1);
  return 1;
}

