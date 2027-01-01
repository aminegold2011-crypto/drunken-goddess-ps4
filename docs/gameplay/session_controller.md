# Main-game session controller (p05 recovered implementation)

Status: host/PS4-portable controller in `src/gameplay/main_game_session.{h,cpp}`
now implements the recovered p05 bar-loop contract from
`analysis/gameplay/bar_state_machine_recovered.json` (sha256
`1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`, 328,429
bytes): **22 states, 42 transitions** = 39 `confirmed`, T12
`confirmed_call_partial_guard`, G13 `confirmed_dev_path`, T29
`blocked_reclassified`. Q1, Q2, Q4, Q5, Q6, Q7 and Q8 are resolved; Q3 is
partial in the locked p05 JSON, while agent-52 resolved both Q3 blocker
questions in code/docs (3672-package external-reference scan and
`BCS_ChobiCommand_StartSearchMode` mapping). p86 (merged into p20) rebound the
scoring/result paths to the recovered p07 runtime (`scoring_recovered.*` and
`scoring_ui/recovered_result_composition.*`) and removed the synthetic
`victory_coin_reward=100` host hook in `run_full_round_scenario`; the remaining
hypotheses stay policy-gated as listed in section 11. The controller uses the
recovered branch rules (T06/T08/T10/T19/T23/T24/T25/T27/G09), the p04 bar
rules (`bar_rules.*`: 24 units = 8 resolved, 14 partial, 2 blocked; 9
`ActiveBlocked` + 6 `RemovedProven` hooks), and the Q6/Q8 helper modules
(`game_menu_flow.*`, `native_script_effects.*`).

Three `SessionPolicies` fields remain documented advisory seams for exact
questions that are still open (T12 `suggest_rules_fast_path`, T13
`accept_fam_rule_suggestion`, U16 `retry_text_override_key`); the G10
`retry_open_level_options` default now implements the F6-recovered
`GetRetryOpenLevelOptions` (`0x144e65a70`) precedence and remains overridable;
see sections 6 and 11. No iOS-port code, report, or asset was consulted; no
original game files are committed.

## 1. Scope and boundaries

| Area | Owned by controller | Notes |
| --- | --- | --- |
| 22 `BCS_MainGameStateAbility` states on the d08 `StateMachine` | Yes | `src/gameplay/main_game_session.*` |
| `LV_Sandbox_MainGame` map-entry flow G06-G08 + G09 gate | Yes | `MapEntryState`, `parse_map_entry_options`, `maybe_start_game_phase` |
| GameOver growth/save/choice dialog + Retry (G10) / Title (G11) | Yes | `GameOverState`; scoring formulas come from g02 |
| Ending family `Ending` / `Ending_01` / `Ending_02` (T28/T29 seam) | Yes (host seam) | `MainGameSession::enter_ending`; WB_Ending_Kari widget flow without a GameOver state transition (fix12 F7); decoded ending command effects replay into session services; event-script endings live in `native_script_effects.*` |
| Pause / `WB_GameMenu` gate (`bBlocksGameMenu` on Cheer and DrawCard) | Yes | `SessionStateBase::handle_event`; native menu flow in `game_menu_flow.*` |
| Script execution (`CS_*` scripts) | No | `ScriptRunner` service seam; r14 adapter plugs in here |
| Story/script VM | No | r14 owns `src/event_runtime` + `src/runtime` |
| Boot / Title menu (G01-G05, G12, G13) | No | r11 owns title/boot flow; controller exposes handoff helpers/parser |
| Pure drink/bust/gauge rules | No | p04 `bar_rules` (`bar::*`), linked by `dg_gameplay_session` |
| Scoring, growth, ending presentation, result layout | No | g02 `scoring` (`scoring::*`), linked by `dg_gameplay_session` |
| Q6 `WB_GameMenu` native confirm/back/quit model | No | `game_menu_flow.*` (`dg::gameplay::menu_flow`) |
| Q8 native event-script effects | No | `native_script_effects.*` (`dg::gameplay::native_script_effects`) |

## 2. Files, targets, and tests

| Path | Purpose |
| --- | --- |
| `src/gameplay/main_game_session.h` / `.cpp` | Public API, evidence tables (`state_spec`, `transition_spec`), 22 state classes + `MapEntryState`, memory services, 5-field `SessionPolicies`, `MainGameSession`, deterministic `run_full_round_scenario` |
| `src/gameplay/main_game_trace_main.cpp` | Host-only CLI `dg_gameplay_session_trace full_round [--seed N] [--story-bundle PATH]`; executes the session scripts through `StoryScriptRunner` when `analysis/gameplay/story_bundle.json` is present (stdout trace unchanged); emits LF |
| `src/gameplay/story_script_runner.{h,cpp}` | fix12 F8 decoded EventScript executor: `dg::story::ScriptVm` over `analysis/gameplay/story_bundle.json` implementing `ScriptRunner` with `CBS_ScriptArgs` (RemainLife), OnCompleted/OnAborted callbacks and traceable command events |
| `src/gameplay/story_event_bridge.{h,cpp}` | fix12 R2-3 decoded-event bridge: `route_script_events()` replays each `ScriptExecution.events` stream through `EventRouter`, so the concrete services bound by `bind_runtime_services` (`RuntimeDialogueService`, `RuntimeAudioService`, `RuntimePresentationService`, `RuntimeGameplayService`, `RuntimeSaveService`) apply the decoded commands to `RuntimeState`; `StoryEventRouteSummary` exposes routed/unrouted/kind/category deltas |
| `src/gameplay/game_menu_flow.{h,cpp}` | Q6 deterministic `BCS_GameMenuWidget` / `WB_GameMenu` flow model |
| `src/gameplay/native_script_effects.{h,cpp,inc}` | Q8 native `StartMainGame`/`RestartMainGame`/`StartSearchMode`/`AchieveEnding`/`ShowEnding`/`HideEnding` effects; table generated by `tools/gameplay/gen_native_script_effects.py` |
| `src/gameplay/p87_agent43_fam_level_state.{h,cpp}`, `fam_skill_runtime.{h,cpp}`, `p16_agent37_fam_session.{h,cpp}` | p87 recovered level/round runtime mirrors (BCS_PlayerProgressSubsystem / BCS_GameLevelDataAsset), skill runtime, and FAM session (rule 0002 MultiplyGlassAlcohol x3 gauge, blessing/femme/cost hooks) |
| `tests/gameplay/test_main_game_session_evidence.cpp` | JSON cross-check of states/transitions, names/enums/factories, parser, services, policies, title helpers, trace hash |
| `tests/gameplay/test_main_game_session_flow.cpp` | Map entry, install, PlayDrinkToBoard, Shuffle/Trick/Glass, Bartender branches, SelectedGlassBoth/Cheer, SuggestChangeRules, DrawCard/ChoiseSkillItem |
<<<<<<< HEAD
| `tests/gameplay/test_main_game_session_results.cpp` | ReduceAlcohol, CustomDeck/1stCheers, CoinFlip T18/T19, Cheer bust routing, BustPlayer T23/T24/T25, BustBoth T27, GameOver G10/G11, Ending family (fix12 F7: localized Ending_01 message, sync CS_Battle_GameOver once, direct WB_GameOver, no GameOver transition, Ending_02 fallback), pause/menu blocking |
| `tests/gameplay/test_main_game_session_scenario.cpp` | Deterministic full-round golden (`562` trace entries, `32` ticks, hash `0518e3a233655d38`, other seed `41db792585b3d4c9`; p87 adds the `level_runtime` line and recovered L1R1 FamAlcoholMax=6 denominators; fix12 adds the BustPlayer CS_Battle_Lose `RemainLife=1` argument and WB_CoinFlip/WB_CoinFlipResult/WaitDelay(2.0) lines) |
| `tests/gameplay/test_story_script_runner.cpp` | fix12 F8 decoded-script runner tests: CS_Battle_Lose RemainLife 1/2/3 switch selection + StartSearchMode(Win=false), CS_EVENT_020_00 nested RunScript timers, CS_Battle_GameOver ending commands (fix12 F7: execution effects applied once to session progress/presentation), BustPlayer T23 pump/abort gating and RNG/fixed coin flip |
=======
| `tests/gameplay/test_main_game_session_results.cpp` | ReduceAlcohol, CustomDeck/1stCheers, CoinFlip T18/T19, Cheer bust routing, BustPlayer T23/T24/T25, BustBoth T27, GameOver G10/G11, Ending family, pause/menu blocking |
| `tests/gameplay/test_main_game_session_scenario.cpp` | Deterministic full-round golden (`576` trace entries, `32` ticks, hash `3a80607ffc002bcb`, other seed `4e4b5d9d06901372`; p87 adds the `level_runtime` line and recovered L1R1 FamAlcoholMax=6 denominators; fix12 adds the BustPlayer CS_Battle_Lose `RemainLife=1` argument and WB_CoinFlip/WB_CoinFlipResult/WaitDelay(2.0) lines plus the corrected F1/F2 T26/T27 result flow: default `bIsRecoverCoinFlip=false` takes Bust @6168 without WB_CoinFlip_C @4963, `MarkFamWon` polarity from original exe 0x144e0d530 selects the single async `CS_EVENT_010_00` on the fresh first win) |
| `tests/gameplay/test_story_script_runner.cpp` | fix12 F8 decoded-script runner tests: CS_Battle_Lose RemainLife 1/2/3 switch selection + StartSearchMode(Win=false), CS_EVENT_020_00 nested RunScript timers, CS_Battle_GameOver ending commands, BustPlayer T23 pump/abort gating and RNG/fixed coin flip |
>>>>>>> origin/agent-20/help-fix12
| `tests/gameplay/test_story_event_bridge.cpp` | fix12 R2-3 bridge tests: CS_Battle_GameOver / CS_Battle_Lose / CS_Battle_Glass_Wait_Select decoded event streams routed into RuntimeState ending, fade, audio, dialogue, search and save state; full-round 57-execution bridge summary (`unrouted_events == 0`) |
| `tests/gameplay/test_game_menu_flow.cpp` / `test_native_script_effects.cpp` | Q6 12/12 and Q8 17/17 helper tests |
| `analysis/gameplay/r15_full_round_trace.txt` | Committed current merged reference trace (576 entries, hash `3a80607ffc002bcb`, 34,823 bytes LF, SHA-256 `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`) |

