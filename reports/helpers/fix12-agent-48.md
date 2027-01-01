# fix12 - agent-48 helper: par03 LP-default residual (ctor LP=0 + reset/new-game row recompute)

## Summary

Helper slice on `agent-48/help-fix12` for task `fix12` (owner agent-31), based
on `origin/agent-55/help-fix12` (`80fff40e`: a57/a51 W1 P03-C overkill bridge,
a49 R2-3 event bridge, a25 F1/F2 result flow, a55 result-UI runtime state).

The unclaimed residual was the par03 LP default: host `ProgressSnapshot`
defaulted `lp = initial_lp = max_lp = 3`, while the original
`BCS_PlayerProgressSubsystem` constructor writes LP/MaxLP = 0 and
`ApplyLevelRow` copies the `DT_PlayerLevelStatus` row LP raw (row 1 LP=0).
The host-only `initial_lp` field is removed, `ProgressSnapshot` now defaults
`lp = max_lp = 0`, and `MemoryProgressService::reset_progress_for_new_game()` /
`start_new_game_with_difficulty()` reproduce the recovered reset path: restore
difficulty, `xp = max(0, xp)`, effective difficulty (demo=false, Hard override
at final game level), `GetEffectiveTotalXP` -> `CalcLevelForXP` -> clamp
`[1, max_player_level]` -> `GetLevelRow` -> `lp = max_lp = row.lp`.

All host tests pass (200/200 ctest, `dg_gameplay_session_tests` 42/42, 150
parity unit tests OK / 1 skipped), the r15 full-round golden is refreshed
(577 entries, `5b6a5a16e2842be3`, seed 12345 `be341f8a870b9932`), and the p20
playthrough trace/golden/active pins are regenerated (748 records, 102210
bytes, sha256 `f22da5248b58f0c1ac58303674e5a8cb9590ba95a52cb50165647d2bd6d72679`;
golden sha256 `296b3a1229bbdbef1ed99a157563da75d67ffde84ae534eaa5f33c3466b9245a`).

## Findings

Original exe anchors (re-verified with pefile 2024.8.26 + capstone 5.0.7,
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151393064, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base 0x140000000; transcript in
`reports/evidence/fix12/agent48/original_exe_lp_anchors.txt`):

- ctor `0x144d11460` @`0x144d11683`: `mov qword ptr [rbx+0x244], rdi` ->
  LP (+0x244) = MaxLP (+0x248) = 0; @`0x144d1168a` level=1, XP=0;
  @`0x144d11695` difficulty byte = 0. Matches
  `analysis/gameplay/p16_agent10_lp_start_evidence.json` B_LP_START.
- `ApplyLevelRow 0x144e05e50` @`0x144e05efc..0x144e05f0d`: reads `row+0x1c`
  (LP) and writes `[rbx+0x248]` (MaxLP) and `[rbx+0x244]` (LP) raw, no base.
  DT_PlayerLevelStatus (`f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf`)
  LP bands: level 1-2 = 0, 3-5 = 1, 6-9 = 2, 10-20 = 3.
- `ResetProgressForNewGame 0x144d273e0` is a wrapper (`call 0x144e106f0` at
  `0x144d273fe`, stores result bool at `[rbx]`).
- `ResetOrTransitionCore 0x144e106f0` reset path `0x144e10cb7..0x144e111ff`:
  saves level +0x24c, XP +0x250, difficulty +0x254; `DeleteOldSave 0x144e11540`;
  restores difficulty byte; `xp = max(0, saved xp)` (`test eax,eax / cmovs`);
  `GetMaxPlayerLevel 0x144e0b670`; if DataTable (+0x2d8) present: shipping demo
  flag `0x144480680` false, Hard override when rule GameLevelCount (+0x120) > 1
  and `[rdi+0x19c] == count`, else difficulty byte; `GetEffectiveTotalXP thunk
  0x144e0ad70`; `CalcLevelForXP 0x144e07fb0`; if table null candidate = saved
  level; clamp `[1, max_level]`; store `[+0x24c]`; `GetLevelRow 0x144e0b130`;
  if row: `ApplyLevelRow 0x144e05e50`.
