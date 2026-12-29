# Main gameplay state machine (b05)

Status: **reconstruction complete from the original Windows UE5 shipping build**; evidence gaps and unobserved native/branch logic are called out explicitly as hypotheses.
Machine-readable companion: [`analysis/gameplay/state_machine.json`](../../analysis/gameplay/state_machine.json) (`schema: dgps4.gameplay.state_machine/1`).
Probe tool: [`tools/gameplay/state_probe/`](../../tools/gameplay/state_probe/README.md).

Clean-room note: every fact in this document was derived from the original game cache at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` (cooked Blueprint CDOs, Kismet bytecode, `.usmap` native shapes) and from committed clean-room inventories. No iOS-port repository, code, report, or asset was read, referenced, or used. No raw game assets are committed.

## 1. Evidence and method

`tools/gameplay/state_probe` is a .NET 10 / CUE4Parse 1.2.2.202612 probe that loads cooked packages from the shipping IoStore containers and emits **derived metadata only**: export/class names, typed CDO and default properties, widget-tree links, function parameters, and a reflection walk of Kismet bytecode (statement order, bytecode offsets, resolved calls, virtual calls, strings, name/object constants, jumps). It does not emit raw package payloads.

| Probe output (temp dir, not committed) | Scope | Assets | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| `b05_state_probe_k.json` | 22 state abilities + director/game modes/player controller/camera/helpers, with Kismet | 32/32 loaded, 0 errors | 2,740,085 | `113b7618e84a5d6da55006b86f8a8a927dc46c01bb6a99620cad0e989ed5e904` |
| `b05_flow_probe_k.json` | `Boot.umap`, `LV_Sandbox_MainGame.umap`, `WB_Title`, `WB_GameOver`, `WB_GameMenu`, with Kismet | 5/5 loaded, 0 errors | 1,316,769 | `93140482ef363fc7c2459bd4e9e91fa0c82b1250a1b289e68f4c097e05ef4038` |
| `b05_ui_probe.json` | 34 UI/audio/map packages, `--no-kismet` (properties, widget trees, CDOs) | 34/34 loaded, 0 errors | 2,647,667 | `fe8508bac5aec94ba703514dc8dce4f06007f1c4b4b75bd931367f0630d575d9` |
| `b05_boot_probe_k.json` | `Boot.umap` with Kismet | 1/1 loaded, 0 errors | 62,490 | `992e2c63c89c4f4b75802530c14ff98a6901f63fb05ad2fe4407ed36b5832e65` |
| `b05_data_probe.json` | 8 data/localization packages (`BCS_PlayerProgressSubsystem`, `BCS_SaveGame`, `BCS_MainGameRuleDataAsset`, `BCS_GameLevelDataAsset`, `BCS_FamSkillItemDataAsset`, `DA_LocalizeTextData_UI`, `DA_LocalizeTextData_System`, ...) | 8/8 loaded, 0 errors | 189,692 | `164563b5a914fab087d13689c88e36e009b3728fc1cf9a2299cfffbb47397630` |
| `b05_state_probe.json` | 32 state/system packages, `--no-kismet` (superseded by `_k` for Kismet analysis) | 32/32 loaded, 0 errors | 836,090 | `f4b17170ac5721741b590de30b108936ab5784e8165030bae2fe90496527862c` |

Reference conventions used in the JSON and below: `K[n] @offset` means Kismet statement index `n` at bytecode offset `offset` in the named function export (usually `ExecuteUbergraph_<Asset>`). Package directory `State/` is `/Game/Bacchus/Gameplay/MainGame/State/`; `State/ED/` holds the ending packages. Prior committed inventories reused: `analysis/gameplay/event_scripts.json` (217 assets / 126 scripts) and `analysis/iostore/packages.jsonl`.

### Native base class: `BCS_MainGameStateAbility`

Every one of the 22 states derives (directly or through Blueprint inheritance) from the native gameplay-ability base `BCS_MainGameStateAbility`. Its native function bodies are not in cooked assets, but its shape and use are confirmed from `.usmap` and every state CDO:

| Property | Type | Observed role |
| --- | --- | --- |
| `StateName` | Text | Localized Japanese state label shown in each CDO (e.g. `ゲーム開始:`). |
| `NextStateAbilityClass` | Class | Default successor for `TransitionToNextState` (set on 10 states). |
| `TransitionInputLockSeconds` | Float | Input lock duration across a transition. |
| `bBlocksGameMenu` | Bool | `true` on **DrawCard** and **Cheer** only — blocks `WB_GameMenu`. |
| `StatusCheckPhase` | Enum `EBCS_StatusCheckPhase` | `None=0`, `CardSelect=1` (SelectTrickCard), `GlassSelect=2` (SelectGlassPlayer), `HandCheck=3` (declared, not assigned in any state CDO). |
| `AchievementStatOnActivate` | Name | `BustPlayer=FAM_LOSE`, `BustBartender=FAM_WIN`. |
| `bEndsFamSkillOnBegin` | Bool | `true` on **DrawCard** only. |

Native methods observed at call sites: `TransitionToNextState`, `ShowHandCards`, `HideHandCards`, `GetDrinkerPlayer`, `GetDrinkerBartender`.
Activation helpers: `BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData` (on the caller's ASC) and `GiveAbilityAndActivateOnceOnDirector` (director ASC), followed by `K2_EndAbility`.

## 2. Macro flow (boot → title → play → game over → repeat)

```mermaid
flowchart TD
    BOOT["Boot.umap<br/>BP_GameMode_Boot / BP_PlayerController_Boot"] -->|"WB_Boot logo / lang-select async<br/>WB_Boot.OnFinishFadeOut → Show Title"| TITLE["WB_Title<br/>(New Game / Continue / Challenge / Settings / Exit)"]
    TITLE -->|"NewGame: confirm if save → WB_DifficultySelect<br/>StartNewGameWithDifficulty<br/>OpenLevel 'From=NewGame?'"| MAP["LV_Sandbox_MainGame.umap<br/>BP_GameMode_MainGame / BP_PlayerController_MainGame"]
    TITLE -->|"Continue: PrepareNormalContinueFromTitle<br/>OpenLevel 'From=Continue?'"| MAP
    TITLE -->|"Challenge: StartChallengeFromTitle<br/>GetChallengeStartMapOptions → OpenLevel(options)"| MAP
    TITLE -->|"Exit confirm → QuitGame"| QUIT(["kAppQuit / Quit"])
    BMAP["LevelScriptActor: ParseOption('From')"] -->|"From == NewGame<br/>RunScriptAsync(CS_EVENT_000_00)"| MAP
    MAP --> BMAP
    BMAP -->|"From == Continue<br/>RunScript(CS_Search_Continue)"| MAP
    BMAP -->|"else / fall-through<br/>BCS_MainGameSubsystem:StartGamePhase"| STARTGATE["StartGamePhase (native)<br/>GA_MainGameState_Start (hypothesized grant)"]
    STARTGATE --> LOOP["Main-game ability loop<br/>22 BCS_MainGameStateAbility states"]
    LOOP -->|"Cheer → Busted → BustPlayer, LP==0 (hyp.)"| GAMEOVER["GA_MainGameState_GameOver<br/>RunScriptAsync(CS_Battle_GameOver) + WB_GameOver"]
    LOOP -->|"Ending_01 / Ending_02 → WB_Ending_Kari<br/>AchieveEnding → To GameOver"| GAMEOVER
    GAMEOVER -->|"Retry: ResetProgressForNewGame<br/>GetRetryOpenLevelOptions → OpenLevel LV_Sandbox_MainGame"| MAP
    GAMEOVER -->|"Title: OpenLevel Boot 'From=Menu?'"| BOOT
    LOOP -.->|"BustPlayer LP branch / SearchMode"| SEARCH["BCS_SearchModeSubsystem<br/>sub-loop"]
    BOOT -.->|"K[12]/K[17] OpenLevel shortcut<br/>(condition hypothesized, likely dev)"| MAP
