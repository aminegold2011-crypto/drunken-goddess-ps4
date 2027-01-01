# fix12a helper - agent-34: result-script trace ordering (a46 finding C)

> **Round 2 (2026-01-01):** independent verification of owner `origin/agent-25/fix12a`
> @ `91579662` plus a concrete fix for the still-OPEN IsFamOverkill
> `player_status.byte_0x120` mismatch (a16/a31 finding) on top of that owner
> head. The branch `agent-34/help-fix12a` now merges `91579662` and adds the
> fix commit; the round-1 record below is kept unchanged. See
> [Round 2](#round-2--exact-head-verification-of-owner-91579662-and-isfamoverkill-player-busted-fix)
> at the end of this report and
> `reports/evidence/fix12a/agent34/round2/`.

## Summary

Branch: `agent-34/help-fix12a` based on `c73d1677` (owner a20's F1/F2 union:
a57 R3 F3/F4/F5/F7 + a50/a30 polarity+gates, out_coin_ui sink). This is the
fix12a redo of helper agent-34's earlier `fix12` slice (`e604718c`, which was
based on the older `f973d763`).

Fixed the result-script trace-ordering divergence reported by agent-46
(finding C): the host recorded `script_completed` for `CS_EVENT_010_00`
(BustBartender T26) and `CS_Battle_Draw` (BustBoth T27) **before** the decoded
script commands (`script_command`, `victory_coin`, `add_coin`,
`search_mode_start`, `restart_main_game`, `start_game_phase`) were
recorded/run. The original executes decoded commands inside the script
(`RunScriptAsync`) and fires `OnCompleted` only after the script finishes, so
the commands belong before `script_completed`.

Changes implemented on this branch:

- `SessionContext::run_script` gained an optional trailing `ScriptDone
  on_executed = {}` body hook (7th parameter on this base, where the 6th is
  `on_failed`). On the success path `finish` now runs `body()` → decrements
  `running_scripts` → records `script_completed` → applies pending script
  effects → runs the `on_complete` continuation. The abort path is unchanged
  (`script_aborted` → `on_aborted`; `on_executed` is not called).
- BustBartender and BustBoth `on_enter` were split into an executed script
  body (`apply_battle_result_script_commands` + BustBoth
  RestartMainGame/StartGamePhase state effects) and an OnCompleted
  continuation (`wait_delay`/`coin_ui`/`Turn.End`/T26; T27 transition).
  The existing abort policy (body + continuation after `script_aborted`)
  is preserved verbatim for the separate agent-28 abort-routing slice.
- Updated the trace-ordering assertions in
  `tests/gameplay/test_main_game_session_results.cpp`, added two focused
  `run_script` unit tests (`test_main_game_session_results.cpp`,
  `test_story_script_runner.cpp`), refreshed every affected r15/p20 trace,
  golden, hash pin, audit constant and doc, and added evidence under
  `reports/evidence/fix12a/agent34/`.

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
  `MarkFamWon=true → SwitchValue @4546`) and `CS_Battle_Draw` (BustBoth)
  are async scripts; their decoded commands execute inside the script, and
  `OnCompleted`/`OnAborted`/`OnFailed` are the pop/no-op callbacks that fire
  after script execution. The pre-fix host emitted `script_completed` first
  and then replayed the command effects from the completion callback, which
  inverted the trace order.
- **Original-exe cross-check re-run against the shipping build**
  (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  match=True): `tools/parity/fix12_script_command_spec.py --exe ...`
  → `script_checks=81/81 exe_checks=7/7`, `anchors_ok=23/23`,
  `classes_ok=57/57`, PE image base `0x140000000`, 458,625 `.pdata`
  functions, `spec_canonical_sha256=9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`.
  Decoded command order (`result_flow`):
  - `CS_EVENT_010_00`: exec count 57 → `ShowOverkillBonus@exec7`,
    `AddCoinBattleWin@exec8`, `Wait@exec9`, `HideCoinUI@exec20`,
    `HideOverkillBonus@exec21`, `Wait@exec29`, `Wait@exec38`,
    `HideCoinUI@exec41`, `ShowLevelUp@exec44`, `StartSearchMode@exec46`,
    `Wait@exec49`.
  - `CS_Battle_Draw`: exec count 48 → `Wait@exec16`,
    `AddCoinBattleWin@exec26`, `Wait@exec27`, `HideCoinUI@exec30`,
    `Wait@exec34`, `Wait@exec38`, `RestartMainGame@exec45`,
    `Wait@exec46`.
  - `BP_ChobiCommand_AddCoinBattleWin_C` / `BP_ChobiCommand_HideCoinUI_C`
    are absent from the native exe (BPGC assets), and the native helper
    strings `CalcVictoryCoinReward` / `AddCoin` / `MarkFamWon` are present.
