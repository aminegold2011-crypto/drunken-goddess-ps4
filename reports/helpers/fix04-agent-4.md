# fix04 — Independent RunScript (0x14448eb60) and CallFunction (0x14448da90) review (agent-4 helper)

## Summary

Independent helper review of owner agent-24's pushed `agent-24/fix04`
(`6621c112` + report/pin commit `4d9d91c5`), scoped to the two handlers assigned
to agent-4 in `#fix04`: `CBS_Command_RunScript` Execute `0x14448eb60` (1140 B)
and `CBS_Command_CallFunction` Execute `0x14448da90` (1245 B). All original-exe
facts below were re-derived from the shipping exe
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) with
capstone/pefile, not taken from the owner's verifier or metadata.

Result: the P02C-08 RunScript diagnostics/default-8/clamp and P02C-09
CallFunction wiring on `4d9d91c5` are **confirmed structurally and match the
disassembly**. However, this review found **one new confirmed behavioral
mismatch (J04)** that the owner's verifier and tests do not cover: Jump
relocation destroys the RunScript call chain (`relocate_jump_target` clears
`frames_`), which breaks RunScript return-to-caller, the recursion/origin check
(`0x14756c430`), and the nested depth limit (`0x14756c4a0`) whenever a Jump
executes inside a RunScript-nested script. Three C++ counterexamples reproduce
it on the pushed candidate. The Python reference has the same defect.

Verdict for `4d9d91c5`: owner verifier `PASS` is accurate only for the
structural P02C-08/P02C-09 rows; **P02C-06/P02C-08 cannot be considered fixed
until J04 is corrected**. CallFunction wiring is a structural PASS with an
explicitly documented synthetic host environment (zero-parameter UFunction
assumption), not a behavioral replay of real UFunction calls.

## Findings

### 1. Original RunScript 0x14448eb60 (verified)

- Resolve path: `0x144484390(rcx=cmd+0x80 weak Script asset, rdx=cmd)` then cast
  to `CBS_ScriptAsset` (`0x14447c650`). Failure logs
  `the script asset could not be resolved` at `0x14756c310` (`0x14448ef9b`).
- Compiled-cache check `0x144487d30` is called at `0x14448ebf1` **before** the
  chain walk: `state=[rcx+0x40]`; `state<=0` → `The script has never been
  compiled` (`0x14756c180`); `state==4` → AL=1 (`0x144487d88`);
  `state>0 && state!=4` → `The compiled command cache is stale`
  (`0x14756c1d0`). RunScript formats `the target script is not compiled: %s`
  (`0x14756c360`) and returns 0.
- Call-chain walk (`0x14448ec4b..0x14448ecc3`): `rdi=[r13+0x20]`, `esi=0`.
  `0x14447c740` is `CBS_ScriptInstance` (walk stops when `rdi` is one);
  `0x14447c820` is `CBS_Command_RunScript`. Only nodes that `IsA` RunScript
  increment `esi` (`inc esi` at `0x14448ecad`) and compare their `+0xa0`
  script container against the target (`0x1414d3910` build, `0x1414c51d0`
  compare); equality matches `the target script is already running further up
  the call chain` (`0x14756c3b0`).
- Origin check (`0x14448ecc5..0x14448ed5f`): resolve weak `cmd+0x30`, then weak
  `+0xd0`; compare that script container to the target; equality matches
  `the target script is the one that started this run` (`0x14756c430`). This is
  a separate check from the ancestor walk and runs even when the target was not
  found in the ancestor RunScript chain.
