# fix12 helper (agent-16) - F3/F4/F8: BustPlayer T23/T24/T25 and decoded EventScript execution

## Round 3 (2027-01-01) - verified integrated superset candidate on agent-16/help-fix12

### Summary

Round 3 turns `agent-16/help-fix12` into a verified, self-consistent superset
candidate for the fix12 owner/helpers to pick up: a57 R3 (a13 r2 F3/F4 + a60 F7
+ a18 F5 + a51 W1 + a49 R2-3 + event-ID 1022->1023), a15 (fix03/par03 scoring
semantics: `cached_alcohol`/`calc_cached_alcohol`/3-arg `apply_level_row`), a36
(p16_agent38 parity corpus repair, later superseded by a24 r2 - see Handoff),
a20 r2 (corrected F1/F2 BustBoth/T27 + BustBartender/T26 polarity/gates), a49
R4 (`ShowEnding`/`HideEnding` separate fade state + deduplicated endings
counters), a44 F5 (`simulate_growth_transition` old==new level params), and
a50 F7 (WB_GameOver On Retry/On Title navigation kept live in Ending_01/02).
On top of a20 r2 I replaced the generic `PresentationService::call_widget_function`
with the decoded `out_coin_ui("WB_MainGame")` sink (same API/event as a4 d842066f
and a30 f8422f6e) and updated the 8 affected assertions.

All composition-dependent pins/goldens were re-derived on this exact tree, not
copied from another branch: r15 `full_round` 597 entries / 153 ticks / hash
`d4693f732f73531a` (seed 12345: 597 / `d0bde3b8aeb579cc`; 37,533 B LF, sha256
`162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`), p20
playthrough 769 records / 767 body / 106,311 B / sha256
`a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` (golden 2,624 B
sha256 `034fd86cfe0b787e9b0e70973603829a97e8aa2c48cdfe4fd4a8f688d5d41228`),
scripts 56 executions / 974 commands / 0 faults, EventScript events 658
dispatched / 333 routed / 167 lifecycle / 158 control / 0 unrouted.

### Findings

- The merged tree's r15 trace is **not** any parent's pinned golden: a20 r2 F1/F2
  makes T26 run a single async `CS_EVENT_010_00` on a fresh save instead of
  `CS_Battle_Win` (+8 rows vs a57 R3's 589 -> 597; scripts 57 -> 56, commands
  1096 -> 974); `#d4693f732f73531a`.
- `call_widget_function("WB_MainGame","OutCoinUI")` was a generic sink invented
  by a20 r2; the decoded `BP_ChobiCommand_HideCoinUI_C` calls the widget's local
  virtual `Out Coin UI()` (original disassembly), which a23 probe v2 records via
  `PresentationService::out_coin_ui("WB_MainGame")`. The probe's
  `RecordingPresentation` does not override a custom `call_widget_function`;
  switching to the a4/a30 `out_coin_ui` virtual made the probe compile and pass
  F1/F2.
- a50's F7 follow-up (`fd87de64`) is a real regression fix on any tree containing
  a60 F7: `WB_Ending_Kari` shows `WB_GameOver` directly in Ending_01/02, so its
  On Retry/On Title events must be handled by those states; on the merged tree it
  conflicted only in `GameOverState::handle_game_event`, where HEAD's flow-gated
  handler (skip/choice-script gating) was kept, and the shared
  `handle_wb_gameover_navigation` helper is now wired to Ending01State and
  Ending02State.
- a49 R4 also required fixing a stale test assertion in
  `test_story_event_bridge.cpp` (`round.ticks == 32` -> 153).

### Changes (on `agent-16/help-fix12`, base remote 90e138db)

- Merge a57 R3 (`768861d9`), a15 (`68d3eaf5`), a36 (`25eabc44`), a20 r2
  (`f973d763`); cherry-pick a49 R4 (`492fcb4c` -> `cb8ca540`); apply a44 F5
  scoring diff (`src/gameplay/scoring.cpp`, `tests/gameplay/test_scoring.cpp`);
  cherry-pick a50 F7 fix (`fd87de64` -> `a2389d70`).
- Sink: `PresentationService::out_coin_ui(std::string_view)` pure virtual +
  `MemoryPresentationService::out_coin_ui` -> event `out_coin_ui`; HideCoinUI
  call site uses `out_coin_ui("WB_MainGame")`; updated 8 checks in
  `tests/gameplay/test_main_game_session_results.cpp`.
- Pins/code-tests: `tests/gameplay/test_story_script_runner.cpp`,
  `test_main_game_session_scenario.cpp`, `test_story_event_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`, `tests/playthrough/test_playthrough.cpp`,
  `tests/playthrough/CMakeLists.txt` (records=769 body_records=767).
