# fix12d — independent F7 cross-review (helper agent-35)

## Summary

Independent F7 cross-review of the fix12d integration on `agent-35/help-fix12d`.
`origin/agent-60/fix12d` did not exist on origin at any check up to
2027-01-01T10:10Z (`git ls-remote origin refs/heads/agent-60/fix12d` empty;
only `agent-60/help-fix12` @ `1f013c9d` exists), so exact-owner-head
verification is **PENDING / BLOCKED** on the owner push. Instead I built and
verified an explicit integration preview in `work/fix12d-a35-src` (local,
unpushed) from the same base and slices:

- base: `c73d1677` (`origin/agent-20/fix12`, which already contains the a60 F7
  fix merged through a57 R3 `768861d9` / `89131db1`),
- a11 fix12d helper `bb4b8fa6` (clean cherry-pick of `853bae1e` onto `c73d1677`),
- a49 r4 `492fcb4c` (clean cherry-pick onto `c73d1677`) + a49 follow-up
  tick-pin fix from `72ea8a2f` (`round.ticks > 0ULL`),
- a50 r2 `fd87de64` applied manually because the cherry-pick conflicts in
  `src/gameplay/main_game_session.cpp` (resolution below).

Result on that preview: **F7 Ending_01 / WB_Ending_Kari flow is correct** — one
synchronous `CS_Battle_GameOver` execution (`script_calls=1`, `executions=1`,
a23 `ending_script_once calls=1`, `sync=1 async=0`), `WB_Ending` shown at
tick 1 and hidden once at tick 127 (`HideEnding`), `camera_fade 0.50`,
`bgm_volume 0.30`, `WB_GameOver` shown once directly with **no** GameOver
state transition (`top=Ending_01 depth=1`), localized message matches the
original text table, `achieved=[1]`. Independent a23 lifecycle probe v2:
**61/61 PASS** (F7 6/6, F5 8/8, F1/F2 47/47). Original-exe/static checks
re-verified against `C:\dgps4-cache\original`: exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B), p15 `--check --verify-exe` OK, script-command spec exe
CHECKED (23/23 anchors, 81/81 script checks, 7/7 exe checks).

One real defect in the raw a49 cherry-pick was confirmed and independently
fixed: `tests/gameplay/test_story_event_bridge.cpp:320` pinned
`round.ticks == 32ULL` on the old `bf31797d` base, but on `c73d1677` the
full round is 153 ticks (`got 153 vs 32`). With a49's tick-agnostic fix the
bridge tests pass 5/5 and full `ctest` is **197/201** (97%), the 6 failures
being inherited stale full-round pins on `c73d1677` (no new failures).

Residuals that remain outside/inside fix12d are listed in Findings: T29 +
`enter_ending` test hook and legacy T28 UI screen model are **not removed**
in this preview (owner/a32 scope), Ending_02 still runs `CS_Battle_GameOver`
with effects suppressed instead of original `CS_EVENT_100_00` + growth screen
(Q2 hypothesis), the original Kismet `Delay(5.0)` before
AchieveEnding→WB_GameOver create→RemoveFromParent is collapsed to tick 1, and
the `AchieveEnding` call happens from both the decoded script command and the
direct ending-family path (two original call sites, deduped in progress/save
services).

## Findings

### 1. F7 Ending_01 / WB_Ending_Kari flow (CONFIRMED on preview)

Original static evidence (`analysis/gameplay/p15_agent34_ending_closure.json`,
`reports/evidence/fix12d/agent-35/original_evidence_a35.txt`):

- `GA_MainGameState_Ending_01`: `ending_id=1`, ending name `敗北`, 4 exports /
  2 functions; ubergraph creates `WB_Ending_Kari_C` (kismet index 1),
  `message_text_key=D7C4F3C04187C6B2839848BE2A35306E`, source string
  `アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`
  (exact UTF-8 bytes present in the candidate source too).
- `WB_Ending_Kari`: 17 exports / 3 functions; runs
  `/Game/Bacchus/EventScript/Battle/CS_Battle_GameOver`, sets
  `TextBlock_EndingID` (format key `A277EB524F4944BE08AEC28EB59328A1`,
  `Ending ID {ID}`) and `TextBlock_EndingMessage`, has
  `delay_seconds=5.0`, `achieve_ending_call=true`,
  `creates_wb_game_over=true`, calls `RemoveFromParent`, and shows
  `WB_GameOver_C`.
- `Ending_02`: CDO-only (`exports=2`, `functions=0`, ending name `通常勝利`);
  no ubergraph evidence for inherited behavior (Q2 hypothesis).
- Original `story_bundle.json` decoded `CS_Battle_GameOver` (export order):
  `AchieveEnding(EndingID=1)` → `ShowEnding(T_ENDING_000, END_HEADING_BAD,
  END_000_VOICE, END_000, FadeSeconds=0.3)` → `FadeIn(0.5)` →
  `SetBGMVolume(Volume=0.3, Duration=0.3)` → `Wait(2.0)` → `WaitNext` →
  `HideEnding(FadeSeconds=0.3, KeepBackSeconds=0.2)`.
- Original exe checks executed here: `p15_agent34_ending_closure.py --check
  --exe <original> --verify-exe` → `check OK ... states=22 next_links=10
  imports=54 ending_scripts=11 exe=verified`; `fix12_script_command_spec.py
  --exe <original>` → `exe sha256=9c657b78... match=True anchors_ok=23/23
  classes_ok=57/57 script_checks=81/81 exe_checks=7/7
  spec_canonical_sha256=9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`.