- **Base `c73d1677` already diverged from its committed pins before this
  slice:** base code output was r15 597 entries / 153 ticks / hash
  `d4693f732f73531a` (37,533 B, sha256
  `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`) and
  p20 769 records / 106,311 B / sha256
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`,
  while committed traces/pins were stale at 576 entries / `3a80607ffc002bcb`
  (r15) and 748 records (p20), so base `ctest` failed 6/201 suites
  (#137 `gameplay.session_controller`, #185 `dg_ps4_runtime_real_flow_tests`,
  #186 `dg_ps4_runtime_engine_tests`, #190
  `dg_fix12_agent51_overkill_bridge_tests`, #199 `dg_playthrough_tests`,
  #200 `dg_playthrough_cli`; log `work/a34_base_ctest.log`). Refreshing pins
  on this branch therefore also absorbs that 21-entry base drift; the
  ordering change itself adds/removes zero entries.
- **Before (base code output, `d4693f732f73531a`), tick-20 BustBartender
  block:** `362|20|script|BustBartender|CS_EVENT_010_00 async` →
  `363 script_completed` → `364 script_command ShowOverkillBonus` →
  `365 script_command AddCoinBattleWin ...` → `366 victory_coin base=800
  coins=1600` → `367 add_coin amount=1600 coin=0->1600` → `368 HideCoinUI`
  → `369 HideOverkillBonus` → `370 ShowLevelUp` → `371 StartSearchMode` →
  `372 search_mode_start` → `373 wait_delay` → `374 coin_ui` →
  `375 send_event Turn.End` → `376 transition T26`.
- **After (this branch, lines 363–377, hash `f0f93c9e53e82cc6`):**
  `363|20|script|BustBartender|CS_EVENT_010_00 async` →
  `364 script_command ShowOverkillBonus` →
  `365 script_command AddCoinBattleWin ...` → `366 victory_coin base=800
  coins=1600` → `367 add_coin amount=1600 coin=0->1600` → `368 HideCoinUI`
  → `369 HideOverkillBonus` → `370 ShowLevelUp` → `371 StartSearchMode
  win=true` → `372 search_mode_start` → `373|20|script_completed|BustBartender|CS_EVENT_010_00`
  → `374 wait_delay` → `375 coin_ui` → `376 send_event Turn.End` →
  `377 transition T26`.
- **r15 delta vs pre-fix base code output is ordering-only:** 597 entries /
  153 ticks / 37,533 B unchanged; after dropping the renumbered sequence
  column and the hash footer, both traces have the same line multiset
  (`sorted == sorted`, 10 reordered lines at file lines 364–373 of 601) and
  the same 57 transition counts, 15 visited states, 56 scripts and 56
  `script_completed` rows. Footer `hash=d4693f732f73531a` →
  `hash=f0f93c9e53e82cc6`. Seed 12345: 597 entries / 153 ticks / hash
  `41104a4641b582a8` (was `d0bde3b8aeb579cc`), 37,533 B /
  sha256 `2b15e58e1a84e7f967ce0d97bbf967792b189d413bccf8e6e913a17169727856`.
- **BustBoth (T27):** the deferred and immediate unit tests in
  `test_main_game_session_results.cpp` now witness `script` →
  `script_command AddCoinBattleWin` → `victory_coin`/`add_coin` →
  `HideCoinUI`/`RestartMainGame` → `restart_main_game` →
  `start_game_phase` → `script_completed` → `transition to=Start T27`.
  No `BustBoth` state occurs in the `full_round` scenario, so r15 only
  moved the BustBartender block; p20 records also reflect the new session
  counters/hash.
- **Abort path preserved:** `on_script_aborted` still invokes the body then
  the continuation (so the pre-existing `fix12_bust_both_draw_coin_flow_deferred`
  abort block and `fix12_bustbartender_result_lifecycle_and_script_choice`
  abort assertions pass unchanged). The generic `run_script` contract test
  `fix12_run_script_body_before_completed_and_abort_skips_body` pins that a
  direct `run_script` abort skips `on_executed` and records `script_aborted`
  before the abort callback, while the success path runs body before
  `script_completed` and before `on_complete`. A second test
  (`fix12_run_script_body_hook_failure_and_bundle_success`) pins the
  missing-script failure path (`on_failed` only, no body/completed/aborted,
  `running_scripts == 0`) and the real `CS_Battle_Draw` bundle path
  (`script < command < script_completed`).
- **p20 delta vs pre-fix base code output is ordering-only:** 769 records /
  767 body / 106,311 B unchanged; normalizing `seq` on the tick-2590
  `BustBartender` event block, header hash and summary hash, the two traces
  are identical in order after removing the single moved
  `script_completed` record (it moves from seq 363 to seq 372; the other 9
  event rows renumber 363–372, the non-seq `score` record stays directly
  after `add_coin`). Summary counters differ only in
  `session_trace_hash: d4693f732f73531a → f0f93c9e53e82cc6`.
- **p20 vs committed HEAD trace:** the committed p20 at `c73d1677` was the
  older 748-record golden; the refreshed trace has 769 records (the 21
  extra base rows plus this ordering fix), 106,311 B, sha256
  `14f0cf69d27eb7c6fb9512acf1f7b27eb2de11ca206093a528d3bf8039efbb2d`
  (base code output sha256 `a419bbc5...`, old committed p20 sha256
  `1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6` per
  `docs/parity_playthrough.md`).

## Changes

- `src/gameplay/main_game_session.h`: added optional trailing
  `ScriptDone on_executed = {}` to `SessionContext::run_script` with
  contract comment.
- `src/gameplay/main_game_session.cpp`:
  - `SessionContext::run_script`: `finish` runs `body()` before
    decrementing `running_scripts`, setting `last_script_completed`,
    recording `script_completed`, running `apply_script_execution_effects()`,
    and calling `on_complete`. Abort lambda unchanged.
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
- `tests/gameplay/test_main_game_session_results.cpp`: converted the
  result-lifecycle ordering blocks to assert commands before
  `script_completed` and continuation/transition after; added
  `script_command` ordering witnesses; added
  `DG_TEST(fix12_run_script_body_before_completed_and_abort_skips_body)`.
- `tests/gameplay/test_story_script_runner.cpp`: added
  `DG_TEST(fix12_run_script_body_hook_failure_and_bundle_success)`; refreshed
  r15 pin (153 ticks / 597 entries / hash `f0f93c9e53e82cc6`).
- `tests/gameplay/test_main_game_session_scenario.cpp`: r15 pins 597/153,
  hash `f0f93c9e53e82cc6`, seed 12345 `41104a4641b582a8`, last line
  `597|153|transition|GameOver|...`.
- `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`: refreshed r15
  hash/size/comment pins (`f0f93c9e53e82cc6`, 597, 153).
- `tests/playthrough/test_playthrough.cpp` (`session_entries` 576 → 597)
  and `tests/playthrough/CMakeLists.txt` (CLI regex `records=769
  body_records=767`).
- `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`: refreshed
  `P86_SESSION_TRACE_HASH=f0f93c9e53e82cc6`, `P86_SESSION_ENTRIES=597`,
  `P86_SEED12345_HASH=41104a4641b582a8`, `P86_SEED12345_ENTRIES=597`,
  r15 bytes/sha comment, CLI help and synthetic test snapshot.
- Regenerated committed artifacts:
  - `analysis/gameplay/r15_full_round_trace.txt`: 597 entries, 153 ticks,
    37,533 B LF, 0 CR, sha256
    `77f0aa16c444021c19f6d985bfa8bb5683ced0e3f90aed4249e7e15edbb6c0e3`,
    FNV-1a trace hash `f0f93c9e53e82cc6`.
  - `analysis/parity/p20_full_playthrough.trace.jsonl`: 769 records, 106,311 B,
    0 CR, sha256
    `14f0cf69d27eb7c6fb9512acf1f7b27eb2de11ca206093a528d3bf8039efbb2d`.
  - `analysis/parity/p20_trace_golden.json`: regenerated via
    `p20_trace_tool.py golden` (label `analysis/parity/p20_full_playthrough.trace.jsonl`,
    `event` 595, `records` 769, `trace_bytes` 106311, matching sha256; 2,596 B,
    sha256 `4d471f12267e081e8737c21f96ecdcaab778b61cbf4c0dbd314bc2455e096dec`).
- `docs/gameplay/session_controller.md`: refreshed r15/p20 pins and added a
  paragraph documenting result-script ordering (a46 finding C).
- Evidence: `reports/evidence/fix12a/agent34/` — `ctest.txt`,
  `session_tests.txt`, `r15_full_round_trace.txt`,
  `playthrough_summary.json`, `p20_validate.txt`, `p20_check_golden.txt`,
  `p20_determinism.txt`, `p20_agent47_audit.txt`,
  `p20_agent47_audit.json`, `parity_unittest.txt`,
  `base_vs_fix_diff.txt`, `fix12_script_command_spec.txt`.

## Verification

Build environment: `work/build-merged-p87` (CMake Ninja Release, mingw64
g++ 14.2, `-j 4`).

- `cmake --build work\build-merged-p87 -j 4` → rc=0
  (log `work/a34_fix12a_build4.log`).
- `work\build-merged-p87\bin\dg_gameplay_session_tests.exe` →
  `Summary: 52/52 tests passed, 0 failed checks` (50 tests at base, +2 new
  `run_script` contract tests; log
  `reports/evidence/fix12a/agent34/session_tests.txt`).
- `ctest --test-dir work\build-merged-p87 -j 8 --output-on-failure` →
  `100% tests passed, 0 tests failed out of 201` (20.52 s total test time;
  log `reports/evidence/fix12a/agent34/ctest.txt`). Base pre-fix ctest was
  195/201 with the 6 stale-pin suites listed under Findings.
- `work\build-merged-p87\bin\dg_gameplay_session_trace.exe full_round` →
  rc=0, 37,533 B, 601 LF lines (header + 597 entries + `ticks=`/`states=`/`hash=`
  trailers), 0 CR, 153 ticks, hash `f0f93c9e53e82cc6`, sha256
  `77f0aa16c444021c19f6d985bfa8bb5683ced0e3f90aed4249e7e15edbb6c0e3`,
  byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`.
  `full_round --seed 12345` → rc=0, 597 entries / 153 ticks, footer
  `hash=41104a4641b582a8`, sha256
  `2b15e58e1a84e7f967ce0d97bbf967792b189d413bccf8e6e913a17169727856`.
