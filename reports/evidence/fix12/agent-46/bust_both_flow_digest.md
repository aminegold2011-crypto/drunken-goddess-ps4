# GA_MainGameState_BustBoth (T27 / fix12 F1) original-Kismet flow digest (agent-46)

- schema: `dgps4.fix12_agent46.bust_both_flow/1`
- original probe: `state_probe_bust_both.json` (27898 B, LF-normalized sha256 `8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1`)
- decoded event scripts: `event_scripts_decoded.json`
- asset: `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset`
- ubergraph statements: 28; return sentinel @609; K2_EndAbility @10

## Function entries (stub -> ExecuteUbergraph offset)

- `OnFailed_01403D9A4A349D33227A68B66A3057ED` -> @508
- `OnAborted_01403D9A4A349D33227A68B66A3057ED` -> @532
- `OnCompleted_01403D9A4A349D33227A68B66A3057ED` -> @556
- `OnStarted_01403D9A4A349D33227A68B66A3057ED` -> @580
- `K2_ActivateAbility` -> @604

## K2_ActivateAbility @604 (jump -> @29)

- path offsets: @29, @127, @168, @197, @211, @234, @275, @298, @339, @362, @403, @426, @467, @503
- empty CBS_ScriptArgs @29 (3 empty MapConst, Struct=CBS_ScriptArgs)
- RunScriptAsync(self, CS_Battle_Draw, Temp_struct_Variable) @127
- IsValid(RunScriptAsync return) @168; JumpIfNot -> @609; guarded=True
- bind/add delegate pairs:
  - bind @211 `K2Node_CreateDelegate_OutputDelegate_3` -> `OnStarted_01403D9A4A349D33227A68B66A3057ED` (self), added @234 to `OnStarted` on RunScriptAsync return
  - bind @275 `K2Node_CreateDelegate_OutputDelegate_2` -> `OnCompleted_01403D9A4A349D33227A68B66A3057ED` (self), added @298 to `OnCompleted` on RunScriptAsync return
  - bind @339 `K2Node_CreateDelegate_OutputDelegate_1` -> `OnAborted_01403D9A4A349D33227A68B66A3057ED` (self), added @362 to `OnAborted` on RunScriptAsync return
  - bind @403 `K2Node_CreateDelegate_OutputDelegate` -> `OnFailed_01403D9A4A349D33227A68B66A3057ED` (self), added @426 to `OnFailed` on RunScriptAsync return
- Activate @467 on RunScriptAsync return; final Jump @503 -> @609
- native calls: {"IsValid": [168], "RunScriptAsync": [127]}
- virtual calls: [{"offset": 10, "virtual_function": "K2_EndAbility"}, {"offset": 467, "virtual_function": "Activate"}]
- object constants: CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw' @127

## Callback bodies

| callback | entry | body offsets | jump | target statement | K2_EndAbility | return @609 |
|---|---|---|---|---|---|---|
| OnStarted | @580 | @580, @599 | @609 | EX_Return | no | yes |
| OnCompleted | @556 | @556, @575 | @10 | K2_EndAbility | yes | no |
| OnAborted | @532 | @532, @551 | @10 | K2_EndAbility | yes | no |
| OnFailed | @508 | @508, @527 | @10 | K2_EndAbility | yes | no |

## Forbidden tokens in the state ubergraph

- `MarkFamWon`: absent
- `WB_Ending_Kari`: absent
- `WB_GameOver`: absent
- `CS_Battle_GameOver`: absent
- `CS_Battle_Win`: absent
- `CS_EVENT_prefix`: absent
- `TransitionToNextState`: absent
- `Delay`: absent

## CS_Battle_Draw decoded top-level command sequence (48 commands)

