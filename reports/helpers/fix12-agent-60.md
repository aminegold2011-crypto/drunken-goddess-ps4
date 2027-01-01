# fix12 — F7 Ending_01 / T29 / CS_Battle_GameOver legacy hook duplicates (helper agent-60)

## Summary

F7 is fixed on branch `agent-60/help-fix12` (base `origin/agent-20/help-fix12`
@ `bf31797d`, includes the R2-3 bridge, F6, OnAborted, W1 and StartSearchMode
guard). `Ending_01` now follows the recovered `GA_MainGameState_Ending_01` ->
`WB_Ending_Kari` widget flow: localized message from text key
`D7C4F3C04187C6B2839848BE2A35306E`, synchronous `CS_Battle_GameOver` exactly
once, `'Ending ID 1'`, `Delay(5.0)`, `AchieveEnding(1)`, direct `WB_GameOver`
show once and `WB_Ending_Kari` RemoveFromParent. The legacy `T28` replace to
`GameOverState` (second async `CS_Battle_GameOver`, duplicate `WB_GameOver`
show, `to=GameOver` trace row) is removed. A `StoryScriptRunner` execution hook
now applies decoded `achieve_ending` / `show_ending` / `hide_ending` /
`fade_in` / `fade_out` commands end-to-end to session `ProgressService` and
`PresentationService` exactly once per `ScriptExecution`.

Independent a23 lifecycle probe on the same build: F7 `f7_ending_01` **6/6
PASS** (before: 2/6); overall probe moved from **14/36** to **18/36** (the
remaining 18 failures are F5/F1/F2, outside F7). Full `ctest`: **201/201
passed**.

## Findings

- Original evidence used (no iOS port consulted):
  - `analysis/gameplay/p15_agent34_ending_closure.json`:
    `blueprint_ending_assets.Ending_01.ubergraph.message_source_string` =
    `アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`,
    `message_text_key` = `D7C4F3C04187C6B2839848BE2A35306E`; `Ending_02` is
    CDO-only (2 exports, no functions, Q2).
  - `analysis/ui/layouts/widgets/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.json`:
    TextBlock message layout key `FC3AE0394E9E2485770CACB7705C3FAB` with the
    same two-line CRLF source string; `WB_Ending` exists as
    `Bacchus/Art/UI/Ending/WB_Ending.uasset` (heading/name/voice layout).
  - `analysis/gameplay/story_bundle.json` `cs_battle_gameover`: 19 executable
    commands; decoded `StoryScriptRunner` emits 9 events in order:
    `achieve_ending` (`ending_id=1`), `show_ending` (`heading_key=END_HEADING_BAD`,
    `name_key=END_000`, `voice_key=END_000_VOICE`, image
    `T_ENDING_000`, fade 0.3), `fade_in` (duration 0.5), `set_bgm_volume`,
    `wait` 2.0, `wait_next`, `hide_ending` (fade 0.3, keep-back 0.2).
  - agent-23 evidence/report (Kismet pins for `WB_Ending_Kari` Construct
    @244 sync RunScript, @563 format `'Ending ID {ID}'`, @744 Delay(5.0),
    @829 AchieveEnding, @45/@98 direct `WB_GameOver_C` create/AddToPlayerScreen,
    @15 RemoveFromParent; no GameOver state transition).
- Root cause in base `bf31797d`: `run_ending_family()` showed
  `WB_Ending_Kari` with `"Ending ID N"` as message, ran `CS_Battle_GameOver`
  sync, showed `WB_GameOver`, achieved the ending, recorded
  `transition to=GameOver T28` and replaced the state with `GameOverState`.
  `GameOverState::on_enter` then ran `RunScriptAsync(CS_Battle_GameOver)` a
  second time and showed `WB_GameOver` again -> probe mismatches: calls=2
  (sync=1 async=1), `WB_GameOver` count=2, `top=GameOver`, `transition=yes`.
- `MemoryProgressService::achieve_ending()` dedupes ids, so decoded
  `AchieveEnding(1)` plus the explicit `WB_Ending_Kari` AchieveEnding(1) leaves
  exactly one achieved ending `[1]`; for `Ending_02` the explicit call records
  id 2 (the shared decoded script only emits id 1).
- Decoded `show_ending` payload normalization (`FieldNormalization::Text`)
  provides `heading_key`, `name_key`, `voice_key`; `fade_in`/`fade_out`
  provide `duration`; `achieve_ending` provides `ending_id`. Voice playback by
  key name (`END_000_VOICE`) remains a documented name-convention hypothesis
  (`docs/gameplay/av_cues_recovered.md`).
