# fix12b — agent-44 helper verification (F5 scoring old==new + GameOver lifecycle)

## Summary

Independent helper verification round 1 on owner agent-13's pushed head
`origin/agent-13/fix12b @ 40c8da8bf3f1548e02076b4cd139afc46f1b2d5f`
(`c73d1677` + `15b513af` + `40c8da8b`), from the F5 scoring/GameOver
lifecycle slice assigned to agent-44 (`helpers/fix12b/agent-44`).

**Verdict: BLOCKED on exact head `40c8da8b` — the pushed tree does not build.**
`tests/gameplay/test_story_script_runner.cpp` defines
`DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
twice (lines 559-602 from `15b513af` and a byte-identical 44-line copy at
lines 604-647 added by `40c8da8b`). A fresh Release Ninja build fails with
`redefinition of 'dg::test::Registrar ...'` / `redefinition of 'void
fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'` and
`ninja: build stopped: subcommand failed.` (`BUILD_RC=1`). Therefore the
owner's claims of a fresh 667/667 build, `ctest 201/201` and
`dg_gameplay_session_tests 53/53` are **not reproducible on the pushed SHA**.

With only the duplicate block deleted in an uncommitted scratch working tree
(45 lines: duplicate block 604-647 + separating blank), everything the owner
claimed reproduces: build `rc=0`, **ctest 201/201**, **session tests 53/53**.
On the unmodified exact head (supported targets that do not compile the
broken test file) all independent checks also reproduce: `dg_scoring_tests`
**18/18** (including the new F5 old==new test), `full_round`
**597 entries / 153 ticks / `d4693f732f73531a`** (37,533 B, SHA-256
`162868c6...`), seed 12345 `d0bde3b8aeb579cc`, p20 playthrough **769/767 /
106,311 B / `a419bbc5...`** byte-identical across 2 runs and matching the
committed trace, probe v2 **61/61** (byte-identical JSON `69ce2103...`),
F5 audit **154/154** (byte-identical JSON `01952e64...`), a54 CFG
**27/27 + 20/20**, p20 agent47 audit **79/79**, reference flow
**63/63 / 817 records / `6c347350...`**, agent9 **10/10**, agent31
**PASS** (2 runs), Python unittests **150 / 28 / 9 OK**.

Negative controls confirm the two recovered F5 behaviors are genuinely
tested (scoring old==new revert fails `dg_scoring_tests` 17/18; OnFailed
6-arg routing revert fails 2 tests in `dg_gameplay_session_tests` 51/53),
while the pause-seam `started_tick` anchor mutation survives 53/53
(behavior-neutral defensive hardening, as already documented by a21/a58).
No functional mismatch was found in the reviewed F5 code itself; the
blocking defect is the duplicate test definition committed in `40c8da8b`.
Two minor non-blocking findings are listed below (audit test list stale;
one stale `docs/parity_playthrough.md` row).

## Findings

### 1. BLOCKER — duplicate `DG_TEST` in `40c8da8b` breaks the full build

- File: `tests/gameplay/test_story_script_runner.cpp`
- Occurrences (exact-head grep, 2 matches):
  - line 559: `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion) {`
  - line 604: `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion) {`
- The two 44-line bodies are byte-identical (`[558:602]` vs `[603:647]`
  compared programmatically: `len 44 44 identical True`).
- `git blame` / `git show 15b513af` prove the first copy was introduced by
  `15b513af` (cherry-pick of a21 `029976d6`, line 559) and the second copy
  was added later by `40c8da8b` (line 604), i.e. the final owner commit
  re-added a test already present in its parent.
- Fresh configure/build at exact head
  (`work\a44_fix12b_head_build`, CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0):

  ```text
  FAILED: [code=1] tests/gameplay/CMakeFiles/dg_gameplay_session_tests.dir/test_story_script_runner.cpp.obj
  C:/dgps4-a44/repo/tests/test_harness.h:60:34: error: redefinition of 'dg::test::Registrar dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'
  C:/dgps4-a44/repo/tests/gameplay/test_story_script_runner.cpp:604:9: error: redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'
  ninja: build stopped: subcommand failed.
  BUILD_RC=1
  ```

  Raw evidence: `reports/evidence/fix12/agent-44/exact_head_build_failure.txt`.
