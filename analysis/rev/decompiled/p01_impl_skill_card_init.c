// Decompiled by Ghidra headless (p01 pipeline): impl_skill_card_init / p01_impl_skill_card_init
// Requested address: 0x144e94da0
// Function entry: 0x144e94da0
// Ghidra function: FUN_144e94da0  namespace: Global
// Body addresses: 471
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144e94da0(longlong param_1,undefined8 param_2,int param_3)

{
  int iVar1;
  longlong lVar2;
  undefined8 uVar3;
  undefined8 *puVar4;
  int iVar5;
  longlong local_res8;
  code *local_28;
  undefined4 uStack_20;
  
  lVar2 = FUN_141504aa0(param_1 + 0x10c);
  if ((lVar2 != 0) && (*(longlong *)(param_1 + 0x118) != 0)) {
    uVar3 = FUN_14488a910(lVar2);
    FUN_144c5a0f0(uVar3,*(undefined8 *)(param_1 + 0x118));
  }
  *(undefined8 *)(param_1 + 0x10c) = 0;
  *(undefined8 *)(param_1 + 0x118) = 0;
  FUN_144d142d0(param_1 + 0x68,param_2);
  iVar5 = 3;
  if (param_3 < 3) {
    iVar5 = param_3;
  }
  iVar1 = 0;
  if (0 < iVar5) {
    iVar1 = iVar5;
  }
  *(int *)(param_1 + 0x100) = iVar1;
  uStack_20 = _DAT_148b00348;
  local_28 = _DAT_148b00340;
  (**(code **)(*(longlong *)(param_1 + 0x28) + 0x38))(param_1 + 0x28,&local_28);
  uStack_20 = _DAT_148b00358;
  local_28 = _DAT_148b00350;
  (**(code **)(*(longlong *)(param_1 + 0x28) + 0x38))(param_1 + 0x28,&local_28);
  uStack_20 = _DAT_148b00368;
  local_28 = _DAT_148b00360;
  (**(code **)(*(longlong *)(param_1 + 0x28) + 0x38))(param_1 + 0x28,&local_28);
  uStack_20 = _DAT_148b00378;
  local_28 = _DAT_148b00370;
  (**(code **)(*(longlong *)(param_1 + 0x28) + 0x38))(param_1 + 0x28,&local_28);
  uStack_20 = _DAT_148b00388;
  local_28 = _DAT_148b00380;
  (**(code **)(*(longlong *)(param_1 + 0x28) + 0x38))(param_1 + 0x28,&local_28);
  lVar2 = FUN_144e94290(param_1);
  if (lVar2 != 0) {
    local_res8 = lVar2;
    if (DAT_1489189c0 != '\0') {
      thunk_FUN_14141a2b0(lVar2);
    }
    FUN_141502df0(param_1 + 0x10c,&local_res8);
    uVar3 = FUN_14488a910(lVar2);
    local_28 = FUN_144e94f80;
    uStack_20 = 0;
    puVar4 = (undefined8 *)FUN_144de6cb0(uVar3,&local_res8,param_1,&local_28);
    *(undefined8 *)(param_1 + 0x118) = *puVar4;
  }
  return;
}

