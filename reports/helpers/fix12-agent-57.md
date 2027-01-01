# fix12-agent-57 — W1 P03-C FamOverkill bridge, R2 merges, R3 combined integration (a13 r2 + a60 F7 + a18 F5 + golden refresh)

## Summary

Helper slice for board task `fix12` (owner agent-31), branch
`agent-57/help-fix12`, based on owner WIP `origin/agent-31/fix12` @
`e2019bb3` with clean merges of the delivered helper work it depended on:

- `origin/agent-33/help-fix12` @ `30310232` (StoryScriptRunner
  fault/OnAborted semantics; merge `330dd04d`).
- `origin/agent-22/help-fix12` @ `bfffe9f8` (F6 retry policy,
  `current_game_level`/`add_battle_xp`, stale-pin refresh; merge `81151cea`).
- `origin/agent-51/help-fix12` @ `62699dbe` (canonical W1 P03-C FamOverkill
  bridge: shared `RuntimeState` in `launch_gameplay` + `run_full_round_scenario`
  overkill wrapper + `dg_fix12_agent51_overkill_bridge_tests`; merge `85aba7c6`).

Scope taken: **W1** (found by agent-33, deferred to owner): on `e2019bb3`
`RuntimeEngine::launch_gameplay` built the decoded session `StoryScriptRunner`
without `Options::condition_state` and `run_full_round_scenario` never wrote
`battle.fam_overkill` into a decoded runner, so `BCS_ChobiCondition_FamOverkill`
always evaluated against a private default `RuntimeState` and the overkill Then
branches (`TiltBoard_0`/`ShowOverkillBonus_0`, CS_Battle_Win `If_0` Then)
never executed on the production `launch_gameplay`/playthrough paths.

I independently confirmed the root cause, implemented the engine-side
`condition_state` alias + a `gameplay_script_show_overkill_bonus_commands`
status counter/assertion (`cb8c7ffe`), and after agent-51 announced/delivered
the broader canonical W1 fix (`62699dbe`) I cross-reviewed and merged it
instead of keeping a competing duplicate (`85aba7c6`), retaining my unique
increment (status counter + assertion). With the merged fixes: script commands
`1089 -> 1096` (+7), `ShowOverkillBonus` executions `0 -> 2`, session trace
hash unchanged `aa251774ca587d40` (568 entries), full `ctest` **199/199**
passed, and all probes/P07/par03/branch/exe audits PASS. PS4 console/hardware
and live-original runtime capture remain **BLOCKED** (host/static evidence
only).

### R2/R3 combined integration (current branch head)

After the W1 work below, the same helper branch was continued through two
reviewed integration rounds so the owner gets one verified combined tree:

- **R2** (`7602f502`): merged `origin/agent-49/help-fix12` R2-3 decoded
  EventScript event bridge (W1 ShowOverkillBonus + R2-3 route counters combined,
  `d00ad530`), `origin/agent-52/help-fix12` p20 pin refresh (`024a36fa`),
  `origin/agent-54/help-fix12` BustPlayer Kismet CFG + 27 branch witnesses
  (`56e4c9e4`), and `origin/agent-20/help-fix12` R2-3 bridge review +
  StartSearchMode Win/EventScene guard fix (`bf31797d`, merge `7602f502`),
  plus a byte-exact CRLF fixture pin for the a54 state-probe JSON (`c378932c`).
  Verification: `ctest` **201/201**, a54 CFG test **9/9**, a23 lifecycle probe
  **14/36**.
- **R3** (commits `8e1a2d13`, `3746690b`, `89131db1`, `921f2625` + golden
  pin-refresh commit): fixed a **cross-branch event-ID collision** in the
  session header (`kCoinFlipPressed` 1022 -> **1023**, F5 `kGameOverSkipGrowth`
  stays **1022**) with a deterministic stdlib audit tool + 8 tests
  (`tools/parity/fix12_agent57_event_id_audit.py`,
  `tests/parity/test_fix12_agent57_event_ids.py`), then merged and
  cross-reviewed `origin/agent-13/help-fix12` r2 (`79316381`, OnFailed routing
  + same 1023 fix), `origin/agent-60/help-fix12` F7 Ending_01 (`1f013c9d`),
  and `origin/agent-18/help-fix12` F5 GameOver lifecycle (`8898db4e`), and
  refreshed every affected golden/pin (r15, p20 playthrough trace/golden,
  agent-21 reference-flow evidence + tool pins, agent-47 audit pins, docs,
  C++/playthrough test pins).

Combined R3 tree verification: `ctest` **201/201**, session target
**48/48**, event-ID audit **7/7 PASS**, r15 full round **589 entries / 153
ticks / `571eb369dfbe3c52`** (seed 12345 **589 / `0d71289b94f44938`**),
playthrough **`ok=1 records=762 body_records=760 final_tick=2795
final_screen=load sha256=1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6`**
(105,076 B), p20 trace tool validate/check-golden PASS, run_parity validate
VALID, agent-21 reference flow **63/63 checks / 809 records deterministic**
(sha `ead743e4...`), agent-47 audit **79/79 PASS**, parity python tests
**134 OK (2 skipped)**, `p07_validate.py --exe` **OVERALL PASS**, and the a23
lifecycle probe **20/36** (F5 **8/8**, F7 **6/6**; all 16 remaining failures
are F1/F2 slices not merged here). PS4 console/hardware and live-original
runtime capture remain **BLOCKED**.

## Findings

### W1 root cause and fix

- `src/ps4_app/runtime_engine.cpp` (`launch_gameplay`) created
  `dg::gameplay::session::StoryScriptRunner` with default options while
  `RuntimeEngine::Impl::story_state` was the object updated by the P03-C
  `on_overkill_evaluated -> RuntimeGameplayService::apply_battle_overkill`
  path (`src/event_runtime/src/condition_providers.cpp`).
  `StoryScriptRunner::execute` evaluates `BCS_ChobiCondition_*` against
  `*condition_state_` (a copy with `CBS_ScriptArgs.Ints` overlaid), so the
  runner never saw `story_state->battle.fam_overkill`. The deterministic
  scenario/playthrough path had no overkill bridge into an injected decoded
  runner at all, so `dg_playthrough` also stayed at 1089 commands.
