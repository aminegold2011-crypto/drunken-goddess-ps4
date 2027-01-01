# fix12 helper (agent-16) — Round 1 F3/F4/F8 + Round 2 final-tree verification and IsFamOverkill player-busted fix

## Round 2 Summary

Independent verification of owner final head `origin/agent-20/fix12 @ af2ddd78`
(source tree `5cb71c28`) found the **IsFamOverkill player-busted (+0x120) gating
mismatch still OPEN**: the final tree still hardcodes `byte_0x120 = 0.0` in both
`scoring::evaluate_overkill` (for `CS_Battle_Draw`/`CS_EVENT_110_00` overkill)
and `scoring::evaluate_victory_coin_reward` (for
`CalcVictoryCoinReward`), while `CheerState` evaluates overkill at
`src/gameplay/main_game_session.cpp:2203` **before** resolving
`player_busted` at `:2242`. The original `IsFamOverkill 0x144df26b0` returns
false when the Player status byte `[playerStatus+0x120]` is non-zero
(`0x144df273c cmp byte ptr [rdx+0x120],0`, `0x144df2745 mov dl,1`,
`0x144df2763 test dl,dl; jne false`), and `CalcVictoryCoinReward 0x144ded2b0`
calls it at `0x144ded350` to gate the `+5*excess` overkill term. On a `BustBoth`
where the Player busts and Fam excess is >= 10, `af2ddd78` therefore awards
`+5*excess` overkill coins and sets `ctx.overkill_excess` where the original
awards base coins only. The committed F2 disposition in `reports/tasks/fix12.md`
claims `FIXED (host)`; that overstates F2 until this gating is merged or recorded
as OPEN.

I cherry-picked my verified fix `1a51af47` (from `agent-16/help-fix12a`) onto
`af2ddd78` as commit **`1dda000e`** on branch `agent-16/help-fix12` (one commit,
only the IsFamOverkill/player-busted slice plus its tests/evidence/audit tool).
The only cherry-pick conflict was a both-added-tail hunk in
`tests/gameplay/test_scoring.cpp`; I kept both `growth_transition_initial_level_params_old_equals_new`
and the new `fix12a_agent16_is_fam_overkill_excludes_busted_player` test.

## Round 2 Findings

- **Baseline `af2ddd78` (unmodified) source mismatch:**
  - `src/gameplay/scoring.cpp:1887` and `:2152`:
    `status_obj["byte_0x120"] = JsonValue::make_number(0.0);`;
  - `src/gameplay/main_game_session.cpp:2203` calls `scoring::evaluate_overkill(...)`,
    and only at `:2242` computes `const bool player_busted = is_bust_outcome(player_app.outcome);`;
  - `src/event_runtime/src/condition_providers.cpp:572/576` +
    `src/event_runtime/src/event_router.cpp:606` +
    `src/ps4_app/runtime_engine.cpp` `apply_battle_overkill` do not carry a
    `player_busted` parameter; `src/scoring_ui/scoring_ui.cpp:643` hardcodes
    `predicate.player_status_byte_0x120 = 0;`;
  - `src/gameplay/main_game_session.cpp:3916` full-round StoryScriptRunner
    `apply_fam_overkill(...)` also omits the Player bust status.
- **Baseline audit tool run:** `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo <af2ddd78 worktree>`
  -> **`Summary: 26/40 checks passed, 14 failed`** (exit 1). The 14 failures are
  exactly the missing `player_busted` threading + new regression tests
  (evidence: `reports/evidence/fix12/agent-16/baseline_af2ddd78_overkill_busted_audit.txt`).
