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

---

# fix12 Round 2 addendum — independent verification of owner final `af2ddd78` (helper agent-60)

## Summary

- **Target verified:** `origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
  (tree `5cb71c2865af00360b3314452c4946ae9f127a7a`, committed 2027-01-01
  11:18:05 +0000). The owner branch head was unchanged before and after this
  verification (re-fetched from origin).
- **Method:** fresh clean configure + Release build in
  `C:\dgps4-a60\work\build-a60-final-af2d` (CMake 3.31.6, Ninja, g++ 14.2.0,
  `-DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20 -DDG_BUILD_TESTS=ON`):
  configure exit 0 (10.1 s), build exit 0 (673 steps, 124 executables, 0 errors,
  7 warnings). Then re-ran the owner's whole host matrix, the fix12 helper
  audits, original-exe disassembly checks, and a behavioral probe linked from
  the fresh build.
- **Owner verification claims reproduce:** ctest 205/205; session tests 69/69;
  pin audit PASS (40 pins, 0 stale/missing, 3 artifacts OK); r15 seed 20261229
  and 12345 byte-identical to the committed traces; p20 playthrough 770
  records / 768 body / 106,429 B / `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
  deterministic; par03 boundary 171/171 + 7/7 defect probes; par03 independent
  exe audit 216/216; p07 `--exe` PASS; a19/a6/a52/a53/a57/a56/a40/a36/a22c and
  fix12d ending-fade audits pass; p20 agent-9/31/35/21, AV cue table and parity
  unittest (407 OK, skipped=4) pass. Details and exact numbers are in
  `reports/evidence/fix12/agent-60/round2_verification_summary.txt`.
- **Verdict: NOT ready for `done` / merge to main.** Two confirmed
  original-vs-port functional mismatches are still present in `af2ddd78`
  (Defects B and C below), the checked-in lifecycle probe does not compile
  against the final tree (D), and four evidence/docs/tooling items are stale
  (E, F, G; plus the lifecycle claim in D). The owner report's "Independent
  helper re-verification" section is pending; this addendum is that helper
  response and lists the merge gates in Handoff.

## Findings

### A. Owner matrix reproduced on `af2ddd78` (PASS)

All numbers above come from this fresh tree and build. The exact-byte r15
comparison was done with a raw `cmd.exe` redirect (PowerShell `*>` writes
UTF-16 and must not be used for byte comparison):
`analysis/gameplay/r15_full_round_trace.txt` is 37,580 B, sha256
`4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`, hash
`84d8b725fc947348` (598 entries, 153 ticks) and matches the fresh run
byte-for-byte; seed 12345 gives 37,580 B, sha256
`d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`, hash
`e8295db5d337a882`. `dg_playthrough.exe` ran twice into separate output dirs
and both traces are byte-identical (106,429 B, `a079ce1b...`). `par03_independent_exe_audit.py`
re-derived 216/216 checks against the original exe (sha256 `9c657b78...aa082`,
151,393,064 B) and the fresh cooked-data extracts.

### B. Defect 1 (functional, CONFIRMED) — IsFamOverkill / CalcVictoryCoinReward ignore the player-busted `+0x120` flag

Original exe (`llvm-objdump`, image base `0x140000000`):

- `IsFamOverkill 0x144df26b0`: `0x144df273c cmp byte ptr [rdx+0x120],0` on the
  Player status (`[subsys+0xb0]` -> status `+0x340`), `0x144df2745 mov dl,1`
  when non-zero; `0x144df2763 test dl,dl; jne 0x144df2779` returns false when
  the player is busted. Overkill is true only when `excess >= margin` **and**
  player `+0x120 == 0`.
- Drink apply `0x144daa37f..0x144daa3a2`: when the threshold is reached,
  `mov byte ptr [rsi+0x120],1` marks the player busted.
- `CalcVictoryCoinReward 0x144ded2b0`: `0x144ded350 call IsFamOverkill`,
  `0x144ded355 test al,al; je 0x144ded3a1` skips the
  `OverkillCoinPerAlcohol (+0xf0, CDO 5) * excess` term when false; the base
  reward (`level multiplier * alcohol sum`) is still paid.

Port on `af2ddd78`:

- `src/gameplay/scoring.cpp:1887` and `src/gameplay/scoring.cpp:2152` both
  hardcode `status_obj["byte_0x120"] = JsonValue::make_number(0.0);`.
  `evaluate_overkill(int, int, const ScoringHooks&)` (`scoring.cpp:2135`) has
  no player-busted input at all.
