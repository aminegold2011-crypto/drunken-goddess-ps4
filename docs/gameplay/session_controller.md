# Main-game session controller (r15)

Status: implemented clean-room host/PS4-portable controller for the b05-reconstructed
main-game state machine. Source of truth: [`analysis/gameplay/state_machine.json`](../../analysis/gameplay/state_machine.json)
and [`docs/gameplay/state_machine.md`](state_machine.md) (22 states, 42 transitions).
No iOS-port repository, code, report, or asset was consulted. No original game
files are committed.

## 1. Scope and boundaries

| Area | Owned by r15? | Notes |
| --- | --- | --- |
| 22 `BCS_MainGameStateAbility` states on the d08 `StateMachine` | Yes | `src/gameplay/main_game_session.*` |
| `LV_Sandbox_MainGame` map-entry flow G06-G08 + G09 gate | Yes | `MapEntryState`, `parse_map_entry_options`, `maybe_start_game_phase` |
| GameOver growth/save/choice dialog + Retry (G10) / Title (G11) | Yes | `GameOverState`; scoring formulas come from g02 |
| Ending family `Ending` / `Ending_01` / `Ending_02` (T28/T29 seam) | Yes | `MainGameSession::enter_ending` |
| Pause / `WB_GameMenu` gate (`bBlocksGameMenu` on Cheer and DrawCard) | Yes | `SessionStateBase::handle_event` |
| Script execution (`CS_*` scripts) | No | `ScriptRunner` service seam; r14 `RuntimeAdapter`/`ScriptVm` adapter plugs in here |
| Story/script VM | No | r14 owns `src/event_runtime` + `src/runtime` `ScriptVm`; r15 does not re-implement it |
| Boot / Title menu (G01-G05, G12, G13) | No | r11 owns the title/boot flow; r15 exposes title handoff helpers and map-entry parser |
| Pure drink/bust/gauge rules | No | g01 `bar_rules` (`bar::*`), linked by `dg_gameplay_session` |
| Scoring, growth, ending presentation, result layout | No | g02 `scoring` (`scoring::*`), linked by `dg_gameplay_session` |

Every unresolved b05 branch (Q1-Q8) is isolated behind a policy callback or a
service interface. No hypothesized branch is hard-wired as if confirmed.

## 2. Files, targets, and build wiring

| Path | Purpose |
| --- | --- |
| `src/gameplay/main_game_session.h` / `.cpp` | Public API, evidence tables (`state_spec`, `transition_spec`), 22 state classes + `MapEntryState`, memory services, default policies, `MainGameSession`, deterministic `run_full_round_scenario` |
| `src/gameplay/main_game_trace_main.cpp` | Host-only CLI `dg_gameplay_session_trace full_round [--seed N]`; emits LF on all platforms |
| `src/gameplay/CMakeLists.txt` | Defines `dg_gameplay_session` (guarded by `dg_core_state`, `dg_bar_rules`, `dg_scoring`) and host-only `dg_gameplay_session_trace` |
| `tests/gameplay/test_main_game_session_evidence.cpp` | JSON cross-check of all 22 states / 42 transitions, names/enums/factories, map-entry parser, memory services, policies, title helpers, trace format/hash |
| `tests/gameplay/test_main_game_session_flow.cpp` | Map entry (sync/deferred/continue/direct), install/enter_state, PlayDrinkToBoard, Shuffle/Trick/Glass, Bartender branches, SelectedGlassBoth/Cheer, SuggestChangeRules, DrawCard/ChoiseSkillItem |
| `tests/gameplay/test_main_game_session_results.cpp` | ReduceAlcohol, CustomDeck/1stCheers, CoinFlip, Cheer bust routing and victory reward, BustPlayer decisions, GameOver growth/Retry/Title, Ending family, pause/menu blocking |
| `tests/gameplay/test_main_game_session_scenario.cpp` | Deterministic full-round golden (`548` entries, `32` ticks, hash `2971ef4ce91368bd`, seed sensitivity; p87 adds the `level_runtime` line and recovered FamAlcoholMax denominators) |
| `tests/gameplay/session_test_helpers.h` | `Rig`, trace predicates (`trace_has`, `has_transition`, `top_name`) used by the tests |
| `analysis/gameplay/r15_full_round_trace.txt` | Committed reference trace (32,051 bytes LF, SHA-256 `ea2158b1ed443ed02b9d166510910140cc65ff828702a4eecdde4127d9c7f759`) |

Root `CMakeLists.txt` adds only `dg_gameplay_session` and
`dg_gameplay_session_tests` to `_dg_required_targets`; `tests/gameplay/CMakeLists.txt`
registers `dg_gameplay_session_tests` (CTest `gameplay.session_controller`) and
`tools/ci/host_test_inventory.py` adds `gameplay.session_controller` under
`gameplay`.

## 3. Runtime model

### 3.1 Machine integration

`MainGameSession` owns a `std::shared_ptr<SessionContext>` and queues states on
an existing `dg::core::StateMachine` (d08): transitions are deferred requests
(`request_replace` / `request_push` / `request_pop` / `request_clear`) that the
machine applies in its apply phase; a single `machine.step()` can chain several
on-enter transitions until a state waits for input/events.

