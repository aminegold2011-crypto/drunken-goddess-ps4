# fix12 helper — agent-34: result-script trace ordering (a46 finding C)

## Summary

Branch: `agent-34/help-fix12` based on `origin/agent-20/help-fix12`
`f973d763` (F1/F2 polarity + a30 Kismet gates + HideCoinUI OutCoinUI fix).

Fixed the remaining result-script trace-ordering divergence reported by
agent-46 (finding C): the host recorded `script_completed` for
`CS_EVENT_010_00` (BustBartender T26) and `CS_Battle_Draw` (BustBoth T27)
**before** the decoded script commands (`script_command`,
`victory_coin`, `add_coin`, `restart_main_game`, `search_mode_start`,
`start_game_phase`) were recorded/run. The original executes decoded
commands inside the script (`RunScriptAsync`) and fires `OnCompleted` only
after the script finishes, so the commands belong before
`script_completed`.

Changes implemented on this branch:

- `SessionContext::run_script` gained an optional trailing `ScriptDone
  on_executed` body hook. On the success path `finish` now runs
  `body()` → decrements `running_scripts` → records `script_completed` →
  runs the `on_complete` continuation. The abort path is unchanged
  (`script_aborted` → `on_aborted`; `on_executed` is not called).
- BustBartender and BustBoth `on_enter` were split into an executed script
  body (`apply_battle_result_script_commands` + BustBoth
  RestartMainGame/StartGamePhase state effects) and an OnCompleted
  continuation (`wait_delay`/`coin_ui`/`Turn.End`/T26; T27 transition).
  The existing abort policy (body + continuation after `script_aborted`)
  is preserved verbatim for the separate agent-28 abort-routing slice.
- Updated the trace-ordering assertions in
  `tests/gameplay/test_main_game_session_results.cpp`, added a focused
  `run_script` unit test, refreshed every affected r15/p20 trace, golden,
  hash pin, audit constant and doc, and added evidence under
  `reports/evidence/fix12/agent34/`.

Scope note: only BustBartender and BustBoth apply decoded result-script
commands to the session trace on this base. BustPlayer's `CS_Battle_Lose`,
`CS_EVENT_020_00` and GameOver's `CS_Battle_GameOver` do not call
`apply_battle_result_script_commands`; their script effects flow through
the `StoryScriptRunner` event bridge and their session rows
(`coin_flip_ui`, `wait_delay`, `growth_transition`, etc.) are post-script
session continuations, so they were left unchanged.

## Findings

- **Original ordering (a46 finding C, confirmed by the decoded command
  lists and the RunScriptAsync path):** `CS_EVENT_010_00` (fresh win,
  `MarkFamWon=true → SwitchValue @4546`) and `CS_Battle_Draw` (BustBoth
  @604 → @127) are async scripts; their decoded commands execute inside
  the script, and `OnCompleted`/`OnAborted`/`OnFailed` are the pop/no-op
  callbacks that fire after script execution. The pre-fix host emitted
  `script_completed` first and then replayed the command effects from the
  completion callback, which inverted the trace order.
- **Before (base `f973d763`, `analysis/gameplay/r15_full_round_trace.txt`
  lines 362–372, hash `3a80607ffc002bcb`):**
  `362|20|script|BustBartender|CS_EVENT_010_00 async` →
  `363|20|script_completed|BustBartender|CS_EVENT_010_00` →
  `364..371` `script_command` / `victory_coin` / `add_coin` /
  `search_mode_start` → `373 wait_delay` → `374 coin_ui` → `375 send_event
  Turn.End` → `376 transition T26`.
- **After (this branch, lines 362–376, hash `79eb6ad1aa51f85f`):**
  `362|20|script|BustBartender|CS_EVENT_010_00 async` →
  `363 script_command ShowOverkillBonus` →
  `364 script_command AddCoinBattleWin ...` → `365 victory_coin base=800
  coins=1600` → `366 add_coin amount=1600 coin=0->1600` →
  `367 HideCoinUI` → `368 HideOverkillBonus` → `369 ShowLevelUp` →
  `370 StartSearchMode win=true` → `371 search_mode_start` →
  `372|20|script_completed|BustBartender|CS_EVENT_010_00` →
  `373 wait_delay` → `374 coin_ui` → `375 send_event Turn.End` →
  `376 transition T26`.
- **r15 diff is ordering-only:** the 10 entries of the tick-20
  BustBartender block (lines 363–372; `script_completed` moved from first
  to last) were reordered; entry count (576), tick count (32), state
  list, transition counts (57) and all non-result-script rows are
  unchanged. Seed 12345 text is identical in shape (576 entries/32 ticks)
  with reordered result rows and new hash.