- `src/gameplay/main_game_session.cpp:2203` evaluates overkill in `CheerState`
  **before** `player_busted` is computed at `main_game_session.cpp:2242`;
  `:2244` sets `ctx.last_player_busted` but it is never forwarded to
  `evaluate_overkill` / `evaluate_session_victory_coin`. The event-router /
  `RuntimeEngine` / `scoring_ui` `apply_fam_overkill` / `bind_overkill` paths
  likewise do not receive `last_player_busted`.
- Independent audit `fix12a_agent16_overkill_busted_audit.py` (from
  `origin/agent-16/help-fix12a @ 1a51af47`) on `af2ddd78`: **26/40 passed, 14
  failed** (output: `reports/evidence/fix12/agent-60/a16_overkill_busted_audit_final.txt`).
  Failed checks include missing `VictoryCoinInput::player_busted`, missing
  `evaluate_overkill` `player_busted` parameter, `byte_0x120` feeds in both
  functions, `RuntimeEngine` forwarding `ctx.last_player_busted`,
  `bind_overkill` honouring `player_busted`, the two regression tests, and
  `CheerState` ordering (`CheerState resolves player_busted before evaluate_overkill/overkill_excess`).
- Behavioral probe compiled and linked against the fresh `af2ddd78` libraries
  (`reports/evidence/fix12/agent-60/overkill_probe_output.txt`):
  `evaluate_overkill(60, 50)` -> `overkill=1 excess=10 margin=10`;
  `evaluate_victory_coin_reward(alcohol_score=60, overkill_excess=10)` ->
  `base=170 coins=170`; with `overkill_excess=0` -> `base=120 coins=120`.
  The port therefore pays +50 overkill coins (5 × 10) with no way to exclude a
  busted player, whereas the original returns `IsFamOverkill=false` when
  player `+0x120 == 1` and pays only 120.
- Impact: BustBoth/T27 Draw coin flow awards overkill coins to a busted
  player, and the `CS_EVENT_110_00` FamOverkill / ShowOverkillBonus script
  gate can fire when the original condition is false.
