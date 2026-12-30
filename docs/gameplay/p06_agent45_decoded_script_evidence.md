# p06 agent-45 — decoded EventScript evidence for search rules

- Schema: `dgps4.p06_agent45_script_evidence/1`
- Generator: `tools/gameplay/p06_agent45_scripts.py` (deterministic; regenerate with `--verify`)
- Input decoded scripts: `analysis/gameplay/event_scripts_decoded.json` sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` (126 assets, 6547 exports)
- Input search mode: `analysis/gameplay/search_mode.json` sha256 `c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6`
- This document is derived evidence; it does not replace the owner deliverables
  (`docs/gameplay/search_rules_recovered.md` / `analysis/gameplay/search_rules_recovered.json`).

## Shipping-exe byte verification

- Executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151393064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`)
- Checks passed: **True** (24 byte checks, 20 pattern facts)

| Check | VA | Len | File offset | Match | Note |
| --- | --- | ---: | --- | --- | --- |
| `demo_build_stub` | `0x144480680` | 4 | `0x447fc80` | yes | xor al,al; ret; int3 (stub used by DemoBuild) |
| `cond_DemoBuild_eval_jmp` | `0x144d90f80` | 5 | `0x4d90580` | yes | JMP rel32 to stub => condition is constant false |
| `cond_GameLevel_ctor` | `0x144d91930` | 56 | `0x4d90f30` | yes | writes Op byte 0 at +0x38 and Value dword 1 at +0x3c |
| `cond_GameLevel_eval_tail` | `0x144d91a16` | 29 | `0x4d91016` | yes | loads Value edx=[rax+0x19c] level, ecx=Op, tail-jmp compare helper |
| `cond_RemainLife_ctor` | `0x144d92740` | 56 | `0x4d91d40` | yes | writes Op byte 0 at +0x38 and Value dword 1 at +0x3c |
| `cond_RemainLife_eval_tail` | `0x144d92826` | 29 | `0x4d91e26` | yes | loads Value edx=[rax+0x244] remaining lives, ecx=Op, tail-jmp compare helper |
| `cond_ChallengeBGMLevel_ctor` | `0x144d90a20` | 56 | `0x4d90020` | yes | writes Op byte 0 at +0x38 and Value dword 1 at +0x3c |
| `cond_ChallengeBGMLevel_eval_head` | `0x144d90a60` | 48 | `0x4d90060` | yes | challenge-BGM-level eval prologue |
| `cond_ChallengeCanAdvance5` | `0x144d90be0` | 48 | `0x4d901e0` | yes | edx=5 passed to challenge can-advance helper |
| `cond_ChallengeCanAdvance10` | `0x144d90b70` | 48 | `0x4d90170` | yes | edx=10 (0xa) passed to challenge can-advance helper |
| `cmd_AdvanceChallengeRounds_ctor` | `0x144d72540` | 48 | `0x4d71b40` | yes | writes Count dword 5 at +0x98 |
| `cmd_AdvanceChallengeRounds_eval` | `0x144d72570` | 83 | `0x4d71b70` | yes | reads Count [rdi+0x98], calls cost lookup then advance helper |
| `cmd_AddCoin_ctor` | `0x144d724b0` | 48 | `0x4d71ab0` | yes | writes Amount dword 0 at +0x98 |
| `cmd_SetFamInRoom_ctor` | `0x144d73c50` | 48 | `0x4d73250` | yes | writes byte bInRoom 0 at +0x98 |
| `cmd_SetFamInRoom_eval` | `0x144d73c80` | 88 | `0x4d73280` | yes | reads byte [rdi+0x98] and calls setter |
| `cmd_SetPlayerInFamRoom_ctor` | `0x144d746f0` | 48 | `0x4d73cf0` | yes | writes byte bool 0 at +0x98 |
| `cmd_SetPlayerInFamRoom_eval` | `0x144d74720` | 55 | `0x4d73d20` | yes | reads byte [rbx+0x98] and calls setter |
| `cond_FamInRoom_getter` | `0x144e0c520` | 8 | `0x4e0bb20` | yes | movzx eax,byte [rcx+0x25c]; ret |
| `cmd_SetFamInRoom_setter` | `0x144e12aa0` | 40 | `0x4e120a0` | yes | writes [rcx+0x25c]=dl and side effects when state changes |
| `cmd_SetPlayerInFamRoom_setter` | `0x144e200d0` | 8 | `0x4e1f6d0` | yes | mov byte [rcx+0x210],dl; ret |
| `compare_helper_dispatch` | `0x14448d300` | 76 | `0x448c900` | yes | dispatch Op 0..5 -> sete/setne/setl/setle/setg/setge (Equal,NotEqual,Less,LessOrEqual,Greater,GreaterOrEqual) |
| `challenge_can_advance_helper` | `0x144e08170` | 227 | `0x4e07770` | yes | gates: !DemoBuild, level count>1, level==count, cost>=0 flag, round index, coins>=cost, total rounds |
| `advance_challenge_rounds_helper` | `0x144e13590` | 302 | `0x4e12b90` | yes | same gates, subtracts cost, sets round=old+1+Count, clears flags |
| `advance_rounds_cost_lookup` | `0x144e0a690` | 81 | `0x4e09c90` | yes | iterates 8-byte (count,cost) pairs at [levelDataObj+0x40] |

| Pattern fact | Check | Pattern | Offset in check | Verified | Meaning |
| --- | --- | --- | ---: | --- | --- |
| `GameLevel_ctor.Op_zero` | `cond_GameLevel_ctor` | `c6433800` | 32 | yes | mov byte [rbx+0x38],0 => serialized Op default 0 (Equal) |
| `GameLevel_ctor.Value_one` | `cond_GameLevel_ctor` | `c7433c01000000` | 42 | yes | mov dword [rbx+0x3c],1 => serialized Value default 1 |
| `GameLevel_eval.reads_level` | `cond_GameLevel_eval_tail` | `8b909c010000` | 4 | yes | mov edx,[rax+0x19c] => compares serialized Value against current level id |
| `RemainLife_ctor.Op_zero` | `cond_RemainLife_ctor` | `c6433800` | 32 | yes | Op default 0 (Equal) |
| `RemainLife_ctor.Value_one` | `cond_RemainLife_ctor` | `c7433c01000000` | 42 | yes | Value default 1 |
| `RemainLife_eval.reads_remaining_lives` | `cond_RemainLife_eval_tail` | `8b9044020000` | 4 | yes | mov edx,[rax+0x244] => compares against remaining lives |
| `ChallengeBGMLevel_ctor.Op_zero` | `cond_ChallengeBGMLevel_ctor` | `c6433800` | 32 | yes | Op default 0 (Equal) |
| `ChallengeBGMLevel_ctor.Value_one` | `cond_ChallengeBGMLevel_ctor` | `c7433c01000000` | 42 | yes | Value default 1 |
| `AdvanceChallengeRounds_ctor.Count_five` | `cmd_AdvanceChallengeRounds_ctor` | `c7839800000005000000` | 21 | yes | mov dword [rbx+0x98],5 => Count default 5 |
| `AddCoin_ctor.Amount_zero` | `cmd_AddCoin_ctor` | `c7839800000000000000` | 21 | yes | mov dword [rbx+0x98],0 => Amount default 0 |
| `SetFamInRoom_ctor.bInRoom_zero` | `cmd_SetFamInRoom_ctor` | `c6839800000000` | 21 | yes | mov byte [rbx+0x98],0 => bInRoom default false |
| `SetFamInRoom_eval.reads_98` | `cmd_SetFamInRoom_eval` | `0fb69798000000` | 40 | yes | movzx edx,byte [rdi+0x98] => passes serialized bool to setter |
| `SetFamInRoom_setter.writes_25c` | `cmd_SetFamInRoom_setter` | `88915c020000` | 19 | yes | mov byte [rcx+0x25c],dl => fam_in_room state byte |
| `FamInRoom_getter.reads_25c` | `cond_FamInRoom_getter` | `0fb6815c020000` | 0 | yes | movzx eax,byte [rcx+0x25c] => reads fam_in_room state byte |
| `SetPlayerInFamRoom_ctor.bool_zero` | `cmd_SetPlayerInFamRoom_ctor` | `c6839800000000` | 21 | yes | mov byte [rbx+0x98],0 => bInFamRoom default false |
| `SetPlayerInFamRoom_eval.reads_98` | `cmd_SetPlayerInFamRoom_eval` | `0fb69398000000` | 32 | yes | movzx edx,byte [rbx+0x98] => passes serialized bool to setter |
| `SetPlayerInFamRoom_setter.writes_210` | `cmd_SetPlayerInFamRoom_setter` | `889110020000` | 0 | yes | mov byte [rcx+0x210],dl => player_in_fam_room state byte |
| `ChallengeCanAdvance5.arg_five` | `cond_ChallengeCanAdvance5` | `ba05000000` | 27 | yes | mov edx,5 => rounds argument |
| `ChallengeCanAdvance10.arg_ten` | `cond_ChallengeCanAdvance10` | `ba0a000000` | 27 | yes | mov edx,10 => rounds argument |
| `compare_helper.setle` | `compare_helper_dispatch` | `0f9ec0` | 52 | yes | setle al => Op 3 (LessOrEqual) among sete/setne/setl/setle/setg/setge |

## Derived condition/command defaults

| Item | Default / rule | Evidence |
| --- | --- | --- |
| `GameLevel()` omitted props | `Op=0` (Equal), `Value=1`; compares `[state+0x19c]` current level | ctor `0x144d91930` writes `[+0x38]=0`, `[+0x3c]=1`; eval tail `0x144d91a16` |
| `RemainLife()` omitted props | `Op=0` (Equal), `Value=1`; compares `[state+0x244]` remaining lives | ctor `0x144d92740`; eval tail `0x144d92826` |
| `ChallengeBGMLevel()` omitted props | `Op=0` (Equal), `Value=1` | ctor `0x144d90a20` |
| `DemoBuild()` | constant false in shipping exe | eval `0x144d90f80` jmp -> stub `0x144480680` bytes `32 c0 c3 cc` (`xor al,al; ret`) |
| `SetFamInRoom` omitted prop | `bInRoom=false`; writes state byte `[+0x25c]`; `FamInRoom()` reads `[+0x25c]` | ctor `0x144d73c50`, eval `0x144d73c80`, setter `0x144e12aa0`, getter `0x144e0c520` |
| `SetPlayerInFamRoom` omitted prop | default byte false; writes state byte `[+0x210]` | ctor `0x144d746f0`, eval `0x144d74720`, setter `0x144e200d0` |
| `AdvanceChallengeRounds` omitted prop | `Count=5` | ctor `0x144d72540` writes dword 5 at `[rbx+0x98]` |
| `AddCoin` omitted prop | `Amount=0` | ctor `0x144d724b0` writes dword 0 at `[rbx+0x98]` |
| `ChallengeCanAdvance5/10` | pass `edx=5` / `edx=10` to helper `0x144e08170` | byte checks `ba05000000` / `ba0a000000` |
| Compare op dispatch | op 0..5 -> `sete/setne/setl/setle/setg/setge` (Equal, NotEqual, Less, LessOrEqual, Greater, GreaterOrEqual) | helper `0x14448d300` |

### Propertyless / occurrence audit

| Class | Total | Empty props | Empty occurrences |
| --- | ---: | ---: | --- |
| `BCS_ChobiCondition_GameLevel` | 31 | 2 | CS_Search_BarDrinkTalk#843, CS_Serach_ConfirmFinishSearch#12 |
| `BCS_ChobiCondition_RemainLife` | 6 | 2 | CS_Battle_Lose#25, CS_Search_DoorToBar#44 |
| `BCS_ChobiCondition_ChallengeBGMLevel` | 3 | 0 | — |
| `BCS_ChobiCondition_ChallengeCanAdvance5` | 2 | 2 | CS_Search_FamTalk_Normal#148, CS_Search_FamTalk_Normal#149 |
| `BCS_ChobiCondition_ChallengeCanAdvance10` | 2 | 2 | CS_Search_FamTalk_Normal#146, CS_Search_FamTalk_Normal#147 |
| `BCS_ChobiCondition_ChallengeMode` | 23 | 13 | CS_Battle_Bottle_Wait_Select#81, CS_Battle_Bottle_Wait_Select#82, CS_Battle_Bottle_Wait_Select#83, CS_Search_BarDrinkTalk#833, CS_Search_BarDrinkTalk#834, CS_Search_BarDrinkTalk#835, CS_Search_BarDrink_CheersVoice#7, CS_Search_BarDrink_DrinkVoice#8, CS_Search_FamTalk_Normal#150, CS_Search_FamTalk_Normal#151, CS_Search_FamTalk_Normal#152, CS_Search_FamTalk_Normal#153, CS_Search_FamTalk_Normal#154 |
| `BCS_ChobiCondition_DemoBuild` | 13 | 5 | CS_Battle_Win#89, CS_Battle_Win#90, CS_Battle_Win#91, CS_Search_GetKey_Gold#31, CS_Serach_ConfirmFinishSearch#10 |
| `BCS_ChobiCondition_FamInRoom` | 7 | 6 | CS_Battle_Start#7, CS_Battle_Win#92, CS_Battle_Win#93, CS_Battle_Win#94, CS_Search_Continue#8, CS_Serach_ConfirmFinishSearch#11 |
| `BCS_ChobiCondition_BarDrinkUsed` | 15 | 15 | CS_EVENT_040_00#22, CS_EVENT_070_00#22, CS_EVENT_120_00#56, CS_EVENT_120_00#57, CS_EVENT_120_00#58, CS_EVENT_120_00#59, CS_Search_FamTalk_Normal#134, CS_Search_FamTalk_Normal#135, CS_Search_FamTalk_Normal#136, CS_Search_FamTalk_Normal#137, CS_Search_FamTalk_Normal#138, CS_Search_FamTalk_Normal#139, CS_Search_FamTalk_Normal#140, CS_Search_FamTalk_Normal#141, CS_Search_FamTalk_Normal#142 |
| `CBS_Condition_ResultIndex` | 70 | 19 | CS_EVENT_000_00#75, CS_EVENT_000_01#147, CS_EVENT_030_00#48, CS_EVENT_040_00#58, CS_EVENT_070_00#49, CS_EVENT_120_00#226, CS_EVENT_120_00#231, CS_EVENT_120_00#235, CS_EVENT_120_00#239, CS_EVENT_220_00#77, CS_Search_FamTalk_Normal#288, CS_Search_FamTalk_Normal#295, CS_Search_FamTalk_Normal#301, CS_Search_FamTalk_Normal#307, CS_Search_FamTalk_Normal#312, CS_Search_FamTalk_Normal#315, CS_Search_FamRoomDocuments#8, CS_Search_FamRoomDoor#34, CS_Search_FamRoomExit#21 |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | 4 | 2 | CS_Search_FamTalk_Normal#0, CS_Search_FamTalk_Normal#2 |
| `BCS_ChobiCommand_AddCoin` | 1 | 0 | — |
| `BCS_ChobiCommand_SetFamInRoom` | 5 | 3 | CS_Battle_Start#3, CS_EVENT_090_01#17, CS_Search_FamRoomDoor#9 |
| `BCS_ChobiCommand_SetPlayerInFamRoom` | 3 | 2 | CS_EVENT_END07_01#35, CS_Search_FamRoomExit#4 |
| `BCS_ChobiCommand_SetChallengeBGMLevel` | 5 | 0 | — |
| `BCS_ChobiCommand_SetFamRoomDocumentsRead` | 1 | 0 | — |
| `BCS_ChobiCommand_ApproveLevelAdvance` | 1 | 1 | CS_EVENT_220_00#0 |

