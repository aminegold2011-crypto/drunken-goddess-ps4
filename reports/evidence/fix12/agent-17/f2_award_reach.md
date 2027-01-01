# fix12 agent-17 — F2 static award reachability + MarkFamWon polarity evidence

Schema: `dgps4.fix12.agent17.f2_award_reach/1`

Derived deterministically by `tools/parity/fix12_agent17_f2_award_reach.py` from pinned inputs (no timestamps; original exe/bundle never copied, only derived data).

## Verdicts

- F2 static single award: **CONFIRMED_STATIC** (static proof only; live original runtime capture: **BLOCKED**)
- MarkFamWon polarity: **CONFIRMED** — first win (true) -> `CS_EVENT_010_00`; repeat win/no save (false) -> `CS_Battle_Win`
- PopCoin dynamic caller: **UNRESOLVED_STATIC_BLOCKED_RUNTIME**

## EventScript exhaustive sweep

Semantics: recovered CBS If/Switch/Jump/RunScript/Random/Weight; Op absent=Equal, Value absent=1; bNegate; DemoBuild native raw=false; Random explores all candidates. Domains are truth-vector-equivalence representatives derived from the predicates actually present in each closure (exhaustive for those predicates).

| entry script | closure | envs | award range (min..max) | per-env distribution | anomalies | jump mismatches | unresolved RunScript |
|---|---|---|---|---|---|---|---|
| `CS_Battle_Draw` | 1 | 2 | 1..1 | 1..1:2 | 0 | 0 | 0 |
| `CS_EVENT_010_00` | 1 | 2 | 1..1 | 1..1:2 | 0 | 0 | 0 |
| `CS_EVENT_110_00` | 1 | 2 | 0..1 | 0..0:1, 1..1:1 | 0 | 0 | 0 |
| `CS_Battle_Win` | 12 | 9216 | 1..1 | 1..1:9216 | 0 | 0 | 0 |

DemoBuild sensitivity (`CS_Battle_Win`, demo_build in {False, True}): 18432 envs, award range 1..1, anomalies 0.

### `CS_Battle_Draw`

- Closure: `CS_Battle_Draw`
- AddCoinBattleWin sites in closure: `CS_Battle_Draw#26|pc=26`
- Condition variables: `fam_table_level` (int, 1 occurrences, preds ['GreaterOrEqual:2'])
- Representative domains: `fam_table_level`=[0, 2]
- Award site-set distribution: `CS_Battle_Draw#26`: 2 envs
- Site selection predicate `True (always)` exact: **True** (table `{"CS_Battle_Draw#26": {"False": 0, "True": 2}}`)

- Witness `1..1|CS_Battle_Draw#26`: `{"fam_table_level": 0}`

### `CS_EVENT_010_00`

- Closure: `CS_EVENT_010_00`
- AddCoinBattleWin sites in closure: `CS_EVENT_010_00#34|pc=8`
- Condition variables: `fam_overkill` (bool, 1 occurrences, preds ['bool'])
- Representative domains: `fam_overkill`=[False, True]
- Award site-set distribution: `CS_EVENT_010_00#34`: 2 envs
- Site selection predicate `True (always)` exact: **True** (table `{"CS_EVENT_010_00#34": {"False": 0, "True": 2}}`)

- Witness `1..1|CS_EVENT_010_00#34`: `{"fam_overkill": false}`

### `CS_EVENT_110_00`

- Closure: `CS_EVENT_110_00`
- AddCoinBattleWin sites in closure: `CS_EVENT_110_00#28|pc=40`
- Condition variables: `fam_overkill` (bool, 1 occurrences, preds ['bool'])
- Representative domains: `fam_overkill`=[False, True]
- Award site-set distribution: `CS_EVENT_110_00#28`: 1 envs; `none`: 1 envs
- Site selection predicate `fam_overkill` exact: **True** (table `{"CS_EVENT_110_00#28": {"False": 0, "True": 1}, "none": {"False": 1, "True": 0}}`)