Root `CMakeLists.txt` keeps `dg_gameplay_session`/`dg_gameplay_session_tests`
in `_dg_required_targets`; `tests/gameplay/CMakeLists.txt` registers the
session plus `gameplay.menu_flow`, `gameplay.native_script_effects` and
`gameplay.story_event_bridge` CTest entries.

## 3. Runtime model

### 3.1 Machine integration

`MainGameSession` owns a `std::shared_ptr<SessionContext>` and queues states on
an existing `dg::core::StateMachine` (d08): deferred `request_replace` /
`request_push` / `request_pop` / `request_clear` requests are applied in the
machine's apply phase; one `machine.step()` can chain on-enter transitions
until a state waits for input/events.

| Entry point | Behavior |
| --- | --- |
| `enter_from_map(machine, options)` | Pushes `MapEntryState` (G06-G09). Options examples: `"From=NewGame?"`, `"From=Continue?"`, `""` |
| `install(machine)` | Direct G09 entry: queues `Start` without map entry |
| `enter_state(machine, StateIndex)` | Debug/variant hook: pushes one gameplay state directly |
| `enter_ending(machine, ending_id)` | Host T29 test hook: pushes `1 -> Ending_01`, `2 -> Ending_02`, anything else `-> Ending` |
| `pump(machine)` | Completes deferred async scripts and applies `maybe_start_game_phase` |

Map entry (`MapEntryState::on_enter`):

1. Records `map_enter`, mirrors ReceiveBeginPlay (`start_camera_fade(1.0)`, `WB_SharedDialogue`, trace `begin_play`).
2. Parses `From` case-insensitively; keys are case-insensitive, values end at `?`:
   - `NewGame`: sets `b_is_event_scene=true`, runs `CS_EVENT_000_00` async; OnCompleted clears `bStartNewGame=false` (`clear_start_new_game`). (G06)
   - `Continue`: sets `b_is_event_scene=false`, runs `CS_Search_Continue` sync. (G07)
   - anything else/absent: records `direct_entry`, no script. (G08)
3. Calls `maybe_start_game_phase`: when `running_scripts == 0` and not yet started,
   records `start_game_phase` with the recovered body
   `BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase(+0x38) -> GA_MainGameState_Start Level=<0|1>`
   and replaces `MapEntryState` with `Start`. `FinishedOpening` defaults to `false`
   (Level=0); `BustBoth` T27 sets it `true` for its restart. With deferred async
   scripts (`complete_async_scripts_immediately=false`), the gate stays pending
   until `pump()`.

### 3.2 SessionContext mirrors and recovered inputs

`SessionContext` exposes the subsystem mirror fields (`main_game_director`,
`player`, `bartender`, `current_phase`, `glass_placement_handler`,
`board_glass_count`, `board_glasses`, `main_game_rule`, `current_turn`,
`b_is_finished_1st_cheer`, `b_is_reverse_glass_select`, `b_is_event_scene`,
`fam_rule_gauge`, `fam_rule_gauge_max`, `current_fam_skill`,
`pending_next_fam_skill`, `active_fam_rule_id`, `fam_rule_gauge_trigger_due`,
`forced_next_turn`, `game_level_index`, `unlocked_drinks`) plus runtime mirrors
(`active_state`, map fields, `awaiting_start_game_phase`,
`start_game_phase_started`, `level_exited`, `menu_blocked`, `running_scripts`,
`reroll_cost/reroll_count`, selections, intoxication/max, results, `last_*`)
and the ordered trace (`SessionTraceEntry{tick, sequence, action, state, detail}`).

p87 recovered level-data mirrors added to `SessionContext`: `level_epoch`,
`reroll_epoch_cache`, `reroll_cached_max`, `free_reroll_base`,
`free_reroll_bonus`, `price_scale`, `level_fam_alcohol_max`,
`level_round_count`, `hard_modifiers_active`; `StartState`,
`PlayDrinkToBoard` and `CustomDeck` refresh `fam_alcohol_max`, `reroll_cost`
(`GetCurrentFamAlcoholMax` `0x144df0df0`, `GetRoundCostBase` `0x144de6ab0`)
from the cooked `DA_GameLevel_01..05` round rows via
`p87_agent43_fam_level_state.{h,cpp}`. `fam_alcohol_max` defaults to the
recovered L1R1 value 6 (Hard/final level applies the recovered x1.5 modifier).
`reroll_cost` is the recovered base cost for the current level/round; the
charged cost comes from `GetRerollCost` `0x144df0c30` (D1 epoch cache, free
rerolls, difficulty multiplier) scaled by the active Fam rule
`MultiplyCostCoin` multiplier (`fam_session_spend_cost`).

Recovered branch inputs used by the p05 state handlers are plain context
fields with deterministic defaults: `glass_twice_player_tag=false`,
`glass_skip_player_tag=false`, `glass_twice_fam_tag=false`,
`glass_is_selected_by_player_and_bartender=true`, `coin_flip_rand_result=6`,
`coin_flip_fix_result_front=false`, `bust_coin_flip_fix_result=false`,
`bust_coin_flip_result=false`, `start_game_phase_finished_opening=false`.
`BustPlayer` (LP != 0) draws `bust_coin_flip_result` from `ctx.rng`
(`RandomBool()`) unless `bust_coin_flip_fix_result=true` fixes it to the
`bust_coin_flip_result` value; tests set these directly to exercise all
recovered branches.

