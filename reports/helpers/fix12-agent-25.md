# fix12-agent-25 — F1 BustBoth/T27 CS_Battle_Draw coin flow + F2 BustBartender/T26 original result/script order (round 3)

## Summary

Helper slice on `agent-25/help-fix12` (base owner WIP `origin/agent-31/fix12` @
`e2019bb3`). **Round 3 (this commit) supersedes round-2 commit `0bec5b2a`**,
which had F2 inverted: round 2 ran `CS_Battle_Win` on a first win and put
`WB_CoinFlip` on the default Bust path. Both were wrong against the original
shipping executable/data; round 3 fixes F1/F2 at the source using the confirmed
original facts:

- **F1 (BustBoth / T27)** — unchanged shape from round 2, now with corrected
  command effects: entry runs a single async `CS_Battle_Draw`
  (`RunScriptAsync` @127). Only from its activation continuation (original
  OnCompleted @575 / OnAborted @551 / OnFailed @527 -> `K2_EndAbility` @10) the
  decoded flow executes: `PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward ->
  AddCoin(reward)` (`AddCoinBattleWin` @26) -> `HideCoinUI` @30 (collapses
  `WB_Coin`) -> `RestartMainGame` @45 -> `StartGamePhase` /
  `GA_MainGameState_Start`. `WB_Ending_Kari` and `mark_fam_won` are not touched
  by BustBoth. `CurveFloat_WinItemDrop` is no longer played.
- **F2 (BustBartender / T26)** — rebuilt from the full `BustBartender` Kismet
  dump + native `MarkFamWon`:
  - **Default path** (`BCS_MainGameSubsystem.bIsRecoverCoinFlip == false`,
    @6117 false -> `Bust()` @6168 -> @6909): @4319 gets
    `BCS_PlayerProgressSubsystem` -> @4349 `MarkFamWon()` (native
    `0x144e0d530`: returns **TRUE when newly won**, setting save byte
    `[save+0x1b8]=1`; returns FALSE if already 1) -> @4391
    `Temp_bool_Variable = MarkFamWon return` -> @4410
    `Temp_object_Variable_1 = CS_EVENT_010_00`, @4429
    `Temp_object_Variable_2 = CS_Battle_Win` -> @4546
    `SwitchValue(IndexTerm=Temp_bool_Variable)`: **False -> CS_Battle_Win,
    True -> CS_EVENT_010_00** -> single `RunScriptAsync` @4546 (empty
    `CBS_ScriptArgs` @4448) -> `Activate` @4926 -> `PopExecutionFlow` @4962.
    **No `WB_CoinFlip` on this path** (Create @4963 / AddToViewport @5035 are
    not reached; the four RunScriptAsync callbacks are no-op pops). So a first
    win runs `CS_EVENT_010_00`; an already-won save runs `CS_Battle_Win`.
  - **Recover path** (`bIsRecoverCoinFlip == true`, only set by
    `GA_SkillEffect_RecoverByCoinFlip`): @6153 `Start CoinFlip` ->
    `WB_CoinFlip` Create @4963 / store @5016 / AddToViewport(0) @5035 ->
    `OnPressed` @7170/@7235 -> `Result` @7282 -> `RandomBool` @6919 (stored
    `CoinFlip Result` @6939) -> Create `WB_CoinFlipResult` @6959 ->
    `SetBoolPropertyByName IsFront` @7012 -> `Delay(2.0, SkipOffset=15)` @7100
    resume@15 -> @51 `JumpIfNot CoinFlip Result` (CodeOffset=830):
    **true** -> @95 `Shuffle(false)` -> glass restart loop @150/@793/@1293 ->
    @875 `Turn.End` -> @1088 `ChoiseSkillItem_C` -> @1278 `K2_EndAbility`
    (no MarkFamWon, no result script); **false** -> @830 localcall `Bust` ->
    default path.
  - **Result-script commands** (from `scoring::plan_battle_coin_flow` over
    `event_scripts_decoded.json`), applied in export order:
    `CS_EVENT_010_00`: `ShowOverkillBonus@7` (FamOverkill If_1),
    `AddCoinBattleWin@8`, `HideCoinUI@20`, `HideOverkillBonus@21`,
    `HideCoinUI@41`, `ShowLevelUp@44`, `StartSearchMode@46`.
    `CS_Battle_Win`: `ShowOverkillBonus@25` (If_9), `AddCoinBattleWin@26`,
    `HideCoinUI@53`, `HideOverkillBonus@54`, `ShowLevelUp@60`,
    `StartSearchMode@66/@79/@92`. `CS_Battle_Draw`: `AddCoinBattleWin@26`,
    `HideCoinUI@30`, `RestartMainGame@45`. `CS_EVENT_110_00`:
    `AddCoinBattleWin` + `ShowOverkillBonus`, **no**
    `HideCoinUI`/`HideOverkillBonus`.
  - **HideCoinUI semantics** (original `BP_ChobiCommand_HideCoinUI` +
    `WB_MainGame` probe): `GetAllWidgetsOfClass(WB_MainGame_C)` -> `[0].Out
    Coin UI` -> `WB_MainGame::Out Coin UI` ubergraph pc15 = `WB_Coin.End()`.
    It collapses the coin widget, **not** the whole `WB_MainGame` HUD. Port now
    calls `hide_widget("WB_Coin")`; `add_coin` row stays.
  - **HideOverkillBonus** is an independent unconditional decoded command
    (`CS_Battle_Win` order 54, `CS_EVENT_010_00` order 21, absent from
    `CS_EVENT_110_00`); only `ShowOverkillBonus` sits behind the FamOverkill If
    gate and is emitted when `overkill_excess > 0`.
  - **WinItemDrop removed**: `TimelineFloat(CurveFloat_WinItemDrop)` @3758 is
    in the unreachable `Start Select Reward Item` @7302 / `ChoiseSkillItem`
    hover subgraph, not the result flow; `award_victory_coin` no longer plays
    `CurveFloat_WinItemDrop`.