- Witness `0..0|none`: `{"fam_overkill": false}`
- Witness `1..1|CS_EVENT_110_00#28`: `{"fam_overkill": true}`

### `CS_Battle_Win`

- Closure: `CS_Battle_Win`, `CS_Comic_Exit`, `CS_Comic_ImageIn`, `CS_Comic_ImageOut`, `CS_EVENT_080_00`, `CS_EVENT_110_00`, `CS_EVENT_110_01`, `CS_EVENT_230_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END09_00`, `CS_EVENT_END10_00`, `CS_EVENT_GoddessFragment_00`
- AddCoinBattleWin sites in closure: `CS_Battle_Win#125|pc=26`, `CS_EVENT_110_00#28|pc=40`
- Condition variables: `advance_condition_met_on_win` (bool, 2 occurrences, preds ['bool']); `current_phase` (int, 3 occurrences, preds ['Equal:0', 'Equal:4', 'LessOrEqual:3']); `demo_build` (bool, 8 occurrences, preds ['bool']); `fam_in_room` (bool, 3 occurrences, preds ['bool']); `fam_overkill` (bool, 5 occurrences, preds ['bool']); `fam_retreat_on_win` (bool, 5 occurrences, preds ['bool']); `fam_table_level` (int, 5 occurrences, preds ['GreaterOrEqual:2', 'GreaterOrEqual:4']); `game_level` (int, 10 occurrences, preds ['Equal:3', 'Equal:4', 'Equal:5']); `key_item_spit_on_win` (bool, 5 occurrences, preds ['bool']); `key_items_return_on_win` (bool, 8 occurrences, preds ['bool']); `result_index` (int, 3 occurrences, preds ['Equal:2', 'Equal:30'])
- Representative domains: `advance_condition_met_on_win`=[False, True]; `current_phase`=[0, 1, 4, 5]; `demo_build`=[False]; `fam_in_room`=[False, True]; `fam_overkill`=[False, True]; `fam_retreat_on_win`=[False, True]; `fam_table_level`=[0, 2, 4]; `game_level`=[0, 3, 4, 5]; `key_item_spit_on_win`=[False, True]; `key_items_return_on_win`=[False, True]; `result_index`=[0, 2, 30]
- Award site-set distribution: `CS_Battle_Win#125`: 8640 envs; `CS_EVENT_110_00#28`: 576 envs
- Site selection predicate `game_level == 3 and key_items_return_on_win and fam_overkill` exact: **True** (table `{"CS_Battle_Win#125": {"False": 8640, "True": 0}, "CS_EVENT_110_00#28": {"False": 0, "True": 576}}`)
- External-input wait loop `CS_EVENT_230_00@97->75` -> `CBS_Command_Label` label `運命の選択` (region 75..97), region has AddCoinBattleWin: **False** (non-productive; zero further awards)

- Witness `1..1|CS_Battle_Win#125`: `{"advance_condition_met_on_win": false, "current_phase": 0, "demo_build": false, "fam_in_room": false, "fam_overkill": false, "fam_retreat_on_win": false, "fam_table_level": 0, "game_level": 0, "key_item_spit_on_win": false, "key_items_return_on_win": false, "result_index": 0}`
- Witness `1..1|CS_EVENT_110_00#28`: `{"advance_condition_met_on_win": false, "current_phase": 0, "demo_build": false, "fam_in_room": false, "fam_overkill": true, "fam_retreat_on_win": false, "fam_table_level": 0, "game_level": 3, "key_item_spit_on_win": false, "key_items_return_on_win": true, "result_index": 0}`

