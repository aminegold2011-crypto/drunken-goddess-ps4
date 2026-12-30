# Main gameplay state machine (b05/b16 evidence baseline; wave-5 p05 implementation)

**Wave-5 update (p05, agent-16; implemented in p15; T12/T13 folded by agent-23 helper from agent-36 Kismet decode + native `IsFamRuleGaugeFull` `0x144df2790`):** loop truth is `analysis/gameplay/bar_state_machine_recovered.json` (sha256 `4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa`, 22 states, 42 transitions = 40 confirmed (incl. T12/T13) + G13 confirmed_dev_path + T29 blocked_reclassified; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial; 46 vectors/870 checks). The runtime in `src/gameplay/main_game_session.{h,cpp}` now implements this recovered contract (see `docs/gameplay/session_controller.md`); `analysis/gameplay/state_machine.json` remains the legacy b05/b16 evidence baseline pinned by `main_game_session` evidence tests, and `analysis/gameplay/r15_full_round_trace.txt` remains the historical r15 reference trace. See `docs/gameplay/bar_state_machine_recovered.md`.

Status: **reconstruction complete from the original Windows UE5 shipping build; p05 resolved all loop truth needed for the runtime implementation — Q1, Q2, Q4, Q5, Q6, Q7, Q8 resolved, Q3 partial in the locked JSON.** Agent-52 subsequently resolved the two Q3/Q4/Q8 blockers in code/docs: the 3672-package scan found no external static activation caller for `CoinFlip`/`CustomDeck`/`1stCheers`/`ReduceAlcohol` (only the data-only `DA_LevelLook_L4.MosaicOffStates` soft-class reference), and `BCS_ChobiCommand_StartSearchMode` (`0x144d74b00`) maps `cmd+0x98 Win` to arg1 and `cmd+0x99 EventScene` to arg2. Remaining explicit blockers: `B-T29-BLUEPRINT-ENDING-TRIGGER` and `B-HELPER-SYMBOLS`. Evidence gaps and unobserved native/branch logic are called out explicitly. b16 resolution metadata in the JSON is stored in `transitions[].b16_resolution` / `b16_confidence`; legacy `confidence`/`trigger`/`condition`/`evidence` fields remain pinned by the evidence tests.
Machine-readable companion: [`analysis/gameplay/state_machine.json`](../../analysis/gameplay/state_machine.json) (`schema: dgps4.gameplay.state_machine/1`).
Probe tool: [`tools/gameplay/state_probe/`](../../tools/gameplay/state_probe/README.md).