- **Original exe evidence (rechecked):** `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`:
  `IsFamOverkill 0x144df26b0` loads Fam status `[subsys+0xb8]->+0x340` and
  Player status `[subsys+0xb0]->+0x340`; `0x144df273c` compares `[rdx+0x120]`
  and `0x144df2763/65` makes the result false when busted; `CalcVictoryCoinReward
  0x144ded2b0` calls it at `0x144ded350` with `test al,al; je 0x144ded3a1`
  (`0x144ded3a1` base-only) and adds `[rule+0xf0]` (CDO 5) * excess at
  `0x144ded397` only on true. Drink apply `0x144daa3a2` sets `[rsi+0x120]=1`
  on bust. Bar-rule vector V128 (`analysis/gameplay/bar_rule_vectors.json`)
  pins overflow 10 + busted player -> false.
- **Patched preview `1dda000e` (af2ddd78 + fix):** full Release build exit 0;
  audit tool **40/40 PASS**; `ctest` **205/205**; `dg_gameplay_session_tests`
  **70/70** (baseline 69/69 + new `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`);
  `dg_scoring_tests` **19/19** (baseline 18/18 + new
  `fix12a_agent16_is_fam_overkill_excludes_busted_player`);
  `dg_event_runtime_tests` **98 tests, 0 failed**; `dg_scoring_ui_tests` **11/11**.
- **Corroborated concurrently reported final-head defects (not fixed by this
  slice):** (1) `tools/gameplay/check_duplicate_dg_tests.py` and the corrected
  `reports/tasks/fix12b.md` from `agent-13/fix12b @ 2d999c83` are absent from
  `af2ddd78` (a33/a50); (2) committed
  `tools/gameplay/fix12a_agent28_abort_callback_audit.py` exits 1 on
  `af2ddd78` (44/45; `gameover_callbacks_shared_completion` still expects the
  old 5-arg GameOver call while source uses the 6-arg shared completion; a53/a33);
  (3) stale a28 evidence JSON and doc prose (`fix12.md`, `parity_playthrough.md`)
  do not match the final source/trace; (4) a49 retry/navigation
  `reset_progress_for_new_game` early-return gap and a9 `save+0x1b8` attribution
  finding remain for owner integration.

## Round 2 Changes

- Local branch `agent-16/help-fix12` = `af2ddd78` + commit `1dda000e`
  ("fix12a helper agent-16: IsFamOverkill player-busted (+0x120) gating in
  overkill/victory coin") — cherry-pick of `1a51af47` (identical source/test
  changes, evidence and audit tool; only `tests/gameplay/test_scoring.cpp`
  conflict resolved by keeping both tail tests).
- Code/test delta on top of `af2ddd78` (same 14 files as fix12a slice):
  `VictoryCoinInput::player_busted`; `evaluate_overkill(..., player_busted)`
  and `evaluate_victory_coin_reward` feed byte `+0x120`; `CheerState` resolves
  and publishes `ctx.last_player_busted`/`last_fam_busted` before
  `evaluate_overkill`/`on_overkill_evaluated`; `evaluate_session_victory_coin`
  forwards `ctx.last_player_busted`; `apply_fam_overkill`/
  `apply_battle_overkill`/`RuntimeEngine`/full-round wrapper/`bind_overkill`
  forward it; four regression test additions; audit tool
  `tools/gameplay/fix12a_agent16_overkill_busted_audit.py` + evidence.
- Evidence committed under `reports/evidence/fix12/agent-16/`:
  `baseline_af2ddd78_{ctest,session,scoring,overkill_busted_audit}.txt` and
  `fix_1dda000e_{ctest,session,scoring,event_runtime,scoring_ui,overkill_busted_audit}.{txt,json}`.

## Round 2 Verification

All commands run from `C:\dgps4-a16\repo` with build dir
`C:\dgps4-a16\work\a16_fix12_build` (MinGW c++/Ninja Release).