| Entry point | Behavior |
| --- | --- |
| `enter_from_map(machine, options)` | Pushes `MapEntryState` (LV_Sandbox_MainGame launch flow G06-G09). Options examples: `"From=NewGame?"`, `"From=Continue?"`, `""` |
| `install(machine)` | Direct G09 entry: queues `Start` without map entry (used by host tests and harnesses) |
| `enter_state(machine, StateIndex)` | Variant/debug hook: pushes a single gameplay state (`CustomDeck`, `ReduceAlcohol`, `CoinFlip`, `BustPlayer`, `BustBoth`, `GameOver`, ...) without touching the map-entry flow |
| `enter_ending(machine, ending_id)` | Q2 seam: pushes `1 -> Ending_01`, `2 -> Ending_02`, anything else `-> Ending` |
| `pump(machine)` | Completes deferred async scripts on the `ScriptRunner` and then applies `maybe_start_game_phase` |

Map entry (from `MapEntryState::on_enter`):

1. Records `map_enter`, mirrors ReceiveBeginPlay (`start_camera_fade(1.0)`, `WB_SharedDialogue`, trace `begin_play`).
2. Parses `From` case-insensitively; keys are case-insensitive, values end at `?` (matching `ParseOption("From")` and `NotEqual_StriStri`):
   - `NewGame`: sets `b_is_event_scene=true`, runs `CS_EVENT_000_00` async; OnCompleted callback clears `bStartNewGame=false` (trace `clear_start_new_game`). (G06)
   - `Continue`: sets `b_is_event_scene=false`, runs `CS_Search_Continue` sync. (G07)
   - anything else/absent: records `direct_entry`, no script. (G08)
3. Calls `maybe_start_game_phase`: when `running_scripts == 0`, records `start_game_phase` with `G09 -> Start (hypothesized native body)` and applies `policy.start_game_phase` (default: replace with `Start`). With deferred async scripts (host tests pass `complete_async_scripts_immediately=false`), the gate stays pending until `pump()`.

### 3.2 SessionContext mirrors

`SessionContext` exposes the b05 subsystem fields for UI/r14/r11 observers:
`main_game_director`, `player`, `bartender`, `current_phase`, `glass_placement_handler`,
`board_glass_count`, `board_glasses`, `main_game_rule`, `current_turn`,
`b_is_finished_1st_cheer`, `b_is_reverse_glass_select`, `b_is_event_scene`,
`fam_rule_gauge`, `fam_rule_gauge_max` (3), `current_fam_skill`,
`pending_next_fam_skill`, `active_fam_rule_id`, `fam_rule_gauge_trigger_due`,
`forced_next_turn`, `game_level_index`, `unlocked_drinks`, plus runtime mirrors
(`active_state`, `map_active/map_entered/map_options/entry_mode`,
`awaiting_start_game_phase`, `level_exited`, `menu_blocked`, `running_scripts`,
`reroll_cost/reroll_count`, selections, drinker intoxication/max, results,
`last_*` fields) and the ordered trace (`SessionTraceEntry{tick, sequence, action, state, detail}`).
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

`MainGameSession::format_trace` renders `seq|tick|action|state|detail` lines;
`hash_trace` is FNV-1a 64-bit over the formatted trace (empty hash
`cbf29ce484222325`). Every state entry, event dispatch, service call, script,
transition, and b05 evidence marker is recorded so a trace can be replayed
against `state_machine.json`.

### 3.3 Event ids

Gameplay event ids occupy the d08 gameplay range (`1000+`); core menu events
(`kMenuConfirm=10`, `kMenuCancel=11`, `kMenuPause=12`, `kAppQuit=1`) are reused
so d07/r01 keep one mapping.

| Constant | Id | b05 tag/origin |
| --- | ---: | --- |
| `kShuffleStart` / `kShuffleEnd` | 1000 / 1001 | `Bacchus.Event.Shuffle.Start` / `.End` (ShuffleDrinksOnBoard K[76]/K[5]) |
| `kSkillMovieEnd` | 1002 | `Bacchus.Event.Skill.Movie.End` (SelectTrickCard K[224]) |
| `kGlassSelected` | 1003 | `Bacchus.Event.Glass.Selected` (SelectGlassPlayer K[61]); payload `GlassSelection{slot, drink_id}` |
| `kGlassSelectedFam` | 1004 | `Bacchus.Event.Glass.Selected.Fam` (SelectGlassBartender K[28]) |
| `kGlassReturnToDeck` | 1005 | `Bacchus.Event.Glass.ReturnToDeck` (Cheer K[25]/K[489]) |
| `kTurnEnd` | 1006 | `Bacchus.Event.Turn.End` (SelectedGlassBoth K[26], BustPlayer K[108], BustBartender K[28]) |
| `kDrank` | 1007 | `Bacchus.Event.Drank` (Cheer K[27]/K[491]) |
| `kCoinFlipFinish` | 1008 | `Bacchus.Event.CoinFlip.Finish` (CoinFlip K[69]) |
| `kCoolOffFinish` | 1009 | `Bacchus.Event.CoolOff.Finish` (SuggestChangeRules K[178], ReduceAlcohol K[17]) |
| `kSkillItemHovered` / `kSkillItemUnHovered` / `kSkillItemSelected` | 1010 / 1011 / 1012 | Skill item waits in ChoiseSkillItem and BustBartender |
| `kInputNext` .. `kInputInteract` | 1013..1018 | `Bacchus.Input.Next/Down/Up/Right/Left/Interact` |
| `kGameOverRetry` / `kGameOverTitle` | 1019 / 1020 | WB_GameOver choice dialog G10/G11 |
| `kReroll` | 1021 | RerollCost=10 on PlayDrinkToBoard and CustomDeck |

`event_type_name()` returns the trace-friendly tag (unknown ids -> `"Unknown"`).

## 4. State mapping (22 states)

