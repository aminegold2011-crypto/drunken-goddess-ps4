# fix12d — agent-33 helper report (forward-integration preview on agent-20/fix12 f6a226f7 + owner-head gap audit)

## Summary

Helper work for board task `fix12d` (owner a60, F7 endings / `Ending_01`/`Ending_02` WB_GameOver Retry/Title preservation / separate ShowEnding-HideEnding fades + dedup endings counters / T29 legac hooks), delivered on branch `agent-33/help-fix12d`.

Instead of a competing final tree, my branch is a **forward-integration preview on `origin/agent-20/fix12` = `f6a226f7`** (the current fix12 integration head, which already contains a6 retry-save-state, a48 LP residual `522ffa49`/`04cb1fcf`, a11/a49/a50 helper slices from fix12d). It is built from cherry-picks of the fix12d helper slices plus two integration commits of my own:

1. **Real a6 × fix12d integration defect found and fixed (`28cbe724`).** On `f6a226f7`, `GameOverState` runs the recovered agent-6 retry-save-state transition (`ResetProgressForNewGame 0x144e106f0`, `retry_reset_state` trace row, SessionContext mirrors). The fix12d shared WB_GameOver Retry handler extracted from the older tree did **not** carry that block. A naive merge would make `Ending_01`/`Ending_02` Retry skip the retry-state transition while `GameOver` ran it — a real divergence for any `RetryFrom*OnRetry` engaged run. I extracted it into `project_retry_save_state()` (src/gameplay/main_game_session.cpp) called by the shared handler, so GameOver, Ending_01 and Ending_02 run the identical code path and trace rows. New test `fix12d_a33_ending_retry_applies_retry_save_state_like_gameover` verifies engaging retry-state branches RestoredLastBattle / ConsumedContinue / Challenge through Ending_01/02 Retry and full trace-detail equality with GameOverState Retry, plus Title does not reset.
2. **Owner-head `78cc11b1` shared handler lost GameOverState trace detail.** Owner's shared handler records only `fade_out_delay=...`; preview records the full GameOverState strings (`fade_out_delay=... fade_out_choice=... K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay` for Retry, `... K@4116 FadeOut K@1710 WB_Choise.FadeOut K@1746 Delay` for Title). This matches a36's exact-head finding of 2 probe trace-text failures on owner head; the preview fixes them.
3. **a48 LP residual adaptation (`4162ff61`).** On `f6a226f7` `ResetProgressForNewGame` recomputes LP from saved XP/level: XP 0 -> level 1 -> `DT_PlayerLevelStatus` row 1 `LP=0` (table row verified in `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json`), so a50's c73-era assertions expecting `lp=3` were stale. Adapted 3 checks in 2 tests; actual trace `K[40] @1252 lp=0`.
4. **Trace neutrality proven against base `944774aa`.** Preview `dg_gameplay_session_trace.exe full_round` and `--seed 12345` outputs are **byte-identical** to a fresh baseline build/worktree of `944774aa`; the 8 remaining session-test failures are pre-existing stale trace pins on base (not fix12d). Same for the 6 ctest failures and the playthrough trace.
5. **Original-exe audits re-run independently and PASS** (see Verification).

Owner head at audit time: `origin/agent-60/fix12d` @ `78cc11b1` (unchanged; a6 retry-state absent, T28/T29 rows + `enter_ending` + `screen_manager.cpp:1853-1865` `ending_kari_finished -> game_over` still present).

## Findings

### F1 — a6 retry-save-state parity gap in fix12d shared handler (fixed in preview)
- Base `f6a226f7` `GameOverState` (src/gameplay/main_game_session.cpp): after `reset_progress_for_new_game()` runs `RetrySaveState::reset_progress_for_new_game()` when `ctx.retry_state->engaged`, projects `ctx.retry_continue_flag_1b7` / `retry_block_flag_1d4` / `retry_block_flag_1b5` and records `retry_reset_state` with `branch=... returned=... continue_1b7=... block_1d4=... block_1b5=...`.
- The fix12d shared handler (a50 r2, extracted into the file-level `handle_wb_gameover_navigation`) had only `reset_progress_for_new_game() -> async_save_data() -> set_b_start_new_game() -> GetRetryOpenLevelOptions`.
- Fix: `project_retry_save_state(ctx, sm, trace_state)` (exact a6 logic, identical trace text and mirrors) called between `reset_progress_for_new_game` record and `async_save_data` record. `GameOverState::handle_game_event` delegates to the shared handler, so all three call sites share one implementation.
- Test evidence: `[ OK ] fix12d_a33_ending_retry_applies_retry_save_state_like_gameover` (session tests), `[ OK ] fix12d_f7_retry_title_clears_pending_ending_effects`, `[ OK ] fix12_f7_ending_wb_gameover_retry_title_navigation`.

