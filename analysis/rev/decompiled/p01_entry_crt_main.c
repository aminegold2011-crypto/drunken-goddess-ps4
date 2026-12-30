// Decompiled by Ghidra headless (p01 pipeline): entry_crt_main / p01_entry_crt_main
// Requested address: 0x1467cb4b4
// Function entry: 0x1467cb4b4
// Ghidra function: FUN_1467cb4b4  namespace: Global
// Body addresses: 335
// ---------------------------------------------------------------

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_1467cb4b4(void)

{
  bool bVar1;
  char cVar2;
  undefined1 uVar3;
  undefined2 uVar4;
  int iVar5;
  longlong *plVar6;
  undefined8 uVar7;
  undefined8 unaff_RBX;
  
  iVar5 = (int)unaff_RBX;
  cVar2 = FUN_1467ca744(1);
  if (cVar2 == '\0') {
    FUN_1467cb720(7);
  }
  else {
    bVar1 = false;
    uVar3 = __scrt_acquire_startup_lock();
    iVar5 = (int)CONCAT71((int7)((ulonglong)unaff_RBX >> 8),uVar3);
    if (_DAT_148b73298 != 1) {
      if (_DAT_148b73298 == 0) {
        _DAT_148b73298 = 1;
        iVar5 = _initterm_e(&DAT_146922928,&DAT_146922948);
        if (iVar5 != 0) {
          return 0xff;
        }
        _initterm(&DAT_1468f2f98,&DAT_146922868);
        _DAT_148b73298 = 2;
      }
      else {
        bVar1 = true;
      }
      __scrt_release_startup_lock(uVar3);
      plVar6 = (longlong *)FUN_1467d4c9c();
      if ((*plVar6 != 0) && (cVar2 = FUN_1467ca80c(plVar6), cVar2 != '\0')) {
        (*(code *)PTR__guard_dispatch_icall_1468f2f68)(0,2);
      }
      plVar6 = (longlong *)FUN_1467d4ca4();
      if ((*plVar6 != 0) && (cVar2 = FUN_1467ca80c(plVar6), cVar2 != '\0')) {
        _register_thread_local_exe_atexit_callback(*plVar6);
      }
      uVar4 = __scrt_get_show_window_mode();
      uVar7 = _get_narrow_winmain_command_line();
      iVar5 = FUN_14446c5c0(&IMAGE_DOS_HEADER_140000000,0,uVar7,uVar4);
      cVar2 = FUN_1467cb8b0();
      if (cVar2 != '\0') {
        if (!bVar1) {
          _cexit();
        }
        __scrt_uninitialize_crt(1,0);
        return iVar5;
      }
      goto LAB_1467cb615;
    }
  }
  FUN_1467cb720(7);
LAB_1467cb615:
                    /* WARNING: Subroutine does not return */
  exit(iVar5);
}