1. Baseline `af2ddd78` (before cherry-pick):
   - `cmake --build C:\dgps4-a16\work\a16_fix12_build -j 4` -> exit 0.
   - `ctest --test-dir C:\dgps4-a16\work\a16_fix12_build --output-on-failure -j 4`
     -> **`100% tests passed, 0 tests failed out of 205`** (corroborates owner
     claim).
   - `dg_gameplay_session_tests.exe` -> `Summary: 69/69 tests passed, 0 failed checks`.
   - `dg_scoring_tests.exe` -> `Summary: 18/18 tests passed, 0 failed checks`.
   - Audit tool against detached `af2ddd78` worktree -> `Summary: 26/40 checks passed, 14 failed`.
2. Patched `agent-16/help-fix12 @ 1dda000e`:
   - `git cherry-pick 1a51af47` -> clean except both-added test tail in
     `test_scoring.cpp`, resolved keeping both tests; commit `1dda000e`.
   - `cmake --build C:\dgps4-a16\work\a16_fix12_build -j 4` -> exit 0 (76/76 steps).
   - `ctest --test-dir C:\dgps4-a16\work\a16_fix12_build --output-on-failure -j 4`
     -> **`100% tests passed, 0 tests failed out of 205`**.
   - `dg_gameplay_session_tests.exe` -> **`Summary: 70/70 tests passed, 0 failed checks`**;
     `dg_scoring_tests.exe` -> **`Summary: 19/19 tests passed, 0 failed checks`**;
     `dg_event_runtime_tests.exe` -> `[==========] 98 test(s) run, 0 failed`;
     `dg_scoring_ui_tests.exe` -> `Summary: 11/11 tests passed, 0 failed checks`.
   - `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py` -> **`Summary: 40/40 checks passed, 0 failed`**.
3. Host-only verification; PS4 console/hardware run remains PENDING and not claimed.

## Round 2 Handoff / Next steps

- **Owner agent-20 (fix12):** cherry-pick `1dda000e` (or merge
  `agent-16/help-fix12`) on top of `af2ddd78` before `fix12 done`, then either
  keep the final-tree pins unchanged (no trace hash changed in my test run:
  ctest 205/205 with owner pins) and update the F2/F1 disposition in
  `reports/tasks/fix12.md` to reference the player-busted gating fix instead of
  claiming F2 fully FIXED before this commit. Also reconcile the still-open
  a33/a53/a49/a50 items above; do not sign off `fix12` until all are merged or
  listed as OPEN/BLOCKED.
- **Agent-31 / agent-53 / agent-34 / agent-44:** reproduce baseline mismatch
  with `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo C:\dgps4-a16\work\wt_a16_af2_baseline`
  (26/40, 14 fails) and patched result on `agent-16/help-fix12` (40/40).
- Round 1 report below remains valid for F3/F4/F8 integration history.

---

# Round 1 — F3/F4/F8: BustPlayer T23/T24/T25 and decoded EventScript execution

## Summary

Helper slice on `agent-16/help-fix12` (base candidate `a520f1f1`), announced in
`#fix12`: F3 (BustPlayer/T23 waits for `RunScriptAsync(CS_EVENT_020_00)`
OnCompleted/OnAborted before `GameOver`), F4 (`CS_Battle_Lose` receives
`RemainLife=GetLP()`, `WB_CoinFlip`/`WB_CoinFlipResult` RNG + `WaitDelay(2.0)`
and real `CS_Battle_Lose` handling instead of a recorded no-op), and F8 (the
session script path executes the decoded EventScript commands/arguments through
the recovered EventScript VM instead of the record-only `MemoryScriptRunner`),
plus production wiring, regression tests, refreshed session golden and docs.

All work is verified on a fresh Release Ninja build of the branch:
`dg_gameplay_session_tests` 35/35 (6 new fix12 tests), full `ctest -j 8`
198/198, `dg_playthrough` `ok=1 records=735 body_records=733` with
`script_executions=57`, `script_commands_executed=1012`, `script_faults=0`, and
`dg_gameplay_session_trace full_round` is byte-identical to the refreshed
562-entry golden (`hash=0518e3a233655d38`). The par03 boundary audit still
reports `boundary=171/171 pass` with 7 open fix03 scoring defect probes
(M1/M2/M3/M5/M6, outside this helper slice); live original-game/console capture
remains **BLOCKED** (not PASS).