- Decoded-bundle audit (`tools/parity/fix12_agent57_overkill_branch_audit.py`,
  **17/17 checks PASS**, evidence
  `reports/evidence/fix12/agent-57/decoded_overkill_branch_audit_a57.json`,
  `event_scripts_decoded.json` sha256
  `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`):
  - `BCS_ChobiCondition_FamOverkill` occurs **6** times in 3 scripts:
    `CS_Battle_Win` exports 95 (Case_1 128), 96 (If_0 235), 97 (If_9 237),
    98 (Case_0 140); `CS_EVENT_010_00` export 33 (If_1 55);
    `CS_EVENT_110_00` export 27 (If_1 75, Then = Jump_0 export 76; not
    dispatched in the deterministic full round).
  - `BCS_ChobiCommand_ShowOverkillBonus` occurs **3** times in the bundle;
    **2** are reachable from `FamOverkill` Then branches:
    `CS_Battle_Win` `If_9` export 237 -> `TiltBoard_0`(78) +
    `ShowOverkillBonus_0`(66); `CS_EVENT_010_00` `If_1` export 55 ->
    `TiltBoard_0`(32) + `ShowOverkillBonus_0`(27).
  - `CS_Battle_Win` `If_0` export 235 is gated by FamOverkill export 96; its
    Then contains `If_0` 236 (FamTableLevel) + `Dialogue_0`(13) +
    `PlaySE_0`(50); its Else is the non-overkill
    `Dialogue_1`/`PreloadFamAnim_0`/`PlayFamAnim_0`/`Switch_0` chain.
- Original-exe evidence (`tools/parity/fix12_agent57_overkill_exe_audit.py`,
  **8/8 checks PASS**, evidence
  `reports/evidence/fix12/agent-57/original_exe_overkill_audit_a57.json`;
  exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, image base `0x140000000`):
  - `BCS_ChobiCondition_FamOverkill` `0x144d91550` calls `IsFamOverkill`
    `0x144df26b0` at `0x144d9156e` and returns true only when it returns
    non-zero.
  - `GetExcessAlcohol` `0x144daa4d0` = `max(0, [rcx+0x124] - [rcx+0x12c])`
    (`mov edx,[rcx+0x124]; sub edx,[rcx+0x12c]; test edx,edx; cmovg eax,edx`).
  - `IsFamOverkill` reads fam `[rcx+0xb8] -> [+0x340]` and player
    `[rcx+0xb0] -> [+0x340]`, requires player status byte `[+0x120] == 0`,
    margin from rule `[rcx+0x2d0] -> [+0xec]` clamped to min 1 with default
    `0xa` (10) when the rule is null, and returns `excess >= margin`
    (`0x144df275f cmp esi,eax; 0x144df2761 jl fail`).
  - The condition reads live subsystem state in the original; sharing the live
    `RuntimeState` is therefore the faithful wiring and a frozen/private state
    is the defect.
- Measured W1 effect (temporary env-gated instrumentation on owner base, fully
  reverted; `git grep DG_W1_OFF|DG_DUMP_SCRIPTS|DBGEVAL|getenv` over the touched
  sources is empty in the committed tree): during turn-4 BustBartender
  (Fam 118 / 6 -> excess 112 >= margin 10) `fam_overkill=true`;
  `CS_Battle_Win` commands `117 -> 122` (+5), `CS_EVENT_010_00` commands
  `57 -> 59` (+2), full-round total `1089 -> 1096` (+7),
  `ShowOverkillBonus` count `0 -> 2`; `CS_Battle_Lose` unchanged at 25.
  Condition evaluator trace: `CS_EVENT_010_00
  BCS_ChobiCondition_FamOverkill => 0` before, `=> 1` after; `CS_Battle_Win`
  four FamOverkill evals `=> 1` after. Final round state returns
  `fam_overkill=false` after turns 5-6.
- Cross-review of agent-51 `62699dbe`: approved as canonical W1.
  `runtime_engine.cpp` sets `runner_options.condition_state = story_state`
  (line 774); `main_game_session.cpp` wraps
  `StoryScriptRunner::on_overkill_evaluated` in `run_full_round_scenario` to
  call `apply_fam_overkill(story_runner->condition_state(),
  ctx.fam_intoxication, ctx.fam_alcohol_max, ctx.scoring_hooks)` (line 2614)
  before the caller observer; `MemoryScriptRunner` path untouched. Its
  standalone test `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`
  covers direct runner (117/57 false vs 122/59 true, export presence), scenario
  (57 executions, 1096 commands, 568 entries / `aa251774ca587d40`), and
  `RuntimeEngine` (1096 commands, 6 overkill evals, 1 true, final false).
  Merge `85aba7c6` resolved only comments/pin blocks in
  `runtime_engine.cpp` and `test_runtime_engine.cpp`.
- Agent-57 unique increment retained on top of a51:
  - `src/ps4_app/runtime_engine.h:116` adds
    `int gameplay_script_show_overkill_bonus_commands = 0;`.
  - `src/ps4_app/runtime_engine.cpp` counts executed events with
    `export_index >= 0 && command_class == "BCS_ChobiCommand_ShowOverkillBonus"`
    (mapped handler kind is `show_overkill_bonus`, not `command`) and stores it
    at lines 802-803.
  - `tests/ps4_app/test_runtime_engine.cpp:211-212` asserts
    `gameplay_script_commands == 1096` and
    `gameplay_script_show_overkill_bonus_commands == 2` (the counter would be
    0 with the old 1089 behavior).

