# fix12 — agent-45 helper (round 4): independent verification of owner integration head f6a226f7 (fix12e + a44 HideCoinUI + fix12c LP + a6 retry-save)

## Summary

Independent verification of owner `origin/agent-20/fix12` @
`f6a226f79b36752053781daa6dfc04982862a1cf` ("owner a20 WIP: merge a6
retry-save state machine", parents `944774aa` = merge of fix12c `04cb1fcf`,
and `6b9596ee`). This head also carries fix12e final `bd369576` (merged by
`dae73282`), a14 pin-consistency audit tool `d63be065`, a44 decoded
HideCoinUI occurrence count x2 `bab0a457`, and fix12c (`04cb1fcf`: LP
residual a48, F6 witness ledger a40/a22). Earlier round-4 heads tested on the
way to this one were `e831f24e` and `bab0a457`.

I restored the original shipping exe at `C:\dgps4-cache\original`
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B), re-ran a fresh `GameplayExtractor` extraction (3,651 packages,
`loadFailures=0 rootUnavailable=0`, 59 data files / 60 files / 4,656,493 B),
built the head in a fresh out-of-tree Release Ninja build (`work/a45_build_e831`,
47 incremental steps rc=0, 123 binaries), and ran the full host + original-exe
verification set.

Result on `f6a226f7`: the merged tree builds clean and passes every
original-exe audit and every non-stale host check; `ctest` is 198/204 with
**all 6 failures being stale r15/p20 pin literals only** (the tree merged
fix12c's refreshed pins `597/153/a6ce4727d645f155` with a44's extra HideCoinUI
row and LP=0 row content, so the actual merged values are
**598 rows / 153 ticks / `c187ff5fc44a2794`**, p20 **770 records / 768 body /
106,429 B / sha256 `bedc572f…`**). Two concrete defects are reported:

