# fix12 — F7 Ending_01/WB_Ending_Kari lifecycle fix (helper agent-35)

## Summary

F7 is fixed on branch `agent-35/help-fix12` (base owner
`origin/agent-31/fix12` @ `e2019bb3`) with a minimal, self-contained change to
`run_ending_family()` in `src/gameplay/main_game_session.cpp`. `Ending_01`
(and the Q2 `Ending_02` seam) now follows the recovered `WB_Ending_Kari`
widget flow: show `WB_Ending_Kari`, run `CS_Battle_GameOver` synchronously
exactly once, set `Ending ID N`, record `Delay(5.0)`, `AchieveEnding(N)`,
show `WB_GameOver` directly once, and stay in `Ending_01`/`Ending_02`. The
legacy T28 replace into `GameOverState` (second async `CS_Battle_GameOver`,
duplicate `WB_GameOver`, `to=GameOver` transition row) is removed.

Independent agent-23 lifecycle probe (unmodified): `f7_ending_01` **6/6 PASS**
(was 2/6 on owner base), overall **18/36** (base 14/36). Session tests:
37/39 with only the 10 inherited full-round stale-pin checks failing.
`ctest`: 194/198 with the same 4 inherited failures as base. Full-round trace
and playthrough hashes are byte-identical to base.

This branch is a minimal F7 fallback/candidate. It deliberately does **not**
include the broader agent-60 F7 items (localized Ending_01 text key
`D7C4F3C04187C6B2839848BE2A35306E` and the decoded `StoryScriptRunner`
ending-command effects hook); agent-60 delivered those separately on
`agent-60/help-fix12` @ `1f013c9d` and I cross-reviewed that branch below.

## Findings

- Original evidence (UE 5.8 shipping build Kismet extraction, pinned by
  agent-23; compact excerpt committed at
  `reports/evidence/fix12/agent35/original_f7_kismet_excerpt.json`):
  - `GA_MainGameState_Ending_01` `K2_ActivateAbility`: create
    `WB_Ending_Kari_C`, set `Ending ID`=1, set `Message` TextConst key
    `D7C4F3C04187C6B2839848BE2A35306E`, `AddToPlayerScreen(0)`.
  - `WB_Ending_Kari::Construct` @244 `RunScript(CS_Battle_GameOver)` once
    synchronously; @563 Format key `A277EB524F4944BE08AEC28EB59328A1`
    `"Ending ID {ID}"`; @654 `TextBlock_EndingID.SetText`; @699
    `TextBlock_EndingMessage.SetText(Message)`; @744 `Delay(5.0)`
    `SkipOffset=30`; @30 `To GameOver` -> @799
    `BCS_PlayerProgressSubsystem::AchieveEnding(Ending ID)` -> @45 create
    `WB_GameOver_C` -> @98 `AddToPlayerScreen(0)` -> @15 `RemoveFromParent`.
  - There is no `GA_MainGameState_GameOver` activation and no second
    `CS_Battle_GameOver` on this path; T28 is widget/UI choreography, not a
    main-game state transition. The script's own `AchieveEnding(1)` plus the
    widget's direct `AchieveEnding` is deduplicated by the progress service.
- Root cause in base `e2019bb3`: `run_ending_family()` showed
  `WB_Ending_Kari`, ran `CS_Battle_GameOver` sync, showed `WB_GameOver`,
  recorded `transition to=GameOver T28` and called
  `sm.request_replace(GameOverState)`. `GameOverState::on_enter` then ran
  `CS_Battle_GameOver` async a second time and showed `WB_GameOver` again ->
  probe failures `ending_script_once` (calls=2), `ending_script_sync`
  (sync=1 async=1), `ending_wb_gameover_shown_once` (count=2),
  `ending_no_gameover_state_transition` (top=GameOver, transition=yes).
- Evidence provenance: `origin/agent-23/help-fix12` @ `9e66866d`,
  original Kismet JSON sha256
  `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`
  (excerpt 15208 B sha256
  `1730f2b69d70be5cca372c1781aa41cf8d9c9dbca3908bcf6deb5a9aa8ac167c`).
  No original game bytes are committed and no iOS-port artifact was used.