`format_trace` renders `seq|tick|action|state|detail` lines; `hash_trace` is
FNV-1a 64-bit over the formatted trace (empty hash `cbf29ce484222325`).

### 3.3 Event ids

Gameplay event ids occupy the d08 gameplay range (`1000+`); menu events
(`kMenuConfirm=10`, `kMenuCancel=11`, `kMenuPause=12`, `kAppQuit=1`) are reused
so d07/r01 keep one mapping.

| Constant | Id | Origin |
| --- | ---: | --- |
| `kShuffleStart` / `kShuffleEnd` | 1000 / 1001 | `Bacchus.Event.Shuffle.Start` / `.End` |
| `kSkillMovieEnd` | 1002 | `Bacchus.Event.Skill.Movie.End` |
| `kGlassSelected` | 1003 | `Bacchus.Event.Glass.Selected`; payload `GlassSelection{slot, drink_id}` |
| `kGlassSelectedFam` | 1004 | `Bacchus.Event.Glass.Selected.Fam` |
| `kGlassReturnToDeck` | 1005 | `Bacchus.Event.Glass.ReturnToDeck` |
| `kTurnEnd` | 1006 | `Bacchus.Event.Turn.End` |
| `kDrank` | 1007 | `Bacchus.Event.Drank` |
| `kCoinFlipFinish` | 1008 | `Bacchus.Event.CoinFlip.Finish` |
| `kCoolOffFinish` | 1009 | `Bacchus.Event.CoolOff.Finish` |
| `kSkillItemHovered` / `kSkillItemUnHovered` / `kSkillItemSelected` | 1010 / 1011 / 1012 | Skill-item events in ChoiseSkillItem/BustBartender |
| `kInputNext` .. `kInputInteract` | 1013..1018 | `Bacchus.Input.*` |
| `kGameOverRetry` / `kGameOverTitle` | 1019 / 1020 | WB_GameOver choice dialog G10/G11 |
| `kReroll` | 1021 | RerollCost=10 on PlayDrinkToBoard/CustomDeck |

`event_type_name()` returns the trace tag (unknown ids -> `"Unknown"`).

### 3.4 Ending family and decoded ending command effects (fix12 F7)

`GA_MainGameState_Ending_01` (dead Blueprint asset, CDO `Ending ID=1` /
`Ending Name=敗北`) and `WB_Ending_Kari` are honored as a UI/widget flow
without a `GA_MainGameState_GameOver` state transition:

- `Ending_01State` creates/shows `WB_Ending_Kari`, sets `EndingID=1` and the
  localized message from text key `D7C4F3C04187C6B2839848BE2A35306E`
  (`アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`,
  matching the original text table source string; trace rows escape CR/LF).
- `WB_Ending_Kari` Construct runs `CS_Battle_GameOver` **synchronously, exactly
  once**, then sets the formatted `'Ending ID {ID}'` text (key
  `A277EB524F4944BE08AEC28EB59328A1`), records the recovered `Delay(5.0)` and
  `AchieveEnding(1)`, creates/shows `WB_GameOver` **directly once**, and removes
  `WB_Ending_Kari` from its parent. The state stays `Ending_01` (depth 1): no
  `transition to=GameOver`, no `GameOver` enter/growth rows, no second
  `CS_Battle_GameOver` call. T28 remains a UI/widget evidence row, not a state
  change.
- `Ending_02` is a CDO-only package (2 exports, no functions, Q2): it keeps the
  ending-family widget flow with Ending ID 2, achieved ending 2, and a
  formatted-ID fallback message (`Ending ID 2`) without a GameOver transition.
  The `Ending` template (`Ending ID=-1`) is unchanged.
- `SessionContext::apply_script_execution_effects()` consumes each
  `StoryScriptRunner` `ScriptExecution.events` stream exactly once (cursor +
  reentrancy guard, also flushed from `MainGameSession::pump()`), mapping
  recovered commands to session services: `achieve_ending` ->
  `ProgressService::achieve_ending(ending_id)` (deduped with the explicit
  WB_Ending_Kari call), `show_ending` -> `show_widget("WB_Ending")` +
  `WB_Ending.Heading`/`WB_Ending.Name` text keys + voice-key audio cue,
  `hide_ending` -> `hide_widget("WB_Ending")`, and `fade_in`/`fade_out` ->
  `PresentationService::start_camera_fade(duration)`. The hook adds no trace
  rows, so the full-round memory-runner vs `StoryScriptRunner` trace equality
  (568 entries, hash `aa251774ca587d40`) is preserved; the R2-3
  `route_script_events()` EventRouter bridge stays an independent post-hoc
  projection over `RuntimeState`.

## 4. State mapping (22 states)

`state_spec(StateIndex)` carries asset path, class path, CDO `StateName` (ja),
`NextStateAbilityClass` successor, b05 index 1..22, phase, status-check phase,
`bBlocksGameMenu`, `bEndsFamSkillOnBegin`, achievement stat, reroll cost, owned
tags, ending id and evidence string. The evidence test cross-checks the legacy
`state_machine.json` fields; the acceptance gate cross-checks p05 recovered
parity.