```

Confirmed macro anchors:

- `Boot.umap` creates `WB_Boot` and `WB_Title`; calls `BCS_AsyncAction_FirstLanguageSelect:ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000)` (K[27]), `WB_Boot.Play LogoMovie` (K[40]), `Show Title` (K[88]), and wires `WB_Boot.OnFinishFadeOut` → `Show Title`.
- `WB_Title` (337 ubergraph exprs) opens `T_PRERENDER_TITLE` with `MediaPlayer:OpenSourceLatent` (K[19]); runs `CS_Title_Continue` (K[25], K[105]); `Button_Continue` enabled iff `BCS_PlayerProgressSubsystem:DoesSaveDataExist` (K[277]); sets BGM `bgm010` (K[279]).
- New Game: `DoesSaveDataExist` (K[84]) → `OpenConfirmDialog(WB_Setting_Confirm_C, request "NewGame")` (K[86]) if save exists, else `OpenDifficultySelect(WB_DifficultySelect_C)` (K[88]); confirm `NewGame` → `OpenDifficultySelect` (K[299]); `OnDifficultySelected` → `StartNewGameWithDifficulty` (K[311]) → `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=NewGame?")` (K[61] @1935).
- Continue: `PrepareNormalContinueFromTitle` (K[144] @3968, after `GetGameInstanceSubsystem` K[143] @3938) → `OpenLevelBySoftObjectPtr(..., "From=Continue?")` (K[70] @2120); `PrepareChallengeContinueFromTitle`/choice dialog path for challenge saves (K[157] @4306 after K[156] @4276; `OpenChoiceDialog` K[170] @4695, `GetChallengeContinueLabel` K[168] @4572).
- Challenge: `StartChallengeFromTitle` (K[119]) → `GetChallengeStartMapOptions` (K[138]) → `OpenLevelBySoftObjectPtr(..., options)` (K[139] @3818).
- Exit: `CS_Title_Exit` RunScriptAsync (K[43] @1503); confirm request `Exit` → `KismetSystemLibrary:QuitGame` (K[79] @2306).
- `LV_Sandbox_MainGame.umap` LevelScriptActor (55 exprs) loops `DelayUntilNextTick` + `CBS_ScriptLibrary:IsAnyScriptRunning` (K[2] @15, K[4] @65, K[5] @86). `ParseOption("From")` (K[8] @122) switch: `From == NewGame` → `NotEqual_StriStri` K[9] @187 false → `JumpIfNot` K[10] @225 jumps to @369 → `RunScriptAsync(CS_EVENT_000_00)` (K[17] @467) with `OnStarted/OnCompleted/OnAborted/OnFailed` delegates bound (K[18]–K[28]); its **OnCompleted** handler (entry @1019 → K[38] @1038 `GetGameInstanceSubsystem`, K[39] @1068) sets `BCS_PlayerProgressSubsystem.bStartNewGame=false`. `From == Continue` → K[11] @239 false → `JumpIfNot` K[12] @278 jumps to @840 → `RunScript(CS_Search_Continue)` (K[31] @938). Else (neither/absent) fall-through → `GetWorldSubsystem(BCS_MainGameSubsystem)` (K[13] @292) + vcall `StartGamePhase` (K[14] @322) + Pop (K[15] @368). Separately, the `ReceiveBeginPlay` path (@1396 → Jump @1223) pushes flow 1346, calls `StartCameraFade` (K[48] @1254), creates `WB_SharedDialogue_C` (K[43] @1122) + `AddToPlayerScreen(0)` (K[44]), then `DelayUntilNextTick` (K[50] @1346); those widgets/camera calls are **not** part of the From fall-through.
- `BP_PlayerController_MainGame`: calls `StartGamePhase` at K[3] @45 and K[104] @2409 (after `BCS_SearchModeSubsystem:Start(true,false)` K[101] @2344), and `BCS_SearchModeSubsystem:Start(false,false)` at K[166] @3253. Directional/Interact input is broadcast through `GameplayMessageSubsystem:K2_BroadcastMessage` and `BCS_GlobalAbilitySystem:SendGameplayEventToAll` using `Bacchus.Input.Down/Up/Left/Right/Interact/Next` tags (K[14], K[17], K[20], K[54], K[65], K[76], K[87]).
- `BP_MainGameDirector` owns a `BCS_AbilitySystemComponent`; binds `BCS_MainGameSubsystem:OnEndGamePhase` → `OnEndMainGame`, clearing director ASC abilities at the end of a phase.

## 3. Main-game states (22)

All 22 CDOs were loaded from `b05_state_probe_k.json`. `name_en` is a descriptive gloss, **not** an official localization.