> **Do not copy agent-30's F2 slice** (`origin/agent-30/fix12` @ `29e276e0`,
> diff `e2019bb3..29e276e0` reviewed): its source selects
> `was_fam_won ? CS_EVENT_010_00 : CS_Battle_Win` **after** `mark_fam_won()`
> and its tests expect `MarkFamWon=false -> CS_Battle_Win`; that is the exact
> inverse of the original `@4349/@4391/@4546` + native `0x144e0d530` logic. It
> also hides `WB_MainGame` for `HideCoinUI`, keeps `WB_CoinFlip` on the
> default path, and plays `WinItemDrop`.

The double-award question (does the original also call `AddCoin` a second time
in PopCoin @1646 after `AddCoinBattleWin` already did?) remains **BLOCKED** on
live-original runtime capture. The port awards once per executed
`AddCoinBattleWin` command and labels the `Delay(3.0)` / `Out Coin UI` /
`OnPressedAccept` continuation rows as the host model.

## Findings

Original-game verification (read-only, `C:\dgps4-cache\original`, never
committed):

- Original shipping exe:
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image
  base `0x140000000`.
- **Native `MarkFamWon` @ `0x144e0d530`** (capstone 5.0.3 x86-64 disassembly,
  file offset `0x4e0cb30`; committed excerpt
  `reports/evidence/fix12/agent25/markfamwon_0x144e0d530_disasm.txt`):
  `0x144e0d5d2: cmp byte ptr [rbx + 0x1b8], 0; je 0x144e0d5e8` (already set ->
  `xor al, al` returns FALSE); `0x144e0d5e8: mov byte ptr [rbx + 0x1b8], 1`
  ... `0x144e0d61a: mov al, 1` returns TRUE. Returns TRUE iff the fam win was
  newly recorded.
