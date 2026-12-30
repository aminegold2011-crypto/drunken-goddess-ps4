// Decompiled by Ghidra headless (p01 pipeline): impl_soul_read_save / p01_impl_soul_read_save
// Requested address: 0x144e31ec0
// Function entry: 0x144e31ec0
// Ghidra function: FUN_144e31ec0  namespace: Global
// Body addresses: 1474
// ---------------------------------------------------------------

void FUN_144e31ec0(longlong param_1,longlong param_2)

{
  uint *puVar1;
  longlong *plVar2;
  longlong *plVar3;
  ulonglong uVar4;
  uint uVar5;
  bool bVar6;
  longlong lVar7;
  uint *puVar8;
  longlong *plVar9;
  longlong *plVar10;
  uint uVar11;
  int iVar12;
  uint uVar13;
  int *piVar14;
  longlong local_res10;
  ulonglong in_stack_ffffffffffffff28;
  int local_c8;
  uint uStack_c4;
  uint uStack_b4;
  int iStack_b0;
  undefined4 uStack_ac;
  int local_a0;
  uint uStack_9c;
  undefined8 uStack_98;
  undefined8 local_90;
  undefined8 uStack_88;
  longlong *local_80;
  uint local_68;
  uint uStack_64;
  undefined8 local_58;
  longlong local_50 [3];
  
  bVar6 = 1 < *(int *)(param_1 + 0xc0);
  local_res10 = param_2;
  if (!bVar6) {
    FUN_141218d70(param_1 + 0x78);
  }
  *(undefined4 *)(param_1 + 0x80) = 0;
  if (*(int *)(param_1 + 0x84) != 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(0x14,4,0,param_1 + 0x78,in_stack_ffffffffffffff28,(int *)(param_1 + 0x84));
  }
  *(undefined4 *)(param_1 + 0xa8) = 0xffffffff;
  *(undefined4 *)(param_1 + 0xac) = 0;
  *(undefined4 *)(param_1 + 0xa0) = 0;
  if ((*(int *)(param_1 + 0xa4) < 0) || (0x80 < *(int *)(param_1 + 0xa4))) {
    *(undefined4 *)(param_1 + 0xa4) = 0x80;
    FUN_141151160(param_1 + 0x88,0);
  }
  if (bVar6) {
    *(undefined4 *)(param_1 + 0xc0) = 1;
    FUN_14120dff0(param_1 + 0x78);
  }
  *(undefined4 *)(param_1 + 0xd0) = 0;
  if (*(int *)(param_1 + 0xd4) != 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(8,4,0,param_1 + 200,in_stack_ffffffffffffff28,(int *)(param_1 + 0xd4));
  }
  *(undefined1 *)(param_1 + 0x31a) = 0;
  *(undefined4 *)(param_1 + 0xe0) = 0;
  if (*(int *)(param_1 + 0xe4) != 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(8,4,0,param_1 + 0xd8,in_stack_ffffffffffffff28,(int *)(param_1 + 0xe4));
  }
  plVar2 = (longlong *)(param_1 + 0x108);
  *(undefined4 *)(param_1 + 0x110) = 0;
  if (*(int *)(param_1 + 0x114) != 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(8,4,0,plVar2,in_stack_ffffffffffffff28,(int *)(param_1 + 0x114));
  }
  plVar3 = (longlong *)(param_1 + 0x118);
  *(undefined4 *)(param_1 + 0x120) = 0;
  if (*(int *)(param_1 + 0x124) != 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(8,4,0,plVar3,in_stack_ffffffffffffff28,(int *)(param_1 + 0x124));
  }
  local_58 = 0;
  *(undefined8 *)(param_1 + 0x128) = 0;
  plVar10 = (longlong *)(param_1 + 0x130);
  if (plVar10 != local_50) {
    if (*plVar10 != 0) {
      FUN_1411c4430();
    }
    *plVar10 = 0;
    *(undefined8 *)(param_1 + 0x138) = 0;
  }
  *(undefined4 *)(param_1 + 0xf0) = 0;
  if (*(int *)(param_1 + 0xf4) < 0) {
    in_stack_ffffffffffffff28 = in_stack_ffffffffffffff28 & 0xffffffff00000000;
    FUN_1411400d0(8,4,0,param_1 + 0xe8,in_stack_ffffffffffffff28,param_1 + 0xf4);
  }
  *(undefined4 *)(param_1 + 0x100) = 0;
  if (*(int *)(param_1 + 0x104) < 0) {
    FUN_1411400d0(8,4,0,param_1 + 0xf8,in_stack_ffffffffffffff28 & 0xffffffff00000000,
                  param_1 + 0x104);
  }
  if (local_res10 != 0) {
    plVar10 = (longlong *)(local_res10 + 0x1f0);
    local_c8 = 0;
    uVar5 = *(uint *)(local_res10 + 0x218);
    puVar1 = (uint *)(local_res10 + 0x200);
    uStack_c4 = 1;
    uStack_b4 = 0;
    iStack_b0 = 0;
    if (uVar5 != 0) {
      puVar8 = *(uint **)(local_res10 + 0x210);
      if (*(uint **)(local_res10 + 0x210) == (uint *)0x0) {
        puVar8 = puVar1;
      }
      uVar11 = *puVar8;
      local_c8 = 0;
      iStack_b0 = 0;
      while (uVar11 == 0) {
        lVar7 = (longlong)local_c8;
        iStack_b0 = iStack_b0 + 0x20;
        local_c8 = local_c8 + 1;
        if ((int)((uVar5 - 1) + ((int)(uVar5 - 1) >> 0x1f & 0x1fU)) >> 5 < local_c8)
        goto LAB_144e3219a;
        uVar11 = puVar8[lVar7 + 1];
      }
      uStack_c4 = -uVar11 & uVar11;
      uVar4 = (ulonglong)uStack_c4 * 2 + 1;
      lVar7 = 0x3f;
      if (uVar4 != 0) {
        for (; uVar4 >> lVar7 == 0; lVar7 = lVar7 + -1) {
        }
      }
      uStack_b4 = iStack_b0 + -1 + (int)lVar7;
      if ((int)uVar5 < (int)uStack_b4) {
LAB_144e3219a:
        uStack_b4 = uVar5;
      }
    }
    uStack_64 = *(uint *)(local_res10 + 0x218);
    local_90 = CONCAT44(uStack_b4,0xffffffff);
    uStack_88 = CONCAT44(uStack_ac,iStack_b0);
    iVar12 = (int)uStack_64 >> 5;
    local_68 = -1 << ((byte)uStack_64 & 0x1f);
    uVar13 = uStack_64 & 0xffffffe0;
    local_a0 = local_c8;
    uStack_9c = uStack_c4;
    local_80 = plVar10;
    uStack_98 = puVar1;
    uVar11 = uStack_64;
    if (uStack_64 != uVar5) {
      puVar8 = *(uint **)(local_res10 + 0x210);
      if (*(uint **)(local_res10 + 0x210) == (uint *)0x0) {
        puVar8 = puVar1;
      }
      uVar11 = local_68 & puVar8[iVar12];
      while (uVar11 == 0) {
        lVar7 = (longlong)iVar12;
        uVar13 = uVar13 + 0x20;
        iVar12 = iVar12 + 1;
        if ((int)((uVar5 - 1) + ((int)(uVar5 - 1) >> 0x1f & 0x1fU)) >> 5 < iVar12)
        goto LAB_144e32255;
        uVar11 = puVar8[lVar7 + 1];
        local_68 = 0xffffffff;
      }
      uVar4 = (ulonglong)(-uVar11 & uVar11) * 2 + 1;
      lVar7 = 0x3f;
      if (uVar4 != 0) {
        for (; uVar4 >> lVar7 == 0; lVar7 = lVar7 + -1) {
        }
      }
      uStack_64 = (int)lVar7 + -1 + uVar13;
      uVar11 = uStack_64;
      if ((int)uVar5 < (int)uStack_64) {
LAB_144e32255:
        uStack_64 = uVar5;
        uVar11 = uVar5;
      }
    }
    while( true ) {
      if ((local_90._4_4_ == uVar11) && (uStack_98 == puVar1)) break;
      lVar7 = *plVar10 + (longlong)(int)local_90._4_4_ * 0x14;
      if ((*(longlong *)(*plVar10 + (longlong)(int)local_90._4_4_ * 0x14) != 0) &&
         (0 < *(int *)(lVar7 + 8))) {
        FUN_1417f9eb0(param_1 + 0x78,lVar7,lVar7 + 8);
      }
      local_90 = CONCAT44(local_90._4_4_,(uint)local_90 & ~uStack_9c);
      FUN_141149f80(&local_a0);
    }
    plVar9 = *(longlong **)(local_res10 + 0x240);
    plVar10 = plVar9 + *(int *)(local_res10 + 0x248);
    for (; plVar9 != plVar10; plVar9 = plVar9 + 1) {
      if (*plVar9 != 0) {
        FUN_1412bc710(param_1 + 200,plVar9);
      }
    }
    plVar9 = *(longlong **)(local_res10 + 0x250);
    plVar10 = plVar9 + *(int *)(local_res10 + 600);
    lVar7 = local_res10;
    for (; local_res10 = lVar7, plVar9 != plVar10; plVar9 = plVar9 + 1) {
      if (*plVar9 != 0) {
        FUN_1412bc710(param_1 + 0xd8,plVar9);
      }
      lVar7 = local_res10;
    }
    plVar9 = *(longlong **)(lVar7 + 0x260);
    plVar10 = plVar9 + *(int *)(lVar7 + 0x268);
    for (; plVar9 != plVar10; plVar9 = plVar9 + 1) {
      if (*plVar9 != 0) {
        iVar12 = *(int *)(param_1 + 0x110);
        if (iVar12 == *(int *)(param_1 + 0x114)) {
          iVar12 = FUN_14113f360(0x408,plVar2,param_1 + 0x114);
        }
        *(int *)(param_1 + 0x110) = iVar12 + 1;
        *(longlong *)(*plVar2 + (longlong)iVar12 * 8) = *plVar9;
      }
    }
    piVar14 = (int *)(param_1 + 0x124);
    plVar10 = *(longlong **)(lVar7 + 0x270);
    plVar2 = plVar10 + *(int *)(lVar7 + 0x278);
    for (; plVar10 != plVar2; plVar10 = plVar10 + 1) {
      lVar7 = *plVar10;
      if (lVar7 != 0) {
        iVar12 = *(int *)(param_1 + 0x120);
        if (iVar12 == *piVar14) {
          iVar12 = FUN_14113f360(0x408,plVar3,piVar14);
        }
        *(int *)(param_1 + 0x120) = iVar12 + 1;
        *(longlong *)(*plVar3 + (longlong)iVar12 * 8) = lVar7;
        iVar12 = *(int *)(param_1 + 0x120) + -5;
        if (0 < iVar12) {
          memmove((void *)*plVar3,(void *)(*plVar3 + (longlong)iVar12 * 8),0x28);
          *(int *)(param_1 + 0x120) = *(int *)(param_1 + 0x120) - iVar12;
          FUN_14113fd70(8,4,plVar3,*(undefined4 *)(param_1 + 0x120),piVar14);
        }
      }
    }
  }
  FUN_144e2a9c0(param_1);
  FUN_144e365b0(param_1 + 0x2b0);
  *(undefined1 *)(param_1 + 0x318) = 0;
  FUN_144e32490(param_1,0);
  FUN_142302eb0(param_1 + 0x58,&local_res10);
  FUN_142302eb0(param_1 + 0x68,&local_res10);
  return;
}