| # | State (asset, state dir) | `StateName` (ja) | Gloss | Tags / flags / notable CDO | Confirmed transition out |
| --- | --- | --- | --- | --- | --- |
| 1 | `Start` (State) | ゲーム開始: | Game start | Next=`PlayDrinkToBoard` | `PlayDrinkToBoard` (T01) |
| 2 | `PlayDrinkToBoard` (State) | 酒デッキを選択: | Choose drinks for board | `RerollCost=10`; tag `…State.PlayDrinkToBoard`; Next=`ShuffleDrinksOnBoard` | `ShuffleDrinksOnBoard` (T02) |
| 3 | `ShuffleDrinksOnBoard` (State) | 酒をシャッフル: | Shuffle drinks on board | Next=`SelectTrickCard` | `SelectTrickCard` (T03, on director) |
| 4 | `SelectTrickCard` (State) | トリックカード選択: | Select trick card | `StatusCheckPhase=CardSelect`; tag `…State.SelectTrickCard`; Next=`SelectGlassPlayer` | `SelectGlassPlayer` (T04) |
| 5 | `SelectGlassPlayer` (State) | グラス選択 PL: | Player selects glass | `StatusCheckPhase=GlassSelect`; tags `…State.PlayerSelectGlass`, `…Camera.Mode.Near` | `SelectGlassBartender` (T05), self (T06, hyp) |
| 6 | `SelectGlassBartender` (State) | グラス選択 BT: | Bartender/Fam selects glass | tag `…Camera.Mode.Near` | `SelectedGlassBoth` (T07), `SelectGlassPlayer` (T08, hyp) |
| 7 | `SelectedGlassBoth` (State) | 両グラス選択後: | After both glasses selected | tag `…Camera.Mode.Near`; Next=`DrawCard` | `DrawCard` (T09), `Cheer` (T10) |
| 8 | `DrawCard` (State) | ドローカード: | Draw card | `bBlocksGameMenu=true`; `bEndsFamSkillOnBegin=true`; Next=`SuggestChangeRules` | `SuggestChangeRules` (T11) |
| 9 | `SuggestChangeRules` (State) | Fam ルール提案: | Fam rule suggestion | `Fam Skill Data=DA_FamSkillItem_0001`; tag `…State.SuggestChangeRules`; Next=`PlayDrinkToBoard` | `PlayDrinkToBoard` (T12 fast, T13 main) |
| 10 | `ChoiseSkillItem` (State) | LvUp報酬選択: | Level-up reward selection | Next=`SuggestChangeRules` | `SuggestChangeRules` (T14) |
| 11 | `ReduceAlcohol` (State) | 酔い度減少: | Reduce drunkenness | Next=`PlayDrinkToBoard` | `PlayDrinkToBoard` (T15) |
| 12 | `CustomDeck` (State) | 酒デッキカスタム: | Customize drink deck | `RerollCost=10`; Next=`1stCheers` | `1stCheers` (T16) |
| 13 | `1stCheers` (State) | 最初の乾杯: | First cheers | `CurrentIndex=-1`; tag `…Camera.Mode.Near` | `SelectGlassBartender` (T17) |
| 14 | `CoinFlip` (State) | コインフリップ: | Coin flip | tag `…State.CoinFlip` | `SelectGlassPlayer` (T18), dynamic (T19, hyp) |
| 15 | `Cheer` (State) | 乾杯: | Toast / drink resolution | `bBlocksGameMenu=true`; `OnFinishCheer` delegate | `BustPlayer`/`BustBartender`/`BustBoth` via `Busted` (T20–T22) |
| 16 | `BustPlayer` (State) | 嘔吐 PL : | Player busts | `AchievementStatOnActivate=FAM_LOSE`; tag `…Camera.Mode.Near` | `GameOver` (T23), SearchMode sub-loop (T24), `ChoiseSkillItem` (T25) |
| 17 | `BustBartender` (State) | 嘔吐 BT : | Bartender/Fam busts | `AchievementStatOnActivate=FAM_WIN`; tag `…Camera.Mode.Near` | `ChoiseSkillItem` (T26) |
| 18 | `BustBoth` (State) | 嘔吐 両者: | Both bust (draw) | tag `…Camera.Mode.Near` | terminal `CS_Battle_Draw` (T27; no successor observed) |
| 19 | `GameOver` (State) | ゲームオーバー: | Game over | terminal | UI: `WB_GameOver` (Retry → LV, Title → Boot) |
| 20 | `Ending` (State/ED) | — | Ending base/template | `Ending ID=-1`; fn `GetDisplayText` | none observed |
| 21 | `Ending_01` (State/ED) | 敗北 (`Ending Name`) | Defeat ending | `Ending ID=1` | `WB_Ending_Kari` → `WB_GameOver` (T28) |
| 22 | `Ending_02` (State/ED) | 通常勝利 (`Ending Name`) | Normal victory ending | `Ending ID=2`; CDO-only (no functions) | UI path inherited/unobserved |

Key Kismet facts per state (full lists with offsets are in the JSON `states[]`):