- `work\build-merged-p87\bin\dg_playthrough.exe --repo-root repo --out
  work\a34_p20_run1 --trace work\a34_p20_run1.jsonl --summary
  work\a34_p20_run1_summary.json` and `run2`: both rc=0, `ok=1 records=769
  body_records=767 final_tick=2795 final_screen=load
  sha256=14f0cf69d27eb7c6fb9512acf1f7b27eb2de11ca206093a528d3bf8039efbb2d`;
  run1/run2/committed traces byte-identical (106,311 B, 769 LF lines, 0 CR).
- `python -X utf8 tools\parity\p20_trace_tool.py golden --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --out-golden
  analysis\parity\p20_trace_golden.json` → `GOLDEN
  label=analysis/parity/p20_full_playthrough.trace.jsonl
  sha256=14f0cf69... bytes=106311 records=769` rc=0.
  - `validate`: `PASS trace=analysis/parity/p20_full_playthrough.trace.jsonl
    sha256=14f0cf69... bytes=106311 records=769 source=port
    scenario=p20.full_playthrough
    covered=boot,title,menu,bar_round,search,result,pause,settings,save,load` rc=0.
  - `check-golden`: `PASS golden=p20.full_playthrough trace_sha256=14f0cf69...
    bytes=106311 records=769` rc=0.
  - `determinism --trace work\a34_p20_run1.jsonl --trace
    work\a34_p20_run2.jsonl`: `PASS determinism runs=2 identical=true
    sha256=14f0cf69... bytes=106311 records=769` rc=0.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --json-out
  reports\evidence\fix12a\agent34\p20_agent47_audit.json` →
  `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions
  conform)` rc=0.
- `python -X utf8 -m unittest tests.parity.test_p20_trace_tool
  tests.parity.test_p20_agent47_scoring_flow_audit
  tests.parity.test_p20_agent31_acceptance
  tests.parity.test_p20_agent9_host_integration
  tests.parity.test_fix12_script_command_spec
  tests.parity.test_fix12_condition_default_probe` → `Ran 145 tests ...
  OK (skipped=1)` rc=0.
- Original-exe cross-check: `python -X utf8
  tools\parity\fix12_script_command_spec.py --exe
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  → `script_checks=81/81 exe_checks=7/7`, `anchors_ok=23/23
  classes_ok=57/57`, `PASS: 81 script checks, 7 exe checks` rc=0
  (`reports/evidence/fix12a/agent34/fix12_script_command_spec.txt`).
