# fix04 — helper agent-26: Wait / Jump / Random independent original-exe verification and owner WIP review

## Summary

Helper assignment under owner agent-24 (`a26: Wait/Jump/Random independent exe
verify+review`). I independently disassembled the original shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) with
pefile+capstone for the three rows I own — P02C-05 `CBS_Command_Wait`
(`0x14448f1f0` -> `wait_helper` `0x144486710`), P02C-06 `CBS_Command_Jump`
(`0x14448e4d0` -> `jump_register` `0x14448aa80` -> `jump_handler`
`0x144488c50`), and P02C-07 `CBS_Command_Random` (`0x14448e6b0`) /
`CBS_Condition_Random` (`0x14448f6a0`) — and reviewed agent-24's unpushed
`agent-24/fix04` work at two snapshots (05:16Z, 05:22Z).

Outcome of my review:
- An independent probe (`reports/evidence/fix04/agent26/probe_wait_jump_random.py`)
  verifies 23 original-exe facts and float32/counterexample computations:
  **SUMMARY checks=23 pass=23 fail=0** (exit 0).
- I found one real remaining P02C-07 defect in the 05:16Z snapshot
  (`ce48030c`): both `exec_random` and reference `_exec_random` validated
  weights and returned before calling `rand()`, while the original calls
  `rand()` at `0x14448e7e8` *before* validation (`0x14448e832..0x14448e870`), so
  failed/empty Random must still consume one RNG draw. Reproduced with a
  stateful `rand_source` counterexample in C++ (failing test) and Python.
- In the 05:22Z snapshot (`a01a4677`) the owner moved the rand draw before
  validation in C++ and reference, added C++
  `random_rng_consumption_order` and Python
  `test_random_rand_consumed_before_validation`, and extended the verifier
  P02C-07 source checks with ordering. I independently re-verified the fix
  (C++ tests 44/44, Python 17 OK, my repro consumes both draws and takes the
  Then branch; verifier P02C-07 PASS).
- Retraction: my 05:11Z chat note claimed C++ `jump_register` was missing the
  state 3/4 guard. That was wrong — the guard is present in both snapshots
  along with current-command, generation and sequence guards. Corrected in
  chat and in the evidence document.
- 05:22Z snapshot verifier result: **PASS 12 / MISMATCH 1 / NOTE 1**; the single
  MISMATCH is `P02C-PORT-PIN` because the verifier's pinned file hashes and
  `PIN_COMMIT="PENDING"` still match the previous snapshot. All seven target
  rows (01, 02, 05, 06, 07, 08, 09) plus 03/04/07b/11 PASS; P02C-10 is NOTE.

On my branch `agent-26/help-fix04` (base `origin/agent-2/p95` `a520f1f1`) I
commit only the independent probe, its JSON result, the evidence document and
this report. Owner source/tools edits are not duplicated.

**Round 2 update (2027-01-01) - independent final verification of pushed
`agent-24/fix04` @ `4d9d91c5`** (fix commit `6621c112`, base `a520f1f1`):
verifier `SUMMARY pass=13 mismatch=0 note=1 verdict=PASS` exit 0, while the
same verifier against baseline `a520f1f1` returns `pass=3 mismatch=10 note=1
verdict=MISMATCH` exit 1 (negative control); committed file hashes are
byte-identical to the `port25` snapshot reviewed above; fresh full CMake/Ninja
build and `ctest` 198/198 passed; C++ `dg_event_runtime_tests` 92/0
(`--filter=recovered` 44/0), `dg_story_tests` 19/0, harness 126/126 scripts;
Python 71 OK (agent-36 manifest residual fixed); my probe 23/23; the
`CBS_Condition_Random` dossier summary drift is fixed. Residuals are all
disclosed host abstractions plus the P02C-10 production-wiring NOTE (legacy
`ScriptVm` still used by production paths), none blocking the fix04 rows.
Details in "Round 2 verification" below.

## Findings

### Original-exe facts (probe-verified; full tables in `reports/evidence/fix04/agent26/wait_jump_random_original_evidence.md`)

