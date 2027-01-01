# fix12 — agent-30 helper: original-Kismet cross-review of F1/F2 and merged-tree verification

## Summary

Cross-reviewed agent-25's F1+F2 deliverable (`origin/agent-25/help-fix12 @ 0bec5b2a`)
merged onto the agent-57 W1 tree (`f4875e14`), against agent-46's original
`GA_MainGameState_BustBartender` CFG digest (`origin/agent-46/help-fix12`,
`reports/evidence/fix12/agent-46/bust_bartender_cfg_digest.md`, probe sha256
`d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`) and the
original live snapshot `analysis/rev/snapshots/bar_round.jsonl`. The review found
four concrete mismatches in a25's F1/F2 result flow and fixed them in
`src/gameplay` with targeted tests; all pins, traces and the p20 golden were
refreshed from real runs on the merged tree.

Branch: `agent-30/help-fix12`, base `f4875e14` + merge of
`origin/agent-25/help-fix12` (`0bec5b2a`) = `ce23d7c2`, plus the fixes and this
report in the follow-up commit.

Final observed state: build exit 0, ctest **199/199 passed**, session tests
**40/40**, scoring tests **17/17**, full round **576 entries, 32 ticks, hash
`b4a8abc94d70b79f`**, p20 playthrough **747 records, sha256
`5e5e5c5696eec9be34021edde4975902066298ca703f30ccd5f9557e454eba7f`**, p20
scoring audit **79/79 PASS**, p20 acceptance audit **PASS**.

## Findings

All source references below are the original Blueprint ubergraph statement
offsets from agent-46's digest (confirmed exe/asset evidence, not port guesses).

1. **Default BustBartender path creates no `WB_CoinFlip` (confirmed, fixed).**
   `K2_ActivateAbility @6087` tests `bIsRecoverCoinFlip` (BoolProperty on
   `BCS_MainGameSubsystem`, observed false in the original live snapshot):
   `ifnot bIsRecoverCoinFlip -> @6168` localcall `Bust` -> `@4319` ->
   `MarkFamWon @4349` -> `SwitchValue @4546` selects exactly one script
   (`CS_EVENT_010_00` when already won, else `CS_Battle_Win`) -> single
   `RunScriptAsync @4546` with empty ScriptArgs -> `Activate @4926` ->
   `PopExecutionFlow @4962`; the four callbacks `@4239/@4259/@4279/@4299` are
   no-op pops. `WB_CoinFlip_C @4963` / `AddToViewport(0) @5035` /
   `bind OnPressed_Event @7170` are only reachable from `Start CoinFlip @6153`
   on the true branch. a25 recorded a `coin_flip_ui` row unconditionally at T26;
   removed from the default path.
2. **Recover-coin-flip true path (confirmed, modeled behind opt-in flag).**
   True branch: `@6153 Start CoinFlip` -> `WB_CoinFlip_C @4963` ->
   `AddToViewport @5035` -> `OnPressed_Event @7170` -> `Result @7282` ->
   `RandomBool @6919` -> `WB_CoinFlipResult_C @6959` (`SetBoolPropertyByName`
   @7012) -> `Delay(2s) @7100 resume@15`. `CoinFlip Result` true ->
   `Shuffle(false) @95` -> Glass `Restart` loop `@150/@793/@1293` ->
   `SendGameplayEventToAll (Bacchus.Event.Turn.End) @875` ->
   `GA_MainGameState_ChoiseSkillItem_C @1088` -> `K2_EndAbility @1278`;
   false -> `@830` localcall `Bust` (same as default). Implemented under
   `SessionContext::b_is_recover_coin_flip` (default false, so the default
   scenario is unchanged) with fixed/RNG outcome and `coin_flip_result`,
   `wait_delay`, `shuffle`, `restart_glasses` rows; the true branch does not
   run `MarkFamWon`/result scripts.
3. **`HideOverkillBonus` was wrongly gated on the `ShowOverkillBonus` flag
   (confirmed, fixed).** In the decoded scripts it is a separate unconditional
   top-level command (`CS_Battle_Win #54`, `CS_EVENT_010_00 #21`, absent from
   `CS_EVENT_110_00`); only `ShowOverkillBonus` is nested behind the recovered
   `FamOverkill` If (`CS_Battle_Win If_0/If_9`, `CS_EVENT_010_00 If_1`).
   a25 hid it behind `runs_show_overkill_bonus`, so it would be skipped when
   `overkill_excess == 0`. Added `BattleCoinFlowPlan::runs_hide_overkill_bonus`
   set by `plan_battle_coin_flow` for `CS_Battle_Win` and `CS_EVENT_010_00`
   only.