Global decoded bundle structure: 126 scripts, 65 Jump commands / 0 mismatches, 152/153 RunScript targets resolved (unresolved: CS_Serach_ConfirmFinishSearch#44).

## GA_MainGameState_BustBartender Kismet anchors (CUE4Parse probe)

- Probe: tools/gameplay/state_probe 1.2.2.202612, loaded 2, failed 0, mappings generated_from_shipping_executable
- Asset: 31 exports / 29 functions; ExecuteUbergraph export 9 (334 statements)
- Function entries: `Bust`@6909, `K2_ActivateAbility`@6087, `PopCoin`@8364, `Start Select Reward Item`@7302, `Wait Item Select`@8344, `Wait Check Unhover`@8349, `Restart Check Unhover`@8354, `After Reject`@8359, `Choise Get Special Item`@7795, `OnSelectDrinkCoutinue`@7657, `OnSelectGoOutBar`@7519

| check | result | detail |
|---|---|---|
| `markfamwon_call_4349` | PASS | `{"callee": "BCS_PlayerProgressSubsystem:MarkFamWon", "offset": 4349, "return_var": "CallFunc_MarkFamWon_ReturnValue"}` |
| `markfamwon_to_switch_index_4391` | PASS | `{"copy": "CallFunc_MarkFamWon_ReturnValue -> Temp_bool_Variable", "offset": 4391}` |
| `script_literal_4410` | PASS | `{"basename": "CS_EVENT_010_00", "offset": 4410, "path": "/Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00.CS_EVENT_010_00", "var": "Temp_object_Variable_1"}` |
| `script_literal_4429` | PASS | `{"basename": "CS_Battle_Win", "offset": 4429, "path": "/Game/Bacchus/EventScript/Battle/CS_Battle_Win.CS_Battle_Win", "var": "Temp_object_Variable_2"}` |
| `runscriptasync_switch_4546` | PASS | `{"call": "CBS_AsyncAction_RunScript:RunScriptAsync", "case_false_var": "Temp_object_Variable_2", "case_true_var": "Temp_object_Variable_1", "index_term": "Temp_bool_Variable", "markfamwon_false_selects": "CS_Battle_Win", "markfamwon_true_selects": "CS_EVENT_010_00", "offset": 4546}` |
| `runscriptasync_result_isvalid_4631` | PASS | `{"note": "follow-on IsValid(RunScriptAsync return); the RunScriptAsync call itself is at @4546", "offset": 4631}` |
| `popcoin_export_entry` | PASS | `{"popcoin_entry": 8364, "popcoin_export_index": 23, "start_select_reward_item_entry": 7302}` |
| `popcoin_entry_not_jumped_to` | PASS | `{"function_exports_entering_8364": ["PopCoin"], "statements_mentioning_8364": [8364]}` |
| `popcoin_localcall_only_5828` | PASS | `{"localcall_offsets": [5828], "next_function_entry": 6087, "owner_function_entry": 5625, "owner_function_names": ["EventReceived_344672E54150CD98197E418DAF8970EC"]}` |
| `eventreceived_344672_binding_7422` | PASS | `{"bind_delegate_offsets": [7422], "event_export_names": ["EventReceived_344672E54150CD98197E418DAF8970EC"], "event_tag": "Bacchus.Event.SkillItem.Selected", "localcalls_to_start_select_reward_item": [], "pushed_continuation_7312": "PushingAddress=7332", "statements_mentioning_7302": [7302], "wait_event_offset": 7332}` |
| `popcoin_delay_resume_8518` | PASS | `{"delay_seconds": 0.5, "offset": 8518, "resume_offset": 1536}` |
| `popcoin_body_8364_widget_lookup` | PASS | `{"note": "@8364 clears FoundWidgets; @8375 GetAllWidgetsOfClass(WB_MainGame_C); @8482 local virtual Pop Coin UI", "offset": 8364, "statements": [8364, 8375, 8482], "widget_class": "WB_MainGame_C"}` |
| `addcoinbattlewin_execute_order` | PASS | `{"add_coin_call_sites": [136], "add_coin_offset": 136, "calc_victory_coin_reward_offset": 56, "delay_0.5_resume_offset": 26, "exports": 4, "reached_by_entry_182": true, "statement_count": 18, "ubergraph_export_index": 3}` |

AddCoinBattleWin command: 4 exports / 2 functions; ExecuteUbergraph export 3 (18 statements); AddCoin call offsets [136].

## Scan-refs corroboration (9 handler/event names, 3672 packages)

Pattern: `Start Select Reward Item|Wait Item Select|Wait Check Unhover|Restart Check Unhover|After Reject|PopCoin|Choise Get Special Item|OnSelectDrinkCoutinue|OnSelectGoOutBar`
- packages_scanned=3672, packages_failed=0, matching_packages=3
- `Bacchus/Art/UI/MainGame/DrawCard/WB_MainGame_DrawCard.uasset`: matched_names=['PopCoinUI'], matched_exports=['PopCoinUI'], matched_imports=[]
- `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`: matched_names=['After Reject', 'Choise Get Special Item', 'OnSelectDrinkCoutinue', 'OnSelectGoOutBar', 'PopCoin', 'Restart Check Unhover', 'Start Select Reward Item', 'Wait Check Unhover', 'Wait Item Select'], matched_exports=['After Reject', 'Choise Get Special Item', 'OnSelectDrinkCoutinue', 'OnSelectGoOutBar', 'PopCoin', 'Restart Check Unhover', 'Start Select Reward Item', 'Wait Check Unhover', 'Wait Item Select'], matched_imports=[]
- `Bacchus/Gameplay/MainGame/State/GA_MainGameState_DrawCard.uasset`: matched_names=['PopCoinUI'], matched_exports=[], matched_imports=[]
- All scan checks pass: True

## Original exe MarkFamWon proof

- Exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151393064 B), image base `0x140000000`
- Name string `MarkFamWon` at VA `0x1478e2c00`; FName table pairs -> getter `0x144d041f0` and thunk `0x144d248f0`; thunk calls implementation `0x144e0d530` (no direct call sites found in .text)
- Implementation: reads save pointer `[rcx+0x3d8]`; tests byte `[save+0x1b8]`; false return at `0x144e0d5db`; true branch `0x144e0d5e8` writes byte `[save+0x1b8]=1`, once-guard `[rdi+0x41a]`, returns AL=1 at `0x144e0d61a`, ret at `0x144e0d621`
- Polarity: TRUE = save pointer resolved and byte [save+0x1b8] was 0 at entry; sets [save+0x1b8]=1 and returns true (first win); FALSE = save pointer null/unresolved, or byte [save+0x1b8] != 0 at entry (already won); no flag write