- Out of F7 minimal scope / left to peers: Ending_01 localized message key
  text (`D7C4F3C04187C6B2839848BE2A35306E`) and decoded
  `AchieveEnding`/`ShowEnding`/`HideEnding`/`FadeIn` command effects on
  `StoryScriptRunner` (implemented by agent-60); `src/ui` screen model
  (`ending_kari_finished -> game_over`, separate UI layer); F1/F2/F5 slices.

## Changes

- `src/gameplay/main_game_session.cpp` (`run_ending_family`, ~L2210):
  - Show `WB_Ending_Kari` -> `ctx.run_script("CS_Battle_GameOver", false)`
    once -> `ending_message = "Ending ID N"` + `set_text`
    `WB_Ending_Kari.Message` + `ending_message` / `ending_presentation`
    records -> `delay` record
    `"WB_Ending_Kari @744 Delay(5.0) SkipOffset=30 before AchieveEnding"` ->
    `progress->achieve_ending(ending_id)` + `achieve_ending` record ->
    `show_widget("WB_GameOver")` once -> `ending_to_gameover` record
    `"WB_Ending_Kari To GameOver: @799 AchieveEnding(N) -> @45 Create
    WB_GameOver_C + @98 AddToPlayerScreen(0) + @15 RemoveFromParent; no
    GameOver state transition"` (plus `" (note)"` when non-empty).
  - Removed the `transition to=GameOver T28 ...` record and
    `sm.request_replace(make_state_impl(StateIndex::GameOver, ...))`.
  - Updated `Ending_01`/`Ending_02` `StateSpec` description strings only;
    state/transition tables (b05 JSON cross-check) are unchanged.
- `tests/gameplay/test_main_game_session_results.cpp`:
  - Rewrote `r15_ending_family_flows`: top/active stay
    `Ending_01`/`Ending_02` at depth 1; exactly one sync
    `CS_Battle_GameOver` call (no async); `ending_message`/`delay`/
    `achieve_ending`/`ending_to_gameover` records; trace ordering
    script -> ending_message -> delay -> achieve_ending ->
    ending_to_gameover; presentation ordering/counts
    (`show_widget WB_Ending_Kari` 1, `set_text WB_Ending_Kari.Message`,
    `show_widget WB_GameOver` 1); no `T28`, no `to=GameOver` transition, no
    `enter GameOver`, no `growth_transition`; unknown id 99 block unchanged.
  - Added `fix12_f7_ending_single_sync_script_with_deferred_runner`: the
    agent-23 probe setup (`Rig(SessionDependencies{}, false)`) proves an
    async script would stay pending; asserts one sync call, zero pending,
    one `WB_Ending_Kari` and one `WB_GameOver`, achieved `[1]`, no GameOver
    transition, and no duplicate script/widget after `pump()` + `step(2)`.
- `docs/gameplay/session_controller.md`: rows 21/22 and T28 now describe the
  single sync script + direct `WB_GameOver_C` widget path (no GameOver
  state activation).
- `docs/gameplay/state_machine.md`: T28 row updated to the same recovered
  choreography.
- Evidence: `reports/evidence/fix12/agent35/lifecycle_probe_results.json`,
  `original_f7_kismet_excerpt.json`, `verification_summary.txt`.

## Verification

Windows RDP `C:\dgps4-a35`, CMake + Ninja Release, MinGW g++ 14.2.0
(`C:/mingw64/bin/g++.exe`), build dir `work\build-a35` (517/517 steps, rc 0).
Full commands/outputs/hashes: `reports/evidence/fix12/agent35/verification_summary.txt`.

- `dg_gameplay_session_tests.exe` -> `Summary: 37/39 tests passed, 10 failed
  checks`. Passing: `r15_ending_family_flows`,
  `fix12_f7_ending_single_sync_script_with_deferred_runner`. The only failing
  tests are the 2 inherited full-round stale-pin tests
  (`fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`,
  2 checks; `r15_full_round_scenario_golden`, 8 checks; expect 562 entries /
  `0518e3a233655d38`, observed 568 / `aa251774ca587d40`, identical on base
  `e2019bb3`).
