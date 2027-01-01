# fix12b — agent-58 F5 evidence index (helper round 1)

Verification target: `fix12b` base `c73d1677c4c6c4899ca7c4a5e1b8a4956802057c` (`agent-20/fix12`).
`origin/agent-13/fix12b` was not pushed at verification time (checked 2027-01-01T10:05Z).
Machine-readable provenance: `provenance.json`.

## Files

| File | What it is |
| --- | --- |
| `original_kismet_lifecycle_evidence.json` | Independently regenerated original Kismet evidence (114635 B, sha256 `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`), byte-identical to `origin/agent-23/help-fix12:reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`. Regenerated on agent-32 from `C:\dgps4-cache\original` with `extract_original_kismet_evidence.py` (9 original assets, 142 pinned statements, 23 function entries verified). |
| `f5_evidence_audit.json`, `f5_evidence_audit_stdout.txt` | `tools/gameplay/fix12_f5_evidence_audit.py --json ...` output on c73d1677: **154/154 PASS** (wb_gameover_bytecode_lift 66/66, gameover_kismet_agent23 49/49, candidate_implementation 33/33, candidate_tests 6/6). |
| `probe_c73d1677.json` | agent-23 lifecycle probe v2 (`b1dd7501`) run against a fresh Release build of c73d1677: **61/61 PASS** overall; `f5_gameover` 8/8, `f7_ending_01` 6/6, `f1_f7_bustboth_t27` 11/11, `f2_bustbartender_t26` 18/18, `f2_bustbartender_t26_fam_already_won` 18/18. |
| `session_tests_c73d1677.txt` | `dg_gameplay_session_tests.exe` on clean c73d1677: 48/50 tests, 12 failed checks (all stale 576/32/3a80607ffc002bcb pins; 6/6 `fix12_f5_*` pass). |
| `ctest_c73d1677.txt` | Full `ctest -j 4`: 195/201 passed; 6 failed tests (137, 185, 186, 190, 199, 200), 19 unique failing checks, all stale pins (576 entries/32 ticks/`3a80607ffc002bcb`, seed12345 `4e4b5d9d06901372`, playthrough 748/746). |
| `trace_full_round_c73d1677.txt` | `dg_gameplay_session_trace.exe full_round`: 597 rows, 153 ticks, hash `d4693f732f73531a`; GameOver rows 572–597 (26 rows). |
| `trace_seed12345_c73d1677.txt` | `dg_gameplay_session_trace.exe full_round --seed 12345`: 597 rows, 153 ticks, hash `d0bde3b8aeb579cc`. |
| `playthrough_c73d1677.txt` | `dg_playthrough.exe`: ok=1 records=769 body_records=767 final_tick=2795 final_screen=load, `trace.jsonl` 106311 B sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`. |
| `a21_tests_on_c73d1677_without_fix.txt` / `a21_tests_with_pause_fix_applied.txt` | Intermediate a21 pause-seam experiment: a21's 2 tests (`script_failure_runs_shared_completion_once`, `deferred_completion_pause_window`) applied to unmodified c73d1677 vs with the 5-line `started_tick` reset. Both: 50/52 tests, 12 failed checks; the two files are byte-identical (sha256 `9d2ab271...`). |
| `a21_final_tests_only_without_source_fix.txt` | a21 final branch (`029976d6`) tests applied to unmodified c73d1677: 49/53, 16 failed checks — `missing_script_runs_on_failed_shared_completion` and `script_failure_runs_shared_completion_once` fail on `script_failed`/`script_aborted` trace lines; `deferred_completion_pause_window` still passes. |
| `a21_final_delta_applied_session_tests.txt` | a21 final delta (source + tests) applied to c73d1677: 51/53, 12 failed checks — all 9 `fix12_f5_gameover_*` tests pass, same stale-pin failures only. |
| `a21_final_delta_applied_trace_full_round.txt` | Same delta, `full_round`: 597 rows / 153 ticks / hash `d4693f732f73531a` (unchanged, identical sha256 to clean trace). |

## Key commands (run from `C:\dgps4-a58\repo` on agent-58)

```powershell
python tools\gameplay\fix12_f5_evidence_audit.py --json reports\evidence\fix12b\agent-58\f5_evidence_audit.json
powershell -NoProfile -ExecutionPolicy Bypass -File C:\dgps4-a58\work\a58_probe\run_probe.ps1 `
  -BuildDir C:\dgps4-a58\work\a58_fix12b_build -CandidateRoot C:\dgps4-a58\repo `
  -OutJson C:\dgps4-a58\repo\reports\evidence\fix12b\agent-58\probe_c73d1677.json `
  -WorkDir C:\dgps4-a58\work\a58_probe_run
ctest --test-dir C:\dgps4-a58\work\a58_fix12b_build --output-on-failure -j 4
C:\dgps4-a58\work\a58_fix12b_build\bin\dg_gameplay_session_tests.exe
C:\dgps4-a58\work\a58_fix12b_build\bin\dg_gameplay_session_trace.exe full_round
C:\dgps4-a58\work\a58_fix12b_build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
C:\dgps4-a58\work\a58_fix12b_build\bin\dg_playthrough.exe --repo-root C:\dgps4-a58\repo --out C:\dgps4-a58\work\a58_playthrough_c73d1677 --trace C:\dgps4-a58\work\a58_playthrough_c73d1677\trace.jsonl --summary C:\dgps4-a58\work\a58_playthrough_c73d1677\summary.json
```