- `StartNewGameWithDifficulty` exec `0x144d2a650` -> impl `0x144e13350`:
  guards +0x418/+0x419, optional Precheck `0x144e0e300` only when +0x3f0==1,
  saves old difficulty, clears +0x1b0 / +0x1d4, writes difficulty byte +0x254
  (shipping demo flag false, so argument kept), calls ResetOrTransitionCore,
  restores old difficulty on failure, notifies owner `0x142f057b0` /
  `0x144e124c0`; no extra LP write.

Host defects on `80fff40e`:

- `src/gameplay/main_game_session.h` `ProgressSnapshot` had `lp = 3`,
  `initial_lp = 3`, `max_lp = 3`; `MemoryProgressService::reset_progress_for_new_game`
  and `start_new_game_with_difficulty` simply restored `initial_lp` without
  recomputing level or applying the level row LP. Fresh `MemoryProgressService`
  therefore reported `get_lp() == 3` instead of 0, and the r15 GameOver reset row
  recorded `K[40] @1252 lp=3`.
- `p20_agent21_reference_flow/run_reference_flow.py` `DRIVER_LIBS` was missing
  `dg_event_runtime` / `dg_story` / `dg_gameplay_rules` on the combined W1 tree
  (`main_game_session.cpp` calls `dg::event_runtime::apply_fam_overkill`), so
  the reference-flow integration tests failed to link; fixed in this slice.
- The committed p20 trace at `80fff40e` was stale relative to the tree (its
  summary lacked the R2-3 routed-event counters and had
  `script_commands_executed=1032`); regenerating on the current tree adds those
  counters (1037, 56 executions, 0 faults), so the fresh trace sha changes for
  that pre-existing drift plus the LP line. Save/load digests are unchanged
  (`GameData.sav` 4623 B `7d65aa32...`, `SystemData.sav` 1869 B `d007c2b8...`,
  `GameUserSettings.ini` 464 B `e57b3c0a...`).

## Changes

- `src/gameplay/main_game_session.h`: `ProgressSnapshot.lp = 0`,
  `max_lp = 0`, removed host-only `initial_lp`; declared private
  `reset_recovered_progress_baseline()`.
- `src/gameplay/main_game_session.cpp`: implemented
  `reset_recovered_progress_baseline()` using
  `rec_scoring::default_level_rows()`, `Rule()`, `PlayerState` probe +
  `get_difficulty(probe, &rule, false)`, `effective_total_xp`,
  `calc_level_for_xp`, `max_player_level`, clamp `[1, max]`, `get_level_row` ->
  `snapshot_.max_lp = snapshot_.lp = row->lp`; `total_xp = max(0, xp)`.
  `reset_progress_for_new_game()` and `start_new_game_with_difficulty()`
  (difficulty written before recompute) call it while keeping run_alcohol=0 /
  fam_won=false / start_new_game / counters behaviour.
