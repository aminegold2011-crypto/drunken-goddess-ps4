# UE5.8 runtime and reflection anchor map (task p37)

Deterministic, byte-verified anchor map of the UE5.8 runtime and reflection entry points in the original Windows shipping executable of *Drunken Goddess Reflux*. Every address below is checked against the shipping PE bytes by `tools/rev/ue_runtime_anchors.py` (pefile + capstone) and is accompanied by short Ghidra 12.2 decompilation excerpts regenerated from the original executable.

| Field | Value |
| --- | --- |
| Task / agent | p37 / agent-8 |
| JSON schema | `dgps4.ue-runtime-anchors.v1` |
| Generator | `tools/rev/ue_runtime_anchors.py` |
| Document generator | `tools/rev/p37_build_anchor_doc.py` |
| Original executable | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes) |
| Executable SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Image base / entry RVA / entry VA | `0x140000000` / `0x67cb628` / `0x1467cb628` |
| PE TimeDateStamp / .pdata entries | `0x8ed99cff` / 458,625 |
| JSON payload | 154,057 bytes, sha256 `8f14fe793a2f12c6a3e0cc80325a75e085d828f84f3a7f7e5cd27d64d4653e7f` |
| Excerpts source sha256 | `2c6b6a8f9df34b890b9c739e8c9c2b5b66f1d89aa69618f21bcbb8026e2b13c4` |
| Anchors | 13 ({'confirmed': 12, 'probable': 1}) |
| Claims / functions / excerpts / checks | 43 / 50 / 31 / 2,026 |

## Summary

The map contains **13 anchors** covering the full UE5.8 startup and reflection chain needed by the wave-5 port: PE entry → CRT main → WinMain → GuardedMain → `FEngineLoop` lifecycle (`PreInit`, `Init`, `Tick`, `Exit`); `UObject::ProcessEvent`, `UFunction::Invoke`, `FFrame` construction and the `GNatives` script-VM dispatch table; `FName` construction plus the `FNamePool` lookup/insert path and the UnrealNames hardcoded-name table; `UObject` deleting destructor, `NewObject`/`StaticConstructObject` allocation and `StaticFindObjectFast`; UClass registration, native function registration/table binding; and the `/Script/UMG` base classes (`UUserWidget`, `UWidget`, `UPanelWidget`, `UWidgetTree`, `UWidgetBlueprintGeneratedClass`, `UWidgetBlueprintLibrary`, `UCanvasPanelSlot`) with their registration stubs, native init callbacks and native function tables.

Confidence is split into 12 `confirmed` anchors and 1 `probable` anchor (`gnatives_script_vm`): the VM loop, on-disk GNatives table, default handler and 91 registration stubs are observed directly, but the post-static-initialization handler table was not runtime-traced. All evidence is static binary evidence; no runtime execution of the original executable is claimed.

## Anchor index

| # | Anchor id | Title | Category | Address | RVA | Confidence | Functions | Claims | Checks |
| ---: | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | `pe_entry_winmain_guardedmain` | PE entry point, CRT main, WinMain, GuardedMain | startup | `0x1467cb628` | `0x67cb628` | confirmed | 6 | 3 | 46 |
| 2 | `engine_loop_lifecycle` | Engine loop lifecycle: LaunchEngineLoop, FEngineLoop::Init, Tick | engine_lifecycle | `0x1444636c0` | `0x44636c0` | confirmed | 7 | 4 | 93 |
| 3 | `uobject_process_event` | UObject::ProcessEvent | reflection | `0x1414cf160` | `0x14cf160` | confirmed | 3 | 3 | 66 |
| 4 | `ufunction_invoke` | UFunction::Invoke | reflection | `0x1413ee620` | `0x13ee620` | confirmed | 1 | 2 | 19 |
| 5 | `gnatives_script_vm` | GNatives script VM dispatch and registration stubs | script_vm | `0x1414c0670` | `0x14c0670` | probable | 3 | 5 | 1,194 |
| 6 | `fframe_construction` | FFrame constructor | reflection | `0x1414c3280` | `0x14c3280` | confirmed | 1 | 2 | 42 |
| 7 | `fname_construction_pool` | FName constructors and FNamePool lookup | fname | `0x1413027a0` | `0x13027a0` | confirmed | 4 | 4 | 64 |
| 8 | `unrealnames_hardcoded_init` | UnrealNames hardcoded FName initialization | fname | `0x141304920` | `0x1304920` | confirmed | 1 | 3 | 29 |
| 9 | `uobject_lifetime_allocation` | UObject lifetime, NewObject and static construction | uobject | `0x1413912e0` | `0x13912e0` | confirmed | 6 | 4 | 81 |
| 10 | `static_find_object` | StaticFindObjectFast wrapper and internal lookup | reflection | `0x141500380` | `0x1500380` | confirmed | 2 | 3 | 59 |
| 11 | `class_registration_umg` | UClass registration wrapper and implementation | reflection | `0x1413ec640` | `0x13ec640` | confirmed | 2 | 3 | 45 |
| 12 | `native_function_binding` | Native function registration and table binder | reflection | `0x1413efeb0` | `0x13efeb0` | confirmed | 2 | 3 | 62 |
| 13 | `umg_widget_base_classes` | UMG widget base class registration stubs and native function tables | umg | `0x143dbe0a0` | `0x3dbe0a0` | confirmed | 12 | 4 | 226 |

## Anchors

### 1. PE entry point, CRT main, WinMain, GuardedMain (`pe_entry_winmain_guardedmain`)

- **Category:** startup
- **Primary address:** `0x1467cb628` (RVA `0x67cb628`)
- **Confidence:** `confirmed` — Entry chain is directly encoded in the PE header and consecutive call/jmp instructions; every address below is checked against the shipping binary bytes.
- **Verified checks:** 46
- **Function bounds (.pdata):** `0x1467cb628`–`0x1467cb63a` (18 bytes, 1 fragment(s), source: .pdata)

The PE entry stub runs the CRT startup at 0x1467d4bbc, then tail-jumps to CRT main 0x1467cb4b4. CRT main calls WinMain 0x14446c5c0, which calls GuardedMain 0x144464d10. GuardedMain calls the guarded startup path 0x1444639e0 and, in that branch, performs startup helpers and calls LaunchEngineLoop 0x1444636c0.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| PE entry stub | entry | `0x1467cb628` | `0x1467cb63a` | 18 | 1 | .pdata |
| CRT main | startup | `0x1467cb4b4` | `0x1467cb625` | 369 | 1 | .pdata |
| WinMain | startup | `0x14446c5c0` | `0x14446c664` | 164 | 1 | .pdata |
| GuardedMain | startup | `0x144464d10` | `0x144464eb9` | 425 | 1 | .pdata |
| guarded startup path | startup | `0x1444639e0` | `0x144463a14` | 52 | 1 | .pdata |
| LaunchEngineLoop | startup | `0x1444636c0` | `0x1444639da` | 794 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.pe_entry_winmain_guardedmain.entry-chain` | confirmed | resolved | The PE entry point 0x1467cb628 (0x1467cb628-0x1467cb63a) calls CRT startup 0x1467d4bbc and tail-jumps to CRT main 0x1467cb4b4 at 0x1467cb635. | `0x1467cb628`, `0x1467cb62c`, `0x1467cb635`, `0x1467cb4b4` |  |
| `p37.pe_entry_winmain_guardedmain.winmain-guardedmain` | confirmed | resolved | CRT main 0x1467cb4b4 calls WinMain 0x14446c5c0 at 0x1467cb5b5, and WinMain calls GuardedMain 0x144464d10 at 0x14446c5cf. | `0x1467cb5b5`, `0x14446c5cf`, `0x14446c5c0`, `0x144464d10` |  |
| `p37.pe_entry_winmain_guardedmain.guardedmain-launch` | confirmed | resolved | GuardedMain 0x144464d10 writes byte 1 to 0x148842e09 at 0x144464e44, calls the guarded startup path 0x1444639e0 at 0x144464e4e, and in the guarded branch calls LaunchEngineLoop 0x1444636c0 at 0x144464ea5 after helper calls and a reference to the wide string 0x147555680 ('LaunchWindowsStartup.ExceptionHandler'). | `0x144464e44`, `0x144464e4e`, `0x144464e7d`, `0x144464e91`, `0x144464ea5`, `0x147555680` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| pe_header | `0x1467cb628` | AddressOfEntryPoint RVA 0x67cb628 -> VA 0x1467cb628 (ImageBase 0x140000000) |
| insn | `0x1467cb62c` | call 0x1467d4bbc (CRT startup); jmp 0x1467cb4b4 at 0x1467cb635 |
| insn | `0x1467cb5b5` | call WinMain 0x14446c5c0 |
| insn | `0x14446c5cf` | call GuardedMain 0x144464d10 |
| insn | `0x144464e44` | mov byte ptr [0x148842e09], 1 (startup gate byte) |
| insn | `0x144464e4e` | call guarded startup path 0x1444639e0 |
| insn | `0x144464ea5` | call LaunchEngineLoop 0x1444636c0 after init helpers; lea rdx, 0x147555680 at 0x144464e91 |
| string | `0x147555680` | wide string 'LaunchWindowsStartup.ExceptionHandler' |
| bounds | `0x14446c5c0` | WinMain 0x14446c5c0-0x14446c664; preceding 0x14446c5a0-0x14446c5c0 is a separate .pdata function |

#### Structured details

```json
{
  "entry_rva": "0x67cb628",
  "entry_va": "0x1467cb628",
  "exception_handler_name": "LaunchWindowsStartup.ExceptionHandler",
  "guarded_startup_gate_byte": "0x148842e09"
}
```

#### Ghidra pseudocode excerpts

**`crt_main_winmain_call`** — target `crt_main` at `0x1467cb4b4`. CRT main prepares command-line arguments and calls WinMain at 0x14446c5c0. _Origin: Ghidra 12.2 decompile target crt_main (0x1467cb4b4); regenerate with tools/rev/ghidra_targets.tsv._

```c
      uVar5 = FUN_1467cb86c();
      uVar9 = func_0x0001467d67b7();
      uVar7 = FUN_14446c5c0(&IMAGE_DOS_HEADER_140000000,0,uVar9,uVar5);
      unaff_RBX = (ulonglong)uVar7;
      cVar3 = FUN_1467cb8b0();
```

**`winmain_guardedmain_call`** — target `winmain` at `0x14446c5c0`. WinMain wrapper calls GuardedMain (0x144464d10). _Origin: Ghidra 12.2 decompile target winmain (0x14446c5c0); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uVar1 = FUN_144464d10();
  if (cRam0000000148ad184c == '\0') {
    cRam0000000148ad184c = '\x01';
```

**`guardedmain_engine_dispatch`** — target `guardedmain` at `0x144464d10`. GuardedMain selects the guarded startup path (0x1444639e0) or engine loop (0x1444636c0). _Origin: Ghidra 12.2 decompile target guardedmain (0x144464d10); regenerate with tools/rev/ghidra_targets.tsv._

```c
  if ((cRam0000000148842dd8 == '\0') && (cVar2 == '\0')) {
    uRam0000000148842e09 = 1;
    uVar4 = FUN_1444639e0(in_stack_00000028);
    uRam0000000148842e09 = 0;
  }
  else {
    uVar4 = FUN_1444636c0(in_stack_00000028);
  }
  return uVar4;
```

### 2. Engine loop lifecycle: LaunchEngineLoop, FEngineLoop::Init, Tick (`engine_loop_lifecycle`)

- **Category:** engine_lifecycle
- **Primary address:** `0x1444636c0` (RVA `0x44636c0`)
- **Confidence:** `confirmed` — All call targets, global references and string checkpoints are directly present in the disassembly of the shipping binary; function bounds include chained .pdata fragments for Tick.
- **Verified checks:** 93
- **Function bounds (.pdata):** `0x1444636c0`–`0x1444639da` (794 bytes, 1 fragment(s), source: .pdata)

LaunchEngineLoop 0x1444636c0 drives PreInitPre (0x1444679b0, with helper 0x1444628a0), PreInitPost 0x144465c70, FEngineLoop::Init 0x144463a20, a tick loop calling FEngineLoop::Tick 0x14446b0a0 while byte 0x148842e0a is zero, and shutdown through 0x144462f70. FEngineLoop::Init looks up /Script/Engine.Engine and GameEngine, creates GEngine with NewObject 0x14138b180 and stores it at 0x1489a1348, then calls GEngine virtual slots +0x2c0 (Init) and +0x2c8 (Start).

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| LaunchEngineLoop | engine loop driver | `0x1444636c0` | `0x1444639da` | 794 | 1 | .pdata |
| PreInitPre helper | pre-init | `0x1444679b0` | `0x14446a870` | 11,968 | 8 | .pdata (UNW_FLAG_CHAININFO merged) |
| PreInit helper | pre-init | `0x1444628a0` | `0x14446293b` | 155 | 1 | .pdata |
| PreInitPost helper | pre-init | `0x144465c70` | `0x1444679a5` | 7,477 | 5 | .pdata (UNW_FLAG_CHAININFO merged) |
| FEngineLoop::Init | engine init | `0x144463a20` | `0x144464263` | 2,115 | 1 | .pdata |
| FEngineLoop::Tick | engine tick | `0x14446b0a0` | `0x14446c3c4` | 4,900 | 13 | .pdata (UNW_FLAG_CHAININFO merged) |
| engine exit routine | engine shutdown | `0x144462f70` | `0x1444632e5` | 885 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.engine_loop_lifecycle.loop-sequence` | confirmed | resolved | LaunchEngineLoop 0x1444636c0 (0x1444636c0-0x1444639da) calls 0x1444679b0 at 0x1444637e2, 0x1444628a0 at 0x1444637f4 and 0x14446381a, 0x144465c70 at 0x144463808, and FEngineLoop::Init 0x144463a20 at 0x1444638f6. | `0x1444637e2`, `0x1444637f4`, `0x14446381a`, `0x144463808`, `0x1444638f6` |  |
| `p37.engine_loop_lifecycle.tick-loop` | confirmed | resolved | The engine loop repeatedly calls FEngineLoop::Tick 0x14446b0a0 at 0x144463987 and loops back from 0x144463993 to 0x144463980 while byte [0x148842e0a] == 0; the Tick composite extent is 0x14446b0a0-0x14446c3c4 over 13 chained .pdata fragments. | `0x144463980`, `0x144463987`, `0x14446398c`, `0x144463993`, `0x14446b0a0`, `0x14446c3c4` |  |
| `p37.engine_loop_lifecycle.loop-exit` | confirmed | resolved | After the tick loop, LaunchEngineLoop checks bytes 0x148842dd8 and 0x148842e0a and calls 0x1412b7560 at 0x1444639a5, engine exit routine 0x144462f70 at 0x1444639b1, and 0x1411b98b0 at 0x1444639ba. | `0x144463964`, `0x14446396d`, `0x144463995`, `0x1444639a5`, `0x1444639b1`, `0x1444639ba` |  |
| `p37.engine_loop_lifecycle.gengine-init-start` | confirmed | resolved | FEngineLoop::Init 0x144463a20 looks up class /Script/Engine.Engine (0x146981e50) / GameEngine (0x146eec1a0) via 0x141500b40, creates GEngine via NewObject 0x14138b180 at 0x144463c0f, stores it to 0x1489a1348 at 0x144463c19, and calls virtual slots [GEngine+0x2c0] at 0x144463df1 (after string 0x147554e68 'GEngine->Init') and [GEngine+0x2c8] at 0x144463fd2 (after string 0x147554f78 'GEngine->Start()'). | `0x144463b31`, `0x144463b3c`, `0x144463bb2`, `0x144463c0f`, `0x144463c19`, `0x144463df1`, `0x144463fd2` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x144463987` | call FEngineLoop::Tick 0x14446b0a0; loop back edge je 0x144463980 at 0x144463993 while byte [0x148842e0a] == 0 |
| insn | `0x144463980` | lea rcx, [rip+0x42a3ea9] -> 0x148707830 immediately before Tick call |
| insn | `0x1444639b1` | call exit routine 0x144462f70 after tick loop |
| insn | `0x144463bb2` | call class lookup 0x141500b40 for /Script/Engine.Engine -> GameEngine |
| insn | `0x144463c0f` | call NewObject 0x14138b180; result stored to GEngine global 0x1489a1348 at 0x144463c19 |
| insn | `0x144463df1` | call qword ptr [rax+0x2c0] (GEngine->Init) after lea 0x147554e68 |
| insn | `0x144463fd2` | call qword ptr [rax+0x2c8] (GEngine->Start) after lea 0x147554f78 |
| string | `0x1475536c0` | ANSI source path ending LaunchEngineLoop.cpp |
| string | `0x147554e68` | ANSI string 'GEngine->Init'; 0x147554f78 is 'GEngine->Start()' |
| pdata | `0x14446b0a0` | Tick composite 0x14446b0a0-0x14446c3c4 merges 13 .pdata fragments (first fragment alone ends 0x14446b0c6; next 12 fragments use UNW_FLAG_CHAININFO) |

#### Structured details

```json
{
  "exit_flag_byte": "0x148842dd8",
  "gengine_global": "0x1489a1348",
  "init_vtable_calls": {
    "+0x2c0": "GEngine->Init",
    "+0x2c8": "GEngine->Start()"
  },
  "string_checkpoints_ansi": {
    "Create GEngine": "0x147554e00",
    "FEngineLoop::Init": "0x147554de8",
    "GEngine->Init": "0x147554e68",
    "GEngine->ParseCommandline()": "0x147554e38",
    "GEngine->Start()": "0x147554f78",
    "LaunchEngineLoop.cpp": "0x1475536c0",
    "failure_message": "0x147554e10"
  },
  "string_checkpoints_wide": {
    "/Script/Engine.Engine": "0x146981e50",
    "GameEngine": "0x146eec1a0"
  },
  "tick_loop_flag_byte": "0x148842e0a",
  "tick_pre_call_lea_target": "0x148707830"
}
```

#### Ghidra pseudocode excerpts