| # | State | Phase | Current handler behavior |
| ---: | --- | --- | --- |
| 1 | `Start` | `main_game_entry` | `WB_MainGame`, `round_index += 1`, player max alcohol 14, `bIsEventScene`, recovered p87 level refresh (`fam_alcohol_max` from `GetCurrentFamAlcoholMax` = 6 at L1R1, `reroll_cost` from `GetRoundCostBase` = 10 at L1R1, `level_runtime` trace), `GA_MainGame_UpdateDrunkEffect`; `CS_Battle_Start` sync; T01 replace to `PlayDrinkToBoard` (CDO Next). |
| 2 | `PlayDrinkToBoard` | `main_game_turn` | Tag `.State.PlayDrinkToBoard`, `RerollCost` from recovered `GetRoundCostBase` (10 at L1R1); `CS_Battle_Bottle_Wait_Select`; Accept runs `CS_Battle_Bottle_Confirm` and T02; Cancel runs `CS_Battle_Bottle_Cancel`; Reroll charges the recovered `GetRerollCost` D1 cache path scaled by the active Fam rule `MultiplyCostCoin` multiplier (rejects when short without advancing the cache, `reroll`/`reroll_rejected`). |
| 3 | `ShuffleDrinksOnBoard` | `main_game_turn` | Sends `Shuffle.Start`/`Shuffle.End`; builds 3 board glasses via `bar::build_turn_glasses` using recovered U01 (`Alcohol >= 4`); T03 replace to `SelectTrickCard`. |
| 4 | `SelectTrickCard` | `main_game_turn` | Tag `.State.SelectTrickCard`, `StatusCheckPhase=CardSelect`; `CS_Battle_Trick_Wait_Select`; `Input.Next`/Confirm -> `CS_Battle_Trick_Select_End`, sends `Skill.Movie.End`, selects trick id, T04. |
| 5 | `SelectGlassPlayer` | `main_game_turn` | Tags `.State.PlayerSelectGlass` + `.Camera.Mode.Near`, `StatusCheckPhase=GlassSelect`; `CS_Battle_Glass_Wait_Select`, `GA_Fam_WaitPlayerAction`; waits `Glass.Selected`, runs `CS_Battle_Glass_Selected`, broadcasts. T06 guard `glass_twice_player_tag && !glass_skip_player_tag` (`HasGameplayTag(Twice.Player) @1753`, `Level=1`) -> self replace T06 + `b_is_reverse_glass_select=true`; else T05 replace `SelectGlassBartender`. |
| 6 | `SelectGlassBartender` | `main_game_turn` | Tag `.Camera.Mode.Near`; `GA_Fam_SelectGlass`; waits `Glass.Selected.Fam`. `glass_twice_fam_tag` -> trace tag check + re-grant self-loop without a transition row (recovered `Twice.Fam`); else `Skip.Player` or `IsSelectedByPlayerAndBartender` -> T07 `SelectedGlassBoth`, false -> T08 `SelectGlassPlayer` (`K[53]`). |
| 7 | `SelectedGlassBoth` | `main_game_turn` | Tag `.Camera.Mode.Near`; plays `GlassToCenter`, records `wait_delay 0.2`, unconditionally pushes `Cheer` (T10, recovered `K[103] @2961`); waits `Turn.End`. On Cheer-safe pop (`on_resume`) restores active context and waits again; on first external `Turn.End` broadcasts it once (`K[26]`) then T09 replace `DrawCard` (`K[27]`). |
| 8 | `DrawCard` | `main_game_turn` | `bBlocksGameMenu=true`, `bEndsFamSkillOnBegin=true`; clears `current_fam_skill`/`pending_next_fam_skill`, shows `WB_MainGame_BeforeStart_V2` + `WB_MainGame_DrawCard`, `set_draw_cards`, `K[142]` hide_hand_cards, T11 to `SuggestChangeRules`. Pause ignored while active. |
| 9 | `SuggestChangeRules` | `main_game_turn` | Policy `suggest_rules_fast_path` selects T12 (resets `fam_rule_gauge`/`trigger_due`/`forced_next_turn`, `K[9]`/`K[10]`) or T13 host main path (`Fam_Idle` sequence, `bar::select_fam_rule` with deterministic RNG, `CS_Battle_FamRule_CutIn`, `CS_Battle_FamRule_Suggest`, `accept_fam_rule_suggestion` -> `bar::apply_fam_rule_activation`, host-assumed gauge reset, `AddCurrentTurn`, `CoolOff.Finish`, T13). Both replace `PlayDrinkToBoard`. Advisory seam: agent-36 decoded the Kismet predicate `BooleanOR(IsFamRuleGaugeFull(), ForceSuggest)` and noted host fast/main labels are an approximation pending fold; native helper bodies/ForceSuggest writer remain open. |
| 10 | `ChoiseSkillItem` | `main_game_reward` | Shows `WB_MainGame_SelectSkillItem`, `setup_skill_item_options`; `total_tp == 0` -> host default 1 + `start_select_skill_item` (`K[80]/K[81]`, exact native value unresolved); waits Hovered/Selected. Selected records `activate_skill` (ActiveSkills=true) T14 `K[124]`; Confirm records break `K[129]` T14; both replace `SuggestChangeRules`. |
| 11 | `ReduceAlcohol` | `main_game_turn` | Secondary flow only when `b_is_finished_1st_cheer`: `current_turn += 1` and broadcast `CoolOff.Finish` (`K[15]`/`K[17]`), else records skip; immediate T15 replace `PlayDrinkToBoard` (`K[1] @10`). |
| 12 | `CustomDeck` | `main_game_turn` | `RerollCost` from recovered `GetRoundCostBase`; `SetupDrinkDeck` via `bar::build_turn_glasses`; handles Reroll with the same recovered `GetRerollCost` spend path; T16 replace `1stCheers`. |
| 13 | `1stCheers` | `main_game_first_round` | Tag `.Camera.Mode.Near`; shuffle deck/add glass/`WB_PlayerAnimation`, `CurrentIndex=-1`; waits `Glass.Selected` or `Menu.Confirm` (default slot 0/drink 10), sets `first_cheers_index` and `b_is_finished_1st_cheer=true`; T17 replace `SelectGlassBartender`. |
| 14 | `CoinFlip` | `main_game_turn` | Tag `.State.CoinFlip`; presentation `WB_CoinFlip`/`WB_CoinFlipResult`/`Start CoinFlip`, broadcasts `CoinFlip.Finish`; `rand = fix_result_front ? 6 : coin_flip_rand_result`; `rand < 4` -> T19 `SelectGlassBartender`, else T18 `SelectGlassPlayer`. |
| 15 | `Cheer` | `main_game_turn` | `bBlocksGameMenu=true`; `CS_Battle_Cheers`, `CS_Battle_Judge_Start`; resolves both drinks via p04 bar rules (`resolve_glass_intoxication`, `evaluate_femme_blessing`, `apply_intoxication_delta`, `advance_fam_rule_gauge` scaling the gauge step by the active rule's recovered MultiplyGlassAlcohol magnitude: 0001 x2, 0002 x3); broadcasts `Glass.ReturnToDeck`/`Drank`, sets `b_is_finished_1st_cheer=true`; Busted selector T20/T21/T22; if safe records `cheer_safe` and pops to caller. |
| 16 | `BustPlayer` | `main_game_result` | Tag `.Camera.Mode.Near`, achievement `FAM_LOSE`; `GetLP == 0` -> T23 `CS_EVENT_020_00` async, waits OnCompleted/OnAborted then `GameOver`; `LP != 0` -> `CS_Battle_Lose` async with `RemainLife=GetLP()`, `WB_CoinFlip -> WB_CoinFlipResult IsFront=RandomBool()` + `WaitDelay(2.0)`, `bust_coin_flip_result`: false -> T24 record SearchMode transition, `SearchModeService::start(false, false)@3867`, `end_ability`, pop; true -> T25 `Shuffle(false)`, restart glasses, broadcast `Turn.End`, replace `ChoiseSkillItem`. |
<<<<<<< HEAD
| 17 | `BustBartender` | `main_game_result` | Tag `.Camera.Mode.Near`, achievement `FAM_WIN`; `CS_EVENT_010_00` async, `CS_Battle_Win` sync, victory coin via scoring (`evaluate_victory_coin_reward`, `ScoringHooks::victory_coin_reward`), `add_coin`, coin display + `WB_MainGame.Out Coin UI` (decoded `HideCoinUI`, not `hide_widget`; `CurveFloat_WinItemDrop` belongs to `Start Select Reward Item` @7302), `mark_fam_won`, sends `Turn.End`; T26 replace `ChoiseSkillItem`. |
=======
| 17 | `BustBartender` | `main_game_result` | Tag `.Camera.Mode.Near`, achievement `FAM_WIN`; default `bIsRecoverCoinFlip=false` takes Bust @6168: `mark_fam_won` returns true on the fresh save (original exe 0x144e0d530) and SwitchValue @4546 selects the single async `CS_EVENT_010_00` (@4410; repeat win false -> `CS_Battle_Win` @4429); WB_CoinFlip_C @4963 is only on the `bIsRecoverCoinFlip=true` recover path; decoded result commands run `ShowOverkillBonus`/`AddCoinBattleWin` (victory coin via scoring `evaluate_victory_coin_reward`, `ScoringHooks::victory_coin_reward`, `add_coin`, coin display, no `CurveFloat_WinItemDrop`)/`HideCoinUI` (calls `WB_MainGame.OutCoinUI`, not hiding the widget)/`HideOverkillBonus`/`ShowLevelUp`/`StartSearchMode`, then `Delay(3.0)`/Out Coin UI/`Turn.End`; T26 replace `ChoiseSkillItem`. |
>>>>>>> origin/agent-20/help-fix12
| 18 | `BustBoth` | `main_game_result` | Tag `.Camera.Mode.Near`; `CS_Battle_Draw` async (`K[4]`), records recovered restart chain, clears board glasses/slots, sets `start_game_phase_finished_opening=true`, records `StartGamePhase 0x144df8240 -> GA_MainGameState_Start`, T27 replace `Start` (recovered `RestartMainGame` resume; no longer terminal). Legacy `terminal` spec flag remains in b05 parity JSON. |
| 19 | `GameOver` | `game_over` | `CS_Battle_GameOver` async, `WB_GameOver`; growth via scoring `simulate_growth_transition` (`GetRunAlcoholConsumed` -> `AddBattleXP`), `AsyncSaveData`; retry label via `retry_text_override_key` (default empty -> scoring reference key), `WB_Choise` left `SYS_05BTN_END_000`, right `ResolveRetryButtonText(SYS_05BTN_TTL_000)`. Retry event -> fade 0.6, `reset_progress_for_new_game`, `AsyncSaveData`, `bStartNewGame = !challenge_choice_only`, `retry_open_level_options` (default F6 recovered precedence via `SessionContext::retry_*`: no GI/subsystem -> `From=NewGame?`, challenge (`challenge_choice_only` or `+0x3f0 == 1`) -> `""`, continue `+0x1b7` -> `From=Continue?`, block `+0x1d4`/`+0x1b5` -> `""`, else `From=NewGame?`), `OpenLevel LV_Sandbox_MainGame` (G10), clear. Title event -> fade 0.6, `OpenLevel Boot From=Menu?` (G11), clear. |
| 20 | `Ending` | `ending` | Template host seam (`Ending ID=-1`): `ending_template`, no successor; entered for unknown ids via `enter_ending`. Event-script endings are Q8 `AchieveEnding`/`ShowEnding`/`HideEnding` IDs 1..11; Blueprint Ending assets have zero external refs and T29 inbound trigger stays blocked. |
| 21 | `Ending_01` | `ending` | `Ending ID=1` host parity seam: `WB_Ending_Kari` + localized message key `D7C4F3C04187C6B2839848BE2A35306E` (CDO name 敗北), `CS_Battle_GameOver` sync once, `'Ending ID 1'`, `Delay(5.0)`, `AchieveEnding(1)`, direct `WB_GameOver` create/show once, `WB_Ending_Kari` RemoveFromParent; stays `Ending_01` (no T28 state transition). Blueprint asset unreferenced (`B-T29-BLUEPRINT-ENDING-TRIGGER`). |
| 22 | `Ending_02` | `ending` | `Ending ID=2` CDO-only child of `Ending_C`; host growth-screen/retry-map seam (`resolve_ending_presentation`) + ending-family widget flow with `Ending ID 2` fallback message and achieved ending 2 (no GameOver transition, Q2 hypothesis); Blueprint asset unreferenced. |

CDO facts cross-checked in tests: `bBlocksGameMenu` true only on `DrawCard`
and `Cheer`; `bEndsFamSkillOnBegin` true only on `DrawCard`;
`StatusCheckPhase` `CardSelect`/`GlassSelect` on `SelectTrickCard`/
`SelectGlassPlayer`; `RerollCost=10` on `PlayDrinkToBoard`/`CustomDeck`;
achievement stats `FAM_LOSE`/`FAM_WIN`; ending IDs -1/1/2.

## 5. Transition mapping (42 rows)

`transition_spec(id)` exposes all 42 rows. `state_machine.json` remains the
legacy b05/b16 evidence table pinned by the evidence test; p05 recovered
statuses are now represented in `TransitionConfidence` and the acceptance
parity gate. Counts: **39 `Confirmed`**, T12 `ConfirmedCallPartialGuard`, G13
`ConfirmedDevPath`, T29 `BlockedReclassified`; legacy b05 labels
(`ConfirmedCallHypothesizedCondition`/`Hypothesized`) are retained in the enum
for API compatibility.

| ID | Route | p05 status | Implemented behavior / evidence |
| --- | --- | --- | --- |
| T01 | Start -> PlayDrinkToBoard | confirmed | `CS_Battle_Start` then T01 (`Start K[62]/K[64]`, CDO Next). |
| T02 | PlayDrinkToBoard -> ShuffleDrinksOnBoard | confirmed | Accept + `CS_Battle_Bottle_Confirm` (`K[203] @5991`); `bIsFinished1stCheer` read `K[201]`. |
| T03 | ShuffleDrinksOnBoard -> SelectTrickCard | confirmed | `GiveAbilityAndActivateOnceOnDirector(SelectTrickCard)` (`K[27] @1093`). |
| T04 | SelectTrickCard -> SelectGlassPlayer | confirmed | `TransitionToNextState` after trick select (`K[155] @4002`). |
| T05 | SelectGlassPlayer -> SelectGlassBartender | confirmed | `GiveAbilityAndActivateOnceWithEventData` (`K[44] @1548`); taken when T06 guard false. |
| T06 | SelectGlassPlayer -> SelectGlassPlayer | confirmed | `HasGameplayTag(Twice.Player)` `OnHasTag @1753`; `Skip.Player` fast path goes T05; host self-replace Level=1. |
| T07 | SelectGlassBartender -> SelectedGlassBoth | confirmed | `IsSelectedByPlayerAndBartender` true or `Skip.Player` -> `SelectedGlassBoth_C` (`K[57] @1995`). |
| T08 | SelectGlassBartender -> SelectGlassPlayer | confirmed | `IsSelectedByPlayerAndBartender()` false -> `SelectGlassPlayer_C` (`K[53] @1722`); `Twice.Fam` is self loop `GA_Fam_SelectGlass_C`. |
| T09 | SelectedGlassBoth -> DrawCard | confirmed | Turn.End wait/forward `K[12]@219`, `K[26]@536`, `TransitionToNextState K[27]@729`. |
| T10 | SelectedGlassBoth -> Cheer | confirmed | Unconditional `WaitDelay(0.2)` -> `OnFinish_1A2F@3213` -> `GiveAbilityAndActivateOnceWithEventData(Cheer_C) @2961`. |
| T11 | DrawCard -> SuggestChangeRules | confirmed | draw finish + `TransitionToNextState` (`K[140] @4074`). |
| T12 | SuggestChangeRules -> PlayDrinkToBoard | confirmed_call_partial_guard | Fast/reset branch (`ResetFamRuleGauge K[9] @234`, `K[10] @266`); host policy `suggest_rules_fast_path` (default false). p05 JSON keeps partial-guard status; agent-36 Kismet decode recorded in doc, native helper bodies/ForceSuggest writer open. |
| T13 | SuggestChangeRules -> PlayDrinkToBoard | confirmed | Main host suggestion branch (`select_fam_rule`, `CS_Battle_FamRule_CutIn`, `CS_Battle_FamRule_Suggest`, `accept_fam_rule_suggestion`, `AddCurrentTurn`, `CoolOff.Finish K[178]`, `K[113] @2961`). |
| T14 | ChoiseSkillItem -> SuggestChangeRules | confirmed | SkillItem.Selected or loop exit/break (`K[94]/K[124]/K[129]`). |
| T15 | ReduceAlcohol -> PlayDrinkToBoard | confirmed | Immediate `TransitionToNextState` (`K[1] @10`); secondary `AddCurrentTurn`/`CoolOff.Finish` when `bIsFinished1stCheer`. |
| T16 | CustomDeck -> 1stCheers | confirmed | `SetupDrinkDeck` then transition (`K[2]`, `K[3]`, CDO Next). |
| T17 | 1stCheers -> SelectGlassBartender | confirmed | Glass select activates `SelectGlassBartender_C` (`K[84]`). |
| T18 | CoinFlip -> SelectGlassPlayer | confirmed | `RandResult >= 4` (`FixResult.Front` forces 6) -> `SelectGlassPlayer_C` (`K[76]`/`K[11]`). |
| T19 | CoinFlip -> SelectGlassBartender | confirmed | `RandResult < 4` (1..6) -> `SelectGlassBartender_C` (`K[11] @188`). |
| T20 | Cheer -> BustPlayer | confirmed | `Busted` selector `K2Node_Select`: player only (`K[12] @201`). |
| T21 | Cheer -> BustBartender | confirmed | `Busted` selector: bartender only. |
| T22 | Cheer -> BustBoth | confirmed | `Busted` selector: both. |
| T23 | BustPlayer -> GameOver | confirmed | `EqualEqual_IntInt(GetLP,0)` true (`K[45]@943`, `K[141]@3784`) -> `CS_EVENT_020_00` async -> `GameOver_C@100`. |
| T24 | BustPlayer -> SearchMode sub-loop | confirmed | LP!=0 K2 `CS_Battle_Lose` coin false -> `Bust` -> `SearchModeSubsystem:Start(false,false)@3867` -> `K2_EndAbility@1988`; host calls `SearchModeService::start(false,false)` and pops. |
| T25 | BustPlayer -> ChoiseSkillItem | confirmed | LP!=0 K2 coin true -> `Shuffle(false)@3965`, restart glasses `@2504`, `Turn.End@2857`, `ChoiseSkillItem_C@3070`. |
| T26 | BustBartender -> ChoiseSkillItem | confirmed | `Turn.End` (`K[28] @875`) then `ChoiseSkillItem_C` (`K[30] @1088`). |
| T27 | BustBoth -> Start (restart) | confirmed | `CS_Battle_Draw` export18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> `StartGamePhase` `0x144df8240`/`0x144dd6b90` -> `GA_MainGameState_Start`; implemented in `BustBothState`. |
| T28 | Ending_01 -> WB_GameOver (UI) | confirmed (widget hook, no state change) | `WB_Ending_Kari` creates `WB_GameOver` directly after `CS_Battle_GameOver`, Delay(5.0) and `AchieveEnding` (33 exprs); host stays in `Ending_01` (fix12 F7 removed the legacy `to=GameOver` replace and second script run); Ending_02 follows the same widget flow via Q2 seam. |
| T29 | Ending trigger -> Ending_01/02 | blocked_reclassified | Blueprint Ending assets have zero external refs; shipped endings are event-script `AchieveEnding`/`ShowEnding` IDs 1..11. Inbound Blueprint trigger remains blocked (`B-T29-BLUEPRINT-ENDING-TRIGGER`); host `enter_ending` is a test-only seam. |
| G06 | Map -> CS_EVENT_000_00 (NewGame) | confirmed | `From=NewGame?`; OnCompleted clears `bStartNewGame=false` (`LV K[8]-K[39]`). |
| G07 | Map -> CS_Search_Continue (Continue) | confirmed | `From=Continue?` (`LV K[11]/K[12]/K[31]`). |
| G08 | Map -> StartGamePhase (direct) | confirmed | absent/other `From` -> `StartGamePhase` only (`LV K[13]-K[15]`); BeginPlay fade/dialogue kept separate. |
| G09 | StartGamePhase -> Start | confirmed | Base `0x144dd6b90` guards `+0x58`, sets it, calls peer EndGamePhase, broadcasts `OnStartGamePhase`; `BP_Drinker_Player @1209` grants `GA_MainGameState_Start_C` with `Level=FinishedOpening?1:0`; implemented in `maybe_start_game_phase` (host queue + trace, no legacy policy). |
| G10 | WB_GameOver -> LV_Sandbox_MainGame (Retry) | confirmed | Retry event: fade 0.6, reset/save, `bStartNewGame`, `retry_open_level_options` (default F6 precedence: challenge -> `""`, `+0x1b7` -> `From=Continue?`, `+0x1d4`/`+0x1b5` -> `""`, else `From=NewGame?`), `OpenLevelBySoftObjectPtr` (`K[40]-K[47]`). |
| G11 | WB_GameOver -> Boot (Title) | confirmed | Title event: fade 0.6, `OpenLevel Boot From=Menu?` (`K[49] @1594`). |
| G13 | Boot -> LV_Sandbox_MainGame shortcut | confirmed_dev_path | Not wired as normal path: normal startup preloads `LoadAsset @216` only; `OpenLevelBySoftObjectPtr @379` is `DevelopmentBuild()`-gated `InpActEvt_Two @1319` one-shot. |

Not routed by this controller (r11 owns): G01 Boot->Title, G02/G03/G04 Title
launch options, G05 Quit, G12 difficulty selection. Title handoff helpers
`begin_new_game_from_title`/`begin_continue_from_title` return the G02/G03
option strings; G13 remains dev-only evidence.

## 6. Policy seams and removed legacy policies

`SessionPolicies` now has **5 fields**. Defaults are merged in the
`MainGameSession` constructor when a caller leaves a field empty. Four policy
fields are the documented residual advisory seams allowed by the acceptance
gate; the fifth is an observer.

| Policy | Transition / question | Default | Status |
| --- | --- | --- | --- |
| `suggest_rules_fast_path(const SessionContext&)` | T12 vs T13 branch | `false` (T13 host path) | **Advisory seam.** Kismet predicate `BooleanOR(IsFamRuleGaugeFull(), ForceSuggest)` decoded (agent-36); native helper bodies / `ForceSuggest` writer and exact host branch mapping remain open. |
| `accept_fam_rule_suggestion(const SessionContext&, int rule_id)` | T13 accept/reject | `rule_id > 0` | **Advisory seam.** `PayFamRuleChangeCost` / coin/cost predicate unresolved beyond recovered Kismet call sites. |
| `retry_open_level_options(const SessionContext&)` | G10 options | F6 recovered precedence (`rec_scoring::get_retry_open_level_options` over `SessionContext::retry_*`) | **Recovered default** (still overridable). `GetRetryOpenLevelOptions` `0x144e65a70` + thunk `0x144d208e0` byte-pinned by `tools/parity/fix12_agent22_retry_open_level_options.py`: no GI/subsystem -> `From=NewGame?`; challenge (`challenge_choice_only` or subsystem `+0x3f0 == 1`) -> `""`; `+0x1b7` -> `From=Continue?`; `+0x1d4`/`+0x1b5` -> `""`; else `From=NewGame?`. Live writer timing remains `B_RETRY_OPTION_BYTES`. |
| `retry_text_override_key(const SessionContext&)` | WB_GameOver retry label (Q6/U16) | `""` -> scoring reference key | **Advisory seam.** `ResolveRetryButtonText` override key U16 unresolved; `SYS_05BTN_END_000` is GameOver left/title text (`WB_GameOver K[97]`); `WB_GameMenu` confirms use `SYS_05BTN_MNU_040/041` and TitleButton `SYS_05BTN_MNU_012`. |
| `on_state_entered(SessionContext&, StateIndex)` | observer for UI/r14 | none | Host observer seam (not a blocker). |

Removed legacy b05 policies (no longer fields in `SessionPolicies`):
`should_launch_cheer` (T10 now unconditional), `player_glass_reselect` (T06
tag guard), `both_glass_selected` (T08 switch guard plus `Twice.Fam` loop),
`coin_flip_bartender_first` (T19 `RandResult<4` with `FixResult.Front`),
`bust_player_decision` (T23/T24/T25 recovered branch), and `start_game_phase`
(G09 queues `Start` directly with recovered trace). `BustPlayerDecision` enum
and `bust_player_decision_name` remain only for API compatibility.

Rule/scoring hooks forwarded unchanged: `ctx.rule_hooks` (9 `ActiveBlocked`
members in `bar_rules.h`, 6 removed), `scoring_hooks.victory_coin_reward`,
`scoring_hooks.resolve_retry_text`, and optional `bar_catalog` /
`scoring_catalog` overrides.

## 7. Services (mockable)

| Interface | Methods | Memory adapter |
| --- | --- | --- |
| `ScriptRunner` | `run_script(id, async, done)`, `run_script(ScriptRequest{script_id, async, args}, done, on_aborted)`, `pump()`, `has_pending()` | `MemoryScriptRunner(complete_immediately=true)` records `Call{script, async, args}`, can defer async completion; `StoryScriptRunner` runs the decoded EventScript through `dg::story::ScriptVm` with `CBS_ScriptArgs` and exposes executed command events. Its default host evaluator reads the 38 `BCS_ChobiCondition_*` providers over `condition_state()` (`dg::event_runtime::RuntimeState`, seeded per call by matching `ScriptRunArgs.Ints` keys); `options.evaluate_runtime_conditions=false` restores the always-false fallback. `run_full_round_scenario(seed, runner)`, `dg_playthrough`, `RuntimeEngine::launch_gameplay` and `dg_gameplay_session_trace` wire `StoryScriptRunner` over `analysis/gameplay/story_bundle.json`; the record-only memory runner remains only the unit-test/default fallback |
| `ProgressService` | LP, coin, fam_won, run alcohol, XP/level, endings, reset, save, start-new-game flag, difficulty, level-advance flag | `MemoryProgressService` (`ProgressSnapshot`: LP=3 host default, level=1, `current_game_level=1`, difficulty Normal; `add_battle_xp` forwards `current_game_level` so game level 5 forces Hard XP thresholds) |
| `PresentationService` | widget show/hide, text, audio, sequence, camera mode/fade, choice dialog, coin display, draw cards | `MemoryPresentationService` records `Event{kind, detail}` |
| `SearchModeService` | `start(arg_a, arg_b)` | `MemorySearchModeService` records calls |
| `MapNavigationService` | `open_level_by_soft_object_ptr(map, absolute, options)` | `MemoryMapNavigationService` records G10/G11 requests |
| `GameMenuService` | `open_game_menu()` | `MemoryGameMenuService` counts opens |

Pause handling: `SessionStateBase::handle_event` intercepts pause before the
state handler. When `ctx.menu_blocked` (set from `spec.blocks_game_menu` on
enter: `Cheer`, `DrawCard`) it records `menu_blocked ... pause_ignored`;
otherwise it records `open_game_menu` and calls `game_menu->open_game_menu()`.
`ctx.menu_blocked` is restored on every transition.

## 8. Integration hooks for r11 and r14

r14 `ScriptRunner` adapter: implement `run_script` to map the clean-room script
ids in `analysis/gameplay/event_scripts.json` to `ScriptLibrary` paths and run
`RuntimeAdapter::run_script`; complete async callbacks from `pump()` so map
entry waits for `CS_EVENT_000_00` before `Start` (G06/G09). `SessionContext`
exposes services and mirror fields (`b_is_finished_1st_cheer`,
`b_is_event_scene`, `b_is_reverse_glass_select`, `current_turn`, `round_index`,
`fam_rule_gauge`, `active_fam_rule_id`, `board_glass_count`,
intoxication/maxima, etc.) for script condition providers. No r15 code includes
r14 headers.

r11 title handoff: `begin_new_game_from_title(context, difficulty)` calls
`start_new_game_with_difficulty` + `set_b_start_new_game(true)` and returns
`"From=NewGame?"`; `begin_continue_from_title(context)` calls
`prepare_normal_continue_from_title` and returns `"From=Continue?"`. Challenge
options are passed directly to `enter_from_map`; unknown `From` values map to
G08 cleanly. Boot/title paths G01-G05/G12/G13 stay in r11.

## 9. Deterministic full-round scenario

`run_full_round_scenario(seed)` drives map entry `From=NewGame?` -> G09 ->
Start -> six turn loops (six safe/drink rounds covering T12/T13, T14,
BustBartender T21/T26, BustPlayer T25 with LP remaining, BustPlayer T23 with LP
0) -> GameOver -> Retry G10 clear. The host scenario policy takes the T12 fast
path when `cheer_count % 3 != 0`, forcing the T13 main path after the third
Cheer. p87 level runtime refreshes the Start-state `fam_alcohol_max`
(L1R1 = 6) and `reroll_cost` (10) and records the `level_runtime` trace line;
p86 removed the synthetic 100-coin victory hook so BustBartender uses the
recovered CalcVictoryCoinReward default (base=0, coins=0).

Reference command from repo root (build dir `C:\dgps4-a20\build-p15`):

```powershell
..\build-p15\bin\dg_gameplay_session_trace.exe full_round > $env:TEMP\p15_trace.txt
```

Observed merged p87+p95+fix12 output (LF bytes, header `scenario=full_round` + 576 entries +
trailers):

| Metric | Value |
| --- | --- |
| Trace entries | 576 (`format_trace` lines) |
| Ticks | 32 |
| Trace hash (FNV-1a 64) | `3a80607ffc002bcb` |
| CLI file size / SHA-256 | 34,823 bytes / `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e` |
| Seed 12345 hash | `4e4b5d9d06901372` (same 576 entries/32 ticks, different text/hash) |
| Visited states (first visit) | `MapEntry, Start, PlayDrinkToBoard, ShuffleDrinksOnBoard, SelectTrickCard, SelectGlassPlayer, SelectGlassBartender, SelectedGlassBoth, Cheer, DrawCard, SuggestChangeRules, BustBartender, ChoiseSkillItem, BustPlayer, GameOver` |
| Transition entries | 57 total: T01=1, T02=6, T03=6, T04=6, T05=6, T07=6, T09=3, T10=6, T11=3, T12=4, T13=1, T14=2, T20=2, T21=1, T23=1, T25=1, T26=1, G10=1 |
| Map-entry marker (first lines) | `from_option ... From=NewGame branch=NewGame`, `script CS_EVENT_000_00 async`, `clear_start_new_game ... bStartNewGame=false`, `start_game_phase ... StartGamePhase 0x144dd6b90 -> OnStartGamePhase(+0x38) -> GA_MainGameState_Start Level=0` |

`analysis/gameplay/r15_full_round_trace.txt` is refreshed from the merged
p87+p95+fix12 CLI (`dg_gameplay_session_trace full_round`) to the 576-entry golden
above. This tree combines agent-50's corrected F2 MarkFamWon polarity (fresh
save returns TRUE -> CS_EVENT_010_00 @4410), agent-30's F2 gate/cross-review
(default `bIsRecoverCoinFlip=false` takes @6168 Bust -> MarkFamWon @4349 ->
RunScriptAsync @4546 and never creates `WB_CoinFlip_C` @4963; HideOverkillBonus
is its own unconditional flag; unsupported CurveFloat_WinItemDrop removed) and
agent-20's HideCoinUI correction (`BP_ChobiCommand_HideCoinUI_C` invokes the
`WB_MainGame` widget function `OutCoinUI()` instead of hiding `WB_MainGame`).
The older r15/r15-p87/p95 traces are historical only. With fix12 F8 the same run
executes the 56 dispatched session scripts through `StoryScriptRunner` over the
decoded bundle: `script_executions=56`, `script_commands_executed=974`,
`script_faults=0` (reported by `dg_playthrough` and asserted by
`tests/gameplay/test_story_script_runner.cpp` and
`tests/ps4_app/test_runtime_engine.cpp`; T26's single async CS_EVENT_010_00 runs
59 decoded commands including the W1 FamOverkill If_1 Then branch from
agent-51), while stdout remains byte-identical to the committed golden. `StoryScriptRunner` evaluates every decoded
`BCS_ChobiCondition_*` predicate over a `dg::event_runtime::RuntimeState`
snapshot (all 38 providers; explicit `set_host_evaluator` overrides and
`ScriptRunArgs.Ints` overlay the matching fields) and uses `Value=1` when an
export omits `Value` (original ctors `0x144d92740`/`0x144d91930`/`0x144d90a20`/
`0x144d90c90`/`0x144d916e0` write `Op=0`, `Value=1`), so `CS_Battle_Win`
`Switch_0` takes `CurrentPhase==0` (case export 130) in the default scenario. A script that is missing from the bundle,
faults, or stops before `VmStatus::Finished` is never reported as completed:
`StoryScriptRunner::run_script` records it in `aborted()`, fires the
`on_aborted` callback (falling back to `done` only when no abort handler was
supplied), and `SessionContext` writes the `script_aborted` trace row, so the
BustPlayer T23 `RunScriptAsync(CS_EVENT_020_00)` gate distinguishes the
original `OnAborted_8DE` path from `OnCompleted_8DE`.

