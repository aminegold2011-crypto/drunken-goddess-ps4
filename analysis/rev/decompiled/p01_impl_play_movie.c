// Decompiled by Ghidra headless (p01 pipeline): impl_play_movie / p01_impl_play_movie
// Requested address: 0x144d81cb0
// Function entry: 0x144d81cb0
// Ghidra function: FUN_144d81cb0  namespace: Global
// Body addresses: 76
// ---------------------------------------------------------------

void FUN_144d81cb0(longlong param_1,longlong param_2)

{
  longlong lVar1;
  
  if (*(char *)(param_1 + 200) != '\0') {
    lVar1 = FUN_141504aa0(param_1 + 0xb8);
    if (param_2 == lVar1) {
      *(undefined1 *)(param_1 + 200) = 0;
      FUN_144d816a0(param_1);
      FUN_144d56700(param_1);
    }
  }
  return;
}