**`engine_loop_preinit_init`** — target `engine_loop` at `0x1444636c0`. Loop body calls PreInitPre (0x1444679b0), PreInitPost (0x144465c70), and FEngineLoop::Init (0x144463a20). _Origin: Ghidra 12.2 decompile target engine_loop (0x1444636c0); regenerate with tools/rev/ghidra_targets.tsv._

```c
  iVar2 = FUN_1444679b0(0x148707830,param_1);
  if (iVar2 == 0) {
    iVar2 = FUN_144465c70(0x148707830,param_1);
    uVar3 = uRam0000000148838dc0;
    if (iVar2 == 0) {
      iVar2 = 0;
      if (cRam0000000148842e0a == '\0') {
        uVar5 = FUN_1411f0880(aplStack_98,&UNK_147553540,&UNK_147553518,&UNK_147553500);
        FUN_1412c1de0(aplStack_68,_UNK_1469263f0,uVar5,1,uVar3);
        FUN_1412d0400(aplStack_68);
        if (aplStack_98[0] != (longlong *)0x0) {
          (**(code **)(*aplStack_98[0] + 0x10))(aplStack_98[0],auStackX_10);
        }
        uVar3 = FUN_1411e5940(aplStack_98);
        FUN_1412c9800(aplStack_68,_UNK_146a0f4ec,uVar3);
        if (aplStack_98[0] != (longlong *)0x0) {
          (**(code **)(*aplStack_98[0] + 0x10))(aplStack_98[0],auStackX_10);
        }
        uVar3 = FUN_1411e5940(aplStack_98);
        FUN_1412c9800(aplStack_68,_UNK_146952f08,uVar3);
        if (aplStack_98[0] != (longlong *)0x0) {
          (**(code **)(*aplStack_98[0] + 0x10))(aplStack_98[0],auStackX_10);
        }
        iVar2 = FUN_144463a20(0x148707830);
        FUN_1412c87b0(aplStack_68);
```

**`engine_loop_tick_loop`** — target `engine_loop` at `0x1444636c0`. The main loop repeatedly calls FEngineLoop::Tick (0x14446b0a0) until exit flag is set. _Origin: Ghidra 12.2 decompile target engine_loop (0x1444636c0); regenerate with tools/rev/ghidra_targets.tsv._

```c
        if (cRam0000000148842dd8 != '\0') goto code_r0x0001444639b6;
        while (cRam0000000148842e0a == '\0') {
          FUN_14446b0a0(0x148707830);
        }
      }
```

**`engine_loop_exit_call`** — target `engine_loop` at `0x1444636c0`. After the tick loop ends, LaunchEngineLoop calls the exit routine (0x144462f70). _Origin: Ghidra 12.2 decompile target engine_loop (0x1444636c0); regenerate with tools/rev/ghidra_targets.tsv._

```c
  if (cRam0000000148842dd8 == '\0') {
    FUN_1412b7560(&UNK_147553480);
    FUN_144462f70(0x148707830);
  }
```

**`engine_init_gengine_creation`** — target `engine_init` at `0x144463a20`. FEngineLoop::Init finds the Engine class, constructs GEngine via 0x14138b180, and stores it in 0x1489a1348. _Origin: Ghidra 12.2 decompile target engine_init (0x144463a20); regenerate with tools/rev/ghidra_targets.tsv._

```c
  lVar8 = FUN_141500b40(uVar6,0,&plStack_178,&uStack_128,uVar14 & 0xffffffff00000000,0);
  if (lVar8 == 0) {
    plVar9 = (longlong *)&UNK_146922a20;
    if ((int)uStack_138 != 0) {
      plVar9 = plStack_140;
    }
    FUN_14125b430(&UNK_1475536c0,0x12a9,&UNK_147554e10,plVar9);
  }
  puStackX_8 = (undefined8 *)0x0;
  uVar6 = func_0x000141456240();
  plRam00000001489a1348 =
       (longlong *)FUN_14138b180(uVar6,lVar8,0,0,0,uVar15 & 0xffffffffffffff00,0,0);
  if (plStack_140 != (longlong *)0x0) {
```

**`engine_init_parse_commandline`** — target `engine_init` at `0x144463a20`. GEngine virtual call at +0x2c0 follows the 'GEngine->Init' string checkpoint. _Origin: Ghidra 12.2 decompile target engine_init (0x144463a20); regenerate with tools/rev/ghidra_targets.tsv._

```c
  func_0x00014115eda0(auStack_158,&UNK_147554e68);
  (**(code **)(*plRam00000001489a1348 + 0x2c0))(plRam00000001489a1348,param_1);
  func_0x000141142e20(auStack_158);
```

**`engine_init_start`** — target `engine_init` at `0x144463a20`. GEngine virtual call at +0x2c8 follows the 'GEngine->Start()' string checkpoint. _Origin: Ghidra 12.2 decompile target engine_init (0x144463a20); regenerate with tools/rev/ghidra_targets.tsv._

```c
      func_0x00014115eda0(auStack_158,&UNK_147554f78);
      (**(code **)(*plRam00000001489a1348 + 0x2c8))();
      func_0x000141142e20(auStack_158);
```

### 3. UObject::ProcessEvent (`uobject_process_event`)

- **Category:** reflection
- **Primary address:** `0x1414cf160` (RVA `0x14cf160`)
- **Confidence:** `confirmed` — Function bounds, vtable slot, call-site count, flag masks and all call targets are directly read from the shipping binary; no runtime execution is claimed.
- **Verified checks:** 66
- **Function bounds (.pdata):** `0x1414cf160`–`0x1414cf580` (1,056 bytes, 1 fragment(s), source: .pdata)

ProcessEvent 0x1414cf160-0x1414cf580 is UObject vtable slot 74 (vtable 0x146978150 + 0x250 = 0x1469783a0). It reads the object index/class, checks GUObjectArray (0x14891bb00/0x14891bb08), tests UFunction flags 0x400 at [UFunction+0xb0] (with a separate test of 0x400000 later), calls vtable slots +0x258/+0x260, resolves default objects via vtable +0x390, constructs an FFrame with 0x1414c3280, and calls UFunction::Invoke 0x1413ee620 at 0x1414cf496.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| UObject::ProcessEvent | reflection dispatch | `0x1414cf160` | `0x1414cf580` | 1,056 | 1 | .pdata |
| UFunction::Invoke | script/native invoke | `0x1413ee620` | `0x1413ee6ca` | 170 | 1 | .pdata |
| FFrame constructor | FFrame setup | `0x1414c3280` | `0x1414c3375` | 245 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.uobject_process_event.location-vtable` | confirmed | resolved | ProcessEvent is at 0x1414cf160-0x1414cf580 and is UObject vtable 0x146978150 slot 74 (+0x250, slot address 0x1469783a0); .rdata contains 3706 aligned qword references to 0x1414cf160. | `0x1414cf160`, `0x1414cf580`, `0x146978150`, `0x1469783a0` |  |
| `p37.uobject_process_event.object-flag-and-default` | confirmed | resolved | ProcessEvent reads the object index at [rcx+0xc], compares against [0x14891bb08] with GUObjectArray pointer at 0x14891bb00, tests UFunction flags with 'test dword [rdi+0xb0], 0x400' at 0x1414cf1d9, calls [rax+0x258]/[rcx+0x260] at 0x1414cf1f1/0x1414cf218, tests 0x8000 at 0x1414cf245, and calls vtable +0x390 at 0x1414cf261. | `0x1414cf190`, `0x1414cf195`, `0x1414cf1b3`, `0x1414cf1ce`, `0x1414cf1d9`, `0x1414cf1f1`, `0x1414cf20e`, `0x1414cf245`, `0x1414cf261` |  |
| `p37.uobject_process_event.fframe-invoke` | confirmed | resolved | ProcessEvent constructs an FFrame via 0x1414c3280 at 0x1414cf397, tests a second UFunction flag mask 0x400000 at 0x1414cf39c (distinct from the 0x400 test at 0x1414cf1d9), and calls UFunction::Invoke 0x1413ee620 at 0x1414cf496. | `0x1414cf397`, `0x1414cf39c`, `0x1414cf496`, `0x1413ee620` | The 0x400 and 0x400000 masks are two separate tests at different addresses; do not conflate them. |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1414cf1d9` | test dword ptr [rdi+0xb0], 0x400 (UFunction flag test) |
| insn | `0x1414cf1f1` | call qword ptr [rax+0x258]; call r10 at 0x1414cf218 after mov r10,[rcx+0x260] |
| insn | `0x1414cf261` | call qword ptr [rax+0x390] (default object resolution) after test [rdi+0xb0], 0x8000 |
| insn | `0x1414cf397` | call FFrame ctor 0x1414c3280 (TLS chain / __tls_index 0x148b732f0 at 0x1414cf276) |
| insn | `0x1414cf39c` | test dword ptr [rdi+0xb0], 0x400000 (distinct second flag mask from 0x400) |
| insn | `0x1414cf496` | call UFunction::Invoke 0x1413ee620 |
| vtable | `0x1469783a0` | UObject vtable 0x146978150 slot 74 (+0x250) == 0x1414cf160; first of 3706 aligned qword references in .rdata |
| table | `0x146978150` | vtable slot 0 is deleting destructor 0x1413912e0; .rdata qword refs to ProcessEvent: 3706, range 0x1469783a0-0x147e43ff0 |
| global | `0x14891bb00` | GUObjectArray-related globals tested/loaded: 0x14891bb08 (cmp at 0x1414cf195) and 0x14891bb00 (load at 0x1414cf1b3) |

#### Structured details

```json
{
  "fframe_ctor_call_site": "0x1414cf397",
  "flag_tests": {
    "object_flags_0x8000": "0x1414cf245",
    "ufunction_native_flag_0x400": "0x1414cf1d9",
    "ufunction_second_flag_0x400000": "0x1414cf39c"
  },
  "invoke_call_site": "0x1414cf496",
  "rdata_first_ref": "0x1469783a0",
  "rdata_last_ref": "0x147e43ff0",
  "rdata_process_event_qword_refs": 3706,
  "vtable": "0x146978150",
  "vtable_slot": 74,
  "vtable_slot_address": "0x1469783a0",
  "vtable_slot_offset": "0x250"
}
```

#### Ghidra pseudocode excerpts

**`process_event_object_flag_lookup`** — target `process_event` at `0x1414cf160`. ProcessEvent reads the UObject index at +0xc and checks GUObjectArray flags (0x10200000) and UFunction native flag (0x400). _Origin: Ghidra 12.2 decompile target process_event (0x1414cf160); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uVar4 = *(uint *)((longlong)param_1 + 0xc);
  lVar15 = 0;
  if ((int)uVar4 < iRam000000014891bb08) {
    plVar14 = (longlong *)
              (*(longlong *)(lRam000000014891bb00 + (ulonglong)(uVar4 >> 0x10) * 8) +
              (ulonglong)(uVar4 & 0xffff) * 0x18);
  }
  else {
    plVar14 = (longlong *)0x0;
  }
  if ((*plVar14 >> 0x20 & 0x10200000U) == 0) {
    if ((*(uint *)(param_2 + 0xb0) & 0x400) == 0) {
      uVar4 = *(uint *)(param_2 + 0x68);
    }
    else {
      uVar4 = (**(code **)(*param_1 + 600))(param_1,param_2,0);
      if ((uVar4 & 1) != 0) {
        uStack_118 = 0;
        (**(code **)(*param_1 + 0x260))(param_1,param_2,param_3,0);
      }
      uVar4 = uVar4 & 2;
    }
    puVar13 = auStack_138;
```

**`process_event_default_object`** — target `process_event` at `0x1414cf160`. For flagged functions ProcessEvent obtains the default object through UClass vtable +0x390. _Origin: Ghidra 12.2 decompile target process_event (0x1414cf160); regenerate with tools/rev/ghidra_targets.tsv._

```c
        uVar9 = (**(code **)(**(longlong **)(param_2 + 0x20) + 0x390))
                          (*(longlong **)(param_2 + 0x20),param_1,param_2);
      }
      uStack_100 = *(longlong *)(*(longlong *)(unaff_GS_OFFSET + 0x58) + (ulonglong)__tls_index * 8)