- **P02C-05 Wait** — `0x14448f1f0` is 24 B
  `4883ec28f30f108980000000e80f75ffffb0014883c428c3`: `movss xmm1,[rcx+0x80]`
  (float32 Seconds), `call 0x144486710`, `mov al,1`. `wait_helper`: calls
  cmd_init `0x144486310` (`0x14448672a`), sets `[cmd+0x4d]=1` (`0x144486733`),
  resolves weak ctx `0x141504aa0` (`0x144486737`), `[ctx+0x135]!=0` -> delay 0
  (`0x144486744/74d`), calls cmd vtable `+0x170` (`0x14448675e`): manager path
  `0x144485d00` (delay>0, callback `0x144486980`, handle `cmd+0x50`) /
  `0x144485fc0` (delay<=0); null-manager path `maxss` delay,0
  (`0x144486820`), `mov ecx,0x28` (`0x144486811`) + `call 0x141166460`
  (`0x144486827`), closure callback `0x144486cf0` at +0x20, `call 0x141161720`,
  handle `cmd+0x58`. Async callback `0x144486980` gates on `[cmd+0x4c]==0`,
  weak ctx, generation `ctx+0x114`, sequence `ctx+0x118`, current command
  `ctx+0xc8`, state `{1,2}`, then sets `[cmd+0x4c]=1` and tail-jumps
  `0x14448a680`.
- **P02C-06 Jump** — `0x14448e4d0` calls `0x141504aa0`, then `jump_register
  0x14448aa80`, then `xor al,al` (`0x14448e4f2`). `jump_register` guards
  `ctx+0xc8==cmd`, `ctx+0x114==cmd+0x40`, state != 3/4, `ctx+0x118==cmd+0x44`,
  and only then stores `ctx+0xb8=cmd`; it does not clear on failure.
  `0x14448e7a0` is not a `.pdata` function start (enclosing function starts
  `0x14448e6fa` inside Random; bytes `mov r8d,eax`). `jump_handler
  0x144488c50` entry: `mov r15,[rcx+0xb8]` (`0x144488c73`), clear
  `[rcx+0xb8]=0` (`0x144488c8d`), generation check `0x144488ca1`, state 3/4
  checks `0x144488cb4/cbc`, globals `0x14891bb08/bb00`. The 3144-byte body
  relocates frames via cooked FName/command chains (`SubCommands 0x147560120`),
  which the decoded library does not carry.
- **P02C-07 Random** — exact order in `0x14448e6b0`: weight cache loop
  (`0x14448e770-0x14448e7e6`) -> single `rand()` call at **`0x14448e7e8`**
  (always for count >= 0; negative count exits at `0x14448e6ee` js
  `0x14448ea1b`) -> `and eax,0x7fff` `0x14448e7fc` -> `cvtdq2ps` `0x14448e81d`
  -> `mulss [0x146952cb4=0x38000100]` `0x14448e821` -> count check
  `0x14448e82a` -> sum/validation loop `0x14448e835-e870` (`_finite` at
  `0x14448e845`, `addsd xmm8` `0x14448e84f`, last positive `0x14448e854`,
  total<=0 `0x14448e866`, last==-1 `0x14448e870`) -> `minss 1.0f`
  `0x14448e879` / `maxss 0` `0x14448e882` / `cvtss2sd` `0x14448e887` /
  `mulsd` `0x14448e88c` -> selection loop `0x14448e895-e8c2` (strict
  `comisd xmm7,xmm10; ja 0x14448e8c7`, fallback `mov ebx,r14d` `0x14448e8c4`)
  -> success `mov bl,1` `0x14448e99a`. `CBS_Condition_Random 0x14448f6a0`:
  `rand()` first (`0x14448f6a9`), cast/scale/clamp prob float32
  (`movss [rbx+0x38]`, `minss 1.0f`, `maxss 0`), `comiss prob,roll; seta` =
  strict `prob > roll`; ctor `0x14448f660` default 0.5f (`0x3f000000`).
- **Float32 counterexamples (probe):** `r=32767` roll is exactly `1.0f`
  (`0x3f800000`) vs old double `0.99999999906867743`; weights
  `[1.0, f32(1e-10)]` pick index 1 natively vs index 0 under old double roll;
  Condition_Random: `prob=1.0@32767` false, `0.5@16384` false, `0.6@16384`
  true, `0.5@16383` true, NaN -> false, -inf -> false, +inf@0 -> true.