- `python -X utf8 work\verify_diff_scope.py` (evidence
  `base_vs_fix_diff.txt`): confirms r15 base-vs-fix line multiset equal
  after seq-column/hash normalization (10 reordered lines, file lines
  364–373), p20 normalized order equal after removing the single moved
  `script_completed`, and p20 summary counter diff only
  `session_trace_hash`.
- `git diff --check` → clean (no whitespace errors).

## Handoff / Next steps

- **Owner a25 (`agent-25/fix12a`) integration:** this helper branch is
  based on `c73d1677`; `agent-25/fix12a` was not pushed on origin at
  delivery time. Integrate this ordering change together with the a28
  abort/fail handler slice (`8d488152`-era) and a9's saved-progress bridge
  (`f8db4ee9`-era), then re-run `cmake --build` + full `ctest`. The
  `on_executed` hook added here is orthogonal to a28's `on_script_aborted`
  replacement; a28 should replace the two `on_script_aborted` lambdas and
  update the abort assertions in
  `fix12_bust_both_draw_coin_flow_deferred` /
  `fix12_bustbartender_result_lifecycle_and_script_choice`.
- **Pins are relative to this base:** r15 `f0f93c9e53e82cc6` (597/153,
  seed 12345 `41104a4641b582a8`) and p20 sha256 `14f0cf69...` (769 records,
  106,311 B, final_tick 2795). Any further merged slice (a28/a9/a30/a20)
  will move these; a20 should do one final regeneration after the merged
  tree lands (`dg_gameplay_session_trace full_round`, `dg_playthrough`,
  `p20_trace_tool golden`, then refresh all pins/audit constants/docs).