```

**`process_event_fframe_and_invoke`** — target `process_event` at `0x1414cf160`. ProcessEvent constructs an FFrame via 0x1414c3280 and calls UFunction::Invoke at 0x1413ee620. _Origin: Ghidra 12.2 decompile target process_event (0x1414cf160); regenerate with tools/rev/ghidra_targets.tsv._

```c
      FUN_1414c3280(apuStack_f8,param_1,param_2,uVar10);
      if ((*(uint *)(param_2 + 0xb0) & 0x400000) != 0) {
        plVar14 = alStack_78;
```

**`process_event_invoke_call`** — target `process_event` at `0x1414cf160`. The script/reflection path calls the UFunction::Invoke function at 0x1413ee620. _Origin: Ghidra 12.2 decompile target process_event (0x1414cf160); regenerate with tools/rev/ghidra_targets.tsv._

```c
      }
      *(undefined **)(puVar13 + -8) = &UNK_1414cf49b;
      FUN_1413ee620(param_2,param_1,apuStack_f8,lVar15);
      if (uVar9 == 0) {
        for (plVar14 = *(longlong **)(param_2 + 0x80); plVar14 != (longlong *)0x0;
```

### 4. UFunction::Invoke (`ufunction_invoke`)

- **Category:** reflection
- **Primary address:** `0x1413ee620` (RVA `0x13ee620`)
- **Confidence:** `confirmed` — Short leaf function fully decoded from .pdata bytes; every instruction reference is asserted.
- **Verified checks:** 19
- **Function bounds (.pdata):** `0x1413ee620`–`0x1413ee6ca` (170 bytes, 1 fragment(s), source: .pdata)

UFunction::Invoke 0x1413ee620-0x1413ee6ca loads [UFunction+0x20] at 0x1413ee63a, calls helper 0x1414331e0 at 0x1413ee64c and conditionally 0x1414f3530 at 0x1413ee680, saves the previous FFrame+0x90 value at 0x1413ee688, stores the UFunction pointer into FFrame+0x90 at 0x1413ee692, loads the function pointer from [rbp+0xd8] at 0x1413ee69c, calls it at 0x1413ee6a6, and restores FFrame+0x90 at 0x1413ee6b2.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| UFunction::Invoke | reflection invoke | `0x1413ee620` | `0x1413ee6ca` | 170 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.ufunction_invoke.invoke-flow` | confirmed | resolved | UFunction::Invoke 0x1413ee620-0x1413ee6ca saves FFrame+0x90, stores the UFunction at FFrame+0x90 at 0x1413ee692, calls [rbp+0xd8] at 0x1413ee6a6, and restores FFrame+0x90 at 0x1413ee6b2. | `0x1413ee688`, `0x1413ee692`, `0x1413ee69c`, `0x1413ee6a6`, `0x1413ee6b2` |  |
| `p37.ufunction_invoke.invoke-helpers` | confirmed | resolved | UFunction::Invoke reads [rcx+0x20] at 0x1413ee63a, calls 0x1414331e0 at 0x1413ee64c, and conditionally calls 0x1414f3530 at 0x1413ee680. | `0x1413ee63a`, `0x1413ee64c`, `0x1413ee680` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1413ee692` | store UFunction into FFrame+0x90; previous value saved at 0x1413ee688 and restored at 0x1413ee6b2 |
| insn | `0x1413ee69c` | mov rax, [rbp+0xd8]; call rax at 0x1413ee6a6 |

#### Structured details

```json
{
  "call_pointer_offset": "0xd8 (from rbp, presumably UFunction)",
  "fframe_field_0x90": "temporary UFunction pointer save/restore",
  "helper_calls": [
    "0x1414331e0",
    "0x1414f3530"
  ],
  "ufunction_field_0x20": "[rcx+0x20]"
}
```

#### Ghidra pseudocode excerpts

**`ufunction_invoke_body`** — target `ufunction_invoke` at `0x1413ee620`. UFunction::Invoke stores the UFunction at FFrame+0x90, calls [UFunction+0xd8], then restores the old value. _Origin: Ghidra 12.2 decompile target ufunction_invoke (0x1413ee620); regenerate with tools/rev/ghidra_targets.tsv._

```c
void FUN_1413ee620(longlong param_1,undefined8 param_2,longlong param_3,undefined8 param_4)

{
  longlong lVar1;
  undefined8 uVar2;
  bool bVar3;
  longlong lVar4;
  
  lVar1 = *(longlong *)(param_1 + 0x20);
  lVar4 = FUN_1414331e0(0);
  if (lVar4 != 0) {
    if ((*(int *)(lVar1 + 0x38) < *(int *)(lVar4 + 0x38)) ||
       (*(longlong *)(*(longlong *)(lVar1 + 0x30) + (longlong)*(int *)(lVar4 + 0x38) * 8) !=
        lVar4 + 0x30)) {
      bVar3 = false;
    }
    else {
      bVar3 = true;
    }
    if (bVar3) {
      param_2 = FUN_1414f3530(param_2,lVar1);
    }
  }
  uVar2 = *(undefined8 *)(param_3 + 0x90);
  *(longlong *)(param_3 + 0x90) = param_1;
  (**(code **)(param_1 + 0xd8))(param_2,param_3,param_4);
  *(undefined8 *)(param_3 + 0x90) = uVar2;
  return;
}
```

### 5. GNatives script VM dispatch and registration stubs (`gnatives_script_vm`)

- **Category:** script_vm
- **Primary address:** `0x1414c0670` (RVA `0x14c0670`)
- **Confidence:** `probable` — The VM dispatch loop, on-disk GNatives table contents, default handler and 91 registration stub bodies are directly observed and confirmed in the binary. The effective post-static-initialization handler table is marked probable because the runtime execution of the static-initializer stubs has not been traced; each stub writes its handler to its slot and only skips the mismatch-opcode write when the prior slot value equals the default.
- **Verified checks:** 1,194
- **Function bounds (.pdata):** `0x1414c0670`–`0x1414c0712` (162 bytes, 1 fragment(s), source: .pdata)

The script VM loop 0x1414c0670-0x1414c0712 reads a bytecode byte via FFrame+0x20, dispatches opcodes 0..254 through GNatives at 0x148650550 with a special inline path for opcode 0x71, and calls the selected handler via 'mov r9,[rdi+r9*8]; call r9'. On disk all 255 slots contain the default handler 0x1414bfa10; slot 255 is not a pointer. Each of the 91 seven-instruction registration stubs in .text (0x140fa48e0-0x140fa6be0, non-uniform spacing, 84 unique handlers) compares its GNatives slot against default 0x1414bfa10, writes its handler to the slot unconditionally, and writes the opcode to 0x14891b8a8 only if the prior slot value was not default (the 'je +0xa' skips that error write). A .rdata pointer cluster contains 91 stub pointers in 96 positions (5 intervening non-stub pointers).

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| GNatives VM dispatch loop | script VM | `0x1414c0670` | `0x1414c0712` | 162 | 1 | .pdata |
| default GNatives handler | script VM default | `0x1414bfa10` | `0x1414bfb41` | 305 | 1 | .pdata |
| ret 0 placeholder handler | script VM handler stub | `0x141148e30` | `0x141148e33` | 3 | 0 | linear decode (no .pdata entry) |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.gnatives_script_vm.vm-dispatch` | confirmed | resolved | The VM dispatch loop 0x1414c0670-0x1414c0712 loads GNatives 0x148650550 at 0x1414c067d, reads the opcode via [rdx+0x20] at 0x1414c0693, branches on opcode 0x71 at 0x1414c069f, and dispatches via 'mov r9,[rdi+r9*8]; call r9' at 0x1414c06fe/0x1414c0702. | `0x1414c067d`, `0x1414c0693`, `0x1414c069f`, `0x1414c06fe`, `0x1414c0702` |  |
| `p37.gnatives_script_vm.ondisk-default-table` | confirmed | resolved | On disk, GNatives 0x148650550 slots 0..254 (255 slots) all contain 0x1414bfa10, and slot 255 contains the non-pointer value 0x800000000f4240; default handler 0x1414bfa10-0x1414bfb41 calls ten helpers. | `0x148650550`, `0x1414bfa10`, `0x1414bfb41` |  |
| `p37.gnatives_script_vm.registration-stubs` | confirmed | resolved | 91 exact 41-byte registration stubs at 0x140fa48e0-0x140fa6be0 encode opcode, GNatives slot and handler (84 unique handlers, opcodes [0,1,2,6,7,9,11,12,15,17-20,22,23,25-47,49,51-57,59,61,63,65-70,72,74-85,90-101,103-109,112-115]); each compares the slot against default 0x1414bfa10, unconditionally writes its handler to the slot, and writes the opcode to 0x14891b8a8 only when the prior slot value was not default ('je +0xa' at stub+0x1c skips that error write). | `0x140fa48e0`, `0x140fa6be0`, `0x14891b8a8` | Stubs are not uniformly spaced; they were found by exact byte-pattern scan. 91 of 96 contiguous .rdata pointer positions point to stubs. |
| `p37.gnatives_script_vm.effective-handler-map` | probable | open | Installing the stub-encoded handlers as the effective runtime GNatives entries is inferred from static registration stubs; on disk every slot equals default 0x1414bfa10 and each stub would write its handler when run (skipping only the 0x14891b8a8 error write when the prior slot was default), but startup execution of the 91 stubs is not runtime-observed. | `0x140fa48e0`, `0x140fa48fc`, `0x148650550`, `0x14891b8a8` | Static-initializer execution order / runtime slot values were not observed; effective handler mapping depends on the stubs being invoked during startup. Next probe: Trace the startup static initializer / breakpoint at 0x140fa48e0 and dump GNatives 0x148650550 after initialization (or identify the CRT initializer table entry referencing the 0x1468f4e90 stub pointer cluster). |
| `p37.gnatives_script_vm.rdata-stub-cluster` | confirmed | resolved | The .rdata stub pointer cluster 0x1468f4e90-0x1468f5480 holds 91 stub pointers and 5 intervening non-stub pointers (0x140fa5180, 0x140fa5460, 0x140fa61a0, 0x140fa5860, 0x140fa61e0) separated by 89 0x10 steps and one 0x60 gap (0x1468f53d0 -> 0x1468f5430). | `0x1468f4e90`, `0x1468f5480`, `0x1468f53d0`, `0x1468f5430`, `0x1468f53e0` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1414c067d` | lea rdi, [rip+...] -> GNatives table 0x148650550 |
| insn | `0x1414c069f` | cmp r9b, 0x71; special inline opcode 0x71 path; normal path jumps to 0x1414c06ef |
| insn | `0x1414c06fe` | mov r9, [rdi+r9*8]; call r9 at 0x1414c0702; loop back jmp 0x1414c0690 at 0x1414c0705 |
| table | `0x148650550` | GNatives table 0x148650550: 255 slots (opcodes 0..254) all contain default handler 0x1414bfa10 on disk; adjacent slot 255 contains non-pointer 0x800000000f4240 |
| table | `0x14891b8a8` | GNatives mismatch/registration opcode dword 0x14891b8a8 written by registration stubs when slot != default |
| insn | `0x1414bfa53` | default handler 0x1414bfa10-0x1414bfb41 calls 10 helpers: 0x1411f2530, 0x1411756b0, 0x1411fdc50, 0x1411f0880, 0x1411e5ad0, 0x14115a730, 0x1411c4430, 0x141151540, 0x1411ffd00, 0x1412d20c0 |
| pattern | `0x140fa48e0` | 91 exact 41-byte registration stubs 0x140fa48e0-0x140fa6be0 (91 opcodes -> 84 unique handlers); template lea default; cmp slot; lea handler; mov slot (unconditional); je +0xa (skip error write when prior slot == default); mov [0x14891b8a8], opcode; ret |
| table | `0x148650550` | 91 opcodes covered: 0,1,2,6,7,9,11,12,15,17,18,19,20,22,23,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,49,51,52,53,54,55,56,57,59,61,63,65,66,67,68,69,70,72,74,75,76,77,78,79,80,81,82,83,84,85,90,91,92,93,94,95,96,97,98,99,100,101,103,104,105,106,107,108,109,112,113,114,115 |
| bytes | `0x141148e30` | handler for opcodes 11, 74, 106, 115 is 0x141148e30: bytes c2 00 00 (ret 0), no .pdata entry |
| table | `0x1468f4e90` | .rdata stub pointer cluster 0x1468f4e90-0x1468f5480: 91 stub pointers plus 5 intervening 16-byte non-stub pointers at 0x1468f53e0-0x1468f5420 (values 0x140fa5180, 0x140fa5460, 0x140fa61a0, 0x140fa5860, 0x140fa61e0); one 0x60 gap between 0x1468f53d0 and 0x1468f5430, 89 transitions at 0x10 |

#### Structured details

```json
{
  "default_handler": "0x1414bfa10",
  "default_handler_slot_count": 255,
  "gnatives_table": "0x148650550",
  "opcode_71_special_cmp_addr": "0x1414c069f",
  "opcode_to_handler": {
    "0": "0x1414d9e70",
    "1": "0x1414d8cc0",
    "100": "0x1414d9b30",
    "101": "0x1414d76e0",
    "103": "0x1414db380",
    "104": "0x1414d7fe0",
    "105": "0x1414db860",
    "106": "0x141148e30",
    "107": "0x1414d78e0",
    "108": "0x1414d8320",
    "109": "0x1414d8a70",
    "11": "0x141148e30",
    "112": "0x1414d7dd0",
    "113": "0x1414d7dc0",
    "114": "0x1414d7d80",
    "115": "0x141148e30",
    "12": "0x1414da440",
    "15": "0x1414d9240",
    "17": "0x1414d7f00",
    "18": "0x1414d8040",
    "19": "0x1414da310",
    "2": "0x1414d86a0",
    "20": "0x1414d9640",
    "22": "0x1414d89a0",
    "23": "0x1414da880",
    "25": "0x1414d8680",
    "26": "0x1414d8690",
    "27": "0x1414dc2f0",
    "28": "0x1414d8ba0",
    "29": "0x1414d8ec0",
    "30": "0x1414d8bc0",
    "31": "0x1414db4d0",
    "32": "0x1414d8ea0",
    "33": "0x1414da3f0",
    "34": "0x1414da840",
    "35": "0x1414da840",
    "36": "0x1414d7fc0",
    "37": "0x1414d8f10",
    "38": "0x1414d8f00",
    "39": "0x1414dc200",
    "40": "0x1414d8a60",
    "41": "0x1414dbd50",
    "42": "0x1414da430",
    "43": "0x1414dc110",
    "44": "0x1414d8ee0",
    "45": "0x1414da450",
    "46": "0x1414d8870",
    "47": "0x1414db560",
    "49": "0x1414da940",
    "51": "0x1414da6f0",
    "52": "0x1414dc210",
    "53": "0x1414d8ea0",
    "54": "0x1414d8ea0",
    "55": "0x1414d87f0",
    "56": "0x1414d8020",
    "57": "0x1414db0b0",
    "59": "0x1414daeb0",
    "6": "0x1414d91b0",
    "61": "0x1414dac10",
    "63": "0x1414da020",
    "65": "0x1414dc2b0",
    "66": "0x1414db680",
    "67": "0x1414d9880",
    "68": "0x1414d97b0",
    "69": "0x1414d9f80",
    "7": "0x1414d91d0",
    "70": "0x1414d9dd0",
    "72": "0x1414d9e20",
    "74": "0x141148e30",
    "75": "0x1414d8c40",
    "76": "0x1414da710",
    "77": "0x1414da5d0",
    "78": "0x1414d8630",
    "79": "0x1414da670",
    "80": "0x1414d7f50",
    "81": "0x1414d8f30",
    "82": "0x1414d8f20",
    "83": "0x1414d89b0",
    "84": "0x1414d8fd0",
    "85": "0x1414d90d0",
    "9": "0x1414d7cb0",
    "90": "0x1414dc360",
    "91": "0x1414d8ec0",
    "92": "0x1414d7600",
    "93": "0x1414d85c0",
    "94": "0x1414dc090",
    "95": "0x1414d9980",
    "96": "0x1414d9bc0",
    "97": "0x1414d7e20",
    "98": "0x1414da780",
    "99": "0x1414d8010"
  },
  "opcodes": [
    0,
    1,
    2,
    6,
    7,
    9,
    11,
    12,
    15,
    17,
    18,
    19,
    20,
    22,
    23,
    25,
    26,
    27,
    28,
    29,
    30,
    31,
    32,
    33,
    34,
    35,
    36,
    37,
    38,
    39,
    40,
    41,
    42,
    43,
    44,
    45,
    46,
    47,
    49,
    51,
    52,
    53,
    54,
    55,
    56,
    57,
    59,
    61,
    63,
    65,
    66,
    67,
    68,
    69,
    70,
    72,
    74,
    75,
    76,
    77,
    78,
    79,
    80,
    81,
    82,
    83,
    84,
    85,
    90,
    91,
    92,
    93,
    94,
    95,
    96,
    97,
    98,
    99,
    100,
    101,
    103,
    104,
    105,
    106,
    107,
    108,
    109,
    112,
    113,
    114,
    115
  ],
  "rdata_stub_pointer_cluster": {
    "first": "0x1468f4e90",
    "gap_0x60_between": [
      "0x1468f53d0",
      "0x1468f5430"
    ],
    "intervening_non_stub_pointers": [
      {
        "address": "0x1468f53e0",
        "value": "0x140fa5180"
      },
      {
        "address": "0x1468f53f0",
        "value": "0x140fa5460"
      },
      {
        "address": "0x1468f5400",
        "value": "0x140fa61a0"
      },
      {
        "address": "0x1468f5410",
        "value": "0x140fa5860"
      },
      {
        "address": "0x1468f5420",
        "value": "0x140fa61e0"
      }
    ],
    "last": "0x1468f5480",
    "stub_pointer_count": 91
  },
  "registration_stub_count": 91,
  "registration_stub_first": "0x140fa48e0",
  "registration_stub_last": "0x140fa6be0",
  "slot_255_non_pointer": "0x800000000f4240",
  "stub_spacing_histogram": {
    "0x30": 5,
    "0x60": 76,
    "0x90": 5,
    "0xa0": 3,
    "0xe0": 1
  },
  "stubs": [
    {
      "handler": "0x1414d7600",
      "opcode": 92,
      "slot": "0x148650830",
      "stub": "0x140fa48e0"
    },
    {
      "handler": "0x1414d76e0",
      "opcode": 101,
      "slot": "0x148650878",
      "stub": "0x140fa4940"
    },
    {
      "handler": "0x1414d78e0",
      "opcode": 107,
      "slot": "0x1486508a8",
      "stub": "0x140fa49a0"
    },
    {
      "handler": "0x1414d7cb0",
      "opcode": 9,
      "slot": "0x148650598",
      "stub": "0x140fa4a00"
    },
    {
      "handler": "0x141148e30",
      "opcode": 115,
      "slot": "0x1486508e8",
      "stub": "0x140fa4a60"
    },
    {
      "handler": "0x1414d7d80",
      "opcode": 114,
      "slot": "0x1486508e0",
      "stub": "0x140fa4a90"
    },
    {
      "handler": "0x1414d7dc0",
      "opcode": 113,
      "slot": "0x1486508d8",
      "stub": "0x140fa4b20"
    },
    {
      "handler": "0x1414d7dd0",
      "opcode": 112,
      "slot": "0x1486508d0",
      "stub": "0x140fa4b80"
    },
    {
      "handler": "0x1414d7e20",
      "opcode": 97,
      "slot": "0x148650858",
      "stub": "0x140fa4be0"
    },
    {
      "handler": "0x1414d7f00",
      "opcode": 17,
      "slot": "0x1486505d8",
      "stub": "0x140fa4c40"
    },
    {
      "handler": "0x1414d7f50",
      "opcode": 80,
      "slot": "0x1486507d0",
      "stub": "0x140fa4ca0"
    },
    {
      "handler": "0x1414d7fc0",
      "opcode": 36,
      "slot": "0x148650670",
      "stub": "0x140fa4d00"
    },
    {
      "handler": "0x1414d7fe0",
      "opcode": 104,
      "slot": "0x148650890",
      "stub": "0x140fa4d60"
    },
    {
      "handler": "0x1414d8010",
      "opcode": 99,
      "slot": "0x148650868",
      "stub": "0x140fa4dc0"
    },
    {
      "handler": "0x1414d8020",
      "opcode": 56,
      "slot": "0x148650710",
      "stub": "0x140fa4e20"
    },
    {
      "handler": "0x1414d8040",
      "opcode": 18,
      "slot": "0x1486505e0",
      "stub": "0x140fa4e80"
    },
    {
      "handler": "0x1414d8320",
      "opcode": 108,
      "slot": "0x1486508b0",
      "stub": "0x140fa4ee0"
    },
    {
      "handler": "0x1414d85c0",
      "opcode": 93,
      "slot": "0x148650838",
      "stub": "0x140fa4f40"
    },
    {
      "handler": "0x1414d8630",
      "opcode": 78,
      "slot": "0x1486507c0",
      "stub": "0x140fa4fa0"
    },
    {
      "handler": "0x1414d8680",
      "opcode": 25,
      "slot": "0x148650618",
      "stub": "0x140fa5000"
    },
    {
      "handler": "0x1414d8690",
      "opcode": 26,
      "slot": "0x148650620",
      "stub": "0x140fa5060"
    },
    {
      "handler": "0x1414d86a0",
      "opcode": 2,
      "slot": "0x148650560",
      "stub": "0x140fa50c0"
    },
    {
      "handler": "0x1414d87f0",
      "opcode": 55,
      "slot": "0x148650708",
      "stub": "0x140fa5120"
    },
    {
      "handler": "0x1414d8870",
      "opcode": 46,
      "slot": "0x1486506c0",
      "stub": "0x140fa51c0"
    },
    {
      "handler": "0x1414d89a0",
      "opcode": 22,
      "slot": "0x148650600",
      "stub": "0x140fa5220"
    },
    {
      "handler": "0x1414d89b0",
      "opcode": 83,
      "slot": "0x1486507e8",
      "stub": "0x140fa5280"
    },
    {
      "handler": "0x1414d8a60",
      "opcode": 40,
      "slot": "0x148650690",
      "stub": "0x140fa52e0"
    },
    {
      "handler": "0x1414d8a70",
      "opcode": 109,
      "slot": "0x1486508b8",
      "stub": "0x140fa5340"
    },
    {
      "handler": "0x1414d8ba0",
      "opcode": 28,
      "slot": "0x148650630",
      "stub": "0x140fa53a0"
    },
    {
      "handler": "0x1414d8bc0",
      "opcode": 30,
      "slot": "0x148650640",
      "stub": "0x140fa5400"
    },
    {
      "handler": "0x1414d8c40",
      "opcode": 75,
      "slot": "0x1486507a8",
      "stub": "0x140fa54a0"
    },
    {
      "handler": "0x1414d8cc0",
      "opcode": 1,
      "slot": "0x148650558",
      "stub": "0x140fa5500"
    },
    {
      "handler": "0x141148e30",
      "opcode": 106,
      "slot": "0x1486508a0",
      "stub": "0x140fa5560"
    },
    {
      "handler": "0x1414d8ea0",
      "opcode": 53,
      "slot": "0x1486506f8",
      "stub": "0x140fa55c0"
    },
    {
      "handler": "0x1414d8ee0",
      "opcode": 44,
      "slot": "0x1486506b0",
      "stub": "0x140fa5620"
    },
    {
      "handler": "0x1414d8ec0",
      "opcode": 29,
      "slot": "0x148650638",
      "stub": "0x140fa5680"
    },
    {
      "handler": "0x1414d8f00",
      "opcode": 38,
      "slot": "0x148650680",
      "stub": "0x140fa56e0"
    },
    {
      "handler": "0x1414d8f10",
      "opcode": 37,
      "slot": "0x148650678",
      "stub": "0x140fa5740"
    },
    {
      "handler": "0x1414d8f20",
      "opcode": 82,
      "slot": "0x1486507e0",
      "stub": "0x140fa57a0"
    },
    {
      "handler": "0x1414d8f30",
      "opcode": 81,
      "slot": "0x1486507d8",
      "stub": "0x140fa5800"
    },
    {
      "handler": "0x1414d8fd0",
      "opcode": 84,
      "slot": "0x1486507f0",
      "stub": "0x140fa58a0"
    },
    {
      "handler": "0x1414d90d0",
      "opcode": 85,
      "slot": "0x1486507f8",
      "stub": "0x140fa5900"
    },
    {
      "handler": "0x1414d91b0",
      "opcode": 6,
      "slot": "0x148650580",
      "stub": "0x140fa5960"
    },
    {
      "handler": "0x1414d91d0",
      "opcode": 7,
      "slot": "0x148650588",
      "stub": "0x140fa5990"
    },
    {
      "handler": "0x1414d9640",
      "opcode": 20,
      "slot": "0x1486505f0",
      "stub": "0x140fa5a20"
    },
    {
      "handler": "0x1414d9240",
      "opcode": 15,
      "slot": "0x1486505c8",
      "stub": "0x140fa5a80"
    },
    {
      "handler": "0x1414d97b0",
      "opcode": 68,
      "slot": "0x148650770",
      "stub": "0x140fa5ab0"
    },
    {
      "handler": "0x1414d9880",
      "opcode": 67,
      "slot": "0x148650768",
      "stub": "0x140fa5b10"
    },
    {
      "handler": "0x1414d9980",
      "opcode": 95,
      "slot": "0x148650848",
      "stub": "0x140fa5b70"
    },
    {
      "handler": "0x1414d9b30",
      "opcode": 100,
      "slot": "0x148650870",
      "stub": "0x140fa5c00"
    },
    {
      "handler": "0x1414d9bc0",
      "opcode": 96,
      "slot": "0x148650850",
      "stub": "0x140fa5c60"
    },
    {
      "handler": "0x1414d9dd0",
      "opcode": 70,
      "slot": "0x148650780",
      "stub": "0x140fa5cc0"
    },
    {
      "handler": "0x1414d9e20",
      "opcode": 72,
      "slot": "0x148650790",
      "stub": "0x140fa5d20"
    },
    {
      "handler": "0x1414d9e70",
      "opcode": 0,
      "slot": "0x148650550",
      "stub": "0x140fa5d80"
    },
    {
      "handler": "0x1414d9f80",
      "opcode": 69,
      "slot": "0x148650778",
      "stub": "0x140fa5de0"
    },
    {
      "handler": "0x1414da020",
      "opcode": 63,
      "slot": "0x148650748",
      "stub": "0x140fa5e40"
    },
    {
      "handler": "0x1414da310",
      "opcode": 19,
      "slot": "0x1486505e8",
      "stub": "0x140fa5ea0"
    },
    {
      "handler": "0x1414da3f0",
      "opcode": 33,
      "slot": "0x148650658",
      "stub": "0x140fa5f00"
    },
    {
      "handler": "0x1414da430",
      "opcode": 42,
      "slot": "0x1486506a0",
      "stub": "0x140fa5f60"
    },
    {
      "handler": "0x141148e30",
      "opcode": 11,
      "slot": "0x1486505a8",
      "stub": "0x140fa5fc0"
    },
    {
      "handler": "0x1414da440",
      "opcode": 12,
      "slot": "0x1486505b0",
      "stub": "0x140fa5ff0"
    },
    {
      "handler": "0x141148e30",
      "opcode": 74,
      "slot": "0x1486507a0",
      "stub": "0x140fa6050"
    },
    {
      "handler": "0x1414da450",
      "opcode": 45,
      "slot": "0x1486506b8",
      "stub": "0x140fa60e0"
    },
    {
      "handler": "0x1414d8ea0",
      "opcode": 32,
      "slot": "0x148650650",
      "stub": "0x140fa6140"
    },
    {
      "handler": "0x1414da5d0",
      "opcode": 77,
      "slot": "0x1486507b8",
      "stub": "0x140fa6220"
    },
    {
      "handler": "0x1414da670",
      "opcode": 79,
      "slot": "0x1486507c8",
      "stub": "0x140fa6250"
    },
    {
      "handler": "0x1414da6f0",
      "opcode": 51,
      "slot": "0x1486506e8",
      "stub": "0x140fa62e0"
    },
    {
      "handler": "0x1414da710",
      "opcode": 76,
      "slot": "0x1486507b0",
      "stub": "0x140fa6340"
    },
    {
      "handler": "0x1414da780",
      "opcode": 98,
      "slot": "0x148650860",
      "stub": "0x140fa63a0"
    },
    {
      "handler": "0x1414da840",
      "opcode": 34,
      "slot": "0x148650660",
      "stub": "0x140fa6400"
    },
    {
      "handler": "0x1414da880",
      "opcode": 23,
      "slot": "0x148650608",
      "stub": "0x140fa6460"
    },
    {
      "handler": "0x1414da940",
      "opcode": 49,
      "slot": "0x1486506d8",
      "stub": "0x140fa64c0"
    },
    {
      "handler": "0x1414dac10",
      "opcode": 61,
      "slot": "0x148650738",
      "stub": "0x140fa6520"
    },
    {
      "handler": "0x1414daeb0",
      "opcode": 59,
      "slot": "0x148650728",
      "stub": "0x140fa6580"
    },
    {
      "handler": "0x1414db0b0",
      "opcode": 57,
      "slot": "0x148650718",
      "stub": "0x140fa65e0"
    },
    {
      "handler": "0x1414d8ec0",
      "opcode": 91,
      "slot": "0x148650828",
      "stub": "0x140fa6640"
    },
    {
      "handler": "0x1414db380",
      "opcode": 103,
      "slot": "0x148650888",
      "stub": "0x140fa66a0"
    },
    {
      "handler": "0x1414db4d0",
      "opcode": 31,
      "slot": "0x148650648",
      "stub": "0x140fa6700"
    },
    {
      "handler": "0x1414db560",
      "opcode": 47,
      "slot": "0x1486506c8",
      "stub": "0x140fa6760"
    },
    {
      "handler": "0x1414db680",
      "opcode": 66,
      "slot": "0x148650760",
      "stub": "0x140fa67c0"
    },
    {
      "handler": "0x1414db860",
      "opcode": 105,
      "slot": "0x148650898",
      "stub": "0x140fa6820"
    },
    {
      "handler": "0x1414dbd50",
      "opcode": 41,
      "slot": "0x148650698",
      "stub": "0x140fa6880"
    },
    {
      "handler": "0x1414dc090",
      "opcode": 94,
      "slot": "0x148650840",
      "stub": "0x140fa68e0"
    },
    {
      "handler": "0x1414dc110",
      "opcode": 43,
      "slot": "0x1486506a8",
      "stub": "0x140fa6940"
    },
    {
      "handler": "0x1414dc200",
      "opcode": 39,
      "slot": "0x148650688",
      "stub": "0x140fa69a0"
    },
    {
      "handler": "0x1414d8ea0",
      "opcode": 54,
      "slot": "0x148650700",
      "stub": "0x140fa6a00"
    },
    {
      "handler": "0x1414dc210",
      "opcode": 52,
      "slot": "0x1486506f0",
      "stub": "0x140fa6a60"
    },
    {
      "handler": "0x1414dc2b0",
      "opcode": 65,
      "slot": "0x148650758",
      "stub": "0x140fa6ac0"
    },
    {
      "handler": "0x1414da840",
      "opcode": 35,
      "slot": "0x148650668",
      "stub": "0x140fa6b20"
    },
    {
      "handler": "0x1414dc2f0",
      "opcode": 27,
      "slot": "0x148650628",
      "stub": "0x140fa6b80"
    },
    {
      "handler": "0x1414dc360",
      "opcode": 90,
      "slot": "0x148650820",
      "stub": "0x140fa6be0"
    }
  ],
  "table_slots_tested": 256,
  "unique_handler_count": 84
}
```

#### Ghidra pseudocode excerpts

**`gnatives_vm_dispatch`** — target `vm_func_a` at `0x1414c0670`. VM loop reads opcode byte from FFrame+0x20 and dispatches through GNatives table 0x148650550 (with a special opcode 0x71 path). _Origin: Ghidra 12.2 decompile target vm_func_a (0x1414c0670); regenerate with tools/rev/ghidra_targets.tsv._

```c
        lVar5 = *param_1;
        bVar2 = **(byte **)(lVar5 + 0x20);
        pbVar1 = *(byte **)(lVar5 + 0x20) + 1;
        if (bVar2 == 0x71) break;
        uVar8 = *(undefined8 *)param_1[3];
        *(byte **)(lVar5 + 0x20) = pbVar1;
        (**(code **)((ulonglong)bVar2 * 8 + 0x148650550))(*(undefined8 *)(lVar5 + 0x18),lVar5,uVar8)
        ;
      }
      *(byte **)(lVar5 + 0x20) = pbVar1;
      piVar6 = *(int **)(*param_1 + 0x20);
      iVar4 = *piVar6;
      *(int **)(*param_1 + 0x20) = piVar6 + 1;
      pcVar7 = *(char **)(*param_1 + 0x20);
      cVar3 = *pcVar7;
      *(char **)(*param_1 + 0x20) = pcVar7 + 1;
    } while (*(int *)param_1[1] != iVar4);
    if (cVar3 == '\0') break;
    if ((cVar3 != '\x01') && (cVar3 == '\x02')) {
```

### 6. FFrame constructor (`fframe_construction`)

- **Category:** reflection
- **Primary address:** `0x1414c3280` (RVA `0x14c3280`)
- **Confidence:** `confirmed` — Single .pdata function fully decoded; vtable, field offsets, TLS index and linked-list manipulation instructions are asserted directly.
- **Verified checks:** 42
- **Function bounds (.pdata):** `0x1414c3280`–`0x1414c3375` (245 bytes, 1 fragment(s), source: .pdata)

FFrame constructor 0x1414c3280-0x1414c3375 calls 0x1412c1900 at 0x1414c32a1, installs vtable 0x1469c2578 at 0x1414c32ab/0x1414c32b4, initializes UFunction/bytecode/outer/parameter fields (offsets 0x10..0xa1, including dword +0x74 = 8), and links the frame into a TLS chain at [TLS+0xbc0] using __tls_index 0x148b732f0, storing the previous head at +0x98 and copying/OR-ing flag byte +0xa1.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| FFrame constructor | reflection frame setup | `0x1414c3280` | `0x1414c3375` | 245 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.fframe_construction.fframe-vtable-fields` | confirmed | resolved | FFrame constructor 0x1414c3280-0x1414c3375 calls 0x1412c1900 at 0x1414c32a1, installs vtable 0x1469c2578 at 0x1414c32ab/0x1414c32b4, and initializes fields at offsets 0x10,0x18,0x20,0x28,0x30,0x38,0x40,0x68,0x70,0x74(=8),0x78,0x80,0x88,0x90,0x98,0xa0,0xa1. | `0x1414c32a1`, `0x1414c32ab`, `0x1414c32b4`, `0x1414c3318` |  |
| `p37.fframe_construction.fframe-tls-chain` | confirmed | resolved | FFrame constructor reads gs:[0x58] at 0x1414c32f3 and __tls_index 0x148b732f0 at 0x1414c3312, manipulates the chain head at [TLS+0xbc0] at 0x1414c3326/0x1414c332a, stores the previous head at +0x98 at 0x1414c3330, and copies/ORs flag byte +0xa1 at 0x1414c333c..0x1414c3355. | `0x1414c32f3`, `0x1414c3312`, `0x1414c3326`, `0x1414c332a`, `0x1414c3330`, `0x1414c333c`, `0x1414c3343`, `0x1414c334f`, `0x1414c3355` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1414c32ab` | lea vtable 0x1469c2578; store at 0x1414c32b4 |
| insn | `0x1414c3318` | TLS gs:[0x58] + __tls_index 0x148b732f0; frame chain head at [TLS block + 0xbc0] |
| insn | `0x1414c3330` | store previous chain head at FFrame+0x98; copy/OR flag byte +0xa1 at 0x1414c333c..0x1414c3355 |

#### Structured details

```json
{
  "fields": {
    "+0x10": "param_2/r8",
    "+0x18": "rdx",
    "+0x20": "[r8+0x60]",
    "+0x28": "r9",
    "+0x30": "0",
    "+0x38": "0",
    "+0x40": "0",
    "+0x68": "0",
    "+0x70": "0",
    "+0x74": "8",
    "+0x78": "stack arg",
    "+0x80": "0",
    "+0x88": "stack arg",
    "+0x90": "0",
    "+0x98": "previous TLS chain head",
    "+0x9c": "padding/reserved",
    "+0xa0": "word 0",
    "+0xa1": "flags byte copied/OR-ed"
  },
  "helper_call": "0x1412c1900",
  "tls_block_offset": "0xbc0",
  "tls_index_global": "0x148b732f0",
  "vtable": "0x1469c2578"
}
```

#### Ghidra pseudocode excerpts

**`fframe_ctor_vtable_fields`** — target `fframe_ctor` at `0x1414c3280`. FFrame constructor installs vtable 0x1469c2578 and initializes its UFunction/bytecode/outer fields. _Origin: Ghidra 12.2 decompile target fframe_ctor (0x1414c3280); regenerate with tools/rev/ghidra_targets.tsv._

```c
  *param_1 = &UNK_1469c2578;
  param_1[2] = param_3;
  param_1[3] = param_2;
  uVar1 = *(undefined8 *)(param_3 + 0x60);
  param_1[0xd] = 0;
  param_1[4] = uVar1;
  param_1[6] = 0;
  param_1[7] = 0;
  param_1[8] = 0;
  param_1[5] = param_4;
  *(undefined4 *)(param_1 + 0xe) = 0;
  *(undefined4 *)((longlong)param_1 + 0x74) = 8;
  param_1[0x11] = param_6;
  lVar2 = *(longlong *)(unaff_GS_OFFSET + 0x58);
  param_1[0x10] = 0;
  param_1[0x12] = 0;
  *(undefined2 *)(param_1 + 0x14) = 0;
```

### 7. FName constructors and FNamePool lookup (`fname_construction_pool`)

- **Category:** fname
- **Primary address:** `0x1413027a0` (RVA `0x13027a0`)
- **Confidence:** `confirmed` — All four functions are decoded from .pdata bytes (including the three-fragment wide constructor composite); call targets, globals, limits, hash helper and index masking are asserted directly.
- **Verified checks:** 64
- **Function bounds (.pdata):** `0x1413027a0`–`0x141302937` (407 bytes, 1 fragment(s), source: .pdata)

FName ANSI constructor 0x1413027a0-0x141302937 enforces length <= 0x400, lowercases input (case-insensitive 'NONE' compare at 0x1413028be), hashes via 0x1411bd530 at 0x1413028d0 and uses cookie 0x1467ca450; the wide constructor composite 0x141302940-0x141302b4a spans three chained .pdata fragments and lowercases UTF-16 before the same hash helper. FNamePool lookup 0x141312450-0x14131259d selects the ANSI/wide constructor, uses lock/release globals 0x1468f1a18/0x1468f1a10, probes using 0x141301b50, inserts via 0x141301620, and returns the name index masked to 29 bits. Wrapper 0x141304350-0x141304492 converts/validates a name and calls the pool lookup.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| FName ANSI constructor | FName construction | `0x1413027a0` | `0x141302937` | 407 | 1 | .pdata |
| FName wide constructor | FName construction | `0x141302940` | `0x141302b4a` | 522 | 3 | .pdata (UNW_FLAG_CHAININFO merged) |
| FNamePool lookup/insert | name pool | `0x141312450` | `0x14131259d` | 333 | 1 | .pdata |
| FName name-conversion wrapper | name conversion | `0x141304350` | `0x141304492` | 322 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.fname_construction_pool.ansi-ctor` | confirmed | resolved | FName ANSI constructor 0x1413027a0-0x141302937 rejects lengths above 0x400 at 0x1413027cd, compares case-insensitively against 'NONE' at 0x1413028b9/0x1413028be, calls hash helper 0x1411bd530 at 0x1413028d0, and reads cookie 0x1467ca450 at 0x14130291e. | `0x1413027cd`, `0x1413028b9`, `0x1413028be`, `0x1413028d0`, `0x14130291e`, `0x146964fc0` |  |
| `p37.fname_construction_pool.wide-ctor-composite` | confirmed | resolved | The FName wide constructor is the composite function 0x141302940-0x141302b4a spanning three .pdata fragments (0x1413029ec, 0x141302a93, 0x141302b4a; unwind flags 3,4,4), calls 0x14125b430 at 0x1413029a1 and hash helper 0x1411bd530 at 0x141302ada, and reads cookie 0x1467ca450 at 0x141302b30. | `0x141302940`, `0x141302b4a`, `0x1413029a1`, `0x141302ada`, `0x141302b30` |  |
| `p37.fname_construction_pool.pool-lookup` | confirmed | resolved | FNamePool lookup 0x141312450-0x14131259d calls ANSI ctor 0x1413027a0 at 0x14131248a and wide ctor 0x141302940 at 0x141312496, references lock/release globals 0x1468f1a18/0x1468f1a10 at 0x1413124bb/0x14131257f, compares via 0x141301b50 at 0x14131253d, inserts via 0x141301620 at 0x141312577, and returns index & 0x1fffffff at 0x141312562. | `0x14131248a`, `0x141312496`, `0x1413124bb`, `0x14131253d`, `0x141312562`, `0x141312577`, `0x14131257f` |  |
| `p37.fname_construction_pool.conversion-wrapper` | confirmed | resolved | Name-conversion wrapper 0x141304350-0x141304492 calls 0x1467d6619 at 0x141304371, 0x141302b50 at 0x141304395, 0x14130ace0 at 0x141304405, UnrealNames init 0x141304920 at 0x141304436 and FNamePool lookup 0x141312450 at 0x14130445a; it references wide error string 0x146964618 'ERROR_NAME_SIZE_EXCEEDED' at 0x1413043df. | `0x141304371`, `0x141304395`, `0x1413043df`, `0x141304405`, `0x141304436`, `0x14130445a`, `0x146964618` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1413027cd` | cmp r8d, 0x400; jbe at 0x1413027d4 enforces max name length 0x400 |
| insn | `0x1413028b9` | and eax, 0xdfdfdfdf; cmp eax, 0x454e4f4e detects case-insensitive 'NONE' at 0x1413028b2-0x1413028c3 |
| insn | `0x1413028d0` | call hash helper 0x1411bd530; cookie 0x1467ca450 at 0x14130291e |
| string | `0x146964fc0` | ANSI source path ending UnrealNames.cpp; 0x146964f50 references 'FName length is too long...' |
| pdata | `0x141302940` | wide ctor composite 0x141302940-0x141302b4a merges 3 chained .pdata fragments ending 0x1413029ec, 0x141302a93, 0x141302b4a (unwind flags 3,4,4) |
| insn | `0x141302ada` | call hash helper 0x1411bd530 (wide buffer, len*2); cookie 0x1467ca450 at 0x141302b30 |
| insn | `0x14131248a` | calls ANSI ctor 0x1413027a0; wide ctor 0x141302940 at 0x141312496 |
| insn | `0x1413124bb` | indirect lock global 0x1468f1a18; release global 0x1468f1a10 at 0x14131257f |
| insn | `0x141312562` | and eax, 0x1fffffff returns 29-bit FName index; compare helper 0x141301b50 at 0x14131253d, insert 0x141301620 at 0x141312577 |
| insn | `0x14130445a` | wrapper 0x141304350 calls pool lookup 0x141312450; calls UnrealNames init 0x141304920 at 0x141304436; references ERROR_NAME_SIZE_EXCEEDED 0x146964618 at 0x1413043df |

#### Structured details

```json
{
  "hash_helper": "0x1411bd530",
  "index_mask": "0x1fffffff",
  "max_name_length": "0x400",
  "none_check": "case-insensitive 'NONE' (0xdfdfdfdf / 0x454e4f4e)",
  "pool_compare_helper": "0x141301b50",
  "pool_insert_helper": "0x141301620",
  "pool_lock_global": "0x1468f1a18",
  "pool_release_global": "0x1468f1a10",
  "source_strings": {
    "ERROR_NAME_SIZE_EXCEEDED": "0x146964618",
    "UnrealNames.cpp": "0x146964fc0",
    "length_error": "0x146964f50"
  },
  "stack_cookie": "0x1467ca450",
  "wide_ctor_fragments": [
    {
      "end": "0x1413029ec",
      "start": "0x141302940",
      "unwind_flags": 3
    },
    {
      "end": "0x141302a93",
      "start": "0x1413029ec",
      "unwind_flags": 4
    },
    {
      "end": "0x141302b4a",
      "start": "0x141302a93",
      "unwind_flags": 4
    }
  ]
}
```

#### Ghidra pseudocode excerpts

**`fname_ascii_ctor_tail`** — target `fn_anon_unrealnames_a` at `0x1413027a0`. FName ANSI/c-string constructor lowercases ASCII letters and calls hash helper 0x1411bd530. _Origin: Ghidra 12.2 decompile target fn_anon_unrealnames_a (0x1413027a0); regenerate with tools/rev/ghidra_targets.tsv._

```c
  puVar4 = auStack_428;
  uVar7 = uVar6;
  do {
    cVar1 = *(char *)((longlong)puVar4 + (param_2 - (longlong)auStack_428));
    *(byte *)puVar4 = (-((int)cVar1 - 0x41U < 0x1a) & 0x20U) + cVar1;
    uVar7 = uVar7 - 1;
    puVar4 = (uint *)((longlong)puVar4 + 1);
  } while (uVar7 != 0);
code_r0x0001413028ad:
  if (param_3 == 4) {
    uVar5 = (uint)((auStack_428[0] & 0xdfdfdfdf) == 0x454e4f4e);
  }
  uVar3 = FUN_1411bd530(auStack_428,uVar6);
  param_1[1] = (uint)uVar3;
  uVar2 = (uint)((ulonglong)uVar3 >> 0x20);
  *param_1 = uVar2 & 0xff;
  param_1[2] = uVar5 << 0x1d | uVar2 & 0xe0000000;
  *(ushort *)(param_1 + 3) = ((ushort)((ulonglong)uVar3 >> 0x28) & 0x1f | (short)param_3 << 5) * 2;
  FUN_1467ca450(uStack_28 ^ (ulonglong)auStack_588);
  return;
}
```

**`fname_wide_ctor_tail`** — target `fn_anon_unrealnames_b` at `0x141302940`. FName wide-string constructor (composite 0x141302940-0x141302b4a across three chained .pdata fragments) lowercases UTF-16 letters, calls 0x1411bd530(buf,len*2), and packs the result. _Origin: Ghidra 12.2 decompile target fn_anon_unrealnames_b (0x141302940); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uVar6 = (ulonglong)(param_3 - (int)uVar5);
  psVar1 = asStack_828 + uVar5;
  do {
    uVar3 = *(ushort *)((longlong)psVar1 + (param_2 - (longlong)asStack_828));
    *psVar1 = (-(ushort)(uVar3 - 0x41 < 0x1a) & 0x20) + uVar3;
    uVar6 = uVar6 - 1;
    psVar1 = psVar1 + 1;
  } while (uVar6 != 0);
code_r0x000141302ad2:
  uVar2 = FUN_1411bd530(asStack_828,param_3 * 2);
  param_1[1] = (uint)uVar2;
  uVar4 = (uint)((ulonglong)uVar2 >> 0x20);
  *param_1 = uVar4 & 0xff;
```