## 10. Tests and verification

- `ctest --test-dir work\build-fix12-a20 -j 8`: **201/201 passed** (full host
  suite on the merged fix12 F1/F2 tree).
- Session target `dg_gameplay_session_tests`: **40/40** tests; evidence,
  flow, results, decoded-script runner (fix12 F8), and scenario golden with
  576 entries/32 ticks/hash `3a80607ffc002bcb`, seed sensitivity, all 57
  transition counts. `dg_scoring_tests` **17/17** tests (overkill
  Show/Hide flag checks).
- Helper targets: `dg_game_menu_flow_tests` **12/12**,
  `dg_native_script_effects_tests` **17/17**, `dg_bar_rules_tests` **19/19**,
  `dg_bar_runtime_tests` **7/7**.
- p05 artifact validator: `bar-state-machine validate: checks=870 failures=0
  transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774`
  + `PASS`; `tests/gameplay/test_bar_state_machine.py` 32 tests PASS.
- p04/p05 acceptance gate (`tools/gameplay/p15_agent56_acceptance_gate.py`):
  `SUMMARY checks=14 passed=14 failed=0 p05_failed=0 p04_failed=0
  failure_messages=0 advisories=4 RESULT=PASS`; baseline p05 JSON sha
  `1608043810...`, p04 units 8/14/2, RuleHooks 9/6/16, SessionPolicies 5 with
  exactly 4 documented advisory seams.