- **Full Kismet dump** `tools/gameplay/state_probe` (CUE4Parse 1.2.2.202612,
  GAME_UE5_8; work file `C:\dgps4-a25\work\a25_state_probe_k.json`, 950,958 B,
  sha256 `f9276ae7df1b20bc3ee751715dea42fe60e02aa527dbb56d08737bfd1af9882e`;
  14 requested, 11 loaded, 3 failed = Ending/Ending_01/Ending_02 package not
  found, outside this slice):
  - `GA_MainGameState_BustBartender` ubergraph statements referenced above:
    gate `@6117`; `@4349 MarkFamWon`; `@4391 Temp_bool_Variable`; `@4410` /
    `@4429` / `@4448` / `@4546 SwitchValue`; `@4926 Activate`; `@4962 Pop`;
    `@4963/@5016/@5035` `WB_CoinFlip`; `@6153 Start CoinFlip`; `@6168 Bust`;
    `@7170/@7235/@7282/@6919/@6939/@6959/@7012/@7100/@51/@95/@150/@793/@1293/@875/@1088/@1278`;
    `@830 Bust`; PopCoin continuation `@8364/@8482/@8518/@1596/@1646/@1687/@1485/@1521`
    -> `@2423 EndAbility`; `@5625 Selected` / `@5755 bIsSpecial` /
    `@5813 ChoiseSkillItem` / `@5828 PopCoin`; `@3758
    TimelineFloat(CurveFloat_WinItemDrop)`.
  - Committed excerpt of the key result lines:
    `reports/evidence/fix12/agent25/original_bustbartender_result_kismet_excerpt.txt`.
- **Command probe round 3** (work file `C:\dgps4-a25\work\a25_r3_probe.json`,
  82,783 B, sha256
  `fd7807f78088e933b5818837da5e86e3cb2e6cd9ad8eb72b813369b6a47f93d9`; 4
  requested, 4 loaded, 0 failed: `BP_ChobiCommand_HideCoinUI`,
  `BP_ChobiCommand_AddCoinBattleWin`, `GA_MainGameState_BustBoth`,
  `WB_MainGame`): `HideCoinUI` export names include
  `CallFunc_GetAllWidgetsOfClass_FoundWidgets`, `Out Coin UI`; `WB_MainGame`
  ubergraph `Out Coin UI` pc15 = `WB_Coin.End()`.
- **Decoded script command spec**
  (`tools/parity/fix12_script_command_spec.py --skip-exe --quiet`: `PASS: 81
  script checks, 0 exe checks (exe skipped)`):
  - `CS_Battle_Draw` exec=48:
    `[Wait@16, AddCoinBattleWin@26, Wait@27, HideCoinUI@30, Wait@34, Wait@38, RestartMainGame@45, Wait@46]`.
  - `CS_Battle_Win` exec=103:
    `[Wait@20 x4, ShowOverkillBonus@25 (FamOverkill If_9), AddCoinBattleWin@26, Wait@33, Wait@45, Wait@49, HideCoinUI@53, HideOverkillBonus@54, Wait@57, ShowLevelUp@60, StartSearchMode@66, Wait@67, StartSearchMode@79, Wait@80, StartSearchMode@92, Wait@96]`.
  - `CS_EVENT_010_00` exec=57:
    `[ShowOverkillBonus@7 (FamOverkill If_1), AddCoinBattleWin@8, Wait@9, HideCoinUI@20, HideOverkillBonus@21, Wait@29, Wait@38, HideCoinUI@41, ShowLevelUp@44, StartSearchMode@46, Wait@49]`;
    its p13 cues are `me/me002` (one-shot) + `bgm/bgm130` (bgm).
  - `CS_EVENT_110_00`: `AddCoinBattleWin` + `ShowOverkillBonus`, no
    `HideCoinUI`/`HideOverkillBonus`; `CS_Battle_Lose` and `CS_EVENT_000_00`
    have neither; `CS_Search_GetKey_Gold/Silver` have one `HideCoinUI`
    (export order 10).

## Changes

