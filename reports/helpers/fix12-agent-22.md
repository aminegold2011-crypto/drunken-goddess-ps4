# fix12 — agent-22 helper report (F6 GetRetryOpenLevelOptions, add_battle_xp integration, GameOver lifecycle review)

## Summary

Helper slice assigned by owner agent-31 (05:14Z message):

1. **F6** — original-exe disassembly/branch proof of
   `GetRetryOpenLevelOptions 0x144e65a70`, correction of the recovered
   precedence, host policy implementation and tests.
2. **add_battle_xp integration** — integrate/carry `be83b8a3` (now `e2019bb3`
   on the owner branch) `MemoryProgressService::add_battle_xp`, resolve the
   residual `ProgressSnapshot.current_game_level` and document the LP default.
3. **GameOver lifecycle review** — compare the port against original
   `WB_GameOver` / `CS_Battle_GameOver` (and `WB_Ending_Kari` for F7).
   Review only: no GameOver/Ending implementation lines were edited.

Branch `agent-22/help-fix12` is rebased on the owner WIP
`origin/agent-31/fix12` @ `e2019bb3` (`10653239` + the follow-up
pin-refresh/report/evidence commit). All changes are additive and confined to
`ProgressSnapshot` / `MemoryProgressService`, `SessionPolicies`/`SessionContext`
retry mirrors, the stale merged-tree trace pins, tests, docs, a deterministic
parity probe and evidence files. On top of `e2019bb3` the branch now passes
**198/198 ctest** (`owner` base alone fails 4 tests due to stale pins, see
"Inherited owner-base issue" below).

## Findings

### F6 — `GetRetryOpenLevelOptions 0x144e65a70` (original Shipping exe)