| order | export | class | name |
|---:|---:|---|---|
| 0 | 30 | CBS_Command_Comment | CBS_Command_Comment_20 |
| 1 | 31 | CBS_Command_Comment | CBS_Command_Comment_21 |
| 2 | 32 | CBS_Command_Comment | CBS_Command_Comment_22 |
| 3 | 33 | CBS_Command_Comment | CBS_Command_Comment_23 |
| 4 | 17 | BCS_ChobiCommand_RemoveAllGlasses | BCS_ChobiCommand_RemoveAllGlasses_1 |
| 5 | 34 | CBS_Command_Comment | CBS_Command_Comment_24 |
| 6 | 19 | BCS_ChobiCommand_SetBGMVolume | BCS_ChobiCommand_SetBGMVolume_1 |
| 7 | 15 | BCS_ChobiCommand_PlaySE | BCS_ChobiCommand_PlaySE_1 |
| 8 | 35 | CBS_Command_Comment | CBS_Command_Comment_25 |
| 9 | 7 | BCS_ChobiCommand_EnableDrunkEffect | BCS_ChobiCommand_EnableDrunkEffect_1 |
| 10 | 20 | BCS_ChobiCommand_SetDrunkEffectLevel | BCS_ChobiCommand_SetDrunkEffectLevel_2 |
| 11 | 36 | CBS_Command_Comment | CBS_Command_Comment_26 |
| 12 | 0 | BCS_ChobiCommand_Dialogue | BCS_ChobiCommand_Dialogue_1 |
| 13 | 37 | CBS_Command_Comment | CBS_Command_Comment_27 |
| 14 | 16 | BCS_ChobiCommand_PreloadFamAnim | BCS_ChobiCommand_PreloadFamAnim_1 |
| 15 | 12 | BCS_ChobiCommand_PlayFamAnim | BCS_ChobiCommand_PlayFamAnim_3 |
| 16 | 53 | CBS_Command_Wait | CBS_Command_Wait_5 |
| 17 | 38 | CBS_Command_Comment | CBS_Command_Comment_28 |
| 18 | 39 | CBS_Command_Comment | CBS_Command_Comment_29 |
| 19 | 40 | CBS_Command_Comment | CBS_Command_Comment_30 |
| 20 | 41 | CBS_Command_Comment | CBS_Command_Comment_31 |
| 21 | 42 | CBS_Command_Comment | CBS_Command_Comment_32 |
| 22 | 43 | CBS_Command_Comment | CBS_Command_Comment_33 |
| 23 | 44 | CBS_Command_Comment | CBS_Command_Comment_34 |
| 24 | 52 | CBS_Command_Switch | CBS_Command_Switch_1 |
| 25 | 45 | CBS_Command_Comment | CBS_Command_Comment_35 |
| 26 | 26 | BP_ChobiCommand_AddCoinBattleWin_C **KEY** | BP_ChobiCommand_AddCoinBattleWin_C_1 |
| 27 | 54 | CBS_Command_Wait | CBS_Command_Wait_6 |
| 28 | 46 | CBS_Command_Comment | CBS_Command_Comment_36 |
| 29 | 10 | BCS_ChobiCommand_FadeOut | BCS_ChobiCommand_FadeOut_2 |
| 30 | 27 | BP_ChobiCommand_HideCoinUI_C **KEY** | BP_ChobiCommand_HideCoinUI_C_1 |
| 31 | 24 | BCS_ChobiCommand_StopEffect | BCS_ChobiCommand_StopEffect_1 |
| 32 | 47 | CBS_Command_Comment | CBS_Command_Comment_37 |
| 33 | 13 | BCS_ChobiCommand_PlayFamAnim | BCS_ChobiCommand_PlayFamAnim_4 |
| 34 | 55 | CBS_Command_Wait | CBS_Command_Wait_7 |
| 35 | 8 | BCS_ChobiCommand_FadeIn | BCS_ChobiCommand_FadeIn_2 |
| 36 | 48 | CBS_Command_Comment | CBS_Command_Comment_38 |
| 37 | 51 | CBS_Command_Random | CBS_Command_Random_1 |
| 38 | 56 | CBS_Command_Wait | CBS_Command_Wait_8 |
| 39 | 49 | CBS_Command_Comment | CBS_Command_Comment_39 |
| 40 | 11 | BCS_ChobiCommand_FadeOut | BCS_ChobiCommand_FadeOut_3 |
| 41 | 1 | BCS_ChobiCommand_Dialogue | BCS_ChobiCommand_Dialogue_2 |
| 42 | 50 | CBS_Command_Comment | CBS_Command_Comment_40 |
| 43 | 21 | BCS_ChobiCommand_SetDrunkEffectLevel | BCS_ChobiCommand_SetDrunkEffectLevel_3 |
| 44 | 14 | BCS_ChobiCommand_PlayFamAnim | BCS_ChobiCommand_PlayFamAnim_5 |
| 45 | 18 | BCS_ChobiCommand_RestartMainGame **KEY** | BCS_ChobiCommand_RestartMainGame_1 |
| 46 | 57 | CBS_Command_Wait | CBS_Command_Wait_9 |
| 47 | 9 | BCS_ChobiCommand_FadeIn | BCS_ChobiCommand_FadeIn_3 |