Candidate behavior (`ending_timing_a35.txt`, `a23_probe_a35.json`):

- Ending_01 tick 1: `WB_Ending_Kari` show; `EndingID=1`; localized message
  (`アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`);
  `WB_Ending` show + `Heading=END_HEADING_BAD` + `Name=END_000` + audio
  `END_000_VOICE`; `camera_fade 0.50`; `bgm_volume 0.30`;
  `TextBlock_EndingID=Ending ID 1`; `WB_GameOver` show; hide
  `WB_Ending_Kari`; `achieved=[1]`; `top=Ending_01 depth=1`.
- Tick 127: single `hide_widget WB_Ending` (2.0 s Wait + 0.1 s WaitNext +
  1/60 s final tick). Final tick 132: `top=Ending_01 depth=1`, presentation
  events=13, `script_calls=1`, `executions=1`.
- a23 lifecycle probe v2 (independent source from
  `origin/agent-23/help-fix12`, compiled against the preview):
  `summary {checks: 61, passed: 61, failed: 0}` — `f7_ending_01` 6/6
  (`ending_script_once calls=1`, `ending_script_sync sync=1 async=0`,
  `ending_widget_shown count=1`, `ending_achieves_id_1 yes`,
  `ending_wb_gameover_shown_once count=1`,
  `ending_no_gameover_state_transition top=Ending_01 transition=no`),
  `f5_gameover` 8/8, `f1_f7_bustboth_t27` 11/11, `f2_bustbartender_t26`
  18/18, `f2_bustbartender_t26_fam_already_won` 18/18.
- `GameOverState` separately still calls async `CS_Battle_GameOver` exactly
  once (a23 F5 8/8); Ending_01/02 never enter `GameOverState`, so there is no
  second/duplicate script execution across the two paths.

### 2. a50 WB_GameOver On Retry / On Title preservation (CONFIRMED, conflict resolved)

- Original `analysis/ui/umg_bytecode_lift.json` package `WB_GameOver`: 15
  functions; `On Retry` entry `3956`, `On Title` entry `4116` (bound via
  `K2Node_CreateDelegate_OutputDelegate_2/_3`), confirming these handlers live
  on the `WB_GameOver` widget, not on `GA_MainGameState_GameOver`.
  Original strings/calls: `/Game/Bacchus/Maps/Boot.Boot`,
  `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame`,
  `From=Menu?`, `SYS_05BTN_END_000`, `SYS_05BTN_TTL_000`,
  `ResetProgressForNewGame`, `OpenLevelBySoftObjectPtr` ×2,
  `ResolveRetryButtonText`, `Not_PreBool`, `MakeLiteralText`.
- a50 `fd87de64` does **not** cherry-pick cleanly onto `c73d1677`: it
  conflicts in `src/gameplay/main_game_session.cpp` (single hunk at
  `GameOverState::handle_game_event`). `tests/gameplay/test_main_game_session_results.cpp`
  merges textually but the new test hunk needs appending because `c73d1677`
  added 1114 lines to that file.
- My conflict resolution (identical semantics to a49 preview `f7736f95`):
  extract shared `handle_wb_gameover_navigation(sm, ctx, trace_state, event)`;
  `GameOverState::handle_game_event` keeps the full F5 gating
  (`flow->script_flow_done`, `choice_shown`, `skip_available`/growth-skip
  branch) and delegates Retry/Title to the helper at the end;
  `Ending01State` / `Ending02State` override `handle_game_event` and delegate
  directly to the helper.
- Regression test `fix12_f7_ending_wb_gameover_retry_title_navigation` (a50's
  test appended) passes `[ OK ]`: Ending_01 Retry (camera fade 0.60, reset
  lp 1→3, alcohol→0, reset_count=1, save_count=1, `bStartNewGame=true`,
  navigation `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame`,
  absolute, `From=NewGame?`, `level_exited`, depth 0), Ending_01 Title
  (navigation `/Game/Bacchus/Maps/Boot.Boot`, `From=Menu?`, no reset/save),
  Ending_02 Retry (same nav). Full-round trace ends with the GameOver retry
  rows (`gameover_retry` at row 593 with `K@3956 ... fade_out_delay=0.600000
  fade_out_choice=0.500000`, navigation row 597); seed 12345 identical flow.

### 3. a49 separate ShowEnding/HideEnding fades + dedup endings counters (CONFIRMED, test-pin defect fixed)

- `492fcb4c` cherry-picks cleanly onto `c73d1677` (same 10 files as
  `38df488e`): `RuntimePresentationState` gets `ending_hide_fade_seconds` +
  keep-back; `RuntimeSaveService::new_endings_recorded()` counts only
  `achieve_ending` ids not already in `profile.achieved_ending_ids`;
  `EventRouter::set_save_service`/`adopt_save_service` reset stale runtime
  save state; `playthrough.cpp` and `runtime_engine.cpp` use the deduped
  counter with raw `count_kind("achieve_ending")` fallback.
- `dg_event_runtime_tests`: `97 test(s) run, 0 failed`, including
  `event_router.ending_show_and_hide_fades_are_separate` and
  `event_router.endings_recorded_counts_deduplicated_new_entries`.