- Fix exists off-branch and is **not** an ancestor of `af2ddd78`:
  `origin/agent-16/help-fix12a @ 1a51af47` ("IsFamOverkill player-busted
  (+0x120) gating in overkill/victory coin").

### C. Defect 2 (functional, CONFIRMED) — retry handler resets progress/fam_won on branches where the original preserves them; Challenge branch misses `fam_won=1`

Original exe `ResetProgressForNewGame 0x144e106f0`:

- Blocked flags `byte [rdi+0x418]` / `[rdi+0x419]` non-zero branch to
  `0x144e1152d` (`xor al,al; ret`) — returns false without rebuild.
- Pending token `dword [rdi+0x1b0] != 0`: clears it and returns `al=1`
  (`0x144e10773`).
- Pending search `byte [rdi+0x1b6] && qword [rdi+0x1c8]`: calls
  `0x144e05f80`, returns `al=1`.
- Last battle `byte [rdi+0x1b4]`: returns `al=1`.
- Only the no-pending path reaches `0x144e10ca9+` where the new-game rebuild
  runs (`DeleteOldSave 0x144e11540` etc.).
- Challenge path tail-jumps `0x144e0e970`, rebuilds, and at
  `0x144e0ea78..0x144e0ea8a` does `mov rax,[rbx+0x3d8]; mov byte ptr [rax+0x1b8],1`
  — i.e. writes save `+0x1b8` (bHasWonAgainstFam) = 1. (`MarkFamWon 0x144e0d530`
  checks/sets the same `[save+0x1b8]`, returning true iff 0->1.)

Port on `af2ddd78`:

- `src/gameplay/main_game_session.cpp:2968` calls
  `ctx.progress->reset_progress_for_new_game()` **unconditionally** before the
  `ctx.retry_state->engaged` branch at `:2971` / `:2981`.
- `MemoryProgressService::reset_progress_for_new_game()`
  (`main_game_session.cpp:515`) wipes `run_alcohol_consumed=0`, `fam_won=false`
  and the recovered baseline; there is no branch gate, and the Challenge
  branch never calls `mark_fam_won()` afterwards.
- Independent audit `fix12_agent49_retry_branch_progress_audit.py` (from
  `origin/agent-49/help-fix12 @ 33532a05`) on `af2ddd78`: **66/69 passed, 3
  failed, VERDICT FAIL** (output: `reports/evidence/fix12/agent-60/a49_retry_progress_audit_final.txt`):
  - `source.apply_helper_present: retry state transition applied before choosing the progress rebuild`
  - `source.rebuild_gate_found: handler gates reset_progress_for_new_game on rebuild_progress`
  - `source.header_comment_corrected: MemoryProgressService header documents retry-restore preservation + Challenge=1`
- Effect: on the Blocked / PendingToken1b0 / ConsumedContinue /
  RestoredLastBattle retry branches the port wipes saved-run progress and
  `fam_won` where the original leaves them untouched; after a Challenge retry
  the port ends with `fam_won=false` where the original wrote
  `save+0x1b8=1`. GameOver Retry in normal GameOverState and in
  Ending_01/Ending_02 (`WB_GameOver` On Retry) both use this handler.
- Fix exists off-branch and is **not** an ancestor of `af2ddd78`:
  `origin/agent-49/help-fix12 @ 33532a05` (63-line `main_game_session.cpp`
  gate + helper + tests/audit).

### D. Defect 3 (tooling, CONFIRMED) — committed lifecycle probe does not compile on the final tree

`powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a60\work\build-a60-final-af2d -CandidateRoot . ...`
exits 1 with `probe compile failed rc=1` (5 compiler error lines, 3 root
causes; output in `reports/evidence/fix12/agent-60/lifecycle_probe_compile_errors.txt`):

- `fix12_lifecycle_probe.cpp:348: 'struct dg::gameplay::session::ProgressSnapshot' has no member named 'initial_lp'`
  — fix12c replaced the slice LP default with `int lp = 0`; the probe still
  writes `snap.initial_lp = lp;`.
- `fix12_lifecycle_probe.cpp:375: no matching function for call to 'construct_at({anonymous}::RecordingPresentation*, ...)'`
  — `RecordingPresentation` is abstract on the final `PresentationService`
  interface (make_shared cannot instantiate it).
- `fix12_lifecycle_probe.cpp:398: 'class dg::gameplay::session::MainGameSession' has no member named 'enter_ending'`
  — fix12d removed the legacy T29 `enter_ending`; final API is
  `enter_state(machine, StateIndex::Ending_01/Ending_02)`.

The probe is not in CMake/ctest, so the 205/205 green run does not catch it.
Consequently `reports/tasks/fix12b.md`'s "independent lifecycle probe v2
61/61" claim cannot be reproduced on `af2ddd78`, and my earlier F7 probe row
(6/6, verified on the pre-integration slice tree last season) also cannot be
re-run against the final tree until this probe is updated. F7 on the final tree
is instead evidenced by the session tests, the p20 playthrough and the
`fix12d_agent49_ending_fade_dedup_exe.py` audit (22/22).

### E. Defect 4 (evidence/guard, CONFIRMED) — fix12b final evidence and duplicate-test guard not integrated

`origin/agent-13/fix12b @ 2d999c83` (fix12b final head; merge-base `40c8da8b`)
is **not** an ancestor of `af2ddd78`. Missing/stale on the final tree:

- `tools/gameplay/check_duplicate_dg_tests.py` is absent (a42 duplicate-DG_TEST
  guard). The duplicate itself was already removed by owner commit
  `8f8587f4`; running a13's guard extracted from its branch on the final tree
  reports `files_scanned=143 total_tests=459 distinct_names=459 duplicates=0
  RESULT PASS`.
- `reports/tasks/fix12b.md` on the final tree is the stale 329-line
  pre-correction version. It still frames `growth_is_level_up_only` as
  "Upstream wiring gap", whereas a13's final evidence (a45/a42) proves
  `ShowLevelUp`/`ShowGrowthScreen` must **not** be wired (`SetLevelUpOnly
  0x144e65f50` is a widget setter; both callers set it themselves); it also
  lacks the post-delivery duplicate-test correction, the F5 audit static-list
  limitation and the ShowLevelUp/ShowGrowthScreen/generated-data residuals.
  `git diff af2ddd78 origin/agent-13/fix12b -- reports/tasks/fix12b.md` is 247
  lines; `-- docs/parity_playthrough.md` is 94 lines.
- Do not copy a13's intermediate `docs/parity_playthrough.md` pins verbatim
  (its bar_round commit `e3bfee98` carries an older intermediate r15 hash from
  the fix12b branch); only the final-value edits (see F) should be brought
  forward.

### F. Defect 5 (docs, CONFIRMED) — stale p20 record-composition table in `docs/parity_playthrough.md`

Final tree `docs/parity_playthrough.md` lines 32-46 say:
"Record composition of the full trace (`769` records = header + `767` body +
summary)", with `event` 595. Actual committed golden
`analysis/parity/p20_trace_golden.json` and the fresh `dg_playthrough.exe` run:
`records=770`, body 768, `event=596` (audio 13, event 596, header 1, input 39,
save 8, score 4, state 74, summary 1, ui 32, video 2). The bar_round table row
(615 records, event 541, state 58, audio 13, score 1, ui 2 for ticks
2570-2723) does match the fresh trace — only the record-composition table is
stale. The owner report's integration note says stale prose pins in
`docs/parity_playthrough.md` were refreshed; that refresh is incomplete.

