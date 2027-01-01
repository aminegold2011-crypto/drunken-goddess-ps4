# EventScript VM and command handler recovery (task p09)

**Status:** recovered from the shipping UE 5.8 executable and cooked packages; all **126/126** decoded EventScript assets validate (**PASS**, 0 failures). This document is the human-readable dossier for `analysis/gameplay/eventscript_vm_recovered.json` (schema `dgps4.eventscript_vm_recovered/1`) and `tests/vectors/eventscript_vm_vectors.json` (schema `dgps4.eventscript_vm_vectors/1`).

**Scope:** EventScript VM core, runtime context/command layout, serialization/default model, all **173** command classes used by the 126 scripts (12 CBS native, 157 BCS native, 4 Blueprint classes resolved from decoded Kismet bytecode), all **53** native condition classes (41 used in scripts, 12 unused), and independent structural validation of every decoded script export/reference/RunScript/Switch/Jump.

No original game files are included. Every semantic row is backed by an executable address, decompiled excerpt hash, constructor write, decoded bytecode program, or explicitly marked residual unknown.

## 1. Summary

| Metric | Value |
| --- | --- |
| Decoded scripts validated | 126 (PASS, 0 failures) |
| Total exports / properties | 6547 / 6541 |
| Root / command / condition exports | 126 / 6054 / 367 |
| Command classes | 173 (CBS 12, BCS 157, BP 4) |
| Native commands: curated / derived | 31 / 138 |
| Conditions total / used / unused | 53 / 41 / 12 |
| Conditions: curated / derived | 27 / 26 |
| VM core entries | 39 (37 with pseudocode, 2 disassembly-only) |
| Native commands with embedded pseudocode | 169/169 |
| Conditions with embedded pseudocode | 53/53 |
| RunScript exports resolved / dangling | 153 / 1 (49 distinct target assets) |
| BP classes resolved via bytecode | 4 shipped + 2 decoded-unused packages |
| Layout gaps (native command classes) | 7 (BCS_ChobiCommand_AcceptDialogue, BCS_ChobiCommand_ChoiceDialogue, BCS_ChobiCommand_Dialogue, BCS_ChobiCommand_DialogueNoVoice, BCS_ChobiCommand_HideSubLevel, BCS_ChobiCommand_ShowSubLevel, BCS_ChobiCommand_VoiceSyncDialogue) |
| Object references resolved | 6421/6421 |

Key headline semantics:

- **Dispatch contract (`0x14448b2d0` pump):** Execute is vtable slot 84 at `+0x2a0`. Return `0` means synchronous completion; the pump calls `post_exec 0x14448a1d0` and advances. Return `1` means yielded; state becomes `waiting(2)` unless a nested frame was pushed (`ctx+0x133==1`), where state stays `active(1)`.
- **Jump (`CBS_Command_Jump`):** Execute returns `0` and registers a target at `ctx+0xb8`; `post_exec` invokes `jump_handler 0x144488c50` to relocate the execution frame to the target export; slot90 is overridden at `0x14448e480`.
- **Conditions:** `cond_wrap 0x144486ff0` stores context at `cond+0x2c`, calls `cond_eval 0x144480730`, and XORs raw result with `bNegate` at `cond+0x28`. `cond_array 0x1444afbb0` ANDs conditions and returns *false* for an empty array; in contrast `CBS_Command_If` treats an empty Conditions list as true.
- **Switch:** `CBS_Command_Switch 0x14448f070` walks `Cases` in authored order via matcher `0x14448e290`; first match is appended to `SelectedCase` and pushed as a frame (`Case` then executes its `Commands`); an empty `Conditions` case matches as a default; no match returns `0`.
- **BP command classes:** all 4 script-used classes and both unused cooked letterbox packages were decoded from cooked Blueprint Kismet bytecode. They inherit base slot84 thunk `0x144486700` which dispatches `BlueprintImplementableEvent Execute`; the ubergraph programs call parent `CBS_Command:FinishExecute` (see residual unknown U10).
- **Missing RunScript target:** `CS_EVENT_060_00` does not exist in the cooked build. The single reference from `Search/CS_Serach_ConfirmFinishSearch` export 44 (outer 20) resolves to null, logs `the script asset could not be resolved` (`0x14756c310`), pushes no frame and returns `0` so the containing script continues. It must **not** be aliased to sibling `CS_EVENT_060_01`.

## 2. Provenance and reproducibility

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| analysis/gameplay/eventscript_vm_inputs.json | 1737341 | 15983c4e02f2aab403fec9e1af4b5fa014fd8ab5e4667cd36a1aa7f1de81b1f4 |
| analysis/gameplay/event_scripts_decoded.json | 3447156 | 4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c |
| analysis/gameplay/event_command_schema.json | 689679 | d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2 |
| analysis/gameplay/event_command_handlers.json | 159818 | f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691 |
| tools/gameplay/vm_recovered_core.py | builder module | a47b45d147a2650a9c89ad1b2bca8344403ac5e5c5f1cfbd8e7daf16bbd9ebe5 |
| tools/gameplay/vm_recovered_assemble.py | builder module | 29108363e6d4da853276545072c629c910a1e04f25b7931c9adbd9b7f4fc3f02 |
| tools/gameplay/vm_recovered_vectors.py | builder module | 792df50d9ff07b8f3b367482dd598882e6f499f724b042b59a522e1f148a3165 |
| tools/gameplay/vm_recovered_docs.py | builder module | 96f9d09567cc288314ee53f2184706029224dfca393313c3534d6d7a6bacb13b |

- Shipping executable: `{'name': 'PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe', 'bytes': 151393064, 'sha256': '9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082', 'image_base': '0x140000000'}`
- Work artifacts: `{'p38_vm.json': {'sha256': '133ef358bcb201cd04e447fd3ce2d0f476ec4ceaedfdcc2ef7f55b2eac1a2d99', 'bytes': 1031711, 'origin': 'agent-7 p38 (analysis/rev/eventscript_vm_functions.json on agent-7/p38 @8210cc0)'}, 'p54_catalog.json': {'sha256': 'e6d9e60d1b179bfed31bde24ec94c938cc679a8129809d80a580d8e259314c71', 'bytes': 3412365, 'origin': 'agent-33 p54 catalog snapshot (work/p09/refs copy)'}, 'p54_event_bp_command_bytecode.json': {'sha256': 'ac288fc0b5abd1832ccd1461e27c5a348a4b1eeda0b19006a73db70229ea3031', 'bytes': 127658, 'origin': 'p54 CUE4Parse BP Kismet bytecode dump'}, 'digest_commands.json': {'sha256': '2d9b899d88fa09aad8c874de5256722141254d77e7513d61ed73138190c6f99c', 'bytes': 309703, 'origin': 'p09 digest of 173 used command classes'}, 'digest_conditions.json': {'sha256': 'eb7eb7d4b736606d92d86d08785276f2dc89f3c1b5e7a4492cd601d9ab820519', 'bytes': 51239, 'origin': 'p09 digest of 53 c…`
- Rebuild: `python tools/gameplay/build_eventscript_vm_recovered.py`; byte-stability check: `python tools/gameplay/build_eventscript_vm_recovered.py --check`.
- Verification: `python tools/gameplay/verify_eventscript_vm_recovered.py` and `python tests/gameplay/test_eventscript_vm_recovered.py -v`.

## 3. Execution model

### 3.1 State machine

| Value | Meaning |
| --- | --- |
| 0 | idle |
| 1 | active |
| 2 | waiting/async-suspended |
| 3 | aborting/stopping |
| 4 | stopped |

Execution-model claims (each sourced from decompiled VM core entries embedded in JSON):

- A script run is a VM context (0x1c0+ bytes) holding a stack of frames; each frame references a resolved array of runtime command objects and a cursor index.
- Start(ctx,asset,owner) validates state and host gates, clones the asset command array into runtime instances, pushes the initial frame, notifies start listeners, then enters the run loop.
- The run loop (0x144488b70) is non-reentrant: if called while running it sets a reentry flag and returns; otherwise it pumps while state==1 and restarts if reentered.
- The pump (0x14448b2d0) first resumes pending async callbacks (0x20B entries) in LIFO order, then executes the next command of the top frame. Before Execute it resets the command, bumps sequence, stores generation/sequence/index, notifies enter listeners, and invokes vtable slot84 (+0x2a0).
- Execute returns bool: false means the command completed synchronously -> pump calls post_exec (0x14448a1d0); true means the command yielded -> if a nested frame was pushed (ctx+0x133==1) state stays active (1), otherwise state becomes waiting (2).
- post_exec clears current command, resets command fields, dispatches leave listeners, then if a Jump registered a target (ctx+0xb8) runs the jump handler 0x144488c50 to unwind frames and push the target subcommands before execution continues.
- Wait-like commands set cmd+0x4d and register a timer/world callback via 0x144486710; the callback 0x144486980 validates generation/sequence/current-command, marks the command finished, runs post_exec and re-enters the loop.
- Conditions are evaluated by 0x144480730 (virtual dispatch: slot84 native when [ufunc+0xd8]&0x80 is clear, else ProcessEvent slot74) and wrapped by 0x144486ff0 which XORs the bNegate flag at cond+0x28.
- Native abort entry 0x144480ec0 is a 26-byte thunk (increments [rdx+0x20] guard counter, tail-jumps to 0x1444886f0); the routine bails on state 0/3/4, otherwise bumps generation, sets state=3, clears the jump target, invokes slot85 (+0x2a8) on the active command and frame-stack commands, and when state==3 tears down frames/callbacks via stop_run 0x14448a2f0(ctx,1).

### 3.2 Runtime context layout (`ctx`)

| Offset | Field | Meaning |
| --- | --- | --- |
| 0x00 | base/UObject | UObject header/base (not inspected in this pass; ctx is a UObject-derived ScriptInstance) |
| 0x28 | start_listeners | Array {ptr,count,cap} of 0x10B listener entries invoked at Start (reverse order, vtable+0x50) |
| 0x3c | run_depth | Incremented on each Start |
| 0x40 | enter_listeners | Array of 0x10B entries dispatched when a command starts (vtable+0x50) |
| 0x58 | leave_listeners | Array of 0x10B entries dispatched when a command finishes (post_exec) |
| 0x88 | runtime_commands | Root runtime command instances copied from asset command array |
| 0x98 | runtime_commands_2 | Second runtime command array {ptr +0x98, count +0xa0, cap +0xa4}; start_check resets its count (+0xa0) to 0 and reallocates if capacity is negative |
| 0xb8 | jump_target | Pending Jump target command set by jump_register 0x14448aa80 and consumed by 0x144488c50 |
| 0xc0 | context_object | Context/owner object (param2 of start_check); returned by native_getcontext |
| 0xc8 | current_command | Currently executing command; cleared in post_exec/stop_run |
| 0xd0 | source_asset | Weakptr to running script asset |
| 0xd8 | start_param3 | Weakptr stored from Start param3 |
| 0xe0 | resolved_obj | Weakptr resolved at start_check |
| 0xe8 | host_weakptr | Weakptr to host/owner object (its +0x60/+0x64 and +0x18d byte gate start_check) |
| 0xf0 | frames | Frame stack, entry size 0x30; frame stores array ptr/count and cursor index at +0x10 |
| 0x100 | callbacks | Async callback stack, entry size 0x20 |
| 0x110 | state | 0 idle, 1 active, 2 waiting, 3 aborted/stopping, 4 stopped |
| 0x114 | generation | Incremented at start_check and abort; stale checks compare this |
| 0x118 | sequence | Incremented for each command dispatched; stored cmd+0x44 |
| 0x11c | asset_field_38 | Copied from asset+0x38 by Start |
| 0x120 | asset_field_78 | Copied from asset+0x78 by Start |
| 0x128 | jump_depth | Jump/nesting counter; reset by async_cb when ctx+0x131==0; incremented in jump handler |
| 0x12c | host_float_858 | Value copied from host object +0x858 (read as double in start_check, stored as float) |
| 0x130 | flag_130 | Zeroed by start_check |
| 0x131 | loop_running | Reentrancy guard set by loop |
| 0x132 | reentry_requested | Set when loop is re-entered while running |
| 0x133 | nested_frame_pushed | Set by nested_run; pump sets state=2 if 0 (waiting) else state=1 (active) |
| 0x134 | stop_latched | Set by stop_run (and word +0x134 set on stop) |
| 0x135 | aborting | When set wait_helper forces delay 0 |

### 3.3 Command runtime fields (`cmd`)

| Offset | Field | Meaning |
| --- | --- | --- |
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

### 3.4 VM core entry points (39)