- Out of scope / not changed: `GameOverState` (F5 fix lives on
  `agent-18/help-fix12` @ `8898db4e`; F7 no longer depends on or enters that
  state), F1 BustBoth/T27, F2 BustBartender/T26, and the separate host screen
  model in `docs/architecture/ui_screens.md` / `src/ui` which still names
  `ending_kari_finished -> game_over` (follow-up candidate if that model is
  brought into parity scope).

## Changes

- `src/gameplay/main_game_session.h`:
  - `SessionContext::ending_message_key`, `ending_id_text` and the decoded
    execution replay cursor (`applied_script_runner`,
    `applied_script_executions`, `applying_script_effects`).
  - Declared `SessionContext::apply_script_execution_effects()`.
- `src/gameplay/main_game_session.cpp`:
  - Added `escape_trace_detail()` so embedded CR/LF in the localized message
    keep the line-oriented trace format intact.
  - Added `apply_script_execution_effects()`: for `StoryScriptRunner` only,
    consumes newly recorded `ScriptExecution.events` once per execution
    (re-reads `executions().size()` and copies the event vector each pass for
    nested/reentrant safety; no trace rows added). Routes:
    - `achieve_ending` -> `progress->achieve_ending(ending_id)` (id > 0);
    - `show_ending` -> `show_widget("WB_Ending")`, `set_text("WB_Ending.Heading", heading_key)`,
      `set_text("WB_Ending.Name", name_key)`, `play_audio(voice_key)`;
    - `hide_ending` -> `hide_widget("WB_Ending")`;
    - `fade_in` / `fade_out` -> `start_camera_fade(duration)`.
    `MemoryScriptRunner` and other stand-ins are a no-op. Hook is invoked after
    `scripts->run_script()` returns, inside the `finish`/`abort` continuations
    before the caller callback, and after `scripts->pump()` in
    `MainGameSession::pump()`.
  - Rewrote `run_ending_family()`: `WB_Ending_Kari` show + `EndingID` text;
    `Ending_01` message/key from `D7C4F3C04187C6B2839848BE2A35306E` (literal
    CRLF) and `Ending_02` keeps the CDO-only fallback `"Ending ID 2"`;
    `WB_Ending_Kari.Message` set_text + escaped `ending_message` trace;
    `ending_presentation` trace unchanged; single sync
    `run_script("CS_Battle_GameOver", false)`; `'Ending ID {ID}'` into
    `WB_Ending_Kari.TextBlock_EndingID` + `ending_id_text` trace; `delay`
    trace `WB_Ending_Kari Delay(5.0) before AchieveEnding`; explicit
    `achieve_ending(ending_id)`; direct `show_widget("WB_GameOver")` once +
    `ending_gameover_widget` trace; `hide_widget("WB_Ending_Kari")` +
    `ending_remove_from_parent` trace. No `transition` row and no
    `sm.request_replace(GameOverState)`; state stays `Ending_01`/`Ending_02`.
  - Updated `Ending_01`/`Ending_02` `StateSpec` description strings for
    accuracy; `T28` transition evidence row and hook label
    `"WB_Ending_Kari To GameOver"` are unchanged so the b05 JSON cross-check
    stays intact (now documented as a UI/widget hook, not a state change).
- `tests/gameplay/test_main_game_session_results.cpp`:
  - Rewrote `r15_ending_family_flows`: `Ending_01` asserts localized
    message/key, `Ending ID 1` text, one sync `CS_Battle_GameOver` call,
    achieved `[1]`, delay/achieve/widget/remove traces, `show_widget`
    `WB_Ending_Kari` 1 / `WB_GameOver` 1, `hide_widget` `WB_Ending_Kari` 1,
    top/depth stay `Ending_01`/1, no `T28`/`to=GameOver`/`GameOver` enter/
    `growth_transition`; `Ending_02` equivalent with id 2 and fallback message;
    template `Ending` block unchanged.
- `tests/gameplay/test_story_script_runner.cpp`:
  - Added `fix12_f7_ending_flow_decoded_script_effects_applied_once`: drives
    `Ending_01` with `StoryScriptRunner` over `story_bundle.json`; asserts one
    sync call, decoded event counts (1 achieve/show/hide/fade_in), achieved
    `[1]` once, presentation effects (`WB_Ending` show/hide,
    `WB_Ending.Heading=END_HEADING_BAD`, `WB_Ending.Name=END_000`,
    audio `END_000_VOICE`, `camera_fade=0.50`, `WB_GameOver` once,
    `WB_Ending_Kari` hide), and that later `step()`/`pump()` do not re-apply
    effects or re-run the script.
- `docs/gameplay/session_controller.md`:
  - Added section 3.4 (Ending family and decoded ending command effects),
    updated scope/test tables, state rows 21/22, T28 row and blocker note.