- Exact fix (proposed diff in
  `reports/evidence/fix12/agent-44/proposed_duplicate_test_fix.diff`):
  delete lines 604-648 (the second 44-line block plus trailing blank; 45
  lines, one hunk `@@ -601,51 +601,6 @@`). This removes one of 54 `DG_TEST`
  macro lines (54 -> 53 unique), matching the claimed 53-test session suite
  and `ctest` count 201.
- Scratch verification (uncommitted edit, later restored with
  `git checkout --`): `cmake --build work\a44_fix12b_head_build -j 4`
  finished remaining 183 steps `rc=0`; `ctest --test-dir ... -j 4` ->
  `100% tests passed, 0 tests failed out of 201` (25.51 s);
  `dg_gameplay_session_tests.exe` -> `Summary: 53/53 tests passed, 0 failed
  checks`.

### 2. F5 scoring old==new (`a44` hunk) verified on exact head

- Owner integrated the hunk reconstructed from the a44 transcript (no
  reachable `d16e93e4`): `src/gameplay/scoring.cpp:2494` now calls
  `status_list.add_or_update(category, row.value, row.value)` inside
  `simulate_growth_transition` (initial `GetLevelParams/Add Status Up Item`
  population), with new test
  `tests/gameplay/test_scoring.cpp:2162 DG_TEST(growth_transition_initial_level_params_old_equals_new)`.
- Original-game evidence (committed, no local original cache on this RDP):
  `analysis/gameplay/scoring_recovered.json` H4/U04 records
  `MakeLevelParamsFromRow 0x144e03bd0 (flag=0, all 4 descriptors, old==new)`
  and vector `H4_U04_001_level_params_row1` expects
  AlcoholMax 15/15, TrickCount 0/0, HandLimit 2/2, LP 0/0 with keys
  SYS_05BTN_MNU_020/022/023/021; `docs/gameplay/scoring_recovered.md`
  documents the same.
- Exact-head runtime: `dg_scoring_tests.exe` -> `18/18 tests passed, 0 failed
  checks` with `[ OK ] growth_transition_initial_level_params_old_equals_new`.
- Exact-head trace `analysis/gameplay/r15_full_round_trace.txt` lines 579-582
  (and reproduced run `full_round`):
  `status_up_item ... alcohol/trick/hand/LP old==new arrow=false new_visible=false`
  (AlcoholMax old=15 new=15, TrickCount 0/0, HandLimit 2/2, LP 0/0).
- Negative control NC1 (revert line 2494 to `add_or_update(category, 0,
  row.value)`): `dg_scoring_tests.exe` `rc=1`, `17/18`, 8 failed checks:
  `test_scoring.cpp:2177 item.old_value == item.new_value (got 0 vs 15)`,
  `:2178 !item.arrow_visible`, `:2179 !item.new_visible`, `:2177 (got 0 vs 2)`,
  `:2186 equal_rows == 4 (got 2 vs 4)`, `:2187 !has_type(plain.events,
  EventType::StatusUpChanged)`. The test genuinely pins old==new.
- Note: under NC1 `dg_gameplay_session_tests` stays 53/53 and `full_round`
  stays `d4693f732f73531a`, because the GameOver `status_up_item` trace rows
  are emitted directly in `src/gameplay/main_game_session.cpp:2841` via
  `evaluate_status_up_update(row.value, row.value)`, independent of
  `simulate_growth_transition`. The scoring unit test is the gating test for
  the old==new seam; the trace pins the game-over rows. This is not a defect,
  but reviewers should not expect `full_round` to fail on that mutation.

### 3. F5 GameOver `RunScriptAsync(CS_Battle_GameOver)` OnFailed routing verified

- Exact head `src/gameplay/main_game_session.cpp:2630`:
  `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done);`
  (distinct OnFailed continuation), with `run_completion` anchoring
  `flow->started_tick = sm.tick_index()` at completion when
  `growth_pause_after_start` (line 2911).