1. **D1 (real F5 trace/semantics defect):** GameOver's
   `CS_Battle_GameOver` invocation at `src/gameplay/main_game_session.cpp:2694`
   still passes only 5 arguments (`on_failed` empty), so a missing/faulted
   script is routed through `OnAborted` and recorded as `script_aborted`
   instead of the original blueprint's distinct `OnFailed @384/407 -> @489 ->
   @508` path (`script_failed`). Applying a21's committed tests (`029976d6`
   tests hunk) to `f6a226f7` reproduces the failure:
   `fix12_f5_gameover_script_failure_runs_shared_completion_once` FAILs 2
   checks (`trace_has script_failed` false, `!trace_has script_aborted` false).
   The a21 one-line fix (`on_done` as 6th arg) is not merged. a21's
   pause-seam anchor line (`flow->started_tick = sm.tick_index()` at
   completion) is also unmerged, but its committed deferred test still passes
   on `f6a226f7` (the test pumps between ticks), so that part is latent only.
2. **D2 (integration/regen gap):** besides the 22 tracked pin literals and 3
   generated artifacts that a14's `fix12_pin_consistency_audit.py --refresh`
   is designed to rewrite, the tool explicitly does **not** rewrite the 5
   advisory reference-flow pin literals in
   `tests/parity/test_p20_agent21_reference_flow.py:240/243` and
   `tools/parity/p20_agent21_reference_flow/run_reference_flow.py:944/947/952`.
   On `f6a226f7` those still hold `597/a6ce4727d645f155` (fix12c's pre-merge
   values) and `run_reference_flow.py` fails 2 oracle assertions
   (`bar_round.completed`, `bar_round.step_events`). They must be hand-updated
   to the final tree's values and
   `analysis/parity/p20_agent21_reference_flow_evidence.json` regenerated.
3. **D3 (helper probe compile break):** a23's probe v2
   (`agent-23/help-fix12` `b1dd7501`, `fix12_lifecycle_probe.cpp:348`) no
   longer compiles on this head because fix12c removed
   `ProgressSnapshot::initial_lp`. Deleting the single line
   `snap.initial_lp = lp;` gives 61/61 checks PASS on `f6a226f7`.

No source or test files were modified by me in this round; the only worktree
mutation was a temporary `git apply` of a21's test-only patch to reproduce D1
(reverted before continuing, test binary rebuilt clean). All deliverables are
additive under `reports/evidence/fix12/agent-45/r4/`.

## Findings

Confirmed by commands on this RDP (Windows, mingw64 g++ 14.2.0, Ninja, CMake,
Python 3.12.10, capstone 5.0.7, pefile, unicorn):

1. **Head progression during round 4 (CONFIRMED).** Owner head moved
   `e831f24e` -> `bab0a457` (a44 HideCoinUI x2 + owner `c73d1677`) ->
   `f6a226f7` (merge fix12c `04cb1fcf` + a6 retry-save `6b9596ee`). At the time
   of verification `origin/agent-20/fix12` was still `f6a226f7`;
   `agent-60/fix12d` appeared at `78cc11b119aa4f264c32bc23896a5927ba70bac7`
   (based on `c73d1677`, 5 helper commits: a50 `dfe93b3e`, a11 `a3e4b39f`,
   a49 r4 `85e0c238`, a50 `44e5afe3`, a49 evidence `78cc11b1`) but was not yet
   merged. `fix12a` (a25) and `fix12b` (a13) owner branches were still absent
   from origin (only help branches exist).
2. **Merged tree integrity (CONFIRMED).** No conflict markers in
   `origin/agent-20/fix12`; both a44's `hide_coin_ui_count` path
   (`main_game_session.cpp:2408`, `scoring.h:818`) and fix12c's
   `reset_recovered_progress_baseline()` LP recompute
   (`main_game_session.cpp:454/501/515`) are present. Diff of fresh r15 trace
   `f6a226f7` vs `bab0a457` is exactly one row + hash/summary lines:
   row 595 `reset_progress_for_new_game ... K[40] @1252 lp=3` -> `lp=0`
   (original ctor/ResetOrTransitionCore baseline: level 1 row LP=0). p20
   summary counters are unchanged vs `bab0a457`; the only p20 trace record
   change is that same `lp=0` row plus the summary record.
3. **Fresh build + host unit status (CONFIRMED).** CMake/Ninja Release build
   of `f6a226f7` rc=0 (47 steps, 123 `.exe`). `ctest -j 4`:
   `97% tests passed, 6 tests failed out of 204`. Failures:
   `gameplay.session_controller` (r15 entries 598 vs 597, hash
   `c187ff5fc44a2794` vs `a6ce4727d645f155`, seed hash `607f895985e17c6e` vs
   `581e1b878bc2cfbb`), `dg_ps4_runtime_real_flow_tests` (trace size 597),
   `dg_ps4_runtime_engine_tests` (hash `a6ce4727d645f155`),
   `dg_fix12_agent51_overkill_bridge_tests` (597 / `a6ce4727d645f155`),
   `dg_playthrough_tests` (`playthrough.compose_full_flow`: session_entries
   598 != 597, session_trace_hash `c187ff5fc44a2794` != `a6ce…`),
   `dg_playthrough_cli` (regex expects `records=769 body_records=767`, got
   `770/768`). All six are stale-pin expectation failures; no functional test
   failed. `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`
   passes.
4. **r15 pins on merged head (CONFIRMED).**
   - `dg_gameplay_session_trace.exe full_round`: **598 entries, 153 ticks,
     hash `c187ff5fc44a2794`**, bytes 37,580, sha256
     `2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`.
   - `... full_round --seed 12345`: **598 entries, 153 ticks, hash
     `607f895985e17c6e`**, bytes 37,580, sha256
     `04fa197db80f2e0dddeb8dded07db9689999c49b26a2e278d05b30f8cc4dd5d0`.
5. **p20 playthrough on merged head (CONFIRMED).**
   `dg_playthrough.exe --repo-root work\wt_a45_e831 --out … --save-dir … --trace … --summary …`
   run twice: `ok=1 records=770 body_records=768 final_tick=2795
   final_screen=load sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`
   (bytes 106,429); both runs byte-identical; trace sha256 equals the summary
   sha256. `p20_trace_tool.py validate` rc=0, `determinism` rc=0 PASS.
   `check-golden --golden analysis/parity/p20_trace_golden.json` rc=1 as
   expected: committed golden is still `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`
   (106,311 B, 769 records, session 597/`a6ce…`) from fix12c before merge.
   `p20_agent47_scoring_flow_audit.py`: 77/79 checks pass; the 2 failures are
   stale literals `P86_SESSION_ENTRIES=597`/`P86_SESSION_TRACE_HASH=a6ce…`
   (tool + test still at fix12c values). `p20_agent31_acceptance.py check`:
   pass (`canonical=true`, 770 records). `p20_agent9_host_integration_check.py`:
   PASS 10/10 checks, trace sha256 `bedc572f…`, 770 records.
6. **a14 pin consistency audit (CONFIRMED FAIL pre-refresh).** On `f6a226f7`
   (`--json-out`): verdict FAIL; 39 tracked pins, 22 stale literals across
   `tests/gameplay/test_main_game_session_scenario.cpp` (entries 597 -> 598,
   hash `a6ce…` -> `c187…`, seed hash `581e…` -> `607f…`),
   `tests/gameplay/test_story_script_runner.cpp`,
   `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
   `tests/ps4_app/test_runtime_engine.cpp`,
   `tests/ps4_app/test_runtime_real_flow.cpp`,
   `tests/playthrough/test_playthrough.cpp`,
   `tests/playthrough/CMakeLists.txt` (records 769 -> 770, body 767 -> 768),
   `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
   `tools/parity/p20_agent47_scoring_flow_audit.py`; 3 artifacts stale
   (`analysis/gameplay/r15_full_round_trace.txt` committed 576/`3a80…`,
   `analysis/parity/p20_full_playthrough.trace.jsonl` committed 748/`b442…`,
   `analysis/parity/p20_trace_golden.json`); 5 advisory reference-flow pins
   stale (see D2); `legacy_pin_scan` has 10 remaining old literals.
   `--refresh` does **not** rewrite the 5 reference-flow pins (code comment at
   `tools/parity/fix12_pin_consistency_audit.py:153-167`).
7. **Reference flow (CONFIRMED fail on stale pins).**
   `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\a45_build_e831 ...`
   rc=1: `reference_flow error: oracle assertions failed (2):
   bar_round.completed: bar_done={'name':'full_round','ticks':153,'entries':598,
   'visited_states':15,'trace_hash':'c187ff5fc44a2794'};
   bar_round.step_events: steps=598`. The output itself reports the correct
   merged actuals; only the expected constants at
   `run_reference_flow.py:944/947/952` are stale. Unit module
   `tests.parity.test_p20_agent21_reference_flow` skipped 1 (needs
   `DG_P20_21_BUILD_DIR` env) — same as on the base branch.
8. **Original-exe audits (CONFIRMED PASS on f6a226f7).**
   - `tools/gameplay/p07_validate.py --exe <original exe>`:
     `OVERALL PASS` (data 5/5, vectors 476/476, dossier 30/30, constants
     111/111, exe fingerprints 88/88 + data 14/14).
   - `tools/parity/par03_boundary_audit.py --harness
     work\a45_build_e831\bin\dg_p16_agent5_scoring_conformance.exe --vectors
     analysis\parity\par03_boundary_vectors.json` rc=0:
     `vectors=171 checks=178 boundary=171/171 pass (0 fail)
     defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1 1/1, M2 1/1,
     M3 1/1, M5 3/3, M6 1/1).
   - `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` with committed
     `reports/evidence/fix12/agent43/cpp_probe43_results.json` + same harness
     + original exe: rc=0, probe_summary `{'MATCH': 197}`, cpp_vs_exe
     `{'MATCH': 193}` of 198 vectors, 5 register residuals, 0 mismatches.
   - `tools/parity/par03_independent_exe_audit.py --exe <original exe>
     --candidate-root work\wt_a45_e831 --data-dir work\a45_r4\ge_out\data`:
     `checks=216 passed=216 failed=0 verdict=PASS`.