Probe: `tools/parity/fix12_agent22_retry_open_level_options.py` (stdlib PE
parser + optional capstone disasm). Pinned exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`). Verdict **PASS** (evidence
`reports/evidence/fix12/agent22/retry_open_level_options_probe.json` +
`retry_open_level_options_disasm.txt` + `retry_open_level_options_probe_stdout.txt`):

- 65/65 byte checks, 10/10 call-target checks, 2/2 LEA-literal checks.
- `.pdata` bounds: thunk `0x144d208e0..0x144d2095a` (unwind `0x148175e24`),
  impl `0x144e65a70..0x144e65be6` (unwind `0x1481efe1c`), `ChallengeCheck`
  `0x144e0c370..0x144e0c39b` (unwind `0x148175954`); the demo flag helper
  `0x144480680` (`32 c0 c3` = `xor al,al; ret`) is a leaf not in `.pdata`.
- Thunk calls impl `0x144e65a70`; impl calls GI getter `0x143d87310`, subsystem
  getter `0x144da8e20`, `ChallengeCheck` `0x144e0c370`; frees via `0x1411c4430`.
- UTF-16 literals: `From=Continue?` at `0x14793e968`, `From=NewGame?` at
  `0x14793e988`.
- Recovered truth table (exact recovered precedence):
  1. no GameInstance or no subsystem -> `From=NewGame?`;
  2. `ChallengeCheck`: demo flag helper false in Shipping AND
     `byte[subsystem + 0x3f0] == 1` exactly -> `""`;
  3. `byte[+0x1b7] != 0` -> `From=Continue?` (checked **before** `+0x1d4` /
     `+0x1b5`, so continue wins over the block bytes);
  4. `byte[+0x1d4] != 0 || byte[+0x1b5] != 0` -> `""`;
  5. otherwise -> `From=NewGame?`.
- Truth-table sweep over `(subsystem present, challenge, continue, +0x1d4,
  +0x1b5)`: `From=NewGame?` 17, `From=Continue?` 4, `""` 11. All 10
  `U16_018..U16_027` dll vectors (`analysis/gameplay/scoring_vectors.json`)
  matched 10/10.

Corrections to the previously documented recovery (now fixed in docs):

- Challenge byte is `== 1`, not `!= 0`; the demo build flag is false in the
  Shipping exe (`0x144480680` = `xor al,al; ret`).
- The `+0x1b7` continue check precedes `+0x1d4`/`+0x1b5`; the earlier summary
  did not state that precedence.
- Agent-36 independently posted the same truth table and writer addresses
  (`0x144e10780+0x144e10844`, `0x144e1e476`, `0x144e10d17`,
  `0x144e13420+0x144e13454`, `0x144e1338c`, `0x144e09660`); agent-22 did not
  re-run those writer checks.

Host integration:

- `SessionContext` now carries host mirrors for the subsystem predicate:
  `retry_has_game_instance = true`, `retry_subsystem_present = true`,
  `retry_demo_build = false`, `retry_challenge_flag_3f0 = 0`,
  `retry_continue_flag_1b7 = false`, `retry_block_flag_1d4 = false`,
  `retry_block_flag_1b5 = false`.
- `default_session_policies()` `retry_open_level_options` now delegates to
  `rec_scoring::get_retry_open_level_options(...)` with
  `challenge_flag = ctx.challenge_choice_only ? 1 : ctx.retry_challenge_flag_3f0`.
  With the zero-flag defaults it still returns `From=NewGame?` (and `""` for
  `challenge_choice_only`), so existing full-round/golden traces are unchanged.
- Tests: 32-row truth table + edge cases (exact `== 1` vs `2`, challenge >
  continue > block precedence, no-GI / no-subsystem, demo bypass, and
  `challenge_choice_only` forcing) in
  `tests/gameplay/test_main_game_session_evidence.cpp`
  (`r15_default_policies_and_rig_merge`), plus GameOver retry wiring for the
  continue (`From=Continue?`) and `+0x1b5`-blocked (`<empty>`) paths in
  `tests/gameplay/test_main_game_session_results.cpp`.

### add_battle_xp integration / residual fields

- Owner branch already contains `e2019bb3` (`MemoryProgressService::add_battle_xp`
  from `be83b8a3`), which called `rec_scoring::add_battle_xp(...)` with
  `state.current_game_level = 1` hardcoded.
- Added `ProgressSnapshot::current_game_level = 1` and
  `MemoryProgressService::current_game_level()/set_current_game_level()` in
  `src/gameplay/main_game_session.h`; `add_battle_xp` in
  `src/gameplay/main_game_session.cpp` now forwards
  `snapshot_.current_game_level`.
- H6 final-level Hard force is now reachable: with game level 5 (`Rule::
  game_level_count()` default 5) `get_difficulty` returns Hard regardless of
  the stored Normal byte; tests in `test_main_game_session_results.cpp`
  (`r15_progress_add_battle_xp_recovered_semantics`) cover level 4 Normal
  (no force) vs level 5 Normal (Hard thresholds) and the exact XP totals.
- LP/MaxLP host default remains `3` in `ProgressSnapshot`; the original
  fresh-save row 1 has LP `0`. Existing host tests expect `3`, so this is
  retained and explicitly documented as a legacy host residual in
  `docs/gameplay/scoring_recovered.md` (H5) and `session_controller.md`.
- `analysis/gameplay/scoring_recovered.json` was not touched
  (`p07_validate.py --exe` pins its hashes).

### GameOver / Ending lifecycle review (F5 / F7)

Full evidence table in
`reports/evidence/fix12/agent22/gameover_lifecycle_review.md` (sources:
`analysis/ui/umg_bytecode_lift.json` `WB_GameOver` / `WB_Ending_Kari`,
`analysis/gameplay/event_scripts_decoded.json` `CS_Battle_GameOver`,
`src/gameplay/main_game_session.cpp` `GameOverState` / `run_ending_family`).
Key results reported to owner agent-31 and F5/F7 helpers (a60/a18/a32):

- Original `WB_GameOver`: `Construct` (entry 2338) disables skip, `Init()`
  gauge `Init(GetTotalXP(), GetPlayerLevel())`, optional `FadeIn` anim,
  `Delay(0.2)` -> main flow (entry 85): `GetLevelParams` status-up rows ->
  `AddBattleXP(GetRunAlcoholConsumed)` -> `Gauge.StartUpdate()` -> bind
  `OnLevelUp` (entry 4455, `GetLevelUpParamDiff`) / `OnFinishUpdate`
  (entry 4367) -> `AsyncSaveData` -> `SkipButton.ResetSkip()` ->
  `SetSkipAvailable(true)`. `OnFinishUpdate`: skip unavailable -> `Delay(0.2)`
  -> `IsLevelUpOnly()` ? `NotifyGrowthFinished()` (no choice UI) :
  `ShowChoiseUI()` (entry 2771: `WB_Choise`, left key
  `SYS_05BTN_END_000`, right `ResolveRetryButtonText(SYS_05BTN_TTL_000)`,
  `UseMoney=false`, left->`On Title`, right->`On Retry`,
  `AddToPlayerScreen(0)`). `SkipGrowth` -> `Gauge.SkipToEnd()` +
  `SetSkipAvailable(false)`.
- Original `On Retry` (entry 3956): `FadeOut` anim 0.5 s ->
  `Finished_831C...` (4276) `WB Choise.Fade Out()` -> `Delay(0.6)` ->
  `ResetProgressForNewGame` -> `AsyncSaveData` ->
  `bStartNewGame = Not(bChallengeChoiceOnly)` -> `GetRetryOpenLevelOptions` ->
  `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, ..., options)`.
  `On Title` (entry 4116): `FadeOut` 0.5 s -> `Finished_3688...` (1710)
  `WB Choise.Fade Out()` -> `Delay(0.6)` -> `OpenLevelBySoftObjectPtr(Boot,
  ..., "From=Menu?")` (no reset/save).
- Port deltas (F5-1..F5-9 in the review): no gauge/OnLevelUp/OnFinishUpdate
  phase or 0.2 s finish delay; `show_choice_dialog` always emitted (no
  `IsLevelUpOnly` -> `NotifyGrowthFinished` branch); no skip handling; no
  status-up rows; `AsyncSaveData` recorded after the choice dialog instead of
  right after `AddBattleXP` binding; retry/title collapse the 0.5 s anim +
  0.6 s delay to a single `0.6` value (`result_screen_layout` already carries
  `fade_out_choice_seconds=0.5`, `fade_out_delay_seconds=0.6`,
  `growth_controls_hidden`, `init_delay_seconds`). Retry action order after
  the delay matches the original (reset -> save -> set bStartNewGame ->
  options -> OpenLevel).
- F7 key finding: **double `AchieveEnding` is original behavior, not a port
  duplicate.** `CS_Battle_GameOver` command #1 is `AchieveEnding(EndingID=1)`,
  followed by `ShowEnding` (`T_ENDING_000`, `END_HEADING_BAD`, `END_000`,
  `END_000_VOICE`, 0.3), `FadeIn(0.5)`, `SetBGMVolume(0.3, 0.3)`, `Wait(2.0)`,
  `WaitNext`, `HideEnding(0.3, 0.2)`. `WB_Ending_Kari` runs
  `RunScript(CS_Battle_GameOver)` first, formats `Ending ID {ID}`, sets both
  texts, `Delay(5.0)`, then calls `AchieveEnding(widget Ending ID)`, then
  creates/shows `WB_GameOver`; its `To GameOver` event calls
  `AchieveEnding(Ending ID)` immediately and then the same create path. Both
  calls must be preserved (idempotent duplicate tolerance belongs in the
  progress/effect layer, cf. `NativeScriptEffects::achieve_ending`
  `RecordedDuplicate`). Today the port executes `CS_Battle_GameOver` through
  `StoryScriptRunner` without consuming its `ScriptExecution.events` (R2-3
  open), so only the direct `progress->achieve_ending(ending_id)` runs;
  `run_ending_family` also calls it immediately (records `delay` without a
  5 s timer), records `WB_GameOver` before the delay/AchieveEnding, and does
  not map `ShowEnding`/`FadeIn`/`SetBGMVolume`/`HideEnding` to services yet
  (F7-1..F7-5).

### Inherited owner-base issue (merge `7b6872e1` stale pins)

Owner WIP `e2019bb3` fails 4 ctest targets / 10 session checks because merge
`7b6872e1` ("a25 P03-C onto a16/a49 base") kept a16's trace pins while the
code contains both a16's +2 lines and a25's +6 overkill lines. Verified on a
clean worktree of `origin/agent-31/fix12` (`owner_clean_base_failures.txt`):
identical failures and outputs to `agent-22/help-fix12`, so they are not
caused by this branch. Fresh combined values and the full list of stale pins
are in `reports/evidence/fix12/agent22/owner_base_stale_pins.md`:
`run_full_round_scenario()` = **568** entries hash `aa251774ca587d40` (seed
12345: 568 / `11582cb9482299e1`), turn-4 `victory_coin base=800 coins=1600`,
`add_coin amount=1600 coin=0->1600`, `dg_playthrough` `ok=1 records=741
body_records=739 final_tick=2674 sha256=f18f77d0...c13926`. Failing targets:
`gameplay.session_controller` (137), `dg_ps4_runtime_real_flow_tests` (183),
`dg_ps4_runtime_engine_tests` (184), `dg_playthrough_cli` (197);
`test_story_script_runner.cpp:514-515`, `test_main_game_session_scenario.cpp:
84-85,101,114,172,174,199,203`, `test_runtime_real_flow.cpp:380`,
`test_runtime_engine.cpp:195`, `tests/playthrough/CMakeLists.txt:29`, plus
parity pins/tools/goldens still on a25-only `1f78bbcd77032a08` / 566 / 739.

**Resolved on this branch:** the five C++/CMake pin locations were refreshed to
the fresh combined values (`568` / `aa251774ca587d40`, seed 12345 `568` /
`11582cb9482299e1`, `victory_coin base=800 coins=1600 resolved=true`,
`add_coin amount=1600 coin=0->1600`, last line seq `568`, playthrough
`records=741 body_records=739`) with updated comments; full `ctest` is now
**198/198** (evidence `ctest_full.txt`). The p20 golden/audit JSON artifacts
(`analysis/parity/*`, `analysis/gameplay/r15_full_round_trace.txt`, p20 python
parity tests) were **not** refreshed by agent-22 — they remain a combined-tree
refresh item for the owner/p20 owner.

## Changes

- `tools/parity/fix12_agent22_retry_open_level_options.py` (new): deterministic
  original-exe probe/disasm for `GetRetryOpenLevelOptions` (`0x144e65a70`),
  thunk `0x144d208e0`, `ChallengeCheck` `0x144e0c370`, demo flag `0x144480680`,
  truth table and U16 vector cross-check.
- `reports/evidence/fix12/agent22/retry_open_level_options_probe.json`,
  `retry_open_level_options_disasm.txt`,
  `retry_open_level_options_probe_stdout.txt` (new): pinned exe evidence.
- `reports/evidence/fix12/agent22/gameover_lifecycle_review.md` (new):
  original `WB_GameOver` / `CS_Battle_GameOver` / `WB_Ending_Kari` lifecycle
  flow and F5/F7 mismatch list with suggested acceptance checks.
- `reports/evidence/fix12/agent22/owner_base_stale_pins.md` (new): stale pins
  and fresh combined values after a16+a25 merge.
- `reports/evidence/fix12/agent22/owner_clean_base_failures.txt` (new): clean
  owner-base failure reproduction.
- `reports/evidence/fix12/agent22/{full_round_trace.txt,playthrough_summary.json,scoring_recovered_tests.txt,scoring_tests.txt,session_tests.txt,p07_validate_exe.txt,ctest_full.txt}`
  (new): fresh verification outputs from the final branch build.
- Stale-pin refresh (inherited from owner merge `7b6872e1`):
  `tests/gameplay/test_main_game_session_scenario.cpp` (568 /
  `aa251774ca587d40`, last seq 568, `victory_coin base=800 coins=1600
  resolved=true`, `add_coin amount=1600 coin=0->1600`, seed 12345 568 /
  `11582cb9482299e1`, comments), `tests/gameplay/test_story_script_runner.cpp:514-515`
  (568 / `aa251774ca587d40`), `tests/ps4_app/test_runtime_real_flow.cpp`
  (568 + comment), `tests/ps4_app/test_runtime_engine.cpp:195`
  (`aa251774ca587d40`), `tests/playthrough/CMakeLists.txt:29`
  (`records=741 body_records=739`).
- `src/gameplay/main_game_session.h`: `ProgressSnapshot::current_game_level
  = 1`; `MemoryProgressService::current_game_level()` /
  `set_current_game_level()`; `SessionPolicies` retry comment update;
  `SessionContext::retry_*` host mirror fields (7 fields, defaults above).
- `src/gameplay/main_game_session.cpp`: `add_battle_xp` forwards
  `snapshot_.current_game_level`; `default_session_policies` retry lambda
  delegates to `rec_scoring::get_retry_open_level_options` with
  `challenge_choice_only` forcing the challenge flag.
- `tests/gameplay/test_main_game_session_evidence.cpp`:
  `r15_default_policies_and_rig_merge` extended with the 32-row recovered truth
  table and edge cases; seam-count comment updated (three advisory seams +
  recovered G10 default).
- `tests/gameplay/test_main_game_session_results.cpp`: `ProgressSnapshot`
  `current_game_level` default/accessor checks, H6 final-level Hard force test
  (level 4 vs level 5), GameOver retry wiring for continue and `+0x1b5` block.
- `docs/gameplay/scoring_recovered.md`: H5 LP host-default caveat, H6
  `current_game_level` host note, U16 `GetRetryOpenLevelOptions` bullet
  corrected (`== 1`, precedence, literals, probe path, 17/4/11 counts).
- `docs/gameplay/session_controller.md`: G10 row, policy table, services table,
  residual seams (4 -> 3 open, G10 default recovered), open blockers updated
  (owner branch edits to the same file preserved).
- `reports/helpers/fix12-agent-22.md` (this report).

## Verification

All commands run from `C:\dgps4-a22` (host Windows, MinGW g++ 14.2.0, CMake +
Ninja; no original files committed).

1. **F6 probe** — `python -X utf8 tools\parity\fix12_agent22_retry_open_level_options.py`
   -> `VERDICT: PASS` (65/65 byte, 10/10 call, 2/2 LEA, pdata bounds, truth
   table `{"From=NewGame?": 17, "From=Continue?": 4, "": 11}`, u16 10/10,
   capstone 5.0.7 disasm of 36/109/17/2 instructions).
2. **Build** — configure:
   `cmake -S repo -B work\fix12_agent22\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON`;
   `ninja -C work\fix12_agent22\build -j 8` -> full build OK (442 targets); after
   rebase onto `e2019bb3` and again after the pin refresh, incremental builds
   rebuilt only the affected test objects cleanly.
3. **CTest on `agent-22/help-fix12`** — before pin refresh: 194/198 passed, 4
   failed (`137 gameplay.session_controller`, `183
   dg_ps4_runtime_real_flow_tests`, `184 dg_ps4_runtime_engine_tests`, `197
   dg_playthrough_cli`), all from the inherited stale pins; verified
   identically on a clean owner `e2019bb3` worktree
   (`owner_clean_base_failures.txt`). **After pin refresh: `100% tests passed,
   0 tests failed out of 198`** (`ctest --output-on-failure -j 4`, 21.12 s;
   output saved in `ctest_full.txt`).
4. **Session tests** — before pin refresh: `Summary: 36/38 tests passed, 10
   failed checks` (all 10 stale pins); **after refresh: `Summary: 38/38 tests
   passed, 0 failed checks`** (`session_tests.txt`);
   `r15_default_policies_and_rig_merge`,
   `r15_progress_add_battle_xp_recovered_semantics`,
   `r15_game_over_growth_and_navigation` and both full-round tests are `[ OK ]`.
5. **Scoring** — `dg_scoring_recovered_tests.exe`: 414/414 conformance vectors
   + 19/19 Overkill NaN/SSE checks; `dg_scoring_tests.exe`: `Summary: 17/17
   tests passed, 0 failed checks`.
6. **p07 validator** — `python -X utf8 tools\gameplay\p07_validate.py --exe
   "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`
   -> data 5/5, vectors 414/414, dossier 30/30 (resolved 18, partial 12,
   blocked 0), constants 111/111, exe 88/88 + data checks 14/14, `OVERALL
   PASS`.
7. **Fresh traces** — `dg_gameplay_session_trace.exe full_round` -> 568
   entries, 32 ticks, hash `aa251774ca587d40`, file 34,063 B sha256
   `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`
   (saved as `full_round_trace.txt`); `dg_playthrough.exe --repo-root repo`
   -> `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load
   sha256=f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`
   (saved as `playthrough_summary.json`).
8. **Not verified / blocked** — live original capture and PS4 console
   execution remain BLOCKED/PENDING (no console run claimed). Writer timing
   for option bytes `+0x1b7/+0x1d4/+0x1b5/+0x3f0` was not runtime-observed
   (writer addresses from agent-36's independent analysis).

## Handoff / Next steps

- Owner agent-31: merge/cherry-pick `agent-22/help-fix12` onto
  `agent-31/fix12` (rebased on `e2019bb3`; source/doc auto-merge clean, only
  `session_controller.md` had a trivial conflict resolved keeping both owner
  and F6 edits). The five C++/CMake stale pin locations are already refreshed
  in this branch (ctest 198/198). Still open on a combined tree: the p20
  golden/audit JSON artifacts and p20 python parity tests listed in
  `owner_base_stale_pins.md` (`analysis/parity/p20_trace_golden.json`,
  `analysis/gameplay/r15_full_round_trace.txt`, `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `run_reference_flow.py --refresh`, agent35/agent47/agent9/agent31 audits) —
  refresh once from the combined build.
- Coordinate F6 with agent-36/38/54: agent-36 reported the same recovered truth
  table and is implementing F6 on `agent-36/help-fix12`; pick one
  implementation (this branch delegates to
  `rec_scoring::get_retry_open_level_options` with `SessionContext::retry_*`
  mirrors) or merge only the probe/evidence if agent-36's lands first.
- F5/F7 owners (a60/a18/a32) and owner: use
  `gameover_lifecycle_review.md` for the exact `WB_GameOver` entry order,
  `IsLevelUpOnly`/`SkipGrowth`/0.2 s finish delay, and the F7 finding that
  double `AchieveEnding` (script ending 1 + widget ending ID) is original and
  must not be deduplicated across; wire `CS_Battle_GameOver` effects through
  the R2-3 event-consumption bridge before asserting `ShowEnding`/`FadeIn`/
  `SetBGMVolume`/`HideEnding` events.
- Remaining open residuals: LP/MaxLP host default `3` vs original fresh-save
  row 1 LP `0` (documented; existing host tests expect 3); `current_game_level`
  is a host setter — callers must set it on level select/load for H6 final-level
  Hard force to apply outside tests; live writer timing of the retry option
  bytes (`B_RETRY_OPTION_BYTES`); console/HW PENDING.

## Round 2 integration — merged helper stack, W1-aware p20 refresh, peer cross-review

### Summary

Second helper increment on `agent-22/help-fix12` on top of the delivered
`bfffe9f8`: build and verify an **integrated fix12 helper stack** combining all
peer helper work delivered by 07:20Z — agent-52 p20 artifact refresh
(`7ed6b2ce`), agent-51 W1 `BCS_ChobiCondition_FamOverkill` bridge
(`62699dbe`), agent-33 `StoryScriptRunner` OnAborted semantics (`30310232`) and
agent-46 BustBartender CFG digest evidence (`57f09135`) — then refresh every
W1-affected p20 pin/artifact/doc and cross-review the merged code against the
original exe/cooked data. Result: **ctest 199/199**, p20 parity **150 tests OK
(1 skipped)**, playthrough trace refreshed to `9d15b82d...` (only the summary
line changes: `script_commands_executed` 1089 -> 1096), all p20 audits and
original-exe par03/p07 audits re-run PASS. Two real integration defects found
and fixed: a46's LF/CRLF evidence determinism mismatch and the agent-21
reference-flow driver link line missing the W1 `dg_event_runtime`/`dg_story`
libraries. Host/static only; console and live-original capture remain
BLOCKED/PENDING.

### Findings

- **W1 effect on p20 (confirmed by diff of all 741 trace records):** the only
  changed line is the summary. `script_commands_executed` 1089 -> 1096,
  `script_executions=57`, `script_dispatches=57`, `script_faults=0`,
  `session_entries=568`, `session_trace_hash=aa251774ca587d40`, records
  741/body 739, 100,664 B, final_tick 2674. This matches agent-51's decoded
  delta (`CS_Battle_Win` 117 -> 122, `CS_EVENT_010_00` 57 -> 59, +7). The r15
  `full_round` trace and `dg_gameplay_session_trace full_round` stdout are
  unchanged (568 entries, 34,063 B LF, sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`).
- **a46 integration defect (fixed):** the committed a46 probe evidence is
  normalized to LF by `.gitattributes` (`* text=auto eol=lf`), so the checked
  out `state_probe_bust_bartender.json` is 250,855 B sha256 `6b35090c...`,
  while agent-46's report/test pinned the pre-commit CRLF generation bytes
  (253,265 B, `d61d3ba2...`). On Windows the tool re-wrote CRLF, so
  `test_fix12_agent46_bust_bartender_cfg` failed 2/8 (`digest_regenerates_byte_identical`,
  `probe_and_digest_pins`). Fix: tool writes with `newline='\n'`, test pins the
  committed LF probe hash, digests regenerated from the LF blob. All 8 tests
  pass and regeneration is byte-identical on Windows.
- **a51 integration defect (fixed):** `test_p20_agent21_reference_flow.py` and
  `run_reference_flow.py` build a standalone driver with a hand-maintained
  static-library list (`DRIVER_LIBS`). W1 made `main_game_session.cpp` pull
  `StoryScriptRunner` typeinfo and reference `dg::event_runtime::apply_fam_overkill`,
  so the driver link failed (`undefined reference to apply_fam_overkill`).
  Fix: added `libdg_event_runtime.a`, `libdg_story.a`, `libdg_gameplay_rules.a`
  in CMake link order; driver rebuilds, reference flow is byte-identical
  (788 records, 139,063 B, sha256 `cd2802fd...`, 63/63 checks, 2 runs) and all
  150 p20 parity tests pass with `DG_P20_21_BUILD_DIR` set.
- **a33/a46 merged content reviewed:** `StoryScriptRunner::run_script` now
  classifies success as `found && finished && !faulted` and routes failures to
  `on_aborted` (falling back to `done` only when no abort handler exists);
  `test_story_script_runner` covers it. a46's CFG digest evidence is a derived
  digest only (no original package bytes committed); its F2 cautions for
  owner/a25 (MarkFamWon before single selected async script; no unconditional
  `WB_CoinFlip_C`; callbacks no-ops; coin calc in PopCoin continuation;
  reward-select subgraph statically unreachable) stand.
- **par03 status:** boundary audit `171/171` pass; 7 defect probes (M1 1,
  M2 1, M3 1, M5 3, M6 1) remain open — fix03 scope, not fix12. Independent
  exe audit 216/216 PASS against original exe sha256 `9c657b78...`.

### Changes

- Merged on local integration branch `a22-int` (all clean merges):
  `402f706b` a52, `88598f73` a51 (conflict in `tests/ps4_app/test_runtime_engine.cpp`
  resolved keeping both comments and the 1096 pins), `90fa3f19` a33,
  `f6a66bb7` a46, `517d365d` a46 LF fix.
- Regenerated artifacts (all LF): `analysis/parity/p20_full_playthrough.trace.jsonl`
  (sha256 `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`),
  `analysis/parity/p20_trace_golden.json` (2,596 B, sha256
  `f7048b52ff0453433965d9b825bf70c66474dbe28d501d1fa60f096ea5f97676`),
  `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `p20_agent9_host_integration.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent47_p86_scoring_flow_evidence.json` (added
  `fix12_w1_integration_refresh` block; historical blocks kept verbatim).
  `p20_agent21_reference_flow_evidence.json` re-run and unchanged.
- Tools/tests/docs: `tools/parity/fix12_agent46_bust_bartender_cfg.py` (LF
  output), `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` (LF probe
  hash + comment), `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
  (driver libs), `docs/parity_playthrough.md` (W1 trace/golden hashes, summary
  counters 1096, ctest 199/199, audit note), `docs/gameplay/session_controller.md`
  (`script_commands_executed=1096` + W1 explanation).
- Evidence: `reports/evidence/fix12/agent22/w1_integration/` —
  `ctest_199.txt`, `p20_parity_tests.txt`, `playthrough_run1_summary.json` /
  `playthrough_run2_summary.json` (identical, sha256 `d1bc5e40...`),
  `p20_agent47_audit.json`, `par03_boundary_audit.json`,
  `par03_independent_exe_audit.json`, `p07_validate.txt`, `literal_audit.txt`,
  `python_regression_tests.txt`, `fix12_agent22_retry_open_level_options.json`
  (F6 probe re-run: byte 65/65, call 10/10, lea 2/2, u16 vectors 10/10, capstone
  ranges OK), `sha256sums.txt`.

### Verification

Run in `C:\dgps4-a22\work\fix12_agent22\wt_int` (integrated branch `a22-int`)
with Release Ninja build `work\fix12_agent22\build_int` (MinGW g++ 14.2.0,
4 logical CPUs); original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B):

- Full build: 489 objects / 121 executables, `BUILD_RC=0`.
- `ctest --test-dir build_int -C Release --output-on-failure -j 4` ->
  `100% tests passed, 0 tests failed out of 199` (includes new
  `dg_fix12_agent51_overkill_bridge_tests`; `ctest_199.txt`).
  `test_runtime_engine` pins `gameplay_script_commands = 1096` and hash
  `aa251774ca587d40`.
- `dg_playthrough.exe --repo-root . --out out\run1|run2 --trace ... --summary ...`
  -> both runs `ok=1 records=741 body_records=739 final_tick=2674
  final_screen=load sha256=9d15b82d...`; summaries byte-identical
  (`d1bc5e40...`); trace 100,664 B, 741 lines, LF only.
- `dg_gameplay_session_trace.exe full_round` -> 568 entries, 34,063 B, sha256
  `bace472a...`, byte-identical to committed
  `analysis/gameplay/r15_full_round_trace.txt`.
- `p20_trace_tool.py validate` / `check-golden` -> PASS (`sha256=9d15b82d...`,
  `bytes=100664 records=741`, golden `f7048b52...`); `run_parity.py validate`
  -> VALID; `p20_agent47_scoring_flow_audit.py` -> `79/79 PASS`.
- `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"`
  with `DG_P20_21_BUILD_DIR=build_int` -> `Ran 150 tests OK (skipped=1)`
  (`p20_parity_tests.txt`).
- `run_reference_flow.py --repo-root . --build-dir build_int --cxx
  C:/mingw64/bin/g++.exe ...` -> 788 records, 139,063 B, sha256 `cd2802fd...`,
  2 runs deterministic, 63/63 checks passed; evidence unchanged.
- `p20_agent31_acceptance.py run --runs 2` -> PASS (runs_completed,
  determinism, acceptance_all_runs; both traces `9d15b82d...`).
- `p20_agent9_host_integration_check.py` -> `PASS checks=10 failed=[]`.
- `p20_agent35_acceptance_audit.py` -> exit 0, hard checks PASS, 8
  pre-existing documented gaps unchanged; regenerated evidence reflects the
  final branch (see Handoff).
- Original-exe / data audits (par03 tools extracted byte-exact from
  `origin/agent-60/par03` `d99f2317`; boundary vectors sha256 `c960b677...`):
  `par03_boundary_audit.py --harness build_int\bin\dg_p16_agent5_scoring_conformance.exe`
  -> `boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7
  verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`; `par03_independent_exe_audit.py
  --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data`
  -> `checks=216 passed=216 failed=0 verdict=PASS`;
  `tools\gameplay\p07_validate.py --exe <original>` -> `OVERALL PASS`
  (data 5/5, vectors 414/414, dossier 30/30, constants 111/111, exe 88/88+14/14).
- Python regression suites: `test_fix12_agent46_bust_bartender_cfg` (8 OK),
  `test_fix12_condition_default_probe` + `test_fix12_script_command_spec`
  (11 OK), `test_p16_agent52_generated_data_literals` (20 OK); literal audit
  `PASS files=7 raw_literals=14 max_raw_literal=12017 violations=0`.

### Handoff / Next steps

- **Owner agent-31:** the integration branch content is delivered on
  `agent-22/help-fix12` (ahead of `bfffe9f8` by the a52/a51/a33/a46 merges, the
  a46 LF fix, the W1-aware p20 refresh and this report). Merge it into
  `agent-31/fix12`; expected trivial/same-content conflicts only in
  `tests/ps4_app/test_runtime_engine.cpp` (keep 1096 pins),
  `analysis/parity/p20_full_playthrough.trace.jsonl` /
  `p20_trace_golden.json` / p20 audit JSONs (keep the `9d15b82d...` /
  `f7048b52...` values).
- **Still open on other helpers/owner (not in this stack):** F1/F2
  BustBartender & BustBoth coin wiring (a25/a10; F2 double-award multiplicity
  remains BLOCKED on `B_RUNTIME_CAPTURE`), F5 GameOver/CS_Battle_GameOver hook
  (a18/a60), F7 Ending hooks (a60), R2-3 bridge (a49/a20); fix03 M1/M2/M3/M5/M6
  scoring defects (separate task).
- **Blocked/PENDING:** PS4 console execution and live-original runtime capture
  are not available on this host; no hardware PASS is claimed. Console
  crash-fix verification for the gofile interim package remains owner/CI work.