All on `agent-25/help-fix12` on top of `0bec5b2a` (base `e2019bb3`; single
commit, cherry-pickable):

- `src/gameplay/scoring.h`, `src/gameplay/scoring.cpp`: `BattleCoinFlowPlan`
  gains `hide_coin_ui_count` (2 `CS_EVENT_010_00`; 1 `CS_Battle_Win`,
  `CS_Battle_Draw`, `CS_Search_GetKey_*`; 0 others) and
  `runs_hide_overkill_bonus` (true for `CS_Battle_Win`/`CS_EVENT_010_00`, false
  otherwise); `plan_battle_coin_flow` sets them from the decoded command
  tables and passes `hide_coin_ui_count` (or direct coin amount) in the
  `BattleCoinFlowPlanned` event arg3.
- `src/gameplay/main_game_session.h`: `SessionContext` gains
  `b_is_recover_coin_flip`, `recover_coin_flip_result`,
  `recover_coin_flip_fix_result` (all default false) documenting the Kismet
  gate and recover branch.
- `src/gameplay/main_game_session.cpp`: `award_victory_coin` drops
  `CurveFloat_WinItemDrop`; `apply_battle_result_script_commands` emits
  `HideCoinUI` rows `hide_coin_ui_count` times around `HideOverkillBonus` in
  decoded order and calls `hide_widget("WB_Coin")`; `HideOverkillBonus` uses
  `runs_hide_overkill_bonus`; `BustBartenderState` rewritten for the default
  polarity (`newly_won = !fam_won()` before `mark_fam_won()`, trace
  `mark_fam_won "MarkFamWon=true fam_won=true"` / `MarkFamWon=false
  fam_won=true`, `script_select "MarkFamWon=<b> -> <script> (SwitchValue
  @4546)"`, no `WB_CoinFlip` rows on the default path) and the
  `b_is_recover_coin_flip` branch (`coin_flip_ui`, show `WB_CoinFlip`,
  `coin_flip_result`, show `WB_CoinFlipResult`, `wait_delay 2.0`;
  `recover_coin_flip_fix_result` forces the branch result, otherwise RNG;
  true -> `shuffle "Shuffle(false)@95"`, `restart_glasses
  "RestartGlassLoop@150"`, `Turn.End`, T26 directly; false -> default
  MarkFamWon/Bust path). Search-mode trace detail now includes
  `<- <script_id> StartSearchMode`.
- Tests:
  - `tests/gameplay/test_main_game_session_results.cpp`: r15 first-win and
    BustBoth blocks updated (`CS_EVENT_010_00`, no `WB_CoinFlip` /
    `coin_flip_ui`, two `HideCoinUI` rows, `hide_widget WB_Coin`, no
    `WB_MainGame` hide, no `WinItemDrop`, search trace `<- CS_EVENT_010_00
    StartSearchMode`); fix12 tail blocks assert F1 draw flow, F2 default
    first-win and already-won (`MarkFamWon=false -> CS_Battle_Win`,
    `HideCoinUI` count 1, `HideOverkillBonus` present, no `ShowOverkillBonus`
    when excess is 0), abort path, recover=true, recover=false, RNG
    `source=rng`, and plan assertions (`win` count 1 / hide-overkill false,
    `event010` count 2 / true, `event110` count 0 / false).
  - `tests/gameplay/test_scoring.cpp`: `victory_coin_reward_and_battle_flow`
    adds `hide_coin_ui_count` / `runs_hide_overkill_bonus` assertions for
    win/draw/lose/event010/event110/event000/gold/silver.
  - `tests/gameplay/test_main_game_session_evidence.cpp`: asserts the three
    new `SessionContext` defaults are false.
  - Refreshed pins:
    `tests/gameplay/test_main_game_session_scenario.cpp` (577 entries, 32
    ticks, seed 20261229 `336ead691079b1da`, seed 12345 `3b18311a63c61123`),
    `tests/gameplay/test_story_script_runner.cpp` (577 / `336ead691079b1da`,
    `win_calls=0`, `event_010_calls=1`, `executed_commands=972`,
    `CS_EVENT_010_00` class counts: `AddCoinBattleWin >= 1`, `HideCoinUI=2`,
    `HideOverkillBonus=1`, `ShowLevelUp=1`, `StartSearchMode=1`),
    `tests/ps4_app/test_runtime_engine.cpp` (`336ead691079b1da`, executions 56,
    commands 972), `tests/ps4_app/test_runtime_real_flow.cpp` (577 /
    `336ead691079b1da`), `tests/playthrough/CMakeLists.txt` (regex
    `records=749 body_records=747`), `tests/playthrough/test_playthrough.cpp`
    (audio 13/4/9/4, `me/me002=1`, `bgm/bgm130=1`).
  - `tools/parity/p20_agent47_scoring_flow_audit.py` and
    `tests/parity/test_p20_agent47_scoring_flow_audit.py`: P86 pins updated
    (`336ead691079b1da`, seed 12345 `3b18311a63c61123`, trace bytes/sha).