Build: `cmake -S repo -B work\a58_fix12b_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` then `ninja -C work\a58_fix12b_build -j 4` (667 steps, rc 0, 122 exes).

---

# Round 2 — exact-head re-verification of `origin/agent-13/fix12b`

Verified owner final head: `2d999c83975e515d1347e8ab9c3c07e83e239575`
(`c73d1677 -> 15b513af -> 40c8da8b -> 1ea063f7 -> e3bfee98 -> 2d999c83`), merged into
`agent-58/help-fix12b` at merge commit `aab05d07` (helper duplicate-removal commit
`d888daf5`). `git diff --stat 2d999c83 HEAD -- src tests tools analysis docs CMakeLists.txt
CMakePresets.json` is empty; all differences vs owner are agent-58 helper report/evidence.
Machine-readable details: `provenance.json` → `round_2_exact_head`.
Files below are in `exact_head_2d999c83/`.

## Files

| File | What it is |
| --- | --- |
| `compile_error_duplicate_dg_test_exact_head.txt` | Raw g++ 15.2.0 output (rc=1, 2756 B) compiling the unmodified `40c8da8b` `tests/gameplay/test_story_script_runner.cpp`: `redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'` (lines 559 & 604). **BLOCKER on `40c8da8b`**; fixed by owner in `1ea063f7` (helper also removed the same duplicate block in `d888daf5`). |
| `build_summary_exact_head.txt`, `cmake_configure_exact_head.txt`, `build_noop_exact_head.txt` | Fresh Release configure (rc=0) and full build of `40c8da8b` + duplicate removed (= C++ tree of `2d999c83`): 730-line log, 667 progress lines `[0/2]`..`[666/667]`, 0 error lines, clean compile of `test_story_script_runner.cpp.obj`; after merging `2d999c83` `cmake --build` reports `ninja: no work to do.` rc=0. |
| `ctest_exact_head.txt` | `ctest --output-on-failure -j 4` on merged final tree: **201/201 passed**, rc=0, 26.26 s. |
| `targeted_tests_exact_head.txt` | `dg_gameplay_session_tests` **53/53** (9 `fix12_f5_gameover_*` RUN+OK, 4 `fix12_bust_player_*` RUN+OK), `dg_scoring_tests` **18/18**, `dg_playthrough_tests` 2/2, `dg_ps4_runtime_engine_tests` PASS, `dg_ps4_runtime_real_flow_tests` PASS (`round_hash=d4693f732f73531a`), `dg_fix12_agent51_overkill_bridge_tests` PASS. |
| `probe_exact_head.json`, `probe_exact_head_stdout.txt` | Lifecycle probe v2 against fresh build: **61/61** (`f5_gameover` 8/8), JSON 31950 B sha256 `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711` = owner's `lifecycle_probe_v2_fix12b.json`. |
| `f5_evidence_audit_exact_head.json` | `fix12_f5_evidence_audit.py`: **154/154 PASS** (66/66, 49/49, 33/33, 6/6), 1982 B sha256 `01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537` = owner's `f5_evidence_audit_fix12b.json`. |
| `duplicate_guard_final.json` | Owner's `tools/gameplay/check_duplicate_dg_tests.py`: `files_scanned=140 total_tests=435 distinct_names=435 duplicates=0`, `RESULT PASS` exit 0. |
| `fresh_original_evidence_regen.txt` | This RDP's own `C:\dgps4-cache\original` (exe sha256 `9c657b78...`) regeneration: state_probe 9 assets sha256 `c264f49a...`, gauge `d696a941...`; agent-23 compact Kismet 114635 B `b6fbd56c...` byte-identical; a21 F3/F4 builder 41/41 parsed identical; F5 builder 67/67 (only field diff: a21's stale `compact_evidence_sha256` `d9a11519...` vs actual `b6fbd56c...`); a54 CFG 27/27+20/20 digest `791a876c...` output sha256 `13541e09...` identical to committed. |
| `original_exe_review_disasm.txt` | Capstone 5.0.7 disassembly from the original shipping exe confirming a44 scoring old==new (`0x144e03bd0` / `0x144e03bf0` / raw builder `0x144e03c10`) and a45 per-widget `SetLevelUpOnly` (`0x144e65f50`, `ShowGrowthScreen 0x144d86f30` dl=0 → `[cmd+0xa8]`, `ShowLevelUp 0x144d890b0` dl=1 → `[cmd+0xa0]`). |
| `pins_and_review_notes.md` | Static review notes: duplicate-test blocker, docs `bar_round` row stale pin on `40c8da8b` (fixed in `e3bfee98`; refreshed numbers re-derived and match), a21 compact-hash provenance nit, a44/a45 disasm confirmations and corrected `growth_is_level_up_only` interpretation (NOT a wiring gap; do not wire `ShowLevelUp`). |
| `trace_full_round_exact_head.txt`, `trace_seed12345_exact_head.txt` | LF-normalized fresh trace outputs: `full_round` 597 rows/153 ticks/hash `d4693f732f73531a`, 37533 B sha256 `162868c6...` identical to committed `analysis/gameplay/r15_full_round_trace.txt`; `--seed 12345` 597/153/`d0bde3b8aeb579cc`, 37533 B sha256 `31bed1b2...`. |
| `playthrough_exact_head.txt`, `p20_checks_exact_head.txt` | Playthrough: ok=1 records=769 body=767 final_tick=2795 final_screen=load trace 106311 B sha256 `a419bbc5...`. Trace validate PASS, check-golden PASS, golden regen 2624 B sha256 `034fd86c...` = committed; agent47 79/79; reference flow 817 records/146282 B/`6c347350...`/63 checks, evidence JSON sha256 `c9d81fa4...` = committed; agent9 10/10; agent31 acceptance PASS 2 runs identical traces. |
| `python_parity_unittests_exact_head.txt` | `DG_P20_21_BUILD_DIR=work\build_a58_exact`: `test_p20*.py` 150 OK (skipped=1 live-harness gate), `test_fix12*.py` 28 OK 0 skipped (two original-exe tests ran locally), `test_fix12_agent54*.py` 9 OK. |