## `CS_Serach_ConfirmFinishSearch` (root export 43)

- Root condition: FamInRoom()
- THEN: `ShowBlackBelt` (text key `SYS_BAR_FAMROOM_STOOL`)
- ELSE: `PlaySE`; `FadeOut`; `PreloadClass`; `SetDepthOfField`; `PlaySearchFamAnim`; `ShowSearchFam`; `SetPlayerLocation`; `SetPlayerRotation`; `SetCameraOffset`, then SWITCH export 49
- Switch evaluation: cases evaluated in list order; all conditions in a case ANDed; first match wins; no-condition case is default

| Order | Case | Condition | Effective condition | Action | Reachable | Notes |
| ---: | ---: | --- | --- | --- | --- | --- |
| 0 | 20 | `DemoBuild() AND HasKey({KeyItemID=KEY_GOLD})` | `DemoBuild==false (constant stub) AND HasKey({KeyItemID=KEY_GOLD})` | RunScript(CS_EVENT_060_00) | NO | UNREACHABLE in shipping exe: DemoBuild is constant false (eval 0x144d90f80 jmps to stub 0x144480680: xor al,al; ret); target script package is absent from the decoded dump / cooked assets |
| 1 | 21 | `HasKey({KeyItemID=KEY_SILVER}) AND GameLevel()` | `HasKey({KeyItemID=KEY_SILVER}) AND GameLevel==1 (Value omitted->1, Op=Equal)` | RunScript(CS_EVENT_040_00) | yes | GameLevel with omitted Value/Op: ctor 0x144d91930 writes Op=0 (Equal) and Value=1 at 0x144d91950/0x144d9195a |
| 2 | 22 | `HasKey({KeyItemID=KEY_GOLD}) AND GameLevel({Value=2})` | `HasKey({KeyItemID=KEY_GOLD}) AND GameLevel==2 (Value explicit, Op=Equal)` | RunScript(CS_EVENT_070_00) | yes |  |
| 3 | 23 | `GameLevel({Value=3}) AND HasKey({KeyItemID=KEY_SILVER}) AND HasKey({KeyItemID=KEY_GOLD})` | `GameLevel==3 (Value explicit, Op=Equal) AND HasKey({KeyItemID=KEY_SILVER}) AND HasKey({KeyItemID=KEY_GOLD})` | RunScript(CS_EVENT_120_00) | yes |  |
| 4 | 24 | `<default>` | `<default>` | RunScript(CS_Search_FamTalk_Normal) | yes | default case: selected when all earlier cases fail (ordered first-match switch) |

- Missing targets: `['CS_EVENT_060_00']`

## `CS_Search_FamTalk_Normal` structure

### BGM switch (export 263)

- case 156: `ChallengeBGMLevel({Value=4})` -> `PlayBGM` {'Sound': {'asset': '/Game/Bacchus/Audio/BGM/bgm180.bgm180'}}
- case 157: `ChallengeBGMLevel({Op=GreaterOrEqual}) AND ChallengeBGMLevel({Op=LessOrEqual,Value=3})` -> `PlayBGM` {'Sound': {'asset': '/Game/Bacchus/Audio/BGM/bgm150_2.bgm150_2'}}
- case 158: `ChallengeMode()` -> `PlayBGM` {'Sound': {'asset': '/Game/Bacchus/Audio/BGM/bgm120.bgm120'}}
- case 159: `GameLevel==4 (Value explicit, Op=Equal)` -> `PlayBGM` {'Sound': {'asset': '/Game/Bacchus/Audio/BGM/bgm180.bgm180'}}
- case 160: `<default>` -> `PlayBGM` {'Sound': {'asset': '/Game/Bacchus/Audio/BGM/bgm150_2.bgm150_2'}}

### Random line pool (export 257)

- 10 weights, 10 dialogue keys: `BAR_F_NEXTBATTLE_PHASE000_000`, `BAR_F_NEXTBATTLE_PHASE000_010`, `BAR_F_NEXTBATTLE_PHASE000_020`, `BAR_F_NEXTBATTLE_PHASE000_030`, `BAR_F_NEXTBATTLE_PHASE000_040`, `BAR_F_NEXTBATTLE_PHASE000_050`, `BAR_F_NEXTBATTLE_PHASE000_060`, `BAR_F_NEXTBATTLE_PHASE000_070`, `BAR_F_NEXTBATTLE_PHASE000_080`, `BAR_F_NEXTBATTLE_PHASE000_090`

### Main switch (export 264)

#### Branch 0 (case 161): `ChallengeMode() AND ChallengeCanAdvance5() AND ChallengeCanAdvance10()`

- Choice guard IF #241 `BarDrinkUsed()`:
  - [then] WaitChoice #124: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE02', 'SYS_DIALOGUE_99inHELL_CHOICE03', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_99']`
  - [else] WaitChoiceWithHelp #129 help=['None', 'None', 'None', 'None', 'BarDrink', 'None'] bar_drink_index=4: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE02', 'SYS_DIALOGUE_99inHELL_CHOICE03', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_020', 'SYS_05BTN_CHO_99']`
- Result switch export 265:

| Case | Condition | Actions |
| ---: | --- | --- |
| 162 | `ResultIndex()` | FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 163 | `ResultIndex({Value=2})` | AdvanceChallengeRounds; FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 164 | `ResultIndex({Value=3})` | AdvanceChallengeRounds {'Count': 10}; FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 165 | `ResultIndex({Value=4})` | ResetDepthOfField {'Duration': 0.1}; FadeOut {'Duration': 0.2}; StopBGM; HideSearchFam; SetCameraOffset; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.2, 'Wait': False}; Dialogue |
| 166 | `ResultIndex({Value=5}) AND BarDrinkUsed()` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |
| 167 | `ResultIndex({Value=5})` | Dialogue; StopBGM; RunScript(CS_Search_BarDrink) |
| 168 | `ResultIndex({Value=6})` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |

#### Branch 1 (case 169): `ChallengeMode() AND ChallengeCanAdvance5()`

- Choice guard IF #242 `BarDrinkUsed()`:
  - [then] WaitChoice #125: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE02', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_99']`
  - [else] WaitChoiceWithHelp #130 help=['None', 'None', 'None', 'BarDrink', 'None'] bar_drink_index=3: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE02', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_020', 'SYS_05BTN_CHO_99']`
- Result switch export 266:

| Case | Condition | Actions |
| ---: | --- | --- |
| 170 | `ResultIndex()` | FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 171 | `ResultIndex({Value=2})` | AdvanceChallengeRounds; FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 172 | `ResultIndex({Value=3})` | ResetDepthOfField {'Duration': 0.1}; FadeOut {'Duration': 0.2}; StopBGM; HideSearchFam; SetCameraOffset; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.2, 'Wait': False}; Dialogue |
| 173 | `ResultIndex({Value=4}) AND BarDrinkUsed()` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |
| 174 | `ResultIndex({Value=4})` | Dialogue; StopBGM; RunScript(CS_Search_BarDrink) |
| 175 | `ResultIndex({Value=5})` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |

#### Branch 2 (case 176): `ChallengeMode() AND ChallengeCanAdvance10()`

- Choice guard IF #243 `BarDrinkUsed()`:
  - [then] WaitChoice #126: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE03', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_99']`
  - [else] WaitChoiceWithHelp #131 help=['None', 'None', 'None', 'BarDrink', 'None'] bar_drink_index=3: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_DIALOGUE_99inHELL_CHOICE03', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_020', 'SYS_05BTN_CHO_99']`
- Result switch export 267:

| Case | Condition | Actions |
| ---: | --- | --- |
| 177 | `ResultIndex()` | FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 178 | `ResultIndex({Value=2})` | AdvanceChallengeRounds {'Count': 10}; FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 179 | `ResultIndex({Value=3})` | ResetDepthOfField {'Duration': 0.1}; FadeOut {'Duration': 0.2}; StopBGM; HideSearchFam; SetCameraOffset; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.2, 'Wait': False}; Dialogue |
| 180 | `ResultIndex({Value=4}) AND BarDrinkUsed()` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |
| 181 | `ResultIndex({Value=4})` | Dialogue; StopBGM; RunScript(CS_Search_BarDrink) |
| 182 | `ResultIndex({Value=5})` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |

#### Branch 3 (case 183): `ChallengeMode()`

- Choice guard IF #244 `BarDrinkUsed()`:
  - [then] WaitChoice #127: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_99']`
  - [else] WaitChoiceWithHelp #132 help=['None', 'None', 'BarDrink', 'None'] bar_drink_index=2: choices = `['SYS_DIALOGUE_99inHELL_CHOICE01', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_020', 'SYS_05BTN_CHO_99']`
- Result switch export 268:

| Case | Condition | Actions |
| ---: | --- | --- |
| 184 | `ResultIndex()` | FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 185 | `ResultIndex({Value=2})` | ResetDepthOfField {'Duration': 0.1}; FadeOut {'Duration': 0.2}; StopBGM; HideSearchFam; SetCameraOffset; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.2, 'Wait': False}; Dialogue |
| 186 | `ResultIndex({Value=3}) AND BarDrinkUsed()` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |
| 187 | `ResultIndex({Value=3})` | Dialogue; StopBGM; RunScript(CS_Search_BarDrink) |
| 188 | `ResultIndex({Value=4})` | JUMP[雰囲気を変える -> [{'Section': 'None', 'Index': 20}]] |

#### Branch 4 (case 189): `<default>`

- Choice guard IF #245 `BarDrinkUsed()`:
  - [then] WaitChoice #128: choices = `['SYS_05BTN_CHO_000', 'SYS_05BTN_CHO_010']`
  - [else] WaitChoiceWithHelp #133 help=['None', 'None', 'BarDrink'] bar_drink_index=2: choices = `['SYS_05BTN_CHO_000', 'SYS_05BTN_CHO_010', 'SYS_05BTN_CHO_020']`
- Result switch export 269:

| Case | Condition | Actions |
| ---: | --- | --- |
| 190 | `ResultIndex()` | FadeOut {'Duration': 0.3}; Dialogue; ResetDepthOfField {'Duration': 0.1}; SetCameraOffset; StartMainGame |
| 191 | `ResultIndex({Value=2})` | ResetDepthOfField {'Duration': 0.1}; FadeOut {'Duration': 0.2}; StopBGM; HideSearchFam; SetCameraOffset; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.2, 'Wait': False}; Dialogue |
| 192 | `ResultIndex({Value=3})` | Dialogue; StopBGM; RunScript(CS_Search_BarDrink) |

### Mood flow

- WaitChoice #123: `['SYS_05BTN_CHO_99_LEVEL1', 'SYS_05BTN_CHO_99_LEVEL2', 'SYS_05BTN_CHO_99_LEVEL3', 'SYS_05BTN_CHO_99_LEVEL4', 'SYS_05BTN_CHO_99_LEVEL5']`
- Level switch export 270:
  - case 193: `ResultIndex()` -> `SetChallengeBGMLevel` {'Level': 1}
  - case 194: `ResultIndex({Value=2})` -> `SetChallengeBGMLevel` {'Level': 2}
  - case 195: `ResultIndex({Value=3})` -> `SetChallengeBGMLevel` {'Level': 3}
  - case 196: `ResultIndex({Value=4})` -> `SetChallengeBGMLevel` {'Level': 4}
  - case 197: `ResultIndex({Value=5})` -> `SetChallengeBGMLevel` {'Level': 5}
- Labels: #255 `雰囲気を変える`, #256 `会話の終わり`
- Jumps: #247 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #248 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #249 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #250 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #251 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #252 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #253 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #254 label=`雰囲気を変える` target=`[{'Section': 'None', 'Index': 20}]`; #246 label=`会話の終わり` target=`[{'Section': 'None', 'Index': 33}]`

## `CS_Search_BarDrinkTalk` (switch export 890)

- Cases: 12; dialogue key references: 356; unique keys: 200; unique keys localized in search_mode.json: 200; unresolved: []

| # | Case | Condition | Dialogue keys | Extra commands |
| ---: | ---: | --- | ---: | --- |
| 0 | 858 | `ChallengeMode() AND FamTableLevel({Op=GreaterOrEqual,Value=4}) AND TipAcquired({ID=LustSoul})` | 26 | — |
| 1 | 859 | `ChallengeMode() AND FamTableLevel({Op=GreaterOrEqual,Value=4}) AND TipAcquired({ID=LustSoul,bNegate=True})` | 24 | — |
| 2 | 862 | `ChallengeMode()` | 54 | — |
| 3 | 863 | `GameLevel==1 (Value omitted->1, Op=Equal)` (omitted GameLevel Value -> 1: ['GameLevel']) | 52 | — |
| 4 | 864 | `GameLevel==2 (Value explicit, Op=Equal)` | 38 | — |
| 5 | 865 | `GameLevel==3 (Value explicit, Op=Equal) AND TipAcquired({ID=Memo010}) AND EverAcquiredKey({KeyItemID=KEY_SILVER})` | 30 | — |
| 6 | 866 | `GameLevel==3 (Value explicit, Op=Equal) AND TipAcquired({ID=Memo010,bNegate=True}) AND EverAcquiredKey({KeyItemID=KEY_SILVER})` | 28 | — |
| 7 | 867 | `GameLevel==3 (Value explicit, Op=Equal) AND TipAcquired({ID=Memo010}) AND EverAcquiredKey({KeyItemID=KEY_SILVER,bNegate=True})` | 28 | — |
| 8 | 868 | `GameLevel==3 (Value explicit, Op=Equal) AND TipAcquired({ID=Memo010,bNegate=True}) AND EverAcquiredKey({KeyItemID=KEY_SILVER,bNegate=True})` | 26 | — |
| 9 | 869 | `GameLevel==4 (Value explicit, Op=Equal) AND TipAcquired({ID=LustSoul})` | 26 | — |
| 10 | 860 | `GameLevel==4 (Value explicit, Op=Equal) AND TipAcquired({ID=LustSoul,bNegate=True})` | 24 | — |
| 11 | 861 | `<default>` | 0 | PlaySearchFamAnim {'Anim': {'asset': '/Game/Bacchus/Gameplay/Character/Fam/Anim/Idle/DA_FamAnim_Idle_A_02.DA_FamAnim_Idle_A_02'}, 'Wait': False}; Wait {'Seconds': 0.2}; FadeIn {'Duration': 0.5, 'Wait': False} |