### G. Defect 6 (audit tooling, CONFIRMED) — in-tree a28 audit fails on the final tree (44/45)

`python tools\gameplay\fix12a_agent28_abort_callback_audit.py` exits 1 with
**44/45**; the single failure is
`gameover_callbacks_shared_completion: complete=on_done aborted=on_done`
(output: `reports/evidence/fix12/agent-60/a28_abort_audit_final.txt`). The tool
still expects the 5-arg `run_script` callback layout; final source
`main_game_session.cpp:3095` uses the F5 6-arg contract
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`.
The a53-adapted tool (`origin/agent-53/help-fix12`, adaptation `8b66e48d` /
helper r3 head `49e8d519`, run here via a temp copy so the worktree stays
clean) passes **45/45** on `af2ddd78`. Production code passes the adapted
audit, but the checked-in audit is stale and cannot be used for closure as-is.

### H. Verified landed / no issue found

- F7 slice (`df3e2406`) is in final history via owner merge `3f252ca3`;
  `fix12d_agent49_ending_fade_dedup_exe.py` 22/22 PASS; a9 save/load F2/F7
  audit 26/26; p20 scoring-flow audit 79/79; the F7 test coverage passes inside
  the 69/69 session tests and the p20 playthrough.
- Ancestors of `af2ddd78`: fix12a final `91579662`, fix12c `04cb1fcf`, fix12d
  `df3e2406`, fix12e `bd369576`; `8f8587f4` removed the accidental duplicate F5
  test; committed pins/goldens match the fresh runs byte-for-byte.
- All owner Verification-table entries reproduce; the failures above are
  outside that table (unmerged helper fixes, probe/tool/docs drift).

### Residuals (unchanged, not re-litigated)

No live original-Windows runtime capture and no PS4 hardware run were
performed. Everything here is static original-exe disassembly + deterministic
host traces. The owner's B_RUNTIME_CAPTURE, B_BP_BYTECODE,
B_RETRY_OPTION_BYTES and "PS4 hardware 0/12" remain BLOCKED as stated; no
console PASS is claimed.

## Changes

- Appended this Round-2 addendum to `reports/helpers/fix12-agent-60.md` on
  `agent-60/help-fix12`; the prior F7 section is preserved unchanged.
- Added compact evidence under `reports/evidence/fix12/agent-60/`:
  `round2_verification_summary.txt`, `a16_overkill_busted_audit_final.txt`,
  `a49_retry_progress_audit_final.txt`, `a28_abort_audit_final.txt`,
  `lifecycle_probe_compile_errors.txt`, `overkill_probe_output.txt`.
- No source/tool edits were made to the owner tree; the owner worktree at
  `work\a60-final-af2d` was left clean (`git status --short` empty). All build
  and scratch artifacts are under `work\`.

## Verification

| check | command | result |
| --- | --- | --- |
| fresh clean configure + build | `cmake -S work\a60-final-af2d -B work\build-a60-final-af2d -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_CXX_STANDARD=20 -DDG_BUILD_TESTS=ON` then `cmake --build work\build-a60-final-af2d --parallel 4` | configure exit 0 (10.1 s); build exit 0, 673 steps, 124 exes, 0 errors, 7 warnings |
| ctest | `ctest --test-dir work\build-a60-final-af2d -j 4 --output-on-failure` | `100% tests passed, 0 tests failed out of 205`, exit 0 |
| session tests | `work\build-a60-final-af2d\bin\dg_gameplay_session_tests.exe` | `69/69 tests passed, 0 failed checks`, exit 0 |
| r15 default | `dg_gameplay_session_trace.exe full_round --seed 20261229` (cmd.exe raw redirect) | 598 entries, 153 ticks, hash `84d8b725fc947348`; 37,580 B; sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2` == committed file; exit 0 |
| r15 seed 12345 | same with `--seed 12345` | 37,580 B; sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`; hash `e8295db5d337a882`; exit 0 |
| p20 playthrough x2 | `dg_playthrough.exe --repo-root . --out <dir> --trace <file> --summary <file>` (two separate dirs) | both exit 0; `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load`; 106,429 B; sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`; byte-identical |
| p20 trace tools | `p20_trace_tool.py validate`, `check-golden`, `determinism --trace A --trace B`; `run_parity.py validate` | PASS / PASS / PASS (`runs=2 identical=true`) / VALID (770 records, all 12 screens); exit 0 |
| pin audit | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a60-final-af2d` | `verdict=PASS`; `pins: 40 checked, 0 stale/missing`; 3 artifacts OK |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build-a60-final-af2d\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | `vectors=171 checks=178 boundary=171/171 defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | `checks=216 passed=216 failed=0 verdict=PASS` |
| p07 validator | `python tools\gameplay\p07_validate.py --exe <original exe>` | `constants 111/111 PASS`; `exe 88/88 + data_checks 14/14 PASS`; `OVERALL PASS` |
| condition default probe | `python tools\parity\fix12_condition_default_probe.py --repo . --exe <exe> --json-out ...` | `PASS: 11/11 offline checks, 7/7 exe checks` |
| script command spec | `python tools\parity\fix12_script_command_spec.py --repo . --exe <exe> --json-out ... --quiet` | `PASS: 81 script checks, 7 exe checks` |
| a19 result command audit | `python tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ...` | 1 result-script run, 7 checks, 0 mismatches (trace hash `84d8b725fc947348`), exit 0 |
| a6 coin flow order | `python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --json ...` | `93/93 checks` PASS |
| a52 polarity bridge | `python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original --out ...` | `checked=42 passed=42 failed=0 -> PASS` |
| a53 F2 MarkFamWon | `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <exe> --json-out ...` | `36/36 passed, 0 failed` PASS |
| a57 overkill branch | `python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ...` | `checks=17 passed=17 failed=0 verdict=PASS` |
| a57 overkill exe | `python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <exe> --json-out ...` | `checks=8 passed=8 failed=0 verdict=PASS` |
| a56 restart audit | `python tools\gameplay\fix12a_agent56_restart_audit.py --exe <exe> --repo . --json` | `checks=26, passed=26, failed=0` |
| a40 retry writers | `fix12_agent40_retry_writers_probe.py --repo . --exe <exe> --json-out ...` then `--check ...` | named 7/7, byte 115/115, call 19/19, pdata 9/9, xrefs 10/10, writer_scan 10/10; CHECK PASS (`probe_canonical_sha256 bf93827b...`) |
| a36 p16 anchors | `fix12_agent36_p16_corpus_anchors.py --exe <exe> --out ...` | status pass (corpus 7, exe 5, model 3) |
| a57 event ids | `fix12_agent57_event_id_audit.py --out ...` | `checks=7 passed=7 failed=0 verdict=PASS` |
| a22c retry witness | `fix12_agent22c_retry_witness_ledger.py --repo . --ctest-output <fresh session tests text> --out ... --out-text ...` | PASS with `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11` |
| fix12d ending fades | `fix12d_agent49_ending_fade_dedup_exe.py --exe <exe> --json ...` | `checks: 22/22 passed, 0 failed; RESULT: PASS` |
| p20 agent-31 acceptance | `p20_agent31_acceptance.py run --runner-cmd "<dg_playthrough.exe> --repo-root {repo} --out {out}" --runs 2 ...` (shell-style runner cmd; JSON argv quoting failed in PowerShell, rerun passed) | PASS, 2 runs identical (`a079ce1b...`, 106,429 B) |
| p20 agent-9 host integration | `p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --out ... --build-dir ...` | PASS `checks=10 failed=[] skipped=[] gaps=[]` sha256 `a079ce1b...` |
| p20 agent-35 acceptance | `p20_agent35_acceptance_audit.py --repo-root . --binary ... --out ... --work-dir ... --json` | `verdict: PASS` |
| p20 agent-21 reference flow | `run_reference_flow.py --repo-root . --build-dir ... --work-dir ... --output ... --evidence ... --runs 2` | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic, checks 63 passed |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --repo . --check` | OK sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`, 25,213 B |
| parity unittest | `python -m unittest discover -s tests\parity -p "test_*.py"` | `Ran 407 tests in 208.060s`, `OK (skipped=4)`, exit 0 |
| **a16 audit** | `python <agent-16 branch tool> --repo work\a60-final-af2d --exe <exe>` | **26/40, 14 FAIL** (Defect B) |
| **a49 audit** | `python <agent-49 branch tool> --repo-root work\a60-final-af2d --exe <exe>` | **66/69, 3 FAIL, VERDICT FAIL** (Defect C) |
| **a28 audit (in-tree)** | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py` | **exit 1, 44/45**, FAIL `gameover_callbacks_shared_completion` (Defect G) |
| **a28 audit (a53-adapted)** | temp copy of `origin/agent-53/help-fix12` tool | **45/45 PASS** |
| **overkill behavioral probe** | small C++ linked against fresh `libdg_*.a` | `evaluate_overkill(60,50): overkill=1 excess=10 margin=10`; `victory_coin(60,excess=10): base=170 coins=170`; `victory_coin(60,excess=0): base=120 coins=120` (Defect B) |
| **lifecycle probe** | `run_probe.ps1 -BuildDir work\build-a60-final-af2d -CandidateRoot .` | **exit 1, `probe compile failed rc=1`**, 3 root causes (Defect D) |
| **fix12b final ancestry** | `git merge-base --is-ancestor af2ddd78 origin/agent-13/fix12b` and tool extraction/run | NOT ancestor; guard tool absent; extracted guard on final tree: 143 files / 459 tests / 0 duplicates PASS; fix12b.md stale (Defect E) |
| **docs vs golden** | compare `docs/parity_playthrough.md` lines 32-46 with `analysis/parity/p20_trace_golden.json` | docs 769/767/event 595 vs actual 770/768/event 596 (Defect F) |
| original exe checks | `llvm-objdump` disassembly of `IsFamOverkill 0x144df26b0`, `CalcVictoryCoinReward 0x144ded2b0`, `Drink apply 0x144daa350`, `MarkFamWon 0x144e0d530`, `ResetProgressForNewGame 0x144e106f0`, Challenge tail `0x144e0e970` | confirms Defects B and C semantics; original exe sha256 matches |

## Handoff / Next steps

Merge gates for owner a20 before `fix12` `done` / main merge:

1. Integrate the a16 player-busted fix (`origin/agent-16/help-fix12a @ 1a51af47`
   or equivalent) into `scoring.{h,cpp}`, `main_game_session.cpp` (resolve
   `player_busted` before `evaluate_overkill`/`overkill_excess`, forward to
   victory coin and `apply_fam_overkill`), `condition_providers`,
   `runtime_engine`, `scoring_ui` plus its regression tests; re-run the a16
   audit to 40/40 and re-check the BustBoth Draw reward excludes the overkill
   term for a busted player.
2. Integrate the a49 retry-branch fix (`origin/agent-49/help-fix12 @ 33532a05`
   logic: apply `RetrySaveState` first, gate
   `reset_progress_for_new_game()` on `ClearedToNewGame` or Challenge rebuild,
   and `mark_fam_won()` after Challenge rebuild) with its tests; re-run the a49
   audit to 69/69.
3. Update `tools/gameplay/fix12_lifecycle_probe` to the final API
   (`ProgressSnapshot::lp`, `enter_state`, current `PresentationService`) and
   run it on a fresh build; record the real result, or remove the
   unreproducible "probe v2 61/61" claim from fix12b evidence/report.
4. Bring forward fix12b final `2d999c83` report corrections and
   `tools/gameplay/check_duplicate_dg_tests.py` (do not copy a13's intermediate
   pins or its stale bar_round hash).
5. Refresh `docs/parity_playthrough.md` record composition to 770 records /
   768 body / event 596 from the final golden; keep the already-correct
   bar_round row.
6. Adapt `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to the final
   6-arg `run_script` contract (a53's 45/45 version) so the in-tree audit is
   green on the final tree.
7. Re-run the full verification matrix and `fix12_pin_consistency_audit.py`;
   regenerate pins only if the a16/a49 changes alter a pinned trace (re-measure,
   do not assume). Then fill the owner report's "Independent helper
   re-verification" section citing this addendum and run `validate` / `done`.

- Do not close `fix12` or merge `agent-20/fix12` into main while Defects B and
  C are present: both are confirmed original-vs-port mismatches and require
  code + test integration, not hardware capture.
- The owner's hardware/live-capture residuals (B_RUNTIME_CAPTURE,
  B_BP_BYTECODE, B_RETRY_OPTION_BYTES, PS4 hardware 0/12) remain BLOCKED as
  stated in `reports/tasks/fix12.md`; no console PASS is claimed here.