| ID | VA | Bytes | Evidence | Kind | Summary |
| --- | --- | --- | --- | --- | --- |
| `start` | 0x14448af30 | 918 | ghidra_pseudocode | decompiled | VM start entry: resolves ctx+0xd8 weakptr or param3; calls start_check 0x1444898a0(ctx,param3,resolved); stores source asset weakptr ctx+0xd0; copies asset versions [asset+0x38] to ctx+0x11c and [asset+0x78] to ctx+0x120; clones asset command array [asset+0x28]/[asset+0x30] into runtime instances (0x14447d290 + 0x1414efa90) at ctx+0x88/+0x90; pushes initial 0x30B frame ctx+0xf0 via 0x1444882e0; calls 0x14448cc40(obj… |
| `start_check` | 0x1444898a0 | 683 | ghidra_pseudocode | decompiled | Start precondition and context init (683 bytes): rejects if state [+0x110]!=0, if weakptr ctx+0xe8 object has [+0x60]!=0 or [+0x64]>0, or if any resolved object byte [+0x18d]&8 is set. Then: sets weakptr ctx+0xe0 (resolved) when empty, increments generation +0x114, copies host+0x858 (read as double then cast to float) into ctx+0x12c, stores param2 at ctx+0xc0, stores param3 weakptr at ctx+0xd8, clears current comman… |
| `pump` | 0x14448b2d0 | 1960 | ghidra_pseudocode | decompiled | Pump (single VM step): (a) if callbacks count (+0x108)>0 pops last 0x20B callback entry, restores current command/generation/sequence and state=2, invokes callback vtable+0x50; (b) if frames count (+0xf8)==0 calls stop_run 0x14448a2f0(ctx,0). Else reads top frame (+0xf0, count +0xf8), resolves command array via 0x14448ad50, takes frame cursor index +0x10; if index<count increments and fetches next cmd. For a command… |
| `loop` | 0x144488b70 | 210 | ghidra_pseudocode | decompiled | Run loop: if ctx+0x131!=0 sets ctx+0x132=1 and returns (reentrancy guard); refcount-protects ctx; saves +0x131, sets 1; do { ctx+0x132=0; while state(+0x110)==1 call pump 0x14448b2d0; } while (ctx+0x132!=0 && state==1); restores +0x131 and releases ref. |
| `jump_handler` | 0x144488c50 | 3144 | ghidra_pseudocode | decompiled | Jump execution / frame relocation (called from post_exec when ctx+0xb8 set; 3144 bytes): consumes pending jump target, validates target/generation/state, walks target command chain, finds/derives root using FName SubCommands (0x147560120), increments nesting counter ctx+0x128 against configured limit, aborts via 0x1444886f0 if exceeded, otherwise unwinds frame/callback stacks to target frame and pushes 0x30B frames… |
| `listener_dispatch` | 0x144489b50 | 1660 | ghidra_pseudocode | decompiled | Listener dispatch: increments array lock/refcount at +0x14; reverse-iterates 0x10B entries invoking vtable+0x50(obj,a,b); clears lock; if any callback returned false compacts entries whose vtable+0x28() is true. |
| `post_exec` | 0x14448a1d0 | 282 | ghidra_pseudocode | decompiled | Post-execute: validates cmd/generation/sequence and cmd+0x40; sets cmd+0x4c=1; calls cmd reset 0x144486310; clears ctx+0xc8; state=1; dispatches leave listeners (ctx+0x58,ctx,cmd); if generation unchanged, state not 3/4, and (ctx+0xb8==0 or jump handler 0x144488c50(ctx,gen)!=0) returns 1 else 0. |
| `stop_run` | 0x14448a2f0 | 701 | ghidra_pseudocode | decompiled | Stop run: when ctx+0x134==0 sets state=4, word +0x134=1, clears current command +0xc8, destroys frame array (+0xf0/+0xf8 via 0x14447dae0) and callback array (+0x100/+0x108 via 0x14447da70), releases optional buffers. |
| `nested_run` | 0x14448a790 | 737 | ghidra_pseudocode | decompiled | Nested run: validates ctx, cmd, generation/sequence/current command and state 1\|2; resolves property command array via 0x14448ad50(ctx,&key,&out); pushes 0x30B frame holding resolved array; sets ctx+0x133=1 and state=1; returns 1 or 0. |
| `jump_register` | 0x14448aa80 | 115 | ghidra_pseudocode | decompiled | Jump registration: if cmd non-zero, ctx+0xc8==cmd, generation matches cmd+0x40, state not 3/4, and sequence matches ctx+0x118, stores ctx+0xb8=cmd. |
| `resolve_cmd_array` | 0x14448ad50 | 374 | ghidra_pseudocode | decompiled | Resolve command array: if target weakptr invalid and [param2+8]==0 returns ctx+0x88 (root runtime command array); else resolves context/object and property array via reflection helpers. |
| `get_section_prop` | 0x14448a5b0 | 23 | ghidra_pseudocode | decompiled | Section-property helper (23 bytes): if frames count ctx+0xf8==0 writes 0 to [rdx]; else computes element address from frames ptr ctx+0xf0 + (count*0x30) - 0x28 and copies the qword there to [rdx]; returns rdx. |
| `init_frame` | 0x14448cc40 | 546 | ghidra_pseudocode | decompiled | Init frame / detach: searches host frame registry obj+0x50/+0x58 for ctx; removes ctx from global registry array 0x148709458/+0x148709460/+0x148709468 calling vtable+0x50(obj,ctx) and dropping entries whose vtable+0x28() is true; clears weakptr obj+0x30 via 0x142302eb0. |
| `frame_push` | 0x144486e60 | 387 | ghidra_pseudocode | decompiled | Frame push: allocates 0x28B frame object (vtable 0x14756c100) with weakptr cmd at +0x18 and callback 0x144486980 at +0x20; resolves ctx via cmd+0x30; notes whether state==2; calls nested_run(ctx,cmd,key,...,gen,seq); on failure calls async_cb 0x144486980(cmd); else if state was 2 re-enters loop 0x144488b70. |
| `wait_helper` | 0x144486710 | 623 | ghidra_pseudocode | decompiled | Wait primitive: calls cmd reset 0x144486310, sets cmd+0x4d=1, resolves ctx via cmd+0x30, forces delay 0 when ctx+0x135 set, resolves world object via slot46 (vt+0x170); if world missing creates timer object (vt 0x14756c0a8, callback 0x144486cf0) and schedules FUN_141161720(...,delay) storing handle at cmd+0x58/+0x60; otherwise stores weakptr at cmd+0x38 and schedules world timer via 0x142fb0e70 + 0x144485d00/0x14448… |
| `async_cb` | 0x144486980 | 107 | ghidra_pseudocode | decompiled | Async resume callback: if cmd+0x4c==0, resolves ctx via cmd+0x30, verifies generation +0x114, sequence +0x118, current command ctx+0xc8, state 1\|2; sets cmd+0x4c=1; clears ctx+0x128 when ctx+0x131==0; sets state=1; calls post_exec and re-enters loop on success. |
| `cmd_init` | 0x144486310 | 295 | ghidra_pseudocode | decompiled | Command reset (slot85 for CBS via thunk 0x1444862c0): clears cmd+0x4d and releases timer/async handles at +0x50/+0x38, +0x58/+0x60, +0x68/+0x70/+0x78. |
| `cmd_reset_thunk` | 0x1444862c0 | 5 | ghidra_pseudocode | decompiled | CBS slot85 thunk (5 bytes): jmp 0x144486310 (cmd reset: clears cmd+0x4d and releases timer/async handles at +0x50/+0x38, +0x58/+0x60, +0x68/+0x70/+0x78). |
| `slot90_base` | 0x1444862d0 | 13 | ghidra_pseudocode | decompiled | Base slot90 helper (13 bytes): `xor eax,eax; mov [rdx],rax; mov [rdx+8],rax; mov rax,rdx; ret` — zeroes a 16-byte caller struct at rdx and returns rdx; overridden by Jump with 0x14448e480. |
| `slot86_resume` | 0x144486d60 | 15 | ghidra_pseudocode | decompiled | Slot86 helper (15 bytes): reads byte [rcx+0x4d]; if zero sets xmm1=0; jumps to wait_helper 0x144486710 (resume of an interrupted wait). |
| `slot89_debugstr` | 0x144486b30 | 348 | ghidra_pseudocode | decompiled | Slot89 debug-string builder: formats class/object names into an FString using vtable data/name. |
| `slot87_false` | 0x144480680 | 3 | ghidra_pseudocode | decompiled | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops. |
| `slot88_ret0` | 0x144479830 | 3 | ghidra_pseudocode | decompiled | Slot88 leaf (3 bytes): `ret 0` — returns 0 with no side effects. |
| `switch_case_match` | 0x14448e290 | 163 | disassembly | disassembly | Switch case matcher (163 bytes, disassembly verified): out flag is set to 1 at 0x14448e2aa before the empty-list check; iterates condition pointer list ({ptr at [rcx], count at [rcx+8]}) calling cond_wrap 0x144486ff0(cond,ctx) for each non-null entry (null entries pass); a single generation/state guard runs per iteration; if a condition is false it sets out flag=0 at 0x14448e329 and returns 1; an empty list returns… |
| `jump_slot90_override` | 0x14448e480 | 122 | disassembly | disassembly | Jump slot90 override (122 bytes, disassembly verified): builds a debug string `JUMP %s` (UTF-16 literal 0x14756c2c8) with the FString produced from cmd+0x80 via 0x1413126a0 (empty literal 0x146922a20) into caller buffer rdx via 0x1411756b0, frees the temp string and returns the buffer pointer. Debug/display helper only; it neither registers nor executes the jump. (Execute is 0x14448e4d0; see cmd_jump.) |
| `cond_eval` | 0x144480730 | 107 | ghidra_pseudocode | decompiled | Condition evaluation entry: finds UFunction by global FName 0x148ad2240 (0x1414ca620/0x1413ec140); if function flag [ufunc+0xd8]&0x80 == 0 dispatches via ProcessEvent (slot74/+0x250) with an out bool; otherwise calls native slot84 (+0x2a0) directly; returns bool. |
| `cond_wrap` | 0x144486ff0 | 79 | ghidra_pseudocode | decompiled | Condition wrapper: writes ctx weakptr to cond+0x2c, calls cond_eval 0x144480730, returns result XOR negate flag byte at cond+0x28. |
| `cond_array` | 0x1444afbb0 | 149 | ghidra_pseudocode | decompiled | Condition array AND helper (0x1444afbb0): if count (+0x58)==0 returns false; otherwise calls slot84 (+0x2a0) on the first condition and then on every remaining entry in the pointer array (+0x50), keeping the minimum AL byte with cmovb (logical AND, no early exit on false). |
| `cond_base` | 0x1444870e0 | 283 | ghidra_pseudocode | decompiled | Condition debug message builder: builds an FString from class/object names plus static strings `U` (0x146990374) and `CBS_Condition_` (0x14756c158) via 0x1411fdd80. |
| `native_abort` | 0x144480ec0 | 26 | ghidra_pseudocode | decompiled | Native abort entry (26-byte thunk): increments the call-counter qword at [rdx+0x20] (rdx is the UFunction caller guard/diagnostics pointer, not the VM context) then tail-jumps to the full abort routine 0x1444886f0 (Ghidra decompile follows the tail jump; 6712-byte body). The routine bails if state is 0/3/4; otherwise increments generation (+0x114), sets state=3, clears jump target +0xb8, collects the current command… |
| `native_getcontext` | 0x1444818e0 | 32 | ghidra_pseudocode | decompiled | Native getter (32 bytes): increments qword [rdx+0x20] (caller guard/diagnostics pointer, not ctx) then writes ctx+0xc0 (context object) to out r8. |
| `native_getcurrentcmd` | 0x144481a60 | 32 | ghidra_pseudocode | decompiled | Native getter: returns current command pointer at ctx+0xc8. |
| `native_getsectionprop` | 0x144481a80 | 52 | ghidra_pseudocode | decompiled | Native getter (52 bytes): increments qword [rdx+0x20], calls 0x14448a5b0(ctx,&local), writes the returned qword to out r8. |
| `native_getsourceasset` | 0x144481e20 | 51 | ghidra_pseudocode | decompiled | Native getter (51 bytes, pdata exact): increments qword [rdx+0x20] then resolves weakptr ctx+0xd0 via 0x141504aa0 and writes the resulting source asset pointer to out r8. |
| `native_getsourcever` | 0x144481e60 | 31 | ghidra_pseudocode | decompiled | Native getter (31 bytes): increments qword [rdx+0x20] then writes dword ctx+0x11c (source revision/field_38) to out r8. |
| `dialogue_helper` | 0x1444807a0 | 91 | ghidra_pseudocode | decompiled | Native Dialogue helper: resolves UFunction by FName 0x148ad2218 and dispatches through slot74 (ProcessEvent) or slot88 leaf; used by 16-byte Dialogue execute 0x144486700. |
| `asset_resolve` | 0x144484390 | 5 | ghidra_pseudocode | decompiled | Asset/weakptr resolve thunk (5 bytes): jmp 0x144484570 (body decompiled as thunk_FUN_144484570 via Ghidra tail-follow). Converts the property path/name object at param_2 to an FString, resolves the current context via 0x144486a90 (fallback 0x144479b70(0)), and resolves/loads the target via 0x1444843a0(param_1, ctx, path, param_3). |
| `compare_op` | 0x14448d300 | 35 | ghidra_pseudocode | decompiled | ECBS_CompareOp compare helper (35 bytes): switch on op byte — 0: ==, 1: !=, 2: <, 3: <=, 4: >, 5: >= — returns bool. |
| `runtime_class_lookup` | 0x14447d290 | 218 | ghidra_pseudocode | decompiled | Runtime command UClass lookup/registration helper (218 bytes, not an allocator): arg 0 lazily registers/returns UClass 0x148ad1ab8 via 0x1413ec640 (with 0x144480c40); non-zero lazily resolves/returns class object 0x148ad1ac0 via 0x1414edc40 with descriptor 0x1475617e0. |

### 3.5 Vtable contract

- `bcs_base_vtable` = `0x14785dfa8`
- `cbs_base_vtable` = `0x147562518`
- `slot84_vtable_offset` = `0x2a0`
- `slot85_vtable_offset` = `0x2a8`
- `slot86_vtable_offset` = `0x2b0`
- `slot87_vtable_offset` = `0x2b8`
- `slot88_vtable_offset` = `0x2c0`
- `slot89_vtable_offset` = `0x2c8`
- `slot90_vtable_offset` = `0x2d0`
- `slot91_vtable_offset` = `0x2d8`
- `slot92_vtable_offset` = `0x2e0`

**BCS slots (base `0x14785dfa8`):**

| Slot | Offset | Contract |
| --- | --- | --- |
| 84 | 0x2a0 | Execute(cmd) |
| 85 | 0x2a8 | OnAbort/reset override (base 0x144d563a0; 44 distinct values) |
| 86 | 0x2b0 | resume_if_waiting (base 0x144486d60; 14 distinct values) |
| 87 | 0x2b8 | predicate_false (0x144480680) |
| 88 | 0x2c0 | noop_ret0 (0x144479830) |
| 89 | 0x2c8 | debug_string (0x144486b30) |
| 90 | 0x2d0 | struct_zero (base 0x1444862d0; 5 BCS classes override with 0x144d7c100) |
| 91 | 0x2d8 | predicate_false (0x144480680) |
| 92 | 0x2e0 | finish hook (base 0x144d56700; 30 distinct values) |

**CBS slots (base `0x147562518`):**

| Slot | Offset | Contract |
| --- | --- | --- |
| 84 | 0x2a0 | Execute(cmd) |
| 85 | 0x2a8 | reset thunk (base 0x1444862c0 -> 0x144486310; 2 classes override with 0x14448e620) |
| 86 | 0x2b0 | resume_if_waiting (0x144486d60) |
| 87 | 0x2b8 | predicate_false (base 0x144480680; 2 overrides) |
| 88 | 0x2c0 | noop_ret0 (0x144479830) |
| 89 | 0x2c8 | debug_string (0x144486b30) |
| 90 | 0x2d0 | struct_zero (base 0x1444862d0; CBS_Command_Jump overrides with 0x14448e480, 2 others override) |
| 91 | 0x2d8 | predicate_false (base 0x144480680; 1 override 0x14448e1c0) |

- CBS commands: after 8 methods (slots 84..91, qword +0x2a0..+0x2d8) slot 92 (+0x2e0) is inline UTF-16 class name beginning `CBS_` (qword 0x5f005300420043, bytes 43 00 42 00 53 00 5f 00).
- 188/189 BCS commands have 9 method slots (slots 84..92, +0x2a0..+0x2e0). BCS_ChobiCommand_VoiceSyncDialogue has only 8 method slots (84..91); slot 92 (+0x2e0) is inline UTF-16 class name `BCS_...` (qword 0x5f005300430042). JSON commands[].slots stores the raw first 9 qwords for BCS commands (so VoiceSyncDialogue slot 92 is that inline name) and raw first 8 for CBS commands.
- All 53 condition vtables have slot 84 (+0x2a0) = native Evaluate and slot 85 (+0x2a8) = helper 0x1444870e0. Inline UTF-16 class name follows at slot 86 (+0x2b0) for 35/53 classes (28 BCS with `BCS_...` qword 0x5f005300430042; 7 CBS with `CBS_...` qword 0x5f005300420043). The other 18 BCS condition classes have an extra zero qword at slot 86 (+0x2b0) and inline `BCS_...` class name at slot 87 (+0x2b8). Each conditions[] entry records vtable_name_slot (86 or 87); JSON omits raw slots and records vtable/slot84_va/evaluate_va.

Cross-check with p38 machine diff: 255/255 native classes match on vtable, slot84 VA, and Execute/Evaluate VA (0 mismatches). Peer-only classes: BCS_ChobiCommand.

Reconciled earlier vtable discrepancies:

- `BCS_ChobiCommand_BoardFaceToCamera`: Earlier p09 event_vtables_fixed.json listed 0x144d72b10; exe vtable slot84 = 0x144d72b40 (p54 independently confirmed). Reconciled: p09 02:20Z ctor-derived map reports 0x144d72b40.
- `BCS_ChobiCommand_Dialogue`: Earlier p09 event_vtables_fixed.json listed 0x144d622b0 / shared vt 0x147860f98; exe vtable slot84 = 0x144d7c790. Reconciled: p09 02:20Z ctor-derived map reports 0x144d7c790 (shared vt 0x147860f98).
- `BCS_ChobiCommand_DialogueNoVoice`: Earlier p09 event_vtables_fixed.json listed 0x144d622b0 / shared vt 0x147860f98; exe vtable slot84 = 0x144d7c790. Reconciled: p09 02:20Z ctor-derived map reports 0x144d7c790.
- `BCS_ChobiCommand_ShowOverkillBonus`: Earlier p09 event_vtables_fixed.json listed 0x144d8a200; exe vtable slot84 = 0x144d8a290. Reconciled: p09 02:20Z ctor-derived map reports 0x144d8a290 (vtable 0x14788bf58).
- `BCS_ChobiCommand_ShowTutorial`: Earlier p09 event_vtables_fixed.json listed 0x144d8b330; exe vtable slot84 = 0x144d8b940. Reconciled: p09 02:20Z ctor-derived map reports 0x144d8b940 (vtable 0x14788c5c8).

### 3.6 Condition evaluation contract

- `entry`: 0x144480730 cond_eval
- `wrapper`: 0x144486ff0 cond_wrap: writes ctx weakptr to cond+0x2c, calls cond_eval, XORs byte cond+0x28 (bNegate)
- `array_helper`: 0x1444afbb0 cond_array: AND over condition array (count +0x58, ptr +0x50), empty array false
- `dispatch_rule`: If [UFunction+0xd8] & 0x80 == 0 -> ProcessEvent (slot74 +0x250) with out bool; otherwise call native slot84 (+0x2a0) directly

### 3.7 CBS builtins and handler address map

| Builtin | VA | Kind |
| --- | --- | --- |
| CallFunction | 0x14448da90 | command/handler |
| Case | 0x14448e150 | command/handler |
| Comment | 0x144480680 | command/handler |
| Dialogue | 0x144486700 | command/handler |
| If | 0x14448e340 | command/handler |
| Jump | 0x14448e4d0 | command/handler |
| Label | 0x144480680 | command/handler |
| Log | 0x144480680 | command/handler |
| Random | 0x14448e6b0 | command/handler |
| RunScript | 0x14448eb60 | command/handler |
| Switch | 0x14448f070 | command/handler |
| Wait | 0x14448f1f0 | command/handler |
| Weight | 0x14448e150 | command/handler |
| switch_case_match | 0x14448e290 | command/handler |
| jump_slot90_override | 0x14448e480 | command/handler |
| ArgBool | 0x14448f2a0 | condition handler |
| ArgInt | 0x14448f3d0 | condition handler |
| ArgTag | 0x14448f510 | condition handler |
| Bool | 0x14448f650 | condition handler |
| Random | 0x14448f6a0 | condition handler |
| ResultIndex | 0x14448f730 | condition handler |
| ResultTag | 0x14448f7d0 | condition handler |

Note: the 173 command classes used in shipped scripts contain 12 `CBS_Command_*` classes. `cbs_command_notes` additionally records the shared base/base-class note for `CBS_Command_Dialogue` / `BCS_ChobiCommand_SubLevelBase` (handler `0x144486700`, 16-byte leaf calling dialogue helper `0x1444807a0` and returning 1); those base classes are not instantiated in the 126 cooked scripts and are retained in `execution_model.semantics`.

### 3.8 Curated CBS command semantics

#### CBS_Command_CallFunction

CBS CallFunction: resolves active context object via 0x144486a90(cmd,&out); if FunctionName (cmd+0x80) is non-zero resolves UObject from cmd+0x80, finds UFunction (0x1414ca610), extracts parameter metadata, verifies Args array (cmd+0x88/+0x90) against expected parameter count/flags, then calls ProcessEvent (vtable slot74, +0x250) with the argument buffer. Decompiled return type is void.

#### CBS_Command_Case

CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0x90. The shared Execute reads no weight value (Switch 0x14448f070 evaluates only each case's Conditions array at case+0x80).

#### CBS_Command_Comment

No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

#### CBS_Command_Dialogue

16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase.

#### CBS_Command_If

CBS If: iterates Conditions ptr cmd+0x80 / count cmd+0x88 via cond_wrap 0x144486ff0; empty or zero conditions evaluate true; if false chooses ElseCommands FName (0x14755c370), else ThenCommands (0x14755c360); resolves FName via 0x141303e40 and calls frame_push 0x144486e60; returns 1. Aborts (returns 1 without pushing) when ctx generation +0x114 changes or state +0x110 is 3/4.

#### CBS_Command_Jump

CBS Jump: resolves context via cmd+0x30 weakptr (0x141504aa0); if non-null calls jump_register 0x14448aa80(ctx,cmd); always returns 0 so the pump runs post_exec, which consumes ctx+0xb8 through the jump handler 0x144488c50.

#### CBS_Command_Label

No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

#### CBS_Command_Log

No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops.

#### CBS_Command_Random

CBS Random (weighted selection): iterates Candidates (cmd+0x80 ptr / +0x88 count), reads float32 weight at candidate+0x80 (0 if candidate null) into a float array; calls rand() once at 0x14448e7e8 after building the array and before validation (a failing Random still consumes one RNG draw); computes float32 roll = (rand()&0x7fff) * float32(0x38000100=3.051851e-05) with mulss; sums positive finite weights in double (_finite 0x1468f2910), tracking the last positive index; total<=0 or no positive finite candidate returns 0 without selection; clamps roll to [0,1] (minss 1.0f/maxss 0.0f) and selects first index where double cumulative > roll*total else last positive index. On selection: resets SelectedCandidate array (+0x90/+0x98/+0x9c), appends candidate, frame_push SelectedCandidate FName (0x14755f980); returns 1 when a candidate was selected (mov bl,1 at 0x14448e99a) else 0 (xor bl,bl at 0x14448e9a3); tail `movzx eax, bl`.

#### CBS_Command_RunScript

CBS RunScript: resolves script asset weakptr at cmd+0x80 through 0x144484390; missing/unresolved logs `the script asset could not be resolved` (0x14756c310) and returns 0; the compiled-state check 0x144487d30 (state 4 compiled; <=0 never compiled; >0 != 4 stale) logs `the target script is not compiled: %s` (0x14756c360) with detail 0x14756c180/0x14756c1d0 and returns 0; rejects self/context recursion along call chain (0x14447c740/0x14447c820) with messages `the target script is already running further up the call chain` (0x14756c3b0) / `the target script is the one that started this run` (0x14756c430); enforces nested depth limit [uclass+0x118]->[cdo+0xa8] (CBS_Settings MaxNestedScriptDepth=8 in DefaultGame.ini per analysis/metadata/engine.json; negative limits cmovs-clamped to 0 and reject every RunScript) with `the nested script depth limit of %d was reached` (0x14756c4a0). On success copies asset subcommand array into cmd+0x90/+0x98 (count/ptr/cap at +0x90/+0x98/+0x9c), stores asset version cmd+0xc8, timestamp cmd+0xd0, ctx weakptr cmd+0xc0, pushes frame on `SubCommands` (0x147560120), returns 1.

#### CBS_Command_Switch

CBS Switch: resolves context via cmd+0x30 weakptr (0x141504aa0); if null returns 0. Iterates Cases ptr cmd+0x80 / count cmd+0x88; for each non-null case calls matcher 0x14448e290(case+0x80, ctx, &matched) (case Conditions array at case+0x80). If matcher returns 0 (abort), returns 1. If matched: resets SelectedCase array (cmd+0x90/+0x98/+0x9c), appends the case pointer, frame_push `SelectedCase` FName (0x147560508) and returns 1. If no case matched returns 0.

#### CBS_Command_Wait

CBS Wait: Execute (24 bytes) loads float Seconds (+0x80) into xmm1 and tail-calls wait_helper 0x144486710(cmd, delay), then returns 1 (yields until timer/callback resumes). Ctor 0x14448f1b0 sets vtable 0x147564a20 and zeroes +0x80 (default Seconds=0).

#### CBS_Command_Weight

CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0x90. The shared Execute reads no weight value (Switch 0x14448f070 evaluates only each case's Conditions array at case+0x80).

### 3.9 Curated BCS command notes

#### BCS_ChobiCommand_AcceptDialogue

BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool.

#### BCS_ChobiCommand_ChoiceDialogue

BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool.

#### BCS_ChobiCommand_Dialogue

BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.

#### BCS_ChobiCommand_DialogueNoVoice

BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.

#### BCS_ChobiCommand_FadeIn

BCS FadeIn: reads Duration float +0x98 and Wait bool +0x9c; resolves viewport and calls slots +0x8f0/+0x900/+0x8f8, helper 0x142884850, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when Wait && Duration>0 && state flag, else 0.

#### BCS_ChobiCommand_FadeOut

BCS FadeOut: reads Duration float +0x98, Color FColor bytes +0x9c..+0x9f normalized by 0.003921569, Wait bool +0xa0; calls 0x144d66130, 0x144d5cd00/0x144d5ccc0, viewport slots +0x900/+0x8f0, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when waiting, else 0.

#### BCS_ChobiCommand_HideFam

BCS HideFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion).

#### BCS_ChobiCommand_PlayBGM

BCS PlayBGM: resolves Sound InstancedStruct at +0x98 via 0x144484390, reads FadeInTime +0xa8, FadeOutTime +0xac, bKeepAfterScriptEnd +0xb0; calls audio helpers 0x144d4dc20 / 0x144d4f700 / 0x144d64500 (skip/state via 0x144d56750); returns bool.

#### BCS_ChobiCommand_PlayFamAnim

BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.

#### BCS_ChobiCommand_PlayFamAnimKeepCamera

BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.

#### BCS_ChobiCommand_PlayFamAnimNoVoice

BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `HandlePlayed` and `HandleFinished`; returns 1/0.

#### BCS_ChobiCommand_PlaySE

BCS PlaySE: reads Sound +0x98, Volume/Fade/loop fields at +0xa8/+0xac/+0xb4/+0xb8/+0xbc; calls 0x144d4e820 / 0x144d4ec80 / 0x144d64a50; returns bool.

#### BCS_ChobiCommand_PlaySearchFamAnim

BCS PlaySearchFamAnim: same animation scheduling family as 0x144d6a3b0 plus helper 0x144d573c0; callback strings `HandlePlayed`/`HandleFinished`; returns 1/0.

#### BCS_ChobiCommand_SetBGMVolume

BCS SetBGMVolume: reads Volume +0x98, Duration +0x9c, Wait +0xa0; calls 0x144d65070 and 0x144d4fae0; returns 1/0 (waiting vs immediate).

#### BCS_ChobiCommand_ShowFam

BCS ShowFam: calls 0x144d56740 then 0x144d56c10 (subsystem action); returns 0 (immediate completion).

#### BCS_ChobiCommand_StopBGM

BCS StopBGM: reads Sound/handle field at +0x98, calls 0x144d4dc20 / 0x144d4d070; always returns 0 (immediate completion).

#### BCS_ChobiCommand_StopSE

BCS StopSE: reads fields +0x98 and +0xa0, calls 0x144d4fe20; always returns 0.

#### BCS_ChobiCommand_SubLevelBase

16-byte leaf body (pdata 0x144486700-0x144486710): calls native dialogue helper 0x1444807a0 and returns 1. Shared by CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase.

#### BCS_ChobiCommand_VoiceSyncDialogue

BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTextRevealed`; reads fields including +0x80 and +0x88; decompiled return type is void.

#### BCS_ChobiCommand_WaitChoice

BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0.

#### BCS_ChobiCommand_WaitChoiceWithHelp

BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0.

#### BCS_ChobiCommand_WaitNext

BCS WaitNext: calls 0x144d75590(cmd, &UNK_14734dc98), zeroes wait flag byte cmd+0xf8, uses 0x144b81890 and callbacks 0x144d74ec0 / 0x144d759c0; returns 1 when waiting, 0 otherwise.

### 3.10 Curated condition notes (CBS and BCS)

#### cbs_condition_notes

- **CBS_Condition_ArgBool:** CBS Condition ArgBool: resolves active instance/context through 0x144487040, looks up argument key (cmd+0x38) via 0x144487660; missing value falls back to `<unknown>` (0x146973018) and returns false; otherwise returns stored bool.
- **CBS_Condition_ArgInt:** CBS Condition ArgInt: resolves instance via 0x144487040, reads int argument via 0x1444876a0, compares with ECBS_CompareOp byte at cmd+0x40 against value at cmd+0x44 using compare helper 0x14448d300; returns bool.
- **CBS_Condition_ArgTag:** CBS Condition ArgTag: resolves instance via 0x144487040, reads gameplay tag via 0x1444876e0, compares FName at cmd+0x40 using 0x144392080; absent tag returns inverted bool (decompiled absent-tag path returns !equal).
- **CBS_Condition_Bool:** CBS Condition Bool leaf: 5 bytes, `movzx eax,[rcx+0x38]; ret` (returns byte at +0x38).
- **CBS_Condition_Random:** CBS Condition Random: `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)`; returns bool.
- **CBS_Condition_ResultIndex:** CBS Condition ResultIndex: resolves instance via 0x144487040, fetches previous result index via 0x144487810 (field +0x180), compares with ECBS_CompareOp byte at cmd+0x38 and value int at cmd+0x3c using compare helper 0x14448d300.
- **CBS_Condition_ResultTag:** CBS Condition ResultTag: resolves instance via 0x144487040, fetches previous result tag via 0x144487820 (field +0x178), compares FName at cmd+0x38 using 0x144392080.

#### bcs_condition_notes

- **BCS_ChobiCondition_AfterRetry:** Reads byte +0x199 on accessor chain 0x144d56780()->0x144d56d30().
- **BCS_ChobiCondition_BarDrinkUsed:** Reads byte +0x212 on accessor chain 0x144d56780()->0x144d56dc0().
- **BCS_ChobiCondition_CanResumeSearch:** Calls 0x144e181a0(0x144d56780()->0x144d56dc0()); propagates bool.
- **BCS_ChobiCondition_ChallengeCanAdvance10:** Calls 0x144e08170(0x144d56780()->0x144d56d30(), 10).
- **BCS_ChobiCondition_ChallengeCanAdvance5:** Calls 0x144e08170(0x144d56780()->0x144d56d30(), 5).
- **BCS_ChobiCondition_ChallengeMode:** Calls 0x144e0c540(0x144d56780()->0x144d56d30()).
- **BCS_ChobiCondition_CurrentPhase:** Compares int field +0xc0 of 0x144d56780()->0x144d56ca0() against cmd+0x3c using CompareOp byte cmd+0x38 (0==,1!=,2<,3<=,4>,5>=).
- **BCS_ChobiCondition_CurrentRound:** Decompiled with CompareOp switch; schema mapping absent (unused in 126 decoded scripts).
- **BCS_ChobiCondition_DemoBuild:** 6-byte leaf `jmp 0x144480680` (always returns false).
- **BCS_ChobiCondition_FamDefeatSealedOnCheer:** 6-byte leaf `jmp 0x144d9cac0`; target function 0x144d9cac0 not decompiled in this pass (tracked as unknown).
- **BCS_ChobiCondition_FamRoomDocumentsRead:** Reads byte +0x211 on accessor chain 0x144d56780()->0x144d56dc0().
- **BCS_ChobiCondition_GameLevel:** Resolves subsystem object via 0x144d56740()->+0x228 registry lookup for class object 0x144cfba40(0); compares int [match+0x19c] with cmd+0x3c using CompareOp byte cmd+0x38.
- **BCS_ChobiCondition_HasEscapeSpecialSoul:** Decompiled; see evidence excerpt (schema-mapped condition with Op/Value comparison).
- **BCS_ChobiCondition_HasKey:** Resolves registry object via 0x144cff6e0(0), looks up class object at +0x100, scans array at +0xc8/+0xd0 for cmd+0x38 (KeyItemID); true if present.
- **BCS_ChobiCondition_LevelAdvanced:** Reads byte +0x45a on accessor chain 0x144d56780()->0x144d56ca0().
- **BCS_ChobiCondition_LoseSearch:** True when obj=0x144d56780()->0x144d56dc0() is non-null and bytes +0xc8==0 and +0x70==0.
- **BCS_ChobiCondition_NewGame:** Reads byte +0x198 on accessor chain 0x144d56780()->0x144d56d30().
- **BCS_ChobiCondition_OneNightEnding:** Reads ending count int +0x2b4 from 0x144e03a70(); resolves progress 0x144e0b710(0x144d56780()->0x144d56d30()); true when count>0 and count <= progress+1.
- **BCS_ChobiCondition_SearchResumed:** Reads byte +0x1f0 on accessor chain 0x144d56780()->0x144d56dc0().
- **BCS_ChobiCondition_TripDeath:** Requires byte +0x66b set on 0x144d56780()->0x144d56ca0(); resolves 0x144e03a70() and selects probability float at +0x24c or +0x250 based on 0x144e0c480(obj,+0x254); clamps to [0,1]; returns `(rand()&0x7fff)*3.051851e-05 < p`.

## 4. Serialization, property layouts and constructor defaults

### 4.1 Unversioned tagged-property model

- **The script export payload contains only serialized tagged properties; a missing property is omitted from payload and decoded JSON does not synthesize it.** (confirmed): event_script_decoder.py unversioned property loop + raw payload_hex in event_scripts.json; decoded output has no default-fill step.
- **When a property is omitted in an unversioned UE package, engine runtime uses the class/Blueprint CDO default; native class constructors establish those defaults for native fields.** (confirmed_for_native_fields_via_ctor; inferred_for_Blueprint_CDO): Constructor disassembly writes concrete native defaults and observed serialization patterns match them (e.g. FadeIn Wait default true -> only explicit false serializes; Weight default 1.0 -> 0/475 serialize; bBackward default false -> only true serializes). Blueprint CDO defaults are not present in the decoded payloads.
- **Explicitly serialized zero/false/empty values are real authored non-default overrides when the class default differs (e.g. FadeIn Duration 0.0, Wait false, FadeOut Color omitted).** (confirmed): Observed serialized literals and ctor defaults; explicit literal counts are in property_type_system.
- **For native classes covered by the constructor disassemblies, omitted fields take the ctor defaults listed under native_ctor_defaults; fields never serialized and not covered by a ctor remain inferred/unresolved and are not guessed here.** (confirmed_where_ctor_listed; inferred_or_unresolved_otherwise): eventscript_exe_links.json ctor_defaults (agent-33 disassembled 255 constructors, checked vtable LEA for all 255).

Property type system summary:


### 4.2 Native constructor defaults (18 verified constructors)

| Class | Ctor VA | Fields / defaults / observed | Evidence |
| --- | --- | --- | --- |
| CBS_Command_Wait | 0x14448f1b0 | Seconds @ 0x80 = 0.0 [present=429 omitted=0] | exe ctor disassembly; writes vtable 0x147564a20 |
| CBS_Command_Weight | 0x14448f210 | Weight @ 0x80 = 1.0 [present=0 omitted=475]; Commands @ 0x88 = [] [present=475 omitted=0] | exe ctor disassembly; writes vtable 0x147564d28 |
| CBS_Command_Jump | 0x14448e430 | Label @ 0x80 =  [present=65 omitted=0]; TargetPath @ 0x88 = [] [present=65 omitted=0]; bBackward @ 0x98 = False [present=2 omitted=63] | exe ctor disassembly; writes vtable 0x1475637f0 |
| CBS_Command_If | 0x14448e230 | Conditions @ 0x80 = [] [present=71 omitted=0]; ThenCommands @ 0x90 = [] [present=71 omitted=0]; ElseCommands @ 0xa0 = [] [present=28 omitted=43] | exe ctor disassembly; writes vtable 0x1475634f0 |
| CBS_Command_Switch | 0x14448efe0 | Cases @ 0x80 = [] [present=57 omitted=0]; SelectedCase @ 0x90 = [] [present=0 omitted=57] | exe ctor disassembly; writes vtable 0x147564718 |
| CBS_Command_Case | 0x14448e100 | Conditions @ 0x80 = [] [present=219 omitted=43]; Commands @ 0x90 = [] [present=239 omitted=23] | exe ctor disassembly; writes vtable 0x147562bd0 |
| CBS_Command_Random | 0x14448e5d0 | Candidates @ 0x80 = [] [present=82 omitted=0]; SelectedCandidate @ 0x90 = [] [present=0 omitted=82] | exe ctor disassembly; writes vtable 0x147564100 |
| CBS_Command_CallFunction | 0x14448d3a0 | FunctionName @ 0x80 =  [present=13 omitted=0]; Args @ 0x88 = [] [present=0 omitted=13] | exe ctor disassembly; writes vtable 0x1475628b8 |
| CBS_Command_RunScript | 0x14448ea30 | Script @ 0x80 = None [present=153 omitted=0]; SubCommands @ 0x90 = [] [present=0 omitted=153] | exe ctor disassembly; writes vtable 0x147564408 |
| CBS_Command_Label | 0x14448e500 | Name @ 0x80 =  [present=27 omitted=0] | exe ctor disassembly; writes vtable 0x147563af8 |
| CBS_Command_Log | 0x14448e590 | Verbosity @ 0x80 = 0 [present=0 omitted=2] | exe ctor disassembly; writes vtable 0x147563e00 |
| CBS_Condition_ArgBool | 0x14448f260 | Key @ 0x38 =  [present=1 omitted=0] | exe ctor disassembly; writes vtable 0x147565330 |
| CBS_Condition_ArgInt | 0x14448f390 | Key @ 0x38 =  [present=59 omitted=0]; Op @ 0x40 = 0 [present=1 omitted=58]; Value @ 0x44 = 0 [present=49 omitted=10] | exe ctor disassembly; writes vtable 0x147565610 |
| CBS_Condition_ResultIndex | 0x14448f6f0 | Op @ 0x38 = 0 [present=0 omitted=70]; Value @ 0x3c = 1 [present=51 omitted=19] | exe ctor disassembly; writes vtable 0x147566188 |
| BCS_ChobiCommand_FadeIn | 0x144d65ed0 | Duration @ 0x98 = 1.0 [present=240 omitted=7]; Wait @ 0x9c = True [present=204 omitted=43] | exe ctor disassembly; writes vtable 0x147864cf8 |
| BCS_ChobiCommand_FadeOut | 0x144d661b0 | Duration @ 0x98 = 1.0 [present=65 omitted=9]; Color @ 0x9c = 4278190080 [present=0 omitted=74]; Wait @ 0xa0 = True [present=2 omitted=72] | exe ctor disassembly; writes vtable 0x147865010 |
| BCS_ChobiCommand_HideComicBlackOut | 0x144d7eab0 | Duration @ 0x98 = 0.5 [present=10 omitted=1]; Wait @ 0x9c = False [present=4 omitted=7] | exe ctor disassembly; writes vtable 0x147865968 |
| BCS_ChobiCommand_PlayBGM | 0x144d646d0 | FadeInTime @ 0xa8 = 1.0 [present=16 omitted=22]; FadeOutTime @ 0xac = 1.0 [present=11 omitted=27]; bKeepAfterScriptEnd @ 0xb0 = False [present=17 omitted=21] | exe ctor disassembly; writes vtable 0x147872510 |

**Correction note:** Interim p09 ctordump.txt labelled 0x14448f210 as Wait ctor. Agent-33 verified from the ctor's rip-relative vtable LEA that 0x14448f210 writes vtable 0x147564d28 (CBS_Command_Weight) and sets +0x80=1.0f; CBS_Command_Wait's ctor is 0x14448f1b0 (vtable 0x147564a20) and writes +0x80=0.0f.

### 4.3 Observed literal serialization and omissions

| Literal kind | Count |
| --- | --- |
| int_zero | 8 |
| float_zero | 99 |
| bool_false | 645 |
| empty_string | 0 |
| empty_list | 0 |

Never-serialized property frequency (top 30 by class count):

| Property | Frequency / classes |
| --- | --- |
| ActiveInstance | 210 |
| RequiredContextClass | 169 |
| TimerWorld | 169 |
| bNegate | 30 |
| MaxWaitSeconds | 27 |
| Wait | 25 |
| ActiveWidget | 12 |
| AnimationProxy | 5 |
| FadeSeconds | 5 |
| Op | 5 |
| Speaker | 5 |
| Style | 5 |
| VoiceComponent | 5 |
| WaitTimeAfterFinishTextAnimation | 5 |
| Duration | 4 |
| TextSpeed | 4 |
| Auto | 3 |
| Color | 3 |
| Ease | 3 |
| HoldFirstFrame | 3 |
| Scale | 3 |
| Text | 3 |
| Angle | 2 |
| ButtonText | 2 |
| Fade | 2 |
| MaxStepSounds | 2 |
| ResolvedStepSound | 2 |
| SelectionSubsystem | 2 |
| Value | 2 |
| Voice | 2 |

**Case studies:**

- **CBS_Command_Wait — Wait timer seconds:** All 429 exports explicitly serialize Seconds (0 omitted); helper clamps negative to 0 and registers a latent timer. Correction to interim p09 label: 0x14448f210 is Weight's ctor, not Wait's. (confidence `confirmed_native_ctor`; evidence `CBS_Command_Wait ctor 0x14448f1b0; Execute 0x14448f1f0; wait helper 0x144486710`)
- **CBS_Command_Weight — Random candidate weight and nested commands:** Weight is omitted in all 475 exports, so native runtime weight is 1.0; all 475 Random.Candidates refs point to CBS_Command_Weight, making Random selection uniform over positive-weight candidates unless another Producer sets Weight explicitly. (confidence `confirmed_native_ctor`; evidence `CBS_Command_Weight ctor 0x14448f210; Execute 0x14448e150; Random Execute 0x14448e6b0 reads float +0x80`)
- **CBS_Command_Random — Random weighted selection:** Reads candidate object +0x80 float weight (null=0); u=(rand()&0x7fff)*3.051851e-05 clamped [0,1]; sums finite weights >0; picks first prefix u*total < cumulative (else last positive); writes SelectedCandidate and pushes frame only when positive finite total exists. (confidence `confirmed_native_ctor_and_handler`; evidence `CBS_Command_Random ctor 0x14448e5d0; Execute 0x14448e6b0`)
- **CBS_Command_Jump — Jump labels and execution-order target paths:** 65 exports serialize Label and TargetPath; bBackward serialized true only in 2 exports and omitted in 63 (default false). TargetPath entries contain {Section:'None', Index} where Index is validated 0..top_level_count-1. Backward jumps are recorded separately under anomalies. (confidence `confirmed_native_ctor_and_handler`; evidence `CBS_Command_Jump ctor 0x14448e430; Execute 0x14448e4d0; jump register 0x14448aa80`)
- **CBS_Condition_ArgInt — ArgInt key/op/value:** 59 exports always serialize Key; Op serialized once (GreaterOrEqual) and omitted 58 -> Equal; Value serialized 49 and omitted 10 -> 0. bNegate omitted all 59 and wrapper 0x144486ff0 inverts when +0x28 set (default false inferred from omission pattern + base wrapper). (confidence `confirmed_native_ctor`; evidence `CBS_Condition_ArgInt ctor 0x14448f390; Evaluate 0x14448f3d0; compare 0x14448d300`)
- **CBS_Condition_ResultIndex — ResultIndex op/value:** 70 exports omit Op in all 70 -> Equal; serialize Value in 51 and omit 19 -> default 1; omit bNegate all 70 -> base false inferred. Evaluate compares runtime result index via 0x14448d300(Op, result, Value). (confidence `confirmed_native_ctor`; evidence `CBS_Condition_ResultIndex ctor 0x14448f6f0; Evaluate 0x14448f730; compare 0x14448d300`)
- **BCS_ChobiCommand_Dialogue — Dialogue Auto/text and omitted optional fields:** Bool Auto is serialized only when true, consistent with unversioned serialization omitting a false default. Speaker, TextSpeed, MaxWaitSeconds, WaitTimeAfterFinishTextAnimation, Style and VoiceComponent are never serialized in this dataset; exact CDO values beyond Auto are not directly disassembled here. Text is 871 StringTableEntry keys. (confidence `inferred_from_serialization_plus_payload`; evidence `Decoded BCS_ChobiCommand_Dialogue payload stats; base CBS_Command_Dialogue handler 0x144486700`)
- **BCS_ChobiCommand_FadeIn — FadeIn duration/wait:** Observed Duration 240/247 (omitted 7 -> 1.0) and Wait 204/247 (only false serialized; omitted 43 -> true). No explicit value equals either ctor default, matching unversioned omission of defaults. (confidence `confirmed_native_ctor`; evidence `BCS_ChobiCommand_FadeIn ctor 0x144d65ed0`)
- **BCS_ChobiCommand_FadeOut — FadeOut duration/color/wait:** Observed Duration 65/74 (omitted 9), Color omitted 74/74, Wait serialized false 2 and omitted 72 (true). Explicit non-default values serialize; defaults are omitted. (confidence `confirmed_native_ctor`; evidence `BCS_ChobiCommand_FadeOut ctor 0x144d661b0; constant at 0x146945604 = 0xff000000`)
- **BCS_ChobiCommand_HideComicBlackOut — HideComicBlackOut duration/wait:** Observed Duration 10/11 (omitted 1 -> 0.5), Wait serialized true in 4 exports and omitted in 7 (-> false). The 4 explicit Wait=true exports are listed. (confidence `confirmed_native_ctor`; evidence `BCS_ChobiCommand_HideComicBlackOut ctor 0x144d7eab0`)
- **BCS_ChobiCommand_PlayBGM — PlayBGM fade times and keep flag:** Observed FadeInTime 16/38, FadeOutTime 11/38, bKeepAfterScriptEnd true 17 / omitted 21 (false). Explicit values serialize only when differing from ctor defaults. (confidence `confirmed_native_ctor`; evidence `BCS_ChobiCommand_PlayBGM ctor 0x144d646d0`)

`HideComicBlackOut.Wait` explicit-true exports despite ctor default `false`: 4 recorded in `defaults_and_omissions.hide_comic_blackout_wait_true_exports`.

### 4.4 Command property layout coverage

162 of 169 native command classes have parsed offsets for every schema property outside the three BCS base runtime properties (`RequiredContextClass`, `ActiveInstance`, `TimerWorld`). The remaining 7 classes have honest layout gaps because their base-class constructors (`CBS_Command_Dialogue`, `BCS_ChobiCommand_SubLevelBase`) are not in the decompiled class digest:

| Class | Missing offsets | Layout source | Execute VA |
| --- | --- | --- | --- |
| BCS_ChobiCommand_AcceptDialogue | Speaker, Text | chain:BCS_ChobiCommand_Dialogue | 0x144d7b470 |
| BCS_ChobiCommand_ChoiceDialogue | Speaker, Text | chain:BCS_ChobiCommand_Dialogue | 0x144d7b470 |
| BCS_ChobiCommand_Dialogue | Speaker, Text | own | 0x144d7c790 |
| BCS_ChobiCommand_DialogueNoVoice | Speaker, Text | chain:BCS_ChobiCommand_Dialogue | 0x144d7c790 |
| BCS_ChobiCommand_HideSubLevel | Level, Wait, MaxWaitSeconds | none | 0x144d6f6b0 |
| BCS_ChobiCommand_ShowSubLevel | Level, Wait, MaxWaitSeconds | none | 0x144d6f8a0 |
| BCS_ChobiCommand_VoiceSyncDialogue | Speaker, Text | chain:BCS_ChobiCommand_Dialogue | 0x144d7c790 |

## 5. Command catalog (173 classes)

Every command class in the 126 scripts has a dispatch binding, recovered semantic row, confidence level and test vector. Three evidence tiers are used and labelled explicitly:

- `confirmed_decompiled_curated` (31 native commands): hand-curated from the decompiled Execute body.
- `confirmed_handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed` (138 native commands): binding and top-level decompiled control flow/return expressions are confirmed; downstream callee game effects are not individually reversed in this pass. The embedded Ghidra pseudocode excerpt is retained with SHA-256 in JSON.
- `decoded_kismet_bytecode_exact` (4 Blueprint classes): Kismet ubergraph decoded from cooked packages; residual unknown is the native body of shared `CBS_Command:FinishExecute`.

### 5.1 CBS commands (12)

| Class | Exports | Binding | Size (B) | Return class / contract | Confidence | Recovered semantics summary |
| --- | --- | --- | --- | --- | --- | --- |
| `CBS_Command_CallFunction` | 13 | vt `0x1475628b8` slot84 `0x147562b58` -> `0x14448da90` | 1245 | void_or_unspecified | decompiled_curated | CBS CallFunction: resolves active context object via 0x144486a90(cmd,&out); if FunctionName (cmd+0x80) is non-zero resolves UObject from cmd+0x80, finds UFunction (0x1414ca610), extracts parameter metadata, verifies Args array (cmd+0x88/+0x90) against expecte… |
| `CBS_Command_Case` | 262 | vt `0x147562bd0` slot84 `0x147562e70` -> `0x14448e150` | 56 | returns_true | decompiled_curated | CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0… |
| `CBS_Command_Comment` | 1547 | vt `0x147562ed8` slot84 `0x147563178` -> `0x144480680` | 3 | returns_false | decompiled_curated | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops. |
| `CBS_Command_If` | 71 | vt `0x1475634f0` slot84 `0x147563790` -> `0x14448e340` | 236 | returns_true_and_false | decompiled_curated | CBS If: iterates Conditions ptr cmd+0x80 / count cmd+0x88 via cond_wrap 0x144486ff0; empty or zero conditions evaluate true; if false chooses ElseCommands FName (0x14755c370), else ThenCommands (0x14755c360); resolves FName via 0x141303e40 and calls frame_pus… |
| `CBS_Command_Jump` | 65 | vt `0x1475637f0` slot84 `0x147563a90` -> `0x14448e4d0` | 42 | returns_false | decompiled_curated | CBS Jump: resolves context via cmd+0x30 weakptr (0x141504aa0); if non-null calls jump_register 0x14448aa80(ctx,cmd); always returns 0 so the pump runs post_exec, which consumes ctx+0xb8 through the jump handler 0x144488c50. |
| `CBS_Command_Label` | 27 | vt `0x147563af8` slot84 `0x147563d98` -> `0x144480680` | 3 | returns_false | decompiled_curated | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops. |
| `CBS_Command_Log` | 2 | vt `0x147563e00` slot84 `0x1475640a0` -> `0x144480680` | 3 | returns_false | decompiled_curated | No-op leaf: `xor al,al; ret` (3 bytes); returns false so the pump immediately completes the command. Shared by CBS Comment/Label/Log and the BCS SubLevelBase virtual slots that are no-ops. |
| `CBS_Command_Random` | 82 | vt `0x147564100` slot84 `0x1475643a0` -> `0x14448e6b0` | 884 | void_or_unspecified | decompiled_curated | CBS Random (weighted selection): iterates Candidates (cmd+0x80 ptr / +0x88 count), reads float32 weight at candidate+0x80 (0 if candidate null) into a float array; calls rand() once at 0x14448e7e8 after building the array and before validation (a failing Rand… |
| `CBS_Command_RunScript` | 153 | vt `0x147564408` slot84 `0x1475646a8` -> `0x14448eb60` | 1140 | returns_false_or_dynamic | decompiled_curated | CBS RunScript: resolves script asset weakptr at cmd+0x80 through 0x144484390; missing/unresolved logs `the script asset could not be resolved` (0x14756c310) and returns 0; the compiled-state check 0x144487d30 (state 4 compiled; <=0 never compiled; >0 != 4 sta… |
| `CBS_Command_Switch` | 57 | vt `0x147564718` slot84 `0x1475649b8` -> `0x14448f070` | 311 | returns_true_and_false | decompiled_curated | CBS Switch: resolves context via cmd+0x30 weakptr (0x141504aa0); if null returns 0. Iterates Cases ptr cmd+0x80 / count cmd+0x88; for each non-null case calls matcher 0x14448e290(case+0x80, ctx, &matched) (case Conditions array at case+0x80). If matcher retur… |
| `CBS_Command_Wait` | 429 | vt `0x147564a20` slot84 `0x147564cc0` -> `0x14448f1f0` | 24 | returns_true | decompiled_curated | CBS Wait: Execute (24 bytes) loads float Seconds (+0x80) into xmm1 and tail-calls wait_helper 0x144486710(cmd, delay), then returns 1 (yields until timer/callback resumes). Ctor 0x14448f1b0 sets vtable 0x147564a20 and zeroes +0x80 (default Seconds=0). |
| `CBS_Command_Weight` | 475 | vt `0x147564d28` slot84 `0x147564fc8` -> `0x14448e150` | 56 | returns_true | decompiled_curated | CBS Case and Weight execute (56 bytes, shared): resolves FName `Commands` (0x14755b250) via 0x141303e40, calls frame_push 0x144486e60(cmd, FName) and returns 1. Case ctor 0x14448e100; Weight ctor 0x14448f210 sets Weight (+0x80)=1.0f and zeroes qwords +0x88/+0… |

### 5.2 BCS commands (157)

| Class | Exports | Binding | Size (B) | Return class / contract | Confidence | Recovered semantics summary |
| --- | --- | --- | --- | --- | --- | --- |
| `BCS_ChobiCommand_AcceptDialogue` | 3 | vt `0x147861570` slot84 `0x147861810` -> `0x144d7b470` | 188 | returns_false_or_dynamic | decompiled_curated | BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool. |
| `BCS_ChobiCommand_AchieveEnding` | 11 | vt `0x14785e2c8` slot84 `0x14785e568` -> `0x144d72190` | 542 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72190 (542 bytes; 161 reachable instructions); direct callees 0x14141a2a0, 0x142f072e0, 0x144cbf6b0, 0x144cfba40, 0x14115d520, 0x1411c4430, 0x144cc7d10, 0x144cc7f10, 0x144d72190, 0x144e051a0; command/runtime field offsets read or w… |
| `BCS_ChobiCommand_Achievement` | 2 | vt `0x14785e5f0` slot84 `0x14785e890` -> `0x144d723e0` | 194 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d723e0 (194 bytes; 56 reachable instructions); direct callees 0x144cbf6b0, 0x14141a2a0, 0x142f072e0, 0x144d723e0, 0x144ddbd50; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_false (uVar2… |
| `BCS_ChobiCommand_AddCoin` | 1 | vt `0x14785e918` slot84 `0x14785ebb8` -> `0x144d724e0` | 90 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d724e0 (90 bytes; 25 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d724e0, 0x144e12810; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_AddGlass` | 4 | vt `0x14785ec38` slot84 `0x14785eed8` -> `0x144d6cc20` | 178 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6cc20 (178 bytes; 52 reachable instructions); direct callees 0x144d56740, 0x144d56c10, 0x144d56ca0, 0x144d56cb0, 0x144d56d30, 0x144d6cc20, 0x144deb190, 0x144e09f50; command/runtime field offsets read or written: 0x98, 0x9c; return-… |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | 4 | vt `0x14785f288` slot84 `0x14785f528` -> `0x144d72570` | 90 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72570 (90 bytes; 27 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d72570, 0x144e0a690, 0x144e13590; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0, uVar2 & 0xf… |
| `BCS_ChobiCommand_ApplyBattleStartBonus` | 1 | vt `0x14785f5c0` slot84 `0x14785f860` -> `0x144d72600` | 42 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72600 (42 bytes; 13 reachable instructions); direct callees 0x144d56740, 0x144d56ca0, 0x144d72600, 0x144deb400; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_ApproveLevelAdvance` | 1 | vt `0x14785f900` slot84 `0x14785fba0` -> `0x144d72660` | 171 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72660 (171 bytes; 52 reachable instructions); direct callees 0x144cff6e0, 0x14141a2a0, 0x142f072e0, 0x144d72660, 0x144e29b80; command/runtime field offsets read or written: 0x170; return-expression class returns_false (uVar2 & 0xff… |
| `BCS_ChobiCommand_ArrangeGlassesSymmetric` | 1 | vt `0x14785fc40` slot84 `0x14785fee0` -> `0x144d6cd10` | 164 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6cd10 (164 bytes; 46 reachable instructions); direct callees 0x14141a2a0, 0x144d56740, 0x144d56ca0, 0x144d6cd10, 0x144dc5aa0; command/runtime field offsets read or written: 0x98; return-expression class returns_false (uVar3 & 0xfff… |
| `BCS_ChobiCommand_BoardEndFaceToCamera` | 2 | vt `0x147860270` slot84 `0x147860510` -> `0x144d72b10` | 45 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72b10 (45 bytes; 13 reachable instructions); direct callees 0x141304720, 0x144d72770, 0x144d72b10; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics are not indiv… |
| `BCS_ChobiCommand_BoardFaceToCamera` | 2 | vt `0x14785ff88` slot84 `0x147860228` -> `0x144d72b40` | 45 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72b40 (45 bytes; 13 reachable instructions); direct callees 0x141304720, 0x144d72770, 0x144d72b40; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics are not indiv… |
| `BCS_ChobiCommand_BreakAllGlasses` | 1 | vt `0x147860600` slot84 `0x1478608a0` -> `0x144d6ce20` | 1395 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6ce20 (1395 bytes; 315 reachable instructions); direct callees 0x144c31740, 0x144d37880, 0x14115d520, 0x1411c4430, 0x14125b5d0, 0x14125cb50, 0x14141a2a0, 0x142a07040, 0x142f9dd30, 0x144484390, 0x144af5a90, 0x144c332d0, 0x144c43c60,… |
| `BCS_ChobiCommand_CameraShake` | 8 | vt `0x147860938` slot84 `0x147860bd8` -> `0x144d65b00` | 726 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d65b00 (726 bytes; 195 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x144b05120, 0x141166460, 0x141168230, 0x141179050, 0x1411c4430, 0x142858620, 0x142884850, 0x142fb0e70, 0x144484390, 0x144b38930, 0x144b38f40,… |
| `BCS_ChobiCommand_ChangeComicImage` | 58 | vt `0x147860c60` slot84 `0x147860f00` -> `0x144d7ad20` | 840 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7ad20 (840 bytes; 221 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x142f1dc60, 0x143c20b60, 0x144d563d0, 0x141166460, 0x141168230, 0x141179050, 0x1411c4430, 0x142f1e400, 0x142f2bc00, 0x142fb0e70, 0x144484390,… |
| `BCS_ChobiCommand_ChoiceDialogue` | 1 | vt `0x147861278` slot84 `0x147861518` -> `0x144d7b470` | 188 | returns_false_or_dynamic | decompiled_curated | BCS AcceptDialogue / ChoiceDialogue (shared handler, 188 B): dialogue-choice dispatch using the same dialogue subsystem (0x144d7c2a0, 0x144d7d9f0, 0x144c9b3c0, etc.); returns bool. |
| `BCS_ChobiCommand_ClearFamRoomMorningTalk` | 1 | vt `0x1478618f0` slot84 `0x147861b90` -> `0x144d72ba0` | 68 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72ba0 (68 bytes; 20 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d72ba0, 0x144e06500, 0x144e08aa0; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream call… |
| `BCS_ChobiCommand_ClearVoiceEffect` | 4 | vt `0x147861c38` slot84 `0x147861ed8` -> `0x144d64420` | 215 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d64420 (215 bytes; 63 reachable instructions); direct callees 0x144d2e100, 0x14141a2a0, 0x142f072e0, 0x144d51c90, 0x144d56750, 0x144d64420; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_… |
| `BCS_ChobiCommand_ComicBlackOut` | 31 | vt `0x147861f68` slot84 `0x147862208` -> `0x144d7b680` | 683 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7b680 (683 bytes; 172 reachable instructions); direct callees 0x14141a2a0, 0x141504aa0, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x141502df0, 0x141505fd0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d563d0,… |
| `BCS_ChobiCommand_CountUpFamAlcoholMax` | 3 | vt `0x1478628f8` slot84 `0x147862b98` -> `0x144d69520` | 589 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d69520 (589 bytes; 142 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x142e45f70, 0x144daafa0, 0x142884850, 0x144484390, 0x144d49b10, 0x144d563d0, 0x144d56750, 0x144d69520, 0x144d69830; command/runtime field offs… |
| `BCS_ChobiCommand_DestroyActor` | 3 | vt `0x147862f90` slot84 `0x147863230` -> `0x144d622b0` | 950 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d622b0 (950 bytes; 252 reachable instructions); direct callees 0x1411c4430, 0x14141a2a0, 0x14113caa0, 0x141ef2100, 0x1423dc270, 0x1423f3900, 0x1423f8040, 0x1423fed90, 0x1425e8ad0, 0x1426167d0, 0x142fad9c0, 0x142fbcda0, 0x14301d7e0,… |
| `BCS_ChobiCommand_Dialogue` | 978 | vt `0x147860f98` slot84 `0x147861238` -> `0x144d7c790` | 3639 | void_or_unspecified | decompiled_curated | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTe… |
| `BCS_ChobiCommand_DialogueNoVoice` | 42 | vt `0x147860f98` slot84 `0x147861238` -> `0x144d7c790` | 3639 | void_or_unspecified | decompiled_curated | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTe… |
| `BCS_ChobiCommand_DisablePlayerControl` | 1 | vt `0x147863698` slot84 `0x147863938` -> `0x144d70810` | 162 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d70810 (162 bytes; 50 reachable instructions); direct callees 0x141504aa0, 0x142faec90, 0x144cfd3b0, 0x144d70810, 0x144dbb3f0; command/runtime field offsets read or written: 0x170, 0x6; return-expression class returns_false (uVar6 &… |
| `BCS_ChobiCommand_EnableDrunkEffect` | 9 | vt `0x1478639d0` slot84 `0x147863c70` -> `0x144d65e30` | 154 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d65e30 (154 bytes; 41 reachable instructions); direct callees 0x141303e40, 0x144cf4c20, 0x144d56740, 0x144d56ca0, 0x144d65e30, 0x144df10d0; command/runtime field offsets read or written: 0x98; diagnostic strings: ChobiSetDrunkEnable… |
| `BCS_ChobiCommand_EnablePlayerControl` | 5 | vt `0x147864030` slot84 `0x1478642d0` -> `0x144d708f0` | 162 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d708f0 (162 bytes; 50 reachable instructions); direct callees 0x141504aa0, 0x142faec90, 0x144cfd3b0, 0x144d708f0, 0x144dbb3f0; command/runtime field offsets read or written: 0x170, 0x6; return-expression class returns_false (uVar6 &… |
| `BCS_ChobiCommand_EndBoardDrinkPreview` | 2 | vt `0x147864370` slot84 `0x147864610` -> `0x144d709d0` | 42 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d709d0 (42 bytes; 13 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d709d0, 0x144e189a0; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_EndComic` | 4 | vt `0x1478646b0` slot84 `0x147864950` -> `0x144d7e8a0` | 513 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7e8a0 (513 bytes; 123 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x141504aa0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144cf5330, 0x144d55f90, 0x144d56080,… |
| `BCS_ChobiCommand_EndMainGame` | 1 | vt `0x1478649d0` slot84 `0x147864c70` -> `0x144d72f20` | 56 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72f20 (56 bytes; 18 reachable instructions); direct callees 0x144d56740, 0x144d56ca0, 0x144d72f20, 0x144defc00; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_FadeIn` | 247 | vt `0x147864cf8` slot84 `0x147864f98` -> `0x144d65f10` | 538 | returns_true_and_false | decompiled_curated | BCS FadeIn: reads Duration float +0x98 and Wait bool +0x9c; resolves viewport and calls slots +0x8f0/+0x900/+0x8f8, helper 0x142884850, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when Wait && Duration>0 && state flag, else 0. |
| `BCS_ChobiCommand_FadeOut` | 74 | vt `0x147865010` slot84 `0x1478652b0` -> `0x144d661f0` | 849 | returns_true_and_false | decompiled_curated | BCS FadeOut: reads Duration float +0x98, Color FColor bytes +0x9c..+0x9f normalized by 0.003921569, Wait bool +0xa0; calls 0x144d66130, 0x144d5cd00/0x144d5ccc0, viewport slots +0x900/+0x8f0, and 0x144de49e0/0x144de5440; returns 1 via 0x144d563d0 when waiting,… |
| `BCS_ChobiCommand_HideBoard` | 7 | vt `0x147865648` slot84 `0x1478658e8` -> `0x144d72f90` | 151 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d72f90 (151 bytes; 39 reachable instructions); direct callees 0x141303e40, 0x144ccbfa0, 0x144d56740, 0x144d56ca0, 0x144d72f90; command/runtime field offsets read or written: 0x98; diagnostic strings: ChobiHideBoard; return-expressio… |
| `BCS_ChobiCommand_HideComicBlackOut` | 11 | vt `0x147865968` slot84 `0x147865c08` -> `0x144d7eb50` | 609 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7eb50 (609 bytes; 159 reachable instructions); direct callees 0x141504aa0, 0x14141a2a0, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x141502df0, 0x141505fd0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d563d0,… |
| `BCS_ChobiCommand_HideDeathCall` | 1 | vt `0x147865c98` slot84 `0x147865f38` -> `0x144d7ee70` | 264 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7ee70 (264 bytes; 78 reachable instructions); direct callees 0x144ce5640, 0x14141a2a0, 0x142f072e0, 0x144d563d0, 0x144d56750, 0x144d57dc0, 0x144d7ee70; command/runtime field offsets read or written: 0x13, 0x170, 0x9c; return-expres… |
| `BCS_ChobiCommand_HideEnding` | 11 | vt `0x147865fc0` slot84 `0x147866260` -> `0x144d7f010` | 475 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f010 (475 bytes; 112 reachable instructions); direct callees 0x14141a2a0, 0x141176cc0, 0x1413ee610, 0x143dbe0a0, 0x144485b40, 0x144ce8290, 0x144cee190, 0x144d563d0, 0x144d61d40, 0x144d61f60, 0x144d7f010, 0x144d7f1f0, 0x144d99770;… |
| `BCS_ChobiCommand_HideFrame` | 10 | vt `0x14786ef18` slot84 `0x14786f1b8` -> `0x144d7f270` | 390 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f270 (390 bytes; 95 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144cf5330, 0x144d61d40, 0x144d61e60, 0x144d7f270; command/runtim… |
| `BCS_ChobiCommand_HideFullscreenMovie` | 3 | vt `0x14786f238` slot84 `0x14786f4d8` -> `0x144d7f430` | 158 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f430 (158 bytes; 50 reachable instructions); direct callees 0x144ce9180, 0x14141a2a0, 0x142f072e0, 0x144d5a0c0, 0x144d7f430; command/runtime field offsets read or written: 0x170; return-expression class returns_false (uVar5 & 0xff… |
| `BCS_ChobiCommand_HideGlowImages` | 1 | vt `0x14786f570` slot84 `0x14786f810` -> `0x144d7f500` | 213 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f500 (213 bytes; 65 reachable instructions); direct callees 0x144ce4b10, 0x14141a2a0, 0x142f072e0, 0x144d56750, 0x144d5c910, 0x144d7f500; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_… |
| `BCS_ChobiCommand_HideInputGuide` | 1 | vt `0x14786f8a0` slot84 `0x14786fb40` -> `0x144d7f610` | 482 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f610 (482 bytes; 124 reachable instructions); direct callees 0x143dbe0a0, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x144b64f60, 0x144cee190, 0x144d0c9b0, 0x144d61d40, 0x144d7f610, 0x144e4bb80; command/runti… |
| `BCS_ChobiCommand_HideNoise` | 2 | vt `0x14786fbd0` slot84 `0x14786fe70` -> `0x144d7f830` | 213 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f830 (213 bytes; 65 reachable instructions); direct callees 0x144ce4b10, 0x14141a2a0, 0x142f072e0, 0x144d56750, 0x144d5c920, 0x144d7f830; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_… |
| `BCS_ChobiCommand_HideOverkillBonus` | 2 | vt `0x14788c240` slot84 `0x14788c4e0` -> `0x144d8a200` | 136 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8a200 (136 bytes; 39 reachable instructions); direct callees 0x144d0a140, 0x14141a2a0, 0x144d61d40, 0x144d8a200, 0x144e76320; command/runtime field offsets read or written: 0x170; return-expression class returns_false (uVar5 & 0xff… |
| `BCS_ChobiCommand_HidePlayerAnim` | 2 | vt `0x14786fef0` slot84 `0x147870190` -> `0x144d70a30` | 360 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d70a30 (360 bytes; 88 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144d61d40, 0x144d70a30; command/runtime field offsets read or wr… |
| `BCS_ChobiCommand_HideScreenImage` | 2 | vt `0x147870220` slot84 `0x1478704c0` -> `0x144d7f940` | 213 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7f940 (213 bytes; 65 reachable instructions); direct callees 0x144ce6800, 0x14141a2a0, 0x142f072e0, 0x144d56750, 0x144d5dd20, 0x144d7f940; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_… |
| `BCS_ChobiCommand_HideSearchFam` | 17 | vt `0x147870558` slot84 `0x1478707f8` -> `0x144d6a0d0` | 70 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6a0d0 (70 bytes; 23 reachable instructions); direct callees 0x144d56740, 0x144d56c10, 0x144d573c0, 0x144d6a0d0; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_HideSubLevel` | 12 | vt `0x147870ba8` slot84 `0x147870e48` -> `0x144d6f6b0` | 160 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6f6b0 (160 bytes; 48 reachable instructions); direct callees 0x1429fb590, 0x142a06b30, 0x144d6f6b0, 0x144d6fbd0, 0x144d6fc40, 0x144d702e0; command/runtime field offsets read or written: 0xa8; return-expression class returns_true_an… |
| `BCS_ChobiCommand_HideWhiteOut` | 8 | vt `0x147870ed8` slot84 `0x147871178` -> `0x144d7fb60` | 213 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7fb60 (213 bytes; 65 reachable instructions); direct callees 0x144ce4b10, 0x14141a2a0, 0x142f072e0, 0x144d56750, 0x144d5c930, 0x144d7fb60; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_… |
| `BCS_ChobiCommand_LockInput` | 2 | vt `0x147871200` slot84 `0x1478714a0` -> `0x144d70bd0` | 131 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d70bd0 (131 bytes; 36 reachable instructions); direct callees 0x141304720, 0x144d70bd0, 0x144de49e0, 0x144de5440; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudo… |
| `BCS_ChobiCommand_MarkPaintingSeen` | 3 | vt `0x147871520` slot84 `0x1478717c0` -> `0x144d73060` | 107 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73060 (107 bytes; 33 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d73060, 0x144e06500, 0x144e0d7d0, 0x144e1aa10; command/runtime field offsets read or written: 0x98; return-expression class returns_false (… |
| `BCS_ChobiCommand_MarkTipAcquired` | 4 | vt `0x147871b90` slot84 `0x147871e30` -> `0x144d73160` | 55 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73160 (55 bytes; 17 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d73160, 0x144e0dc30; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_MoveComicImage` | 6 | vt `0x147871ec8` slot84 `0x147872168` -> `0x144d7fc90` | 566 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7fc90 (566 bytes; 126 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d563d0, 0x144d56750, 0x144d61d40, 0x144d7fc90,… |
| `BCS_ChobiCommand_PauseMovie` | 1 | vt `0x1478721f0` slot84 `0x147872490` -> `0x144d800b0` | 154 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d800b0 (154 bytes; 46 reachable instructions); direct callees 0x1413ee610, 0x143c2dd20, 0x143c2ef70, 0x144cee190, 0x144d4a1c0, 0x144d56740, 0x144d56c10, 0x144d800b0; return-expression class returns_false (uVar3 & 0xffffffffffffff00)… |
| `BCS_ChobiCommand_PlayBGM` | 38 | vt `0x147872510` slot84 `0x1478727b0` -> `0x144d64890` | 436 | returns_false | decompiled_curated | BCS PlayBGM: resolves Sound InstancedStruct at +0x98 via 0x144484390, reads FadeInTime +0xa8, FadeOutTime +0xac, bKeepAfterScriptEnd +0xb0; calls audio helpers 0x144d4dc20 / 0x144d4f700 / 0x144d64500 (skip/state via 0x144d56750); returns bool. |
| `BCS_ChobiCommand_PlayFamAnim` | 95 | vt `0x147872b68` slot84 `0x147872e08` -> `0x144d6a3b0` | 539 | returns_true_and_false | decompiled_curated | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `Han… |
| `BCS_ChobiCommand_PlayFamAnimKeepCamera` | 2 | vt `0x1478731b8` slot84 `0x147873458` -> `0x144d6a3b0` | 539 | returns_true_and_false | decompiled_curated | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `Han… |
| `BCS_ChobiCommand_PlayFamAnimNoVoice` | 6 | vt `0x147872ec0` slot84 `0x147873160` -> `0x144d6a3b0` | 539 | returns_true_and_false | decompiled_curated | BCS PlayFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera (shared handler): reads fields at +0x98, +0xa0, +0xa8, +0xac, +0xb8, +0xc1; calls 0x144d6a1e0, 0x144d56740, 0x144d56c10, 0x144daf560/0x144daf620, 0x144d563d0, 0x144c9b3c0; binds callbacks named `Han… |
| `BCS_ChobiCommand_PlayFamTrickCutIn` | 1 | vt `0x147873888` slot84 `0x147873b28` -> `0x144d6c2b0` | 601 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6c2b0 (601 bytes; 155 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x144ce79b0, 0x144d01cd0, 0x1414f4400, 0x141502df0, 0x142f072e0, 0x14447c740, 0x144484390, 0x144d56740, 0x144d56ca0, 0x144d58ca0, 0x144d6be80,… |
| `BCS_ChobiCommand_PlayFullscreenFlipbook` | 1 | vt `0x147873bb8` slot84 `0x147873e58` -> `0x144d809c0` | 837 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d809c0 (837 bytes; 225 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x14447cc90, 0x144c31740, 0x144ce79b0, 0x1414f4400, 0x141504aa0, 0x142f072e0, 0x14447c740, 0x144484390, 0x144c5a0f0, 0x144d563d0, 0x144d58b80,… |
| `BCS_ChobiCommand_PlayFullscreenMovie` | 9 | vt `0x147873ef0` slot84 `0x147874190` -> `0x144d812a0` | 675 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d812a0 (675 bytes; 167 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x143c1d6a0, 0x144ce9180, 0x1414f4400, 0x141504aa0, 0x142f072e0, 0x14447c740, 0x144484390, 0x144c5a0f0, 0x144d563d0, 0x144d5a180, 0x144d80150,… |
| `BCS_ChobiCommand_PlayMovie` | 13 | vt `0x147874230` slot84 `0x1478744d0` -> `0x144d81860` | 1038 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d81860 (1038 bytes; 267 reachable instructions); direct callees 0x141304350, 0x14141a2a0, 0x141486b20, 0x141502df0, 0x141504aa0, 0x141504cc0, 0x141505fd0, 0x144c9b3c0, 0x144ce4430, 0x1467d653b, 0x1413ee610, 0x144484390, 0x144cee190,… |
| `BCS_ChobiCommand_PlayPlayerAnim` | 11 | vt `0x147874570` slot84 `0x147874810` -> `0x144d70cb0` | 133 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d70cb0 (133 bytes; 36 reachable instructions); direct callees 0x1423e3b80, 0x144484390, 0x144d70cb0, 0x144d70d40; command/runtime field offsets read or written: 0x98, 0xa8, 0xac, 0xb0; return-expression class returns_false (uVar5 &… |
| `BCS_ChobiCommand_PlaySE` | 116 | vt `0x1478748a0` slot84 `0x147874b40` -> `0x144d64e40` | 550 | returns_false | decompiled_curated | BCS PlaySE: reads Sound +0x98, Volume/Fade/loop fields at +0xa8/+0xac/+0xb4/+0xb8/+0xbc; calls 0x144d4e820 / 0x144d4ec80 / 0x144d64a50; returns bool. |
| `BCS_ChobiCommand_PlaySearchFamAnim` | 309 | vt `0x147874bb8` slot84 `0x147874e58` -> `0x144d6c540` | 52 | returns_true_and_false | decompiled_curated | BCS PlaySearchFamAnim: same animation scheduling family as 0x144d6a3b0 plus helper 0x144d573c0; callback strings `HandlePlayed`/`HandleFinished`; returns 1/0. |
| `BCS_ChobiCommand_PlaySequence` | 1 | vt `0x147874ef8` slot84 `0x147875198` -> `0x144d673b0` | 498 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d673b0 (498 bytes; 120 reachable instructions); direct callees 0x141304350, 0x14141a2a0, 0x1443b2600, 0x144c9b3c0, 0x144d67060, 0x143ec2d40, 0x1443b7df0, 0x144484390, 0x144d563d0, 0x144d56740, 0x144d66e10, 0x144d673b0; command/runti… |
| `BCS_ChobiCommand_PlaySkillMovie` | 2 | vt `0x147875230` slot84 `0x1478754d0` -> `0x144d81e90` | 1407 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d81e90 (1407 bytes; 349 reachable instructions); direct callees 0x14141a2a0, 0x141504aa0, 0x143c1d6a0, 0x14447c650, 0x144484390, 0x144d56560, 0x144d61f60, 0x1411400d0, 0x141151930, 0x141178c10, 0x141179050, 0x1411c4430, 0x1413ee610,… |
| `BCS_ChobiCommand_PlayStaffRoll` | 2 | vt `0x147875560` slot84 `0x147875800` -> `0x144d82ad0` | 1851 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d82ad0 (1851 bytes; 468 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x141179050, 0x141502df0, 0x141166460, 0x141168230, 0x144b81890, 0x144d30060, 0x144d56740, 0x144d83260, 0x1411cdb90, 0x141504aa0, 0x142f072e0,… |
| `BCS_ChobiCommand_PreloadClass` | 2 | vt `0x147875888` slot84 `0x147875b28` -> `0x144d731e0` | 310 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d731e0 (310 bytes; 87 reachable instructions); direct callees 0x14447ca80, 0x144cc42f0, 0x14141a2a0, 0x142f072e0, 0x144d548a0, 0x144d731e0; command/runtime field offsets read or written: 0x170, 0x98, 0xa0, 0xa8; return-expression cl… |
| `BCS_ChobiCommand_PreloadFamAnim` | 2 | vt `0x147875bb0` slot84 `0x147875e50` -> `0x144d6c720` | 258 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6c720 (258 bytes; 62 reachable instructions); direct callees 0x141304350, 0x14141a2a0, 0x144c9b3c0, 0x144d563d0, 0x144d56740, 0x144d56c10, 0x144d6c610, 0x144d6c720, 0x144db02b0; command/runtime field offsets read or written: 0x98,… |
| `BCS_ChobiCommand_PreloadFamTrickCutIn` | 1 | vt `0x147875ef0` slot84 `0x147876190` -> `0x144d6c8e0` | 385 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6c8e0 (385 bytes; 113 reachable instructions); direct callees 0x1411c4430, 0x144ce79b0, 0x144d01cd0, 0x14141a2a0, 0x142f072e0, 0x144484390, 0x144d56740, 0x144d56ca0, 0x144d590d0, 0x144d6c8e0, 0x144dce340, 0x144dce450, 0x144df1ad0;… |
| `BCS_ChobiCommand_PreloadMovie` | 2 | vt `0x147876230` slot84 `0x1478764d0` -> `0x144d83600` | 586 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d83600 (586 bytes; 153 reachable instructions); direct callees 0x141504aa0, 0x14141a2a0, 0x141304350, 0x1443bb220, 0x144ce4430, 0x144d83430, 0x141502df0, 0x141505fd0, 0x143c2dd40, 0x144484390, 0x144d55af0, 0x144d55c10, 0x144d563d0,… |
| `BCS_ChobiCommand_PrepareBoardDrinkPreview` | 2 | vt `0x147876568` slot84 `0x147876808` -> `0x144d70fb0` | 42 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d70fb0 (42 bytes; 13 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d70fb0, 0x144e1b770; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_RadialBlur` | 1 | vt `0x147876bc8` slot84 `0x147876e68` -> `0x144d67660` | 655 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67660 (655 bytes; 153 reachable instructions); direct callees 0x1411c4430, 0x14141a2a0, 0x1426167d0, 0x1423dc270, 0x1423f3900, 0x1425e8ad0, 0x142884850, 0x142fbcda0, 0x144cfbcb0, 0x144d563d0, 0x144d56750, 0x144d67660, 0x144db5bd0;… |
| `BCS_ChobiCommand_RecordOneNight` | 2 | vt `0x147876ee8` slot84 `0x147877188` -> `0x144d733c0` | 68 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d733c0 (68 bytes; 20 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d733c0, 0x144e06500, 0x144e0f100; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream call… |
| `BCS_ChobiCommand_ReleaseWinCamera` | 6 | vt `0x147877210` slot84 `0x1478774b0` -> `0x144d67920` | 244 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67920 (244 bytes; 70 reachable instructions); direct callees 0x144d01be0, 0x14141a2a0, 0x142f072e0, 0x144d67920, 0x144de7600; command/runtime field offsets read or written: 0x170; return-expression class returns_false (uVar6 & 0xff… |
| `BCS_ChobiCommand_RemoveAllGlasses` | 8 | vt `0x147877548` slot84 `0x1478777e8` -> `0x144d6d3d0` | 421 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6d3d0 (421 bytes; 110 reachable instructions); direct callees 0x14115d520, 0x1411c4430, 0x14141a2a0, 0x144af5a90, 0x144d56740, 0x144d56ca0, 0x144d6d3d0, 0x144dc6a40; return-expression class returns_false (0, uVar6 & 0xfffffffffffff… |
| `BCS_ChobiCommand_ResetCameraOffset` | 4 | vt `0x147877ed8` slot84 `0x147878178` -> `0x144d67a60` | 199 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67a60 (199 bytes; 52 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d67a60, 0x144db60e0; command/runtime field offsets read or written: 0x13, 0x170, 0x98, 0x9c, 0x9d; return-expression class ret… |
| `BCS_ChobiCommand_ResetDepthOfField` | 34 | vt `0x147878208` slot84 `0x1478784a8` -> `0x144d67b70` | 152 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67b70 (152 bytes; 44 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d67b70, 0x144db5cc0; command/runtime field offsets read or written: 0x13, 0x170, 0x98, 0x9c; return-expression class returns_t… |
| `BCS_ChobiCommand_ResetScreenDark` | 1 | vt `0x147878868` slot84 `0x147878b08` -> `0x144d67d50` | 152 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67d50 (152 bytes; 44 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d67d50, 0x144db5d80; command/runtime field offsets read or written: 0x13, 0x170, 0x98, 0x9c; return-expression class returns_t… |
| `BCS_ChobiCommand_ResetVignette` | 10 | vt `0x147878b98` slot84 `0x147878e38` -> `0x144d67e30` | 152 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67e30 (152 bytes; 44 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d67e30, 0x144db5dd0; command/runtime field offsets read or written: 0x13, 0x170, 0x98, 0x9c; return-expression class returns_t… |
| `BCS_ChobiCommand_RestartMainGame` | 1 | vt `0x147878ec0` slot84 `0x147879160` -> `0x144d735c0` | 56 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d735c0 (56 bytes; 18 reachable instructions); direct callees 0x144d56740, 0x144d56ca0, 0x144d735c0, 0x144df5ed0; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_ResumeSearchMode` | 1 | vt `0x1478791f8` slot84 `0x147879498` -> `0x144d73630` | 56 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73630 (56 bytes; 18 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d73630, 0x144e1e040; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_RetryFromLastBattleOnRetry` | 1 | vt `0x147879528` slot84 `0x1478797c8` -> `0x144d736a0` | 225 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d736a0 (225 bytes; 59 reachable instructions); direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d736a0, 0x144e0f840; command/runtime field offsets read or written: 0x170; return-expression class returns_false (0, uVar3 & 0… |
| `BCS_ChobiCommand_RetryFromPreviousSearchOnRetry` | 2 | vt `0x147879868` slot84 `0x147879b08` -> `0x144d73790` | 225 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73790 (225 bytes; 59 reachable instructions); direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d73790, 0x144e0f870; command/runtime field offsets read or written: 0x170; return-expression class returns_false (0, uVar3 & 0… |
| `BCS_ChobiCommand_RetryFromSearchOnRetry` | 6 | vt `0x147879bb0` slot84 `0x147879e50` -> `0x144d73880` | 232 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73880 (232 bytes; 59 reachable instructions); direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d73880, 0x144e0fd00; command/runtime field offsets read or written: 0x170; return-expression class returns_false (0, uVar3 & 0… |
| `BCS_ChobiCommand_SetActorTexture` | 1 | vt `0x14787aec8` slot84 `0x14787b168` -> `0x144d62b00` | 1015 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d62b00 (1015 bytes; 250 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x1426167d0, 0x142f1dc60, 0x1423dc270, 0x1423e7490, 0x1423e78f0, 0x1423f0c40, 0x1423f3900, 0x1425dec60, 0x1425e8ad0, 0x142679ba0, 0x142a600b0,… |
| `BCS_ChobiCommand_SetBGMVolume` | 59 | vt `0x14787b1f8` slot84 `0x14787b498` -> `0x144d653e0` | 269 | returns_true_and_false | decompiled_curated | BCS SetBGMVolume: reads Volume +0x98, Duration +0x9c, Wait +0xa0; calls 0x144d65070 and 0x144d4fae0; returns 1/0 (waiting vs immediate). |
| `BCS_ChobiCommand_SetCameraFOV` | 6 | vt `0x14787b520` slot84 `0x14787b7c0` -> `0x144d67f00` | 113 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d67f00 (113 bytes; 32 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d67f00; command/runtime field offsets read or written: 0x13, 0x170; return-expression class returns_false (uVar5 & 0xffffffffffffff00). Ful… |
| `BCS_ChobiCommand_SetCameraOffset` | 65 | vt `0x14787b848` slot84 `0x14787bae8` -> `0x144d68000` | 207 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68000 (207 bytes; 52 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d68000, 0x144db60e0; command/runtime field offsets read or written: 0x13, 0x16, 0x170, 0xc8, 0xc9, 0xcc, 0xd0, 0xd1; return-ex… |
| `BCS_ChobiCommand_SetChallengeBGMLevel` | 5 | vt `0x14787bb78` slot84 `0x14787be18` -> `0x144d73c10` | 54 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73c10 (54 bytes; 17 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d73c10, 0x144e12700; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_SetComicDialoguePosition` | 24 | vt `0x14787beb0` slot84 `0x14787c150` -> `0x144d83f60` | 455 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d83f60 (455 bytes; 107 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d61d40, 0x144d83f60, 0x144d96b70, 0x144d97200;… |
| `BCS_ChobiCommand_SetDepthOfField` | 8 | vt `0x14787c1f8` slot84 `0x14787c498` -> `0x144d68120` | 1043 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68120 (1043 bytes; 293 reachable instructions); direct callees 0x1411c4430, 0x14141a2a0, 0x14113caa0, 0x141ef2100, 0x1423dc270, 0x1423f3900, 0x1423fed90, 0x1425e8ad0, 0x1426167d0, 0x142884850, 0x142fad9c0, 0x142fbcda0, 0x14301d7e0,… |
| `BCS_ChobiCommand_SetDrunkEffectLevel` | 9 | vt `0x14787c858` slot84 `0x14787caf8` -> `0x144d68570` | 153 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68570 (153 bytes; 41 reachable instructions); direct callees 0x141303e40, 0x144cf4c60, 0x144d56740, 0x144d56ca0, 0x144d68570, 0x144df10d0; command/runtime field offsets read or written: 0x98; diagnostic strings: ChobiSetDrunkLevel;… |
| `BCS_ChobiCommand_SetFamInRoom` | 5 | vt `0x14787cb90` slot84 `0x14787ce30` -> `0x144d73c80` | 82 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73c80 (82 bytes; 25 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d73c80, 0x144e06500, 0x144e12aa0; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full regis… |
| `BCS_ChobiCommand_SetFamRoomDocumentsRead` | 1 | vt `0x14787ceb8` slot84 `0x14787d158` -> `0x144d73d10` | 55 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73d10 (55 bytes; 17 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d73d10, 0x144e1f400; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_SetGlassLabel` | 3 | vt `0x14787d1f8` slot84 `0x14787d498` -> `0x144d6d800` | 319 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6d800 (319 bytes; 86 reachable instructions); direct callees 0x14141a2a0, 0x144d56740, 0x144d56ca0, 0x144d6d800, 0x144dc4c20; command/runtime field offsets read or written: 0x98, 0xa0; return-expression class returns_false (0, uVar… |
| `BCS_ChobiCommand_SetGoddessFragmentDisplayHidden` | 1 | vt `0x14787d520` slot84 `0x14787d7c0` -> `0x144d73d80` | 53 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d73d80 (53 bytes; 16 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d73d80; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudocode excerpt i… |
| `BCS_ChobiCommand_SetKeyItemDisplayHidden` | 9 | vt `0x14787d878` slot84 `0x14787db18` -> `0x144d742d0` | 755 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d742d0 (755 bytes; 211 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x141504aa0, 0x142a43be0, 0x144d061c0, 0x144d6dd10, 0x142f072e0, 0x144484390, 0x144c5a0f0, 0x144d56750, 0x144d73dc0, 0x144d73f80, 0x144d742d0,… |
| `BCS_ChobiCommand_SetPlayerInFamRoom` | 3 | vt `0x14787dbb8` slot84 `0x14787de58` -> `0x144d74720` | 55 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74720 (55 bytes; 17 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d74720, 0x144e200d0; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_SetPlayerLocation` | 10 | vt `0x14787dee8` slot84 `0x14787e188` -> `0x144d71460` | 74 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d71460 (74 bytes; 22 reachable instructions); direct callees 0x144d56740, 0x14240a3b0, 0x144d56ae0, 0x144d71460; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_SetPlayerRotation` | 10 | vt `0x14787e218` slot84 `0x14787e4b8` -> `0x144d714f0` | 332 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d714f0 (332 bytes; 75 reachable instructions); direct callees 0x144d56740, 0x14240ab30, 0x144d05700, 0x144d56ae0, 0x144d573c0, 0x144d714f0; command/runtime field offsets read or written: 0x98, 0xa0, 0xa8; return-expression class ret… |
| `BCS_ChobiCommand_SetPresentationLevel` | 2 | vt `0x14787e548` slot84 `0x14787e7e8` -> `0x144d6f7b0` | 180 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6f7b0 (180 bytes; 54 reachable instructions); direct callees 0x144cfd560, 0x14141a2a0, 0x142f072e0, 0x144d6f7b0, 0x144e02510; command/runtime field offsets read or written: 0x170, 0x98; return-expression class returns_false (uVar5… |
| `BCS_ChobiCommand_SetScreenDark` | 2 | vt `0x14787eba8` slot84 `0x14787ee48` -> `0x144d68940` | 220 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68940 (220 bytes; 45 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d68940, 0x144db5fa0; command/runtime field offsets read or written: 0x170, 0x98, 0x9c, 0xa0; return-expression class returns_t… |
| `BCS_ChobiCommand_SetVignette` | 9 | vt `0x14787eed0` slot84 `0x14787f170` -> `0x144d68a20` | 226 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68a20 (226 bytes; 45 reachable instructions); direct callees 0x142884850, 0x144cfbcb0, 0x144d563d0, 0x144d68a20, 0x144db6010; command/runtime field offsets read or written: 0x170, 0x98, 0x9c, 0xa0; return-expression class returns_t… |
| `BCS_ChobiCommand_SetVoiceEffect` | 4 | vt `0x14787f1f8` slot84 `0x14787f498` -> `0x144d655b0` | 428 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d655b0 (428 bytes; 121 reachable instructions); direct callees 0x141304720, 0x144d2e100, 0x14115ec10, 0x1411a8eb0, 0x1411c4430, 0x14141a2a0, 0x142f072e0, 0x144d528c0, 0x144d655b0; command/runtime field offsets read or written: 0x170… |
| `BCS_ChobiCommand_ShowBlackBelt` | 8 | vt `0x14787f858` slot84 `0x14787faf8` -> `0x144d84450` | 423 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d84450 (423 bytes; 98 reachable instructions); direct callees 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144cf5500, 0x144d61bc0, 0x144d61c90, 0x144d61ee0, 0x144d84450; c… |
| `BCS_ChobiCommand_ShowBoard` | 5 | vt `0x14787fb80` slot84 `0x14787fe20` -> `0x144d74790` | 151 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74790 (151 bytes; 39 reachable instructions); direct callees 0x141303e40, 0x144ccbfe0, 0x144d56740, 0x144d56ca0, 0x144d74790; command/runtime field offsets read or written: 0x98; diagnostic strings: ChobiShowBoard; return-expressio… |
| `BCS_ChobiCommand_ShowBoardDrinkPreview` | 1 | vt `0x14787fea0` slot84 `0x147880140` -> `0x144d71670` | 42 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d71670 (42 bytes; 13 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d71670, 0x144e17740; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview` | 1 | vt `0x1478801e0` slot84 `0x147880480` -> `0x144d717a0` | 440 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d717a0 (440 bytes; 107 reachable instructions); direct callees 0x14141a2a0, 0x142e45f70, 0x141502df0, 0x144484390, 0x144d563d0, 0x144d56740, 0x144d56750, 0x144d56dc0, 0x144d717a0, 0x144d71960, 0x144e17910, 0x144e204d0; command/runti… |
| `BCS_ChobiCommand_ShowComicChromaKey` | 3 | vt `0x147880538` slot84 `0x1478807d8` -> `0x144d84820` | 1027 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d84820 (1027 bytes; 272 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x142f1e400, 0x141504aa0, 0x141505fd0, 0x142f1dc60, 0x143c20b60, 0x144484390, 0x144d84690, 0x144d84780, 0x141166460, 0x141168230, 0x141179050,… |
| `BCS_ChobiCommand_ShowComicFlipbook` | 3 | vt `0x147880868` slot84 `0x147880b08` -> `0x144d84fc0` | 643 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d84fc0 (643 bytes; 142 reachable instructions); direct callees 0x144c31740, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144484390, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d56750, 0x144d61d40,… |
| `BCS_ChobiCommand_ShowComicImageOverlay` | 2 | vt `0x147880b98` slot84 `0x147880e38` -> `0x144d852b0` | 643 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d852b0 (643 bytes; 142 reachable instructions); direct callees 0x142f1e400, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x14141a2a0, 0x143dbe0a0, 0x144484390, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144d56750, 0x144d61d40,… |
| `BCS_ChobiCommand_ShowDeathCall` | 1 | vt `0x147881208` slot84 `0x1478814a8` -> `0x144d85c10` | 1228 | returns_false_or_dynamic | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d85c10 (1228 bytes; 302 reachable instructions); direct callees 0x14141a2a0, 0x1414f4400, 0x141502df0, 0x14282dc20, 0x142e45f70, 0x14447c740, 0x144484390, 0x144ce5640, 0x1411e5940, 0x142f072e0, 0x144d4dc20, 0x144d4ec80, 0x144d563d0,… |
| `BCS_ChobiCommand_ShowEnding` | 11 | vt `0x147881858` slot84 `0x147881af8` -> `0x144d86610` | 813 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d86610 (813 bytes; 195 reachable instructions); direct callees 0x14141a2a0, 0x142f1e400, 0x144d61f60, 0x141176cc0, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x143dbe0a0, 0x143dc4f40, 0x144484390, 0x144485b40, 0x144b64f60, 0x144ce8290,… |
| `BCS_ChobiCommand_ShowGlowImage` | 3 | vt `0x147889f60` slot84 `0x14788a200` -> `0x144d86c60` | 451 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d86c60 (451 bytes; 111 reachable instructions); direct callees 0x142f1e400, 0x144ce4b10, 0x14141a2a0, 0x142f072e0, 0x144484390, 0x144d56750, 0x144d5c940, 0x144d86c60; command/runtime field offsets read or written: 0x13, 0x17, 0x170,… |
| `BCS_ChobiCommand_ShowGrowthScreen` | 8 | vt `0x14788a288` slot84 `0x14788a528` -> `0x144d86f30` | 853 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d86f30 (853 bytes; 215 reachable instructions); direct callees 0x14141a2a0, 0x144cfba40, 0x144d61f60, 0x144d61fe0, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x142f072e0, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144cffb60, 0x144d563d0,… |
| `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` | 2 | vt `0x14788a5c8` slot84 `0x14788a868` -> `0x144d86f30` | 853 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d86f30 (853 bytes; 215 reachable instructions); direct callees 0x14141a2a0, 0x144cfba40, 0x144d61f60, 0x144d61fe0, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x142f072e0, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144cffb60, 0x144d563d0,… |
| `BCS_ChobiCommand_ShowInputGuide` | 1 | vt `0x14788ac38` slot84 `0x14788aed8` -> `0x144d87750` | 561 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d87750 (561 bytes; 154 reachable instructions); direct callees 0x14141a2a0, 0x143dbe0a0, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x144b64f60, 0x144cee190, 0x144d0c9b0, 0x144d61bc0, 0x144d61c90, 0x144d61d40, 0x144d87750,… |
| `BCS_ChobiCommand_ShowItemGet` | 6 | vt `0x14788af60` slot84 `0x14788b200` -> `0x144d87c10` | 1747 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d87c10 (1747 bytes; 416 reachable instructions); direct callees 0x14141a2a0, 0x144d87b10, 0x141502df0, 0x142f1e400, 0x144b81890, 0x144d03830, 0x144d56560, 0x144d61f60, 0x144d88350, 0x141178c10, 0x1411c4430, 0x1411cdb90, 0x1411ffd00,… |
| `BCS_ChobiCommand_ShowLevelRoundBanner` | 1 | vt `0x14788b298` slot84 `0x14788b538` -> `0x144d886f0` | 341 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d886f0 (341 bytes; 91 reachable instructions); direct callees 0x14141a2a0, 0x142fb1980, 0x144d02e50, 0x144d2fd90, 0x144d61bc0, 0x144d61c90, 0x144d61d40, 0x144d88630, 0x144d88690, 0x144d886f0, 0x144e03a70, 0x144e755c0; command/runtim… |
| `BCS_ChobiCommand_ShowLevelUp` | 3 | vt `0x14788b5d0` slot84 `0x14788b870` -> `0x144d890b0` | 847 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d890b0 (847 bytes; 205 reachable instructions); direct callees 0x14141a2a0, 0x144cfba40, 0x144d56560, 0x144d61f60, 0x144d88f10, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x142f072e0, 0x143dbe0a0, 0x144485b40, 0x144c88440, 0x144cee190,… |
| `BCS_ChobiCommand_ShowMainGameHud` | 2 | vt `0x14788b908` slot84 `0x14788bba8` -> `0x144d89e00` | 591 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d89e00 (591 bytes; 163 reachable instructions); direct callees 0x14141a2a0, 0x143dbe0a0, 0x1411c4430, 0x1413e9c20, 0x143dc4f40, 0x143dcc070, 0x144d61c90, 0x144d89e00; command/runtime field offsets read or written: 0x170, 0xa0, 0xa8,… |
| `BCS_ChobiCommand_ShowNoise` | 2 | vt `0x14788bc38` slot84 `0x14788bed8` -> `0x144d8a090` | 271 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8a090 (271 bytes; 78 reachable instructions); direct callees 0x144ce4b10, 0x14141a2a0, 0x142f072e0, 0x144d56750, 0x144d5c9e0, 0x144d8a090; command/runtime field offsets read or written: 0x170, 0x98, 0x9c, 0xa0; return-expression cl… |
| `BCS_ChobiCommand_ShowOverkillBonus` | 3 | vt `0x14788bf58` slot84 `0x14788c1f8` -> `0x144d8a290` | 566 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8a290 (566 bytes; 138 reachable instructions); direct callees 0x14141a2a0, 0x144d0a140, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x143dbe0a0, 0x144b64f60, 0x144cee190, 0x144d61bc0, 0x144d61c90, 0x144d61d40, 0x144d8a290,… |
| `BCS_ChobiCommand_ShowRabbitMemo` | 1 | vt `0x14788c8b8` slot84 `0x14788cb58` -> `0x144d74860` | 429 | returns_false_or_dynamic | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74860 (429 bytes; 120 reachable instructions); direct callees 0x1411e5940, 0x1411e8530, 0x141504aa0, 0x144cfc020, 0x144d56740, 0x144d56dc0, 0x144d74860, 0x144d8b940, 0x144e1a340, 0x144e36850, 0x144e36ab0, 0x144e36e10; command/runti… |
| `BCS_ChobiCommand_ShowScreenImage` | 2 | vt `0x14788cbf0` slot84 `0x14788ce90` -> `0x144d8a530` | 395 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8a530 (395 bytes; 105 reachable instructions); direct callees 0x142f1e400, 0x144ce6800, 0x14141a2a0, 0x142f072e0, 0x144484390, 0x144d56750, 0x144d5dd50, 0x144d8a530; command/runtime field offsets read or written: 0x13, 0x17, 0x170,… |
| `BCS_ChobiCommand_ShowSearchFam` | 6 | vt `0x14788cf28` slot84 `0x14788d1c8` -> `0x144d6cb20` | 70 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6cb20 (70 bytes; 23 reachable instructions); direct callees 0x144d56740, 0x144d56c10, 0x144d573c0, 0x144d6cb20; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; downstream callee semantics… |
| `BCS_ChobiCommand_ShowSoulResult` | 1 | vt `0x14788d250` slot84 `0x14788d4f0` -> `0x144d8a870` | 1590 | returns_dynamic_bool | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8a870 (1590 bytes; 439 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x143dbe0a0, 0x144d8a780, 0x141178c10, 0x144b64f60, 0x144cfcfd0, 0x144cff6e0, 0x144d2fb10, 0x144d56560, 0x144d61f60, 0x141304350, 0x1413ee610,… |
| `BCS_ChobiCommand_ShowSubLevel` | 10 | vt `0x14788d948` slot84 `0x14788dbe8` -> `0x144d6f8a0` | 160 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6f8a0 (160 bytes; 47 reachable instructions); direct callees 0x1429fb590, 0x142a06b30, 0x144d6f8a0, 0x144d6fbd0, 0x144d6fc40, 0x144d702e0; command/runtime field offsets read or written: 0x2e8, 0xa8; return-expression class returns_… |
| `BCS_ChobiCommand_ShowTipsList` | 1 | vt `0x14788dc78` slot84 `0x14788df18` -> `0x144d8b330` | 631 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8b330 (631 bytes; 155 reachable instructions); direct callees 0x14141a2a0, 0x144d8b1d0, 0x14447ca80, 0x144d30290, 0x144d56560, 0x141304350, 0x141502df0, 0x144c9b3c0, 0x144d563d0, 0x144d56700, 0x144d61bc0, 0x144d61c90, 0x144d61d40,… |
| `BCS_ChobiCommand_ShowTutorial` | 6 | vt `0x14788c5c8` slot84 `0x14788c868` -> `0x144d8b940` | 794 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8b940 (794 bytes; 197 reachable instructions); direct callees 0x14141a2a0, 0x144d8b7d0, 0x144d56560, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x141304350, 0x1413ee610, 0x141502df0, 0x143dbe0a0, 0x144b64f60, 0x144c9b3c0, 0x144cee190,… |
| `BCS_ChobiCommand_SpawnActor` | 5 | vt `0x14788e000` slot84 `0x14788e2a0` -> `0x144d62fa0` | 675 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d62fa0 (675 bytes; 158 reachable instructions); direct callees 0x1423dc270, 0x14113f360, 0x14125b5d0, 0x14141a2a0, 0x1423fb620, 0x142a07040, 0x142f9dd30, 0x144d62fa0, 0x1467ca450; command/runtime field offsets read or written: 0x170… |
| `BCS_ChobiCommand_SpawnEffect` | 8 | vt `0x14788e320` slot84 `0x14788e5c0` -> `0x144d69000` | 304 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d69000 (304 bytes; 62 reachable instructions); direct callees 0x1447e33d0, 0x1412bc710, 0x144484390, 0x14475d590, 0x144d69000; command/runtime field offsets read or written: 0x98, 0xa8, 0xb0, 0xb8, 0xc0, 0xc8, 0xd0, 0xd8; return-exp… |
| `BCS_ChobiCommand_StartComic` | 16 | vt `0x14788e648` slot84 `0x14788e8e8` -> `0x144d8be60` | 583 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8be60 (583 bytes; 143 reachable instructions); direct callees 0x14141a2a0, 0x144d61f60, 0x141178c10, 0x1411c4430, 0x1413ee610, 0x141504aa0, 0x143dbe0a0, 0x144b64f60, 0x144ce7bf0, 0x144cee190, 0x144cf52f0, 0x144d55f90, 0x144d560c0,… |
| `BCS_ChobiCommand_StartComicNoSkip` | 2 | vt `0x14788e968` slot84 `0x14788ec08` -> `0x144d8c0e0` | 152 | returns_dynamic_bool | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8c0e0 (152 bytes; 22 reachable instructions); direct callees 0x141304720, 0x144d55f90, 0x144d56170, 0x144d8be60, 0x144d8c0e0; return-expression class returns_dynamic_bool (uVar1). Full registered pseudocode excerpt is embedded; dow… |
| `BCS_ChobiCommand_StartMainGame` | 18 | vt `0x14788ec98` slot84 `0x14788ef38` -> `0x144d74a90` | 63 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74a90 (63 bytes; 19 reachable instructions); direct callees 0x144d56740, 0x144d56ca0, 0x144d74a90, 0x144df81f0; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full registered pseudoc… |
| `BCS_ChobiCommand_StartSearchMode` | 6 | vt `0x14788efc0` slot84 `0x14788f260` -> `0x144d74b00` | 71 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74b00 (71 bytes; 20 reachable instructions); direct callees 0x144d56740, 0x144d56dc0, 0x144d74b00, 0x144e200f0; command/runtime field offsets read or written: 0x98, 0x99; return-expression class returns_false (0). Full registered p… |
| `BCS_ChobiCommand_StopBGM` | 24 | vt `0x14788f2f8` slot84 `0x14788f598` -> `0x144d65790` | 55 | returns_false | decompiled_curated | BCS StopBGM: reads Sound/handle field at +0x98, calls 0x144d4dc20 / 0x144d4d070; always returns 0 (immediate completion). |
| `BCS_ChobiCommand_StopEffect` | 5 | vt `0x14788f618` slot84 `0x14788f8b8` -> `0x144d69160` | 485 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d69160 (485 bytes; 124 reachable instructions); direct callees 0x1411c4430, 0x141474ff0, 0x1414f3910, 0x1423f3900, 0x142629a30, 0x14462c410, 0x144d69160; command/runtime field offsets read or written: 0x170, 0x98, 0xa0; return-expre… |
| `BCS_ChobiCommand_StopEffectImmediate` | 4 | vt `0x14788f618` slot84 `0x14788f8b8` -> `0x144d69160` | 485 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d69160 (485 bytes; 124 reachable instructions); direct callees 0x1411c4430, 0x141474ff0, 0x1414f3910, 0x1423f3900, 0x142629a30, 0x14462c410, 0x144d69160; command/runtime field offsets read or written: 0x170, 0x98, 0xa0; return-expre… |
| `BCS_ChobiCommand_StopFullscreenFlipbook` | 1 | vt `0x14788fcc8` slot84 `0x14788ff68` -> `0x144d8c290` | 415 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8c290 (415 bytes; 108 reachable instructions); direct callees 0x14141a2a0, 0x144ce79b0, 0x144d597f0, 0x141502df0, 0x141504aa0, 0x142f072e0, 0x144c5a0f0, 0x144d563d0, 0x144d58b50, 0x144d80150, 0x144d8c290, 0x144d8c430; command/runti… |
| `BCS_ChobiCommand_StopMovie` | 1 | vt `0x147890338` slot84 `0x1478905d8` -> `0x144d8c510` | 157 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8c510 (157 bytes; 44 reachable instructions); direct callees 0x1413ee610, 0x144cee190, 0x144d4a1c0, 0x144d56740, 0x144d56c10, 0x144d8c510, 0x144da49f0; return-expression class returns_false (uVar3 & 0xffffffffffffff00, in_RAX & 0xf… |
| `BCS_ChobiCommand_StopSE` | 4 | vt `0x147890658` slot84 `0x1478908f8` -> `0x144d65810` | 95 | returns_false | decompiled_curated | BCS StopSE: reads fields +0x98 and +0xa0, calls 0x144d4fe20; always returns 0. |
| `BCS_ChobiCommand_TiltBoard` | 5 | vt `0x1478909b0` slot84 `0x147890c50` -> `0x144d74c60` | 79 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74c60 (79 bytes; 25 reachable instructions); direct callees 0x144d56740, 0x144d56ca0, 0x144d74c60, 0x144e428b0, 0x144e42f40; command/runtime field offsets read or written: 0x98; return-expression class returns_false (0). Full regis… |
| `BCS_ChobiCommand_UseBarDrink` | 1 | vt `0x147890cd0` slot84 `0x147890f70` -> `0x144d74ce0` | 123 | returns_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d74ce0 (123 bytes; 37 reachable instructions); direct callees 0x144d56740, 0x144d56d30, 0x144d56dc0, 0x144d74ce0, 0x144e0f760, 0x144e1f3d0; return-expression class returns_false (0). Full registered pseudocode excerpt is embedded; d… |
| `BCS_ChobiCommand_VanishActor` | 1 | vt `0x147890ff8` slot84 `0x147891298` -> `0x144d639b0` | 1745 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d639b0 (1745 bytes; 444 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x141502df0, 0x1414f4400, 0x142e45f70, 0x14447c740, 0x144d4dc20, 0x144d56750, 0x144d637d0, 0x144d642f0, 0x14113caa0, 0x14113f360, 0x141166460,… |
| `BCS_ChobiCommand_VoiceSyncDialogue` | 12 | vt `0x147891320` slot84 `0x1478915c0` -> `0x144d7c790` | 3639 | void_or_unspecified | decompiled_curated | BCS Dialogue / DialogueNoVoice / VoiceSyncDialogue (shared handler, 3639 B): large dialogue dispatch using 0x144d7c2a0, 0x144d616a0, 0x144d7d9f0, 0x144d7d5d0, 0x144d7dec0, 0x144c9b3c0; binds text-animation callbacks `HandleTextAnimationFinished` and `HandleTe… |
| `BCS_ChobiCommand_WaitCameraFade` | 3 | vt `0x147891648` slot84 `0x1478918e8` -> `0x144d68bc0` | 511 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d68bc0 (511 bytes; 127 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x141166460, 0x141168230, 0x141179050, 0x1411c4430, 0x142884850, 0x142fb0e70, 0x1444d9be0, 0x144d563d0, 0x144d56700, 0x144d56750, 0x144d68b30,… |
| `BCS_ChobiCommand_WaitChoice` | 22 | vt `0x147891970` slot84 `0x147891c10` -> `0x144d8cbb0` | 822 | returns_true_and_false | decompiled_curated | BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0. |
| `BCS_ChobiCommand_WaitChoiceWithHelp` | 11 | vt `0x147891cc0` slot84 `0x147891f60` -> `0x144d8cbb0` | 822 | returns_true_and_false | decompiled_curated | BCS WaitChoice / WaitChoiceWithHelp (shared handler): reads fields at +0x90, +0xa0, +0xb8..+0xe4; binds callback `HandleChoiceSelected`; uses 0x144d8c7b0, 0x144d56560, 0x144d56700; returns 1/0. |
| `BCS_ChobiCommand_WaitConfirm` | 1 | vt `0x147892018` slot84 `0x1478922b8` -> `0x144d8d600` | 2615 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8d600 (2615 bytes; 647 reachable instructions); direct callees 0x14141a2a0, 0x141504aa0, 0x141304720, 0x141179050, 0x141402360, 0x1414d0a20, 0x141502df0, 0x143d8b430, 0x144d0ce60, 0x144d56150, 0x144d61fe0, 0x144d8e180, 0x144d8e340,… |
| `BCS_ChobiCommand_WaitEvent` | 1 | vt `0x147892340` slot84 `0x1478925e0` -> `0x144d75010` | 881 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d75010 (881 bytes; 205 reachable instructions); direct callees 0x14141a2a0, 0x1411cdb90, 0x141502df0, 0x1444875b0, 0x144b82500, 0x144b82ba0, 0x144ce70e0, 0x144d563d0, 0x144d56740, 0x144d74ec0, 0x144d74f10, 0x144d75010, 0x1467ca450;… |
| `BCS_ChobiCommand_WaitFullscreenMovie` | 4 | vt `0x147892668` slot84 `0x147892908` -> `0x144d8e6a0` | 402 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8e6a0 (402 bytes; 94 reachable instructions); direct callees 0x14141a2a0, 0x144ce9180, 0x141502df0, 0x141504aa0, 0x142f072e0, 0x144c5a0f0, 0x144d563d0, 0x144d80150, 0x144d8e6a0, 0x144d8e800; command/runtime field offsets read or wr… |
| `BCS_ChobiCommand_WaitMovieTime` | 2 | vt `0x1478929a0` slot84 `0x147892c40` -> `0x144d8e9c0` | 600 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8e9c0 (600 bytes; 144 reachable instructions); direct callees 0x14141a2a0, 0x141502df0, 0x141166460, 0x141168230, 0x141179050, 0x1411c4430, 0x141504aa0, 0x141505fd0, 0x142fb0e70, 0x143c2cbd0, 0x143c2dd10, 0x143c2dd20, 0x1444d9be0,… |
| `BCS_ChobiCommand_WaitNext` | 34 | vt `0x147892cc8` slot84 `0x147892f68` -> `0x144d75640` | 888 | void_or_unspecified | decompiled_curated | BCS WaitNext: calls 0x144d75590(cmd, &UNK_14734dc98), zeroes wait flag byte cmd+0xf8, uses 0x144b81890 and callbacks 0x144d74ec0 / 0x144d759c0; returns 1 when waiting, 0 otherwise. |
| `BCS_ChobiCommand_WaitPickKeyItems` | 2 | vt `0x147892fe8` slot84 `0x147893288` -> `0x144d77b90` | 2895 | void_or_unspecified | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d77b90 (2895 bytes; 693 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x142e45f70, 0x141502df0, 0x141504aa0, 0x14113f360, 0x141505fd0, 0x1426167d0, 0x142fbcda0, 0x144484390, 0x144cc1bf0, 0x144d77540, 0x144d79630,… |
| `BCS_ChobiCommand_WaitScriptTime` | 12 | vt `0x147893378` slot84 `0x147893618` -> `0x144d7a730` | 131 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d7a730 (131 bytes; 37 reachable instructions); direct callees 0x141504aa0, 0x144486710, 0x144d7a730; command/runtime field offsets read or written: 0x13, 0x170, 0x6; return-expression class returns_true_and_false (1, 0). Full regist… |
| `BCS_ChobiCommand_WaitSelectGlass` | 4 | vt `0x1478936a0` slot84 `0x147893940` -> `0x144d6e4e0` | 1662 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d6e4e0 (1662 bytes; 425 reachable instructions); direct callees 0x14141a2a0, 0x141304350, 0x141502df0, 0x141505fd0, 0x144d6df80, 0x14113f360, 0x141149f80, 0x141504aa0, 0x144b48fc0, 0x144c97f10, 0x144d08730, 0x144d563d0, 0x144d56740,… |
| `BCS_ChobiCommand_WarpPlayer` | 5 | vt `0x1478939f8` slot84 `0x147893c98` -> `0x144d71e90` | 708 | returns_false_or_dynamic | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d71e90 (708 bytes; 170 reachable instructions); direct callees 0x14141a2a0, 0x1411c4430, 0x1424394e0, 0x1426167d0, 0x144d56740, 0x1423dc270, 0x1423f3900, 0x14240a530, 0x1425a14c0, 0x1425e8ad0, 0x142fbcda0, 0x144d56d40, 0x144d71e90;… |
| `BCS_ChobiCommand_WhiteOut` | 8 | vt `0x147893d18` slot84 `0x147893fb8` -> `0x144d8ef70` | 386 | returns_true_and_false | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Execute at 0x144d8ef70 (386 bytes; 100 reachable instructions); direct callees 0x14141a2a0, 0x144d56700, 0x144d5ca30, 0x141166460, 0x141168230, 0x141502df0, 0x144d563d0, 0x144d56750, 0x144d8ee50, 0x144d8ef70; command/runtime field offsets read or w… |

### 5.3 Blueprint command classes (4)

| Class | Exports | Binding | Size (B) | Return class / contract | Confidence | Recovered semantics summary |
| --- | --- | --- | --- | --- | --- | --- |
| `BP_ChobiCommand_AddCoinBattleWin_C` | 4 | thunk 0x144486700; entry off 182; 15 steps | BP | blueprint_ubergraph (slot84 thunk returns 1) | decoded_kismet_bytecode_exact | Parent CBS_Command:Execute; find WB_MainGame_C widgets, take element 0 (no emptiness guard), call widget local virtual Pop Coin UI(); wait 0.5 s via KismetSystemLibrary:Delay latent continuation at bytecode offset 26; on resume compute victory coin reward fro… |
| `BP_ChobiCommand_HideCoinUI_C` | 6 | thunk 0x144486700; entry off 279; 14 steps | BP | blueprint_ubergraph (slot84 thunk returns 1) | decoded_kismet_bytecode_exact | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if the array is non-empty, take element 0 and call widget local virtual Out Coin UI(); if empty skip; call CBS_Command:FinishExecute on both paths and return. |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | 4 | thunk 0x144486700; entry off 301; 13 steps | BP | blueprint_ubergraph (slot84 thunk returns 1) | decoded_kismet_bytecode_exact | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartOut(); call CBS_Command:FinishExecute and return. |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | 3 | thunk 0x144486700; entry off 301; 13 steps | BP | blueprint_ubergraph (slot84 thunk returns 1) | decoded_kismet_bytecode_exact | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartIn(); call CBS_Command:FinishExecute and return. |

## 6. Condition catalog (53 native classes)

Condition dispatch: all 53 vtables have slot84 (`+0x2a0`) = native Evaluate and slot85 (`+0x2a8`) = helper `0x1444870e0`. The wrapper XORs raw result with `bNegate` at `cond+0x28`. 41 classes appear in the 126 shipped scripts; 12 are recovered but unused.

| Class | Exports | Vtable | Slot84 | Evaluate VA | Size (B) | Name slot | Confidence | Summary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `BCS_ChobiCondition_AdvanceConditionMetOnWin` | 2 | 0x147894320 | 0x1478945c0 | 0x144d90820 | 180 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d90820 (180 bytes; ulonglong FUN_144d90820(longlong *param_1)); 184 reachable instructions; direct callees 0x1414ae5b0, 0x144cff6e0, 0x14141a2a0, 0x1414d5a90, 0x142f072e0, 0x144d053b0, 0x144d90820, 0x144e0a7a0, 0x144e0aec0, 0x144e0b640, 0x144e2dc40; c… |
| `BCS_ChobiCondition_AfterRetry` | 1 | 0x147894628 | 0x1478948c8 | 0x144d90910 | 46 | 86 | decompiled_curated | Reads byte +0x199 on accessor chain 0x144d56780()->0x144d56d30(). |
| `BCS_ChobiCondition_BarDrinkUsed` | 15 | 0x147894918 | 0x147894bb8 | 0x144d90970 | 50 | 87 | decompiled_curated | Reads byte +0x212 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_CanResumeSearch` | 1 | 0x147894c10 | 0x147894eb0 | 0x144d909e0 | 53 | 86 | decompiled_curated | Calls 0x144e181a0(0x144d56780()->0x144d56dc0()); propagates bool. |
| `BCS_ChobiCondition_ChallengeBGMLevel` | 3 | 0x147894f08 | 0x1478951a8 | 0x144d90a60 | 212 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d90a60 (212 bytes; ulonglong FUN_144d90a60(longlong *param_1)); 71 reachable instructions; direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d90a60, 0x144e0a460; condition/runtime offsets: 0x170, 0x3c, 0x7; return expressions: CONCAT71(uVar7,… |
| `BCS_ChobiCondition_ChallengeCanAdvance10` | 2 | 0x147895210 | 0x1478954b0 | 0x144d90b70 | 58 | 86 | decompiled_curated | Calls 0x144e08170(0x144d56780()->0x144d56d30(), 10). |
| `BCS_ChobiCondition_ChallengeCanAdvance5` | 2 | 0x147895518 | 0x1478957b8 | 0x144d90be0 | 58 | 87 | decompiled_curated | Calls 0x144e08170(0x144d56780()->0x144d56d30(), 5). |
| `BCS_ChobiCondition_ChallengeMode` | 23 | 0x147895820 | 0x147895ac0 | 0x144d90c50 | 53 | 86 | decompiled_curated | Calls 0x144e0c540(0x144d56780()->0x144d56d30()). |
| `BCS_ChobiCondition_CurrentPhase` | 30 | 0x147895b18 | 0x147895db8 | 0x144d90cd0 | 65 | 87 | decompiled_curated | Compares int field +0xc0 of 0x144d56780()->0x144d56ca0() against cmd+0x3c using CompareOp byte cmd+0x38 (0==,1!=,2<,3<=,4>,5>=). |
| `BCS_ChobiCondition_CurrentRound` | 0 | 0x147895e10 | 0x1478960b0 | 0x144d90d60 | 348 | 86 | decompiled_curated | Decompiled with CompareOp switch; schema mapping absent (unused in 126 decoded scripts). |
| `BCS_ChobiCondition_CurrentTurn` | 1 | 0x147896100 | 0x1478963a0 | 0x144d90f00 | 68 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d90f00 (68 bytes; ulonglong FUN_144d90f00(longlong param_1)); 30 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d90f00; condition/runtime offsets: 0x38, 0x3c; return expressions: 0, CONCAT71(uVar3,lVar1 == lVar4), CONCAT71(uVar3… |
| `BCS_ChobiCondition_DemoBuild` | 13 | 0x1478963f0 | 0x147896690 | 0x144d90f80 | 6 | 86 | decompiled_curated | 6-byte leaf `jmp 0x144480680` (always returns false). |
| `BCS_ChobiCondition_EndingAchieved` | 6 | 0x1478966e0 | 0x147896980 | 0x144d90fd0 | 207 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d90fd0 (207 bytes; undefined8 FUN_144d90fd0(longlong *param_1)); 63 reachable instructions; direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d90fd0, 0x144e0c480; condition/runtime offsets: 0x170, 0x38; return expressions: 0, 1. Full pseudoco… |
| `BCS_ChobiCondition_EndingReachedThisRun` | 8 | 0x1478969d8 | 0x147896c78 | 0x144d910e0 | 207 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d910e0 (207 bytes; undefined8 FUN_144d910e0(longlong *param_1)); 63 reachable instructions; direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d910e0, 0x144e0c4e0; condition/runtime offsets: 0x170, 0x38; return expressions: 0, 1. Full pseudoco… |
| `BCS_ChobiCondition_EverAcquiredKey` | 4 | 0x147896ce0 | 0x147896f80 | 0x144d911f0 | 214 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d911f0 (214 bytes; undefined8 FUN_144d911f0(longlong *param_1)); 68 reachable instructions; direct callees 0x144cff6e0, 0x14141a2a0, 0x142f072e0, 0x144d911f0, 0x144e2e7a0; condition/runtime offsets: 0x170, 0x38; return expressions: 1, 0. Full pseudoco… |
| `BCS_ChobiCondition_FamAlcoholPercent` | 1 | 0x147896fd8 | 0x147897278 | 0x144d91310 | 153 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d91310 (153 bytes; ulonglong FUN_144d91310(longlong param_1)); 55 reachable instructions; direct callees 0x14141a2a0, 0x144d56780, 0x144d56c10, 0x144d91310; condition/runtime offsets: 0x38, 0x3c; return expressions: CONCAT71(uVar3,iVar5 == iVar4), CON… |
| `BCS_ChobiCondition_FamAlcoholState` | 0 | 0x1478972e0 | 0x147897580 | 0x144d913f0 | 116 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d913f0 (116 bytes; ulonglong FUN_144d913f0(longlong param_1)); 42 reachable instructions; direct callees 0x14141a2a0, 0x144d56780, 0x144d56c10, 0x144d913f0; condition/runtime offsets: 0x38, 0x39; return expressions: CONCAT71(uVar5,bVar2 == bVar1), CON… |
| `BCS_ChobiCondition_FamDefeatSealedOnCheer` | 1 | 0x1478975d8 | 0x147897878 | 0x144d914a0 | 6 | 87 | decompiled_curated | 6-byte leaf `jmp 0x144d9cac0`; target function 0x144d9cac0 not decompiled in this pass (tracked as unknown). |
| `BCS_ChobiCondition_FamInRoom` | 7 | 0x1478978e8 | 0x147897b88 | 0x144d914e0 | 53 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d914e0 (53 bytes; undefined1 FUN_144d914e0(void)); 18 reachable instructions; direct callees 0x144d56780, 0x144d56d30, 0x144d914e0, 0x144e0c520; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_FamOverkill` | 6 | 0x147897bd8 | 0x147897e78 | 0x144d91550 | 53 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d91550 (53 bytes; undefined1 FUN_144d91550(void)); 18 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d91550, 0x144df26b0; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_FamRetreatOnWin` | 5 | 0x147897ec8 | 0x147898168 | 0x144d915c0 | 53 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d915c0 (53 bytes; undefined1 FUN_144d915c0(void)); 18 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d915c0, 0x144df7ef0; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_FamRoomDocumentsRead` | 0 | 0x1478981c8 | 0x147898468 | 0x144d91630 | 50 | 87 | decompiled_curated | Reads byte +0x211 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_FamRoomMorningTalk` | 1 | 0x1478984d0 | 0x147898770 | 0x144d916a0 | 53 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d916a0 (53 bytes; undefined1 FUN_144d916a0(void)); 18 reachable instructions; direct callees 0x144d56780, 0x144d56d30, 0x144d916a0, 0x144e0c530; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_FamTableLevel` | 14 | 0x1478987d0 | 0x147898a70 | 0x144d91720 | 212 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d91720 (212 bytes; ulonglong FUN_144d91720(longlong *param_1)); 71 reachable instructions; direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d91720, 0x144e0b900; condition/runtime offsets: 0x170, 0x3c, 0x7; return expressions: CONCAT71(uVar7,… |
| `BCS_ChobiCondition_FamTrickCutIn` | 4 | 0x147898ac8 | 0x147898d68 | 0x144d91840 | 124 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d91840 (124 bytes; ulonglong FUN_144d91840(longlong param_1)); 43 reachable instructions; direct callees 0x1411c4430, 0x144d56780, 0x144d56ca0, 0x144d91840, 0x144dce340, 0x144df0ed0; condition/runtime offsets: 0x38, 0x39; return expressions: CONCAT71(… |
| `BCS_ChobiCondition_FirstCheer` | 0 | 0x147898dc8 | 0x147899068 | 0x144d918f0 | 49 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d918f0 (49 bytes; bool FUN_144d918f0(void)); 15 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d918f0; return expressions: *(char *)(lVar1 + 0x378) == '\0', false. Full pseudocode excerpt is embedded; condition result is XORed w… |
| `BCS_ChobiCondition_GameLevel` | 31 | 0x1478990b8 | 0x147899358 | 0x144d91970 | 252 | 86 | decompiled_curated | Resolves subsystem object via 0x144d56740()->+0x228 registry lookup for class object 0x144cfba40(0); compares int [match+0x19c] with cmd+0x3c using CompareOp byte cmd+0x38. |
| `BCS_ChobiCondition_HasEscapeSpecialSoul` | 5 | 0x1478993a8 | 0x147899648 | 0x144d91a70 | 497 | 87 | decompiled_curated | Decompiled; see evidence excerpt (schema-mapped condition with Op/Value comparison). |
| `BCS_ChobiCondition_HasKey` | 8 | 0x1478996b0 | 0x147899950 | 0x144d91cb0 | 212 | 86 | decompiled_curated | Resolves registry object via 0x144cff6e0(0), looks up class object at +0x100, scans array at +0xc8/+0xd0 for cmd+0x38 (KeyItemID); true if present. |
| `BCS_ChobiCondition_KeyItemSpitOnWin` | 5 | 0x147899998 | 0x147899c38 | 0x144d91dc0 | 936 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d91dc0 (936 bytes; ulonglong FUN_144d91dc0(longlong *param_1)); 261 reachable instructions; direct callees 0x1411c4430, 0x14113f360, 0x141159940, 0x1413126a0, 0x14141a2a0, 0x142f072e0, 0x144cff6e0, 0x144d01be0, 0x141162180, 0x144d91dc0, 0x144e2b260, 0… |
| `BCS_ChobiCondition_KeyItemsReturnOnWin` | 8 | 0x147899c98 | 0x147899f38 | 0x144d921a0 | 180 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d921a0 (180 bytes; undefined8 FUN_144d921a0(longlong *param_1)); 110 reachable instructions; direct callees 0x1411c4430, 0x144cff6e0, 0x14141a2a0, 0x142f072e0, 0x144d921a0, 0x144e2b060; condition/runtime offsets: 0x170; return expressions: 0, 1. Full… |
| `BCS_ChobiCondition_Language` | 0 | 0x147899fa0 | 0x14789a240 | 0x144d922a0 | 364 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d922a0 (364 bytes; ulonglong FUN_144d922a0(longlong *param_1)); 94 reachable instructions; direct callees 0x144d2cbf0, 0x1411a8eb0, 0x1413ee610, 0x14141a2a0, 0x142f072e0, 0x144cec630, 0x144d922a0, 0x144dbdcd0; condition/runtime offsets: 0x170, 0x38, 0… |
| `BCS_ChobiCondition_LevelAdvanced` | 4 | 0x14789a288 | 0x14789a528 | 0x144d92410 | 46 | 87 | decompiled_curated | Reads byte +0x45a on accessor chain 0x144d56780()->0x144d56ca0(). |
| `BCS_ChobiCondition_LoseSearch` | 3 | 0x14789a588 | 0x14789a828 | 0x144d92470 | 56 | 86 | decompiled_curated | True when obj=0x144d56780()->0x144d56dc0() is non-null and bytes +0xc8==0 and +0x70==0. |
| `BCS_ChobiCondition_NewGame` | 0 | 0x14789a878 | 0x14789ab18 | 0x144d924e0 | 46 | 86 | decompiled_curated | Reads byte +0x198 on accessor chain 0x144d56780()->0x144d56d30(). |
| `BCS_ChobiCondition_OneNightEnding` | 1 | 0x14789ab60 | 0x14789ae00 | 0x144d92540 | 107 | 86 | decompiled_curated | Reads ending count int +0x2b4 from 0x144e03a70(); resolves progress 0x144e0b710(0x144d56780()->0x144d56d30()); true when count>0 and count <= progress+1. |
| `BCS_ChobiCondition_PlayerGoesFirst` | 0 | 0x14789ae58 | 0x14789b0f8 | 0x144d925e0 | 46 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d925e0 (46 bytes; undefined1 FUN_144d925e0(void)); 14 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d925e0; return expressions: *(undefined1 *)(lVar1 + 0x394), 0. Full pseudocode excerpt is embedded; condition result is XORed w… |
| `BCS_ChobiCondition_RabbitHasMemo` | 1 | 0x14789b158 | 0x14789b3f8 | 0x144d92640 | 143 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92640 (143 bytes; undefined8 FUN_144d92640(void)); 44 reachable instructions; direct callees 0x141504aa0, 0x144cfc020, 0x144d56780, 0x144d56dc0, 0x144d92640, 0x144e1a340; return expressions: 0, 1. Full pseudocode excerpt is embedded; condition result… |
| `BCS_ChobiCondition_RabbitMemoAcquired` | 0 | 0x14789b458 | 0x14789b6f8 | 0x144d92700 | 60 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92700 (60 bytes; undefined1 FUN_144d92700(void)); 19 reachable instructions; direct callees 0x144d56780, 0x144d56d30, 0x144d92700, 0x144e0bdb0; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_RemainLife` | 6 | 0x14789b760 | 0x14789ba00 | 0x144d92780 | 252 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92780 (252 bytes; ulonglong FUN_144d92780(longlong *param_1)); 69 reachable instructions; direct callees 0x144cfba40, 0x14141a2a0, 0x142f072e0, 0x144d92780; condition/runtime offsets: 0x170, 0x3c, 0x7; return expressions: CONCAT71(uVar9,iVar2 == iVar… |
| `BCS_ChobiCondition_SearchResumed` | 2 | 0x14789ba50 | 0x14789bcf0 | 0x144d92880 | 50 | 86 | decompiled_curated | Reads byte +0x1f0 on accessor chain 0x144d56780()->0x144d56dc0(). |
| `BCS_ChobiCondition_SeenFirstPlayHelp` | 1 | 0x14789bd48 | 0x14789bfe8 | 0x144d928f0 | 46 | 87 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d928f0 (46 bytes; ulonglong FUN_144d928f0(void)); 28 reachable instructions; direct callees 0x144d56780, 0x144d56d30, 0x144d928f0; return expressions: uVar2 & 0xffffffffffffff00, CONCAT71((int7)(uVar2 >> 8),1), 0. Full pseudocode excerpt is embedded;… |
| `BCS_ChobiCondition_SoulEnduresRecall` | 1 | 0x14789c050 | 0x14789c2f0 | 0x144d92950 | 214 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92950 (214 bytes; undefined8 FUN_144d92950(longlong *param_1)); 64 reachable instructions; direct callees 0x144cff6e0, 0x141304720, 0x14141a2a0, 0x142f072e0, 0x144d92950, 0x144e2e7e0; condition/runtime offsets: 0x170; return expressions: 0, 1. Full p… |
| `BCS_ChobiCondition_TipAcquired` | 9 | 0x14789c350 | 0x14789c5f0 | 0x144d92a70 | 108 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92a70 (108 bytes; undefined8 FUN_144d92a70(longlong param_1)); 67 reachable instructions; direct callees 0x144d56780, 0x144d56d30, 0x144d92a70; condition/runtime offsets: 0x38; return expressions: 0, 1. Full pseudocode excerpt is embedded; condition… |
| `BCS_ChobiCondition_TrickOveruse` | 1 | 0x14789c640 | 0x14789c8e0 | 0x144d92ae0 | 82 | 86 | handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed | decompiled Evaluate at 0x144d92ae0 (82 bytes; undefined1 FUN_144d92ae0(void)); 25 reachable instructions; direct callees 0x144d56780, 0x144d56ca0, 0x144d92ae0, 0x144df0120; return expressions: 1, 0. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (con… |
| `BCS_ChobiCondition_TripDeath` | 1 | 0x14789c930 | 0x14789cbd0 | 0x144d92b70 | 293 | 86 | decompiled_curated | Requires byte +0x66b set on 0x144d56780()->0x144d56ca0(); resolves 0x144e03a70() and selects probability float at +0x24c or +0x250 based on 0x144e0c480(obj,+0x254); clamps to [0,1]; returns `(rand()&0x7fff)*3.051851e-05 < p`. |
| `CBS_Condition_ArgBool` | 1 | 0x147565330 | 0x1475655d0 | 0x14448f2a0 | 228 | 86 | decompiled_curated | CBS Condition ArgBool: resolves active instance/context through 0x144487040, looks up argument key (cmd+0x38) via 0x144487660; missing value falls back to `<unknown>` (0x146973018) and returns false; otherwise returns stored bool. |
| `CBS_Condition_ArgInt` | 59 | 0x147565610 | 0x1475658b0 | 0x14448f3d0 | 243 | 86 | decompiled_curated | CBS Condition ArgInt: resolves instance via 0x144487040, reads int argument via 0x1444876a0, compares with ECBS_CompareOp byte at cmd+0x40 against value at cmd+0x44 using compare helper 0x14448d300; returns bool. |
| `CBS_Condition_ArgTag` | 0 | 0x1475658f0 | 0x147565b90 | 0x14448f510 | 263 | 86 | decompiled_curated | CBS Condition ArgTag: resolves instance via 0x144487040, reads gameplay tag via 0x1444876e0, compares FName at cmd+0x40 using 0x144392080; absent tag returns inverted bool (decompiled absent-tag path returns !equal). |
| `CBS_Condition_Bool` | 0 | 0x147565bd0 | 0x147565e70 | 0x14448f650 | 5 | 86 | decompiled_curated | CBS Condition Bool leaf: 5 bytes, `movzx eax,[rcx+0x38]; ret` (returns byte at +0x38). |
| `CBS_Condition_Random` | 0 | 0x147565ea8 | 0x147566148 | 0x14448f6a0 | 67 | 86 | decompiled_curated | CBS Condition Random: `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)`; returns bool. |
| `CBS_Condition_ResultIndex` | 70 | 0x147566188 | 0x147566428 | 0x14448f730 | 88 | 86 | decompiled_curated | CBS Condition ResultIndex: resolves instance via 0x144487040, fetches previous result index via 0x144487810 (field +0x180), compares with ECBS_CompareOp byte at cmd+0x38 and value int at cmd+0x3c using compare helper 0x14448d300. |
| `CBS_Condition_ResultTag` | 0 | 0x147566470 | 0x147566710 | 0x14448f7d0 | 94 | 86 | decompiled_curated | CBS Condition ResultTag: resolves instance via 0x144487040, fetches previous result tag via 0x144487820 (field +0x178), compares FName at cmd+0x38 using 0x144392080. |

Condition property offsets were not systematically parsed into per-class offset tables; each row retains observed schema values and Evaluate excerpts expose read offsets (residual gap P09_U12). Four CBS conditions with zero exports have schema gaps (U9). BCS condition accessor identity remains U7.

## 7. Blueprint command resolution from Kismet bytecode

- Method: CUE4Parse 1.2.2.202612 dump of cooked Blueprint packages -> decoded Kismet bytecode expressions -> p09 CFG/step recovery (work/p09/bp_cfg.py + bp_cfg.txt)
- Confidence: decoded_kismet_bytecode_exact_for_programs; native CBS_Command:FinishExecute helper body residual open
- Base dispatch: slot84 thunk `0x144486700` -> helper `0x1444807a0` -> UFunction FName `0x148ad2218` -> ProcessEvent slot74 `0x1414cf160`. Base thunk calls BlueprintImplementableEvent Execute when [UFunction+0xd8]&0x80==0; BP classes have no native vtable/handler in the exe.

Usage:

| BP class | Script exports |
| --- | --- |
| BP_ChobiCommand_AddCoinBattleWin_C | 4 |
| BP_ChobiCommand_HideCoinUI_C | 6 |
| BP_ChobiCommand_ShowSelectGlassGuide_C | 3 |
| BP_ChobiCommand_HideSelectGlassGuide_C | 4 |

- `BP_ChobiCommand_ShowLetterBox_C`: cooked package decoded; 0 exports in the 126 shipped scripts
- `BP_ChobiCommand_HideLetterBox_C`: cooked package decoded; 0 exports in the 126 shipped scripts

| Class | Entry bytecode offset | CFG steps | Parent call | Finish call | Program summary | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| `BP_ChobiCommand_AddCoinBattleWin_C` | 182 | 15 | Class'CBS_Command:Execute' | Class'CBS_Command:FinishExecute' | Parent CBS_Command:Execute; find WB_MainGame_C widgets, take element 0 (no emptiness guard), call widget local virtual Pop Coin UI(); wait 0.5 s via KismetSystemLibrary:Delay latent continuation at bytecode offset 26; on resume compute victory coin reward from world subsystem BCS_MainGameSubsystem::CalcVictoryCoinReward(), add it through game-instance subsystem BCS_PlayerProgressSubsystem::AddCoin(reward), then call CBS_Command:FinishExecute and return. | decoded_kismet_bytecode_exact |
| `BP_ChobiCommand_HideCoinUI_C` | 279 | 14 | Class'CBS_Command:Execute' | Class'CBS_Command:FinishExecute' | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if the array is non-empty, take element 0 and call widget local virtual Out Coin UI(); if empty skip; call CBS_Command:FinishExecute on both paths and return. | decoded_kismet_bytecode_exact |
| `BP_ChobiCommand_HideLetterBox_C` | 262 | 14 | None | None | Parent CBS_Command:Execute; enumerate WB_SharedDialogue_C widgets; if non-empty, take element 0 and call local virtual HideLetterBox(); join at CBS_Command:FinishExecute and return. | decoded_kismet_bytecode_exact |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | 301 | 13 | Class'CBS_Command:Execute' | Class'CBS_Command:FinishExecute' | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartOut(); call CBS_Command:FinishExecute and return. | decoded_kismet_bytecode_exact |
| `BP_ChobiCommand_ShowLetterBox_C` | 262 | 13 | None | None | Parent CBS_Command:Execute; enumerate WB_SharedDialogue_C widgets; if non-empty, take element 0 and call local virtual ShowLetterBox(); join at CBS_Command:FinishExecute and return. | decoded_kismet_bytecode_exact |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | 301 | 13 | Class'CBS_Command:Execute' | Class'CBS_Command:FinishExecute' | Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartIn(); call CBS_Command:FinishExecute and return. | decoded_kismet_bytecode_exact |

### 7.1 Decoded Kismet program steps (all 6 packages)

#### BP_ChobiCommand_AddCoinBattleWin_C

- Package: `BP_ChobiCommand_AddCoinBattleWin`; entry offset `182`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin
- CFG summary: Parent CBS_Command:Execute; find WB_MainGame_C widgets, take element 0 (no emptiness guard), call widget local virtual Pop Coin UI(); wait 0.5 s via KismetSystemLibrary:Delay latent continuation at bytecode offset 26; on resume compute victory coin reward from world subsystem BCS_MainGameSubsystem::CalcVictoryCoinReward(), add it through game-instance subsystem BCS_PlayerProgressSubsystem::AddCoin(reward), then call CBS_Command:FinishExecute and return.
- Notes: Ubergraph bytecode has 18 expressions; Execute has 3 (LocalFinalFunction ExecuteUbergraph(182), Return Nothing, EndOfScript).; Array_Get(FoundWidgets, 0, Item) has no guard when no WB_MainGame_C widget exists (unlike HideCoinUI / SelectGlassGuide classes which check Array_IsNotEmpty).; Delay uses Linkage=SkipOffsetConst(26) so the latent resume enters the ubergraph at offset 26; the main path pops the flow frame at 400 and returns at 401.; CBS_Command:FinishExecute is the parent completion call at the end of the resumed path; its native body was not separately reversed in p09 (see unknowns).

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 182 |  | call parent Class'CBS_Command:Execute' |
| 192 |  | SetArray FoundWidgets = [] |
| 203 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true) |
| 255 |  | KismetArrayLibrary:Array_Get(FoundWidgets, 0, Item) — unguarded; no Array_IsNotEmpty check |
| 310 |  | local virtual Item.Pop Coin UI() |
| 346 |  | KismetSystemLibrary:Delay(self, 0.5, LatentActionInfo{Linkage=SkipOffsetConst(26), Uid=1224517412, ExecutionFunction=ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin, CallbackTarget=self}) |
| 400 |  | PopExecutionFlow -> 401 |
| 401 |  | Return |
| 26 | latent_resume | SubsystemBlueprintLibrary:GetWorldSubsystem(self, BCS_MainGameSubsystem) |
| 56 | latent_resume | BCS_MainGameSubsystem:CalcVictoryCoinReward() -> reward |
| 106 | latent_resume | SubsystemBlueprintLibrary:GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem) |
| 136 | latent_resume | BCS_PlayerProgressSubsystem:AddCoin(reward) |
| 177 | latent_resume | Jump(15) -> Class CBS_Command:FinishExecute @15 |
| 15 | latent_resume | call parent Class'CBS_Command:FinishExecute' |
| 25 | latent_resume | PopExecutionFlow -> 401 Return |

#### BP_ChobiCommand_HideCoinUI_C

- Package: `BP_ChobiCommand_HideCoinUI`; entry offset `279`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_HideCoinUI
- CFG summary: Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if the array is non-empty, take element 0 and call widget local virtual Out Coin UI(); if empty skip; call CBS_Command:FinishExecute on both paths and return.
- Notes: Ubergraph bytecode has 17 expressions; Execute has 3 (LocalFinalFunction ExecuteUbergraph(279)).; Guarded by KismetArrayLibrary:Array_IsNotEmpty before Array_Get.; Both non-empty (pc 244->10) and empty (pc 139->249) paths converge on CBS_Command:FinishExecute.

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 279 |  | Jump(264) |
| 264 |  | call parent Class'CBS_Command:Execute' |
| 274 |  | Jump(25) |
| 25 |  | SetArray FoundWidgets = [] |
| 36 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true) |
| 88 |  | Array_IsNotEmpty(FoundWidgets) -> bool |
| 139 |  | JumpIfNot(249, IsNotEmpty) |
| 153 |  | Array_Get(FoundWidgets, 0, Item) |
| 208 |  | local virtual Item.Out Coin UI() |
| 244 |  | Jump(10) |
| 10 |  | call parent Class'CBS_Command:FinishExecute' |
| 259 |  | Jump(284) -> Return |
| 249 |  | empty path: call parent Class'CBS_Command:FinishExecute' |
| 284 |  | Return |

#### BP_ChobiCommand_HideLetterBox_C

- Package: `BP_ChobiCommand_HideLetterBox`; entry offset `262`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_HideLetterBox
- CFG summary: Parent CBS_Command:Execute; enumerate WB_SharedDialogue_C widgets; if non-empty, take element 0 and call local virtual HideLetterBox(); join at CBS_Command:FinishExecute and return.
- Notes: Package is cooked but has 0 exports across the 126 shipped EventScript assets (unused but recovered).

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 262 |  | Jump(247) |
| 247 |  | call parent Class'CBS_Command:Execute' |
| 257 |  | Jump(15) |
| 15 |  | PushExecutionFlow(236) |
| 20 |  | SetArray FoundWidgets = [] |
| 31 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_SharedDialogue_C, true) |
| 83 |  | Array_IsNotEmpty(FoundWidgets) -> bool |
| 134 |  | PopExecutionFlowIfNot(IsNotEmpty) -> 236 if empty |
| 144 |  | Array_Get(FoundWidgets, 0, Item) |
| 199 |  | local virtual Item.HideLetterBox() |
| 235 |  | PopExecutionFlow -> 236 |
| 236 |  | call parent Class'CBS_Command:FinishExecute' |
| 246 |  | PopExecutionFlow -> 267 Return |
| 267 |  | Return |

#### BP_ChobiCommand_HideSelectGlassGuide_C

- Package: `BP_ChobiCommand_HideSelectGlassGuide`; entry offset `301`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_HideSelectGlassGuide
- CFG summary: Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartOut(); call CBS_Command:FinishExecute and return.
- Notes: Ubergraph bytecode has 17 expressions; Execute has 3 (LocalFinalFunction ExecuteUbergraph(301)).; Exact local virtual name is StartOut (ASCII string 0x146f2102c in exe; SelectGlassGuide property name is cooked widget metadata).; Empty widget array path jumps directly to FinishExecute at 271.

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 301 |  | Jump(286) |
| 286 |  | call parent Class'CBS_Command:Execute' |
| 296 |  | Jump(25) |
| 25 |  | SetArray FoundWidgets = [] |
| 36 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true) |
| 88 |  | Array_IsNotEmpty(FoundWidgets) -> bool |
| 139 |  | JumpIfNot(271, IsNotEmpty) |
| 153 |  | Array_Get(FoundWidgets, 0, Item) |
| 208 |  | local virtual Item.SelectGlassGuide.StartOut() (instance property SelectGlassGuide:ObjectProperty, then local virtual StartOut) |
| 266 |  | Jump(10) |
| 10 |  | call parent Class'CBS_Command:FinishExecute' |
| 271 |  | empty path: call parent Class'CBS_Command:FinishExecute' |
| 306 |  | Return |

#### BP_ChobiCommand_ShowLetterBox_C

- Package: `BP_ChobiCommand_ShowLetterBox`; entry offset `262`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_ShowLetterBox
- CFG summary: Parent CBS_Command:Execute; enumerate WB_SharedDialogue_C widgets; if non-empty, take element 0 and call local virtual ShowLetterBox(); join at CBS_Command:FinishExecute and return.
- Notes: Package is cooked but has 0 exports across the 126 shipped EventScript assets (unused but recovered).

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 262 |  | Jump(231) |
| 231 |  | call parent Class'CBS_Command:Execute' |
| 241 |  | PushExecutionFlow(251) |
| 15 |  | SetArray FoundWidgets = [] |
| 26 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_SharedDialogue_C, true) |
| 78 |  | Array_IsNotEmpty(FoundWidgets) -> bool |
| 129 |  | PopExecutionFlowIfNot(IsNotEmpty) -> 251 if empty |
| 139 |  | Array_Get(FoundWidgets, 0, Item) |
| 194 |  | local virtual Item.ShowLetterBox() |
| 230 |  | PopExecutionFlow -> 251 |
| 251 |  | call parent Class'CBS_Command:FinishExecute' |
| 261 |  | PopExecutionFlow -> 267 Return |
| 267 |  | Return |

#### BP_ChobiCommand_ShowSelectGlassGuide_C

- Package: `BP_ChobiCommand_ShowSelectGlassGuide`; entry offset `301`; functions: Execute, ExecuteUbergraph_BP_ChobiCommand_ShowSelectGlassGuide
- CFG summary: Parent CBS_Command:Execute; enumerate WB_MainGame_C widgets; if non-empty, take element 0, read its SelectGlassGuide object property and call local virtual StartIn(); call CBS_Command:FinishExecute and return.
- Notes: Ubergraph bytecode has 17 expressions; Execute has 3 (LocalFinalFunction ExecuteUbergraph(301)).; Exact local virtual name is StartIn (ASCII string 0x146c15a51 and UTF-16LE 0x146f1cd50 in exe).; Empty widget array path jumps directly to FinishExecute at 271.

| Bytecode pc | Latent resume | Operation |
| --- | --- | --- |
| 301 |  | Jump(286) |
| 286 |  | call parent Class'CBS_Command:Execute' |
| 296 |  | Jump(25) |
| 25 |  | SetArray FoundWidgets = [] |
| 36 |  | WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true) |
| 88 |  | Array_IsNotEmpty(FoundWidgets) -> bool |
| 139 |  | JumpIfNot(271, IsNotEmpty) |
| 153 |  | Array_Get(FoundWidgets, 0, Item) |
| 208 |  | local virtual Item.SelectGlassGuide.StartIn() (instance property SelectGlassGuide:ObjectProperty, then local virtual StartIn) |
| 266 |  | Jump(10) |
| 10 |  | call parent Class'CBS_Command:FinishExecute' |
| 271 |  | empty path: call parent Class'CBS_Command:FinishExecute' |
| 306 |  | Return |

### 7.2 Raw decoded program text

```text
######################### BP_ChobiCommand_AddCoinBattleWin.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_AddCoinBattleWin_C:ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.3"},"Parameters":[{"Token":"EX_IntConst","Value":182}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin[182]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin
  @  0 [00] PUSH(401)
  @  5 [01] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 15 [02] Class'CBS_Command:FinishExecute'[]
  @ 25 [03] POPFLOW
  @ 26 [04] LETOBJ(EX_LocalVariable(CallFunc_GetWorldSubsystem_ReturnValue:ObjectProperty) = CALLMATH(Class'SubsystemBlueprintLibrary:GetWorldSubsystem'[EX_Self, OBJ(Class'BCS_MainGameSubsystem')]))
  @ 56 [05] LET(EX_LocalVariable(CallFunc_CalcVictoryCoinReward_ReturnValue:IntProperty) = CTX(EX_LocalVariable(CallFunc_GetWorldSubsystem_ReturnValue:ObjectProperty).Class'BCS_MainGameSubsystem:CalcVictoryCoinReward'[]))
  @106 [06] LETOBJ(EX_LocalVariable(CallFunc_GetGameInstanceSubsystem_ReturnValue:ObjectProperty) = CALLMATH(Class'SubsystemBlueprintLibrary:GetGameInstanceSubsystem'[EX_Self, OBJ(Class'BCS_PlayerProgressSubsystem')]))
  @136 [07] CTX(EX_LocalVariable(CallFunc_GetGameInstanceSubsystem_ReturnValue:ObjectProperty).Class'BCS_PlayerProgressSubsystem:AddCoin'[EX_LocalVariable(CallFunc_CalcVictoryCoinReward_ReturnValue:IntProperty)])
  @177 [08] JUMP(15)
  @182 [09] Class'CBS_Command:Execute'[]
  @192 [10] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @203 [11] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_MainGame_C'), EX_True])
  @255 [12] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @310 [13] CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).Pop Coin UI[])
  @346 [14] CALLMATH(Class'KismetSystemLibrary:Delay'[EX_Self, EX_FloatConst(0.5), STRUCT(Class'LatentActionInfo', SKIP(26), EX_IntConst(1224517412), EX_NameConst('ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin'), EX_Self)])
  @400 [15] POPFLOW
  @401 [16] RETURN(EX_Nothing)
  @403 [17] EX_EndOfScript
######################### BP_ChobiCommand_HideCoinUI.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_HideCoinUI_C:ExecuteUbergraph_BP_ChobiCommand_HideCoinUI\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideCoinUI.3"},"Parameters":[{"Token":"EX_IntConst","Value":279}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideCoinUI.ExecuteUbergraph_BP_ChobiCommand_HideCoinUI[279]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_HideCoinUI
  @  0 [00] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 10 [01] Class'CBS_Command:FinishExecute'[]
  @ 20 [02] JUMP(284)
  @ 25 [03] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @ 36 [04] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_MainGame_C'), EX_True])
  @ 88 [05] LETBOOL(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty) = CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_IsNotEmpty'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty)]))
  @139 [06] JUMPIFNOT(249, EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty))
  @153 [07] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @208 [08] CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).Out Coin UI[])
  @244 [09] JUMP(10)
  @249 [10] Class'CBS_Command:FinishExecute'[]
  @259 [11] JUMP(284)
  @264 [12] Class'CBS_Command:Execute'[]
  @274 [13] JUMP(25)
  @279 [14] JUMP(264)
  @284 [15] RETURN(EX_Nothing)
  @286 [16] EX_EndOfScript
######################### BP_ChobiCommand_HideLetterBox.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_HideLetterBox_C:ExecuteUbergraph_BP_ChobiCommand_HideLetterBox\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideLetterBox.3"},"Parameters":[{"Token":"EX_IntConst","Value":262}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideLetterBox.ExecuteUbergraph_BP_ChobiCommand_HideLetterBox[262]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_HideLetterBox
  @  0 [00] PUSH(267)
  @  5 [01] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 15 [02] PUSH(236)
  @ 20 [03] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @ 31 [04] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_SharedDialogue_C'), EX_True])
  @ 83 [05] LETBOOL(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty) = CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_IsNotEmpty'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty)]))
  @134 [06] POPIFNOT(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty))
  @144 [07] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @199 [08] CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).HideLetterBox[])
  @235 [09] POPFLOW
  @236 [10] Class'CBS_Command:FinishExecute'[]
  @246 [11] POPFLOW
  @247 [12] Class'CBS_Command:Execute'[]
  @257 [13] JUMP(15)
  @262 [14] JUMP(247)
  @267 [15] RETURN(EX_Nothing)
  @269 [16] EX_EndOfScript
######################### BP_ChobiCommand_HideSelectGlassGuide.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_HideSelectGlassGuide_C:ExecuteUbergraph_BP_ChobiCommand_HideSelectGlassGuide\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideSelectGlassGuide.3"},"Parameters":[{"Token":"EX_IntConst","Value":301}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_HideSelectGlassGuide.ExecuteUbergraph_BP_ChobiCommand_HideSelectGlassGuide[301]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_HideSelectGlassGuide
  @  0 [00] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 10 [01] Class'CBS_Command:FinishExecute'[]
  @ 20 [02] JUMP(306)
  @ 25 [03] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @ 36 [04] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_MainGame_C'), EX_True])
  @ 88 [05] LETBOOL(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty) = CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_IsNotEmpty'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty)]))
  @139 [06] JUMPIFNOT(271, EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty))
  @153 [07] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @208 [08] CTX(CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).EX_InstanceVariable(SelectGlassGuide:ObjectProperty)).StartOut[])
  @266 [09] JUMP(10)
  @271 [10] Class'CBS_Command:FinishExecute'[]
  @281 [11] JUMP(306)
  @286 [12] Class'CBS_Command:Execute'[]
  @296 [13] JUMP(25)
  @301 [14] JUMP(286)
  @306 [15] RETURN(EX_Nothing)
  @308 [16] EX_EndOfScript
######################### BP_ChobiCommand_ShowLetterBox.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_ShowLetterBox_C:ExecuteUbergraph_BP_ChobiCommand_ShowLetterBox\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_ShowLetterBox.3"},"Parameters":[{"Token":"EX_IntConst","Value":262}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_ShowLetterBox.ExecuteUbergraph_BP_ChobiCommand_ShowLetterBox[262]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_ShowLetterBox
  @  0 [00] PUSH(267)
  @  5 [01] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 15 [02] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @ 26 [03] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_SharedDialogue_C'), EX_True])
  @ 78 [04] LETBOOL(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty) = CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_IsNotEmpty'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty)]))
  @129 [05] POPIFNOT(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty))
  @139 [06] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @194 [07] CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).ShowLetterBox[])
  @230 [08] POPFLOW
  @231 [09] Class'CBS_Command:Execute'[]
  @241 [10] PUSH(251)
  @246 [11] JUMP(15)
  @251 [12] Class'CBS_Command:FinishExecute'[]
  @261 [13] POPFLOW
  @262 [14] JUMP(231)
  @267 [15] RETURN(EX_Nothing)
  @269 [16] EX_EndOfScript
######################### BP_ChobiCommand_ShowSelectGlassGuide.uasset
== Execute: [{'offset': 0, 'json': '{"Token":"EX_LocalFinalFunction","Function":{"ObjectName":"Function\'BP_ChobiCommand_ShowSelectGlassGuide_C:ExecuteUbergraph_BP_ChobiCommand_ShowSelectGlassGuide\'","ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_ShowSelectGlassGuide.3"},"Parameters":[{"Token":"EX_IntConst","Value":301}],"ObjectPath":"/Game/Bacchus/EventScript/Command/BP_ChobiCommand_ShowSelectGlassGuide.ExecuteUbergraph_BP_ChobiCommand_ShowSelectGlassGuide[301]"}'}, {'offset': 15, 'json': '{"Token":"EX_Return","Expression":{"Token":"EX_Nothing"}}'}, {'offset': 17, 'json': '{"Token":"EX_EndOfScript"}'}]
== ExecuteUbergraph_BP_ChobiCommand_ShowSelectGlassGuide
  @  0 [00] COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))
  @ 10 [01] Class'CBS_Command:FinishExecute'[]
  @ 20 [02] JUMP(306)
  @ 25 [03] SETARRAY(EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty) = [])
  @ 36 [04] CTX(OBJ(Class'Default__WidgetBlueprintLibrary').Class'WidgetBlueprintLibrary:GetAllWidgetsOfClass'[EX_Self, EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), OBJ(WidgetBlueprintGeneratedClass'WB_MainGame_C'), EX_True])
  @ 88 [05] LETBOOL(EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty) = CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_IsNotEmpty'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty)]))
  @139 [06] JUMPIFNOT(271, EX_LocalVariable(CallFunc_Array_IsNotEmpty_ReturnValue:BoolProperty))
  @153 [07] CTX(OBJ(Class'Default__KismetArrayLibrary').Class'KismetArrayLibrary:Array_Get'[EX_LocalVariable(CallFunc_GetAllWidgetsOfClass_FoundWidgets:ArrayProperty), EX_IntConst(0), EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty)])
  @208 [08] CTX(CTX(EX_LocalVariable(CallFunc_Array_Get_Item:ObjectProperty).EX_InstanceVariable(SelectGlassGuide:ObjectProperty)).StartIn[])
  @266 [09] JUMP(10)
  @271 [10] Class'CBS_Command:FinishExecute'[]
  @281 [11] JUMP(306)
  @286 [12] Class'CBS_Command:Execute'[]
  @296 [13] JUMP(25)
  @301 [14] JUMP(286)
  @306 [15] RETURN(EX_Nothing)
  @308 [16] EX_EndOfScript
```

## 8. Validation of all 126 decoded EventScript assets

Independent validator over `analysis/gameplay/event_scripts_decoded.json`:

### 8.1 Counts

| Count | Observed | Expected (p54) | Result |
| --- | --- | --- | --- |
| scripts | 126 | 126 | MATCH |
| exports_total | 6547 | 6547 | MATCH |
| root_exports | 126 | 126 | MATCH |
| command_exports | 6054 | 6054 | MATCH |
| condition_exports | 367 | 367 | MATCH |
| properties_total | 6541 | 6541 | MATCH |
| top_level_nodes | 3057 | 3057 | MATCH |
| subobjects | 3364 | 3364 | MATCH |

### 8.2 Class coverage and handler bindings

| Check | Value |
| --- | --- |
| Command classes used / known | 173 / 173 (all known: True) |
| Condition classes used / known | 41 / 53 (all known: True) |
| Unused condition classes | BCS_ChobiCondition_CurrentRound, BCS_ChobiCondition_FamAlcoholState, BCS_ChobiCondition_FamRoomDocumentsRead, BCS_ChobiCondition_FirstCheer, BCS_ChobiCondition_Language, BCS_ChobiCondition_NewGame, BCS_ChobiCondition_PlayerGoesFirst, BCS_ChobiCondition_RabbitMemoAcquired, CBS_Condition_ArgTag, CBS_Condition_Bool, CBS_Condition_Random, CBS_Condition_ResultTag |
| Command exports by family | {'BCS': 2854, 'CBS': 3183, 'BP': 17} |
| Condition exports by family | {'BCS': 237, 'CBS': 130} |
| Native commands with recovered binding | 169 |
| BP commands resolved via bytecode | 4 |
| Conditions with recovered binding | 53 |
| Unknown class exports / missing bindings | 0 / 0 |
| All used classes have recovered handlers | True |

### 8.3 Object reference, outer-chain, execution-order and schema integrity

| Check | Result |
| --- | --- |
| Reference rule | Object references are {package_index, name}; target export_index = package_index - 1 in the same script. |
| Reference instances resolved / total / dangling | 6421 / 6421 / 0 |
| All non-root exports referenced exactly once | True |
| Unreachable non-root exports / outer-chain errors | 0 / 0 |
| Execution-order entries / errors | 3057 / 0 |
| Mapped serialized property instances checked | 6163 |
| Schema missing / type mismatches | 0 / 0 |
| All property names and kinds match schema | True |

### 8.4 RunScript resolution and missing target

| RunScript metric | Value |
| --- | --- |
| Exports | 153 |
| Resolved / unresolved | 152 / 1 |
| Distinct target assets / distinct resolved | 49 / 48 |
| Serialized SubCommands count | 0 |
| Missing target present in decoded scripts | False |
| Sibling CS_EVENT_060_01 present / exports | True / 33 |

The single dangling reference:

- Source script: `/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch`
- RunScript export index: `44`; outer export index: `20`; script-local name: `CBS_Command_RunScript_0`
- Requested target path: `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00` (asset `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`, absent)
- Native behavior: resolver `asset_resolve 0x144484390` returns null; logs `the script asset could not be resolved` at `0x14756c310`; no frame is pushed; Execute returns `0` (synchronous completion, pump continues with next command).
- No alias: the sibling `CS_EVENT_060_01` exists and is referenced only by `/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00` export `43`; substituting it for the missing `CS_EVENT_060_00` is forbidden.

### 8.5 Switch inventory and p54 anomaly cross-check

All 57 Switch exports in the 126 scripts:

| Pattern | Switch exports |
| --- | --- |
| mixed_result_index_and_other_conditions | 4 |
| other_conditions_only | 2 |
| other_conditions_with_default | 37 |
| result_index_only | 8 |
| result_index_with_default | 6 |

p54 `anomalies.switch_case_anomalies`: 10 rows, 10 matched, all_match=True, mismatches=0.

| Script | Switch export | Pattern | Cases |
| --- | --- | --- | --- |
| Event/EVENT_220/CS_EVENT_220_00 | 70 | result_index_with_default | 2 |
| Event/EVENT_230/CS_EVENT_230_00 | 131 | result_index_with_default | 2 |
| Search/CS_Search_FamTalk_Normal | 263 | other_conditions_with_default | 5 |
| Search/CS_Search_FamTalk_Normal | 264 | other_conditions_with_default | 5 |
| Search/CS_Search_FamTalk_Normal | 265 | mixed_result_index_and_other_conditions | 7 |
| Search/CS_Search_FamTalk_Normal | 266 | mixed_result_index_and_other_conditions | 6 |
| Search/CS_Search_FamTalk_Normal | 267 | mixed_result_index_and_other_conditions | 6 |
| Search/CS_Search_FamTalk_Normal | 268 | mixed_result_index_and_other_conditions | 5 |
| Search/CS_Search_FamTalk_Normal | 269 | result_index_only | 3 |
| Search/CS_Search_FamTalk_Normal | 270 | result_index_only | 5 |

### 8.6 Backward jumps

Explicit `bBackward=true` Jump exports: 2.

| Script | Export index | Label | TargetPath |
| --- | --- | --- | --- |
| /Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00 | 126 | 運命の選択 | [{'Section': 'None', 'Index': 75}] |
| /Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00 | 127 | 運命の選択 | [{'Section': 'None', 'Index': 75}] |

All 65 Jump exports have a single TargetPath entry with `Section="None"`; the backward flag is serialized only on the two exports above. Both target `execution_order` index 75 (Label `運命の選択`, export 128).

### 8.7 Special script counts

- Scripts with BP command exports: 10
- Scripts with an unresolved RunScript target: 1
- Scripts with an explicit backward Jump: 1

### 8.8 Per-script validation results

| Asset | Category | Exports | Commands | Conditions | RunScript | Unresolved RunScript | BP exports | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Cancel | Battle | 42 | 38 | 3 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Confirm | Battle | 42 | 38 | 3 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Wait_Select | Battle | 214 | 194 | 19 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Cheers | Battle | 54 | 49 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Draw | Battle | 64 | 62 | 1 | 0 | 0 | 2 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Drink_High | Battle | 33 | 30 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Drink_Low | Battle | 27 | 24 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn | Battle | 37 | 30 | 6 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_Suggest | Battle | 161 | 140 | 20 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_GameOver | Battle | 20 | 19 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected | Battle | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Wait_Select | Battle | 29 | 25 | 3 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Judge_Start | Battle | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Lose | Battle | 42 | 38 | 3 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Pose | Battle | 16 | 15 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Start | Battle | 39 | 27 | 11 | 4 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Trick_PukeyKiss_AfterCheer | Battle | 9 | 8 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Trick_Select_End | Battle | 5 | 4 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Trick_Wait_Select | Battle | 44 | 40 | 3 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Battle/CS_Battle_Win | Battle | 325 | 280 | 44 | 7 | 0 | 2 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Comic/CS_Comic_Enter | Comic | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_EnterToMovie | Comic | 7 | 6 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_Exit | Comic | 10 | 9 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_ExitToSetup | Comic | 8 | 7 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn | Comic | 4 | 3 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut | Comic | 9 | 8 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_ImageOutToMovie | Comic | 8 | 7 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_MovieOut | Comic | 9 | 8 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Comic/CS_Comic_MovieToMovie | Comic | 7 | 6 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00 | Event | 77 | 74 | 2 | 6 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01 | Event | 150 | 147 | 2 | 9 | 0 | 2 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00 | Event | 61 | 59 | 1 | 0 | 0 | 3 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_01 | Event | 9 | 8 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_00 | Event | 64 | 63 | 0 | 8 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_Vomit | Event | 10 | 9 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_030/CS_EVENT_030_00 | Event | 51 | 48 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00 | Event | 62 | 57 | 4 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_01 | Event | 24 | 23 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_050/CS_EVENT_050_00 | Event | 38 | 37 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01 | Event | 33 | 32 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00 | Event | 53 | 48 | 4 | 2 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_01 | Event | 16 | 15 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_080/CS_EVENT_080_00 | Event | 21 | 20 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_090/CS_EVENT_090_00 | Event | 101 | 97 | 3 | 8 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_090/CS_EVENT_090_01 | Event | 33 | 32 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_100/CS_EVENT_100_00 | Event | 42 | 41 | 0 | 2 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_00 | Event | 90 | 88 | 1 | 0 | 0 | 1 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_01 | Event | 44 | 39 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_03 | Event | 15 | 14 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00 | Event | 243 | 205 | 37 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_200/CS_EVENT_200_00 | Event | 85 | 83 | 1 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_00 | Event | 80 | 76 | 3 | 2 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_01 | Event | 20 | 19 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00 | Event | 142 | 137 | 4 | 2 | 0 | 2 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Event/EVENT_CHALLENGE_000/CS_EVENT_CHALLENGE_000_00 | Event | 7 | 6 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00 | Event | 76 | 75 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END02/CS_EVENT_END02_00 | Event | 154 | 152 | 1 | 20 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END03/CS_EVENT_END03_00 | Event | 79 | 78 | 0 | 9 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00 | Event | 43 | 42 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END06/CS_EVENT_END06_00 | Event | 59 | 58 | 0 | 3 | 0 | 1 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Event/EVENT_END07/CS_EVENT_END07_00 | Event | 38 | 37 | 0 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END07/CS_EVENT_END07_01 | Event | 88 | 87 | 0 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END08/CS_EVENT_END08_00 | Event | 78 | 77 | 0 | 4 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END09/CS_EVENT_END09_00 | Event | 89 | 88 | 0 | 7 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_END10/CS_EVENT_END10_00 | Event | 107 | 106 | 0 | 11 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Event/EVENT_GoddessFragment/CS_EVENT_GoddessFragment_00 | Event | 55 | 50 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Final_C_00 | FamAnim | 8 | 7 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Strong_A_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Strong_B_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Strong_C_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Weak_A_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Weak_B_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Drink_Weak_C_00 | FamAnim | 5 | 4 | 0 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/FamAnim/CS_FamAnim_Win_00 | FamAnim | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Menu/CS_Menu_Exit | Menu | 17 | 16 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_AcquireSoul | Search | 25 | 24 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_BarDrink | Search | 97 | 96 | 0 | 1 | 0 | 2 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Search/CS_Search_BarDrinkTalk | Search | 1249 | 1223 | 25 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_BarDrink_CheersVoice | Search | 31 | 26 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_BarDrink_DrinkVoice | Search | 46 | 39 | 6 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_Continue | Search | 20 | 17 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_DoorToBar | Search | 77 | 70 | 6 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_DoorToToilet | Search | 5 | 4 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal | Search | 321 | 266 | 54 | 5 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_GetKey_Gold | Search | 93 | 91 | 1 | 1 | 0 | 1 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Search/CS_Search_GetKey_Silver | Search | 83 | 82 | 0 | 1 | 0 | 1 | valid_with_resolved_bp_command |
| /Game/Bacchus/EventScript/Search/CS_Search_InteractSoul | Search | 9 | 8 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_KeyItem_GoddessFragment | Search | 7 | 6 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_KeyItem_Gold | Search | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_KeyItem_Silver | Search | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_Rabbit | Search | 26 | 23 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_StartFromLose | Search | 29 | 26 | 2 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_StartFromWin | Search | 3 | 2 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Search_Tips | Search | 5 | 4 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch | Search | 51 | 40 | 10 | 5 | 1 | 0 | valid_with_dangling_run_script_target |
| /Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDocuments | Search | 10 | 8 | 1 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDoor | Search | 38 | 33 | 4 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomExit | Search | 23 | 20 | 2 | 1 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomMemo | Search | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/Painting/CS_Search_Painting_Bar | Search | 48 | 44 | 3 | 4 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/Painting/CS_Search_Painting_FamRoom | Search | 52 | 48 | 3 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Search/Painting/CS_Search_Painting_Toilet | Search | 55 | 49 | 5 | 3 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Title/CS_Title_Continue | Title | 12 | 11 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Title/CS_Title_Exit | Title | 14 | 13 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Title/CS_Title_NewGame | Title | 3 | 2 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Title/CS_Title_Settings | Title | 13 | 12 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Breakthrough | Trick | 9 | 8 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Breakthrough_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Check | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Check_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_DemonBlessing | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_DemonBlessing_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Doping | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_Doping_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_HeavenHell | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_HeavenHell_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_MadnessBell | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_MadnessBell_Reaction | Trick | 28 | 23 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_PukeyKiss | Trick | 51 | 46 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_PukeyKiss_Reaction | Trick | 7 | 6 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_ResetShot | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_ResetShot_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_TwoHand | Trick | 6 | 5 | 0 | 0 | 0 | 0 | valid |
| /Game/Bacchus/EventScript/Trick/CS_Trick_TwoHand_Reaction | Trick | 20 | 15 | 4 | 0 | 0 | 0 | valid |

## 9. Anomalies, missing targets and BP usage

### 9.1 p54 anomaly summary

- `switch_case_anomalies`: 10 recorded switch anomaly rows (independently matched above).
- `backward_jumps`: [{'script': 'Event/EVENT_230/CS_EVENT_230_00', 'export_index': 126, 'label': 'Θüïσæ╜πü«Θü╕µè₧', 'target_path': [{'Section': 'None', 'Index': 75}], 'bBackward': True}, {'script': 'Event/EVENT_230/CS_EVENT_230_00', 'export_index': 127, 'label': 'Θüïσæ╜πü«Θü╕µè₧', 'target_path': [{'Section': 'None', 'Index': 75}], 'bBackward': True}]
- `missing_run_script_target`: {'run_script_export_count': 153, 'resolved_count': 152, 'unresolved_count': 1, 'distinct_target_assets': 49, 'distinct_resolved_target_assets': 48, 'sub_commands_serialized_total': 0, 'unresolved': [{'script': 'Search/CS_Serach_ConfirmFinishSearch', 'export_index': 44, 'name': 'CBS_Command_RunScript_0', 'outer_export_index': 20, 'top_level_order': None, 'target_path': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00', 'target_asset_path': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00', 'target_export_name': 'CS_EVENT_060_00', 'resolved': False, 'sub_commands_serialized': 0}], 'native_missing_target_behavior': {'confidence': 'confirmed_against_decompile…
- `unknown_bp_command_exports`: 17
- `unused_bp_packages`: 2
- `duplicate_export_names_note`: Export names may repeat within a script (subobject instances); references always use {package_index,name}.

### 9.2 BP command export usage

| BP class | Shipped script exports |
| --- | --- |
| BP_ChobiCommand_AddCoinBattleWin_C | 4 |
| BP_ChobiCommand_HideCoinUI_C | 6 |
| BP_ChobiCommand_HideSelectGlassGuide_C | 4 |
| BP_ChobiCommand_ShowSelectGlassGuide_C | 3 |

Unused cooked BP packages: BP_ChobiCommand_ShowLetterBox_C, BP_ChobiCommand_HideLetterBox_C.

### 9.3 Execution-order and reference provenance details

Execution-order integrity summary: {'scripts': 126, 'exports_total': 6547, 'root_exports': 126, 'non_root_exports': 6421, 'properties_total': 6541, 'top_level_nodes': 3057, 'subobjects': 3364, 'decoded_order_matches_inventory': True, 'top_level_order_matches_execution_position': True, 'execution_order_names_match_exports': True, 'total_order_entries_checked': 3057, 'empty_execution_orders': 0, 'root_property_refs_equal_execution_order': True, 'rule': "CBS_ScriptAsset root export Commands array and each export's top_level_order encode the authored top-level order; execution_order is the 0-based sequence used by the script VM."}

References summary: total=6421, resolved=6421, unresolved=0, exactly-once=True, unreferenced=0, multiply-referenced=0.

## 10. Unknowns, blockers and next probes

| ID | Status in p09 | Summary | Evidence | Next probe |
| --- | --- | --- | --- | --- |
| `U1_bp_unknown_commands` | resolved_in_p09_via_decoded_kismet_bytecode | 4 cooked Blueprint command classes (BP_ChobiCommand_AddCoinBattleWin_C, HideCoinUI_C, HideSelectGlassGuide_C, ShowSelectGlassGuide_C) have 17 decoded exports with zero properties, no native vtable/handler in the exe, and zero ASCII/UTF-16LE name hits in the exe. They are Blueprint (BPGC) classes; per p09 (agent-4) #p38 message 2026-12-30T02:20Z, p09 resolved 6 BP packages via CUE4Parse Kismet bytecode: these 4 script-used classes plus Show/HideLetterBox (unused in the 126 scripts). | handler_index.json bp_unknown; decoded exports listed in bp_unknown[].decoded_context; classes.json lists them as generated Blueprint classes under /Game/Bacchus/EventScript/Command/. p09 chat 2026-12-30T02:20Z reports CUE4Parse Kismet bytecode resolution of the 6 BP packages. | Merge p09 Blueprint Kismet-bytecode decode of the 4 script-used BPGC ubergraphs with the 17 decoded export sites (CS_Battle_Draw#26, CS_Battle_Win#125, CS_EVENT_010_00#34, CS_EVENT_110_00#28, etc.) and trace their ProcessEvent UFunction names at runtime; this task maps only native exe handlers. |
| `U2_uncalled_native_schema_gap` | open_nonblocking_for_shipped_scripts | 33 command classes and 12 condition classes exist natively (handler mapped) but have no schema mapping. All 45 have 0 decoded exports across the 126 shipped scripts, so no property layout can be grounded from cooked assets and none can be exercised by the shipped scripts. | cross_reference.schema.commands_missing_from_schema and conditions_missing_from_schema; missing_classes_decoded_exports_total=0. | Recover property layouts from UClass/UProperty reflection via exe UObject registration (e.g. dump property metadata at runtime or from .usmap if class names appear there under different names); mark as dead/unused until a script references them. |
| `U3_runscript_missing_target` | resolved_as_original_missing_target_defect | CBS_Command_RunScript export CS_Serach_ConfirmFinishSearch#44 references /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00, which is absent from the 126 decoded script assets (only CS_EVENT_060_01 and CS_Serach_ConfirmFinishSearch exist for 060). | cross_reference.decoded_scripts.runscript.unresolved_target_references; matches p54 finding. | Check whether CS_EVENT_060_00 is soft-referenced/missing from the cooked EventScript inventory or stored under another package path; verify RunScript 0x14448eb60 logs `the script asset could not be resolved` if loaded at runtime. |
| `U4_famdefeatsealed_target` | partial_capstone_disassembly_target_body_not_decompiled | BCS_ChobiCondition_FamDefeatSealedOnCheer evaluate 0x144d914a0 is a 6-byte `jmp 0x144d9cac0`; the jmp target 0x144d9cac0 was disassembled with capstone (25 instructions, 83 bytes, pdata 0x144d9cac0-0x144d9cb13) but not decompiled to Ghidra C in this pass. Observed logic: return false unless arg rcx non-null, [rcx]->vtable slot 0x170 call 0x144d49b10 returns non-null, [rax+0xb8] non-null, [rax+0x340] non-null, and byte [that+0x121] != 0; then return true. Semantic names of the intermediate objects/offsets remain unconfirmed. | handler_index.json ec_144d914a0; 6-byte leaf at 0x144d914a0 (`jmp 0x144d9cac0`) and capstone disassembly of 0x144d9cac0 (0x144d9cac4..0x144d9cb12). | Create/decompile a Ghidra function at 0x144d9cac0 with DecompileTargets.java to name intermediate classes via xrefs and confirm property offsets; promote capstone summary to verified semantics once decompiled C is available. |
| `U5_p09_vtable_reconciliation` | resolved_255_of_255_match | Earlier p09 event_vtables_fixed.json differed from the exe vtable slot84 on 5 BCS command classes (BoardFaceToCamera, Dialogue, DialogueNoVoice, ShowOverkillBonus, ShowTutorial). p38 resolves slot84 directly from each vtable and agrees with p54 on the 210 instantiated classes. Per p09 #p38 message 2026-12-30T02:20Z, p09 completed a ctor-derived exact map (302 classes, C:\dgps4-a4\work\p09\event_vtables_exact.json) and corrected all 5 to the same VAs p38 reports. p38 then machine-diffed a local copy of that map against this JSON: all 255 native classes match on vtable, execute/evaluate VA, and slot84 (255/255 each, 0 mismatches). The peer map additionally records base BCS_ChobiCommand (execute 0x144486700); U5 is resolved with no open exe-side disagreement. | cross_reference.p09_vtable_discrepancies; cross_reference.p09_exact_cross_check (peer file sha256 recorded; 255/255 vtable/execute/slot84 matches); class_vtables.json slot_vtable[0] values; p54 chat confirmation 2026-12-30T02:07Z (210/210); p09 chat 2026-12-30T02:20Z. | No exe-side action remains. p09/p54 may re-run the machine diff against the pushed analysis/rev/eventscript_vm_functions.json (commands[].slot84_va / execute_va, conditions[].evaluate_va) for final cross-citation. |
| `U6_schema_defaults_and_cbs_props` | resolved_for_observed_cbs_ctors_cdo_dump_not_performed | CBS ctor defaults are independently confirmed by p38 capstone disassembly of the six constructors (and agree with p09 #p38 message 2026-12-30T02:20Z): Weight=1.0f (ctor 0x14448f210, mov dword [rbx+0x80],0x3f800000); Wait.Seconds=0.0f (ctor 0x14448f1b0, mov dword [rbx+0x80],0); ArgInt Key=0/Op=Equal(0)/Value=0 (ctor 0x14448f390, stores at +0x38/+0x40/+0x44 after xor eax,eax); ResultIndex Op=Equal(0)/Value=1 (ctor 0x14448f6f0, byte +0x38=0, dword +0x3c=1); Jump.bBackward=false (+0x80/+0x88/+0x90 zeroed, byte +0x98=0, ctor 0x14448e430); Random condition prob=0.5f (ctor 0x14448f660, mov dword [rbx+0x38],0x3f000000). Cooked CDO serialized values were not separately dumped in p38. Still missing from the schema: CBS Condition ArgTag/Bool/Random/ResultTag property definitions (handlers read +0x38/+0x40 etc. as documented in U9). | schema classes CBS_Command_Weight (Weight/Commands), CBS_Condition_ArgInt (Key/Op/Value/bNegate), CBS_Condition_ResultIndex (Op/Value/bNegate); no CBS_Condition_ArgTag/Bool/Random/ResultTag entries; cross_reference.cbs_ctor_defaults_verified (p38 disassembly instruction VAs/values); p09 chat ctor defaults 2026-12-30T02:20Z. | Optional: confirm serialized CDO values from the exe UObject default objects or a cooked property dump. For missing CBS condition properties use a runtime reflection dump and extend the schema using the p38 offset evidence (U9). |
| `U7_bcs_condition_accessor_identity` | open_nonblocking_offsets_observed_names_unresolved | BCS condition handlers call common accessors 0x144d56780 (ctx/host) then 0x144d56d30 / 0x144d56dc0 / 0x144d56ca0 and read absolute offsets (e.g. +0x199, +0x198, +0x212, +0x211, +0x1f0, +0x45a, +0x66b). The exact class/struct names of these accessors were not identified in this pass; offsets are recorded as observed from decompilation. | condition decompile excerpts in conditions[].evidence; notes in conditions[].semantics. | Resolve accessor targets via xrefs to UClass registration/type names or map offsets to save_schema.json / search_mode.json / state_machine.json fields. |
| `U8_long_bcs_handler_semantics` | addressed_with_derived_structured_summaries_and_excerpts_downstream_callees_open | All 189 BCS command handlers are mapped to exact execute VAs with sizes, ctors, registration functions, schema properties, decoded export counts and decompile excerpts. Hand-written semantic notes cover all 13 CBS commands, the 7 CBS conditions, and a curated set of BCS handlers (audio PlayBGM/PlaySE/SetBGMVolume/StopBGM/StopSE, fades FadeIn/FadeOut, dialogue/choice handlers, PlayFamAnim family, PlaySearchFamAnim, WaitNext, WaitChoice family, HideFam/ShowFam) plus 20 BCS conditions. Remaining long UI/camera/movie/board handlers and 26 BCS conditions have handler mapping + pseudocode excerpts but no hand-written semantic summary. | commands[] and conditions[] entries; semantics is null for non-annotated handlers. | Squad owners for UI/camera/movie/board can promote commands[].evidence.pseudocode_excerpt into per-handler semantics; request targeted decompile requests for specific property offsets. Full decompiled C for every handler is preserved in work/p38/decomp_handlers/ (not committed). |
| `U9_condition_schema_cbs_gaps` | open_nonblocking_four_zero_export_cbs_conditions | CBS_Condition ArgTag, Bool, Random and ResultTag are evaluated natively (handler VAs mapped) but absent from event_command_schema.json; decoded exports across 126 scripts: {'CBS_Condition_ArgTag': 0, 'CBS_Condition_Bool': 0, 'CBS_Condition_Random': 0, 'CBS_Condition_ResultTag': 0}. Property offsets are observed in decompilation: ArgTag +0x38/+0x40, Bool +0x38, Random +0x38, ResultTag +0x38. | conditions[] with in_schema=false; schema class list. | Merge p38 offset evidence into schema rebuild: ArgTag uses +0x38/+0x40, Bool +0x38, Random +0x38, ResultTag +0x38. |
| `P09_U10_bp_finish_execute_native_body` | open_residual_within_resolved_bp_classes | BP programs call parent CBS_Command:FinishExecute, but its native body was not separately decompiled in p09; the call target is confirmed in Kismet bytecode, runtime completion timing of the shared helper remains a next probe. | bp_program_text and commands[*].bp_resolved.steps call Class'CBS_Command:FinishExecute'; no separate native decompilation of that shared helper exists in the p09/p38 artifacts. | Resolve the CBS_Command:FinishExecute UFunction by FName/name-pool xref and decompile its native thunk; determine whether it invokes async callback 0x144486980 or only marks completion. |
| `P09_U11_command_property_layout_gaps` | open_nonblocking_layout_gap | 7 native command classes have 5 schema property names without independently parsed offsets (BCS_ChobiCommand_Dialogue/DialogueNoVoice/VoiceSyncDialogue/AcceptDialogue/ChoiceDialogue: Speaker, Text; HideSubLevel/ShowSubLevel: Level, Wait, MaxWaitSeconds). 162/169 native command classes have full layout coverage for schema properties outside the 3 BCS base runtime properties. | analysis/gameplay/eventscript_vm_inputs.json commands[*].schema.layout_missing_schema_properties; base CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase were not in the 173 class decompile digest. | Decompile the base constructors/classes CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase from the shipping exe and append their field offsets for Speaker/Text/Level/Wait/MaxWaitSeconds. |
| `P09_U12_condition_property_offsets` | open_nonblocking_table_gap | Condition schema properties are validated by name/type and observed values, and Evaluate decompilation excerpts expose read offsets, but condition property offsets were not systematically parsed into a per-class offset table (unlike command classes). | conditions[*].schema has no property_layout; conditions[*].handler_summary.offsets and excerpts retain observed offsets (e.g. CBS_Condition_ArgInt Key/Op/Value at +0x38/+0x40/+0x44). | Parse condition constructor field writes for all 53 condition classes and map them to the schema properties using the same approach as command ctors. |

## 11. Test vectors and verification

| Vector group | Count |
| --- | --- |
| vm_core_vectors | 39 |
| command_vectors | 173 |
| condition_vectors | 53 |
| opcode_vectors_total | 226 |
| serialization_vectors | 42 |
| behavioral_vectors | 48 |
| script_vectors | 126 |
| total_vectors | 481 |

Verification commands:

```powershell
python tools/gameplay/build_eventscript_vm_recovered.py --check
python tools/gameplay/verify_eventscript_vm_recovered.py
python tests/gameplay/test_eventscript_vm_recovered.py -v
```

The reference host model (`tools/gameplay/eventscript_vm_reference.py`) executes the recovered VM core and CBS control-flow/condition semantics against the behavioral vectors and walks all 126 decoded scripts as a structural dry run. Native BCS game-effect handlers are verified by dispatch binding and AL return-class vectors; when walking scripts they follow a documented deterministic yield/resume policy rather than claiming game-state side effects that are not modeled.

## 12. Deliverable map

| Deliverable | Contents |
| --- | --- |
| `analysis/gameplay/eventscript_vm_inputs.json` | Committed derived input snapshot (exe-address bindings, decompiled summaries/excerpts, property layouts, observed values, vtable map, BP decoded packages, p54 catalog cross-references). No original binaries. |
| `analysis/gameplay/eventscript_vm_recovered.json` | Machine-readable dossier, schema `dgps4.eventscript_vm_recovered/1`; all 173 command and 53 condition rows with excerpts, hashes, semantics, confidence and validation results. |
| `docs/gameplay/eventscript_vm_recovered.md` | This document. |
| `tests/vectors/eventscript_vm_vectors.json` | Schema `dgps4.eventscript_vm_vectors/1`: 39 VM core, 173 command, 53 condition, ctor/serialization, behavioral and 126 per-script vectors. |
| `tools/gameplay/build_eventscript_vm_recovered.py` + helper modules | Deterministic offline builder with `--check` byte-stability. |
| `tools/gameplay/eventscript_vm_reference.py` | Host reference VM/structural evaluator for behavioral vectors and 126-script dry run. |
| `tools/gameplay/verify_eventscript_vm_recovered.py` | Independent artifact/schema/truthfulness verifier. |
| `tests/gameplay/test_eventscript_vm_recovered.py` | Unittest suite exercising opcode vectors, behavioral vectors, serialization, BP programs, 126-script validation and dry-run. |