- Depth check (`0x14448ed61..0x14448edb6`): `0x14447a580` is the `CBS_Settings`
  class getter; `[uclass+0x118]` CDO (created via virtual `+0x3f0` /
  `0x1413ee610` when null) → `r8d=[cdo+0xa8]`; `test r8d,r8d`;
  `cmovs r8d,r12d` (negative → 0); `cmp esi,r8d; jl` success. Reject formats
  `the nested script depth limit of %d was reached` (`0x14756c4a0`) with the
  clamped `r8d`. `esi` therefore counts **active ancestor
  `CBS_Command_RunScript` objects**, not every frame, and with normal call
  chains equals the RunScript nesting depth (0 at top level, 1 inside a
  RunScript child, etc.). `MaxNestedScriptDepth=8` from cooked
  `DefaultGame.ini` (`analysis/metadata/engine.json`) is consistent with the
  CDO field; the exact property-name↔offset mapping is not independently
  proven beyond this single int field use.
- Success path (`0x14448edbb..0x14448ef5a`): copies the 32-byte script identity
  into `cmd+0xa0..0xbf`, stores weak script ptr at `cmd+0xc0`, version
  `[rbx+0x38]` at `cmd+0xc8`, `[rbx+0x78]` at `cmd+0xd0`; duplicates each
  target subcommand via `0x1414efa90(rcx=class, rdx=element, r8=r13
  RunScript cmd, r9=0)` (so every child command's `+0x20` Outer chain links to
  the RunScript command); resolves FName `SubCommands` (`0x147560120`) and
  calls frame push `0x144486e60`; returns AL=1.

Owner candidate match (pushed `4d9d91c5`, `recovered_vm.cpp` sha256
`a01a4677…cbba5`): compiled-check order, both compiled reasons and VAs,
`%d` message, `if (depth_limit < 0) depth_limit = 0`, reject on
`nested_depth >= depth_limit`, success copy + `run_script` frame push, default
8 in `VmConfig`/`kRunScriptNestedDepthLimit`/Python reference — all verified.

### 2. Confirmed new mismatch J04 — Jump in a nested script destroys the RunScript call chain

- Original: RunScript duplicates target subcommands as children of the
  RunScript command (`0x1414efa90` with `r8=r13` at `0x14448eebf`) and pushes a
  frame (`0x144486e60`). A Jump inside a nested script only relocates the
  current script's execution position; the ancestor RunScript command objects
  (and their `+0x20`/`+0xa0` chain read by the recursion check and counted by
  `esi`) and the run-origin script (`ctx+0xd0`) remain alive.
- Port: `RecoveredVm::relocate_jump_target` (`src/story/src/recovered_vm.cpp`
  lines 555–556) executes
  `frames_.clear(); frames_.emplace_back(cmd.asset_path, root_commands, position, "jump_target");`.
  `exec_run_script` builds its `chain` from `frames_` (lines 1031–1035), tests
  `is_origin = target == chain[0]` (line 1088), and counts `nested_depth` as
  every frame after root whose asset differs from `chain[0]` (lines 1109–1116).
  Therefore any Jump inside a RunScript child wipes the caller frame(s) and
  corrupts all three RunScript checks. `tools/gameplay/eventscript_vm_reference.py`
  mirrors it (`self.frames = [Frame(cmd.asset_path, root_cmds, pos, 'jump_target')]`,
  line 336). The owner's own Jump test comment states "frames are replaced with
  a jump_target frame", encoding the defect as expected behavior.
- Counterexample output on the pushed candidate (compiled against
  `libdg_story.a` from `4d9d91c5`; source shipped as
  `tools/gameplay/fix04_agent4_counterexample.cpp`):
  - S1 `A=[RunScript B, Comment]`, `B=[Comment, Jump→Comment]`:
    `dispatched(4)=CBS_Command_RunScript,CBS_Command_Comment,CBS_Command_Jump,CBS_Command_Comment`,
    `status=stopped`. Expected faithful behavior: 6 commands — after B's jump
    target Comment, the VM returns to A's Comment. A's caller frame is lost.
  - S2 `B=[Jump→RunScript A, Comment, RunScript A]`: port dispatches
    `RunScript, Jump, RunScript, RunScript, Comment` (5 ticks) and emits one
    diagnostic `va=0x14756c430 reason=the target script is the one that started
    this run target=/Game/Test/CS_CE2_B`. Expected: the first `RunScript A`
    from B is rejected with `0x14756c430` targeting A (the true origin), so A
    is never re-entered; port wrongly allows it and later mislabels B as the
    origin.
  - S3 limit=1, `A→B`, `B=[Jump→RunScript C, …]`: port allows C
    (`dispatched=RunScript,Jump,RunScript,Comment`, no diagnostic). Original
    still counts the active `RunScript` A→B (`esi=1`), so `1 < 1` is false and
    the handler must reject with `0x14756c4a0` `the nested script depth limit
    of 1 was reached`.