- **Historical/stale docs outside this slice:** `docs/parity_playthrough.md`
  still describes the older 762-record / 589-entry golden (`571eb369dfbe3c52`,
  p20 `1f0bf01b...`); it was already stale at `c73d1677` and was not touched
  here. `tests/parity/test_p20_agent21_reference_flow.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` and
  `analysis/parity/p20_agent21_reference_flow_evidence.json` still pin
  `571eb369dfbe3c52`; that test is skipped on this base (needs a `build-p20`
  sibling) and is out of this slice.
- **Original/console evidence remains BLOCKED:** this slice is a host-side
  trace-ordering correction backed by the decoded script command spec and
  original-exe anchors/strings; live original-game capture and PS4 console
  verification are still BLOCKED (no PASS claimed).
- No unresolved C++/Python test failures remain on this branch.

## Round 2 — exact-head verification of owner `91579662` and IsFamOverkill player-busted fix

### Summary (round 2)

Owner `agent-25/fix12a` reached its final claimed head `91579662`
(`reports/tasks/fix12a.md`, board done `128fa456`). I independently reproduced
its claims on a fresh Release build of exact `91579662` and then fixed the one
OPEN F1/F2 reward-wiring mismatch that was still present in that head:
`IsFamOverkill` (`0x144df26b0`) must return false when the live player status
byte `+0x120` is set (player busted); the port hardcoded
`status_obj["byte_0x120"]=0` and evaluated overkill before deriving
`player_busted` in CheerState. This is the finding raised by a16 and
independently confirmed from the original exe by a31 (credited).