- Original evidence (committed):
  `reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
  (114,635 B, SHA-256 `b6fbd56c...`, 9 assets, 142 statements, 23 functions)
  pins `GA_MainGameState_GameOver`: `RunScriptAsync @108`, `OnCompleted
  @256/@279`, `OnAborted @320/@343`, `OnFailed @384/@407`, handler `@489 ->
  @508` shared block (`WB_GameOver_C @508`, `SetupChallengeGameOver @561`,
  `bPlayFadeIn=false @603`, `AddToPlayerScreen @636`). Local re-generation
  from original binaries is not possible on this RDP (no
  `C:\dgps4-cache\original`), so this is cross-checked committed evidence
  (a21/a58 independently regenerated it byte-identically on peer RDPs).
- Exact-head tests: with the duplicate removed, all 53 session tests pass,
  including `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
  (test_story_script_runner.cpp), `fix12_f5_gameover_script_failure_runs_shared_completion_once`
  and `fix12_f5_gameover_deferred_completion_pause_window`
  (test_main_game_session_results.cpp:2436/2481).
- Negative control NC2 (6-arg -> 5-arg `run_script`, dropping distinct
  on_failed): `dg_gameplay_session_tests.exe` `rc=1`, `51/53`, 4 failed
  checks:
  `test_story_script_runner.cpp:578 trace_has(ctx, "script_failed", ...)`,
  `:580 !trace_has(ctx, "script_aborted", ...)`,
  `test_main_game_session_results.cpp:2458` and `:2460` same assertions;
  failing tests `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
  and `fix12_f5_gameover_script_failure_runs_shared_completion_once`. The
  routing fix is genuinely covered.
- Negative control NC3 (remove `flow->started_tick = sm.tick_index()` at
  completion): session tests still `53/53` pass. Expected/known behavior-
  neutral seam under the current pump-between-steps host ordering (a21/a58
  documented it as defensive); recorded as a surviving mutant, not a defect.
- All mutations were reverted and the working tree restored to clean
  `40c8da8b` (`git status --porcelain` empty before writing this report).

### 4. Owner claim reproduction table on exact head `40c8da8b`

| Check | Owner claim | a44 exact-head result |
| --- | --- | --- |
| Full fresh Release build | 667/667 rc=0 | **FAILS**, `BUILD_RC=1` (duplicate test); **PASS rc=0 only with scratch duplicate removal** |
| `ctest -j 4` | 201/201 | **not runnable** on exact head (broken build); **201/201 in 25.51 s with scratch fix** |
| `dg_gameplay_session_tests` | 53/53 | **not buildable** on exact head; **53/53 with scratch fix** |
| `dg_scoring_tests` | 18/18 | **18/18**, new old==new test OK |
| `dg_playthrough_tests` | 2 tests, 0 failed | **2 test(s) run, 0 failed** |
| `dg_ps4_runtime_engine_tests` | PASS | **PASS** |
| `dg_ps4_runtime_real_flow_tests` | checks passed, `round_hash=d4693f732f73531a` | **all checks passed**, `round_hash=d4693f732f73531a`, score=30, telemetry 9/9 |
| `dg_fix12_agent51_overkill_bridge_tests` | PASS | **PASS** |
| r15 `full_round` | 37,533 B / 597 / 153 / `d4693f732f73531a` / SHA `162868c6...` | identical; 597 entries, 153 ticks, 37,533 B, SHA-256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c` |
| r15 seed 12345 | `d0bde3b8aeb579cc` | identical; 597 entries, 153 ticks, 37,533 B, SHA-256 `31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf` |
| p20 playthrough | 769 / 767 / final_tick 2795 / load / `a419bbc5...` | 2 runs both `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load`, 106,311 B, SHA-256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`, byte-identical to each other and to committed trace; counters `session_entries=597`, `script_dispatches=56`, `script_faults=0`, `script_commands_executed=974` |
| probe v2 | 61/61, JSON SHA `69ce2103...` | **61/61**, 31,950 B, SHA-256 `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711`, byte-identical to owner evidence |
| F5 evidence audit | 154/154, JSON SHA `01952e64...` | **154/154 PASS** (66/66, 49/49, 33/33, 6/6), 1,982 B, SHA-256 `01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537`, byte-identical to owner evidence |
| a54 CFG witness check | 27/27 + 20/20, digest `791a876c...` | **27/27, 20/20**, dead `[851, 862, 3661, 3672]`, digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c` |
| p20 agent47 audit | 79/79 PASS | **79/79 PASS** |
| reference flow | 63/63, 817 records, 146,282 B, `6c347350...` | **63/63** oracle checks all pass, 2 deterministic runs, 817 records, 146,282 B, SHA-256 `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125` |
| agent9 host integration | 10/10 PASS | **PASS checks=10 failed=[] skipped=[] gaps=[]**, trace `a419bbc5...`, 769 records |
| agent31 acceptance | PASS 2 runs | **PASS** (runs_completed, determinism, acceptance_all_runs), identical traces `a419bbc5...`, 106,311 B x2 |
| Python unittests | 150 OK (skip 1), 28 OK (skip 2), 9 OK | **Ran 150 OK (skipped=1)**, **Ran 28 OK (skipped=2)**, **Ran 9 OK**; without `DG_P20_21_BUILD_DIR` p20 pattern Ran 134 OK (skipped=2) |