## Verification

Environment: Windows RDP `C:\dgps4-a60`, MinGW g++ (CMake Release, Ninja),
worktree `C:\dgps4-a60\work\a60-fix12`, build dir
`C:\dgps4-a60\work\build-a60-fix12`.

- Build (base and fix, incremental):
  `cmake --build ..\build-a60-fix12 -j 8` -> rc 0 (final 21/21 steps).
- Target tests:
  `..\build-a60-fix12\bin\dg_gameplay_session_tests.exe` ->
  `Summary: 41/41 tests passed, 0 failed checks` (includes
  `r15_ending_family_flows`, `fix12_f7_ending_flow_decoded_script_effects_applied_once`,
  `r15_evidence_transition_table_matches_b05_json`, and the full-round
  memory-runner vs `StoryScriptRunner` equality asserting 568 trace entries,
  hash `aa251774ca587d40`, 57 script executions).
- Full suite:
  `ctest --test-dir ..\build-a60-fix12 -C Release --output-on-failure -j 8` ->
  `100% tests passed, 0 tests failed out of 201` (14-16 s).
- Independent a23 lifecycle probe (source `C:\dgps4-a60\work\a60_a23_probe.cpp`,
  compiled/linked via `C:\dgps4-a60\work\a60_build_probe.ps1` against
  `build-a60-fix12` libs):
  - Base `bf31797d` (before fix; probe rebuilt after stash of my changes):
    `fix12_lifecycle_probe checks=36 passed=14 failed=22`
    - `FAIL f7_ending_01 ending_script_once ... actual=calls=2`
    - `FAIL f7_ending_01 ending_script_sync ... actual=sync=1 async=1`
    - `PASS f7_ending_01 ending_widget_shown ... count=1`
    - `PASS f7_ending_01 ending_achieves_id_1 ... yes`
    - `FAIL f7_ending_01 ending_wb_gameover_shown_once ... actual=count=2`
    - `FAIL f7_ending_01 ending_no_gameover_state_transition ... actual=top=GameOver transition=yes`
  - With fix (final build): `fix12_lifecycle_probe checks=36 passed=18 failed=18`
    - `PASS ending_script_once ... actual=calls=1`
    - `PASS ending_script_sync ... actual=sync=1 async=0`
    - `PASS ending_widget_shown ... actual=count=1`
    - `PASS ending_achieves_id_1 ... actual=yes`
    - `PASS ending_wb_gameover_shown_once ... actual=count=1`
    - `PASS ending_no_gameover_state_transition ... actual=top=Ending_01 transition=no`
  - Probe JSON outputs: `C:\dgps4-a60\work\a60_a23_before.json`,
    `C:\dgps4-a60\work\a60_a23_after.json` (not committed).
  - Remaining 18 probe failures are outside F7: `f5_gameover` 2 (F5: widget/
    growth shown before async script completion; a18 branch `8898db4e`),
    `f1_f7_bustboth_t27` 4 (F1 T27 restart/coin/HideCoinUI ordering),
    `f2_bustbartender_t26` 6 + `f2_bustbartender_t26_fam_already_won` 6
    (F2 T26 script selection/async/WB_CoinFlip).
- Not verified (honest PENDING/BLOCKED): live original Windows runtime capture
  of `WB_Ending_Kari`/`WB_Ending` visuals and audio, and PS4 console rendering
  of the ending flow. No console PASS is claimed. Original text string and
  keys come from committed analysis JSON (`p15_agent34_ending_closure.json`)
  and widget layouts, not from a live capture.

## Handoff / Next steps

- Branch `agent-60/help-fix12` based on `origin/agent-20/help-fix12`
  @ `bf31797d` contains the F7 fix, tests and docs; deliver/validate/helper-done
  per board workflow. a11/a31/a35: please review/cherry-pick rather than
  duplicate F7; the probe `f7_ending_01` row is the acceptance check (6/6).
- If a18's F5 branch (`agent-18/help-fix12` @ `8898db4e`) is merged, no F7
  conflict is expected: `run_ending_family()` no longer calls or replaces
  `GameOverState`; `GameOverState` changes are orthogonal. Re-run the lifecycle
  probe after merging both; expected F5 2 checks fixed while F7 stays 6/6.
- Residual F1/F2 probe failures are owned by their helper branches; not
  touched here.
- Follow-up if in scope: `src/ui` screen model / `docs/architecture/ui_screens.md`
  still models `ending_kari_finished -> game_over` (T28); MainGameSession no
  longer performs that transition. Console/live-original visual verification
  of the ending flow remains BLOCKED/PENDING.