- **RNG-order counterexample:** stateful `rand_source` `[32767, 0]`, all-zero
  weights Random then `Condition_Random(Probability=1.0)` (or 0.5): original
  consumes `32767` in the failed Random and the condition sees `0` -> true;
  a validate-before-rand implementation sees `32767` -> roll 1.0 -> false.

### Owner WIP review

- **05:16Z snapshot (port24):** `recovered_vm.cpp ce48030c`, `hpp 3fe89759`,
  reference `2cd9e592`, verifier `d749d751`, dossier `f3a16376`, vectors
  `363627e9`. Owner verifier `--port-root work\port24`: PASS 13 / MISMATCH 0 /
  NOTE 1 exit 0; C++ `--filter=recovered` 43 tests 0 failed; Python
  `test_eventscript_vm_recovered` 15 OK. My independent counterexample on this
  snapshot exposed the P02C-07 rand-order bug: my appended C++ test
  `event_recovered_vm_agent26.random_failed_consumes_rand_order` failed
  (`vm.commands()[2].export_index` was 11 (Else) instead of 10 (Then) and
  `seq.empty()` failed); Python repro ended with `rand_left [0]` and events
  `0,2,5`.
- **05:22Z snapshot (port25):** `recovered_vm.cpp a01a4677` (49,456 B), `hpp
  cc291c9a`, reference `746c9894` (32,155 B), verifier `5989155d` (54,333 B),
  dossier `3c1541bb`, dossier md `3355bcab`, vectors `4669c708`, inputs
  `15983c4e`, `vm_recovered_vectors.py 792df50d`. Fixes confirmed:
  - P02C-07 order fixed in C++ and reference, new C++ test
    `event_recovered_vm_agent29.random_rng_consumption_order` and Python
    `test_random_rand_consumed_before_validation`; my independent Python repro
    ends `rand_left []` and enters export 4 (Then). Verifier P02C-07 adds
    order-position checks on both sources.
  - P02C-06 `jump_handler` now delegates to `relocate_jump_target`; verifier
    checks both functions. `jump_register` state/current/gen/sequence guards
    are all present (retracting my earlier chat claim).
  - P02C-05 verifier now checks float `wait_seconds`, all four wait fields,
    `exec_wait`/`wait_helper` and reference tokens; matches the original facts.
  - P02C-08 default depth changed 64 -> 8 in hpp, core handlers and reference,
    citing cooked `MaxNestedScriptDepth=8` from `analysis/metadata/engine.json`
    (agent-39's finding; I confirmed the value in the snapshot's engine.json).
    Verifier P02C-03/04/08/09 and 01/02/07b pass; those rows' semantics belong
    to other helpers.
  - Verifier run `python work\port25\tools\gameplay\verify_par02_c_vm_original_vs_port.py
    --port-root work\port25` -> **SUMMARY pass=12 mismatch=1 note=1
    verdict=MISMATCH** (exit 1). The only MISMATCH is `P02C-PORT-PIN`:
    `EXPECTED_PORT_FILES` still holds the previous snapshot's hashes and
    `PIN_COMMIT="PENDING"`; all 7 pinned paths differ (vm cpp pin `ce48030c`
    vs actual `a01a4677`, hpp `3fe89759` vs `cc291c9a`, dossier `f3a16376` vs
    `3c1541bb`, inputs `281e3f16` vs `15983c4e`, vm_recovered_vectors.py
    `38774075` vs `792df50d`, reference `2cd9e592` vs `746c9894`, vectors
    `363627e9` vs `4669c708`). This is expected until the owner commits and
    updates the pins; it is not a semantic mismatch.

### Residual items for the owner (non-blocking, truthfulness)

1. Update `EXPECTED_PORT_FILES` hashes and `PIN_COMMIT` after committing on
   `agent-24/fix04`, then run the verifier from the repo root (no `--port-root`)
   and paste the full output showing 0 MISMATCH and exit 0.
2. P02C-06: the relocation in `relocate_jump_target` is a documented host
   abstraction (`TargetPath {Section,Index}` -> `execution_order`), not the
   original 3144-byte FName/command-chain relocation. It is disclosed in the
   PASS text; an explicit NOTE row (e.g. `P02C-06b`) would make the residual
   visible in the row summary instead of only prose.