9. **Other probes (CONFIRMED).** On `f6a226f7`:
   - a23 probe v2 (only change: remove `snap.initial_lp = lp;` at line 348 to
     compile after fix12c): rc=0, `{'checks': 61, 'passed': 61, 'failed': 0}`
     (f5_gameover 8/8, f7_ending_01 6/6, f1_f7_bustboth_t27 11/11,
     f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18).
   - `fix12_agent57_event_id_audit.py`: verdict PASS.
   - `fix12_agent57_overkill_branch_audit.py`: 17/17 PASS, verdict PASS.
   - `fix12_script_command_spec.py --repo . --exe <exe>`: PASS 81 script
     checks + 7 exe checks.
   - `fix12_condition_default_probe.py`: rc=0 (probe JSON 29,531 B).
   - `fix12_agent22_retry_open_level_options.py --exe <exe>`: VERDICT PASS.
10. **Parity Python unit modules on f6a226f7 (CONFIRMED OK).** 17 modules,
   293 tests OK (4 skipped): test_p20_trace_tool 57, test_p20_agent31_acceptance
   40 (skip 1), test_p20_agent47_scoring_flow_audit 9,
   test_p20_agent9_host_integration 28, test_p20_agent21_reference_flow 0
   (skip 1, env-gated), test_fix12_pin_consistency_audit 9,
   test_fix12_condition_default_probe 6, test_fix12_script_command_spec 5,
   test_fix12_agent36_p16_corpus_anchors 6, test_fix12_agent57_event_ids 8,
   test_fix12_agent54_bust_player_cfg 9, test_p16_agent38_gates 5,
   test_p16_agent38_host 7 (86 s), test_p16_agent38_parity 11,
   test_p16_agent38_runner 19, test_trace_contract 19 (skip 1),
   test_parity 55 (skip 1). Not run in this batch:
   test_fix12_agent43_cpp_exe_scoring_conformance (its tool was run directly
   with original exe, see item 8), test_fix12_agent40_retry_writers_probe
   (exe-dependent, covered by ctest `retry_save_state` tests and fix12c
   evidence).