`state_spec(StateIndex)` carries the asset path, class path, CDO `StateName` (ja),
`NextStateAbilityClass` successor, b05 index 1..22, phase, status-check phase,
`bBlocksGameMenu`, `bEndsFamSkillOnBegin`, achievement stat, reroll cost, owned
tags, ending id, and the b05 evidence string. The evidence test cross-checks
every field against `state_machine.json`.

| # | State | Phase | Handler behavior in r15 (evidence basis) |
| ---: | --- | --- | --- |
| 1 | `Start` | `main_game_entry` | `WB_MainGame`, round init (`round_index`, player max alcohol 14, `bIsEventScene`), recovered level refresh (`fam_alcohol_max` from `GetCurrentFamAlcoholMax`, `reroll_cost` from `GetRoundCostBase`, `level_runtime` trace), `GA_MainGame_UpdateDrunkEffect`; `CS_Battle_Start` sync; T01 replace (`Start K[62]/K[64]`, CDO Next). |
| 2 | `PlayDrinkToBoard` | `main_game_turn` | Tag `.State.PlayDrinkToBoard`, `RerollCost` from recovered `GetRoundCostBase` (10 at L1R1), `CS_Battle_Bottle_Wait_Select`; handles Accept (`CS_Battle_Bottle_Confirm`, T02 with `bIsFinished1stCheer` detail), Cancel (`CS_Battle_Bottle_Cancel`), Reroll (recovered `GetRerollCost` D1 cache + active Fam rule `MultiplyCostCoin` multiplier, reject when short without advancing the cache; trace `reroll`/`reroll_rejected`). |
| 3 | `ShuffleDrinksOnBoard` | `main_game_turn` | Sends `Shuffle.Start`/`Shuffle.End`; builds 3 board glasses via `bar::build_board_glasses` using `rule_hooks.classify_drink`; without that hook it records `setup_drink_deck ok=false unresolved=U01` instead of guessing (g01 U01). T03 replace to `SelectTrickCard` (`K[27]`). |
| 4 | `SelectTrickCard` | `main_game_turn` | Tag `.State.SelectTrickCard`, `StatusCheckPhase=CardSelect`; `CS_Battle_Trick_Wait_Select`; waits `Input.Next`/Confirm -> `CS_Battle_Trick_Select_End`, sends `Skill.Movie.End`, selects trick id, T04 (`K[155]`). |
| 5 | `SelectGlassPlayer` | `main_game_turn` | Tags `.State.PlayerSelectGlass` + `.Camera.Mode.Near`, `StatusCheckPhase=GlassSelect`; runs `CS_Battle_Glass_Wait_Select`, activates `GA_Fam_WaitPlayerAction`; waits `Glass.Selected` (payload `GlassSelection` or default `{0, player_drink_id}`), then runs `CS_Battle_Glass_Selected`, broadcasts `Glass.Selected`, and branches T05 to `SelectGlassBartender` (`K[44]`) or hypothesized T06 self re-entry via `policy.player_glass_reselect` (`K[48]`, trace `reactivate_self`). |
| 6 | `SelectGlassBartender` | `main_game_turn` | Tag `.Camera.Mode.Near`; activates `GA_Fam_SelectGlass`, waits `Glass.Selected.Fam` (payload or default `{1, fam_drink_id}`), records the pick and broadcasts `Glass.Selected.Fam`; branches T07 to `SelectedGlassBoth` when `policy.both_glass_selected` (default true, `IsSelectedByPlayerAndBartender`) or hypothesized T08 to `SelectGlassPlayer` (`K[53]`/`K[57]`, trace `dynamic_class=SelectGlassPlayer_C (hypothesized)`). |
| 7 | `SelectedGlassBoth` | `main_game_turn` | Tag `.Camera.Mode.Near`; on enter plays `GlassToCenter` timeline and either pushes `Cheer` (T10, `policy.should_launch_cheer` default true once per entry) or records `skip_cheer`; waits Turn.End (`K[12] @219`). When Cheer is safe it pops back here (`on_resume` restores phase/menu/active state); a received Turn.End is forwarded once (`K[26] @536` broadcast) and T09 replaces with `DrawCard` (`K[27] @729`). |
| 8 | `DrawCard` | `main_game_turn` | `bBlocksGameMenu=true`, `bEndsFamSkillOnBegin=true`; ends active Fam skill (`current_fam_skill`/`pending_next_fam_skill` cleared), shows `WB_MainGame_BeforeStart_V2` + `WB_MainGame_DrawCard`, `set_draw_cards(draw_card_count)`, records `hide_hand_cards` (`K[142]`), then T11 to `SuggestChangeRules` (`K[140]`). Pause is ignored while active. |
| 9 | `SuggestChangeRules` | `main_game_turn` | Tag `.State.SuggestChangeRules`; `policy.suggest_rules_fast_path` selects T12 (resets `fam_rule_gauge`/`trigger_due`/`forced_next_turn`, `K[9]-K[10]`) or the T13 main path (`Fam_Idle` sequence, `bar::select_fam_rule` with deterministic RNG, `CS_Battle_FamRule_CutIn`, `CS_Battle_FamRule_Suggest`, `policy.accept_fam_rule_suggestion` -> `apply_fam_rule_activation`, `AddCurrentTurn`, `CoolOff.Finish`, `K[113]`). Both replace with `PlayDrinkToBoard`. |
| 10 | `ChoiseSkillItem` | `main_game_reward` | Shows `WB_MainGame_SelectSkillItem`, records `setup_skill_item_options`; when `total_tp == 0` sets it to host default 1 and records `start_select_skill_item` (`K[80]/K[81]`, exact native value unresolved); waits `SkillItem.Hovered` / `SkillItem.Selected`; Hovered records the hovered id; Selected records `activate_skill` (`ActiveSkills=true`) and T14 `K[124] loop_exit`; Confirm records `break_skill_path` and T14 `K[129] break_path`. Both replace to `SuggestChangeRules`. |
| 11 | `ReduceAlcohol` | `main_game_turn` | Immediate T15 (`K[1] @10`) to `PlayDrinkToBoard`; secondary flow only when `b_is_finished_1st_cheer`: increments `current_turn` (`AddCurrentTurn`, K[15]) and sends `CoolOff.Finish` (K[17]), otherwise records `skip_secondary_flow`. |
| 12 | `CustomDeck` | `main_game_turn` | `RerollCost` from recovered `GetRoundCostBase`; `SetupDrinkDeck` through g01 (same U01-aware path), handles Reroll with the same recovered `GetRerollCost` spend path, T16 (`K[2]-K[3]`) to `1stCheers`. |
| 13 | `1stCheers` | `main_game_first_round` | Tag `.Camera.Mode.Near`, `CurrentIndex=-1`; records `shuffle_drink_deck` + `add_glass_to_board`, plays `WB_PlayerAnimation` sequence, `Watch Input` with `CurrentIndex=-1`; waits `Glass.Selected` or `Menu.Confirm` (default slot 0/drink 10), sets `first_cheers_index` and `b_is_finished_1st_cheer=true`, then T17 (`K[84]`) to `SelectGlassBartender`. |
| 14 | `CoinFlip` | `main_game_turn` | Tag `.State.CoinFlip`; presentation `WB_CoinFlip`, `WB_CoinFlipResult`, sequence `Start CoinFlip`; sends `CoinFlip.Finish`; T18 (`K[76]`) to `SelectGlassPlayer` by default, hypothesized T19 (`K[11]`) to `SelectGlassBartender` via `policy.coin_flip_bartender_first`. |
| 15 | `Cheer` | `main_game_turn` | `bBlocksGameMenu=true`; `CS_Battle_Cheers`, `CS_Battle_Judge_Start`; resolves both drinks through g01 (`resolve_glass_intoxication`, `evaluate_femme_blessing`, `apply_intoxication_delta`, `advance_fam_rule_gauge`); broadcasts `Glass.ReturnToDeck` and `Drank`, sets `bIsFinished1stCheer=true`; Busted selector (T20/T21/T22) follows `Busted K[12]`; when neither busted records `cheer_safe` and pops back to the caller (`K[462] K2_EndAbility`). |
| 16 | `BustPlayer` | `main_game_result` | Tag `.Camera.Mode.Near`, achievement `FAM_LOSE`; `CS_EVENT_020_00` async, `CS_Battle_Lose` async, `RestartGlassLoop`, sends `Turn.End`; `policy.bust_player_decision` (default `lp<=0 -> GameOver` T23, `bust_player_search_mode -> SearchMode` T24, else `ChoiseSkillItem` T25). T24 calls `SearchModeService::start(true,false)` and pops back (`K[78]`). |
| 17 | `BustBartender` | `main_game_result` | Tag `.Camera.Mode.Near`, achievement `FAM_WIN`; `CS_EVENT_010_00` async, `CS_Battle_Win` sync, victory coin reward via g02 `scoring::evaluate_victory_coin_reward` (`ScoringHooks::victory_coin_reward`), `ProgressService::add_coin`, presentation coin display + `CurveFloat_WinItemDrop`, `mark_fam_won`; sends `Turn.End`; T26 to `ChoiseSkillItem` (`K[30]`). |
| 18 | `BustBoth` | `main_game_result` | Tag `.Camera.Mode.Near`, terminal: `CS_Battle_Draw` async; records `terminal` trace `no successor activation or TransitionToNextState observed (T27; resume Q3)`; stays active (no invented resume). |
| 19 | `GameOver` | `game_over` | Terminal ability: `CS_Battle_GameOver` async, `WB_GameOver`; growth via g02 `simulate_growth_transition` (`GetRunAlcoholConsumed` -> `AddBattleXP`), `AsyncSaveData`; choice dialog `WB_Choise` (left `SYS_05BTN_END_000`, right `ResolveRetryButtonText(SYS_05BTN_TTL_000)`); Retry event -> fade 0.6, `reset_progress_for_new_game`, `AsyncSaveData`, `bStartNewGame = !bChallengeChoiceOnly`, `OpenLevel LV_Sandbox_MainGame` (G10) then clear; Title event -> fade 0.6, `OpenLevel Boot` `From=Menu?` (G11) then clear. |
| 20 | `Ending` | `ending` | Template/base (`Ending ID=-1`): records `ending_template`, no successor observed (Q2). Entered for unknown ending ids. |
| 21 | `Ending_01` | `ending` | `Ending ID=1` (defeat): `WB_Ending_Kari` + `Message=Ending ID 1`, `CS_Battle_GameOver` sync, `Delay`, `AchieveEnding(1)`, T28 -> `GameOver` (`WB_Ending_Kari To GameOver`). |
| 22 | `Ending_02` | `ending` | `Ending ID=2` (normal victory): growth screen/command via g02 `resolve_ending_presentation` (`growth_screen=true`, retry key `SYS_05BTN_END_020`), same `WB_Ending_Kari` -> `GameOver` T28 path marked hypothesized inherited behavior (Q2). |