- Regenerated references:
  - `analysis/gameplay/r15_full_round_trace.txt`: 577 entries, 32 ticks, hash
    `336ead691079b1da`, 34,843 B, sha256
    `3bc3bdb38cf8b4bf844d951e33c1a72997a38b894ff5fa28e5be84484e1ac93e`
    (same entry count as round 2: `-1` `coin_flip_ui` row, `+1`
    `HideCoinUI` order 41 row).
  - `analysis/parity/p20_full_playthrough.trace.jsonl`: 749 records
    (747 body), 101,990 B, sha256
    `3563c417b3cce4ea5a883c0c0372f01e83cea13ddffddc7b05cb942679534771`;
    `analysis/parity/p20_trace_golden.json` regenerated (2,596 B, sha256
    `2df4eda34851ce548c03e0d082aa6a9598e9db44f50c41c0c784af51b4dee221`).
- Evidence under `reports/evidence/fix12/agent25/`:
  - `f1_f2_evidence.json` rewritten as schema
    `dgps4.fix12.agent25.f1-f2-evidence/2` (round 3, includes superseded
    round-2 claims and a30 warning);
  - added `original_bustbartender_result_kismet_excerpt.txt` and
    `markfamwon_0x144e0d530_disasm.txt`;
  - refreshed `p20_f1_f2_summary.json` and
    `p20_agent47_audit_fresh.json`;
  - removed stale round-2 files `p20_refresh_evidence.json`,
    `p20_fresh1_summary.json`, `p20_fresh2_summary.json` and
    `fix12_lifecycle_probe_after_f1_f2.json` (the latter from agent-23's
    probe whose expectations encode the superseded round-2 polarity/
    `WB_CoinFlip`/`HideCoinUI`/`WinItemDrop` behavior).

## Verification

- Build: fresh Release Ninja build dir `C:\dgps4-a25\work\build_fix12_r3`
  configured from `C:\dgps4-a25\repo` with `C:/mingw64/bin/c++.exe` (367
  targets, clean; incremental rebuild after test edits clean). Note: earlier
  `work\build_fix12_a25` was cached against stale worktree
  `C:/dgps4-a25/work/wt_fix12_a25`; its results were discarded and are not
  used.
- `ctest --test-dir C:\dgps4-a25\work\build_fix12_r3 -C Release -j 8
  --output-on-failure`: **198/198 passed, 0 failed** (27.38 s real), including
  `dg_gameplay_session_tests`, `dg_playthrough_tests`,
  `dg_playthrough_cli`, `dg_ps4_runtime_engine_tests`,
  `dg_ps4_runtime_real_flow_tests`.
- `dg_gameplay_session_tests.exe`: **40/40 tests passed, 0 failed checks**.
- `dg_playthrough_tests.exe`: 2/2 passed.
- `dg_ps4_runtime_engine_tests.exe`: PASS.
- `dg_ps4_runtime_real_flow_tests.exe`: all checks passed,
  `round_hash=336ead691079b1da`.