**`fnamepool_lookup_insert`** — target `fnpool_lookup_insert` at `0x141312450`. FNamePool lookup chooses ASCII/wide constructor, locks the pool block, probes hash buckets, inserts or returns an index. _Origin: Ghidra 12.2 decompile target fnpool_lookup_insert (0x141312450); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uStack_20 = puVar4[2];
  uStack_1c = puVar4[3];
  param_1 = ((ulonglong)uStack_28 + 0x401) * 0x40 + param_1;
  AcquireSRWLockExclusive(param_1);
  uVar1 = *(uint *)(param_1 + 0xc);
  uVar6 = (ulonglong)(uStack_24 & uVar1);
  puVar4 = (uint *)(*(longlong *)(param_1 + 0x10) + uVar6 * 4);
  uVar2 = *(uint *)(*(longlong *)(param_1 + 0x10) + uVar6 * 4);
  while (uVar2 != 0) {
    if ((uVar2 & 0xe0000000) == uStack_20) {
      psVar5 = (short *)((ulonglong)((uVar2 & 0xffff) * 2) +
                        *(longlong *)
                         (*(longlong *)(param_1 + 0x18) + 0x10 +
                         (ulonglong)((uVar2 & 0x1fffffff) >> 0x10) * 8));
      if (*psVar5 == (short)uStack_1c) {
        uStack_38._4_4_ = (undefined4)((ulonglong)uStack_38 >> 0x20);
        uStack_30._4_4_ = (undefined4)((ulonglong)uStack_30 >> 0x20);
        uStack_58 = (undefined4)uStack_38;
        uStack_54 = uStack_38._4_4_;
        uStack_50 = (undefined4)uStack_30;
        uStack_4c = uStack_30._4_4_;
        cVar3 = FUN_141301b50(psVar5,&uStack_58);
        if (cVar3 != '\0') break;
      }
    }
    uVar6 = (ulonglong)((int)uVar6 + 1U & uVar1);
    puVar4 = (uint *)(*(longlong *)(param_1 + 0x10) + uVar6 * 4);
    uVar2 = *(uint *)(*(longlong *)(param_1 + 0x10) + uVar6 * 4);
  }
  if (*puVar4 == 0) {
    FUN_141301620(param_1,param_2,puVar4,&uStack_38);
  }
  else {
    *param_2 = *puVar4 & 0x1fffffff;
  }
  ReleaseSRWLockExclusive(param_1);
  return param_2;
}