4. **`CurveFloat_WinItemDrop` playback was unsupported (confirmed, removed).**
   `TimelineFloat_WinItemDrop @3758` sits in the `Start Select Reward Item @7302`
   subgraph, which the digest lists under "Functions never called internally"
   and which has no local call site; it is not on the
   `AddCoinBattleWin`/`CS_Battle_Draw` path. Removed
   `presentation->play_sequence("CurveFloat_WinItemDrop")` from
   `award_victory_coin`.
5. **F2 double-award remains BLOCKED (not guessed).**
   `PopCoin`/`OnPressedAccept`/`Delay(3s) @1687`/`Out Coin UI @1485`/coin
   UI continuation (`CalcVictoryCoinReward @1596`, `AddCoin @1646`) has no
   statically linked call path from `@6117 -> Bust`; the port still drives that
   continuation from script completion so the round advances (rows
   `wait_delay Delay=3.000000 SkipOffset=1367`, `coin_ui`, `Turn.End`,
   `transition -> ChoiseSkillItem T26` are a documented host model). Whether
   the original double-awards on the Bust path cannot be decided statically:
   **BLOCKED on original live runtime capture** (`B_RUNTIME_CAPTURE` /
   `B_BUST_BRANCH` / `B_BP_BYTECODE`); PS4 console evidence also BLOCKED.
6. **Superseded artifacts on a25's branch (confirmed, left untouched).**
   `reports/evidence/fix12/agent25/f1_f2_evidence.json` and a25's probe JSON
   still contain `577 / 9f4a407c8322093e / seed-12345 c8e8f9c22cebcee7 /
   1032 commands` and `play_sequence:CurveFloat_WinItemDrop` rows. They belong
   to a25; the merged-tree truth (this report and refreshed tests/goldens) is
   `576 / b4a8abc94d70b79f / b77880691479b226 / 1037 commands`.
7. **a23 lifecycle probe interpretation.** Running agent-23's probe
   (`origin/agent-23/help-fix12`, extracted to `work\a23_probe`) gave 28/36
   passed. The two F2 failures (`wb_coinflip_shown_at_entry` in both F2
   scenarios) assert the old reading that `WB_CoinFlip` is shown at T26 entry;
   this contradicts `@6117 JumpIfNot bIsRecoverCoinFlip -> @6168` and the fact
   that the only `WB_CoinFlip_create @4963` witness enters via `@7297 Start
   CoinFlip`. They are expected stale probe expectations, not regressions. F5
   (`f5_gameover` 2 fails) and F7 (`f7_ending_01` 4 fails) are other agents'
   open slices (WB_GameOver created before script completion; Ending_01 script
   count/sync/transition); `f1_f7_bustboth_t27` is 6/6 PASS.
8. **6-vs-7 generated `*_data.inc` test needed no edit on this tree.**
   `tests/gameplay/test_p16_agent52_generated_data_literals.py` passes 20/20
   (7 files: `bar_rules_data.inc`, `fam_skill_runtime_data.inc`,
   `native_script_effects_data.inc`, `p16_agent12_fam_levels_data.inc`,
   `scoring_data.inc`, `scoring_recovered_data.inc`,
   `search_collection_data.inc`; 14 raw literals, max 12,017 bytes, max line
   12,021; the committed test already expects 7 after earlier merges).

## Changes

- `src/gameplay/main_game_session.h`: added `SessionContext` mirrors
  `b_is_recover_coin_flip=false`, `recover_coin_flip_result`,
  `recover_coin_flip_fix_result`.
- `src/gameplay/main_game_session.cpp`:
  - `award_victory_coin`: dropped `CurveFloat_WinItemDrop` sequence playback
    with address citation.
  - `apply_battle_result_script_commands`: `HideOverkillBonus` gated on
    `plan.runs_hide_overkill_bonus`.
  - `BustBartenderState::on_enter`: default path no longer emits
    `coin_flip_ui`/`WB_CoinFlip`; `was_fam_won` captured before
    `mark_fam_won()` so `SwitchValue @4546` matches; opt-in recover path
    implemented per finding 2; transition detail cites `MarkFamWon @4349 ->
    RunScriptAsync @4546` and labels the continuation as host model.
- `src/gameplay/scoring.h` / `scoring.cpp`: added
  `BattleCoinFlowPlan::runs_hide_overkill_bonus`; set true for `CS_Battle_Win`
  and `CS_EVENT_010_00`, false for `CS_Battle_Draw`/`CS_EVENT_110_00`/others.