### F2 — Owner head `78cc11b1` gaps (for owner/integrator, evidence in `reports/evidence/fix12d/agent-33/owner_head_gap_audit.txt`)
- `git grep -l "retry_state\|retry_save_state" origin/agent-60/fix12d -- src tests` => no matches. Owner tree lacks the a6 retry-state block entirely. Must be carried into the shared handler when merging with `agent-20/fix12` (candidate patch: `28cbe724`).
- Shared handler trace text on owner head omits `fade_out_choice=` and `K@...` anchors (reproduces a36's 2 probe trace-text failures). Preview restores them.
- Requirement 4 residuals on owner head: state table still contains `{"T28", "Ending_01", "WB_GameOver (UI)", ...}` and `{"T29", "Ending trigger (unobserved)", ...}`; `main_game_session.h` still declares `void enter_ending(...)`; `main_game_session.cpp` has 2 `run_script("CS_Battle_GameOver", ...)` sites; `src/ui/screens/screen_manager.cpp:1853-1865` still maps `ending_kari_finished` -> `enter_internal("game_over", ...)`. a17 delivered the T29 + `CS_EVENT_100_00` slice separately; re-check on owner's final head.

### F3 — Stale trace pins on `agent-20/fix12` base (not a fix12d regression)
- Base `944774aa` actual: full_round `598` entries / `153` ticks / hash `c187ff5fc44a2794`; seed 12345 `598` / `607f895985e17c6e`.
- Tests still pinned to `597` / `a6ce4727d645f155` / `581e1b878bc2cfbb` (`tests/gameplay/test_story_script_runner.cpp:639,642`, `tests/gameplay/test_main_game_session_scenario.cpp:84,85,106,119,217,220`; also playthrough counters in `tests/playthrough/test_playthrough.cpp:151,153`).
- On base `944774aa`: session tests `49/51 passed, 8 failed checks`; on preview: `60/62 passed, 8 failed checks` — the exact same 8 checks. Not refreshed in this helper branch on purpose (keep the diff reviewable; a14 `tools/parity/fix12_pin_consistency_audit.py --refresh` or clear-note approach belongs to the integrator).
- ctest preview: **198/204 passed**, 6 failed: `gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`, `dg_playthrough_cli` (regex expects `records=769`, actual 770). All 6 also fail on base `944774aa` (see `ctest_base9447_subset.txt`).
- Playthrough: 770 records, 106429 B, sha256 `bedc572f...` — byte-identical to base; `p20_trace_tool.py validate` PASS, `run_parity.py validate` PASS; `check-golden` FAIL only because golden is stale (769 / `f1d10cba...` vs actual 770 / `bedc572f...`), same as base.

### F4 — Ending behavior on preview (probes)
- `ending_timing_probe`: ShowEnding tick 1 (heading/name/voice/camera_fade 0.50/bgm 0.30 + WB_GameOver + choice dialog), `HideEnding` fires once at tick 127 (Wait(2.0)+WaitNext barrier on state-machine clock), final tick 132 top=GameOver.
- `retry_stale_effect_probe` on preview: Ending_01 Retry `depth=0 level_exited=1 navigation_requests=1 reset_count=1 save_count=1 lp=0 b_start_new_game=1 fam_won=0`; Ending_01 Title `depth=0 level_exited=1 reset_count=0 save_count=0`; Ending_02 Retry same as Ending_01; GameOver Retry `save_count=2` (entry + retry). `hide_widget_WB_Ending_after_nav=0` for all 5 scenarios (pending decoded ending effects cleared on navigation). At base `944774aa` Ending_01/02 Retry/Title do not navigate at all (`depth=1 level_exited=0 reset_count=0`), showing the fix12d slice adds the navigation and avoids the stale-effect leak.
- a23 lifecycle probe: **61/61 checks passed, 0 failed** (`lifecycle_probe_summary.json`).

## Changes

Branch `agent-33/help-fix12d` commits on `f6a226f7`:

| commit | content |
| --- | --- |
| `58ad14db` | a49 r4 `38df488e` cherry-pick: separate ShowEnding/HideEnding fade state + dedup endings counters (conflict-resolved `tests/event_runtime/test_event_router.cpp`) |
| `5fe91afa` | a49 `72ea8a2f` cherry-pick: tick-agnostic bridge dedup test + `tools/parity/fix12d_agent49_ending_fade_dedup_exe.py` |
| `039db64a` | a11 `bb4b8fa6` cherry-pick: F7 residuals — decoded ending effects on state-machine clock (Wait/WaitNext barriers, bgm_volume, HideEnding once tick 127), Ending_02 effects suppressed |
| `d1cb3d55` | a50 r2 `dc30afe6` cherry-pick: keep WB_GameOver On Retry/On Title (G10/G11) working in Ending_01/02 after F7 removes T28 transition; shared widget handler |
| `6b1169f8` | a50 `1cd37630` cherry-pick: clear `ctx.pending_script_effects` on all four navigation exits + F7/F2 polarity assertions |
| `28cbe724` | a33 integration: `project_retry_save_state()` (a6 `ResetProgressForNewGame 0x144e106f0` retry projection + `retry_reset_state` row) in shared handler for GameOver + Ending_01/02; rich GameOverState detail strings restored (`fade_out_choice=...`, `K@3956/K@4276/K@4312`, `K@4116/K@1710/K@1746`); new test `fix12d_a33_ending_retry_applies_retry_save_state_like_gameover`; restored missing closing `}` in `tests/event_runtime/test_event_router.cpp` |
| `4162ff61` | a33: adapt 3 a50 LP assertions to the a48 LP residual (`lp=3 -> 0`, trace `K[40] @1252 lp=0`) in `test_main_game_session_results.cpp` and `test_story_script_runner.cpp` |

Changed files: `src/gameplay/main_game_session.cpp`, `tests/event_runtime/test_event_router.cpp`, `tests/gameplay/test_retry_save_state.cpp`, `tests/gameplay/test_main_game_session_results.cpp`, `tests/gameplay/test_story_script_runner.cpp` (plus cherry-picked a11/a49/a50 files and reports/evidence from those helpers).

Evidence committed under `reports/evidence/fix12d/agent-33/`: `session_tests_preview.txt`, `session_tests_base9447.txt`, `ctest_preview.txt`, `ctest_base9447_subset.txt`, `trace_neutrality.txt`, `owner_head_gap_audit.txt`, `lifecycle_probe_summary.json`, `ending_timing_probe_out.txt`, `retry_stale_effect_probe_out.txt`, `retry_stale_effect_probe_base9447_out.txt`, `p07_validate_exe.txt`, `p15_ending_closure_check.txt`, `fix12_script_command_spec_exe.txt`, `a49_fade_dedup_exe_audit.txt`, `par03_independent_exe_audit.{txt,json}`, `par03_boundary_audit.{txt,json}`, `a6_retry_state_probe.txt`, `a6_retry_state_probe/retry_save_state_probe.json`.

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Verification

Build: Release Ninja `work/build_fix12d_a33` (`-DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20`, MinGW g++), `cmake --build work\build_fix12d_a33 -j 12` -> 172/172 targets OK. Base build `work/build_base9447` from worktree `work/base9447` @ `944774aa`.

1. **Session tests**
   - Preview: `work\build_fix12d_a33\bin\dg_gameplay_session_tests.exe` -> `Summary: 60/62 tests passed, 8 failed checks` (only stale pin checks in `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner` (2) and `r15_full_round_scenario_golden` (6); actual 598 / `c187ff5fc44a2794` / seed 12345 `607f895985e17c6e`).
   - Base `944774aa`: `work\build_base9447\bin\dg_gameplay_session_tests.exe` -> `49/51 tests passed, 8 failed checks` (same 8 checks).
   - New/affected tests pass: `fix12d_a33_ending_retry_applies_retry_save_state_like_gameover`, `fix12d_f7_retry_title_clears_pending_ending_effects`, `fix12_f7_ending_wb_gameover_retry_title_navigation`.
2. **ctest**: `ctest -j 4` in `work/build_fix12d_a33` -> `97% tests passed, 6 tests failed out of 204` (names above). `ctest -R "<those 6>"` in `work/build_base9447` -> `0% tests passed, 6 tests failed out of 6` (all pre-existing).
3. **Trace neutrality** (`trace_neutrality.txt`)
   - `dg_gameplay_session_trace.exe full_round`: preview 602 lines / 38182 B / sha256 `ddcb2a07...` == base `944774aa` (hash `c187ff5fc44a2794`, ticks 153).
   - `full_round --seed 12345`: preview == base (sha256 `18d1e349...`, hash `607f895985e17c6e`).
   - `dg_playthrough.exe --trace`: preview trace sha256 `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2` (106429 B, 770 records, final_tick 2795) == base.
   - `p20_trace_tool.py validate`: PASS; `run_parity.py validate`: VALID; `check-golden`: FAIL only stale golden (`f1d10cba...`, 769 vs 770) identical at base.
4. **Probes**
   - a23 `run_probe.ps1 -BuildDir work\build_fix12d_a33 -CandidateRoot repo` -> `summary: checks 61, passed 61, failed 0`.
   - a11/50 `ending_timing_probe` -> tick 127 single `HideEnding`, final tick 132 top=GameOver.
   - a50 `retry_stale_effect_probe` -> Ending_01/02 Retry & Title navigate, `hide_widget_WB_Ending_after_nav=0`; base `944774aa` Ending_01/02 do not navigate.
5. **Original-exe audits (all PASS, logs in evidence dir)**
   - `python tools\gameplay\p07_validate.py --exe <exe>` -> OVERALL PASS.
   - `python tools\gameplay\p15_agent34_ending_closure.py --check --exe <exe> --verify-exe` -> OK self_digest=sha256:d6fdbdba... states=22 next_links=10 imports=54 ending_scripts=11 exe=verified.
   - `python tools\parity\fix12_script_command_spec.py --exe <exe>` -> exe match=True anchors 23/23 classes 57/57 script_checks 81/81 exe_checks 7/7 PASS.
   - `python tools\parity\fix12d_agent49_ending_fade_dedup_exe.py` -> 22/22 checks PASS.
   - `python tools\parity\par03_independent_exe_audit.py --exe <exe> --candidate-root repo --data-dir repo\analysis\gameplay\extracted\data` -> 216/216 PASS.
   - `python tools\parity\par03_boundary_audit.py --harness work\build_fix12d_a33\bin\dg_p16_agent5_scoring_conformance.exe` -> 171/171 boundary + 7/7 defect probes fixed, open=0, BOUNDARY_PASS.
   - `python tools\parity\fix12_agent6_retry_state_probe.py --exe <exe>` -> byte 100/100, call 17/17, jmp 2/2, model_cases 23/23, bundle_commands_ok True, VERDICT PASS.

## Handoff / Next steps

- **For owner a60 / integrator (a20/a2/a55):** when merging `agent-60/fix12d` onto `agent-20/fix12` (`f6a226f7`), carry commits `d1cb3d55` + `6b1169f8` + the `28cbe724` integration piece: (a) `project_retry_save_state()` must be called inside the shared WB_GameOver Retry handler so Ending_01/02 Retry runs the a6 retry-state transition identically to GameOverState (and keep the `retry_reset_state` trace row); (b) use the rich trace detail strings (`fade_out_choice=` + `K@...` anchors) from GameOverState in the shared handler; (c) apply the LP adaption `4162ff61` (LP=0 after ResetProgressForNewGame on XP0/level1) or the equivalent on any post-a48 base. Cherry-pick my branch commits or take `28cbe724` + `4162ff61` on top of the helper slices; no conflict expected on `src/gameplay/main_game_session.cpp` if a50/handler is taken from this branch.
- **Owner head `78cc11b1` still needs:** a6 retry-state parity (absent), rich shared-handler trace text, T29/T28 removal + `enter_ending` removal/suppression + `screen_manager.cpp:1853-1865` `ending_kari_finished` decoupling (req 4). Re-verify on the owner's final head (a36/a49/a35 rounds already flagged the trace-text issue).
- **Stale pins (integrator decision):** 597/`a6ce4727d645f155`/`581e1b878bc2cfbb` pins are stale already at `f6a226f7`/`944774aa` (actual 598/`c187ff5fc44a2794`/`607f895985e17c6e`); p20 golden is stale (769/`f1d10cba...` vs 770/`bedc572f...`). Refresh with a14 `fix12_pin_consistency_audit.py --refresh` in a dedicated integrator commit — do not attribute to fix12d.
- **Blocked / not claimed:** PS4 console runtime and live original-game capture (no hardware available); all results are host Release builds + original-exe static audits + cooked-data checks. Owner head was not final at audit time (`78cc11b1`); no claim is made about the final owner tree.
