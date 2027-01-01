# fix12-agent-51 — W1 fix: P03-C FamOverkill condition bridge (shared RuntimeState) + regression test

## Summary

Helper slice for board task `fix12` (owner agent-31), branch
`agent-51/help-fix12`, based on owner WIP `origin/agent-31/fix12` @
`e2019bb3` (a16 F3/F4/F8 + a49 R2-1/R2-2 + a25 P03-C overkill wiring + a22
`add_battle_xp`).

Confirmed and fixed HIGH defect **W1** (reported by agent-33): on owner WIP
`RuntimeEngine::launch_gameplay` built the decoded session `StoryScriptRunner`
without `Options::condition_state`, so the a25 `on_overkill_evaluated` ->
`RuntimeGameplayService::apply_battle_overkill` update wrote
`RuntimeEngine::Impl::story_state` while every decoded script evaluated
`BCS_ChobiCondition_*` over the runner's private default `RuntimeState`.
`BCS_ChobiCondition_FamOverkill` was therefore always false on the production
`launch_gameplay` path: `CS_Battle_Win` `If_0`/`If_9` and `CS_EVENT_010_00`
`If_1` never took their overkill Then branches (`TiltBoard_0` +
`ShowOverkillBonus_0` never executed). The same gap existed for
`run_full_round_scenario` callers without engine policies (playthrough/CLI and
the trace tool), because no Cheer overkill update reached a decoded runner.

Fix delivered in this branch:

1. `runtime_engine.cpp`: `Impl::story_state` is now `std::shared_ptr<RuntimeState>`
   and the session `StoryScriptRunner` is constructed with
   `Options::condition_state = story_state`.
2. `main_game_session.cpp`: `run_full_round_scenario` wraps
   `deps.policies.on_overkill_evaluated` for any `StoryScriptRunner` so each
   Cheer pushes the recovered overkill predicate result into the runner's
   `condition_state()` (`apply_fam_overkill(..., ctx.fam_intoxication,
   ctx.fam_alcohol_max, ctx.scoring_hooks)`) before the caller observer runs.