- p04 drift/evidence: `gen_bar_rules_data.py --check` (64743 B sha
  `4877412047...`), `verify_bar_rules_recovered.py --check` (24 units, 472
  vectors, 66 fns/signatures, 38 blueprints, 9 rank maps),
  `gen_native_script_effects.py --check` (24 scripts, 58 commands, output sha
  `9e2775791c0b...`), `verify_p15_agent48_q6.py` PASS 115/0 anchors=11,
  `verify_p15_agent48_q8.py` PASS 318/0 anchors=12,
  `audit_rule_hooks_p15.py` exit 0 failures=0 warnings=4.
- p14 parity: `python tools\gameplay\p15_bar_parity.py check` ->
  `PASS drift=ok manifest=ok gate=PASS entries=2 passed=2 compared=520
  mismatches=0` (472 p04 bar-rule cases/66 fns + 46 p05 state vectors).
- Python test suites: 221 unit tests OK (skipped=2) across p15 helper/owner
  suites; 7 parity tests OK; 11 rev tests OK (skipped=1).
- Helper live-exe verification ran on helper VMs with the original cache
  (agent-2 66/66 signatures + 27/27 assets + 153/153 cites + 30/30 anchors;
  agent-10 86/86 anchors/110 vectors; agent-25 199 checks/116 vectors;
  agent-46 27 functions/8 traces; agent-52 870/0 + 153/153 + 30/30). This VM's
  `C:\dgps4-cache` is absent, so local `p15_agent2_live_verify.py --check`
  cannot run here (exits 2 with cache-missing error); offline artifacts and
  hashes are verified.

