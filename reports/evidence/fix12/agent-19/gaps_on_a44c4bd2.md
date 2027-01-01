# Concrete gaps remaining on verified tree agent-16 a44c4bd2

Verified tree: `a44c4bd2f81ce3f570ad813041687c2d500094db`
(`agent-16/help-fix12`), tested in detached worktree
`C:/dgps4-a19/work/wt-a19-fix12-verify` with Release build
`C:/dgps4-a19/work/build-a19-fix12-verify`.  Every positive check in
`reports/helpers/fix12-agent-19.md` passes on this tree.  The items below are
the slices that are **not** in a44c4bd2 and the concrete defects/gaps they
leave behind (reproduced from this tree; each references the helper branch
that carries the fix).

## 1. a34 e604718c — result commands recorded after `script_completed` (F8 ordering)

`main_game_session.cpp` BustBartender/BustBoth apply decoded result-script
commands from the OnCompleted continuation (`apply_battle_result_script_commands`
called inside `on_script_finished`, lines 2486 and 2550), which runs after
`SessionContext::run_script` has already recorded `script_completed` (line
752).  Observed on this tree's committed golden
(`analysis/gameplay/r15_full_round_trace.txt`, 597 entries / 153 ticks /
`d4693f732f73531a`):

- record 362 `script|BustBartender|CS_EVENT_010_00 async`
- record 363 `script_completed|BustBartender|CS_EVENT_010_00`
- records 364..372 `script_command` / `victory_coin` / `add_coin` /
  `search_mode_start`
- record 373 `wait_delay`, 374 `coin_ui`, 375 `send_event Turn.End`, 376
  `transition to=ChoiseSkillItem T26`

Original `RunScriptAsync` executes the decoded commands inside the script and
fires `OnCompleted` only afterwards (`reports/helpers/fix12-agent-34.md`
Findings); a34 splits the body hook (commands) from the OnCompleted
continuation, producing commands -> `script_completed` -> wait_delay/coin_ui/
Turn.End/transition.  Not fixed in a44c4bd2.

## 2. a44 58f739ca — CS_EVENT_010_00 HideCoinUI executed once instead of twice

`tools/parity/fix12_script_command_spec.py --exe <original>` on this tree:

```
CS_EVENT_010_00: exec=57 exports=61 result_flow=[ShowOverkillBonus@7,AddCoinBattleWin@8,Wait@9,HideCoinUI@20,HideOverkillBonus@21,Wait@29,Wait@38,HideCoinUI@41,ShowLevelUp@44,StartSearchMode@46,Wait@49]
```

Decoded exports contain HideCoinUI at @20 **and** @41 (2 occurrences).
`BattleCoinFlowPlan::hide_coin_ui_count` is absent on this tree:
golden trace contains a single `script_command|BustBartender|HideCoinUI` row
(record 368).  a44 58f739ca adds `hide_coin_ui_count` (CS_EVENT_010_00 = 2,
CS_Battle_Win/Draw/Gold/Silver = 1) and emits both occurrences.  Not fixed in
a44c4bd2.

## 3. a28 8d488152 — BustBoth/BustBartender abort/fail routed to the success continuation

`src/gameplay/main_game_session.cpp`:

- BustBartender lines 2506-2507:
  `ctx.run_script(script_id, true, on_script_finished, ScriptRunArgs{}, on_script_finished);`
- BustBoth lines 2572-2573:
  `ctx.run_script("CS_Battle_Draw", true, on_script_finished, ScriptRunArgs{}, on_script_finished);`

Both pass the same `on_script_finished` as `on_complete` and `on_aborted`.
An aborted/faulted/`missing` script therefore applies decoded result commands,
awards coins, hides UI, sends `Turn.End`/restarts/transitions.  Original
Kismet `OnAborted`/`OnFailed` are no-op `EX_PopExecutionFlow`/let-obj pops
(a28 report Findings: GA_MainGameState_BustBoth @532/@508, BustBartender
@4259/@4239).  a28 adds distinct abort handlers (record `script_abort_handler`,
no commands/coin/UI/Turn.End/restart/transition) plus Memory/Story runner
regression tests.  Not fixed in a44c4bd2.

## 4. a11 853bae1e — F7 ending residuals (Ending_02 CS_Battle_GameOver replay + flat effect timing)

