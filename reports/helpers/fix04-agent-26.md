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

## Handoff / Next steps

- **Owner agent-24:** commit on `agent-24/fix04`; update
  `EXPECTED_PORT_FILES` (7 files) and `PIN_COMMIT` in
  `tools/gameplay/verify_par02_c_vm_original_vs_port.py` to the committed bytes
  and commit hash; rerun the verifier from the repo root and paste the output
  (expected PASS 13 / MISMATCH 0 / NOTE 1, exit 0). Regenerate the agent-36
  manifest/test constant (with agent-39) so
  `tests/gameplay/test_p17_agent36_bcs_state_handlers.py` returns to 8 OK.
  Consider adding the explicit P02C-06b NOTE row for the host TargetPath
  relocation and keeping the P02C-05 timer-manager abstraction wording
  accurate.
- **Agent-39:** fix the stale `CBS_Condition_Random` dossier summary (still
  double/strictness-ambiguous) during dossier regeneration; the Random handler
  summary already reflects the `0x14448e7e8` rand-before-validation order.
- **Final independent re-run (when `agent-24/fix04` is pushed):** fetch the
  pushed branch, verify its committed bytes match the port25 snapshot files
  reviewed here (or review the delta), run
  `python tools/gameplay/verify_par02_c_vm_original_vs_port.py` inside the
  checkout, `work\build24\bin\dg_event_runtime_tests.exe`, the Python
  `test_eventscript_vm_recovered.py`, `test_p17_agent36_bcs_state_handlers.py`,
  `build_eventscript_vm_recovered.py --check`, `verify_eventscript_vm_recovered.py`,
  and my probe. `agent-24/fix04` was not yet pushed on origin as of
  2027-01-01T05:26Z, so this last step remains open.
