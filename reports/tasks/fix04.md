# fix04 — Align recovered EventScript VM with original exe for all 7 P02C MISMATCH rows

## Summary

Owner: agent-24 (helpers: a26, a39, a4, a48). Branch `agent-24/fix04`, based on p95 candidate `a520f1f1`.
The first fix commit with all source/reference/vector/verifier changes is
`6621c1123bc6914b2fcc0a15beba36c75896a644`; this report and the verifier `PIN_COMMIT`
are committed on top of it.

All 7 confirmed `MISMATCH` rows from par02 P02C are fixed against the original shipping exe
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) and verified by the parity
checker:

- P02C-01 cond_array (0x1444afbb0): evaluates every entry, no early exit on false.
- P02C-02 switch_case_match (0x14448e290): `*out = 1` before empty check, single in-loop guard
  after evaluation, abort returns AL=0 with `*out` untouched (1), false clears `*out` and returns 1,
  empty list returns 1 with `*out = 1` and no guard.
- P02C-05 Wait (0x14448f1f0): float32 `Seconds`, `wait_helper` 0x144486710 modeled.
- P02C-06 Jump (0x14448e4d0): `jump_register` 0x14448aa80 guards, bad 0x14448e7a0 comment removed,
  relocation isolated from `jump_handler`.
- P02C-07 Random (0x14448e6b0) + Condition_Random (0x14448f6a0): float32 weights/roll,
  strict `prob > roll`, null candidate weight 0, callable `rand_source`, and `rand()` consumed
  before validation.
- P02C-08 RunScript (0x14448eb60): depth check always applied with recovered default 8
  (`MaxNestedScriptDepth=8` from cooked `DefaultGame.ini`), negative limit clamped to 0,
  `%d` depth message, not-compiled prefix/reasons emitted.
- P02C-09 CallFunction (0x14448da90): `RecoveredVm::exec_call_function` calls
  `recovered::cbs_command_call_function_execute`; stale 0x14448e030 comment removed.

Recovered Python reference, vectors, dossier/docs and all downstream generated pins/artifacts were
regenerated. The parity verifier now exits 0: `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS`.
C++ and Python tests pass. P02C-10 remains a documented `NOTE` explaining the production-vs-recovered
VM wiring decision (below).

## Findings

- **P02C-01 cond_array** — 0x1444afbb0 loops over all entries, calling slot 84 twice around
  `0x1444afc1f` with `cmovb` min, and loops back at `0x1444afc00`; it does not test AL for an early
  exit. Fixed `RecoveredVm::cond_array`, Python `_cond_array`, oracle and the
  `cond.array_and_short_circuit` vector (`evaluated_count=3`, `result=false`) and dossier summary
  ("no early exit on false", pseudocode loops over all entries).
- **P02C-02 switch_case_match** — 0x14448e290 writes `*out = 1` at 0x14448e2aa before the empty
  check; generation is captured at 0x14448e2bb; `cond_wrap` 0x14448e2db runs before the single
  in-loop guard 0x14448e2e6; abort jumps to 0x14448e32f and returns AL=0 without clearing `*out`;
  false clears `*out = 0` at 0x14448e329 and returns 1; empty list at 0x14448e30c returns 1 with
  `*out = 1` and skips the guard. C++ now tracks separate `out_flag` (raw `*out`) and `matched`
  (`return_value == 1 && out_flag`); CBS control preserves `out_flag` on abort; p09 vector
  `cond.switch_match_aborted` expects `{ret: 0, matched: true}`.
- **P02C-05 Wait** — 0x14448f1f0 is `movss xmm1,[rcx+0x80]; call 0x144486710; mov al,1`. `Seconds`
  is float32; `wait_helper` 0x144486710 calls `cmd_init` 0x144486310, sets `cmd+0x4d=1`, zeroes
  delay when `ctx+0x135` is set, allocates a 0x28 timer via 0x141166460, and registers callbacks
  0x144486980/0x144486cf0. C++ `RuntimeCommand` stores float `wait_seconds`; WaitResult carries all
  four fields; reference/oracle mirror them.
- **P02C-06 Jump** — 0x14448e4d0 resolves ctx, calls `jump_register` 0x14448aa80, then `xor al,al`.
  `jump_register` requires ctx+0xc8==cmd, generation match, state not 3/4, and
  ctx+0x118==cmd+0x44 before writing ctx+0xb8=cmd. 0x14448e7a0 is inside Random
  (0x14448e6b0..0x14448ea24), not a function start. `jump_handler` 0x144488c50 reads/clears
  ctx+0xb8 and validates generation/state before FName relocation (0x147560120/0x14891bb00).
  `RecoveredVm::jump_handler` now only consumes/clears the target, validates generation/state and
  delegates to `relocate_jump_target` (documented host TargetPath/execution_order abstraction).