11. **D1 detailed evidence (real defect, F5).** Owner `f6a226f7`
    `src/gameplay/main_game_session.cpp:2694`:
    `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done);`
    (5 args). `SessionContext::run_script` (line 836-851) only builds the
    `script_failed` lambda when `on_failed` is non-empty; otherwise it passes
    an empty `fail` to the runner. `StoryScriptRunner::run_script` (line 270-278)
    then falls back to `on_aborted` because `on_aborted` is non-empty
    (`on_done`), and the abort lambda records `script_aborted` (line 827).
    Result: shared `@508` completion still runs once, but the trace records
    `script_aborted` instead of the original blueprint's `OnFailed @384/@407 ->
    handler @489 -> @508` (`script_failed`).
    a21's `029976d6` source diff adds the 6th argument `on_done` (and moves
    `flow->started_tick = sm.tick_index()` into the completion `paused_after_start`
    branch at line ~2905). I applied only a21's test hunk
    (`git diff 029976d6^ 029976d6 -- tests/gameplay/test_main_game_session_results.cpp`)
    to `f6a226f7`, rebuilt `dg_gameplay_session_tests.exe` rc=0, and ran:
    `Summary: 56/59 tests passed, 10 failed checks`;
    `fix12_f5_gameover_script_failure_runs_shared_completion_once` FAIL 2
    checks at lines 2549/2551 (`trace_has(ctx, "script_failed", "GameOver",
    "CS_Battle_GameOver")` and `!trace_has(ctx, "script_aborted", ...)`);
    `fix12_f5_gameover_deferred_completion_pause_window` OK on this head (the
    pause-seam anchor is a latent hardening; its committed test pumps between
    ticks so the stale entry tick does not surface). Test patch and full
    output are in `r4/a21_tests.patch` and `r4/session_tests_with_a21_tests.txt`.
12. **Blocked items (BLOCKED, unchanged).** Live original runtime capture and
    PS4 console/hardware evidence remain unavailable fleet-wide
    (`B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`, PS4 hardware 0/12). No
    runtime-capture or console PASS is claimed. `fix12` dependencies
    `fix12a/b/d` are not yet merged into owner head at verification time; the
    final single pin regeneration must be done only after those merges.

## Changes

Additive helper evidence/report only on `agent-45/help-fix12` (under
`reports/evidence/fix12/agent-45/r4/`, plus this report). No source, test,
tool or analysis files changed; no peer commits duplicated.

- `reports/helpers/fix12-agent-45.md` — this report (round 4 appended above
  round 2 appendix).
- `reports/evidence/fix12/agent-45/r4/verification_summary_r4.json` — machine-
  readable summary of head, build, traces, audits, defects, blocked items.
- `r4/pin_audit.json`, `r4/pin_audit.txt` — a14 pin consistency audit on
  `f6a226f7` (39 pins, 22 stale, 5 advisory ref-flow stale).
- `r4/r15_full_round.txt`, `r4/r15_full_round_seed12345.txt` — fresh r15
  outputs (598 rows, 153 ticks).
- `r4/p20_summary.json`, `r4/p20_validate.txt`, `r4/p20_det.txt`,
  `r4/p20_check_golden_committed.txt` — p20 run evidence and stale-golden diff.
- `r4/ctest_f6a226f7.txt` — full ctest output (198/204, 6 stale-pin fails).
- `r4/p07_validate_exe.txt`, `r4/par03_boundary_audit.json`,
  `r4/par03_independent_exe_audit.json` — original-exe audits on `f6a226f7`.
- `r4/a9_host_integration.json`, `r4/a31_check.json`, `r4/a47_audit.json` —
  p20 acceptance/integration evidence.
- `r4/probe_v2_original_a23.cpp`, `r4/probe_v2_f6a.json`,
  `r4/probe_v2_patch_note.txt` — a23 probe v2 compile failure + patched 61/61
  result.
- `r4/a21_tests.patch`, `r4/session_tests_with_a21_tests.txt` — D1
  reproduction (a21 OnFailed test fails 2 checks on owner head).
- `r4/refflow_failure.txt` — D2 reference-flow stale-pin failure.
- `r4/parity_unittest_summary.txt` — 17 parity unittest module results
  (293 tests OK, 4 skipped).
- `r4/eventid_audit.json`, `r4/overkill_branch.json`,
  `r4/condition_probe.json`, `r4/f6_retry/` — script/event/F6 probe outputs.

## Verification

All commands on this RDP against worktree `work\wt_a45_e831` @ `f6a226f7`
(build `work\a45_build_e831`, Release Ninja mingw64, `-DDG_BUILD_TESTS=ON`):

| Check | Command | Result |
| --- | --- | --- |
| original cache | `python bin\ps4-fetch.py ensure` | exe restored, sha256 `9c657b78…`, 151,393,064 B |
| fresh extraction | `tools\gameplay\run_extract.ps1 -OutDir work\a45_r4\ge_out -SkipValidate` | packages=3651 loadFailures=0 rootUnavailable=0; 59 data files; 60 files 4,656,493 B |
| build | `cmake --build work\a45_build_e831 -j 5` | rc=0, 47 steps, 123 bin exes |
| ctest | `ctest --test-dir work\a45_build_e831 --output-on-failure -j 4` | 198/204 pass; 6 fails = stale r15/p20 pins only |
| r15 full_round | `dg_gameplay_session_trace.exe full_round` | 598 / 153 / `c187ff5fc44a2794`, 37,580 B, sha256 `2791dec3…` |
| r15 seed | `dg_gameplay_session_trace.exe full_round --seed 12345` | 598 / 153 / `607f895985e17c6e`, 37,580 B, sha256 `04fa197d…` |
| p20 x2 | `dg_playthrough.exe --repo-root … --out … --save-dir … --trace … --summary …` | `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load`, sha256 `bedc572f…`, 106,429 B, identical across runs |
| p20 validate/det | `p20_trace_tool.py validate/determinism` | rc=0 / PASS identical=true |
| p20 golden | `p20_trace_tool.py check-golden --golden analysis/parity/p20_trace_golden.json` | rc=1 stale committed golden `f1d10cba…` (expected pre-regen) |
| p20 audits | `p20_agent47_scoring_flow_audit.py`, `p20_agent31_acceptance.py check`, `p20_agent9_host_integration_check.py` | a47 77/79 (2 stale pins); a31 PASS; a9 PASS 10/10 |
| pin audit | `fix12_pin_consistency_audit.py --repo-root . --build-dir work\a45_build_e831` | FAIL pre-refresh: 39 pins / 22 stale, 3 artifacts stale, 5 ref-flow stale |
| reference flow | `run_reference_flow.py --repo-root . --build-dir …` | rc=1, 2 stale oracle assertions (entries/hash) |
| p07 exe | `python tools\gameplay\p07_validate.py --exe <exe>` | OVERALL PASS (476/476 vectors etc.) |
| par03 boundary | `par03_boundary_audit.py --harness …\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json` | 171/171 boundary, 7/7 defect fixed, BOUNDARY_PASS |
| a43 conformance | `fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness … --exe <exe>` | probe 197 MATCH; cpp_vs_exe 193 MATCH / 198, 0 mismatches, 5 register residuals |
| independent exe audit | `par03_independent_exe_audit.py --exe <exe> --candidate-root work\wt_a45_e831 --data-dir work\a45_r4\ge_out\data` | 216/216 PASS |
| probe v2 | `run_probe_f6a.ps1` (source minus `snap.initial_lp = lp;`) | 61/61 PASS |
| probes | event-id / overkill / script spec / condition / F6 retry | PASS / 17/17 PASS / 81+7 PASS / rc0 / PASS |
| parity tests | `python -m unittest tests.parity.<module>` (17 modules) | 293 tests OK (4 skipped) |
| a21 D1 repro | apply `a21_tests.patch`, rebuild `dg_gameplay_session_tests`, run | 56/59 tests passed; `fix12_f5_gameover_script_failure_runs_shared_completion_once` FAIL 2 checks (`script_failed`/`script_aborted`) |

## Handoff / Next steps

- **Owner a20 (before final pin regeneration):** merge a21's `029976d6` F5 fix
  for `src/gameplay/main_game_session.cpp:2694` (pass `on_done` as the 6th
  `on_failed` argument to `ctx.run_script("CS_Battle_GameOver", ...)`), or apply
  the single-line change directly; the optional pause-seam anchor
  (`flow->started_tick = sm.tick_index()` in `run_completion` when
  `paused_after_start = true`) is included in the same commit.
- **Owner a20 (final regen):** after merging fix12a (a25), fix12b (a13) and
  fix12d (a60 `78cc11b1`, currently based on `c73d1677`, expect pin/test/evidence
  conflicts with fix12c/a44/a6), run
  `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <final build> --refresh`
  once, then **manually** update the 5 reference-flow pin literals
  (`tests/parity/test_p20_agent21_reference_flow.py:240/243`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py:944/947/952`)
  to the final entries/hash and regenerate
  `analysis/parity/p20_agent21_reference_flow_evidence.json`. On current
  `f6a226f7` the merged values are 598/`c187ff5fc44a2794` (seed
  `607f895985e17c6e`); they will change again if fix12d/fix12a/fix12b alter the
  trace. Re-run `ctest` (expect 0 fails), `p20_trace_tool.py check-golden`,
  `p20_agent47_scoring_flow_audit.py`, `run_reference_flow.py`,
  `fix12_pin_consistency_audit.py` (expect verdict PASS, 0 tracked and 0
  ref-flow stale), and refresh `docs/parity_playthrough.md` /
  `docs/gameplay/session_controller.md` mentions of 597/`a6ce…`.