Dialogue key prefixes: `BAR_TALK_CHALLENGE_000`=2, `BAR_TALK_CHALLENGE_010`=2, `BAR_TALK_CHALLENGE_020`=2, `BAR_TALK_CHALLENGE_030`=2, `BAR_TALK_CHALLENGE_040`=2, `BAR_TALK_CHALLENGE_080`=2, `BAR_TALK_CHALLENGE_081`=2, `BAR_TALK_CHALLENGE_082`=2, `BAR_TALK_CHALLENGE_083`=2, `BAR_TALK_CHALLENGE_084`=2, `BAR_TALK_CHALLENGE_085`=2, `BAR_TALK_CHALLENGE_086`=2, `BAR_TALK_CHALLENGE_087`=2, `BAR_TALK_CHALLENGE_088`=2, `BAR_TALK_CHALLENGE_089`=2, `BAR_TALK_CHALLENGE_090`=2, `BAR_TALK_CHALLENGE_091`=2, `BAR_TALK_CHALLENGE_092`=2, `BAR_TALK_CHALLENGE_093`=2, `BAR_TALK_CHALLENGE_094`=2, `BAR_TALK_CHALLENGE_095`=2, `BAR_TALK_CHALLENGE_096`=2, `BAR_TALK_CHALLENGE_097`=2, `BAR_TALK_CHALLENGE_099`=2, `BAR_TALK_CHALLENGE_100`=2, `BAR_TALK_CHALLENGE_101`=2, `BAR_TALK_CHALLENGE_103`=2, `BAR_TALK_PHASE000_000`=2, `BAR_TALK_PHASE000_010`=2, `BAR_TALK_PHASE000_020`=2, `BAR_TALK_PHASE000_030`=2, `BAR_TALK_PHASE000_040`=2, `BAR_TALK_PHASE000_050`=2, `BAR_TALK_PHASE000_060`=2, `BAR_TALK_PHASE000_070`=2, `BAR_TALK_PHASE000_080`=2, `BAR_TALK_PHASE000_090`=2, `BAR_TALK_PHASE000_100`=2, `BAR_TALK_PHASE000_110`=2, `BAR_TALK_PHASE000_120`=2, `BAR_TALK_PHASE000_130`=2, `BAR_TALK_PHASE000_140`=2, `BAR_TALK_PHASE000_150`=2, `BAR_TALK_PHASE000_160`=2, `BAR_TALK_PHASE000_170`=2, `BAR_TALK_PHASE000_180`=2, `BAR_TALK_PHASE000_190`=2, `BAR_TALK_PHASE000_200`=2, `BAR_TALK_PHASE000_210`=2, `BAR_TALK_PHASE000_220`=2, `BAR_TALK_PHASE000_230`=2, `BAR_TALK_PHASE000_240`=2, `BAR_TALK_PHASE000_250`=2, `BAR_TALK_PHASE010_000`=2, `BAR_TALK_PHASE010_010`=2, `BAR_TALK_PHASE010_020`=2, `BAR_TALK_PHASE010_030`=2, `BAR_TALK_PHASE010_040`=2, `BAR_TALK_PHASE010_050`=2, `BAR_TALK_PHASE010_060`=2, `BAR_TALK_PHASE010_070`=2, `BAR_TALK_PHASE010_080`=2, `BAR_TALK_PHASE010_090`=2, `BAR_TALK_PHASE010_100`=2, `BAR_TALK_PHASE010_110`=2, `BAR_TALK_PHASE010_120`=2, `BAR_TALK_PHASE010_130`=2, `BAR_TALK_PHASE010_140`=2, `BAR_TALK_PHASE010_150`=2, `BAR_TALK_PHASE010_160`=2, `BAR_TALK_PHASE010_170`=2, `BAR_TALK_PHASE010_180`=2, `BAR_TALK_PHASE020_000`=8, `BAR_TALK_PHASE020_010`=8, `BAR_TALK_PHASE020_020`=8, `BAR_TALK_PHASE020_030`=8, `BAR_TALK_PHASE020_040`=8, `BAR_TALK_PHASE020_050`=8, `BAR_TALK_PHASE020_060`=8, `BAR_TALK_PHASE020_070`=8, `BAR_TALK_PHASE020_080`=8, `BAR_TALK_PHASE020_090`=8, `BAR_TALK_PHASE020_100`=8, `BAR_TALK_PHASE020_110`=8, `BAR_TALK_PHASE020_120`=8, `BAR_TALK_PHASE020_130`=4, `BAR_TALK_PHASE020_140`=4, `BAR_TALK_PHASE030_000`=8, `BAR_TALK_PHASE030_010`=8, `BAR_TALK_PHASE030_020`=8, `BAR_TALK_PHASE030_030`=8, `BAR_TALK_PHASE030_040`=8, `BAR_TALK_PHASE030_050`=8, `BAR_TALK_PHASE030_060`=8, `BAR_TALK_PHASE030_070`=8, `BAR_TALK_PHASE030_080`=8, `BAR_TALK_PHASE030_090`=4, `BAR_TALK_PHASE030_100`=8, `BAR_TALK_PHASE030_110`=8, `BAR_TALK_PHASE030_120`=8

## String reference audit

- String-table references across 126 assets: 1107 (773 unique keys); inline localized strings in dump: 0 (keys resolve through localization tables)
- Raw `Base` FText entries: 1
  - `CS_Search_BarDrink` export 31 `BCS_ChobiCommand_SetGlassLabel` key `c4ca4238a0b923820dcc509a6f75849b` source_string `1`

## RunScript audit

- Distinct targets: 49; total references: 153
- Missing targets:
  - `CS_EVENT_060_00` referenced by CS_Serach_ConfirmFinishSearch#44
- All targets:

| Target | Refs | Present |
| --- | ---: | --- |
| `CS_Battle_Drink_High` | 3 | yes |
| `CS_Battle_Drink_Low` | 3 | yes |
| `CS_Comic_Enter` | 3 | yes |
| `CS_Comic_EnterToMovie` | 4 | yes |
| `CS_Comic_Exit` | 16 | yes |
| `CS_Comic_ExitToSetup` | 4 | yes |
| `CS_Comic_ImageIn` | 42 | yes |
| `CS_Comic_ImageOut` | 23 | yes |
| `CS_Comic_ImageOutToMovie` | 3 | yes |
| `CS_Comic_MovieOut` | 2 | yes |
| `CS_Comic_MovieToMovie` | 1 | yes |
| `CS_EVENT_000_01` | 1 | yes |
| `CS_EVENT_020_Vomit` | 3 | yes |
| `CS_EVENT_030_00` | 1 | yes |
| `CS_EVENT_040_00` | 1 | yes |
| `CS_EVENT_040_01` | 1 | yes |
| `CS_EVENT_050_00` | 1 | yes |
| `CS_EVENT_060_00` | 1 | NO |
| `CS_EVENT_060_01` | 1 | yes |
| `CS_EVENT_070_00` | 1 | yes |
| `CS_EVENT_070_01` | 1 | yes |
| `CS_EVENT_080_00` | 1 | yes |
| `CS_EVENT_090_00` | 1 | yes |
| `CS_EVENT_090_01` | 1 | yes |
| `CS_EVENT_100_00` | 1 | yes |
| `CS_EVENT_110_00` | 1 | yes |
| `CS_EVENT_110_01` | 1 | yes |
| `CS_EVENT_120_00` | 1 | yes |
| `CS_EVENT_200_00` | 1 | yes |
| `CS_EVENT_220_00` | 1 | yes |
| `CS_EVENT_220_01` | 1 | yes |
| `CS_EVENT_230_00` | 1 | yes |
| `CS_EVENT_CHALLENGE_000_00` | 1 | yes |
| `CS_EVENT_CHALLENGE_100_00` | 1 | yes |
| `CS_EVENT_END02_00` | 1 | yes |
| `CS_EVENT_END03_00` | 1 | yes |
| `CS_EVENT_END05_00` | 1 | yes |
| `CS_EVENT_END06_00` | 1 | yes |
| `CS_EVENT_END07_00` | 1 | yes |
| `CS_EVENT_END07_01` | 1 | yes |
| `CS_EVENT_END08_00` | 2 | yes |
| `CS_EVENT_END09_00` | 1 | yes |
| `CS_EVENT_END10_00` | 1 | yes |
| `CS_EVENT_GoddessFragment_00` | 2 | yes |
| `CS_Search_BarDrink` | 8 | yes |
| `CS_Search_BarDrinkTalk` | 1 | yes |
| `CS_Search_FamRoomMemo` | 1 | yes |
| `CS_Search_FamTalk_Normal` | 1 | yes |
| `CS_Trick_PukeyKiss_Reaction` | 1 | yes |

- search_mode.json missing packages: `[{'package': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00', 'referenced_by': ['script:CS_Serach_ConfirmFinishSearch']}, {'package': '/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient', 'referenced_by': ['asset:MI_PP_SRSOutline_Search']}]`

## Curated localization keys

| Key | Table | EN | JA |
| --- | --- | --- | --- |
| `SYS_BAR_FAMROOM_STOOL` | DA_LocalizeTextData_UI | Femme is resting in the back room. | ファムは奥の部屋で休んでいる。 |
| `SYS_BAR_DISCOVERYUSAGI` | DA_LocalizeTextData_UI | You found some kind of note where the bunny was. | うさぎのいたところに、なにかのメモを見つけた |
| `SYS_BAR_FAMROOM_DOOR` | DA_LocalizeTextData_UI | It's locked. | 鍵がかかっている。 |
| `SYS_BAR_FAMROOM_DOCUMENTS_READ` | DA_LocalizeTextData_UI | Read | 読む |
| `SYS_BAR_FAMROOM_DOCUMENTS_CANCEL` | DA_LocalizeTextData_UI | Cancel | やめる |
| `SYS_BAR_TOILET_DOOR` | DA_LocalizeTextData_UI | The door to the restroom. It won't open right now. | トイレへの扉だ。今は開けないようだ。 |
| `SYS_DIALOGUE_99inHELL_CHOICE01` | DA_LocalizeTextData_UI | Challenge the Next Round | 次のラウンドに挑む |
| `SYS_DIALOGUE_99inHELL_CHOICE02` | DA_LocalizeTextData_UI | Challenge 5 Rounds Ahead (400 coins) | 5ラウンド先に挑む (400コイン) |
| `SYS_DIALOGUE_99inHELL_CHOICE03` | DA_LocalizeTextData_UI | Challenge 10 Rounds Ahead (800 coins) | 10ラウンド先に挑む (800コイン) |
| `SYS_05BTN_CHO_000` | DA_LocalizeTextData_UI | Challenge Femme | ファムと勝負 |
| `SYS_05BTN_CHO_010` | DA_LocalizeTextData_UI | Continue Exploring | 探索を続ける |
| `SYS_05BTN_CHO_020` | DA_LocalizeTextData_UI | One Drink, One Chat | 一杯つきあってよ |
| `SYS_05BTN_CHO_99` | DA_LocalizeTextData_UI | Change the Mood | 雰囲気を変えて |
| `SYS_05BTN_CHO_99_LEVEL1` | DA_LocalizeTextData_UI | Breezy Mood | 軽快な雰囲気 |
| `SYS_05BTN_CHO_99_LEVEL2` | DA_LocalizeTextData_UI | Hellish Mood | 地獄的な雰囲気 |
| `SYS_05BTN_CHO_99_LEVEL3` | DA_LocalizeTextData_UI | Solemn Mood | 荘厳な雰囲気 |
| `SYS_05BTN_CHO_99_LEVEL4` | DA_LocalizeTextData_UI | Wild Vibe | めちゃくちゃなノリ |
| `SYS_05BTN_CHO_99_LEVEL5` | DA_LocalizeTextData_UI | Challenging Mood | チャレンジングな雰囲気 |
| `SYS_00KEY_01_00` | DA_LocalizeTextData_Item | Silver Key | 白銀の鍵 |
| `SYS_00KEY_01_01` | DA_LocalizeTextData_Item | Key of Sin. Opens and closes Hell. | 罪なる鍵。地獄を開け、地獄を閉じるもの。 |
| `SYS_00KEY_02_00` | DA_LocalizeTextData_Item | Golden Key | 黄金の鍵 |
| `SYS_00KEY_02_01` | DA_LocalizeTextData_Item | Key of Absolution. Opens and closes Hell. | 赦しの鍵。地獄を開け、地獄を閉じるもの。 |
| `SYS_00KEY_03_00` | DA_LocalizeTextData_Item | Goddess Fragment | 女神の欠片 |
| `SYS_00KEY_03_01` | DA_LocalizeTextData_Item | Key of the Mother. Seals the demon and opens the Goddess. | 母なる存在の鍵。悪魔を閉ざし、女神を開けるもの。 |
| `SYS_05BTN_DRK_SOUL_000` | DA_LocalizeTextData_UI | Swallow | 飲み込む |
| `SYS_05BTN_DRK_SOUL_010` | DA_LocalizeTextData_UI | Don't swallow | 飲まない |
| `SYS_MEMO_130_TITLE` | DA_LocalizeTextData_Item | Femme Soule's Note | ファム・スールのメモ |
| `SYS_MEMO_130_TEXT` | DA_LocalizeTextData_Item | Good morning, Darling.<br>You had sweet dreams, didn't you? | おはよう、ダーリン。<br>良い夢、見れたね。 |
| `SYS_DIALOGUE_FEMMEART_01_TITLE` | DA_LocalizeTextData_UI | The Demon of Drink | お酒の悪魔 |
| `SYS_DIALOGUE_FEMMEART_02_TITLE` | DA_LocalizeTextData_UI | Decay | 腐敗 |
| `SYS_DIALOGUE_FEMMEART_03_TITLE` | DA_LocalizeTextData_UI | Goddess of Fertility | 豊穣の女神 |
| `BAR_F_NEXTBATTLE_PHASE000_110` | DA_LocalizeTextData_Bar_Femme | Are you ready? | ……準備、できた……？ |
| `BAR_F_NEXTBATTLE_PHASE000_115` | DA_LocalizeTextData_Bar_Femme | I'm ready | 出来た |
| `BAR_F_NEXTBATTLE_PHASE000_125` | DA_LocalizeTextData_Bar_Femme | Not yet | まだ |
| `BAR_F_NEXTBATTLE_PHASE000_135` | DA_LocalizeTextData_Bar_Femme | Enter the room | 部屋に入る |
| `BAR_F_NEXTBATTLE_PHASE000_120` | DA_LocalizeTextData_Bar_Femme | Okay. Let's do<br>lots of sinful things together... | ……わかった。それじゃあ、<br>ふたりでたくさん背徳的なこと、しようね……。 |
| `BAR_F_NEXTBATTLE_PHASE000_130` | DA_LocalizeTextData_Bar_Femme | Aww... Making me wait? You're so mean... | ……えー。……焦らすなんて、いじわる……。 |
| `EVE_090_033` | DA_LocalizeTextData_Event | Go back to the bar | バーに戻る |
| `EVE_090_036` | DA_LocalizeTextData_Event | Stay here a little longer | まだここにいる |