- **Start** — ubergraph runs `CS_Battle_Start` (K[62] @1752), then `TransitionToNextState` (K[64] @1793). Functions: `Init`, `Init Drink Deck`, `Init UI`, `Run`, `Run By Event` (init creates `WB_MainGame`, sets round index/alcohol max, activates `GA_MainGame_UpdateDrunkEffect`, branches on `bIsEventScene`).
- **PlayDrinkToBoard** — scripts `CS_Battle_Bottle_Cancel` (K[58] @1825), `CS_Battle_Bottle_Confirm` (K[61] @1964), `CS_Battle_Bottle_Wait_Select` (K[106] @3263); `TransitionToNextState` K[203] @5991; block reads `BCS_MainGameSubsystem.bIsFinished1stCheer` (K[201] @5953) before `Board.ToFront` (K[199] @5887); `K2_EndAbility` K[25] @825.
- **ShuffleDrinksOnBoard** — sends `Bacchus.Event.Shuffle.End` (K[5] @130) and `Bacchus.Event.Shuffle.Start` (K[76] @2893); activates `SelectTrickCard` via `GiveAbilityAndActivateOnceOnDirector` (K[27] @1093); ends at K[22] @1004.
- **SelectTrickCard** — `CS_Battle_Trick_Wait_Select` (K[73] @2144), `CS_Battle_Trick_Select_End` (K[88] @2610, K[91] @2749), sends `Bacchus.Event.Skill.Movie.End` (K[224] @5709); `TransitionToNextState` K[155] @4002; `K2_EndAbility` K[162] @4097 / K[178] @4464.
- **SelectGlassPlayer** — `CS_Battle_Glass_Selected` (K[34] @1217), `CS_Battle_Glass_Wait_Select` (K[78] @2939); activates `GA_Fam_WaitPlayerAction_C` (K[101] @3440); sends `Bacchus.Event.Glass.Selected` (K[61] @2256); selection branches activate `SelectGlassBartender_C` (K[44] @1548) or self `SelectGlassPlayer_C` (K[48] @1773), each followed by `K2_EndAbility`.
- **SelectGlassBartender** — activates `GA_Fam_SelectGlass_C` (K[37] @1076); sends `Bacchus.Event.Glass.Selected.Fam` (K[28] @711); activates `SelectedGlassBoth_C` (K[57] @1995) or a dynamic class from `Temp_class_Variable` (K[53] @1722; only other state class constant in the function is `SelectGlassPlayer_C` at K[51]); ends at K[1] @10 / K[54] @1956.
- **SelectedGlassBoth** — waits `Bacchus.Event.Turn.End` (K[12] @219), re-sends `Turn.End` (K[26] @536), `TransitionToNextState` to `DrawCard` (K[27] @729), activates `Cheer` (K[103] @2961), has `After Cheer` (@2315), `Start Return Glass to Center` (@3041), `ToEnd` (@3031), timeline callbacks (@1558/@1975).
- **DrawCard** — draws/discards cards, checks `Array_IsNotEmpty(Skill Item Datas)` (K[134] @3988), `Finish` (K[137] @4058), `TransitionToNextState` (K[140] @4074), then `HideHandCards` (K[142] @4085) and `WB DrawCard`; CDO blocks game menu and ends Fam skill on begin.
- **SuggestChangeRules** — fast path `ResetFamRuleGauge` (K[9] @234) → `TransitionToNextState` (K[10] @266); main path plays Fam Idle (`PlayFamAnimaiton`, K[103] @2641), `SelectRandomFamSkillItem` (K[116] @3002), `CS_Battle_FamRule_CutIn` (K[64] @1740), `CS_Battle_FamRule_Suggest` (K[125] @3354), `AddCurrentTurn` (K[176] @4941), sends `CoolOff.Finish` (K[178] @5008), `TransitionToNextState` (K[113] @2961).
- **ChoiseSkillItem** — waits `Bacchus.Event.SkillItem.Hovered` (K[27] @715, bind K[31]) and `SkillItem.Selected` (K[132] @3332, bind K[136]); no `UnHovered` wait exists in this package (`UnHovered` is waited only by `BustBartender` K[100] @2840); sets player `TotalTP` when `TotalTP == 0` via `GetDrinkerPlayer`/`SetTotalTP`/`Start` (K[80]–K[85]); activates skill-card `ActiveSkills` (K[122]–K[123]); three `TransitionToNextState` sites (K[94] @2441 after `WaitDelay`, K[124] @3284, K[129] @3316).
- **ReduceAlcohol** — immediate `TransitionToNextState` at entry (K[1] @10); secondary flow waits, checks `bIsFinished1stCheer` (K[11] @225), calls `AddCurrentTurn` (K[15] @302) and sends `Bacchus.Event.CoolOff.Finish` (K[17] @369).
- **CustomDeck** — ubergraph only 6 statements: `SetupDrinkDeck` on `BCS_MainGameSubsystem` (K[2] @40), `TransitionToNextState` (K[3] @72).
- **1stCheers** — glass selection activates `SelectGlassBartender_C` (K[84] @2400) and ends (K[85] @2590, K[88] @2610 `K2_OnEndAbility`); CDO `CurrentIndex=-1`, cam Near; `Watch Input`.
- **CoinFlip** — sends `Bacchus.Event.CoinFlip.Finish` (K[69] @2182), activates `SelectGlassPlayer_C` (K[76] @2336) then ends (K[77] @2526); earlier K[11] @188 activates a class from `Temp_class_Variable` (ends K[12] @422); functions `Start CoinFlip`, `Result`, `Get Last Drinks`; object constants `WB_CoinFlip`, `WB_CoinFlipResult`.
- **Cheer** — `CS_Battle_Cheers` (K[217] @6248), `CS_Battle_Judge_Start` (K[337] @10199); applies drinks via `BCS_DrinkerStatusComponent:Drink`/`WouldBustOnDrink` (functions `Apply Drink Player`, `Apply Drink Bartender`, `IsFamDrinkStrong?`, `IsPlayerDrinkStrong?`); `Busted` function (31 exprs) uses `K2Node_Select` among `BustBoth_C`/`BustPlayer_C`/`BustBartender_C` from `IsBustedPlayer`/`IsBustedBartender` and calls `GiveAbilityAndActivateOnceWithEventData` (Busted K[12] @201); ubergraph calls `Busted` (K[103] @3082); sends `Glass.ReturnToDeck` (Busted K[25] @881 / K[489] @14115) and `Drank` (Busted K[27] @979 / K[491] @14213); `K2_EndAbility` K[462] @13543; `WB_MainGame_DrinkResult`, stop BGM.
- **BustPlayer** — `Bust` entry (ubergraph K[139] @3704): `GetLP` (K[140] @3734) + `EqualEqual_IntInt` (K[141] @3784) + branch (K[142] @3818); GameOver activation at K[36] @633 (and K[9] @100 in callback entry); alternative branch calls `BCS_SearchModeSubsystem:Start` (K[145] @3867) and jumps to `K2_EndAbility` (K[78] @1988). `K2_ActivateAbility` entry (@863 → K[43]): `GetLP` + equality check (K[44]–K[46]), `RunScriptAsync(CS_EVENT_020_00)` (K[48] @1089), `RunScriptAsync(CS_Battle_Lose)` (K[65] @1615), glass restart loop, `SendGameplayEventToAll(Turn.End)` (K[108] @2857), `GiveAbilityAndActivateOnceWithEventData(ChoiseSkillItem_C)` (K[110] @3070), `K2_EndAbility` (K[111] @3260). Functions `Bust`, `Result`, `Start CoinFlip`.
- **BustBartender** — entry points `K2_ActivateAbility` (@6087 → K[221], `GetWorldSubsystem` + vcall `Start` K[223] @6153) and `Bust` (@6909 → K[256], `RandomBool` + re-entry); sends `Turn.End` (K[28] @875), activates `ChoiseSkillItem_C` (K[30] @1088), ends (K[31] @1278); async script K[155] @4546; reward logic includes `CS_EVENT_010_00`, `CS_Battle_Win`, `CalcVictoryCoinReward`, `AddCoin`, `MarkFamWon`, `WB_CoinFlip`, `WB_Ending_Kari`, `WB_Choise`, `CurveFloat_WinItemDrop`; waits `SkillItem.Hovered/UnHovered/Selected`; 14 named functions for coin/reward item flow.
- **BustBoth** — `RunScriptAsync(CS_Battle_Draw)` (K[4] @127), `K2_EndAbility` K[1] @10; no successor activation or `TransitionToNextState` in package.
- **GameOver** — `RunScriptAsync(CS_Battle_GameOver)` (K[2] @108), creates `WB_GameOver_C` and `AddToPlayerScreen`; no `TransitionToNextState`.
- **Ending** (`State/ED`) — `Ending ID=-1`; `GetDisplayText` only; template/base.
- **Ending_01** (`State/ED`) — `Ending ID=1`, `Ending Name=敗北`; `K2_ActivateAbility` → ubergraph (11 exprs): `Create(WB_Ending_Kari_C)`, `SetIntPropertyByName("Ending ID")`, `SetTextPropertyByName("Message")`, `AddToPlayerScreen`, super `K2_ActivateAbility`. `WB_Ending_Kari` (33 exprs): creates `WB_GameOver_C` + `AddToPlayerScreen`, `RunScript(CS_Battle_GameOver)`, formats `Ending ID {ID}` via `KismetTextLibrary:Format` (stringtable id `A277EB524F4944BE08AEC28EB59328A1`), Delay, `BCS_PlayerProgressSubsystem:AchieveEnding`, vcall `To GameOver`.
- **Ending_02** (`State/ED`) — `Ending ID=2`, `Ending Name=通常勝利`; package has 2 exports and no functions (CDO-only variant).

## 4. Transitions

Confidence labels: **C** = confirmed (call/transition present in Kismet and condition/target resolved or default), **C/h** = call confirmed but branch condition/order or constant still hypothesized, **H** = hypothesized link. Full trigger/condition/evidence text is in `analysis/gameplay/state_machine.json` → `transitions[]`.

### 4.1 Main-game transitions (29)

