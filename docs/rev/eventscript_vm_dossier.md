# EventScript VM and Command Dispatch Dossier (p38)

Task: **p38 - RE squad: EventScript VM and command dispatch decompilation dossier**  
Owner: agent-7  
Branch: `agent-7/p38`  
Date: 2026-12-30  
Source of truth: original shipping executable `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (UE 5.8), sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151393064 bytes, image base `0x140000000`.  
Machine-readable companion: `analysis/rev/eventscript_vm_functions.json` (schema `dgps4.eventscript_vm_functions/1`, sha256 `133ef358bcb201cd04e447fd3ce2d0f476ec4ceaedfdcc2ef7f55b2eac1a2d99`).

## Summary

- **VM entry/loop/dispatch mapped and decompiled.** The run entry is `0x14448af30` (Start), the run loop `0x144488b70` (loop/reentrancy guard), the single-step scheduler `0x14448b2d0` (Pump), the command dispatcher/listener notifier `0x144489b50`, completion/jump handling `0x14448a1d0` (post_exec) + `0x144488c50` (jump execution/frame relocation), and frame push/wait/async helpers `0x144486e60`, `0x144486710`, `0x144486980`. 39 VM core functions are catalogued with exact VAs, sizes, roles, and decompile/disassembly evidence.
- **All 255 known native EventScript command and condition classes are mapped to handler functions**: 202 commands (189 BCS + 13 CBS) and 53 conditions (46 BCS + 7 CBS), resolving to **242 unique handler VAs** across **10 shared-handler groups** (10 command groups; no shared condition handlers).
- **Vtable contract recovered.** BCS command vtables normally carry 9 method slots (84..92 at `+0x2a0..+0x2e0`); `BCS_ChobiCommand_VoiceSyncDialogue` is the one BCS exception with 8 method slots and inline UTF-16 `BCS_...` at slot 92 (`+0x2e0`). CBS command vtables carry 8 method slots (84..91 at `+0x2a0..+0x2d8`) followed by inline UTF-16 `CBS_...` at slot 92 (`+0x2e0`). All 53 condition vtables carry slot 84 native evaluate (`+0x2a0`) and slot 85 helper `0x1444870e0` (`+0x2a8`); 35/53 end with inline UTF-16 class name at slot 86 (`+0x2b0`: 28 BCS `BCS_...`, 7 CBS `CBS_...`), while 18 BCS conditions have an extra zero qword at slot 86 and inline `BCS_...` at slot 87 (`+0x2b8`). Slot 84 (`+0x2a0`) is the native Execute/evaluate entry called directly by the pump/condition evaluator when the UFunction flag is native. Base BCS vtable `0x14785dfa8`, base CBS vtable `0x147562518`.
- **Exercised CBS built-ins decompiled and annotated**: CallFunction (ProcessEvent dispatch with argument validation), Case/Weight, If, Switch + case matcher, Jump + jump_register + jump handler, Random (weighted candidate selection), RunScript (asset resolve/recursion/depth checks/frame push), Wait (timer world callback), and the 7 CBS conditions. Comment/Label/Log are the 3-byte leaf `0x144480680` returning false.
- **Cross-reference with schema and the 126 decoded scripts completed.** `event_command_schema.json` covers 210/255 native event classes (169 commands, 41 conditions). 45 native classes (33 commands + 12 conditions) are absent from the schema; **all 45 have 0 decoded exports** in the 126 shipped scripts (unused/dead in shipped data). 6547 decoded exports total (126 assets): 6037 on mapped commands, 367 on mapped conditions, 17 on 4 Blueprint-unknown commands, 126 roots (`CBS_ScriptAsset`).
- **RunScript cross-check**: 153 RunScript exports; every target resolves to one of the 126 decoded assets except one reference to `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` from `CS_Serach_ConfirmFinishSearch` export 44 (matches p54 missing-target finding).
- **Unknowns listed with next probes** (Section 12 and `unknowns[]` in JSON): 4 cooked Blueprint command classes with no native handler (p09 resolved 6 BP packages via CUE4Parse Kismet bytecode); 45 uncalled native classes lacking schema; the missing `CS_EVENT_060_00` RunScript target; condition jmp target `0x144d9cac0` (capstone-disassembled, not yet Ghidra-decompiled); p09/p54 vtable reconciliation (resolved: 255/255 exact-map match on vtable/execute/slot84); CBS ctor defaults (independently confirmed) and schema/reflection gaps for CBS condition properties; accessor subobject identities; long-tail BCS handler line-by-line semantics.

## 1. Source, Method, Reproducibility

- **Binary**: original extracted game exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`; sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; 151393064 bytes; PE image base `0x140000000`.
- **Static analysis tooling**: Ghidra `12.2_PUBLIC` headless (`support/analyzeHeadless.bat`) with JDK 25 (`C:\tools\jdk25\jdk-25.0.5.1+2`) on local project `work/p38/ghidra/proj38`. All addresses are RVA-based virtual addresses (VA) in the shipped image.
- **Function creation/decompilation**: custom Ghidra script `work/p38/DecompileTargets.java` creates functions at exact requested VAs and writes one decompiled `.c` file per target with a header (`key`, `name`, `requested`, `entry`, `range`, `note`). Runnable commands:

```powershell
$env:JAVA_HOME='C:\tools\jdk25\jdk-25.0.5.1+2'
& 'C:\tools\ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat' C:\dgps4-a7\work\p38\ghidra proj38 `
  -process 'PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe' -noanalysis -scriptPath C:\dgps4-a7\work\p38 `
  -postScript DecompileTargets.java C:\dgps4-a7\work\p38\decomp_handlers C:\dgps4-a7\work\p38\targets_handlers.tsv
```

- **Decompile output sets**: `decomp_handlers/` 242 handler files (242/242 OK; 15/15 requested helper targets OK in `decomp_helpers/`), `decomp_vm/` 45 files + `decomp_test/` 5 files (VM core, pump, start, cond_wrap, wait execute). Handler decompile uses `-noanalysis` and targeted function creation so it ran in minutes rather than a full auto-analysis.
- **Pdata size inventory**: `work/p38/pe.py` parses PE exception directory (`.pdata`) and computes `func_bounds(va)` and `func_bounds_merged(va)` (start + end of contiguous pdata fragment chain). Command/condition sizes in this dossier use the intact pdata start plus contiguous fragment group end; two groups that accidentally include a separately decompiled neighbouring function are overridden to exact pdata chunks (`0x144486700` 16 B, `0x144d69000` 304 B), and 5 functions without pdata entries use explicit leaf disassembly sizes (3-6 B: `0x144480680`, `0x14448f650`, `0x144d90f80`, `0x144d914a0`, `0x144479830`). `handler_summaries.json` `approx_span` (reachable instruction flow) was not used for sizes because it overflows across flow-adjacent blocks for cond handlers.
- **Class/vtable extraction**: `class_vtables.json` (284 classes/ctors/vtables/registration functions) was built by scanning PE data for vtable anchors & method arrays, validating 255 event classes (189 BCS commands, 13 CBS commands, 46 BCS conditions, 7 CBS conditions) plus base classes, and cross-checking `slot84` against class vtables. `class_blocks.json` aggregates 352 vtable blocks.
- **Cross-reference inputs**: `analysis/gameplay/event_command_schema.json` (sha256 `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`), `analysis/gameplay/event_command_handlers.json` (sha256 `f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691`), `analysis/gameplay/event_scripts_decoded.json` (sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).
- **Builder scripts**: `work/p38/mk_handlers.py` (class -> handler index), `summarize_handlers.py`, `inventory.py` (size inventory), `build_deliverable.py` (JSON), `build_dossier.py` (this document).

## 2. VM Architecture

The EventScript VM is an object-oriented command interpreter, not a bytecode VM: a `CBS_ScriptAsset` owns a command object graph, and the runtime executes command objects through virtual method slot 84 (`+0x2a0`). Each script run is a VM context with a **frame stack** (each frame holds a reference to an array of runtime command objects and a cursor index) plus an **async callback stack** (LIFO resumption entries). Control-flow commands (If/Switch/Case/Weight/Random/RunScript) push a child frame pointing at a property command array; Jump unwinds frames in the jump handler.

### 2.1 Execution lifecycle

```text
Start(ctx, asset, owner)                                  0x14448af30
  -> start_check(ctx, param3, resolved)                   0x1444898a0  (gates + init, gen++, state=1)
  -> clone asset command array -> runtime command objs    ctx+0x88 (0x14447d290 / 0x1414efa90)
  -> push initial frame (0x30B entries)                   ctx+0xf0 via 0x1444882e0
  -> detach ctx from host registry                        0x14448cc40
  -> notify start listeners (reverse order, vt+0x50)     ctx+0x28
  -> loop(ctx)                                            0x144488b70
       while state==1: pump(ctx)                         0x14448b2d0
         if callbacks stack non-empty: pop callback, invoke vt+0x50
         if frames stack empty: stop_run(ctx, 0)           0x14448a2f0  (state=4)
         else top frame -> next command from resolved array (cursor frame+0x10)
           ctx+0xc8=cmd; seq=++ctx+0x118; cmd+0x40=gen; cmd+0x44=seq; cmd+0x48=index; cmd+0x4c=0
           cmd_init(cmd)                                  0x144486310
           ctx+0x133=0; dispatch enter listeners          0x144489b50 (ctx+0x40, ctx, cmd)
           result = cmd->vtable[slot84](cmd)              vt + 0x2a0
           if result == false: post_exec(ctx,cmd,gen,seq) 0x14448a1d0
                cmd+0x4c=1; cmd_init; ctx+0xc8=0; state=1
                dispatch leave listeners (ctx+0x58)
                if ctx+0xb8 (jump target): jump_handler(ctx, gen)   0x144488c50
           if result == true: state = (ctx+0x133==0) ? 2 : 1  (waiting vs nested frame pushed)
Wait/callback: wait_helper(cmd,delay) 0x144486710 registers timer callback -> async_cb(cmd) 0x144486980
  async_cb validates gen/seq/current cmd/state, cmd+0x4c=1, state=1, post_exec, loop(ctx)
Abort: native_abort(ctx) 0x144480ec0 bumps gen, state=3, invokes slot85 (+0x2a8) on active cmds, stop_run
```

Key verified detail: the pump treats slot84 `false` as **command completed synchronously** (runs post_exec), while `true` means **yielded** (wait for callback if no nested frame, or continue active if nested_run set `ctx+0x133=1`). Wait/CBS control-flow handlers therefore return 1 after scheduling a wait or pushing a child frame, while Comment/Label/Log (`0x144480680`) return 0 so they advance immediately. Jump returns 0 after registering `ctx+0xb8`, so post_exec immediately invokes the jump handler.

### 2.2 Context layout (verified offsets)

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 0x00 | 16 | base/UObject | UObject header/base (not inspected in this pass; ctx is a UObject-derived ScriptInstance) |
| 0x28 | 12 | start_listeners | Array {ptr,count,cap} of 0x10B listener entries invoked at Start (reverse order, vtable+0x50) |
| 0x3c | 4 | run_depth | Incremented on each Start |
| 0x40 | 12 | enter_listeners | Array of 0x10B entries dispatched when a command starts (vtable+0x50) |
| 0x58 | 12 | leave_listeners | Array of 0x10B entries dispatched when a command finishes (post_exec) |
| 0x88 | 12 | runtime_commands | Root runtime command instances copied from asset command array |
| 0x98 | 12 | runtime_commands_2 | Second runtime command array {ptr +0x98, count +0xa0, cap +0xa4}; start_check resets its count (+0xa0) to 0 and reallocates if capacity is negative |
| 0xb8 | 8 | jump_target | Pending Jump target command set by jump_register 0x14448aa80 and consumed by 0x144488c50 |
| 0xc0 | 8 | context_object | Context/owner object (param2 of start_check); returned by native_getcontext |
| 0xc8 | 8 | current_command | Currently executing command; cleared in post_exec/stop_run |
| 0xd0 | 8 | source_asset | Weakptr to running script asset |
| 0xd8 | 8 | start_param3 | Weakptr stored from Start param3 |
| 0xe0 | 8 | resolved_obj | Weakptr resolved at start_check |
| 0xe8 | 8 | host_weakptr | Weakptr to host/owner object (its +0x60/+0x64 and +0x18d byte gate start_check) |
| 0xf0 | 12 | frames | Frame stack, entry size 0x30; frame stores array ptr/count and cursor index at +0x10 |
| 0x100 | 12 | callbacks | Async callback stack, entry size 0x20 |
| 0x110 | 1 | state | 0 idle, 1 active, 2 waiting, 3 aborted/stopping, 4 stopped |
| 0x114 | 4 | generation | Incremented at start_check and abort; stale checks compare this |
| 0x118 | 4 | sequence | Incremented for each command dispatched; stored cmd+0x44 |
| 0x11c | 4 | asset_field_38 | Copied from asset+0x38 by Start |
| 0x120 | 8 | asset_field_78 | Copied from asset+0x78 by Start |
| 0x128 | 4 | jump_depth | Jump/nesting counter; reset by async_cb when ctx+0x131==0; incremented in jump handler |
| 0x12c | 4 | host_float_858 | Value copied from host object +0x858 (read as double in start_check, stored as float) |
| 0x130 | 1 | flag_130 | Zeroed by start_check |
| 0x131 | 1 | loop_running | Reentrancy guard set by loop |
| 0x132 | 1 | reentry_requested | Set when loop is re-entered while running |
| 0x133 | 1 | nested_frame_pushed | Set by nested_run; pump sets state=2 if 0 (waiting) else state=1 (active) |
| 0x134 | 1 | stop_latched | Set by stop_run (and word +0x134 set on stop) |
| 0x135 | 1 | aborting | When set wait_helper forces delay 0 |

### 2.3 Command runtime fields

| Offset | Field | Meaning |
|---|---|---|
| 0x28 | context_weakptr | Resolved during pump to validate host ownership |
| 0x30 | ctx_weakptr | Weakptr to VM context; resolved by 0x141504aa0 |
| 0x38 | wait_handle/weakptr | World timer weakptr or target weakptr while waiting |
| 0x40 | generation | Copied from ctx+0x114 at dispatch; validated in post_exec/async_cb |
| 0x44 | sequence | Copied from ctx+0x118 at dispatch |
| 0x48 | frame_index | Index of command in frame array |
| 0x4c | command_finished | 0 running, 1 finished (set by post_exec; checked by async_cb) |
| 0x4d | wait_flag | Set by wait_helper; cleared by cmd reset 0x144486310 |
| 0x50 | timer_handle_1 | World timer handle |
| 0x58 | timer_handle_2 | Timer-object handle (slot46 path) |
| 0x68 | handle_3 | Released by cmd reset along with +0x70/+0x78 |

### 2.4 Execution states (`ctx+0x110`)

| Value | State | Notes |
|---|---|---|
| 0 | idle | Initial state after stop/cleanup; required by start_check |
| 1 | active | Loop pumps commands while state==1 |
| 2 | waiting / async-suspended | Set when Execute returned true without pushing a nested frame (e.g. Wait) |
| 3 | aborting / stopping | Set by native_abort; jump/post_exec bail out on 3 or 4 |
| 4 | stopped | Set by stop_run 0x14448a2f0 |

## 3. Vtable Contract

- Base BCS command vtable: `0x14785dfa8`; base CBS command/condition vtable: `0x147562518`.
- Slot 84 is at vtable offset `0x2a0`, slot 85 `0x2a8`, slot 86 `0x2b0`, slot 87 `0x2b8`, slot 88 `0x2c0`, slot 89 `0x2c8`, slot 90 `0x2d0`, slot 91 `0x2d8`, slot 92 `0x2e0`.
- BCS command vtables: 188/189 have 9 method slots (84..92); `BCS_ChobiCommand_VoiceSyncDialogue` has 8 method slots and inline UTF-16LE `BCS_...` at slot 92 (`+0x2e0`, qword 0x5f005300430042). CBS command vtables: 8 method slots (84..91) then inline UTF-16LE `CBS_...` at slot 92 (`+0x2e0`, qword 0x5f005300420043, bytes 43 00 42 00 53 00 5f 00). All 53 condition vtables: slot 84 native evaluate, slot 85 helper `0x1444870e0` (`+0x2a8`); 35/53 have inline UTF-16LE class name at slot 86 (`+0x2b0`: 28 BCS `BCS_...` qword 0x5f005300430042, 7 CBS `CBS_...` qword 0x5f005300420043); 18 BCS conditions have an extra zero qword at slot 86 (`+0x2b0`) and inline `BCS_...` at slot 87 (`+0x2b8`). Each `conditions[].vtable_name_slot` records 86 or 87. `commands[].slots` stores raw first 9 qwords for BCS commands and first 8 for CBS commands; `conditions[]` omits raw slots.
- Leaf helpers: `0x1444862d0` (13 B: `xor eax,eax; mov [rdx],rax; mov [rdx+8],rax; mov rax,rdx; ret`; zeroes a 16-byte caller struct at rdx and returns rdx), `0x144480680` (3 B `xor al,al; ret` = false), `0x144479830` (3 B `ret 0`), `0x144486b30` (debug FString builder), `0x144486d60` (15 B: reads `byte [rcx+0x4d]`, zeroes `xmm1` if unset, jumps to `wait_helper 0x144486710`).
- Slot 90 overrides: `CBS_Command_Jump` uses `0x14448e480` (122 B; formats debug string `JUMP %s` from the command array at cmd+0x80 via `0x1413126a0` and `0x1411756b0`; verified by disassembly); 5 BCS command classes use `0x144d7c100`; other CBS classes use their own subclass overrides (see 3.2 histogram).

### 3.1 Slot map

| Family | Slot | Vtable offset | Contract |
|---|---|---|---|
| BCS | 84 | 0x2a0 | Execute(cmd) |
| BCS | 85 | 0x2a8 | OnAbort/reset override (base 0x144d563a0; 44 distinct values) |
| BCS | 86 | 0x2b0 | resume_if_waiting (base 0x144486d60; 14 distinct values) |
| BCS | 87 | 0x2b8 | predicate_false (0x144480680) |
| BCS | 88 | 0x2c0 | noop_ret0 (0x144479830) |
| BCS | 89 | 0x2c8 | debug_string (0x144486b30) |
| BCS | 90 | 0x2d0 | struct_zero (base 0x1444862d0; 5 BCS classes override with 0x144d7c100) |
| BCS | 91 | 0x2d8 | predicate_false (0x144480680) |
| BCS | 92 | 0x2e0 | finish hook (base 0x144d56700; 30 distinct values) |
| CBS | 84 | 0x2a0 | Execute(cmd) |
| CBS | 85 | 0x2a8 | reset thunk (base 0x1444862c0 -> 0x144486310; 2 classes override with 0x14448e620) |
| CBS | 86 | 0x2b0 | resume_if_waiting (0x144486d60) |
| CBS | 87 | 0x2b8 | predicate_false (base 0x144480680; 2 overrides) |
| CBS | 88 | 0x2c0 | noop_ret0 (0x144479830) |
| CBS | 89 | 0x2c8 | debug_string (0x144486b30) |
| CBS | 90 | 0x2d0 | struct_zero (base 0x1444862d0; CBS_Command_Jump overrides with 0x14448e480, 2 others override) |
| CBS | 91 | 0x2d8 | predicate_false (base 0x144480680; 1 override 0x14448e1c0) |

### 3.2 Raw slot histogram (commands: slots 84..92 BCS / 84..91 CBS; all 202 command classes)

| Family | Slot | Distinct values | Top values (VA x count) |
|---|---|---|---|
| BCS | 84 | 180 | 0x144d7c790 x3, 0x144d6a3b0 x3, 0x144d7b470 x2, 0x144d69520 x2, 0x144d86f30 x2, 0x144d69160 x2, 0x144d8cbb0 x2, 0x144d72190 x1 |
| BCS | 85 | 44 | 0x144d563a0 x117, 0x144d65270 x18, 0x144d7c000 x5, 0x144d6fb80 x3, 0x144d6a180 x3, 0x144d69430 x2, 0x144d86e80 x2, 0x144d8b760 x2 |
| BCS | 86 | 14 | 0x144486d60 x171, 0x144d7dd20 x5, 0x144479830 x2, 0x144d7b070 x1, 0x144d7b930 x1, 0x144d66550 x1, 0x144d7edc0 x1, 0x144d7fed0 x1 |
| BCS | 87 | 1 | 0x144480680 x189 |
| BCS | 88 | 1 | 0x144479830 x189 |
| BCS | 89 | 1 | 0x144486b30 x189 |
| BCS | 90 | 2 | 0x1444862d0 x184, 0x144d7c100 x5 |
| BCS | 91 | 1 | 0x144480680 x189 |
| BCS | 92 | 30 | 0x144d56700 x132, 0x144d65560 x22, 0x144d70280 x3, 0x144d6a6e0 x3, 0x144ccbaa0 x2, 0x144d8bcd0 x2, 0x144d8cfb0 x2, 0x144d7b550 x1 |
| CBS | 84 | 10 | 0x144480680 x3, 0x14448e150 x2, 0x14448da90 x1, 0x144486700 x1, 0x14448e340 x1, 0x14448e4d0 x1, 0x14448e6b0 x1, 0x14448eb60 x1 |
| CBS | 85 | 2 | 0x1444862c0 x11, 0x14448e620 x2 |
| CBS | 86 | 1 | 0x144486d60 x13 |
| CBS | 87 | 3 | 0x144480680 x11, 0x14448e670 x1, 0x14448f030 x1 |
| CBS | 88 | 1 | 0x144479830 x13 |
| CBS | 89 | 1 | 0x144486b30 x13 |
| CBS | 90 | 4 | 0x1444862d0 x10, 0x14448e480 x1, 0x14448e540 x1, 0x14448eae0 x1 |
| CBS | 91 | 2 | 0x144480680 x12, 0x14448e1c0 x1 |

Note: BCS slot 92 is a code method (finish hook) for 188/189 BCS commands and inline `BCS_` name qword `0x5f005300430042` for `BCS_ChobiCommand_VoiceSyncDialogue`; CBS slot 92 is not included in `commands[].slots` because it is the inline `CBS_` name.

## 4. VM Core Function Map

| ID | Role | VA | Size (B) | Evidence file |
|---|---|---|---|---|
| start | VM start entry (Start) | `0x14448af30` | 918 | decomp_test/start.c |
| start_check | Start precondition + context init | `0x1444898a0` | 683 | decomp_vm/start_check.c |
| pump | Pump: single VM step / scheduler | `0x14448b2d0` | 1960 | decomp_test/pump.c |
| loop | Run loop with reentrancy guard | `0x144488b70` | 210 | decomp_vm/loop.c |
| jump_handler | Jump execution / frame relocation | `0x144488c50` | 3144 | decomp_vm/vm_main.c |
| listener_dispatch | Listener array dispatch (start/enter/leave) | `0x144489b50` | 1660 | decomp_vm/dispatch.c |
| post_exec | Post-execute: finish command + honour jump | `0x14448a1d0` | 282 | decomp_vm/post_exec.c |
| stop_run | Stop run and release stacks | `0x14448a2f0` | 701 | decomp_vm/stop_run.c |
| nested_run | Push child frame for property command array | `0x14448a790` | 737 | decomp_vm/nested_run.c |
| jump_register | Register pending jump target | `0x14448aa80` | 115 | decomp_vm/jump_register.c |
| resolve_cmd_array | Resolve command array from frame/context | `0x14448ad50` | 374 | decomp_helpers/h_resolve_cmds.c |
| get_section_prop | Top frame section property getter | `0x14448a5b0` | 23 | decomp_helpers/h_section_prop.c |
| init_frame | Remove context from host frame registry | `0x14448cc40` | 546 | decomp_vm/init_frame.c |
| frame_push | Push nested frame and invoke nested_run | `0x144486e60` | 387 | decomp_vm/frame_push.c |
| wait_helper | Suspend command with timer/world callback | `0x144486710` | 623 | decomp_vm/wait_helper.c |
| async_cb | Async resume callback | `0x144486980` | 107 | decomp_vm/async_cb.c |
| cmd_init | Reset transient command fields / handles | `0x144486310` | 295 | decomp_vm/cmd_init.c |
| cmd_reset_thunk | CBS slot85 thunk -> 0x144486310 | `0x1444862c0` | 5 | decomp_vm/cmd_reset_thunk.c |
| slot90_base | Slot90 base helper: zero 16-byte struct at rdx | `0x1444862d0` | 13 | decomp_vm/cmd_v86_zero.c |
| slot86_resume | Slot86 helper: wait-flag resume | `0x144486d60` | 15 | decomp_vm/cmd_v86_d60.c |
| slot89_debugstr | Slot89 debug string builder | `0x144486b30` | 348 | decomp_vm/cmd_v89.c |
| slot87_false | Slot87/91 leaf: return false | `0x144480680` | 3 | decomp_vm/cmd_v87_false.c |
| slot88_ret0 | Slot88 leaf: return 0 | `0x144479830` | 3 | decomp_vm/cmd_v88_ret0.c |
| switch_case_match | Switch case condition-list matcher | `0x14448e290` | 163 | disassembly @ 0x14448e290 |
| jump_slot90_override | Jump slot90 override (debug dump) | `0x14448e480` | 122 | disassembly @ 0x14448e480 |
| cond_eval | Condition evaluation (native slot84 or ProcessEvent) | `0x144480730` | 107 | decomp_vm/cond_eval.c |
| cond_wrap | Condition eval + bNegate XOR | `0x144486ff0` | 79 | decomp_vm/cond_wrap.c |
| cond_array | AND evaluation of condition array | `0x1444afbb0` | 149 | decomp_vm/cond_array.c |
| cond_base | Condition debug message builder | `0x1444870e0` | 283 | decomp_vm/cond_base.c |
| native_abort | Native abort / teardown active commands | `0x144480ec0` | 26 | decomp_vm/native_abort.c |
| native_getcontext | Native getter: context object (ctx+0xc0) | `0x1444818e0` | 32 | decomp_vm/native_getcontext.c |
| native_getcurrentcmd | Native getter: current command (ctx+0xc8) | `0x144481a60` | 32 | decomp_vm/native_getcurrentcmd.c |
| native_getsectionprop | Native getter: forwards to 0x14448a5b0 | `0x144481a80` | 52 | decomp_vm/native_getsectionprop.c |
| native_getsourceasset | Native getter: source asset weakptr (ctx+0xd0) | `0x144481e20` | 51 | decomp_vm/native_getsourceasset.c |
| native_getsourcever | Native getter: source asset version (ctx+0x11c) | `0x144481e60` | 31 | decomp_vm/native_getsourcever.c |
| dialogue_helper | Native Dialogue UFunction helper | `0x1444807a0` | 91 | decomp_vm/dialogue_helper.c |
| asset_resolve | Resolve weak object/asset from command property | `0x144484390` | 5 | decomp_helpers/h_asset_resolve.c |
| compare_op | ECBS_CompareOp compare helper | `0x14448d300` | 35 | decomp_helpers/h_compare_op.c |
| runtime_class_lookup | Runtime command UClass lookup/registration | `0x14447d290` | 218 | decomp_helpers/h_cmd_factory.c |