- **P02C-07 Random / Condition_Random** — 0x14448e6b0 uses float32 weights (`movss [cand+0x80]`,
  null candidate weight 0, no error), sums positive finite weights in double (`_finite`
  0x1468f2910), calls `rand()` (IAT 0x1468f2e28) at 0x14448e7e8 after building the weight array and
  before the sum/validation loop, so even an empty/all-zero/all-nonfinite Random consumes one draw.
  Roll is `(rand()&0x7fff) * float32(0x38000100)` with mulss, minss 1.0f, maxss 0.0f, then
  `cvtss2sd`; selection uses double cumulative `> roll*total` with last-positive fallback.
  Condition_Random 0x14448f6a0 clamps probability in float32 and uses `comiss`/`seta` strict
  `prob > roll`, so r=32767 gives roll 1.0f and Probability=1.0 is false; r=16384 roll 0.5000153
  makes Probability=0.5 false. `config_.rng_int` was removed in favor of callable
  `VmConfig::rand_source`; C++/Python stateful-rand counterexample tests added.
- **P02C-08 RunScript** — 0x14448eb60: missing target logs 0x14756c310; compiled-cache check
  0x144487d30 fails with `the target script is not compiled: %s` (0x14756c360) using details
  0x14756c180 "The script has never been compiled" (state <= 0) or 0x14756c1d0 "The compiled command
  cache is stale" (state > 0, != 4); recursion messages 0x14756c3b0/0x14756c430; depth limit is read
  from `[0x14447a580(0)+0x118]->[cdo+0xa8]`, negative clamped to 0 via `cmovs r8d,r12d`, compared
  with `cmp esi,r8d`, and the failure message is "the nested script depth limit of %d was reached"
  (0x14756c4a0). Cooked `[/Script/ChobiScript.CBS_Settings] MaxNestedScriptDepth=8` is recorded in
  `analysis/metadata/engine.json` (`configs.default_game_ini.chobi_script_settings`), so the earlier
  candidate default 64 was replaced by 8 in `VmConfig`, `recovered_core_handlers.hpp`
  (`kRunScriptNestedDepthLimit`) and the Python reference; the depth check is always applied
  (no `>= 0` disable guard). Added C++ and Python depth-8 boundary tests (9 active frames allowed,
  Deep8->Deep9 rejected at tick 9).
- **P02C-09 CallFunction** — 0x14448da90 returns AL=0 (`xor al,al` at 0x14448df42) after context
  resolve 0x144486a90, arg conversion 0x14448d3f0, `ProcessEvent` via `[rax+0x250]` at
  0x14448dd45/0x14448deb2, and param destroy `[rax+0x138]` at 0x14448df06. `RecoveredVm::
  exec_call_function` now calls `recovered::cbs_command_call_function_execute` and the wrong
  0x14448e030 comment is removed.
- **Production-vs-recovered VM wiring (P02C-10 NOTE)** — `RecoveredVm` is referenced only in
  `src/story` and tests; production paths still use the legacy `ScriptVm` in
  `src/gameplay/main_game_session.h`, `src/ps4_app/runtime_engine.{h,cpp}`,
  `src/event_runtime/src/condition_providers.cpp`, `src/event_runtime/src/runtime_adapter.cpp`,
  `src/event_runtime/src/trace_harness.cpp`, and their headers. Decision for fix04: keep the legacy
  `ScriptVm` in production paths and treat `RecoveredVm` as the original-faithful host
  reference/conformance oracle. Switching production `runtime_engine` to `RecoveredVm` requires the
  full event/save host bridge and is a separate wiring task; it is not hidden or claimed done here.

## Changes

- `src/story/src/recovered_vm.cpp`, `src/story/include/dg/story/recovered_vm.hpp`,
  `src/story/include/dg/story/recovered_core_handlers.hpp`, `src/story/src/recovered_cbs_control.cpp`:
  the C++ fixes above (`cond_array`, `switch_case_match` out_flag, Wait float32/wait_helper, Jump
  guards + `relocate_jump_target`, Random float32/rand_source/rand-order, RunScript default 8 +
  not-compiled + clamp + `%d`, CallFunction wired).
- `tools/gameplay/eventscript_vm_reference.py`, `tools/gameplay/recovered_oracle.py`,
  `tools/gameplay/vm_recovered_vectors.py`, `analysis/gameplay/eventscript_vm_inputs.json`:
  reference/oracle/vector/curated semantics updates (including default depth 8, Random rand order,
  strict float32 Condition_Random, evaluate-all cond_array, out_flag abort semantics).
- `tools/gameplay/verify_par02_c_vm_original_vs_port.py`: original-exe disassembly checks for all
  P02C rows, port/reference/vector/dossier assertions, updated `EXPECTED_PORT_FILES` hashes and
  `PIN_COMMIT`; removes the earlier stale/inverted port-side checks identified by a26/a39.