| ID | From → To | Trigger / mechanism | Key evidence | Conf. |
| --- | --- | --- | --- | --- |
| T01 | Start → PlayDrinkToBoard | init/CS_Battle_Start done; `TransitionToNextState` | Start K[62] @1752, K[64] @1793; NextState CDO | C |
| T02 | PlayDrinkToBoard → ShuffleDrinksOnBoard | bottle accepted; `TransitionToNextState` | PlayDrinkToBoard K[203] @5991; NextState CDO | C |
| T03 | ShuffleDrinksOnBoard → SelectTrickCard | shuffle done; `GiveAbilityAndActivateOnceOnDirector` | Shuffle K[27] @1093; end K[22] @1004 | C |
| T04 | SelectTrickCard → SelectGlassPlayer | trick selection ends; `TransitionToNextState` | SelectTrickCard K[155] @4002; NextState CDO | C |
| T05 | SelectGlassPlayer → SelectGlassBartender | player glass selected; `GiveAbilityAndActivateOnceWithEventData` | SelectGlassPlayer K[44] @1548, end K[45] @1738 | C |
| T06 | SelectGlassPlayer → SelectGlassPlayer | repeat/alternate player selection (predicate undecoded) | K[48] @1773, end K[49] @1963 | H |
| T07 | SelectGlassBartender → SelectedGlassBoth | both selected (`IsSelectedByPlayerAndBartender`) | SelectGlassBartender K[57] @1995 | C |
| T08 | SelectGlassBartender → SelectGlassPlayer | dynamic class at K[53] (Temp_class_Variable) | K[53] @1722, end K[54] @1956; class const at K[51] `SelectGlassPlayer_C` | H |
| T09 | SelectedGlassBoth → DrawCard | Turn.End handled; `TransitionToNextState` | K[12] @219 wait, K[26] @536 send, K[27] @729 transition | C |
| T10 | SelectedGlassBoth → Cheer | glass-to-center/cheer branch; `GiveAbilityAndActivateOnceWithEventData` | K[103] @2961; branch condition undecoded | C/h |
| T11 | DrawCard → SuggestChangeRules | draw loop done/Finish; `TransitionToNextState` | DrawCard K[140] @4074; K[134]/K[137]/K[142] | C |
| T12 | SuggestChangeRules → PlayDrinkToBoard (fast) | gauge reset path; `TransitionToNextState` | K[9] @234 ResetFamRuleGauge, K[10] @266 | C |
| T13 | SuggestChangeRules → PlayDrinkToBoard (main) | Fam rule cut-in/suggest done; `TransitionToNextState` | K[103] @2641 Idle, K[113] @2961, K[64]/K[125], K[178] @5008 CoolOff.Finish | C |
| T14 | ChoiseSkillItem → SuggestChangeRules | reward selected / WaitDelay / loop exit; `TransitionToNextState` | K[94] @2441, K[124] @3284, K[129] @3316 | C |
| T15 | ReduceAlcohol → PlayDrinkToBoard | entry; `TransitionToNextState` | K[1] @10; CoolOff K[17] @369 | C |
| T16 | CustomDeck → 1stCheers | SetupDrinkDeck then transition | K[2] @40, K[3] @72; NextState CDO | C |
| T17 | 1stCheers → SelectGlassBartender | glass select; `GiveAbilityAndActivateOnceWithEventData` | K[84] @2400, end K[85] @2590 | C |
| T18 | CoinFlip → SelectGlassPlayer | CoinFlip.Finish then activate | K[69] @2182, K[76] @2336, end K[77] @2526 | C |
| T19 | CoinFlip → SelectGlassBartender (dynamic) | class from Temp_class_Variable | K[11] @188, end K[12] @422 | H |
| T20 | Cheer → BustPlayer | Busted: player only busted | Busted K[12] @201; K2Node_Select; ubergraph K[103] @3082 | C |
| T21 | Cheer → BustBartender | Busted: bartender only busted | same `Busted` selector | C |
| T22 | Cheer → BustBoth | Busted: both busted | same `Busted` selector | C |
| T23 | BustPlayer → GameOver | LP exhausted branch; `GiveAbilityAndActivateOnceWithEventData` | Bust entry K[139]–K[143]; GameOver call K[36] @633 and K[9] @100 | C/h |
| T24 | BustPlayer → SearchMode sub-loop | other LP branch; `BCS_SearchModeSubsystem:Start` + end | K[144] @3837, K[145] @3867, K[146]→1988, K[78] | C/h |
| T25 | BustPlayer → ChoiseSkillItem | after Turn.End; `GiveAbilityAndActivateOnceWithEventData` | K[108] @2857, K[110] @3070, end K[111] @3260 | C/h |
| T26 | BustBartender → ChoiseSkillItem | Turn.End then activate | K[28] @875, K[30] @1088, end K[31] @1278 | C |
| T27 | BustBoth → terminal (CS_Battle_Draw) | draw script async + end; no successor observed | K[4] @127, K[1] @10 | C/h |
| T28 | Ending_01 → WB_GameOver (UI) | AchieveEnding then To GameOver | WB_Ending_Kari 33 exprs | C |
| T29 | Ending trigger (unobserved) → Ending_01/02 | Ending ID 1/2 selection | CDO IDs; no external class reference found | H |

### 4.2 Macro/global transitions (13)

| ID | From → To | Trigger / mechanism | Key evidence | Conf. |
| --- | --- | --- | --- | --- |
| G01 | Boot → Title | BeginPlay creates WB_Boot/WB_Title; language select; logo; OnFinishFadeOut → Show Title | Boot K[27], K[40], K[88] | C |
| G02 | Title → LV_Sandbox_MainGame (New Game) | save check → confirm/difficulty → StartNewGameWithDifficulty → OpenLevel `"From=NewGame?"` | WB_Title K[84]–K[88], K[311] @8215, K[61] @1935 | C |
| G03 | Title → LV_Sandbox_MainGame (Continue) | PrepareNormalContinueFromTitle → OpenLevel `"From=Continue?"` | WB_Title K[143] @3938, K[144] @3968, K[70] @2120; challenge K[156] @4276, K[157] @4306, K[170] @4695 | C |
| G04 | Title → LV_Sandbox_MainGame (Challenge) | StartChallengeFromTitle → GetChallengeStartMapOptions → OpenLevel(options) | WB_Title K[119], K[138], K[139] @3818 | C |
| G05 | Title → Quit | Exit confirm → QuitGame | WB_Title K[43], K[249], K[301]/K[303], K[79] @2306 | C |
| G06 | LV_Sandbox_MainGame → CS_EVENT_000_00 | `From == NewGame` → RunScriptAsync; OnCompleted handler clears `bStartNewGame=false` (K[39] @1068) | LV K[9] @187, K[10] @225 → @369, K[17] @467, K[37]–K[39]; BeginPlay path K[43]/K[48] separate | C |
| G07 | LV_Sandbox_MainGame → CS_Search_Continue | `From == Continue` → RunScript | LV K[11] @239, K[12] @278 → @840, K[31] @938 | C |
| G08 | LV_Sandbox_MainGame → StartGamePhase | other/absent From fall-through → GetWorldSubsystem + vcall StartGamePhase (no bStartNewGame/dialogue/camera fade here; those are G06 OnCompleted / BeginPlay) | LV K[10] @225 → 369, K[12] @278 → 840, K[13] @292, K[14] @322, K[15] @368 | C |
| G09 | StartGamePhase (native) → GA_MainGameState_Start | native grant/activate; no Blueprint reference found | PC K[3]/K[104], LV K[13]; negative class-reference scan | H |
| G10 | WB_GameOver → LV_Sandbox_MainGame (Retry) | ResetProgressForNewGame → AsyncSaveData → GetRetryOpenLevelOptions → OpenLevel | WB_GameOver K[40] @1252, K[42], K[46], K[47] @1494 | C |
| G11 | WB_GameOver → Boot (Title) | OpenLevel `"/Game/Bacchus/Maps/Boot.Boot"`, `"From=Menu?"` | WB_GameOver K[49] @1594; On Title/On Retry | C |
| G12 | Title button → WB_DifficultySelect / WB_Setting_Confirm | New Game pressed: save exists ? confirm : difficulty select | WB_Title K[84]–K[88], K[297]–K[299] | C |
| G13 | Boot → LV_Sandbox_MainGame (shortcut) | LoadAsset + OpenLevel(..., "") near InpActEvt_AnyKey/F/One/Two | Boot K[12], K[17] | H |

## 5. Event scripts and gameplay tags

Event scripts named directly by b05 Kismet (full role table in JSON `event_scripts.roles`; inventory in `analysis/gameplay/event_scripts.json`):

| Area | Scripts observed |
| --- | --- |
| Battle turn | `CS_Battle_Start`, `CS_Battle_Bottle_Wait_Select`, `_Confirm`, `_Cancel`, `CS_Battle_Trick_Wait_Select`, `CS_Battle_Trick_Select_End`, `CS_Battle_Glass_Wait_Select`, `CS_Battle_Glass_Selected`, `CS_Battle_Cheers`, `CS_Battle_Judge_Start` |
| Results | `CS_Battle_Lose`, `CS_Battle_Win`, `CS_Battle_Draw`, `CS_Battle_GameOver`, `CS_EVENT_010_00`, `CS_EVENT_020_00` |
| Fam rules / menu | `CS_Battle_FamRule_CutIn`, `CS_Battle_FamRule_Suggest`, `CS_Battle_Pose` (WB_GameMenu) |
| Map entry | `CS_EVENT_000_00` (NewGame), `CS_Search_Continue` (Continue) |
| Title | `CS_Title_NewGame`, `CS_Title_Continue`, `CS_Title_Exit`, `CS_Title_Settings` |