```

### 8. UnrealNames hardcoded FName initialization (`unrealnames_hardcoded_init`)

- **Category:** fname
- **Primary address:** `0x141304920` (RVA `0x1304920`)
- **Confidence:** `confirmed` — Full 0x141304920-0x141307e36 function decoded (3037 instructions); call histogram, unique string references, wide strings and table offset are computed and asserted.
- **Verified checks:** 29
- **Function bounds (.pdata):** `0x141304920`–`0x141307e36` (13,590 bytes, 1 fragment(s), source: .pdata)

Hardcoded-name initializer 0x141304920-0x141307e36 calls FNamePool lookup 0x141312450 241 times (250 direct call instructions total), references 245 unique string targets (241 ASCII and 4 wide), passes 'ExecuteUbergraph' at 0x146963e80, and writes a table/count at [rsi+0x143b8]. Wide diagnostic strings include 'Duplicate hardcoded name', 'DuplicatedHardcodedName', 'UnrealEd', and 'FNamePool.DuplicateHardcodedName'.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| UnrealNames hardcoded-name initializer | hardcoded names | `0x141304920` | `0x141307e36` | 13,590 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.unrealnames_hardcoded_init.call-histogram` | confirmed | resolved | UnrealNames initializer 0x141304920-0x141307e36 contains 3037 instructions and 250 direct calls: 241 to FNamePool lookup 0x141312450 (first 0x141304a72, last 0x141307d0f), 3 to 0x1467d6541, 2 to 0x1411cdb90, and one each to 0x141301740, 0x1411f0880, 0x1412d35b0, 0x141328630. | `0x141304920`, `0x141307e36`, `0x141304a72`, `0x141307d0f`, `0x141304969` |  |
| `p37.unrealnames_hardcoded_init.string-refs` | confirmed | resolved | UnrealNames initializer has 245 unique RIP-relative string targets: 241 ASCII strings and 4 wide strings at 0x146964388 ('Duplicate hardcoded name'), 0x1469643c0 ('DuplicatedHardcodedName'), 0x146954ab8 ('UnrealEd') and 0x1469643f0 ('FNamePool.DuplicateHardcodedName'). | `0x146964388`, `0x1469643c0`, `0x146954ab8`, `0x1469643f0` |  |
| `p37.unrealnames_hardcoded_init.ubergraph-table` | confirmed | resolved | UnrealNames initializer passes the ANSI string 0x146963e80 ('ExecuteUbergraph') via lea at 0x1413069c0 and writes a dword at [rsi+0x143b8] at 0x141306996. | `0x1413069c0`, `0x146963e80`, `0x141306996` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x141304969` | calls 0x1411cdb90 (2 calls total, first here); memset-like zeroing of 0x10000 bytes early in function |
| pattern | `0x141304920` | 250 direct calls, 241 to FNamePool lookup 0x141312450 (first 0x141304a72, last 0x141307d0f); other calls: 0x1467d6541 x3, 0x1411cdb90 x2, 0x141301740, 0x1411f0880, 0x1412d35b0, 0x141328630 |
| pattern | `0x146954ab8` | 245 unique string refs: 241 ASCII + 4 wide (UnrealEd 0x146954ab8; Duplicate hardcoded name 0x146964388; DuplicatedHardcodedName 0x1469643c0; FNamePool.DuplicateHardcodedName 0x1469643f0) |
| insn | `0x1413069c0` | lea rax, [0x146963e80] ('ExecuteUbergraph') passed to FNamePool lookup |
| insn | `0x141306996` | mov dword ptr [rsi+0x143b8], ecx (hardcoded-name table offset +0x143b8) |

#### Structured details

```json
{
  "ascii_string_ref_count": 241,
  "call_target_histogram": {
    "0x1411cdb90": 2,
    "0x1411f0880": 1,
    "0x1412d35b0": 1,
    "0x141301740": 1,
    "0x141312450": 241,
    "0x141328630": 1,
    "0x1467d6541": 3
  },
  "direct_call_count": 250,
  "execute_ubergraph_string": "0x146963e80",
  "hardcoded_table_offset": "0x143b8",
  "instruction_count": 3037,
  "pool_lookup_call_count": 241,
  "pool_lookup_first_call": "0x141304a72",
  "pool_lookup_last_call": "0x141307d0f",
  "unique_rip_ref_count": 245,
  "wide_string_ref_count": 4,
  "wide_string_refs": {
    "0x146954ab8": "UnrealEd",
    "0x146964388": "Duplicate hardcoded name",
    "0x1469643c0": "DuplicatedHardcodedName",
    "0x1469643f0": "FNamePool.DuplicateHardcodedName"
  }
}
```

#### Ghidra pseudocode excerpts

**`unrealnames_execute_ubergraph`** — target `fn_anon_namepool_init` at `0x141304920`. Hardcoded FName initialization passes the string at 0x146963e80 ('ExecuteUbergraph') through FNamePool lookup 0x141312450. _Origin: Ghidra 12.2 decompile target fn_anon_namepool_init (0x141304920); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uStack_30 = (uint *)CONCAT35(uStack_30._5_3_,0x10);
  *(undefined4 *)((longlong)param_1 + 0x143bc) = *puVar4;
  plStack_38 = (longlong *)&UNK_146963e80;
  uStack_30._0_4_ = 0x10;
  puVar4 = (undefined4 *)FUN_141312450(param_1,auStackX_8,&plStack_38);
  uStack_30 = (uint *)CONCAT35(uStack_30._5_3_,8);
  *(undefined4 *)(param_1 + 0x2878) = *puVar4;
  plStack_38 = (longlong *)&UNK_146963e98;
  uStack_30._0_4_ = 8;
  puVar4 = (undefined4 *)FUN_141312450(param_1,auStackX_8,&plStack_38);
  uStack_30 = (uint *)CONCAT35(uStack_30._5_3_,8);
  *(undefined4 *)((longlong)param_1 + 0x143c4) = *puVar4;
  plStack_38 = (longlong *)&UNK_146963ea8;
```

**`unrealnames_duplicate_hardcoded_tail`** — target `fn_anon_namepool_init` at `0x141304920`. End of 0x141304920 references the wide diagnostic string at 0x1469643f0 ('FNamePool.DuplicateHardcodedName'). _Origin: Ghidra 12.2 decompile target fn_anon_namepool_init (0x141304920); regenerate with tools/rev/ghidra_targets.tsv._

```c
    if (plStack_38 != (longlong *)0x0) {
      (**(code **)(*plStack_38 + 0x10))(plStack_38,auStackX_8);
    }
    FUN_141328630(0,&UNK_1469643f0);
  }
  return param_1;
}
```

### 9. UObject lifetime, NewObject and static construction (`uobject_lifetime_allocation`)

- **Category:** uobject
- **Primary address:** `0x1413912e0` (RVA `0x13912e0`)
- **Confidence:** `confirmed` — Function bounds and every call/store are read from the binary; 0x141148e30 is verified as bytes c2 00 00 (ret 0, 3 bytes) with no .pdata entry and 0x144d37880 is linearly decoded (no .pdata entry).
- **Verified checks:** 81
- **Function bounds (.pdata):** `0x1413912e0`–`0x141391338` (88 bytes, 1 fragment(s), source: .pdata)

UObject deleting destructor 0x1413912e0-0x141391338 installs vtable 0x146978150, calls leaf helper 0x1414c4f90 at 0x1413912f9 (three instructions that install vtable 0x1469b4f68 at [rcx]), tests flags 1 and 4, and calls either 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325 (0x141148e30 is 'ret 0', bytes c2 00 00, no .pdata). 0x144d37880 dispatches through global 0x148842e50 vtable+0x48. NewObject wrapper 0x14138b180-0x14138b263 calls 0x1414ec840, 0x1414e9aa0 and construction helper 0x1414fdda0; helper 0x1414fdda0-0x1414fdf1d calls lookup 0x1414fd450 and invokes a callback loaded from [rbp+0xb0].

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| UObject deleting destructor | uobject destruction | `0x1413912e0` | `0x141391338` | 88 | 1 | .pdata |
| secondary vtable install leaf | uobject destruction | `0x1414c4f90` | `0x1414c4f9b` | 11 | 0 | linear decode (no .pdata entry) |
| ret 0 deallocation callback | deallocation stub | `0x141148e30` | `0x141148e33` | 3 | 0 | linear decode (no .pdata entry) |
| free dispatch helper | deallocation dispatch | `0x144d37880` | `0x144d378a3` | 35 | 0 | linear decode (no .pdata entry) |
| NewObject wrapper | object allocation | `0x14138b180` | `0x14138b263` | 227 | 1 | .pdata |
| static construction helper | object construction | `0x1414fdda0` | `0x1414fdf1d` | 381 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.uobject_lifetime_allocation.deleting-dtor` | confirmed | resolved | UObject deleting destructor 0x1413912e0-0x141391338 installs vtable 0x146978150 at 0x1413912ea, calls leaf 0x1414c4f90 at 0x1413912f9 (installs vtable 0x1469b4f68), tests flags 1 and 4 at 0x1413912fe/0x141391307, and calls 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325. | `0x1413912ea`, `0x1413912f9`, `0x1413912fe`, `0x141391307`, `0x14139130d`, `0x141391325` |  |
| `p37.uobject_lifetime_allocation.ret-and-free-helpers` | confirmed | resolved | 0x141148e30 is bytes c2 00 00 ('ret 0') with no .pdata entry; 0x144d37880 (also no .pdata entry) tests rcx, loads global 0x148842e50, jumps to 0x1411c44f0 when null, otherwise tail-jumps through [rax+0x48] at 0x144d3789e. | `0x141148e30`, `0x144d37880`, `0x144d37885`, `0x144d3789e` |  |
| `p37.uobject_lifetime_allocation.newobject-wrapper` | confirmed | resolved | NewObject wrapper 0x14138b180-0x14138b263 calls 0x1414ec840 at 0x14138b1d4, 0x1414e9aa0 at 0x14138b1e1, construction helper 0x1414fdda0 at 0x14138b214, an indirect call through [rdx+0x10] at 0x14138b23b, and references cookie 0x1467ca450 at 0x14138b24c. | `0x14138b180`, `0x14138b263`, `0x14138b1d4`, `0x14138b1e1`, `0x14138b214`, `0x14138b23b`, `0x14138b24c` |  |
| `p37.uobject_lifetime_allocation.static-construct` | confirmed | resolved | Construction helper 0x1414fdda0-0x1414fdf1d calls 0x1414fd450 at 0x1414fde97, loads a callback from [rbp+0xb0] at 0x1414fdea5 and calls it via rbx at 0x1414fdec2, then calls 0x1414e9ed0 at 0x1414fdecc, 0x1414137e0 at 0x1414fded8, and [rdx+0x10] at 0x1414fdee7. | `0x1414fdda0`, `0x1414fdf1d`, `0x1414fde97`, `0x1414fdea5`, `0x1414fdec2`, `0x1414fdecc`, `0x1414fded8`, `0x1414fdee7` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1413912ea` | deleting destructor installs UObject vtable 0x146978150; calls leaf helper 0x1414c4f90 at 0x1413912f9 |
| insn | `0x1413912fe` | test dil,1 at 0x1413912fe and test dil,4 at 0x141391307; calls 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325 (edx=0x28) |
| insn | `0x1414c4f90` | leaf helper 0x1414c4f90 (no .pdata): lea rax -> 0x1469b4f68; mov [rcx], rax at 0x1414c4f97; ret at 0x1414c4f9a |
| bytes | `0x141148e30` | 0x141148e30 is bytes c2 00 00 (ret 0, 3 bytes) with no .pdata entry (used as deallocation callback) |
| insn | `0x144d37885` | 0x144d37880 loads global 0x148842e50, jumps to 0x1411c44f0 if null, else jmp qword ptr [rax+0x48] at 0x144d3789e |
| insn | `0x14138b214` | call construction helper 0x1414fdda0; earlier calls 0x1414ec840 at 0x14138b1d4 and 0x1414e9aa0 at 0x14138b1e1 |
| insn | `0x1414fdec2` | indirect call rbx after mov rbx,[rbp+0xb0] at 0x1414fdea5; lookup 0x1414fd450 called at 0x1414fde97; later indirect call [rdx+0x10] at 0x1414fdee7 |