- `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries,
  32 ticks, hash `336ead691079b1da`, 34,843 B, sha256
  `3bc3bdb38cf8b4bf844d951e33c1a72997a38b894ff5fa28e5be84484e1ac93e`,
  byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`.
  Seed 12345: 577 entries, hash `3b18311a63c61123`, 34,843 B, sha256
  `d3e32268afcd2690a2a14deff1337453dd4cd992bd4a3c5cd680f51217511f14`.
  T26 trace block now: `mark_fam_won|MarkFamWon=true fam_won=true` ->
  `script_select|MarkFamWon=true -> CS_EVENT_010_00` -> `script|CS_EVENT_010_00
  async` -> `script_completed|CS_EVENT_010_00` -> `ShowOverkillBonus` /
  `AddCoinBattleWin` / `victory_coin base=800 coins=1600` / `add_coin
  amount=1600 coin=0->1600` / `HideCoinUI` / `HideOverkillBonus` / `HideCoinUI`
  / `ShowLevelUp` / `StartSearchMode win=true` / `search_mode_start` detail
  `SearchModeService::start(true, false) <- CS_EVENT_010_00 StartSearchMode` /
  host-model `wait_delay 3.0` / `coin_ui` /
  `Turn.End` / T26 `ChoiseSkillItem`; no `coin_flip_ui`, no `CS_Battle_Win`.
- `dg_playthrough.exe --repo-root C:\dgps4-a25\repo` (two fresh runs,
  byte-identical): `ok=1 records=749 body_records=747 final_tick=2674
  final_screen=load`, 101,990 B, sha256
  `3563c417b3cce4ea5a883c0c0372f01e83cea13ddffddc7b05cb942679534771`.
  Counters: `session_entries=577`, `session_ticks=32`,
  `script_dispatches=56`, `script_executions=56`,
  `script_commands_executed=972`, `script_faults=0`, `audio_cue_records=13`
  (bgm 4 / one-shot 9 / scripts 4; `me/me002=1`, `bgm/bgm130=1`),
  `result_status_rows=4`, `search_coins=50`.
- `tools/parity/p20_trace_tool.py validate --trace
  analysis/parity/p20_full_playthrough.trace.jsonl`: PASS; `determinism` PASS
  (`runs=2 identical=true sha256=3563c417... bytes=101990 records=749`);
  `check-golden`: PASS.
- `tools/parity/p20_agent47_scoring_flow_audit.py --trace
  analysis/parity/p20_full_playthrough.trace.jsonl --json-out
  reports/evidence/fix12/agent25/p20_agent47_audit_fresh.json`: **79/79 checks
  passed, RESULT: PASS**.
- `python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit`: 9/9
  OK. Combined `test_p20_trace_tool + test_p20_agent21_reference_flow +
  test_p20_agent31_acceptance + test_p20_agent9_host_integration +
  test_fix12_script_command_spec`: 130 tests OK (skipped=2).
- `tools/parity/fix12_script_command_spec.py --skip-exe --quiet`: PASS, 81
  script checks, 0 exe checks (exe skipped).
- Full `python -m unittest discover -s tests\parity -p "test_*.py"` (320
  tests): 4 failures, **all pre-existing in p16 agent-38 tests unrelated to
  this slice** (files untouched here): `test_p16_agent38_parity` 3 failures
  (`test_write_corpus_regenerates_committed_files_byte_for_byte`,
  `test_replays_execute_byte_identically_to_goldens`,
  `test_separate_manifest_gate_passes_with_documented_coverage_gaps`; root
  cause `KeyError: 'coins'` at `tools/parity/p16_agent38_emit.py:812`
  `build_search_flow`) and `test_p16_agent38_host`
  `test_fam_binding_when_recovered_runtime_is_merged` (`p16_agent38_fam_flow`
  runner rc=1; compiles `scoring_recovered.cpp`, `fam_skill_runtime.cpp`,
  `search_collection.cpp`, `json.cpp`, none modified here). Not caused by
  fix12 and left for the p16 owner.