Tags confirmed from Kismet `EX_NameConst` operands of `SendGameplayEventToAll`/`WaitGameplayEvent`:

| Tag | Direction / send site | Waiter / notes |
| --- | --- | --- |
| `Bacchus.Event.Shuffle.End` | Send: ShuffleDrinksOnBoard K[5] @130 | — |
| `Bacchus.Event.Shuffle.Start` | Send: ShuffleDrinksOnBoard K[76] @2893 | — |
| `Bacchus.Event.Skill.Movie.End` | Send: SelectTrickCard K[224] @5709 | — |
| `Bacchus.Event.Glass.Selected` | Send: SelectGlassPlayer K[61] @2256 | — |
| `Bacchus.Event.Glass.Selected.Fam` | Send: SelectGlassBartender K[28] @711 | — |
| `Bacchus.Event.Turn.End` | Send: SelectedGlassBoth K[26] @536, BustBartender K[28] @875, BustPlayer K[108] @2857 | Wait: SelectedGlassBoth K[12] @219 |
| `Bacchus.Event.Drank` | Send: Cheer Busted K[27] @979, ubergraph K[491] @14213 | — |
| `Bacchus.Event.Glass.ReturnToDeck` | Send: Cheer Busted K[25] @881, ubergraph K[489] @14115 | — |
| `Bacchus.Event.CoinFlip.Finish` | Send: CoinFlip K[69] @2182 | — |
| `Bacchus.Event.CoolOff.Finish` | Send: SuggestChangeRules K[178] @5008, ReduceAlcohol K[17] @369 | — |
| `Bacchus.Event.SkillItem.Hovered` | UI | Wait: ChoiseSkillItem K[27] @715; BustBartender K[228] @6188 |
| `Bacchus.Event.SkillItem.UnHovered` | UI | Wait: BustBartender K[100] @2840 only (no UnHovered wait in ChoiseSkillItem) |
| `Bacchus.Event.SkillItem.Selected` | UI | Wait: ChoiseSkillItem K[132] @3332; BustBartender K[283] @7332 |

State activation tags: `Bacchus.MainGame.State.PlayDrinkToBoard`, `…SelectTrickCard`, `…SuggestChangeRules`, `…PlayerSelectGlass`, `…CoinFlip`, `Bacchus.MainGame.Camera.Mode.Near`. Anim tag: `Bacchus.Anim.Fam.MainGame.Idle` (SuggestChangeRules K[103]). Input broadcasts in `BP_PlayerController_MainGame`: `Bacchus.Input.Down` (K[14] @321), `Next` (SendGameplayEventToAll K[17] @420; Broadcast K[20] @663), `Up` (K[54] @1169), `Right` (K[65] @1467), `Left` (K[76] @1765), `Interact` (K[87] @2063).

## 6. Flows and turn-loop interpretation

### 6.1 Confirmed setup/turn chain (from state Kismet)

```mermaid
stateDiagram-v2
    [*] --> Start: native StartGamePhase (H)
    Start --> PlayDrinkToBoard: T01 TransitionToNextState
    PlayDrinkToBoard --> ShuffleDrinksOnBoard: T02 TransitionToNextState
    ShuffleDrinksOnBoard --> SelectTrickCard: T03 activate on director
    SelectTrickCard --> SelectGlassPlayer: T04 TransitionToNextState
    SelectGlassPlayer --> SelectGlassBartender: T05 activate
    SelectGlassPlayer --> SelectGlassPlayer: T06 self (H)
    SelectGlassBartender --> SelectedGlassBoth: T07 both selected
    SelectGlassBartender --> SelectGlassPlayer: T08 dynamic (H)
    SelectedGlassBoth --> DrawCard: T09 Turn.End + TransitionToNextState
    SelectedGlassBoth --> Cheer: T10 activate (condition H)
    DrawCard --> SuggestChangeRules: T11 TransitionToNextState
    SuggestChangeRules --> PlayDrinkToBoard: T12/T13 TransitionToNextState
```

### 6.2 Confirmed result/resolution subgraph

```mermaid
stateDiagram-v2
    Cheer --> BustPlayer: T20 Busted (player only)
    Cheer --> BustBartender: T21 Busted (bartender only)
    Cheer --> BustBoth: T22 Busted (both)
    BustBartender --> ChoiseSkillItem: T26 Turn.End + activate
    ChoiseSkillItem --> SuggestChangeRules: T14 TransitionToNextState
    SuggestChangeRules --> PlayDrinkToBoard: T13 TransitionToNextState
    BustPlayer --> GameOver: T23 LP==0 (H constant)
    BustPlayer --> SearchMode: T24 SearchModeSubsystem:Start (H branch)
    BustPlayer --> ChoiseSkillItem: T25 Turn.End + activate (H ordering)
    BustBoth --> DrawTerminal: T27 CS_Battle_Draw (no successor observed)
    GameOver --> [*]: terminal ability; WB_GameOver owns Retry/Title
```

### 6.3 First-round / cool-off variants (no incoming Blueprint caller found)

- `CustomDeck → 1stCheers → SelectGlassBartender` (T16, T17): `CustomDeck` calls `SetupDrinkDeck` and transitions directly to `1stCheers`, which has `CurrentIndex=-1`, `Watch Input`, and activates `SelectGlassBartender` on glass select. Role hypothesis: pre-first-round deck customization and opening toast.
- `CoinFlip → SelectGlassPlayer` (T18) and dynamic class (T19, H): coin-flip presentation (`WB_CoinFlip`, `WB_CoinFlipResult`, functions `Start CoinFlip`, `Result`, `Get Last Drinks`) with `Bacchus.Event.CoinFlip.Finish`. Role hypothesis: decides who selects first (player vs Fam) on round start.
- `ReduceAlcohol → PlayDrinkToBoard` (T15): immediate transition; secondary flow calls `AddCurrentTurn` and sends `CoolOff.Finish` when `bIsFinished1stCheer`. Role hypothesis: between-turn sober-up/cool-off phase.

### 6.4 Unresolved ordering (must not be invented)

`SelectedGlassBoth` contains **both** the `TransitionToNextState → DrawCard` call (K[27] @729) and the `GiveAbilityAndActivateOnceWithEventData(Cheer_C)` call (K[103] @2961), spread across multiple callbacks (`EventReceived_...` @177, `After Cheer` @2315, `Start Return Glass to Center` @3041, `ToEnd` @3031, timeline/finish callbacks). Kismet in b05 establishes both links but **not** which branch runs on which turn or their order; likewise the state that first activates `CoinFlip`, `CustomDeck`, `1stCheers` or `ReduceAlcohol` was not found in the 32 probed packages, and nothing observed resumes play after `BustBoth`'s `CS_Battle_Draw`. See Q3.

## 7. Data, save and subsystem anchors