Size basis for every VM core entry is recorded in `vm_core[].size_basis` in the JSON. No-pdata helper sizes observed in this pass: `0x14448a5b0` = 23 B (no pdata; leaf disassembly: 23 bytes ends at ret 0x14448a5e7); `0x1444862c0` = 5 B (no pdata; leaf disassembly: 5 bytes (jmp 0x144486310)); `0x1444862d0` = 13 B (no pdata; leaf disassembly: 13 bytes ends at ret 0x1444862dc); `0x144486d60` = 15 B (no pdata; leaf disassembly: 15 bytes ends at ret 0x144486d6e); `0x144480680` = 3 B (leaf disassembly: 3 bytes (xor al,al; ret)); `0x144479830` = 3 B (leaf disassembly: 3 bytes (ret 0)); `0x144480ec0` = 26 B (no pdata; leaf disassembly: 26 bytes ([rdx+0x20] increment thunk + jmp 0x1444886f0)); `0x1444818e0` = 32 B (no pdata; leaf disassembly: 32 bytes ends at ret 0x1444818ff); `0x144481a60` = 32 B (no pdata; leaf disassembly: 32 bytes ends at ret 0x144481a7f); `0x144481e60` = 31 B (no pdata; leaf disassembly: 31 bytes ends at ret 0x144481e7e); `0x144484390` = 5 B (no pdata; leaf disassembly: 5 bytes (jmp 0x144484570)); `0x14448d300` = 35 B (no pdata; leaf disassembly: 35 bytes ends at ret 0x14448d322).

## 5. VM Core Pseudocode Evidence

### 5.1 `start` - `0x14448af30` (918 B)

Role: VM start entry (Start).

VM start entry: resolves ctx+0xd8 weakptr or param3; calls start_check 0x1444898a0(ctx,param3,resolved); stores source asset weakptr ctx+0xd0; copies asset versions [asset+0x38] to ctx+0x11c and [asset+0x78] to ctx+0x120; clones asset command array [asset+0x28]/[asset+0x30] into runtime instances (0x14447d290 + 0x1414efa90) at ctx+0x88/+0x90; pushes initial 0x30B frame ctx+0xf0 via 0x1444882e0; calls 0x14448cc40(obj,ctx) on ctx+0xe8 weak object; increments ctx+0x3c; reverse-iterates start-listener array ctx+0x28 calling vtable+0x50(obj,ctx) and compacts stale entries; if generation unchanged and state not 3/4 calls loop 0x144488b70(ctx); returns 1.

```c
undefined8 FUN_14448af30(longlong param_1,longlong param_2,undefined8 param_3)

{
  int *piVar1;
  longlong *plVar2;
  uint uVar3;
  code *pcVar4;
  bool bVar5;
  char cVar6;
  int iVar7;
  int iVar8;
  undefined8 uVar9;
  longlong *plVar10;
  longlong lVar11;
  longlong lVar12;
  int iVar13;
  longlong *plVar14;
  int iVar15;
  longlong lVar16;
  longlong lStackX_10;
  
  if (param_2 != 0) {
    cVar6 = func_0x000141505fd0(param_1 + 0xd8);
    if (cVar6 == '\0') {
      uVar9 = param_3;
    }
    else {
      uVar9 = func_0x000141504aa0(param_1 + 0xd8);
    }
    cVar6 = FUN_1444898a0(param_1,param_3,uVar9);
    if (cVar6 != '\0') {
      iVar13 = 0;
/* ... truncated (162 body lines total; full decomp in work/p38/decomp_test/start.c) ... */
```

### 5.2 `start_check` - `0x1444898a0` (683 B)

Role: Start precondition + context init.

Start precondition and context init (683 bytes): rejects if state [+0x110]!=0, if weakptr ctx+0xe8 object has [+0x60]!=0 or [+0x64]>0, or if any resolved object byte [+0x18d]&8 is set. Then: sets weakptr ctx+0xe0 (resolved) when empty, increments generation +0x114, copies host+0x858 (read as double then cast to float) into ctx+0x12c, stores param2 at ctx+0xc0, stores param3 weakptr at ctx+0xd8, clears current command ctx+0xc8, resets runtime command array counts at ctx+0x90 and ctx+0xa0 (reallocating capacity if negative), clears jump target ctx+0xb8, destroys frame stack (ctx+0xf0/+0xf8, entry 0x30) and callback stack (ctx+0x100/+0x108, entry 0x20), zeroes bytes ctx+0x131..+0x134, dword ctx+0x128, byte ctx+0x130, qword ctx+0x120, and sets state ctx+0x110=1; returns 1.

```c
undefined8 FUN_1444898a0(longlong *param_1,longlong *param_2,longlong *param_3)

{
  int *piVar1;
  char cVar2;
  longlong lVar3;
  longlong *plVar4;
  double dVar5;
  longlong *plStackX_8;
  
  if ((char)param_1[0x22] != '\0') {
    return 0;
  }
  lVar3 = func_0x000141504aa0(param_1 + 0x1d);
  if (lVar3 != 0) {
    if (*(char *)(lVar3 + 0x60) != '\0') {
      return 0;
    }
    if (0 < *(int *)(lVar3 + 100)) {
      return 0;
    }
  }
  if (((((param_2 != (longlong *)0x0) &&
        (plVar4 = (longlong *)(**(code **)(*param_2 + 0x170))(param_2), plVar4 != (longlong *)0x0))
       || ((param_3 != (longlong *)0x0 &&
           (plVar4 = (longlong *)(**(code **)(*param_3 + 0x170))(param_3), plVar4 != (longlong *)0x0
           )))) ||
      (plVar4 = (longlong *)(**(code **)(*param_1 + 0x170))(param_1), plVar4 != (longlong *)0x0)) &&
     ((*(byte *)((longlong)plVar4 + 0x18d) & 8) != 0)) {
    return 0;
  }
  cVar2 = func_0x000141505fd0(param_1 + 0x1c);
/* ... truncated (102 body lines total; full decomp in work/p38/decomp_vm/start_check.c) ... */
```

### 5.3 `pump` - `0x14448b2d0` (1960 B)

Role: Pump: single VM step / scheduler.

Pump (single VM step): (a) if callbacks count (+0x108)>0 pops last 0x20B callback entry, restores current command/generation/sequence and state=2, invokes callback vtable+0x50; (b) if frames count (+0xf8)==0 calls stop_run 0x14448a2f0(ctx,0). Else reads top frame (+0xf0, count +0xf8), resolves command array via 0x14448ad50, takes frame cursor index +0x10; if index<count increments and fetches next cmd. For a command: resolves cmd+0x28 object, validates host ownership; sets ctx+0xc8=cmd, increments sequence ctx+0x118, writes cmd+0x40=gen, +0x44=seq, +0x48=index, +0x4c=0; calls cmd reset 0x144486310; ctx+0x133=0; dispatch enter listeners 0x144489b50(ctx+0x40,ctx,cmd); if valid calls slot84 Execute. If Execute returns false, calls post_exec 0x14448a1d0; if true sets state=(ctx+0x133==0)+1 (2=waiting, 1=active because nested frame queued). Frame exhausted pops frame/callback handling; empty stack stops run.

```c
ulonglong FUN_14448b2d0(longlong *param_1)

{
  int iVar1;
  uint uVar2;
  int iVar3;
  undefined8 *puVar4;
  undefined8 *puVar5;
  char cVar6;
  int iVar7;
  longlong *plVar8;
  ulonglong uVar9;
  longlong *plVar10;
  longlong lVar11;
  longlong *plVar12;
  undefined8 *puVar13;
  longlong lVar14;
  longlong *plStackX_8;
  undefined8 uStack_88;
  undefined8 uStack_80;
  undefined8 uStack_78;
  undefined8 *puStack_70;
  int iStack_68;
  char cStack_60;
  undefined8 uStack_58;
  undefined8 uStack_50;
  undefined4 uStack_48;
  undefined4 uStack_44;
  undefined8 *puStack_40;
  int iStack_38;
  undefined1 uStack_30;
  
/* ... truncated (316 body lines total; full decomp in work/p38/decomp_test/pump.c) ... */
```

### 5.4 `loop` - `0x144488b70` (210 B)

Role: Run loop with reentrancy guard.

Run loop: if ctx+0x131!=0 sets ctx+0x132=1 and returns (reentrancy guard); refcount-protects ctx; saves +0x131, sets 1; do { ctx+0x132=0; while state(+0x110)==1 call pump 0x14448b2d0; } while (ctx+0x132!=0 && state==1); restores +0x131 and releases ref.

```c
void FUN_144488b70(longlong param_1)

{
  undefined1 uVar1;
  uint uVar2;
  char cVar3;
  longlong *plVar4;
  longlong lVar5;
  
  if (*(char *)(param_1 + 0x131) != '\0') {
    *(undefined1 *)(param_1 + 0x132) = 1;
    return;
  }
  uVar2 = *(uint *)(param_1 + 0xc);
  if ((int)uVar2 < iRam000000014891bb08) {
    plVar4 = (longlong *)
             (*(longlong *)(lRam000000014891bb00 + (ulonglong)(uVar2 >> 0x10) * 8) +
             (ulonglong)(uVar2 & 0xffff) * 0x18);
  }
  else {
    plVar4 = (longlong *)0x0;
  }
  lVar5 = 0;
  if ((*plVar4 >> 0x20 & 0x10200000U) == 0) {
    FUN_141402360(param_1);
    lVar5 = param_1;
  }
  uVar1 = *(undefined1 *)(param_1 + 0x131);
  *(undefined1 *)(param_1 + 0x131) = 1;
  do {
    *(undefined1 *)(param_1 + 0x132) = 0;
    do {
/* ... truncated (44 body lines total; full decomp in work/p38/decomp_vm/loop.c) ... */
```

### 5.5 `post_exec` - `0x14448a1d0` (282 B)

Role: Post-execute: finish command + honour jump.

Post-execute: validates cmd/generation/sequence and cmd+0x40; sets cmd+0x4c=1; calls cmd reset 0x144486310; clears ctx+0xc8; state=1; dispatches leave listeners (ctx+0x58,ctx,cmd); if generation unchanged, state not 3/4, and (ctx+0xb8==0 or jump handler 0x144488c50(ctx,gen)!=0) returns 1 else 0.

```c
undefined8 FUN_14448a1d0(longlong param_1,longlong param_2,int param_3,int param_4)

{
  uint uVar1;
  char cVar2;
  longlong *plVar3;
  longlong lVar4;
  
  if ((((param_2 != 0) && (param_3 == *(int *)(param_1 + 0x114))) &&
      (param_4 == *(int *)(param_2 + 0x44))) && (*(int *)(param_2 + 0x40) == param_3)) {
    uVar1 = *(uint *)(param_2 + 0xc);
    if ((int)uVar1 < iRam000000014891bb08) {
      plVar3 = (longlong *)
               (*(longlong *)(lRam000000014891bb00 + (ulonglong)(uVar1 >> 0x10) * 8) +
               (ulonglong)(uVar1 & 0xffff) * 0x18);
    }
    else {
      plVar3 = (longlong *)0x0;
    }
    lVar4 = 0;
    if ((*plVar3 >> 0x20 & 0x10200000U) == 0) {
      FUN_141402360(param_2);
      lVar4 = param_2;
    }
    *(undefined1 *)(param_2 + 0x4c) = 1;
    FUN_144486310(param_2);
    *(undefined8 *)(param_1 + 200) = 0;
    *(undefined1 *)(param_1 + 0x110) = 1;
    FUN_144489b50(param_1 + 0x58,param_1,param_2);
    if (lVar4 != 0) {
      func_0x0001414d0a20(lVar4);
    }
/* ... truncated (42 body lines total; full decomp in work/p38/decomp_vm/post_exec.c) ... */
```

### 5.6 `jump_handler` - `0x144488c50` (3144 B)

Role: Jump execution / frame relocation.

Jump execution / frame relocation (called from post_exec when ctx+0xb8 set; 3144 bytes): consumes pending jump target, validates target/generation/state, walks target command chain, finds/derives root using FName SubCommands (0x147560120), increments nesting counter ctx+0x128 against configured limit, aborts via 0x1444886f0 if exceeded, otherwise unwinds frame/callback stacks to target frame and pushes 0x30B frames for target command subcommands via 0x144489c70, updates ctx frame count; helper 0x144488630 compacts callbacks.

```c
/* WARNING: Removing unreachable block (ram,0x0001444897d0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144488c50(longlong *param_1,int param_2)

{
  undefined8 **ppuVar1;
  uint uVar2;
  code *pcVar3;
  char cVar4;
  byte bVar5;
  byte bVar6;
  int iVar7;
  int iVar8;
  int iVar9;
  longlong *plVar10;
  longlong lVar11;
  longlong lVar12;
  undefined8 uVar13;
  longlong *plVar14;
  ulonglong uVar15;
  longlong *plVar16;
  longlong lVar17;
  longlong *plVar18;
  int iVar19;
  undefined8 *puVar20;
  undefined8 *puVar21;
  undefined1 *puVar22;
  longlong *plVar23;
  int iVar24;
  undefined1 auStack_138 [32];
  undefined8 **ppuStack_118;
/* ... truncated (533 body lines total; full decomp in work/p38/decomp_vm/vm_main.c) ... */
```

### 5.7 `listener_dispatch` - `0x144489b50` (1660 B)

Role: Listener array dispatch (start/enter/leave).

Listener dispatch: increments array lock/refcount at +0x14; reverse-iterates 0x10B entries invoking vtable+0x50(obj,a,b); clears lock; if any callback returned false compacts entries whose vtable+0x28() is true.

```c
void FUN_144489b50(longlong *param_1,undefined8 param_2,undefined8 param_3)

{
  longlong *plVar1;
  bool bVar2;
  char cVar3;
  int iVar4;
  longlong lVar5;
  int iVar6;
  longlong lVar7;
  int iVar8;
  
  *(int *)((longlong)param_1 + 0x14) = *(int *)((longlong)param_1 + 0x14) + 1;
  bVar2 = false;
  iVar4 = (int)param_1[1] + -1;
  lVar5 = (longlong)iVar4;
  if (-1 < iVar4) {
    lVar7 = lVar5 << 4;
    bVar2 = false;
    do {
      if ((*(int *)(lVar7 + 8 + *param_1) == 0) ||
         (plVar1 = *(longlong **)(lVar7 + *param_1), plVar1 == (longlong *)0x0)) {
code_r0x000144489bb3:
        bVar2 = true;
      }
      else {
        cVar3 = (**(code **)(*plVar1 + 0x50))(plVar1,param_2,param_3);
        if (cVar3 == '\0') goto code_r0x000144489bb3;
      }
      lVar7 = lVar7 + -0x10;
      lVar5 = lVar5 + -1;
    } while (-1 < lVar5);
/* ... truncated (68 body lines total; full decomp in work/p38/decomp_vm/dispatch.c) ... */
```

### 5.8 `nested_run` - `0x14448a790` (737 B)

Role: Push child frame for property command array.

Nested run: validates ctx, cmd, generation/sequence/current command and state 1|2; resolves property command array via 0x14448ad50(ctx,&key,&out); pushes 0x30B frame holding resolved array; sets ctx+0x133=1 and state=1; returns 1 or 0.

```c
/* WARNING: Removing unreachable block (ram,0x00014448a9ad) */
/* WARNING: Removing unreachable block (ram,0x00014448a9b2) */
/* WARNING: Removing unreachable block (ram,0x00014448a9da) */

undefined8
FUN_14448a790(longlong param_1,longlong param_2,undefined8 param_3,longlong *param_4,int param_5,
             int param_6)

{
  longlong lVar1;
  char cVar2;
  int iVar3;
  undefined8 *puVar4;
  longlong lStackX_10;
  undefined8 uStack_48;
  undefined8 uStack_40;
  undefined4 uStack_38;
  int iStack_34;
  undefined8 *puStack_30;
  int iStack_28;
  undefined1 uStack_20;
  
  if (((((param_2 == 0) || (param_5 != *(int *)(param_1 + 0x114))) ||
       (param_6 != *(int *)(param_1 + 0x118))) ||
      (*(longlong *)(param_1 + 200) == 0 || *(longlong *)(param_1 + 200) != param_2)) ||
     ((*(char *)(param_1 + 0x110) != '\x01' && (*(char *)(param_1 + 0x110) != '\x02')))) {
    if ((int)param_4[1] == 0) goto code_r0x00014448aa48;
    puVar4 = (undefined8 *)*param_4;
  }
  else {
    uStack_48 = 0;
    uStack_40 = 0;
/* ... truncated (121 body lines total; full decomp in work/p38/decomp_vm/nested_run.c) ... */
```

### 5.9 `frame_push` - `0x144486e60` (387 B)

Role: Push nested frame and invoke nested_run.

Frame push: allocates 0x28B frame object (vtable 0x14756c100) with weakptr cmd at +0x18 and callback 0x144486980 at +0x20; resolves ctx via cmd+0x30; notes whether state==2; calls nested_run(ctx,cmd,key,...,gen,seq); on failure calls async_cb 0x144486980(cmd); else if state was 2 re-enters loop 0x144488b70.

```c
void FUN_144486e60(longlong param_1,undefined8 param_2)

{
  bool bVar1;
  char cVar2;
  undefined8 *puVar3;
  undefined8 uVar4;
  longlong lVar5;
  longlong lStackX_8;
  undefined8 *puStack_38;
  int iStack_30;
  undefined8 *puStack_28;
  int iStack_20;
  
  puStack_38 = (undefined8 *)0x0;
  iStack_30 = 0;
  puVar3 = (undefined8 *)FUN_141166460(0x28,&puStack_38);
  if (puVar3 != (undefined8 *)0x0) {
    *puVar3 = &UNK_146922b70;
    uVar4 = func_0x000141168230();
    puVar3[2] = uVar4;
    *puVar3 = &UNK_14756c100;
    if ((cRam00000001489189c0 != '\0') && (param_1 != 0)) {
      func_0x00014141a2a0(param_1);
    }
    puVar3[3] = 0;
    lStackX_8 = param_1;
    if ((cRam00000001489189c0 != '\0') && (param_1 != 0)) {
      func_0x00014141a2a0(param_1);
    }
    FUN_141502df0(puVar3 + 3,&lStackX_8);
    puVar3[4] = FUN_144486980;
/* ... truncated (67 body lines total; full decomp in work/p38/decomp_vm/frame_push.c) ... */
```

### 5.10 `wait_helper` - `0x144486710` (623 B)

Role: Suspend command with timer/world callback.

Wait primitive: calls cmd reset 0x144486310, sets cmd+0x4d=1, resolves ctx via cmd+0x30, forces delay 0 when ctx+0x135 set, resolves world object via slot46 (vt+0x170); if world missing creates timer object (vt 0x14756c0a8, callback 0x144486cf0) and schedules FUN_141161720(...,delay) storing handle at cmd+0x58/+0x60; otherwise stores weakptr at cmd+0x38 and schedules world timer via 0x142fb0e70 + 0x144485d00/0x144485fc0, handle at cmd+0x50.

```c
void FUN_144486710(longlong *param_1,float param_2)

{
  int *piVar1;
  int iVar2;
  longlong *plVar3;
  longlong lVar4;
  longlong *plVar5;
  undefined8 uVar6;
  undefined8 *puVar7;
  undefined8 uVar8;
  longlong *plStackX_8;
  undefined8 *puStack_58;
  int iStack_50;
  undefined1 auStack_48 [8];
  longlong *plStack_40;
  
  FUN_144486310();
  *(undefined1 *)((longlong)param_1 + 0x4d) = 1;
  lVar4 = func_0x000141504aa0(param_1 + 6);
  if ((lVar4 != 0) && (*(char *)(lVar4 + 0x135) != '\0')) {
    param_2 = 0.0;
  }
  plVar5 = (longlong *)(**(code **)(*param_1 + 0x170))(param_1);
  if (plVar5 == (longlong *)0x0) {
    uVar6 = FUN_1411688d0();
    puStack_58 = (undefined8 *)0x0;
    iStack_50 = 0;
    if (param_2 <= 0.0) {
      param_2 = 0.0;
    }
    puVar7 = (undefined8 *)FUN_141166460(0x28,&puStack_58);
/* ... truncated (102 body lines total; full decomp in work/p38/decomp_vm/wait_helper.c) ... */
```

### 5.11 `async_cb` - `0x144486980` (107 B)

Role: Async resume callback.

Async resume callback: if cmd+0x4c==0, resolves ctx via cmd+0x30, verifies generation +0x114, sequence +0x118, current command ctx+0xc8, state 1|2; sets cmd+0x4c=1; clears ctx+0x128 when ctx+0x131==0; sets state=1; calls post_exec and re-enters loop on success.

```c
void FUN_144486980(longlong param_1)

{
  int iVar1;
  int iVar2;
  uint uVar3;
  char cVar4;
  longlong lVar5;
  longlong *plVar6;
  longlong lVar7;
  bool bVar8;
  
  if (*(char *)(param_1 + 0x4c) == '\0') {
    lVar5 = func_0x000141504aa0(param_1 + 0x30);
    if (lVar5 != 0) {
      iVar1 = *(int *)(param_1 + 0x40);
      if (*(int *)(lVar5 + 0x114) == iVar1) {
        iVar2 = *(int *)(param_1 + 0x44);
        if (((*(int *)(lVar5 + 0x118) == iVar2) && (*(longlong *)(lVar5 + 200) == param_1)) &&
           ((*(char *)(lVar5 + 0x110) == '\x02' || (*(char *)(lVar5 + 0x110) == '\x01')))) {
          *(undefined1 *)(param_1 + 0x4c) = 1;
          lVar7 = 0;
          if (lVar5 != 0) {
            uVar3 = *(uint *)(lVar5 + 0xc);
            if ((int)uVar3 < iRam000000014891bb08) {
              plVar6 = (longlong *)
                       (*(longlong *)(lRam000000014891bb00 + (ulonglong)(uVar3 >> 0x10) * 8) +
                       (ulonglong)(uVar3 & 0xffff) * 0x18);
            }
            else {
              plVar6 = (longlong *)0x0;
            }
/* ... truncated (66 body lines total; full decomp in work/p38/decomp_vm/async_cb.c) ... */
```

### 5.12 `cond_eval` - `0x144480730` (107 B)

Role: Condition evaluation (native slot84 or ProcessEvent).

Condition evaluation entry: finds UFunction by global FName 0x148ad2240 (0x1414ca620/0x1413ec140); if function flag [ufunc+0xd8]&0x80 == 0 dispatches via ProcessEvent (slot74/+0x250) with an out bool; otherwise calls native slot84 (+0x2a0) directly; returns bool.

```c
bool FUN_144480730(longlong *param_1)

{
  longlong lVar1;
  undefined1 uVar2;
  undefined8 uVar3;
  char acStackX_10 [24];
  
  uVar3 = FUN_1414ca620(param_1,uRam0000000148ad2240);
  lVar1 = FUN_1413ec140(uVar3);
  if ((*(byte *)(lVar1 + 0xd8) & 0x80) == 0) {
    acStackX_10[0] = '\0';
    (**(code **)(*param_1 + 0x250))(param_1,uVar3,acStackX_10);
    return acStackX_10[0] != '\0';
  }
                    /* WARNING: Could not recover jumptable at 0x000144480794. Too many branches */
                    /* WARNING: Treating indirect jump as call */
  uVar2 = (**(code **)(*param_1 + 0x2a0))(param_1);
  return (bool)uVar2;
}
```

### 5.13 `cond_wrap` - `0x144486ff0` (79 B)

Role: Condition eval + bNegate XOR.

Condition wrapper: writes ctx weakptr to cond+0x2c, calls cond_eval 0x144480730, returns result XOR negate flag byte at cond+0x28.

```c
byte FUN_144486ff0(longlong param_1,longlong param_2)

{
  byte bVar1;
  byte bVar2;
  longlong alStackX_8 [4];
  
  alStackX_8[0] = param_2;
  if ((cRam00000001489189c0 != '\0') && (param_2 != 0)) {
    func_0x00014141a2a0(param_2);
  }
  FUN_141502df0(param_1 + 0x2c,alStackX_8);
  bVar1 = FUN_144480730(param_1);
  bVar2 = bVar1 ^ 1;
  if (*(char *)(param_1 + 0x28) == '\0') {
    bVar2 = bVar1;
  }
  return bVar2;
}
```

### 5.14 `native_abort` - `0x144480ec0` (26 B)

Role: Native abort / teardown active commands.

Native abort entry (26-byte thunk): increments the call-counter qword at [rdx+0x20] (rdx is the UFunction caller guard/diagnostics pointer, not the VM context) then tail-jumps to the full abort routine 0x1444886f0 (Ghidra decompile follows the tail jump; 6712-byte body). The routine bails if state is 0/3/4; otherwise increments generation (+0x114), sets state=3, clears jump target +0xb8, collects the current command + reverse frame-stack weakptrs, invokes slot85 (+0x2a8) on each via the hash-set helper 0x144488370, and when state==3 clears frames/callbacks and calls stop_run 0x14448a2f0(ctx,1).

```c
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void ScriptInstance_Abort(longlong param_1,longlong param_2)

{
  int *piVar1;
  uint uVar2;
  int iVar3;
  undefined8 uVar4;
  longlong *plVar5;
  longlong *plVar6;
  ulonglong uVar7;
  longlong *plVar8;
  longlong lVar9;
  undefined1 *puVar10;
  longlong lVar11;
  int iVar12;
  undefined1 auStack_c8 [32];
  undefined4 uStack_a8;
  int *piStack_a0;
  undefined1 auStack_98 [8];
  longlong *plStack_90;
  longlong lStack_88;
  undefined8 uStack_80;
  undefined8 uStack_68;
  undefined4 uStack_60;
  undefined4 uStack_5c;
  undefined4 uStack_58;
  int iStack_54;
  undefined1 auStack_50 [8];
  undefined1 *puStack_48;
  int iStack_40;
/* ... truncated (206 body lines total; full decomp in work/p38/decomp_vm/native_abort.c) ... */
```

Additional core entries from the map with full decompile files in `work/p38/decomp_vm/`, `decomp_test/`, `decomp_helpers/`: ``stop_run` (0x14448a2f0), `jump_register` (0x14448aa80), `resolve_cmd_array` (0x14448ad50), `get_section_prop` (0x14448a5b0), `init_frame` (0x14448cc40), `cmd_init` (0x144486310), `cmd_reset_thunk` (0x1444862c0), `slot90_base` (0x1444862d0), `slot86_resume` (0x144486d60), `slot89_debugstr` (0x144486b30), `slot87_false` (0x144480680), `slot88_ret0` (0x144479830), `switch_case_match` (0x14448e290), `jump_slot90_override` (0x14448e480), `cond_array` (0x1444afbb0), `cond_base` (0x1444870e0), `native_getcontext` (0x1444818e0), `native_getcurrentcmd` (0x144481a60), `native_getsectionprop` (0x144481a80), `native_getsourceasset` (0x144481e20), `native_getsourcever` (0x144481e60), `dialogue_helper` (0x1444807a0), `asset_resolve` (0x144484390), `compare_op` (0x14448d300), `runtime_class_lookup` (0x14447d290)`.