- Tests updated: `tests/gameplay/test_scoring.cpp` (hide flag win/draw/event
  cases), `tests/gameplay/test_main_game_session_results.cpp` (default path
  asserts no `coin_flip_ui`/`WB_CoinFlip` widget/`CurveFloat_WinItemDrop`;
  three new recover-path blocks: true/fixed, false/fixed with overkill coin
  1605, unfixed RNG branch), `test_main_game_session_scenario.cpp` (576 entries,
  hash `b4a8abc94d70b79f`, seed 12345 `b77880691479b226`, last line 576),
  `test_story_script_runner.cpp`, `tests/ps4_app/test_runtime_engine.cpp`
  (1037 commands), `test_runtime_real_flow.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp` (merged tree 576/`b4a8...`/56
  scripts/1037 commands; `CS_EVENT_010_00` now asserted absent at T26;
  `CS_Battle_Win` 122 commands + overkill exports kept),
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tests/playthrough/CMakeLists.txt` (`records=747 body_records=745`).
- `tools/parity/p20_agent47_scoring_flow_audit.py`: refreshed session pins
  (`576`, `b4a8abc94d70b79f`, seed `b77880691479b226`), file bytes/sha and
  comments.
- Regenerated artifacts from actual binaries:
  - `analysis/gameplay/r15_full_round_trace.txt` — 576 entries, 34,771 bytes,
    sha256 `878c3d67e43b05daa773016ed04ec6140c7b5c5c2d777aef6b847770af6f27dd`.
  - `analysis/parity/p20_full_playthrough.trace.jsonl` — 747 records, 101,743
    bytes, sha256 `5e5e5c5696eec9be34021edde4975902066298ca703f30ccd5f9557e454eba7f`.
  - `analysis/parity/p20_trace_golden.json` — regenerated with
    `--label p20.full_playthrough` (records 747, event 574, new bytes/sha).
- `docs/gameplay/session_controller.md`: refreshed the trace golden table,
  file stats, script counts (56 scripts / 1037 commands), and test counts
  (199/199 ctest, 40/40 session, 17/17 scoring). Left
  `docs/parity_playthrough.md` untouched: it is stale from before this work
  (still describes the 739-record / 566-entry era, while HEAD before this
  branch already shipped 748 records); its owner should refresh it.

## Verification

All commands were run on this RDP in `C:\dgps4-a30`.

- Build: `cmake --build work\a30_build -j 8` (Ninja + `C:/mingw64/bin/c++.exe`,
  `-DDG_BUILD_TESTS=ON`) -> `BUILD_EXIT=0` (`work\a30_build_log3.txt`).
- Full host suite: `ctest --test-dir work\a30_build --output-on-failure -j 8`
  -> `100% tests passed, 0 tests failed out of 199` in 16.79 s
  (`work\ctest_run2.txt`), including `dg_ps4_runtime_engine_tests`,
  `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_cli`,
  `dg_playthrough_tests`, `dg_gameplay_session_tests`.
- Session target: `work\a30_build\bin\dg_gameplay_session_tests.exe` ->
  `Summary: 40/40 tests passed`; scenario assertions include
  `full_round` 576 entries/32 ticks `b4a8abc94d70b79f` and seed 12345 576
  entries `b77880691479b226`, all 57 transition counts unchanged.
  `dg_scoring_tests.exe` -> `Summary: 17/17 tests passed`.
- Full-round trace: `work\a30_build\bin\dg_gameplay_session_trace.exe
  full_round` -> 576 entries, ticks=32, `hash=b4a8abc94d70b79f`, file 34,771
  bytes LF, sha256 `878c3d67...`; BustBartender block now reads
  `mark_fam_won` -> `script_select MarkFamWon=false -> CS_Battle_Win
  (SwitchValue @4546)` -> `script`/`script_completed CS_Battle_Win` ->
  `ShowOverkillBonus`, `AddCoinBattleWin ...`, `victory_coin base=800
  coins=1600`, `add_coin amount=1600 coin=0->1600`, `HideCoinUI`,
  `HideOverkillBonus`, `ShowLevelUp`, `StartSearchMode win=true`,
  `Delay=3.000000 SkipOffset=1367`, `coin_ui`, `Turn.End`, transition T26
  (no `coin_flip_ui` in BustBartender; that row remains only at BustPlayer
  T23).
- Playthrough: `work\a30_build\bin\dg_playthrough.exe --repo-root repo --out
  work\a30_playthrough --trace work\a30_playthrough\trace.jsonl --summary
  work\a30_playthrough\summary.json` -> `ok=1 records=747 body_records=745
  final_tick=2674 final_screen=load sha256=5e5e5c56...`; counters
  `session_entries=576`, `session_trace_hash=b4a8abc94d70b79f`,
  `script_executions=56`, `script_commands_executed=1037`,
  `script_faults=0`.
- Trace/parity tooling:
  - `python tools\parity\p20_trace_tool.py validate --trace
    analysis\parity\p20_full_playthrough.trace.jsonl` -> `PASS ... bytes=101743
    records=747`.
  - `python tools\parity\p20_trace_tool.py check-golden ...` -> `PASS
    golden=p20.full_playthrough ... records=747`.
  - `python tools\parity\run_parity.py validate --trace ...` -> `VALID ...
    records=747 ... sha256=5e5e5c56...`.
  - `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
    analysis\parity\p20_full_playthrough.trace.jsonl` -> `checks passed: 79/79
    RESULT: PASS`; `python -m unittest
    tests.parity.test_p20_agent47_scoring_flow_audit` -> 9 tests OK.
  - `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary
    C:\dgps4-a30\work\a30_build\bin\dg_playthrough.exe --work-dir
    C:\dgps4-a30\work\a30_accept` -> `verdict=PASS trace_sha256=5e5e5c56...
    bytes=101743 records=747`, `deliverables.reference_trace_and_golden`
    PASS (honest gaps=8 documented). Note: running this audit with `--trace`
    alone fails `trace.save_load_digest_pairs` because `analysis/parity` has no
    `save_state/` beside the trace; the binary mode runs the emitter twice and
    verifies the on-disk saves.
- Script spec: `python tools\parity\fix12_script_command_spec.py --skip-exe` ->
  `PASS: 81 script checks, 0 exe checks (exe checks skipped)`,
  `spec_canonical_sha256=e0b38ab08613db958f0aabc12a68b6c77181b73812d4198d2f5d83f21d62c32f`
  (exe checks skipped because the original exe is not present on this RDP).
- Generated literals: `python -m unittest
  tests/gameplay/test_p16_agent52_generated_data_literals.py -v` -> `Ran 20
  tests ... OK`; `python tools\gameplay\p16_agent52_literal_audit.py --check` ->
  `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021
  violations=0`.
- Independent lifecycle probe (agent-23, extracted unchanged to
  `work\a23_probe`): `pwsh -NoProfile -File
  work\a23_probe\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir
  C:\dgps4-a30\work\a30_build -CandidateRoot C:\dgps4-a30\repo -OutJson
  C:\dgps4-a30\work\a30_probe_results.json -WorkDir
  C:\Users\RDP\AppData\Local\Temp\opencode\a30_probe` -> `summary:
  checks=36, passed=28, failed=8`; scenario breakdown
  `f1_f7_bustboth_t27 6/6`, `f2_bustbartender_t26 7/8`,
  `f2_bustbartender_t26_fam_already_won 7/8`, `f5_gameover 6/8`,
  `f7_ending_01 2/6`. Only F2 failure is `wb_coinflip_shown_at_entry`
  (stale expectation, see Findings 7).
- `git diff --check` -> clean (exit 0).
- Not verifiable here: PS4 console execution and any live-original runtime
  capture are BLOCKED/PENDING.

## Handoff / Next steps

- Integrator (agent-2/a51 etc.): merge `agent-30/help-fix12` on top of the
  fix12 integration branch; keep this review's deltas over a25's `0bec5b2a`:
  `bIsRecoverCoinFlip` default path without `WB_CoinFlip`, opt-in recover path,
  `runs_hide_overkill_bonus`, removal of `CurveFloat_WinItemDrop`, refreshed
  576/`b4a8...`/1037/747 pins and p20 golden.
- agent-23: update `fix12_lifecycle_probe` `wb_coinflip_shown_at_entry` to
  expect no `WB_CoinFlip` at T26 entry under default
  `bIsRecoverCoinFlip=false`, and add an explicit true-path scenario checking
  `WB_CoinFlip` @4963, `WB_CoinFlipResult` @6959, Delay(2s) @7100,
  Shuffle(false) @95, Turn.End @875, ChoiseSkillItem @1088 and no MarkFamWon.
- F5/F7 owners: the 6 remaining probe failures (`f5_gameover` WB_GameOver and
  growth actions before script completion; `f7_ending_01` duplicate
  CS_Battle_GameOver calls/WB_GameOver and unwanted GameOver transition) are
  in their slices and were not touched here.
- F2 double-award: keep BLOCKED on original live runtime capture; do not treat
  the host continuation rows (Delay(3s)/coin_ui at T26) as recovered original
  control flow until capture evidence exists.
- Docs owner: refresh `docs/parity_playthrough.md` (still on 739 records /
  566 session entries / `1f78bbcd77032a08`); `docs/gameplay/session_controller.md`
  was updated here for the current merged trace.
- Re-run `fix12_script_command_spec.py` without `--skip-exe` on an RDP that has
  the original exe cache (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\
  Binaries\Win64`) to cover the 66 exe checks; no exe was available on agent-30.