Trace tool checks: `p20_trace_tool.py validate` -> PASS
`a419bbc5... bytes=106311 records=769`; `check-golden` -> PASS.

### 5. Minor non-blocking findings

- `tools/gameplay/fix12_f5_evidence_audit.py` is a static source substring
  audit (154/154) whose `TEST_REQUIRED` lists only 6 older F5 tests
  (`candidate_tests 6/6`). It does not list the 3 a21 tests
  (`fix12_f5_gameover_script_failure_runs_shared_completion_once`,
  `fix12_f5_gameover_deferred_completion_pause_window`,
  `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`) or
  `growth_transition_initial_level_params_old_equals_new`. The audit PASS is
  real but must not be treated as substituting for compiling/running the
  tests; it also did not catch the duplicate test. Optional follow-up:
  extend `TEST_REQUIRED` (prefer unique-name counting) and refresh owner
  evidence JSON.
- `docs/parity_playthrough.md` line 26 (`bar_round` row) is stale: still says
  r15 hash `571eb369dfbe3c52`, 589 entries, 607 records, 57
  `script`/`script_completed` pairs, 17 distinct scripts. Actual exact-head
  r15/p20: 597 entries / 153 ticks / `d4693f732f73531a`, 614 bar_round records
  (ticks 2570-2723: 540 event, 58 state, 13 audio, 2 ui, 1 score), 56 script
  dispatches. Same doc later (line 280) carries the refreshed 597 numbers, so
  it is an internal doc inconsistency, non-blocking.

### 6. Residuals (truthfully BLOCKED / unchanged)

- No `C:\dgps4-cache\original` on this RDP and no PS4 console: live
  original-game/console capture, local re-extraction of original Kismet/exe
  bytes remain BLOCKED. Original evidence relies on committed peer probe
  outputs (`original_kismet_lifecycle_evidence.json` etc.) whose hashes match
  the owner report; a21/a58/a7/a39/a48/a54 reproduced them on peer RDPs with
  the cache present.
- Owner-listed residuals remain open: a54 D1 (RandomBool stream equivalence
  unproven), D2 (`Shuffle(false)`/`Restart@2504` trace-only), D3 (`Start
  CoinFlip@3275` external trigger unresolved), D4/D5 (invalid task/glass
  guards unmodeled), D6 (input accepted after `K2_EndAbility@368`),
  `growth_is_level_up_only`/`challenge_choice_only` test-only writers (a45's
  exe analysis says fresh-widget separation makes production true branch
  unreachable in the shipping flow), F2 T26 double-award out of scope.
- `git status` before writing this report: clean tree at `40c8da8b`; all
  scratch mutations (duplicate removal, NC1, NC2, NC3) were reverted.

## Changes

- Added `reports/helpers/fix12b-agent-44.md` (this report).
- Added evidence under `reports/evidence/fix12/agent-44/` (8 files, 39,472 B):
  - `exact_head_verification.json` (11,642 B, machine-readable summary of all
    commands, counts, hashes, negative controls, minor findings);
  - `exact_head_build_failure.txt` (5,034 B, exact-head build failure and
    compile errors);
  - `proposed_duplicate_test_fix.diff` (3,264 B, one-hunk 45-line deletion
    fixing the blocker);
  - `negative_controls.txt` (3,836 B, NC1/NC2/NC3 mutations and results);
  - `nc1_scoring_tests.log` (2,567 B), `nc2_session_tests.log` (6,416 B),
    `scratchfix_session_tests.log` (5,790 B),
    `scratchfix_ctest_summary.txt` (923 B).