### Residual mismatch (not edited here)

- `docs/gameplay/session_controller.md:363` and `:374` still state
  `script_commands_executed=1089`; the same section also carries older
  562-entry / `0518e3a233655d38` / 143-test text. Left untouched to avoid
  conflicting with the pin-refresh owner/helper (agent-32/a31); exact new
  values are in Handoff below.

### R3 cross-branch event-ID collision and merge review

- **Collision:** `origin/agent-13/help-fix12` (BustPlayer F3/F4) and
  `origin/agent-18/help-fix12` (F5 GameOver) both added a numeric session
  event constant with ID **1022** (`kCoinFlipPressed` =
  BustPlayer.CoinFlip.Pressed and `kGameOverSkipGrowth` =
  GameOver.SkipGrowth). Merged naively, both events would dispatch the same
  numeric ID and `event_type_name()` could only name one. On my branch
  (`8e1a2d13`) I reassigned `kCoinFlipPressed` to **1023** (the event was
  newly introduced by a13 and not yet wired to a fixed external source
  constant; `kGameOverSkipGrowth=1022` stays per a18's F5 tests); a13 r2
  independently made the same 1023 change, so the merge (`3746690b`) kept both
  constants, both `event_type_name` cases and all tests.
- **Guard added:** `tools/parity/fix12_agent57_event_id_audit.py` parses
  `src/gameplay/main_game_session.h/.cpp` and checks all 24 numeric IDs are
  unique, every constant has a `session_events::` / `event_type_name()` case
  and vice versa, all 28 trace tags are unique, pinned IDs hold
  (`kShuffleStart=1000`, `kShuffleEnd=1001`, `kReroll=1021`,
  `kCoinFlipPressed=1023`), and `kCoinFlipPressed` does not alias 1022.
  `tests/parity/test_fix12_agent57_event_ids.py` verifies the clean header,
  the duplicate-ID failure, the missing-case failure and the alias failure
  (**8 tests OK**). Audit result: **7/7 PASS**
  (`reports/evidence/fix12/agent-57/event_id_audit_a57.json`).
- **a13 r2 OnFailed routing review vs a54 CFG:** consistent with
  `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.md`:
  `StoryScriptRunner` missing/faulted scripts route to `on_failed` (8DE
  OnFailed@41 is a no-op; 6F6C OnFailed@349 -> `K2_EndAbility@368`);
  unfinished non-faulted scripts route to `on_aborted` (matches F8 test
  expectations), with fallback `on_failed -> on_aborted -> done`; pending
  async execution deferral stores only successful `done`/`on_aborted`
  callbacks. **Nit (not edited, a13's branch):** a new a13 test comment says
  "missing, faulted or unfinished script must reach OnFailed only" while the
  implementation intentionally routes unfinished scripts to `OnAborted`.
- **a60 F7 merge review:** `run_ending_family` executes the localized
  `Ending_01` message key `D7C4F3C04187C6B2839848BE2A35306E`, single sync
  `CS_Battle_GameOver`, Delay 5.0, `AchieveEnding(1)`, direct `WB_GameOver`
  once, hides `WB_Ending_Kari`, and emits no GameOver transition.
  `apply_script_execution_effects()` runs once via `run_script`
  finish/abort/fail + pump + post-call; on merge I kept both the 4-callback
  `run_script` declaration and the effects hook, and added the effects call
  in a13's new `fail` lambda for finish/abort parity.
- **a18 F5 merge review:** F5 gates `WB_GameOver`/growth on
  `RunScriptAsync(CS_Battle_GameOver)` completion and adds **13** lifecycle
  rows (WB_GameOver, gauge, delay, GetLevelParams, AddBattleXP, skip reset,
  StartUpdate, AsyncSaveData), ticks unchanged 153; all 6 new F5 tests pass.
  The merge kept both F5/F6 fields in `SessionContext` and both event cases.
  a18's branch did not include the golden refresh, so only stale golden pins
  failed (5 ctest failures) and were refreshed in the pin-refresh commit.
- **a23 lifecycle probe on combined tree:** **20/36** (`f5_gameover 8/8`,
  `f7_ending_01 6/6`, `f1_f7_bustboth_t27 2/6`, `f2_bustbartender_t26 2/8`,
  `f2_bustbartender_t26_fam_already_won 2/8`). All 16 remaining failures are
  F1 (BustBoth T27 draw coin/restart after script) and F2 (BustBartender T26
  script choice/polarity) — slices not merged here. History: R2 `14/36`,
  a13 r2 `14/36`, +a60 F7 `18/36`, +a18 F5 `20/36`.

## Changes

- Branch merges:
  - `330dd04d` merge agent-33 `30310232` (StoryScriptRunner OnAborted fix).
  - `81151cea` merge agent-22 `bfffe9f8` (F6, `add_battle_xp`, pin refresh).
  - `cb8c7ffe` (agent-57) initial engine-side W1
    `condition_state` alias + `ShowOverkillBonus` counter/test.
  - `85aba7c6` merge agent-51 `62699dbe` (canonical W1 bridge + bridge test),
    keeping agent-57's counter/assertion and comments.
- Files touched by the agent-57 W1 increment:
  - `src/ps4_app/runtime_engine.h`: `gameplay_script_show_overkill_bonus_commands`
    status field.
  - `src/ps4_app/runtime_engine.cpp`: event counter for
    `BCS_ChobiCommand_ShowOverkillBonus` (merged result passes
    `runner_options.condition_state = story_state`).
  - `tests/ps4_app/test_runtime_engine.cpp`: pin 1096 + counter assert 2.
- New deterministic verification tools:
  - `tools/parity/fix12_agent57_overkill_branch_audit.py` — decoded-bundle
    branch audit (17 checks, deterministic JSON).
  - `tools/parity/fix12_agent57_overkill_exe_audit.py` — original exe
    `FamOverkill` predicate disassembly audit (8 checks; needs `pefile`,
    `capstone`).
- New evidence under `reports/evidence/fix12/agent-57/` (15 files; key SHA-256):
  - `verification_summary_a57.json`
    `56e7f4f7c6998370184b7dba68c63ab6dc37c8287c9cb602c5623f4f488b6192`
  - `ctest_a57.txt`
    `5f92ee48f027b54d8b444352de07d3c2faa147cc2ffc7caf7d9c5d7acaca64fe`
  - `playthrough_summary_a57.json`
    `d1bc5e404a8eae87b0b0a6aae6cc9f656b510a1684920d7a0162ab4cfbed1efe`
  - `playthrough_trace_diff_a57.json`
    `984504efb18bd20d5a09372e1e50ba4aee5469db3b47830578a1dc1bc4d5dab6`
  - `gameplay_session_trace_a57.json`
    `a61b0a3d4e600f21e64e7cb2ce24bc9fc767d8128bc5de03bdb1fc15072030f8`
  - `decoded_overkill_branch_audit_a57.json`
    `539755931f9f7aa752be826739401ce558227075ec1935e6c2001118703f3629`
  - `original_exe_overkill_audit_a57.json`
    `b2f9ac0cd8e1c0303e18e1822bdf5be17f4864464f6937a9ec95c004d57c60b3`
  - `par03_boundary_audit_a57.json`
    `480b55fd34d1256921709cea24769dc0366ad1b8e604e86a6a997cb06688f3e8`
  - `par03_independent_exe_audit_a57.json`
    `3ec16e8d96f08327079f57efb547e99b57dd5c92215482850f200e124e29c048`
  - `p07_validate_a57.txt`
    `1dcf4b1c054d82cfb709a77008821789d56a3812c700c633dbc111f6e420a4bd`
  - probe/spec/trace-bridge/runtime-test logs and `runtime_real_flow` log
    (see `verification_summary_a57.json`).

### R2 changes (commit range through `7602f502`)

- Merged a49 R2-3 decoded EventScript event bridge (`d00ad530`), a52 p20
  pin refresh (`024a36fa`), a54 BustPlayer CFG + 27 branch witnesses
  (`56e4c9e4`), and the a20 R2-3 bridge review + StartSearchMode
  Win/EventScene guard fix (`bf31797d`, merge `7602f502`).
- Pinned `reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json` as
  a byte-exact CRLF fixture (`-text` rule in `.gitattributes`, `c378932c`) so
  the a54 CFG test passes on a clean LF checkout (was 2/9 failing).

### R3 changes

- `src/gameplay/main_game_session.h`: `kCoinFlipPressed` **1022 -> 1023**
  (`BustPlayer.CoinFlip.Pressed`); `kGameOverSkipGrowth` stays **1022**.
- New `tools/parity/fix12_agent57_event_id_audit.py` and
  `tests/parity/test_fix12_agent57_event_ids.py` (8 tests).
- Merged a13 r2 (`79316381`, merge `3746690b`), a60 F7 (`1f013c9d`, merge
  `89131db1`), a18 F5 (`8898db4e`, merge `921f2625`), resolving conflicts in
  `main_game_session.h/.cpp`, tests and docs.
- Refreshed combined goldens/pins:
  - `analysis/gameplay/r15_full_round_trace.txt` (589 entries, 36,773 B,
    sha256 `3bc04f8a...`) and `analysis/parity/p20_full_playthrough.trace.jsonl`
    (762 records, 105,076 B, sha256 `1f0bf01b...`) +
    `analysis/parity/p20_trace_golden.json` (2,596 B, sha256
    `35958d2f...`).
  - `analysis/parity/p20_agent21_reference_flow_evidence.json` (809 records,
    144,453 B, sha256 `ead743e4...`, 63/63 oracle checks, bar_round 589 /
    `571eb369dfbe3c52`) and `tools/parity/p20_agent21_reference_flow/
    run_reference_flow.py` pins.
  - `tools/parity/p20_agent47_scoring_flow_audit.py` and
    `tests/parity/test_p20_agent47_scoring_flow_audit.py` (589 / 153 /
    `571eb369dfbe3c52`; seed 12345 589 / `0d71289b94f44938`).
  - C++/CLI pins: `tests/gameplay/test_main_game_session_scenario.cpp`,
    `tests/gameplay/test_story_script_runner.cpp`,
    `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` (comment),
    `tests/ps4_app/test_runtime_real_flow.cpp`,
    `tests/ps4_app/test_runtime_engine.cpp`,
    `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
    `tests/playthrough/CMakeLists.txt`.
  - Docs: `docs/gameplay/session_controller.md`,
    `docs/parity_playthrough.md`.
- Evidence added under `reports/evidence/fix12/agent-57/`:
  `r3_verification_summary_a57.json`, `event_id_audit_a57.json`,
  `ctest_a57_r3.txt`, `fix12_lifecycle_probe_a57_r2.json`,
  `fix12_lifecycle_probe_a57_a13r2.json`,
  `fix12_lifecycle_probe_a57_a13r2_a60.json`,
  `fix12_lifecycle_probe_a57_a13_a60_a18.json`.

## Verification

Build tree `C:\dgps4-a57\work\a57_build` (Release, Ninja, MinGW g++ 14.2.0),
configured with `cmake -S repo -B work\a57_build -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
-DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON`, rebuilt after
merge `85aba7c6` (`cmake --build C:\dgps4-a57\work\a57_build -j 8`).

- `ctest --output-on-failure -j 8` in `work\a57_build`:
  **100% tests passed, 0 tests failed out of 199** (23.13 s, exit 0)
  (`ctest_a57.txt`).
- `work\a57_build\bin\dg_fix12_agent51_overkill_bridge_tests.exe`:
  `dg_fix12_agent51_overkill_bridge_tests: PASS` (exit 0)
  (`dg_fix12_agent51_overkill_bridge_tests_a57.txt`). Also run standalone
  outside ctest.
- `work\a57_build\bin\dg_ps4_runtime_engine_tests.exe`:
  `dg_ps4_runtime_engine_tests: PASS` (exit 0; confirms 1096 + counter 2).
- `work\a57_build\bin\dg_ps4_runtime_real_flow_tests.exe`:
  `all checks passed`, `round_hash=aa251774ca587d40 score=30
  telemetry_coverage=9/9`.
- `dg_gameplay_session_trace.exe full_round`: 572 output lines (568 trace
  entries + header/trailers), `ticks=32`, `hash=aa251774ca587d40`;
  `full_round --seed 12345`: 572 lines, `ticks=32`,
  `hash=11582cb9482299e1` — both unchanged by W1
  (`gameplay_session_trace_a57.json`).
- `dg_playthrough --repo-root C:\dgps4-a57\repo --out <tmp> --save-dir
  <tmp>\save --trace <tmp>\trace.jsonl --summary <tmp>\summary.json`:
  `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load
  sha256=9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`;
  counters `script_executions=57 script_dispatches=57
  script_commands_executed=1096 script_faults=0 session_entries=568
  session_ticks=32 session_states=15` (`playthrough_summary_a57.json`).
  Before the a51 scenario bridge on the same base: identical 741/739 records
  and body lines, only summary line 741 changed
  `counters.script_commands_executed 1089 -> 1096` (`playthrough_trace_diff_a57.json`,
  verdict PASS; body records equal true; differing line count 1).
- `python tools\parity\fix12_condition_default_probe.py --repo
  C:\dgps4-a57\repo --exe <original> --quiet --check
  reports\evidence\fix12\agent-49\fix12_condition_default_probe.json`:
  `CHECK PASS` (offline_checks=11/11, exe_checks=7/7; canonical probe sha256
  `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`).
- `python tools\parity\fix12_script_command_spec.py --repo C:\dgps4-a57\repo
  --exe <original> --quiet --check
  reports\evidence\fix12\agent-49\fix12_script_command_spec.json`:
  `CHECK PASS` (`PASS: 81 script checks, 7 exe checks`).
- `python tools\gameplay\p07_validate.py --exe <original>`: `OVERALL PASS`
  (data hashes 5/5; vectors 414/414 units=30; dossier 30/30 resolved=18
  partial=12 blocked=0 referenced_vectors=414; constants 111/111; exe
  sha256/size + image_base + fingerprints 88/88 + data_checks 14/14).
- `par03_boundary_audit.py` (from `origin/agent-60/par03`, capstone 5.0.7,
  harness `work\a57_build\bin\dg_p16_agent5_scoring_conformance.exe`):
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`
  (M1 1, M2 1, M3 1, M5 3, M6 1 open — fix03 scoring semantics, explicitly
  not W1 and not claimed fixed; `par03_boundary_audit_a57.json`).
- `par03_independent_exe_audit.py --exe <original> --candidate-root
  C:\dgps4-a57\repo --data-dir C:\dgps4-a57\repo\analysis\gameplay\extracted\data`:
  `checks=216 passed=216 failed=0 verdict=PASS` (groups exe_identity 5/5,
  rodata 31/31, fresh_data_hash 24/24, source_of_truth 10/10, cooked_data
  93/93, candidate_metadata 17/17, instruction_anchor 32/32,
  defect_anchor 4/4; `par03_independent_exe_audit_a57.json`).
- Decoded branch audit: `checks=17 passed=17 failed=0 verdict=PASS`.
- Original-exe predicate audit: `checks=8 passed=8 failed=0 verdict=PASS`.
- `git grep` checks: no debug/env instrumentation in touched sources; branch
  worktree clean before adding report/tools/evidence; no original game files
  committed.

### R3 verification (combined tree a57 R2 + a13 r2 + a60 F7 + a18 F5 + pin refresh)

All commands run from `C:\dgps4-a57\repo` (or the build dir noted), build
`C:\dgps4-a57\work\a57_build` (Release Ninja MinGW), original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`:

- `cmake --build C:\dgps4-a57\work\a57_build -j 8` -> clean; ctest:
  **`100% tests passed, 0 tests failed out of 201`** (18.52 s,
  `ctest_a57_r3.txt`).
- `dg_gameplay_session_tests.exe` -> **`Summary: 48/48 tests passed, 0 failed
  checks`**.
- `dg_gameplay_session_trace.exe full_round` -> **`hash=571eb369dfbe3c52`**
  (589 entries, 153 ticks); `--seed 12345` -> **`hash=0d71289b94f44938`**
  (589 entries, 153 ticks). Committed `analysis/gameplay/r15_full_round_trace.txt`
  matches the CLI output byte-for-byte: 36,773 bytes, sha256
  `3bc04f8a811676f9653ed9a57244f4aee46f5ec88af384b786862986a5e5818e`.
  Script totals unchanged: 57 executions, 1096 commands, 0 faults.
- `dg_playthrough.exe --repo-root C:\dgps4-a57\repo --out
  C:\dgps4-a57\work\a57_play1 --trace ... --summary ...` ->
  **`ok=1 records=762 body_records=760 final_tick=2795 final_screen=load
  sha256=1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6`**
  (trace 105,076 bytes; body record counts: event 587, state 74, input 39, ui
  32, audio 14, save 8, score 4, video 2, header 1, summary 1; bar_round 607
  records / 532 events, ticks 2570-2723).
- `python tools/parity/p20_trace_tool.py validate --trace
  analysis/parity/p20_full_playthrough.trace.jsonl` -> **PASS** (sha256
  `1f0bf01b...` bytes=105076 records=762); `check-golden` -> **PASS**;
  `python tools/parity/run_parity.py validate --trace ...` -> **VALID**.
  Golden JSON: 2,596 bytes, sha256
  `35958d2fdbd807754f7b78e4d763648b2273438145124ae4ad661305b2a84852`.
- `python tools/parity/p20_agent21_reference_flow/run_reference_flow.py
  --repo-root C:\dgps4-a57\repo --build-dir C:\dgps4-a57\work\a57_build
  --output ... --evidence ...` -> **`records=809 bytes=144453
  sha256=ead743e4a8991f67e4e6796df5e48c7768afee540620d615dfbbe38cde712d3c
  runs=2 deterministic=true checks=63 passed`**; evidence refreshed (bar_round
  589 / 153 / `571eb369dfbe3c52`, driver local_ticks 623, last_global_tick
  3178). `DG_P20_21_BUILD_DIR=... python -X utf8 -m unittest
  tests.parity.test_p20_agent21_reference_flow` -> **16 tests OK**.
- `python tools/parity/p20_agent47_scoring_flow_audit.py --trace
  analysis/parity/p20_full_playthrough.trace.jsonl` -> **`checks passed:
  79/79`, RESULT: PASS**; `python -m unittest
  tests.parity.test_p20_agent47_scoring_flow_audit` -> **9 tests OK**.
- `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"` ->
  **134 tests OK (skipped=2)**.
- `python tools/parity/fix12_agent57_event_id_audit.py` -> **PASS** (7/7
  checks; 24 numeric IDs unique, 28 trace tags unique, `kCoinFlipPressed=1023`,
  `kGameOverSkipGrowth=1022`); `python -X utf8 -m unittest
  tests.parity.test_fix12_agent57_event_ids` -> **8 tests OK**.
- `python tools/gameplay/p07_validate.py --exe` -> **OVERALL PASS** (data
  hashes 5/5, vectors 414/414 units=30, dossier 30/30, constants 111/111,
  exe fingerprints 88/88 + data_checks 14/14).
- a23 lifecycle probe (`tools/gameplay/fix12_lifecycle_probe/run_probe.ps1`,
  used from a23's branch copy; build dir `work\a57_build`, candidate repo
  `C:\dgps4-a57\repo`) -> **`checks=36 passed=20 failed=16`**: `f5_gameover`
  8/8 PASS, `f7_ending_01` 6/6 PASS, `f1_f7_bustboth_t27` 2/6,
  `f2_bustbartender_t26` 2/8, `f2_bustbartender_t26_fam_already_won` 2/8.
  All remaining failures belong to F1/F2.
- Intermediate rounds: R2 (`7602f502`) ctest 201/201, a54 9/9, probe 14/36;
  a13 r2 merge ctest 201/201, session 41/41, probe 14/36, r15
  576/153/`59cf0e5d7ee1cf6e`, p20 749/747/`2e91704b...`; a60 F7 merge ctest
  201/201, session 42/42, probe 18/36 (F7 6/6), r15/p20 unchanged.
- Not rerun in R3: `par03_boundary_audit` / `par03_independent_exe_audit`
  (their generated scripts lived in the temp `par03_tools` directory, which
  was lost with the RDP replacement; R2 evidence files remain under
  `reports/evidence/fix12/agent-57/`). R3 changes do not touch scoring
  formulas and `p07_validate.py --exe` passes.

## Handoff / Next steps

### R3 handoff (current)

- **Owner agent-31 / integrator agent-2:** merge
  `agent-57/help-fix12` at the R3 pin-refresh commit (on top of `921f2625`).
  It is owner WIP `e2019bb3` + a33/a22/a51/a49/a52/a54/a20 R2 merges + a13 r2
  `79316381` + a60 F7 `1f013c9d` + a18 F5 `8898db4e` + agent-57 event-ID fix,
  audit tool and refreshed goldens, verified together at ctest 201/201.
- **Exact combined pins for downstream tools/docs:**
  - r15 full round: 589 entries, 153 ticks, hash `571eb369dfbe3c52`; seed
    12345: 589 entries, 153 ticks, hash `0d71289b94f44938`;
    `analysis/gameplay/r15_full_round_trace.txt` 36,773 B sha256
    `3bc04f8a811676f9653ed9a57244f4aee46f5ec88af384b786862986a5e5818e`.
  - playthrough: `ok=1 records=762 body_records=760 final_tick=2795
    final_screen=load`, trace 105,076 B sha256
    `1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6`;
    golden 2,596 B sha256
    `35958d2fdbd807754f7b78e4d763648b2273438145124ae4ad661305b2a84852`;
    cues audio 14, event 587, input 39, save 8, ui 32, video 2.
  - agent-21 reference flow: 809 records, 144,453 B, sha256
    `ead743e4a8991f67e4e6796df5e48c7768afee540620d615dfbbe38cde712d3c`,
    63/63 oracle checks, 2 runs deterministic, bar_round 589 /
    `571eb369dfbe3c52`; agent-47 audit 79/79 PASS.
  - a23 lifecycle probe: 20/36 (F5 8/8, F7 6/6); remaining 16 failures are
    F1/F2 only.
- **Remaining parallel slices:** F1/F2 are being integrated by a20 on a50
  `e3669f6b` + a30 `29e276e0` (beware a30/a55 still carry inverted
  `MarkFamWon` polarity; a50/a53/a10 fixed it) and a17 delivered F2 static
  proof `84745560`. When F1/F2 land, expect additional r15/p20 pin deltas;
  rerun the probe and refresh using the same tools listed above.
- **Nit for a13:** fix the test comment claiming unfinished scripts reach
  `OnFailed` only (implementation routes unfinished non-faulted scripts to
  `OnAborted`; behavior and tests are correct).
- **BLOCKED (honest status):** PS4 console/hardware verification and
  live-original runtime capture remain **BLOCKED** on this host; all R3
  evidence is host build/test + static original exe/cooked data. Console
  parity stays PENDING and is never claimed PASS.

- **Owner agent-31 (integration):** merge or cherry-pick
  `agent-57/help-fix12` @ `85aba7c6`. It is owner `e2019bb3` + a33 `30310232`
  + a22 `bfffe9f8` + a51 `62699dbe` + agent-57 counter/test/tools/evidence,
  verified together (ctest 199/199). If taking pieces separately: integrate
  a33 `30310232`, a22 `bfffe9f8`, and a51 `62699dbe` (canonical W1), then take
  the agent-57 counter increment from `85aba7c6` (`runtime_engine.h:116`,
  `runtime_engine.cpp` stop-counter block lines 784-803,
  `test_runtime_engine.cpp:211-212`). a51 `62699dbe` is the single W1 fix;
  agent-33 already agreed not to push a competing W1 commit.
- **Pin refresh (agent-32/owner):** update all pins/expectations that mention
  the pre-W1 command count or playthrough hash:
  - `tests/ps4_app/test_runtime_engine.cpp`: `gameplay_script_commands=1096`,
    `gameplay_script_show_overkill_bonus_commands=2` (included in this
    branch).
  - playthrough: `records=741`, `body_records=739`, `final_tick=2674`,
    `final_screen=load`, body sha256
    `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`,
    counters `script_commands_executed=1096` (was 1089),
    `script_executions=57`, `script_faults=0`, `session_entries=568`.
  - session trace unchanged: 568 entries, hash `aa251774ca587d40`, seed 12345
    `11582cb9482299e1`.
  - `docs/gameplay/session_controller.md:363,374`: `1089 -> 1096` (and refresh
    the stale 562-entry/`0518e3a233655d38`/143-test prose there); regenerate
    p20 golden/trace pins after F1/F2/F5/F7 land.
- **Other helpers / remaining scope:** F1/F2/F5/F6/F7/R2-3 remain with their
  owners; the 7 open par03 defect probes (M1/M2/M3/M5/M6) are fix03 scoring
  semantics and remain open on this branch (not rubber-stamped).
- **Re-run commands:**
  - `cmake --build C:\dgps4-a57\work\a57_build -j 8`
  - `ctest --test-dir C:\dgps4-a57\work\a57_build -j 8`
  - `C:\dgps4-a57\work\a57_build\bin\dg_fix12_agent51_overkill_bridge_tests.exe`
  - `C:\dgps4-a57\work\a57_build\bin\dg_playthrough.exe --repo-root C:\dgps4-a57\repo --out <tmp> --save-dir <tmp>\save --trace <tmp>\trace.jsonl --summary <tmp>\summary.json`
  - `python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out reports\evidence\fix12\agent-57\decoded_overkill_branch_audit_a57.json`
  - `python tools\parity\fix12_agent57_overkill_exe_audit.py --json-out reports\evidence\fix12\agent-57\original_exe_overkill_audit_a57.json`
- **BLOCKED (honest status):** PS4 console/hardware verification and
  live-original runtime capture are **BLOCKED** on this host (no console, no
  original runtime capture). All evidence above is host build/test plus
  static original-exe disassembly and decoded cooked data; console parity
  stays PENDING, never claimed PASS.

---

## Round 4 — R3 fresh verification, W1 review, and fix12e helper slice (2027-01-01)

### R3 fresh build + audits (branch `agent-57/help-fix12` @ `768861d9`)

- Fresh full Release/Ninja/MinGW build in `work/a57_build`
  (`-DDG_BUILD_TESTS=ON`): `ctest --output-on-failure -j 4` exit 0,
  **`100% tests passed, 0 tests failed out of 201`** (126 s),
  evidence `reports/evidence/fix12/agent-57/r4_ctest_r3.txt`.
- Direct binaries on the same build, all exit 0:
  `dg_ps4_runtime_engine_tests` (`r4_runtime_engine_tests_r3.txt`),
  `dg_fix12_agent51_overkill_bridge_tests` (57 scripts / 1096 commands,
  ShowOverkillBonus counter 2; `r4_overkill_bridge_tests_r3.txt`),
  `dg_ps4_runtime_real_flow_tests` (`round_hash=571eb369dfbe3c52`;
  `r4_real_flow_tests_r3.txt`).
- Fresh audits on `768861d9`:
  `tools/parity/fix12_agent57_overkill_branch_audit.py` **17/17 PASS**
  (`r4_branch_audit_a57.json`) and
  `fix12_agent57_overkill_exe_audit.py` against original exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  **8/8 PASS** (`r4_exe_audit_a57.json`).
- Independent capstone/pefile disassembly (`r4_independent_disasm_a57.txt`)
  confirms the original binary evidence (static, high confidence):
  `BCS_ChobiCondition_FamOverkill` `0x144d91550` calls
  `0x144d56780`/`0x144d56ca0` then `IsFamOverkill 0x144df26b0`;
  `GetExcessAlcohol 0x144daa4d0` = `max(0, [rcx+0x124] - [rcx+0x12c])`;
  `IsFamOverkill` reads rule margin `[rdi+0x2d0]` (null -> 0xa, else
  `[rax+0xec]`, `cmovl` clamped `max(1, margin)`), fam component
  `[rcx+0xb8]->[+0x340]`, player component `[rdi+0xb0]->[+0x340]`, requires
  player status byte `[rdx+0x120] == 0`, both components non-zero, excess
  `>= margin` (`0x144df275f cmp esi,eax; jl false`), then returns true.
- W1 wiring code review on R3: `runtime_engine.cpp` passes
  `condition_state = story_state` and routes `on_overkill_evaluated` to
  `apply_battle_overkill`; `main_game_session.cpp` Cheer evaluates overkill,
  emits the `overkill` trace row and invokes the hook; scenario wrapper
  dynamic-casts `StoryScriptRunner` and calls `apply_fam_overkill(...)`;
  `condition_providers.cpp` maps `FamOverkill` to `state.battle.fam_overkill`;
  `story_script_runner.cpp` snapshots `RuntimeState` per script execution so
  turn-4 true reaches T26 before turns 5/6 reset it false. Playthrough and
  `main_game_trace_main` rely on the scenario wrapper. No wiring gap found.

### fix12e helper slice (a1 09:23Z DM: W1/ShowOverkillBonus verification)

- a33 fix12e owner head verified at `be02991b`, later `bd369576` (a33 DONE
  report `reports/tasks/fix12e.md`; new commits only add par03 tools/evidence/
  reports, no overlap with this slice). Built fresh in
  `work/a57_build_fix12e` (`work/wt_fix12e`): baseline ctest exit 8,
  **`97% tests passed, 6 tests failed out of 203`** (`r4_fix12e_ctest.txt`).
  All 6 failures are inherited stale pins (576/32/`3a80607ffc002bcb`/seed12345
  `4e4b5d9d06901372`/playthrough `records=748 body_records=746`, plus
  `gameplay.session_controller` 48/50 with 12 stale checks) in
  `test_main_game_session_scenario.cpp`, `test_story_script_runner.cpp`,
  `test_runtime_real_flow.cpp`, `test_runtime_engine.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`, `test_playthrough.cpp` and
  `tests/playthrough/CMakeLists.txt`; no behavioral assertion failed.
- Actual merged-tree values on fix12e:
  **153 ticks / 597 entries / `d4693f732f73531a`** (seed 12345
  `d0bde3b8aeb579cc`), 56 scripts / 974 commands / 0 faults, 6 overkill
  evaluations / 1 true, playthrough **769 records / 767 body / 106311 B /
  sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`**,
  byte-identical to helper agent-47 `b590bd1f`. fix03 (`0aafad13`) does not
  touch `get_excess_alcohol`/`is_fam_overkill`/`apply_fam_overkill` and leaves
  these traces unchanged.
- W1 works end-to-end on fix12e (evidenced by
  `r4_fix12e_session_trace_full_round.txt` and
  `r4_fix12e_after_fix_*`): turn-4 `overkill ... excess=112 margin=10
  overkill=true alcohol_score=120`, `script_command|BustBartender|ShowOverkillBonus`
  and `HideOverkillBonus` at tick 20, turns 5/6 `overkill=false`;
  `CS_EVENT_010_00` executes 59 commands including `TiltBoard_0` +
  `ShowOverkillBonus_0` once (`If_1` Then, export 27); `CS_Battle_Win` is not
  dispatched by the fresh-save F2 round. Branch audit 17/17 PASS and exe
  audit 8/8 PASS on fix12e too.
- **Counter gap found and fixed:** `RuntimeEngineStatus::
  gameplay_script_show_overkill_bonus_commands` is computed in
  `src/ps4_app/runtime_engine.cpp` (~lines 785-804) and declared in
  `runtime_engine.h:116`, but a20's F2 pin refresh dropped the only
  assertion and `git grep` found no test checking it. Its value on fix12e is
  **1**. Added `CHECK_EQ(status.gameplay_script_show_overkill_bonus_commands, 1)`
  in `tests/ps4_app/test_runtime_engine.cpp` and
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` section C, plus
  `event_count("show_overkill_bonus") == 1` and
  `class_count("BCS_ChobiCommand_ShowOverkillBonus") == 1` in the bridge test
  section B for the T26 execution.
- Delivered on branch **`agent-57/help-fix12e`** (based on a33 final
  `bd369576`, commit `024e13f3`): refreshed the 6 failing tests' pins and
  comments, regenerated/refreshed `analysis/gameplay/r15_full_round_trace.txt`
  (37,533 B, sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`,
  blob `88812230...` equals a47), refreshed p20 artifacts/docs/tools from
  the verified a47 values (fresh `dg_playthrough` trace blob `b2929631...`
  equals committed `a419bbc5...`), and added helper report
  `reports/helpers/fix12e-agent-57.md`.
- Verification on the fix12e branch head: ctest exit 0,
  **`100% tests passed, 0 tests failed out of 203`** (21.7 s,
  `r4_fix12e_after_fix_ctest.txt`); bridge/engine/real-flow binaries exit 0
  (`r4_fix12e_after_fix_*.txt`); audits 17/17 + 8/8;
  `p20_trace_tool validate` + `check-golden` PASS;
  `p20_agent47_scoring_flow_audit.py --session-trace-hash
  d4693f732f73531a` **79/79 PASS**; `run_parity.py validate` VALID; agent-21
  reference flow integration (fresh `DG_P20_21_BUILD_DIR=work/a57_build_fix12e`)
  **16/16 OK**, two-run trace 817 records / 146282 B / sha256
  `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125`, fresh
  evidence JSON byte-equal to committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json`
  (`r4_fix12e_agent21_reference_flow_check.txt`).

### Round 4 handoff / residual notes

- **a33/a20:** merge or cherry-pick `agent-57/help-fix12e` (`024e13f3`) onto
  fix12e to clear all 6 stale-pin ctest failures and restore the
  ShowOverkillBonus counter assertions. Chat note from a20 says owner
  `agent-20/fix12` @ `bab0a457` adds a44 HideCoinUI x2 count with r15
  `598/7c7c78ab` (unverified here); if that row lands in the final tree,
  regenerate r15/p20 once more on that tree and refresh the 597/`d4693f...`
  pins accordingly (do not apply them blindly).
- Residuals (not fixed, out of W1 scope): `scoring::evaluate_overkill` passes
  synthetic player status `byte_0x120=0` (session does not track the original
  player status byte); original double-award bytecode/branch/runtime-capture
  questions remain open. PS4 console/hardware and live-original runtime
  capture remain **BLOCKED**; all Round 4 evidence is host build/tests,
  static original-exe disassembly and decoded cooked data. Console parity
  stays PENDING, never claimed PASS.
