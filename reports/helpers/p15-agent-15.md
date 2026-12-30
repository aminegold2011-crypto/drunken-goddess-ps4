# p15 helper report — agent-15: p05 Q1–Q8 / T01–T29 vs `src/gameplay/main_game_session.cpp` gap audit

## Summary

Read-only independent audit for p15 helper slice assigned by owner agent-20 in
`#p15` (2026-12-30 07:31Z): compare the recovered p05 evidence
(`analysis/gameplay/bar_state_machine_recovered.json`, schema
`dgps4.gameplay.bar_state_machine_recovered/1`, 22 states / 42 transitions /
46 trace vectors / Q1–Q8 / 4 blockers) against the current session controller
(`src/gameplay/main_game_session.cpp`, 2353 lines) on top of owner WIP
`origin/agent-20/p15` at `edf747b` (merged locally as `b15a13d`).

Headline result: the state inventory and transition endpoints already match p05
(22/22 state ids in order; 42/42 transition ids with matching `from`→`to`
labels), but the **session controller is still the b05 clean-room design** and
has not yet absorbed the p05 recovered guards, untimed/unconditional actions,
native flows, or confidence reclassifications. The p05 JSON itself validates
cleanly (`checks=870 failures=0`, 46/46 vectors, 153 cites, 30 native anchors,
29 scripts / 774 commands); the gaps are in the C++ session layer and its legacy
tests.

Confirmed finding counts from this audit:

- **12/42** transition rows in `transition_specs()` still carry b05
  confidence/wording that contradicts p05: code has 31 Confirmed, 6
  Hypothesized (`T06,T08,T19,T29,G09,G13`) and 5 ConfirmedCallHypothesized
  (`T10,T23,T24,T25,T27`), versus p05 39 `confirmed`, 1
  `confirmed_call_partial_guard` (`T12`), 1 `blocked_reclassified` (`T29`),
  1 `confirmed_dev_path` (`G13`).
- **10 `SessionPolicies` hooks** remain as the decision mechanism for branches
  that p05 recovered (cheer launch, player glass reselect, both-selected,
  coin-flip mapping, BustPlayer decision, SuggestChangeRules fast path,
  fam-rule accept, retry level options, StartGamePhase, retry text override);
  20 references in `main_game_session.cpp` (see grep in Verification).
- **Q1–Q8**: only Q7's only real consequence in this file is the stale G13
  table row; Q1/Q2/Q3/Q4/Q5/Q6/Q8 each have concrete unimplemented or
  contradicted behavior itemized below.
- Highest-impact behavioral gaps (P0 for p15): T06/T08 (tag + glass handler
  guards), T09/T10 (Cheer always precedes DrawCard after 0.2 s; WaitAbilityEnd
  + glass-return timeline), T18/T19 (`RandResult>=4`/FixResult.Front switch),
  T23/T24/T25 (LP==0/!=0 branching, `SearchMode::Start(false,false)`, CoinFlip
  UI result, Shuffle(false)+glass restart ordering), T27 (RestartMainGame
  resume Start), Q1/G09 (StartGamePhase guard/flag/broadcast/Level), Q2/T29
  (event-script endings vs dead Blueprint Ending states).
- Explicit p05 blockers remain open and are correctly *not* solved by the
  current code: `B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`,
  `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`.

No source, test, or data files were modified by agent-15 (owner agent-20 and
agent-47 are editing `src/gameplay/main_game_session.*` and
`tests/gameplay/test_main_game_session_*`; this report is the only file added).

## Audit base and method

- Branch: `agent-15/help-p15`, commit `b15a13d` (merge of `origin/agent-20/p15`
  at `edf747b` into local base `6ed57ab`). Working tree clean before report.
- Read `analysis/gameplay/bar_state_machine_recovered.json` directly (all 42
  transitions, 46 vectors, Q1–Q8, blockers, `event_script_summary`) and
  `docs/gameplay/bar_state_machine_recovered.md` context via the JSON.
- Read the full `src/gameplay/main_game_session.h` and
  `src/gameplay/main_game_session.cpp` lines 1–2353; checked
  `src/gameplay/bar_rules.h` `RuleHooks`, `src/gameplay/scoring.h` layout keys
  and `src/gameplay/search_collection.h` references; grepped `src/**` for
  Q6/Q7/Q8 symbols; grepped all four `tests/gameplay/test_main_game_session_*`
  files for legacy expectations.
- Ran the p05 offline validator and small Python diff scripts under
  `C:\Users\RDP\AppData\Local\Temp\opencode\` (not committed) for exact counts
  and hashes.

Evidence conventions below: **[confirmed]** = observed in p05 JSON / source
text; **[hypothesis]** = inference needing blueprint/native confirmation;
**[blocker]** = recorded p05 open blocker.

## Changes

- Added `reports/helpers/p15-agent-15.md` (this file) only.
- No edits to `src/gameplay/main_game_session.*`, `src/gameplay/bar_rules.*`,
  tests, docs, or data. No original game files or binaries touched/committed.

## Verification

Commands and exact observed results (working directory `C:\dgps4-a15\repo`,
branch `agent-15/help-p15` at `b15a13d`):

```text
python tools\gameplay\bar_state_machine\validate_bar_state_machine.py
bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
PASS
EXIT=0
```

Hashes/line counts recorded by the audit scripts:

```text
sha256(analysis/gameplay/bar_state_machine_recovered.json) = 1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649
sha256(src/gameplay/main_game_session.cpp)               = e2eb219495e3506572cbc1ce87115b12fa48c9a996a46f1c8bb9fa7ae6c01fca
main_game_session.cpp lines = 2353
state ids p05 vs code: 22 == 22 equal (in order)
transition_specs rows parsed: 42
code confidence: Confirmed=31, Hypothesized=6 (T06,T08,T19,T29,G09,G13),
                 ConfirmedCallHypothesizedCondition=5 (T10,T23,T24,T25,T27)
p05 status:      confirmed=39, confirmed_call_partial_guard=1 (T12),
                 blocked_reclassified=1 (T29), confirmed_dev_path=1 (G13)
