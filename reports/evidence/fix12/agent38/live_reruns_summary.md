# fix12c helper agent-38 — live original-exe rerun summary

Host: `C:\dgps4-a38` (Windows, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10, capstone 5.0.7, pefile 2024.8.26).

Original exe (`C:\dgps4-cache\original` restored via `python bin\ps4-fetch.py ensure`):

- path: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- size: 151,393,064 B
- sha256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- image_base: `0x140000000`

Tree: owner `origin/agent-22/fix12c` @ `04cb1fcf` + helper commits
`8958243e` (cherry-pick of a6 `6b9596ee` retry-save state machine) and
`0ab15d04` (witness-ledger CLI hardening + tests).

## 1. F6 reader probe (a22 tool, live exe)

```
python repo\tools\parity\fix12_agent22_retry_open_level_options.py --exe <exe> --out work\a38_f6_reader_probe2
```

Observed: `VERDICT: PASS`; byte_checks 65/65, call_checks 10/10, lea_checks 2/2,
truth-table counts `{"From=NewGame?": 17, "From=Continue?": 4, "": 11}`,
U16 vector crosscheck 10/10, capstone 5.0.7 disassembly (thunk `0x144d208e0`
36 insns, impl `0x144e65a70` 109 insns, `ChallengeCheck` `0x144e0c370`
17 insns, `ShippingDemoFlag` `0x144480680` 2 insns).