## Findings

### Original-game decoded evidence

Read from the committed decoded manifests (derived from the original shipping
build; no original binaries were committed):

- `analysis/gameplay/event_scripts_decoded.json` — 3,447,156 B,
  sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`;
  counts: 126 assets, 6,547 exports decoded, 0 failed, errors 0;
  verification `checked_exports=6547`, `mismatch_count=0`.
- `analysis/gameplay/story_bundle.json` — 3,475,630 B,
  sha256 `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`;
  126 assets.
- `analysis/gameplay/bar_state_machine_recovered.json` — 328,429 B,
  sha256 `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`.

Command: `python C:\Users\RDP\AppData\Local\Temp\opencode\a16_orig_check.py`
(run from `repo\`, `PYTHONUTF8=1`). Results:

- **`CS_Battle_Lose`** (root export 41, 19 execution-order exports):
  - Switch conditions `BCS_ChobiCondition_RemainLife` export 25 (default
    `Value=0`), export 26 (`Value=2`), export 27 (`Value=3`);
  - Case 28 (condition export 25, default 0 -> Equal 0) dialogues
    `EVE_021_000`, `EVE_021_010`;
  - Case 29 (condition export 26, Value=2) dialogues `EVE_022_000`,
    `EVE_022_010`;
  - Case 30 (condition export 27, Value=3) dialogues `EVE_023_000`,
    `EVE_023_010`, `EVE_023_020`;
  - Top-level `BCS_ChobiCommand_StartSearchMode` export 24, `Win=false`
    (order 18), always executed after the switch;
  - So `RemainLife=1` matches no case but still runs
    `StartSearchMode(Win=false)`; `RemainLife=2` selects case 1
    (`EVE_022_*`); `RemainLife=3` selects case 2 (`EVE_023_*`).
  - Other top-level command classes: RemoveAllGlasses, SetBGMVolume x2,
    PlaySE x2, EnableDrunkEffect, SetDrunkEffectLevel x2, PlayFamAnim, FadeOut,
    Dialogue.
- **`CS_EVENT_020_00`** (63 execution-order exports): 23 comments, 8
  `CBS_Command_RunScript` (`CS_EVENT_020_Vomit`, `CS_Comic_ImageIn` x3,
  `CS_Comic_ImageOut` x3, `CS_Comic_Exit` — all present in the bundle),
  6 `CBS_Command_Wait` with `Seconds = [2.0, 0.625, 0.2, 0.5, 0.1, 0.5]`,
  7 dialogues `EVE_END01_000..060`, 1 StartComic, 1 WaitNext, 1 PlayBGM,
  3 ChangeComicImage.
- **`CS_Battle_GameOver`** (execution order
  `[6,7,8,11,12,0,13,4,1,14,15,3,16,18,17,5,9,10,2]`): `AchieveEnding`
  `EndingID=1`; `ShowEnding` image
  `/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000`
  (`FadeSeconds=0.3`); `FadeIn` `Duration=0.5`; `SetBGMVolume`
  `Volume=0.3, Duration=0.3`; `WaitNext`; `HideEnding`
  `FadeSeconds=0.3, KeepBackSeconds=0.2`.
- **`CS_Battle_Win`** (325 exports, 103 execution-order exports): contains
  `BP_ChobiCommand_AddCoinBattleWin_C` (1), `BP_ChobiCommand_HideCoinUI_C` (1),
  `BCS_ChobiCommand_HideOverkillBonus` (1), `BCS_ChobiCommand_ShowLevelUp` (1),
  `BCS_ChobiCommand_StartSearchMode` (3).

### Baseline gaps at `a520f1f1`

- `src/gameplay/main_game_session.cpp:1785`: LP==0 branch called
  `ctx.run_script("CS_EVENT_020_00", true)` and immediately
  `replace_with(... GameOver ...)` without waiting for OnCompleted/OnAborted.
- `:1791`: `ctx.run_script("CS_Battle_Lose", true)` passed no
  `RemainLife` arguments; `:1792` read a hard-coded config bool
  (`bust_coin_flip_result=true`, `main_game_session.h:665`) and only recorded
  `bust_coin_flip_result`, with no WB_CoinFlip/WB_CoinFlipResult UI hand-off or
  `WaitDelay(2.0)`.
- `MemoryScriptRunner::run_script` (`:325`) stored only `{script, async}` and
  completed immediately: no script command, condition or argument executed on
  the session path.

## Changes

All changes are in `repo\` on branch `agent-16/help-fix12` (base `a520f1f1`).

- **`src/gameplay/main_game_session.h` / `.cpp`**
  - Added `ScriptRunArgs{ints}` with `describe()` (`RemainLife=3`),
    `ScriptRequest{script_id, async, args}`, and
    `ScriptRunner::run_script(request, done, on_aborted)` (default forwards to
    the 3-arg entry) plus `has_pending()`.
  - `MemoryScriptRunner` records args, keeps deferred async `done` and
    `on_aborted` continuations, adds `abort_pending()`, `completed()` and
    `aborted()`.
  - `SessionContext::run_script(script_id, async, on_complete, args,
    on_aborted)` passes the request to the runner, appends args to the `script`
    trace detail and emits `script_completed` / `script_aborted`.
  - **F3**: LP==0 now dispatches `CS_EVENT_020_00` with an `on_script_finished`
    callback (guarded by `fired` and `active_state == BustPlayer`); the
    `T23` transition to `GameOver` happens from that callback for both
    OnCompleted and OnAborted.
  - **F4**: LP!=0 passes `ScriptRunArgs{RemainLife=lp}` to `CS_Battle_Lose`,
    draws the coin result from `ctx.rng.next_u64() & 1` unless
    `bust_coin_flip_fix_result` injects a fixed value, calls
    `show_widget("WB_CoinFlip")`, `hide_widget("WB_CoinFlip")`,
    `show_widget("WB_CoinFlipResult")`, and records `coin_flip_ui` and
    `wait_delay` (`WaitDelay=2.000000 IsFront=...`) before the T24/T25 branch.
    Defaults changed: `bust_coin_flip_result=false`,
    `bust_coin_flip_fix_result=false` (tests/scenario set the fix flag where a
    fixed outcome is required).
  - Added `run_full_round_scenario(seed, std::shared_ptr<ScriptRunner>)`
    overload; the deterministic scenario sets the T25 fixed coin result to
    `true` so the existing T25 flow is preserved.
- **`src/gameplay/story_script_runner.h` / `.cpp`** (new; 5,626 B /
  10,098 B, sha256 `93bf87ba0a1318bb3a0f641299f323d66a3251f25cce9f9a92f225192b105035`
  / `e78e63e8d8f7ab2e3b64076e67ca0d2c2105df1c9aad0d5cc18b1d6ae4ce8719`)
  - `StoryScriptRunner final : public ScriptRunner` over
    `dg::story::ScriptLibrary` + `dg::story::ScriptVm`. Loads the decoded
    `story_bundle.json` assets, injects `ScriptRunArgs.ints` into
    `vm.conditions().ints`, and evaluates `BCS_ChobiCondition_RemainLife`
    against the `RemainLife` argument using `compare_int_condition` (optional
    host evaluator fallback).
  - Drives the VM synchronously to completion (timers advanced by configurable
    step, auto advance/choice/external resume; 200,000-step guard), captures
    `ScriptExecution` (`found/finished/faulted/final_status`,
    `executed_commands`, `unknown_commands`, events, diagnostics, `last_error`)
    with `class_count()`/`event_count()`/`find_event()` helpers, and exposes
    `calls()`, `executions()`, `last_execution()`, `has_call()`, `completed()`,
    `aborted()`, `pending_count()`.
  - Supports deferred async callbacks (`defer_async_callbacks`, default false
    to match the synchronous session model), `pump()` -> OnCompleted and
    `abort_pending()` -> OnAborted.
- **Production wiring of F8**
  - `src/gameplay/main_game_trace_main.cpp`: new `--story-bundle PATH` option
    and default `DG_GAMEPLAY_STORY_BUNDLE` probe (compile definition in
    `src/gameplay/CMakeLists.txt`); when loaded, runs the scenario through
    `StoryScriptRunner`; explicit missing bundle exits 3, implicit absent
    default falls back to the memory runner; stdout trace format unchanged.
  - `src/playthrough/playthrough.cpp`: loads
    `<repo_root>/analysis/gameplay/story_bundle.json` (fails honestly if the
    bundle cannot be loaded), runs `run_full_round_scenario(seed,
    story_runner)`, adds counters `script_executions`,
    `script_commands_executed`, `script_faults` and extends the summary note
    with `StoryScriptRunner ... (57 executions, 1012 commands, 0 faults)`.
  - `src/ps4_app/runtime_engine.cpp` / `.h`: `launch_gameplay` now creates a
    non-owning aliasing `shared_ptr<const ScriptLibrary>` from the already
    loaded `story_library` and runs the scenario through `StoryScriptRunner`;
    records `gameplay_script_executions`, `gameplay_script_commands`,
    `gameplay_script_faults` in `RuntimeEngineStatus`. Falls back to the
    memory runner only when `story_library` is null (story loading disabled or
    missing assets allowed).
  - `src/gameplay/CMakeLists.txt`: adds `story_script_runner.cpp` to
    `dg_gameplay_session`, PUBLIC link `dg_story`, and the trace target compile
    definition `DG_GAMEPLAY_STORY_BUNDLE`.
- **Tests**
  - `tests/gameplay/test_story_script_runner.cpp` (new, 25,111 B, sha256
    `ee07d78f48a7905d42be6d285ae53ef90cf0a6c95e3d6b50966cdc5f3d45a2bf`):
    6 `DG_TEST`s —
    `fix12_story_runner_executes_battle_lose_with_remain_life_args` (RemainLife
    2/3/1 switch cases, StartSearchMode Win=false, event classes),
    `fix12_story_runner_executes_event_020_and_game_over` (nested RunScripts,
    timers, AchieveEnding/ShowEnding/HideEnding), `fix12_bust_player_story_runner_args_and_t25`,
    `fix12_bust_player_t23_waits_for_on_completed_and_on_aborted`,
    `fix12_bust_player_rng_coin_flip_deterministic_and_overridable`, and
    `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`.
  - `tests/gameplay/CMakeLists.txt`: adds the new test file and
    `DG_STORY_BUNDLE_PATH`.
  - Updated pinned expectations: `test_main_game_session_results.cpp`,
    `test_main_game_session_evidence.cpp`,
    `test_main_game_session_scenario.cpp`, `tests/playthrough/CMakeLists.txt`
    (`records=735 body_records=733`),
    `tests/ps4_app/test_runtime_real_flow.cpp` (562 entries, hash
    `0518e3a233655d38`), `tests/ps4_app/test_runtime_engine.cpp` (57
    executions, 1012 commands, 0 faults).
- **Golden trace, docs**
  - `analysis/gameplay/r15_full_round_trace.txt` refreshed: 33,488 B, sha256
    `cb9172e4275c6c8fceb994a55127aceee427fc003ffc9aa84f7d931ab7827343`,
    562 entries (baseline: 33,305 B, sha256
    `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`,
    560 entries). Delta: line 453 `CS_Battle_Lose async RemainLife=1`, new lines
    455 `coin_flip_ui ... WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult
    IsFront=true source=fixed` and 456 `wait_delay ... WaitDelay=2.000000
    IsFront=true`; later entries shift by +2.
  - `docs/gameplay/session_controller.md`: documents `StoryScriptRunner`,
    extended `ScriptRunner` API, RNG/fix-flag coin flip, T23 wait and T24/T25
    args/UI/WaitDelay, trace CLI `--story-bundle`, 35/35 session tests and the
    57-execution / 1012-command decoded-runner evidence.
- **`reports/helpers/fix12-agent-16.md`**: this report.

## Verification

Build directory `C:\dgps4-a16\work\a16_fix12_build` (fresh Release Ninja,
MinGW `C:/mingw64/bin/c++.exe`):

```
cmake -S repo -B work\a16_fix12_build -G Ninja -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe ^
  -DDG_BUILD_TESTS=ON