- `BCS_GamePhaseSubsystem` (native WorldSubsystem): `OnStartGamePhase`, `OnEndGamePhase`, `bIsGamePhase`.
- `BCS_MainGameSubsystem : BCS_GamePhaseSubsystem` (52 props): `MainGameDirector`, `Player`, `Bartender`, `CurrentPhase`, `DrinkDeck`, `GlassPlacementHandler`, `Board`, `MainGameRule`, `CurrentTurn`, `bIsFinished1stCheer`, `bIsReverseGlassSelect`, `bIsEventScene`, `bLevelAdvancedOnThisStart`, `FamRuleGauge`, `CurrentFamSkill`, `PendingNextFamSkill`; methods called by Blueprints include `StartGamePhase`, `SetupDrinkDeck`, `ResetFamRuleGauge`, `AddCurrentTurn`, `SelectRandomFamSkillItem`, `IsFamRuleGaugeFull`, `PayFamRuleChangeCost`.
- `BCS_SearchModeSubsystem` (14 props): `bIsWon`, `MaxSearchCount`, `CurrentCanSearchCount`, `InteractObjects`, `bIsEventScene`; `Start` called by PlayerController and BustPlayer.
- `BCS_PlayerProgressSubsystem : GameInstanceSubsystem` (57 props): `DoesSaveDataExist`, `AsyncSaveData`, `DeleteSaveData`, `StartNewGameWithDifficulty`, `PrepareNormalContinueFromTitle`, `StartChallengeFromTitle`, `GetChallengeStartMapOptions`, `GetChallengeContinueLabel`, `PrepareChallengeContinueFromTitle`, `MarkChallengeSeen`, `IsChallengeUnlocked`, `IsChallengeNew`, `ResetProgressForNewGame`, `GetLP`, `AddCoin`, `MarkFamWon`, `GetRunAlcoholConsumed`, `AddBattleXP`, `GetLevelUpParamDiff`, `SetCurrentRoundIndex`, `AchieveEnding`.
- `BCS_SaveGame`: `SaveDataVersion`, `ClearRoundIndex`, `GameLevel`, `LevelWinCount`, `UnlockedDrinkIDs`, `CurrentSkillItemIDs`, `AchievedEndingIDs`, `EndingIDsReachedThisRun`, `Difficulty` (`EBCS_Difficulty`: Normal=0, Hard=1), `SearchState` (`BCS_SearchSaveState`), `LP`, `Coins`, `PlayerLevel`.
- `BCS_MainGameRuleDataAsset` (51 props): `InitialCoins`, `MaxCoins`, `InitialAlcoholMax`, `InitialUnlockedDrinks`, `GameLevelDatas`, `FinalLevelClearedScript`, `PlayerLevelDataTable`, `InitialCurrentSkillItemCount`, `OneNightEndingCount`, `EscapeSpecialSouls`, `SelfDestructTrick`, `FamRuleGaugeMax`, `ChallengeUnlockEndingID`, `TripDeathEndingID`.
- `BCS_GameLevelDataAsset` (19 props): `LevelIndex`, `Rounds`, `AdvanceCondition {bEnabled, bRequireScriptApproval, RequiredKeyItems, RequiredLevelWinCount}`, `SoulSpotCandidates`, `FamSkillItems`.
- Localization observed: `DA_LocalizeTextData_UI` (15 languages, 172 items) has `SYS_05BTN_TTL_000` = ja「ニューゲーム」/ en "New Game", plus `SYS_05BTN_TTL_000/005/010/020/030/040/050/060/061/062/063/070/071/080/081` and more. `SYS_05BTN_END_000` is referenced by `WB_GameOver` (K[97]) but **not present** in the probed 8 data assets (Q6). `DA_LocalizeTextData_System` (15 languages, 33 rows) contains `SYS_VERSION_000`="Ver.1.0.2", `SYS_NEWGAME_000`, `SYS_CONTINUE_000/010/020`, `SYS_EXIT_000/010/020`, `SYS_POSE_*`, `EPILOGUE_*`, `SYS_COPYRIGHT`.
- `WB_GameOver` (149 exprs): Show/Delay; loops `GetPlayerLevel`/`GetLevelParams` (K[9]–K[21]), `GetRunAlcoholConsumed`/`AddBattleXP` (K[23]–K[24]), gauges (`WB_GameOver_Gauge` K[26]–K[30]), `AsyncSaveData` (K[32]); Retry path K[40] @1252, K[42] @1324, K[46] @1466, K[47] @1494; Title path K[49] @1594; creates `WB_Choise_C` (K[96]), texts `SYS_05BTN_END_000` (K[97]) / `ResolveRetryButtonText(SYS_05BTN_TTL_000)` (K[99]–K[100]), `UseMoney` bool (K[102]); delegates `OnPressedLeftFast`/`OnPressedRightFast` → functions `On Title`/`On Retry`.
- `WB_GameMenu`: ubergraph 9 exprs → `RunGameMenuScript(CS_Battle_Pose)`, `PlayManagedSE` `OpenMenu`; widgets `WB_GameMenu_QuitDialogue`, `WB_TrickList`; full quit-to-title flow untraced (Q6). Blocked during `DrawCard`/`Cheer` by `bBlocksGameMenu`.

## 8. Confidence, hypotheses and open questions

Summary: 22/22 states with confirmed CDO + Kismet; 42 transitions recorded — 31 confirmed, 5 confirmed call with hypothesized condition/order (T10, T23, T24, T25, T27), 6 hypothesized (T06, T08, T19, T29, G09, G13). G08 is confirmed: `LV_Sandbox_MainGame` K[13] @292 + K[14] @322 is the only effect of the `From` fall-through; `StartCameraFade`/`WB_SharedDialogue` belong to the BeginPlay path, and `bStartNewGame=false` is set by `CS_EVENT_000_00`'s OnCompleted handler (K[39] @1068).

| ID | Open question | Why unresolved / next step |
| --- | --- | --- |
| Q1 | How does native `BCS_MainGameSubsystem::StartGamePhase` grant/activate `GA_MainGameState_Start` and start the first turn? | Native C++ body absent from cooked assets; no Blueprint references `Start` ability. Disassemble/trace shipping exe or native subsystem analysis. |
| Q2 | What triggers `Ending`/`Ending_01`/`Ending_02` and what behavior does CDO-only `Ending_02` inherit? | No external class reference found in 37 probed packages. Probe ending-related event scripts / `BCS_MainGameRuleDataAsset` consumers / more packages. |
| Q3 | Exact branch/order between `SelectedGlassBoth → Cheer` (K[103]) and `→ DrawCard` (K[27]); who enters `CoinFlip`/`CustomDeck`/`1stCheers`/`ReduceAlcohol`; what resumes after `BustBoth` draw? | Trace jump targets/`ComputedJump` entry points inside `SelectedGlassBoth`; probe `CS_Battle_*` scripts and remaining Blueprint classes. |
| Q4 | What constant is compared to `GetLP` in `BustPlayer` (assumed 0), and how do the Bust-entry `GameOver`/`SearchMode` branch, `K2_ActivateAbility`/`CS_EVENT_020_00`, and `Turn.End → ChoiseSkillItem` block relate? | Decode `EX_LetBool` stack operands at K[141] @3784 / K[45] @943 and jump targets 567/1462/3837. |
| Q5 | Which class do `SelectGlassBartender` K[53] and `CoinFlip` K[11] activate via `Temp_class_Variable`, and when? | Trace assignments to `Temp_class_Variable` and preceding branch predicates. |
| Q6 | Full `WB_GameMenu` quit-to-title flow and location of localization key `SYS_05BTN_END_000`? | Probe `WB_GameMenu_QuitDialogue`, `CS_Battle_Pose`, and all `DA_LocalizeTextData_*` packages. |
| Q7 | Condition for `Boot.umap` shortcut `LoadAsset`/`OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, "")` beside `InpActEvt_AnyKey/F/One/Two`? | Decode Boot ubergraph K[0..20] and key handler bindings. |
| Q8 | Exact in-script effects of `CS_*` scripts on properties/UI/state selection? | Use/extend b04 script tooling to dump `CBS_ScriptAsset` steps; b05 only extracted call sites and roles. |