State CDO facts cross-checked in tests: `bBlocksGameMenu` true only on
`DrawCard` and `Cheer`; `bEndsFamSkillOnBegin` true only on `DrawCard`;
`StatusCheckPhase` `CardSelect`/`GlassSelect` on `SelectTrickCard`/`SelectGlassPlayer`
(`HandCheck` never assigned); `RerollCost=10` on `PlayDrinkToBoard` and
`CustomDeck`; `AchievementStatOnActivate` `FAM_LOSE`/`FAM_WIN`; ending IDs
-1/1/2. The `terminal` spec flag is set on five states (`BustBoth`, `GameOver`,
`Ending`, `Ending_01`, `Ending_02`); `Ending_01`/`Ending_02` additionally carry
the confirmed/inherited UI successor T28 to `GameOver` in the transition table.
The evidence test checks the JSON flags directly.

## 5. Transition mapping (42 b05 entries)

`transition_spec(id)` exposes all 42 rows from `state_machine.json` with
trigger, condition, joined evidence, confidence, from/to state indices and the
owning mechanism/hook. The evidence test requires exact joined evidence string
equality for every row and pointer-equality lookup through `find_transition`.

Confidence counts (from b05): 31 confirmed, 6 hypothesized (T06, T08, T19, T29,
G09, G13), 5 mixed confirmed-call/hypothesized-condition (T10, T23, T24, T25,
T27).