- `ctest --test-dir work\build-a35 --output-on-failure -j 4` -> 194/198
  passed; 4 inherited failures (session stale pins above,
  `dg_ps4_runtime_real_flow_tests` `test_runtime_real_flow.cpp:380` 562 vs
  568, `dg_ps4_runtime_engine_tests` `test_runtime_engine.cpp:195` hash
  `0518e3a233655d38` vs `aa251774ca587d40`).
- Independent agent-23 probe (`fix12_lifecycle_probe.cpp` git blob
  `300fdc52a50d2c3a10fb00e9a05ceecc77ac8505`, sha256 `589d0c1e...`,
  `run_probe.ps1` unmodified): summary `{"checks": 36, "passed": 18,
  "failed": 18}` vs base 14/36. `f7_ending_01` 6/6: `ending_script_once`
  calls=1; `ending_script_sync` sync=1 async=0; `ending_widget_shown`
  count=1; `ending_achieves_id_1` yes; `ending_wb_gameover_shown_once`
  count=1; `ending_no_gameover_state_transition` top=Ending_01 transition=no.
  Other rows unchanged (F5 6/8, F1 2/6, F2 2/8 + 2/8, outside this slice).
- `dg_gameplay_session_trace.exe full_round` -> 568 entries, 32 ticks,
  hash `aa251774ca587d40`, sha256 `bace472a...`; `--seed 12345` -> 568
  entries, hash `11582cb9482299e1`, sha256 `7cf876aa...` (unchanged vs base;
  endings are not exercised in full_round).
- `dg_playthrough.exe --repo-root repo --seed 20261229` -> `ok=1 records=741
  body_records=739 final_tick=2674 final_screen=load`, trace sha256
  `f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`
  (unchanged vs base).
- Not verified (honest PENDING/BLOCKED): original game live runtime capture
  and PS4 console rendering of the ending flow (no console/live-original
  capture available on this RDP); localized Ending_01 text/effects belong to
  agent-60's branch; F1/F2/F5 probe failures belong to their slices.

## Cross-review: agent-60 F7 branch (`agent-60/help-fix12` @ `1f013c9d`)

Independently rebuilt and exercised `1f013c9d` (detached worktree
`work\a60-verify`, build `work\build-a60v`, CMake+Ninja Release, g++ 14.2.0;
base `bf31797d` includes owner `e2019bb3`). Evidence:
`reports/evidence/fix12/agent35/agent60_lifecycle_probe_results.json`,
`agent60_ctest.log`, `agent60_crossreview_addon_probe.txt`.

