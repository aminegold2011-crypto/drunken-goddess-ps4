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