| ID | Route | Conf. | Runtime hook / evidence |
| --- | --- | --- | --- |
| T01 | Start -> PlayDrinkToBoard | C | `TransitionToNextState` after `CS_Battle_Start` (Start K[64] @1793, CDO Next) |
| T02 | PlayDrinkToBoard -> ShuffleDrinksOnBoard | C | Accept + `CS_Battle_Bottle_Confirm` (K[203] @5991); trace tags `bIsFinished1stCheer` read at K[201] |
| T03 | ShuffleDrinksOnBoard -> SelectTrickCard | C | `GiveAbilityAndActivateOnceOnDirector(SelectTrickCard)` (K[27] @1093, end K[22]) |
| T04 | SelectTrickCard -> SelectGlassPlayer | C | `TransitionToNextState` after trick select (K[155] @4002) |
| T05 | SelectGlassPlayer -> SelectGlassBartender | C | `GiveAbilityAndActivateOnceWithEventData` (K[44] @1548, end K[45]) |
| T06 | SelectGlassPlayer -> SelectGlassPlayer | H | `policy.player_glass_reselect` (K[48] @1773, end K[49]); default false |
| T07 | SelectGlassBartender -> SelectedGlassBoth | C | `IsSelectedByPlayerAndBartender` + activate (K[57] @1995) |
| T08 | SelectGlassBartender -> SelectGlassPlayer | H | `policy.both_glass_selected` false branch (K[53] @1722, class const K[51]); default takes T07 |
| T09 | SelectedGlassBoth -> DrawCard | C | Turn.End wait/send + `TransitionToNextState` (K[12] @219, K[26] @536, K[27] @729) |
| T10 | SelectedGlassBoth -> Cheer | C/h | `policy.should_launch_cheer` (K[103] @2961); default true once per entry, condition undecoded |
| T11 | DrawCard -> SuggestChangeRules | C | draw loop Finish + `TransitionToNextState` (K[140] @4074) |
| T12 | SuggestChangeRules -> PlayDrinkToBoard (fast) | C | `policy.suggest_rules_fast_path` true -> `ResetFamRuleGauge` + transition (K[9] @234, K[10] @266) |
| T13 | SuggestChangeRules -> PlayDrinkToBoard (main) | C | default branch: Idle/FamRule_CutIn/Suggest, `AddCurrentTurn`, `CoolOff.Finish` (K[178] @5008), transition K[113] @2961; `policy.accept_fam_rule_suggestion` controls accept/reject |
| T14 | ChoiseSkillItem -> SuggestChangeRules | C | SkillItem.Selected or loop exit (K[94] @2441, K[124] @3284, K[129] @3316) |
| T15 | ReduceAlcohol -> PlayDrinkToBoard | C | immediate `TransitionToNextState` (K[1] @10); secondary `AddCurrentTurn`/`CoolOff.Finish` when `bIsFinished1stCheer` |
| T16 | CustomDeck -> 1stCheers | C | `SetupDrinkDeck` then transition (K[2] @40, K[3] @72, CDO Next) |
| T17 | 1stCheers -> SelectGlassBartender | C | glass select activates `SelectGlassBartender_C` (K[84] @2400, end K[85]/K[88]) |
| T18 | CoinFlip -> SelectGlassPlayer | C | `CoinFlip.Finish` then activate (K[69] @2182, K[76] @2336) |
| T19 | CoinFlip -> SelectGlassBartender | H | `policy.coin_flip_bartender_first` (K[11] @188, end K[12]); default false -> T18 |
| T20 | Cheer -> BustPlayer | C | `Busted` `K2Node_Select`: player only (K[12] @201, ubergraph K[103] @3082) |
| T21 | Cheer -> BustBartender | C | same selector: bartender only |
| T22 | Cheer -> BustBoth | C | same selector: both |
| T23 | BustPlayer -> GameOver | C/h | `policy.bust_player_decision` GameOver (K[36] @633, K[9] @100); LP==0 constant hypothesized (Q4) |
| T24 | BustPlayer -> SearchMode sub-loop | C/h | `policy.bust_player_decision` SearchMode + `SearchModeService::start(true,false)` + pop (K[145] @3867, K[78]) |
| T25 | BustPlayer -> ChoiseSkillItem | C/h | `policy.bust_player_decision` ChoiceSkillItem after Turn.End (K[108] @2857, K[110] @3070); default when LP>0 |
| T26 | BustBartender -> ChoiseSkillItem | C | Turn.End then activate (K[28] @875, K[30] @1088) |
| T27 | BustBoth -> terminal (`CS_Battle_Draw`) | C/h | `CS_Battle_Draw` async + `terminal` trace; no resume invented (K[4] @127, K[1] @10; Q3) |
| T28 | Ending_01 -> WB_GameOver (UI) | C | `AchieveEnding`, then To GameOver (`WB_Ending_Kari` 33 exprs); also used for Ending_02 via Q2 seam |
| T29 | Ending trigger -> Ending_01/02 | H | `MainGameSession::enter_ending` (CDO IDs 1/2; no external trigger observed, Q2) |
| G06 | Map -> `CS_EVENT_000_00` (NewGame) | C | `enter_from_map("From=NewGame?")`; OnCompleted clears `bStartNewGame=false` (LV K[8]-K[39]) |
| G07 | Map -> `CS_Search_Continue` (Continue) | C | `enter_from_map("From=Continue?")` (LV K[11]/K[12]/K[31]) |
| G08 | Map -> `StartGamePhase` (direct) | C | `enter_from_map(other/absent)` only vcall (LV K[13]-K[15]); BeginPlay camera fade/dialogue kept separate |
| G09 | `StartGamePhase` -> `Start` | H | `policy.start_game_phase` / `maybe_start_game_phase` (Q1); default queues `Start` |
| G10 | WB_GameOver -> LV_Sandbox_MainGame (Retry) | C | GameOver Retry event: fade 0.6, reset, save, `bStartNewGame`, `policy.retry_open_level_options`, `OpenLevelBySoftObjectPtr` (K[40]-K[47]) |
| G11 | WB_GameOver -> Boot (Title) | C | GameOver Title event: fade 0.6, `OpenLevel Boot` `From=Menu?` (K[49] @1594) |