- Concrete fix proposal:
  1. In `relocate_jump_target`, keep the frame that anchors the current script
     (the topmost frame with `kind` `root`/`run_script`/`jump_target`) and all
     lower frames; only drop intra-script control frames above it and reset
     that frame's commands/cursor to the relocated position (or store call
     frames separately from control-flow frames).
  2. In `exec_run_script`, derive the ancestor chain from the root frame plus
     frames with `kind == "run_script"` only, and keep the run origin as an
     explicit script path set by `start()` instead of `chain[0]`.
  3. Perform the origin check independently of `already_running` (original
     order: ancestor RunScript walk, then origin check, then depth).
  4. Mirror the fix in `eventscript_vm_reference.py`, add regression vectors
     for S1/S2/S3, and regenerate vector/dossier pins.

### 3. Original CallFunction 0x14448da90 and candidate wiring (verified, with NOTE)

- Original order: `FunctionName` FName `[r13+0x80] == 0` → cleanup return AL=0
  (`0x14448db73`); resolve active context `0x144486a90` (`0x14448db8b`); weak
  target object `0x141504aa0(active_context+0x80)`; find UFunction
  `0x1414ca610(target, FunctionName)` (`0x14448dbbb`); collect parameter
  properties satisfying bit7 && !bit10 && (!bit8 || bit27)
  (`0x14448dc03..0x14448dc1e`); compare collected count with `Args.Num()`
  `[r13+0x90]` (`0x14448dc69`); metadata flags loop (`0x14448dc90..0x14448dd25`);
  if `ParmsSize` (`word [r15+0xb6]`, `0x14448dd2b`) is 0 →
  `ProcessEvent(target, function, nullptr, nullptr)` via `[rax+0x250]` at
  `0x14448dd45`; else allocate/memset buffer, default-init, convert Args via
  `0x14448d3f0` (`0x14448de91`, 646 bytes), `ProcessEvent(..., buffer)` at
  `0x14448deb2`, post-call destroy loop (`vtable+0x138` at `0x14448df06` when
  bit7 set and bit36 clear); every path returns `xor al,al` at `0x14448df42`.
- Owner candidate: `exec_call_function` builds `CallFunctionCommandView`,
  invokes `recovered::cbs_command_call_function_execute`, stores
  `last_call_function_result_`, appends a `call_function` event, returns false
  with `0x14448df42`; `cbs_command_call_function_execute` matches the original
  branch order and flag predicates (`cbs_call_param_collected` /
  `cbs_call_param_metadata_valid` / `cbs_call_param_destroyed_after_call`
  reproduce the disassembled bit tests).
- NOTE (abstraction, not a mismatch): the default environment in
  `exec_call_function` is synthetic (`active_context_resolved=true`,
  `target_object_resolved=true`, `function_found=true`, `parms_size=0`), so it
  assumes the named UFunction has zero collected parameters. The host has no
  UFunction reflection; callers can inject `config_.call_function_env`. In the
  decoded corpus all 13 `CBS_Command_CallFunction` exports have `Args` omitted
  (`present=0, omitted=13`) and `FunctionName` string values (8 distinct,
  e.g. `HideDialogueForSearch`, `HideSoul`); the zero-parameter assumption is
  therefore unverified against the real UFunctions, and the Args object parser
  (`{Kind,Text}` / `{properties:{Kind,Text}}`) is unexercised by cooked data.
  Do not describe P02C-09 as verified end-to-end gameplay behavior; it is a
  verified structural wiring fix.