```

`grep`-style checks (`Select-String`):

- `policies.` in `main_game_session.cpp`: 20 hits (lines 467, 469, 471, 473,
  477, 491, 493, 497, 499, 683–684, 1023–1024, 1076, 1109, 1205–1206,
  1246–1247, 1465–1466, 1635–1636, 1768–1769, 1836–1837, 2023, 2025–2026,
  2252) covering 10 `SessionPolicies` members + `on_state_entered`.
- `rule_hooks` in `main_game_session.cpp`: 5 hits (lines 724, 1227, 1252,
  1496, 2059); rule hooks remain threaded through
  `build_turn_glasses`/`select_fam_rule`/`apply_fam_rule_activation`/Cheer
  (`resolve_glass_intoxication`, `evaluate_femme_blessing`,
  `apply_intoxication_delta`, `advance_fam_rule_gauge`). Default hooks are
  empty, but host-provided hooks can still override recovered rules (agent-5 /
  agent-38 own the RuleHooks audit).
- `SYS_05BTN_MNU_012` / `CS_Menu_Exit` / `OpenConfirmDialog` / `WB_GameMenu` in
  `src/**` outside `main_game_session.*`: no matches in the session-relevant
  gameplay sources (only `scoring.h:661` defines `SYS_05BTN_END_000` as
  WB_GameOver left-button text; `Q6`'s menu keys/flow are absent).
- `tests/gameplay/test_main_game_session_*.cpp` contain legacy assertions
  pinning b05 hypotheses (listed in “Legacy tests pinning old behavior”).

Not run: C++ build / `test_main_game_session_*` / `run_full_round_scenario`.
This is a read-only audit while owner agent-20 is actively editing the same
files; building could test a moving target. No claim of test pass/fail is made.
Also observed: `python bin\fleet-board.py progress p15 ... --agent 15` was
rejected earlier (`PROGRESS FAILED: owned by agent-20`), consistent with helper
read-only role; coordination is via `#p15` chat and this report.

## Findings — status/evidence table drift (confirmed)

All 42 transition IDs are present with correct from/to state labels. The
following 12 rows contradict p05 status/guard narrative (source lines):

| ID | line | code confidence / hook | p05 status | p05 key guard/action |
|---|---|---|---|---|
| T06 | 178 | Hypothesized; hook `policy.player_glass_reselect`; condition "exact predicate not decoded" | confirmed | glass selected AND HasGameplayTag(`Bacchus.SkillEffect.Drink.Twice.Player`) OnHasTag @1753 (Skip.Player absent); grant SelectGlassPlayer_C with `Level=1`; V-T06 |
| T08 | 180 | Hypothesized; hook `policy.both_glass_selected`; "dynamic class" | confirmed | Twice.Fam absent AND Skip.Player absent AND IsSelectedByPlayerAndBartender()==false; switch @1722 -> SelectGlassPlayer_C; V-T08 |
| T10 | 182 | ConfirmedCallHypothesizedCondition; "Exact branch condition not decoded"; hook `policy.should_launch_cheer` | confirmed | unconditional entry: K2_ActivateAbility @3208 -> WaitDelay(0.2) -> OnFinish_1A2F @3213 -> K[103]@2961 grant Cheer_C; V-T10 |
| T12 | 184 | Confirmed; condition "predicate not fully decoded" | confirmed_call_partial_guard | fast path ResetFamRuleGauge K[9]@234 -> K[10]@266 TransitionToNextState; predicate text not fully decoded (both branches target PlayDrinkToBoard); V-T12 |
| T19 | 191 | Hypothesized; "exact result mapping not decoded"; hook `policy.coin_flip_bartender_first` | confirmed | RandResult<4 -> switch @188 false target SelectGlassBartender_C (Temp_class_Variable @77); V-T19 |
| T23 | 195 | ConfirmedCallHypothesizedCondition; "Compared constant assumed 0"; hook `policy.bust_player_decision (LP==0 hypothesized)` | confirmed | EqualEqual_IntInt(GetLP,0)==true @943/@3784: RunScriptAsync(CS_EVENT_020_00)@1089 -> GiveAbility GameOver_C@100; entry LP==0 -> GameOver_C@633; V-T23 |
| T24 | 196 | ConfirmedCallHypothesizedCondition; hook `policy.bust_player_decision + SearchModeService::start`; condition cites Start(true,false) from player controller | confirmed | EqualEqual_IntInt(GetLP,0)==false -> GetWorldSubsystem(BCS_SearchModeSubsystem)@3837 -> Start(false,false)@3867 -> K2_EndAbility@1988; V-T24 (also CS_Battle_Lose, CoinFlipResult=false) |
| T25 | 197 | ConfirmedCallHypothesizedCondition; "Relationship to the Bust-entry LP branch/T24 is not fully traced"; hook policy | confirmed | LP!=0 -> RunScriptAsync(CS_Battle_Lose)@1615 -> CoinFlip UI OnFinish_37D1 true: Shuffle(false)@3965 + glass Restart@2504 -> Turn.End@2857 -> ChoiseSkillItem_C@3070 -> EndAbility@3260; V-T25 |
| T27 | 199 | ConfirmedCallHypothesizedCondition; hook `terminal (Q3 resume hook: enter_state)` | confirmed | CS_Battle_Draw@127 -> EndAbility@10; export18 RestartMainGame -> CmdRestartMainGame 0x144d735c0 -> RestartMainGame 0x144df5ed0 -> EndGamePhase -> reset slots -> StartGamePhase 0x144df8240 -> Start; V-T27 expected_resume=Start |
| G09 | 210 | Hypothesized; "Inferred because no Blueprint ... references GA_MainGameState_Start_C"; hook `policy.start_game_phase (Q1)` | confirmed | StartGamePhase base 0x144dd6b90 guard this[0x58]==0, set +0x58=1, EndGamePhase peers, broadcast OnStartGamePhase(+0x38) 0x142302eb0; MainGame override 0x144df8240 guards [0x58]/[0x5d0]/0x141504aa0(this+0x5c8)[0x110]==4, base call 0x144df8b07; BP_Drinker_Player @40/@1209 grants Start_C Level=Conv_BoolToInt(FinishedOpening), InputID=-1; V-G09 |
| G13 | 214 | Hypothesized; "Possible developer/test shortcut key ... Condition not decoded"; hook `not wired (Q7 unverified shortcut)` | confirmed_dev_path | Dev build + key Two + Temp_bool_IsClosed==false -> push flow 353 @1319 -> OpenLevel @379; normal startup only LoadAsset @216 preload + boot flow -> WB_Title; V-G13, V-G13-NORMAL |

Also stale: file header line 1 "clean-room main-game session controller"; line
6 "hypothesized StartGamePhase -> Start link (G09)"; lines 15–17 "unresolved
b05 branch (open questions Q1–Q8...)"; state table line 77 Ending_02
"inherits ending family behavior (hypothesized, Q2)"; T29 row line 201 still
`Hypothesized` with hook `MainGameSession::enter_ending (Q2)` although p05 marks
it `blocked_reclassified` / `B-T29-BLUEPRINT-ENDING-TRIGGER`.

## Itemized gap checklist — T01–T29

Legend: line numbers are in `src/gameplay/main_game_session.cpp` at
`b15a13d`; vectors are p05 trace vector IDs.

### T01 Start -> PlayDrinkToBoard (V-T01)
- p05 confirmed: K[62]@1752 `RunScript(CS_Battle_Start)`; K[64]@1793
  `TransitionToNextState(PlayDrinkToBoard_C)` when ability init/run completes.
- Code `StartState` lines 847–873: runs `CS_Battle_Start` (870) then
  `replace_with(... PlayDrinkToBoard, "T01")` (871); matches the call/action.
- Gap (minor): no `Level=FinishedOpening?1:0` or `InputID=-1` on the Start
  ability grant (Q1/G09); transition is synchronous inside `on_enter` rather
  than after `CS_Battle_Start`/ability completion (MemoryScriptRunner sync
  path completes immediately, masking the wait).

### T02 PlayDrinkToBoard -> ShuffleDrinksOnBoard (V-T02)
- p05 confirmed: V-T02 trace `AcceptBottleSelection` ->
  `TransitionToNextState(ShuffleDrinksOnBoard_C)`; Blueprint
  CS_Battle_Bottle_Confirm/Cancel/Wait_Select task completes.
- Code lines 879–919: enter runs `CS_Battle_Bottle_Wait_Select` (892); Confirm
  runs `CS_Battle_Bottle_Confirm` and replaces T02 (900–906); Cancel runs
  `CS_Battle_Bottle_Cancel` and stays (908–912); Reroll handled by host
  `handle_reroll` (913–915, 747–769).
- Gap (minor / verify): transition fires immediately on the Confirm event
  rather than when the bottle-select task completes; extra host reroll logic
  (cost via `bar::adjust_coin_amount`, coin deduction) is not in p05 T02
  guard/actions.

### T03 ShuffleDrinksOnBoard -> SelectTrickCard (V-T03)
- p05 confirmed: shuffle animation + `Shuffle.End` events finish ->
  SendGameplayEventToAll(Shuffle.End), GiveAbilityAndActivateOnceOnDirector
  (SelectTrickCard_C), K2_EndAbility.
- Code lines 925–945: on_enter synchronously records Shuffle.Start (934),
  calls `setup_drink_deck` (935), broadcasts Shuffle.End (936), plays
  `LS_GlassShuffle` (937–940), records `activate_on_director` string (941–942),
  `replace_with` T03 (943).
- Gaps: (1) no wait/gate on shuffle animation/events — all actions fire in one
  enter; (2) `setup_drink_deck` is not listed in p05 T03 actions (it is listed
  for T16 CustomDeck; verify whether Shuffle truly calls SetupDrinkDeck at
  T03); (3) director activation is only a trace string, not an ability grant
  to the director; (4) `Shuffle.Start` not in p05 T03 actions (may be K[76]
  @2893 from state spec; verify asset).

### T04 SelectTrickCard -> SelectGlassPlayer (V-T04)
- p05 confirmed: trick selection ends; CS_Battle_Trick_Select_End runs;
  TransitionToNextState(SelectGlassPlayer_C).
- Code lines 951–984: `CS_Battle_Trick_Wait_Select` on enter (960);
  SkillItem.Selected or Menu.Confirm triggers `select_trick_card` /
  `finish_trick_card`, runs `CS_Battle_Trick_Select_End` (979), broadcasts
  `Skill.Movie.End` (980), replaces T04 (981).
- Gap (minor / verify): Menu.Confirm no-card fallback (973–975) is a host
  addition relative to V-T04; confirm it in the Blueprint.

### T05 SelectGlassPlayer -> SelectGlassBartender (V-T05, V-T05b)
- p05 confirmed: `Skip.Player` tag present (fast path OnHasTag @1528) OR
  wait/select completion with `Twice.Player` absent -> Send
  `Bacchus.Event.Glass.Selected` -> GiveAbilityAndActivateOnceWithEventData
  (SelectGlassBartender_C) -> K2_EndAbility.
- Code lines 990–1037: on `kGlassSelected`, records glass, runs
  `CS_Battle_Glass_Selected` (1020), broadcasts `Glass.Selected` (1021),
  evaluates `policies.player_glass_reselect` (default false, lines 469,
  1023–1024), then T05 replace (1032–1033).
- Gaps: (1) no gameplay-tag representation/query anywhere in session
  (`Skip.Player`, `Twice.Player`, `Twice.Fam` absent — grep confirms only
  owned_tags strings from state specs); no @1528 fast path; (2) branch driven
  by host policy instead of tag condition; (3) `CS_Battle_Glass_Selected`
  invocation/order (1020) is not in p05 T05 action list (verify script call
  site/ordering); (4) no explicit K2_EndAbility/ability activation semantics
  (replace emulates).

### T06 SelectGlassPlayer -> SelectGlassPlayer (V-T06)
- p05 confirmed: glass selected AND `HasGameplayTag(Twice.Player)` OnHasTag
  @1753 (Skip.Player absent) -> self re-entry `GiveAbilityAndActivateOnceWithEventData
  (GA_MainGameState_SelectGlassPlayer_C, Level=1)` -> K2_EndAbility.
- Code lines 1023–1029: legacy policy `player_glass_reselect`; detail
  `"reactivate_self ... reverse_glass_select=true"` and transition suffix
  `bIsReverseGlassSelect=true` (1027–1029); table row 178 Hypothesized.
- Gaps: tag check missing; `Level=1` missing; policy hook to remove; table
  confidence/condition wording stale; V-T06 trace actions not produced.

### T07 SelectGlassBartender -> SelectedGlassBoth (V-T07, V-T07b, V-TWICEFAM)
- p05 confirmed (Q5): whole SelectGlassBartender predicate is:
  (a) `Twice.Fam` present -> SendGameplayEventToAll(Glass.Selected.Fam) and
  re-grant `GA_Fam_SelectGlass_C` (in-state loop; V-TWICEFAM has
  transition_ids=[]);
  (b) else `Skip.Player` present @1975 -> SelectedGlassBoth_C;
  (c) else switch @1722 on `IsSelectedByPlayerAndBartender()`:
  true -> SelectedGlassBoth_C (T07), false -> SelectGlassPlayer_C (T08).
- Code lines 1043–1087: on_enter records `GA_Fam_SelectGlass` and
  `Glass.Selected.Fam` (1053–1054), resets `fam_glass_selected=false` (1052);
  on `kGlassSelectedFam`, `both = !policies.both_glass_selected ||
  policies.both_glass_selected(ctx)` (1076; default true line 471); T07 replace
  with suffix `"IsSelectedByPlayerAndBartender=true"` (1078–1080) without
  evaluating the handler.
- Gaps: (1) no `Twice.Fam` loop branch on entry/receive; (2) no `Skip.Player`
  OR `IsSelectedByPlayerAndBartender` state calculation (only host policy);
  (3) no glass placement handler state (player/fam slots not compared to
  implement IsSelectedByPlayerAndBartender); (4) V-T07b trace (Twice.Fam false,
  Skip.Player false, handler true) not reproducible from code inputs; (5)
  default policy true means T07 is always taken; `both_glass_selected` hook to
  remove/demote to explicit handler input.

### T08 SelectGlassBartender -> SelectGlassPlayer (V-T08)
- p05 confirmed: Twice.Fam absent AND Skip.Player absent AND
  IsSelectedByPlayerAndBartender()==false -> switch @1722 ->
  SelectGlassPlayer_C (K[53] dynamic target resolved).
- Code lines 1076, 1081–1084: reached only when `both_glass_selected` returns
  false; records `"dynamic_class=SelectGlassPlayer_C (hypothesized)"`.
- Gaps: legacy Hypothesized condition/table row 180; guard must be the
  recovered tag/handler predicate; trace suffix "hypothesized" must go;
  `both_glass_selected` policy to remove.

### T09 SelectedGlassBoth -> DrawCard (V-T09)
- p05 confirmed (Q3): Cheer was activated first by T10 and ended; glass return
  timeline finishes (`After Cheer` @2315 -> `ToEnd` @3031); WaitAbilityEnd
  (Cheer) @2335; WaitGameplayEvent(Turn.End) @219 satisfied; re-send Turn.End
  @536; TransitionToNextState(DrawCard_C) @729.
- Code lines 1093–1158: on_enter records `GlassToCenter` (1105–1108), sets
  `waiting_for_turn_end=true` (1104), handles external `kTurnEnd` immediately
  (1135–1154): records receive_event, broadcasts Turn.End (1151), replaces T09
  (1152). Detail line 1118 still says `"Turn.End (K[12] @219; source
  unresolved Q3)"`.
- Gaps: (1) no `WaitAbilityEnd(Cheer)` gate — an external Turn.End is accepted
  even if Cheer has not run/finished; (2) no glass-return timeline after Cheer
  (@2315/@3031); (3) `GlassToCenter` presentation is emitted at state entry
  before/while Cheer starts, opposite of post-Cheer timeline ordering; (4)
  p05 resolves the Turn.End source as self-sent @536 after Cheer/glass return;
  scenario workaround injects external `Turn.End` (lines 2276–2278) with stale
  Q3 comment; (5) stale trace wording line 1118.

### T10 SelectedGlassBoth -> Cheer (V-T10)
- p05 confirmed: unconditional entry: K2_ActivateAbility @3208 -> WaitDelay(0.2)
  -> OnFinish_1A2F @3213 -> K[103]@2961
  `GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_Cheer_C)`.
- Code lines 1109–1117: `policies.should_launch_cheer` (default true line 467)
  decides; if false logs `"skip_cheer T10 policy=false"`; if true pushes Cheer
  immediately (1114), no 0.2 s Delay.
- Gaps: policy condition is contrary to p05 unconditional entry (remove
  `should_launch_cheer` from decision; if retained for host testing, default
  must not imply conditional branch); 0.2 s WaitDelay/OnFinish timing missing;
  table row 182/condition wording stale ("Exact branch condition not
  decoded"); no Cheer ability `EndAbility` semantics modeled (pop back on
  safe path exists at 1582).

### T11 DrawCard -> SuggestChangeRules (V-T11)
- p05 confirmed: card draw/discard finished and skill-item loop drained;
  `bBlocksGameMenu=true`, `bEndsFamSkillOnBegin=true`; FinishDrawCard ->
  TransitionToNextState(SuggestChangeRules_C).
- Code lines 1164–1190: on_enter clears current_fam_skill (1174–1179), shows
  widgets, sets draw card count (1180–1184), records draw_card/EnterDiscardMode
  (1185–1186), records HideHandCards (1187), immediately replaces T11 (1188).
- Gaps: no draw/discard or skill-item loop drained wait — transitions on state
  enter; `WB_MainGame_BeforeStart_V2`/`WB_MainGame_DrawCard` show order is host
  sequencing (verify against asset); state spec flags already match
  (`blocks_game_menu=true`, `ends_fam_skill_on_begin=true` in state table line
  63).

### T12 SuggestChangeRules -> PlayDrinkToBoard fast path (V-T12)
- p05 `confirmed_call_partial_guard`: fast path containing ResetFamRuleGauge
  K[9]@234 -> K[10]@266 TransitionToNextState; exact branch predicate text not
  decoded (both branches target PlayDrinkToBoard).
- Code lines 1196–1216: predicate via `policies.suggest_rules_fast_path`
  (default false line 491); fast path zeroes `fam_rule_gauge`,
  `fam_rule_gauge_trigger_due`, `forced_next_turn` (1209–1211), records
  `"reset_fam_rule_gauge ... K[9] @234 fast_path"` (1212), replaces T12 (1213).
- Gaps: table row 184 says `Confirmed` instead of partial-guard status (enum
  `TransitionConfidence` lacks a partial-guard value); fast/slow branch
  predicate still host policy (p05 explicitly leaves predicate partial — keep
  documented as partial/blocker, not fully confirmed); extra resets of
  trigger_due/forced_next_turn not in p05 T12 acts (verify).

### T13 SuggestChangeRules -> PlayDrinkToBoard main path (V-T13)
- p05 confirmed: PlayFamAnimation(Idle), RunScript CS_Battle_FamRule_CutIn
  @1740, RunScript CS_Battle_FamRule_Suggest @3354, SendGameplayEventToAll
  CoolOff.Finish @5008, TransitionToNextState @266.
- Code lines 1218–1277: plays Fam_Idle (1220–1223), `bar::select_fam_rule`
  with hooks (1224–1239), runs CutIn async (1240), Suggest sync (1241),
  accept decision via `policies.accept_fam_rule_suggestion` with comment
  "PayFamRuleChangeCost / IsFamRuleGaugeFull predicate is hypothesized"
  (1243–1247), optional `apply_fam_rule_activation` (1250–1264), then
  `ctx.fam_rule_gauge = 0` labeled "host assumption; K[9] only proven on T12"
  (1265–1271), `ctx.current_turn += 1` (1272–1274), CoolOff.Finish broadcast
  (1275), replace T13 (1276).
- Gaps: (1) accept/pay decision remains explicitly hypothesized hook; p05 T13
  action list has no Pay call — owner should either recover pay predicate or
  document as open beyond p05; (2) gauge reset on main path is an admitted
  assumption (p05 only proves ResetFamRuleGauge K[9] on T12 fast path);
  (3) `current_turn += 1` is not in p05 T13 acts (p05 has AddCurrentTurn only
  on T15 ReduceAlcohol secondary flow) — verify or remove; (4) `select_fam_rule`
  / `apply_fam_rule_activation` rule-hook coupling.

### T14 ChoiseSkillItem -> SuggestChangeRules (V-T14)
- p05 confirmed: selection finished or wait-delay/loop exit; three
  TransitionToNextState sites K[94] (after WaitDelay), K[124] (skill-card
  loop), K[129] (break path); next=SuggestChangeRules.
- Code lines 1284–1335: on_enter shows widget, sets options, if total_tp==0
  hard-sets `total_tp = 1` with comment "host default (exact native value
  unresolved)" (1297–1302); waits Hovered/Selected; Selected -> T14
  `K[124] loop_exit` (1316–1325); Confirm -> T14 `K[129] break_path`
  (1327–1331).
- Gaps: K[94] WaitDelay exit path missing (no timed auto-advance); hard-coded
  TP=1 fallback is invented host value (unresolved native behavior) and should
  be flagged/blocked rather than silently defaulting; loop/T14 action detail
  does not include FinishSkillItemChoice but trace label is acceptable if
  documented.

### T15 ReduceAlcohol -> PlayDrinkToBoard (V-T15)
- p05 confirmed: state entry executes K[1]@10 TransitionToNextState
  immediately; secondary flow adds turn and sends CoolOff.Finish when
  `bIsFinished1stCheer`; V-T15 actions list TransitionToNextState first, then
  AddCurrentTurn(1), ConditionalSend CoolOff.Finish.
- Code lines 1341–1365: if b_is_finished_1st_cheer, increments current_turn
  and broadcasts CoolOff.Finish (1352–1357), else logs skip (1358–1361), then
  replaces T15 (1363).
- Gaps: ordering differs from p05 wording (secondary flow runs before the
  transition; "immediately K[1]@10" should transition first, with secondary
  WaitDelay flow afterward); no entry caller for ReduceAlcohol exists in
  session (`B-Q3-EXTERNAL-CALLERS`).

### T16 CustomDeck -> 1stCheers (V-T16)
- p05 confirmed: entry calls BCS_MainGameSubsystem:SetupDrinkDeck then
  K[3]@72 TransitionToNextState(1stCheers_C); only 6 bytecode statements.
- Code lines 1371–1395: sets reroll_cost 10 (1380–1382), `setup_drink_deck`
  (1383), replaces T16 (1384); extra `kReroll` handler (1387–1393, 747–769).
- Gaps: matches core T16; extra reroll host path not in p05 T16 actions
  (verify against asset); no entry caller (`B-Q3-EXTERNAL-CALLERS`).

### T17 1stCheers -> SelectGlassBartender (V-T17)
- p05 confirmed: K[84]@2400 GiveAbilityAndActivateOnceWithEventData
  (SelectGlassBartender_C) -> K[85]@2590 K2_EndAbility.
- Code lines 1401–1443: records ShuffleDrinkDeck, AddGlassToBoard,
  WB_PlayerAnimation (1410–1415), sets first_cheers_index=-1 (1416); on
  kGlassSelected or kConfirm, records selection, sets
  `b_is_finished_1st_cheer=true` (1434–1435), replaces T17 (1440).
- Gaps: prelude actions (ShuffleDrinkDeck/AddGlassToBoard/WB_PlayerAnimation)
  are not in p05 T17 guard/actions (verify they belong to predecessor/state
  animation); Menu.Confirm fallback with canned `GlassSelection{0,10}`
  (1431–1432) is a host invention not supported by p05/V-T17; no entry caller
  (`B-Q3-EXTERNAL-CALLERS`).

### T18 CoinFlip -> SelectGlassPlayer (V-T18)
- p05 confirmed: CoinFlip.Finish K[69]; `FixResult.Front forces 6 OR
  RandResult>=4` (GreaterEqual @135/@169) -> switch @188 true target
  SelectGlassPlayer_C; direct K[75]@2336 path also grants SelectGlassPlayer_C.
- Code lines 1449–1474: shows WB_CoinFlip/WB_CoinFlipResult, plays "Start
  CoinFlip", broadcasts CoinFlipFinish (1464), then decides via
  `policies.coin_flip_bartender_first` (default false line 473) -> T18 (1471).
- Gaps: no coin RNG/result state at all (`RandResult` 1..6, `FixResult.Front`
  forcing 6), no `>=4` threshold, no switch @188, no K[75]@2336 direct path;
  T18 selected by policy default only.

### T19 CoinFlip -> SelectGlassBartender (V-T19)
- p05 confirmed: `RandResult<4` -> switch @188 false target
  SelectGlassBartender_C (Temp_class_Variable @77); V-T19.
- Code lines 1465–1469: legacy policy `coin_flip_bartender_first`; suffix
  `"dynamic_class=SelectGlassBartender_C (hypothesized)"`; table row 191
  Hypothesized with old condition "exact result mapping not decoded".
- Gaps: same missing coin result/threshold logic as T18; policy hook and
  hypothesized wording must be replaced with recovered switch mapping.

### T20–T22 Cheer -> BustPlayer / BustBartender / BustBoth (V-T20, V-T21, V-T22)
- p05 confirmed: judge verdict (`IsBustedPlayer`, `IsBustedBartender`):
  (true,false)->BustPlayer (T20), (false,true)->BustBartender (T21),
  (true,true)->BustBoth (T22); K[337] RunScript CS_Battle_Judge_Start; Busted
  K[12]@201 K2Node_Select -> GiveAbilityAndActivateOnceWithEventData.
- Code lines 1480–1607: runs `CS_Battle_Cheers` (1489) and
  `CS_Battle_Judge_Start` (1493), resolves drinks/rules via bar_rules with
  hooks (1495–1558), broadcasts Glass.ReturnToDeck/Drank (1561–1562), sets
  `b_is_finished_1st_cheer=true` (1564–1567), computes
  `player_busted`/`fam_busted` via `is_bust_outcome` (1569–1575); if neither
  busted: records `"cheer_safe ... K[462] K2_EndAbility -> pop to
  SelectedGlassBoth"` and `sm.request_pop()` (1577–1584); else maps to the
  three bust states and `sm.request_clear(); sm.request_push(bust)` (1586–1605).
- Gaps: (1) judge verdict computed synchronously inside batched Cheer logic
  instead of gated on `CS_Battle_Judge_Start` completion / Busted callback;
  (2) no-bust (false,false) branch is not one of the p05 transitions (V-T20–22
  only cover three true combinations) — verify against Cheer blueprint
  K[462]; (3) extra `CS_Battle_Cheers`, bar rule pipeline, Glass.ReturnToDeck,
  Drank broadcasts are not in p05 T20–T22 action lists (state-spec evidence
  cites K[217]/K[25]/K[27], so likely real, but should be cited with blueprint
  function/offset); (4) `request_clear()` then `request_push` mutates entire
  stack including SelectedGlassBoth — verify against ability grant semantics
  before claiming equivalent; (5) session passes `ctx.rule_hooks` into Cheer
  rule resolution, so host hooks can alter bust outcomes.

### T23 BustPlayer -> GameOver (LP==0) (V-T23)
- p05 confirmed (Q4): `EqualEqual_IntInt(GetLP,0)==true` (K[45]@943 in
  K2_ActivateAbility; K[141]@3784 in Bust entry): `RunScriptAsync(
  CS_EVENT_020_00)@1089` -> OnCompleted/OnAborted -> GiveAbilityAndActivateOnce
  (GameOver_C)@100; entry LP==0 -> GameOver_C@633; EndAbility.
- Code lines 1613–1663: on_enter sets last_bust_outcome, runs
  `CS_EVENT_020_00` async (1623) AND `CS_Battle_Lose` async (1624), records
  `restart_glasses` (1625), broadcasts `Turn.End` @2857 (1626), then reads
  `get_lp()` (1628), compares `lp <= 0` (1629) and logs "constant 0
  hypothesized, T23" (1633), then calls `policies.bust_player_decision`
  (1634–1640; default lines 477–485) and replaces to GameOver (1643–1646).
- Gaps: (1) LP check/branch must happen before choosing scripts/actions, not
  after running both scripts and broadcasting Turn.End; (2) LP==0 path should
  run `CS_EVENT_020_00` only and GameOver; current code also runs
  `CS_Battle_Lose` and emits Turn.End/restart on GameOver path; (3) uses
  `lp <= 0` rather than exact `EqualEqual_IntInt(lp,0)`; (4) policy hook
  returns `GameOver`/`SearchMode`/`ChoiceSkillItem` instead of encoding
  LP + CoinFlip conditions; (5) trace/table legacy wording; (6) `CS_EVENT_020_00`
  is async in p05 with OnCompleted/OnAborted callbacks before GameOver — code
  treats MemoryScriptRunner completion synchronously and replaces immediately
  in same enter.

### T24 BustPlayer -> SearchMode sub-loop (LP!=0, coin result false) (V-T24)
- p05 confirmed (Q4/Q8): LP!=0 -> `RunScriptAsync(CS_Battle_Lose)` @1615 ->
  CoinFlip UI OnFinish_37D1 false -> LP check -> (LP==0 GameOver else)
  `GetWorldSubsystem(BCS_SearchModeSubsystem)@3837` -> `Start(false,false)
  @3867` -> Jump @3901/@1988 -> K2_EndAbility@1988; V-T24 trace includes
  RunScript(CS_Battle_Lose), CoinFlipResult=false, SearchModeSubsystem.Start
  (false,false).
- Code lines 1647–1656: reached when decision==SearchMode; records
  `search_mode_start "Start(true,false)"` (1651); calls
  `ctx.search_mode->start(true, false)` (1653) — **wrong first argument**;
  logs `"K[78] K2_EndAbility"` (1655) and `sm.request_pop()` (1656).
- Gaps: (1) `Start(true,false)` contradicts p05 `Start(false,false)` at @3867
  (the `true,false` call belongs to BP_PlayerController_MainGame K[101]@2344
  before StartGamePhase, not BustPlayer T24); (2) no CoinFlip UI/result false
  branch, no `CS_Battle_Lose` RemainLife LP argument, no coin flip result
  state; (3) gated by host flag `bust_player_search_mode` (header line 625)
  and policy; (4) `request_pop` vs K2_EndAbility semantics; (5) existing test
  asserts wrong `Start(true,false)` and `arg_a==true` (see legacy tests); (6)
  table row 196 confidence/wording legacy.

### T25 BustPlayer -> ChoiseSkillItem (LP!=0, coin result true) (V-T25)
- p05 confirmed: LP!=0 -> RunScriptAsync(CS_Battle_Lose)@1615 -> CoinFlip UI
  OnFinish_37D1 true (event @4114): `Shuffle(false)@3965` + glass Restart
  @2504 -> `SendGameplayEventToAll(Turn.End)@2857` -> ChoiseSkillItem_C@3070
  -> K2_EndAbility@3260; V-T25.
- Code lines 1657–1661 (decision==ChoiceSkillItem): records transition to
  ChoiseSkillItem with suffix `"K[110] after Turn.End"` and replaces; the
  Turn.End broadcast was already emitted at line 1626 on enter for every path;
  "RestartGlassLoop" is only a trace string at 1625 (no shuffle(false), no
  glass slot reset/restart).
- Gaps: no CoinFlip result UI branch (`WB_CoinFlip`/`WB_CoinFlipResult`,
  OnFinish_37D1 true); no `Shuffle(false)`@3965 or actual glass restart@2504;
  Turn.End emitted before LP/coin branch rather than after restart; no
  RunScriptAsync(CS_Battle_Lose) completion gating; default policy path
  bypasses T24 when flag false; table row 197 legacy wording.

### T26 BustBartender -> ChoiseSkillItem (V-T26)
- p05 confirmed: Bartender-bust win flow; K[28]@875 SendGameplayEventToAll
  (Turn.End) -> K[30]@1088 GiveAbilityAndActivateOnceWithEventData
  (ChoiseSkillItem_C) -> K[31]@1278 K2_EndAbility.
- Code lines 1669–1718: runs `CS_EVENT_010_00` async (1679) and
  `CS_Battle_Win` sync (1680), computes victory coin via
  `scoring::evaluate_victory_coin_reward` with hooks/scoring hooks
  (1682–1697), adds coin, shows coin display/sequence, marks fam won
  (1702–1713), broadcasts Turn.End (1714), replaces T26 (1716).
- Gaps: core Turn.End -> ChoiseSkillItem ordering matches p05; scoring coin
  calculation is beyond p05 T26 guard/actions (state spec K[155]@4546
  supports extra work) and scenario injects host
  `scoring_hooks.victory_coin_reward = 100` (lines 2245–2248) because U08
  base coin is unresolved — host placeholder in scenario, should be replaced
  by recovered/scoring evidence; `mark_fam_won`/CS_EVENT_010_00/CS_Battle_Win
  not in p05 T26 acts (verify asset evidence).

### T27 BustBoth -> terminal resume Start via CS_Battle_Draw (V-T27)
- p05 confirmed (Q3/Q8): K[4]@127 RunScriptAsync(CS_Battle_Draw) -> K[1]@10
  EndAbility; CS_Battle_Draw execution order includes
  `BCS_ChobiCommand_RestartMainGame_1` (export 18) -> CmdRestartMainGame
  0x144d735c0 -> RestartMainGame 0x144df5ed0: guard [this+0x58]!=0 &&
  [0x458]==0 -> set [0x459]=1 -> EndGamePhase (vtable+0x2f8) -> reset two
  actor slots [0xb0]/[0xb8] ([inner+0x120]=0; 0x144dab010(inner,0,0)) ->
  clear [0x458] -> StartGamePhase (vtable+0x2f0 -> 0x144df8240) -> restore
  [0x459]=0 -> GA_MainGameState_Start; V-T27 expected_resume=Start.
- Code lines 1724–1739: on_enter runs `CS_Battle_Draw` async (1734), records
  `"terminal ... no successor activation or TransitionToNextState observed
  (T27; resume Q3)"` (1735–1736) and EndAbility string (1737) — stays in
  BustBoth state; no transition/restart.
- Gaps: RestartMainGame chain is not implemented at all (no EndGamePhase,
  phase flags [0x58]/[0x458]/[0x459], actor slot reset, or restart to Start);
  table row 199 legacy ConfirmedCallHypothesizedCondition / hook "terminal
  (Q3 resume hook: enter_state)"; `MainGameSession::enter_state` exists only
  as manual test hook (2140–2143) and scenario never reaches BustBoth.

### T28 Ending_01 -> WB_GameOver UI choreography (V-T28)
- p05 confirmed: WB_Ending_Kari creates WB_GameOver_C, runs
  CS_Battle_GameOver, formats Ending ID into Message text, Delay before
  AchieveEnding/To GameOver; V-T28 trace `RunScript(CS_Battle_GameOver)` ->
  `AchieveEnding(Ending ID)` -> `CreateWidget(WB_GameOver_C)` -> `To GameOver`.
- Code `run_ending_family` lines 1884–1921: sets last_ending_id, shows
  WB_Ending_Kari, sets `ending_message = "Ending ID N"` placeholder string
  (1892), resolves ending presentation via scoring (1897–1904), runs
  `CS_Battle_GameOver` (1907), shows WB_GameOver (1908–1909), records delay
  (1911), calls `progress->achieve_ending(ending_id)` (1912), replaces
  GameOver (1920). Ending_01State (1923–1933) calls it with id 1; Ending_02
  (1935–1948) with id 2 and "hypothesized inherited ending family behavior".
- Gaps: (1) ordering of CreateWidget vs AchieveEnding differs from V-T28 trace
  (code shows WB_GameOver before AchieveEnding); (2) message string is a
  placeholder instead of real
  `KismetTextLibrary:Format stringtable A277EB524F4944BE08AEC28EB59328A1`;
  (3) no `ShowEnding`/`HideEnding` native helper or ending-script driven flow
  (Q2); (4) reachable only via clean-room `enter_ending` hook (Q2/T29) not
  the shipped event-script flow; (5) Ending_02 behavior explicitly
  hypothesized. Row 200 is Confirmed for UI choreography but not wired.

### T29 Ending trigger -> Ending_01 / Ending_02 (V-T29) [blocker]
- p05 `blocked_reclassified`: no transition to GA_MainGameState_Ending*
  observed; 0 external references across 3672 packages; shipped endings are
  event-script `AchieveEnding(EndingID=1..11)` + native ShowEnding 0x144d86610
  / HideEnding 0x144d7f010; blocker `B-T29-BLUEPRINT-ENDING-TRIGGER`.
- Code lines 201, 1869–1948, 2124–2138: T29 row still Hypothesized with hook
  `MainGameSession::enter_ending (Q2)`; `enter_ending` maps ID 1/2 to
  Ending_01/Ending_02 and pushes state, logging "T29 (trigger unobserved,
  Q2)"; EndingState (1869–1882) records template ID=-1; Ending_02 comment
  "hypothesized".
- Gaps: table status/wording must become `blocked_reclassified` with the
  B-T29 blocker citation; clean-room `enter_ending` push path should not be
  presented as ported game behavior; shipped event-script endings
  (AchieveEnding IDs 1..11, ShowEnding/HideEnding) are not implemented in the
  session/event-script handler layer.

## Itemized gap checklist — G06–G13 (map/global transitions in session scope)

G01–G05 and G12 belong to the boot/title module per header line 656
(`boot_sequence.*` / boot slice are outside this file); only helper functions
`begin_new_game_from_title` (2032–2040, returns `"From=NewGame?"`) and
`begin_continue_from_title` (2042–2047, returns `"From=Continue?"`) live here
and match the G02/G03 launch strings. `G04` challenge options and `G05` title
exit are not in this file (covered by boot/title/agent-57 docs audit).

### G06 MapEntry From=NewGame -> CS_EVENT_000_00 (V-G06)
- p05 confirmed: `ParseOption("From")=="NewGame"` -> RunScriptAsync
  (CS_EVENT_000_00) + delegate binds OnStarted/OnCompleted/OnAborted/OnFailed
  + Activate K[28]; OnCompleted handler K[39]@1068 clears bStartNewGame; this
  branch skips the G08 fall-through StartGamePhase block.
- Code `parse_map_entry_options` lines 263–304 matches NewGame/Continue/direct
  modes (case-insensitive values, `From=` parsing); `MapEntryState::on_enter`
  lines 782–832: sets `b_is_event_scene=true` (815), runs
  `CS_EVENT_000_00` async with only on_complete callback clearing
  `set_b_start_new_game(false)` (816–820), then **unconditionally** calls
  `maybe_start_game_phase` at 831.
- Gaps: (1) delegate binding/Activate K[28] and OnStarted/OnAborted/OnFailed
  paths are not modeled (only completion callback); (2) `maybe_start_game_phase`
  is invoked for NewGame too — with `MemoryScriptRunner(complete_immediately=
  true)` in the scenario it starts `Start` immediately even though p05 says
  NewGame skips the StartGamePhase fall-through and `CS_EVENT_000_00`'s
  `StartMainGame` command drives the phase (Q8); (3) scenario relies on this
  shortcut.

### G07 MapEntry From=Continue -> CS_Search_Continue (V-G07)
- p05 confirmed: From=="Continue" -> RunScript(CS_Search_Continue); launch
  string `From=Continue?` from WB_Title K[70]@2120.
- Code lines 821–824: sets `b_is_event_scene=false`, runs
  `CS_Search_Continue` sync; does not explicitly set `b_start_new_game=false`
  in MapEntry (title helper `MemoryProgressService::
  prepare_normal_continue_from_title` sets it at 372–376; if MapEntry is
  entered without that helper, stale flag could persist — verify); then
  unconditional `maybe_start_game_phase` at 831 (same G08 branch contamination
  as G06).
- Gaps: wrong/unconditional StartGamePhase trigger in this branch; no
  StartMainGame native handler (CS_Search_Continue digest has one
  StartMainGame command per p05 event_script_summary); otherwise script id
  matches V-G07.

### G08 MapEntry From other/absent -> BCS_MainGameSubsystem:StartGamePhase (V-G08)
- p05 confirmed: From neither NewGame nor Continue (or absent) -> K[13]@292
  GetWorldSubsystem(BCS_MainGameSubsystem) -> K[14]@322 StartGamePhase;
  BeginPlay path also does StartCameraFade(1,1,0.016667,...), creates
  WB_SharedDialogue_C + AddToPlayerScreen(0), DelayUntilNextTick loop.
- Code lines 793–831: records map_enter, `start_camera_fade(1.0)` (798),
  `show_widget("WB_SharedDialogue")` (799), records begin_play; Direct branch
  records `direct_entry` (828–829) then maybe_start_game_phase (831).
- Gaps: fade duration hard-coded 1.0 instead of p05 0.016667 (K[48]@1254;
  verify whether presentation abstraction normalizes); no
  DelayUntilNextTick/IsAnyScriptRunning loop modeled (code approximates with
  `running_scripts==0` in maybe_start_game_phase); no subsystem object /
  `GetWorldSubsystem`; G08 condition correctly first recognized in
  `parse_map_entry_options`, but same `maybe_start_game_phase` leakage into
  G06/G07.

### G09 StartGamePhase -> GA_MainGameState_Start (V-G09)
- p05 confirmed Q1: base 0x144dd6b90 guards `[this+0x58]==0`, sets +0x58=1,
  calls EndGamePhase (vtable+0x2f8) on peers, broadcasts OnStartGamePhase
  (delegate +0x38 via 0x142302eb0), returns true; MainGame override
  0x144df8240 guards [0x58]/[0x5d0]/`0x141504aa0(this+0x5c8)[0x110]==4` and
  calls base at 0x144df8b07; BP_Drinker_Player ReceiveBeginPlay @40 binds
  OnStartGamePhase, handler @1209 does K2_GiveAbilityAndActivateOnce
  (GA_MainGameState_Start_C, Level=Conv_BoolToInt(FinishedOpening), InputID=-1).
- Code `maybe_start_game_phase` lines 2014–2030: requires
  `awaiting_start_game_phase && running_scripts==0 && !started`; clears
  awaiting, sets started, records `"G09 -> Start (hypothesized native body)"`
  or `"G09 custom policy"`, optional `policies.start_game_phase` (2025–2027,
  policy declared header 501–503), else directly replaces with Start (2029).
  `MainGameSession::install` (2116–2122) bypasses MapEntry/gate and directly
  pushes Start with `start_game_phase_started=true`; `pump` (2145–2151)
  repeats maybe_start_game_phase after scripts complete.
- Gaps: no phase flag guard/set (`this[0x58]`, EndGamePhase clears), no
  MainGame override guards ([0x5d0], object vtable [0x110]==4), no peer
  EndGamePhase calls, no OnStartGamePhase broadcast, no BP_Drinker_Player
  handler, no Start ability `Level=FinishedOpening?1:0` or `InputID=-1`
  propagation, and `install` bypasses the gate entirely; `start_game_phase`
  policy hook still present; row 210 legacy Hypothesized text.

### G10 WB_GameOver Retry -> LV_Sandbox_MainGame (V-G10)
- p05 confirmed: On Retry K[106] -> Finished_831C0AB5 -> WidgetFadeOut +
  Delay(0.6) -> ResetProgressForNewGame K[40]@1252 -> AsyncSaveData K[42] ->
  GetRetryOpenLevelOptions K[46]@1466 -> OpenLevelBySoftObjectPtr
  (LV_Sandbox_MainGame) K[47]@1494; K[44] Not_PreBool(bChallengeChoiceOnly)
  -> set bStartNewGame.
- Code GameOverState (1745–1803, handler 1806–1862): on_enter runs
  CS_Battle_GameOver, shows WB_GameOver, growth transition, choice dialog,
  async save (1801). Retry handling lines 1818–1846: calls
  `presentation->start_camera_fade(layout.fade_out_delay_seconds)` (1815–1817),
  records retry, `progress->reset_progress_for_new_game()` (1824–1826),
  `async_save_data` (1827–1828), `set_b_start_new_game(!challenge_choice_only)`
  (1829–1834), policy `retry_open_level_options` (1836–1838; default empty
  line 497), `navigation->open_level_by_soft_object_ptr(layout.retry_map,true,
  options)` (1843), `sm.request_clear()` (1846).
- Layout constants from `scoring::result_screen_layout` (`scoring.cpp`
  1397–1409; header 682–685): `fade_out_delay_seconds=0.6`,
  `retry_map="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame"`,
  `title_map="/Game/Bacchus/Maps/Boot.Boot"`, `title_option="From=Menu?"` —
  matches p05 G10/G11 targets.
- Gaps: (1) no 0.6 s Delay timer between fade and ResetProgressForNewGame —
  code starts camera fade then immediately resets/saves/invokes
  OpenLevel in the same event handler; (2) `GetRetryOpenLevelOptions` native
  body still unresolved behind `retry_open_level_options` policy returning
  empty string (p05 G10 guard cites K[46]@1466; do not call empty options
  confirmed); (3) growth/choice/XP bookkeeping in on_enter is host-scoring
  behavior beyond p05 T28/G10 guard but likely from state/UI evidence — cite
  separately; (4) Retry button label/text override still policy
  `retry_text_override_key` (header 505, code 1768–1770; U16 unresolved).

### G11 WB_GameOver Title -> Boot.umap From=Menu? (V-G11)
- p05 confirmed: On Title K[104]@3147 -> Finished_3688DF84 -> FadeOut +
  Delay(0.6) -> OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true,
  "From=Menu?") @1594.
- Code handler lines 1847–1860: starts fade, records `gameover_title` and
  transition `to=Boot G11 options=From=Menu?`, calls
  `navigation->open_level_by_soft_object_ptr(layout.title_map, true,
  layout.title_option)` (1854–1856) where title_map Boot and title_option
  `"From=Menu?"`; `sm.request_clear()`.
- Gap: same missing 0.6 s Delay/fade sequencing before OpenLevel (no timed
  delay in either G10/G11); level path/options strings match.

### G12 WB_Title button -> WB_DifficultySelect / WB_Confirm (V-G12)
- p05 confirmed: NewGamePressed -> DoesSaveDataExist@2372 ?
  OpenConfirmDialog(WB_Setting_Confirm_C, NewGame) : OpenDifficultySelect
  (WB_DifficultySelect_C) @2475.
- Scope: implemented/owned by boot-title flow (`boot_sequence.*`, header line
  656 says G02/G03/G12 stay in boot/title flow); only spec row line 213 is in
  this file. No session gap identified here; agent-57 docs audit covers
  boot/title wording.

### G13 Boot.umap -> LV_Sandbox_MainGame dev Two key (V-G13, V-G13-NORMAL)
- p05 `confirmed_dev_path` (Q7): normal startup does only
  LoadAsset(LV_Sandbox_MainGame) @216 async preload (OnLoaded @1114 logs
  "Loaded MainGame Level") + WB_Boot/language/logo -> Show Title; OpenLevel
  @379 is reached only by DevelopmentBuild()==true (gates @1659/@1679) + key
  `Two` pushing continuation 353 @1319 + one-shot Temp_bool_IsClosed
  (@353/@368/@472) -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame,true,"") @379.
- Code: only spec row line 214 in `main_game_session.cpp`; it still says
  `Hypothesized`, trigger "Possible developer/test shortcut key (InpActEvt_
  AnyKey/F/One/Two)", condition "Condition not decoded ... likely debug/
  quick-start", hook "not wired (Q7 unverified shortcut)". No boot-flow code
  in this file (`boot_sequence.*` outside this audit's file scope).
- Gaps: spec row 214 must be reclassified `confirmed_dev_path` with the
  DevelopmentBuild/Two/Temp_bool_IsClosed guard and normal-path LoadAsset
  preload correction; boot module implementation of G13 (if any) should be
  verified separately against Q7 so normal startup does not model OpenLevel.

## Itemized gap checklist — Q1–Q8

| Q | p05 status & key evidence | Current session code | Gap to close |
|---|---|---|---|
| Q1 | resolved; StartGamePhase base 0x144dd6b90 guard `[+0x58]==0`, set +0x58=1, EndGamePhase peers, broadcast OnStartGamePhase(+0x38) 0x142302eb0; override 0x144df8240 guard + base 0x144df8b07; BP_Drinker_Player @40/@1209 grants Start Level=FinishedOpening?1:0, InputID=-1; StartMainGame 0x144df81f0 EventScene path base vs default override; V-G09 | `maybe_start_game_phase` 2014–2030 replaces Start when scripts done and `!started`; `policies.start_game_phase` hook 2023–2027; `install` 2116–2122 pushes Start directly; `StartState` 852–872 no Level/InputID; `b_is_event_scene` only logged 865–869 | implement base guard/flag/peer EndGamePhase/OnStartGamePhase broadcast; propagate Level=FinishedOpening?1:0 and InputID=-1; route StartMainGame event-scene vs default paths; remove `start_game_phase` policy; fix G09 row |
| Q2 | resolved + T29 blocked (`B-T29-BLUEPRINT-ENDING-TRIGGER`); Ending/_01/_02 have 0 external refs over 3672 packages; shipped endings via event scripts `AchieveEnding(1..11)` + ShowEnding 0x144d86610 / HideEnding 0x144d7f010; `CS_Battle_GameOver` ID1, `CS_EVENT_100_00` ID2, `CS_EVENT_END02_00` ID3 outside exec chain, END03..END10 IDs 4..10, CHALLENGE_100 ID11 | Blueprint ending state classes 1869–1948; `MainGameSession::enter_ending` hook 2124–2138; T29 row 201 Hypothesized; Ending_02 hypothesized 1943–1946; message "Ending ID N" 1892; no ShowEnding/HideEnding; no event-script ending command handling | mark T29 blocked_reclassified; do not treat Blueprint Ending states as normal shipped path; implement/report event-script AchieveEnding + ShowEnding/HideEnding integration (IDs 1..11) in event-script handler layer (coordinate with p09/p17 owner); replace placeholder message/stringtable format with recovered data |
| Q3 | partially resolved; Cheer always precedes DrawCard (K2_ActivateAbility @3208 -> WaitDelay(0.2) -> @3213 -> K[103]@2961 -> WaitAbilityEnd(Cheer)@2335 -> AfterCheer@2315 -> ToEnd@3031 -> Turn.End@536 -> DrawCard@729); BustBoth CS_Battle_Draw export18 RestartMainGame 0x144d735c0/0x144df5ed0 -> Start; external callers for CoinFlip/CustomDeck/1stCheers/ReduceAlcohol open (`B-Q3-EXTERNAL-CALLERS`; DA_LevelLook_L4 data ref only) | T10 policy `should_launch_cheer` 1109–1117, immediate push no 0.2 s; T09 accepts external Turn.End 1135–1154, no WaitAbilityEnd/glass return, stale "source unresolved Q3" 1118; T27 only records terminal 1729–1738; scenario injects external kTurnEnd 2276–2278; no transitions enter CoinFlip/CustomDeck/1stCheers/ReduceAlcohol except manual `enter_state` 2140–2143; scenario never visits them | make Cheer unconditional with 0.2 s delay; gate Turn.End after Cheer end + glass-return timeline; self-send Turn.End@536 then DrawCard; implement RestartMainGame chain to Start; keep B-Q3-EXTERNAL-CALLERS documented for the four entry-less states (don't fabricate predecessors); remove external Turn.End injection from scenario once T09 fixed |
| Q4 | resolved; both LP tests EqualEqual_IntInt(GetLP,0) @943/@3784; LP==0: CS_EVENT_020_00@1089 -> GameOver@100/entry@633; LP!=0: CS_Battle_Lose@1615 (Ints RemainLife:LP) -> CoinFlip UI (RandomBool, 2 s) -> OnFinish_37D1 false: LP check -> SearchMode Start(false,false)@3867/@1988; true: Shuffle(false)@3965 + Restart@2504 -> Turn.End@2857 -> ChoiseSkillItem@3070; SearchMode::Start 0x144e200f0 guards `[this+0x1f1]!=0 or r8b(arg2)!=0` return, sets [0x1f0]=0 etc.; blocker B-UFS-STARTSEARCHMODE-COMMAND for UFunction wrapper mapping | BustPlayer 1618–1662 runs both CS_EVENT_020_00 and CS_Battle_Lose + Turn.End before LP check; `lp<=0` 1629; policy decision 1634–1640; `Start(true,false)` 1653; Turn.End per-path absent; no coin UI/result; scenario sets LP manually 2236/2310/2323 | branch on exact LP==0 first; script/action sets per branch; pass RemainLife LP to CS_Battle_Lose; implement CoinFlip UI/result outcome and true/false branches; call `search_mode->start(false,false)` for T24; perform shuffle(false)+glass restart then Turn.End then ChoiseSkillItem; remove policy shortcut; fix tests expecting `Start(true,false)` |
| Q5 | resolved; SelectGlassBartender K[47..55]: Twice.Fam present loop -> Glass.Selected.Fam + GA_Fam_SelectGlass_C; else Skip.Player@1975 OR IsSelectedByPlayerAndBartender() -> SelectedGlassBoth_C; else -> SelectGlassPlayer_C; CoinFlip @77/@96/@135/@169/@188/@422: RandResult>=4 (1..6, FixResult.Front forces 6) true->SelectGlassPlayer_C else SelectGlassBartender_C; SelectGlassPlayer @1528/@1753: Skip.Player fast path; Twice.Player -> self Level=1; V-T05..T08, V-TWICEFAM, V-T18/T19 | SelectGlassPlayer 1005–1035 policy `player_glass_reselect`, no tags/Level=1; SelectGlassBartender 1043–1087 policy `both_glass_selected`, no Twice.Fam loop/Skip.Player/IsSelectedByPlayerAndBartender tracking; CoinFlip 1454–1473 policy `coin_flip_bartender_first`, no coin result/threshold | add gameplay tag state/queries (Skip.Player, Twice.Player, Twice.Fam); implement glass placement handler state for IsSelectedByPlayerAndBartender; implement Twice.Fam in-state loop; implement Twice.Player self re-entry with Level=1; implement CoinFlip RandResult/FixResult.Front >=4 switch; remove three policy hooks; update T06/T08/T19 rows and trace details |
| Q6 | resolved; WB_GameMenu native base BCS_GameMenuWidget ctor 0x144e5e450/vtable 0x147903f68/layout 76 widgets; bindings +0x340 0x144e60760: TitleButton 0x144e617d0, QuitButton 0x144e617b0, Back 0x144e5fc80, Setting 0x144e60ce0, TrickList 0x144e60d70; TitleButton OpenConfirmDialog(mode=1, ConfirmTitleMessage [0x698]), QuitButton mode=2 [0x6a8]; OpenConfirmDialog 0x144e60b70 -> callback 0x144e60190 -> deferred 0x144e5e7e0; Title resolves level + "From=Menu?" -> 0x142892ed0; Quit 0x142978a40 builds "quit variants" command; SYS_05BTN_END_000 = WB_GameOver (ja タイトル/en "Title Screen") vs SYS_05BTN_MNU_012 = WB_GameMenu TitleButton; CS_Menu_Exit script CDO property (command list BGM/SE/FadeOut/dialogue/Wait1.25), direct ExecuteUbergraph call site not found; blockers B-HELPER-SYMBOLS for helper internals | Session only opens `GameMenuService::open_game_menu()` on pause unless menu blocked (613–623, 2097–2099); MemoryGameMenuService increments open count only (header 454–461); no title/quit confirm dialog flow, no deferred quit, no `CS_Menu_Exit`, no `SYS_05BTN_MNU_012`; scoring.h:661 only defines `SYS_05BTN_END_000` for WB_GameOver left button; header line 5 mentions game menu block only | implement/interface WB_GameMenu quit-to-title flow (confirm dialog modes 1/2, title travel with "From=Menu?", Quit command path, Back/Close) or explicitly document as separate menu subsystem boundary with evidence; keep SYS_05BTN_END_000 (G10/GameOver) distinct from SYS_05BTN_MNU_012 (menu TitleButton); note CS_Menu_Exit data-only unknown trigger; B-HELPER-SYMBOLS remains |
| Q7 | resolved correction; normal Boot = LoadAsset@216 preload + WB_Boot/language/logo -> WB_Title; OpenLevel@379 only via DevelopmentBuild() gates @1659/@1679 + key Two push 353 @1319 + Temp_bool_IsClosed @353/@368/@472; One/F keys dev-gated helpers (F r.SetRes 1920x1080f); Default__Boot_C IsDevel=true; V-G13, V-G13-NORMAL | No boot flow code in `main_game_session.cpp`; G13 row 214 still legacy Hypothesized/not wired (Q7 unverified shortcut); boot code (`boot_sequence.*`, bootslice) outside this audit file | update G13 spec row to confirmed_dev_path wording; verify boot sequence module (outside this file) uses LoadAsset preload on normal path and dev gate only for OpenLevel@379; remove stale Q7 wording from session docs/headers |
| Q8 | resolved; 29 scripts / 774 commands decoded (`event_scripts_decoded.json` sha256 4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c); native handlers: StartMainGame 0x144df81f0 / Cmd 0x144d74a90 (EventScene=true registers OnCoinChangedForTrickCondition 0x144df2400 + setup 0x144df8000 + base StartGamePhase; default tail-calls MainGame override); RestartMainGame 0x144df5ed0 / Cmd 0x144d735c0; SearchMode::Start 0x144e200f0; AchieveEnding 0x144e051a0 (persists/dedups ID into [progress+0x168], broadcasts +0xb0/+0xd0, calls 0x14211c740), ShowEnding 0x144d86610, HideEnding 0x144d7f010; key scripts: CS_Battle_Draw 27 cmds (RestartMainGame export18), CS_Battle_Lose 14 cmds (StartSearchMode Win=false), CS_Battle_Win 62 cmds (3 StartSearchMode), CS_Battle_GameOver 7 cmds (AchieveEnding ID1 + Hide/Show), CS_EVENT_000_00 42 cmds (StartMainGame + StartSearchMode EventScene=true), CS_EVENT_000_01 97 cmds (StartMainGame EventScene=true + default), ending scripts END02..END10/CHALLENGE IDs 3..11, CS_Search_Continue 1 cmd StartMainGame; CS_Battle_Pose run by WB_GameMenu K[2]; blockers B-UFS-STARTSEARCHMODE-COMMAND, B-HELPER-SYMBOLS | Session invokes script IDs through `ScriptRunner` abstraction only (MapEntry CS_EVENT_000_00/CS_Search_Continue; Start CS_Battle_Start; T02 bottle scripts; T04 trick; T05 Glass_Selected; T13 FamRule scripts; Cheer; BustPlayer CS_EVENT_020_00/CS_Battle_Lose; BustBartender CS_EVENT_010_00/CS_Battle_Win; BustBoth CS_Battle_Draw; GameOver/Ending CS_Battle_GameOver; T26 etc.); no native handler dispatch for StartMainGame/RestartMainGame/SearchMode/AchieveEnding/ShowEnding/HideEnding; no `CS_Battle_Pose`; no CS_Menu_Exit/CS_Title_Exit; scenario uses MemoryScriptRunner immediate sync | wire session-level native handler effects for the key scripts: StartMainGame (CS_EVENT_000_00/CS_Search_Continue/CS_EVENT_000_01) -> StartGamePhase override/base path, RestartMainGame (CS_Battle_Draw export18) -> T27 resume, SearchMode Start command (Win=false etc.; wrapper mapping pending B-UFS-STARTSEARCHMODE-COMMAND), ending scripts AchieveEnding/ShowEnding/HideEnding; invoke CS_Battle_Pose from WB_GameMenu K[2] when menu handling implemented; don't fake script completion order with immediate MemoryScriptRunner in parity runs |

## Legacy tests pinning old b05 hypotheses (owner to update with p05)

Observed via `Select-String` on `tests/gameplay/test_main_game_session_*.cpp`
at `b15a13d` (read-only; owner agent-20 said they are editing these files):

- `test_main_game_session_evidence.cpp`: tests
  `r15_evidence_state_table_matches_b05_json` (line 161) and
  `r15_evidence_transition_table_matches_b05_json` (line 293) compare against
  b05 JSON; line 306 counts hypothesized; lines 329–333/354 expect
  `hypothesized == 6` (matches current legacy table, will fail once p05 status
  applied); lines 361–363 pin T24 hook
  `"policy.bust_player_decision + SearchModeService::start"`; line 381 pins
  `"policy.retry_open_level_options"`; line 385 pins
  `"OpenLevelBySoftObjectPtr(Boot, From=Menu?)"`; lines 711–738 pin default
  policy callbacks (`should_launch_cheer`, `player_glass_reselect`,
  `both_glass_selected`, `coin_flip_bartender_first`,
  `suggest_rules_fast_path`, `accept_fam_rule_suggestion`,
  `retry_open_level_options`, `retry_text_override_key`,
  `!policies.start_game_phase`, and `bust_player_decision` GameOver /
  ChoiceSkillItem / SearchMode / no-progress SearchMode). Need p05-driven
  assertions instead of policy-hook existence.
- `test_main_game_session_flow.cpp`: line 84 expects trace
  `"G09 -> Start (hypothesized native body)"`; lines 399, 418–432 pin policy
  override for T06 and trace `"bIsReverseGlassSelect=true"`; lines 440–462,
  493–507, 553 pin T10 policy-disabled path (`skip_cheer T10 policy=false`)
  and T10 trace; lines 468–484 pin T08 policy false +
  `"dynamic_class=SelectGlassPlayer_C (hypothesized)"`; lines 580, 652, 713
  pin `suggest_rules_fast_path` / `accept_fam_rule_suggestion` policies.
- `test_main_game_session_results.cpp`: line 189 expects no T19 by default;
  lines 197–207 override `coin_flip_bartender_first` and pin
  `"dynamic_class=SelectGlassBartender_C (hypothesized)"`; lines 253, 371–385
  pin T25 `"K[110] after Turn.End"`; lines 350–364 pin T23 policy/GameOver
  replace detail; lines 388–407 pin T24 `search_mode_start` detail
  `"Start(true,false)"` and assert `arg_a == true`, `arg_b == false` — this
  directly contradicts p05 T24 `Start(false,false)` @3867 and must change;
  lines 411–420 pin `bust_player_decision` policy override forcing GameOver
  with LP > 0 (policy-only test to remove with hook).
- `run_full_round_scenario` (session cpp lines 2231–2351) also encodes host
  shortcuts that must follow p05 once controller is updated: victory coin
  host hook 100 (2245–2248), `suggest_rules_fast_path` every third cheer
  (2249–2254), external `kTurnEnd` injection (2275–2278), manual LP/intox
  setup (2297–2323), and scenario coverage misses CoinFlip, CustomDeck,
  FirstCheers, ReduceAlcohol, BustBoth, Ending, MapEntry Continue.

## Blockers and out-of-scope notes

- **Blockers from p05 that remain genuinely open** [blocker]:
  `B-Q3-EXTERNAL-CALLERS` (no static caller activating CoinFlip/CustomDeck/
  1stCheers/ReduceAlcohol; next probe scan imports/import tables + live WARP
  instrumentation or disassemble 0x144d38f20), `B-T29-BLUEPRINT-ENDING-TRIGGER`
  (zero external refs to Ending assets across 3672 packages; event-script
  endings only), `B-UFS-STARTSEARCHMODE-COMMAND` (native UFunction wrapper for
  `BCS_ChobiCommand_StartSearchMode` not disassembled; 0x144e200f0 decoded),
  `B-HELPER-SYMBOLS` (helper interns 0x144cec630/0x142892ed0/0x142978a40/
  0x144df2400/0x144df8000 and ShowEnding widget helper 0x144484390 unnamed).
- **T12 partial guard**: `confirmed_call_partial_guard` — fast-path predicate
  not fully decoded in Kismet; session policy `suggest_rules_fast_path` is a
  documented partial/blocker, not a recovered predicate. Should be recorded
  as partial confidence in code/tests rather than `Confirmed`.
- **T13 pay/accept predicate** and **G10 GetRetryOpenLevelOptions**, **U16
  ResolveRetryButtonText**, **U08 victory coin base (scenario hook)**, and
  **`ChoiseSkillItem` TotalTP fallback=1** are unresolved/host-default areas
  observed in this file; these were not resolved by p05's Q1–Q8 table and
  should be tracked as explicit blockers/host assumptions (coordinate with
  agent-5/agent-38 RuleHooks + scoring owners), not left as silent defaults.
- **Out of file scope**: G01–G05, G12 boot/title flows (`boot_sequence.*`,
  `bootslice`, `loc_ui_boot`), full event-script VM/command dispatch
  (`analysis/gameplay/event_scripts_decoded.json`, p09/p17 owners),
  bar rules/RuleHooks internals (`bar_rules.*`, p04/p71, agents 5/38/47), and
  UI asset realization (`presentation` abstraction). This audit only checked
  session-controller-facing gaps and greps for Q6/Q7/Q8 symbols.

## Handoff / Next steps (for owner agent-20 / agent-47)

Priority order for exact p05 session-controller implementation:

1. **P0 — fix Q4 BustPlayer branching first** (`src/gameplay/main_game_session.cpp`
   1613–1663): evaluate `GetLP()==0` before running scripts; LP==0 ->
   CS_EVENT_020_00 async -> GameOver; LP!=0 -> CS_Battle_Lose (with LP arg) ->
   CoinFlip UI result; false -> `search_mode->start(false,false)` + end;
   true -> Shuffle(false) + glass restart + Turn.End + ChoiseSkillItem. Delete
   `bust_player_search_mode`/`bust_player_decision` policy branch; update
   `test_main_game_session_results.cpp:388–407` from `Start(true,false)` to
   `Start(false,false)`.
2. **P0 — Q5 glass/coin predicates** (`1005–1087`, `1454–1473`): add tag/handler
   state, Twice.Fam loop, Twice.Player self re-entry Level=1, Skip.Player fast
   path, IsSelectedByPlayerAndBartender switch, CoinFlip RandResult>=4 /
   FixResult.Front switch; remove `player_glass_reselect`,
   `both_glass_selected`, `coin_flip_bartender_first`; update trace details
   and T06/T08/T19 rows.
3. **P0 — Q3 T09/T10/T27** (`1093–1158`, `1724–1739`): make Cheer
   unconditional after WaitDelay(0.2); gate DrawCard on WaitAbilityEnd(Cheer)
   + glass-return timeline + self-sent Turn.End@536; remove `should_launch_cheer`;
   implement RestartMainGame chain from CS_Battle_Draw export18 to Start;
   remove external Turn.End injection from scenario.
4. **P0 — Q1/G09 StartGamePhase** (`2014–2030`, `2116–2122`): implement guard
   `[+0x58]`, flag set, peer EndGamePhase, OnStartGamePhase broadcast, Start
   ability Level=FinishedOpening?1:0 + InputID=-1; remove `start_game_phase`
   policy; clarify `install()` direct path; eliminate G06/G07 leakage through
   `maybe_start_game_phase` (only G08 fall-through directly calls StartGamePhase;
   script StartMainGame handler drives phase for NewGame/Continue).
5. **P1 — Q2/T28/T29 endings**: reclassify row 201 blocked_reclassified,
   replace placeholder ending message/format and order (AchieveEnding then
   To GameOver per V-T28), and integrate event-script AchieveEnding(1..11) +
   ShowEnding/HideEnding rather than relying on `enter_ending` Blueprint state
   push; keep B-T29 documented as dead Blueprint states.
6. **P1 — T12/T13/T14/T15/T17 details**: mark T12 as partial guard (add enum
   value or explicit partial status) and document predicate blocker; remove
   unproven `current_turn += 1` and gauge-reset assumption in T13 or cite
   evidence; add T14 K[94] WaitDelay exit and remove invented `total_tp=1`
   fallback; reorder T15 secondary flow after immediate transition; remove
   canned `GlassSelection{0,10}` T17 fallback; verify T03 director grant /
   setup_drink_deck and T04 confirm fallback against assets.
7. **P1 — Q6/G10/G11**: implement/confirm WB_GameMenu confirm-quit-title flow
   boundary (or explicitly document absence as menu subsystem gap with Q6
   citations), add 0.6 s delayed sequencing for G10/G11, keep
   SYS_05BTN_END_000 vs SYS_05BTN_MNU_012 distinct, and resolve/document
   GetRetryOpenLevelOptions and retry text override policies.
8. **P2 — evidence table & tests**: update all 12 confidence rows listed
   above, file header lines 1–19 (clean-room/unresolved wording), G13 row
   (confirmed_dev_path + Q7 normal preload correction), Ending_02 hypothesized
   comment; then rewrite legacy tests (`test_main_game_session_evidence/
   flow/results`) to assert p05 statuses/vectors instead of b05/policy
   behavior, and re-run `bar_state_machine` validator + C++ session tests once
   owner is ready for verification. Coordinate with agent-26 (p14 parity
   harness for p05 trace vectors), agent-57 (docs stale wording), agent-5/38
   (RuleHooks audit), and note p05's four blockers remain unresolved.