## 11. Open blockers and next steps

### Residual advisory policy seams (3 open; G10 default recovered by fix12/F6)

1. `suggest_rules_fast_path` / T12/T13: fold agent-36's full Kismet decode
   (`BooleanOR(IsFamRuleGaugeFull(), ForceSuggest)`, true -> Suggest Rule flow,
   false -> Idle/skip; ResetFamRuleGauge after suggestion) into a revised p05
   contract/session default and re-baseline T12 status in a follow-up task.
2. `accept_fam_rule_suggestion` / T13: resolve `PayFamRuleChangeCost` and the
   exact accept/reject coin predicate (writer/callers) before removing the seam.
3. `retry_open_level_options` / G10: **default recovered in fix12/F6** — original
   impl `0x144e65a70` + thunk `0x144d208e0` and `ChallengeCheck` `0x144e0c370`
   are byte-pinned by `tools/parity/fix12_agent22_retry_open_level_options.py`
   (evidence `reports/evidence/fix12/agent22/retry_open_level_options_probe.json`
   + disasm); default policy delegates to `rec_scoring::get_retry_open_level_options`.
   Remaining live check: subsystem `+0x1b7/+0x1d4/+0x1b5` writer timing
   (`B_RETRY_OPTION_BYTES`).
4. `retry_text_override_key` / U16: resolve `ResolveRetryButtonText` override
   behavior (p04 U16 blocker) plus CS_Menu_Exit direct trigger (Q6 residual).

