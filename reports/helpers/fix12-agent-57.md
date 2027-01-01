# fix12-agent-57 — W1 P03-C FamOverkill bridge: a51 cross-review/merge, ShowOverkillBonus counter, independent verification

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

## Handoff / Next steps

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