## 9. Implementation checklist (mapped to clean-room runtime)

The existing core (`docs/architecture/core_loop.md`) provides `dg::core::State`, `StateMachine` (deferred `request_push/pop/replace/clear`, top-only update), `EventQueue`, `GameLoop`, and reserved event ids `kAppQuit=1`, `kMenuConfirm=10`, `kMenuCancel=11`, `kMenuPause=12`, `kGameplayFirst=1000`. Placeholder states (`src/core/placeholder_states.h`: boot/title/gameplay/pause) are intentionally replaceable behind that contract.

| ID | Target | Work item / basis |
| --- | --- | --- |
| I1 | Boot state | Replace placeholder Boot with real boot flow (logo/language-select/title handoff; optional video overlay state per d11). Basis: G01, Boot.umap. |
| I2 | Title state | Menu hub: NewGame (save-exists confirm → difficulty → `StartNewGameWithDifficulty`), Continue (normal/challenge choice), Challenge (`StartChallengeFromTitle`/`GetChallengeStartMapOptions`), Settings, Credits, Exit confirm → quit. Keep `kMenuConfirm/kMenuCancel/kAppQuit` semantics. Basis: flows.title, G02–G05, G12. |
| I3 | Map-entry/loading | Carry launch options (`From=NewGame?`, `From=Continue?`, challenge options); run clean-room equivalents of `CS_EVENT_000_00` (NewGame; clear `bStartNewGame` when it completes, mirroring OnCompleted K[39] @1068), `CS_Search_Continue` (Continue), or direct `StartGamePhase` (other/absent From); at map begin create the shared-dialogue widget and start the camera fade before the `IsAnyScriptRunning` gate. Basis: G06–G08, flows.map_entry. |
| I4 | MainGameSession/director | Session object mirroring `BCS_MainGameSubsystem` (director, player, bartender, phase, deck, glass handler, board, rule, turn, `bIsFinished1stCheer`, `bIsReverseGlassSelect`, `bIsEventScene`, `bLevelAdvancedOnThisStart`, Fam gauge/skill fields) and phase start entry. Basis: §7; Q1 for exact Start grant. |
| I5 | State base spec | Data fields: StateName, NextStateAbilityClass, TransitionInputLockSeconds, bBlocksGameMenu, StatusCheckPhase (None/CardSelect/GlassSelect/HandCheck), AchievementStatOnActivate, bEndsFamSkillOnBegin. Basis: `native_base`. |
| I6 | 22 state handlers | Implement all states from `states[]`/`transitions[]`. Confirmed links may be wired directly; T06/T08/T10/T19/T23–T25/T27/T29 and G09/G13 need explicit decision points until Q1–Q5/Q7 close. Use `request_replace` for sequential states and `request_push` for overlays (GameMenu/status-check/dialog/video). |
| I7 | Event ids ≥ `kGameplayFirst` (1000) | Assign ids for observed tags and inputs: Shuffle.Start/End, Skill.Movie.End, Glass.Selected, Glass.Selected.Fam, Glass.ReturnToDeck, Turn.End, Drank, CoinFlip.Finish, CoolOff.Finish, SkillItem.Hovered/UnHovered/Selected, Input.Next/Down/Up/Left/Right/Interact. `SendGameplayEventToAll` semantics = all active gameplay listeners observe the event. |
| I8 | Turn loop wiring | Setup chain `Start → PlayDrinkToBoard → ShuffleDrinksOnBoard → SelectTrickCard → SelectGlassPlayer → SelectGlassBartender → SelectedGlassBoth → DrawCard → SuggestChangeRules → PlayDrinkToBoard`; resolution chain `… → Cheer → Busted → bust states → ChoiseSkillItem/SuggestChangeRules/GameOver`. Resolve Q3 (Cheer vs DrawCard order; first-round/cool-off entry) before freezing loop order. |
| I9 | Result logic | `Busted` selector truth table; BustPlayer LP check → GameOver vs SearchMode/reward path; BustBartender → ChoiseSkillItem with coin/Fam-won reward; BustBoth → draw terminal (+ resume TBD). Basis: T20–T27, Q4. |
| I10 | GameOver/growth | Growth gauge (level params, run alcohol, AddBattleXP), AsyncSaveData, WB_Choise with `SYS_05BTN_END_000`/`ResolveRetryButtonText(SYS_05BTN_TTL_000)` and `UseMoney`; Retry → ResetProgressForNewGame + open LV_Sandbox_MainGame; Title → Boot (`From=Menu?`). Basis: flows.game_over, G10–G11. |
| I11 | Ending flow | Ending IDs 1 (敗北) / 2 (通常勝利), ending screen, `AchieveEnding`, then GameOver. Resolve Q2 trigger/selection first. Basis: T28–T29, flows.ending. |
| I12 | Pause/GameMenu overlay | Push overlay state; gated by active state's `bBlocksGameMenu` (DrawCard, Cheer); run `CS_Battle_Pose` equivalent; status-check overlays by `StatusCheckPhase`. Quit-to-title path pending Q6. |
| I13 | Input mapping (d07) | Logical actions → `Bacchus.Input.*` gameplay events and gameplay-message broadcasts; preserve top-state-only update and deferred transitions. Basis: BP_PlayerController_MainGame tags, core_loop.md integration table. |
| I14 | Persistence (d09) | Implement save/progress equivalent (`DoesSaveDataExist`, difficulty Normal=0/Hard=1, continue/challenge prep, `GetLP`, `AddCoin`, `MarkFamWon`, `GetRunAlcoholConsumed`, `AddBattleXP`, `ResetProgressForNewGame`, `AchieveEnding`, `AsyncSaveData`); dispatch blocking I/O off the update hot path. Basis: §7. |
| I15 | Localization | Use observed keys `SYS_05BTN_TTL_000`, `SYS_05BTN_TTL_081`, `SYS_VERSION_000` ("Ver.1.0.2"), `SYS_NEWGAME_000`, `SYS_CONTINUE_*`, `SYS_EXIT_*`, `SYS_POSE_*`, `EPILOGUE_*`, `SYS_COPYRIGHT`; resolve `SYS_05BTN_END_000` (Q6). `name_en` glosses here are not official strings. |
| I16 | Host tests | Deterministic tests for confirmed chain order, event order/Turn.End wait+forward, Busted selector truth table, LP-branch predicate once decoded, `bBlocksGameMenu` gating, GameOver Retry/Title navigation, save/continue flag, and validation of the 22-state/42-transition graph against `analysis/gameplay/state_machine.json`. |

## 10. Reproducing the probe evidence

```powershell
# Build (CUE4Parse 1.2.2.202612 restores from NuGet; requires .NET SDK 10 and the original game cache)
dotnet build tools\gameplay\state_probe\StateProbe.csproj -c Release

# Example: probe state packages with Kismet (list file is semicolon/newline separated Content-relative paths)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --out "$env:TEMP\state_probe_k.json" --assets "@$env:TEMP\b05_state_assets.txt"

# Example: UI/metadata-only probe, and native .usmap shape dump
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --out "$env:TEMP\ui_probe.json" --no-kismet --assets "@$env:TEMP\b05_ui_assets.txt"
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --dump-mappings "BCS_.*(State|MainGame|Phase|Progress|Save)"
```

See `tools/gameplay/state_probe/README.md` for options, output schema (`dgps4.state_probe/1`) and limitations (not a full decompiler: control-flow reconstruction, jump target matching and native function bodies are out of scope).