Not routed by r15 (owned by r11 boot/title flow; specs still present for
cross-reference and the JSON evidence test):

| ID | Route | Conf. | Hook |
| --- | --- | --- | --- |
| G01 | Boot -> Title | C | r11 boot flow (`dg_boot_sequence`) |
| G02 | Title -> LV_Sandbox_MainGame (New Game) | C | `begin_new_game_from_title(context, difficulty)` -> `"From=NewGame?"` |
| G03 | Title -> LV_Sandbox_MainGame (Continue) | C | `begin_continue_from_title(context)` -> `"From=Continue?"` |
| G04 | Title -> LV_Sandbox_MainGame (Challenge) | C | r11 challenge options; pass returned options to `enter_from_map` |
| G05 | Title -> Quit | C | r11 (`kQuit` / quit confirm) |
| G12 | Title button -> DifficultySelect / Confirm | C | r11 title UI |
| G13 | Boot -> LV_Sandbox_MainGame shortcut | H | not wired (Q7 unverified debug shortcut) |

## 6. Policy hooks (hypothesized branches / open questions)

`SessionPolicies` fields are `std::function` callbacks; an empty callback is
replaced by `default_session_policies()` in the `MainGameSession` constructor,
so callers override only what they need.

| Policy | Transition / question | Default |
| --- | --- | --- |
| `should_launch_cheer(const SessionContext&)` | T10 (Q3) | `true` once per `SelectedGlassBoth` entry |
| `player_glass_reselect(const SessionContext&)` | T06 | `false` (T05) |
| `both_glass_selected(const SessionContext&)` | T07 vs T08 | `true` (T07) |
| `coin_flip_bartender_first(const SessionContext&)` | T19 vs T18 | `false` (T18) |
| `bust_player_decision(const SessionContext&)` | T23/T24/T25 (Q4) | `lp<=0 -> GameOver`; else `ctx.bust_player_search_mode ? SearchMode : ChoiceSkillItem` |
| `suggest_rules_fast_path(const SessionContext&)` | T12 vs T13 | `false` (main path T13) |
| `accept_fam_rule_suggestion(const SessionContext&, int rule_id)` | T13 suggestion accept/reject | `true` |
| `retry_open_level_options(const SessionContext&)` | G10 options | `""` |
| `start_game_phase(SessionContext&, StateMachine&)` | G09 (Q1) | queue replace with `Start` |
| `retry_text_override_key(const SessionContext&)` | WB_GameOver retry label (Q6/U16) | `""` -> fallback `SYS_05BTN_TTL_000` |
| `on_state_entered(SessionContext&, StateIndex)` | observer for UI/r14 | none |

Rule/scoring seams forwarded to g01/g02:
`rule_hooks.classify_drink`, `rule_hooks.evaluate_bust`,
`scoring_hooks.victory_coin_reward`, `scoring_hooks.resolve_retry_text`, plus
optional `bar_catalog` / `scoring_catalog` pointers.

## 7. Service interfaces (mockable)