## U01–U21 cross-check matrix

| ID | Topic | Decoded script evidence | Exe evidence | Confidence | Residual |
| --- | --- | --- | --- | --- | --- |
| U01 | CanResumeSearch / SearchResumed state semantics | CS_Search_Continue: IF CanResumeSearch() THEN ResumeSearchMode+ShowMainGameHud+IF FamInRoom HideSubLevel ELSE StartMainGame; CS_Search_StartFromLose: SearchResumed(bNegate=True) guards backup lights/fog restore and FadeIn | — | script structure confirmed; predicate backing state not decompiled here | CanResumeSearch/SearchResumed predicates owned by agent-13/owner; script call sites recorded in trees |
| U02 | Soul draw RNG and weight formula | CS_Search_AcquireSoul: fixed presentation order (HideDialogueForSearch, Dialogue, PlaySE Soul_Confess, PlaySkillMovie T_PLAYER_PRAY_SOUL_A, HideSoul, PlayPlayerAnim, AcceptDialogue, ... ShowSoulResult) | — | presentation confirmed; draw RNG not in EventScript | search_mode.json soul weights / RNG owned by agent-13 |
| U03 | Soul AppearOn omitted default / fixed spots | Search scripts contain no soul-spawn ordering; BookPile CS_Search_Tips is a spot script only | — | not resolved by scripts | b10/owner data resolution |
| U04 | RequiredSoulIDs / special-drink condition semantics | CS_Search_KeyItem_GoddessFragment shows SYS_00KEY_03_00/01; no script predicate reads RequiredSoulIDs | — | not resolved by scripts | search_mode.json data owned by agent-13/owner |
| U05 | Rabbit once-per-rabbit reward/memo gating | CS_Search_Rabbit: AddCoin Amount=50 (export 1) unconditional on every execution; no 'already paid' flag in script; memo block gated by ChallengeMode(bNegate=True) AND RabbitHasMemo(): ShowBlackBelt SYS_BAR_DISCOVERYUSAGI, Wait 2.0, PlaySE Memo_Open, ShowRabbitMemo; RabbitHasMemo predicate body is not an EventScript | — | script behavior confirmed | RabbitHasMemo/once-per-rabbit lifetime owned by blueprint/data consumers (agent-2/owner) |
| U06 | SetFamInRoom / SetPlayerInFamRoom argumentless commands | SetFamInRoom total 5: 3 propertyless (CS_Battle_Start 3, EVENT_090_01 17, CS_Search_FamRoomDoor 9), 2 bInRoom=true (EVENT_080_00 5, EVENT_110_01 19); SetPlayerInFamRoom total 3: 2 propertyless (EVENT_END07_01 35, CS_Search_FamRoomExit 4), 1 bInRoom=true (EVENT_090_00 32) | cmd_SetFamInRoom_ctor c6839800000000 -> byte [rbx+0x98]=0; cmd_SetFamInRoom_eval 0fb69798000000 -> setter 0x144e12aa0 writes [rcx+0x25c]=dl; cond_FamInRoom_getter 0fb6815c020000 reads [rcx+0x25c]; cmd_SetPlayerInFamRoom_ctor c6839800000000 -> byte [rbx+0x98]=0; cmd_SetPlayerInFamRoom_eval 0fb69398000000 -> setter 0x144e200d0 writes [rcx+0x210]=dl | confirmed: propertyless means false | none for property default; script effects captured in script trees |
| U07 | IMC input modifier parameters | No IMC values embedded in search EventScripts | — | not in EventScript | search_mode.json input_imc_search (b10) |
| U08 | Targeting trace geometry / side / front | No targeting geometry in EventScripts; spot scripts assume selection already happened | — | not in EventScript | search_mode interact_points / owner |
| U09 | Search availability counter semantics | No reads/writes of availability counter in search EventScripts | — | not in EventScript | main_game_rule DA fields (agent-23/owner) |
| U10 | AdvanceChallengeRounds count and coin cost | CS_Search_FamTalk_Normal: AdvanceChallengeRounds at exports 0 (no props), 1 (Count=10), 2 (no props), 3 (Count=10); cases ChallengeCanAdvance5/10 govern whether the 5/10 options appear; localized choice labels state 5 rounds=400 coins, 10 rounds=800 coins | cmd_AdvanceChallengeRounds_ctor c7839800000005000000 -> Count default 5; cond_ChallengeCanAdvance5 ba05000000 -> helper 0x144e08170 with edx=5; cond_ChallengeCanAdvance10 ba0a000000 -> helper with edx=10; challenge_can_advance_helper / advance_challenge_rounds_helper byte patterns captured; advance_rounds_cost_lookup 0x144e0a690 iterates (int32 count,int32 cost) pairs at [levelData+0x40] | count default confirmed; coin prices 400/800 confirmed only by localized UI strings (cost table values not present in extracted level data) | recover level-data challenge cost table pairs (Count->cost) from cooked assets if present; helper requires cost>=0 and state coins>=cost |
| U11 | SelfDestructTrick / EscapeSpecialSouls / CheckSkillItem | Not referenced by search EventScripts | — | not in EventScript | DA_MainGameRule fields (g03/owner) |
| U12 | Blueprint Kismet bytecode | Scripts call CallFunction names only (e.g. ShowCoinPanel, ShowDialogueForSearch, ShowChoiseWidget); bodies are BP | — | call sites confirmed; BP handled by agent-2 (BP_InteractObjectReward) | see reports/helpers/p06-agent-2.md branch |
| U13 | Data_PlayerSearch float payload | No Data_PlayerSearch values in EventScripts | — | not in EventScript | raw payload 280.0f/1.5f and move/camera IDs handled by agent-23 |
| U14 | Missing CS_EVENT_060_00 and T_SRS_G_NoGradient | CS_Serach_ConfirmFinishSearch case export 44 (DemoBuild AND HasKey KEY_GOLD) is sole reference to CS_EVENT_060_00; package absent from 126 decoded assets; EVENT_070_00 export 43 runs CS_EVENT_060_01 (present, decoded in this evidence); CS_Search_GetKey_Gold: DemoBuild branch selects T_PRERENDER_CRIME else T_PRERENDER_PUNISHMENT; shipped DemoBuild=false => PUNISHMENT | DemoBuild eval jmp 0x144d90f80 -> stub 0x144480680 (32 c0 c3: xor al,al; ret) => always false; case 44 unreachable | confirmed | T_SRS_G_NoGradient missing material reference recorded by b10; not exe-resolved |
| U15 | Level 3 bRequireScriptApproval gate | ApproveLevelAdvance appears exactly once: CS_EVENT_220_00 export 0, propertyless (no props) | — | script trigger location confirmed | DA level-table bRequireScriptApproval flag / owner |
| U16 | Unresolved Base FText placeholders | Exactly one Base text across 126 decoded scripts: CS_Search_BarDrink export 31 SetGlassLabel key c4ca4238... source_string '1' | — | confirmed count | Base FText remains raw hash/source; not replaceable from localization tables |
| U17 | ResultIndex and propertyless condition defaults | GameLevel propertyless occurrences: 2 total (CS_Serach_ConfirmFinishSearch 12, CS_Search_BarDrinkTalk 843); RemainLife propertyless occurrences: 2 total (CS_Battle_Lose 25, CS_Search_DoorToBar 44); ResultIndex: 70 occurrences, 19 propertyless; scripts use omitted ResultIndex in ordered switches followed by Value=2..N cases and in 1-based WaitChoice indexing | GameLevel ctor writes Op=0 Equal at +0x38 and Value=1 at +0x3c; RemainLife ctor writes Op=0 Equal at +0x38 and Value=1 at +0x3c; eval reads [rax+0x244]; compare helper dispatch maps Op 0..5 -> sete/setne/setl/setle/setg/setge; ResultIndex ctor not yet disassembled (registration VA 0x144479600 from p41 slot table) | GameLevel/RemainLife defaults confirmed by exe bytes; ResultIndex omitted=1 inferred from switch/menu structure | disassemble CBS_Condition_ResultIndex at 0x144479600 to confirm Value default 1 |
| U18 | No-DataAsset Reward actors / shared Rabbit behavior | All rabbit/coin behavior is the shared CS_Search_Rabbit script; reward spots without scripts have no EventScript fallback | — | script side confirmed | BP_InteractObjectReward RewardEffects gate owned by agent-2 |
| U19 | GrantOnFamDefeatedBy key-item hook | No GrantOnFamDefeatedBy symbol in decoded EventScripts (data-table field) | — | not in EventScript | agent-47/owner |
| U20 | Level-start key loss / key return timing | No explicit key-grant/remove script for level transition found in search scripts; key display/grant is ShowItemGet and CS_Search_GetKey_* scripts | — | not resolved by scripts | owner data/flow |
| U21 | Bar talk dialogue lines and localization breadth | CS_Search_BarDrinkTalk: root 1248, single 12-case Switch 890; 11 dialogue pools (case 11 is fade-in fallback); 356 Dialogue key references, 200 unique keys; prefix pools PHASE000/010/020/030/CHALLENGE; all 200 unique keys resolve to en/ja text in analysis/gameplay/search_mode.json localization.texts (DA_LocalizeTextData_BarTalk); none unresolved | — | dialogue key selection confirmed; localized text complete for all keys | optional: export exact en/ja table blob ownership with owner; EventScript itself stores only keys |

## Curated normalized script trees

### CS_Serach_ConfirmFinishSearch (root 50, exports 51, top-level non-comment 1, nodes 17, tree sha256 `1bbaa0dba98a308a3aa5a48ebc0813b436e2c2d72cf64e7cc52fcd698e671c04`)

```text
IF FamInRoom() [#43]
  THEN:
    ShowBlackBelt(Text=SYS_BAR_FAMROOM_STOOL) [#8]
  ELSE:
    PlaySE(Sound=SitDown) [#1]
    FadeOut(Duration=0.2) [#0]
    PreloadClass(Class=GA_MainGameState_Start_C) [#3]
    SetDepthOfField(Target=MainGameFam,Fstop=0.8,Duration=0.15) [#5]
    PlaySearchFamAnim(Anim=DA_FamAnim_Idle_A_02,Wait=False) [#2]
    ShowSearchFam() [#9]
    SetPlayerLocation(Location=(0,0,95)) [#6]
    SetPlayerRotation(Rotation=(0,-90,0)) [#7]
    SetCameraOffset(Location=(90,-60,10)) [#4]
    SWITCH [#49]
      CASE DemoBuild() AND HasKey({KeyItemID=KEY_GOLD}) [#20]
        RUN_SCRIPT CS_EVENT_060_00 [#44]
      CASE HasKey({KeyItemID=KEY_SILVER}) AND GameLevel() [#21]
        RUN_SCRIPT CS_EVENT_040_00 [#45]
      CASE HasKey({KeyItemID=KEY_GOLD}) AND GameLevel({Value=2}) [#22]
        RUN_SCRIPT CS_EVENT_070_00 [#46]
      CASE GameLevel({Value=3}) AND HasKey({KeyItemID=KEY_SILVER}) AND HasKey({KeyItemID=KEY_GOLD}) [#23]
        RUN_SCRIPT CS_EVENT_120_00 [#47]
      CASE <default> [#24]
        RUN_SCRIPT CS_Search_FamTalk_Normal [#48]
```

### CS_Search_FamTalk_Normal (root 320, exports 321, top-level non-comment 19, nodes 181, tree sha256 `a30ef708e919601f71113e0c6ffeed86a3309065ca41d8f286cfcac62e5b9972`)