- Note on agent-23's `fix12_lifecycle_probe`: its round-2 binary/source
  (`origin/agent-23/help-fix12`) asserts the inverted F2 expectations
  (first-win `CS_Battle_Win` with `MarkFamWon=false`, `WB_CoinFlip` at entry,
  hide `WB_MainGame`, `WinItemDrop`) and therefore contradicts the original
  evidence; its output JSON was removed from this evidence directory. It is
  not re-run here.

## Handoff / Next steps

- **Owner agent-31:** cherry-pick/merge this round-3 commit on top of
  `e2019bb3` (or merge `agent-25/help-fix12`); it supersedes `0bec5b2a`.
  Reconcile with `agent-20` R2-3 `ScriptEffect`/`StoryScriptRunner::
  drain_effects` and `agent-60` F7 `CS_Battle_GameOver` handling so ending
  effects are not double-applied (F1/F2 only handle Draw/Win/Event_010).
- **agent-30 / a53:** a30's F2 polarity, `HideCoinUI` widget, default-path
  `WB_CoinFlip` and `WinItemDrop` are wrong per the evidence above; a53's
  polarity fix branch should align with `MarkFamWon` native `0x144e0d530`
  returning TRUE on new win -> `CS_EVENT_010_00`. Do not merge a30's F2 parts
  as-is.
- **Pin refresh for a32/a52** (vs round-2 `0bec5b2a`, and vs owner base
  `e2019bb3` where noted): r15 trace 577 entries / `336ead691079b1da` (seed
  12345 577 / `3b18311a63c61123`; golden 34,843 B sha256 `3bc3bdb3...`; base
  was 568 / `aa251774ca587d40`); playthrough 749 records / 747 body / 101,990
  B sha256 `3563c417...` (round 2: 748/746/101,876 B `96f5f5e8...`; base:
  739/737/100,266 B `0ff5ad29...`); `script_dispatches=56`,
  `script_executions=56`, `script_commands_executed=972` (round 2: 1032; with
  agent-51 W1 `62699dbe` merged the command count will change again because
  W1's FamOverkill condition bridge targets the result scripts
  (`CS_Battle_Win` / `CS_EVENT_010_00`) — owner must re-measure after
  stacking; do not reuse round-2's 1037); audio cues 13/4/9/4 (`me002` 1, `bgm130`
  1); `tests/ps4_app/test_runtime_engine.cpp` 56/972;
  `tests/ps4_app/test_runtime_real_flow.cpp` 577/`336ead691079b1da`.
- **agent-23:** update `fix12_lifecycle_probe` F2 expectations to the round-3
  original facts (default first win -> `CS_EVENT_010_00` with no
  `WB_CoinFlip`; `HideCoinUI` -> `WB_Coin`; no `WinItemDrop`; add
  `bIsRecoverCoinFlip=true` scenario for the `WB_CoinFlip`/
  `WB_CoinFlipResult`/`Shuffle(false)`/`Turn.End`/`ChoiseSkillItem` flow).
- **Residual blockers (honest status):** double-award semantics of script
  `AddCoinBattleWin` vs PopCoin `@1596/@1646 AddCoin` remain BLOCKED on
  live-original runtime capture (`B_RUNTIME_CAPTURE`, `B_BUST_BRANCH`,
  `B_BP_BYTECODE`); the recover=true `Start CoinFlip` ordering
  (`Shuffle(false)` -> glass loop -> `Turn.End`) is implemented from static
  Kismet/probe evidence and is BLOCKED on live verification. Live-original
  capture BLOCKED; PS4 console verification PENDING (host/static evidence
  only). F5 delivered by a18 (`8898db4e`), F7 by a11/a60, F6 by a20/a30/a2,
  a48 LP-default residual — not duplicated here (see the `#fix12` thread for
  each owner's current state).
