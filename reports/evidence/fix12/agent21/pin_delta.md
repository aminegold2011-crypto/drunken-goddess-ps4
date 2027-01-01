# Stale pin refresh (bf31797d + a18 8898db4e only)

Before refreshing, `dg_gameplay_session_tests.exe` was 44/46 with exactly 8
failed checks, all stale expectations (got 581 / 090192b9b954a3d9 vs pinned
568 / aa251774ca587d40; seed 12345 got dcf65f02bf92e7c2 vs 11582cb9482299e1).
`ctest -j 8` was 196/201; the 5 failures were the same stale pins in:
`gameplay.session_controller` (#137), `dg_ps4_runtime_real_flow_tests` (#185,
size 568), `dg_ps4_runtime_engine_tests` (#186, hash),
`dg_fix12_agent51_overkill_bridge_tests` (#190, lines 242/243/330),
`dg_playthrough_cli` (#200, regex records=741 body_records=739).

| file | location | old pin | new pin |
|---|---|---|---|
| tests/playthrough/CMakeLists.txt | L29 PASS_REGULAR_EXPRESSION | records=741 body_records=739 | records=754 body_records=752 |
| tests/gameplay/test_story_script_runner.cpp | L514-515 | size 568, hash aa251774ca587d40 | size 581, hash 090192b9b954a3d9 |
| tests/gameplay/test_main_game_session_scenario.cpp | L84-85 | size 568 (first/second) | size 581 |
| tests/gameplay/test_main_game_session_scenario.cpp | L99 | hash aa251774ca587d40 | hash 090192b9b954a3d9 |
| tests/gameplay/test_main_game_session_scenario.cpp | L112 | last line prefix 568 | last line prefix 581 |
| tests/gameplay/test_main_game_session_scenario.cpp | L197 | seed 12345 size 568 | seed 12345 size 581 |
| tests/gameplay/test_main_game_session_scenario.cpp | L201 | seed 12345 hash 11582cb9482299e1 | seed 12345 hash dcf65f02bf92e7c2 |
| tests/ps4_app/test_runtime_real_flow.cpp | L380 | trace size 568 | trace size 581 |
| tests/ps4_app/test_runtime_engine.cpp | L198 | gameplay_trace_hash aa251774ca587d40 | gameplay_trace_hash 090192b9b954a3d9 |
| tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp | L242-243 | size 568, hash aa251774ca587d40 | size 581, hash 090192b9b954a3d9 |
| tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp | L330 | status hash aa251774ca587d40 | status hash 090192b9b954a3d9 |

Comments near the changed pins were updated to explain the +13 GameOver rows.
These values are composition-dependent and must not be applied to a combined
candidate containing additional trace-changing slices (a13/a25/F7/...).
