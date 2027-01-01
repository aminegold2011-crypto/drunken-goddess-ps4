# fix12c — F6 GetRetryOpenLevelOptions truth table + current_game_level + LP residual + add_battle_xp

## Summary

OWNER agent-22 delivered slice C of fix12 on branch `agent-22/fix12c`
(base `origin/agent-20/fix12` @ `c73d1677`) with:
- F6 `GetRetryOpenLevelOptions` (`0x144e65a70` impl, thunk `0x144d208e0`)
  precedence/truth table, `ChallengeCheck` (`0x144e0c370`) semantics,
  `current_game_level` getter/setter and final-level Hard difficulty forcing,
  duplicated consistently across `scoring_recovered`, the `scoring_ui` result
  composition and the `SessionContext` policy default.
- LP residual from helper agent-48 (`ab00b798`, integrated as `522ffa49`):
  `ProgressSnapshot` ctor default LP=0 / max_lp=0 matching `0x144d11460`
  @`0x144d11683` (LP `+0x244` = MaxLP `+0x248` = 0, level=1, XP=0,
  difficulty=0), removal of the host-only `initial_lp` member, and
  reset/new-game recompute of effective XP/level/DT row LP through
  `ApplyLevelRow` `0x144e05e50`.
- Independent F6 verification and producer-side writer evidence from helper
  agent-40 (`4a3b7e1d`, integrated as `808420a3`), plus a new fix12c witness
  ledger/test cross-checking 64 base truth-table rows, 210 raw-byte edge rows,
  the a22 reader probe and the a40 writer probe.
- Verified `MemoryProgressService::add_battle_xp` forwards
  `current_game_level` and delegates to `rec_scoring::add_battle_xp` with the
  DT `DT_PlayerLevelStatus` rows and recovered rule.
- Fresh deterministic r15/p20 pins and helper evidence on this exact tree;
  full host build and 201/201 ctest pass. Live original-exe live-timing and
  runtime-capture residuals are documented as BLOCKED, not claimed as passes.

## Findings

### F6 recovered reader semantics (original exe static evidence)

- Implementation `0x144e65a70..0x144e65be6`, thunk `0x144d208e0`,
  `ChallengeCheck` `0x144e0c370`; strings `From=Continue?` @`0x14793e968`,
  `From=NewGame?` @`0x14793e988`; Shipping demo flag `0x144480680` is false.
- Precedence:
  1. No game instance (`0x143d87310 == null`) or no subsystem (`0x144da8e20 ==
     null`) -> `From=NewGame?`.
  2. `ChallengeCheck(subsystem, challenge_flag_3f0, demo_build)` requires the
     low byte of `subsystem+0x3f0` to equal 1 (not merely non-zero) and the
     demo flag false; challenge -> `""`.
  3. `continue_flag_1b7` low byte != 0 -> `From=Continue?`, checked before
     `+0x1d4`/`+0x1b5`.
  4. `flag_1d4` low byte != 0 or `flag_1b5` low byte != 0 -> `""`.
  5. Else -> `From=NewGame?`.
- Truth table (`has_gi x 32` flag combinations, 64 base rows): `From=NewGame?`
  49, `From=Continue?` 4, `""` 11 (only the 8 GI/subsystem-present challenge
  rows plus 3 rows with `has_gi=1, subsystem=1, challenge=0, continue=0,
  flag_1d4=1/flag_1b5 in {0,1}` and `1,1`).
  With `challenge_choice_only` forcing `+0x3f0 == 1`, all subsystem-present
  rows become `""`; GI/subsystem-absent rows stay `From=NewGame?`.
- a22 original-exe probe evidence (`reports/evidence/fix12/agent22/retry_open_level_options_probe.json`):
  65/65 byte checks, 10/10 call checks, 2/2 lea checks, 10/10 U16 vector
  checks, 32 truth rows + 13 extra cases (counts `From=NewGame?` 17, `""` 11,
  `From=Continue?` 4).