#### Structured details

```json
{
  "deallocation_helpers": {
    "0x141148e30": "bytes c2 00 00 (ret 0), no .pdata",
    "0x144d37880": "loads global 0x148842e50; if non-null, jmp qword ptr [rax+0x48]; no .pdata"
  },
  "newobject_calls": [
    "0x1414ec840",
    "0x1414e9aa0",
    "0x1414fdda0"
  ],
  "secondary_vtable_leaf": "0x1414c4f90 -> vtable 0x1469b4f68",
  "stack_cookie": "0x1467ca450",
  "static_construct_calls": [
    "0x1414caec0",
    "0x141504d50",
    "0x1411c4930",
    "0x1414fd450",
    "0x1414e9420",
    "call rbx ([rbp+0xb0])",
    "0x1414e9ed0",
    "0x1414137e0",
    "call [rdx+0x10]"
  ],
  "uobject_vtable": "0x146978150"
}
```

#### Ghidra pseudocode excerpts

**`uobject_dtor_body`** — target `uobject_dtor` at `0x1413912e0`. UObject deleting destructor installs vtable 0x146978150, runs destructor body 0x1414c4f90, and conditionally deallocates (flag bit 4, size 0x28). _Origin: Ghidra 12.2 decompile target uobject_dtor (0x1413912e0); regenerate with tools/rev/ghidra_targets.tsv._

```c
undefined8 * FUN_1413912e0(undefined8 *param_1,ulonglong param_2)

{
  *param_1 = &UNK_146978150;
  func_0x0001414c4f90();
  if ((param_2 & 1) != 0) {
    if ((param_2 & 4) == 0) {
      func_0x000144d37880();
      return param_1;
    }
    func_0x000141148e30(param_1,0x28);
  }
  return param_1;
}
```

**`newobject_wrapper_call`** — target `allocate_object` at `0x14138b180`. NewObject wrapper 0x14138b180 validates the name, builds a construction parameter block, and calls 0x1414fdda0. _Origin: Ghidra 12.2 decompile target allocate_object (0x14138b180); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uStack_a0 = param_5;
  uStack_98 = param_7;
  uStack_90 = param_8;
  uStack_c0 = param_1;
  lStack_b8 = param_3;
  uStack_b0 = param_4;
  FUN_1414fdda0(auStack_c8);
  if (lStack_88 != 0) {
    plVar1 = alStack_78;
    if (plStack_60 != (longlong *)0x0) {
      plVar1 = plStack_60;
    }
    (**(code **)(*plVar1 + 0x10))();
  }
  FUN_1467ca450(uStack_48 ^ (ulonglong)auStack_e8);
  return;
