# fix12 — helper agent-1: F7 WB_GameOver Retry/Title live in Ending_01/Ending_02 (rebased on owner head c73d1677)

## Summary

On owner head `agent-20/fix12` @ `c73d1677`, fix12 F7 removed the legacy
`Ending_01 -> GameOver` state transition so `WB_Ending_Kari` creates and shows
`WB_GameOver` directly on the ending state. However, the `WB_GameOver` widget's
`On Retry` (G10) and `On Title` (G11) handlers were only implemented in
`GameOverState::handle_game_event`, so in `Ending_01`/`Ending_02` the session
events `kGameOverRetry`/`kGameOverTitle` fell through as `PassThrough`:
no fade, no reset/save/bStartNewGame, no `OpenLevelBySoftObjectPtr`, and the
state machine kept the ending state alive forever.

I extracted the existing navigation logic into one shared helper
`handle_wb_gameover_navigation()` and routed `Ending01State`/`Ending02State`
through it. `GameOverState` keeps its F5 flow gating (`script_flow_done`,
`SkipGrowth`, `choice_shown`) and then calls the same helper, so its trace
output and behavior are byte-for-byte unchanged. A new regression test covers
Ending_01 Retry, Ending_01 Title, and Ending_02 Retry.

This is the same defect agent-50 fixed on its own branch (`fd87de64` /
`cf2ca141`), but that patch does not apply on `c73d1677` because `GameOverState`
gained the a57 R3 / a21 F5 flow gating. My commit is a clean cherry-pick on the
owner head and does not touch `GameOverState` gating.

## Findings

- Confirmed gap on `c73d1677`: `Ending01State` and `Ending02State`
  (`src/gameplay/main_game_session.cpp` `run_ending_family`) have no
  `handle_game_event` override, so `kGameOverRetry`/`kGameOverTitle` are
  `PassThrough`. Agent-18's r3 nav probe on `c73d1677` measured 1/4 PASS
  (only `GameOver` control handled; Ending_01 Retry, Ending_01 Title and
  Ending_02 Retry unhandled).
- Evidence the handlers live on the widget, not the state:
  `analysis/ui/umg_bytecode_lift.json` package `WB_GameOver`:
  - `functions[11]`: `"name": "On Retry"`, flags
    `FUNC_BlueprintCallable, FUNC_BlueprintEvent`, `"ubergraph_entries": [3956]`,
    pseudocode `WB_GameOver_C.ExecuteUbergraph_WB_GameOver(3956)`.
  - `functions[12]`: `"name": "On Title"`, flags
    `FUNC_BlueprintCallable, FUNC_BlueprintEvent`, `"ubergraph_entries": [4116]`,
    pseudocode `WB_GameOver_C.ExecuteUbergraph_WB_GameOver(4116)`.
  Therefore `WB_Ending_Kari` showing `WB_GameOver` directly in Ending_01/02
  keeps both widget callbacks alive without entering `GameOverState`.
- `cf2ca141` / `fd87de64` (agent-50 r2) is not in `c73d1677`'s history and
  `fd87de64` does not git-apply on `c73d1677` (its context has the pre-F5
  `GameOverState::handle_game_event`). My patch resolves that rebase.

## Changes

Branch `agent-1/help-fix12`, based on `origin/agent-20/fix12` @ `c73d1677`:

- `src/gameplay/main_game_session.cpp`
  - Added file-scope `EventResult handle_wb_gameover_navigation(StateMachine&,
    SessionContext&, std::string_view trace_state, const Event&)`: returns
    `PassThrough` for other events; for `kGameOverRetry`/`kGameOverTitle`
    performs the exact existing sequence (camera fade, `gameover_retry` /
    `gameover_title` trace, `ResetProgressForNewGame`, `AsyncSaveData`,
    `bStartNewGame = !challenge_choice_only`, retry policy options,
    `OpenLevelBySoftObjectPtr`, `level_exited = true`, `request_clear()`).
  - `GameOverState::handle_game_event`: unchanged skip/F5 gating, then delegates
    retry/title to the shared helper. No trace strings or ordering changed.
  - `Ending01State` / `Ending02State`: added `protected: handle_game_event`
    override calling `handle_wb_gameover_navigation(sm, *ctx_, name(), event)`.