```text
SWITCH [#263]
  CASE ChallengeBGMLevel({Value=4}) [#156]
    PlayBGM(Sound=bgm180) [#63]
  CASE ChallengeBGMLevel({Op=GreaterOrEqual}) AND ChallengeBGMLevel({Op=LessOrEqual,Value=3}) [#157]
    PlayBGM(Sound=bgm150_2) [#64]
  CASE ChallengeMode() [#158]
    PlayBGM(Sound=bgm120) [#65]
  CASE GameLevel({Value=4}) [#159]
    PlayBGM(Sound=bgm180) [#66]
  CASE <default> [#160]
    PlayBGM(Sound=bgm150_2) [#67]
WAIT 0.2 [#276]
FadeIn(Duration=0.5,Wait=False) [#35]
RANDOM [#257]
  WEIGHT [#278]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_000) [#6]
  WEIGHT [#279]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_010) [#7]
  WEIGHT [#280]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_020) [#8]
  WEIGHT [#281]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_030) [#9]
  WEIGHT [#282]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_040) [#10]
  WEIGHT [#283]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_050) [#11]
  WEIGHT [#284]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_060) [#12]
  WEIGHT [#285]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_070) [#13]
  WEIGHT [#286]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_080) [#14]
  WEIGHT [#287]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_090) [#15]
SWITCH [#264]
  CASE ChallengeMode() AND ChallengeCanAdvance5() AND ChallengeCanAdvance10() [#161]
    IF BarDrinkUsed() [#241]
      THEN:
        WaitChoice(Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE02,SYS_DIALOGUE_99inHELL_CHOICE03,SYS_05BTN_CHO_010,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#124]
      ELSE:
        WaitChoiceWithHelp(Help=(None,None,None,None,BarDrink,None),Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE02,SYS_DIALOGUE_99inHELL_CHOICE03,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#129]
    SWITCH [#265]
      CASE ResultIndex() [#162]
        FadeOut(Duration=0.3) [#43]
        Dialogue() [#16]
        ResetDepthOfField(Duration=0.1) [#69]
        SetCameraOffset() [#84]
        StartMainGame() [#103]
      CASE ResultIndex({Value=2}) [#163]
        AdvanceChallengeRounds() [#0]
        FadeOut(Duration=0.3) [#44]
        Dialogue() [#17]
        ResetDepthOfField(Duration=0.1) [#70]
        SetCameraOffset() [#85]
        StartMainGame() [#104]
      CASE ResultIndex({Value=3}) [#164]
        AdvanceChallengeRounds(Count=10) [#1]
        FadeOut(Duration=0.3) [#45]
        Dialogue() [#18]
        ResetDepthOfField(Duration=0.1) [#71]
        SetCameraOffset() [#86]
        StartMainGame() [#105]
      CASE ResultIndex({Value=4}) [#165]
        ResetDepthOfField(Duration=0.1) [#72]
        FadeOut(Duration=0.2) [#46]
        StopBGM() [#113]
        HideSearchFam() [#58]
        SetCameraOffset() [#87]
        WAIT 0.2 [#271]
        FadeIn(Duration=0.2,Wait=False) [#37]
        Dialogue() [#19]
      CASE ResultIndex({Value=5}) AND BarDrinkUsed() [#166]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#247]
      CASE ResultIndex({Value=5}) [#167]
        Dialogue() [#20]
        StopBGM() [#114]
        RUN_SCRIPT CS_Search_BarDrink [#258]
      CASE ResultIndex({Value=6}) [#168]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#248]
  CASE ChallengeMode() AND ChallengeCanAdvance5() [#169]
    IF BarDrinkUsed() [#242]
      THEN:
        WaitChoice(Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE02,SYS_05BTN_CHO_010,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#125]
      ELSE:
        WaitChoiceWithHelp(Help=(None,None,None,BarDrink,None),Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE02,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#130]
    SWITCH [#266]
      CASE ResultIndex() [#170]
        FadeOut(Duration=0.3) [#47]
        Dialogue() [#21]
        ResetDepthOfField(Duration=0.1) [#73]
        SetCameraOffset() [#88]
        StartMainGame() [#106]
      CASE ResultIndex({Value=2}) [#171]
        AdvanceChallengeRounds() [#2]
        FadeOut(Duration=0.3) [#48]
        Dialogue() [#22]
        ResetDepthOfField(Duration=0.1) [#74]
        SetCameraOffset() [#89]
        StartMainGame() [#107]
      CASE ResultIndex({Value=3}) [#172]
        ResetDepthOfField(Duration=0.1) [#75]
        FadeOut(Duration=0.2) [#49]
        StopBGM() [#115]
        HideSearchFam() [#59]
        SetCameraOffset() [#90]
        WAIT 0.2 [#272]
        FadeIn(Duration=0.2,Wait=False) [#38]
        Dialogue() [#23]
      CASE ResultIndex({Value=4}) AND BarDrinkUsed() [#173]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#249]
      CASE ResultIndex({Value=4}) [#174]
        Dialogue() [#24]
        StopBGM() [#116]
        RUN_SCRIPT CS_Search_BarDrink [#259]
      CASE ResultIndex({Value=5}) [#175]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#250]
  CASE ChallengeMode() AND ChallengeCanAdvance10() [#176]
    IF BarDrinkUsed() [#243]
      THEN:
        WaitChoice(Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE03,SYS_05BTN_CHO_010,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#126]
      ELSE:
        WaitChoiceWithHelp(Help=(None,None,None,BarDrink,None),Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_DIALOGUE_99inHELL_CHOICE03,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#131]
    SWITCH [#267]
      CASE ResultIndex() [#177]
        FadeOut(Duration=0.3) [#50]
        Dialogue() [#25]
        ResetDepthOfField(Duration=0.1) [#76]
        SetCameraOffset() [#91]
        StartMainGame() [#108]
      CASE ResultIndex({Value=2}) [#178]
        AdvanceChallengeRounds(Count=10) [#3]
        FadeOut(Duration=0.3) [#51]
        Dialogue() [#26]
        ResetDepthOfField(Duration=0.1) [#77]
        SetCameraOffset() [#92]
        StartMainGame() [#109]
      CASE ResultIndex({Value=3}) [#179]
        ResetDepthOfField(Duration=0.1) [#78]
        FadeOut(Duration=0.2) [#52]
        StopBGM() [#117]
        HideSearchFam() [#60]
        SetCameraOffset() [#93]
        WAIT 0.2 [#273]
        FadeIn(Duration=0.2,Wait=False) [#39]
        Dialogue() [#27]
      CASE ResultIndex({Value=4}) AND BarDrinkUsed() [#180]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#251]
      CASE ResultIndex({Value=4}) [#181]
        Dialogue() [#28]
        StopBGM() [#118]
        RUN_SCRIPT CS_Search_BarDrink [#260]
      CASE ResultIndex({Value=5}) [#182]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#252]
  CASE ChallengeMode() [#183]
    IF BarDrinkUsed() [#244]
      THEN:
        WaitChoice(Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_05BTN_CHO_010,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#127]
      ELSE:
        WaitChoiceWithHelp(Help=(None,None,BarDrink,None),Choices=(SYS_DIALOGUE_99inHELL_CHOICE01,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020,SYS_05BTN_CHO_99),Widget=WB_ChoiseSimple_C) [#132]
    SWITCH [#268]
      CASE ResultIndex() [#184]
        FadeOut(Duration=0.3) [#53]
        Dialogue() [#29]
        ResetDepthOfField(Duration=0.1) [#79]
        SetCameraOffset() [#94]
        StartMainGame() [#110]
      CASE ResultIndex({Value=2}) [#185]
        ResetDepthOfField(Duration=0.1) [#80]
        FadeOut(Duration=0.2) [#54]
        StopBGM() [#119]
        HideSearchFam() [#61]
        SetCameraOffset() [#95]
        WAIT 0.2 [#274]
        FadeIn(Duration=0.2,Wait=False) [#40]
        Dialogue() [#30]
      CASE ResultIndex({Value=3}) AND BarDrinkUsed() [#186]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#253]
      CASE ResultIndex({Value=3}) [#187]
        Dialogue() [#31]
        StopBGM() [#120]
        RUN_SCRIPT CS_Search_BarDrink [#261]
      CASE ResultIndex({Value=4}) [#188]
        JUMP label=雰囲気を変える target=({Section=None,Index=20}) [#254]
  CASE <default> [#189]
    IF BarDrinkUsed() [#245]
      THEN:
        WaitChoice(Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#128]
      ELSE:
        WaitChoiceWithHelp(Help=(None,None,BarDrink),Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#133]
    SWITCH [#269]
      CASE ResultIndex() [#190]
        FadeOut(Duration=0.3) [#55]
        Dialogue() [#32]
        ResetDepthOfField(Duration=0.1) [#81]
        SetCameraOffset() [#96]
        StartMainGame() [#111]
      CASE ResultIndex({Value=2}) [#191]
        ResetDepthOfField(Duration=0.1) [#82]
        FadeOut(Duration=0.2) [#56]
        StopBGM() [#121]
        HideSearchFam() [#62]
        SetCameraOffset() [#97]
        WAIT 0.2 [#275]
        FadeIn(Duration=0.2,Wait=False) [#41]
        Dialogue() [#33]
      CASE ResultIndex({Value=3}) [#192]
        Dialogue() [#34]
        StopBGM() [#122]
        RUN_SCRIPT CS_Search_BarDrink [#262]
JUMP label=会話の終わり target=({Section=None,Index=33}) [#246]
LABEL 雰囲気を変える [#255]
Dialogue(Text=BATTLE_B-CANCEL_PHASE000_010) [#4]
WaitChoice(Choices=(SYS_05BTN_CHO_99_LEVEL1,SYS_05BTN_CHO_99_LEVEL2,SYS_05BTN_CHO_99_LEVEL3,SYS_05BTN_CHO_99_LEVEL4,SYS_05BTN_CHO_99_LEVEL5),Widget=WB_ChoiseSimple_C) [#123]
SWITCH [#270]
  CASE ResultIndex() [#193]
    SetChallengeBGMLevel(Level=1) [#98]
  CASE ResultIndex({Value=2}) [#194]
    SetChallengeBGMLevel(Level=2) [#99]
  CASE ResultIndex({Value=3}) [#195]
    SetChallengeBGMLevel(Level=3) [#100]
  CASE ResultIndex({Value=4}) [#196]
    SetChallengeBGMLevel(Level=4) [#101]
  CASE ResultIndex({Value=5}) [#197]
    SetChallengeBGMLevel(Level=5) [#102]
ResetDepthOfField(Duration=0.1) [#68]
FadeOut(Duration=0.2) [#42]
StopBGM() [#112]
HideSearchFam() [#57]
SetCameraOffset() [#83]
WAIT 0.2 [#277]
FadeIn(Duration=0.2,Wait=False) [#36]
Dialogue() [#5]
LABEL 会話の終わり [#256]
```

### CS_Search_BarDrinkTalk (root 1248, exports 1249, top-level non-comment 1, nodes 1202, tree sha256 `d4b80170f0f5c4c841b35dd46661110fe2c15f06a68c6e3de26c1f8a6ad698d5`)

Tree omitted: summarized in bar_drink_talk; canonical tree hash retained

### CS_Search_BarDrink (root 96, exports 97, top-level non-comment 51, nodes 51, tree sha256 `3f33aa047292af660343c7c01231e802cb1735dffa23d16b2ddf888874728ead`)

```text
Dialogue() [#3]
UseBarDrink() [#38]
FadeOut(Duration=0.3) [#8]
PrepareBoardDrinkPreview() [#21]
SetCameraFOV(FOV=70) [#25]
SetCameraOffset(Location=(-20,0,-36.15)) [#27]
SetVignette(Intensity=1.25) [#34]
HideSubLevel(Level=LV_Sandbox_SearchMode_Fam) [#14]
PlayFamAnim(Anim={Tag={TagName=Bacchus.Anim.Fam.MainGame.Cheers.1frame}},Wait=False) [#15]
WAIT 0.2 [#88]
FadeIn(Duration=0.5,Wait=False) [#6]
ShowBoard() [#35]
AddGlass(DrinkID=10) [#0]
SetGlassLabel(DrinkID=10,Text=@base:c4ca4238("1")) [#31]
BP_ChobiCommand_ShowSelectGlassGuide_C() [#41]
WaitSelectGlass() [#39]
BP_ChobiCommand_HideSelectGlassGuide_C() [#40]
ResetVignette() [#24]
WAIT 0.3 [#89]
RemoveAllGlasses() [#22]
PlayPlayerAnim(Anim=T2DArray_Player_Cheer,MaxFrame=1,AutoRemove=False) [#19]
SetCameraOffset(Location=(-2,0,-21.15),Duration=0.2) [#28]
WAIT 0.3 [#90]
PlayFamAnimNoVoice(Script=CS_Search_BarDrink_CheersVoice,Anim={Tag={TagName=Bacchus.Anim.Fam.MainGame.Cheers}},Wait=False) [#18]
WAIT 0.1 [#91]
PlayPlayerAnim(Anim=T2DArray_Player_Cheer,MaxFrame=24,AutoRemove=False) [#20]
WAIT 1.7 [#92]
PlayFamAnimKeepCamera(PlayerAnim=T2DArray_Player_Drink,PlayerAnimMaxFrame=35,PlayerAnimAutoRemove=False,Script=CS_Search_BarDrink_DrinkVoice,Anim={Tag={TagName=Bacchus.Anim.Fam.MainGame.Drink.Strong}}) [#16]
WAIT 0.6 [#93]
HidePlayerAnim() [#12]
PlayFamAnimKeepCamera(NoAnimationObjects=True,CameraOffsetOnPlay=True,CameraOffset=(63,60,-11.15),Anim={Tag={TagName=Bacchus.Anim.Fam.MainGame.Result.Strong}},Wait=False) [#17]
ShowBoardDrinkPreview() [#36]
BoardFaceToCamera() [#2]
WAIT 2.8 [#94]
FadeOut(Duration=0.3) [#9]
BoardEndFaceToCamera() [#1]
HideBoard(Speed=10) [#11]
EndBoardDrinkPreview() [#5]
ShowSubLevel(Level=LV_Sandbox_SearchMode_Fam) [#37]
SetCameraFOV() [#26]
SetCameraOffset(Location=(90,-60,10)) [#29]
RUN_SCRIPT CS_Search_BarDrinkTalk [#87]
FadeOut(Duration=0.3) [#10]
Dialogue() [#4]
ResetDepthOfField(Duration=0.1) [#23]
HideSearchFam() [#13]
SetCameraOffset() [#30]
SetPlayerLocation(Location=(0,0,94)) [#32]
SetPlayerRotation(Rotation=(0,-90,0)) [#33]
WAIT 0.2 [#95]
FadeIn(Duration=0.5,Wait=False) [#7]
```

### CS_Search_DoorToBar (root 76, exports 77, top-level non-comment 31, nodes 50, tree sha256 `2672637d60d5ede5d403d20bc35ba6a874289f86c8c8ff62683ffccafd9c0b97`)