- **BustBoth (T27):** the deferred and immediate unit tests in
  `test_main_game_session_results.cpp` now witness `script` →
  `script_command AddCoinBattleWin` → `victory_coin`/`add_coin` →
  `HideCoinUI`/`RestartMainGame` → `restart_main_game` →
  `start_game_phase` → `script_completed` → `transition to=Start T27`.
  No `BustBoth` state occurs in the `full_round` scenario, so r15 only
  moved the BustBartender block; p20 records also reflect the new session
  counters/hash.
- **Abort path preserved:** `on_aborted` still invokes the body then the
  continuation (so pre-existing `fix12_bust_both_draw_coin_flow_deferred`
  and `fix12_bustbartender_result_lifecycle_and_script_choice` abort
  assertions pass unchanged). The generic `run_script` contract test also
  pins that a direct `run_script` abort skips `on_executed` and records
  `script_aborted` before the abort callback. Original OnAborted/OnFailed
  routing for result scripts remains the agent-28 slice; this branch does
  not change it.
- **Polarity/gates on base:** base `f973d763` already contains a20's F1/F2
  polarity and a30 gate tree (T26 fresh win runs only `CS_EVENT_010_00`,
  HideOverkillBonus unconditional, HideCoinUI via `WB_MainGame.OutCoinUI`).
  Those are pre-existing and not claimed as agent-34 deliverables.

## Changes

- `src/gameplay/main_game_session.h`: added optional trailing
  `ScriptDone on_executed = {}` to `SessionContext::run_script` with
  contract comment.
- `src/gameplay/main_game_session.cpp`:
  - `SessionContext::run_script`: `finish` runs `body()` before
    decrementing `running_scripts`, setting `last_script_completed`,
    recording `script_completed`, and calling `on_complete`. Abort lambda
    unchanged.
  - BustBartender `on_enter`: `execute_script_body` (guarded by
    `active_state == BustBartender`) runs
    `apply_battle_result_script_commands(..., "BustBartender", ...)`;
    `on_script_completed` runs the PopCoin continuation
    (`wait_delay Delay=3.000000 SkipOffset=1367`, `coin_ui`, `Turn.End`,
    `last_bust_transition="T26"`, `replace_with(..., ChoiseSkillItem,
    "T26", ...)`); `on_script_aborted` runs body then continuation.
  - BustBoth `on_enter`: `execute_script_body` runs
    `apply_battle_result_script_commands(..., "BustBoth", tick,
    "CS_Battle_Draw", plan)` plus the `RestartMainGame` state effects
    (record command, clear board glasses/slots, set
    `start_game_phase_finished_opening`, record `start_game_phase`);
    `on_script_completed` performs the `T27` `replace_with(..., Start,
    ...)`; `on_script_aborted` runs body then continuation.
- `tests/gameplay/test_main_game_session_results.cpp`: converted all four
  result-lifecycle ordering blocks to assert commands before
  `script_completed` and continuation/transition after; added
  `script_command` ordering witnesses; updated stale comments; added
  `DG_TEST(fix12_run_script_body_before_completed_and_abort_skips_body)`
  (unit contract for `on_executed` success/abort paths).
- `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`: refreshed r15 hash
  pins/comments (`79eb6ad1aa51f85f`, seed 12345 `c350036961cfcce6`).
- `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`: refreshed
  `P86_SESSION_TRACE_HASH`, `P86_SEED12345_HASH`, r15 size/sha comment,
  CLI help and synthetic test snapshot hash.
- Regenerated committed artifacts:
  - `analysis/gameplay/r15_full_round_trace.txt` (576 entries, 34,823 B
    LF, sha256 `e9fe1d05b564bfcba4712dda51ef54c01069510c4b8abbe9ca23ff35a6e865d3`,
    FNV-1a trace hash `79eb6ad1aa51f85f`; previously 34,823 B sha256
    `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`,
    hash `3a80607ffc002bcb`).
  - `analysis/parity/p20_full_playthrough.trace.jsonl` (748 records,
    102,233 B, sha256
    `1a9b1c060b54e1bb1f067fe303e1cf9259bda5c21701ba547c96ef863d489885`;
    previously sha256 `b4422c30...`).
  - `analysis/parity/p20_trace_golden.json` (updated `trace_sha256`).
- `docs/gameplay/session_controller.md`: refreshed hashes/sha and added a
  paragraph documenting result-script ordering (a46 finding C).
- Evidence: `reports/evidence/fix12/agent34/` (`ctest.txt`,
  `r15_full_round_trace.txt`, `playthrough_summary.json`,
  `p20_validate.txt`, `p20_check_golden.txt`,
  `p20_agent47_audit.txt`, `p20_agent47_audit.json`,
  `parity_unittest.txt`).

## Verification

Build environment: `work/build-fix12-34` (CMake Ninja Release, MSYS2
g++ 14.2, `-j 4`).