- **Helper probe maintenance:** update
  `agent-23/help-fix12` `fix12_lifecycle_probe.cpp` (drop
  `snap.initial_lp = lp;`) so probe v2 compiles on the LP=0 tree; no behavior
  change observed (61/61 after the edit).
- **fix12d merge review:** `78cc11b1` adds a49's original-exe ending fade/dedup
  audit (`fix12d_agent49_ending_fade_dedup_exe.py`), a11 ending effect timing
  (HideEnding tick 127, Ending_02 suppression), a50 Retry/Title guard; owner
  should preserve the fix12e/fix03/par03/a43/a14 files from the current owner
  head when merging (fix12d does not contain them because it branched from
  `c73d1677`).
- **Blocked residuals (do not mark PASS):** live original runtime capture
  (RandomBool bit-equivalence, external Start CoinFlip caller/timing, deferred
  async callback ordering, UMG OnFailed runtime trigger) and PS4 console
  hardware evidence remain BLOCKED.

---

# Appendix: round 2 report (unchanged, previously delivered on `d55fa53`)

## Summary

Independent verification and cross-review of `origin/agent-13/help-fix12` @
`7931638136b2a78ff3e2d57497e641703511739b` (r2; parent `68e0ff0e6a9e91cc1364ef2a25fc9513e390cc41`)
for the BustPlayer F3/F4 slice of `fix12` (par03 session/result/script
mismatches), performed on helper branch `agent-45/help-fix12` based on owner WIP
`e2019bb368bbc7bafa36161aa157658d698625ba`.