```text
PlaySE(Sound=OpenToiletDoor) [#24]
FadeOut(Duration=0.5) [#11]
SetBGMVolume(Volume=0,Duration=1.5) [#30]
IF DemoBuild({bNegate=True}) AND TripDeath() [#67]
  THEN:
    RUN_SCRIPT CS_EVENT_END05_00 [#69]
PlayFullscreenMovie(Movie=T_PRERENDER_TOILET_STAIRS,Wait=False) [#23]
WAIT 0.2 [#71]
PlaySE(Sound=TOILET_STAIRS) [#25]
WAIT 2.9 [#72]
PlayBGM(Sound=bgm070) [#14]
WAIT 0.1 [#73]
SetBGMVolume(Duration=1) [#31]
WAIT 1 [#74]
PreloadClass(Class=GA_MainGameState_Start_C) [#28]
WarpPlayer(Point=AfterInteractGlass) [#40]
WAIT 1 [#75]
PlaySE(Sound=OpenBarDoor_Entrance) [#26]
SetDepthOfField(Target=MainGameFam,Fstop=0.8,Duration=0.15) [#35]
PlaySearchFamAnim(Anim=DA_FamAnim_Idle_A_02,Wait=False) [#27]
ShowSearchFam() [#38]
SetPlayerLocation(Location=(0,0,95)) [#36]
SetPlayerRotation(Rotation=(0,-90,0)) [#37]
IF LoseSearch() [#68]
  THEN:
    SetCameraOffset(Location=(90,-60,50)) [#33]
  ELSE:
    SetCameraOffset(Location=(90,-60,10)) [#34]
FadeIn(Duration=0.5) [#9]
SWITCH [#70]
  CASE RemainLife({Value=0}) [#47]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_05,Wait=False) [#15]
    Dialogue(Text=EVE_021_020) [#1]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_02,Wait=False) [#16]
    Dialogue(Text=EVE_021_030) [#2]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_03,Wait=False) [#17]
    Dialogue(Text=EVE_021_040) [#3]
  CASE RemainLife() [#48]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_02,Wait=False) [#18]
    Dialogue(Text=EVE_022_020) [#4]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_03,Wait=False) [#19]
    Dialogue(Text=EVE_022_030) [#5]
  CASE RemainLife({Op=GreaterOrEqual,Value=2}) [#49]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_05,Wait=False) [#20]
    Dialogue(Text=EVE_023_030) [#6]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_02,Wait=False) [#21]
    Dialogue(Text=EVE_023_040) [#7]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_03,Wait=False) [#22]
    Dialogue(Text=EVE_023_050) [#8]
FadeOut(Duration=0.3) [#12]
StartMainGame() [#39]
ResetDepthOfField(Duration=0.1) [#29]
FadeIn(Duration=2,Wait=False) [#10]
Dialogue() [#0]
SetCameraOffset() [#32]
HideSearchFam() [#13]
```

### CS_Search_FamRoomDoor (root 37, exports 38, top-level non-comment 1, nodes 18, tree sha256 `ee12dc509248f315aed19503682f30e46b9ebfb0069cc465b7ecfa50d70e0402`)

```text
IF FamInRoom({bNegate=True}) [#31]
  THEN:
    PlaySE(Sound=DoorIsLocked) [#8]
    ShowBlackBelt(Text=SYS_BAR_FAMROOM_DOOR) [#12]
  ELSE:
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_110) [#0]
    WaitChoice(Choices=(BAR_F_NEXTBATTLE_PHASE000_115,BAR_F_NEXTBATTLE_PHASE000_125,BAR_F_NEXTBATTLE_PHASE000_135),Widget=WB_ChoiseSimple_C) [#14]
    SWITCH [#33]
      CASE ResultIndex() [#16]
        Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_120) [#1]
        FadeOut(Duration=0.3) [#7]
        Dialogue() [#2]
        SetFamInRoom() [#9]
        ShowSubLevel(Level=LV_Sandbox_SearchMode_Fam) [#13]
        SetPlayerLocation(Location=(0,0,95)) [#10]
        SetPlayerRotation(Rotation=(0,-90,0)) [#11]
        FadeIn(Duration=0.5) [#6]
      CASE ResultIndex({Value=2}) [#17]
        Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_130) [#3]
        Dialogue() [#4]
      CASE ResultIndex({Value=3}) [#18]
        Dialogue() [#5]
        RUN_SCRIPT CS_EVENT_090_00 [#32]
```

### CS_Search_FamRoomExit (root 22, exports 23, top-level non-comment 2, nodes 13, tree sha256 `fda58b7432d94954a4cd0905a171cbcd5825d3df45f14e385842b54f37c6f859`)

```text
WaitChoice(Choices=(EVE_090_033,EVE_090_036),Widget=WB_ChoiseSimple_C) [#8]
IF ResultIndex() [#17]
  THEN:
    PlaySE(Sound=OpenFamDoor) [#2]
    FadeOut(Duration=0.4) [#1]
    SetPlayerLocation(Location=(-156,-289,96)) [#5]
    SetPlayerRotation(Rotation=(0,55,0)) [#6]
    SetPlayerInFamRoom() [#4]
    WAIT 0.3 [#20]
    PlaySE(Sound=CloseFamDoor) [#3]
    StopBGM() [#7]
    IF FamRoomMorningTalk() [#18]
      THEN:
        RUN_SCRIPT CS_EVENT_090_01 [#19]
      ELSE:
        FadeIn(Duration=0.4) [#0]
```

### CS_Search_GetKey_Gold (root 92, exports 93, top-level non-comment 42, nodes 50, tree sha256 `aba6e62bcdd19d91315dd9dbe3417d355bdc81fb4480c5e129ab1af8aa1401da`)

```text
CallFunction(FunctionName=HideDialogueForSearch) [#33]
SetKeyItemDisplayHidden() [#23]
Dialogue() [#1]
CallFunction(FunctionName=StopSoulLoopSE) [#34]
BP_ChobiCommand_HideCoinUI_C() [#32]
IF DemoBuild() [#77]
  THEN:
    PlayFullscreenMovie(Movie=T_PRERENDER_CRIME,Wait=False,ChromaKey=True) [#10]
    WAIT 0.25 [#79]
    PlaySE(Sound=CRIME) [#18]
    WAIT 5.25 [#80]
  ELSE:
    PlayFullscreenMovie(Movie=T_PRERENDER_PUNISHMENT,Wait=False,ChromaKey=True) [#11]
    WAIT 0.25 [#81]
    PlaySE(Sound=T_PRERENDER_PUNISHMENT) [#19]
    WAIT 5.4 [#82]
WhiteOut(Duration=0.65,Color={r=0,g=0,b=0,a=255}) [#29]
WaitFullscreenMovie() [#27]
CallFunction(FunctionName=HideSoul) [#35]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=1,AutoRemove=False) [#12]
WAIT 1 [#83]
HideWhiteOut(Duration=0.65) [#7]
WAIT 0.25 [#84]
AcceptDialogue(Voice=TextType_SOUL) [#0]
Dialogue() [#2]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=35) [#13]
WAIT 0.22 [#90]
PlaySE(Sound=Drinking) [#14]
WAIT 1.5 [#91]
FadeOut(Duration=0.35) [#4]
SetCameraOffset(Rotation=(-60,0,0),OverrideLocation=False) [#22]
WAIT 0.65 [#85]
PlaySE(Sound=KeyPuke) [#15]
WAIT 0.25 [#86]
PlayFullscreenMovie(Movie=T_PLAYER_BLOODVOMIT_A,Wait=False,KeepOnEnd=True,ChromaKey=True) [#9]
WAIT 1.2 [#87]
FadeIn(Duration=0.5) [#3]
WAIT 0.9 [#88]
PlaySE(Sound=KeyReveal) [#16]
ShowScreenImage(Image=T_KEY_I_01_GoldKey,Position={x=57.8,y=44.4},Height=93.4,Angle=45,FadeSeconds=0.7) [#26]
WaitNext() [#28]
WhiteOut(Duration=0.35,Color={r=0,g=0,b=0,a=255}) [#30]
HideScreenImage(FadeSeconds=0) [#6]
HideFullscreenMovie() [#5]
ResetCameraOffset() [#20]
WAIT 0.6 [#89]
SetBGMVolume(Volume=0.3,Duration=0.3) [#21]
PlaySE(Sound=me006) [#17]
HideWhiteOut(Duration=0.3) [#8]
ShowItemGet(Title=SYS_00KEY_02_00,Text=SYS_00KEY_02_01,Image=T_KEY_I_01_GoldKey) [#25]
SetKeyItemDisplayHidden(bHidden=False) [#24]
RUN_SCRIPT CS_EVENT_050_00 [#78]
```

### CS_Search_GetKey_Silver (root 82, exports 83, top-level non-comment 45, nodes 45, tree sha256 `f73d6b2db0d555cb1fa31a0dfa009845651cf79d0b72800c48ebff016df39d36`)

```text
CallFunction(FunctionName=HideDialogueForSearch) [#30]
SetKeyItemDisplayHidden() [#21]
Dialogue() [#1]
CallFunction(FunctionName=StopSoulLoopSE) [#31]
BP_ChobiCommand_HideCoinUI_C() [#29]
PlayFullscreenMovie(Movie=T_PRERENDER_CRIME,Wait=False,ChromaKey=True) [#9]
WAIT 0.25 [#71]
PlaySE(Sound=CRIME) [#13]
WAIT 5.25 [#72]
WhiteOut(Duration=0.65,Color={r=0,g=0,b=0,a=255}) [#27]
WaitFullscreenMovie() [#25]
CallFunction(FunctionName=HideSoul) [#32]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=1,AutoRemove=False) [#11]
WAIT 1 [#77]
HideWhiteOut(Duration=0.65) [#7]
WAIT 0.25 [#80]
AcceptDialogue(Voice=TextType_SOUL) [#0]
Dialogue() [#2]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=35) [#12]
WAIT 0.22 [#81]
PlaySE(Sound=Drinking) [#14]
WAIT 1.5 [#73]
FadeOut(Duration=0.35) [#4]
SetCameraOffset(Rotation=(-60,0,0),OverrideLocation=False) [#20]
WAIT 0.65 [#74]
PlaySE(Sound=KeyPuke) [#15]
WAIT 0.25 [#75]
PlayFullscreenMovie(Movie=T_PLAYER_BLOODVOMIT_A,Wait=False,KeepOnEnd=True,ChromaKey=True) [#10]
WAIT 1.2 [#76]
FadeIn(Duration=0.5) [#3]
WAIT 0.9 [#78]
PlaySE(Sound=KeyReveal) [#16]
ShowScreenImage(Image=T_KEY_I_00_SilverKey,Position={x=57.8,y=44.4},Height=93.4,Angle=45,FadeSeconds=0.7) [#24]
WaitNext() [#26]
WhiteOut(Duration=0.35,Color={r=0,g=0,b=0,a=255}) [#28]
HideScreenImage(FadeSeconds=0) [#6]
HideFullscreenMovie() [#5]
ResetCameraOffset() [#18]
WAIT 0.6 [#79]
SetBGMVolume(Volume=0.3,Duration=0.3) [#19]
PlaySE(Sound=me006) [#17]
HideWhiteOut(Duration=0.3) [#8]
ShowItemGet(Title=SYS_00KEY_01_00,Text=SYS_00KEY_01_01,Image=T_KEY_I_00_SilverKey) [#23]
SetKeyItemDisplayHidden(bHidden=False) [#22]
RUN_SCRIPT CS_EVENT_030_00 [#70]
```

### CS_Search_Tips (root 4, exports 5, top-level non-comment 2, nodes 2, tree sha256 `705e477948eac0c0b197a2913018abf24d7ab9bec27a116d2e074518c336c9c2`)

```text
PlaySE(Sound=Book_Open) [#0]
ShowTipsList(WidgetClass=WB_TipsList_C) [#1]
```

### CS_Search_Painting_Bar (root 47, exports 48, top-level non-comment 25, nodes 28, tree sha256 `d2d5e05fadf1d71c88551c1f95684c4ee853bf92b45d57dc7d749a7b6476ce0e`)

```text
PlayBGM(Sound=bgm160,FadeInTime=0.5,FadeOutTime=0.5) [#13]
RUN_SCRIPT CS_Comic_EnterToMovie [#43]
SetVoiceEffect(Profile=Abyss) [#17]
PlayMovie(Movie=DA_ComicMovie_SpecialArt020) [#14]
StartComic() [#19]
ComicBlackOut(Duration=0) [#2]
ChangeComicImage(Image=MT_Comic_Movie,FullMode=True) [#0]
SetComicDialoguePosition(Position={x=50,y=47.7}) [#15]
RUN_SCRIPT CS_Comic_ImageIn [#44]
WAIT 0.3 [#46]
DialogueNoVoice(Text=PAST_020_000) [#3]
SetComicDialoguePosition(Position={x=50,y=47.4}) [#16]
DialogueNoVoice(Text=PAST_020_010) [#4]
DialogueNoVoice(Text=PAST_020_020) [#5]
DialogueNoVoice(Text=PAST_020_030) [#6]
DialogueNoVoice(Text=PAST_020_040) [#7]
DialogueNoVoice(Text=PAST_020_050) [#8]
DialogueNoVoice(Text=PAST_020_060) [#9]
RUN_SCRIPT CS_Comic_Exit [#45]
ClearVoiceEffect() [#1]
StopBGM(FadeOutTime=0.5) [#20]
FadeIn(Duration=0.3) [#10]
IF ChallengeMode({bNegate=True}) [#40]
  THEN:
    MarkTipAcquired(ID=PaintingMemo03) [#12]
MarkPaintingSeen(PaintingID=BarPainting) [#11]
IF ChallengeMode({bNegate=True}) AND EndingAchieved({EndingID=7,bNegate=True}) [#41]
  THEN:
    ShowTutorial(Title=SYS_DIALOGUE_FEMMEART_03_TITLE,Text=SYS_DIALOGUE_FEMMEART_03_TEXT) [#18]
    RUN_SCRIPT CS_EVENT_END07_01 [#42]
```

### CS_Search_Painting_FamRoom (root 51, exports 52, top-level non-comment 30, nodes 32, tree sha256 `9ba7283f2006ec3d8d0c5fa49cb496fd21d0f3fc61fc65796b48441e43c67f62`)