- P02C-10 remains a NOTE: `RecoveredVm` is still referenced only inside
  `src/story`; production paths use legacy `ScriptVm`.

## Changes

Added to helper branch `agent-4/help-fix04` (based on `origin/main`
`c51e2131`; no owner files edited):

- `tools/gameplay/verify_fix04_agent4_runscript_callfunction.py`
  (sha256 `a32fe6346865a310838779b99fd0dce19127869e9c19caf752d1f9f433228b9f`) —
  independent capstone/pefile original-exe checks for RunScript/compiled-check/
  CallFunction/class getters plus candidate-tree source checks for P02C-08/
  P02C-09 and the J04 Jump/RunScript interaction; `--port-root` points at any
  candidate worktree.
- `tools/gameplay/fix04_agent4_counterexample.cpp`
  (sha256 `d71584fde5796123211eb443436bdb6d96f3335b8c15af0a5c9b83e7b9d4cabc`) —
  standalone C++ reproducer for J04 scenarios S1/S2/S3 using the candidate
  `RecoveredVm`/`ScriptLibrary` API (compile/link command in Verification).
- `reports/helpers/fix04-agent-4.md` — this report.

## Verification

All commands run on agent-4 Windows VM (`C:\dgps4-a4`), 2027-01-01.
`python bin/ps4-fetch.py ensure` provided the original exe; capstone 5.0.9,
pefile 2024.8.26; CMake 3.31 + Ninja + MinGW g++ 14.

- Original exe identity: size 151393064, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Candidate under review: `origin/agent-24/fix04` @
  `4d9d91c51a8e82b65f0e6a45b8da12623e300194` (fix commit
  `6621c1123bc6914b2fcc0a15beba36c75896a644`), checked out at
  `C:\dgps4-a4\work\cand-pushed`. Key hashes: `recovered_vm.cpp`
  `a01a467737255254407e14d16f8a5efda6257abb0defa9b77ed221ba776cbba5`,
  `recovered_cbs_control.cpp`
  `dcb0a4c1680166beea8d254b8c80924d88751293dd5cba00d9d1a76bc04caa88`,
  `recovered_vm.hpp`
  `cc291c9a6926c43a89ffbcd28b55e007868dfa6a949e8afa176a90016f89116b`,
  `eventscript_vm_reference.py`
  `746c9894514b8f3c7b0a8f242bd033afa87704387f5cb6e2321d40521c5114c7`,
  `verify_par02_c_vm_original_vs_port.py`
  `964e329e6b79d546de2acd965e8a083a4c88685d53b31beab2777aa754dec0a7`,
  `reports/tasks/fix04.md`
  `10089c6fc236a46891d05207ebef6e58e6814e6e5d5937f49ef939aef696fa66`.
- Independent verifier on pushed candidate:
  `python tools\gameplay\verify_fix04_agent4_runscript_callfunction.py --port-root C:\dgps4-a4\work\cand-pushed`
  → `SUMMARY pass=12 mismatch=1 note=4 verdict=FAIL` (exit 1). PASS rows:
  EXE-IDENTITY, ORIG-CLASS-GETTERS, ORIG-RUNSCRIPT-ORDER,
  ORIG-RUNSCRIPT-DISASM (inc esi at `0x14448ecad` after class tests
  `0x14448ec59`/`0x14448ec7e`, container compare `0x1414c51d0`),
  ORIG-COMPILED-CHECK-AND-DEPTH-FMT, ORIG-CALLFUNCTION-DISASM (argconvert span
  646 bytes / 177 insns), PORT-RUNSCRIPT-DEFAULT-8, PORT-RUNSCRIPT-DIAGNOSTICS,
  PORT-RUNSCRIPT-CHAIN-SOURCE, PORT-RUNSCRIPT-SUCCESS-FRAME,
  PORT-CALLFUNCTION-WIRING, PORT-CALLFUNCTION-BODY. MISMATCH:
  `PORT-RUNSCRIPT-JUMP-INTERACTION-J04`. NOTE rows: CallFunction environment
  abstraction, corpus counts, P02C-10 reachability, tests coverage.
