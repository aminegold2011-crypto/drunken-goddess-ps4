# fix12 helper agent-55 evidence index

All runs on Windows RDP `C:\dgps4-a55`, patched tree `C:\dgps4-a55\work\wt-a55-owner`
(base `e4803e4d` + agent-55 patch), build dir `C:\dgps4-a55\work\build-a55-owner`
(Ninja Release, MinGW g++ 15.2.0, CMake 4.5.0), unless noted.

`<orig>` = `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B).
`<build>` = `C:\dgps4-a55\work\build-a55-owner`.

## Original-exe evidence

- `original_exe_disasm_probe_a55.py`, `original_exe_disasm_windows_a55.txt` -
  independent Capstone disassembly of the original Shipping exe run on agent-54.
  Anchors: `RestartMainGame 0x144df5ed0` (actor slot loop `{+0xb0,+0xb8}`,
  `mov byte ptr [rax+0x120], 0 @0x144df5f36`, `call 0x144dab010(status,0,0)
  @0x144df5f49`), `IsFamOverkill 0x144df26b0`, `CalcVictoryCoinReward` call
  `0x144ded350`, `ResetProgressForNewGame` early-return branches, Challenge tail
  `0x144e0a8a`, `AchieveEnding` dedup `0x144e051a0`.

## Pre-patch baseline on clean `e4803e4d` (`C:\dgps4-a55\work\wt-a55-base`)

- `a1_prepatch.json` - `python C:\dgps4-a55\work\a55_a1_audit_tool.py --repo . --exe <orig> --json`
  -> 31 checks, 23 passed, 8 failed (rc 1).
- `compile_story_check_prepatch.txt` - `python tools\assets\compile_story.py --check --json`
  -> rc 1, ok=false, bundle 1292aaaa.../index b90cff5c... mismatch vs committed.
- `duplicate_prepatch.txt` - `python tools\gameplay\check_duplicate_dg_tests.py`
  -> 144 files / 466 tests / 0 duplicates PASS.

## Post-patch checks (same commands as owner report)

- `a1_postpatch.json` (= `a1.json`) - `python tools\gameplay\fix12a_agent1_restart_reset_audit.py --repo . --exe <orig> --json`
  -> 38/38 passed, 0 failed (rc 0).
- `compile_story_check_postpatch.txt` (= `compile_story_check.txt`) -
  `python tools\assets\compile_story.py --check --json` -> rc 0,
  `schema_eol_equivalent=true`, `schema_eol_variant=lf->crlf`, bundle 07185bc0...,
  index b587603b..., mismatches [].
- `compile_story_eol_tests.txt` - `python tests\assets\test_compile_story_eol_check.py`
  -> Ran 4 tests, OK (rc 0).
- `ninja_incremental_final.txt` - `ninja -C <build> -j 4` -> rc 0, 24 steps
  (rebuilt gameplay session + dependents after the actor-reset edit).
- `ctest.txt` - `ctest --test-dir <build> --output-on-failure -j 4`
  -> 100% tests passed out of 206 (rc 0).
- `session_tests.txt` - `<build>\bin\dg_gameplay_session_tests.exe`
  -> Summary: 72/72 tests passed, 0 failed checks (owner 71/71 + new a1 test).
- `pin_audit.txt` - `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <build>`
  -> verdict=PASS, pins 54 checked, 0 stale/missing; r15 20261229 598/153
  `84d8b725fc947348`; r15 12345 598/153 `e8295db5d337a882`; p20 770/768/106429 B
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` x2.
- `par03_boundary.json/.txt` - `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness <build>\bin\dg_p16_agent5_scoring_conformance.exe --out ...`
  -> vectors=171 checks=178 boundary=171/171 defect_probes_fixed=7/7 open=0 BOUNDARY_PASS.
- `par03_exe.json/.txt` - `python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...`
  -> checks=216 passed=216 failed=0 verdict=PASS.
- `p07.txt` - `python tools\gameplay\p07_validate.py --exe <orig>`
  -> data 5/5, vectors 476/476 units=30, dossier 30/30, constants 111/111,
  exe 88/88 + data_checks 14/14, OVERALL PASS.
- `p16_a43_conformance.json/.txt` - `python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness <build>\bin\dg_p16_agent5_scoring_conformance.exe --out ... --vectors-out <temp outside repo, deleted>`
  -> probe MATCH 197, 198 vectors, 5 register residuals, 0 mismatches.