- **Defect found in raw cherry-pick**: `tests/gameplay/test_story_event_bridge.cpp:320`
  `DG_CHECK(round.ticks == 32ULL)` failed on `c73d1677` (`got 153 vs 32`,
  bridge 4/5). a49's follow-up commit `72ea8a2f` changes it to
  `DG_CHECK(round.ticks > 0ULL)` with the explanation; I applied that fix
  independently and re-ran: `Summary: 5/5 tests passed, 0 failed checks`.
  Owner must take `72ea8a2f` (or the one-line change) together with `38df488e`/`492fcb4c`.
- Playthrough counters after dedup: `script_endings_recorded=1`,
  `script_ending_shows=1`, `script_ending_hides=1`, `script_events_dispatched=658`,
  `script_events_routed=333`, `script_events_unrouted=0`, `script_faults=0`.

### 4. Residual duplicate `AchieveEnding` call path (faithful to original, deduped)

- In Ending_01 the candidate invokes `progress->achieve_ending(1)` twice:
  once from decoded `CS_Battle_GameOver` `BCS_ChobiCommand_AchieveEnding`
  (`apply_script_effect`) and once directly from `run_ending_family()` (which
  records the `achieve_ending` trace row standing for WB_Ending_Kari's Kismet
  `AchieveEnding`).
- This mirrors the original: `WB_Ending_Kari` `summary_calls` includes
  `BCS_PlayerProgressSubsystem:AchieveEnding`, and decoded
  `CS_Battle_GameOver` also carries `AchieveEnding(EndingID=1)`. It is not a
  legacy hook. `MemoryProgressService::achieve_ending` dedups with
  `std::find` before `push_back`, and a49's `new_endings_recorded()` dedups
  against `profile.achieved_ending_ids`, so observable counts remain 1
  (probe `achieved=[1]`, playthrough `script_endings_recorded=1`).

### 5. Residual timing simplification (hypothesis, needs live-original capture)

- Static `p15_agent34_ending_closure.json` reports `WB_Ending_Kari`
  `delay_seconds=5.0` before `AchieveEnding` → Create `WB_GameOver_C` →
  AddToPlayerScreen → RemoveFromParent.
- The candidate records the `delay` trace row at tick 1 and performs
  `WB_GameOver` show + `WB_Ending_Kari` hide at tick 1 (the decoded script's
  immediate `AchieveEnding(1)` already achieves the ending at tick 1; the
  full-screen `WB_Ending` persists until tick 127).
- This is a timing fidelity note, not a duplicate-hook failure; deciding
  whether the widget swap should be deferred to 300 ticks needs a live
  original Windows runtime capture, which is BLOCKED here.

### 6. T29 / legacy hooks still present in preview (owner + a32 scope)

- `MainGameSession::enter_ending` (`src/gameplay/main_game_session.cpp:3525`)
  is still present and used as the T29 test hook by
  `tests/gameplay/test_main_game_session_results.cpp:1659/1718/1758/2400/2440/2470`
  and `tests/gameplay/test_story_script_runner.cpp:1053` (and by the a23
  probe). It has no production caller (Ending_01/02 are entered through the
  recovered event/ending path in production), but it is **not removed**.
- `T29` transition evidence row remains at `main_game_session.cpp:220`
  (`BlockedReclassified`, `Count`→`Count`), pinned by
  `tests/gameplay/test_main_game_session_evidence.cpp:351/406-408`,
  `test_main_game_session_results.cpp:1661/1768`, and Python
  `tests/gameplay/test_bar_state_machine.py` + `bar_state_machine_recovered.json`.
  Removing T29/`enter_ending` requires updating those tests/evidence JSON and
  the a23 probe to drive endings via the recovered event path instead of the
  hook; a32 announced this slice in `#fix12d`.
- `T28` row/hook label and the separate UI layer (`src/ui/screens/screen_manager.cpp`,
  `ui_bindings.cpp` `ending_kari_finished -> game_over`) still model the old
  T28 widget→GameOver transition (a60 documented this as a UI-only hook);
  not changed in this preview.
- Ending_02 residual (out of minimal F7 scope, agent-43/41 noted): candidate
  still runs `CS_Battle_GameOver` synchronously with decoded effects
  suppressed (`suppress_decoded_ending_script_effects = ending_id != 1`) and
  shows direct `WB_GameOver` with `Message="Ending ID 2"`, `achieved=[2]`, no
  `WB_Ending` overlay/fade/audio. Original scored catalog lists
  `scoring_data.inc` ending 2 script `CS_EVENT_100_00` (decoded: `AchieveEnding(2)`,
  `ShowEnding(T_ENDING_010, ...)`, `ShowGrowthScreen`, dialogue
  `EVE_100_000..030`, `PlayBGM bgm200`, `PlaySE Kiss`, `HideEnding
  KeepBackSeconds=0.7`) with `growth_screen=true`, which is not wired; this
  remains the documented Q2 hypothesis mismatch.

## Changes

Helper branch `agent-35/help-fix12d` (based on `origin/main` `3db52d39`)
contains **report + evidence only**; no source/test files were modified on this
branch (all candidate source changes live in the unpushed preview worktree
`work/fix12d-a35-src` described in
`reports/evidence/fix12d/agent-35/preview_composition_a35.txt`).

Added under `reports/evidence/fix12d/agent-35/`:

- `fix12d_agent35_summary.json` — structured review summary.
- `preview_composition_a35.txt` — preview base/inputs/conflict resolution/diffstat.
- `original_evidence_a35.txt` — original exe identity + p15/wb_ending_kari/
  story_bundle/UMG WB_GameOver/script-command-spec evidence extracts.
- `a23_probe_a35.json` — independent a23 lifecycle probe v2 output (61/61).
- `ending_timing_a35.txt` — tick-level ending timing probe (Ending_01/02/GameOver).
- `session_tests_a35.txt`, `event_runtime_tests_a35.txt`,
  `story_event_bridge_tests_a35.txt` — targeted test outputs.
- `ctest_a35_after_bridgefix.txt` (full log), `ctest_summary_a35.txt`,
  `ctest_fail_details_a35.txt` — full-suite result and failure details.
- `trace_summary_a35.txt`, `playthrough_run_a35.txt`,
  `playthrough_summary_a35.json` — full-round trace + playthrough evidence.

## Verification

Environment: Windows RDP `C:\dgps4-a35`, MinGW g++ 14.2.0, CMake/Ninja,
Python 3.12.10. Preview build dir `work/fix12d-a35-build`.

- Original cache: `python bin\ps4-fetch.py ensure` extracted 107 files
  (core zip 1,195,412,703 B, sha256 `221beba2...`); exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
  151,393,064 B.
- Original checks: `python tools\gameplay\p15_agent34_ending_closure.py --check
  --exe <original> --verify-exe` → OK (`ending_scripts=11 exe=verified`);
  `python tools\parity\fix12_script_command_spec.py --repo . --exe <original>
  --json-out work\fix12d-a35-probes\script_command_spec_a35.json` →
  `exe sha256=... match=True anchors_ok=23/23 classes_ok=57/57
  script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55...`.
  (Needed `pip install --user pefile capstone` for p15 `--verify-exe`.)
- Preview configure/build: `cmake -S work\fix12d-a35-src -B
  work\fix12d-a35-build -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe` + `cmake --build ...` →
  667/667 steps OK.
- `bin\dg_gameplay_session_tests.exe` → `Summary: 51/53 tests passed, 12 failed
  checks`. Only failing tests are the two inherited stale-pin tests:
  `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
  (3 checks, expects 32/576/`3a80607ffc002bcb`, actual
  153/597/`d4693f732f73531a`) and `r15_full_round_scenario_golden` (9 checks,
  same stale pins + seed 12345 `4e4b5d9d06901372` vs actual
  `d0bde3b8aeb579cc`). All ending/F7/a50 nav tests pass:
  `r15_ending_family_flows`,
  `fix12_f7_ending_flow_decoded_script_effects_applied_once`,
  `fix12_f7_ending_wb_gameover_retry_title_navigation`.
- `bin\dg_event_runtime_tests.exe` → `97 test(s) run, 0 failed`.
- `bin\dg_story_event_bridge_tests.exe`: before test-pin fix 4/5 tests, 1
  failed check (`test_story_event_bridge.cpp:320: round.ticks == 32ULL`); after
  applying a49 `72ea8a2f` fix → `Summary: 5/5 tests passed, 0 failed checks`.
- `ctest --output-on-failure -j 4` after bridge fix → `97% tests passed, 6
  tests failed out of 201` (23.9 s / 19.0 s): 137 `gameplay.session_controller`
  (51/53, 12 stale checks), 138 is fixed, 185 `dg_ps4_runtime_real_flow_tests`
  (`test_runtime_real_flow.cpp:373` 32 vs 153, `:383` 576 vs 597),
  186 `dg_ps4_runtime_engine_tests` (`test_runtime_engine.cpp:203` hash
  `3a80607f...` vs `d4693f73...`), 190
  `dg_fix12_agent51_overkill_bridge_tests` (4 checks), 199
  `dg_playthrough_tests` (`test_playthrough.cpp:151` 576 vs 597), 200
  `dg_playthrough_cli` (regex `records=748 body_records=746` vs actual
  `records=769 body_records=767`). Raw a49 cherry-pick without the test fix
  gives 7 failures (194/201) — the new one is only line 320.
- `bin\dg_gameplay_session_trace.exe full_round` → `597` rows / `ticks=153` /
  `hash=d4693f732f73531a`; `--seed 12345` → `hash=d0bde3b8aeb579cc`
  (identical to the c73d1677 base actuals; trace-neutral composition).
- `bin\dg_playthrough.exe --repo-root work\fix12d-a35-src ...` →
  `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
  sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`,
  trace 106,311 B sha256 `a419bbc5...`; counters `script_endings_recorded=1
  script_ending_shows=1 script_ending_hides=1 script_executions=56
  script_faults=0 session_entries=597`.
- Independent probes: a23 lifecycle v2 61/61 (see Findings); ending timing
  probe PASS (Ending_01 13 presentation events / 1 call / 1 execution;
  Ending_02 6 events / 1 call / 1 execution; GameOver 9 events / 1 call /
  1 execution; detailed lines in `ending_timing_a35.txt`).
- `#fix12d` chat was re-read (background read completed 10:04Z) and a49's
  `agent-49/help-fix12d` @ `72ea8a2f` inspected: it reports the same preview
  and the same bridge tick-pin defect/fix; no `agent-60/fix12d` ref appeared
  in `git ls-remote` checks.

## Handoff / Next steps