| Interface | Methods | b05 subsystem / role | Memory adapter |
| --- | --- | --- | --- |
| `ScriptRunner` | `run_script(id, async, done)`, `pump()` | Runs `CS_*` event scripts; r14 adapter implements this | `MemoryScriptRunner(complete_immediately=true)` records `Call{script, async}`, can defer async completion |
| `ProgressService` | LP, coin, fam_won, run alcohol, XP/level, endings, reset, save, start-new-game flag, difficulty, level-advance flag | `BCS_PlayerProgressSubsystem` + `BCS_SaveGame` | `MemoryProgressService` with `ProgressSnapshot` (LP=3, level=1, difficulty Normal) |
| `PresentationService` | widget show/hide, text, audio, sequence, camera mode/fade, choice dialog, coin display, draw cards | UI/audio/camera sink for b05 widget names and WB_* sequences | `MemoryPresentationService` records `Event{kind, detail}` with predicate helpers |
| `SearchModeService` | `start(arg_a, arg_b)` | `BCS_SearchModeSubsystem:Start` (BustPlayer K[145]) | `MemorySearchModeService` records calls |
| `MapNavigationService` | `open_level_by_soft_object_ptr(map, absolute, options)` | `OpenLevelBySoftObjectPtr` for G10/G11 | `MemoryMapNavigationService` records requests |
| `GameMenuService` | `open_game_menu()` | `WB_GameMenu` open sink | `MemoryGameMenuService` counts opens |

Pause handling: `SessionStateBase::handle_event` intercepts `kPause` before the
state's own handler. When `ctx.menu_blocked` (set from `spec.blocks_game_menu` on
enter, i.e. `Cheer`/`DrawCard`) it records `menu_blocked ... pause_ignored`; otherwise
it records `open_game_menu` and calls `game_menu->open_game_menu()`. `ctx.menu_blocked`
is restored to the newly active state's spec on every transition.

## 8. Integration hooks for r11 and r14

### r14 (Story/Script VM) — `ScriptRunner` adapter

r15 does not re-implement or duplicate the r14 VM. All b05 script calls are
routed through one virtual interface:

```cpp
class ScriptRunner {
 public:
  virtual void run_script(std::string_view script_id, bool async, ScriptDone done) = 0;
  virtual void pump() {}
};
```

- `run_script(script_id, async, done)`: start the script named by b05
  (`CS_Battle_Start`, `CS_EVENT_000_00`, `CS_Search_Continue`, `CS_Battle_Cheers`, ...).
  Script ids are clean-room names from `analysis/gameplay/event_scripts.json`.
  A concrete adapter wraps r14's `dg::event_runtime::RuntimeAdapter` /
  `story::ScriptVm`, maps each script id to the matching `ScriptLibrary` path,
  calls `RuntimeAdapter::run_script`, and invokes `done` when the script
  finishes; the main-game module itself has no r14 header dependency.
- Async semantics: `MainGameSession::pump(machine)` first calls `scripts->pump()`
  and then `maybe_start_game_phase`; a real r14 adapter should complete its
  pending script callbacks from `pump()` so map entry waits for
  `CS_EVENT_000_00` before `Start` (G06/G09) exactly like the game's
  `IsAnyScriptRunning` gate.
- Services and context: `SessionContext` exposes `scripts`, `progress`,
  `presentation`, `search_mode`, `navigation`, `game_menu`, and the
  mirror fields a script condition provider (r14 `RuntimeState`) may read
  (`b_is_finished_1st_cheer`, `b_is_event_scene`, `b_is_reverse_glass_select`,
  `current_turn`, `round_index`, `fam_rule_gauge`, `active_fam_rule_id`,
  `board_glass_count`, `player_intoxication`/`fam_intoxication`, etc.).
- Suggested adapter shape (host test / runtime shell): implement a
  `ScriptRunner` holding `story::ScriptVm&` + `event_runtime::RuntimeAdapter&`
  and a map from script id to `ScriptLibrary` path; call `adapter.run_script(path)`
  and invoke `done()` when the report reaches `Finished` (or buffer `done`
  callbacks and run them from `pump()` so the state machine observes completion
  at a stable point). No r15 code includes r14 headers, so the controller
  remains dependency-free and both C++17 and PS4 builds work.

### r11 (Boot/Title flow) — handoff helpers

r11 owns `Boot.umap` -> `WB_Title` -> Launch options (G01-G05, G12, G13).
r15 provides the exact launch-string and progress-state contract:

- `std::string begin_new_game_from_title(SessionContext&, scoring::Difficulty)`:
  calls `ProgressService::start_new_game_with_difficulty(difficulty)` and
  `set_b_start_new_game(true)`, records `title_new_game`, returns `"From=NewGame?"`.
- `std::string begin_continue_from_title(SessionContext&)`:
  calls `ProgressService::prepare_normal_continue_from_title()`, records
  `title_continue`, returns `"From=Continue?"`.
- Challenge launch: r11 computes options via its own challenge flow and passes
  them to `enter_from_map(machine, options)`; `parse_map_entry_options()` maps
  unknown `From` values to the G08 direct `StartGamePhase` path.
- After `OpenLevelBySoftObjectPtr` navigation, the runtime shell creates a new
  `MainGameSession` (or reuses context services), calls
  `enter_from_map(machine, options)`, and drives `machine.step()` each tick plus
  `session.pump(machine)` for deferred scripts.
- Boot shortcut G13 and title menu paths G01-G05/G12 are not implemented here;
  `kQuit` (`kAppQuit` alias) is passed through for r11's quit behavior.

## 9. Deterministic full-round trace

`run_full_round_scenario(seed)` drives the controller through:
`MapEntry("From=NewGame?")` -> G09 -> `Start` -> 6 turn loops (`PlayDrinkToBoard`
-> `ShuffleDrinksOnBoard` -> `SelectTrickCard` -> `SelectGlassPlayer` ->
`SelectGlassBartender` -> `SelectedGlassBoth` -> `Cheer` safe pop -> `DrawCard`
-> `SuggestChangeRules` fast/main paths) -> `BustBartender` (victory coin 100)
-> `ChoiseSkillItem` -> `SuggestChangeRules` -> ... -> `BustPlayer` (LP>0 ->
`ChoiseSkillItem`) -> ... -> `BustPlayer` (LP 0 -> `GameOver`) -> Retry G10 clear.