| check | result |
|---|---|
| `exe_identity` | PASS |
| `single_markfamwon_ascii_hit` | PASS |
| `fname_table_pairs` | PASS |
| `thunk_calls_impl_0x144e0d530` | PASS |
| `impl_body_and_key_instructions` | PASS |
| `getter_and_thunk_bodies` | PASS |

## Residual blockers / honesty

- Live original runtime capture: BLOCKED — no live original PC / PS4 capture was available; this tool proves the static decoded-script and original-exe halves only and must not be reported as runtime/console PASS
- PopCoin dynamic caller: UNRESOLVED_STATIC_BLOCKED_RUNTIME — whether any runtime path invokes Start Select Reward Item during a BustBartender resolution is not decidable from static decoded data; requires original runtime capture (B_RUNTIME_CAPTURE)
- Full Kismet CFG reachability digest (26 roots / 334 statements) is agent-46's evidence on `agent-46/help-fix12`; this tool only asserts independent statement anchors and cross-reference counts for the MarkFamWon/SwitchValue/PopCoin/AddCoinBattleWin subset.
- Decoded bundle has one pre-existing unresolved RunScript (`CS_Serach_ConfirmFinishSearch#44` -> `CS_EVENT_060_00`, not present; bundle carries `CS_EVENT_060_01`); it is outside all four F2 closures and does not affect this proof.