- **Owner agent-60**: push `agent-60/fix12d` and tell `#fix12d` the exact
  SHA; exact-owner-head verification remains pending on that push. For the
  fix12d slice integration on `c73d1677`:
  1. a11 `bb4b8fa6` (clean cherry-pick; F7 decoded effects + Ending_02
     suppression + `set_bgm_volume`).
  2. a49 `492fcb4c` (clean) **plus** `72ea8a2f` test-pin fix
     (`tests/gameplay/test_story_event_bridge.cpp`: `round.ticks > 0ULL`).
  3. a50 `fd87de64`: resolve the `src/gameplay/main_game_session.cpp` conflict
     as described (keep `GameOverState` F5 gating; shared
     `handle_wb_gameover_navigation`; Ending_01/02 overrides), append a50's
     regression test to `test_main_game_session_results.cpp` (or use a49's
     preview `f7736f95`), and keep the superset nav trace strings.
- Refresh the inherited full-round pins in the final fix12d/fix12 chain
  (`32→153`, `576→597`, `3a80607ffc002bcb→d4693f732f73531a`, seed
  `4e4b5d9d06901372→d0bde3b8aeb579cc`, playthrough `748/746→769/767`, regex
  `records=748 body_records=746→records=769 body_records=767`); they are
  stale on unmodified `c73d1677` and not introduced by this slice.
- **T29 / legacy hook removal** (owner + a32): still open in preview
  (`enter_ending` hook, T29 evidence row/tests, T28 UI screen model). Update
  `test_main_game_session_{results,evidence}.cpp`,
  `test_story_script_runner.cpp:1053`, `tests/gameplay/test_bar_state_machine.py`
  and the a23 probe to enter endings via the recovered event path when
  removing the hook.
- **Ending_02 original script**: schedule a follow-up (agent-43/41/Q2) to wire
  `CS_EVENT_100_00` decoded commands + `ShowGrowthScreen`/`growth_screen=true`
  for ending 2 instead of suppressed `CS_Battle_GameOver`.
- **Timing residual**: live original Windows capture of the WB_Ending_Kari
  `Delay(5.0)` → WB_GameOver swap should decide whether to defer the direct
  widget swap (currently tick 1) to the Kismet clock; not testable here.
- **Truthful blockers**: exact `agent-60/fix12d` head not on origin
  (PENDING); PS4 console execution/rendering and live original runtime capture
  of ending visuals/audio remain BLOCKED (no hardware/capture harness). No
  console PASS is claimed.

## Round 2 (resumed helper 2027-01-01 ~10:10Z-10:45Z) — adversarial cross-review of a50 `1cd37630` + merge check against owner head `f6a226f7`

### Summary (round 2)

Resumed as fix12d helper (watchdog auto-offered help). During this round
`origin/agent-60/fix12d` appeared at `78cc11b1` (rebased on `c73d1677`) while
the owner integration head `origin/agent-20/fix12` is at `f6a226f7`
(fix12c/a48 LP recompute + a6 retry-save state machine). I did not duplicate
a33/a55's integrated-preview work; instead I independently cross-reviewed
a50's new commit `1cd37630` (byte-identical to owner-branch `44e5afe3`),
simulated the naive merge `f6a226f7 x 78cc11b1`, mutation-tested the new
fix, audited pending-effect clearing across every exit and decoded ending
script, and verified a clean resolution stack on `f6a226f7` (worktree
`work/fix12d-a35-r2-src` @ `251e99a0`): session 61/61, ctest 204/204, a23
probe v2 61/61, full-round traces byte-identical to `f6a226f7` base,
p15 original-exe check OK. The naive merge is RED (13 failed checks) and
silently drops a6's retry_state projection on Ending_01/Ending_02 Retry.

### Findings (round 2)

#### R2-1. Owner head `f6a226f7` itself is RED on stale pins (CONFIRMED)

Base worktree `work/fix12d-a35-r2-base` @ `f6a226f7` built cleanly
(`work/fix12d-a35-r2-base-build`), `dg_gameplay_session_tests.exe`:
`Summary: 55/57 tests passed, 8 failed checks`:
- `test_story_script_runner.cpp:639/642`: expects 597 / `a6ce4727d645f155`,
  actual 598 / `c187ff5fc44a2794`.
- `test_main_game_session_scenario.cpp:84/85/106/119/217/220`: expects
  597 / `a6ce4727d645f155` / last line / 597 / `581e1b878bc2cfbb`, actual
  598 / `c187ff5fc44a2794` / new last line / 598 / `607f895985e17c6e`.
- Fresh `dg_gameplay_session_trace.exe full_round`: ticks=153, 598 entries,
  `hash=c187ff5fc44a2794`; `--seed 12345` -> `hash=607f895985e17c6e`.
- `fix12_pin_consistency_audit.py` on base stack: 39 pins checked, 22
  stale/missing; after `--refresh`: 39 checked, 0 stale, 5 advisory
  agent-21 reference-flow pins remain stale (non-blocking; ctest passes).
Evidence: `reports/evidence/fix12d/agent-35/round2/base_session_tests_f6a226f7.txt`,
`pin_audit_before_refresh.json`, `pin_audit_after_refresh.json`.

#### R2-2. `origin/agent-60/fix12d` @ `78cc11b1` is based on `c73d1677`, not `f6a226f7` (CONFIRMED)