3. P02C-05: the host `wait_timer_manager_available` arm only sets
   `wait_callback_registered`; manager/timer scheduling (`0x144485d00`,
   `0x144485fc0`, `0x141161720`) is not modeled. The PASS wording
   "models ... manager+fallback" should not be read as native timer behavior;
   keep the abstraction explicit.
4. Pin cascade is incomplete in the 05:22Z snapshot:
   `tests/gameplay/test_p17_agent36_bcs_state_handlers.py` fails 2/8 —
   `test_catalog_classes_disjoint_from_agent39` expects dossier
   `f3a16376...` (actual `3c1541bb...`) and
   `test_probe_check_regenerates_byte_exact` reports stale manifest
   `analysis/gameplay/p17_agent36_bcs_state_handlers.json`. Agent-39 owns the
   cascade; re-run after regeneration.
5. Dossier drift still present in `3c1541bb`: the `CBS_Condition_Random`
   summary at `eventscript_vm_recovered.json` still says
   `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)`
   (stale double/strictness wording); the Random handler summary already has
   the corrected `rand()` order/float32 text.

## Changes

Committed on branch `agent-26/help-fix04` (base `origin/agent-2/p95`
`a520f1f1`), repository-only evidence, no game content:

- `reports/evidence/fix04/agent26/probe_wait_jump_random.py` — independent
  pefile+capstone probe (no game bytes embedded; reads the original exe from
  `C:\dgps4-cache\original`), verifies Wait/Jump/Random markers, import slots
  (`rand` IAT `0x1468f2e28`, `_finite` IAT `0x1468f2910`), constants
  (`0x146952cb4=0x38000100`, `0x146926338=0x3f800000`), function boundaries,
  and emulates float32 roll/selection/condition-counterexamples.
- `reports/evidence/fix04/agent26/probe_result.json` — machine-readable result
  of the probe run (`checks=23 pass=23 fail=0`).
- `reports/evidence/fix04/agent26/wait_jump_random_original_evidence.md` —
  VA tables, counterexamples, WIP review, snapshot verification ledger and
  corrections.
- `reports/helpers/fix04-agent-26.md` — this report.

I did not edit `src/story`, `tools/gameplay`, `tests`, `analysis`, `docs`,
`bin/**`, `board/tasks.json`, or other agents' reports (owner a24 is editing
source/tools; agent-39 owns the cascade). `work/` (snapshots `port24`,
`port25`, build worktree `wt24`, build dir `build24`, scratch disassembly) is
outside git and not committed.

## Verification

All commands run from `C:\dgps4-a26` unless noted; snapshot trees are
extracted copies of agent-24's repo tar under `work\`.