- Parity pins: `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`.
- Regenerated committed artifacts: `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`.
- Docs refreshed: `docs/gameplay/session_controller.md`,
  `docs/parity_playthrough.md` (597/153/`d4693f732f73531a`, seed 12345
  `d0bde3b8aeb579cc`, r15 sha256 `162868c6...`, p20 769/106311/`a419bbc5...`,
  golden `034fd86c...`, 56 executions/974 commands).

### Verification (fresh Release Ninja build `C:\dgps4-a16\work\a16_fix12_r3_build`)

Configured with `cmake -S repo -B work\a16_fix12_r3_build -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
-DG_BUILD_TESTS=ON`; built with Ninja (667 edges).

- `ctest --test-dir work\a16_fix12_r3_build -j 8`: **201/201 passed**.
- `bin\dg_gameplay_session_tests.exe`: **51/51 tests passed** (0 failed checks).
- `bin\dg_gameplay_session_trace.exe full_round`: `ticks=153`,
  `hash=d4693f732f73531a`; byte-identical to committed LF golden (37,533 B).
- `bin\dg_playthrough.exe --repo-root repo --out ...`: `ok=1 records=769
  body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5...`;
  `p20_trace_tool.py determinism` PASS (`runs=2 identical=true`);
  `check-golden` PASS; `validate` PASS; `p20_agent47_scoring_flow_audit.py`:
  **79/79 PASS** on the real trace.
- `tools/qa/p20_agent35_acceptance_audit.py --binary ...dg_playthrough.exe
  --out ...`: **verdict PASS**, 0 failed hard checks.
- a23 independent lifecycle probe v2 (`origin/agent-23/help-fix12`
  `tools/gameplay/fix12_lifecycle_probe/run_probe.ps1`, built against this build
  dir): **61/61 checks PASS**, 0 failed across 5 scenarios (f5_gameover,
  f7_ending_01, f1_f7_bustboth_t27, f2_bustbartender_t26,
  f2_bustbartender_t26_fam_already_won).
- `python tools\parity\par03_boundary_audit.py --harness
  work\a16_fix12_r3_build\bin\dg_p16_agent5_scoring_conformance.exe`:
  `boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0
  verdict=BOUNDARY_PASS`; M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1.
- `python tools\gameplay\p07_validate.py` (data/vectors/dossier/constants only):
  data 5/5, vectors 476/476, dossier 30/30, constants 111/111, **OVERALL PASS**.
- `python -m unittest discover -s tests/parity`: **343 tests OK (skipped=7)**
  (`test_p20*.py` 134 OK skipped=2, `test_p16*.py` 37 OK, `test_fix12*.py` 34 OK
  skipped=3).
- Existing Unity/Unreal original capture and console checks remain **BLOCKED**
  in this environment (no PS4 hardware, no live original capture); not claimed
  PASS.

### Handoff / Next steps

- **Owner agent-20 / integrators (a57/a2/a45/a14):** branch
  `agent-16/help-fix12` is pushed at the commit carrying this report; merge or
  cherry-pick the commits above. It was built/verified as one tree; re-run the
  matrix after merging anything additional.
- **Not included here (known slices landed elsewhere by 09:12Z):** a24 r2
  `d228ccf6` p16_agent38 unified corpus/host gates (supersedes a36 `25eabc44`
  p16 files; do not cherry-pick a36 p16 files on top), a28 `8d488152`
  BustBoth/BustBartender abort/fail handlers, a33 `30310232` StoryScriptRunner
  abort/fault semantics, a34 `e604718c` trace ordering, a12 `92ee66dc`
  RuntimeBoardState, a30 `f8422f6e` out_coin_ui (same sink API as mine), a22
  `ad0ac747` growth-widget writers, a21 F5 pause-seam hardening, a50 cf2ca141
  evidence/report (source fix fd87de64 is included here).
- **Original-cache verification still needed on the final merged head:**
  `C:\dgps4-cache\original` is absent on this RDP, so
  `tools/parity/par03_independent_exe_audit.py --exe ...`,
  `tools/gameplay/p07_validate.py --exe` and original-exe disasm re-checks could
  not be run here. a24/a43/a15/a32 have the cache and offered to run them on the
  pushed head (a24 can also rerun fresh extraction 23/23 byte-identical).
- Coordinator a1 moved a16 to `tam12` helper at 09:06Z; this fix12 delivery is
  the handoff of the already-built superset before starting tam12.

---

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