- Tests updated and expanded:
  `tests/gameplay/test_main_game_session_evidence.cpp` (default LP=0/level=1/XP=0,
  reset/start recompute, fresh rig LP=0),
  `tests/gameplay/test_main_game_session_results.cpp` (GameOver retry LP=0 +
  trace row `lp=0`; explicit LP setup in `r15_cheer_bust_routing_player`;
  reset matrix: XP=0 -> L1 LP0, Normal XP=63 -> L3 LP1, Hard XP=63 -> L2 LP0,
  Hard XP=71 -> L3 LP1, Normal XP=413 -> L10 LP3, XP=-25 -> 0/L1/LP0),
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp` (hash/comment refresh).
- Trace/parity artifacts refreshed:
  `analysis/gameplay/r15_full_round_trace.txt` (only seq 574 `lp=3`->`lp=0`
  and `hash=` changed; 577 entries, 34833 B LF, sha256
  `771132201964e9c3b3515e5237f73b36faa2f0e8ef7008f48f9fee71d9df2719e`),
  `analysis/parity/p20_full_playthrough.trace.jsonl` (748 records / 746 body /
  102210 B, sha256 `f22da5248b58f0c1ac58303674e5a8cb9590ba95a52cb50165647d2bd6d72679`;
  body differs only at line 711 `lp=0`; header evidence + summary counters
  refreshed), `analysis/parity/p20_trace_golden.json` (2596 B, sha256
  `296b3a1229bbdbef1ed99a157563da75d67ffde84ae534eaa5f33c3466b9245a`).
- Tools/tests re-pinned:
  `tools/parity/p20_agent47_scoring_flow_audit.py` +
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` (hash 577 entries,
  `5b6a5a16e2842be3`, seed `be341f8a870b9932`),
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` +
  `tests/parity/test_p20_agent21_reference_flow.py` (driver libs, bar_round
  577/`5b6a5a16e2842be3`, ticks 606/608).
- Docs updated: `docs/gameplay/scoring_recovered.md` (host now mirrors ctor LP=0
  and reset recompute; initial_lp removed), `docs/gameplay/session_controller.md`
  (passed bounds, ProgressSnapshot, trace golden, test counts),
  `docs/parity_playthrough.md` (bar_round/audio/composition/counters/reference
  hashes/validation outputs/limitations; historical analysis/parity evidence
  snapshots noted).
- Evidence added under `reports/evidence/fix12/agent48/`:
  `original_exe_lp_anchors.txt`, `p07_validate_exe_a48.txt`,
  `p20_agent31_acceptance_a48.json`, `p20_agent35_acceptance_audit_a48.json`,
  `p20_agent9_host_integration_a48.json`.

## Verification

- Configure/build (fresh dir `C:\dgps4-a48\work\build_fix12_a48`, MinGW g++
  14.2.0, CMake, Ninja, Release, `-DDG_BUILD_TESTS=ON`):
  `ninja -C work/build_fix12_a48 -j 8` -> linked all targets, exit 0.
- `ctest --test-dir work/build_fix12_a48 -j 4` ->
  `100% tests passed, 0 tests failed out of 200` (final run saved in
  `work/a48_ctest_final.txt`).
- `dg_gameplay_session_tests.exe` -> `Summary: 42/42 tests passed, 0 failed checks`.
- `dg_gameplay_session_trace.exe full_round` ->
  `574|32|reset_progress_for_new_game|GameOver|K[40] @1252 lp=0`,
  `ticks=32`, 577 entries, `hash=5b6a5a16e2842be3`; `--seed 12345` ->
  `be341f8a870b9932` (34833 B, sha256
  `ce2417c9d8059a5eb56f24624f4558fb64db8bd39712076115ad1baf93ed1a3d`).
- `dg_playthrough.exe --repo-root repo --out <dir>`: 3 fresh runs all
  `ok=1 records=748 body_records=746 final_tick=2674 final_screen=load sha256=f22da5248b58f0c1ac58303674e5a8cb9590ba95a52cb50165647d2bd6d72679`;
  committed trace byte-identical (`identical True`).
- `python tools/parity/run_parity.py validate --trace analysis/parity/p20_full_playthrough.trace.jsonl`
  -> `VALID ... records=748 ... sha256=f22da524...`.
- `python tools/parity/p20_trace_tool.py validate` -> `PASS ... bytes=102210 records=748`.
- `python tools/parity/p20_trace_tool.py determinism --trace run1 --trace run2`
  -> `identical=true sha256=f22da524... bytes=102210 records=748`.
- `python tools/parity/p20_trace_tool.py check-golden ...` ->
  `PASS golden=p20.full_playthrough trace_sha256=f22da524... bytes=102210 records=748`.
- `python tools/parity/p20_build_av_cue_table.py --check` -> `OK ... sha256=5c38fa85... bytes=25213`.
- `python tools/parity/p20_agent47_scoring_flow_audit.py --trace analysis/parity/p20_full_playthrough.trace.jsonl`
  -> `checks passed: 79/79 RESULT: PASS`.
- `python tools/parity/p20_agent31_acceptance.py run --runner-cmd "<dg_playthrough.exe> --repo-root {repo} --out {out}" --runs 2 --json --out reports/evidence/fix12/agent48/p20_agent31_acceptance_a48.json`
  -> `pass: true`, checks runs_completed/determinism/acceptance_all_runs ok,
  both runs `f22da524...` 102210 B.
- `python tools/qa/p20_agent35_acceptance_audit.py --repo-root . --binary <dg_playthrough.exe> --work-dir <fresh> --out reports/evidence/fix12/agent48/p20_agent35_acceptance_audit_a48.json`
  -> `verdict: PASS` (the audit still reports its previously known static gap
  `eventscript_vm_not_linked` plus other documented gaps as gaps, not hard
  failures; same as before this slice).
- `python tools/parity/p20_agent9_host_integration_check.py --repo . --playthrough-exe <exe> --boot-harness-exe <boot_exe> --work-dir <fresh> --build-dir work/build_fix12_a48 --out reports/evidence/fix12/agent48/p20_agent9_host_integration_a48.json`
  -> `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=f22da524... records=748`.
- `python -m unittest tests.parity.test_p20_agent31_acceptance tests.parity.test_p20_agent9_host_integration tests.parity.test_p20_trace_tool tests.parity.test_p20_agent47_scoring_flow_audit tests.parity.test_p20_agent21_reference_flow`
  -> `Ran 150 tests ... OK (skipped=1)` (with
  `DG_P20_21_BUILD_DIR=C:\dgps4-a48\work\build_fix12_a48`).
- `python tools/gameplay/p07_validate.py --exe <shipping exe>` ->
  `[data] hashes 5/5 PASS; [vectors] 414/414 PASS; [dossier] items 30/30 PASS;
  [constants] 111/111 PASS; [exe] sha256/size + image_base + fingerprints 88/88
  + data_checks 14/14 PASS; OVERALL PASS`.
- Not run / BLOCKED: console/PS4 execution and live original runtime capture
  (`B_RUNTIME_CAPTURE`) are unavailable on this host; no claim of live original
  parity is made. `par03_boundary_audit.py` / `par03_independent_exe_audit.py`
  are not present on base `80fff40e` (helper branches only), so they were not
  run here.

## Handoff / Next steps

- Owner agent-31 (and agent-20/agent-42 integration): cherry-pick the single
  commit of `agent-48/help-fix12` onto the integrated candidate. Touch points
  are `main_game_session.h/.cpp`, the affected C++ test pins, the parity
  audit/reference-flow tools, regenerated r15/p20 trace+golden, and docs. If
  another branch changed the same session tests or golden hashes, resolve by
  keeping its logic and taking the LP=0 expectations (`get_lp()==0`,
  `max_lp()==0` for fresh/reset level 1) plus the regenerated hashes
  (`5b6a5a16e2842be3`, seed `be341f8a870b9932`, p20 sha `f22da524...`).
- Historical helper artifacts that still quote `9f4a407c8322093e` / older p20
  hashes (`reports/helpers/fix12-agent-*.md`, `analysis/parity/p20_agent9_host_integration.json`,
  `p20_agent35_acceptance_audit.json`, `p20_agent31_full_run_acceptance.json`,
  `p20_agent47_p86_scoring_flow_evidence.json`, `p20_agent21_reference_flow_evidence.json`)
  are snapshots of earlier helper runs; fresh reruns against the current trace
  are saved under `reports/evidence/fix12/agent48/`. Re-run
  `tools/parity/p20_agent47_scoring_flow_audit.py` and
  `p20_agent21_reference_flow` tests after any further merge that changes the
  bar_round trace.
- Residual limits of this slice: host always uses compiled
  `default_level_rows()` (original null-DataTable fallback `candidate=saved
  level` and skip `ApplyLevelRow` are not separately modelled), and only the LP
  / MaxLP outputs of `ApplyLevelRow` are mirrored (original also writes +0x23c,
  +0x278, +0x234, +0x264, +0x268, owned by other slices).
- Remaining blocker: `B_RUNTIME_CAPTURE` (live original confirmation that no
  gameplay code calls `SetLP 0x144e12ae0` after new-game creation and that
  reset produces LP=0 in the real runtime). Also
  `B_BP_BYTECODE`/double-award question and retry-option live writer timing
  remain BLOCKED per the task thread; do not mark those PASS.