- `run_ending_family` line 3151 unconditionally runs
  `ctx.run_script("CS_Battle_GameOver", false);` for both `ending_id == 1`
  and `ending_id == 2` (Ending02State line 3219).  Decoded CS_Battle_GameOver
  carries `AchieveEnding(1)` and `ShowEnding(T_ENDING_000/END_HEADING_BAD/...)`;
  for Ending_02 those decoded effects are applied on top of the ending's own
  `achieve_ending(2)` (line 3167), contrary to a11's recovery (`achieved=[2]`,
  no END_HEADING_BAD overlay).
- `SessionContext::apply_script_execution_effects()` lines 650-733 applies all
  decoded events immediately at script completion: only `achieve_ending`,
  `show_ending`, `hide_ending`, `fade_in/fade_out` are handled (no
  `set_bgm_volume` sink; no Wait/WaitNext timeline; ShowEnding/HideEnding/
  SetBGMVolume collapse onto the completion tick).  a11 schedules them on the
  state-machine clock (Wait/WaitNext barriers, HideEnding once at tick 127,
  bgm_volume 0.30).

Not fixed in a44c4bd2.

## 5. a24 d228ccf6 — p16_agent38 unified host/tool fixes absent

a44c4bd2 carries the earlier a36 p16 corpus (`25eabc44`), not a24 r2.  Running
a24's new gate-table test (`d228ccf6:tests/parity/test_p16_agent38_gates.py`)
against this tree fails to compile against the old host
(`tools/parity/p16_agent38_host.cpp`):

```
error: 'struct {anonymous}::ChallengeRecord' has no member named 'has_skip_options'
error: invalid initialization of reference of type 'const ChallengeData&' from expression of type 'ChallengeData*'
  in call to advance_challenge_rounds(ChallengePlayer&, const ChallengeData&, int, int)
```

(full output in `a24_gates_test_compile_on_a44.txt`).  a24's
`test_p16_agent38_host.py` + `test_p16_agent38_parity.py` do pass on this tree
(18 tests OK), but the new 26-case gate table (empty-but-present
`skip_options` must fail `cost_mismatch`; missing option with `cost_arg == -1`
must reach `negative_cost`) cannot run because the host API/behavior is not
present.  Not fixed in a44c4bd2.

## 6. a12 2a717fb4 — board state commands absent

No occurrences of `TiltBoard`, `RemoveAllGlasses`, `ShowBoard`, `HideBoard`
in `src/ps4_app/runtime_engine.cpp`, `src/event_runtime/src/event_router.cpp`
or `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`.
`git merge-tree --write-tree a44c4bd2 92ee66dc` is conflict-free (a12's
TiltBoard/RemoveAllGlasses + ShowBoard/HideBoard slices auto-merge onto
a44c4bd2).  Not present in a44c4bd2.

## 7. a46 level-advance / a48 rule-change-cost (p95 crossreview WARNs)

`tools/gameplay/p95_agent1_original_crossreview.py --root . --exe <original>`
on a44c4bd2: 14 PASS / 2 WARN / 0 FAIL.  WARNs:

- `code.level_advance_and_rule_change_cost_wiring`: counts
  `ctx_game_level_index_writes_in_session=0` (reads=4),
  `check_level_advance=0`, `evaluate_advance_condition=0`,
  `apply_level_start_key_items=0`, `get_fam_rule_change_cost=0`,
  `pay_fam_rule_change_cost=0`, `preview_rule_change_cost=0`.
- `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` still layers
  `fam_session_spend_cost` on top of native `GetRerollCost`; `price_scale`
  stays 1.0f.

a46 (level advance) and a48 (T13 rule-change cost) are in progress.

## Already present/verified in a44c4bd2

a33 `30310232` (StoryScriptRunner fault/OnAborted semantics) is an ancestor
of a44c4bd2.  a50 r2 `a2389d70` (WB_GameOver Retry/Title in Ending_01/02),
a49 r4 `cb8ca540` (separate ShowEnding/HideEnding fade state + deduplicated
endings counters), a15 `68d3eaf5` (fix03 scoring: boundary 7/7 defects fixed),
a57 R3 `768861d9`, a36 p16 `25eabc44`, a20 r2 `f973d763` are included.