### Key result commands (unconditional top-level sequence)

- `AddCoinBattleWin`: order 26, export 26, `BP_ChobiCommand_AddCoinBattleWin_C`, properties=[]
- `HideCoinUI`: order 30, export 27, `BP_ChobiCommand_HideCoinUI_C`, properties=[]
- `RestartMainGame`: order 45, export 18, `BCS_ChobiCommand_RestartMainGame`, properties=[]

### Branch 1: CBS_Command_Switch_1 @24
- `CBS_Command_Case_0`: conditions=['BCS_ChobiCondition_FamTableLevel_0'] commands=['BCS_ChobiCommand_SpawnEffect']
- `CBS_Command_Case_1`: conditions=['(default)'] commands=['BCS_ChobiCommand_SpawnEffect']
### Branch 2: CBS_Command_Random_1 @37 (5 dialogue weights)
- `CBS_Command_Weight_0`: ['BCS_ChobiCommand_Dialogue']
- `CBS_Command_Weight_1`: ['BCS_ChobiCommand_Dialogue']
- `CBS_Command_Weight_2`: ['BCS_ChobiCommand_Dialogue']
- `CBS_Command_Weight_3`: ['BCS_ChobiCommand_Dialogue']
- `CBS_Command_Weight_4`: ['BCS_ChobiCommand_Dialogue']

## Invariants (42/42 pass)