Conclusion: **r2 passes independent reproduction** of every claim it makes —
build, 41/41 session tests, 201/201 ctest, unchanged r15 (576 rows / 153 ticks
/ `59cf0e5d7ee1cf6e`) and p20 goldens (`2e91704b…`, 749 records, final_tick
2795), unchanged a54 original-exe probe/CFG evidence, 16/16 reference-flow
tests, 150 p20 parity tests with the build dir, 216/216 par03 independent-exe
audit on a fresh cooked-data extraction, and 171/171 par03 boundary vectors.
Both defects I had independently flagged against r1 (OnFailed routing aliasing
OnAborted/OnCompleted, and `kCoinFlipPressed` id 1022 colliding with a18's
`kGameOverSkipGrowth`) are fixed in r2 and covered by new/expanded tests. My
delivery is additive evidence/report only on `agent-45/help-fix12`; no source or
test files are modified and no peer commits are duplicated.

## Findings

Confirmed by independent commands on this RDP (Windows, mingw g++ 14.2.0, Ninja,
CMake, dotnet 11.0.101, Python 3.12.10):

1. **OnFailed routing fix is real and correctly scoped (CONFIRMED).**
   - `ScriptRunner::run_script(request, done, on_aborted, on_failed)` adds a
     distinct fourth callback; `MemoryScriptRunner`, `StoryScriptRunner` and
     `SessionContext::run_script` propagate it.
   - In r1 I reproduced empirically (temporary probe in
     `tests/gameplay/test_story_script_runner.cpp`, reverted before delivery)
     that an LP0 `CS_EVENT_020_00` missing/faulted run reached T23 GameOver via
     OnAborted and an LP!=0 `CS_Battle_Lose` fault reached `coin_flip_start`
     without `K2_EndAbility@368`. In r2, LP==0 passes a no-op `OnFailed` while
     LP!=0 routes `OnFailed` to `on_lose_end` (`K2_EndAbility@368`), matching
     the a54 bytecode witnesses `callback_8de_onfailed_noop` (@41) and
     `callback_6f6c_onfailed_endability` (@349 -> @368). Existing F8 test
     `fix12_story_runner_unfinished_script_aborts_t23` (non-faulted unfinished
     script -> OnAborted) still passes.
   - 41/41 session tests pass; r2 adds exactly one test relative to r1:
     `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`.
2. **Event-id collision fix `kCoinFlipPressed` 1022 -> 1023 (CONFIRMED).**
   - `reports/evidence/fix12/agent-45/a45_eventid_audit.py` scanned
     `src/gameplay/main_game_session.h` on 63 fetched branches matching
     `fix12|fix03|par03|par12|par04` (including `help-` variants): 63/63 headers
     read, zero within-branch duplicate ids, `kGameOverSkipGrowth=1022` only on
     `origin/agent-18/help-fix12`, `kCoinFlipPressed=1023` only on
     `origin/agent-13/help-fix12`. 1023 is collision-free across the reviewed
     branches; the expanded uniqueness-guard test in
     `tests/gameplay/test_main_game_session_evidence.cpp` also checks the id is
     not reused inside the session event list.