```text
PlayBGM(Sound=bgm160,FadeInTime=0.5,FadeOutTime=0.5) [#15]
RUN_SCRIPT CS_Comic_EnterToMovie [#47]
SetVoiceEffect(Profile=Abyss) [#23]
PlayMovie(Movie=DA_ComicMovie_SpecialArt000) [#17]
StartComic() [#25]
ComicBlackOut(Duration=0) [#2]
ChangeComicImage(Image=MT_Comic_Movie,FullMode=True) [#0]
SetComicDialoguePosition(Position={x=50,y=47.7}) [#18]
RUN_SCRIPT CS_Comic_ImageIn [#48]
WAIT 0.3 [#50]
DialogueNoVoice(Text=PAST_000_000) [#3]
SetComicDialoguePosition(Position={x=50,y=47.4}) [#19]
DialogueNoVoice(Text=PAST_000_010) [#4]
SetComicDialoguePosition(Position={x=50,y=47.1}) [#20]
DialogueNoVoice(Text=PAST_000_020) [#5]
DialogueNoVoice(Text=PAST_000_030) [#6]
SetComicDialoguePosition(Position={x=50,y=47.4}) [#21]
DialogueNoVoice(Text=PAST_000_040) [#7]
DialogueNoVoice(Text=PAST_000_050) [#8]
DialogueNoVoice(Text=PAST_000_060) [#9]
DialogueNoVoice(Text=PAST_000_070) [#10]
SetComicDialoguePosition(Position={x=50,y=47.7}) [#22]
DialogueNoVoice(Text=PAST_000_080) [#11]
RUN_SCRIPT CS_Comic_Exit [#49]
ClearVoiceEffect() [#1]
PlayBGM(Sound=bgm110,FadeInTime=0.5,FadeOutTime=0.5,bKeepAfterScriptEnd=True) [#16]
FadeIn(Duration=0.3) [#12]
IF ChallengeMode({bNegate=True}) [#45]
  THEN:
    MarkTipAcquired(ID=PaintingMemo01) [#14]
MarkPaintingSeen(PaintingID=FamRoomPainting) [#13]
IF ChallengeMode({bNegate=True}) AND EndingAchieved({EndingID=7,bNegate=True}) [#46]
  THEN:
    ShowTutorial(Title=SYS_DIALOGUE_FEMMEART_01_TITLE,Text=SYS_DIALOGUE_FEMMEART_01_TEXT) [#24]
```

### CS_Search_Painting_Toilet (root 54, exports 55, top-level non-comment 28, nodes 32, tree sha256 `ea571b285aea0acfbb0d04fa5d26947cb70b8e682b3c8a804cab0f1f109a4cbf`)

```text
IF LoseSearch({bNegate=True}) [#47]
  THEN:
    PlayBGM(Sound=bgm160,FadeInTime=0.5,FadeOutTime=0.5) [#16]
RUN_SCRIPT CS_Comic_EnterToMovie [#50]
SetVoiceEffect(Profile=Abyss) [#20]
PlayMovie(Movie=DA_ComicMovie_SpecialArt010) [#17]
StartComic() [#22]
ComicBlackOut(Duration=0) [#2]
ChangeComicImage(Image=MT_Comic_Movie,FullMode=True) [#0]
SetComicDialoguePosition(Position={x=50,y=47.7}) [#18]
RUN_SCRIPT CS_Comic_ImageIn [#51]
WAIT 0.3 [#53]
DialogueNoVoice(Text=PAST_010_000) [#3]
SetComicDialoguePosition(Position={x=50,y=47.4}) [#19]
DialogueNoVoice(Text=PAST_010_010) [#4]
DialogueNoVoice(Text=PAST_010_020) [#5]
DialogueNoVoice(Text=PAST_010_030) [#6]
DialogueNoVoice(Text=PAST_010_040) [#7]
DialogueNoVoice(Text=PAST_010_050) [#8]
DialogueNoVoice(Text=PAST_010_060) [#9]
DialogueNoVoice(Text=PAST_010_070) [#10]
DialogueNoVoice(Text=PAST_010_080) [#11]
DialogueNoVoice(Text=PAST_010_090) [#12]
RUN_SCRIPT CS_Comic_Exit [#52]
ClearVoiceEffect() [#1]
IF LoseSearch({bNegate=True}) [#48]
  THEN:
    StopBGM(FadeOutTime=0.5) [#23]
FadeIn(Duration=0.3) [#13]
IF ChallengeMode({bNegate=True}) [#49]
  THEN:
    MarkTipAcquired(ID=PaintingMemo02) [#15]
MarkPaintingSeen(PaintingID=ToiletPainting) [#14]
IF ChallengeMode({bNegate=True}) AND EndingAchieved({EndingID=7,bNegate=True}) [#46]
  THEN:
    ShowTutorial(Title=SYS_DIALOGUE_FEMMEART_02_TITLE,Text=SYS_DIALOGUE_FEMMEART_02_TEXT) [#21]
```

### CS_Search_KeyItem_Gold (root 5, exports 6, top-level non-comment 1, nodes 1, tree sha256 `99122ac5cf0860d2e89d29d1bc77252725355ad982e79ee1bc68d992254623cc`)

```text
ShowItemGet(Title=SYS_00KEY_02_00,Text=SYS_00KEY_02_01,Image=T_KEY_I_01_GoldKey) [#0]
```

### CS_Search_KeyItem_Silver (root 5, exports 6, top-level non-comment 1, nodes 1, tree sha256 `cd97702e84d85de0c5e8dd0958516058fa48fe755b7624e5e7c959261f4d6629`)

```text
ShowItemGet(Title=SYS_00KEY_01_00,Text=SYS_00KEY_01_01,Image=T_KEY_I_00_SilverKey) [#0]
```

### CS_Search_KeyItem_GoddessFragment (root 6, exports 7, top-level non-comment 1, nodes 1, tree sha256 `25158140fd4a4298bb1b0d67e44fffa62585997b0a20909cdd669383d45d095a`)

```text
ShowItemGet(Title=SYS_00KEY_03_00,Text=SYS_00KEY_03_01,Image=T_KEY_I_02_GoddessKey) [#0]
```

### CS_Search_FamRoomDocuments (root 9, exports 10, top-level non-comment 2, nodes 3, tree sha256 `899ae204540321baca44b1e935f18e06739b6f47d36bd8353796c8a6e8cfd02a`)

```text
WaitChoice(Choices=(SYS_BAR_FAMROOM_DOCUMENTS_READ,SYS_BAR_FAMROOM_DOCUMENTS_CANCEL),Widget=WB_ChoiseSimple_C) [#0]
IF ResultIndex() [#6]
  THEN:
    RUN_SCRIPT CS_EVENT_END07_00 [#7]
```

### CS_Search_FamRoomMemo (root 5, exports 6, top-level non-comment 1, nodes 1, tree sha256 `01bdf6950cd432b4c4e9e10623dfeb173dd3f059f515c4c5d4e892d3d40d14d7`)

```text
ShowTutorial(Title=SYS_MEMO_130_TITLE,Text=SYS_MEMO_130_TEXT) [#0]
```

### CS_Search_DoorToToilet (root 4, exports 5, top-level non-comment 1, nodes 1, tree sha256 `c9df7af71d0eb45cfbadc61e62325ecf08f109d1c5a27b6336bff8714b014319`)

```text
ShowBlackBelt(Text=SYS_BAR_TOILET_DOOR) [#0]
```

### CS_Search_InteractSoul (root 8, exports 9, top-level non-comment 3, nodes 3, tree sha256 `51ad83cb8ab883f1fc1ed741398f45e531d98c0238445f297bfe0de06555bbda`)

```text
ChoiceDialogue(Voice=TextType_SOUL) [#0]
CallFunction(FunctionName=ShowDialogueForSearch) [#1]
CallFunction(FunctionName=ShowChoiseWidget) [#2]
```

### CS_Search_AcquireSoul (root 24, exports 25, top-level non-comment 14, nodes 14, tree sha256 `bddd7a2c8e1442925b0a52a66e57f513884919e163938bddc86504405dfe5c12`)

```text
CallFunction(FunctionName=HideDialogueForSearch) [#10]
Dialogue() [#1]
PlaySE(Sound=Soul_Confess) [#5]
PlaySkillMovie(Movie=T_PLAYER_PRAY_SOUL_A) [#8]
CallFunction(FunctionName=HideSoul) [#11]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=1,AutoRemove=False) [#3]
AcceptDialogue(Voice=TextType_SOUL) [#0]
Dialogue() [#2]
PlayPlayerAnim(Anim=T2DArray_Player_Drink,MaxFrame=35) [#4]
WAIT 0.22 [#22]
PlaySE(Sound=Drinking) [#6]
WAIT 1.5 [#23]
PlaySE(Sound=Soul_Gain) [#7]
ShowSoulResult() [#9]
```

### CS_Search_Rabbit (root 25, exports 26, top-level non-comment 10, nodes 14, tree sha256 `6ef0373cbcde55363294ef7d626fedf129f2c8ce87f715fe7d13b67f81d9e2d2`)

```text
Achievement(AchievementId=TROPHY_32) [#0]
PlaySE(Sound=TrickCardVanish) [#2]
CallFunction(FunctionName=PlayVanish) [#8]
WAIT 0.7 [#22]
CallFunction(FunctionName=ShowCoinPanel) [#9]
WAIT 0.4 [#23]
AddCoin(Amount=50) [#1]
WAIT 1 [#24]
CallFunction(FunctionName=HideCoinPanel) [#10]
IF ChallengeMode({bNegate=True}) AND RabbitHasMemo() [#20]
  THEN:
    ShowBlackBelt(Text=SYS_BAR_DISCOVERYUSAGI) [#4]
    WAIT 2 [#21]
    PlaySE(Sound=Memo_Open) [#3]
    ShowRabbitMemo() [#5]
```

### CS_Search_Continue (root 19, exports 20, top-level non-comment 1, nodes 10, tree sha256 `616b620720d74b5841d69c5fe170c25092c40cc6af908a5177f6511cef7a3a9f`)

```text
IF CanResumeSearch() [#16]
  THEN:
    ResumeSearchMode() [#3]
    ShowMainGameHud(Widget=WB_MainGame_C,InitFunction=Initialize) [#5]
    HideBoard(Speed=10) [#1]
    IF FamInRoom() [#17]
      THEN:
        HideSubLevel(Level=LV_Sandbox_SearchMode_Fam) [#2]
    WAIT 1 [#18]
    FadeIn() [#0]
    ShowLevelRoundBanner() [#4]
  ELSE:
    StartMainGame() [#6]
```

### CS_Search_StartFromWin (root 2, exports 3, top-level non-comment 1, nodes 1, tree sha256 `a32dc940437bc8b9999cfc1b9a52eb1a18711ee9141f0c1b66d0e578520b62ff`)

```text
ResetDepthOfField(Duration=0.1) [#0]
```

### CS_Search_StartFromLose (root 28, exports 29, top-level non-comment 7, nodes 14, tree sha256 `6953f565741c1e7e88d2ae73d1800b4f96d303e54b8ffbcf8d7f921bd74f5024`)

```text
Dialogue() [#0]
WarpPlayer(Point=Lose) [#10]
ResetCameraOffset() [#5]
ResetDepthOfField(Duration=0) [#6]
IF SearchResumed({bNegate=True}) [#25]
  THEN:
    HideSubLevel(Level=LV_Sandbox_MainGame_Light_MainGame_Backup,MaxWaitSeconds=3) [#2]
    HideSubLevel(Level=LV_Sandbox_MainGame_Fog_MainGame,MaxWaitSeconds=3) [#3]
    ShowSubLevel(Level=LV_Sandbox_MainGame_Light_Search_Backup,MaxWaitSeconds=5) [#9]
    WAIT 0.3 [#27]
    PlaySequence(Sequence=LS_PukePlayer) [#4]
    ShowLevelUp() [#7]
ShowSubLevel(Level=LV_Sandbox_MainGame_Fog_Seach_Lose,MaxWaitSeconds=5) [#8]
IF SearchResumed({bNegate=True}) [#26]
  THEN:
    FadeIn(Duration=0.5) [#1]
```

### CS_EVENT_060_01 (root 32, exports 33, top-level non-comment 19, nodes 19, tree sha256 `271ac0cd28bcb2e29c4a30dbb59d270db01a4ed3f9466d0f89c21f2be7cd4a33`)

```text
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_15,Wait=False) [#9]
Dialogue(Text=EVE_060_010) [#0]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_04,Wait=False) [#10]
Dialogue(Text=EVE_060_020) [#1]
Dialogue() [#2]
FadeOut(Duration=0.2) [#6]
HideSubLevel(Level=LV_Sandbox_SearchMode_Fam) [#8]
SetKeyItemDisplayHidden() [#15]
SetCameraOffset(Location=(32,0,-16)) [#13]
PlaySearchFamAnim(Anim=DA_FamAnim_Drink_A_Key,Wait=False,HoldFirstFrame=1.2) [#12]
FadeIn(Duration=0.5,Wait=False) [#4]
WAIT 3.8 [#30]
FadeOut(Duration=0.2) [#7]
SetCameraOffset(Location=(90,-60,10)) [#14]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_04,Wait=False) [#11]
ShowSubLevel(Level=LV_Sandbox_SearchMode_Fam,Wait=False) [#16]
WAIT 0.2 [#31]
FadeIn(Duration=0.5,Wait=False) [#5]
Dialogue(Text=EVE_060_050) [#3]
```

### CS_EVENT_040_00 (root 61, exports 62, top-level non-comment 6, nodes 28, tree sha256 `a30192c0891adf950fa72200396d3a70c7351a040f314057aab4d05d8af28030`)

```text
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_02,Wait=False) [#10]
WAIT 0.2 [#57]
FadeIn(Duration=0.5,Wait=False) [#5]
Dialogue(Text=EVE_040_000) [#0]
IF BarDrinkUsed() [#52]
  THEN:
    WaitChoice(Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#20]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,BarDrink),Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#21]
SWITCH [#54]
  CASE ResultIndex() [#23]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_06,Wait=False) [#11]
    Dialogue(Text=EVE_040_010) [#1]
    SetBGMVolume(Volume=0,Duration=1) [#15]
    FadeOut() [#7]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_04,Wait=False) [#12]
    WAIT 0.5 [#55]
    Dialogue() [#2]
    ResetDepthOfField(Duration=0.1) [#13]
    SetCameraOffset() [#17]
    StartMainGame() [#19]
    SetBGMVolume(Duration=1) [#16]
  CASE ResultIndex({Value=2}) [#24]
    ResetDepthOfField(Duration=0.1) [#14]
    FadeOut(Duration=0.2) [#8]
    HideSearchFam() [#9]
    SetCameraOffset() [#18]
    WAIT 0.2 [#56]
    FadeIn(Duration=0.2,Wait=False) [#6]
    Dialogue() [#3]
  CASE ResultIndex({Value=3}) [#25]
    Dialogue() [#4]
    RUN_SCRIPT CS_Search_BarDrink [#53]
```