ninja
```

- **Build**: `ninja` succeeds (all targets, 0 errors).
- **Session tests**: `work\a16_fix12_build\bin\dg_gameplay_session_tests.exe`
  -> `Summary: 35/35 tests passed, 0 failed checks` (29 baseline tests + 6 new
  fix12 tests). The full-scenario decoded-runner test asserts 562 entries,
  hash `0518e3a233655d38`, `trace_text` identical to the memory-runner
  scenario, 57 calls/executions/completed, 0 aborted, all found/finished/not
  faulted, `unknown_commands` sum 0, executed commands > 1000, `CS_Battle_Lose`
  call with `RemainLife=1` selecting no case, `CS_Battle_GameOver`
  AchieveEnding(1)/ShowEnding/HideEnding, and `CS_Battle_Win` decoded command
  classes (AddCoinBattleWin/HideCoinUI/HideOverkillBonus/ShowLevelUp/
  StartSearchMode).
- **Trace CLI**:
  - `bin\dg_gameplay_session_trace.exe full_round` ->
    `scenario=full_round`, `ticks=32`, `hash=0518e3a233655d38`; output is
    33,488 B (LF) and `match_prefix True` / `match_trim True` against
    `repo\analysis\gameplay\r15_full_round_trace.txt`.
  - `bin\dg_gameplay_session_trace.exe full_round --seed 12345` ->
    `hash=41db792585b3d4c9` (seed sensitivity preserved).
  - `--story-bundle C:/dgps4-a16/repo/analysis/gameplay/story_bundle.json` ->
    exit 0; `--story-bundle .../does_not_exist.json` -> exit 3 with
    `story bundle load failed: cannot open decoded EventScript JSON: ...`.
- **Playthrough CLI**:
  `bin\dg_playthrough.exe --repo-root C:/dgps4-a16/repo --out ... --trace ... --summary ...`
  -> `ok=1 records=735 body_records=733 final_tick=2674 final_screen=load
  sha256=094907b279cb054013492cebaba6bff7f641fc1027fd5c72fdf6b23dd4eab84a`.
  Summary counters: `script_dispatches=57`, `script_executions=57`,
  `script_commands_executed=1012`, `script_faults=0`, `session_entries=562`,
  `body_records=733`; note includes
  `session scripts executed via StoryScriptRunner over decoded story_bundle.json (57 executions, 1012 commands, 0 faults)`.
  (`ok=1 records=...` output line has the trace sha256; the JSON summary was
  inspected separately.)
- **Full test suite**: from `work\a16_fix12_build`,
  `ctest -j 8 --output-on-failure` -> `100% tests passed, 0 tests failed out
  of 198`. The first run after the trace/playthrough change was 196/198: the
  two failures were stale pinned counts in `dg_playthrough_cli`
  (`records=733 body_records=731`) and `dg_ps4_runtime_real_flow_tests`
  (560 entries); both were updated to the fix12 562-entry golden / 735-record
  playthrough and now pass.
- **Runtime tests**:
  `dg_ps4_runtime_real_flow_tests.exe` -> `real-flow boot=Title
  boot_writes=2 flow_final=gameplay score=30 pause_opens=1 settings_opens=1
  round_hash=0518e3a233655d38 search_result=2 save_loads=1
  telemetry_coverage=9/9`, all checks passed;
  `dg_ps4_runtime_engine_tests.exe` -> PASS;
  `dg_playthrough_tests.exe` -> 2 test(s) run, 0 failed.
- **par03 boundary audit (independent runner, not merged)**:
  `origin/agent-60/par03`'s `tools/parity/par03_boundary_audit.py` and
  `analysis/parity/par03_boundary_vectors.json` were extracted to
  `%TEMP%\opencode\par03_audit` (the script/vectors are not on base
  `a520f1f1`) and run against
  `work/a16_fix12_build/bin/dg_p16_agent5_scoring_conformance.exe`:

  ```
  vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN
  defect_by_class={"M1": {"open": 1, "pass": 0, "total": 1}, "M2": {"open": 1, "pass": 0, "total": 1}, "M3": {"open": 1, "pass": 0, "total": 1}, "M5": {"open": 3, "pass": 0, "total": 3}, "M6": {"open": 1, "pass": 0, "total": 1}}
  ```

  The 7 open defect probes are fix03 scoring semantics (M1 uint8 difficulty,
  M2 growth broadcast flag, M3 level-up event order, M5 COIN_ZERO value,
  M6 byte special flag) and are not in this fix12 helper slice; no claim is
  made that they are fixed.
- **Original cache / live capture**: `Test-Path C:\dgps4-cache` is `False` on
  this RDP, so `C:\dgps4-cache\original` is absent. Consequently
  `tools/parity/par03_independent_exe_audit.py` (which also only exists on
  `origin/agent-60/par03`) and any live original-game/console capture were
  **not run**: BLOCKED, not PASS. Original-side evidence above is the
  committed decoded manifest with its recorded sha256 and 0-mismatch
  verification.
- **Hygiene**: `git diff --check` clean; no original binaries/media, secrets
  or iOS artifacts added. Temp audit files/scripts live only under
  `%TEMP%\opencode` and `%TEMP%`.

## Handoff / Next steps

- Owner `a31` / integrator: review and pick up `agent-16/help-fix12`
  (base `a520f1f1`). It is self-contained and non-overlapping with the other
  active fix12 helpers; merge/coordinate with `a22`/`a25`/`a49` as needed.
- **Golden trace change is intentional and pinned**: 560 -> 562 entries,
  hash `be9a6e1aeb039f74` (baseline) -> `0518e3a233655d38`; playthrough
  `records` 733 -> 735, `body_records` 731 -> 733. Pins updated in
  `tests/playthrough/CMakeLists.txt`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp` and
  `analysis/gameplay/r15_full_round_trace.txt`; any downstream branch/report
  referencing the old counts/hash must be refreshed after merge.
- **F8 scope note (truthful residual)**: `StoryScriptRunner` executes the 57
  dispatched session scripts through the recovered `dg::story::ScriptVm`
  (1012 executed commands, 0 unknown commands, 0 faults) with decoded
  `CBS_ScriptArgs`, and captures command/condition `OutputEvent`s in
  `ScriptExecution::events`. It does not itself forward every emitted event
  into presentation/audio services beyond the session trace; the event stream
  is available for follow-up service wiring. The default callback mode is
  synchronous (matching the prior memory-runner host model);
  `defer_async_callbacks=true` / `pump()` / `abort_pending()` are available
  and tested for async completion.
- **Not addressed here** (other fix12 rows): F1/F2/F5/F6/F7 and P03-C wiring
  (BustBoth/T27 coin flow, BustBartender/T26 order, GameOver enter handler,
  retry-option bytes, endings hooks) plus the existing fix03 scoring defect
  probes remain for the owner/other helpers.
- **Blockers to carry forward**: live original-game/console capture and the
  original-exe independent audit stay BLOCKED on `C:\dgps4-cache\original` /
  console evidence; never mark them PASS from this report.