| invariant | expected | actual | result |
|---|---|---|---|
| `probe.asset` | `"/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset"` | `"/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset"` | PASS |
| `probe.loaded_failed` | `[1, 1, 0]` | `[1, 1, 0]` | PASS |
| `ubergraph.statement_count` | `28` | `28` | PASS |
| `ubergraph.return_sentinel` | `609` | `609` | PASS |
| `ubergraph.k2_end_ability` | `10` | `10` | PASS |
| `entries.map` | `{"K2_ActivateAbility": 604, "OnAborted_01403D9A4A349D33227A68B66A3057ED": 532, "OnCompleted_01403D9A4A349D33227A68B66A3057ED": 556, "OnFailed_01403D9A4A349D3322` | `{"K2_ActivateAbility": 604, "OnAborted_01403D9A4A349D33227A68B66A3057ED": 532, "OnCompleted_01403D9A4A349D33227A68B66A3057ED": 556, "OnFailed_01403D9A4A349D3322` | PASS |
| `activate.entry` | `604` | `604` | PASS |
| `activate.first_jump_target` | `29` | `29` | PASS |
| `activate.empty_script_args_offset` | `29` | `29` | PASS |
| `activate.run_script_async_offset` | `127` | `127` | PASS |
| `activate.script_assets` | `["CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"]` | `["CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"]` | PASS |
| `activate.script_args_passed` | `true` | `true` | PASS |
| `activate.is_valid_offset` | `168` | `168` | PASS |
| `activate.jump_if_not_offset` | `197` | `197` | PASS |
| `activate.jump_if_not_target` | `609` | `609` | PASS |
| `activate.is_valid_guarded` | `true` | `true` | PASS |
| `activate.activate_offset` | `467` | `467` | PASS |
| `activate.activate_on_run_script_async_return` | `true` | `true` | PASS |
| `activate.final_jump_offset` | `503` | `503` | PASS |
| `activate.final_jump_target` | `609` | `609` | PASS |
| `activate.native_calls` | `{"IsValid": [168], "RunScriptAsync": [127]}` | `{"IsValid": [168], "RunScriptAsync": [127]}` | PASS |
| `activate.virtual_calls` | `[{"offset": 10, "virtual_function": "K2_EndAbility"}, {"offset": 467, "virtual_function": "Activate"}]` | `[{"offset": 10, "virtual_function": "K2_EndAbility"}, {"offset": 467, "virtual_function": "Activate"}]` | PASS |
| `activate.all_object_consts` | `[{"offset": 127, "value": "CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"}]` | `[{"offset": 127, "value": "CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"}]` | PASS |
| `activate.bindings` | `[{"bind_offset": 211, "function_name": "OnStarted_01403D9A4A349D33227A68B66A3057ED", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_3", "object_term_self` | `[{"bind_offset": 211, "function_name": "OnStarted_01403D9A4A349D33227A68B66A3057ED", "delegate_var": "K2Node_CreateDelegate_OutputDelegate_3", "object_term_self` | PASS |
| `callback.on_started` | `{"entry": 580, "body": [580, 599], "jump_target": 609, "reaches_k2_end_ability": false, "reaches_return_sentinel": true}` | `{"entry": 580, "body": [580, 599], "jump_target": 609, "reaches_k2_end_ability": false, "reaches_return_sentinel": true}` | PASS |
| `callback.oncompleted` | `{"entry": 556, "body": [556, 575], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | `{"entry": 556, "body": [556, 575], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | PASS |
| `callback.onaborted` | `{"entry": 532, "body": [532, 551], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | `{"entry": 532, "body": [532, 551], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | PASS |
| `callback.onfailed` | `{"entry": 508, "body": [508, 527], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | `{"entry": 508, "body": [508, 527], "jump_target": 10, "reaches_k2_end_ability": true, "reaches_return_sentinel": false}` | PASS |
| `ubergraph.forbidden_tokens` | `{"MarkFamWon": false, "WB_Ending_Kari": false, "WB_GameOver": false, "CS_Battle_GameOver": false, "CS_Battle_Win": false, "CS_EVENT_prefix": false, "TransitionT` | `{"MarkFamWon": false, "WB_Ending_Kari": false, "WB_GameOver": false, "CS_Battle_GameOver": false, "CS_Battle_Win": false, "CS_EVENT_prefix": false, "TransitionT` | PASS |
| `ubergraph.functions_without_ubergraph_entry` | `[]` | `[]` | PASS |
| `ubergraph.local_function_calls` | `[]` | `[]` | PASS |
| `draw.asset` | `"/Game/Bacchus/EventScript/Battle/CS_Battle_Draw"` | `"/Game/Bacchus/EventScript/Battle/CS_Battle_Draw"` | PASS |
| `draw.top_level_count` | `48` | `48` | PASS |
| `draw.key_order` | `{"AddCoinBattleWin": 26, "HideCoinUI": 30, "RestartMainGame": 45}` | `{"AddCoinBattleWin": 26, "HideCoinUI": 30, "RestartMainGame": 45}` | PASS |
| `draw.key_present` | `{"AddCoinBattleWin": true, "HideCoinUI": true, "RestartMainGame": true}` | `{"AddCoinBattleWin": true, "HideCoinUI": true, "RestartMainGame": true}` | PASS |
| `draw.key_command_properties` | `{"AddCoinBattleWin": [], "HideCoinUI": [], "RestartMainGame": []}` | `{"AddCoinBattleWin": [], "HideCoinUI": [], "RestartMainGame": []}` | PASS |
| `draw.addcoin_before_hide_before_restart` | `true` | `true` | PASS |
| `draw.forbidden_classes_present` | `[]` | `[]` | PASS |
| `draw.branch_commands_non_cosmetic` | `[]` | `[]` | PASS |
| `draw.switch_case_count` | `2` | `2` | PASS |
| `draw.switch_condition` | `"BCS_ChobiCondition_FamTableLevel_0"` | `"BCS_ChobiCondition_FamTableLevel_0"` | PASS |
| `draw.random_candidate_count` | `5` | `5` | PASS |