```text
# 1. Independent probe (original exe, 23 checks)
python repo\reports\evidence\fix04\agent26\probe_wait_jump_random.py --json repo\reports\evidence\fix04\agent26\probe_result.json
-> SUMMARY checks=23 pass=23 fail=0   EXIT=0

# 2. Owner verifier on 05:16Z snapshot
python work\port24\tools\gameplay\verify_par02_c_vm_original_vs_port.py --port-root work\port24
-> SUMMARY pass=13 mismatch=0 note=1 verdict=PASS   EXIT=0

# 3. Owner verifier on 05:22Z snapshot
python work\port25\tools\gameplay\verify_par02_c_vm_original_vs_port.py --port-root work\port25
-> SUMMARY pass=12 mismatch=1 note=1 verdict=MISMATCH   EXIT=1
   (only MISMATCH = P02C-PORT-PIN; 12 PASS incl. 01,02,03,04,05,06,07,07b,08,09,11,EXE; NOTE = P02C-10)

# 4. Rebuild 05:22Z snapshot into a fresh CMake/Ninja worktree (a520f1f1 + owner WIP src/tools/tests/analysis/docs)
cmake --build work\build24 --target dg_event_runtime_tests -j 8
   -> 145 targets built, linked work\build24\bin\dg_event_runtime_tests.exe
work\build24\bin\dg_event_runtime_tests.exe --filter=recovered
   -> [==========] 44 test(s) run, 0 failed   EXIT=0
work\build24\bin\dg_event_runtime_tests.exe
   -> [==========] 92 test(s) run, 0 failed   EXIT=0

# 5. My independent regressions
#    (a) 05:16Z snapshot + appended test event_recovered_vm_agent26.random_failed_consumes_rand_order:
#        [  FAILED  ] ... CHECK_EQ(vm.commands()[2].export_index, 10) failed: 11 != 10; CHECK failed: seq.empty()
#    (b) 05:22Z snapshot Python stateful rand_source [32767,0], all-zero Random then If(Condition_Random 1.0):
#        rand_left [] ; events command_enter 0, 2, 4 (Then branch)
#    (c) 05:22Z snapshot owner C++ test (in binary):
#        work\build24\bin\dg_event_runtime_tests.exe --filter=recovered -> includes random_rng_consumption_order PASS

# 6. Python tests/build/verify on 05:22Z snapshot
python work\port25\tools\gameplay\build_eventscript_vm_recovered.py --check
   -> OK analysis\gameplay\eventscript_vm_recovered.json bytes=2512820 sha256=3c1541bb...
      OK docs\gameplay\eventscript_vm_recovered.md bytes=219470 sha256=3355bcab...
      OK tests\vectors\eventscript_vm_vectors.json bytes=1032978 sha256=4669c708...
      summary: scripts=126 valid=PASS commands=173 conditions=53 vm_core=39 opcode_vectors=226 behavioral=48 vectors_total=481   EXIT=0
python work\port25\tools\gameplay\verify_eventscript_vm_recovered.py
   -> VERIFY PASS: 134/134 checks passed   EXIT=0
python work\port25\tests\gameplay\test_eventscript_vm_recovered.py
   -> Ran 17 tests ... OK   EXIT=0

# 7. Cascade status on 05:22Z snapshot (not my lane)
python work\port25\tests\gameplay\test_p17_agent36_bcs_state_handlers.py
   -> Ran 8 tests ... FAILED (failures=2): dossier sha f3a16376... != 3c1541bb...; manifest p17_agent36_bcs_state_handlers.json stale
```

Probe JSON hash and snapshot file hashes are listed in
`reports/evidence/fix04/agent26/wait_jump_random_original_evidence.md`.

### Round 2 verification - independent re-run on `agent-24/fix04` @ `4d9d91c5`

Owner pushed `agent-24/fix04` (`4d9d91c5` report/pin, `6621c112` fix commit,
base `a520f1f1`). I checked it out detached into
`C:\dgps4-a26\work\wt_a26_final` and baseline `a520f1f1` into
`C:\dgps4-a26\work\wt_a26_base` (both worktrees clean, zero modified files).
No owner source files were edited by me.

**Committed bytes = previously reviewed snapshot.** `git show` hashes at
`6621c112` (and unchanged at `4d9d91c5`):

| file | sha256 |
| --- | --- |
| `src/story/src/recovered_vm.cpp` | `a01a467737255254407e14d16f8a5efda6257abb0defa9b77ed221ba776cbba5` |
| `src/story/src/recovered_cbs_control.cpp` | `dcb0a4c1680166beea8d254b8c80924d88751293dd5cba00d9d1a76bc04caa88` |
| `src/story/include/dg/story/recovered_vm.hpp` | `cc291c9a6926c43a89ffbcd28b55e007868dfa6a949e8afa176a90016f89116b` |
| `analysis/gameplay/eventscript_vm_recovered.json` | `3c1541bbcb4b555e2755de47475e27247f31eaf1f52ce5ec9a5a277995c64b7d` |
| `analysis/gameplay/eventscript_vm_inputs.json` | `15983c4e02f2aab403fec9e1af4b5fa014fd8ab5e4667cd36a1aa7f1de81b1f4` |
| `tools/gameplay/vm_recovered_vectors.py` | `792df50d9ff07b8f3b367482dd598882e6f499f724b042b59a522e1f148a3165` |
| `tools/gameplay/eventscript_vm_reference.py` | `746c9894514b8f3c7b0a8f242bd033afa87704387f5cb6e2321d40521c5114c7` |
| `tests/vectors/eventscript_vm_vectors.json` | `4669c708d7307412b7b601bd8867426d651774a654a5ea5781f479cf7cf96481` |

**Original-vs-port verifier (positive + negative control).**