## 6. Built-in CBS Commands (13)

These are the engine-level `CBS_Command_*` classes compiled into the exe. All 13 have native slot84 handlers (8 unique VAs). CBS commands use the 8-slot vtable layout.

### 6.1 Mapping table

| Class | Execute VA | Size | Ctor | Reg func | Own schema props | Decoded exports | Semantics / evidence |
|---|---|---|---|---|---|---|---|
| `CBS_Command_CallFunction` | `0x14448da90` | 1245 | `0x14448d3a0` | `0x144478970` | FunctionName:Name, Args:Array | 13 | CBS CallFunction: resolves active context object via 0x144486a90(cmd,&out); if FunctionName (cmd+0x80) is non-zero resolves UOb... |
| `CBS_Command_Case` | `0x14448e150` | 56 | `0x14448e100` | `0x144479520` | Conditions:Array, Commands:Array | 262 | CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144... |
| `CBS_Command_Comment` | `0x144480680` | 3 | `0x14448e190` | `0x144479cb0` | - | 1547 | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Labe... |
| `CBS_Command_Dialogue` | `0x144486700` | 16 | `0x14448e1e0` | `0x144479ee0` | - | 0 | 16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Comman... |
| `CBS_Command_If` | `0x14448e340` | 236 | `0x14448e230` | `0x14447a0b0` | Conditions:Array, ThenCommands:Array, ElseCommands:Array | 71 | CBS If: iterates Conditions ptr cmd+0x80 / count cmd+0x88 via cond_wrap 0x144486ff0; empty or zero conditions evaluate true; if... |
| `CBS_Command_Jump` | `0x14448e4d0` | 42 | `0x14448e430` | `0x14447a360` | Label:Name, TargetPath:Array, bBackward:Bool | 65 | CBS Jump: resolves context via cmd+0x30 weakptr (0x141504aa0); if non-null calls jump_register 0x14448aa80(ctx,cmd); always ret... |
| `CBS_Command_Label` | `0x144480680` | 3 | `0x14448e500` | `0x14447a720` | Name:Name | 27 | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Labe... |
| `CBS_Command_Log` | `0x144480680` | 3 | `0x14448e590` | `0x14447a9e0` | Verbosity:Enum<ECBS_LogVerbosity> | 2 | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Labe... |
| `CBS_Command_Random` | `0x14448e6b0` | 884 | `0x14448e5d0` | `0x14447ad90` | Candidates:Array, SelectedCandidate:Array | 82 | CBS Random (weighted selection): iterates Candidates (cmd+0x80 ptr / +0x88 count), reads float weight at candidate+0x80 (0 if c... |
| `CBS_Command_RunScript` | `0x14448eb60` | 1140 | `0x14448ea30` | `0x14447c820` | Script:Struct<InstancedStruct>, SubCommands:Array | 153 | CBS RunScript: resolves script asset weakptr at cmd+0x80 through 0x144484390; missing/unresolved logs `the script asset could n... |
| `CBS_Command_Switch` | `0x14448f070` | 311 | `0x14448efe0` | `0x14447c930` | Cases:Array, SelectedCase:Array | 57 | CBS Switch: resolves context via cmd+0x30 weakptr (0x141504aa0); if null returns 0. Iterates Cases ptr cmd+0x80 / count cmd+0x8... |
| `CBS_Command_Wait` | `0x14448f1f0` | 24 | `0x14448f1b0` | `0x14447cf20` | Seconds:Float | 429 | CBS Wait: Execute (24 bytes) loads float Seconds (+0x80) into xmm1 and tail-calls wait_helper 0x144486710(cmd, delay), then ret... |
| `CBS_Command_Weight` | `0x14448e150` | 56 | `0x14448f210` | `0x14447c570` | Weight:Float, Commands:Array | 475 | CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144... |

### 6.2 Verified semantics and pseudocode evidence

#### `CBS_Command_CallFunction` - Execute `0x14448da90` (1245 B)

- Ctor `0x14448d3a0`, registration func `0x144478970`, register native `0x14447dcc0`, vtable `0x1475628b8`, slot84 slot VA `0x147562b58`.
- Schema properties (own): FunctionName:Name, Args:Array.
- Decoded exports: 13.
- Verified semantics: CBS CallFunction: resolves active context object via 0x144486a90(cmd,&out); if FunctionName (cmd+0x80) is non-zero resolves UObject from cmd+0x80, finds UFunction (0x1414ca610), extracts parameter metadata, verifies Args array (cmd+0x88/+0x90) against expected parameter count/flags, then calls ProcessEvent (vtable slot74, +0x250) with the argument buffer. Decompiled return type is void.

```c
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_14448da90(longlong param_1)

{
  ushort uVar1;
  short sVar2;
  int iVar3;
  longlong lVar4;
  code *pcVar5;
  longlong *plVar6;
  char cVar7;
  int iVar8;
  undefined8 uVar9;
  longlong lVar10;
  longlong *plVar11;
  longlong lVar12;
  longlong lVar13;
  ulonglong uVar14;
  ulonglong uVar15;
  ulonglong uVar16;
  undefined1 *puVar17;
  int iVar18;
  longlong *plVar19;
/* ... truncated (267 body lines total; full decomp in work/p38/decomp_handlers/eh_14448da90.c) ... */
```

#### `CBS_Command_Case` - Execute `0x14448e150` (56 B)

- Ctor `0x14448e100`, registration func `0x144479520`, register native `0x14447dcd0`, vtable `0x147562bd0`, slot84 slot VA `0x147562e70`.
- Schema properties (own): Conditions:Array, Commands:Array.
- Decoded exports: 262.
- Verified semantics: CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0x90. The shared Execute reads no weight value (Switch 0x14448f070 evaluates only each case's Conditions array at case+0x80).

```c
undefined1 FUN_14448e150(undefined8 param_1)

{
  undefined8 *puVar1;
  undefined1 auStackX_10 [24];
  
  puVar1 = (undefined8 *)FUN_141303e40(auStackX_10,8,&UNK_14755b250,1);
  FUN_144486e60(param_1,*puVar1);
  return 1;
}
```

#### `CBS_Command_Comment` - Execute `0x144480680` (3 B)

- Ctor `0x14448e190`, registration func `0x144479cb0`, register native `0x14447dce0`, vtable `0x147562ed8`, slot84 slot VA `0x147563178`.
- Schema properties (own): -.
- Decoded exports: 1547.
- Verified semantics: No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

```c
undefined1 cmd_v87_false_0x144480680(void)

{
  return 0;
}
```

#### `CBS_Command_Dialogue` - Execute `0x144486700` (16 B)

- Ctor `0x14448e1e0`, registration func `0x144479ee0`, register native `0x14447dcf0`, vtable `0x1475631e0`, slot84 slot VA `0x147563480`.
- Schema properties (own): -.
- Decoded exports: 0.
- Verified semantics: 16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase.

```c
undefined1 FUN_144486700(void)

{
  FUN_1444807a0();
  return 1;
}
```

#### `CBS_Command_If` - Execute `0x14448e340` (236 B)

- Ctor `0x14448e230`, registration func `0x14447a0b0`, register native `0x14447dd00`, vtable `0x1475634f0`, slot84 slot VA `0x147563790`.
- Schema properties (own): Conditions:Array, ThenCommands:Array, ElseCommands:Array.
- Decoded exports: 71.
- Verified semantics: CBS If: iterates Conditions ptr cmd+0x80 / count cmd+0x88 via cond_wrap 0x144486ff0; empty or zero conditions evaluate true; if false chooses ElseCommands FName (0x14755c370), else ThenCommands (0x14755c360); resolves FName via 0x141303e40 and calls frame_push 0x144486e60; returns 1. Aborts (returns 1 without pushing) when ctx generation +0x114 changes or state +0x110 is 3/4.

```c
undefined8 FUN_14448e340(longlong param_1)

{
  longlong *plVar1;
  int iVar2;
  bool bVar3;
  bool bVar4;
  char cVar5;
  longlong lVar6;
  undefined8 *puVar7;
  longlong *plVar8;
  undefined *puVar9;
  undefined1 auStackX_8 [8];
  
  lVar6 = func_0x000141504aa0(param_1 + 0x30);
  if (lVar6 == 0) {
    return 0;
  }
  plVar8 = *(longlong **)(param_1 + 0x80);
  iVar2 = *(int *)(lVar6 + 0x114);
  bVar3 = true;
  plVar1 = plVar8 + *(int *)(param_1 + 0x88);
  do {
    if (plVar8 == plVar1) {
/* ... truncated (58 body lines total; full decomp in work/p38/decomp_handlers/eh_14448e340.c) ... */
```

#### `CBS_Command_Jump` - Execute `0x14448e4d0` (42 B)

- Ctor `0x14448e430`, registration func `0x14447a360`, register native `0x14447dd10`, vtable `0x1475637f0`, slot84 slot VA `0x147563a90`.
- Schema properties (own): Label:Name, TargetPath:Array, bBackward:Bool.
- Decoded exports: 65.
- Verified semantics: CBS Jump: resolves context via cmd+0x30 weakptr (0x141504aa0); if non-null calls jump_register 0x14448aa80(ctx,cmd); always returns 0 so the pump runs post_exec, which consumes ctx+0xb8 through the jump handler 0x144488c50.

```c
undefined1 FUN_14448e4d0(longlong param_1)

{
  longlong lVar1;
  
  lVar1 = func_0x000141504aa0(param_1 + 0x30);
  if (lVar1 != 0) {
    FUN_14448aa80(lVar1,param_1);
  }
  return 0;
}
```

#### `CBS_Command_Label` - Execute `0x144480680` (3 B)

- Ctor `0x14448e500`, registration func `0x14447a720`, register native `0x14447dd20`, vtable `0x147563af8`, slot84 slot VA `0x147563d98`.
- Schema properties (own): Name:Name.
- Decoded exports: 27.
- Verified semantics: No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

```c
undefined1 cmd_v87_false_0x144480680(void)

{
  return 0;
}
```

#### `CBS_Command_Log` - Execute `0x144480680` (3 B)

- Ctor `0x14448e590`, registration func `0x14447a9e0`, register native `0x14447dd30`, vtable `0x147563e00`, slot84 slot VA `0x1475640a0`.
- Schema properties (own): Verbosity:Enum<ECBS_LogVerbosity>.
- Decoded exports: 2.
- Verified semantics: No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

```c
undefined1 cmd_v87_false_0x144480680(void)

{
  return 0;
}
```

#### `CBS_Command_Random` - Execute `0x14448e6b0` (884 B)

- Ctor `0x14448e5d0`, registration func `0x14447ad90`, register native `0x14447dd40`, vtable `0x147564100`, slot84 slot VA `0x1475643a0`.
- Schema properties (own): Candidates:Array, SelectedCandidate:Array.
- Decoded exports: 82.
- Verified semantics: CBS Random (weighted selection): iterates Candidates (cmd+0x80 ptr / +0x88 count), reads float weight at candidate+0x80 (0 if candidate null); scales rand()&0x7fff by 3.051851e-05, sums positive finite weights, clamps roll to [0,1], selects first index where roll*total < cumulative else last positive index. On selection: resets SelectedCandidate array (+0x90/+0x98/+0x9c), appends candidate, frame_push SelectedCandidate FName (0x14755f980); returns 1 when a candidate was selected (mov bl,1 at 0x14448e99a) else 0 (xor bl,bl at 0x14448e9a3); tail `movzx eax, bl`.

```c
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_14448e6b0(longlong param_1)

{
  int *piVar1;
  longlong *plVar2;
  longlong lVar3;
  code *pcVar4;
  double dVar5;
  double dVar6;
  double dVar7;
  int iVar8;
  uint uVar9;
  int iVar10;
  undefined8 *puVar11;
  float *pfVar12;
  int iVar13;
  longlong *plVar14;
  float *pfVar15;
  int iVar16;
  float fVar17;
  undefined1 auStack_e8 [32];
  undefined4 uStack_c8;
/* ... truncated (157 body lines total; full decomp in work/p38/decomp_handlers/eh_14448e6b0.c) ... */
```

#### `CBS_Command_RunScript` - Execute `0x14448eb60` (1140 B)

- Ctor `0x14448ea30`, registration func `0x14447c820`, register native `0x14447dd50`, vtable `0x147564408`, slot84 slot VA `0x1475646a8`.
- Schema properties (own): Script:Struct<InstancedStruct>, SubCommands:Array.
- Decoded exports: 153.
- Verified semantics: CBS RunScript: resolves script asset weakptr at cmd+0x80 through 0x144484390; missing/unresolved logs `the script asset could not be resolved` (0x14756c310) or `the target script is not compiled: %s` (0x14756c360) and returns 0; rejects self/context recursion along call chain (0x14447c740/0x14447c820) with messages `the target script is already running further up the call chain` (0x14756c3b0) / `the target script is the one that started this run` (0x14756c430); enforces nested depth limit with `the nested script depth limit of %d was reached` (0x14756c4a0). On success copies asset subcommand array into cmd+0x90/+0x98 (count/ptr/cap at +0x90/+0x98/+0x9c), stores asset version cmd+0xc8, timestamp cmd+0xd0, ctx weakptr cmd+0xc0, pushes frame on `SubCommands` (0x147560120), returns 1.

```c
ulonglong FUN_14448eb60(longlong param_1)

{
  int *piVar1;
  longlong *plVar2;
  code *pcVar3;
  bool bVar4;
  char cVar5;
  undefined8 uVar6;
  ulonglong uVar7;
  longlong lVar8;
  longlong lVar9;
  undefined8 *puVar10;
  int iVar11;
  longlong *plVar12;
  int iVar13;
  undefined *puVar14;
  bool bVar15;
  ulonglong uStackX_8;
  undefined *puStack_78;
  undefined8 uStack_70;
  longlong lStack_68;
  undefined8 uStack_60;
  longlong lStack_58;
/* ... truncated (193 body lines total; full decomp in work/p38/decomp_handlers/eh_14448eb60.c) ... */
```

#### `CBS_Command_Switch` - Execute `0x14448f070` (311 B)

- Ctor `0x14448efe0`, registration func `0x14447c930`, register native `0x14447dd60`, vtable `0x147564718`, slot84 slot VA `0x1475649b8`.
- Schema properties (own): Cases:Array, SelectedCase:Array.
- Decoded exports: 57.
- Verified semantics: CBS Switch: resolves context via cmd+0x30 weakptr (0x141504aa0); if null returns 0. Iterates Cases ptr cmd+0x80 / count cmd+0x88; for each non-null case calls matcher 0x14448e290(case+0x80, ctx, &matched) (case Conditions array at case+0x80). If matcher returns 0 (abort), returns 1. If matched: resets SelectedCase array (cmd+0x90/+0x98/+0x9c), appends the case pointer, frame_push `SelectedCase` FName (0x147560508) and returns 1. If no case matched returns 0.

```c
undefined8 FUN_14448f070(longlong param_1)

{
  int *piVar1;
  longlong *plVar2;
  longlong lVar3;
  char cVar4;
  int iVar5;
  longlong lVar6;
  undefined8 *puVar7;
  longlong *plVar8;
  char acStackX_8 [8];
  undefined1 auStackX_10 [8];
  
  lVar6 = func_0x000141504aa0(param_1 + 0x30);
  if (lVar6 != 0) {
    plVar8 = *(longlong **)(param_1 + 0x80);
    plVar2 = plVar8 + *(int *)(param_1 + 0x88);
    for (; plVar8 != plVar2; plVar8 = plVar8 + 1) {
      lVar3 = *plVar8;
      if (lVar3 != 0) {
        acStackX_8[0] = '\0';
        cVar4 = FUN_14448e290(lVar3 + 0x80,lVar6,acStackX_8);
        if (cVar4 == '\0') {
/* ... truncated (54 body lines total; full decomp in work/p38/decomp_handlers/eh_14448f070.c) ... */
```

#### `CBS_Command_Wait` - Execute `0x14448f1f0` (24 B)

- Ctor `0x14448f1b0`, registration func `0x14447cf20`, register native `0x14447dd70`, vtable `0x147564a20`, slot84 slot VA `0x147564cc0`.
- Schema properties (own): Seconds:Float.
- Decoded exports: 429.
- Verified semantics: CBS Wait: Execute (24 bytes) loads float Seconds (+0x80) into xmm1 and tail-calls wait_helper 0x144486710(cmd, delay), then returns 1 (yields until timer/callback resumes). Ctor 0x14448f1b0 sets vtable 0x147564a20 and zeroes +0x80 (default Seconds=0).

```c
undefined1 FUN_14448f1f0(longlong param_1)

{
  FUN_144486710(param_1,*(undefined4 *)(param_1 + 0x80));
  return 1;
}
```

#### `CBS_Command_Weight` - Execute `0x14448e150` (56 B)

- Ctor `0x14448f210`, registration func `0x14447c570`, register native `0x14447dd80`, vtable `0x147564d28`, slot84 slot VA `0x147564fc8`.
- Schema properties (own): Weight:Float, Commands:Array.
- Decoded exports: 475.
- Verified semantics: CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0x90. The shared Execute reads no weight value (Switch 0x14448f070 evaluates only each case's Conditions array at case+0x80).

```c
undefined1 FUN_14448e150(undefined8 param_1)

{
  undefined8 *puVar1;
  undefined1 auStackX_10 [24];
  
  puVar1 = (undefined8 *)FUN_141303e40(auStackX_10,8,&UNK_14755b250,1);
  FUN_144486e60(param_1,*puVar1);
  return 1;
}
```

## 7. Built-in CBS Conditions (7)

### 7.1 Mapping table

| Class | Evaluate VA | Size | Ctor | Reg func | In schema | Own schema props | Exports | Semantics / evidence |
|---|---|---|---|---|---|---|---|---|
| `CBS_Condition_ArgBool` | `0x14448f2a0` | 228 | `0x14448f260` | `0x144478710` | yes | Key:Name | 1 | CBS Condition ArgBool: resolves active instance/context through 0x144487040, looks up argument key (cmd+0x38) via 0x144487660; ... |
| `CBS_Condition_ArgInt` | `0x14448f3d0` | 243 | `0x14448f390` | `0x144478ac0` | yes | Key:Name, Op:Enum<ECBS_CompareOp>, Value:Int | 59 | CBS Condition ArgInt: resolves instance via 0x144487040, reads int argument via 0x1444876a0, compares with ECBS_CompareOp byte ... |
| `CBS_Condition_ArgTag` | `0x14448f510` | 263 | `0x14448f4d0` | `0x144478ea0` | **no (schema gap)** | - | 0 | CBS Condition ArgTag: resolves instance via 0x144487040, reads gameplay tag via 0x1444876e0, compares FName at cmd+0x40 using 0... |
| `CBS_Condition_Bool` | `0x14448f650` | 5 | `0x14448f620` | `0x144478fe0` | **no (schema gap)** | - | 0 | CBS Condition Bool leaf: 5 bytes, `movzx eax,[rcx+0x38]; ret` (returns byte at +0x38). |
| `CBS_Condition_Random` | `0x14448f6a0` | 67 | `0x14448f660` | `0x144479440` | **no (schema gap)** | - | 0 | CBS Condition Random: `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)`; returns bool. |
| `CBS_Condition_ResultIndex` | `0x14448f730` | 88 | `0x14448f6f0` | `0x144479600` | yes | Op:Enum<ECBS_CompareOp>, Value:Int | 70 | CBS Condition ResultIndex: resolves instance via 0x144487040, fetches previous result index via 0x144487810 (field +0x180), com... |
| `CBS_Condition_ResultTag` | `0x14448f7d0` | 94 | `0x14448f790` | `0x1444796e0` | **no (schema gap)** | - | 0 | CBS Condition ResultTag: resolves instance via 0x144487040, fetches previous result tag via 0x144487820 (field +0x178), compare... |

### 7.2 Verified semantics and pseudocode evidence

#### `CBS_Condition_ArgBool` - Evaluate `0x14448f2a0` (228 B)

- Verified semantics: CBS Condition ArgBool: resolves active instance/context through 0x144487040, looks up argument key (cmd+0x38) via 0x144487660; missing value falls back to `<unknown>` (0x146973018) and returns false; otherwise returns stored bool.
- vtable `0x147565330`, slot84 VA `0x1475655d0`, register native `0x14447ddd0`, schema mapped: yes.

```c
undefined1 FUN_14448f2a0(longlong param_1)

{
  char cVar1;
  longlong lVar2;
  undefined8 uVar3;
  undefined1 auStackX_10 [8];
  undefined8 auStackX_18 [2];
  longlong alStack_18 [2];
  
  auStackX_18[0] = 0;
  lVar2 = FUN_144487040(param_1,auStackX_18);
  if (lVar2 == 0) {
    return 0;
  }
  auStackX_10[0] = 0;
  cVar1 = FUN_144487660(lVar2,*(undefined8 *)(param_1 + 0x38),auStackX_10);
  if (cVar1 != '\0') {
    return auStackX_10[0];
  }
/* ... truncated (40 body lines total; full decomp in work/p38/decomp_handlers/ec_14448f2a0.c) ... */
```

#### `CBS_Condition_ArgInt` - Evaluate `0x14448f3d0` (243 B)

- Verified semantics: CBS Condition ArgInt: resolves instance via 0x144487040, reads int argument via 0x1444876a0, compares with ECBS_CompareOp byte at cmd+0x40 against value at cmd+0x44 using compare helper 0x14448d300; returns bool.
- vtable `0x147565610`, slot84 VA `0x1475658b0`, register native `0x14447dde0`, schema mapped: yes.

```c
void FUN_14448f3d0(longlong param_1)

{
  undefined8 uVar1;
  char cVar2;
  longlong lVar3;
  undefined4 auStackX_10 [2];
  undefined8 auStackX_18 [2];
  longlong alStack_18 [2];
  
  auStackX_18[0] = 0;
  lVar3 = FUN_144487040(param_1,auStackX_18);
  if (lVar3 == 0) {
    return;
  }
  auStackX_10[0] = 0;
  cVar2 = FUN_1444876a0(lVar3,*(undefined8 *)(param_1 + 0x38),auStackX_10);
  if (cVar2 != '\0') goto code_r0x00014448f4ac;
  uVar1 = FUN_14447c820(0);
  lVar3 = FUN_1414f4400(param_1,uVar1);
/* ... truncated (47 body lines total; full decomp in work/p38/decomp_handlers/ec_14448f3d0.c) ... */
```

#### `CBS_Condition_ArgTag` - Evaluate `0x14448f510` (263 B)

- Verified semantics: CBS Condition ArgTag: resolves instance via 0x144487040, reads gameplay tag via 0x1444876e0, compares FName at cmd+0x40 using 0x144392080; absent tag returns inverted bool (decompiled absent-tag path returns !equal).
- vtable `0x1475658f0`, slot84 VA `0x147565b90`, register native `0x14447ddf0`, schema mapped: no.

```c
bool FUN_14448f510(longlong param_1)

{
  undefined8 uVar1;
  char cVar2;
  undefined1 uVar3;
  longlong lVar4;
  longlong alStackX_10 [3];
  longlong alStack_18 [2];
  
  alStackX_10[1] = 0;
  lVar4 = FUN_144487040(param_1,alStackX_10 + 1);
  if (lVar4 == 0) {
    return false;
  }
  alStackX_10[0] = 0;
  cVar2 = FUN_1444876e0(lVar4,*(undefined8 *)(param_1 + 0x38),alStackX_10);
  if (cVar2 != '\0') goto code_r0x00014448f5ed;
  uVar1 = FUN_14447c820(0);
  lVar4 = FUN_1414f4400(param_1,uVar1);
/* ... truncated (49 body lines total; full decomp in work/p38/decomp_handlers/ec_14448f510.c) ... */
```

#### `CBS_Condition_Bool` - Evaluate `0x14448f650` (5 B)

- Verified semantics: CBS Condition Bool leaf: 5 bytes, `movzx eax,[rcx+0x38]; ret` (returns byte at +0x38).
- vtable `0x147565bd0`, slot84 VA `0x147565e70`, register native `0x14447de00`, schema mapped: no.

```c
undefined1 CBS_Condition_Bool_Evaluate(longlong param_1)

{
  return *(undefined1 *)(param_1 + 0x38);
}
```

#### `CBS_Condition_Random` - Evaluate `0x14448f6a0` (67 B)

- Verified semantics: CBS Condition Random: `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)`; returns bool.
- vtable `0x147565ea8`, slot84 VA `0x147566148`, register native `0x14447de10`, schema mapped: no.

```c
undefined4 FUN_14448f6a0(longlong param_1)

{
  uint uVar1;
  float fVar2;
  
  uVar1 = rand();
  fVar2 = *(float *)(param_1 + 0x38);
  if (1.0 <= fVar2) {
    fVar2 = 1.0;
  }
  if (fVar2 <= 0.0) {
    fVar2 = 0.0;
  }
  return CONCAT31((int3)((uVar1 & 0x7fff) >> 8),(float)(uVar1 & 0x7fff) * 3.051851e-05 < fVar2);
}
```

#### `CBS_Condition_ResultIndex` - Evaluate `0x14448f730` (88 B)

- Verified semantics: CBS Condition ResultIndex: resolves instance via 0x144487040, fetches previous result index via 0x144487810 (field +0x180), compares with ECBS_CompareOp byte at cmd+0x38 and value int at cmd+0x3c using compare helper 0x14448d300.
- vtable `0x147566188`, slot84 VA `0x147566428`, register native `0x14447de20`, schema mapped: yes.

```c
undefined4 FUN_14448f730(longlong param_1)

{
  undefined4 uVar1;
  char cVar2;
  undefined4 uVar3;
  longlong lVar4;
  undefined8 auStackX_10 [3];
  
  auStackX_10[0] = 0;
  lVar4 = FUN_144487040(param_1,auStackX_10);
  if (lVar4 != 0) {
    uVar1 = *(undefined4 *)(param_1 + 0x3c);
    uVar3 = func_0x000144487810(lVar4);
    cVar2 = func_0x00014448d300(*(undefined1 *)(param_1 + 0x38),uVar3,uVar1);
    if (cVar2 != '\0') {
      return 1;
    }
  }
  return 0;
/* ... truncated (21 body lines total; full decomp in work/p38/decomp_handlers/ec_14448f730.c) ... */
```

#### `CBS_Condition_ResultTag` - Evaluate `0x14448f7d0` (94 B)

- Verified semantics: CBS Condition ResultTag: resolves instance via 0x144487040, fetches previous result tag via 0x144487820 (field +0x178), compares FName at cmd+0x38 using 0x144392080.
- vtable `0x147566470`, slot84 VA `0x147566710`, register native `0x14447de30`, schema mapped: no.

```c
bool FUN_14448f7d0(longlong param_1)

{
  undefined1 uVar1;
  longlong lVar2;
  longlong alStackX_10 [3];
  
  alStackX_10[1] = 0;
  lVar2 = FUN_144487040(param_1,alStackX_10 + 1);
  if (lVar2 == 0) {
    return false;
  }
  func_0x000144487820(lVar2,alStackX_10);
  if (*(longlong *)(param_1 + 0x38) == 0) {
    return alStackX_10[0] == 0;
  }
  uVar1 = FUN_144392080(alStackX_10,param_1 + 0x38);
  return (bool)uVar1;
}
```

Condition evaluation rule (verified): `0x144480730` looks up UFunction by FName `0x148ad2240`; if `[UFunction+0xd8] & 0x80 == 0` it calls ProcessEvent via slot74 (`+0x250`) with an out bool, otherwise it calls the native condition slot84 (`+0x2a0`) directly. `0x144486ff0` stores ctx weakptr at `cond+0x2c`, calls `0x144480730`, and XORs the result with the `bNegate` byte at `cond+0x28`.

## 8. BCS Command Handlers (189)

### 8.1 Annotated handler semantics

- **`BCS_ChobiCommand_AcceptDialogue`** (`0x144d7b470`, 188 B, shared with: `BCS_ChobiCommand_ChoiceDialogue`): BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool.
- **`BCS_ChobiCommand_ChoiceDialogue`** (`0x144d7b470`, 188 B, shared with: `BCS_ChobiCommand_AcceptDialogue`): BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool.
- **`BCS_ChobiCommand_Dialogue`** (`0x144d7c790`, 3639 B, shared with: `BCS_ChobiCommand_DialogueNoVoice`, `BCS_ChobiCommand_VoiceSyncDialogue`): BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.
- **`BCS_ChobiCommand_DialogueNoVoice`** (`0x144d7c790`, 3639 B, shared with: `BCS_ChobiCommand_Dialogue`, `BCS_ChobiCommand_VoiceSyncDialogue`): BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.
- **`BCS_ChobiCommand_FadeIn`** (`0x144d65f10`, 538 B, shared with: none): BCS FadeIn: reads Duration float +0x98 and Wait bool +0x9c; resolves viewport and calls slots +0x8f0/+0x900/+0x8f8, helper 0x142884850, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when Wait && Duration>0 && state flag, else 0.
- **`BCS_ChobiCommand_FadeOut`** (`0x144d661f0`, 849 B, shared with: none): BCS FadeOut: reads Duration float +0x98, Color FColor bytes +0x9c..+0x9f normalized by 0.003921569, Wait bool +0xa0; calls 0x144d66130, 0x144d5cd00/0x144d5ccc0, viewport slots +0x900/+0x8f0, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when waiting, else 0.
- **`BCS_ChobiCommand_HideFam`** (`0x144d6a050`, 66 B, shared with: none): BCS HideFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion).
- **`BCS_ChobiCommand_PlayBGM`** (`0x144d64890`, 436 B, shared with: none): BCS PlayBGM: resolves Sound InstancedStruct at +0x98 via 0x144484390, reads FadeInTime +0xa8, FadeOutTime +0xac, bKeepAfterScriptEnd +0xb0; calls audio helpers 0x144d4dc20 / 0x144d4f700 / 0x144d64500 (skip/state via 0x144d56750); returns bool.
- **`BCS_ChobiCommand_PlayFamAnim`** (`0x144d6a3b0`, 539 B, shared with: `BCS_ChobiCommand_PlayFamAnimKeepCamera`, `BCS_ChobiCommand_PlayFamAnimNoVoice`): BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.
- **`BCS_ChobiCommand_PlayFamAnimKeepCamera`** (`0x144d6a3b0`, 539 B, shared with: `BCS_ChobiCommand_PlayFamAnim`, `BCS_ChobiCommand_PlayFamAnimNoVoice`): BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.
- **`BCS_ChobiCommand_PlayFamAnimNoVoice`** (`0x144d6a3b0`, 539 B, shared with: `BCS_ChobiCommand_PlayFamAnim`, `BCS_ChobiCommand_PlayFamAnimKeepCamera`): BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.
- **`BCS_ChobiCommand_PlaySE`** (`0x144d64e40`, 550 B, shared with: none): BCS PlaySE: reads Sound +0x98, Volume/Fade/loop fields at +0xa8/+0xac/+0xb4/+0xb8/+0xbc; calls 0x144d4e820 / 0x144d4ec80 / 0x144d64a50; returns bool.
- **`BCS_ChobiCommand_PlaySearchFamAnim`** (`0x144d6c540`, 52 B, shared with: none): BCS PlaySearchFamAnim: same animation scheduling family as 0x144d6a3b0 plus helper 0x144d573c0; callback strings `HandlePlayed`/`HandleFinished`; returns 1/0.
- **`BCS_ChobiCommand_SetBGMVolume`** (`0x144d653e0`, 269 B, shared with: none): BCS SetBGMVolume: reads Volume +0x98, Duration +0x9c, Wait +0xa0; calls 0x144d65070 and 0x144d4fae0; returns 1/0 (waiting vs immediate).
- **`BCS_ChobiCommand_ShowFam`** (`0x144d6caa0`, 66 B, shared with: none): BCS ShowFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion).
- **`BCS_ChobiCommand_StopBGM`** (`0x144d65790`, 55 B, shared with: none): BCS StopBGM: reads Sound/handle field at +0x98, calls 0x144d4dc20 / 0x144d4d070; always returns 0 (immediate completion).
- **`BCS_ChobiCommand_StopSE`** (`0x144d65810`, 95 B, shared with: none): BCS StopSE: reads fields +0x98 and +0xa0, calls 0x144d4fe20; always returns 0.
- **`BCS_ChobiCommand_SubLevelBase`** (`0x144486700`, 16 B, shared with: `CBS_Command_Dialogue`): 16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase.
- **`BCS_ChobiCommand_VoiceSyncDialogue`** (`0x144d7c790`, 3639 B, shared with: `BCS_ChobiCommand_Dialogue`, `BCS_ChobiCommand_DialogueNoVoice`): BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.
- **`BCS_ChobiCommand_WaitChoice`** (`0x144d8cbb0`, 822 B, shared with: `BCS_ChobiCommand_WaitChoiceWithHelp`): BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0.
- **`BCS_ChobiCommand_WaitChoiceWithHelp`** (`0x144d8cbb0`, 822 B, shared with: `BCS_ChobiCommand_WaitChoice`): BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0.
- **`BCS_ChobiCommand_WaitNext`** (`0x144d75640`, 888 B, shared with: none): BCS WaitNext: calls 0x144d75590(cmd, &UNK_14734dc98), zeroes wait flag byte cmd+0xf8, uses 0x144b81890 and callbacks 0x144d74ec0 / 0x144d759c0; returns 1 when waiting, 0 otherwise.

### 8.2 Representative BCS pseudocode evidence

#### `BCS_ChobiCommand_Dialogue` - Execute `0x144d7c790` (3639 B)

```c
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144d7c790(longlong ****param_1)

{
  ulonglong uVar1;
  float fVar2;
  int iVar3;
  longlong *plVar4;
  longlong ***ppplVar5;
  bool bVar6;
  longlong ***ppplVar7;
  char cVar8;
  int iVar9;
  undefined4 uVar10;
  longlong lVar11;
  undefined8 *puVar12;
  longlong ****pppplVar13;
  longlong ****pppplVar14;
  undefined8 uVar15;
  longlong *plVar16;
  longlong lVar17;
  longlong lVar18;
  longlong lVar19;
/* ... truncated (557 body lines total; full decomp in work/p38/decomp_handlers/eh_144d7c790.c) ... */
```

#### `BCS_ChobiCommand_FadeIn` - Execute `0x144d65f10` (538 B)

```c
undefined8 FUN_144d65f10(longlong *param_1)

{
  bool bVar1;
  char cVar2;
  longlong lVar3;
  longlong *plVar4;
  longlong lVar5;
  longlong lVar6;
  undefined8 *puVar7;
  undefined1 auStackX_10 [8];
  undefined1 auStackX_18 [16];
  undefined4 *puVar8;
  undefined4 uVar9;
  undefined4 uStack_38;
  undefined4 uStack_34;
  undefined4 uStack_30;
  undefined4 uStack_2c;
  
  lVar3 = func_0x000144d56740();
  if (lVar3 == 0) {
    return 0;
  }
  plVar4 = (longlong *)FUN_142884850(param_1,0);
/* ... truncated (94 body lines total; full decomp in work/p38/decomp_handlers/eh_144d65f10.c) ... */
```

#### `BCS_ChobiCommand_FadeOut` - Execute `0x144d661f0` (849 B)

```c
undefined8 FUN_144d661f0(longlong *param_1)

{
  bool bVar1;
  char cVar2;
  longlong lVar3;
  longlong *plVar4;
  undefined8 *puVar5;
  float fVar6;
  undefined1 auStackX_10 [8];
  undefined1 auStackX_18 [16];
  undefined4 uVar7;
  undefined1 uVar8;
  undefined1 uVar9;
  float fStack_68;
  undefined4 uStack_64;
  undefined4 uStack_60;
  float fStack_5c;
  
  lVar3 = func_0x000144d56740();
  if (lVar3 == 0) {
    return 0;
  }
  plVar4 = (longlong *)FUN_142884850(param_1,0);
/* ... truncated (98 body lines total; full decomp in work/p38/decomp_handlers/eh_144d661f0.c) ... */
```

#### `BCS_ChobiCommand_PlayBGM` - Execute `0x144d64890` (436 B)

```c
ulonglong FUN_144d64890(longlong param_1)

{
  int iVar1;
  char cVar2;
  longlong lVar3;
  undefined8 uVar4;
  longlong lVar5;
  longlong lVar6;
  ulonglong uVar7;
  undefined8 uStackX_10;
  longlong lStackX_18;
  undefined8 uStack_38;
  float fStack_30;
  float fStack_28;
  float fStack_24;
  undefined1 uStack_20;
  undefined4 uStack_1c;
  
  lVar3 = FUN_144d4dc20();
  uVar7 = 0;
  if (lVar3 != 0) {
    uVar4 = FUN_142e45f70(0);
    lVar5 = func_0x000144484390(param_1 + 0x98,param_1,uVar4);
/* ... truncated (82 body lines total; full decomp in work/p38/decomp_handlers/eh_144d64890.c) ... */
```

#### `BCS_ChobiCommand_PlayFamAnim` - Execute `0x144d6a3b0` (539 B)

```c
undefined8 FUN_144d6a3b0(longlong *param_1)

{
  bool bVar1;
  longlong lVar2;
  longlong lVar3;
  undefined8 uVar4;
  longlong lVar5;
  undefined8 *puVar6;
  float fVar7;
  float fVar8;
  undefined8 uStackX_8;
  
  FUN_144d6a1e0();
  *(undefined1 *)(param_1 + 0x18) = 0;
  lVar2 = func_0x000144d56740(param_1);
  if (lVar2 == 0) {
    return 0;
  }
  lVar2 = FUN_144d56c10(lVar2);
  if (lVar2 == 0) {
    return 0;
  }
  lVar2 = param_1[0x14];
/* ... truncated (97 body lines total; full decomp in work/p38/decomp_handlers/eh_144d6a3b0.c) ... */
```

#### `BCS_ChobiCommand_PlaySE` - Execute `0x144d64e40` (550 B)

```c
ulonglong FUN_144d64e40(longlong param_1)

{
  char cVar1;
  int iVar2;
  char cVar3;
  undefined8 uVar4;
  longlong *plVar5;
  longlong lVar6;
  ulonglong uVar7;
  longlong lVar8;
  longlong lVar9;
  float fVar10;
  undefined8 uStackX_8;
  longlong lStackX_10;
  undefined8 uStack_48;
  char cStack_40;
  
  uVar4 = FUN_142e45f70(0);
  plVar5 = (longlong *)func_0x000144484390(param_1 + 0x98,param_1,uVar4);
  uVar7 = 0;
  if (plVar5 != (longlong *)0x0) {
    lVar6 = FUN_142e45f70(0);
    iVar2 = *(int *)(lVar6 + 0x38);
/* ... truncated (85 body lines total; full decomp in work/p38/decomp_handlers/eh_144d64e40.c) ... */
```

#### `BCS_ChobiCommand_WaitChoice` - Execute `0x144d8cbb0` (822 B)

```c
undefined8 FUN_144d8cbb0(longlong *param_1)

{
  undefined8 uVar1;
  char cVar2;
  longlong lVar3;
  longlong lVar4;
  undefined8 uVar5;
  undefined8 *puVar6;
  longlong lStackX_8;
  longlong *aplStack_48 [2];
  undefined4 uStack_38;
  undefined8 uStack_34;
  undefined1 uStack_2c;
  undefined4 uStack_28;
  undefined1 uStack_24;
  
  FUN_144d8c7b0();
  param_1[0x18] = 0;
  param_1[0x19] = 0;
  *(undefined4 *)((longlong)param_1 + 0xd9) = 0;
  *(undefined1 *)((longlong)param_1 + 0xdd) = 0;
  *(undefined4 *)(param_1 + 0x1c) = 0;
  lVar3 = func_0x000144d56740(param_1);
/* ... truncated (112 body lines total; full decomp in work/p38/decomp_handlers/eh_144d8cbb0.c) ... */
```

#### `BCS_ChobiCommand_WaitNext` - Execute `0x144d75640` (888 B)

```c
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_144d75640(longlong *param_1)

{
  bool bVar1;
  char cVar2;
  longlong lVar3;
  longlong lVar4;
  longlong lVar5;
  longlong lVar6;
  undefined8 uVar7;
  longlong *plVar8;
  undefined8 uVar9;
  longlong *plVar10;
  undefined **ppuVar11;
  undefined1 auStack_138 [32];
  undefined8 uStack_118;
  undefined1 uStack_110;
  longlong *plStack_108;
  undefined8 uStack_100;
  undefined8 uStack_f8;
  undefined4 uStack_f0;
  undefined4 uStack_ec;
/* ... truncated (178 body lines total; full decomp in work/p38/decomp_handlers/eh_144d75640.c) ... */
```

Pseudocode excerpts for **all 189 BCS commands** are embedded in `analysis/rev/eventscript_vm_functions.json` under `commands[].evidence.pseudocode_excerpt` (with summary `signature`, `returns`, `callees`, `offsets`, `strings`).

### 8.3 Full BCS command handler table

| Class | Execute VA | Size | Ctor | Reg func | Own schema props | Exports | Semantics / evidence summary |
|---|---|---|---|---|---|---|---|
| `BCS_ChobiCommand_AcceptDialogue` | `0x144d7b470` | 188 | `0x144d7b410` | `0x144cc4f00` | - | 3 | BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, ... |
| `BCS_ChobiCommand_AchieveEnding` | `0x144d72190` | 542 | `0x144d72160` | `0x144cbf500` | EndingID:Int | 11 | ulonglong FUN_144d72190(longlong *param_1); ret=uVar8 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x14141a2a0,0x142f072e0,0x144cbf6b0,0x144cfba40 |
| `BCS_ChobiCommand_Achievement` | `0x144d723e0` | 194 | `0x144d723b0` | `0x144cbf9a0` | AchievementId:Name | 2 | ulonglong FUN_144d723e0(longlong *param_1); ret=uVar2 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144cbf6b0,0x14141a2a0,0x142f072e0,0x144d723e0 |
| `BCS_ChobiCommand_AddCoin` | `0x144d724e0` | 90 | `0x144d724b0` | `0x144cbffa0` | Amount:Int | 1 | undefined1 FUN_144d724e0(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d724e0,0x144e12810 |
| `BCS_ChobiCommand_AddGlass` | `0x144d6cc20` | 178 | `0x144d6cbe0` | `0x144cc0480` | DrinkID:Int, PlacedBy:Enum<EBCS_ChobiGlassPlacer> | 4 | ulonglong FUN_144d6cc20(longlong param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x98,0x9c; calls=0x144d56740,0x144d56c10,0x144d56ca0,0x144d56cb0 |
| `BCS_ChobiCommand_AddPlayerRotation` | `0x144d703e0` | 1013 | `0x144d703a0` | `0x144cc0de0` | - | 0 | ulonglong FUN_144d703e0(longlong param_1); ret=0,uVar23 & 0xffffffffffffff00; offs=0x98,0x9c,0xa0,0xa4,0xa8; calls=0x144d56740,0x14125b5d0,0x14125c... |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | `0x144d72570` | 90 | `0x144d72540` | `0x144cc1200` | Count:Int | 4 | uint FUN_144d72570(longlong param_1); ret=0,uVar2 & 0xffffff00; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d72570,0x144e0a690 |
| `BCS_ChobiCommand_ApplyBattleStartBonus` | `0x144d72600` | 42 | `0x144d725d0` | `0x144cc1660` | - | 1 | undefined1 FUN_144d72600(void); ret=0; calls=0x144d56740,0x144d56ca0,0x144d72600,0x144deb400 |
| `BCS_ChobiCommand_ApproveLevelAdvance` | `0x144d72660` | 171 | `0x144d72630` | `0x144cc1ce0` | - | 1 | ulonglong FUN_144d72660(longlong *param_1); ret=uVar2 & 0xffffffffffffff00; offs=0x170; calls=0x144cff6e0,0x14141a2a0,0x142f072e0,0x144d72660 |
| `BCS_ChobiCommand_ArrangeGlassesSymmetric` | `0x144d6cd10` | 164 | `0x144d6cce0` | `0x144cc24c0` | SpacingScale:Float | 1 | ulonglong FUN_144d6cd10(longlong param_1); ret=uVar3 & 0xffffffffffffff00,0; offs=0x98; calls=0x14141a2a0,0x144d56740,0x144d56ca0,0x144d6cd10 |
| `BCS_ChobiCommand_BoardEndFaceToCamera` | `0x144d72b10` | 45 | `0x144d72710` | `0x144cc2a40` | - | 2 | undefined1 FUN_144d72b10(undefined8 param_1); ret=0; calls=0x141304720,0x144d72770,0x144d72b10 |
| `BCS_ChobiCommand_BoardFaceToCamera` | `0x144d72b40` | 45 | `0x144d72740` | `0x144cc2960` | - | 2 | undefined1 FUN_144d72b40(undefined8 param_1); ret=0; calls=0x141304720,0x144d72770,0x144d72b40 |
| `BCS_ChobiCommand_BreakAllGlasses` | `0x144d6ce20` | 1395 | `0x144d6cdc0` | `0x144cc3180` | Effect:Struct<InstancedStruct>, Offset:Struct<Vector>, Scale:Float | 1 | void FUN_144d6ce20(longlong *param_1); ret=; offs=0x13,0x170,0x18,0xa8,0xb0,0xb8; calls=0x144c31740,0x144d37880,0x14115d520,0x1411c4430 |
| `BCS_ChobiCommand_CameraShake` | `0x144d65b00` | 726 | `0x144d65870` | `0x144cc3cf0` | Rig:Struct<InstancedStruct>, Duration:Float, Wait:Bool, CameraManager:Object | 8 | undefined8 FUN_144d65b00(longlong *param_1); ret=1,0; offs=0x13,0x15,0x170,0x18,0xa8,0xac,0xb0,0xb8; calls=0x14141a2a0,0x141502df0,0x144b05120,0x14... |
| `BCS_ChobiCommand_ChangeComicImage` | `0x144d7ad20` | 840 | `0x144d7a7c0` | `0x144cc40f0` | Image:Struct<InstancedStruct>, FullMode:Bool, Transition:Enum<EBCS_ChobiComicTransition>, Duration:Float, Wait:Bool | 58 | undefined8 FUN_144d7ad20(longlong *param_1); ret=0,1; offs=0x13,0x170,0x1b,0xac,0xb0,0xb4,0xbc,0xc8; calls=0x14141a2a0,0x141502df0,0x142f1dc60,0x14... |
| `BCS_ChobiCommand_ChoiceDialogue` | `0x144d7b470` | 188 | `0x144d7b440` | `0x144cc4e20` | - | 1 | BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, ... |
| `BCS_ChobiCommand_ClearFamRoomMorningTalk` | `0x144d72ba0` | 68 | `0x144d72b70` | `0x144cc52f0` | - | 1 | undefined1 FUN_144d72ba0(void); ret=0; calls=0x144d56740,0x144d56d30,0x144d72ba0,0x144e06500 |
| `BCS_ChobiCommand_ClearVoiceEffect` | `0x144d64420` | 215 | `0x144d643f0` | `0x144cc55b0` | Fade:Float | 4 | ulonglong FUN_144d64420(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144d2e100,0x14141a2a0,0x142f072e0,0x144d51c90 |
| `BCS_ChobiCommand_ComicBlackOut` | `0x144d7b680` | 683 | `0x144d7b590` | `0x144cc5930` | Duration:Float, Color:Struct<Color>, Wait:Bool | 31 | undefined8 FUN_144d7b680(longlong *param_1); ret=1,0; offs=0x13,0x170,0x9c,0x9d,0x9e,0x9f,0xa0,0xa4; calls=0x14141a2a0,0x141504aa0,0x144d61f60,0x14... |
| `BCS_ChobiCommand_ContinueGame` | `0x144d72c20` | 420 | `0x144d72bf0` | `0x144cc5d30` | - | 0 | ulonglong FUN_144d72c20(void); ret=0,uVar6 & 0xffffffffffffff00; calls=0x144c88440,0x144cff6e0,0x14115eb50,0x1411c4430 |
| `BCS_ChobiCommand_ContinueToGameLevelOnRetry` | `0x144d72e00` | 230 | `0x144d72dd0` | `0x144cc6110` | - | 0 | ulonglong FUN_144d72e00(longlong *param_1); ret=uVar2 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d72e00 |
| `BCS_ChobiCommand_CountUpFamAlcoholMax` | `0x144d69520` | 589 | `0x144d69380` | `0x144cc66f0` | Duration:Float, WaitForFade:Bool, StepSound:Struct<InstancedStruct>, MaxStepSounds:Int, ResolvedStepSound:Object | 3 | undefined8 FUN_144d69520(longlong *param_1); ret=1,0; offs=0x100,0x14,0x170,0x1d,0x1e,0x2e8,0xa0,0xa8; calls=0x14141a2a0,0x141502df0,0x142e45f70,0x... |
| `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel` | `0x144d69520` | 589 | `0x144d69e80` | `0x144cc7210` | - | 0 | undefined8 FUN_144d69520(longlong *param_1); ret=1,0; offs=0x100,0x14,0x170,0x1d,0x1e,0x2e8,0xa0,0xa8; calls=0x14141a2a0,0x141502df0,0x142e45f70,0x... |
| `BCS_ChobiCommand_DestroyActor` | `0x144d622b0` | 950 | `0x144d62280` | `0x144cc7810` | Name:Name | 3 | ulonglong FUN_144d622b0(longlong *param_1); ret=0,uVar9 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x1411c4430,0x14141a2a0,0x14113caa0,0x141ef2100 |
| `BCS_ChobiCommand_Dialogue` | `0x144d7c790` | 3639 | `0x144d7bee0` | `0x144cc4a00` | WaitTimeAfterFinishTextAnimation:Float, Auto:Bool, MaxWaitSeconds:Float, TextSpeed:Float, Style:Enum<EBCS_DialogueStyle>, Voice:Struct<InstancedStruct>, VoiceComponent:Object | 978 | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0... |
| `BCS_ChobiCommand_DialogueNoVoice` | `0x144d7c790` | 3639 | `0x144d7e720` | `0x144cbf0d0` | - | 42 | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0... |
| `BCS_ChobiCommand_DisableGameMenu` | `0x144d7e780` | 82 | `0x144d7e750` | `0x144cbf3f0` | - | 0 | undefined1 FUN_144d7e780(longlong *param_1); ret=0; offs=0x170,0x6; calls=0x141504aa0,0x144d7e780,0x144dbdc30,0x144dc1d20 |
| `BCS_ChobiCommand_DisablePlayerControl` | `0x144d70810` | 162 | `0x144d707e0` | `0x144cbf7a0` | - | 1 | ulonglong FUN_144d70810(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x170,0x6; calls=0x141504aa0,0x142faec90,0x144cfd3b0,0x144d70810 |
| `BCS_ChobiCommand_EnableDrunkEffect` | `0x144d65e30` | 154 | `0x144d65e00` | `0x144cbfe60` | Enabled:Bool | 9 | undefined1 FUN_144d65e30(longlong param_1); ret=0; offs=0x98; calls=0x141303e40,0x144cf4c20,0x144d56740,0x144d56ca0 |
| `BCS_ChobiCommand_EnableGameMenu` | `0x144d7e810` | 82 | `0x144d7e7e0` | `0x144cc0340` | - | 0 | undefined1 FUN_144d7e810(longlong *param_1); ret=0; offs=0x170,0x6; calls=0x141504aa0,0x144d7e810,0x144dbdc30,0x144dc1d20 |
| `BCS_ChobiCommand_EnablePlayerControl` | `0x144d708f0` | 162 | `0x144d708c0` | `0x144cc0bc0` | - | 5 | ulonglong FUN_144d708f0(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x170,0x6; calls=0x141504aa0,0x142faec90,0x144cfd3b0,0x144d708f0 |
| `BCS_ChobiCommand_EndBoardDrinkPreview` | `0x144d709d0` | 42 | `0x144d709a0` | `0x144cc0f60` | - | 2 | undefined1 FUN_144d709d0(void); ret=0; calls=0x144d56740,0x144d56dc0,0x144d709d0,0x144e189a0 |
| `BCS_ChobiCommand_EndComic` | `0x144d7e8a0` | 513 | `0x144d7e870` | `0x144cc1430` | - | 4 | ulonglong FUN_144d7e8a0(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x170,0x6; calls=0x144d61f60,0x141178c10,0x1411c4430,0x1413ee610 |
| `BCS_ChobiCommand_EndMainGame` | `0x144d72f20` | 56 | `0x144d72ef0` | `0x144cc1ab0` | - | 1 | undefined1 FUN_144d72f20(undefined8 param_1); ret=0; calls=0x144d56740,0x144d56ca0,0x144d72f20,0x144defc00 |
| `BCS_ChobiCommand_FadeIn` | `0x144d65f10` | 538 | `0x144d65ed0` | `0x144cc2140` | Duration:Float, Wait:Bool | 247 | BCS FadeIn: reads Duration float +0x98 and Wait bool +0x9c; resolves viewport and calls slots +0x8f0/+0x900/+0x8f8, helper 0x142884850, and 0x144de... |
| `BCS_ChobiCommand_FadeOut` | `0x144d661f0` | 849 | `0x144d661b0` | `0x144cc2630` | Duration:Float, Color:Struct<Color>, Wait:Bool | 74 | BCS FadeOut: reads Duration float +0x98, Color FColor bytes +0x9c..+0x9f normalized by 0.003921569, Wait bool +0xa0; calls 0x144d66130, 0x144d5cd00... |
| `BCS_ChobiCommand_Flash` | `0x144d66700` | 822 | `0x144d666c0` | `0x144cc2dc0` | - | 0 | undefined8 FUN_144d66700(longlong *param_1); ret=0,1; offs=0x13,0x170,0x99,0x9a,0x9b,0x9c,0xa0,0xa1; calls=0x14141a2a0,0x144ce5db0,0x144d61f60,0x14... |
| `BCS_ChobiCommand_HideBoard` | `0x144d72f90` | 151 | `0x144d72f60` | `0x144cc3040` | Speed:Float | 7 | ulonglong FUN_144d72f90(longlong param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x98; calls=0x141303e40,0x144ccbfa0,0x144d56740,0x144d56ca0 |
| `BCS_ChobiCommand_HideComicBlackOut` | `0x144d7eb50` | 609 | `0x144d7eab0` | `0x144cc3400` | Duration:Float, Wait:Bool | 11 | undefined8 FUN_144d7eb50(longlong *param_1); ret=1,0; offs=0x13,0x14,0x170,0x9c; calls=0x141504aa0,0x14141a2a0,0x144d61f60,0x141178c10 |
| `BCS_ChobiCommand_HideDeathCall` | `0x144d7ee70` | 264 | `0x144d7ee30` | `0x144cc35f0` | FadeSeconds:Float, Wait:Bool | 1 | undefined8 FUN_144d7ee70(longlong *param_1); ret=0,1; offs=0x13,0x170,0x9c; calls=0x144ce5640,0x14141a2a0,0x142f072e0,0x144d563d0 |
| `BCS_ChobiCommand_HideEnding` | `0x144d7f010` | 475 | `0x144d7ef80` | `0x144cc3ac0` | FadeSeconds:Float, KeepBackSeconds:Float, Wait:Bool, ActiveWidget:Object | 11 | undefined8 FUN_144d7f010(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa0,0xa8,0xb0; calls=0x14141a2a0,0x141176cc0,0x1413ee610,0x143dbe0a0 |
| `BCS_ChobiCommand_HideFam` | `0x144d6a050` | 66 | `0x144d6a020` | `0x144cd5610` | - | 0 | BCS HideFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion). |
| `BCS_ChobiCommand_HideFrame` | `0x144d7f270` | 390 | `0x144d7f240` | `0x144cd5a70` | - | 10 | ulonglong FUN_144d7f270(longlong *param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x170; calls=0x144d61f60,0x141178c10,0x1411c4430,0x1413ee610 |
| `BCS_ChobiCommand_HideFullscreenMovie` | `0x144d7f430` | 158 | `0x144d7f400` | `0x144cd5d20` | - | 3 | ulonglong FUN_144d7f430(longlong *param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x170; calls=0x144ce9180,0x14141a2a0,0x142f072e0,0x144d5a0c0 |
| `BCS_ChobiCommand_HideGlowImages` | `0x144d7f500` | 213 | `0x144d7f4d0` | `0x144cd5fc0` | FadeSeconds:Float | 1 | ulonglong FUN_144d7f500(longlong *param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144ce4b10,0x14141a2a0,0x142f072e0,0x144d56750 |
| `BCS_ChobiCommand_HideInputGuide` | `0x144d7f610` | 482 | `0x144d7f5e0` | `0x144cd6340` | - | 1 | ulonglong FUN_144d7f610(longlong *param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x170; calls=0x143dbe0a0,0x144d61f60,0x141178c10,0x1411c4430 |
| `BCS_ChobiCommand_HideNoise` | `0x144d7f830` | 213 | `0x144d7f800` | `0x144cd6650` | FadeSeconds:Float | 2 | ulonglong FUN_144d7f830(longlong *param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144ce4b10,0x14141a2a0,0x142f072e0,0x144d56750 |
| `BCS_ChobiCommand_HideOverkillBonus` | `0x144d8a200` | 136 | `0x144d8a1a0` | `0x144ce0550` | - | 2 | ulonglong FUN_144d8a200(longlong *param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x170; calls=0x144d0a140,0x14141a2a0,0x144d61d40,0x144d8a200 |
| `BCS_ChobiCommand_HidePlayerAnim` | `0x144d70a30` | 360 | `0x144d70a00` | `0x144cd69e0` | - | 2 | ulonglong FUN_144d70a30(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x144d61f60,0x141178c10,0x1411c4430,0x1413ee610 |
| `BCS_ChobiCommand_HideScreenImage` | `0x144d7f940` | 213 | `0x144d7f910` | `0x144cd6ce0` | FadeSeconds:Float | 2 | ulonglong FUN_144d7f940(longlong *param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144ce6800,0x14141a2a0,0x142f072e0,0x144d56750 |
| `BCS_ChobiCommand_HideSearchFam` | `0x144d6a0d0` | 70 | `0x144d6a0a0` | `0x144cd6f80` | - | 17 | undefined1 FUN_144d6a0d0(void); ret=0; calls=0x144d56740,0x144d56c10,0x144d573c0,0x144d6a0d0 |
| `BCS_ChobiCommand_HideStaffRoll` | `0x144d7fa50` | 213 | `0x144d7fa20` | `0x144cd7220` | - | 0 | ulonglong FUN_144d7fa50(longlong *param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144ce4110,0x14141a2a0,0x142f072e0,0x144d56750 |
| `BCS_ChobiCommand_HideSubLevel` | `0x144d6f6b0` | 160 | `0x144d6f680` | `0x144cd4810` | - | 12 | undefined8 FUN_144d6f6b0(longlong param_1); ret=1,0; offs=0xa8; calls=0x1429fb590,0x142a06b30,0x144d6f6b0,0x144d6fbd0 |
| `BCS_ChobiCommand_HideWhiteOut` | `0x144d7fb60` | 213 | `0x144d7fb30` | `0x144cd4ab0` | Duration:Float | 8 | ulonglong FUN_144d7fb60(longlong *param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144ce4b10,0x14141a2a0,0x142f072e0,0x144d56750 |
| `BCS_ChobiCommand_LockInput` | `0x144d70bd0` | 131 | `0x144d70ba0` | `0x144cd4d50` | Seconds:Float | 2 | undefined1 FUN_144d70bd0(longlong param_1); ret=0; offs=0x98; calls=0x141304720,0x144d70bd0,0x144de49e0,0x144de5440 |
| `BCS_ChobiCommand_MarkPaintingSeen` | `0x144d73060` | 107 | `0x144d73030` | `0x144cd4ff0` | PaintingID:Name | 3 | undefined1 FUN_144d73060(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d73060,0x144e06500 |
| `BCS_ChobiCommand_MarkRabbitMemoAcquired` | `0x144d73100` | 42 | `0x144d730d0` | `0x144cd5290` | - | 0 | undefined1 FUN_144d73100(void); ret=0; calls=0x144d56740,0x144d56d30,0x144d73100,0x144e0d9c0 |
| `BCS_ChobiCommand_MarkTipAcquired` | `0x144d73160` | 55 | `0x144d73130` | `0x144cd5530` | ID:Name | 4 | undefined1 FUN_144d73160(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d73160,0x144e0dc30 |
| `BCS_ChobiCommand_MoveComicImage` | `0x144d7fc90` | 566 | `0x144d7fc40` | `0x144cd58b0` | Offset:Struct<Vector2D>, Scale:Float, Duration:Float, Ease:Enum<EBCS_ChobiEase>, Wait:Bool | 6 | undefined8 FUN_144d7fc90(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa0,0xa4,0xa8,0xac,0xb0; calls=0x144d61f60,0x141178c10,0x1411c4430,0x14... |
| `BCS_ChobiCommand_PauseMovie` | `0x144d800b0` | 154 | `0x144d80080` | `0x144cd5e00` | - | 1 | ulonglong FUN_144d800b0(void); ret=uVar3 & 0xffffffffffffff00; calls=0x1413ee610,0x143c2dd20,0x143c2ef70,0x144cee190 |
| `BCS_ChobiCommand_PlayBGM` | `0x144d64890` | 436 | `0x144d646d0` | `0x144cd6180` | Sound:Struct<InstancedStruct>, FadeInTime:Float, FadeOutTime:Float, bKeepAfterScriptEnd:Bool | 38 | BCS PlayBGM: resolves Sound InstancedStruct at +0x98 via 0x144484390, reads FadeInTime +0xa8, FadeOutTime +0xac, bKeepAfterScriptEnd +0xb0; calls a... |
| `BCS_ChobiCommand_PlayCameraOffset` | `0x144d66a80` | 281 | `0x144d66a40` | `0x144cd6500` | - | 0 | ulonglong FUN_144d66a80(longlong *param_1); ret=uVar9 & 0xffffffffffffff00; offs=0x13,0x170,0xa8; calls=0x142780570,0x141303e40,0x142884850,0x14448... |
| `BCS_ChobiCommand_PlayFamAnim` | `0x144d6a3b0` | 539 | `0x144d6a120` | `0x144cd6730` | Anim:Struct<InstancedStruct>, Wait:Bool, MaxWaitSeconds:Float, HoldFirstFrame:Float, AnimationProxy:Object | 95 | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x14... |
| `BCS_ChobiCommand_PlayFamAnimKeepCamera` | `0x144d6a3b0` | 539 | `0x144d6a900` | `0x144cd75c0` | - | 2 | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x14... |
| `BCS_ChobiCommand_PlayFamAnimNoVoice` | `0x144d6a3b0` | 539 | `0x144d6b7c0` | `0x144cd7400` | NoAnimationObjects:Bool, PlayerAnim:Struct<InstancedStruct>, PlayerAnimMaxFrame:Int, PlayerAnimAutoRemove:Bool, CameraOffsetOnPlay:Bool, CameraOffset:Struct<Vector>, Script:Struct<InstancedStruct> | 6 | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x14... |
| `BCS_ChobiCommand_PlayFamFlipbook` | `0x144d6bde0` | 148 | `0x144d6bda0` | `0x144cd7cb0` | - | 0 | ulonglong FUN_144d6bde0(longlong param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x98,0xa8,0xb0,0xb8; calls=0x144d56740,0x144d6bd30,0x144cf5940,0x14... |
| `BCS_ChobiCommand_PlayFamTrickCutIn` | `0x144d6c2b0` | 601 | `0x144d6c0e0` | `0x144cd7f50` | Table:Struct<InstancedStruct> | 1 | ulonglong FUN_144d6c2b0(longlong *param_1); ret=uVar10 & 0xffffffffffffff00; offs=0x13,0x170; calls=0x14141a2a0,0x1411c4430,0x144ce79b0,0x144d01cd0 |
| `BCS_ChobiCommand_PlayFullscreenFlipbook` | `0x144d809c0` | 837 | `0x144d804d0` | `0x144cd8200` | Flipbook:Struct<InstancedStruct>, Wait:Bool, Loop:Bool, Opacity:Float, FadeIn:Float, FadeOut:Float, Height:Float, MaxWaitSeconds:Float | 1 | undefined8 FUN_144d809c0(longlong *param_1); ret=0,1; offs=0x13,0x170,0x18,0x1a,0x98,0xa0,0xa8,0xa9; calls=0x14141a2a0,0x141502df0,0x14447cc90,0x14... |
| `BCS_ChobiCommand_PlayFullscreenMovie` | `0x144d812a0` | 675 | `0x144d80f90` | `0x144cd84d0` | Movie:Struct<InstancedStruct>, Wait:Bool, KeepOnEnd:Bool, ChromaKey:Bool, MaxWaitSeconds:Float | 9 | undefined8 FUN_144d812a0(longlong *param_1); ret=0,1; offs=0x13,0x16,0x170,0x18,0xa8,0xa9,0xaa,0xac; calls=0x14141a2a0,0x141502df0,0x143c1d6a0,0x14... |
| `BCS_ChobiCommand_PlayMovie` | `0x144d81860` | 1038 | `0x144d81600` | `0x144cd8940` | Movie:Struct<InstancedStruct>, WaitForStart:Bool, MaxWaitSeconds:Float, AnimationProxy:Object | 13 | undefined8 FUN_144d81860(longlong param_1); ret=0,1; offs=0x98,0xa8,0xac,0xb0,0xb8,0xc0,0xc8; calls=0x141304350,0x14141a2a0,0x141486b20,0x141502df0 |
| `BCS_ChobiCommand_PlayPlayerAnim` | `0x144d70cb0` | 133 | `0x144d70c60` | `0x144cd3600` | Anim:Struct<InstancedStruct>, Loop:Bool, MaxFrame:Int, AutoRemove:Bool | 11 | ulonglong FUN_144d70cb0(longlong param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x98,0xa8,0xac,0xb0; calls=0x1423e3b80,0x144484390,0x144d70cb0,0x14... |
| `BCS_ChobiCommand_PlaySE` | `0x144d64e40` | 550 | `0x144d64c20` | `0x144cd38a0` | Sound:Struct<InstancedStruct>, Volume:Float, Name:Name, Loop:Bool, FadeInTime:Float, bKeepAfterScriptEnd:Bool | 116 | BCS PlaySE: reads Sound +0x98, Volume/Fade/loop fields at +0xa8/+0xac/+0xb4/+0xb8/+0xbc; calls 0x144d4e820 / 0x144d4ec80 / 0x144d64a50; returns bool. |
| `BCS_ChobiCommand_PlaySearchFamAnim` | `0x144d6c540` | 52 | `0x144d6c510` | `0x144cd3c40` | - | 309 | BCS PlaySearchFamAnim: same animation scheduling family as 0x144d6a3b0 plus helper 0x144d573c0; callback strings `HandlePlayed`/`HandleFinished`; r... |
| `BCS_ChobiCommand_PlaySequence` | `0x144d673b0` | 498 | `0x144d66ba0` | `0x144cd3ef0` | Sequence:Struct<InstancedStruct>, HideHud:Bool, HidePlayer:Bool, SequencePlayer:Object, SequenceActor:Object | 1 | undefined8 FUN_144d673b0(longlong param_1); ret=1,0; offs=0x98,0xa8,0xa9,0xb0,0xb8,0xc0; calls=0x141304350,0x14141a2a0,0x1443b2600,0x144c9b3c0 |
| `BCS_ChobiCommand_PlaySkillMovie` | `0x144d81e90` | 1407 | `0x144d81d30` | `0x144cd4650` | Movie:Struct<InstancedStruct>, Script:Struct<InstancedStruct>, MaxWaitSeconds:Float, ActiveWidget:Object | 2 | undefined8 FUN_144d81e90(longlong *param_1); ret=0,1; offs=0x13,0x15,0x170,0x1a,0x6,0x90,0xa8,0xb0; calls=0x14141a2a0,0x141504aa0,0x143c1d6a0,0x144... |
| `BCS_ChobiCommand_PlayStaffRoll` | `0x144d82ad0` | 1851 | `0x144d828e0` | `0x144cd7300` | Data:Struct<InstancedStruct>, Wait:Bool, KeepOnEnd:Bool, FadeSeconds:Float, MaxWaitSeconds:Float | 2 | void FUN_144d82ad0(longlong *param_1); ret=; offs=0x118,0x13,0x17,0x170,0x18,0x19,0x1a,0x1b; calls=0x14141a2a0,0x1411c4430,0x141179050,0x141502df0 |
| `BCS_ChobiCommand_PreloadClass` | `0x144d731e0` | 310 | `0x144d731a0` | `0x144cd7790` | Class:Struct<InstancedStruct>, Hold:Float | 2 | ulonglong FUN_144d731e0(longlong *param_1); ret=in_RAX & 0xffffffffffffff00; offs=0x170,0x98,0xa0,0xa8; calls=0x14447ca80,0x144cc42f0,0x14141a2a0,0... |
| `BCS_ChobiCommand_PreloadFamAnim` | `0x144d6c720` | 258 | `0x144d6c580` | `0x144cd7a90` | Anim:Struct<GameplayTag>, Wait:Bool, MaxWaitSeconds:Float, PreloadProxy:Object | 2 | undefined8 FUN_144d6c720(longlong param_1); ret=0,1; offs=0x98,0xa0,0xa4,0xa8,0xb0; calls=0x141304350,0x14141a2a0,0x144c9b3c0,0x144d563d0 |
| `BCS_ChobiCommand_PreloadFamTrickCutIn` | `0x144d6c8e0` | 385 | `0x144d6c8b0` | `0x144cd7d90` | Table:Struct<InstancedStruct> | 1 | ulonglong FUN_144d6c8e0(longlong *param_1); ret=uVar9 & 0xffffffffffffff00; offs=0x13,0x170; calls=0x1411c4430,0x144ce79b0,0x144d01cd0,0x14141a2a0 |
| `BCS_ChobiCommand_PreloadMovie` | `0x144d83600` | 586 | `0x144d834e0` | `0x144cd8030` | Movie:Struct<InstancedStruct>, Wait:Bool, MaxWaitSeconds:Float | 2 | undefined8 FUN_144d83600(longlong param_1); ret=1,0; offs=0x30,0x98,0xa8,0xac,0xb0,0xb8; calls=0x141504aa0,0x14141a2a0,0x141304350,0x1443bb220 |
| `BCS_ChobiCommand_PrepareBoardDrinkPreview` | `0x144d70fb0` | 42 | `0x144d70f80` | `0x144cd83f0` | - | 2 | undefined1 FUN_144d70fb0(void); ret=0; calls=0x144d56740,0x144d56dc0,0x144d70fb0,0x144e1b770 |
| `BCS_ChobiCommand_QuitGame` | `0x144d73350` | 58 | `0x144d73320` | `0x144cd8690` | - | 0 | ulonglong FUN_144d73350(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x1428848a0,0x142978a40,0x144d73350 |
| `BCS_ChobiCommand_RadialBlur` | `0x144d67660` | 655 | `0x144d675f0` | `0x144cd8860` | Strength:Float, Target:Name, CenterX:Float, CenterY:Float, In:Float, Duration:Float, Wait:Bool | 1 | undefined8 FUN_144d67660(longlong *param_1); ret=1,0; offs=0x16,0x170,0x98,0x9c,0xa4,0xac,0xb0,0xb4; calls=0x1411c4430,0x14141a2a0,0x1426167d0,0x14... |
| `BCS_ChobiCommand_RecordOneNight` | `0x144d733c0` | 68 | `0x144d73390` | `0x144cd8b10` | - | 2 | undefined1 FUN_144d733c0(void); ret=0; calls=0x144d56740,0x144d56d30,0x144d733c0,0x144e06500 |
| `BCS_ChobiCommand_ReleaseWinCamera` | `0x144d67920` | 244 | `0x144d678f0` | `0x144cd3520` | - | 6 | ulonglong FUN_144d67920(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x170; calls=0x144d01be0,0x14141a2a0,0x142f072e0,0x144d67920 |
| `BCS_ChobiCommand_RemoveAllGlasses` | `0x144d6d3d0` | 421 | `0x144d6d3a0` | `0x144cd37c0` | - | 8 | ulonglong FUN_144d6d3d0(void); ret=0,uVar6 & 0xffffffffffffff00; calls=0x14115d520,0x1411c4430,0x14141a2a0,0x144af5a90 |
| `BCS_ChobiCommand_RemoveKeyItem` | `0x144d73440` | 330 | `0x144d73410` | `0x144cd3b60` | - | 0 | ulonglong FUN_144d73440(longlong *param_1); ret=uVar7 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x14141a2a0,0x142f072e0,0x144cfba40,0x144cff6e0 |
| `BCS_ChobiCommand_RemoveRandomGlass` | `0x144d6d5b0` | 519 | `0x144d6d580` | `0x144cd3e10` | - | 0 | ulonglong FUN_144d6d5b0(void); ret=0,uVar5 & 0xffffffffffffff00; calls=0x14141a2a0,0x14113f360,0x1411c4430,0x144d56740 |
| `BCS_ChobiCommand_ResetCameraOffset` | `0x144d67a60` | 199 | `0x144d67a20` | `0x144cd41a0` | Duration:Float, Ease:Enum<EBCS_ChobiEase>, Wait:Bool | 4 | undefined8 FUN_144d67a60(longlong *param_1); ret=1,0; offs=0x13,0x170,0x98,0x9c,0x9d; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d67a60 |
| `BCS_ChobiCommand_ResetDepthOfField` | `0x144d67b70` | 152 | `0x144d67b30` | `0x144cd4480` | Duration:Float, Wait:Bool | 34 | undefined8 FUN_144d67b70(longlong *param_1); ret=1,0; offs=0x13,0x170,0x98,0x9c; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d67b70 |
| `BCS_ChobiCommand_ResetRadialBlur` | `0x144d67c50` | 178 | `0x144d67c10` | `0x144cd4730` | - | 0 | undefined8 FUN_144d67c50(longlong *param_1); ret=1,0; offs=0x13,0x170,0x9c; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d56750 |
| `BCS_ChobiCommand_ResetScreenDark` | `0x144d67d50` | 152 | `0x144d67d10` | `0x144cd49d0` | Duration:Float, Wait:Bool | 1 | undefined8 FUN_144d67d50(longlong *param_1); ret=1,0; offs=0x13,0x170,0x98,0x9c; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d67d50 |
| `BCS_ChobiCommand_ResetVignette` | `0x144d67e30` | 152 | `0x144d67df0` | `0x144cd4c70` | Duration:Float, Wait:Bool | 10 | undefined8 FUN_144d67e30(longlong *param_1); ret=1,0; offs=0x13,0x170,0x98,0x9c; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d67e30 |
| `BCS_ChobiCommand_RestartMainGame` | `0x144d735c0` | 56 | `0x144d73590` | `0x144cd4f10` | - | 1 | undefined1 FUN_144d735c0(undefined8 param_1); ret=0; calls=0x144d56740,0x144d56ca0,0x144d735c0,0x144df5ed0 |
| `BCS_ChobiCommand_ResumeSearchMode` | `0x144d73630` | 56 | `0x144d73600` | `0x144cd51b0` | - | 1 | undefined1 FUN_144d73630(undefined8 param_1); ret=0; calls=0x144d56740,0x144d56dc0,0x144d73630,0x144e1e040 |
| `BCS_ChobiCommand_RetryFromLastBattleOnRetry` | `0x144d736a0` | 225 | `0x144d73670` | `0x144cd5370` | - | 1 | ulonglong FUN_144d736a0(longlong *param_1); ret=0,uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d736a0 |
| `BCS_ChobiCommand_RetryFromPreviousSearchOnRetry` | `0x144d73790` | 225 | `0x144d73760` | `0x144cd56f0` | - | 2 | ulonglong FUN_144d73790(longlong *param_1); ret=0,uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d73790 |
| `BCS_ChobiCommand_RetryFromSearchOnRetry` | `0x144d73880` | 232 | `0x144d73850` | `0x144cd5990` | - | 6 | ulonglong FUN_144d73880(longlong *param_1); ret=0,uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d73880 |
| `BCS_ChobiCommand_ReturnToTitle` | `0x144d73970` | 447 | `0x144d73940` | `0x144cd5c40` | - | 0 | ulonglong FUN_144d73970(longlong param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x98; calls=0x144c88440,0x144cff6e0,0x14115eb50,0x14115ec10 |
| `BCS_ChobiCommand_RotatePlayer` | `0x144d71020` | 1013 | `0x144d70fe0` | `0x144cd60a0` | - | 0 | ulonglong FUN_144d71020(longlong param_1); ret=0,uVar23 & 0xffffffffffffff00; offs=0x98,0x9c,0xa0,0xa4,0xa8; calls=0x144d56740,0x14125b5d0,0x14125c... |
| `BCS_ChobiCommand_RunSkillEffect` | `0x144d83a10` | 930 | `0x144d83910` | `0x144cd6420` | - | 0 | undefined8 FUN_144d83a10(longlong *param_1); ret=1,0; offs=0x16,0x170,0x90,0x98,0x9c,0xa0,0xa8,0xb1; calls=0x144d5ab10,0x144c5a0f0,0x14141a2a0,0x14... |
| `BCS_ChobiCommand_SendEvent` | `0x144d73b60` | 59 | `0x144d73b30` | `0x144cd6900` | - | 0 | ulonglong FUN_144d73b60(longlong *param_1); ret=in_RAX & 0xffffffffffffff00; offs=0x2e8,0x98; calls=0x144d5a8e0,0x144d73b60 |
| `BCS_ChobiCommand_SetActorLocation` | `0x144d626c0` | 998 | `0x144d62670` | `0x144cd6b20` | - | 0 | ulonglong FUN_144d626c0(longlong *param_1); ret=0,uVar9 & 0xffffffffffffff00; offs=0x14,0x170,0x98,0xb8; calls=0x1411c4430,0x14141a2a0,0x14113caa0,... |
| `BCS_ChobiCommand_SetActorTexture` | `0x144d62b00` | 1015 | `0x144d62ab0` | `0x144cd6dc0` | Name:Name, Texture:Struct<InstancedStruct>, Parameter:Name | 1 | void FUN_144d62b00(longlong *param_1); ret=; offs=0x14,0x170,0x98,0xa0,0xa8,0xb0; calls=0x14141a2a0,0x1411c4430,0x1426167d0,0x142f1dc60 |
| `BCS_ChobiCommand_SetBGMVolume` | `0x144d653e0` | 269 | `0x144d65230` | `0x144cd7060` | Volume:Float, Duration:Float, Wait:Bool | 59 | BCS SetBGMVolume: reads Volume +0x98, Duration +0x9c, Wait +0xa0; calls 0x144d65070 and 0x144d4fae0; returns 1/0 (waiting vs immediate). |
| `BCS_ChobiCommand_SetCameraFOV` | `0x144d67f00` | 113 | `0x144d67ed0` | `0x144cd74e0` | FOV:Float | 6 | ulonglong FUN_144d67f00(longlong *param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x13,0x170; calls=0x142884850,0x144cfbcb0,0x144d67f00 |
| `BCS_ChobiCommand_SetCameraOffset` | `0x144d68000` | 207 | `0x144d67f80` | `0x144cd7870` | Location:Struct<Vector>, Rotation:Struct<Rotator>, OverrideLocation:Bool, OverrideRotation:Bool, Duration:Float, Ease:Enum<EBCS_ChobiEase>, Wait:Bool | 65 | undefined8 FUN_144d68000(longlong *param_1); ret=1,0; offs=0x13,0x16,0x170,0xc8,0xc9,0xcc,0xd0,0xd1; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x14... |
| `BCS_ChobiCommand_SetChallengeBGMLevel` | `0x144d73c10` | 54 | `0x144d73be0` | `0x144cd79b0` | Level:Int | 5 | undefined1 FUN_144d73c10(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d73c10,0x144e12700 |
| `BCS_ChobiCommand_SetComicDialoguePosition` | `0x144d83f60` | 455 | `0x144d83f20` | `0x144cd7ba0` | Position:Struct<Vector2D>, Reset:Bool | 24 | ulonglong FUN_144d83f60(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x170,0x98,0x9c,0xa0,0xa4,0xa8; calls=0x144d61f60,0x141178c10,0x14... |
| `BCS_ChobiCommand_SetDepthOfField` | `0x144d68120` | 1043 | `0x144d680d0` | `0x144cd7e70` | Target:Name, Fstop:Float, Duration:Float, Foreground:Bool, Wait:Bool | 8 | undefined8 FUN_144d68120(longlong *param_1); ret=1,0; offs=0x170,0x98,0xa0,0xa4,0xa8,0xa9; calls=0x1411c4430,0x14141a2a0,0x14113caa0,0x141ef2100 |
| `BCS_ChobiCommand_SetDialogueVisible` | `0x144d84170` | 123 | `0x144d84130` | `0x144cd8120` | - | 0 | undefined1 FUN_144d84170(longlong param_1); ret=1,0; offs=0x98,0x9c,0xa0; calls=0x144d563d0,0x144d56c90,0x144d616a0,0x144d84170 |
| `BCS_ChobiCommand_SetDrunkEffectLevel` | `0x144d68570` | 153 | `0x144d68540` | `0x144cd8310` | Level:Int | 9 | undefined1 FUN_144d68570(longlong param_1); ret=0; offs=0x98; calls=0x141303e40,0x144cf4c60,0x144d56740,0x144d56ca0 |
| `BCS_ChobiCommand_SetFamInRoom` | `0x144d73c80` | 82 | `0x144d73c50` | `0x144cd85b0` | bInRoom:Bool | 5 | undefined1 FUN_144d73c80(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56d30,0x144d73c80,0x144e06500 |
| `BCS_ChobiCommand_SetFamRoomDocumentsRead` | `0x144d73d10` | 55 | `0x144d73ce0` | `0x144cd8780` | bRead:Bool | 1 | undefined1 FUN_144d73d10(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56dc0,0x144d73d10,0x144e1f400 |
| `BCS_ChobiCommand_SetGlassLabel` | `0x144d6d800` | 319 | `0x144d6d7c0` | `0x144cd8a30` | DrinkID:Int, Text:Text | 3 | ulonglong FUN_144d6d800(longlong param_1); ret=0,uVar3 & 0xffffffffffffff00; offs=0x98,0xa0; calls=0x14141a2a0,0x144d56740,0x144d56ca0,0x144d6d800 |
| `BCS_ChobiCommand_SetGoddessFragmentDisplayHidden` | `0x144d73d80` | 53 | `0x144d73d50` | `0x144cd3440` | Hidden:Bool | 1 | undefined1 FUN_144d73d80(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56dc0,0x144d73d80 |
| `BCS_ChobiCommand_SetKeyItemDisplayHidden` | `0x144d742d0` | 755 | `0x144d74100` | `0x144cd36e0` | bHidden:Bool, FadeSeconds:Float, FadeMaterial:Struct<InstancedStruct>, FadeTextureParameter:Name, FadeOpacityParameter:Name | 9 | ulonglong FUN_144d742d0(longlong *param_1); ret=uVar9 & 0xffffffffffffff00; offs=0x14,0x170,0x6,0x98,0x9c,0xa0,0xa8,0xb0; calls=0x14141a2a0,0x14150... |
| `BCS_ChobiCommand_SetPlayerInFamRoom` | `0x144d74720` | 55 | `0x144d746f0` | `0x144cd3980` | bInRoom:Bool | 3 | undefined1 FUN_144d74720(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56dc0,0x144d74720,0x144e200d0 |
| `BCS_ChobiCommand_SetPlayerLocation` | `0x144d71460` | 74 | `0x144d71420` | `0x144cd3d20` | Location:Struct<Vector> | 10 | undefined1 FUN_144d71460(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x14240a3b0,0x144d56ae0,0x144d71460 |
| `BCS_ChobiCommand_SetPlayerRotation` | `0x144d714f0` | 332 | `0x144d714b0` | `0x144cd40c0` | Rotation:Struct<Rotator> | 10 | ulonglong FUN_144d714f0(longlong param_1); ret=0,uVar6 & 0xffffffffffffff00; offs=0x98,0xa0,0xa8; calls=0x144d56740,0x14240ab30,0x144d05700,0x144d5... |
| `BCS_ChobiCommand_SetPresentationLevel` | `0x144d6f7b0` | 180 | `0x144d6f780` | `0x144cd4370` | Level:Int | 2 | ulonglong FUN_144d6f7b0(longlong *param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x170,0x98; calls=0x144cfd560,0x14141a2a0,0x142f072e0,0x144d6f7b0 |
| `BCS_ChobiCommand_SetRadialBlur` | `0x144d68670` | 649 | `0x144d68610` | `0x144cd4570` | - | 0 | undefined8 FUN_144d68670(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa4,0xac,0xb0; calls=0x1411c4430,0x14141a2a0,0x1426167d0,0x1423dc270 |
| `BCS_ChobiCommand_SetScreenDark` | `0x144d68940` | 220 | `0x144d68900` | `0x144cd48f0` | DarkAdd:Float, Duration:Float, Wait:Bool | 2 | undefined8 FUN_144d68940(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa0; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d68940 |
| `BCS_ChobiCommand_SetVignette` | `0x144d68a20` | 226 | `0x144d689e0` | `0x144cd4b90` | Intensity:Float, Duration:Float, Wait:Bool | 9 | undefined8 FUN_144d68a20(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa0; calls=0x142884850,0x144cfbcb0,0x144d563d0,0x144d68a20 |
| `BCS_ChobiCommand_SetVoiceEffect` | `0x144d655b0` | 428 | `0x144d65570` | `0x144cd4e30` | Profile:Str, Fade:Float | 4 | ulonglong FUN_144d655b0(longlong *param_1); ret=0,uVar2 & 0xffffffffffffff00; offs=0x170,0x98,0xa0,0xa8; calls=0x141304720,0x144d2e100,0x14115ec10,... |
| `BCS_ChobiCommand_ShakeComicImage` | `0x144d84230` | 485 | `0x144d841f0` | `0x144cd50d0` | - | 0 | undefined8 FUN_144d84230(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa0; calls=0x144d61f60,0x141178c10,0x1411c4430,0x1413ee610 |
| `BCS_ChobiCommand_ShowBlackBelt` | `0x144d84450` | 423 | `0x144d84420` | `0x144cd5450` | Text:Text | 8 | ulonglong FUN_144d84450(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x13,0x170; calls=0x144d61f60,0x141178c10,0x1411c4430,0x1413ee610 |
| `BCS_ChobiCommand_ShowBoard` | `0x144d74790` | 151 | `0x144d74760` | `0x144cd57d0` | Speed:Float | 5 | ulonglong FUN_144d74790(longlong param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x98; calls=0x141303e40,0x144ccbfe0,0x144d56740,0x144d56ca0 |
| `BCS_ChobiCommand_ShowBoardDrinkPreview` | `0x144d71670` | 42 | `0x144d71640` | `0x144cd5b50` | - | 1 | undefined1 FUN_144d71670(void); ret=0; calls=0x144d56740,0x144d56dc0,0x144d71670,0x144e17740 |
| `BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview` | `0x144d717a0` | 440 | `0x144d716a0` | `0x144cd5ee0` | Duration:Float, StepSound:Struct<InstancedStruct>, MaxStepSounds:Int, ResolvedStepSound:Object | 1 | undefined8 FUN_144d717a0(longlong *param_1); ret=0,1; offs=0x13,0x14,0x170,0x18,0x1a,0x1b,0xa0,0xa8; calls=0x14141a2a0,0x142e45f70,0x141502df0,0x14... |
| `BCS_ChobiCommand_ShowComicChromaKey` | `0x144d84820` | 1027 | `0x144d84600` | `0x144cd6260` | Image:Struct<InstancedStruct>, Backdrop:Enum<EBCS_ComicChromaKeyBackdrop>, BackdropImage:Struct<InstancedStruct> | 3 | undefined8 FUN_144d84820(longlong *param_1); ret=0,1; offs=0x13,0x16,0x170,0x18,0x19,0x1b,0xa8,0xd0; calls=0x14141a2a0,0x141502df0,0x142f1e400,0x14... |
| `BCS_ChobiCommand_ShowComicFlipbook` | `0x144d84fc0` | 643 | `0x144d84f60` | `0x144cd6820` | Flipbook:Struct<InstancedStruct>, FadeSeconds:Float, Center:Struct<Vector2D>, Height:Float, Angle:Float | 3 | ulonglong FUN_144d84fc0(longlong *param_1); ret=uVar10 & 0xffffffffffffff00; offs=0x13,0x170,0xa8,0xb0,0xb8,0xc0,0xc4; calls=0x144c31740,0x144d61f6... |
| `BCS_ChobiCommand_ShowComicImageOverlay` | `0x144d852b0` | 643 | `0x144d85250` | `0x144cd6c00` | Image:Struct<InstancedStruct>, FadeSeconds:Float, Center:Struct<Vector2D>, Height:Float, Angle:Float | 2 | ulonglong FUN_144d852b0(longlong *param_1); ret=uVar10 & 0xffffffffffffff00; offs=0x13,0x170,0xa8,0xb0,0xb8,0xc0,0xc4; calls=0x142f1e400,0x144d61f6... |
| `BCS_ChobiCommand_ShowComicOverlay` | `0x144d855a0` | 643 | `0x144d85540` | `0x144cd6ea0` | - | 0 | ulonglong FUN_144d855a0(longlong *param_1); ret=uVar10 & 0xffffffffffffff00; offs=0x13,0x170,0xa8,0xb0,0xb8,0xc0,0xc4; calls=0x142f1e400,0x144d61f6... |
| `BCS_ChobiCommand_ShowDeathCall` | `0x144d85c10` | 1228 | `0x144d859f0` | `0x144cd7140` | Text:Text, Color:Struct<Color>, Sound:Struct<InstancedStruct>, Volume:Float, Font:Struct<InstancedStruct>, Typeface:Name, Size:Float, LetterSpacing:Float, FadeSeconds:Float, Scale:Float, ScaleSeconds:Float, Band:Bool, BandColor:Struct<Color>, BandHeight:Float, Background:Bool, Wait:Bool | 1 | undefined8 FUN_144d85c10(longlong *param_1); ret=0,uVar9; offs=0x100,0x101,0x15,0x16,0x170,0x19,0x1f,0x98; calls=0x14141a2a0,0x1414f4400,0x141502df... |
| `BCS_ChobiCommand_ShowDemoEnd` | `0x144d861a0` | 805 | `0x144d860e0` | `0x144cd76b0` | - | 0 | undefined8 FUN_144d861a0(longlong *param_1); ret=0,1; offs=0x13,0x15,0x17,0x170,0xc8,0xcc,0xd0,0xd8; calls=0x14141a2a0,0x142f1e400,0x144d61f60,0x14... |
| `BCS_ChobiCommand_ShowEnding` | `0x144d86610` | 813 | `0x144d86520` | `0x144cd3a70` | Image:Struct<InstancedStruct>, Heading:Text, Voice:Text, Name:Text, FadeSeconds:Float, Layout:Enum<EBCS_EndingLayout>, Zoom:Float, FocusX:Float, FocusY:Float, Wait:Bool, ActiveWidget:Object | 11 | undefined8 FUN_144d86610(longlong *param_1); ret=0,1; offs=0x13,0x15,0x17,0x170,0x19,0xd8,0xdc,0xe0; calls=0x14141a2a0,0x142f1e400,0x144d61f60,0x14... |
| `BCS_ChobiCommand_ShowFam` | `0x144d6caa0` | 66 | `0x144d6ca70` | `0x144cd3fe0` | - | 0 | BCS ShowFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion). |
| `BCS_ChobiCommand_ShowFrame` | `0x144d869c0` | 520 | `0x144d86990` | `0x144cd4290` | - | 0 | ulonglong FUN_144d869c0(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x170; calls=0x14141a2a0,0x144d61ee0,0x144d61f60,0x141178c10 |
| `BCS_ChobiCommand_ShowGlowImage` | `0x144d86c60` | 451 | `0x144d86bd0` | `0x144ce0be0` | Image:Struct<InstancedStruct>, Position:Struct<Vector2D>, Height:Float, Angle:Float, GlowColor:Struct<LinearColor>, PulseSeconds:Float, FadeSeconds:Float | 3 | ulonglong FUN_144d86c60(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x13,0x17,0x170,0xa8,0xac,0xb0,0xb4,0xb8; calls=0x142f1e400,0x144c... |
| `BCS_ChobiCommand_ShowGrowthScreen` | `0x144d86f30` | 853 | `0x144d86e30` | `0x144ce1200` | RetryText:Text, ActiveWidget:Object | 8 | undefined8 FUN_144d86f30(longlong *param_1); ret=0,1; offs=0x13,0x16,0x170,0x2e8,0xa8,0xb0,0xb1; calls=0x14141a2a0,0x144cfba40,0x144d61f60,0x144d61fe0 |
| `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` | `0x144d86f30` | 853 | `0x144d87290` | `0x144ce17a0` | - | 2 | undefined8 FUN_144d86f30(longlong *param_1); ret=0,1; offs=0x13,0x16,0x170,0x2e8,0xa8,0xb0,0xb1; calls=0x14141a2a0,0x144cfba40,0x144d61f60,0x144d61fe0 |
| `BCS_ChobiCommand_ShowImage` | `0x144d87400` | 744 | `0x144d872f0` | `0x144cdbf60` | - | 0 | undefined8 FUN_144d87400(longlong *param_1); ret=1,0; offs=0x13,0x15,0x17,0x170,0x18,0xa8,0xb0; calls=0x14141a2a0,0x142f1e400,0x144d61f60,0x141178c10 |
| `BCS_ChobiCommand_ShowInputGuide` | `0x144d87750` | 561 | `0x144d87710` | `0x144cdc690` | Action:Enum<EBCS_ButtonGuideAction>, Text:Text, HideOnMove:Bool | 1 | ulonglong FUN_144d87750(longlong *param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x14,0x170,0x98,0xb0; calls=0x14141a2a0,0x143dbe0a0,0x144d61f60,0x... |
| `BCS_ChobiCommand_ShowItemGet` | `0x144d87c10` | 1747 | `0x144d87990` | `0x144cdf390` | Title:Text, Text:Text, Image:Struct<InstancedStruct>, MaxWaitSeconds:Float, ActiveWidget:Object | 6 | void FUN_144d87c10(longlong *param_1); ret=; offs=0x13,0x138,0x141,0x143,0x144,0x145,0x15,0x17; calls=0x14141a2a0,0x144d87b10,0x141502df0,0x142f1e400 |
| `BCS_ChobiCommand_ShowLevelRoundBanner` | `0x144d886f0` | 341 | `0x144d88600` | `0x144cdf8c0` | - | 1 | ulonglong FUN_144d886f0(longlong *param_1); ret=uVar6 & 0xffffffffffffff00; offs=0x170; calls=0x14141a2a0,0x142fb1980,0x144d02e50,0x144d2fd90 |
| `BCS_ChobiCommand_ShowLevelUp` | `0x144d890b0` | 847 | `0x144d88850` | `0x144cdfb60` | FadeSeconds:Float, MaxWaitSeconds:Float, ActiveWidget:Object, OkDialog:Object | 3 | undefined8 FUN_144d890b0(longlong *param_1); ret=0,1; offs=0x141,0x143,0x145,0x146,0x147,0x170,0x9c,0xa0; calls=0x14141a2a0,0x144cfba40,0x144d56560... |
| `BCS_ChobiCommand_ShowMainGameHud` | `0x144d89e00` | 591 | `0x144d89dc0` | `0x144ce00f0` | Widget:Struct<InstancedStruct>, ZOrder:Int, InitFunction:Name | 2 | ulonglong FUN_144d89e00(longlong *param_1); ret=in_RAX & 0xffffffffffffff00,uVar9 & 0xffffffffffffff00; offs=0x170,0xa0,0xa8,0xac; calls=0x14141a2a... |
| `BCS_ChobiCommand_ShowNoise` | `0x144d8a090` | 271 | `0x144d8a050` | `0x144ce02b0` | FadeSeconds:Float, Opacity:Float, Fps:Float | 2 | ulonglong FUN_144d8a090(longlong *param_1); ret=0,uVar7 & 0xffffffffffffff00; offs=0x170,0x98,0x9c,0xa0; calls=0x144ce4b10,0x14141a2a0,0x142f072e0,... |
| `BCS_ChobiCommand_ShowOverkillBonus` | `0x144d8a290` | 566 | `0x144d8a1d0` | `0x144ce0470` | Text:Text | 3 | ulonglong FUN_144d8a290(longlong *param_1); ret=uVar3 & 0xffffffffffffff00; offs=0x13,0x170; calls=0x14141a2a0,0x144d0a140,0x144d61f60,0x141178c10 |
| `BCS_ChobiCommand_ShowRabbitMemo` | `0x144d74860` | 429 | `0x144d74830` | `0x144ce0a20` | - | 1 | ulonglong FUN_144d74860(longlong param_1); ret=uVar6 & 0xffffffffffffff00,(ulonglong)bVar1; offs=0x98,0xa8,0xf0; calls=0x1411e5940,0x1411e8530,0x14... |
| `BCS_ChobiCommand_ShowScreenImage` | `0x144d8a530` | 395 | `0x144d8a4d0` | `0x144ce0e80` | Image:Struct<InstancedStruct>, Position:Struct<Vector2D>, Height:Float, Angle:Float, FadeSeconds:Float | 2 | ulonglong FUN_144d8a530(longlong *param_1); ret=in_RAX & 0xffffffffffffff00,uVar6 & 0xffffffffffffff00; offs=0x13,0x17,0x170,0xa8,0xac,0xb0,0xb4,0x... |
| `BCS_ChobiCommand_ShowSearchFam` | `0x144d6cb20` | 70 | `0x144d6caf0` | `0x144ce12e0` | - | 6 | undefined1 FUN_144d6cb20(void); ret=0; calls=0x144d56740,0x144d56c10,0x144d573c0,0x144d6cb20 |
| `BCS_ChobiCommand_ShowSoulResult` | `0x144d8a870` | 1590 | `0x144d8a6c0` | `0x144ce1680` | MaxWaitSeconds:Float, ActiveStatusWidget:Object, ActiveTrickWidget:Object | 1 | undefined8 FUN_144d8a870(longlong *param_1); ret=uVar9; offs=0x16,0x170,0x18,0x90,0x98,0xa0,0xa8,0xb8; calls=0x14141a2a0,0x1411c4430,0x143dbe0a0,0x... |
| `BCS_ChobiCommand_ShowSubLevel` | `0x144d6f8a0` | 160 | `0x144d6f870` | `0x144cdc4d0` | - | 10 | undefined1 FUN_144d6f8a0(longlong *param_1); ret=1,0; offs=0x2e8,0xa8; calls=0x1429fb590,0x142a06b30,0x144d6f8a0,0x144d6fbd0 |
| `BCS_ChobiCommand_ShowTipsList` | `0x144d8b330` | 631 | `0x144d8b110` | `0x144cdc850` | WidgetClass:Struct<InstancedStruct>, ActiveWidget:Object | 1 | undefined8 FUN_144d8b330(longlong *param_1); ret=0,1; offs=0x16,0x17,0x170,0x90,0x98,0xa0,0xa8,0xb9; calls=0x14141a2a0,0x144d8b1d0,0x14447ca80,0x14... |
| `BCS_ChobiCommand_ShowTutorial` | `0x144d8b940` | 794 | `0x144d8b6f0` | `0x144ce0850` | Title:Text, Text:Text, ButtonText:Text, MaxWaitSeconds:Float, ActiveWidget:Object | 6 | undefined8 FUN_144d8b940(longlong *param_1); ret=1,0; offs=0x13,0x15,0x17,0x170,0x1b,0x1d,0x2e8,0x90; calls=0x14141a2a0,0x144d8b7d0,0x144d56560,0x1... |
| `BCS_ChobiCommand_SpawnActor` | `0x144d62fa0` | 675 | `0x144d62f00` | `0x144cdcfc0` | ActorClass:Struct<InstancedStruct>, Location:Struct<Vector>, Rotation:Struct<Rotator>, Name:Name, Scale:Struct<Vector>, Collision:Enum<ESpawnActorCollisionHandlingMethod> | 5 | void FUN_144d62fa0(longlong *param_1); ret=; offs=0x170,0x18,0xa0,0xa8,0xb0,0xb8,0xd8,0xe0; calls=0x1423dc270,0x14113f360,0x14125b5d0,0x14141a2a0 |
| `BCS_ChobiCommand_SpawnEffect` | `0x144d69000` | 304 | `0x144d68f80` | `0x144cdd420` | Effect:Struct<InstancedStruct>, Location:Struct<Vector>, Rotation:Struct<Rotator>, Name:Name | 8 | ulonglong FUN_144d69000(longlong param_1); ret=uVar5 & 0xffffffffffffff00; offs=0x98,0xa8,0xb0,0xb8,0xc0,0xc8,0xd0,0xd8; calls=0x1447e33d0,0x1412bc... |
| `BCS_ChobiCommand_StartComic` | `0x144d8be60` | 583 | `0x144d8be30` | `0x144cdd960` | - | 16 | ulonglong FUN_144d8be60(longlong *param_1); ret=uVar4 & 0xffffffffffffff00; offs=0x170,0x6; calls=0x14141a2a0,0x144d61f60,0x141178c10,0x1411c4430 |
| `BCS_ChobiCommand_StartComicNoSkip` | `0x144d8c0e0` | 152 | `0x144d8c0b0` | `0x144cdddc0` | - | 2 | undefined1 FUN_144d8c0e0(undefined8 param_1); ret=uVar1; calls=0x141304720,0x144d55f90,0x144d56170,0x144d8be60 |
| `BCS_ChobiCommand_StartMainGame` | `0x144d74a90` | 63 | `0x144d74a60` | `0x144cde220` | EventScene:Bool | 18 | undefined1 FUN_144d74a90(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56ca0,0x144d74a90,0x144df81f0 |
| `BCS_ChobiCommand_StartSearchMode` | `0x144d74b00` | 71 | `0x144d74ad0` | `0x144cde530` | Win:Bool, EventScene:Bool | 6 | undefined1 FUN_144d74b00(longlong param_1); ret=0; offs=0x98,0x99; calls=0x144d56740,0x144d56dc0,0x144d74b00,0x144e200f0 |
| `BCS_ChobiCommand_StopBGM` | `0x144d65790` | 55 | `0x144d65760` | `0x144cde8d0` | FadeOutTime:Float | 24 | BCS StopBGM: reads Sound/handle field at +0x98, calls 0x144d4dc20 / 0x144d4d070; always returns 0 (immediate completion). |
| `BCS_ChobiCommand_StopEffect` | `0x144d69160` | 485 | `0x144d69130` | `0x144cdeb70` | Name:Name | 5 | ulonglong FUN_144d69160(longlong *param_1); ret=in_RAX & 0xffffffffffffff00,(ulonglong)plVar6 & 0xffffffffff...; offs=0x170,0x98,0xa0; calls=0x1411... |
| `BCS_ChobiCommand_StopEffectImmediate` | `0x144d69160` | 485 | `0x144d69350` | `0x144cded30` | - | 4 | ulonglong FUN_144d69160(longlong *param_1); ret=in_RAX & 0xffffffffffffff00,(ulonglong)plVar6 & 0xffffffffff...; offs=0x170,0x98,0xa0; calls=0x1411... |
| `BCS_ChobiCommand_StopFamFlipbook` | `0x144d6cba0` | 56 | `0x144d6cb70` | `0x144cdefa0` | - | 0 | undefined1 FUN_144d6cba0(undefined8 param_1); ret=0; calls=0x144d56740,0x144d56c10,0x144d6cba0,0x144da4a90 |
| `BCS_ChobiCommand_StopFullscreenFlipbook` | `0x144d8c290` | 415 | `0x144d8c130` | `0x144cdf160` | FadeOut:Float, Wait:Bool | 1 | undefined8 FUN_144d8c290(longlong *param_1); ret=0,1; offs=0x14,0x16,0x170,0x98,0x9c,0xa0,0xa8; calls=0x14141a2a0,0x144ce79b0,0x144d597f0,0x141502df0 |
| `BCS_ChobiCommand_StopInteractAura` | `0x144d74b80` | 174 | `0x144d74b50` | `0x144cdf240` | - | 0 | ulonglong FUN_144d74b80(void); ret=uVar4 & 0xffffffffffffff00; calls=0x141303e40,0x141457020,0x144d04390,0x144d18640 |
| `BCS_ChobiCommand_StopMovie` | `0x144d8c510` | 157 | `0x144d8c4e0` | `0x144cdf4f0` | - | 1 | ulonglong FUN_144d8c510(longlong param_1); ret=uVar3 & 0xffffffffffffff00,in_RAX & 0xffffffffffffff00; calls=0x1413ee610,0x144cee190,0x144d4a1c0,0x... |
| `BCS_ChobiCommand_StopSE` | `0x144d65810` | 95 | `0x144d657d0` | `0x144cdf630` | Name:Name, FadeOutTime:Float | 4 | BCS StopSE: reads fields +0x98 and +0xa0, calls 0x144d4fe20; always returns 0. |
| `BCS_ChobiCommand_SubLevelBase` | `0x144486700` | 16 | `0x144d6fb20` | `0x144cdc230` | - | 0 | 16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Command_Dialogue and BCS_C... |
| `BCS_ChobiCommand_TiltBoard` | `0x144d74c60` | 79 | `0x144d74c30` | `0x144cdf7e0` | Reset:Bool | 5 | undefined1 FUN_144d74c60(longlong param_1); ret=0; offs=0x98; calls=0x144d56740,0x144d56ca0,0x144d74c60,0x144e428b0 |
| `BCS_ChobiCommand_UseBarDrink` | `0x144d74ce0` | 123 | `0x144d74cb0` | `0x144cdf9a0` | - | 1 | undefined1 FUN_144d74ce0(void); ret=0; calls=0x144d56740,0x144d56d30,0x144d56dc0,0x144d74ce0 |
| `BCS_ChobiCommand_VanishActor` | `0x144d639b0` | 1745 | `0x144d632b0` | `0x144cdfd30` | Name:Name, FrameScales:Array, FrameLifts:Array, LiftUnit:Float, FrameRate:Float, FadeParameter:Name, DestroyAtEnd:Bool, Wait:Bool, SE:Struct<InstancedStruct> | 1 | undefined8 FUN_144d639b0(longlong *param_1); ret=0,1; offs=0x108,0x110,0x111,0x114,0x170,0x1b,0x1d,0x1e; calls=0x14141a2a0,0x1411c4430,0x141502df0,... |
| `BCS_ChobiCommand_VoiceSyncDialogue` | `0x144d7c790` | 3639 | `0x144d8c660` | `0x144ce0b00` | - | 12 | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0... |
| `BCS_ChobiCommand_WaitCameraFade` | `0x144d68bc0` | 511 | `0x144d68ac0` | `0x144ce0f60` | MaxWaitSeconds:Float | 3 | undefined8 FUN_144d68bc0(longlong *param_1); ret=1,0; offs=0x170,0x98,0x9c,0xa4,0xb0; calls=0x14141a2a0,0x141502df0,0x141166460,0x141168230 |
| `BCS_ChobiCommand_WaitChoice` | `0x144d8cbb0` | 822 | `0x144d8c690` | `0x144ce13c0` | Choices:Array, Widget:Struct<InstancedStruct>, MaxWaitSeconds:Float, ActiveWidget:Object | 22 | BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144... |
| `BCS_ChobiCommand_WaitChoiceWithHelp` | `0x144d8cbb0` | 822 | `0x144d8d0c0` | `0x144cdc150` | Help:Array | 11 | BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144... |
| `BCS_ChobiCommand_WaitConfirm` | `0x144d8d600` | 2615 | `0x144d8d320` | `0x144cdcb30` | Message:Text, Widget:Struct<InstancedStruct>, ActiveDialog:Object | 1 | undefined8 FUN_144d8d600(longlong *param_1); ret=0,1; offs=0x13,0x170,0x18,0x19,0x1a,0x1d,0x1e,0x90; calls=0x14141a2a0,0x141504aa0,0x141304720,0x14... |
| `BCS_ChobiCommand_WaitEvent` | `0x144d75010` | 881 | `0x144d74d60` | `0x144cdd180` | Tag:Struct<GameplayTag>, MaxWaitSeconds:Float | 1 | void FUN_144d75010(longlong *param_1); ret=; offs=0x15,0x16,0x17,0x18,0x19,0x2e8,0x98,0xa0; calls=0x14141a2a0,0x1411cdb90,0x141502df0,0x1444875b0 |
| `BCS_ChobiCommand_WaitFullscreenMovie` | `0x144d8e6a0` | 402 | `0x144d8e590` | `0x144cdd5e0` | MaxWaitSeconds:Float | 4 | undefined8 FUN_144d8e6a0(longlong *param_1); ret=0,1; offs=0x16,0x170,0x98,0x9c,0xa8; calls=0x14141a2a0,0x144ce9180,0x141502df0,0x141504aa0 |
| `BCS_ChobiCommand_WaitMovieTime` | `0x144d8e9c0` | 600 | `0x144d8e8b0` | `0x144cddb20` | Seconds:Float, MaxWaitSeconds:Float | 2 | undefined8 FUN_144d8e9c0(longlong *param_1); ret=0,1; offs=0x13,0x14,0x15,0x17,0x170,0x9c,0xb0; calls=0x14141a2a0,0x141502df0,0x141166460,0x141168230 |
| `BCS_ChobiCommand_WaitNext` | `0x144d75640` | 888 | `0x144d754a0` | `0x144cde140` | - | 34 | BCS WaitNext: calls 0x144d75590(cmd, &UNK_14734dc98), zeroes wait flag byte cmd+0xf8, uses 0x144b81890 and callbacks 0x144d74ec0 / 0x144d759c0; ret... |
| `BCS_ChobiCommand_WaitPickKeyItems` | `0x144d77b90` | 2895 | `0x144d76870` | `0x144cde610` | Items:Array, MoveTime:Float, HoverScale:Float, AppearTime:Float, AppearOffset:Struct<Vector>, AppearStartScale:Float, AppearFadeParameter:Name, AppearInterval:Float, AppearStyle:Enum<EBCS_ChobiKeyAppearStyle>, DropHeight:Float, DropHoldTime:Float, DropTime:Float, DropStretch:Struct<Vector>, LandSquash:Struct<Vector>, LandSquashTime:Float, DropSE:Struct<InstancedStruct>, ShowInfo:Bool, PickSE:Struct<InstancedStruct>, SelectionSubsystem:Object, ResolvedPickSE:Object, ResolvedDropSE:Object, KeyInfoWidget:Object | 2 | void FUN_144d77b90(longlong *param_1); ret=; offs=0x128,0x130,0x140,0x148,0x150,0x158,0x16,0x160; calls=0x14141a2a0,0x1411c4430,0x142e45f70,0x14150... |
| `BCS_ChobiCommand_WaitScriptTime` | `0x144d7a730` | 131 | `0x144d7a700` | `0x144cdfc50` | Seconds:Float | 12 | undefined1 FUN_144d7a730(longlong *param_1); ret=1,0; offs=0x13,0x170,0x6; calls=0x141504aa0,0x144486710,0x144d7a730 |
| `BCS_ChobiCommand_WaitSelectGlass` | `0x144d6e4e0` | 1662 | `0x144d6def0` | `0x144cdff20` | Remove:Bool, PlacementHandler:Object, SelectionSubsystem:Object, GlassSelectInputOwner:Object, CandidateGlasses:Array | 4 | undefined8 FUN_144d6e4e0(longlong *param_1); ret=1,0; offs=0x17,0x170,0x18,0x19,0xa0,0xa8,0xb0,0xb8; calls=0x14141a2a0,0x141304350,0x141502df0,0x14... |
| `BCS_ChobiCommand_WarpPlayer` | `0x144d71e90` | 708 | `0x144d71e60` | `0x144ce0cc0` | Point:Name | 5 | undefined1 * FUN_144d71e90(longlong *param_1); ret=&uStack0000000000000000,(undefined1 *)(uVar6 & 0xfffffff...; offs=0x170,0x98; calls=0x14141a2a0,... |
| `BCS_ChobiCommand_WhiteOut` | `0x144d8ef70` | 386 | `0x144d8eed0` | `0x144ce1040` | Duration:Float, Color:Struct<Color>, Wait:Bool | 8 | undefined8 FUN_144d8ef70(longlong *param_1); ret=1,0; offs=0x13,0x170,0x9c,0xa0; calls=0x14141a2a0,0x144d56700,0x144d5ca30,0x141166460 |

## 9. BCS Condition Handlers (46)

### 9.1 Annotated condition semantics

- **`BCS_ChobiCondition_AfterRetry`** (`0x144d90910`, 46 B): Reads byte +0x199 on accessor chain 0x144d56780()->0x144d56d30().
- **`BCS_ChobiCondition_BarDrinkUsed`** (`0x144d90970`, 50 B): Reads byte +0x212 on accessor chain 0x144d56780()->0x144d56dc0().
- **`BCS_ChobiCondition_CanResumeSearch`** (`0x144d909e0`, 53 B): Calls 0x144e181a0(0x144d56780()->0x144d56dc0()); propagates bool.
- **`BCS_ChobiCondition_ChallengeCanAdvance10`** (`0x144d90b70`, 58 B): Calls 0x144e08170(0x144d56780()->0x144d56d30(), 10).
- **`BCS_ChobiCondition_ChallengeCanAdvance5`** (`0x144d90be0`, 58 B): Calls 0x144e08170(0x144d56780()->0x144d56d30(), 5).
- **`BCS_ChobiCondition_ChallengeMode`** (`0x144d90c50`, 53 B): Calls 0x144e0c540(0x144d56780()->0x144d56d30()).
- **`BCS_ChobiCondition_CurrentPhase`** (`0x144d90cd0`, 65 B): Compares int field +0xc0 of 0x144d56780()->0x144d56ca0() against cmd+0x3c using CompareOp byte cmd+0x38 (0==,1!=,2<,3<=,4>,5>=).
- **`BCS_ChobiCondition_CurrentRound`** (`0x144d90d60`, 348 B): Decompiled with CompareOp switch; schema mapping absent (unused in 126 decoded scripts).
- **`BCS_ChobiCondition_DemoBuild`** (`0x144d90f80`, 6 B): 6-byte leaf `jmp 0x144480680` (always returns false).
- **`BCS_ChobiCondition_FamDefeatSealedOnCheer`** (`0x144d914a0`, 6 B): 6-byte leaf `jmp 0x144d9cac0`; target function 0x144d9cac0 not decompiled in this pass (tracked as unknown).
- **`BCS_ChobiCondition_FamRoomDocumentsRead`** (`0x144d91630`, 50 B): Reads byte +0x211 on accessor chain 0x144d56780()->0x144d56dc0().
- **`BCS_ChobiCondition_GameLevel`** (`0x144d91970`, 252 B): Resolves subsystem object via 0x144d56740()->+0x228 registry lookup for class object 0x144cfba40(0); compares int [match+0x19c] with cmd+0x3c using CompareOp byte cmd+0x38.
- **`BCS_ChobiCondition_HasEscapeSpecialSoul`** (`0x144d91a70`, 497 B): Decompiled; see evidence excerpt (schema-mapped condition with Op/Value comparison).
- **`BCS_ChobiCondition_HasKey`** (`0x144d91cb0`, 212 B): Resolves registry object via 0x144cff6e0(0), looks up class object at +0x100, scans array at +0xc8/+0xd0 for cmd+0x38 (KeyItemID); true if present.
- **`BCS_ChobiCondition_LevelAdvanced`** (`0x144d92410`, 46 B): Reads byte +0x45a on accessor chain 0x144d56780()->0x144d56ca0().
- **`BCS_ChobiCondition_LoseSearch`** (`0x144d92470`, 56 B): True when obj=0x144d56780()->0x144d56dc0() is non-null and bytes +0xc8==0 and +0x70==0.
- **`BCS_ChobiCondition_NewGame`** (`0x144d924e0`, 46 B): Reads byte +0x198 on accessor chain 0x144d56780()->0x144d56d30().
- **`BCS_ChobiCondition_OneNightEnding`** (`0x144d92540`, 107 B): Reads ending count int +0x2b4 from 0x144e03a70(); resolves progress 0x144e0b710(0x144d56780()->0x144d56d30()); true when count>0 and count <= progress+1.
- **`BCS_ChobiCondition_SearchResumed`** (`0x144d92880`, 50 B): Reads byte +0x1f0 on accessor chain 0x144d56780()->0x144d56dc0().
- **`BCS_ChobiCondition_TripDeath`** (`0x144d92b70`, 293 B): Requires byte +0x66b set on 0x144d56780()->0x144d56ca0(); resolves 0x144e03a70() and selects probability float at +0x24c or +0x250 based on 0x144e0c480(obj,+0x254); clamps to [0,1]; returns `(rand()&0x7fff)*3.051851e-05 < p`.

Accessor note: BCS condition handlers call common helpers `0x144d56780` (context/host accessor) and `0x144d56d30` / `0x144d56dc0` / `0x144d56ca0` (subobject accessors) and then read absolute byte/int offsets on the returned object. Offset evidence is exact; the semantic names of those subobjects remain unknown U7.

### 9.2 Full BCS condition handler table

| Class | Evaluate VA | Size | Ctor | Reg func | Own schema props | Exports | Semantics / evidence summary |
|---|---|---|---|---|---|---|---|
| `BCS_ChobiCondition_AdvanceConditionMetOnWin` | `0x144d90820` | 180 | `0x144d907f0` | `0x144cdbe80` | - | 2 | ulonglong FUN_144d90820(longlong *param_1); ret=uVar7 & 0xffffffffffffff00,0,CONCAT71((int7)(uStackX_10 >> 8),1); offs=0x170; calls=0x1414ae5b0,0x1... |
| `BCS_ChobiCondition_AfterRetry` | `0x144d90910` | 46 | `0x144d908e0` | `0x144cdc310` | - | 1 | Reads byte +0x199 on accessor chain 0x144d56780()->0x144d56d30(). |
| `BCS_ChobiCondition_BarDrinkUsed` | `0x144d90970` | 50 | `0x144d90940` | `0x144cdc5b0` | - | 15 | Reads byte +0x212 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_CanResumeSearch` | `0x144d909e0` | 53 | `0x144d909b0` | `0x144cdc940` | - | 1 | Calls 0x144e181a0(0x144d56780()->0x144d56dc0()); propagates bool. |
| `BCS_ChobiCondition_ChallengeBGMLevel` | `0x144d90a60` | 212 | `0x144d90a20` | `0x144cdcc10` | Op:Enum<ECBS_CompareOp>, Value:Int | 3 | ulonglong FUN_144d90a60(longlong *param_1); ret=CONCAT71(uVar7,iVar8 == iVar1),CONCAT71(uVar7,iVar8 != iVar1),CONCAT71(uVar7,iVar8 < iVar1); offs=0... |
| `BCS_ChobiCondition_ChallengeCanAdvance10` | `0x144d90b70` | 58 | `0x144d90b40` | `0x144cdce00` | - | 2 | Calls 0x144e08170(0x144d56780()->0x144d56d30(), 10). |
| `BCS_ChobiCondition_ChallengeCanAdvance5` | `0x144d90be0` | 58 | `0x144d90bb0` | `0x144cdd260` | - | 2 | Calls 0x144e08170(0x144d56780()->0x144d56d30(), 5). |
| `BCS_ChobiCondition_ChallengeMode` | `0x144d90c50` | 53 | `0x144d90c20` | `0x144cdd6c0` | - | 23 | Calls 0x144e0c540(0x144d56780()->0x144d56d30()). |
| `BCS_ChobiCondition_CurrentPhase` | `0x144d90cd0` | 65 | `0x144d90c90` | `0x144cdda40` | Op:Enum<ECBS_CompareOp>, Value:Int | 30 | Compares int field +0xc0 of 0x144d56780()->0x144d56ca0() against cmd+0x3c using CompareOp byte cmd+0x38 (0==,1!=,2<,3<=,4>,5>=). |
| `BCS_ChobiCondition_CurrentRound` | `0x144d90d60` | 348 | `0x144d90d20` | `0x144cddea0` | - | 0 | Decompiled with CompareOp switch; schema mapping absent (unused in 126 decoded scripts). |
| `BCS_ChobiCondition_CurrentTurn` | `0x144d90f00` | 68 | `0x144d90ec0` | `0x144cde300` | Op:Enum<ECBS_CompareOp>, Value:Int | 1 | ulonglong FUN_144d90f00(longlong param_1); ret=0,CONCAT71(uVar3,lVar1 == lVar4),CONCAT71(uVar3,lVar1 != lVar4); offs=0x38,0x3c; calls=0x144d56780,0... |
| `BCS_ChobiCondition_DemoBuild` | `0x144d90f80` | 6 | `0x144d90f50` | `0x144cde7f0` | - | 13 | 6-byte leaf `jmp 0x144480680` (always returns false). |
| `BCS_ChobiCondition_EndingAchieved` | `0x144d90fd0` | 207 | `0x144d90f90` | `0x144cdea90` | EndingID:Int | 6 | undefined8 FUN_144d90fd0(longlong *param_1); ret=0,1; offs=0x170,0x38; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d90fd0 |
| `BCS_ChobiCondition_EndingReachedThisRun` | `0x144d910e0` | 207 | `0x144d910a0` | `0x144cdec50` | EndingID:Int | 8 | undefined8 FUN_144d910e0(longlong *param_1); ret=0,1; offs=0x170,0x38; calls=0x144cfba40,0x14141a2a0,0x142f072e0,0x144d910e0 |
| `BCS_ChobiCondition_EverAcquiredKey` | `0x144d911f0` | 214 | `0x144d911b0` | `0x144cdeec0` | KeyItemID:Name | 4 | undefined8 FUN_144d911f0(longlong *param_1); ret=1,0; offs=0x170,0x38; calls=0x144cff6e0,0x14141a2a0,0x142f072e0,0x144d911f0 |
| `BCS_ChobiCondition_FamAlcoholPercent` | `0x144d91310` | 153 | `0x144d912d0` | `0x144cdf080` | Op:Enum<ECBS_CompareOp>, Value:Int | 1 | ulonglong FUN_144d91310(longlong param_1); ret=CONCAT71(uVar3,iVar5 == iVar4),CONCAT71(uVar3,iVar5 != iVar4),CONCAT71(uVar3,iVar5 < iVar4); offs=0x... |
| `BCS_ChobiCondition_FamAlcoholState` | `0x144d913f0` | 116 | `0x144d913b0` | `0x144cdcee0` | - | 0 | ulonglong FUN_144d913f0(longlong param_1); ret=CONCAT71(uVar5,bVar2 == bVar1),CONCAT71(uVar5,bVar2 != bVar1),CONCAT71(uVar5,bVar2 < bVar1); offs=0x... |
| `BCS_ChobiCondition_FamDefeatSealedOnCheer` | `0x144d914a0` | 6 | `0x144d91470` | `0x144cdd340` | - | 1 | 6-byte leaf `jmp 0x144d9cac0`; target function 0x144d9cac0 not decompiled in this pass (tracked as unknown). |
| `BCS_ChobiCondition_FamInRoom` | `0x144d914e0` | 53 | `0x144d914b0` | `0x144cdd7a0` | - | 7 | undefined1 FUN_144d914e0(void); ret=1,0; calls=0x144d56780,0x144d56d30,0x144d914e0,0x144e0c520 |
| `BCS_ChobiCondition_FamOverkill` | `0x144d91550` | 53 | `0x144d91520` | `0x144cddc00` | - | 6 | undefined1 FUN_144d91550(void); ret=1,0; calls=0x144d56780,0x144d56ca0,0x144d91550,0x144df26b0 |
| `BCS_ChobiCondition_FamRetreatOnWin` | `0x144d915c0` | 53 | `0x144d91590` | `0x144cddf80` | - | 5 | undefined1 FUN_144d915c0(void); ret=1,0; calls=0x144d56780,0x144d56ca0,0x144d915c0,0x144df7ef0 |
| `BCS_ChobiCondition_FamRoomDocumentsRead` | `0x144d91630` | 50 | `0x144d91600` | `0x144cde3e0` | - | 0 | Reads byte +0x211 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_FamRoomMorningTalk` | `0x144d916a0` | 53 | `0x144d91670` | `0x144cde710` | - | 1 | undefined1 FUN_144d916a0(void); ret=1,0; calls=0x144d56780,0x144d56d30,0x144d916a0,0x144e0c530 |
| `BCS_ChobiCondition_FamTableLevel` | `0x144d91720` | 212 | `0x144d916e0` | `0x144cde9b0` | Op:Enum<ECBS_CompareOp>, Value:Int | 14 | ulonglong FUN_144d91720(longlong *param_1); ret=CONCAT71(uVar7,iVar8 == iVar1),CONCAT71(uVar7,iVar8 != iVar1),CONCAT71(uVar7,iVar8 < iVar1); offs=0... |
| `BCS_ChobiCondition_FamTrickCutIn` | `0x144d91840` | 124 | `0x144d91800` | `0x144cdfa80` | Op:Enum<ECBS_CompareOp>, Value:Enum<EBCS_FamTrickCutIn> | 4 | ulonglong FUN_144d91840(longlong param_1); ret=CONCAT71(uVar5,uVar7 == uVar8),CONCAT71(uVar5,uVar7 != uVar8),CONCAT71(uVar5,uVar7 < uVar8); offs=0x... |
| `BCS_ChobiCondition_FirstCheer` | `0x144d918f0` | 49 | `0x144d918c0` | `0x144cdfe10` | - | 0 | bool FUN_144d918f0(void); ret=*(char *)(lVar1 + 0x378) == '\0',false; calls=0x144d56780,0x144d56ca0,0x144d918f0 |
| `BCS_ChobiCondition_GameLevel` | `0x144d91970` | 252 | `0x144d91930` | `0x144ce0010` | Op:Enum<ECBS_CompareOp>, Value:Int | 31 | Resolves subsystem object via 0x144d56740()->+0x228 registry lookup for class object 0x144cfba40(0); compares int [match+0x19c] with cmd+0x3c using... |
| `BCS_ChobiCondition_HasEscapeSpecialSoul` | `0x144d91a70` | 497 | `0x144d91a40` | `0x144ce01d0` | - | 5 | Decompiled; see evidence excerpt (schema-mapped condition with Op/Value comparison). |
| `BCS_ChobiCondition_HasKey` | `0x144d91cb0` | 212 | `0x144d91c70` | `0x144ce0390` | KeyItemID:Name | 8 | Resolves registry object via 0x144cff6e0(0), looks up class object at +0x100, scans array at +0xc8/+0xd0 for cmd+0x38 (KeyItemID); true if present. |
| `BCS_ChobiCondition_KeyItemSpitOnWin` | `0x144d91dc0` | 936 | `0x144d91d90` | `0x144ce0630` | - | 5 | ulonglong FUN_144d91dc0(longlong *param_1); ret=(ulonglong)bVar4,uVar10 & 0xffffffffffffff00; offs=0x170; calls=0x1411c4430,0x14113f360,0x141159940... |
| `BCS_ChobiCondition_KeyItemsReturnOnWin` | `0x144d921a0` | 180 | `0x144d92170` | `0x144ce0770` | - | 8 | undefined8 FUN_144d921a0(longlong *param_1); ret=0,1; offs=0x170; calls=0x1411c4430,0x144cff6e0,0x14141a2a0,0x142f072e0 |
| `BCS_ChobiCondition_Language` | `0x144d922a0` | 364 | `0x144d92260` | `0x144ce0940` | - | 0 | ulonglong FUN_144d922a0(longlong *param_1); ret=CONCAT71((int7)(uVar3 >> 8),1),uVar3 & 0xffffffffffffff00; offs=0x170,0x38,0x8; calls=0x144d2cbf0,0... |
| `BCS_ChobiCondition_LevelAdvanced` | `0x144d92410` | 46 | `0x144d923e0` | `0x144ce0da0` | - | 4 | Reads byte +0x45a on accessor chain 0x144d56780()->0x144d56ca0(). |
| `BCS_ChobiCondition_LoseSearch` | `0x144d92470` | 56 | `0x144d92440` | `0x144ce1120` | - | 3 | True when obj=0x144d56780()->0x144d56dc0() is non-null and bytes +0xc8==0 and +0x70==0. |
| `BCS_ChobiCondition_NewGame` | `0x144d924e0` | 46 | `0x144d924b0` | `0x144ce14b0` | - | 0 | Reads byte +0x198 on accessor chain 0x144d56780()->0x144d56d30(). |
| `BCS_ChobiCondition_OneNightEnding` | `0x144d92540` | 107 | `0x144d92510` | `0x144cdbda0` | - | 1 | Reads ending count int +0x2b4 from 0x144e03a70(); resolves progress 0x144e0b710(0x144d56780()->0x144d56d30()); true when count>0 and count <= progr... |
| `BCS_ChobiCondition_PlayerGoesFirst` | `0x144d925e0` | 46 | `0x144d925b0` | `0x144cdc070` | - | 0 | undefined1 FUN_144d925e0(void); ret=*(undefined1 *)(lVar1 + 0x394),0; calls=0x144d56780,0x144d56ca0,0x144d925e0 |
| `BCS_ChobiCondition_RabbitHasMemo` | `0x144d92640` | 143 | `0x144d92610` | `0x144cdc3f0` | - | 1 | undefined8 FUN_144d92640(void); ret=0,1; calls=0x141504aa0,0x144cfc020,0x144d56780,0x144d56dc0 |
| `BCS_ChobiCondition_RabbitMemoAcquired` | `0x144d92700` | 60 | `0x144d926d0` | `0x144cdc770` | - | 0 | undefined1 FUN_144d92700(void); ret=1,0; calls=0x144d56780,0x144d56d30,0x144d92700,0x144e0bdb0 |
| `BCS_ChobiCondition_RemainLife` | `0x144d92780` | 252 | `0x144d92740` | `0x144cdca20` | Op:Enum<ECBS_CompareOp>, Value:Int | 6 | ulonglong FUN_144d92780(longlong *param_1); ret=CONCAT71(uVar9,iVar2 == iVar1),CONCAT71(uVar9,iVar2 != iVar1),CONCAT71(uVar9,iVar2 < iVar1); offs=0... |
| `BCS_ChobiCondition_SearchResumed` | `0x144d92880` | 50 | `0x144d92850` | `0x144cdcd20` | - | 2 | Reads byte +0x1f0 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_SeenFirstPlayHelp` | `0x144d928f0` | 46 | `0x144d928c0` | `0x144cdd0a0` | - | 1 | ulonglong FUN_144d928f0(void); ret=uVar2 & 0xffffffffffffff00,CONCAT71((int7)(uVar2 >> 8),1),0; calls=0x144d56780,0x144d56d30,0x144d928f0 |
| `BCS_ChobiCondition_SoulEnduresRecall` | `0x144d92950` | 214 | `0x144d92920` | `0x144cdd500` | - | 1 | undefined8 FUN_144d92950(longlong *param_1); ret=0,1; offs=0x170; calls=0x144cff6e0,0x141304720,0x14141a2a0,0x142f072e0 |
| `BCS_ChobiCondition_TipAcquired` | `0x144d92a70` | 108 | `0x144d92a30` | `0x144cdd880` | ID:Name | 9 | undefined8 FUN_144d92a70(longlong param_1); ret=0,1; offs=0x38; calls=0x144d56780,0x144d56d30,0x144d92a70 |
| `BCS_ChobiCondition_TrickOveruse` | `0x144d92ae0` | 82 | `0x144d92ab0` | `0x144cddce0` | - | 1 | undefined1 FUN_144d92ae0(void); ret=1,0; calls=0x144d56780,0x144d56ca0,0x144d92ae0,0x144df0120 |
| `BCS_ChobiCondition_TripDeath` | `0x144d92b70` | 293 | `0x144d92b40` | `0x144cde060` | - | 1 | Requires byte +0x66b set on 0x144d56780()->0x144d56ca0(); resolves 0x144e03a70() and selects probability float at +0x24c or +0x250 based on 0x144e0... |

## 10. Blueprint Unknown Command Classes (4)

| Class | Decoded exports | Decoded contexts | Reason |
|---|---|---|---|
| `BP_ChobiCommand_AddCoinBattleWin_C` | 4 | CS_Battle_Draw export 26; CS_Battle_Win export 125; CS_EVENT_010_00 export 34; CS_EVENT_110_00 export 28 | schema mapped=false and all 4 decoded exports have zero properties; coin-battle-win behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_HideCoinUI_C` | 6 | CS_Battle_Draw export 27; CS_Battle_Win export 126; CS_EVENT_010_00 export 35; CS_EVENT_010_00 export 36; CS_Search_GetKey_Gold export 32; CS_Search_GetKey_Silver export 29 | schema mapped=false and all 6 decoded exports have zero properties; hidden coin UI behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | 4 | CS_EVENT_000_01 export 75; CS_EVENT_230_00 export 56; CS_EVENT_END06_00 export 29; CS_Search_BarDrink export 40 | schema mapped=false and all 4 decoded exports have zero properties; glass guide hide behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | 3 | CS_EVENT_000_01 export 76; CS_EVENT_230_00 export 57; CS_Search_BarDrink export 41 | schema mapped=false and all 3 decoded exports have zero properties; glass guide show behavior cannot be grounded from payload evidence |

Probe evidence: all 4 names return 0 hits in the shipping exe in both ASCII and UTF-16LE, with and without `_C`; none appear in `class_blocks.json` / `class_vtables.json`; `analysis/gameplay/classes.json` lists them under `blueprint_classes.entries` as `/Game/Bacchus/EventScript/Command/BP_ChobiCommand_*` generated classes. All 17 decoded exports carry zero properties. p09 (agent-4) subsequently resolved 6 BP packages via CUE4Parse Kismet bytecode (these 4 script-used classes plus Show/HideLetterBox, which is unused in the 126 scripts). Next probe: merge the p09 BPGC ubergraph decode with the 17 script export sites and trace ProcessEvent UFunction names at runtime (see U1).

## 11. Cross-Reference

### 11.1 Coverage summary

| Metric | Value |
|---|---|
| Native EventScript classes (commands + conditions) | 255 |
| Native command classes (BCS / CBS) | 202 (189 / 13) |
| Native condition classes (BCS / CBS) | 53 (46 / 7) |
| Unique handler VAs (commands + conditions) | 242 |
| Shared-handler groups | 10 |
| Schema classes total | 215 |
| Native event classes mapped by schema | 210 / 255 |
| Commands mapped by schema (BCS / CBS) | 169 (157 / 12) |
| Conditions mapped by schema (BCS / CBS) | 41 (38 / 3) |
| Native classes missing from schema | 45 (33 commands + 12 conditions), all with 0 decoded exports |
| Schema-only (unexplained) classes | none |
| Schema classes without native handler | `BP_ChobiCommand_AddCoinBattleWin_C`, `BP_ChobiCommand_HideCoinUI_C`, `BP_ChobiCommand_HideSelectGlassGuide_C`, `BP_ChobiCommand_ShowSelectGlassGuide_C`, `CBS_ScriptAsset` |
| Decoded script assets | 126 |
| Decoded exports total | 6547 |
| Distinct classes seen in decoded exports | 215 |
| Exports on schema-mapped commands | 6037 |
| Exports on schema-mapped conditions | 367 |
| Exports on 4 BP unknown commands | 17 |
| Native classes unused in 126 decoded scripts | 45 |
| RunScript exports / unresolved target refs | 153 / 1 |

### 11.2 Shared handler groups

| Kind | VA | Classes | Count |
|---|---|---|---|
| command | `0x144480680` | `CBS_Command_Comment`, `CBS_Command_Label`, `CBS_Command_Log` | 3 |
| command | `0x144486700` | `BCS_ChobiCommand_SubLevelBase`, `CBS_Command_Dialogue` | 2 |
| command | `0x14448e150` | `CBS_Command_Case`, `CBS_Command_Weight` | 2 |
| command | `0x144d69160` | `BCS_ChobiCommand_StopEffect`, `BCS_ChobiCommand_StopEffectImmediate` | 2 |
| command | `0x144d69520` | `BCS_ChobiCommand_CountUpFamAlcoholMax`, `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel` | 2 |
| command | `0x144d6a3b0` | `BCS_ChobiCommand_PlayFamAnim`, `BCS_ChobiCommand_PlayFamAnimKeepCamera`, `BCS_ChobiCommand_PlayFamAnimNoVoice` | 3 |
| command | `0x144d7b470` | `BCS_ChobiCommand_AcceptDialogue`, `BCS_ChobiCommand_ChoiceDialogue` | 2 |
| command | `0x144d7c790` | `BCS_ChobiCommand_Dialogue`, `BCS_ChobiCommand_DialogueNoVoice`, `BCS_ChobiCommand_VoiceSyncDialogue` | 3 |
| command | `0x144d86f30` | `BCS_ChobiCommand_ShowGrowthScreen`, `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` | 2 |
| command | `0x144d8cbb0` | `BCS_ChobiCommand_WaitChoice`, `BCS_ChobiCommand_WaitChoiceWithHelp` | 2 |

Note: classes sharing a handler VA can still have distinct UClass property layouts and distinct ctors/vtables (e.g. Dialogue/DialogueNoVoice/VoiceSyncDialogue share 0x144d7c790; AcceptDialogue/ChoiceDialogue share 0x144d7b470; PlayFamAnim/NoVoice/KeepCamera share 0x144d6a3b0; StopEffect/Immediate share 0x144d69160; CountUpFamAlcoholMax/ToLevel share 0x144d69520; ShowGrowthScreen/LeftOnly share 0x144d86f30; WaitChoice/WithHelp share 0x144d8cbb0; CBS Case/Weight share 0x14448e150; CBS Comment/Label/Log share 0x144480680; CBS Dialogue and BCS SubLevelBase share 0x144486700).

### 11.3 Native classes missing from schema (45)

Commands (33): `BCS_ChobiCommand_AddPlayerRotation`, `BCS_ChobiCommand_ContinueGame`, `BCS_ChobiCommand_ContinueToGameLevelOnRetry`, `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel`, `BCS_ChobiCommand_DisableGameMenu`, `BCS_ChobiCommand_EnableGameMenu`, `BCS_ChobiCommand_Flash`, `BCS_ChobiCommand_HideFam`, `BCS_ChobiCommand_HideStaffRoll`, `BCS_ChobiCommand_MarkRabbitMemoAcquired`, `BCS_ChobiCommand_PlayCameraOffset`, `BCS_ChobiCommand_PlayFamFlipbook`, `BCS_ChobiCommand_QuitGame`, `BCS_ChobiCommand_RemoveKeyItem`, `BCS_ChobiCommand_RemoveRandomGlass`, `BCS_ChobiCommand_ResetRadialBlur`, `BCS_ChobiCommand_ReturnToTitle`, `BCS_ChobiCommand_RotatePlayer`, `BCS_ChobiCommand_RunSkillEffect`, `BCS_ChobiCommand_SendEvent`, `BCS_ChobiCommand_SetActorLocation`, `BCS_ChobiCommand_SetDialogueVisible`, `BCS_ChobiCommand_SetRadialBlur`, `BCS_ChobiCommand_ShakeComicImage`, `BCS_ChobiCommand_ShowComicOverlay`, `BCS_ChobiCommand_ShowDemoEnd`, `BCS_ChobiCommand_ShowFam`, `BCS_ChobiCommand_ShowFrame`, `BCS_ChobiCommand_ShowImage`, `BCS_ChobiCommand_StopFamFlipbook`, `BCS_ChobiCommand_StopInteractAura`, `BCS_ChobiCommand_SubLevelBase`, `CBS_Command_Dialogue`

Conditions (12): `BCS_ChobiCondition_CurrentRound`, `BCS_ChobiCondition_FamAlcoholState`, `BCS_ChobiCondition_FamRoomDocumentsRead`, `BCS_ChobiCondition_FirstCheer`, `BCS_ChobiCondition_Language`, `BCS_ChobiCondition_NewGame`, `BCS_ChobiCondition_PlayerGoesFirst`, `BCS_ChobiCondition_RabbitMemoAcquired`, `CBS_Condition_ArgTag`, `CBS_Condition_Bool`, `CBS_Condition_Random`, `CBS_Condition_ResultTag`

All 45 have **0 decoded exports** across the 126 shipped scripts (`missing_classes_decoded_exports_total = 0`), i.e. they are compiled into the exe but not instantiated in shipped data. They remain mapped to handlers and evidence in JSON.

### 11.4 Decoded script usage highlights

Top 25 classes by decoded export count:

| Class | Exports |
|---|---|
| `CBS_Command_Comment` | 1547 |
| `BCS_ChobiCommand_Dialogue` | 978 |
| `CBS_Command_Weight` | 475 |
| `CBS_Command_Wait` | 429 |
| `BCS_ChobiCommand_PlaySearchFamAnim` | 309 |
| `CBS_Command_Case` | 262 |
| `BCS_ChobiCommand_FadeIn` | 247 |
| `CBS_Command_RunScript` | 153 |
| `CBS_ScriptAsset` | 126 |
| `BCS_ChobiCommand_PlaySE` | 116 |
| `BCS_ChobiCommand_PlayFamAnim` | 95 |
| `CBS_Command_Random` | 82 |
| `BCS_ChobiCommand_FadeOut` | 74 |
| `CBS_Command_If` | 71 |
| `CBS_Condition_ResultIndex` | 70 |
| `BCS_ChobiCommand_SetCameraOffset` | 65 |
| `CBS_Command_Jump` | 65 |
| `BCS_ChobiCommand_SetBGMVolume` | 59 |
| `CBS_Condition_ArgInt` | 59 |
| `BCS_ChobiCommand_ChangeComicImage` | 58 |
| `CBS_Command_Switch` | 57 |
| `BCS_ChobiCommand_DialogueNoVoice` | 42 |
| `BCS_ChobiCommand_PlayBGM` | 38 |
| `BCS_ChobiCommand_ResetDepthOfField` | 34 |
| `BCS_ChobiCommand_WaitNext` | 34 |

Native classes with 0 decoded exports (45): `BCS_ChobiCommand_AddPlayerRotation`, `BCS_ChobiCommand_ContinueGame`, `BCS_ChobiCommand_ContinueToGameLevelOnRetry`, `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel`, `BCS_ChobiCommand_DisableGameMenu`, `BCS_ChobiCommand_EnableGameMenu`, `BCS_ChobiCommand_Flash`, `BCS_ChobiCommand_HideFam`, `BCS_ChobiCommand_HideStaffRoll`, `BCS_ChobiCommand_MarkRabbitMemoAcquired`, `BCS_ChobiCommand_PlayCameraOffset`, `BCS_ChobiCommand_PlayFamFlipbook`, `BCS_ChobiCommand_QuitGame`, `BCS_ChobiCommand_RemoveKeyItem`, `BCS_ChobiCommand_RemoveRandomGlass`, `BCS_ChobiCommand_ResetRadialBlur`, `BCS_ChobiCommand_ReturnToTitle`, `BCS_ChobiCommand_RotatePlayer`, `BCS_ChobiCommand_RunSkillEffect`, `BCS_ChobiCommand_SendEvent`, `BCS_ChobiCommand_SetActorLocation`, `BCS_ChobiCommand_SetDialogueVisible`, `BCS_ChobiCommand_SetRadialBlur`, `BCS_ChobiCommand_ShakeComicImage`, `BCS_ChobiCommand_ShowComicOverlay`, `BCS_ChobiCommand_ShowDemoEnd`, `BCS_ChobiCommand_ShowFam`, `BCS_ChobiCommand_ShowFrame`, `BCS_ChobiCommand_ShowImage`, `BCS_ChobiCommand_StopFamFlipbook`, `BCS_ChobiCommand_StopInteractAura`, `BCS_ChobiCommand_SubLevelBase`, `BCS_ChobiCondition_CurrentRound`, `BCS_ChobiCondition_FamAlcoholState`, `BCS_ChobiCondition_FamRoomDocumentsRead`, `BCS_ChobiCondition_FirstCheer`, `BCS_ChobiCondition_Language`, `BCS_ChobiCondition_NewGame`, `BCS_ChobiCondition_PlayerGoesFirst`, `BCS_ChobiCondition_RabbitMemoAcquired`, `CBS_Command_Dialogue`, `CBS_Condition_ArgTag`, `CBS_Condition_Bool`, `CBS_Condition_Random`, `CBS_Condition_ResultTag`

### 11.5 RunScript unresolved target

| Source asset | Export index | Export name | Unresolved target path |
|---|---|---|---|
| /Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch | 44 | CBS_Command_RunScript_0 | /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00 |

This matches p54 (`agent-33`): `CS_EVENT_060_00` is absent from the 126 decoded assets; only `CS_EVENT_060_01` is present. RunScript 0x14448eb60 would log `the script asset could not be resolved` (UTF-16 @ `0x14756c310`) and return 0 if executed with an unresolved Script weakptr.

### 11.6 Earlier p09 `event_vtables_fixed.json` differences (reconciled)

| Class | p38 finding (exe vtable slot84) |
|---|---|
| `BCS_ChobiCommand_BoardFaceToCamera` | Earlier p09 event_vtables_fixed.json listed 0x144d72b10; exe vtable slot84 = 0x144d72b40 (p54 independently confirmed). Reconciled: p09 02:20Z ctor-derived map reports 0x144d72b40. |
| `BCS_ChobiCommand_Dialogue` | Earlier p09 event_vtables_fixed.json listed 0x144d622b0 / shared vt 0x147860f98; exe vtable slot84 = 0x144d7c790. Reconciled: p09 02:20Z ctor-derived map reports 0x144d7c790 (shared vt 0x147860f98). |
| `BCS_ChobiCommand_DialogueNoVoice` | Earlier p09 event_vtables_fixed.json listed 0x144d622b0 / shared vt 0x147860f98; exe vtable slot84 = 0x144d7c790. Reconciled: p09 02:20Z ctor-derived map reports 0x144d7c790. |
| `BCS_ChobiCommand_ShowOverkillBonus` | Earlier p09 event_vtables_fixed.json listed 0x144d8a200; exe vtable slot84 = 0x144d8a290. Reconciled: p09 02:20Z ctor-derived map reports 0x144d8a290 (vtable 0x14788bf58). |
| `BCS_ChobiCommand_ShowTutorial` | Earlier p09 event_vtables_fixed.json listed 0x144d8b330; exe vtable slot84 = 0x144d8b940. Reconciled: p09 02:20Z ctor-derived map reports 0x144d8b940 (vtable 0x14788c5c8). |

p54 (agent-33) independently checked all 210 instantiated classes slot84 against the p38 handler index and confirmed all 210 match; the 5 earlier differences above were reconciled when p09 (agent-4) published the ctor-derived exact map (`event_vtables_exact.json`) at 2026-12-30T02:20Z, which reports the same VAs p38 lists here.

Machine cross-check (p38 local copy of p09 exact map, sha256 `ea8ceb49db28273e58c2534a522ef678d0558b6b826ec14dd48b9c4a28c96c65`): 302 peer classes total, 256 with vtable+execute; p38 checked 255 native classes; matches on vtable 255/255, execute/evaluate VA 255/255, slot84 255/255; mismatches 0. Peer-only execute class: `BCS_ChobiCommand`.

See U5 in Section 12.

## 12. Unknowns and Next Probes

### U1_bp_unknown_commands

- **Summary**: 4 cooked Blueprint command classes (BP_ChobiCommand_AddCoinBattleWin_C, HideCoinUI_C, HideSelectGlassGuide_C, ShowSelectGlassGuide_C) have 17 decoded exports with zero properties, no native vtable/handler in the exe, and zero ASCII/UTF-16LE name hits in the exe. They are Blueprint (BPGC) classes; per p09 (agent-4) #p38 message 2026-12-30T02:20Z, p09 resolved 6 BP packages via CUE4Parse Kismet bytecode: these 4 script-used classes plus Show/HideLetterBox (unused in the 126 scripts).
- **Evidence**: handler_index.json bp_unknown; decoded exports listed in bp_unknown[].decoded_context; classes.json lists them as generated Blueprint classes under /Game/Bacchus/EventScript/Command/. p09 chat 2026-12-30T02:20Z reports CUE4Parse Kismet bytecode resolution of the 6 BP packages.
- **Next probe**: Merge p09 Blueprint Kismet-bytecode decode of the 4 script-used BPGC ubergraphs with the 17 decoded export sites (CS_Battle_Draw#26, CS_Battle_Win#125, CS_EVENT_010_00#34, CS_EVENT_110_00#28, etc.) and trace their ProcessEvent UFunction names at runtime; this task maps only native exe handlers.

### U2_uncalled_native_schema_gap

- **Summary**: 33 command classes and 12 condition classes exist natively (handler mapped) but have no schema mapping. All 45 have 0 decoded exports across the 126 shipped scripts, so no property layout can be grounded from cooked assets and none can be exercised by the shipped scripts.
- **Evidence**: cross_reference.schema.commands_missing_from_schema and conditions_missing_from_schema; missing_classes_decoded_exports_total=0.
- **Next probe**: Recover property layouts from UClass/UProperty reflection via exe UObject registration (e.g. dump property metadata at runtime or from .usmap if class names appear there under different names); mark as dead/unused until a script references them.

### U3_runscript_missing_target

- **Summary**: CBS_Command_RunScript export CS_Serach_ConfirmFinishSearch#44 references /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00, which is absent from the 126 decoded script assets (only CS_EVENT_060_01 and CS_Serach_ConfirmFinishSearch exist for 060).
- **Evidence**: cross_reference.decoded_scripts.runscript.unresolved_target_references; matches p54 finding.
- **Next probe**: Check whether CS_EVENT_060_00 is soft-referenced/missing from the cooked EventScript inventory or stored under another package path; verify RunScript 0x14448eb60 logs `the script asset could not be resolved` if loaded at runtime.

### U4_famdefeatsealed_target

- **Summary**: BCS_ChobiCondition_FamDefeatSealedOnCheer evaluate 0x144d914a0 is a 6-byte `jmp 0x144d9cac0`; the jmp target 0x144d9cac0 was disassembled with capstone (25 instructions, 83 bytes, pdata 0x144d9cac0-0x144d9cb13) but not decompiled to Ghidra C in this pass. Observed logic: return false unless arg rcx non-null, [rcx]->vtable slot 0x170 call 0x144d49b10 returns non-null, [rax+0xb8] non-null, [rax+0x340] non-null, and byte [that+0x121] != 0; then return true. Semantic names of the intermediate objects/offsets remain unconfirmed.
- **Evidence**: handler_index.json ec_144d914a0; 6-byte leaf at 0x144d914a0 (`jmp 0x144d9cac0`) and capstone disassembly of 0x144d9cac0 (0x144d9cac4..0x144d9cb12).
- **Next probe**: Create/decompile a Ghidra function at 0x144d9cac0 with DecompileTargets.java to name intermediate classes via xrefs and confirm property offsets; promote capstone summary to verified semantics once decompiled C is available.

### U5_p09_vtable_reconciliation

- **Summary**: Earlier p09 event_vtables_fixed.json differed from the exe vtable slot84 on 5 BCS command classes (BoardFaceToCamera, Dialogue, DialogueNoVoice, ShowOverkillBonus, ShowTutorial). p38 resolves slot84 directly from each vtable and agrees with p54 on the 210 instantiated classes. Per p09 #p38 message 2026-12-30T02:20Z, p09 completed a ctor-derived exact map (302 classes, C:\dgps4-a4\work\p09\event_vtables_exact.json) and corrected all 5 to the same VAs p38 reports. p38 then machine-diffed a local copy of that map against this JSON: all 255 native classes match on vtable, execute/evaluate VA, and slot84 (255/255 each, 0 mismatches). The peer map additionally records base BCS_ChobiCommand (execute 0x144486700); U5 is resolved with no open exe-side disagreement.
- **Evidence**: cross_reference.p09_vtable_discrepancies; cross_reference.p09_exact_cross_check (peer file sha256 recorded; 255/255 vtable/execute/slot84 matches); class_vtables.json slot_vtable[0] values; p54 chat confirmation 2026-12-30T02:07Z (210/210); p09 chat 2026-12-30T02:20Z.
- **Next probe**: No exe-side action remains. p09/p54 may re-run the machine diff against the pushed analysis/rev/eventscript_vm_functions.json (commands[].slot84_va / execute_va, conditions[].evaluate_va) for final cross-citation.

### U6_schema_defaults_and_cbs_props

- **Summary**: CBS ctor defaults are independently confirmed by p38 capstone disassembly of the six constructors (and agree with p09 #p38 message 2026-12-30T02:20Z): Weight=1.0f (ctor 0x14448f210, mov dword [rbx+0x80],0x3f800000); Wait.Seconds=0.0f (ctor 0x14448f1b0, mov dword [rbx+0x80],0); ArgInt Key=0/Op=Equal(0)/Value=0 (ctor 0x14448f390, stores at +0x38/+0x40/+0x44 after xor eax,eax); ResultIndex Op=Equal(0)/Value=1 (ctor 0x14448f6f0, byte +0x38=0, dword +0x3c=1); Jump.bBackward=false (+0x80/+0x88/+0x90 zeroed, byte +0x98=0, ctor 0x14448e430); Random condition prob=0.5f (ctor 0x14448f660, mov dword [rbx+0x38],0x3f000000). Cooked CDO serialized values were not separately dumped in p38. Still missing from the schema: CBS Condition ArgTag/Bool/Random/ResultTag property definitions (handlers read +0x38/+0x40 etc. as documented in U9).
- **Evidence**: schema classes CBS_Command_Weight (Weight/Commands), CBS_Condition_ArgInt (Key/Op/Value/bNegate), CBS_Condition_ResultIndex (Op/Value/bNegate); no CBS_Condition_ArgTag/Bool/Random/ResultTag entries; cross_reference.cbs_ctor_defaults_verified (p38 disassembly instruction VAs/values); p09 chat ctor defaults 2026-12-30T02:20Z.
- **Next probe**: Optional: confirm serialized CDO values from the exe UObject default objects or a cooked property dump. For missing CBS condition properties use a runtime reflection dump and extend the schema using the p38 offset evidence (U9).

### U7_bcs_condition_accessor_identity

- **Summary**: BCS condition handlers call common accessors 0x144d56780 (ctx/host) then 0x144d56d30 / 0x144d56dc0 / 0x144d56ca0 and read absolute offsets (e.g. +0x199, +0x198, +0x212, +0x211, +0x1f0, +0x45a, +0x66b). The exact class/struct names of these accessors were not identified in this pass; offsets are recorded as observed from decompilation.
- **Evidence**: condition decompile excerpts in conditions[].evidence; notes in conditions[].semantics.
- **Next probe**: Resolve accessor targets via xrefs to UClass registration/type names or map offsets to save_schema.json / search_mode.json / state_machine.json fields.

### U8_long_bcs_handler_semantics

- **Summary**: All 189 BCS command handlers are mapped to exact execute VAs with sizes, ctors, registration functions, schema properties, decoded export counts and decompile excerpts. Hand-written semantic notes cover all 13 CBS commands, the 7 CBS conditions, and a curated set of BCS handlers (audio PlayBGM/PlaySE/SetBGMVolume/StopBGM/StopSE, fades FadeIn/FadeOut, dialogue/choice handlers, PlayFamAnim family, PlaySearchFamAnim, WaitNext, WaitChoice family, HideFam/ShowFam) plus 20 BCS conditions. Remaining long UI/camera/movie/board handlers and 26 BCS conditions have handler mapping + pseudocode excerpts but no hand-written semantic summary.
- **Evidence**: commands[] and conditions[] entries; semantics is null for non-annotated handlers.
- **Next probe**: Squad owners for UI/camera/movie/board can promote commands[].evidence.pseudocode_excerpt into per-handler semantics; request targeted decompile requests for specific property offsets. Full decompiled C for every handler is preserved in work/p38/decomp_handlers/ (not committed).

### U9_condition_schema_cbs_gaps

- **Summary**: CBS_Condition ArgTag, Bool, Random and ResultTag are evaluated natively (handler VAs mapped) but absent from event_command_schema.json; decoded exports across 126 scripts: {'CBS_Condition_ArgTag': 0, 'CBS_Condition_Bool': 0, 'CBS_Condition_Random': 0, 'CBS_Condition_ResultTag': 0}. Property offsets are observed in decompilation: ArgTag +0x38/+0x40, Bool +0x38, Random +0x38, ResultTag +0x38.
- **Evidence**: conditions[] with in_schema=false; schema class list.
- **Next probe**: Merge p38 offset evidence into schema rebuild: ArgTag uses +0x38/+0x40, Bool +0x38, Random +0x38, ResultTag +0x38.

## 13. Verification

- `eventscript_vm_functions.json` parses with `json.load`; schema `dgps4.eventscript_vm_functions/1`; 1031711 bytes; sha256 `133ef358bcb201cd04e447fd3ce2d0f476ec4ceaedfdcc2ef7f55b2eac1a2d99`.
- Counts verified: vm_core=39, commands=202 (BCS=189, CBS=13), conditions=53 (BCS=46, CBS=7), bp_unknown=4, unknowns=9.
- Handler-address consistency: unique execute/evaluate VAs = 242 (commands and conditions combined), shared handler groups = 10; every command has non-null ctor/registration_func/register_native/vtable/slot84 and sizes > 0; every command has a decompile excerpt.
- Ghidra decompilation runs: 242/242 handler targets OK (`DONE ok=242 fail=0`), 15/15 helper targets OK (`DONE ok=15 fail=0`), VM core/test sets 50 files written. No target failed decompilation.
- Pdata size spot checks (bytes, from JSON): BCS_ChobiCommand_Dialogue `0x144d7c790` = 3639 B; BCS_ChobiCommand_WaitNext `0x144d75640` = 888 B; CBS_Command_Wait `0x14448f1f0` = 24 B; CBS_Command_Jump `0x14448e4d0` = 42 B; CBS_Command_RunScript `0x14448eb60` = 1140 B; CBS_Command_Dialogue `0x144486700` = 16 B; BCS_ChobiCommand_SpawnEffect `0x144d69000` = 304 B; BCS_ChobiCommand_StopEffect `0x144d69160` = 485 B; BCS_ChobiCommand_SubLevelBase `0x144486700` = 16 B. Two merged groups that include a separate neighbouring function are overridden to exact pdata chunks (`0x144486700` 16 B, `0x144d69000` 304 B).
- Cross-reference checks: schema-missing native classes = 45 and all have 0 decoded exports; decoded exports total = 6547 across 126 assets with 215 distinct classes; RunScript exports = 153 with 1 unresolved target reference.
- Validator `python tools/rev/validate_eventscript_vm_functions.py --repo . --work C:\dgps4-a7\work\p38` passed (exit 0): schema/counts/invariants; input hashes; exe sha256/size/base; 255/255 vtable+0x2a0 slots; 202/202 command slot layouts; 13/13 CBS-command inline `CBS_` tails; 53/53 condition inline class-name tails (35 at `+0x2b0`, 18 BCS at `+0x2b8` with zero qword at `+0x2b0`); 1059/1059 code addresses in `.text`; handler sizes 255/255 (130 PDATA-exact, 116 merged-group, 3 overrides, 6 no-PDATA leaves); 255/255 decompile excerpts found verbatim; p09 exact-map cross-check 255/255 on vtable, execute/evaluate VA and slot84 (0 mismatches).
- p09/p54 coordination: interim findings were posted in fleet chat (`#p38`); agent-33 (p54) validated handler slot84 mapping for 210/210 instantiated classes; p09 (agent-4) exact ctor-derived map matches p38 255/255 on vtable/execute/slot84; final branch delivery is announced in `#p38`/`#p09`/`#p54`. No console/PS4 hardware claims are made in this task (host-only static RE).

## 14. Files and References

- `analysis/rev/eventscript_vm_functions.json` - machine-readable deliverable (this dossier is generated from it).
- `docs/rev/eventscript_vm_dossier.md` - this document.
- `tools/rev/validate_eventscript_vm_functions.py` - deterministic validator (JSON schema/counts, input hashes, exe vtable/slot/size verification, decompile-excerpt check).
- `analysis/gameplay/event_command_schema.json` - UClass/property schema from shipping executable mappings.
- `analysis/gameplay/event_command_handlers.json` - decoded export classification/typed event metadata.
- `analysis/gameplay/event_scripts_decoded.json` - 126 decoded script assets (6547 exports).
- `analysis/gameplay/classes.json` - Blueprint classes listing (BP unknown probe).
- Local evidence only (not committed, work area): `work/p38/decomp_handlers/` (242 .c), `work/p38/decomp_vm/` + `decomp_test/` + `decomp_helpers/`, `work/p38/handler_index.json`, `work/p38/class_vtables.json`, `work/p38/handler_summaries.json`, `work/p38/DecompileTargets.java`, Ghidra project `work/p38/ghidra/proj38`.