`78cc11b1` history: `c73d1677` -> `dfe93b3e` (a50 r2 `dc30afe6`) ->
`a3e4b39f` (a11 `bb4b8fa6`) -> `85e0c238` (a49 r4 `38df488e`) ->
`44e5afe3` (a50 `1cd37630`) -> `78cc11b1` (a49 tick-agnostic bridge pin
`72ea8a2f` equivalent + tool/evidence/report). It lacks all of `f6a226f7`:
a6 retry-save state machine (`retry_save_state.{h,cpp}`, retry_state
projection in GameOverState, story_runner retry commands, tests/evidence),
fix12c/a48 LP recompute (`MemoryProgressService::reset_progress_for_new_game`
now sets LP=MaxLP from the DT level row; XP 0 -> LP 0) and fix12c evidence.
`44e5afe3` src/tests diff vs `1cd37630` is empty (identical content).

#### R2-3. Naive merge `f6a226f7 x 78cc11b1` compiles but fails 13 checks (CONFIRMED)

Merge simulation in `work/fix12d-a35-merge60` (merge commit `f14e9c7b`):
only content conflict is `tests/event_runtime/test_event_router.cpp` (both
branches append tests at EOF; resolved as union: close HEAD's last TEST_CASE
with `}` then keep a49's ending fade/dedup tests). Build OK;
`dg_gameplay_session_tests.exe`: `Summary: 57/61 tests passed, 13 failed checks`:
- 3x LP `3` vs `0` at `test_story_script_runner.cpp:1363` inside the new
  `fix12d_f7_retry_title_clears_pending_ending_effects` (Retry cases
  Ending_01/Ending_02/GameOver; base a6 ResetProgressForNewGame recomputes
  LP=0, matching base `test_main_game_session_results.cpp:709`).
- 2x LP at `test_main_game_session_results.cpp:2502/2508`
  (`get_lp()==3` got 0; trace `reset_progress_for_new_game ... lp=3` not
  found, actual `lp=0`).
- 8 stale pin checks as in R2-1.
Evidence: `merge60_session_tests.txt`.

#### R2-4. Naive merge silently drops a6 retry_state projection on Ending_01/Ending_02 Retry (CONFIRMED by code audit)

Auto-merge leaves a50's `handle_wb_gameover_navigation` (used by
Ending01State/Ending02State `handle_game_event`) WITHOUT the a6 block
`if (ctx.retry_state && ctx.retry_state->engaged) { ... rs.reset_progress_for_new_game();
ctx.retry_continue_flag_1b7 = rs.byte_1b7; ctx.retry_block_flag_1d4 = rs.byte_1d4;
ctx.retry_block_flag_1b5 = rs.byte_1b5; ctx.record("retry_reset_state", ...) }`
which exists only in GameOverState's inline retry block
(`work/fix12d-a35-merge60/src/gameplay/main_game_session.cpp:3012-3031`).
So Ending_01/02 Retry skips the recovered retry-state projection and trace
while existing tests (a6's GameOver test, a50's nav test) still pass.
Resolution in my verified stack: single shared handler with superset F5
trace strings + a6 projection (helper lines 2842-2869) + `1cd37630`
`pending_script_effects.clear()` (lines 2890/2910); GameOverState keeps F5
script/choice gating and delegates at line 3031 (`6fdc603b`).

#### R2-5. Verified resolution stack on `f6a226f7` (`work/fix12d-a35-r2-src` @ `251e99a0`)

Commits on top of `f6a226f7`: `d2ca26b3` (dc30afe6) -> `77e4ca7b`
(bb4b8fa6) -> `e863c98d` (38df488e; test_event_router.cpp conflict resolved
as union) -> `5cc53d9f` (72ea8a2f tick-agnostic bridge pin) -> `6d240cf7`
(1cd37630) -> `6fdc603b` (unify WB_GameOver nav handler with a6 projection
+ clear; delegate GameOverState) -> `251e99a0` (LP 3->0 test rebase + pin
refresh + playthrough session hash pin).
Verified results (`work/fix12d-a35-r2-build`):
- `dg_gameplay_session_tests.exe`: `Summary: 61/61 tests passed, 0 failed checks`
  (`restored_session_tests.txt`, which is the post-restore run after the
  mutation test).
- `ctest --output-on-failure -j 4`: `100% tests passed, 0 tests failed out of 204`
  (`ctest_r2_after_refresh.txt`).
- `fix12_pin_consistency_audit.py --refresh`: 39 checked, 0 stale; refreshed
  r15/p20 to 598 / `c187ff5fc44a2794` / seed `607f895985e17c6e`; manual
  playthrough `session_trace_hash` pin -> `c187ff5fc44a2794`
  (`tests/playthrough/test_playthrough.cpp:153`; not covered by the audit
  tool) and CLI regex `records=770 body_records=768` -> ctest 204/204.
  Playthrough CLI actual: `ok=1 records=770 body_records=768 final_tick=2795
  final_screen=load`.
- `dg_gameplay_session_trace.exe full_round` and `--seed 12345`: byte-identical
  to `f6a226f7` base (line diff empty); sha256
  `ddcb2a0793dbd40fa968bc49497b86cceb58215e9d44d0618be978d17db7a5e8`
  (full_round) and `18d1e3493efb8af6f7a5a2b9df64e5a2b7b221c315410a67c04291d75a1f495b`
  (seed 12345); 598 entries / ticks=153 / `c187ff5fc44a2794` and `607f895985e17c6e`.