Legacy b05/b16 provenance: facts in this document were derived from the original game cache at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` (cooked Blueprint CDOs, Kismet bytecode, `.usmap` native shapes) and from committed inventories (not a clean-room runtime); p05 re-derived 153 Kismet citations and 30 native anchors from a fresh 41-asset probe (original exe sha256 `9c657b78...`). No iOS-port repository, code, report, or asset was read, referenced, or used. No raw game assets are committed.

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
| `b16/b16_state_probe_k.json` | 12 b16 assets (SelectedGlassBoth, BustPlayer, CoinFlip, SelectGlassBartender, 1stCheers, CustomDeck, ReduceAlcohol, BustBoth, Ending, Ending_01, Ending_02, Start), with Kismet | 12/12 loaded, 0 errors | 588,218 | `a469a611d122b0b3dd256f02389d51668e96e783dec082569032eda5436dbb55` |
| `b16/probe_bpdrinker.json` | `BP_Drinker_Player` + `DA_LevelLook_L4`, with Kismet | 2/2 loaded, 0 errors | 51,729 | `e4f2663bb50c508429a9a3480fd3efe92a010af387703238e728066179521b29` |
| `b16/scan_refs_states.json` | `--scan-refs` all 3672 `Bacchus/**` packages for `GA_MainGameState_|WB_CoinFlip|CoinFlip.Finish|FixResult` | 3672 scanned, 0 failed, 32 matches | 17,765 | `5805ee841bb984e7ab228a837a18be1ba944827d0a8e77ee2831d740da059209` |
| `b16/scan_refs_coinflip.json` | `--scan-refs` all 3672 packages for `Start CoinFlip|StartCoinFlip|bWonCoinFlip|CoinFlip` | 3672 scanned, 0 failed, 48 matches | 22,375 | `bb0e495d29a4a8942fd49044645d10e72f0602c345f96889d92fb46106836dda` |
| `b16/scan_refs_b16.json` | `--scan-refs` all 3672 packages for Start/CoinFlip/CustomDeck/1stCheers/ReduceAlcohol/Ending state classes | 3672 scanned, 0 failed, 14 matches | 6,522 | `92edc1d59d8346e2282559176a6379c0b4df32bfacbbd387a6b11d3cd28ef53e` |

b16 native evidence: shipping executable `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) was disassembled read-only with capstone/pefile. Addresses below are RVAs; no executable bytes or raw dumps are committed. `b16/` outputs live under `C:\Users\RDP\AppData\Local\Temp\opencode\b16\` and are not committed. `analysis/gameplay/event_scripts_decoded.json` supplies the decoded ending and CS_Battle_* script orderings.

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

### b16 native phase start (Q1 resolved)

`BCS_GamePhaseSubsystem` native vtable `0x7905520`: slot `+0x2f0 = 0x4dd6b90` (`StartGamePhase` impl), `+0x2f8 = 0x4dd6b60` (`EndGamePhase` impl); thunks `+0x308 = 0x4d1da50` (EndGamePhase), `+0x318 = 0x4d23a50` (IsInGamePhase), `+0x328 = 0x4d2a620` (StartGamePhase virtual); ctor `0x4d0e3b0`. Usmap/delegate properties: `+0x38 OnStartGamePhase`, `+0x48 OnEndGamePhase`, `+0x58 bIsGamePhase`.

- `StartGamePhase` (`0x4dd6b90`): returns false if `bIsGamePhase(+0x58)!=0`; otherwise sets `+0x58=1`, calls `+0x2f8` (`EndGamePhase` impl) on other phase subsystems, tail-calls `0x2302eb0` with `&OnStartGamePhase(+0x38)` (broadcast with empty parameters), returns true. **It does not grant `GA_MainGameState_Start`.**
- `EndGamePhase` (`0x4dd6b60`): returns false if `bIsGamePhase==0`; clears `+0x58`, broadcasts `OnEndGamePhase(+0x48)`, returns true.
- `BCS_MainGameSubsystem` vtable `0x790b678` (secondary `0x790b978`, ctor `0x4d10d50`) overrides `+0x2f0 = 0x4df8240` (bounds `0x4df8240..0x4df8be5`): early-outs if `+0x58`, `+0x5d0`, or `0x1504aa0(+0x5c8)` object `+0x110==4`; resets state; calls base `StartGamePhase` at `0x4df8b07`; if true resets `+0x5d8` and updates `MATCH_COUNT`/`MAX_LEVEL` stats via world `+0x228`.
- `BP_Drinker_Player` binds the delegates in `ReceiveBeginPlay` (entry 1292 -> jump 203 -> `GetWorldSubsystem(BCS_MainGameSubsystem)` -> `AddMulticastDelegate` on `BCS_GamePhaseSubsystem:OnStartGamePhase` for `OnStartGamePhase_Event` @63, `OnEndGamePhase` -> `OnEndGamePhase_Event` @157). `OnStartGamePhase_Event` (entry 1287 -> jump 743): GetPlayerController(0) @743, Possess(Self) @769, AddMappingContext(`IMC_MainGame`) @928, LoadClassAsset_Blocking(`Start Game Ability Class` CDO=`GA_MainGameState_Start_C`) @988, MetaCast `BCS_MainGameStateAbility` @1017 (abort to 1297 @1082), GetWorldSubsystem(`BCS_MainGameSubsystem`) @1133 -> GetAbilitySystemComponent @1163 -> `AbilitySystemComponent:K2_GiveAbilityAndActivateOnce(ASC, StartGameAbilityClass, Level=Conv_BoolToInt(FinishedOpening) @1096, InputID=-1)` @1209; sets `FinishedOpening=true` @242. `OnEndGamePhase_Event` (entry 672): SetVisibility(PaperFlipbook,false,false), ClearAllAbilities, return 1297. Callers of `StartGamePhase`: `LV_Sandbox_MainGame` K[13]/K[14] @322 (G08) and `BP_PlayerController_MainGame` K[3] @45, K[104] @2409 (K[101] calls `BCS_SearchModeSubsystem:Start(true,false)` first).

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
    BMAP -->|"else / fall-through<br/>BCS_MainGameSubsystem:StartGamePhase"| STARTGATE["StartGamePhase (native)<br/>broadcasts OnStartGamePhase"]
    STARTGATE --> LOOP["Main-game ability loop<br/>22 BCS_MainGameStateAbility states"]
    LOOP -->|"StartGamePhase -> BP_Drinker_Player handler<br/>K2_GiveAbilityAndActivateOnce(GA_MainGameState_Start_C)"| LOOP
    LOOP -->|"Cheer -> Busted -> BustPlayer, explicit LP==0"| GAMEOVER["GA_MainGameState_GameOver<br/>RunScriptAsync(CS_Battle_GameOver) + WB_GameOver"]
    LOOP -->|"Ending event scripts: AchieveEnding / ShowEnding IDs 1..11<br/>(Blueprint Ending_01/02 assets unreferenced/legacy)"| GAMEOVER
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
| 5 | `SelectGlassPlayer` (State) | グラス選択 PL: | Player selects glass | `StatusCheckPhase=GlassSelect`; tags `…State.PlayerSelectGlass`, `…Camera.Mode.Near` | `SelectGlassBartender` (T05), self (T06, p05 confirmed) |
| 6 | `SelectGlassBartender` (State) | グラス選択 BT: | Bartender/Fam selects glass | tag `…Camera.Mode.Near` | `SelectedGlassBoth` (T07), `SelectGlassPlayer` (T08, p05 confirmed) |
| 7 | `SelectedGlassBoth` (State) | 両グラス選択後: | After both glasses selected | tag `…Camera.Mode.Near`; Next=`DrawCard` | `DrawCard` (T09), `Cheer` (T10) |
| 8 | `DrawCard` (State) | ドローカード: | Draw card | `bBlocksGameMenu=true`; `bEndsFamSkillOnBegin=true`; Next=`SuggestChangeRules` | `SuggestChangeRules` (T11) |
| 9 | `SuggestChangeRules` (State) | Fam ルール提案: | Fam rule suggestion | `Fam Skill Data=DA_FamSkillItem_0001`; tag `…State.SuggestChangeRules`; Next=`PlayDrinkToBoard` | `PlayDrinkToBoard` (T12 `BooleanOR(IsFamRuleGaugeFull(),ForceSuggest)` TRUE full suggest/accept; T13 FALSE Idle skip) |
| 10 | `ChoiseSkillItem` (State) | LvUp報酬選択: | Level-up reward selection | Next=`SuggestChangeRules` | `SuggestChangeRules` (T14) |
| 11 | `ReduceAlcohol` (State) | 酔い度減少: | Reduce drunkenness | Next=`PlayDrinkToBoard` | `PlayDrinkToBoard` (T15) |
| 12 | `CustomDeck` (State) | 酒デッキカスタム: | Customize drink deck | `RerollCost=10`; Next=`1stCheers` | `1stCheers` (T16) |
| 13 | `1stCheers` (State) | 最初の乾杯: | First cheers | `CurrentIndex=-1`; tag `…Camera.Mode.Near` | `SelectGlassBartender` (T17) |
| 14 | `CoinFlip` (State) | コインフリップ: | Coin flip | tag `…State.CoinFlip`; `bWonCoinFlip` on subsystem | `SelectGlassPlayer` (T18), `SelectGlassBartender` when RandResult<4 (T19, resolved) |
| 15 | `Cheer` (State) | 乾杯: | Toast / drink resolution | `bBlocksGameMenu=true`; `OnFinishCheer` delegate | `BustPlayer`/`BustBartender`/`BustBoth` via `Busted` (T20–T22) |
| 16 | `BustPlayer` (State) | 嘔吐 PL : | Player busts | `AchievementStatOnActivate=FAM_LOSE`; tag `…Camera.Mode.Near` | `GameOver` (T23, LP==0), SearchMode sub-loop (T24, LP!=0 + lost coin flip), `ChoiseSkillItem` (T25, won coin flip) |
| 17 | `BustBartender` (State) | 嘔吐 BT : | Bartender/Fam busts | `AchievementStatOnActivate=FAM_WIN`; tag `…Camera.Mode.Near` | `ChoiseSkillItem` (T26) |
| 18 | `BustBoth` (State) | 嘔吐 両者: | Both bust (draw) | tag `…Camera.Mode.Near` | `CS_Battle_Draw` (T27 p05 implemented in `BustBothState`: export 18 `RestartMainGame_1` -> `RestartMainGame 0x144df5ed0` -> `StartGamePhase` -> `Start`; legacy r15 trace retained separately) |
| 19 | `GameOver` (State) | ゲームオーバー: | Game over | terminal | UI: `WB_GameOver` (Retry → LV, Title → Boot) |
| 20 | `Ending` (State/ED) | — | Ending base/template | `Ending ID=-1`; fn `GetDisplayText`; zero external refs | none observed; legacy vs event-script endings |
| 21 | `Ending_01` (State/ED) | 敗北 (`Ending Name`) | Defeat ending | `Ending ID=1`; zero external refs | `WB_Ending_Kari` -> `WB_GameOver` (T28); legacy/unreferenced |
| 22 | `Ending_02` (State/ED) | 通常勝利 (`Ending Name`) | Normal victory ending | `Ending ID=2`; CDO-only child of `Ending_C` (no overrides); zero external refs | UI path inherited/unobserved; legacy vs event-script endings |

Key Kismet facts per state (full lists with offsets are in the JSON `states[]`):

- **Start** — ubergraph runs `CS_Battle_Start` (K[62] @1752), then `TransitionToNextState` (K[64] @1793). Functions: `Init`, `Init Drink Deck`, `Init UI`, `Run`, `Run By Event` (init creates `WB_MainGame`, sets round index/alcohol max, activates `GA_MainGame_UpdateDrunkEffect`, branches on `bIsEventScene`).
- **PlayDrinkToBoard** — scripts `CS_Battle_Bottle_Cancel` (K[58] @1825), `CS_Battle_Bottle_Confirm` (K[61] @1964), `CS_Battle_Bottle_Wait_Select` (K[106] @3263); `TransitionToNextState` K[203] @5991; block reads `BCS_MainGameSubsystem.bIsFinished1stCheer` (K[201] @5953) before `Board.ToFront` (K[199] @5887); `K2_EndAbility` K[25] @825.
- **ShuffleDrinksOnBoard** — sends `Bacchus.Event.Shuffle.End` (K[5] @130) and `Bacchus.Event.Shuffle.Start` (K[76] @2893); activates `SelectTrickCard` via `GiveAbilityAndActivateOnceOnDirector` (K[27] @1093); ends at K[22] @1004.
- **SelectTrickCard** — `CS_Battle_Trick_Wait_Select` (K[73] @2144), `CS_Battle_Trick_Select_End` (K[88] @2610, K[91] @2749), sends `Bacchus.Event.Skill.Movie.End` (K[224] @5709); `TransitionToNextState` K[155] @4002; `K2_EndAbility` K[162] @4097 / K[178] @4464.
- **SelectGlassPlayer** — `CS_Battle_Glass_Selected` (K[34] @1217), `CS_Battle_Glass_Wait_Select` (K[78] @2939); activates `GA_Fam_WaitPlayerAction_C` (K[101] @3440); sends `Bacchus.Event.Glass.Selected` (K[61] @2256); selection branches activate `SelectGlassBartender_C` (K[44] @1548) or self `SelectGlassPlayer_C` (K[48] @1773), each followed by `K2_EndAbility`.
- **SelectGlassBartender** — activates `GA_Fam_SelectGlass_C` (K[37] @1076); sends `Bacchus.Event.Glass.Selected.Fam` (K[28] @711); activates `SelectedGlassBoth_C` (K[57] @1995) or a dynamic class from `Temp_class_Variable` (K[53] @1722; only other state class constant in the function is `SelectGlassPlayer_C` at K[51]); ends at K[1] @10 / K[54] @1956.
- **SelectedGlassBoth** — b16 order resolved: `K2_ActivateAbility` entry 3208 -> 0.2s -> `OnFinish_1A2F` @3213 -> K[103] @2961 `GiveAbilityAndActivateOnceWithEventData(ASC, GA_MainGameState_Cheer_C)` unconditionally -> 0.1s -> `OnFinish_C85D` @2335 `WaitAbilityEnd(Cheer)` -> @219 `WaitGameplayEvent(Bacchus.Event.Turn.End)` bound to `OnEnded_F91` @3218 -> `After Cheer` @2315 loops `GlassPlacementHandler.GlassesOnBoard` and for non-near-zero `GetGlassLocationOffset` plays the `Start Return Glass to Center` timeline (`BCS_AbilityTask_TimelineFloat` + `CurveFloat_GlassMoveToCenter`); empty/finished -> `ToEnd` @3031 -> `OpenToPlayer(false, NoObject)` -> K[26] @536 `SendGameplayEventToAll(Turn.End)` -> K[27] @729 `TransitionToNextState` to CDO `NextStateAbilityClass=GA_MainGameState_DrawCard_C`. Timeline callbacks @1558/@1975. So Cheer is always activated first; DrawCard is entered only after Cheer ends, `Turn.End` arrives and displaced glasses return.
- **DrawCard** — draws/discards cards, checks `Array_IsNotEmpty(Skill Item Datas)` (K[134] @3988), `Finish` (K[137] @4058), `TransitionToNextState` (K[140] @4074), then `HideHandCards` (K[142] @4085) and `WB DrawCard`; CDO blocks game menu and ends Fam skill on begin.
- **SuggestChangeRules** — fast path `ResetFamRuleGauge` (K[9] @234) → `TransitionToNextState` (K[10] @266); main path plays Fam Idle (`PlayFamAnimaiton`, K[103] @2641), `SelectRandomFamSkillItem` (K[116] @3002), `CS_Battle_FamRule_CutIn` (K[64] @1740), `CS_Battle_FamRule_Suggest` (K[125] @3354), `AddCurrentTurn` (K[176] @4941), sends `CoolOff.Finish` (K[178] @5008), `TransitionToNextState` (K[113] @2961).
- **ChoiseSkillItem** — waits `Bacchus.Event.SkillItem.Hovered` (K[27] @715, bind K[31]) and `SkillItem.Selected` (K[132] @3332, bind K[136]); no `UnHovered` wait exists in this package (`UnHovered` is waited only by `BustBartender` K[100] @2840); sets player `TotalTP` when `TotalTP == 0` via `GetDrinkerPlayer`/`SetTotalTP`/`Start` (K[80]–K[85]); activates skill-card `ActiveSkills` (K[122]–K[123]); three `TransitionToNextState` sites (K[94] @2441 after `WaitDelay`, K[124] @3284, K[129] @3316).
- **ReduceAlcohol** — immediate `TransitionToNextState` at entry (K[1] @10); secondary flow waits, checks `bIsFinished1stCheer` (K[11] @225), calls `AddCurrentTurn` (K[15] @302) and sends `Bacchus.Event.CoolOff.Finish` (K[17] @369).
- **CustomDeck** — ubergraph only 6 statements: `SetupDrinkDeck` on `BCS_MainGameSubsystem` (K[2] @40), `TransitionToNextState` (K[3] @72).
- **1stCheers** — glass selection activates `SelectGlassBartender_C` (K[84] @2400) and ends (K[85] @2590, K[88] @2610 `K2_OnEndAbility`); CDO `CurrentIndex=-1`, cam Near; `Watch Input`.
- **CoinFlip** — b16: `K2_ActivateAbility` (entry 2316) calls `K2_GiveAbilityAndActivateOnce(ASC, SelectGlassPlayer_C, empty event)` @2336 and ends @2526. Start CoinFlip (entry 2251) creates `WB_CoinFlip_C`/`WB_CoinFlipResult_C`, sets `IsFront=(RandResult>=4)` @610, sets subsystem `bWonCoinFlip=(RandResult>=4)` @767, computes `RandResult = hasTag(Bacchus.SkillEffect.CoinFlip.FixResult.Front) ? 6 : RandomIntegerInRange(1,6)` @1049..@1282, sends `Bacchus.Event.CoinFlip.Finish` @2182 and ends. Dynamic Result path @77-@422: `Temp_class_Variable=SelectGlassBartender_C` @77, `Temp_class_Variable_1=SelectGlassPlayer_C` @96, `GreaterEqual(RandResult,4)` @135/@169, K[11] @188 `SwitchValue` false -> `SelectGlassBartender_C`, true -> `SelectGlassPlayer_C`; `GiveAbilityAndActivateOnce`; K[12] @422 `K2_EndAbility`. No external package references `GA_MainGameState_CoinFlip_C` (3672-package scan): entry into this state remains open.
- **Cheer** — `CS_Battle_Cheers` (K[217] @6248), `CS_Battle_Judge_Start` (K[337] @10199); applies drinks via `BCS_DrinkerStatusComponent:Drink`/`WouldBustOnDrink` (functions `Apply Drink Player`, `Apply Drink Bartender`, `IsFamDrinkStrong?`, `IsPlayerDrinkStrong?`); `Busted` function (31 exprs) uses `K2Node_Select` among `BustBoth_C`/`BustPlayer_C`/`BustBartender_C` from `IsBustedPlayer`/`IsBustedBartender` and calls `GiveAbilityAndActivateOnceWithEventData` (Busted K[12] @201); ubergraph calls `Busted` (K[103] @3082); sends `Glass.ReturnToDeck` (Busted K[25] @881 / K[489] @14115) and `Drank` (Busted K[27] @979 / K[491] @14213); `K2_EndAbility` K[462] @13543; `WB_MainGame_DrinkResult`, stop BGM.
- **BustPlayer** — b16 LP predicate resolved as explicit `EqualEqual_IntInt(GetLP, 0)` in both entries. `K2_ActivateAbility` (863): LP==0 (K[45] @943) -> `RunScriptAsync(CS_EVENT_020_00)` @1089; `OnCompleted_8DE`/`OnAborted_8DE` -> K[9] @100 `GiveAbilityAndActivateOnce(ASC, GameOver_C)` -> EndAbility. LP!=0 -> builds `CBS_ScriptArgs` Ints{`RemainLife`:LP} @1542/@1579, `RunScriptAsync(CS_Battle_Lose)` @1615: `OnStarted` presents `WB_CoinFlip_C` and binds `OnPressed` -> `OnPressed_Event` @2078 (`RemoveFromParent`, then `Result` @3628 -> `WB_CoinFlipResult_C`, `CoinFlip Result=RandomBool`, Delay 2s) -> `OnFinish_37D1` @4114: false -> `Bust`; true -> `Shuffle(false)`, restarts all `BP_Glass` (`Restart` loop @2429..@2504), K[108] @2857 `SendGameplayEventToAll(Turn.End)`, K[110] @3070 `GiveAbilityAndActivateOnce(ASC, ChoiseSkillItem_C)`, K[111] @3260 `K2_EndAbility`. `Bust` entry (K[139] @3704): LP==0 (K[141] @3784) -> Jump 567 guard -> K[36] @633 `GiveAbilityAndActivateOnce(ASC, GameOver_C)` + EndAbility; LP!=0 -> K[144] @3837 `GetWorldSubsystem(BCS_SearchModeSubsystem)` -> K[145] @3867 `Start(false,false)` -> Jump 1988 -> K[78] @1988 `K2_EndAbility`. Standalone `Start CoinFlip` function entry 3275 has no externally found caller.
- **BustBartender** — entry points `K2_ActivateAbility` (@6087 → K[221], `GetWorldSubsystem` + vcall `Start` K[223] @6153) and `Bust` (@6909 → K[256], `RandomBool` + re-entry); sends `Turn.End` (K[28] @875), activates `ChoiseSkillItem_C` (K[30] @1088), ends (K[31] @1278); async script K[155] @4546; reward logic includes `CS_EVENT_010_00`, `CS_Battle_Win`, `CalcVictoryCoinReward`, `AddCoin`, `MarkFamWon`, `WB_CoinFlip`, `WB_Ending_Kari`, `WB_Choise`, `CurveFloat_WinItemDrop`; waits `SkillItem.Hovered/UnHovered/Selected`; 14 named functions for coin/reward item flow.
- **BustBoth** — `RunScriptAsync(CS_Battle_Draw)` (K[4] @127), `K2_EndAbility` K[1] @10; no successor activation or `TransitionToNextState` in package. b16: decoded `CS_Battle_Draw` (48 entries) includes `BCS_ChobiCommand_RemoveAllGlasses_1`, `EnableDrunkEffect`, `SetDrunkEffectLevel(3)`, Fam Puke anim, `CBS_Command_Switch_1` (Case_0/Case_1), `BP_ChobiCommand_AddCoinBattleWin_C_1`, `HideCoinUI`, `FadeOut_2`, `BCS_ChobiCommand_RestartMainGame_1` (export 18) plus wait/fade-in; resume therefore depends on native `BCS_MainGameSubsystem::RestartMainGame` (body unprobed).
- **GameOver** — `RunScriptAsync(CS_Battle_GameOver)` (K[2] @108), creates `WB_GameOver_C` and `AddToPlayerScreen`; no `TransitionToNextState`.
- **Ending/Ending_01/Ending_02** (`State/ED`) — b16 3672-package scan found **zero external Blueprint package references** to any Ending state asset and no `GA_MainGameState_` string in the shipping exe. Shipped endings are event-script driven (`AchieveEnding`/`ShowEnding`, IDs 1..11; see §5.1). `Ending` base ID=-1/GetDisplayText; `Ending_01` ID=1 敗北 (11-expr `K2_ActivateAbility`, `WB_Ending_Kari` -> `WB_GameOver`, `CS_Battle_GameOver`, `AchieveEnding`, To GameOver); `Ending_02` ID=2 通常勝利 is CDO-only (2 exports, 0 functions) and inherits `Ending_C` without overrides. Legacy/unreachable asset hypothesis is supported by zero static refs. p05 Q2: shipped endings are event-script driven (`AchieveEnding` `0x144e051a0`, `ShowEnding` `0x144d86610`, `HideEnding` `0x144d7f010`, IDs 1..11); T29 reclassified `blocked_reclassified` for the inbound Blueprint trigger (`B-T29-BLUEPRINT-ENDING-TRIGGER`).
- **Ending_01** (`State/ED`) — `Ending ID=1`, `Ending Name=敗北`; `K2_ActivateAbility` → ubergraph (11 exprs): `Create(WB_Ending_Kari_C)`, `SetIntPropertyByName("Ending ID")`, `SetTextPropertyByName("Message")`, `AddToPlayerScreen`, super `K2_ActivateAbility`. `WB_Ending_Kari` (33 exprs): creates `WB_GameOver_C` + `AddToPlayerScreen`, `RunScript(CS_Battle_GameOver)`, formats `Ending ID {ID}` via `KismetTextLibrary:Format` (stringtable id `A277EB524F4944BE08AEC28EB59328A1`), Delay, `BCS_PlayerProgressSubsystem:AchieveEnding`, vcall `To GameOver`.
- **Ending_02** (`State/ED`) — `Ending ID=2`, `Ending Name=通常勝利`; package has 2 exports and no functions (CDO-only variant).

## 4. Transitions

Confidence labels: **C** = confirmed (call/transition present in Kismet and condition/target resolved or default), **C/h** = call confirmed but branch condition/order or constant still hypothesized, **H** = hypothesized link. p05 labels: `confirmed` (T12/T13 recovered via Kismet decode + `IsFamRuleGaugeFull 0x144df2790`), `confirmed_dev_path` (G13), `blocked_reclassified` (T29). Full trigger/condition/evidence text is in `analysis/gameplay/state_machine.json` → `transitions[]`; p05 truth is in `analysis/gameplay/bar_state_machine_recovered.json` → `transitions[]`.

### 4.1 Main-game transitions (29)

| ID | From → To | Trigger / mechanism | Key evidence | Conf. |
| --- | --- | --- | --- | --- |
| T01 | Start → PlayDrinkToBoard | init/CS_Battle_Start done; `TransitionToNextState` | Start K[62] @1752, K[64] @1793; NextState CDO | C |
| T02 | PlayDrinkToBoard → ShuffleDrinksOnBoard | bottle accepted; `TransitionToNextState` | PlayDrinkToBoard K[203] @5991; NextState CDO | C |
| T03 | ShuffleDrinksOnBoard → SelectTrickCard | shuffle done; `GiveAbilityAndActivateOnceOnDirector` | Shuffle K[27] @1093; end K[22] @1004 | C |
| T04 | SelectTrickCard → SelectGlassPlayer | trick selection ends; `TransitionToNextState` | SelectTrickCard K[155] @4002; NextState CDO | C |
| T05 | SelectGlassPlayer → SelectGlassBartender | player glass selected; `GiveAbilityAndActivateOnceWithEventData` | SelectGlassPlayer K[44] @1548, end K[45] @1738 | C |
| T06 | SelectGlassPlayer → SelectGlassPlayer | p05 confirmed: `Twice.Player` tag (`OnHasTag @1753`) re-grants `SelectGlassPlayer_C` Level=1; else `Skip.Player`/wait -> `SelectGlassBartender_C` (T05) | K[48] @1773, end K[49] @1963; `OnHasTag @1753` | C (p05) |
| T07 | SelectGlassBartender → SelectedGlassBoth | both selected (`IsSelectedByPlayerAndBartender`) | SelectGlassBartender K[57] @1995 | C |
| T08 | SelectGlassBartender → SelectGlassPlayer | p05 confirmed: `Twice.Fam` loops `GA_Fam_SelectGlass_C`; `IsSelectedByPlayerAndBartender()==true` or `Skip.Player` -> `SelectedGlassBoth_C` (T07, `K[53]@1722` true); false -> `SelectGlassPlayer_C` | K[53] @1722, end K[54] @1956; class const at K[51] `SelectGlassPlayer_C` | C (p05) |
| T09 | SelectedGlassBoth -> DrawCard | Cheer ended, Turn.End handled, glass return timeline finished; `TransitionToNextState` | K[12] @219 wait, K[26] @536 send, K[27] @729 transition; b16 order confirmed | C |
| T10 | SelectedGlassBoth -> Cheer | unconditional after 0.2s from state start; `GiveAbilityAndActivateOnceWithEventData` | K2 3208 -> OnFinish_1A2F 3213 -> K[103] @2961; b16 resolved | C |
| T11 | DrawCard → SuggestChangeRules | draw loop done/Finish; `TransitionToNextState` | DrawCard K[140] @4074; K[134]/K[137]/K[142] | C |
| T12 | SuggestChangeRules → PlayDrinkToBoard (fast) | gauge reset path; `TransitionToNextState` | K[9] @234 ResetFamRuleGauge, K[10] @266 | C |
| T13 | SuggestChangeRules → PlayDrinkToBoard (main) | Fam rule cut-in/suggest done; `TransitionToNextState` | K[103] @2641 Idle, K[113] @2961, K[64]/K[125], K[178] @5008 CoolOff.Finish | C |
| T14 | ChoiseSkillItem → SuggestChangeRules | reward selected / WaitDelay / loop exit; `TransitionToNextState` | K[94] @2441, K[124] @3284, K[129] @3316 | C |
| T15 | ReduceAlcohol → PlayDrinkToBoard | entry; `TransitionToNextState` | K[1] @10; CoolOff K[17] @369 | C |
| T16 | CustomDeck → 1stCheers | SetupDrinkDeck then transition | K[2] @40, K[3] @72; NextState CDO | C |
| T17 | 1stCheers → SelectGlassBartender | glass select; `GiveAbilityAndActivateOnceWithEventData` | K[84] @2400, end K[85] @2590 | C |
| T18 | CoinFlip -> SelectGlassPlayer | CoinFlip.Finish / K2 direct grant / Result RandResult>=4 | K[69] @2182, @2336, @2526; @188 true branch | C |
| T19 | CoinFlip -> SelectGlassBartender | Result path: RandResult<4 (1..6; FixResult.Front forces 6) | @77/@96 class consts, @135 GE(RandResult,4), @188 SwitchValue false -> SelectGlassBartender_C, @422 end; b16 resolved | C |
| T20 | Cheer → BustPlayer | Busted: player only busted | Busted K[12] @201; K2Node_Select; ubergraph K[103] @3082 | C |
| T21 | Cheer → BustBartender | Busted: bartender only busted | same `Busted` selector | C |
| T22 | Cheer → BustBoth | Busted: both busted | same `Busted` selector | C |
| T23 | BustPlayer -> GameOver | explicit LP==0: K2 path via CS_EVENT_020_00 callbacks; Bust entry path; also coin-flip false -> Bust | K[45] @943 / K[141] @3784 `EqualEqual_IntInt(GetLP,0)`; GameOver K[9] @100, K[36] @633; b16 resolved | C |
| T24 | BustPlayer -> SearchMode sub-loop | LP!=0 in Bust entry (direct or coin-flip false -> Bust); `Start(false,false)` + end | K[144] @3837, K[145] @3867, K[146] -> 1988, K[78]; b16 resolved | C |
| T25 | BustPlayer -> ChoiseSkillItem | K2 LP!=0 -> CS_Battle_Lose -> coin flip -> OnFinish_37D1 true; Shuffle + restart glasses + Turn.End + activate | OnFinish_37D1 @4114, @3965 Shuffle, @2504 glass Restart, K[108] @2857, K[110] @3070, K[111] @3260; b16 resolved | C |
| T26 | BustBartender → ChoiseSkillItem | Turn.End then activate | K[28] @875, K[30] @1088, end K[31] @1278 | C |
| T27 | BustBoth -> StartGamePhase -> Start (p05 recovered, implemented in `BustBothState`) | `CS_Battle_Draw` export 18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> reset slots -> `StartGamePhase 0x144df8240`/`0x144dd6b90` -> `GA_MainGameState_Start` (`FinishedOpening=true`) | K[4] @127, K[1] @10; CS_Battle_Draw export 18 | C (p05) |
| T28 | Ending_01 → WB_GameOver (UI) | AchieveEnding then To GameOver | WB_Ending_Kari 33 exprs | C |
| T29 | Ending trigger (unobserved) -> Ending_01/02 | `blocked_reclassified` (p05): Blueprint Ending assets have zero external refs across 3672 packages; shipped endings are event-script driven via `AchieveEnding`/`ShowEnding` IDs 1..11 (native `0x144e051a0`/`0x144d86610`/`0x144d7f010`); inbound Blueprint trigger blocked as `B-T29-BLUEPRINT-ENDING-TRIGGER` | CDO IDs; 3672-package scan; event_scripts_decoded.json | blocked_reclassified (p05) |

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
| G08 | LV_Sandbox_MainGame -> StartGamePhase | other/absent From fall-through -> GetWorldSubsystem + vcall StartGamePhase -> native base broadcasts OnStartGamePhase | LV K[10] @225 -> 369, K[12] @278 -> 840, K[13] @292, K[14] @322, K[15] @368; native 0x4dd6b90 / override 0x4df8240 | C |
| G09 | StartGamePhase -> GA_MainGameState_Start | C (p05 confirmed): NOT native grant; base `StartGamePhase 0x144dd6b90` (+0x38 `OnStartGamePhase`) broadcasts; MainGame override `0x144df8240` resets/initializes and calls base at `0x144df8b07`; `BP_Drinker_Player` binds at `@63`, handler `@1209` grants/activates Start with `Level=FinishedOpening?1:0` on subsystem ASC | native vtable 0x7905520 +0x2f0=0x4dd6b90, +0x2f8=0x4dd6b60; MainGame override 0x4df8240; BP_Drinker_Player @63/@1209; PC K[3]/K[104], LV K[13] | C (p05 confirmed) |
| G10 | WB_GameOver → LV_Sandbox_MainGame (Retry) | ResetProgressForNewGame → AsyncSaveData → GetRetryOpenLevelOptions → OpenLevel | WB_GameOver K[40] @1252, K[42], K[46], K[47] @1494 | C |
| G11 | WB_GameOver → Boot (Title) | OpenLevel `"/Game/Bacchus/Maps/Boot.Boot"`, `"From=Menu?"` | WB_GameOver K[49] @1594; On Title/On Retry | C |
| G12 | Title button → WB_DifficultySelect / WB_Setting_Confirm | New Game pressed: save exists ? confirm : difficulty select | WB_Title K[84]–K[88], K[297]–K[299] | C |
| G13 | Boot → LV_Sandbox_MainGame (shortcut) | `confirmed_dev_path` (p05/Q7): normal startup is LoadAsset(`LV_Sandbox_MainGame`) @216 async preload (OnLoaded @1114) then Boot/language/logo -> WB_Title; `OpenLevelBySoftObjectPtr` @379 only reachable from `DevelopmentBuild()`-gated `InpActEvt_Two` @1319 with one-shot `Temp_bool_IsClosed` guard (@353/@368/@472) | Boot K[12], K[17]; p05 Q7 | C confirmed_dev_path (p05) |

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

### 5.1 Event-script ending pipeline (b16 Q2)

`analysis/gameplay/event_scripts_decoded.json` shows the shipped ending calls are script-driven (`AchieveEnding`/`ShowEnding` with `DA_LocalizeTextData_EndingCall` keys):

| Script | Call | Localization key |
| --- | --- | --- |
| `CS_Battle_GameOver` | `AchieveEnding` + `ShowEnding` ID 1 | `T_ENDING_000` / `END_HEADING_BAD` |
| `CS_EVENT_100_00` | `ShowEnding` ID 2 | `T_ENDING_010` |
| `CS_EVENT_END02_00` | IF -> `AchieveEnding` 3; `ShowEnding` | `T_ENDING_020` / `END_HEADING_TRUE_Q` |
| `CS_EVENT_END03_00` | `ShowEnding` ID 4 | `T_ENDING_030` |
| `CS_EVENT_END05_00` | `ShowDeathCall`; `ShowEnding` ID 5 | `T_ENDING_040` |
| `CS_EVENT_END06_00` | `ShowEnding` ID 6 | `T_ENDING_050` |
| `CS_EVENT_END07_01` | `ShowEnding` ID 7 | `T_ENDING_060` |
| `CS_EVENT_END08_00` | `ShowEnding` ID 8 | `T_ENDING_070` |
| `CS_EVENT_END09_00` | `ShowEnding` ID 9 (TRUE) | `T_ENDING_080` |
| `CS_EVENT_END10_00` | `PlayStaffRoll`; `ShowEnding` ID 10 | `T_ENDING_090` (HAPPY) |
| `CS_EVENT_CHALLENGE_100_00` | `ShowEnding` ID 11 | `T_ENDING_100` (HAPPY) |

Scripts reading ending predicates (`EndingReachedThisRun` / `EndingAchieved`): `CS_EVENT_090_00` (ID 2 negated + `OneNightEnding`), `CS_EVENT_120_00` (IDs 3,4,8), `CS_Search_Painting_Bar` / `_FamRoom` / `_Toilet` (7 negated). Blueprint `Ending`/`Ending_01`/`Ending_02` have zero references in the 3672-package scan and no `GA_MainGameState_` string exists in the shipping exe; they are legacy/unreachable relative to the shipped script pipeline (hypothesis supported by zero refs; native `ShowEnding` UI handler unprobed).

## 6. Flows and turn-loop interpretation

### 6.1 Confirmed setup/turn chain (from state Kismet)

```mermaid
stateDiagram-v2
    [*] --> Start: StartGamePhase -> OnStartGamePhase broadcast -> BP_Drinker_Player grants Start (p05 G09 confirmed)
    Start --> PlayDrinkToBoard: T01 TransitionToNextState
    PlayDrinkToBoard --> ShuffleDrinksOnBoard: T02 TransitionToNextState
    ShuffleDrinksOnBoard --> SelectTrickCard: T03 activate on director
    SelectTrickCard --> SelectGlassPlayer: T04 TransitionToNextState
    SelectGlassPlayer --> SelectGlassBartender: T05 activate
    SelectGlassPlayer --> SelectGlassPlayer: T06 self Twice.Player tag re-grant
    SelectGlassBartender --> SelectedGlassBoth: T07 both selected
    SelectGlassBartender --> SelectGlassPlayer: T08 IsSelectedByPlayerAndBartender false / Twice.Fam loop
    SelectedGlassBoth --> DrawCard: T09 Turn.End + TransitionToNextState
    SelectedGlassBoth --> Cheer: T10 activate unconditional 0.2s K[103]@2961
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
    BustPlayer --> GameOver: T23 LP==0 K[45]@943/K[141]@3784
    BustPlayer --> SearchMode: T24 LP!=0 coinflip false -> SearchMode Start(false,false)
    BustPlayer --> ChoiseSkillItem: T25 LP!=0 coinflip true -> Shuffle/Turn.End/ChoiseSkillItem
    BustBoth --> Start: T27 CS_Battle_Draw -> RestartMainGame chain -> StartGamePhase -> Start (p05)
    GameOver --> GameOver: G10 Retry -> LV_Sandbox_MainGame (host re-entry); G11 Title -> Boot
```

### 6.3 First-round / cool-off variants (no external static caller found; agent-52 scan)

- `CustomDeck → 1stCheers → SelectGlassBartender` (T16, T17): `CustomDeck` calls `SetupDrinkDeck` and transitions directly to `1stCheers`, which has `CurrentIndex=-1`, `Watch Input`, and activates `SelectGlassBartender` on glass select. Agent-52's 3672-package scan found no external reference to `GA_MainGameState_CustomDeck`; the only external link to `1stCheers` is `CustomDeck`'s CDO import pair plus `DA_LevelLook_L4` soft-path strings. Implemented in the session controller as host-testable states.
- `CoinFlip → SelectGlassPlayer` (T18) and `CoinFlip → SelectGlassBartender` (T19, p05 confirmed: `RandResult>=4` -> player, `<4` -> bartender; `FixResult.Front` forces 6): coin-flip presentation (`WB_CoinFlip`, `WB_CoinFlipResult`, functions `Start CoinFlip`, `Result`, `Get Last Drinks`) with `Bacchus.Event.CoinFlip.Finish`. Agent-52 found zero external references to `GA_MainGameState_CoinFlip`; runtime activation remains unobserved, so the state is reachable only through the recovered host seam.
- `ReduceAlcohol → PlayDrinkToBoard` (T15): immediate transition; secondary flow calls `AddCurrentTurn` and sends `CoolOff.Finish` when `bIsFinished1stCheer`. Agent-52 found zero external references to `GA_MainGameState_ReduceAlcohol`; runtime activation remains unobserved.

### 6.4 SelectedGlassBoth -> Cheer -> DrawCard order (b16 resolved, Q3)

```
SelectedGlassBoth.K2_ActivateAbility (entry 3208)
  -> WaitDelay(0.2s) -> OnFinish_1A2F (entry 3213)
  -> K[103] @2961 GiveAbilityAndActivateOnceWithEventData(ASC, GA_MainGameState_Cheer_C)
  -> WaitDelay(0.1s) -> OnFinish_C85D (entry 2335)
  -> GetGameplayAbilityFromSpecHandle(Cheer) + WaitAbilityEnd
  -> @219 WaitGameplayEvent(Bacchus.Event.Turn.End) bound to OnEnded_F91 (entry 3218)
  -> After Cheer (entry 2315): loop GlassesOnBoard, if offset non-near-zero play
     CurveFloat_GlassMoveToCenter timeline (Start Return Glass to Center 3041)
  -> when empty/done -> ToEnd (entry 3031): OpenToPlayer(false, NoObject)
  -> K[26] @536 SendGameplayEventToAll(Bacchus.Event.Turn.End)
  -> K[27] @729 TransitionToNextState -> CDO NextStateAbilityClass GA_MainGameState_DrawCard_C
```

Cheer activation is unconditional (not a branch). DrawCard is reached only after Cheer ends, `Turn.End` is observed and displaced glasses have returned.

### 6.5 BustPlayer LP branches and coin flip (b16 resolved, Q4)

Both LP checks are `EqualEqual_IntInt(GetLP, EX_IntConst(0))` (`K[45] @943` in `K2_ActivateAbility`, `K[141] @3784` in `Bust`):

| Entry | LP==0 | LP!=0 |
| --- | --- | --- |
| `K2_ActivateAbility` (863) | `RunScriptAsync(CS_EVENT_020_00)` @1089; `OnCompleted_8DE`/`OnAborted_8DE` -> `GiveAbilityAndActivateOnce(ASC, GameOver_C)` @100 + `EndAbility` | `RunScriptAsync(CS_Battle_Lose, Ints{RemainLife:LP})` @1615; `OnStarted` presents `WB_CoinFlip_C` + binds `OnPressed` -> `OnPressed_Event` @2078 (`RemoveFromParent` -> `Result` @3628: `WB_CoinFlipResult_C`, `CoinFlip Result=RandomBool`, Delay 2s) -> `OnFinish_37D1` @4114: **true** -> `Shuffle(false)` @3965 + restart all `BP_Glass` @2429..@2504 + `SendGameplayEventToAll(Turn.End)` @2857 + `GiveAbilityAndActivateOnce(ASC, ChoiseSkillItem_C)` @3070 + `EndAbility` @3260; **false** -> `Bust` |
| `Bust` (3704) | guard @567..@602 -> `GiveAbilityAndActivateOnce(ASC, GameOver_C)` @633 + `EndAbility` | `GetWorldSubsystem(BCS_SearchModeSubsystem)` @3837 -> `Start(false,false)` @3867 -> Jump 1988 -> `K2_EndAbility` @1988 |

`Start CoinFlip` standalone function (entry 3275 -> Jump 2003 -> Push 2013 -> Jump 447) anchors the WB_CoinFlip create/bind block; no external/static caller was found (K2 reaches the widget through CS_Battle_Lose callbacks). `OnCompleted_6F` -> Jump 368 (EndAbility), `OnFailed`/`OnAborted` -> 368.

### 6.6 CoinFlip state dynamic result (p05 Q5 resolved)

`K2_ActivateAbility` (2316) directly calls `K2_GiveAbilityAndActivateOnce(ASC, SelectGlassPlayer_C, empty event)` @2336 and `K2_EndAbility` @2526. Presentation path (`Start CoinFlip` 2251 -> 0.5s -> 924): creates `WB_CoinFlip_C`/`WB_CoinFlipResult_C`; `IsFront = (RandResult>=4)` @610; subsystem `bWonCoinFlip = (RandResult>=4)` @767; `RandResult = hasTag(Bacchus.SkillEffect.CoinFlip.FixResult.Front) ? 6 : RandomIntegerInRange(1,6)` @1049..@1282; sends `Bacchus.Event.CoinFlip.Finish` @2182; 0.5s later grants `SelectGlassPlayer_C` @2336. Result path @77-@422: `Temp_class_Variable=SelectGlassBartender_C`; `Temp_class_Variable_1=SelectGlassPlayer_C`; `GreaterEqual(RandResult,4)`; @188 `SwitchValue` false -> `SelectGlassBartender_C`, true -> `SelectGlassPlayer_C`; @422 end. External caller that activates the CoinFlip state itself was not found in the 3672-package scan. p05 resolves `K[53]`: SelectGlassBartender `K[53]@1722` `IsSelectedByPlayerAndBartender()` true -> `SelectedGlassBoth_C` (or `Skip.Player`), false -> `SelectGlassPlayer_C`; `Twice.Fam` loops `GA_Fam_SelectGlass_C`; `Skip.Player` -> `SelectedGlassBoth`.

### 6.7 StartGamePhase native chain (b16 resolved, Q1)

See §1 "b16 native phase start". Sequence: caller (`LV_Sandbox_MainGame` K[13]/K[14] @322 or `BP_PlayerController_MainGame` K[3] @45 / K[104] @2409) -> `BCS_MainGameSubsystem` vtable `+0x2f0` override `0x4df8240` -> base `0x4dd6b90` toggles `bIsGamePhase` and broadcasts `OnStartGamePhase` -> `BP_Drinker_Player OnStartGamePhase_Event` (entry 1287 -> 743) -> `K2_GiveAbilityAndActivateOnce(ASC, GA_MainGameState_Start_C, Level=FinishedOpening?1:0, InputID=-1)` @1209 -> `Start` runs Init/Run/`CS_Battle_Start` -> `TransitionToNextState` (T01). No native code grants the Start ability.

### 6.8 Q3/Q4/Q8 external-caller and StartSearchMode resolution

- No external package reference (NameMap/ImportMap/ExportMap scan of all 3672 packages, agent-52, 0 failures) exists for `GA_MainGameState_CoinFlip`, `GA_MainGameState_CustomDeck`, `GA_MainGameState_ReduceAlcohol`; the only external link to `GA_MainGameState_1stCheers` is `CustomDeck`'s CDO import pair plus `DA_LevelLook_L4` soft-path strings. This closes the static scan part of `B-Q3-EXTERNAL-CALLERS`: the four orphan state abilities have no static activation caller, and live runtime activation remains the only next probe. The locked p05 JSON retains the historical blocker slot.
- `SelectGlassBartender` K[53] @1722 resolves via `IsSelectedByPlayerAndBartender()` read from the current ability instance's `NextStateAbilityClass` (+0x490) through resolver `0x144d38f20`, called from `TransitionToNextState 0x144e03940`. `Twice.Fam` loops `GA_Fam_SelectGlass_C`.
- `BustBoth` runs `CS_Battle_Draw`; p05 recovered and p15 implements the resume chain: export 18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> `StartGamePhase` -> `Start` (T27, `FinishedOpening=true`).
- Agent-52 disassembled `BCS_ChobiCommand_StartSearchMode` `0x144d74b00`: it calls `BCS_SearchModeSubsystem::Start` (`0x144e200f0`) with `arg1 (edx) = cmd+0x98 Win` and `arg2 (r8d) = cmd+0x99 EventScene`; constructor `0x144d74ad0` defaults `Win=true, EventScene=false`. This resolves `B-UFS-STARTSEARCHMODE-COMMAND` and is implemented in `src/gameplay/native_script_effects.*` (6 command instances; `CS_EVENT_000_00` export29 sets `EventScene=true` and is rejected by the arg2 guard).

## 7. Data, save and subsystem anchors

- `BCS_GamePhaseSubsystem` (native WorldSubsystem): `OnStartGamePhase`, `OnEndGamePhase`, `bIsGamePhase`.
- `BCS_MainGameSubsystem : BCS_GamePhaseSubsystem` (52 props): `MainGameDirector`, `Player`, `Bartender`, `CurrentPhase`, `DrinkDeck`, `GlassPlacementHandler`, `Board`, `MainGameRule`, `CurrentTurn`, `bIsFinished1stCheer`, `bIsReverseGlassSelect`, `bIsEventScene`, `bLevelAdvancedOnThisStart`, `FamRuleGauge`, `CurrentFamSkill`, `PendingNextFamSkill`; methods called by Blueprints include `StartGamePhase`, `SetupDrinkDeck`, `ResetFamRuleGauge`, `AddCurrentTurn`, `SelectRandomFamSkillItem`, `IsFamRuleGaugeFull`, `PayFamRuleChangeCost`.
- `BCS_SearchModeSubsystem` (14 props): `bIsWon`, `MaxSearchCount`, `CurrentCanSearchCount`, `InteractObjects`, `bIsEventScene`; `Start` called by PlayerController and BustPlayer.
- `BCS_PlayerProgressSubsystem : GameInstanceSubsystem` (57 props): `DoesSaveDataExist`, `AsyncSaveData`, `DeleteSaveData`, `StartNewGameWithDifficulty`, `PrepareNormalContinueFromTitle`, `StartChallengeFromTitle`, `GetChallengeStartMapOptions`, `GetChallengeContinueLabel`, `PrepareChallengeContinueFromTitle`, `MarkChallengeSeen`, `IsChallengeUnlocked`, `IsChallengeNew`, `ResetProgressForNewGame`, `GetLP`, `AddCoin`, `MarkFamWon`, `GetRunAlcoholConsumed`, `AddBattleXP`, `GetLevelUpParamDiff`, `SetCurrentRoundIndex`, `AchieveEnding`.
- `BCS_SaveGame`: `SaveDataVersion`, `ClearRoundIndex`, `GameLevel`, `LevelWinCount`, `UnlockedDrinkIDs`, `CurrentSkillItemIDs`, `AchievedEndingIDs`, `EndingIDsReachedThisRun`, `Difficulty` (`EBCS_Difficulty`: Normal=0, Hard=1), `SearchState` (`BCS_SearchSaveState`), `LP`, `Coins`, `PlayerLevel`.
- `BCS_MainGameRuleDataAsset` (51 props): `InitialCoins`, `MaxCoins`, `InitialAlcoholMax`, `InitialUnlockedDrinks`, `GameLevelDatas`, `FinalLevelClearedScript`, `PlayerLevelDataTable`, `InitialCurrentSkillItemCount`, `OneNightEndingCount`, `EscapeSpecialSouls`, `SelfDestructTrick`, `FamRuleGaugeMax`, `ChallengeUnlockEndingID`, `TripDeathEndingID`.
- `BCS_GameLevelDataAsset` (19 props): `LevelIndex`, `Rounds`, `AdvanceCondition {bEnabled, bRequireScriptApproval, RequiredKeyItems, RequiredLevelWinCount}`, `SoulSpotCandidates`, `FamSkillItems`.
- Localization observed: `DA_LocalizeTextData_UI` (15 languages, 172 items) has `SYS_05BTN_TTL_000` = ja「ニューゲーム」/ en "New Game", plus `SYS_05BTN_TTL_000/005/010/020/030/040/050/060/061/062/063/070/071/080/081` and more. `SYS_05BTN_END_000` is referenced by `WB_GameOver` (K[97]); p05 Q6 resolved: it is present in `analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json` (ja タイトル / en "Title Screen"), and `WB_GameMenu` TitleButton uses `SYS_05BTN_MNU_012`. `DA_LocalizeTextData_System` (15 languages, 33 rows) contains `SYS_VERSION_000`="Ver.1.0.2", `SYS_NEWGAME_000`, `SYS_CONTINUE_000/010/020`, `SYS_EXIT_000/010/020`, `SYS_POSE_*`, `EPILOGUE_*`, `SYS_COPYRIGHT`.
- `WB_GameOver` (149 exprs): Show/Delay; loops `GetPlayerLevel`/`GetLevelParams` (K[9]–K[21]), `GetRunAlcoholConsumed`/`AddBattleXP` (K[23]–K[24]), gauges (`WB_GameOver_Gauge` K[26]–K[30]), `AsyncSaveData` (K[32]); Retry path K[40] @1252, K[42] @1324, K[46] @1466, K[47] @1494; Title path K[49] @1594; creates `WB_Choise_C` (K[96]), texts `SYS_05BTN_END_000` (K[97]) / `ResolveRetryButtonText(SYS_05BTN_TTL_000)` (K[99]–K[100]), `UseMoney` bool (K[102]); delegates `OnPressedLeftFast`/`OnPressedRightFast` → functions `On Title`/`On Retry`.
- `WB_GameMenu`: ubergraph 9 exprs → `RunGameMenuScript(CS_Battle_Pose)`, `PlayManagedSE` `OpenMenu`; widgets `WB_GameMenu_QuitDialogue`, `WB_TrickList`. Blocked during `DrawCard`/`Cheer` by `bBlocksGameMenu`. p05 Q6: native `BCS_GameMenuWidget 0x144e5e450`; TitleButton `0x144e617d0` -> confirm mode 1 -> `OpenConfirmDialog` (`0x144cec630`) resolves level + `From=Menu?` -> `0x142892ed0`; QuitButton `0x144e617b0` -> confirm mode 2 -> quit console command via `0x142978a40`; only `CS_Menu_Exit` direct call site remains unknown.

## 8. Confidence, hypotheses and open questions

Summary: 22/22 states with confirmed CDO + Kismet; 42 transitions recorded. b05 baseline: 31 confirmed, 5 confirmed-call-with-hypothesized-condition/order (T10, T23, T24, T25, T27), 6 hypothesized (T06, T08, T19, T29, G09, G13). **b16 updated**: 37 confirmed (T10, T19, T23, T24, T25, G09 resolved; T27 remains C/h), 1 confirmed-call/hypothesized-condition (`T27`), 4 hypothesized (`T06`, `T08`, `T29` reclassified as legacy/unreferenced, `G13`). b16 resolution is in `transitions[].b16_resolution`; the original fields remain pinned to `src/gameplay/main_game_session.cpp` for r15 tests. G08 is confirmed: `LV_Sandbox_MainGame` K[13] @292 + K[14] @322 is the only effect of the `From` fall-through; `StartCameraFade`/`WB_SharedDialogue` belong to the BeginPlay path, and `bStartNewGame=false` is set by `CS_EVENT_000_00`'s OnCompleted handler (K[39] @1068). **p05 supersedes these counts**: 40 `confirmed` (incl. T12/T13), G13 `confirmed_dev_path`, T29 `blocked_reclassified`; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial; `analysis/gameplay/bar_state_machine_recovered.json` sha256 `4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa` (amended by agent-23 T12/T13 fold), 46 trace vectors / 870 checks.

| ID | Open question | Why unresolved / next step |
| --- | --- | --- |
| Q1 | **RESOLVED** — native `BCS_MainGameSubsystem::StartGamePhase` and `GA_MainGameState_Start` | StartGamePhase base `0x4dd6b90` only toggles `bIsGamePhase(+0x58)` and broadcasts `OnStartGamePhase(+0x38)`; MainGame override `0x4df8240` calls base at `0x4df8b07`. `BP_Drinker_Player` binds the delegate and handler @1209 calls `K2_GiveAbilityAndActivateOnce(ASC, GA_MainGameState_Start_C, Level=FinishedOpening?1:0, InputID=-1)` on the MainGameSubsystem ASC. No native grant. p05 re-confirmed from native anchors (`0x144dd6b90` / `0x144df8240` / `BP_Drinker_Player @63/@1209`) and decoded `StartGamePhase` peer calls (`EndGamePhase`). Remaining: generic `K2_GiveAbilityAndActivateOnce`/`TransitionToNextState` internals unprobed. |
| Q2 | **RESOLVED** — Ending triggers and `Ending_02` inheritance | `Ending_02` is a CDO-only child of `GA_MainGameState_Ending_C` (ID=2 通常勝利, 2 exports, 0 functions, no overrides). All Ending Blueprint assets have zero external package refs across 3672 packages and no `GA_MainGameState_` string exists in the exe. Shipped endings are script-driven: `AchieveEnding`/`ShowEnding` IDs 1..11 (see §5.1). p05 mapped native anchors `AchieveEnding 0x144e051a0` (persists IDs 1..11), `ShowEnding 0x144d86610`, `HideEnding 0x144d7f010`; T29 inbound Blueprint trigger stays blocked (`B-T29-BLUEPRINT-ENDING-TRIGGER`). |
| Q3 | **PARTIALLY RESOLVED in locked JSON; static scan + StartSearchMode wrapper resolved by agent-52** | SelectedGlassBoth: 0.2s -> unconditional `Cheer_C` K[103] @2961 -> wait Cheer end + `Turn.End` -> After Cheer glass-return timeline -> ToEnd sends `Turn.End` + TransitionToNextState to DrawCard (§6.4). BustBoth resume (p05): `CS_Battle_Draw` export 18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> `StartGamePhase` -> `Start` (T27). Agent-52's 3672-package NameMap/ImportMap/ExportMap scan (0 failures) found zero external references to CoinFlip/CustomDeck/ReduceAlcohol and only `CustomDeck` CDO imports + `DA_LevelLook_L4` soft paths for `1stCheers`; runtime activation of those four orphan abilities remains unobserved. `BCS_ChobiCommand_StartSearchMode 0x144d74b00` maps `cmd+0x98 Win -> arg1`, `cmd+0x99 EventScene -> arg2`, defaults `true/false` (§6.8). |
| Q4 | **RESOLVED** — BustPlayer LP predicate and branch order | Explicit `EqualEqual_IntInt(GetLP,0)` at K[45] @943 and K[141] @3784. K2 LP==0 -> CS_EVENT_020_00 -> OnCompleted/OnAborted -> GameOver; K2 LP!=0 -> CS_Battle_Lose -> coin flip -> OnFinish_37D1 true -> Shuffle/restart glasses/Turn.End/ChoiseSkillItem, false -> Bust; Bust LP==0 -> GameOver, LP!=0 -> SearchModeSubsystem:Start(false,false) (§6.5). p05 decoded `Start 0x144e200f0` entry guards; agent-52 decoded the `StartSearchMode` command wrapper (implemented in `native_script_effects.*`). Remaining: standalone Start CoinFlip caller (runtime activation). |
| Q5 | **RESOLVED** (p05) — `CoinFlip` K[11] and `SelectGlassBartender` K[53] | CoinFlip K[11] @188: `GreaterEqual(RandResult,4)` selects `SelectGlassPlayer_C` (@96, true) else `SelectGlassBartender_C` (@77, false); RandResult 1..6 or forced 6 by `Bacchus.SkillEffect.CoinFlip.FixResult.Front`. SelectGlassBartender `K[53]@1722`: `IsSelectedByPlayerAndBartender()` true -> `SelectedGlassBoth_C` (or `Skip.Player`), false -> `SelectGlassPlayer_C`; `Twice.Fam` loops `GA_Fam_SelectGlass_C`; `Skip.Player` -> `SelectedGlassBoth`. |
| Q6 | **RESOLVED** (p05) — `WB_GameMenu` quit-to-title flow and `SYS_05BTN_END_000` | `SYS_05BTN_END_000` exists in `DA_LocalizeTextData_UI` (ja タイトル / en "Title Screen"), used by `WB_GameOver` K[97]; `WB_GameMenu` TitleButton text is `SYS_05BTN_MNU_012`. Native `BCS_GameMenuWidget 0x144e5e450`: TitleButton `0x144e617d0` -> confirm mode 1 -> `OpenConfirmDialog` (`0x144cec630`) -> resolve level + `From=Menu?` -> `0x142892ed0`; QuitButton `0x144e617b0` -> confirm mode 2 -> quit console command via `0x142978a40`. Only `CS_Menu_Exit` direct call site remains unknown. |
| Q7 | **RESOLVED** (p05) — `Boot.umap` shortcut condition (G13) | `confirmed_dev_path`: normal startup executes `LoadAsset(LV_Sandbox_MainGame)` @216 async preload (OnLoaded @1114), then Boot/language/logo -> `WB_Title`. `OpenLevelBySoftObjectPtr` @379 is only reached from `DevelopmentBuild()`-gated `InpActEvt_Two` @1319 with one-shot `Temp_bool_IsClosed` guard (@353/@368/@472). Not a normal title path; do not wire as title shortcut. |
| Q8 | **RESOLVED with residual helper names** (p05 + agent-52) — CS_* script effects | 29 scripts / 774 commands digested; `StartMainGame 0x144df81f0`, `StartSearchMode 0x144e200f0`, `RestartMainGame 0x144df5ed0`, `AchieveEnding`/`ShowEnding`/`HideEnding` mapped. Agent-52 decoded `BCS_ChobiCommand_StartSearchMode 0x144d74b00` (`cmd+0x98 Win -> arg1`, `cmd+0x99 EventScene -> arg2`, defaults `Win=true, EventScene=false`) and it is implemented/tested in `native_script_effects.*`; `B-UFS-STARTSEARCHMODE-COMMAND` is resolved in code/docs while the locked p05 JSON retains the blocker slot. Remaining blocker: `B-HELPER-SYMBOLS` (helper symbol names only). |

## 9. Implementation checklist (legacy clean-room mapping; wave-5 status)

The existing core (`docs/architecture/core_loop.md`) provides `dg::core::State`, `StateMachine` (deferred `request_push/pop/replace/clear`, top-only update), `EventQueue`, `GameLoop`, and reserved event ids `kAppQuit=1`, `kMenuConfirm=10`, `kMenuCancel=11`, `kMenuPause=12`, `kGameplayFirst=1000`. Placeholder states (`src/core/placeholder_states.h`: boot/title/gameplay/pause) are intentionally replaceable behind that contract.

**Wave-5 note:** the clean-room target above is superseded by `docs/ps4/real_port_plan.md`; p04/p05 recovered logic and original assets replace clean-room gameplay/UI/renderer. The table remains as the historical gap list, with p05 updates marked inline.

| ID | Target | Work item / basis |
| --- | --- | --- |
| I1 | Boot state | Replace placeholder Boot with real boot flow (logo/language-select/title handoff; optional video overlay state per d11). Basis: G01, Boot.umap. |
| I2 | Title state | Menu hub: NewGame (save-exists confirm → difficulty → `StartNewGameWithDifficulty`), Continue (normal/challenge choice), Challenge (`StartChallengeFromTitle`/`GetChallengeStartMapOptions`), Settings, Credits, Exit confirm → quit. Keep `kMenuConfirm/kMenuCancel/kAppQuit` semantics. Basis: flows.title, G02–G05, G12. |
| I3 | Map-entry/loading | Carry launch options (`From=NewGame?`, `From=Continue?`, challenge options); execute recovered event scripts through the real ScriptRunner (p15; no clean-room script equivalents): `CS_EVENT_000_00` (NewGame; clear `bStartNewGame` when it completes, mirroring OnCompleted K[39] @1068), `CS_Search_Continue` (Continue), or direct `StartGamePhase` (other/absent From); at map begin create the shared-dialogue widget and start the camera fade before the `IsAnyScriptRunning` gate. Basis: G06–G08, flows.map_entry. |
| I4 | MainGameSession/director | Session object mirroring `BCS_MainGameSubsystem` (director, player, bartender, phase, deck, glass handler, board, rule, turn, `bIsFinished1stCheer`, `bIsReverseGlassSelect`, `bIsEventScene`, `bLevelAdvancedOnThisStart`, Fam gauge/skill fields) and phase start entry. b16: StartGamePhase broadcasts OnStartGamePhase; BP_Drinker_Player handler grants/activates Start on subsystem ASC with Level=FinishedOpening?1:0. Basis: §1/§6.7; Q1 resolved. |
| I5 | State base spec | Data fields: StateName, NextStateAbilityClass, TransitionInputLockSeconds, bBlocksGameMenu, StatusCheckPhase (None/CardSelect/GlassSelect/HandCheck), AchievementStatOnActivate, bEndsFamSkillOnBegin. Basis: `native_base`. |
| I6 | 22 state handlers | Implemented in `src/gameplay/main_game_session.{h,cpp}` from `states[]`/`transitions[]`. p05 status: T06/T08/T10/T19/T23/T24/T25/T27/G09 confirmed; T12/T13 `confirmed` (recovered `BooleanOR(IsFamRuleGaugeFull(), ForceSuggest)` predicate with native `IsFamRuleGaugeFull 0x144df2790`; `force_suggest` host input, no policy seam); G13 `confirmed_dev_path`; T29 `blocked_reclassified`; Q5/Q6/Q7/Q8 resolved. Agent-52 resolved the static Q3 scan and `StartSearchMode` wrapper; remaining externals: runtime activation of CoinFlip/CustomDeck/1stCheers/ReduceAlcohol (host seam only), inbound Blueprint ending trigger (`B-T29-BLUEPRINT-ENDING-TRIGGER`), helper symbol names (`B-HELPER-SYMBOLS`). Use `request_replace` for sequential states and `request_push` for overlays (GameMenu/status-check/dialog/video). |
| I7 | Event ids ≥ `kGameplayFirst` (1000) | Assign ids for observed tags and inputs: Shuffle.Start/End, Skill.Movie.End, Glass.Selected, Glass.Selected.Fam, Glass.ReturnToDeck, Turn.End, Drank, CoinFlip.Finish, CoolOff.Finish, SkillItem.Hovered/UnHovered/Selected, Input.Next/Down/Up/Left/Right/Interact. `SendGameplayEventToAll` semantics = all active gameplay listeners observe the event. |
| I8 | Turn loop wiring | Setup chain `Start -> PlayDrinkToBoard -> ShuffleDrinksOnBoard -> SelectTrickCard -> SelectGlassPlayer -> SelectGlassBartender -> SelectedGlassBoth -> DrawCard -> SuggestChangeRules -> PlayDrinkToBoard`; resolution chain `... -> Cheer -> Busted -> bust states -> ChoiseSkillItem/SuggestChangeRules/GameOver`. Implemented, including SelectedGlassBoth->Cheer->DrawCard ordering (T10/T09). First-round/cool-off states (`CustomDeck`, `1stCheers`, `ReduceAlcohol`, `CoinFlip`) are implemented and host-testable; agent-52's scan found no external static activation caller for them. |
| I9 | Result logic | Implemented `Busted` selector truth table; BustPlayer explicit LP==0 (GameOver via CS_EVENT_020_00 callbacks or Bust entry; LP!=0: CS_Battle_Lose -> coin flip, true -> Shuffle/restart glasses/Turn.End/ChoiseSkillItem, false -> Bust -> SearchModeSubsystem.Start(false,false)); BustBartender -> ChoiseSkillItem with coin/Fam-won reward; BustBoth -> `BustBothState` restart chain (`CS_Battle_Draw` -> RestartMainGame -> StartGamePhase -> Start, T27). Basis: T20-T27, Q4 resolved, §6.5. |
| I10 | GameOver/growth | Growth gauge (level params, run alcohol, AddBattleXP), AsyncSaveData, WB_Choise with `SYS_05BTN_END_000`/`ResolveRetryButtonText(SYS_05BTN_TTL_000)` and `UseMoney`; Retry → ResetProgressForNewGame + open LV_Sandbox_MainGame; Title → Boot (`From=Menu?`). Basis: flows.game_over, G10–G11. |
| I11 | Ending flow | Implement shipped event-script ending pipeline: `AchieveEnding`/`ShowEnding` with `DA_LocalizeTextData_EndingCall` keys IDs 1..11 (§5.1). p05 mapped native `ShowEnding 0x144d86610` / `HideEnding 0x144d7f010` / `AchieveEnding 0x144e051a0`; event scripts carry EndingID 1..11; implement real script endings, Blueprint `Ending`/`Ending_01`/`Ending_02` assets are legacy/unreachable (zero external refs; `Ending_02` is CDO-only child of `Ending_C`). Basis: Q2 resolved, flows.ending/ending_event_scripts. |
| I12 | Pause/GameMenu overlay | Push overlay state; gated by active state's `bBlocksGameMenu` (DrawCard, Cheer); run `CS_Battle_Pose` equivalent; status-check overlays by `StatusCheckPhase`. Q6 resolved (p05): mode 1 TitleButton confirm travels to level with `From=Menu?`; mode 2 QuitButton confirms via quit command; `CS_Menu_Exit` trigger still unknown. |
| I13 | Input mapping (d07) | Logical actions → `Bacchus.Input.*` gameplay events and gameplay-message broadcasts; preserve top-state-only update and deferred transitions. Basis: BP_PlayerController_MainGame tags, core_loop.md integration table. |
| I14 | Persistence (d09) | Implement save/progress equivalent (`DoesSaveDataExist`, difficulty Normal=0/Hard=1, continue/challenge prep, `GetLP`, `AddCoin`, `MarkFamWon`, `GetRunAlcoholConsumed`, `AddBattleXP`, `ResetProgressForNewGame`, `AchieveEnding`, `AsyncSaveData`); dispatch blocking I/O off the update hot path. Basis: §7. |
| I15 | Localization | Use observed keys `SYS_05BTN_TTL_000`, `SYS_05BTN_TTL_081`, `SYS_VERSION_000` ("Ver.1.0.2"), `SYS_NEWGAME_000`, `SYS_CONTINUE_*`, `SYS_EXIT_*`, `SYS_POSE_*`, `EPILOGUE_*`, `SYS_COPYRIGHT`; `SYS_05BTN_END_000` resolved = ja タイトル / en "Title Screen" (`DA_LocalizeTextData_UI`, used by `WB_GameOver` K[97]); `WB_GameMenu` TitleButton = `SYS_05BTN_MNU_012`. `name_en` glosses here are not official strings. |
| I16 | Host tests | Implemented: `dg_gameplay_session_tests` 28/28 deterministic tests covering chain order, Turn.End wait/forward, Busted selector truth table, LP predicate (`EqualEqual_IntInt(GetLP,0)` at K[45]@943 / K[141]@3784), `bBlocksGameMenu` gating, GameOver Retry/Title navigation, save/continue flag, 22-state/42-transition graph validation against `state_machine.json` and p05 recovered contract, and the full-round golden (`578` entries, `32` ticks, hash `77c022867095ddd8`; seed 12345 `9a91d1a37523e7cc`). Parity gate `p15_bar_parity.py check` compares 520 vectors/0 mismatches (472 p04 + 46 p05 vectors). |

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

# b16: NameMap reference scan over all Bacchus/** packages (schema dgps4.scan_refs/1)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --mappings "C:\Users\RDP\AppData\Local\Temp\dgps4_b05_state_probe.usmap" `
  --scan-refs "GA_MainGameState_|WB_CoinFlip|CoinFlip\.Finish|FixResult" `
  --out "$env:TEMP\scan_refs_states.json"
```

See `tools/gameplay/state_probe/README.md` for options, output schemas (`dgps4.state_probe/1`, `dgps4.scan_refs/1`) and limitations (not a full decompiler: control-flow reconstruction, jump target matching and native function bodies are out of scope).