3. New standalone regression test
   `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`
   (`dg_fix12_agent51_overkill_bridge_tests`, ctest #188): decoded branch
   assertions, scenario assertion, and production `RuntimeEngine` assertion.
   Pinned `tests/ps4_app/test_runtime_engine.cpp` to the merged WIP values
   (trace hash `aa251774ca587d40`, `gameplay_script_commands = 1096`).

Host/static evidence only. Live original-runtime capture and PS4 console remain
**BLOCKED** (neither is available on this host); no original game binaries or
media were committed.

## Findings

### W1 confirmed on owner WIP `e2019bb3`

- `src/ps4_app/runtime_engine.cpp` `launch_gameplay` created
  `StoryScriptRunner(library)` with default `Options{}` (`condition_state`
  null -> runner allocates its own `make_runtime_state()`). The a25
  `session_policies.on_overkill_evaluated` lambda updated
  `runtime_gameplay`/`story_state`, which the runner never read.
- `run_full_round_scenario` passed no overkill state into a decoded runner at
  all, so `playthrough` / `dg_playthrough_cli` and the trace driver also
  evaluated `FamOverkill` as false even though `CheerState` computed
  `overkill=true` on turn 4 (Fam 118/6, excess 112 >= margin 10).
- `StoryScriptRunner::execute()` snapshots `*condition_state_` and overlays
  `ScriptRunArgs.Ints` per invocation, so a shared `RuntimeState` updated by
  `on_overkill_evaluated` during Cheer is visible to the WinState scripts
  (`CS_EVENT_010_00`, `CS_Battle_Win`) that run later in the same round.

### Decoded branch structure (`analysis/gameplay/story_bundle.json`, references are export indices)

- `cs_battle_win` export 235 `CBS_Command_If_0` (outer 234), condition export
  96 `BCS_ChobiCondition_FamOverkill_0`:
  - Then: `CBS_Command_Comment_0`(208), `BCS_ChobiCommand_Dialogue_0`(13),
    `BCS_ChobiCommand_PlaySE_0`(50), `CBS_Command_If_0`(236, outer 235,
    condition `FamTableLevel_0` export 103).
  - Else: `CBS_Command_Comment_1`(209), `BCS_ChobiCommand_Dialogue_1`(14),
    `CBS_Command_Comment_2`(210), `BCS_ChobiCommand_PreloadFamAnim_0`(55),
    `BCS_ChobiCommand_PlaySE_1`(51), `BCS_ChobiCommand_PlayFamAnim_0`(47),
    `CBS_Command_Wait_0`(286), comments 211-215, `CBS_Command_Switch_0`(276).
- Export 236 outcome observed with default state (FamTableLevel false):
  `PlayFamAnim_1`(49), `Random_0`(263) -> `PlaySE_0`(53), `Wait_0`(283),
  `VoiceSyncDialogue_0`(79), `SpawnEffect_0`(67). (Then side would be 48/52/285.)
- `cs_battle_win` export 237 `CBS_Command_If_9` (outer 324, referenced directly
  from the root `CS_Battle_Win` Commands, so it is evaluated in both orders),
  condition export 97 `BCS_ChobiCondition_FamOverkill_0`:
  - Then: `BCS_ChobiCommand_TiltBoard_0`(78),
    `BCS_ChobiCommand_ShowOverkillBonus_0`(66).
- `cs_event_010_00` export 55 `CBS_Command_If_1`, condition export 33
  `BCS_ChobiCondition_FamOverkill_0`:
  - Then: `BCS_ChobiCommand_TiltBoard_0`(32),
    `BCS_ChobiCommand_ShowOverkillBonus_0`(27).
- Command counts from the new test:
  - `CS_Battle_Win`: 117 (FamOverkill false) -> 122 (true), +5.
  - `CS_EVENT_010_00`: 57 (false) -> 59 (true), +2.
  - Total delta +7 = full-round `1089 -> 1096` commands; trace hash stays
    `aa251774ca587d40` (568 entries, 57 scripts, 0 faults) because the session
    trace records state/script start-completion rows, not inner script commands.

### Independent original-exe verification (capstone 5.0.7, pip `pefile`)

Original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`) disassembled in `work\a51_exe_overkill_disasm.txt`:

- `BCS_ChobiCondition_FamOverkill` `0x144d91550`: calls `0x144d56780`,
  `0x144d56ca0` (live subsystem/context accessors), then tail-calls/reads
  `IsFamOverkill` `0x144df26b0` and returns its `al`. The condition resolves
  the live game state at each evaluation, not from a cached false constant.
- `IsFamOverkill` `0x144df26b0`: fam component `[rcx+0xb8]` -> `[+0x340]`
  (non-null), calls `GetExcessAlcohol`; player component `[rcx+0xb0]` ->
  `[+0x340]` byte `[+0x120]` must be 0; rule `[rdi+0x2d0]` margin
  `[+0xec]` clamped `max(1, margin)` default `0xa`; returns true iff
  `excess >= margin && player_status.byte_0x120 == 0`.
- `GetExcessAlcohol` `0x144daa4d0`: `edx = [rcx+0x124] - [rcx+0x12c]`,
  `eax = edx > 0 ? edx : 0` = `max(0, alcohol - alcohol_max)`.

This matches the recovered C++ predicate in `src/gameplay/scoring.*` and
`docs/gameplay/scoring_recovered.md`. With the shared `RuntimeState`, the
decoded runner sees the same `fam_overkill=true` the original condition would
read on the turn-4 Cheer.

### Pin delta caused by the fix (owner WIP tip; a32 refresh scope)

- Fixed-tree `dg_playthrough_cli` output:
  `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load sha256=9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`
  (owner WIP before fix: `f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`).
- `work\a51_fix12_build\tests\playthrough\cli_out\summary.json` counters:
  `script_commands_executed=1096`, `script_executions=57`,
  `script_dispatches=57`, `script_faults=0`, `session_entries=568`,
  `records=741`, `body_records=739`, `final_tick=2674` (all other counters
  unchanged). sha256 summary.json
  `d1bc5e404a8eae87b0b0a6aae6cc9f656b510a1684920d7a0162ab4cfbed1efe`,
  trace.jsonl `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`.
- Still stale on owner WIP after this fix (not edited here; a32 owns integrated
  refresh): `tests/ps4_app/test_runtime_real_flow.cpp:380` (562 vs 568),
  `tests/gameplay/test_main_game_session_scenario.cpp` and
  `tests/gameplay/test_story_script_runner.cpp` (562/`0518e3a233655d38`/base=0
  pins), `tests/playthrough/CMakeLists.txt` PASS regex (735/733), p20 golden
  `analysis/parity/p20_full_playthrough.trace.jsonl`, r15 golden
  `analysis/gameplay/r15_full_round_trace.txt`, and
  `docs/gameplay/session_controller.md:361` (`script_commands_executed=1089`).

## Changes

- `src/ps4_app/runtime_engine.cpp`: `Impl::story_state` changed from
  `std::unique_ptr<dg::event_runtime::RuntimeState>` to
  `std::shared_ptr<...>` (`std::make_shared` in initialize); in
  `launch_gameplay` build `StoryScriptRunner::Options runner_options;
  runner_options.condition_state = story_state;` and pass it to the runner.
  Existing `runtime_gameplay->apply_battle_overkill` observer/status counters
  unchanged and idempotent with the scenario bridge.
- `src/gameplay/main_game_session.cpp`: include `gameplay/story_script_runner.h`;
  in `run_full_round_scenario(rng_seed, script_runner, policies)` after
  installing `deps.scripts`, if `dynamic_pointer_cast<StoryScriptRunner>` succeeds
  wrap `deps.policies.on_overkill_evaluated` to call
  `dg::event_runtime::apply_fam_overkill(story_runner->condition_state(),
  ctx.fam_intoxication, ctx.fam_alcohol_max, ctx.scoring_hooks)` then invoke
  the caller's previous observer. `MemoryScriptRunner` path untouched.
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`: new 3-part standalone test:
  - A: direct `StoryScriptRunner` over `story_bundle.json`, fam_overkill false
    vs `apply_fam_overkill(..., 118, 6, hooks)` true; asserts exact command
    counts (117/57 vs 122/59, delta 7), export-index presence/absence for the
    If_0 Else/Then branches, export 236 outcome, If_9 Then (78/66), and
    `CS_EVENT_010_00` If_1 Then (32/27).
  - B: `run_full_round_scenario(20261229, runner)` asserts ticks 32, trace 568
    entries, hash `aa251774ca587d40`, 57 executions/completed, 0 aborted/faults,
    1096 commands, win/event overkill exports present.
  - C: `RuntimeEngine` initialize/start/runFullFlow asserts
    `gameplay_round_ran`, trace hash `aa251774ca587d40`,
    `gameplay_script_executions=57`, `gameplay_script_commands=1096`,
    `gameplay_script_faults=0`, `gameplay_overkill_evaluations=6`,
    `gameplay_overkill_true_count=1`, `gameplay_fam_overkill=false`.
- `tests/ps4_app/CMakeLists.txt`: register `dg_fix12_agent51_overkill_bridge_tests`
  linked with `dg_ps4_app dg_gameplay_session dg_ui dg_warnings`, `-Wall -Wextra
  -Wpedantic -Werror`, repo-root define, ctest entry `dg_fix12_agent51_overkill_bridge_tests`.
- `tests/ps4_app/test_runtime_engine.cpp`: update the stale merged-WIP pins in
  the touched block: `gameplay_trace_hash` `0518e3a233655d38` ->
  `aa251774ca587d40` (568-entry merged trace: a25 overkill rows + a22
  AddBattleXP), `gameplay_script_commands` `1089` -> `1096` (W1 bridge), with
  explanatory comments.
- `reports/helpers/fix12-agent-51.md`: this report.

## Verification

Build dir: `work\a51_fix12_build` (Release, Ninja, MinGW `C:/mingw64/bin/c++.exe`).

```powershell
cmake -S repo -B work\a51_fix12_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON
ninja -C work\a51_fix12_build -j 8
```

- Full build: success (no warnings-as-errors failures).
- New test with fix:
  `work\a51_fix12_build\bin\dg_fix12_agent51_overkill_bridge_tests.exe` ->
  `dg_fix12_agent51_overkill_bridge_tests: PASS`.
- New test **without** the fix (temporarily `git stash push -- src/ps4_app/runtime_engine.cpp src/gameplay/main_game_session.cpp`,
  rebuild test, run; captured in `work\a51_bridge_without_fix.txt`, then stash
  popped and rebuilt): `15 failure(s)`, including
  `commands == 1096LL actual 1089`, `executedCommands(*win) == 122LL actual 117`,
  missing exports 78/66/13/49, wrong Else exports 14 present,
  `executedCommands(*event) == 59LL actual 57`, missing 32/27,
  `status.gameplay_script_commands == 1096LL actual 1089`.
- `work\a51_fix12_build\bin\dg_ps4_runtime_engine_tests.exe` -> `PASS` (after
  the two pin updates above).
- Focused ctest (`-R "^(dg_fix12_agent51_overkill_bridge_tests|dg_ps4_runtime_engine_tests|dg_ps4_runtime_real_flow_tests|dg_ps4_entry_real_flow_tests|dg_ps4_runtime_entry_flow_tests|dg_event_runtime_tests\.all|gameplay\.session_controller|dg_playthrough_tests|dg_playthrough_cli)$"`, log `work\a51_focused_tests.log`):
  6/9 passed. Failures are only pre-existing stale pins owned by a32:
  `gameplay.session_controller` (`36/38 tests passed, 10 failed checks`),
  `dg_ps4_runtime_real_flow_tests` (`test_runtime_real_flow.cpp:380: round.trace.size() == 562`,
  actual hash `aa251774ca587d40`), `dg_playthrough_cli` (CLI actual
  `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load
  sha256=9d15b82d...` vs regex expecting 735/733).
- Full ctest `ctest --test-dir work\a51_fix12_build -C Release --output-on-failure -j 8`
  (log `work\a51_ctest_fixed.log`): **196/199 passed, 3 failed** (#137
  gameplay.session_controller, #183 dg_ps4_runtime_real_flow_tests, #198
  dg_playthrough_cli — all stale pins above). Baseline owner WIP before this
  fix was 194/198 with additionally #184 dg_ps4_runtime_engine_tests (now
  fixed); adding the new test shifts later ctest indices by one
  (dg_playthrough_cli was #197, now #198).
- Playthrough run output and counters recorded above (`script_commands_executed=1096`).
- Original exe disassembly saved to `work\a51_exe_overkill_disasm.txt`
  (capstone 5.0.7 + pefile on the original cache exe with verified sha256).

## Handoff / Next steps

- **Owner agent-31**: merge/cherry-pick this branch (`agent-51/help-fix12`);
  it is based directly on `e2019bb3`. Together with a33's `30310232`
  (StoryScriptRunner OnAborted fix) and a22's `bfffe9f8` (F6 + add_battle_xp),
  resolve conflicts in `runtime_engine.cpp` / `test_runtime_engine.cpp` by
  keeping both W1 wiring pieces (`condition_state = story_state` plus the
  `run_full_round_scenario` wrapper) and a33's aborted/completed fix.
- **Helper agent-32**: on the final integrated tree regenerate r15 trace golden
  (currently 568 entries / `aa251774ca587d40`), p20 full playthrough golden
  (currently 741 records / 739 body / body sha256
  `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`,
  counters `script_commands_executed=1096`, `session_entries=568`), and patch
  `tests/ps4_app/test_runtime_real_flow.cpp:380`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/playthrough/CMakeLists.txt` regex, `docs/gameplay/session_controller.md:361`,
  and any par03 audit pins that embed the playthrough sha. Note F1/F2/F5/F7
  landing later will change playthrough records/sha again, so regenerate after
  those merge.
- **Helper agent-33**: W1 is implemented, tested and verified here; please
  cross-review this commit instead of duplicating it (or reconcile if your
  branch already has a competing W1 commit).
- **Residual / blocked**: live-original capture and PS4 hardware/console
  verification remain BLOCKED on this host (host/static evidence only). The
  original-condition semantics are verified from the exe disassembly above;
  presentation consumption of `TiltBoard_0`/`ShowOverkillBonus_0` beyond the
  decoded command stream is not part of this slice.