- a40 producer-side writer probe (`reports/evidence/fix12/agent-40/retry_writers_probe.json`,
  canonical sha256 `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`):
  `named_entries 7/7`, `byte_anchors 115/115`, `call_checks 19/19`,
  `pdata_chunks 9/9`, `xrefs 10/10`; 35 writer sites and 15 decoys analyzed;
  `+0x3f0` has a single writer `0x144e134b7` (callers `0x144e0dfe8`/
  `0x144e0e049` `dl=1`, `0x144e0e3c5` tail-jmp `dl=0`);
  `ResetProgressForNewGame`/`ResetOrTransitionCore` never writes `+0x3f0`;
  the 16-case post-reset outcome table matches reader precedence: `""` 8,
  `From=NewGame?` 6, `From=Continue?` 2.
- `current_game_level` defaults to 1 in `ProgressSnapshot`;
  `get_difficulty` forces Hard (1) when `current_game_level ==
  game_level_count` (default 5); reset compares saved level against the game
  level count (`0x144e11193..a0`).

### LP residual and add_battle_xp

- Original ctor `0x144d11460` @`0x144d11683` sets LP `+0x244` = MaxLP `+0x248`
  = 0, level 1, XP 0, difficulty 0. The host-only `initial_lp` member and its
  `initial_lp=3` default are removed from `src/` and tests.
- `ApplyLevelRow` `0x144e05e50` copies `row+0x1c` (LP) into both `+0x248`/
  `+0x244`; reset path `ResetOrTransitionCore` `0x144e106f0` (thunk
  `0x144d273e0`) and `StartNewGameWithDifficulty` `0x144e13350` recompute
  effective difficulty/XP/level then apply the DT row. Verified reset matrix:
  XP=0 -> L1/LP0; Normal XP=63 -> L3/LP1; Hard XP=63 -> L2/LP0; Hard XP=71 ->
  L3/LP1; Normal XP=413 -> L10/LP3; XP=-25 -> L1/LP0. The r15 reset trace row
  now records `K[40] @1252 lp=0`.
- `MemoryProgressService::add_battle_xp` (`src/gameplay/main_game_session.cpp`)
  snapshots `PlayerState` (total XP, difficulty, `current_game_level`, level,
  LP) and calls `rec_scoring::add_battle_xp` with the 20-row
  `DT_PlayerLevelStatus` table and recovered rule (run alcohol always
  consumed/zeroed, amount <= 0 early-out, XP clamp, only level-up, LP carry
  clamp); the GameOver growth flow routes through the service. Existing
  `r15_progress_add_battle_xp_recovered_semantics` passes.

### Blocked / unverified residuals (truthful)

- `B_RETRY_OPTION_BYTES`: static writer sites and post-reset outcomes are
  pinned, but live per-result byte state at `GetRetryOpenLevelOptions` time
  was not captured from the original runtime (`B_RUNTIME_CAPTURE`). No fake
  pass is claimed.
- `B_RUNTIME_CAPTURE`: all F6/LP evidence here is static original-exe bytes
  plus recovered probes/vectors/unit tests; no live original runtime capture
  or PS4 console capture was performed.
- `B_SHOW_GROWTH_LEFT`: `ShowGrowthScreenLeftOnly` slot-84 thunk body remains
  undecoded; field names for `+0x1b0/+0x1b4/+0x1b6/+0x1c8` remain unrecovered;
  PS4 console parity is PENDING.
- Original exe is absent on this host: `C:\dgps4-cache` is absent,
  `python bin\ps4-fetch.py locate` reports `ready=no`, and no
  `*Shipping.exe` exists under `C:\dgps4-a22`. Live exe probe reruns could
  not run here; committed probe evidence from helper VMs was validated
  offline.

## Changes

- `src/gameplay/scoring_recovered.{h,cpp}`: F6 `challenge_check` /
  `get_retry_open_level_options` precedence, `current_game_level` (default 1),
  final-level Hard forcing, LP reset/apply-row behavior, `add_battle_xp`
  service helper semantics.
- `src/scoring_ui/recovered_result_composition.cpp`: keeps the UI duplicate of
  F6 policy aligned with `scoring_recovered`.