- No `src/`, `tests/`, `tools/`, or `docs/` files were changed by agent-44
  this round; the helper branch is `40c8da8b` + report/evidence only so the
  owner can apply the captured diff to produce a clean new head.

## Verification

Environment: Windows, CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0
(`C:\mingw64\bin\g++.exe`), Python 3.12.10. Build dir
`C:\dgps4-a44\work\a44_fix12b_head_build`; work logs
`C:\dgps4-a44\work\a44_fix12b_evidence\`. Head `40c8da8bf3f1548e02076b4cd139afc46f1b2d5f`
verified with `git rev-parse HEAD`; branch `agent-44/help-fix12b`.

Exact-head build (fails):

```powershell
cmake -S repo -B work\a44_fix12b_head_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\a44_fix12b_head_build -j 4
# FAILED ... test_story_script_runner.cpp.obj; redefinition of registrar + function; BUILD_RC=1
```

Exact-head supported targets (succeeds without compiling the broken TU):

```powershell
cmake --build work\a44_fix12b_head_build -j 4 --target dg_gameplay_session_trace dg_boot_harness_cli dg_scoring_tests dg_playthrough dg_ps4_runtime_engine_tests dg_fix12_agent51_overkill_bridge_tests dg_playthrough_tests dg_ps4_runtime_real_flow_tests
# RC=0 (15 steps)
```

Scratch fix + full build/test (duplicate block deleted; restored afterwards):

```powershell
# working tree edit: delete tests/gameplay/test_story_script_runner.cpp lines 604-648 (45 lines)
cmake --build work\a44_fix12b_head_build -j 4            # SCRATCHFIX_BUILD_RC=0, 183/183 remaining steps
ctest --test-dir work\a44_fix12b_head_build --output-on-failure -j 4
# 100% tests passed, 0 tests failed out of 201 (25.51 s)
work\a44_fix12b_head_build\bin\dg_gameplay_session_tests.exe
# Summary: 53/53 tests passed, 0 failed checks
git checkout -- tests/gameplay/test_story_script_runner.cpp
```

Exact-head runtime/evidence commands and outputs:

```powershell
work\a44_fix12b_head_build\bin\dg_scoring_tests.exe
# Summary: 18/18 tests passed, 0 failed checks ([ OK ] growth_transition_initial_level_params_old_equals_new)
work\a44_fix12b_head_build\bin\dg_playthrough_tests.exe      # 2 test(s) run, 0 failed
work\a44_fix12b_head_build\bin\dg_ps4_runtime_engine_tests.exe  # PASS
work\a44_fix12b_head_build\bin\dg_ps4_runtime_real_flow_tests.exe  # all checks passed; round_hash=d4693f732f73531a
work\a44_fix12b_head_build\bin\dg_fix12_agent51_overkill_bridge_tests.exe  # PASS
work\a44_fix12b_head_build\bin\dg_gameplay_session_trace.exe full_round > r15_full_round_a44.txt
# 597 entries, 153 ticks, 37,533 B, sha256 162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c, hash=d4693f732f73531a
work\a44_fix12b_head_build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# 597 entries, 153 ticks, 37,533 B, sha256 31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf, hash=d0bde3b8aeb579cc
work\a44_fix12b_head_build\bin\dg_playthrough.exe --repo-root repo --out <dir1> --trace <dir1>\trace.jsonl --summary <dir1>\summary.json  # x2
# both: ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7; byte-identical to committed trace
python -X utf8 tools\gameplay\fix12_f5_evidence_audit.py --repo-root . --json <out>.json
# TOTAL 154/154 passed, 0 failed, skipped=[]; VERDICT PASS; out JSON sha256 01952e64... identical to owner evidence
python -X utf8 tools\parity\fix12_agent54_bust_player_cfg.py --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json --out <out>.json --md <out>.md
# witnesses=27/27 invariants=20/20 dead=[851, 862, 3661, 3672] digest=791a876c...
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
# 79/79 PASS
python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace <committed> --golden analysis\parity\p20_trace_golden.json
# both PASS, sha256 a419bbc5..., bytes 106311, records 769
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir work\a44_fix12b_head_build -CandidateRoot repo -OutJson <probe>.json -WorkDir work\a44_fix12b_probe
# rc=0, checks=61 passed=61 failed=0, 31,950 B, sha256 69ce2103... identical to owner evidence
python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\a44_fix12b_head_build --work-dir <wd> --evidence <ev>.json --output <wd>\trace.jsonl
# records=817 bytes=146282 sha256=6c347350... runs=2 deterministic=true checks=63 passed; evidence JSON sha256 c9d81fa4...
python -X utf8 tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ...\dg_playthrough.exe --boot-harness-exe ...\dg_boot_harness_cli.exe --work-dir <wd> --out <out>.json
# PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a419bbc5... records=769
python -X utf8 tools\parity\p20_agent31_acceptance.py run --runner-cmd '["...dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}/trace.jsonl","--summary","{out}/summary.json"]' --runs 2 --out <out>.json
# PASS (p20 acceptance run, 2 runs), determinism, traces identical=True sha256 a419bbc5... bytes 106311
$env:DG_P20_21_BUILD_DIR='C:\dgps4-a44\work\a44_fix12b_head_build'
python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"      # Ran 150 tests OK (skipped=1)
python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"   # Ran 28 tests OK (skipped=2)
python -X utf8 -m unittest discover -s tests/parity -p "test_fix12_agent54*.py"  # Ran 9 tests OK
```

Negative controls (all in scratch working tree, reverted afterwards):

```text
NC1 scoring.cpp:2494 -> add_or_update(category, 0, row.value)
    dg_scoring_tests rc=1: 17/18, 8 failed checks, [ FAIL ] growth_transition_initial_level_params_old_equals_new
    dg_gameplay_session_tests rc=0: 53/53; full_round unchanged d4693f732f73531a