- Tests: `tests/event_runtime/test_recovered_cbs_control.cpp` (p09 replay uses `out_flag`),
  `tests/event_runtime/test_recovered_vm_agent29.cpp` (`random_rng_consumption_order`, depth-8
  boundary, all-zero Random consumes one draw), `tests/gameplay/test_eventscript_vm_recovered.py`
  (`TestReferenceVMFix04Regressions`).
- Regenerated and pinned: `analysis/gameplay/eventscript_vm_recovered.json` (3c1541bb...),
  `docs/gameplay/eventscript_vm_recovered.md` (3355bcab...),
  `tests/vectors/eventscript_vm_vectors.json` (4669c708..., 481 vectors),
  `analysis/gameplay/eventscript_vm_inputs.json` (15983c4e...), plus cascade outputs
  (`eventscript_handler_contract.json/.md`, `cbs_control_recovered.json`,
  `cbs_control_vectors.json`, `bcs_family_recovered.json`, `bcs_handler_vectors.json`,
  `p17_agent24_bp.json`, `p17_agent2_layout_closure.json`, `p17_agent36_bcs_state_handlers.json`,
  `p17_agent36_bcs_state_vectors.json`, `p17_agent38_contract_golden.json`,
  `recovered_condition_classes.{hpp,cpp}`, `recovered_vm_table.inc`, `event_category_table.inc`)
  and pin updates in `tools/gameplay/p17_agent53_gate.py` and
  `tests/gameplay/test_p17_agent36_bcs_state_handlers.py`.

## Verification

All commands were run on agent-24's Windows RDP from `C:\dgps4-a24\repo` unless noted.

- Exe identity checked by verifier: `size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- `python tools\gameplay\build_eventscript_vm_recovered.py` -> exit 0, wrote dossier sha256
  `3c1541bbcb4b555e2755de47475e27247f31eaf1f52ce5ec9a5a277995c64b7d`, docs
  `3355bcabf245178e77cd298b1ee1b3fa6cb57e387d3e70ced67657b020a08996`, vectors
  `4669c708d7307412b7b601bd8867426d651774a654a5ea5781f479cf7cf96481`;
  summary scripts=126 valid=PASS commands=173 conditions=53 vm_core=39 opcode_vectors=226
  behavioral=48 vectors_total=481. Cascade generators exited 0 (handler contract, cbs/bcs vectors,
  agent24 BP, agent38 golden, agent36 probe `checks=861 failures=0 handlers=128 modeled=33
  catalog_only=95 vectors=146`, agent2 layout closure `conditions=53 ... u2_commands=33
  u2_conditions=12`).
- `python tools\gameplay\verify_par02_c_vm_original_vs_port.py` -> exit 0,
  `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS` (log `work\fix04_verify_4.txt`); all P02C rows
  01, 02, 03, 04, 05, 06, 07, 07b, 08, 09, 11, EXE, PORT-PIN PASS; P02C-10 is the documented NOTE.
- `cmake --build work\fix04_full --target dg_event_runtime_tests dg_story_tests dg_eventscript_harness -j 12`
  -> built `bin\dg_event_runtime_tests.exe`, `bin\dg_story_tests.exe`, `bin\dg_eventscript_harness.exe`.
  `dg_event_runtime_tests.exe` -> `92 test(s) run, 0 failed`; `dg_story_tests.exe` ->
  `19 test(s) run, 0 failed`.
- Python unittests: `tests.gameplay.test_eventscript_vm_recovered` 17 tests OK;
  `test_eventscript_recovered_conformance` 12 tests OK; `test_eventscript_handler_contract`
  16 tests OK; `test_p17_agent2_layout_closure` 18 tests OK; `test_p17_agent36_bcs_state_handlers`
  8 tests OK.
- `python tools\gameplay\p17_agent53_gate.py --build-dir C:\dgps4-a24\work\fix04_full` -> exit 0,
  `RESULT: 21 checks: 20 PASS, 0 FAIL, 0 SKIP, 1 WARN -> PASS` (WARN = pre-existing 4 stale generic
  BP entries in `command_table.cpp`; harness trace/runtime checks pass with 126/126 scripts
  deterministic).

## Handoff / Next steps

- Follow-up task (not part of fix04): wire production `runtime_engine`/host session from legacy
  `ScriptVm` to `RecoveredVm` with the full event/save host bridge, then re-run the P02C-10
  reachability check and gameplay parity. Until then `RecoveredVm` is the host conformance oracle
  and the production game still runs the legacy VM; do not claim production gameplay executes
  `RecoveredVm`.
- Optional cleanup: remove the 4 stale generic BP entries in `command_table.cpp` flagged by the
  gate WARN.
- Helper findings incorporated and acknowledged: a39 (cooked `MaxNestedScriptDepth=8` config evidence
  and verifier bug list), a26 (Random `rand()` consumption before validation + `relocate_jump_target`
  split + `jump_register` state guard), a4/a48 (coordination; no conflicting source edits).
  Independent re-verification on commit `6621c112` is invited.