- `src/gameplay/main_game_session.{h,cpp}`: `ProgressSnapshot` LP=0/max_lp=0
  ctor defaults (removed `initial_lp`), `current_game_level` getter/setter,
  reset/new-game DT-row LP recompute, `retry_open_level_options` default over
  `SessionContext::retry_*` mirrors, `MemoryProgressService::add_battle_xp`.
- `tests/gameplay/test_main_game_session_evidence.cpp`: added
  `fix12c_f6_retry_open_level_witness_table` (64 base rows across
  `rec_scoring` / `scoring_ui` / `SessionContext`; 210 raw-byte edge rows
  including -1, 0, 1, 2, 0xFF, 0x100, 0x101; challenge-forcing, demo bypass,
  GI/subsystem short-circuit). `tests/gameplay/CMakeLists.txt` links
  `dg_scoring_ui` into `dg_gameplay_session_tests`.
- `tests/gameplay/test_main_game_session_results.cpp`: LP ctor/reset/new-game
  recompute assertions and r15 reset row `lp=0`.
- `tools/parity/fix12_agent22c_retry_witness_ledger.py`: deterministic
  witness ledger + cross-check tool; emits
  `reports/evidence/fix12/agent22c/f6_witness_ledger.{json,txt}` (PASS,
  problems=[]).
- Integrated helper deliverables: agent-40 probe tool/evidence/tests/report
  (`tools/parity/fix12_agent40_retry_writers_probe.py`,
  `tests/parity/test_fix12_agent40_retry_writers_probe.py`,
  `reports/evidence/fix12/agent-40/*`, `reports/helpers/fix12-agent-40.md`)
  and agent-48 LP evidence/report (`reports/evidence/fix12/agent48/*`,
  `reports/helpers/fix12-agent-48.md`).
- Refreshed pins/traces/goldens and evidence on this tree:
  `analysis/gameplay/r15_full_round_trace.txt` (597 entries, 153 ticks, hash
  `a6ce4727d645f155`; normalized LF 37,533 B, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`; raw
  Windows CRLF 38,134 B sha256 `bc828fb2...`), seed 12345
  (597/153/`581e1b878bc2cfbb`), `analysis/parity/p20_full_playthrough.trace.jsonl`
  (769 records / 767 body / 106,311 B / sha256
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`),
  `analysis/parity/p20_trace_golden.json` (2,624 B, sha256
  `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`), and
  p20 helper evidence JSONs (agent-9, agent-21, agent-31, agent-35).