```

**`static_construct_lookup_callback`** — target `static_construct_object` at `0x1414fdda0`. Construction helper 0x1414fdda0 calls lookup 0x1414fd450 and invokes class callback at +0xb0. _Origin: Ghidra 12.2 decompile target static_construct_object (0x1414fdda0); regenerate with tools/rev/ghidra_targets.tsv._

```c
  acStack_2b8[0] = '\0';
  uStack_2d8 = (int)lVar4;
  uVar6 = FUN_1414fd450(lVar8,lVar2,param_1[2],uVar1);
  if (acStack_2b8[0] == '\0') {
    pcVar3 = *(code **)(lVar8 + 0xb0);
    uVar6 = FUN_1414e9420(auStack_298,uVar6,param_1);
    (*pcVar3)(uVar6);
    FUN_1414e9ed0(auStack_298);
  }
  if (iStack_2b4 == 1) {
    lVar8 = func_0x0001414137e0();
    (**(code **)(**(longlong **)(lVar8 + 0x10) + 0x10))();
    LOCK();
    *(int *)(lVar8 + 4) = *(int *)(lVar8 + 4) + -1;
    UNLOCK();
```

### 10. StaticFindObjectFast wrapper and internal lookup (`static_find_object`)

- **Category:** reflection
- **Primary address:** `0x141500380` (RVA `0x1500380`)
- **Confidence:** `confirmed` — Both functions are decoded from .pdata bytes, including the three-fragment implementation composite; guards, source-line constants, helper calls and string refs are asserted.
- **Verified checks:** 59
- **Function bounds (.pdata):** `0x141500380`–`0x141500436` (182 bytes, 1 fragment(s), source: .pdata)

StaticFindObjectFast wrapper 0x141500380-0x141500436 checks serializing/GC guards with source lines 0x217/0x218 and calls 0x1414cd5b0, 0x14125b430, 0x141419860, 0x141474ff0, 0x1414f2380, then implementation 0x1415004e0 at 0x141500416. The implementation 0x1415004e0-0x141500a30 spans three chained .pdata fragments, checks guards, probes GUObjectArray hash buckets (offset 0x68, entry stride 0x20, inline global 0x14891bda8), and calls helpers 0x1414e9830, 0x1414f7fa0, 0x1411c4430 and 0x14141a2a0.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| StaticFindObjectFast wrapper | object lookup | `0x141500380` | `0x141500436` | 182 | 1 | .pdata |
| StaticFindObjectFast internal implementation | object lookup | `0x1415004e0` | `0x141500a30` | 1,360 | 3 | .pdata (UNW_FLAG_CHAININFO merged) |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.static_find_object.wrapper` | confirmed | resolved | StaticFindObjectFast wrapper 0x141500380-0x141500436 enforces serializing and GC guard messages (0x1469c6130/0x1469c6180/0x1469c61e0, source lines 0x217/0x218), calls 0x1414cd5b0 at 0x1415003a8, 0x14125b430 at 0x1415003c4, 0x141419860 at 0x1415003c9, 0x141474ff0 at 0x1415003ea, 0x1414f2380 at 0x1415003f5, and implementation 0x1415004e0 at 0x141500416. | `0x141500380`, `0x141500436`, `0x1415003a8`, `0x1415003c4`, `0x1415003c9`, `0x1415003ea`, `0x1415003f5`, `0x141500416`, `0x1469c6130` |  |
| `p37.static_find_object.impl-composite-guards` | confirmed | resolved | StaticFindObjectFast internal implementation is the composite 0x1415004e0-0x141500a30 over three .pdata fragments (0x1415004fe, 0x141500a02, 0x141500a30; flags 3,4,4); it calls 0x141474ff0 at 0x14150052b, 0x141419860 at 0x141500570/0x141500731, 0x1411cd1c0 at 0x141500579/0x14150073a, and has indirect calls at 0x14150058d, 0x1415006f4, 0x14150074e, 0x1415009ad. | `0x1415004e0`, `0x141500a30`, `0x14150052b`, `0x141500570`, `0x141500731`, `0x141500579`, `0x14150073a`, `0x14150058d` |  |
| `p37.static_find_object.bucket-walk` | confirmed | resolved | StaticFindObjectFast implementation walks GUObjectArray buckets using offsets 0xc0/0xb0/0x78/0x68, 0x20-byte entry stride (shl 5), inline global 0x14891bda8, and calls 0x1414e9830 at 0x141500704, 0x1414f7fa0 at 0x14150095b, 0x1411c4430 at 0x1415009c0 and 0x14141a2a0 at 0x141500a0e. | `0x141500704`, `0x14150095b`, `0x1415009c0`, `0x141500a0e`, `0x14891bda8` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x141500416` | wrapper calls implementation 0x1415004e0; guard strings at 0x1469c6130/0x1469c6180/0x1469c61e0 and line constants 0x217/0x218 |
| insn | `0x1415003ea` | calls 0x141474ff0 and 0x1414f2380 (context lookup helpers) before implementation call |
| insn | `0x141500704` | calls 0x1414e9830; guard calls 0x141419860/0x1411cd1c0; indirect calls at 0x14150058d, 0x1415006f4, 0x14150074e, 0x1415009ad |
| pattern | `0x1415004e0` | GUObjectArray bucket walk uses offsets 0xc0/0xb0/0x78/0x68, entry stride 0x20 (shl 5), inline global 0x14891bda8 |
| pdata | `0x1415004e0` | impl composite 0x1415004e0-0x141500a30 merges 3 chained .pdata fragments ending 0x1415004fe, 0x141500a02, 0x141500a30 (unwind flags 3,4,4) |

#### Structured details

```json
{
  "cookie": "0x1467ca450",
  "entry_stride": "0x20",
  "guard_source_lines": {
    "garbage_collecting": "0x218",
    "serializing": "0x217"
  },
  "guard_strings": {
    "0x1469c6130": "Illegal call to StaticFindObjectFast() while serializing object data!",
    "0x1469c6180": "UObjectGlobals.cpp source path",
    "0x1469c61e0": "Illegal call to StaticFindObjectFast() while garbage collecting!"
  },
  "guobjectarray_inline_global": "0x14891bda8",
  "helper_calls": [
    "0x1414cd5b0",
    "0x14125b430",
    "0x141419860",
    "0x141474ff0",
    "0x1414f2380",
    "0x1411cd1c0",
    "0x1414e9830",
    "0x1414f7fa0",
    "0x1411c4430",
    "0x14141a2a0"
  ],
  "impl_fragments": [
    {
      "end": "0x1415004fe",
      "start": "0x1415004e0",
      "unwind_flags": 3
    },
    {
      "end": "0x141500a02",
      "start": "0x1415004fe",
      "unwind_flags": 4
    },
    {
      "end": "0x141500a30",
      "start": "0x141500a02",
      "unwind_flags": 4
    }
  ],
  "impl_function": "0x1415004e0",
  "wrapper_function": "0x141500380"
}
```

#### Ghidra pseudocode excerpts

**`staticfind_wrapper_body`** — target `fn_anon_staticfind` at `0x141500380`. StaticFindObjectFast wrapper checks serializing/GC guards, obtains context via 0x141474ff0 and 0x1414f2380, then calls 0x1415004e0. _Origin: Ghidra 12.2 decompile target fn_anon_staticfind (0x141500380); regenerate with tools/rev/ghidra_targets.tsv._

```c
void FUN_141500380(undefined8 param_1,undefined8 param_2,undefined8 param_3,undefined4 param_4,
                  undefined4 param_5,uint param_6)

{
  undefined8 uVar1;
  char cVar2;
  uint uVar3;
  
  cVar2 = FUN_1414cd5b0(0);
  if (cVar2 != '\0') {
    FUN_14125b430(&UNK_1469c6180,0x217,&UNK_1469c6130);
  }
  cVar2 = func_0x000141419860();
  if (cVar2 != '\0') {
    FUN_14125b430(&UNK_1469c6180,0x218,&UNK_1469c61e0);
  }
  uVar3 = FUN_141474ff0();
  uVar1 = FUN_1414f2380();
  FUN_1415004e0(uVar1,param_1,param_2,param_3,param_4,param_5,uVar3 | param_6);
  return;
}

```

**`staticfind_impl_bucket_probe`** — target `staticfind_impl` at `0x1415004e0`. StaticFindObjectFastInternal walks hash buckets (entries stride 0x20), then resolves objects through GUObjectArray. _Origin: Ghidra 12.2 decompile target staticfind_impl (0x1415004e0); regenerate with tools/rev/ghidra_targets.tsv._

```c
      lVar9 = 0;
    }
    if (*(int *)(param_1 + 0x30) != *(int *)(param_1 + 0x5c)) {
      lVar7 = *(longlong *)(param_1 + 0x68);
      if (*(longlong *)(param_1 + 0x68) == 0) {
        lVar7 = param_1 + 0x60;
      }
      iVar10 = *(int *)(lVar7 + (ulonglong)(*(int *)(param_1 + 0x70) - 1U & uVar6) * 4);
      if (iVar10 != -1) {
        lVar7 = *(longlong *)(param_1 + 0x28);
        do {
          if (*(uint *)((longlong)iVar10 * 0x20 + lVar7) == uVar6) {
            if (((iVar10 != -1) && (lVar7 = (longlong)iVar10 * 0x20 + lVar7, lVar7 != 0)) &&
               (plVar1 = (longlong *)(lVar7 + 8), plVar1 != (longlong *)0x0)) {
              lVar2 = *(longlong *)(lVar7 + 0x10);
              bStack_c8 = param_5 & 1;
              lVar8 = *plVar1;
              if ((lVar2 == 0) || (lVar8 != 0)) {
                uStack_c0 = 0x14891bda8;
                uStack_b8 = 0x4891bda8;
                uStack_b4 = 1;
                if (lVar2 != 0) goto code_r0x000141500830;
code_r0x00014150085f:
                bVar16 = false;
                bVar4 = false;
                if ((lVar8 != 0) || (lVar2 != 0)) goto code_r0x00014150083b;
                bVar4 = true;
              }
              else {
```

### 11. UClass registration wrapper and implementation (`class_registration_umg`)

- **Category:** reflection
- **Primary address:** `0x1413ec640` (RVA `0x13ec640`)
- **Confidence:** `confirmed` — Wrapper and implementation are decoded in full from .pdata bytes; allocation size/type, vtable, field init and callback calls are asserted.
- **Verified checks:** 45
- **Function bounds (.pdata):** `0x1413ec640`–`0x1413ec6d4` (148 bytes, 1 fragment(s), source: .pdata)

Class registration wrapper 0x1413ec640-0x1413ec6d4 calls implementation 0x1413e1240 at 0x1413ec6c7. Implementation 0x1413e1240-0x1413e14de allocates 0x210 bytes via 0x1414c6910 with type descriptor 0x14891b624, installs UClass vtable 0x14698e8f8, initializes fields (including dword +0x15c = 0x80), calls 0x141304720 twice and helpers 0x1413e4a30, 0x1413f6e20, 0x14141a2a0, 0x1413efe90, 0x1414cfd30, plus three indirect callbacks.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| class registration wrapper | class registration | `0x1413ec640` | `0x1413ec6d4` | 148 | 1 | .pdata |
| class registration implementation | class registration | `0x1413e1240` | `0x1413e14de` | 670 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.class_registration_umg.wrapper-impl` | confirmed | resolved | 0x1413ec640-0x1413ec6d4 is a wrapper that calls class registration implementation 0x1413e1240 at 0x1413ec6c7. | `0x1413ec640`, `0x1413ec6c7`, `0x1413e1240` |  |
| `p37.class_registration_umg.impl-allocation-vtable` | confirmed | resolved | Class registration implementation 0x1413e1240-0x1413e14de allocates 0x210 bytes via 0x1414c6910 at 0x1413e1281 with type descriptor 0x14891b624 and alignment 8, installs UClass vtable 0x14698e8f8 at 0x1413e12ba/0x1413e12c9, and initializes dword [rdi+0x15c] = 0x80 at 0x1413e1384. | `0x1413e1267`, `0x1413e1281`, `0x1413e12ba`, `0x1413e12c9`, `0x1413e1384` |  |
| `p37.class_registration_umg.impl-callbacks` | confirmed | resolved | Class registration implementation calls 0x1413e4a30 at 0x1413e12ad, 0x141304720 twice, 0x1413f6e20 at 0x1413e1463, 0x14141a2a0 at 0x1413e147e, 0x1413efe90 at 0x1413e14a0, 0x1414cfd30 at 0x1413e14b9, and makes indirect calls r8/rdx/rsi at 0x1413e146a/0x1413e14a7/0x1413e14c3. | `0x1413e12ad`, `0x1413e1463`, `0x1413e147e`, `0x1413e14a0`, `0x1413e14b9`, `0x1413e146a`, `0x1413e14a7`, `0x1413e14c3` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1413ec6c7` | wrapper 0x1413ec640 calls registration implementation 0x1413e1240 |
| insn | `0x1413e1281` | allocates 0x210 bytes via 0x1414c6910 with type descriptor 0x14891b624, alignment 8 |
| insn | `0x1413e12ba` | installs UClass vtable 0x14698e8f8 (lea at 0x1413e12ba, store at 0x1413e12c9) |
| insn | `0x1413e1384` | initializes dword [rdi+0x15c] = 0x80 (class flags field initialization) |
| insn | `0x1413e1463` | calls 0x1413e4a30 at 0x1413e12ad, 0x1413f6e20 at 0x1413e1463, 0x14141a2a0 at 0x1413e147e, 0x1413efe90 at 0x1413e14a0, 0x1414cfd30 at 0x1413e14b9; indirect callbacks at 0x1413e146a, 0x1413e14a7, 0x1413e14c3 |

#### Structured details

```json
{
  "allocation_size": "0x210",
  "allocator": "0x1414c6910",
  "allocator_alignment": 8,
  "allocator_type_descriptor": "0x14891b624",
  "flags_field_0x15c": "0x80",
  "helper_calls": [
    "0x1413e4a30",
    "0x141304720 (x2)",
    "0x1413f6e20",
    "0x14141a2a0",
    "0x1413efe90",
    "0x1414cfd30"
  ],
  "implementation": "0x1413e1240",
  "indirect_callbacks": [
    "0x1413e146a (r8)",
    "0x1413e14a7 (rdx)",
    "0x1413e14c3 (rsi)"
  ],
  "uclass_vtable": "0x14698e8f8",
  "wrapper": "0x1413ec640"
}
```

#### Ghidra pseudocode excerpts

**`class_reg_wrapper_call`** — target `class_coreuobject_reg` at `0x1413ec640`. 0x1413ec640 is a direct wrapper around class registration implementation 0x1413e1240. _Origin: Ghidra 12.2 decompile target class_coreuobject_reg (0x1413ec640); regenerate with tools/rev/ghidra_targets.tsv._

```c
void FUN_1413ec640(void)

{
  FUN_1413e1240();
  return;
}

```

**`class_reg_impl_alloc`** — target `class_reg_impl` at `0x1413e1240`. Class registration allocates 0x210 bytes, installs UClass vtable 0x14698e8f8, initializes fields, and invokes callbacks. _Origin: Ghidra 12.2 decompile target class_reg_impl (0x1413e1240); regenerate with tools/rev/ghidra_targets.tsv._

```c
  
  plVar1 = (longlong *)FUN_1414c6910(0x14891b624,0x210,8,1,0);
  FUN_141304720(auStackX_18,param_2);
  FUN_1413e4a30(plVar1,0,param_5,param_6,199);
  *plVar1 = (longlong)&UNK_14698e8f8;
  plVar1[0x16] = param_10;
  plVar1[0x17] = param_11;
  plVar1[0x18] = *param_12;
  *(uint *)(plVar1 + 0x1b) = param_7 | 0x80;
  plVar1[0x1c] = param_8;
  plVar1[0x19] = 0;
  plVar1[0x1a] = 0;
  plVar1[0x1d] = 0;
  FUN_141304720(plVar1 + 0x1e,param_9);
  plVar1[0x1f] = 0;
  plVar1[0x20] = 0;
  plVar1[0x21] = 0;
  plVar1[0x22] = 0;
  plVar1[0x23] = 0;
  plVar1[0x25] = 0;
  plVar1[0x26] = 0;
  plVar1[0x27] = 0;
  plVar1[0x2a] = 0;
  plVar1[0x24] = 0;
  *(undefined4 *)(plVar1 + 0x2b) = 0;
  *(undefined4 *)((longlong)plVar1 + 0x15c) = 0x80;
  *(undefined4 *)(plVar1 + 0x2c) = 0xffffffff;
  *(undefined4 *)((longlong)plVar1 + 0x164) = 0;
  plVar1[0x2e] = 0;
  *(undefined4 *)(plVar1 + 0x2f) = 0;
  plVar1[0x30] = 0;
  plVar1[0x31] = 0;
  plVar1[0x32] = 0;
  plVar1[0x33] = 0;
  plVar1[0x36] = 0;
  *(undefined4 *)(plVar1 + 0x37) = 0;
  *(undefined4 *)((longlong)plVar1 + 0x1bc) = 0x80;
```

### 12. Native function registration and table binder (`native_function_binding`)

- **Category:** reflection
- **Primary address:** `0x1413efeb0` (RVA `0x13efeb0`)
- **Confidence:** `confirmed` — Registration function and three-fragment binder composite are decoded from .pdata bytes; vector field offsets, growth helper, row stride and append stores are asserted.
- **Verified checks:** 62
- **Function bounds (.pdata):** `0x1413efeb0`–`0x1413eff1b` (107 bytes, 1 fragment(s), source: .pdata)

Native function registration 0x1413efeb0-0x1413eff1b converts an FName via 0x141304350 at 0x1413efec5 and appends a 16-byte {FName, function pointer} entry to the UClass native-function vector at UClass+0x1f8 (count +0x200, capacity +0x204), growing via 0x14113f360 when full. Table binder 0x1413eff20-0x1413f00ea spans three chained .pdata fragments, iterates 16-byte {name, fn} lookup rows, converts names, grows the same vector via 0x14113f360 at 0x1413f005b, and stores each {FName, fn} pair at base+count*16.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| native function registration | UClass function table | `0x1413efeb0` | `0x1413eff1b` | 107 | 1 | .pdata |
| native function table binder | UClass function table | `0x1413eff20` | `0x1413f00ea` | 458 | 3 | .pdata (UNW_FLAG_CHAININFO merged) |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.native_function_binding.register-fn` | confirmed | resolved | Native function registration 0x1413efeb0-0x1413eff1b converts the name via 0x141304350 at 0x1413efec5 and appends {FName, fn} to the UClass vector at +0x1f8 with count +0x200 and capacity +0x204, growing (element size 0x810) via 0x14113f360 at 0x1413efee8, then writing at 0x1413eff0e/0x1413eff11 and incrementing count at 0x1413efef8. | `0x1413efeb0`, `0x1413efec5`, `0x1413efeca`, `0x1413efed0`, `0x1413efee8`, `0x1413efef8`, `0x1413eff0e`, `0x1413eff11` |  |
| `p37.native_function_binding.binder-composite` | confirmed | resolved | Native function table binder 0x1413eff20-0x1413f00ea is a three-fragment composite (fragment ends 0x1413eff55, 0x1413f00d0, 0x1413f00ea; unwind flags 3,4,4) using rsi = UClass+0x1f8 at 0x1413eff5f, iterating 16-byte rows (shl 4 at 0x1413eff45) and calling 0x1467d6619, 0x141196110, 0x1411790a0, 0x14118f210 and 0x141304720. | `0x1413eff20`, `0x1413f00ea`, `0x1413eff5f`, `0x1413eff80`, `0x1413eff83`, `0x1413eff9b`, `0x1413f0042` |  |
| `p37.native_function_binding.binder-append` | confirmed | resolved | The binder grows the UClass vector via 0x14113f360 at 0x1413f005b when count == capacity ([rsi+8]/[rsi+0xc]), computes base+count*16 (shl 4 at 0x1413f006e), appends the {FName, fn} pair at 0x1413f0075/0x1413f0078, and releases the lock via 0x1411c4430 at 0x1413f0089. | `0x1413f0047`, `0x1413f004a`, `0x1413f0054`, `0x1413f005b`, `0x1413f006b`, `0x1413f006e`, `0x1413f0075`, `0x1413f0078`, `0x1413f0089` |  |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| insn | `0x1413efeb0` | native function registration converts FName via 0x141304350 at 0x1413efec5; vector count [rbx+0x200], capacity [rbx+0x204], base [rbx+0x1f8], growth 0x14113f360 at 0x1413efee8 |
| insn | `0x1413eff0e` | appends {FName qword at 0x1413eff0e, fn ptr r8 at 0x1413eff11}; increments count at 0x1413efef8 |
| insn | `0x1413eff5f` | binder sets rsi = UClass+0x1f8; input rows are 16 bytes ({name ptr, fn ptr}) loaded at 0x1413eff80/0x1413eff83; stride 16 (shl 4 at 0x1413eff45) |
| insn | `0x1413f0075` | appends {FName at base+count*16, fn at +8}; count/capacity at [rsi+8]/[rsi+0xc]; grows via 0x14113f360 at 0x1413f005b |
| pdata | `0x1413eff20` | binder composite 0x1413eff20-0x1413f00ea merges 3 chained .pdata fragments ending 0x1413eff55, 0x1413f00d0, 0x1413f00ea |

#### Structured details

```json
{
  "binder_fragments": [
    {
      "end": "0x1413eff55",
      "start": "0x1413eff20",
      "unwind_flags": 3
    },
    {
      "end": "0x1413f00d0",
      "start": "0x1413eff55",
      "unwind_flags": 4
    },
    {
      "end": "0x1413f00ea",
      "start": "0x1413f00d0",
      "unwind_flags": 4
    }
  ],
  "binder_row_layout": "{name string pointer, function pointer} 16-byte rows",
  "entry_layout": "{FName qword at +0, function pointer qword at +8}",
  "entry_size": 16,
  "fname_conversion_wrapper": "0x141304350",
  "growth_element_size": "0x810",
  "growth_helper": "0x14113f360",
  "vector_base_offset": "UClass+0x1f8",
  "vector_capacity_offset": "UClass+0x204",
  "vector_count_offset": "UClass+0x200"
}
```

#### Ghidra pseudocode excerpts

**`native_fn_register_body`** — target `native_fn_register` at `0x1413efeb0`. Native function registration converts an FName via 0x141304350 and appends {FName, fn} to UClass+0x1f8 (+0x200 count, +0x204 capacity). _Origin: Ghidra 12.2 decompile target native_fn_register (0x1413efeb0); regenerate with tools/rev/ghidra_targets.tsv._

```c
void FUN_1413efeb0(longlong param_1,undefined8 param_2,undefined8 param_3)

{
  int iVar1;
  undefined8 *puVar2;
  undefined8 uStackX_8;
  
  FUN_141304350(&uStackX_8);
  iVar1 = *(int *)(param_1 + 0x200);
  if (iVar1 == *(int *)(param_1 + 0x204)) {
    iVar1 = FUN_14113f360(0x810,param_1 + 0x1f8);
  }
  *(int *)(param_1 + 0x200) = iVar1 + 1;
  puVar2 = (undefined8 *)((longlong)iVar1 * 0x10 + *(longlong *)(param_1 + 0x1f8));
  *puVar2 = uStackX_8;
  puVar2[1] = param_3;
  return;
}
```

**`native_fn_binder_body`** — target `fn_anon_nativefn_bind` at `0x1413eff20`. Table binder 0x1413eff20 iterates 16-byte {ptr,count} lookup rows and appends each {FName,fn} to UClass+0x1f8. _Origin: Ghidra 12.2 decompile target fn_anon_nativefn_bind (0x1413eff20); regenerate with tools/rev/ghidra_targets.tsv._

```c
  uStack_48 = _DAT_1487eee00 ^ (ulonglong)auStack_1a8;
  plVar5 = (longlong *)*param_2;
  plVar6 = plVar5 + (longlong)(int)param_2[1] * 2;
  if (plVar5 != plVar6) {
    do {
      lVar1 = *plVar5;
      lVar2 = plVar5[1];
      puStack_68 = (undefined1 *)0x0;
      if (lVar1 == 0) {
        puStack_60 = (undefined1 *)0x0;
        iStack_58 = 0;
      }
      else {
        iVar3 = func_0x0001467d6619(lVar1);
        iStack_58 = FUN_141196110(0,lVar1,iVar3);
        uVar8 = iStack_58 + 1;
        if (uVar8 < 0x81) {
          if (puStack_68 != (undefined1 *)0x0) {
            uVar7 = 0;
            goto code_r0x0001413effd9;
          }
        }
        else {
          uVar7 = uVar8;
code_r0x0001413effd9:
```

### 13. UMG widget base class registration stubs and native function tables (`umg_widget_base_classes`)

- **Category:** umg
- **Primary address:** `0x143dbe0a0` (RVA `0x3dbe0a0`)
- **Confidence:** `confirmed` — All seven stubs and five init callbacks are decoded in full from .pdata bytes; class-name strings, module string, cache globals, registration flags/sizes, wrapper calls and native function table rows are asserted directly.
- **Verified checks:** 226
- **Function bounds (.pdata):** `0x143dbe0a0`–`0x143dbe181` (225 bytes, 1 fragment(s), source: .pdata)

Seven UMG class registration stubs in /Script/UMG (0x14736ca50) call the class registration wrapper 0x1413ec640 with class-name wide strings, align 8, per-class size and flags: UUserWidget (size 0x328, flags 0x10000001, 67 native functions), UWidget (0x178, 0x10000001, 57), UPanelWidget (0x190, 0x10000001, 10), UWidgetTree (0x88, 0x10000000, no native table), UWidgetBlueprintGeneratedClass (0x3e0, 0x10000000, no native table), UWidgetBlueprintLibrary (0x28, 0x10000000, 54), UCanvasPanelSlot (0x88, 0x10000000, 18). The five classes with native functions have 13-instruction init callbacks that call the class stub with ecx=0 then bind a table via 0x1413eff20 at 0x1413ddf442/0x143da7712/0x143da7012/0x143ddf482/0x143d494e2. Each stub also has a cl!=0 re-registration path calling 0x1414edc40.

#### Functions

| Name | Role | Start | End | Size (bytes) | Fragments | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| UUserWidget registration stub | UMG class registration | `0x143dbe0a0` | `0x143dbe181` | 225 | 1 | .pdata |
| UWidget registration stub | UMG class registration | `0x143d5b4c0` | `0x143d5b5a1` | 225 | 1 | .pdata |
| UPanelWidget registration stub | UMG class registration | `0x143d62ad0` | `0x143d62bb1` | 225 | 1 | .pdata |
| UWidgetTree registration stub | UMG class registration | `0x143dba210` | `0x143dba2e6` | 214 | 1 | .pdata |
| UWidgetBlueprintGeneratedClass registration stub | UMG class registration | `0x143dbb8f0` | `0x143dbb9cd` | 221 | 1 | .pdata |
| UWidgetBlueprintLibrary registration stub | UMG class registration | `0x143dbb0a0` | `0x143dbb181` | 225 | 1 | .pdata |
| UCanvasPanelSlot registration stub | UMG class registration | `0x143ce0180` | `0x143ce0261` | 225 | 1 | .pdata |
| UUserWidget native init callback | UMG native binding | `0x143ddf410` | `0x143ddf44c` | 60 | 1 | .pdata |
| UWidget native init callback | UMG native binding | `0x143da76e0` | `0x143da771c` | 60 | 1 | .pdata |
| UPanelWidget native init callback | UMG native binding | `0x143da6fe0` | `0x143da701c` | 60 | 1 | .pdata |
| UWidgetBlueprintLibrary native init callback | UMG native binding | `0x143ddf450` | `0x143ddf48c` | 60 | 1 | .pdata |
| UCanvasPanelSlot native init callback | UMG native binding | `0x143d494b0` | `0x143d494ec` | 60 | 1 | .pdata |

`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded function with no `.pdata` entry (see `Source`).

#### Claims

| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |
| --- | --- | --- | --- | --- | --- |
| `p37.umg_widget_base_classes.stub-registration` | confirmed | resolved | Seven UMG class registration stubs (UUserWidget 0x143dbe0a0-0x143dbe181, UWidget 0x143d5b4c0-0x143d5b5a1, UPanelWidget 0x143d62ad0-0x143d62bb1, UWidgetTree 0x143dba210-0x143dba2e6, UWidgetBlueprintGeneratedClass 0x143dbb8f0-0x143dbb9cd, UWidgetBlueprintLibrary 0x143dbb0a0-0x143dbb181, UCanvasPanelSlot 0x143ce0180-0x143ce0261) reference /Script/UMG (0x14736ca50) and their class-name wide string, and call class registration wrapper 0x1413ec640. | `0x143dbe0a0`, `0x143d5b4c0`, `0x143d62ad0`, `0x143dba210`, `0x143dbb8f0`, `0x143dbb0a0`, `0x143ce0180`, `0x14736ca50`, `0x1413ec640` |  |
| `p37.umg_widget_base_classes.sizes-flags` | confirmed | resolved | Stub flags/sizes are: UUserWidget 0x10000001/0x328, UWidget 0x10000001/0x178, UPanelWidget 0x10000001/0x190, UWidgetTree 0x10000000/0x88, UWidgetBlueprintGeneratedClass 0x10000000/0x3e0, UWidgetBlueprintLibrary 0x10000000/0x28, UCanvasPanelSlot 0x10000000/0x88; all set alignment 8 at [rsp+0x28], flags at [rsp+0x30], size at [rsp+0x20] and have a cl!=0 re-registration path calling 0x1414edc40. | `0x143dbe12d`, `0x143d5b54d`, `0x143d62b5d`, `0x143dba292`, `0x143dbb979`, `0x143dbb12d`, `0x143ce020d`, `0x1414edc40` | Only UUserWidget/UWidget/UPanelWidget have flags 0x10000001; the other four use 0x10000000. |
| `p37.umg_widget_base_classes.native-tables` | confirmed | resolved | Five init callbacks call their class stub (ecx=0) and then bind native function tables via 0x1413eff20: UUserWidget 67 entries at 0x1473ca430, UWidget 57 at 0x1473b1780, UPanelWidget 10 at 0x1473a8880, UWidgetBlueprintLibrary 54 at 0x1473cad70, UCanvasPanelSlot 18 at 0x147382ec0. | `0x143ddf410`, `0x1473ca430`, `0x143da76e0`, `0x1473b1780`, `0x143da6fe0`, `0x1473a8880`, `0x143ddf450`, `0x1473cad70`, `0x143d494b0`, `0x147382ec0`, `0x1413eff20` |  |
| `p37.umg_widget_base_classes.no-native-table-classes` | confirmed | resolved | UWidgetTree and UWidgetBlueprintGeneratedClass have no init callback and zero r9 at 0x143dba236/0x143dbb916 (no native function table); UWidgetBlueprintLibrary (0x143dbb0ca -> 0x143ddf450) and UCanvasPanelSlot (0x143ce01aa -> 0x143d494b0) do have callbacks and native tables of 54 and 18 entries despite flags 0x10000000. | `0x143dba236`, `0x143dbb916`, `0x143dbb0ca`, `0x143ddf450`, `0x143ce01aa`, `0x143d494b0` | Flags 0x10000001 vs 0x10000000 does not correlate one-to-one with presence of a native table. |

#### Instruction / table evidence

| Kind | Address | Detail |
| --- | --- | --- |
| string | `0x14736ca50` | wide string '/Script/UMG' referenced by all seven registration stubs |
| insn | `0x143ddf442` | UUserWidget init callback 0x143ddf410-0x143ddf44c calls stub 0x143dbe0a0 (ecx=0) then binder 0x1413eff20 with count 0x43 and table 0x1473ca430 |
| table | `0x1473ca430` | UUserWidget native function table 0x1473ca430: count 0x43; first row 0x1473bb150/0x143de0710; last row 0x1473be778/0x143dedcc0 |
| insn | `0x143dbe145` | UUserWidget registration stub 0x143dbe0a0-0x143dbe181: module /Script/UMG, name 0x1473ca3c0 'UserWidget', cache 0x148abc1e8, flags 0x10000001, align 8, size 0x328, wrapper call 0x1413ec640 |
| insn | `0x143da7712` | UWidget init callback 0x143da76e0-0x143da771c calls stub 0x143d5b4c0 (ecx=0) then binder 0x1413eff20 with count 0x39 and table 0x1473b1780 |
| table | `0x1473b1780` | UWidget native function table 0x1473b1780: count 0x39; first row 0x14739dd00/0x143dab9d0; last row 0x14738fb38/0x143db9a30 |
| insn | `0x143d5b565` | UWidget registration stub 0x143d5b4c0-0x143d5b5a1: module /Script/UMG, name 0x1473b1b10 'Widget', cache 0x148aba928, flags 0x10000001, align 8, size 0x178, wrapper call 0x1413ec640 |
| insn | `0x143da7012` | UPanelWidget init callback 0x143da6fe0-0x143da701c calls stub 0x143d62ad0 (ecx=0) then binder 0x1413eff20 with count 0xa and table 0x1473a8880 |
| table | `0x1473a8880` | UPanelWidget native function table 0x1473a8880: count 0xa; first row 0x14738c880/0x143da91a0; last row 0x147391600/0x143daf200 |
| insn | `0x143d62b75` | UPanelWidget registration stub 0x143d62ad0-0x143d62bb1: module /Script/UMG, name 0x1473a8920 'PanelWidget', cache 0x148aba898, flags 0x10000001, align 8, size 0x190, wrapper call 0x1413ec640 |
| insn | `0x143dba2aa` | UWidgetTree registration stub 0x143dba210-0x143dba2e6: module /Script/UMG, name 0x1473ca8b8 'WidgetTree', cache 0x148abc1b8, flags 0x10000000, align 8, size 0x88, wrapper call 0x1413ec640 |
| insn | `0x143dbb991` | UWidgetBlueprintGeneratedClass registration stub 0x143dbb8f0-0x143dbb9cd: module /Script/UMG, name 0x1473cad30 'WidgetBlueprintGeneratedClass', cache 0x148abc188, flags 0x10000000, align 8, size 0x3e0, wrapper call 0x1413ec640 |
| insn | `0x143ddf482` | UWidgetBlueprintLibrary init callback 0x143ddf450-0x143ddf48c calls stub 0x143dbb0a0 (ecx=0) then binder 0x1413eff20 with count 0x36 and table 0x1473cad70 |
| table | `0x1473cad70` | UWidgetBlueprintLibrary native function table 0x1473cad70: count 0x36; first row 0x1473b4428/0x143de0fc0; last row 0x1473c1bd0/0x143dedb70 |
| insn | `0x143dbb145` | UWidgetBlueprintLibrary registration stub 0x143dbb0a0-0x143dbb181: module /Script/UMG, name 0x1473cb0d0 'WidgetBlueprintLibrary', cache 0x148abc200, flags 0x10000000, align 8, size 0x28, wrapper call 0x1413ec640 |
| insn | `0x143d494e2` | UCanvasPanelSlot init callback 0x143d494b0-0x143d494ec calls stub 0x143ce0180 (ecx=0) then binder 0x1413eff20 with count 0x12 and table 0x147382ec0 |
| table | `0x147382ec0` | UCanvasPanelSlot native function table 0x147382ec0: count 0x12; first row 0x14736e378/0x143d50980; last row 0x147371298/0x143d59370 |
| insn | `0x143ce0225` | UCanvasPanelSlot registration stub 0x143ce0180-0x143ce0261: module /Script/UMG, name 0x147382fe0 'CanvasPanelSlot', cache 0x148ab98b0, flags 0x10000000, align 8, size 0x88, wrapper call 0x1413ec640 |

#### Structured details

```json
{
  "alt_reregister_function": "0x1414edc40",
  "classes": [
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "binder_call_site": "0x143ddf442",
      "cache_global": "0x148abc1e8",
      "callback": "0x143ddf410",
      "callback_bounds": {
        "end": "0x143ddf44c",
        "insn_count": 13,
        "start": "0x143ddf410"
      },
      "class": "UUserWidget",
      "class_name_string": {
        "address": "0x1473ca3c0",
        "wide_text": "UserWidget"
      },
      "flags": "0x10000001",
      "module_string": "0x14736ca50",
      "native_function_count": 67,
      "native_function_table": "0x1473ca430",
      "native_table_first_row": {
        "handler": "0x143de0710",
        "name_string_ptr": "0x1473bb150"
      },
      "native_table_last_row": {
        "handler": "0x143dedcc0",
        "name_string_ptr": "0x1473be778"
      },
      "object_size": "0x328",
      "stub": "0x143dbe0a0",
      "stub_end": "0x143dbe181",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143dbe145"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "binder_call_site": "0x143da7712",
      "cache_global": "0x148aba928",
      "callback": "0x143da76e0",
      "callback_bounds": {
        "end": "0x143da771c",
        "insn_count": 13,
        "start": "0x143da76e0"
      },
      "class": "UWidget",
      "class_name_string": {
        "address": "0x1473b1b10",
        "wide_text": "Widget"
      },
      "flags": "0x10000001",
      "module_string": "0x14736ca50",
      "native_function_count": 57,
      "native_function_table": "0x1473b1780",
      "native_table_first_row": {
        "handler": "0x143dab9d0",
        "name_string_ptr": "0x14739dd00"
      },
      "native_table_last_row": {
        "handler": "0x143db9a30",
        "name_string_ptr": "0x14738fb38"
      },
      "object_size": "0x178",
      "stub": "0x143d5b4c0",
      "stub_end": "0x143d5b5a1",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143d5b565"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "binder_call_site": "0x143da7012",
      "cache_global": "0x148aba898",
      "callback": "0x143da6fe0",
      "callback_bounds": {
        "end": "0x143da701c",
        "insn_count": 13,
        "start": "0x143da6fe0"
      },
      "class": "UPanelWidget",
      "class_name_string": {
        "address": "0x1473a8920",
        "wide_text": "PanelWidget"
      },
      "flags": "0x10000001",
      "module_string": "0x14736ca50",
      "native_function_count": 10,
      "native_function_table": "0x1473a8880",
      "native_table_first_row": {
        "handler": "0x143da91a0",
        "name_string_ptr": "0x14738c880"
      },
      "native_table_last_row": {
        "handler": "0x143daf200",
        "name_string_ptr": "0x147391600"
      },
      "object_size": "0x190",
      "stub": "0x143d62ad0",
      "stub_end": "0x143d62bb1",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143d62b75"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "cache_global": "0x148abc1b8",
      "callback": null,
      "class": "UWidgetTree",
      "class_name_string": {
        "address": "0x1473ca8b8",
        "wide_text": "WidgetTree"
      },
      "flags": "0x10000000",
      "module_string": "0x14736ca50",
      "native_function_count": 0,
      "native_function_table": null,
      "object_size": "0x88",
      "stub": "0x143dba210",
      "stub_end": "0x143dba2e6",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143dba2aa"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "cache_global": "0x148abc188",
      "callback": null,
      "class": "UWidgetBlueprintGeneratedClass",
      "class_name_string": {
        "address": "0x1473cad30",
        "wide_text": "WidgetBlueprintGeneratedClass"
      },
      "flags": "0x10000000",
      "module_string": "0x14736ca50",
      "native_function_count": 0,
      "native_function_table": null,
      "object_size": "0x3e0",
      "stub": "0x143dbb8f0",
      "stub_end": "0x143dbb9cd",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143dbb991"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "binder_call_site": "0x143ddf482",
      "cache_global": "0x148abc200",
      "callback": "0x143ddf450",
      "callback_bounds": {
        "end": "0x143ddf48c",
        "insn_count": 13,
        "start": "0x143ddf450"
      },
      "class": "UWidgetBlueprintLibrary",
      "class_name_string": {
        "address": "0x1473cb0d0",
        "wide_text": "WidgetBlueprintLibrary"
      },
      "flags": "0x10000000",
      "module_string": "0x14736ca50",
      "native_function_count": 54,
      "native_function_table": "0x1473cad70",
      "native_table_first_row": {
        "handler": "0x143de0fc0",
        "name_string_ptr": "0x1473b4428"
      },
      "native_table_last_row": {
        "handler": "0x143dedb70",
        "name_string_ptr": "0x1473c1bd0"
      },
      "object_size": "0x28",
      "stub": "0x143dbb0a0",
      "stub_end": "0x143dbb181",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143dbb145"
    },
    {
      "alignment": 8,
      "alt_register_call_target": "0x1414edc40",
      "binder_call_site": "0x143d494e2",
      "cache_global": "0x148ab98b0",
      "callback": "0x143d494b0",
      "callback_bounds": {
        "end": "0x143d494ec",
        "insn_count": 13,
        "start": "0x143d494b0"
      },
      "class": "UCanvasPanelSlot",
      "class_name_string": {
        "address": "0x147382fe0",
        "wide_text": "CanvasPanelSlot"
      },
      "flags": "0x10000000",
      "module_string": "0x14736ca50",
      "native_function_count": 18,
      "native_function_table": "0x147382ec0",
      "native_table_first_row": {
        "handler": "0x143d50980",
        "name_string_ptr": "0x14736e378"
      },
      "native_table_last_row": {
        "handler": "0x143d59370",
        "name_string_ptr": "0x147371298"
      },
      "object_size": "0x88",
      "stub": "0x143ce0180",
      "stub_end": "0x143ce0261",
      "wrapper": "0x1413ec640",
      "wrapper_call_site": "0x143ce0225"
    }
  ],
  "module": "/Script/UMG",
  "module_string_address": "0x14736ca50",
  "native_binder": "0x1413eff20",
  "native_function_tables": [
    {
      "callback": "0x143ddf410",
      "class": "UUserWidget",
      "count": 67,
      "first_handler": "0x143de0710",
      "last_handler": "0x143dedcc0",
      "table": "0x1473ca430"
    },
    {
      "callback": "0x143da76e0",
      "class": "UWidget",
      "count": 57,
      "first_handler": "0x143dab9d0",
      "last_handler": "0x143db9a30",
      "table": "0x1473b1780"
    },
    {
      "callback": "0x143da6fe0",
      "class": "UPanelWidget",
      "count": 10,
      "first_handler": "0x143da91a0",
      "last_handler": "0x143daf200",
      "table": "0x1473a8880"
    },
    {
      "callback": "0x143ddf450",
      "class": "UWidgetBlueprintLibrary",
      "count": 54,
      "first_handler": "0x143de0fc0",
      "last_handler": "0x143dedb70",
      "table": "0x1473cad70"
    },
    {
      "callback": "0x143d494b0",
      "class": "UCanvasPanelSlot",
      "count": 18,
      "first_handler": "0x143d50980",
      "last_handler": "0x143d59370",
      "table": "0x147382ec0"
    }
  ],
  "registration_wrapper": "0x1413ec640"
}
```

#### Ghidra pseudocode excerpts

**`userwidget_init_callback`** — target `userwidget_init_cb` at `0x143ddf410`. UUserWidget init callback calls registration stub 0x143dbe0a0 then binds 0x43 native functions from table 0x1473ca430. _Origin: Ghidra 12.2 decompile target userwidget_init_cb (0x143ddf410); regenerate with tools/rev/ghidra_targets.tsv._

```c
void FUN_143ddf410(void)

{
  undefined8 uVar1;
  undefined *puStack_18;
  undefined4 uStack_10;
  
  uVar1 = FUN_143dbe0a0(0);
  puStack_18 = &UNK_1473ca430;
  uStack_10 = 0x43;
  FUN_1413eff20(uVar1,&puStack_18);
  return;
}
```

## Reproducing from the original executable

The original executable is never committed. Fetch it into the fleet cache with `python bin\ps4-fetch.py ensure` (workspace root, outside `repo/`); the extracted path is `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

### Pinned toolchain

| Tool | Version | Size (bytes) | SHA-256 | Source |
| --- | --- | ---: | --- | --- |
| Python | 3.12.10 | — | — | system interpreter |
| capstone (pip) | 5.0.7 | — | — | PyPI |
| pefile (pip) | 2024.8.26 | — | — | PyPI |
| Eclipse Temurin JDK 25.0.5.1+2 (x64 Windows) | 25.0.5.1+2 | 141,295,462 | `849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b` | https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip |
| Ghidra 12.2 PUBLIC 20261016 | 12.2 PUBLIC 20261016 | 569,712,708 | `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` | https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip |

REA / radare2 are not required by this map: the reproducible extraction path is Ghidra 12.2 headless (`DecompileAnchors.java`) plus pefile/capstone byte-level assertions, so no REA or r2 invocation is claimed as run for p37.

Install the Python packages and (once) the pinned Java/Ghidra archives:

```powershell
python -m pip install capstone==5.0.7 pefile==2024.8.26
```

### One-command reproduction

From the repository root on Windows, `tools/rev/p37_reproduce.ps1` downloads and SHA-256-verifies the pinned JDK/Ghidra archives into `C:\dgps4-cache\rev-tools` (if absent), imports the shipping executable into a temporary Ghidra project with `-noanalysis`, runs `DecompileAnchors.java` over all 58 targets in `tools/rev/ghidra_targets.tsv`, regenerates `tools/rev/pseudocode_excerpts.json`, regenerates/checks `analysis/rev/ue_runtime_anchors.json`, and regenerates/checks this document:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\rev\p37_reproduce.ps1
```

### Exact individual commands (tested on the p37 owner RDP)

```powershell
$env:JAVA_HOME = 'C:\dgps4-cache\rev-tools\jdk-25.0.5.1+2'
$env:GHIDRA_HEADLESS_MAXMEM = '8G'
$work = 'C:\dgps4-cache\rev-work\p37'
New-Item -ItemType Directory -Force "$work\ghidra_proj","$work\ghidra_out" | Out-Null

& 'C:\dgps4-cache\rev-tools\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat' "$work\ghidra_proj" dg_p37 `
    -import 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe' `
    -noanalysis `
    -scriptPath "$PWD\tools\rev\p37_ghidra" `
    -postScript DecompileAnchors.java "$PWD\tools\rev\ghidra_targets.tsv" "$work\ghidra_out" `
    -deleteProject

python -X utf8 tools\rev\p37_extract_pseudocode_excerpts.py --ghidra-dir "$work\ghidra_out" --out tools\rev\pseudocode_excerpts.json
python -X utf8 tools\rev\ue_runtime_anchors.py
python -X utf8 tools\rev\ue_runtime_anchors.py --check
python -X utf8 tools\rev\p37_build_anchor_doc.py
python -X utf8 tools\rev\p37_build_anchor_doc.py --check
```

Observed results of that reproduction on 2026-12-30:

- `DecompileAnchors.java` reported `DecompileAnchors done: 58`; all 58 manifest rows are `ok`.
- `p37_extract_pseudocode_excerpts.py` wrote 31 excerpts from 58 decompile files; the regenerated `tools/rev/pseudocode_excerpts.json` is byte-identical to the committed file (sha256 `2c6b6a8f9df34b890b9c739e8c9c2b5b66f1d89aa69618f21bcbb8026e2b13c4`).
- `ue_runtime_anchors.py` wrote 154,057 bytes (sha256 `8f14fe793a2f12c6a3e0cc80325a75e085d828f84f3a7f7e5cd27d64d4653e7f`) with anchors=13 functions=50 claims=43 excerpts=31 checks=2026; `--check` reported the committed JSON byte-identical.
- No original executable, decompile dump, or Ghidra project is committed to git.

## Confidence and limitations

- **Confirmed** anchors are backed by direct PE byte/instruction/table checks and matching Ghidra 12.2 pseudocode. **Probable** (`gnatives_script_vm`) additionally requires runtime confirmation that the static-initializer stubs populate the GNatives table; the exact next probe is recorded in the claim `p37.gnatives_script_vm.effective-handler-map`.
- Evidence is static only. Runtime behavior (calling convention details, actual handler slots after startup, UMG construction order) is not executed here and must be validated by the consuming tasks (p09/p38 EventScript VM, p10/p44 UI/UMG, p01 index).
- `ProcessEvent` 0x1414cf160 and `UFunction::Invoke` 0x1413ee620 were independently cross-checked by p01 (agent-5) against the same shipping executable.
- The UnrealNames range 0x141304920–0x141307e36 is hardcoded FName registration (`UnrealNames.cpp`, `FNamePool.DuplicateHardcodedName`, `ExecuteUbergraph` at 0x146963e80), not Blueprint dispatch; this corrects earlier tentative labeling.
- The original executable path string embedded in `docs` is the canonical fleet cache path only; `analysis/rev/ue_runtime_anchors.json` contains no host paths.

## Handoff notes

- **p01 / agent-5 (decompile index):** consume `analysis/rev/ue_runtime_anchors.json` anchors and `tools/rev/ue_runtime_anchors.py` checks; ProcessEvent/Invoke cross-check already reconciled.
- **p09 / p38 (EventScript VM):** `gnatives_script_vm` contains the GNatives table at 0x148650550, default handler 0x1414bfa10 and the decoded opcode→handler map (with the probable effective-table caveat); `fframe_construction`/`ufunction_invoke` cover FFrame layout and script/native dispatch.
- **p10 / p44 (UI/UMG):** `umg_widget_base_classes` lists the seven `/Script/UMG` base registration stubs, sizes/flags and the five native function tables (67/57/10/54/18 rows).
- **p76 / agent-60 (evidence ledger):** top-level schema is `dgps4.ue-runtime-anchors.v1`; each anchor has `id`, `category`, `address`, `rva`, `confidence`, `evidence[]` `{kind,address,detail}` and `claims[]` `{id,statement,confidence,status,evidence[],notes?,next_probe?}`; per-anchor `claims` list evidence as hex address strings and attach pseudocode excerpts by id.