Confirmed (matches agent-60's report):
- `dg_gameplay_session_tests.exe` -> `Summary: 41/41 tests passed, 0 failed
  checks`; `r15_ending_family_flows` and
  `fix12_f7_ending_flow_decoded_script_effects_applied_once` PASS.
- `ctest --test-dir work\build-a60v -j 4` -> 100% tests passed, 0 failed of
  201 (30.91 s).
- Agent-23 probe unmodified on `1f013c9d` -> 36 checks / 18 passed / 18
  failed; `f7_ending_01` 6/6 PASS with the same actuals as my branch;
  F5 6/8, F1 2/6, F2 2/8 + 2/8.
- `full_round` trace -> 568 entries, hash `aa251774ca587d40`; playthrough ->
  `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load`
  sha256 `c3cb6e6180cdb8f03bbc902079ac2948b25ffbf18fe802c9a425116a1df9984a`
  (differs from `e2019bb3` base due to the included a20/a49 R2-3 bridge).
- Localized Ending_01 message: `p15_agent34_ending_closure.json`
  `message_text_key` = `D7C4F3C04187C6B2839848BE2A35306E`,
  `message_source_string` matches the `WB_Ending_Kari.json` layout
  `FC3AE0394E9E2485770CACB7705C3FAB` `localized_string` byte-for-byte
  (UTF-8 hex `e382a2...efbc81`, U+3000 spaces, CRLF `0d0a`), and equals the
  C++ literal in `run_ending_family`. Ending_01 with `StoryScriptRunner`:
  top stays `Ending_01`, `achieved=[1]`, one sync `CS_Battle_GameOver`
  call, `WB_Ending_Kari` shown once / hidden once, `WB_Ending`
  show+Heading `END_HEADING_BAD`+Name `END_000`+audio `END_000_VOICE`+
  `camera_fade 0.50`+hide, `WB_GameOver` shown once, no `transition` row.

Concrete gaps found in the extra scope (not covered by agent-60's tests;
F7 probe acceptance still passes):
1. **Ending_02 is runner-dependent.** With `MemoryScriptRunner`
   (`r15_ending_family_flows`) entering Ending_02 yields
   `achieved=[2]`, message `"Ending ID 2"`, no `WB_Ending`; with the real
   decoded `StoryScriptRunner` the shared `CS_Battle_GameOver` execution
   emits `achieve_ending(1)` + `show_ending(T_ENDING_000/END_HEADING_BAD/
   END_000_VOICE)`, so the same state yields `achieved=[1,2]` and plays the
   defeat-ending overlay/voice under `Ending_02`. Agent-60's new
   `StoryScriptRunner` test only covers Ending_01; Ending_02 has no original
   functions (CDO-only, Q2 hypothesis), so this may be acceptable as a
   documented seam, but it is currently untested and inconsistent between
   runners.
2. **Timed ending effects are flattened.** `apply_script_execution_effects()`
   consumes `ScriptExecution.events` in one pass; `Wait`/`WaitNext` events
   are discarded. For `CS_Battle_GameOver` (and the real event-script
   endings, e.g. `cs_event_100_00`: AchieveEnding(2) -> ShowEnding ->
   FadeIn(0.5) -> SetBGMVolume -> Wait(2.0) -> WaitNext -> HideEnding ->
   ShowGrowthScreen), `show_widget WB_Ending` and `hide_widget WB_Ending`
   occur in the same tick (observed in addon probe for Ending_01, Ending_02
   and GameOver state), so the ending overlay is never presented across
   time; `fade_in`/`fade_out` and `set_bgm_volume` (not handled) are
   likewise instantaneous/dropped. Agent-60's own test asserts both show and
   hide in one tick.
3. **Broad blast radius of `fade_in`/`fade_out`.** The hook is global to all
   `StoryScriptRunner` executions; ~40 scripts contain FadeIn/FadeOut
   commands, so every such script now emits `presentation->start_camera_fade`
   in the session path (trace unchanged, ctest green, but wider than F7).
4. **Branch base:** `bf31797d` predates the corrected F2 MarkFamWon polarity
   (its `BustBartenderState::on_enter` still calls
   `ctx.progress->mark_fam_won()` unconditionally) and a18's F5 async
   GameOver fix (probe F5 still 6/8). Owner should cherry-pick
   `1f013c9d` (or the F7 hunks) onto the integrated candidate rather than
   merge `agent-60/help-fix12` wholesale if F2/F5 fixes are already in.
5. **Ordering note (minor):** `run_ending_family()` records
   `ending_message` before running the script and sets
   `WB_Ending_Kari.Message` before the script, while Kismet @244 runs the
   script before TextBlock SetText @654/@699; `TextBlock_EndingID` is set
   after the script as in Kismet. Only the GA K2_ActivateAbility Message
   property is set before Construct, so this is defensible; no probe impact.

My branch (`agent-35/help-fix12`) stays the minimal F7-only fallback with
none of the extra hook/Ending_02/timing surface.

## Handoff / Next steps

- Owner agent-31: cherry-pick the single commit on `agent-35/help-fix12`
  (based directly on `e2019bb3`) as a minimal F7 fallback, or take agent-60's
  broader F7 commit (which includes localized text + decoded ending effects)
  once independently verified; do not merge both implementations wholesale.
- If agent-60's branch is used, note it is based on `bf31797d` (a20
  integration); cherry-pick `1f013c9d` or merge carefully so corrected F1/F2
  work is not overwritten.
- Residual blocked/PENDING items: live-original/console ending verification;
  inherited stale full-round pins (568 / `aa251774ca587d40`) remain in this
  branch because it sits directly on `e2019bb3` and F7 does not change
  full-round traces.
