# fix12 agent-15 round 2 — T26/F2 award-path audit (original Kismet vs port)

- Schema: `dgps4.fix12.agent15.t26_award_paths/1`
- Tool: `tools/parity/fix12_agent15_t26_award_paths.py`
- Evidence digest: `3750844dcabce24717bd5c9904e1536e76d2aa07a32d6e5e50bbe72149721be0`
- Checks pass: `True` (failed: [])

## Sources

| Input | Path label | SHA-256 | Bytes |
|---|---|---|---|
| probe | `reports/evidence/fix12/agent15/state_probe_t26_award_paths.json` | `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334` | 250855 |
| scan_refs | `reports/evidence/fix12/agent15/scan_refs_t26_award_paths.json` | `f3e16978fb9dfc7cd1fdd5b21bd7a5d800cc3c4b3a7c5b38925b506039e4e9c2` | 7035 |
| decoded | `analysis/gameplay/event_scripts_decoded.json` | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` | 3447156 |
| handlers | `src/story/src/recovered_core_handlers.cpp` | `f083d35af72a4ab77f677408a6903fe1310193e7471fe45b62b02f24493eb0d4` | 35892 |
| vm | `src/story/src/vm.cpp` | `52898585c20ed8cdbebb3d2731b46b20395b4e5011ef2869f248f8078a0b8e49` | 54174 |
| header | `src/story/include/dg/story/recovered_core_handlers.hpp` | `e9094ed34f2452be8f6d7fe9754b6d46fd30991fc9c64566b707bfca86a6eff9` | 22830 |
| session_source | `src/gameplay/main_game_session.cpp` | `fefb8ccb12a2c2f116aead75cb759d249e798475dbae6063a8fb853cab493f71` | 236184 |
| exe | `original-cache:PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` | 151393064 |

## Verdicts

| Verdict | Status | Detail |
|---|---|---|
| `probe_integrity` | **PASS** | state_probe loaded 2/2 assets; BustBartender 334 stmts/26 entries; AddCoinBattleWin 18 stmts/1 entry |
| `bust_bartender_award_only_in_popcoin` | **PASS** | only method calls CalcVictoryCoinReward@1596 / AddCoin@1646; only PopCoin body + EventReceived_344672 (via call@5828) reach them with latency; K2_ActivateAbility reaches neither |
| `popcoin_statically_orphaned` | **PASS** | PopCoin called only @5828 <- EventReceived_344672 bound @7422 to SkillItem.Selected wait created @7332 inside uncalled Start Select Reward Item@7302 / Wait Item Select@8344; 0 refs in 3672 pkgs; 0 exe strings |
| `switchvalue_polarity_true_event010_false_battlewin` | **PASS** | MarkFamWon@4349 -> Temp_bool_Variable@4391 -> SwitchValue@4546: True->CS_EVENT_010_00@4410, False->CS_Battle_Win@4429 (RunScriptAsync@4546) |
| `runscript_async_callbacks_noop` | **PASS** | OnStarted/OnCompleted/OnAborted/OnFailed @4239/4259/4279/4299 are LetObj+PopExecutionFlow no-ops; no Delay(3)/Out Coin UI/Turn.End/ChoiseSkillItem in callbacks; Activate@4926 then Create WB_CoinFlip@4963 |
| `add_coin_battle_win_latent_award` | **PASS** | Execute@182 sync 182..401 schedules Delay@346(0.5, SkipOffset 26, uid 1224517412); latent 26->56 CalcVictoryCoinReward->106->136 AddCoin->177 Jump15->FinishExecute@15->25 Pop->401; award unreachable without latent edges |
| `add_coin_battle_win_unguarded_array_get` | **PASS** | Array_Get@255 on FoundWidgets has no Array_IsNotEmpty / Array_IsValidIndex guard |
| `decoded_award_occurrences_4_root_direct` | **PASS** | AddCoinBattleWin in 4 scripts (Draw@26, Win@26, EVENT_010@8, EVENT_110@40), all direct root commands; Win/EVENT_010 FamOverkill If only wraps TiltBoard+ShowOverkillBonus; EVENT_110 award skipped by Jump@22->48 |
| `decoded_hide_coin_ui_occurrences_6` | **PASS** | HideCoinUI root commands: Draw@30, Win@53, EVENT_010@20,41, GetKey_Gold@10, GetKey_Silver@10 (6 total, all root-direct) |
| `port_add_coin_battle_win_conformance` | **PASS** | make_add_coin_battle_win(): 19/19 fields, 15/15 steps (pc order + latent flags + keywords), call_sequence, execute_add_coin flags match original |
| `port_bp_award_no_progress_mutation` | **PASS** | execute_add_coin() only sets coin_balance_delta/events; vm.cpp const default BpExecutionContext has reward=0/widget_count=0; 0 add_coin call sites in src/story/src |
| `exe_markfamwon_and_strings` | **PASS** | exe sha256/size match; MarkFamWon impl prefix+patterns match @VA 0x144e0d530; startup strings absent / core names 1 ASCII each |
| `runtime_executed_path` | **UNRESOLVED_STATIC_BLOCKED_RUNTIME** | static wiring proves RunScriptAsync->CS_EVENT_010_00/CS_Battle_Win->AddCoinBattleWin latent award is the only wired award path and PopCoin is statically orphaned; live original capture / PS4 console remains BLOCKED (B_RUNTIME_CAPTURE) |

## Original BustBartender Kismet (`GA_MainGameState_BustBartender.uasset`)

- Ubergraph `ExecuteUbergraph_GA_MainGameState_BustBartender`: 334 statements (declared 334), PCs 0..8575, prologue return PC 8573.
- Entry stubs: 26; direct-body functions: [Add SpecialItems, AddRewardByRandom].
- Award method sites: `CalcVictoryCoinReward` at [1596], `AddCoin` at [1646] (both in PopCoin latent body 1536..1687).
- Function bodies reaching award WITH latent edges: [EventReceived_344672E54150CD98197E418DAF8970EC, PopCoin]; WITHOUT latent edges: [].

### PopCoin / Start Select Reward Item

- PopCoin entry 8364; body reset=8364 -> GetAllWidgetsOfClass=8375 -> Array_Get=8427 -> Pop Coin UI=8482 -> Delay=8518 (0.5s, SkipOffset 1536, uid -211763396) -> PopExecutionFlow=8572 -> Return=8573.
- PopCoin latent resume PC 1536 reaches award [1596, 1646]; Delay(3.0)@1687 SkipOffset 1367 -> Out Coin UI@1485 -> OnPressedAccept@1521 -> Pop@1535.
- PopCoin call sites: [5828] (count 1).
- EventReceived_344672 entry 5625, Binds [7422], reaches PopCoin call 5828=True, reaches award with latent [1596, 1646]; witness to 5828: [5625, 5652, 5697, 5726, 5736, 5755, 5828].
- Selected wait: WaitGameplayEvent@7332 tag `Bacchus.Event.SkillItem.Selected`, BindDelegate@[7422], ReadyForActivation@7486; wait creation reached only from [Start Select Reward Item, Wait Item Select].
- `start_select_reward_item`: entry 7302, virtual calls [], local-final calls [], binds [], raw text pcs []; reaches 7332=True, reaches award=False.
- `wait_item_select`: entry 8344, virtual calls [], local-final calls [], binds [], raw text pcs []; reaches 7332=True, reaches award=False.
- scan-refs: 3672 packages scanned, failed 0, matches 19; `Start Select Reward Item` files [Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset]; `PopCoin` files [Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset].

### MarkFamWon / SwitchValue polarity and RunScriptAsync

- MarkFamWon call @4349 (result `CallFunc_MarkFamWon_ReturnValue`), temp copy @[4391]; CS_EVENT_010_00 const @[4410], CS_Battle_Win const @[4429].
- RunScriptAsync @4546 SwitchValue IndexTerm=`Temp_bool_Variable`: True -> `CS_EVENT_010_00`, False -> `CS_Battle_Win` (polarity_ok=True).
- Callback `OnAborted_9DDB310C496DD206FCBDC2B570A3F23B` entry 4259: pcs [4259, 4278], ops [EX_LetObj, EX_PopExecutionFlow], noop=True.
- Callback `OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B` entry 4279: pcs [4279, 4298], ops [EX_LetObj, EX_PopExecutionFlow], noop=True.
- Callback `OnFailed_9DDB310C496DD206FCBDC2B570A3F23B` entry 4239: pcs [4239, 4258], ops [EX_LetObj, EX_PopExecutionFlow], noop=True.
- Callback `OnStarted_9DDB310C496DD206FCBDC2B570A3F23B` entry 4299: pcs [4299, 4318], ops [EX_LetObj, EX_PopExecutionFlow], noop=True.
- Activate @4926, Create WB_CoinFlip @4963, AddToViewport @5035 (no PopCoin/Delay3/Turn.End/ChoiseSkillItem in this block).

### AddCoinBattleWin original Kismet (`BP_ChobiCommand_AddCoinBattleWin.uasset`)

- Execute @182 (ubergraph 18 stmts, prologue return 401). Sync path [182, 192, 203, 255, 310, 346, 400, 401]; latent-only pcs [26, 56, 106, 136, 177, 15, 25].
- Delay @346: 0.5s, SkipOffset 26, uid 1224517412, function `ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin`.
- Award sites: CalcVictoryCoinReward [56], AddCoin [136]; reachable without latent=False, with latent=True.
- Widget `WB_MainGame_C` via GetAllWidgetsOfClass@203, Array_Get@255 unguarded=True, call `Pop Coin UI` -> PopCoinUI @310.
- Call tokens in order: [Execute, GetAllWidgetsOfClass, Array_Get, Pop Coin UI, Delay, CalcVictoryCoinReward, AddCoin, FinishExecute].

## Decoded event-script inventory (`event_scripts_decoded.json`)

- Assets 126, exports 6547, errors 0; root refs checked 3057, issues 0.

| Award script | Root pos | Root cmds | Fingerprint | Preceding If | Skipped by jump | Root reachable |
|---|---|---|---|---|---|---|
| CS_Battle_Draw | [26] | 48 | 13834586750715580883 | - | [] | True |
| CS_Battle_Win | [26] | 103 | 15521337690423348558 | @25 [BCS_ChobiCondition_FamOverkill] then [BCS_ChobiCommand_TiltBoard_0, BCS_ChobiCommand_ShowOverkillBonus_0] | [] | True |
| CS_EVENT_010_00 | [8] | 57 | 9881880876859785340 | @7 [BCS_ChobiCondition_FamOverkill] then [BCS_ChobiCommand_TiltBoard_0, BCS_ChobiCommand_ShowOverkillBonus_0] | [] | True |
| CS_EVENT_110_00 | [40] | 79 | 12380971892116244736 | - | [@22->48] | False |

| HideCoinUI script | Root pos |
|---|---|
| CS_Battle_Draw | [30] |
| CS_Battle_Win | [53] |
| CS_EVENT_010_00 | [20, 41] |
| CS_Search_GetKey_Gold | [10] |
| CS_Search_GetKey_Silver | [10] |

## Port conformance (`src/story/src/recovered_core_handlers.cpp`)

- `make_add_coin_battle_win()`: ok=True, fields 19/19, steps ok=True (15/15), call_sequence ok=True, execute_add_coin ok=True.
- VM/story: `execute_add_coin` only sets coin_balance_delta/events; `BpExecutionContext` defaults {'main_game_widget_count': 0, 'victory_coin_reward': 0}; story add_coin call sites 0 across 10 files (`ok=True`).

## Original exe byte/string check

- sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` size 151393064 (ok=True); MarkFamWon VA 0x144e0d530 section `.text` file offset 81840944 prefix_ok=True patterns={'80bbb801000000': True, '32c0': True, 'c683b801000001': True, 'b001': True}.
- String `Start Select Reward Item`: observed ascii=0 utf16=0 (expected 0/0).
- String `PopCoin`: observed ascii=0 utf16=0 (expected 0/0).
- String `Pop Coin UI`: observed ascii=0 utf16=0 (expected 0/0).
- String `Out Coin UI`: observed ascii=0 utf16=0 (expected 0/0).
- String `CalcVictoryCoinReward`: observed ascii=1 utf16=0 (expected 1/0).
- String `bIsRecoverCoinFlip`: observed ascii=1 utf16=0 (expected 1/0).
- String `bIsSpecial`: observed ascii=1 utf16=0 (expected 1/0).
- String `MarkFamWon`: observed ascii=1 utf16=0 (expected 1/0).
- String `Wait Item Select`: observed ascii=0 utf16=0 (expected 0/0).

## Session source (current branch context)

- `src/gameplay/main_game_session.cpp` sha256 `fefb8ccb12a2c2f116aead75cb759d249e798475dbae6063a8fb853cab493f71` classification `fixed_polarity_single_award_helper`: polarity_fixed=True, both_script_run_calls=False, add_coin sites=[{'line': 1380, 'arg': '-charged'}, {'line': 2599, 'arg': 'reward.coins'}], award helper sites=[{'line': 2599, 'arg': 'reward.coins'}].

## Runtime status

- **UNRESOLVED_STATIC_BLOCKED_RUNTIME**: static wiring proves the script-command award path is the only wired award path and PopCoin is statically orphaned; live original runtime capture / PS4 console remains BLOCKED (B_RUNTIME_CAPTURE).
