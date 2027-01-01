# fix12 owner base `e2019bb3` — stale pins after merging a16 + a25

Reproduced on a clean worktree of `origin/agent-31/fix12` @
`e2019bb368bbc7bafa36161aa157658d698625ba` (build
`work/fix12_agent22/owner_clean_build`); outputs in
`owner_clean_base_failures.txt`. Root cause: merge commit `7b6872e1`
("merge agent-25 P03-C overkill wiring ... onto a16/a49 base") kept
`d0f86b3d` (a16/a49) versions of the trace pins and dropped a25's refreshed
pins (`a5269a8d`: 566 / `1f78bbcd77032a08`, playthrough 739 records), while the
merged code contains both a16's +2 lines (CS_Battle_Lose args line, WB_CoinFlip
+ WaitDelay lines) and a25's +6 overkill lines.

Agent-22 changes on top of `e2019bb3` do not alter these values: the clean
owner worktree and `agent-22/help-fix12` produce identical outputs below.

## Fresh combined values (a16 + a25 + a22 add_battle_xp/current_game_level)

- `run_full_round_scenario()` seed 20261229: **568** entries, ticks 32, hash
  `aa251774ca587d40`; last line
  `568|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`;
  `victory_coin|BustBartender|base=800 coins=1600 resolved=true unresolved=`;
  `add_coin|BustBartender|amount=1600 coin=0->1600`.
  Trace file sha256 `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`
  (34,063 B, 572 lines incl. 4 footer lines).
- `run_full_round_scenario(12345)`: **568** entries, hash
  `11582cb9482299e1`.
- `dg_playthrough`: `ok=1 records=741 body_records=739 final_tick=2674
  final_screen=load
  sha256=f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`;
  summary counters `session_entries=568`, `session_ticks=32`,
  `script_commands_executed=1089`, `script_faults=0`.

## Stale pins to refresh (values above)

| File | Current stale pin | Fresh value |
| --- | --- | --- |
| `tests/gameplay/test_story_script_runner.cpp:514-515` | 562 / `0518e3a233655d38` | 568 / `aa251774ca587d40` |
| `tests/gameplay/test_main_game_session_scenario.cpp:84-85,97,101,112` | 562 / `0518e3a233655d38`, last seq 562 | 568 / `aa251774ca587d40`, last seq 568 |
| `tests/gameplay/test_main_game_session_scenario.cpp:172,174` | victory `base=0 coins=0`, add_coin `amount=0 coin=0->0` | `base=800 coins=1600`, `amount=1600 coin=0->1600` |
| `tests/gameplay/test_main_game_session_scenario.cpp:199,203` | 562 / `41db792585b3d4c9` | 568 / `11582cb9482299e1` |
| `tests/ps4_app/test_runtime_real_flow.cpp:380` (comment 376-379) | `round.trace.size() == 562` | 568 |
| `tests/ps4_app/test_runtime_engine.cpp:195` | `gameplay_trace_hash == 0518e3a233655d38` | `aa251774ca587d40` |
| `tests/playthrough/CMakeLists.txt:29` | `records=735 body_records=733` | `records=741 body_records=739` |
| `tests/parity/test_p20_agent21_reference_flow.py:243,246` | entries 566 / `1f78bbcd77032a08` (a25-only) | combined trace has 568 / `aa251774ca587d40`; p20 flow metrics need re-capture |
| `tests/parity/test_p20_agent47_scoring_flow_audit.py:110-111` | session_entries 566 / `1f78bbcd77032a08` | 568 / `aa251774ca587d40` |
| `tools/parity/p20_agent47_scoring_flow_audit.py:65` (`P86_SESSION_TRACE_HASH`) | `1f78bbcd77032a08` | `aa251774ca587d40` (and fix seed-12345 constant `5f1362b3cb90180d` -> `11582cb9482299e1` where asserted) |
| `analysis/parity/p20_trace_golden.json` (`records: 739`, `record_counts`) | 739 records (739-line `p20_full_playthrough.trace.jsonl`) | validate against a fresh combined `dg_playthrough` trace (741 records / 739 body; `record_counts` + `cues` + header screens shift by the 6 overkill events) |
| `analysis/parity/p20_agent9_host_integration.json`, `p20_agent21_reference_flow_evidence.json`, `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent47_p86_scoring_flow_evidence.json` | 739 / 737 / 1f78bbcd / 0ff5ad29 / a3b3cb8e (a25-only) | re-run `tools/qa/p20_agent35_acceptance_audit.py`, `tools/parity/p20_agent47_scoring_flow_audit.py`, `tools/parity/p20_agent21_reference_flow/run_reference_flow.py --refresh` (or owner equivalent) on the combined tree |

Also refresh the descriptive comments in those test files and
`docs/parity_playthrough.md` (739-record wording) once the goldens are
re-captured. `tools/parity/fix12_agent22_retry_open_level_options.py` and
`tools/gameplay/p07_validate.py --exe` are independent of these pins and stay
PASS.
