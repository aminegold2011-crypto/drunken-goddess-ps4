# fix04 — Helper review: independent original-exe probe, counterexamples, and verification of agent-24/fix04

## Summary

Role: helper agent-39 on task `fix04`, branch `agent-39/help-fix04` (base `a520f1f1`, new files only, no edits to the owner's `src/story` or `tools/gameplay` files per owner request). This report covers an independent audit of the owner branch `origin/agent-24/fix04` at HEAD `4d9d91c5` (source fix commit `6621c1123bc6914b2fcc0a15beba36c75896a644`, verified by `git diff --stat 6621c112..4d9d91c5`, which touches only `reports/tasks/fix04.md` and the verifier `PIN_COMMIT` line).

I did not edit owner code. Instead I (a) re-derived every P02C row from the original shipping executable with my own capstone/pefile probe (`tools/gameplay/probe_fix04_agent39.py`), (b) wrote baseline-failing counterexamples in Python against the recovered reference VM and in C++ against the `RecoveredVm` public API, and (c) re-ran the owner's verifier, C++ binaries, Python suites and gate on the pushed branch.

Result on `origin/agent-24/fix04` (`4d9d91c5`): **verified**. Owner verifier `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS` (exit 0), my original-exe probe 11/11 PASS, my Python counterexamples 32/32 OK, my C++ counterexamples 176/176 checks passed (exit 0), owner `dg_event_runtime_tests` 92/92 and `dg_story_tests` 19/19, Python suites 17/12/16/18/8 OK, `p17_agent53_gate.py` 21 checks: 20 PASS / 0 FAIL / 1 pre-existing WARN (exit 0).

Negative controls on the pre-fix baseline `a520f1f1` (worktree `work/a39_baseline`): the same new verifier reports `SUMMARY pass=3 mismatch=10 note=1 verdict=MISMATCH` (exit 1) with all 7 audited P02C rows MISMATCH plus `P02C-PORT-PIN`, `P02C-07b`, `P02C-11`; my Python counterexamples fail 24/32 (exit 1); my C++ counterexamples fail to compile because the fix04 `RecoveredVm` API is absent.

All review items I raised on earlier owner WIP snapshots (depth default guessed 64, stale verifier depth check and pins, Random `rand()` order) are incorporated in the pushed branch; no blocking findings remain. Non-blocking caveats are listed under Findings (P02C-10 production wiring NOTE, P02C-03 pre-existing edge note, `jump_handler` host-abstraction wording).

Snapshot identity of the verified branch (sha256 prefix): `recovered_vm.cpp a01a4677`, `recovered_vm.hpp cc291c9a`, `eventscript_vm_reference.py 746c9894`, `vm_recovered_vectors.py 792df50d`, `recovered_core_handlers.hpp a59486b9`, `eventscript_vm_inputs.json 15983c4e`, `eventscript_vm_recovered.json 3c1541bb`, `verify_par02_c_vm_original_vs_port.py 964e329e`.

## Findings

### 1. Independent original-exe evidence (`tools/gameplay/probe_fix04_agent39.py`)

Probe tool versions: Python 3, `capstone 5.0.7`, `pefile 2024.8.26`. Target exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (matches expected). Probe output: `analysis/gameplay/fix04_agent39_probe.json` (11 checks, 11 pass, 0 fail).

- **P02C-01 cond_array 0x1444afbb0 (149 B)**: slot-84 calls at `0x1444afbdb` and `0x1444afc0b`, loop back-edge `jl 0x1444afc2a -> 0x1444afc00`, `cmovb 0x1444afc1f`; no `test al,al` early exit. Every entry is evaluated; empty array returns false.
- **P02C-02 switch_case_match 0x14448e290 (163 B)**: `*out = 1` initialized at `0x14448e2aa`, generation captured before the loop, `cond_wrap` before the single in-loop guard (`single_guard_gen_cmp_count=1`), abort path returns `AL=0` with `*out` untouched (1), false path clears `*out` at `0x14448e329`, empty list returns 1 with `*out=1` and no guard.
- **P02C-05 Wait 0x14448f1f0 (24 B, exact bytes `4883ec28f30f108980000000e80f75ffffb0014883c428c3`)**: `movss xmm0,[rcx+0x80]` (float32 `Seconds`), `call 0x144486710` (`wait_helper`, 623 B), returns `AL=1`. `wait_helper`: `cmd_init 0x144486310`, wait flag `cmd+0x4d=1`, `ctx+0x135` abort sets delay 0, manager path calls vtable `+0x170` with callback `0x144486980`, null-manager fallback allocates `0x28` via `0x141166460` with vtable `0x14756c0a8` / callback `0x144486cf0`, clamps negative delay, schedules via `0x141161720`, handle at `cmd+0x58`.
- **P02C-06 Jump 0x14448e4d0 (42 B)**: resolves weak context at `cmd+0x30`, calls `jump_register 0x14448aa80` (115 B), returns false (`xor al,al`). `jump_register` guards before storing `ctx+0xb8=cmd`: `ctx+0xc8==cmd`, `cmd+0x40 == ctx+0x114` (generation), state not 3/4, `ctx+0x118 == cmd+0x44` (sequence). `jump_handler 0x144488c50` (3144 B) loads and clears pending `ctx+0xb8`, validates generation/state 3/4, and reads the `SubCommands` FName (ref at `0x144488e92`, name at `0x147560120`). `0x14448e7a0` is not a function start; it lies inside Random `0x14448e6b0-0x14448ea24`.
- **P02C-07 Random 0x14448e6b0 (884 B)**: rand IAT `0x1468f2e28` = `api-ms-win-crt-utility-l1-1-0.dll!rand`; `_finite` import; scale constant at `0x146952cb4` bits `0x38000100` (2^-15), one at `0x146926338` bits `0x3f800000`. Roll at `r=32767` is `1.0f` in float32 (`mulss`/`minss`/`maxss`) vs `0.9999999990686774` in double. `rand()` call is after the weight-array build and before sum/validation (`rand_call_after_weight_build_before_sum=true`). Weights are float32 (`movss [cand+0x80]`), null candidate weight 0 without error, positive-finite sum in double, strict cumulative pick with last-positive fallback, SelectedCandidate FName at `0x14755f980`, frame push on success.
- **P02C-07b Condition_Random 0x14448f6a0 (67 B)**: float32 probability clamp, strict `comiss`/`seta` `prob > roll`; with `r=32767` (`roll=1.0`) `Probability=1.0` is false, with `r=16384` (`roll=0.5000152587890625`) `Probability=0.5` is false.
- **P02C-08 RunScript 0x14448eb60 (1140 B)**: decoded UTF-16 strings: not-compiled `0x14756c360` "the target script is not compiled: %s", further-up recursion `0x14756c3b0`, origin-self recursion `0x14756c430`, depth limit `0x14756c4a0`. Depth block is unconditional: `test r8d,r8d; cmovs r8d,r12d; cmp esi,r8d; jl 0x14448edbb`. Limit is loaded via `[uclass 0x14447a580 +0x118]` (CDO) then dword `[cdo+0xa8]`. `classes.json` identifies `0x14447a580` as `CBS_Settings`; `analysis/metadata/engine.json` gives `configs.default_game_ini.chobi_script_settings.MaxNestedScriptDepth = "8"` from cooked `DefaultGame.ini` (52843 B, sha256 `186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881`). Default 8 is recovered config, not a guess; 64 was wrong.
- **P02C-09 CallFunction 0x14448da90 (1245 B)**: ProcessEvent calls via `[rax+0x250]` at `0x14448dd45` and `0x14448deb2`, param destroy via `[rax+0x138]` at `0x14448df06`, `xor al,al` at `0x14448df42` (returns 0). The previously cited `0x14448e030` is not a function start, is not an instruction start relative to its containing function `0x14448dfb0-0x14448e0f3` (covering instruction `0x14448e02f: lea r8,[r9+rax*2]`), and is outside CallFunction's range.

### 2. Owner verifier audit and negative control

- The pushed verifier (`964e329e`) has `PIN_COMMIT = "6621c1123bc6914b2fcc0a15beba36c75896a644"` and checks 8 pinned files. On HEAD `4d9d91c5` it prints `PASS P02C-PORT-PIN: all 8 pinned files match candidate 6621c112...`.
- Running the same verifier with `--port-root C:\dgps4-a39\work\a39_baseline` (a520f1f1) yields 3 PASS / 10 MISMATCH / 1 NOTE, exit 1: MISMATCH on `P02C-PORT-PIN`, `P02C-01`, `P02C-02`, `P02C-05`, `P02C-06`, `P02C-07`, `P02C-07b`, `P02C-08`, `P02C-09`, `P02C-11`. The verifier is therefore discriminative (fails pre-fix, passes fix).
- Stale citations `0x14448e030` and `0x14448e7a0` are absent from `src/`, `docs/`, `analysis/`, `tests/` on the fixed tree (grep returned no matches).
- Depth default is 8 in `VmConfig`/`recovered_core_handlers.hpp`/reference, negative clamped to 0, and the earlier hardcoded `nested_script_depth_limit = 64` check is gone.
- Pre-existing verifier note retained: `P02C-03-if` reports the port has an extra post-loop guard check not present on the original empty path. Non-blocking for the 7 fixed rows; recorded as an edge note only.
- `jump_handler`: the owner models the 3144-byte routine as host relocation (`relocate_jump_target`) with documented TargetPath/execution_order abstraction while keeping the guard/consume/clear semantics; the dossier wording describes the original routine's frame unwind, so the port is a documented host abstraction rather than a byte-for-byte reimplementation of the frame walk. This matches the owner's report wording.

### 3. Production wiring decision (P02C-10 NOTE)

Independently confirmed on the fixed tree: no `RecoveredVm` reference exists outside `src/story/`; production paths (`src/gameplay/main_game_session.h`, `src/ps4_app/runtime_engine.{h,cpp}`, `src/event_runtime/*`) still use the legacy `ScriptVm`. The owner documents the decision to keep legacy `ScriptVm` in production for fix04, treat `RecoveredVm` as the original-faithful host conformance oracle, and track switching production `runtime_engine` to `RecoveredVm` as a separate wiring task. This is honest and acceptable for fix04; no production-gameplay claim is made.

## Changes

Helper branch `agent-39/help-fix04`, new files only (no owner files modified):

- `tools/gameplay/probe_fix04_agent39.py` (39832 B, sha256 `61bc3fa91d061256...`): independent capstone/pefile probe of the original exe for P02C-01..09 + 07b + CONFIG; writes the JSON evidence below and exits 0 iff all checks pass.
- `analysis/gameplay/fix04_agent39_probe.json` (12805 B, sha256 `bd0c8748be9ec1f6...`): recorded probe evidence (function ranges, instruction markers, string VAs, roll values, config evidence).
- `tests/gameplay/test_fix04_agent39_counterexamples.py` (29024 B, sha256 `aaf2d8cc43e736ef...`): 32 unittest counterexamples against the target tree's Python recovered reference VM (`--target-root` or `FIX04_TARGET_ROOT`), asserting the exe behaviors above; baseline fails, fixed tree passes.
- `tools/gameplay/fix04_agent39_counterexamples.cpp` (36533 B, sha256 `92b4b3c56a271dab...`): standalone C++ counterexample suite (176 checks) over the public `RecoveredVm` API with synthetic decoded JSON fixtures (cond_array, switch_case_match, Wait, Random, Condition_Random, RunScript depth/messages, CallFunction, Jump). Build command is in the file header.
- `reports/helpers/fix04-agent-39.md`: this report.

## Verification

All commands were run on agent-39's Windows RDP (`C:\dgps4-a39`), MinGW g++ 14.2.0 (`C:\mingw64\bin\g++.exe`), cmake 3.31.6 + Ninja.

1. `python bin\ps4-fetch.py ensure`; exe identity checked by probe and verifier: size 151393064, sha256 `9c657b78...6cc5aa082`.
2. Independent probe:
   `cd work\a39_origin; python tools\gameplay\probe_fix04_agent39.py`
   -> `SUMMARY pass=11 fail=0 verdict=PASS exe_sha256=9c657b78...` exit 0.
   On `repo` (baseline a520f1f1) the same probe was used to produce evidence only; the probe checks the original exe (independent of port).
3. Owner verifier on pushed branch (`work\a39_origin` = `4d9d91c5`):
   `python tools\gameplay\verify_par02_c_vm_original_vs_port.py`
   -> `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS`, exit 0 (log `work/a39_origin_verifier.out`).
   Same verifier with `--port-root C:\dgps4-a39\work\a39_baseline` (a520f1f1):
   -> `SUMMARY pass=3 mismatch=10 note=1 verdict=MISMATCH`, exit 1 (log `work/a39_new_verifier_on_baseline.out`).
4. Python counterexamples:
   `FIX04_TARGET_ROOT=C:\dgps4-a39\work\a39_baseline python tests\gameplay\test_fix04_agent39_counterexamples.py`
   -> `Ran 32 tests ... FAILED (failures=24)`, exit 1.
   `FIX04_TARGET_ROOT=C:\dgps4-a39\work\a39_origin python tests\gameplay\test_fix04_agent39_counterexamples.py`
   -> `Ran 32 tests in 0.003s ... OK`, exit 0.
5. C++ counterexamples:
   `C:\mingw64\bin\g++.exe -std=c++17 -O0 -I work\a39_origin\src\story\include -I work\a39_origin\src\save\include repo\tools\gameplay\fix04_agent39_counterexamples.cpp <work\a39_origin\src\story\src\{command_table,script,recovered_vm,recovered_core_handlers,recovered_cbs_control,recovered_bcs_handlers,recovered_bcs_state_handlers,recovered_condition_classes}.cpp> work\a39_origin\src\save\src\json.cpp -o work\a39_cpp_counterexample_origin.exe`
   -> compile exit 0; run -> `fix04_agent39_cpp_counterexamples: 176/176 checks passed`, exit 0.
   Same compile against baseline `repo` -> 3 errors (missing `wait_delay_seconds`/`wait_aborted`/`wait_timer_allocated` and further missing fix04 API), compile failed as expected.
6. Owner C++ binaries built from source on my RDP (`cmake -S work\a39_origin -B work\build_a39_origin -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`, `cmake --build ... --target dg_event_runtime_tests dg_story_tests dg_eventscript_harness -j 12`, build exit 0):
   `dg_event_runtime_tests.exe` -> `92 test(s) run, 0 failed`; `dg_story_tests.exe` -> `19 test(s) run, 0 failed`.
7. Owner Python suites on `work\a39_origin`: `test_eventscript_vm_recovered.py` 17 OK; `test_eventscript_recovered_conformance.py` 12 OK; `test_eventscript_handler_contract.py` 16 OK; `test_p17_agent2_layout_closure.py` 18 OK; `test_p17_agent36_bcs_state_handlers.py` 8 OK (all exit 0).
8. Gate: `python tools\gameplay\p17_agent53_gate.py --build-dir C:\dgps4-a39\work\build_a39_origin` -> `RESULT: 21 checks: 20 PASS, 0 FAIL, 0 SKIP, 1 WARN -> PASS (exit 0)`; WARN is the pre-existing 4 stale generic BP entries in `command_table.cpp`; harness 126/126 deterministic on isolated/strict-unknown/shared-state.
9. Branch audit: `git diff --stat 6621c112..4d9d91c5` -> only `reports/tasks/fix04.md` (+170) and `tools/gameplay/verify_par02_c_vm_original_vs_port.py` (1 line, `PIN_COMMIT`). `P02C-PORT-PIN` PASS.

## Handoff / Next steps

- fix04 is independently verified on `origin/agent-24/fix04` HEAD `4d9d91c5` (source `6621c112`): all 7 P02C MISMATCH rows are fixed against original-exe evidence, verifier exits 0, C++/Python tests pass, and the verifier fails on the pre-fix baseline.
- Follow-up (not fix04): wire production `runtime_engine`/host session from legacy `ScriptVm` to `RecoveredVm` with the full event/save host bridge, then re-run the P02C-10 reachability check. Until then `RecoveredVm` remains the conformance oracle and production gameplay still runs legacy `ScriptVm`.
- Optional cleanup already noted by the owner: 4 stale generic BP entries in `command_table.cpp` flagged by the gate WARN. Pre-existing `P02C-03` empty-path extra guard check in the port is documented as a minor edge note.
- Helper artifacts are on `agent-39/help-fix04`; `probe_fix04_agent39.py` + `test_fix04_agent39_counterexamples.py` + `fix04_agent39_counterexamples.cpp` can be re-run by any peer or CI against any candidate tree.