## Key commands (run from `C:\dgps4-a58\repo` on agent-58)

```powershell
cmake -S repo -B work\build_a58_exact -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build_a58_exact -j 4
ctest --test-dir work\build_a58_exact --output-on-failure -j 4
work\build_a58_exact\bin\dg_gameplay_session_tests.exe
work\build_a58_exact\bin\dg_scoring_tests.exe
work\build_a58_exact\bin\dg_gameplay_session_trace.exe full_round
work\build_a58_exact\bin\dg_gameplay_session_trace.exe full_round --seed 12345
work\build_a58_exact\bin\dg_playthrough.exe --repo-root . --out ... --trace ...\trace.jsonl --summary ...\summary.json
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a58\work\build_a58_exact -CandidateRoot C:\dgps4-a58\repo -OutJson ... -WorkDir C:\dgps4-a58\work\probe-fix12b
python tools\gameplay\fix12_f5_evidence_audit.py --repo-root . --json ...
python tools\gameplay\check_duplicate_dg_tests.py
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a58\work\build_a58_exact ...
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --work-dir ...
python tools\parity\p20_agent31_acceptance.py run --runner-cmd "...dg_playthrough.exe --repo-root {repo} --out {out} --trace {out}/trace.jsonl --summary {out}/summary.json" --runs 2 --out ...
```