- `p20_trace_validate.txt`, `p20_check_golden.txt`, `p20_run_parity_validate.txt` -
  `p20_trace_tool.py validate|check-golden`, `run_parity.py validate`
  -> PASS sha `a079ce1b...` 770 records 106,429 B; VALID 12 screens.
- `p20_dg_playthrough_run1.txt`, `p20_dg_playthrough_run2.txt`, `p20_determinism.txt` -
  `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` x2 and
  `p20_trace_tool.py determinism --trace run1 --trace run2 --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  -> ok=1 records=770 body=768 final_tick=2795 final_screen=load sha `a079ce1b...`;
  determinism runs=3 identical=true.
- `p20_agent31_full_run_acceptance.json`, `p20_agent31_acceptance.txt` -
  `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '<json argv>' --runs 2 --out ... --json`
  -> pass=true; checks runs_completed/determinism/acceptance_all_runs true;
  identical sha `a079ce1b...` x2.
- `p20_agent9_host_integration.json/.txt` -
  `python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe <build>\bin\dg_playthrough.exe --boot-harness-exe <build>\bin\dg_boot_harness_cli.exe --work-dir ... --out ... --build-dir <build>`
  -> PASS checks=10 failed=[] skipped=[] gaps=[] sha `a079ce1b...` 770 records.
- `p20_agent47_scoring_flow_audit.json/.txt` -
  `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out ...`
  -> checks passed 79/79 RESULT: PASS.
- `p20_agent35_acceptance_audit.json/.txt` -
  `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary <build>\bin\dg_playthrough.exe --out ... --json --work-dir ...`
  -> verdict PASS with 8 documented gaps in JSON (see truth_audit_a55.json).
- `p20_agent21_reference_flow.txt`, `p20_agent21_reference_flow_evidence.json` -
  `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir <build> --work-dir ... --output ... --evidence ... --cxx C:/mingw64/bin/c++.exe`
  -> records=818 bytes=146463 sha `e11f4bbe...` runs=2 deterministic=true checks 63 passed.
- `p20_av_cue_table_check.txt` - `python tools\parity\p20_build_av_cue_table.py --repo . --check`
  -> OK sha256=5c38fa85... bytes=25213.
- `unittest_parity.txt` - `python -m unittest discover -s tests\parity -p "test_*.py"`
  -> Ran 410 tests in 394.184s, OK (skipped=4), rc 0.
- `a16.json` (40/0), `a28.json/.txt` (45/45), `a52.json/.txt` (42/42),
  `a53.json/.txt` (36/36), `a56.json` (26/26), `a57_event.json/.txt` (7/7),
  `a57_branch.json/.txt` (17/17), `a57_exe.json/.txt` (8/8),
  `a6_coin.json/.txt` (93/93), `a6_retry.json/.txt` (retry save-state probe PASS:
  byte 100/100, call 17/17, jmp 2/2, model 23/23), `a49.json/.txt` (72/72),
  `a9_save_load_full.json/.txt` (26/26), `a9_static.json` (22/23 skip-exe),
  `a19.json/.txt` (7/7, trace hash 84d8b725fc947348), `a37.json/.txt` (59/59),
  `condition.json/.txt` (11/11 offline + 7/7 exe), `script_spec.json/.txt`
  (81 script checks + 7 exe checks), `a54_cfg.json/.md` (witnesses 27/27,
  invariants 20/20, digest 791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c).
- `lifecycle_probe_final.json/.txt` -
  `powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir <build> -CandidateRoot . -OutJson ...`
  -> checks=61 passed=61 failed=0.
- `duplicate.txt` - `python tools\gameplay\check_duplicate_dg_tests.py`
  -> 144 files / 467 tests / 0 duplicates PASS.
- `placeholder_scan_prepatch.txt`, `placeholder_scan_postpatch.txt`, `placeholder_scan.txt` -
  `python tools\qa\placeholder_scan.py --root . --gate --summary-only`
  -> rc 1, FAIL, identical pre/post patch: baseline 554 findings, current 543
  across 669 files, new 58, stale 69, config matched, suppressed benign 136
  (pre-existing baseline drift; see truth_audit_a55.json).
- `wave5.json`, `wave5.txt` - `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...`
  -> PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=300.
- `truth_audit_a55.json` - hand-assembled truth-audit summary from the captured
  outputs above (owner claim reproduction, confirmed gaps, placeholder gates,
  omissions, blocked residuals).