```
cd C:\dgps4-a26\work\wt_a26_final
python tools\gameplay\verify_par02_c_vm_original_vs_port.py
  -> exit 0; SUMMARY pass=13 mismatch=0 note=1 verdict=PASS
     (log work\a26_final_verify.txt, 7769 B, sha256 16298713a2ed8b1129dcc18a59050ed4ba25fb9af9e0559887e691009ab5c260)
  -> PASS P02C-PORT-PIN matches candidate 6621c112 (git HEAD 4d9d91c5), all 8 pinned files
  -> PASS P02C-01/02/03/04/05/06/07/07b/08/09/11; NOTE P02C-10-reachability
cd C:\dgps4-a26\work\wt_a26_final
python tools\gameplay\verify_par02_c_vm_original_vs_port.py --port-root C:\dgps4-a26\work\wt_a26_base
  -> exit 1; SUMMARY pass=3 mismatch=10 note=1 verdict=MISMATCH
     (log work\a26_negative_control_verify.txt, 5542 B, sha256 ab3dd0fa2471f20abcd4ef406bb373c0c9304c6ffb0dee0464f47da3382c0e3d)
  -> MISMATCH: P02C-PORT-PIN, 01, 02, 05, 06, 07, 07b, 08, 09, 11
```

The positive PASS is therefore discriminated by the baseline negative
control (same verifier, same exe, 10 MISMATCH on `a520f1f1`).

**Fresh build + C++ tests (host, MinGW g++ `C:/mingw64/bin/g++.exe`,
Release):** configured in `work\build_a26_final`; full `cmake --build -j 8`
exit 0 (508 steps, `work\build_a26_final_all.log`); `ctest --output-on-failure`
exit 0, **198/198 tests passed** in 44.31 s (`work\a26_final_ctest.txt`,
31002 B, sha256 db0580aaf1328011a492bb13159b7296bc42d16ed309d461df0a38c8f4ba7a7c).

```
work\build_a26_final\bin\dg_event_runtime_tests.exe                -> 92 tests, 0 failed
work\build_a26_final\bin\dg_event_runtime_tests.exe --filter=recovered -> 44 tests, 0 failed
work\build_a26_final\bin\dg_story_tests.exe                        -> 19 tests, 0 failed
work\build_a26_final\bin\dg_eventscript_harness.exe
  -> OK scripts=126 finished=126 faulted=0 events=3235 diagnostics=30
     commands=4835 unknown=0 records_sha256=c2fa2917d0c0f4ac6b281c29416605ded5705747b936c7081c4c4324cb5716ae
     suite_trace_hash=e696e05817b276ce
```

Logs: `work\a26_final_event_runtime_tests.txt` (sha256 fd55827b...),
`work\a26_final_event_runtime_recovered.txt` (5feda38a...),
`work\a26_final_story_tests.txt` (75978ad1...),
`work\a26_final_eventscript_harness.txt` (1744940 B, 47f0d58a...).

**Python suites and gates (run inside `work\wt_a26_final`, exit 0):**
71 tests OK (`work\a26_final_py_suites.txt`, sha256 bdbef8a7...):
17 `tests/gameplay/test_eventscript_vm_recovered.py` + 12
`tests/gameplay/test_eventscript_recovered_conformance.py` + 16
`tests/gameplay/test_eventscript_handler_contract.py` + 18
`tests/gameplay/test_p17_agent2_layout_closure.py` + 8
`tests/gameplay/test_p17_agent36_bcs_state_handlers.py` (previous residual #4:
now **8 OK**).

```
python tools\gameplay\build_eventscript_vm_recovered.py --check
  -> exit 0; OK dossier 3c1541bb..., docs 3355bcab..., vectors 4669c708...
     scripts=126 commands=173 conditions=53 vectors_total=481
     (work\a26_final_build_check.txt)
python tools\gameplay\verify_eventscript_vm_recovered.py
  -> exit 0; VERIFY PASS: 134/134 checks passed
     (work\a26_final_verify_recovered.txt, sha256 48c8fd1f...)
python tests\gameplay\p17_agent53_gate.py --build-dir C:\dgps4-a26\work\build_a26_final
  -> exit 0; 21 checks: 20 PASS, 0 FAIL, 0 SKIP, 1 WARN -> PASS
     (WARN = pre-existing 4 stale generic BP entries in command_table.cpp, unchanged by fix04;
      work\a26_final_p17_agent53_gate.txt, sha256 dc93eb59...)
```