Branch state: `agent-34/help-fix12a` = merge of `origin/agent-25/fix12a`
@ `91579662` (tree identical to owner head, merge commit `28c7533f`) + the
fix/test/evidence commit on top. Console/live capture remains BLOCKED
(host-only evidence; no console PASS claimed).

### Findings (round 2)

1. **Exact owner head `91579662` baseline reproduced** (fresh detached
   worktree, MinGW g++ 14.2 Release Ninja build 673/673):
   - `ctest` 205/205 passed, 0 failed, 23.11 s, exit 0
     (`work/a34-fix12a-r2/logs/ctest_91579662.txt`).
   - `dg_gameplay_session_tests` 62/62, `dg_scoring_tests` 17/17.
   - `full_round --seed 20261229`: 598 entries / 153 ticks / hash
     `84d8b725fc947348`; seed 12345: `e8295db5d337a882` (matches owner
     report). `dg_playthrough.exe`: 770 records / 768 body, final_tick 2795,
     sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`.
   - The owner report's other claims (a19 7/7, a28 45/45, a9 26/26, a6 93/93,
     p20 golden, reference flow 818/`e11f4bbe...`) were re-run on the fixed
     tree below; hashes are unchanged because the fix only affects the
     both-bust-with-Fam-excess scenario, which the standard full-round trace
     does not enter (its only bust is BustBartender with the player safe).
2. **OPEN defect confirmed in `91579662`** (a16/a31): original exe
   sha256 `9c657b78...` (151,393,064 B):
   - `IsFamOverkill` `0x144df26b0`: `0x144df273c` `cmp byte ptr [rdx+0x120],0`
     (player status from `[rdi+0xb0]->[rcx+0x340]`); non-zero forces false
     (`0x144df2724..0x144df2765`). Margin from rule `+0xec` default `0xa`.
   - `CalcVictoryCoinReward` `0x144ded2b0`: calls IsFamOverkill at
     `0x144ded350`, only on true calls GetExcessAlcohol `0x144daa4d0`
     (`0x144ded367`) and reads rule `+0xf0` default 5 (`0x144ded378`) for the
     `+5*excess` bonus.
   - Bust tail `0x144daa3a2` sets `mov byte ptr [rsi+0x120], 1`;
     RestartMainGame `0x144df5f36` clears `mov byte ptr [rax+0x120], 0`.
   - Port on `91579662`: `src/gameplay/scoring.cpp`
     `evaluate_victory_coin_reward`/`evaluate_overkill` hardcode
     `byte_0x120=0`; `src/gameplay/main_game_session.cpp` CheerState calls
     `evaluate_overkill` before computing `player_busted` (and
     `evaluate_session_victory_coin` has no busted input).
   - Concrete mismatch: BustBoth (both drink 40 from 8/8 -> player 17/14
     busted, Fam 17/6 busted; Fam excess 11 >= margin 10). Owner head sets
     `overkill_excess=11`, awards `2*34 + 5*11 = 123` coins; original
     IsFamOverkill is false (player byte +0x120=1) so it awards `2*34 = 68`
     — a 55-coin overaward. Existing session test only checked
     `trace_has(..., "BustBoth")` without an amount, so it did not catch it.

### Changes (round 2)

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted`;
  `evaluate_overkill(..., const ScoringHooks& = {}, bool player_busted = false)`.
- `src/gameplay/scoring.cpp`: both `evaluate_victory_coin_reward` and
  `evaluate_overkill` now set `status_obj["byte_0x120"]` to
  `player_busted ? 1 : 0` before calling the recovered `is_fam_overkill`.
- `src/gameplay/main_game_session.cpp`: CheerState derives
  `player_busted`/`fam_busted` first, sets `ctx.last_player_busted`/
  `last_fam_busted` there, passes `player_busted` to `evaluate_overkill`;
  `evaluate_session_victory_coin` sets `input.player_busted =
  ctx.last_player_busted`; StoryScriptRunner `apply_fam_overkill` receives
  `ctx.last_player_busted`.
- `src/event_runtime` (`condition_providers.*`, `event_router.*`) and
  `src/ps4_app/runtime_engine.cpp`: forward `player_busted` into
  `apply_fam_overkill`/`apply_battle_overkill` (trailing default keeps
  existing call sites working); `BCS_ChobiCondition_FamOverkill` is now false
  when the player is busted.