### CS_EVENT_070_00 (root 52, exports 53, top-level non-comment 6, nodes 29, tree sha256 `9b4dace78de6e7007de213114471993cf51babaa4b64f3e34badc7e313255522`)

```text
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#11]
WAIT 0.2 [#48]
FadeIn(Duration=0.5,Wait=False) [#6]
Dialogue(Text=EVE_060_000) [#0]
IF BarDrinkUsed() [#42]
  THEN:
    WaitChoice(Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#20]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,BarDrink),Choices=(SYS_05BTN_CHO_000,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#21]
SWITCH [#45]
  CASE ResultIndex() [#23]
    RUN_SCRIPT CS_EVENT_060_01 [#43]
    Dialogue(Text=EVE_070_000) [#1]
    Dialogue(Text=EVE_040_010) [#2]
    SetBGMVolume(Volume=0,Duration=1) [#15]
    FadeOut() [#8]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_04,Wait=False) [#12]
    WAIT 0.5 [#46]
    Dialogue() [#3]
    ResetDepthOfField(Duration=0.1) [#13]
    SetCameraOffset() [#17]
    StartMainGame() [#19]
    SetBGMVolume(Duration=1) [#16]
  CASE ResultIndex({Value=2}) [#24]
    ResetDepthOfField(Duration=0.1) [#14]
    FadeOut(Duration=0.2) [#9]
    HideSearchFam() [#10]
    SetCameraOffset() [#18]
    WAIT 0.2 [#47]
    FadeIn(Duration=0.2,Wait=False) [#7]
    Dialogue() [#4]
  CASE ResultIndex({Value=3}) [#25]
    Dialogue() [#5]
    RUN_SCRIPT CS_Search_BarDrink [#44]
```

### CS_EVENT_120_00 (root 242, exports 243, top-level non-comment 67, nodes 129, tree sha256 `6d7b73d0168b636a2125df73b911a36c417d555c416711704ef31e926e0fb8bd`)

```text
SWITCH [#212]
  CASE HasEscapeSpecialSoul() AND EndingReachedThisRun({EndingID=4,bNegate=True}) [#103]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#34]
  CASE HasEscapeSpecialSoul({bNegate=True}) AND EndingReachedThisRun({EndingID=3,bNegate=True}) [#104]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#35]
  CASE HasKey({KeyItemID=KEY_GODDESS_FRAGMENT}) [#105]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#36]
  CASE EndingAchieved({EndingID=3}) AND EndingReachedThisRun({EndingID=8,bNegate=True}) [#106]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#37]
  CASE <default> [#107]
    PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_03,Wait=False) [#38]
PlayBGM(Sound=bgm180) [#27]
WAIT 0.2 [#215]
FadeIn(Duration=0.5,Wait=False) [#22]
SWITCH [#206]
  CASE HasEscapeSpecialSoul() AND EndingReachedThisRun({EndingID=4,bNegate=True}) [#77]
    JUMP label=扉あり target=({Section=None,Index=26}) [#161]
  CASE HasEscapeSpecialSoul({bNegate=True}) AND EndingReachedThisRun({EndingID=3,bNegate=True}) [#78]
    JUMP label=扉あり target=({Section=None,Index=26}) [#162]
  CASE <default> [#79]
    JUMP label=扉なし target=({Section=None,Index=34}) [#163]
LABEL 扉あり [#190]
Dialogue(Text=EVE_120_000) [#0]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_06,Wait=False) [#28]
Dialogue(Text=EVE_120_010) [#1]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_09,Wait=False) [#29]
Dialogue(Text=EVE_120_020) [#2]
SWITCH [#213]
  CASE HasKey({KeyItemID=KEY_GODDESS_FRAGMENT}) [#108]
    JUMP label=並び_扉と地獄 target=({Section=None,Index=37}) [#187]
  CASE EndingAchieved({EndingID=3}) AND EndingReachedThisRun({EndingID=8,bNegate=True}) [#109]
    JUMP label=並び_扉と地獄 target=({Section=None,Index=37}) [#188]
  CASE <default> [#110]
    JUMP label=並び_扉 target=({Section=None,Index=41}) [#189]
LABEL 扉なし [#191]
SWITCH [#207]
  CASE HasKey({KeyItemID=KEY_GODDESS_FRAGMENT}) [#80]
    JUMP label=並び_地獄 target=({Section=None,Index=45}) [#164]
  CASE EndingAchieved({EndingID=3}) AND EndingReachedThisRun({EndingID=8,bNegate=True}) [#81]
    JUMP label=並び_地獄 target=({Section=None,Index=45}) [#165]
  CASE <default> [#82]
    JUMP label=並び_なし target=({Section=None,Index=51}) [#166]
LABEL 並び_扉と地獄 [#192]
IF BarDrinkUsed() [#154]
  THEN:
    WaitChoice(Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_DOOR,EVE_120_CHOICE_CLOSE,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#49]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,None,None,BarDrink),Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_DOOR,EVE_120_CHOICE_CLOSE,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#53]
SWITCH [#208]
  CASE ResultIndex() [#83]
    JUMP label=続きがしたい target=({Section=None,Index=96}) [#167]
  CASE ResultIndex({Value=2}) [#84]
    JUMP label=扉を開けたい target=({Section=None,Index=58}) [#168]
  CASE ResultIndex({Value=3}) [#85]
    JUMP label=地獄を閉じたい target=({Section=None,Index=66}) [#169]
  CASE ResultIndex({Value=4}) [#86]
    JUMP label=探索を続ける target=({Section=None,Index=78}) [#170]
  CASE ResultIndex({Value=5}) [#87]
    JUMP label=一杯つきあってよ target=({Section=None,Index=89}) [#171]
  CASE <default> [#88]
    JUMP label=終わり target=({Section=None,Index=108}) [#172]
LABEL 並び_扉 [#193]
IF BarDrinkUsed() [#153]
  THEN:
    WaitChoice(Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_DOOR,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#48]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,None,BarDrink),Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_DOOR,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#52]
SWITCH [#209]
  CASE ResultIndex() [#89]
    JUMP label=続きがしたい target=({Section=None,Index=96}) [#173]
  CASE ResultIndex({Value=2}) [#90]
    JUMP label=扉を開けたい target=({Section=None,Index=58}) [#174]
  CASE ResultIndex({Value=3}) [#91]
    JUMP label=探索を続ける target=({Section=None,Index=78}) [#175]
  CASE ResultIndex({Value=4}) [#92]
    JUMP label=一杯つきあってよ target=({Section=None,Index=89}) [#176]
  CASE <default> [#93]
    JUMP label=終わり target=({Section=None,Index=108}) [#177]
LABEL 並び_地獄 [#194]
Dialogue(Text=EVE_120_000) [#8]
IF BarDrinkUsed() [#155]
  THEN:
    WaitChoice(Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_CLOSE,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#50]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,None,BarDrink),Choices=(EVE_120_CHOICE_CONTINUE,EVE_120_CHOICE_CLOSE,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#54]
SWITCH [#210]
  CASE ResultIndex() [#94]
    JUMP label=続きがしたい target=({Section=None,Index=96}) [#178]
  CASE ResultIndex({Value=2}) [#95]
    JUMP label=地獄を閉じたい target=({Section=None,Index=66}) [#179]
  CASE ResultIndex({Value=3}) [#96]
    JUMP label=探索を続ける target=({Section=None,Index=78}) [#180]
  CASE ResultIndex({Value=4}) [#97]
    JUMP label=一杯つきあってよ target=({Section=None,Index=89}) [#181]
  CASE <default> [#98]
    JUMP label=終わり target=({Section=None,Index=108}) [#182]
LABEL 並び_なし [#195]
RANDOM [#202]
  WEIGHT [#216]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_000) [#11]
  WEIGHT [#217]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_010) [#12]
  WEIGHT [#218]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_020) [#13]
  WEIGHT [#219]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_030) [#14]
  WEIGHT [#220]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_040) [#15]
  WEIGHT [#221]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_050) [#16]
  WEIGHT [#222]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_060) [#17]
  WEIGHT [#223]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_070) [#18]
  WEIGHT [#224]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_080) [#19]
  WEIGHT [#225]
    Dialogue(Text=BAR_F_NEXTBATTLE_PHASE000_090) [#20]
IF BarDrinkUsed() [#156]
  THEN:
    WaitChoice(Choices=(EVE_120_CHOICE_CONTINUE,SYS_05BTN_CHO_010),Widget=WB_ChoiseSimple_C) [#51]
  ELSE:
    WaitChoiceWithHelp(Help=(None,None,BarDrink),Choices=(EVE_120_CHOICE_CONTINUE,SYS_05BTN_CHO_010,SYS_05BTN_CHO_020),Widget=WB_ChoiseSimple_C) [#55]
SWITCH [#211]
  CASE ResultIndex() [#99]
    JUMP label=続きがしたい target=({Section=None,Index=96}) [#183]
  CASE ResultIndex({Value=2}) [#100]
    JUMP label=探索を続ける target=({Section=None,Index=78}) [#184]
  CASE ResultIndex({Value=3}) [#101]
    JUMP label=一杯つきあってよ target=({Section=None,Index=89}) [#185]
  CASE <default> [#102]
    JUMP label=終わり target=({Section=None,Index=108}) [#186]
LABEL 扉を開けたい [#196]
StopBGM() [#44]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_11,Wait=False) [#30]
Dialogue(Text=EVE_120_040) [#9]
RUN_SCRIPT CS_EVENT_END02_00 [#203]
JUMP label=終わり target=({Section=None,Index=108}) [#157]
LABEL 地獄を閉じたい [#197]
StopBGM() [#45]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_15,Wait=False) [#31]
Dialogue(Text=EVE_120_050) [#10]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_10,Wait=False) [#32]
PlayBGM(Sound=bgm200) [#26]
Dialogue(Text=EVE_120_060) [#3]
RUN_SCRIPT CS_EVENT_200_00 [#204]
JUMP label=終わり target=({Section=None,Index=108}) [#158]
LABEL 探索を続ける [#198]
ResetDepthOfField(Duration=0.1) [#39]
FadeOut(Duration=0.2) [#23]
StopBGM() [#46]
HideSearchFam() [#25]
SetCameraOffset() [#41]
WAIT 0.2 [#214]
FadeIn(Duration=0.2,Wait=False) [#21]
Dialogue() [#4]
JUMP label=終わり target=({Section=None,Index=108}) [#159]
LABEL 一杯つきあってよ [#199]
Dialogue() [#5]
StopBGM() [#47]
RUN_SCRIPT CS_Search_BarDrink [#205]
JUMP label=終わり target=({Section=None,Index=108}) [#160]
LABEL 続きがしたい [#200]
PlayFamAnim(Anim=DA_FamAnim_STANDBY_A_TYPEA_03,Wait=False) [#33]
Dialogue(Text=EVE_120_030) [#6]
FadeOut(Duration=0.3) [#24]
Dialogue() [#7]
ResetDepthOfField(Duration=0.1) [#40]
SetCameraOffset() [#42]
StartMainGame() [#43]
LABEL 終わり [#201]
```

## Self checks

| Check | OK | Detail |
| --- | --- | --- |
| `decoded_inventory` | yes | assets=126, exports=6547, decode_mismatches=0, refs=6421 |
| `confirm_case_count` | yes | cases=5 |
| `confirm_demo_unreachable` | yes | case 0 = DemoBuild AND HasKey(KEY_GOLD) -> missing CS_EVENT_060_00, unreachable |
| `confirm_omitted_gamelevel` | yes | case 1 = HasKey(KEY_SILVER) AND GameLevel() omitted |
| `confirm_default_famtalk` | yes | default -> CS_Search_FamTalk_Normal |
| `fam_talk_branches` | yes | 5 main branches; each IF BarDrinkUsed() THEN WaitChoice() ELSE WaitChoiceWithHelp() |
| `fam_talk_choice_lists` | yes | choice counts THEN=[5,4,4,3,2], ELSE=[6,5,5,4,3] |
| `fam_talk_result_case_counts` | yes | result switch case counts [7,6,6,5,3] |
| `fam_talk_bgm_and_random` | yes | 5 BGM cases, 10 weighted dialogue lines |
| `fam_talk_advance_counts` | yes | AdvanceChallengeRounds props Count: [omitted,10,omitted,10] |
| `bar_drink_talk_cases` | yes | cases=12 refs=356 unique=200 |
| `bar_drink_talk_localized` | yes | all 200 unique BarDrinkTalk keys resolve to en/ja text in search_mode.json |
| `rabbit_addcoin` | yes | AddCoin nodes=1 Amount=50 |
| `rabbit_memo_gate` | yes | IF ChallengeMode(bNegate=True) AND RabbitHasMemo -> ShowBlackBelt + ShowRabbitMemo |
| `interact_soul_calls` | yes | calls=['ShowDialogueForSearch', 'ShowChoiseWidget'], ChoiceDialogue Voice={'asset': '/Game/Bacchus/Audio/SE/TextType_SOUL.TextType_SOUL'} |
| `base_text_count` | yes | single Base FText: CS_Search_BarDrink export 31 SetGlassLabel |
| `set_fam_in_room_counts` | yes | SetFamInRoom 5 (3 empty), SetPlayerInFamRoom 3 (2 empty) |
| `omitted_value_conditions` | yes | GameLevel empty=2, RemainLife empty=2, ChallengeBGMLevel empty=0 |
| `run_script_missing` | yes | missing targets=['CS_EVENT_060_00']; total_refs=153 |
| `localization_curated` | yes | 39 curated UI/event/item keys resolved (en+ja) |
| `u_matrix_complete` | yes | U01..U21 cross-check entries present |
| `exe_byte_checks` | yes | 24 byte checks + 20 pattern facts matched |

## Limitations

- EventScript exports provide string-table keys; localization strings come from analysis/gameplay/search_mode.json, not from the scripts themselves.
- CBS_Command_Comment exports carry no text in the decoded dump.
- exe_byte_checks are exact-byte evidence at fixed VAs for the shipping exe; they do not constitute full decompilation.
- CBS_Condition_ResultIndex ctor was not located/disassembled; omitted default 1 is inferred from ordered switch/menu usage and marked residual in U17.
- Challenge coin cost table values are not present in extracted level data; 400/800 coin prices come from localized choice labels and helper gate structure.