JSON diff vs committed `reports/evidence/fix12/agent22/retry_open_level_options_probe.json`:
only `u16_vector_crosscheck.path` (this host's repo path vs `C:\dgps4-a22\...`).
Committed copy: `live_f6_reader_probe/retry_open_level_options_probe.json`
(+ `retry_open_level_options_disasm.txt`).

## 2. Producer-side writer probe (a40 tool, live exe)

```
python repo\tools\parity\fix12_agent40_retry_writers_probe.py --repo repo --exe <exe> --check repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --json-out work\a38_writers_probe_live2.json --disasm-out work\a38_writers_probe_live_disasm2.txt
```

Observed: `CHECK PASS`; named_entries 7/7, byte_anchors 115/115,
call_checks 19/19, pdata_chunks 9/9, xrefs 10/10, writer_scan
`CHECKED` (10/10 funcs), writer_sites 35, decoys 15, outcome_rows 16,
outcome_counts `{"": 8, "From=NewGame?": 6, "From=Continue?": 2}`,
`problems=[]`, `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`
(matches committed reference).

`python -m unittest tests.parity.test_fix12_agent40_retry_writers_probe -v`
(from `repo`): 10 tests, OK.

## 3. Scoring validator `p07_validate.py --exe` (live exe)

Observed (`live_p07_validate.txt`):

```
[data]     hashes 5/5 PASS
[vectors]  414/414 PASS units=30
[dossier]  items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS
[constants] 111/111 PASS
[exe]      sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
OVERALL PASS
```

## 4. a6 retry-save probe (live exe, after cherry-pick)

```
python repo\tools\parity\fix12_agent6_retry_state_probe.py --exe <exe> --out work\a38_agent6_retry_state_probe_live.json
```

Observed: `VERDICT: PASS`; byte_checks 100/100, call_checks 17/17,
jmp_checks 2/2, model_cases 23/23, bundle_commands_ok True.
JSON diff vs committed `reports/evidence/fix12/agent6/retry_save_state_probe.json`:
only `bundle_commands.path` (this host repo path vs `C:\dgps4-a6\...`).
Committed copy: `live_agent6_retry_save_probe/retry_save_state_probe.json`.

## 5. Witness ledger (fresh 57-test session output, live)

- `dg_gameplay_session_tests.exe` direct output after a6 cherry-pick:
  6302 B, `Summary: 57/57 tests passed, 0 failed checks`, witness line
  `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`
  (`f6_witness_ctest_live.txt`, sha256
  `c751bb826d477d53c39d5ab3d873295ae542e5448ff67e883467a7407c3268b5`).
- `python repo\tools\parity\fix12_agent22c_retry_witness_ledger.py --ctest-output reports/evidence/fix12/agent38/f6_witness_ctest_live.txt --out reports/evidence/fix12/agent38/f6_witness_ledger_live.json --out-text reports/evidence/fix12/agent38/f6_witness_ledger_live.txt`:
  `verdict: PASS`, `problems: []`, cpp witness `checked=True`, a22 probe ok,
  a40 probe ok.

## 6. Full ctest + build

- Build: `cmake -S repo -B work\fix12c_a38_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`
  then `cmake --build work\fix12c_a38_build -j 8` -> exit 0.
- `ctest --test-dir work\fix12c_a38_build --output-on-failure -j 8`:
  **100% tests passed, 0 tests failed out of 201** (31.56 s,
  `ctest_full_after_a6.txt`).
- `dg_gameplay_session_tests.exe`: **57/57** (owner head was 51/51; a6 adds 6
  tests).

## 7. p20 helper suite (live host build)

- `p20_agent47_scoring_flow_audit.py --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl`
  -> `checks passed: 79/79`, `RESULT: PASS`.
- `p20_agent31_acceptance.py check --trace ... --json --out ...` -> exit 0,
  `pass=true`, 9/9 checks ok.
- `p20_agent31_acceptance.py golden --trace ... --out work\a38_p20_agent31_golden.json`
  then `check-golden --trace ... --golden work\a38_p20_agent31_golden.json`
  -> exit 0.
- `p20_agent9_host_integration_check.py --repo repo --playthrough-exe work\fix12c_a38_build\bin\dg_playthrough.exe --boot-harness-exe work\fix12c_a38_build\bin\dg_boot_harness_cli.exe --work-dir work\a38_p20_agent9_work --out work\a38_p20_agent9_live.json --build-dir work\fix12c_a38_build`
  -> `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12 records=769`.
- `p20_agent21_reference_flow\run_reference_flow.py --repo-root repo --build-dir work\fix12c_a38_build --work-dir work\a38_p20_ref_work --output work\a38_p20_ref_trace.jsonl --evidence work\a38_p20_ref_evidence.json --runs 2 --quiet`
  -> exit 0; oracle 63/63 checks, `deterministic=true`, 817 records,
  146,282 B, sha256 `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`
  for both runs.
- Python parity unittests (6 modules incl. new ledger tests):
  `Ran 91 tests ... OK (skipped=2)`.

## 8. Pins on this tree (unchanged after a6 cherry-pick)

- `analysis/gameplay/r15_full_round_trace.txt`: 37,533 B, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`.
- r15 trace hash from p20/a9/a21 stage: `a6ce4727d645f155`, 597 entries / 153
  ticks.
- `analysis/parity/p20_full_playthrough.trace.jsonl`: 106,311 B, sha256
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`.
- `analysis/parity/p20_trace_golden.json`: sha256
  `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`.

## 9. Static spot checks (own capstone disasm, see disasm_spotchecks.txt)

- `ChallengeCheck` `0x144e0c370`: `call 0x144480680` (ShippingDemoFlag);
  if nonzero -> `al=0`; `cmp byte [rbx+0x3f0], 1; jne -> al=0`; else `al=1`.
  Matches `challenge_check` (`(flag & 0xFF) == 1`, demo bypass) and owner's
  precedence.
- `ResetProgressForNewGame` `0x144e106f0`: demo false and `byte[+0x3f0]==1`
  -> tail jmp `0x144e0e970` (challenge path); else `byte[+0x418]` or
  `byte[+0x419]` nonzero -> `0x144e1152d` (returns 0); pending token
  `dword[+0x1b0]` nonzero -> clears word `[+0x1b6]`, byte `[+0x1b8]`,
  qword `[+0x1c8]`, dword `[+0x1b0]`, calls `0x144e0e090`, returns 1.
  Matches a6 model branch claims.
- Reset path `0x144e10cb7..0x144e11204`: saves level `+0x24c`, xp `+0x250`,
  difficulty `+0x254`; restores difficulty, clamps xp `max(0, saved)`,
  GetMaxPlayerLevel `0x144e0b670`, effective difficulty final-level Hard
  override (`rule+0x120 > 1 && [this+0x19c]==rule+0x120` -> 1), calls
  `0x144e0ad70` and `0x144e07fb0`, clamp `[1, max_level]`, GetLevelRow
  `0x144e0b130`, ApplyLevelRow `0x144e05e50`. Matches
  `MemoryProgressService::reset_recovered_progress_baseline()`.