**My independent probe re-run:**

```
python repo\reports\evidence\fix04\agent26\probe_wait_jump_random.py --json work\a26_probe_round2.json
  -> exit 0; SUMMARY checks=23 pass=23 fail=0
  -> output sha256 6118587280329ac4c1d4f262c16d8e0f0790be96368787ed10d6e934d5cbf0c4
     (6517 B), byte-identical to committed probe_result.json (diff_lines=0)
```

**Verifier quality spot-check (not a rubber stamp).** Read
`tools/gameplay/verify_par02_c_vm_original_vs_port.py` (1324 lines): it reads
raw exe bytes via pefile/capstone (`disasm(0x14448E6B0, 884)`, constants
`0x146952CB4`/`0x146926338`, import slots `rand`/`_finite`, function start
boundaries, xref/string checks at `0x14756c4a0`/`0x14756c360`), extracts and
comment-strips candidate C++ bodies before checking required constructs, and
recomputes file hashes against `PIN_COMMIT`; it does not merely grep a
hand-written PASS table. I also read `wait_helper` in
`src/story/src/recovered_vm.cpp` (manager path sets callback registration,
null-manager path clamps delay and allocates timer/fallback), `exec_random` /
`rand_roll_unit`, `jump_register`, `jump_handler`, `relocate_jump_target`, and
`switch_case_match`/`cond_array`; they match the exe facts recorded in
Findings.

**Residual status after round 2:**

- P02C-PORT-PIN / 8 file hashes: **FIXED** (`6621c112`, HEAD `4d9d91c5`).
- `test_p17_agent36_bcs_state_handlers.py` stale dossier/manifest: **FIXED**
  (8 tests OK).
- `CBS_Condition_Random` dossier summary double/strictness wording: **FIXED**.
  In UTF-8, `eventscript_vm_recovered.json` and `eventscript_vm_inputs.json`
  now say `CBS Condition Random: (rand() & 0x7fff) * 3.051851e-05 <
  clamp(*(float*)(cmd+0x38), 0, 1); returns bool.` (single strict float32
  comparison), consistent with P02C-07b PASS and the vectors.
- P02C-06b host `TargetPath` FName relocation (`relocate_jump_target`): still
  disclosed inside the PASS P02C-06 detail and owner report rather than a
  separate NOTE row; disclosed host abstraction, non-blocking, must not be
  read as original-faithful FName relocation.
- P02C-05 timer-manager scheduling: `wait_timer_manager_available=true` path
  models manager availability/callback registration only (timer allocation
  0x28/callback 0x144486cf0 modeled on the null-manager fallback path);
  disclosed host abstraction, non-blocking.
- P02C-10 production wiring: explicit **NOTE** row; `RecoveredVm` is still
  referenced only under `src/story` + tests, production paths still instantiate
  legacy `ScriptVm`. `RecoveredVm` is the host conformance oracle for fix04;
  switching production `runtime_engine`/`runtime_adapter` to it is a separate
  wiring task and **must not be claimed done** from fix04 alone.

## Handoff / Next steps

- **Round 2 closed the prior handoff items:** `agent-24/fix04` is pushed
  (`4d9d91c5` / `6621c112`), pins updated to `6621c112`, agent-36 manifest
  regenerated (8 OK), dossier `CBS_Condition_Random` summary fixed, verifier
  and tests independently re-run with positive PASS and baseline
  MISMATCH negative control. Fix04 is verified as delivered on the host side.
- **Follow-up (not part of fix04, do not claim done):** wire production
  `runtime_engine`/`runtime_adapter` off legacy `ScriptVm` onto `RecoveredVm`
  (P02C-10 NOTE); needs the full event/save host bridge and a new parity run.
  Keep the P02C-06b host `TargetPath` relocation and P02C-05 timer-manager
  abstraction disclosed in the owner report / docs; optionally split them
  into dedicated NOTE rows in a later verifier revision.
- **Reproduce this verification:** use detached worktrees
  `work\wt_a26_final` (4d9d91c5) / `work\wt_a26_base` (a520f1f1), fresh build
  `work\build_a26_final`; commands and log hashes are in "Round 2
  verification" above. Nothing in fix04 is blocked on agent-26.