### p05 locked JSON baseline blockers (`bar_state_machine_recovered.json` stays immutable)

- `B-Q3-EXTERNAL-CALLERS`: locked JSON retains the blocker; agent-52's
  3672-package NameMap/ImportMap/ExportMap scan (0 failed) enumerated external
  refs (zero for CoinFlip/CustomDeck/ReduceAlcohol; only `CustomDeck ->
  1stCheers` CDO imports and `DA_LevelLook_L4` soft paths for 1stCheers) and
  decoded `TransitionToNextState 0x144e03940` reading per-state
  `NextStateAbilityClass` at `+0x490` through resolver `0x144d38f20`. Runtime
  activation observation of the four orphan state abilities remains the only
  possible next probe.
- `B-UFS-STARTSEARCHMODE-COMMAND`: locked JSON retains the blocker; agent-52
  resolved `BCS_ChobiCommand_StartSearchMode 0x144d74b00`:
  `cmd+0x98 Win -> arg1 (edx)`, `cmd+0x99 EventScene -> arg2 (r8d)`, ctor
  defaults `Win=true, EventScene=false`. Implemented in
  `native_script_effects.*` and tested (6 command instances: CS_Battle_Lose
  export24 false,false; CS_Battle_Win 70/71/72 defaults true,false;
  CS_EVENT_000_00 export29 EventScene=true true,true rejected by arg2 guard;
  CS_EVENT_010_00 export28 defaults true,false). P05 JSON remains immutable.
- `B-T29-BLUEPRINT-ENDING-TRIGGER`: remains explicitly blocked (no inbound
  Blueprint trigger found); shipped event-script endings via Q8
  `AchieveEnding`/`ShowEnding`/`HideEnding` IDs 1..11 are implemented/tested.
  fix12 F7 additionally applies those decoded ending commands end-to-end to
  session `ProgressService`/`PresentationService` through
  `SessionContext::apply_script_execution_effects()` when they run under
  `StoryScriptRunner` (CS_Battle_GameOver verified), and fixes the
  `Ending_01`/`WB_Ending_Kari` widget flow; live-original/console capture of
  those visuals remains PENDING.
- `B-HELPER-SYMBOLS`: engine helper names (`0x144cec630`, `0x142892ed0`,
  `0x142978a40`, `0x144df2400`/`0x144df8000`, `0x144484390`, etc.) remain
  unnamed; behavior is modeled at the event level in Q6/Q8 modules.

### p04 resolved/partial/blocked register (16 unresolved)

8 resolved units (U01, U02, U10, U11, U13, U15, U22, U23) have no RuleHooks
seam. Remaining: partial U03, U04, U05, U06, U07, U08, U09, U12, U14, U18,
U19, U20, U21, U24; blocked U16 (Search modes 4/5, SelfDestruct 0003,
disabled 0005/0016) and U17 (buff tick timing/AutoRemoveRemainTurn). See
`bar_rules_refactor.md`, `bar_rules_recovered.md`, and the helper reports
(agent-25 U19, agent-46 U24, agent-45 U03, agent-30 U09, etc.) for per-unit
next probes; 13 exported helper functions are intentionally not yet wired into
production paths (audit warnings list U05/U07/U09/U12/U14/U21 slices).

PS4 console execution of this controller remains PENDING (host-side C++17 +
Python verification only; no PS4 hardware evidence claimed).