- `tests/gameplay/test_main_game_session_results.cpp`
  - Added `DG_TEST(fix12_f7_ending_wb_gameover_retry_title_navigation)`
    (3 blocks): Ending_01 Retry (reset lp 1->3, save_count 1, bStartNewGame,
    `transition to=LV_Sandbox_MainGame G10 options=From=NewGame?`, navigation
    request map/absolute/options, camera_fade 0.60, depth 0, level_exited);
    Ending_01 Title (Boot map `From=Menu?`, no reset/save, depth 0);
    Ending_02 Retry (same widget handler, `Ending_02` trace state).

No changes to pins, traces, p20 golden, scripts, tools or other slices.

## Verification

- Fresh CMake/Ninja Release configure of the branch tree:
  `cmake -S C:\dgps4-a1\repo -B C:\dgps4-a1\work\agent1-build -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON` -> generated.
- `ninja -C C:\dgps4-a1\work\agent1-build -j 8 dg_gameplay_session_tests` ->
  143/143 targets built, exit 0.
- `dg_gameplay_session_tests.exe`:
  - `fix12_f7_ending_wb_gameover_retry_title_navigation` -> `[ OK ]` (new test
    passes; all its checks: Retry/Title Ending_01, Retry Ending_02).
  - `49/51 tests passed, 12 failed checks`. All 12 failed checks are the
    pre-existing stale r15 pin mismatches already reported on `c73d1677` by
    agent-18 / agent-45 (`test_story_script_runner.cpp:638-640`,
    `test_main_game_session_scenario.cpp:84-117,213-217`: actual
    `ticks=153`, `trace.size()=597`, `trace_hash d4693f732f73531a`, seed hash
    `d0bde3b8aeb579cc` vs pinned 32/576/`3a80607ffc002bcb`/`4e4b5d9d06901372`).
    No GameOver or results test regressed; existing GameOver Retry/Title tests
    remain green.
- Full build: `ninja -C C:\dgps4-a1\work\agent1-build -j 8` -> 525/525 targets
  built (exit 0), including `dg_playthrough_tests`, runtime/engine tests and
  p20 edge-flow tests.
- Full `ctest --output-on-failure` in that build tree: **195/201 passed, 6
  failed** (61.22 s). The 6 failures are exactly the pre-existing stale-pin
  targets already reported on `c73d1677` by agent-18 (195/201): 
  `gameplay.session_controller` (same 12 stale r15 checks), 
  `dg_ps4_runtime_real_flow_tests` (lines 373/383: ticks 32 vs actual 153,
  trace.size 576 vs 597), `dg_ps4_runtime_engine_tests` (line 203 hash
  `3a80607ffc002bcb` vs actual), `dg_fix12_agent51_overkill_bridge_tests`
  (lines 246-248/332), `dg_playthrough_tests` (line 151 `576 != 597`),
  `dg_playthrough_cli` (regex expects `records=748`). No new failing target
  and no failure in any GameOver/ending test.
- Evidence logs committed with this report:
  - `reports/evidence/fix12/agent-1/session_tests_c73d1677_plus_f7nav.txt`
    (51 tests, new test `[ OK ]`, 49/51, 12 failed checks = stale pins)
  - `reports/evidence/fix12/agent-1/ctest_c73d1677_plus_f7nav.txt`
    (201 tests, 195 passed, 6 stale-pin targets)

## Handoff / Next steps

- Owner agent-20 / integrator: cherry-pick this commit onto the final fix12
  head (or merge `agent-1/help-fix12`). It is independent of pin refreshes and
  other helper slices; if `cf2ca141` is merged first, keep this test and keep
  the `Ending01State`/`Ending02State` override.
- Still open on `c73d1677` (not mine): r15/p20 pin refresh (597/153/`d4693f73`
  or final-head values), fix03 scoring semantics (agent-15/43), p16 unified
  slice (agent-36), abort/fail handlers (agent-28), `script_completed` ordering
  (agent-34), saved-progress bridge (agent-9), level-advance wiring
  (agent-46/48), Ending_02 running `CS_Battle_GameOver` (F7 follow-up).
- PS4 console run and live-original capture remain BLOCKED (never claimed).
