// Decompiled by Ghidra headless (p01 pipeline): impl_dialogue_text_revealed / p01_impl_dialogue_text_revealed
// Requested address: 0x144d7d920
// Function entry: 0x144d7d920
// Ghidra function: FUN_144d7d920  namespace: Global
// Body addresses: 194
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144d7d920(longlong param_1,int param_2)

{
  uint uVar1;
  char cVar2;
  longlong *plVar3;
  
  if (((*(char *)(param_1 + 0x14b) == '\0') && (*(char *)(param_1 + 0x144) != '\0')) &&
     (param_2 == *(int *)(param_1 + 0x140))) {
    if ((*(char *)(param_1 + 0x14a) != '\0') && (*(longlong *)(param_1 + 0xd0) != 0)) {
      uVar1 = *(uint *)(*(longlong *)(param_1 + 0xd0) + 0xc);
      if ((int)uVar1 < _DAT_14891bb08) {
        plVar3 = (longlong *)
                 (*(longlong *)(_DAT_14891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
                 ((ulonglong)uVar1 & 0xffff) * 0x18);
      }
      else {
        plVar3 = (longlong *)0x0;
      }
      if ((*plVar3 >> 0x20 & 0x10200000U) == 0) {
        cVar2 = (**(code **)(*(longlong *)(*(longlong *)(param_1 + 0xd0) + 0x250) + 0xa8))();
        if (cVar2 != '\0') {
          (**(code **)(**(longlong **)(param_1 + 0xd0) + 0x650))();
        }
      }
    }
    if (*(char *)(param_1 + 0x148) != '\0') {
      FUN_144d7dc80(param_1);
      return;
    }
  }
  return;
}