- `cmake --build work\build-fix12-34 -j 4` → rc=0.
  - First post-fix `ctest` run: 201 tests, 3 suites failed only
    on stale hash pins: `gameplay.session_controller` (`test_story_script_runner.cpp:515`,
    `test_main_game_session_scenario.cpp:103/204`),
    `dg_ps4_runtime_engine_tests` (`test_runtime_engine.cpp:200`),
    `dg_fix12_agent51_overkill_bridge_tests` (lines 248/332). Observed
    new hashes: default `79eb6ad1aa51f85f`, seed 12345
    `c350036961cfcce6`. All ordering assertions passed on the first try.
- `dg_gameplay_session_tests.exe` → `Summary: 41/41 tests passed, 0
  failed checks` (40 before, +1 new `run_script` contract test).
- `ctest --test-dir work\build-fix12-34 -j 8 --output-on-failure` →
  `100% tests passed, 0 tests failed out of 201` (22.76 s total test
  time; log `reports/evidence/fix12/agent34/ctest.txt`).
- `work\build-fix12-34\bin\dg_gameplay_session_trace.exe full_round > work\r15_new.txt`:
  rc=0, 34,823 bytes, 0 CR bytes, 576 entries, hash
  `79eb6ad1aa51f85f`, sha256
  `e9fe1d05b564bfcba4712dda51ef54c01069510c4b8abbe9ca23ff35a6e865d3`.
  `full_round --seed 12345` → rc=0, 576 entries, hash
  `c350036961cfcce6`.
- `dg_playthrough.exe --repo-root repo --out work\p20_run1 ... --trace
  ... --summary ...` and `run2`: both rc=0, `ok=1 records=748
  body_records=746 final_tick=2674 final_screen=load
  sha256=1a9b1c060b54e1bb1f067fe303e1cf9259bda5c21701ba547c96ef863d489885`;
  run1/run2 traces byte-identical (102,233 B each).
- `python -X utf8 tools\parity\p20_trace_tool.py golden|validate|check-golden`:
  - golden: `GOLDEN ... sha256=1a9b1c06... bytes=102233 records=748`
    rc=0.
  - validate: `PASS trace=... sha256=1a9b1c06... bytes=102233 records=748
    source=port scenario=p20.full_playthrough
    covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`
    rc=0.
  - check-golden: `PASS golden=... trace_sha256=1a9b1c06... bytes=102233
    records=748` rc=0.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --json-out
  reports\evidence\fix12\agent34\p20_agent47_audit.json` →
  `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions
  conform)` rc=0.
- `python -X utf8 -m unittest tests.parity.test_p20_trace_tool
  tests.parity.test_p20_agent47_scoring_flow_audit
  tests.parity.test_p20_agent31_acceptance
  tests.parity.test_p20_agent9_host_integration
  tests.parity.test_fix12_script_command_spec
  tests.parity.test_fix12_condition_default_probe` → `Ran 145 tests ...
  OK (skipped=1)` rc=0.
- Additional checks on this base: `tests.parity.test_p20_agent21_reference_flow`
  → skipped (needs build-p20 sibling); `tests.gameplay.test_p16_agent52_generated_data_literals`
  + `tests.gameplay.test_p15_agent34_ending_closure` → 60 tests OK.
- `git diff --check` → clean (no whitespace errors).

## Handoff / Next steps

- **Merge/rebase:** deliver this slice on top of the current best F1/F2
  union (base `f973d763`). Superset candidates being assembled by other
  helpers (e.g. agent-57/agent-45/agent-14) must re-merge these files and
  re-run their pin refresh; the r15/p20 hashes (`79eb6ad1aa51f85f`,
  `c350036961cfcce6`, p20 sha `1a9b1c060b54e1bb1f067fe303e1cf9259bda5c21701ba547c96ef863d489885`)
  are relative to this base and will move again when other slices land.
- **Abort routing still open (agent-28):** on this branch BustBartender /
  BustBoth abort handlers intentionally still run decoded commands and
  the T26/T27 continuation after `script_aborted` (existing tests assert
  that). agent-28's abort-routing change should replace `on_script_aborted`
  and update those abort tests; the `on_executed` hook added here is
  orthogonal and can stay.
- **Historical evidence files not rewritten:** `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json`,
  `analysis/parity/p20_agent35_acceptance_audit.json`,
  `analysis/parity/p20_agent9_host_integration.json` and
  `analysis/release_gate/final/p29_verify.*` record earlier helper runs
  (old hashes/line numbers) and are historical snapshots, not current
  golden pins.
- **Pre-existing doc drift:** `docs/parity_playthrough.md` line ~164 still
  says `739 records, 100266` for the p20 trace; that was already stale on
  base `f973d763` (748 records/102,233 B) and was not touched by this
  slice.
- **Original/console evidence remains BLOCKED:** this slice is a host-side
  trace-ordering correction backed by the decoded script command spec and
  exe RunScriptAsync semantics; live original capture and PS4 console
  verification are still BLOCKED (no PASS claimed).
- No unresolved C++/Python test failures remain on this branch.