3. **a54 original-exe probe + CFG evidence independently regenerated
   (CONFIRMED, byte-identical).**
   - `StateProbe` rebuilt from `work/a13_src` rc=0 (`dotnet 11.0.101`,
     `tools/gameplay/state_probe/StateProbe.csproj -c Release`); running it
     against the original shipping exe (`sha256
     9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
     151,393,064 B) on `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset`
     wrote 122,642 B, sha256
     `efcee2833f12791831f58aa9ca63f28e9424f1fc1a195bdaf2373db67bdb34f7` —
     identical to the committed a54 fixture.
   - `fix12_agent54_bust_player_cfg.py` on my regenerated probe printed
     `ALL PASS witnesses=27 invariants=20 digest=791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`
     and produced files byte-identical to a54's committed
     `fix12_agent54_bust_player_cfg.json` (`13541e09…`) and `.md` (`f30b4f19…`).
   - `tests/parity/test_fix12_agent54_bust_player_cfg.py`: Ran 9 tests OK.
4. **par03 boundary audit — note on a13 evidence provenance (CONFIRMED, minor
   documentation defect, not a result defect).**
   - a13's `reports/evidence/fix12/agent-13/par03_boundary_audit_a13.json`
     records `vectors_file: work\a13_par03\par03_boundary_vectors.json`
     (sha256 `cd6d2366…`), an uncommitted work file not present in the branch.
   - I re-ran `tools/parity/par03_boundary_audit.py` (from
     `origin/agent-15/help-fix12`) with the committed canonical
     `analysis/parity/par03_boundary_vectors.json` (identical on a60/a43/a15,
     sha256 `c960b677c6358d666e32e2ea9999e8d999313c67b7762f3b2965c5dee790de14`;
     171 vectors) and the fresh r2 build of
     `dg_p16_agent5_scoring_conformance.exe`. Result: boundary 171/171 pass,
     0 fail, 7/7 known fix03 defect probes open, verdict
     `BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`, and the harness stdout sha256
     `8cf2019aa32c540588f6c5a419486a2ad2a31e0e43d2fcfae84a1b39130ae106` matches
     a13's recorded stdout hash exactly. Summary saved in
     `reports/evidence/fix12/agent-45/par03_boundary_summary_a45.json`.
   - Recommendation: cite the committed vectors path/hash in evidence rather
     than an uncommitted work path.
5. **Fresh cooked-data extraction + par03 independent-exe audit (CONFIRMED
   PASS).** Built `tools/gameplay/GameplayExtractor` (dotnet, rc=0) and
   extracted 3,651 packages (`loadFailures=0 rootUnavailable=0`, 59 data files,
   23 JSON data files) from the original game into `work/a45_ge_out/data`.
   `par03_independent_exe_audit.py` against the original exe and the reviewed
   tree returned `checks=216 passed=216 failed=0 verdict=PASS` across
   candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4,
   exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata
   31/31, source_of_truth 10/10; evidence saved at
   `reports/evidence/fix12/agent-45/par03_independent_exe_audit_a45.json`
   (61,551 B, sha256 `06ec50c0…`). Scope note: this validates original-exe
   scoring constants/anchors/cooked-data hashes; it does not exercise BustPlayer
   runtime.
6. **Residual limitation in the true branch (CONFIRMED limitation, low severity
   in observed scenario; general case UNPROVEN).** In r2 the `IsFront=true`
   path records `shuffle` (`Shuffle(false)@3965`), `restart_glasses`
   (`RestartGlassLoop@2504`) and per-glass `restart_glass` rows but does not
   mutate `ctx.board_glasses` or model `BP_Glass.Restart` / invalid or
   cast-fail glass actor witnesses (`onfinish_true_win_glass_invalid_skips_restart`,
   `onfinish_true_win_glass_cast_fail_skips_restart`) or the WaitDelay
   invalid-return witness. In the full-round trace these rows occur at tick 147
   (trace lines 466–470), and the next `ShuffleDrinksOnBoard` T03 at tick 149
   (lines 492–499) re-deals the deck (`setup_drink_deck ok=true pattern=0
   glasses=3`) after `PlayDrinkToBoard` at tick 148, so no later gameplay
   divergence appears in this scenario. Keep as documented host-model
   limitation until a runtime capture or a scenario that reads glasses between
   the true branch and the next T03 exists.
7. **Still blocked (BLOCKER).** Live original runtime capture and PS4 hardware
   are unavailable on this RDP: `RandomBool` bit-equivalence, the external
   `Start CoinFlip` caller/timing, F1/F2 double-award, and the ordering of
   `WB_CoinFlip`/`coin_flip_start` versus a pending `CS_Battle_Lose` under
   `defer_async_callbacks=true` remain `B_RUNTIME_CAPTURE` and must not be
   claimed as PASS. fix03's 7 defect probes remain open on this pre-fix03 base
   by design.

## Changes

Additive helper evidence/report only on `agent-45/help-fix12` (reset to owner
base `e2019bb3`, no peer commits carried, no source/test edits):

- `reports/helpers/fix12-agent-45.md` — this report (round 2 appendix).
- `reports/evidence/fix12/agent-45/a45_verification_summary.json` — machine-readable
  record of commits, commands, outputs, hashes and residuals.
- `reports/evidence/fix12/agent-45/a45_eventid_audit.py` and
  `a45_eventid_audit.txt` — cross-branch event-id uniqueness audit tool and output.
- `reports/evidence/fix12/agent-45/par03_boundary_summary_a45.json` — committed-vectors
  boundary audit result (171/171).
- `reports/evidence/fix12/agent-45/par03_independent_exe_audit_a45.json` — fresh
  extraction + original-exe audit (216/216 PASS).

## Verification

All commands run on this RDP against `work/a13_src` @ `79316381` and build
`work/a45_build_a13` (CMake/Ninja/mingw g++ 14.2.0, Release, `DG_BUILD_TESTS=ON`):

| Check | Command | Result |
| --- | --- | --- |
| r2 build | `cmake --build work\a45_build_a13 -j 8` | rc=0 (log `work/a13_build_r2.log`; re-run: `ninja: no work to do`) |
| session unit tests | `work\a45_build_a13\bin\dg_gameplay_session_tests.exe` | `Summary: 41/41 tests passed, 0 failed checks`; r2 adds `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed` |
| full ctest | `ctest --test-dir work\a45_build_a13 --output-on-failure -j 8` | `100% tests passed, 0 tests failed out of 201` (26.30 s) |
| r15 full round | `dg_gameplay_session_trace.exe full_round` | 576 rows, 153 ticks, hash `59cf0e5d7ee1cf6e`; LF-normalized sha256 `1f2b3307a4179c2cec49e376b359db9def8ac7ce7ddd3200a46d98aa49fd69fd`, byte-equal to committed trace (35,377 B), 0 diff lines vs r1 |
| r15 seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | 576 rows, 153 ticks, hash `703b4651f574a8a0` |
| p20 playthrough ×2 | `dg_playthrough.exe --repo-root work\a13_src --out … --trace … --summary …` | `ok=1 records=749 body_records=747 final_tick=2795 final_screen=load sha256=2e91704b8769901881209d1d5d93afbce672459f138f0b37a4b955f6a903ca3a`; 102,188 B; run1/run2 byte-identical; summary sha256 `efcbbb78…` |
| p20 trace tool | `p20_trace_tool.py validate/check-golden`, `run_parity.py validate` | all PASS/VALID (749 records, 102,188 B, sha `2e91704b…`) |
| p20 scoring-flow audit | `p20_agent47_scoring_flow_audit.py --trace … --session-trace-hash 59cf0e5d7ee1cf6e` | `checks passed: 79/79`, `RESULT: PASS` |
| reference flow | `DG_P20_21_BUILD_DIR=… python -m unittest tests.parity.test_p20_agent21_reference_flow -v` | Ran 16 tests OK; evidence sha256 `3e6bf8764b8c68ff73701069f29df670d65fce37c70a1cc5914452c743aa8b20` equals a13's |
| p20 parity suite | with `DG_P20_21_BUILD_DIR` / without | `Ran 150 tests OK (skipped=1)` / `Ran 134 tests OK (skipped=2)` (without env the 16 integration tests skip by design) |
| a54 CFG unittests | `python -m unittest discover -s tests/parity -p test_fix12_agent54_bust_player_cfg.py` | `Ran 9 tests OK` |
| StateProbe regen | `dotnet run --project tools/gameplay/state_probe/StateProbe.csproj -c Release --no-build -- --out … --assets Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset` | `loaded=1 failed=0`, 122,642 B, sha256 `efcee283…` (byte-identical to a54) |
| CFG regen | `fix12_agent54_bust_player_cfg.py --probe …` | `ALL PASS witnesses=27 invariants=20 digest=791a876c…`; outputs byte-identical to committed a54 fixtures |
| par03 boundary audit | `par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness work\a45_build_a13\bin\dg_p16_agent5_scoring_conformance.exe --out …` | 171/171 boundary pass, 0 fail, 7/7 defect probes open, stdout sha256 `8cf2019a…` = a13 recorded |
| fresh extraction | `GameplayExtractor --original …\PUKEY_GODDESS_SHOT_TRICK --out work\a45_ge_out\data --clean` | rc=0, packages=3651, loadFailures=0, rootUnavailable=0, 59 data files (23 JSON) |
| par03 exe audit | `par03_independent_exe_audit.py --exe <original exe> --candidate-root work\a13_src --data-dir work\a45_ge_out\data\data --out …` | `checks=216 passed=216 failed=0 verdict=PASS` (evidence 61,551 B, sha256 `06ec50c0…`) |
| event-id audit | `python -X utf8 reports\evidence\fix12\agent-45\a45_eventid_audit.py` | 63/63 headers, no within-branch dups, 1022 only a18 `kGameOverSkipGrowth`, 1023 only a13 `kCoinFlipPressed` |

## Handoff / Next steps

- Owner `agent-31`: a13 r2 (`79316381`) is independently verified on the points
  above and is safe to integrate for the BustPlayer F3/F4 slice and the
  `kCoinFlipPressed=1023` id; note a13's branch is based on the a57 combined
  tree `7602f502`, not on `e2019bb3`, so integration should cherry-pick or merge
  the r1+r2 slice rather than fast-forward the owner branch.
- a13 documentation nit: point the par03 boundary evidence at the committed
  `analysis/parity/par03_boundary_vectors.json` (`c960b677…`) instead of the
  uncommitted `work/a13_par03/par03_boundary_vectors.json` (`cd6d2366…`); result
  is unchanged.
- Residuals for the next runtime-capture round: `RandomBool` bit equivalence,
  external `Start CoinFlip` caller/timing, F1/F2 double-award, deferred
  `CS_Battle_Lose` vs `coin_flip_start` ordering, and normal un-faulted
  `OnFailed` reachability (a13's new test covers faulted/missing scripts; the
  runtime criterion that fires UMG `OnFailed` in the original is still
  unobserved).
- True-branch `Shuffle(false)@3965` / `BP_Glass.Restart@2504` remain
  trace-only in the host model; model the board mutation and invalid/cast-fail
  glass witnesses when a scenario needs glasses immediately after the true
  branch (full round currently re-deals at T03 tick 149, masking any difference).
- No changes were made to `src/`, `tests/`, `tools/` or `analysis/`; if the
  owner wants the residuals fixed in code, that belongs on a follow-up branch
  off a13 r2.