- a23 lifecycle probe v2 against r2 build (probe copy in temp with removed
  `ProgressSnapshot::initial_lp`, which a48/fix12c removed from the API):
  `summary {"checks": 61, "passed": 61, "failed": 0}`; log has 6 F7 PASS and
  8 F5 PASS lines (`a23_probe_v2_r2.json`, `a23_probe_v2_r2.log`).
- `python tools/gameplay/p15_agent34_ending_closure.py --check --exe
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  --verify-exe`: `[p15-a34] check OK self_digest=sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540
  states=22 next_links=10 imports=54 ending_scripts=11 exe=verified`
  (`p15_ending_closure_r2.txt`). Original exe: 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

#### R2-6. Mutation test proves `1cd37630` clear is real and covered (CONFIRMED)

In `work/fix12d-a35-r2-src` I removed the two
`ctx.pending_script_effects.clear();` lines in
`handle_wb_gameover_navigation` (lines 2890/2910), rebuilt only
`dg_gameplay_session_tests`, and ran it: `Summary: 60/61 tests passed, 7
failed checks` — `fix12d_f7_retry_title_clears_pending_ending_effects` fails
with stale `hide_widget WB_Ending` got 1 vs 0 at
`test_story_script_runner.cpp:1370` x4 (Ending_01 Retry/Title, GameOver
Retry/Title; Ending_02 queues nothing because decoded effects are
suppressed), plus later-ending checks `:1388` got 1 vs 0, `:1392` got 1 vs 0,
`:1394` got 2 vs 1 (`mutation_no_clears_session.txt`). Restored
(`git checkout -- src/gameplay/main_game_session.cpp`), rebuilt -> 61/61, 0
failed checks (`restored_session_tests.txt`). This matches a50's probe claim
(1 stale hide before -> 0 after).

#### R2-7. Completeness audit: pending-effect clearing across exits and scripts (CONFIRMED, with forward-looking note)

- `git grep` over `src` in r2 stack: the only two
  `open_level_by_soft_object_ptr` calls are the retry and title branches of
  `handle_wb_gameover_navigation` (both set `ctx.level_exited = true` then
  `ctx.pending_script_effects.clear()` then `sm.request_clear()`). Other
  `request_clear()` sites (core placeholder states, boot_sequence, CheerState
  bust transition `main_game_session.cpp:2231`) are same-level transitions,
  not level exits. `ctx.level_exited` is set only at those two nav sites and
  reset in `MapEntryState::on_enter` (`:1345`).
- `apply_script_effects_due()` is called at the end of
  `SessionContext::apply_script_execution_effects` (`:932`) and reached every
  tick via `MainGameSession::pump` (`current_seconds = machine.elapsed()`)
  and the enter/run paths; `pending_script_effects` is also cleared when the
  script runner is null/replaced (`:804/:810`). The original UE semantics
  support dropping old-run queued effects on nav: `analysis/ui/umg_bytecode_lift.json`
  WB_GameOver `On Retry` (ubergraph entry 3956) -> L1252 ResetProgressForNewGame
  -> L1324 AsyncSaveData -> L1466 GetRetryOpenLevelOptions -> L1494
  `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)`; `On Title`
  (entry 4116) -> L1594 `OpenLevelBySoftObjectPtr(Boot, true, "From=Menu?")`;
  lift count `OpenLevelBySoftObjectPtr: 2`. Absolute travel tears down the old
  level's WB_Ending/WB_GameOver widgets and latent script actions, so the
  queued CS_Battle_GameOver HideEnding (Wait(2.0)+WaitNext auto-advance) from
  the old run must not fire in the new run. Confidence: bytecode call
  confirmed; engine teardown semantics inferred; live capture BLOCKED.
- Decoded script audit (`analysis/gameplay/event_scripts_decoded.json`, 126
  scripts): 46 scripts contain ending-effect command classes; 11 carry the
  AchieveEnding/ShowEnding/.../HideEnding pattern, all with
  `AchieveEnding -> ShowEnding -> FadeIn -> SetBGMVolume -> Wait -> WaitNext
  -> HideEnding`: `Battle/CS_Battle_GameOver` (orders 5/7/8/11/13(Wait 2.0)/15(WaitNext)/18(HideEnding))
  plus `CS_EVENT_100_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END03_00`,
  `CS_EVENT_END05_00`, `CS_EVENT_END06_00`, `CS_EVENT_END07_01`,
  `CS_EVENT_END08_00`, `CS_EVENT_END09_00`, `CS_EVENT_END10_00`. Current
  MainGameSession only runs `CS_Battle_GameOver` (Ending_01 sync; Ending_02
  suppressed), so the other 10 are not yet wired (round-1 Q2 residual). When
  they are wired, the same single chokepoint (`handle_wb_gameover_navigation`)
  covers their queued HideEnding **if** the exit goes through WB_GameOver
  Retry/Title or the same helper; if a future growth-screen/event-script flow
  exits the level through another path, that path must clear
  `pending_script_effects` too (forward-looking audit note, not a current
  defect). Also note CS_Battle_Win/Draw and event scripts queue FadeIn/Out and
  SetBGMVolume behind waits; those are meant to stay on the session clock
  within the level and are not cleared by same-level transitions.
- Evidence: `decoded_ending_effects_audit.txt`.

### Changes (round 2)