- Tests:
  - `tests/gameplay/test_scoring.cpp`:
    `fix12a_is_fam_overkill_player_busted_gate` (safe 123 vs busted 68;
    `evaluate_overkill(17,6)` true vs `evaluate_overkill(17,6,{},true)` false;
    below-margin false).
  - `tests/gameplay/test_main_game_session_results.cpp`:
    `fix12a_bust_both_player_busted_suppresses_overkill_bonus` (BustBoth
    excess range -> overkill false, `overkill_excess=0`, 68 coins, 5->73;
    control BustBartender with player safe keeps +5*excess bonus);
    `r15_cheer_bust_routing_bartender_and_both` BustBoth block now asserts
    `overkill_excess==0`, `battle_alcohol_score==34`, overkill trace false,
    `victory_coin base=68 coins=68`, `add_coin amount=68 coin=0->68`.
  - `tests/event_runtime/test_event_router.cpp`: `apply_battle_overkill`
    with `player_busted=true` clears `fam_overkill` /
    `BCS_ChobiCondition_FamOverkill`; `false` restores it.
- Evidence: `reports/evidence/fix12a/agent34/round2/` (original-exe disasm
  excerpts, `round2_fix.patch`, ctest/scoring/session/event logs, negative
  control log, audit outputs, `summary.md`).

### Verification (round 2)

All on the post-fix tree (owner `91579662` + fix), Release Ninja build
`C:\dgps4-a34\work\build-a34-fix12a-r2` (MinGW g++ 14.2):

- Build OK; `ctest` **205/205 passed, 0 failed** (14.32 s).
- `dg_scoring_tests` **18/18**; `dg_gameplay_session_tests` **63/63**;
  `dg_event_runtime_tests` **96/96** (0 failed);
  `dg_fix12_agent51_overkill_bridge_tests` PASS.
- Traces/pins unchanged (no pin refresh needed): `full_round` seed 20261229
  598/153/`84d8b725fc947348`; seed 12345 `e8295db5d337a882`; p20 playthrough
  770/768/2795/`a079ce1b...`; p20 validate PASS; check-golden PASS; pin
  consistency audit **40 checked, 0 stale/missing**.
- Audits on post-fix tree: a6 coin-flow order 93/93; a28 abort callback PASS
  (45/45); a56 restart audit 26/26 with `--exe`; a9 save/load audit 26/26;
  a19 result-command audit PASS 7 checks (trace hash `84d8b725fc947348`);
  p20 a47 scoring-flow 79/79 PASS; a53 polarity 36/36; a52 polarity+bridge
  42/42; script command spec 81/81 + 7/7 exe; condition probe 11/11 + 7/7
  exe; a57 overkill branch PASS. (`fix12_agent57_overkill_exe_audit.py` could
  not run here: `ModuleNotFoundError: capstone`; the same anchors were
  verified directly with `llvm-objdump` dumps in `round2/`.)
- **Negative control:** reverting only the Cheer/reward wiring hunks while
  keeping the scoring API/tests makes `dg_gameplay_session_tests` fail with
  `overkill_excess == 0 (got 11 vs 0)` and `coin() == 68 (got 123 vs 68)` /
  `73 (got 128 vs 73)` in `r15_cheer_bust_routing_bartender_and_both` and
  `fix12a_bust_both_player_busted_suppresses_overkill_bonus` (6 failed checks
  each); restoring the hunks returns 63/63.
- Host-only limitation: PS4 console / live original capture not run
  (BLOCKED); no console PASS claimed.

### Handoff / Next steps (round 2)

- @agent-25 @agent-20: cherry-pick the fix commit on top of `91579662`
  (or merge `agent-34/help-fix12a`); it is trace/pin-neutral (pin audit 40/0
  stale, all 205 ctest targets green), so no pin refresh is required if no
  other trace-affecting slice lands with it.
- Residual non-blockers already noted by peers: a29/a33 pin-registry gap for
  a9 bridge constants (not a `91579662` defect — pin audit 40/0 here); a31's
  note that `fix12a_agent28_abort_callback_audit.py` will need to accept the
  6-arg GameOver call after fix12b merges (`e3bfee98`). Console/live capture
  remains BLOCKED.