Reference run (default seed `20261229`):

```powershell
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_CXX_STANDARD=17 -DDG_BUILD_TESTS=ON
cmake --build build/host --target dg_gameplay_session_trace dg_gameplay_session_tests
.\build\host\bin\dg_gameplay_session_trace.exe full_round > analysis\gameplay\r15_full_round_trace.txt
```

Observed counts (LF bytes; Windows stdout is switched to binary so output equals
the committed LF file byte for byte):

| Metric | Value |
| --- | --- |
| Trace entries | 548 (file lines 552 incl. header/trailers) |
| Ticks | 32 |
| Trace hash (FNV-1a 64) | `2971ef4ce91368bd` |
| File size / SHA-256 | 32,051 bytes / `ea2158b1ed443ed02b9d166510910140cc65ff828702a4eecdde4127d9c7f759` |
| Seed 12345 hash | `eeb29ef80dfdd666` (different trace, same 548 entries/32 ticks/states) |
| Visited states (first-visit order) | `MapEntry, Start, PlayDrinkToBoard, ShuffleDrinksOnBoard, SelectTrickCard, SelectGlassPlayer, SelectGlassBartender, SelectedGlassBoth, Cheer, DrawCard, SuggestChangeRules, BustBartender, ChoiseSkillItem, BustPlayer, GameOver` |
| Transition entries | 57 total: T01=1, T02=6, T03=6, T04=6, T05=6, T07=6, T09=3, T10=6, T11=3, T12=4, T13=1, T14=2, T20=2, T21=1, T23=1, T25=1, T26=1, G10=1 |
| Map-entry markers | `from_option From=NewGame branch=NewGame`, `script CS_EVENT_000_00 async`, `clear_start_new_game`, `start_game_phase G09 -> Start (hypothesized native body)` |

The scenario test (`r15_full_round_scenario_golden`) asserts determinism across
two runs, exact entry/transition counts, sequence numbering, ticks 1..32,
first/last lines, key milestone details, seed sensitivity, and equality of
`trace_text` / `trace_hash` with the formatter/hasher. The golden file is
regenerated only when behavior intentionally changes; update the pinned hash
and file hash in the test/report in the same commit.

## 10. Tests and verification

- 28 tests in `dg_gameplay_session_tests` (CTest `gameplay.session_controller`),
  0 failed checks, built with GCC 14 `-Wall -Wextra -Wpedantic` via `dg_warnings`.
- Evidence tests load `analysis/gameplay/state_machine.json` directly (compile
  definition `DG_R15_STATE_MACHINE_JSON`) and compare all 22 state rows, all 42
  transition rows, evidence strings, confidence mapping, names/enums, factories,
  memory services, policies, title helpers, and trace hashing.
- Flow/result tests cover every state class, every confirmed transition, and
  every policy branch (including negative branches: cancel, reroll reject,
  missing classify hook U01, deferred async, both-bust terminal, unknown ending
  template, menu block).
- `python tools/ci/host_test_inventory.py --build-dir build/host --cxx-standard 17`
  passes (see report for the exact `18 modules, 117 required, 126 registered`
  output on the rebased tree).

## 11. Unresolved questions and next steps

| b05 open question | r15 state | Next step / owner |
| --- | --- | --- |
| Q1 StartGamePhase native body | G09 hook `policy.start_game_phase`; default replace `Start` | Native exe/subsystem analysis; replace policy when resolved |
| Q2 Ending trigger and Ending_02 behavior | T29 `enter_ending(ending_id)` hook; `Ending` template terminal; Ending_02 inherits Ending_01 flow marked hypothesized via `resolve_ending_presentation` | Probe ending-related scripts/assets; wire trigger to real condition |
| Q3 Cheer vs DrawCard order; entry into CoinFlip/CustomDeck/1stCheers/ReduceAlcohol; BustBoth resume | T10 default `should_launch_cheer` once per entry; variants reachable via `enter_state`; BustBoth stays terminal (`CS_Battle_Draw`) | Decode `SelectedGlassBoth` jump/entry targets and `CS_Battle_Draw` callers; replace policies |
| Q4 BustPlayer LP predicate/branch ordering | `policy.bust_player_decision` default LP<=0 GameOver else ChoiceSkillItem (or SearchMode flag) | Decode stack operands K[141]/K[45]; adjust default when proven |
| Q5 Dynamic class `Temp_class_Variable` (T08/T19) | T06/T08/T19 policy hooks | Trace assignments to `Temp_class_Variable`; policies stay default-off until proven |
| Q6 WB_GameMenu quit-to-title and `SYS_05BTN_END_000` key | Pause opens `GameMenuService` when not blocked; retry label default + `retry_text_override_key` | Probe `WB_GameMenu`/`CS_Battle_Pose` and localization assets; implement quit flow in r11/UI layer |
| Q7 Boot debug shortcut G13 | Spec present, not wired | Decode Boot K[0..20]; only wire if proven non-debug |
| Q8 Exact in-script effects (`CS_*`) | Scripts dispatched by name through `ScriptRunner` | r14 `RuntimeAdapter` executes real `story_bundle.json` scripts via adapter |

No placeholder behavior is presented as confirmed: mixed/hypothesized routes
carry the b05 confidence label in `TransitionSpec`, trace details mark
hypothesized branches, and tests assert both default and overridden policy
paths.