NC2 main_game_session.cpp:2630 6-arg -> 5-arg run_script
    dg_gameplay_session_tests rc=1: 51/53, 4 failed checks in 2 fix12_f5_gameover_* tests
NC3 main_game_session.cpp:2911 remove started_tick anchor
    dg_gameplay_session_tests rc=0: 53/53 (behavior-neutral defensive seam; expected)
restore: git checkout -- src/gameplay/scoring.cpp src/gameplay/main_game_session.cpp tests/gameplay/test_story_script_runner.cpp
```

## Handoff / Next steps

1. **@agent-13 (owner):** remove the duplicate
   `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
   block at `tests/gameplay/test_story_script_runner.cpp:604-648` (45 lines;
   exact diff in `reports/evidence/fix12/agent-44/proposed_duplicate_test_fix.diff`),
   push a new `agent-13/fix12b` head, and update `reports/tasks/fix12b.md`
   with the new SHA (and, if desired, fix the stale `bar_round` row at
   `docs/parity_playthrough.md:26` and extend `TEST_REQUIRED` in
   `tools/gameplay/fix12_f5_evidence_audit.py` plus its JSON hash). A fresh
   configure/build + `ctest` on the new SHA is required before marking done;
   the prior 667/667 and 201/201 claims cannot stand for `40c8da8b`.
2. **@agent-20 (integrator):** do **not** merge `40c8da8b` as-is; it does not
   compile from a clean build dir. Merge only after owner pushes the
   duplicate-removal fix (or apply the captured 45-line deletion/hunk to the
   integration tree and re-verify fresh build + ctest there). The F5 scoring
   old==new hunk, OnFailed routing and trace/p20/evidence numbers on this
   branch are otherwise verified.
3. **Re-verification:** after the new owner SHA is pushed, re-run the exact
   head verification (fresh Release build, `ctest -j 4`, session tests 53/53,
   scoring 18/18, `full_round`/seed/p20 hashes, probe v2, audit, a54, agent47,
   reference flow, agent9, agent31). This helper's captured evidence and
   working build dir make that a short round.
4. **Residuals stay BLOCKED:** live original/console capture and a54
   D1-D6 / production writer / F2 T26 items remain as listed in the owner
   report until a peer with `C:\dgps4-cache\original` or console access
   provides evidence.