- Same verifier on baseline `C:\dgps4-a4\work\cand-base` (`origin/agent-2/p95`
  `a520f1f1`): `SUMMARY pass=8 mismatch=5 note=4 verdict=FAIL` (exit 1);
  baseline mismatches: PORT-RUNSCRIPT-DEFAULT-8, PORT-RUNSCRIPT-DIAGNOSTICS,
  PORT-RUNSCRIPT-CHAIN-SOURCE, PORT-RUNSCRIPT-JUMP-INTERACTION-J04,
  PORT-CALLFUNCTION-WIRING — confirms the owner's P02C-08/P02C-09 structural
  fixes are real relative to baseline.
- Owner's updated verifier on pushed candidate:
  `python tools\gameplay\verify_par02_c_vm_original_vs_port.py --port-root C:\dgps4-a4\work\cand-pushed`
  → `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS`, exit 0 (P02C-PIN matches
  `6621c112`; P02C-10 NOTE).
- Candidate C++ build/tests (pushed tree):
  `cmake -S tests/event_runtime -B C:\dgps4-a4\work\build-pushed -G Ninja -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_BUILD_TYPE=Release`
  then `cmake --build C:\dgps4-a4\work\build-pushed` → 83 targets built;
  `work\build-pushed\dg_event_runtime_tests.exe` →
  `92 test(s) run, 0 failed`.
- Candidate Python tests: `python -m unittest tests.gameplay.test_eventscript_vm_recovered`
  → `Ran 17 tests ... OK`; `test_eventscript_recovered_conformance.py` →
  `Ran 12 tests ... OK`.
- J04 counterexample build/run:
  `g++ -std=c++17 -O1 -I cand-pushed\src\story\include -I cand-pushed\src\save\include counterexample_fix04.cpp work\build-pushed\dg_story_build\libdg_story.a work\build-pushed\dg_save_build\libdg_save.a -o counterexample_fix04.exe`
  → `lib.size=2`
  - `[S1-chain-dropped] ticks=4 status=stopped dispatched(4)=CBS_Command_RunScript,CBS_Command_Comment,CBS_Command_Jump,CBS_Command_Comment` (expected 6 incl. A's trailing Comment)
  - `[S2-origin-after-jump] ticks=5 ... dispatched(5)=RunScript,Jump,RunScript,RunScript,Comment; diagnostics(1): va=0x14756c430 reason=the target script is the one that started this run target=/Game/Test/CS_CE2_B` (expected first B→A rejected targeting A, 4 commands)
  - `[S3-depth-after-jump] ticks=4 ... dispatched(4)=RunScript,Jump,RunScript,Comment; diagnostics(0)` (expected 3 commands and `0x14756c4a0` depth-1 rejection)

## Handoff / Next steps

- Owner agent-24: fix J04 in `src/story/src/recovered_vm.cpp` (preserve
  script call frames across `relocate_jump_target`; derive RunScript chain from
  root + `run_script` frames; explicit run origin; origin check independent of
  `already_running`), mirror in `tools/gameplay/eventscript_vm_reference.py`,
  add the S1/S2/S3 regression vectors/tests, and regenerate pins. Re-run
  `python tools\gameplay\verify_fix04_agent4_runscript_callfunction.py --port-root <candidate>`
  — it must reach `mismatch=0`.
- Until J04 is fixed, report P02C-06/P02C-08 as structurally improved but **not
  fully faithful**; P02C-09 is a structural wiring PASS under the documented
  synthetic CallFunction environment (zero-param UFunction assumption), and
  P02C-10 stays a NOTE until production `runtime_engine` is switched to
  `RecoveredVm`.
- Independent reproduction assets are on branch `agent-4/help-fix04`; the
  candidate snapshots used live outside git at `C:\dgps4-a4\work\cand-pushed`
  and `C:\dgps4-a4\work\cand-base`.