- Tests/tools pin updates: `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/playthrough/test_playthrough.cpp` + `CMakeLists.txt`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`.
- Docs: `docs/gameplay/scoring_recovered.md` (F6/LP/add_battle_xp/blockers),
  `docs/gameplay/session_controller.md` (current pins, LP=0 semantics, F6
  witness ledger, blocked residuals), `docs/parity_playthrough.md` (769/767/
  106,311/f1d10cba, 597/a6ce, 13 audio cues, helper refresh notes).
- Evidence `reports/evidence/fix12/agent22c/`: `f6_witness_ctest.txt`,
  `f6_witness_ledger.json` (64,936 B, sha256 `a5995d59...`),
  `f6_witness_ledger.txt` (6,203 B, sha256 `55b346c2...`),
  `ctest_full_fix12c.txt`, `p07_validate_offline.txt`,
  `a40_writers_probe_offline.txt`, `a40_writers_probe_unittest.txt`,
  `p20_agent21_unittest.txt`.

## Verification

- Build: CMake + Ninja Release, MinGW g++ 14.2.0, `C:\dgps4-a22\work\build_fix12c`
  with `-DDG_BUILD_TESTS=ON`.
- Full host tests: `ctest --test-dir C:\dgps4-a22\work\build_fix12c
  --output-on-failure -j 8` -> **100% tests passed, 0 tests failed out of 201**
  (24.91 s; saved `reports/evidence/fix12/agent22c/ctest_full_fix12c.txt`).
- Session target `dg_gameplay_session_tests`: **51/51** tests pass; witness
  test prints `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49
  continue=4 empty=11` (observed by ledger, `checked=True`).
- Witness ledger: `python tools\parity\fix12_agent22c_retry_witness_ledger.py`
  -> `verdict: PASS`, `problems: none`, rerun byte-identical (JSON and TXT).
- Offline scoring validator: `python tools\gameplay\p07_validate.py` ->
  `hashes 5/5 PASS`, `vectors 414/414 PASS units=30`, `dossier 30/30
  resolved=18 partial=12 blocked=0`, `constants 111/111 PASS`, `OVERALL PASS`.
- a40 offline check: `python tools\parity\fix12_agent40_retry_writers_probe.py
  --check-offline reports\evidence\fix12\agent-40\retry_writers_probe.json` ->
  `OFFLINE CHECK PASS` (`named_entries=7/7 byte_anchors=115/115
  call_checks=19/19 pdata_chunks=9/9 xrefs=10/10 outcome_rows=16`, exe skipped).
  `python -m unittest tests.parity.test_fix12_agent40_retry_writers_probe` ->
  10 tests OK (1 skipped: original exe not present).
- p20 full playthrough: regenerated twice deterministic ->
  `dg_playthrough_cli` golden pass; `run_parity.py validate` records=769
  sha256=f1d10cba...; `p20_trace_tool.py validate` PASS bytes=106311
  records=769; `p20_trace_tool.py determinism` identical=true;
  `check-golden` PASS.
- p20 helper reruns on this tree: `p20_agent47_scoring_flow_audit.py` ->
  `checks passed: 79/79`, `RESULT: PASS`; `test_p20_agent47_scoring_flow_audit.py`
  + `test_p20_agent21_reference_flow.py` -> 9 tests OK (1 skipped) and
  `test_p20_agent21_reference_flow.py` -> 16 tests OK; agent-21 reference flow
  -> 63/63 checks, 817 records/146,282 B, sha256 `f0c5b600...`, 2 runs
  identical; agent-31 acceptance -> PASS 2 runs identical sha256 `f1d10cba...`,
  106,311 B; agent-9 host integration -> PASS 10/10, trace sha256 `f1d10cba...`,
  769 records; agent-35 acceptance audit -> PASS (8 documented gaps).
- Summary counters captured from fresh p20 trace: records 769, body_records
  767, final_tick 2795, session_entries 597, session_ticks 153,
  session_trace_hash `a6ce4727d645f155`, audio_cue_bgm 4, audio_cue_one_shot 9,
  audio_cue_records 13, audio_cue_scripts 4, script_dispatches 56, result_bound
  37, result_status_rows 4, search_log_hash `6851bd110e522968`,
  av_cue_table_sha256 `5c38fa85...`.
- Helper branches refresh: `origin/helpers/fix12c/agent-{1,10,19,24,38,39,40,48}`
  are FLEET marker-only commits (no report/code payload); no
  `agent-*/help-fix12c` branches were pushed at validation time. a1 and a39
  announced independent fix12c helper slices in fleet chat; their results are
  not included here.

## Handoff / Next steps

1. Integrators: merge `agent-22/fix12c` (base `c73d1677`, commits `808420a3`,
   `522ffa49`, plus the delivery commit) into the final fix12 union. Expected
   post-merge pins: r15 597/153/`a6ce4727d645f155`; seed 12345
   `581e1b878bc2cfbb`; p20 769 records / 767 body / 106,311 B /
   `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`.
2. If helper agent-1 (`agent-1/help-fix12c`) or agent-39 (`agent-39/help-fix12c`)
   push independent slice branches after this delivery, cherry-pick and re-run
   `ctest`, the witness ledger, p20 validation/golden and the p07 offline
   validator; do not duplicate their work blindly.
3. On a host with `C:\dgps4-cache\original` restored, rerun:
   - `python tools\parity\fix12_agent22_retry_open_level_options.py` for a live
     F6 reader probe;
   - `python tools\parity\fix12_agent40_retry_writers_probe.py --check ...`
     for live writer byte anchors;
   - `python tools\gameplay\p07_validate.py --exe` for exe hash/fingerprints;
   - the full ctest and p20 helper suite on the exact head.
4. Keep `B_RETRY_OPTION_BYTES`, `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT` and
   PS4 console parity open until a live runtime capture / console run supplies
   evidence; never promote static evidence to a live pass.