- Appended this round-2 section to `reports/helpers/fix12d-agent-35.md`.
- Added derived evidence under `reports/evidence/fix12d/agent-35/round2/`
  (17 files, ~380 KB): `round2_summary.json`, base/merge/mutation/restored
  session test logs, ctest before/after logs, pin audit before/after JSON,
  full-round and seed-12345 traces for base and r2 stack, a23 probe v2
  JSON/log, p15 check output, decoded ending-effects audit.
- No product code was changed on this branch. Preview/verification worktrees
  (local only): `work/fix12d-a35-r2-src` @ `251e99a0`,
  `work/fix12d-a35-r2-base` @ `f6a226f7`, `work/fix12d-a35-merge60` @
  `f14e9c7b`; builds `work/fix12d-a35-r2-build`, `-r2-base-build`,
  `-merge60-build`.
- Updated `.agent/progress/fix12d-agent-35.md`.

### Verification (round 2)

All commands run from `C:\dgps4-a35` with MinGW g++ 14.2.0 / CMake / Ninja,
`-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20`:
- `cmake --build work\fix12d-a35-r2-build -j 8` -> OK.
- `ctest --test-dir work\fix12d-a35-r2-build --output-on-failure -j 4` ->
  `100% tests passed, 0 tests failed out of 204` (after pin refresh).
- `work\fix12d-a35-r2-build\bin\dg_gameplay_session_tests.exe` -> 61/61, 0
  failed checks; mutation run -> 60/61, 7 failed checks.
- `work\fix12d-a35-r2-base-build\bin\dg_gameplay_session_tests.exe` -> 55/57,
  8 failed checks (stale pins on `f6a226f7` itself).
- `work\fix12d-a35-merge60-build\bin\dg_gameplay_session_tests.exe` -> 57/61,
  13 failed checks (naive f6a226f7 x 78cc11b1 merge).
- `python work\fix12d-a35-r2-src\tools\parity\fix12_pin_consistency_audit.py
  --repo-root work\fix12d-a35-r2-src --build-dir work\fix12d-a35-r2-build
  --refresh` -> 39 checked, 0 stale/missing; 5 advisory agent-21 pins stale.
- `python work\fix12d-a35-r2-src\tools\gameplay\p15_agent34_ending_closure.py
  --check --exe <original exe> --verify-exe` -> check OK ... exe=verified.
- a23 probe v2 via `run_probe.ps1` (temp copy, `ProgressSnapshot::initial_lp`
  line removed) -> 61/61 checks passed.
- `git ls-remote origin refs/heads/agent-60/fix12d ...` -> `78cc11b1`
  (appeared during this round); `origin/agent-20/fix12` still `f6a226f7`;
  `agent-50/help-fix12d` still `4eb2e871`.
- `#fix12d`: posted plan, R2-1..R2-7 findings; background `read --to-me`
  timed out after 200 s (slow fleet-talk), so no incoming DM was read this
  round; no unresolved DM known.

### Handoff / Next steps (round 2)

- **Owner agent-60 / integrators (a33, a55)**: land fix12d on the CURRENT
  owner head `f6a226f7` (do not ship `78cc11b1` as-is; it is `c73d1677`-based):
  1. Cherry-pick/apply `dc30afe6` (a50 r2), `bb4b8fa6` (a11), `38df488e` (a49
     r4), `72ea8a2f`/`78cc11b1` bridge tick-agnostic pin, `1cd37630`/`44e5afe3`
     (a50 pending-effects clear + F2 polarity checks); resolve
     `tests/event_runtime/test_event_router.cpp` as union (bp commands test +
     ending fade/dedup tests).
  2. Unify WB_GameOver nav: one `handle_wb_gameover_navigation` shared by
     GameOverState (after F5 script/choice gating) and Ending01/Ending02,
     keeping the superset F5 trace strings, adding a6's `retry_state` engaged
     projection (`reset_progress_for_new_game` + `retry_*` mirrors +
     `retry_reset_state` trace) and `ctx.pending_script_effects.clear()`
     before `sm.request_clear()` in both retry and title branches; remove the
     inline duplicate (my r2 commit `6fdc603b` is the exact reference).
  3. Rebase a50 test LP assertions 3 -> 0: `test_story_script_runner.cpp`
     `c.retry ? 0 : 1`; `test_main_game_session_results.cpp` `get_lp()==0`
     and trace detail `K[40] @1252 lp=0`.
  4. Refresh pins: `fix12_pin_consistency_audit.py --refresh` ->
     598 / `c187ff5fc44a2794` / seed `607f895985e17c6e`; update
     `tests/playthrough/test_playthrough.cpp` `session_trace_hash` ->
     `c187ff5fc44a2794`; CLI regex `records=770 body_records=768`.
  5. Expected green: ctest 204/204, session 61/61, a23 probe 61/61,
     full_round trace identical to `f6a226f7` base (`ddcb2a07...`), p15
     `exe=verified`.
- **a50**: your `1cd37630` fix and test are sound (mutation-verified); only
  the test LP expectations and the missing a6 retry_state projection in the
  Ending_01/02 path need the rebase above.
- **Still open / unchanged**: removal of T29 evidence row + `enter_ending`
  hook (a32/owner), T28 UI screen_manager legacy, Ending_02 `CS_EVENT_100_00`
  + ShowGrowthScreen (Q2), WB_Ending_Kari `Delay(5.0)` timing collapse, future
  ending-script exit paths must call the pending-effects clear if not via
  WB_GameOver Retry/Title. PS4 console and live original runtime capture
  remain BLOCKED; no console PASS claimed.
