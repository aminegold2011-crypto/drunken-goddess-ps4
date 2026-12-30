# Scoring, difficulty and result-screen logic clues (b14)

Status: **evidence-backed reconstruction from the original Windows UE5 shipping build**, with confirmed constants separated from hypotheses and unresolved native code. Task p72 resolved U01 (`GetCumulativeXPTable`) and U02 (`GetMaxPlayerLevel`) against native code; see [`search_scoring_fam_refactor.md`](search_scoring_fam_refactor.md) and `src/gameplay/scoring.cpp`.
Machine-readable companion: [`analysis/gameplay/scoring.json`](../../analysis/gameplay/scoring.json) (`schema: dgps4.scoring-analysis.v1`; 141,155 bytes, SHA-256 `8a051d660d34635203c14cdddace7a36aba369858b7c108bbdb25a8a25b1515c`).
Task report: [`reports/tasks/b14.md`](../../reports/tasks/b14.md).

Clean-room note: every fact below comes from the original Windows UE5 build extracted to `C:\dgps4-cache\original` and committed repo extracts. No iOS-port repository, code, report, asset, or memory was consulted. No original game files are committed here.

Labels used throughout: **[CONFIRMED]** observed in a committed extract or decoded directly from Kismet bytecode; **[HYPOTHESIS]** consistent inference not verified in native/runtime code; **[UNRESOLVED]** requires native code, an un-serialized class default, or an undecoded Blueprint graph.

## 1. Evidence and method

| Source | Role | Bytes | SHA-256 |
| --- | --- | --- | --- |
| `scratch/b14_probe_k.json` (state probe, **not committed**) | 147 assets loaded, 0 failed; Kismet for `WB_GameOver*`, `WB_Coin`, `WB_CoinFlip*`, `WB_DifficultySelect`, `WB_MainGame_DrinkDeckBonus`, `WB_MainGame_Board_Score`, `WB_MainGame_DrinkResult`, `WB_Ending_Kari`, `GA_MainGameState_*`, `BP_*` | 8,388,243 | `c57e770116ba3bb9fda2ad54a690882351d3bce718bfa5764c80a3411a95841a` |
| `analysis/gameplay/extracted/data/main_game_rule.json` | `DA_MainGameRule` serialized properties | 4,912 | `caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7` |
| `analysis/gameplay/extracted/data/game_levels.json` | 5 `BCS_GameLevelDataAsset` assets | 31,339 | `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` |
| `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json` | 20 `BCS_PlayerLevelTableRow` rows | 2,891 | `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf` |
| `analysis/gameplay/extracted/data/skill_items.json` | 21 skill assets (10 tricks + 8 buff/debuff + 3 key items) | 68,653 | `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215` |
| `analysis/gameplay/extracted/data/deck_templates.json` | 4 deck templates | 897 | `7d34d7c095f54eed4fef97bfaa501cce42df313182fe335e3f2aab6b2225865d` |
| `analysis/gameplay/extracted/data/curves.json` | `CurveFloat_WinItemDrop` keys | 4,081 | `cd4ecc396caf96f7d9f12014c3b2444ae6b1c113b04068eacd2dac708f0fe885` |
| `analysis/gameplay/event_scripts_decoded.json` | 126 scripts, 6,547/6,547 exports decoded, 0 errors | 3,447,156 | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| `analysis/gameplay/state_machine.json` | 22 states, 42 transitions, 6 flows | 131,512 | `cea04ac1ad9d4606e6a218e29b74c26c8c815c6676fd5d4652427245c9f6f80a` |
| `analysis/gameplay/b20_token_evidence.json` | `BCS_SaveGame` / subsystem native properties | 129,310 | `480c18595804c121ba218264532734be4fbf37cb9cbec54af9c7d78f1f9e1883` |
| `analysis/gameplay/save_schema.json` | save schema scan (see note on `Difficulty`) | 331,641 | `2c9c629357476401d01353c3d8932fda7b85ad86c7f0169f54d78946b1d93149` |
| `analysis/gameplay/extracted/audio/cues.json` / `sound_cues.json` | 890 audio assets / 5 SoundCues | 666,166 / 7,782 | `85fbebfa…64` / `a6560ce3…30` |
| `analysis/gameplay/extracted/text/DA_LocalizeTextData_*.json` | UI, Trick, EndingCall, Help, FamRule, SoulsSkill strings | 10 files | see `scoring.json.evidence_sources` |
| `analysis/ui/layouts/widgets/Bacchus/Art/UI/...` | 11 widget layout JSONs | — | see `scoring.json.evidence_sources` |

Probe offsets are written `@NNN` (bytecode offset in the named UFunction). Full per-file hashes (36 sources) are in `scoring.json.evidence_sources`.

## 2. Difficulty

**[CONFIRMED]** `EBCS_Difficulty` = `Normal=0`, `Hard=1`. `WB_DifficultySelect` (parent `BCS_DifficultySelectDialog` → `BCS_SettingConfirmDialog` → `BCS_MenuRootWidget`, modal, `OpenSound=Opendialog`) presents two `WB_DifficultyCard`s:

| Card | Title / Description keys | English | Difficulty |
| --- | --- | --- | --- |
| `Card_Normal` | `SYS_SELECT_DIFFICULTY_01_TITLE` / `_01_TEXT` | `[Straight]` / "Straightforward difficulty. / Recommended for humans who want to savor Hell's liquor." | Normal (card default) |
| `Card_Hard` | `SYS_SELECT_DIFFICULTY_02_TITLE` / `_02_TEXT` | `[Strong]` / "A stronger dose of difficulty. / Recommended for humans who want to puke their guts out on Hell's liquor." | `EBCS_Difficulty::Hard` |

**[CONFIRMED]** `WB_DifficultySelect` execute graph: `@10 GetSelectedDifficulty` (native, on the dialog) → `@38 WB_GameOver_Gauge.SetXPTableDifficulty(selected)` → `@83 WB_GameOver_Gauge.Init(Preview.EffectiveTotalXP, Preview.Level)`. The same block runs on `OnPreviewChanged(Preview)`. Preview rows map to `SYS_05BTN_MNU_020` Max Intoxication, `_021` Lives (number of candles), `_022` Starting Hand Size, `_023` Max Hand Size. `BCS_DifficultyPreview` fields: `Level, MaxLevel, EffectiveTotalXP, Coin, AlcoholMax, LP, InitialHandCount, HandLimit, AlcoholMaxBonus, LPBonus, InitialHandCountBonus, HandLimitBonus`. **[UNRESOLVED]** how those preview values are populated (`BCS_DifficultySelectDialog` native).

**[CONFIRMED]** `DA_MainGameRule.HardModifiers` (`BCS_DifficultyModifiers`) serializes only three values:

- `FamAlcoholMaxMultiplier = 1.5`
- `FamSkillComboWeightMultipliers = [{SkillItem: DA_FamSkillItem_0006, Multiplier: 2.0}]`
- `FamSkillsIgnoringFamAlcoholCondition = [DA_FamSkillItem_0006]`

**[UNRESOLVED]** the other seven declared fields are not serialized (unknown CDO defaults, not zero): `FamSkillWeightMultipliers`, `SpecialDrinkRateMultiplier`, `DrinkRerollCostMultiplier`, `FamRuleChangeCostMultiplier`, `TrickUseCoinCostMultiplier`, `SoulCostMultiplier`, `XPMultiplier`.

## 3. XP, level table and growth gauge

**[CONFIRMED]** `DT_PlayerLevelStatus` (`BCS_PlayerLevelTableRow`) has exactly 20 rows, keys `"1".."20"`:

| Lv | XPToThisLevel | XPToThisLevelHard | AlcoholMax | TrickCount | HandLimit | LP | SoulCap | SoulVar |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | 0 | 15 | 0 | 2 | 0 | 3 | 7 |
| 2 | 30 | 33 | 16 | 0 | 3 | 0 | 3 | 7 |
| 3 | 33 | 38 | 17 | 0 | 3 | 1 | 3 | 7 |
| 4 | 37 | 44 | 18 | 0 | 3 | 1 | 3 | 7 |
| 5 | 41 | 50 | 19 | 0 | 3 | 1 | 4 | 7 |
| 6 | 45 | 57 | 20 | 1 | 4 | 2 | 4 | 7 |
| 7 | 50 | 64 | 21 | 1 | 4 | 2 | 4 | 7 |
| 8 | 54 | 71 | 22 | 1 | 4 | 2 | 4 | 10 |
| 9 | 59 | 79 | 23 | 1 | 4 | 2 | 4 | 10 |
| 10 | 64 | 87 | 24 | 1 | 4 | 3 | 5 | 10 |
| 11 | 69 | 96 | 25 | 1 | 5 | 3 | 5 | 10 |
| 12 | 75 | 105 | 26 | 1 | 5 | 3 | 5 | 10 |
| 13 | 80 | 114 | 27 | 1 | 5 | 3 | 5 | 10 |
| 14 | 86 | 124 | 28 | 1 | 5 | 3 | 5 | 10 |
| 15 | 92 | 134 | 29 | 2 | 5 | 3 | 6 | 13 |
| 16 | 98 | 145 | 30 | 2 | 6 | 3 | 6 | 13 |
| 17 | 105 | 156 | 31 | 2 | 6 | 3 | 6 | 13 |
| 18 | 111 | 167 | 32 | 2 | 6 | 3 | 6 | 13 |
| 19 | 118 | 179 | 33 | 2 | 6 | 3 | 6 | 13 |
| 20 | 125 | 191 | 34 | 2 | 7 | 3 | 7 | 13 |

Note: the raw `LP` column is `0` at levels 1–2 and reaches `3` only from level 10. That is confirmed table data, but treating it directly as the absolute starting life count is **[UNRESOLVED]** (see H5).

**[CONFIRMED] `WB_GameOver_Gauge` bytecode** (compact listing 134 lines; formulas reconstructed from expression graph):

- `SetXPTableDifficulty(Difficulty)` loads `NeedTotalXPList = GetCumulativeXPTable(GetValidValue(EBCS_Difficulty, Difficulty))` (`@30` get valid enum, `@76` call, `@135` store).
- **Construct** (`@15`-`@181`) in the game-over flow calls `GetDifficulty()` (`@45`) → `GetCumulativeXPTable` (`@95`) → stores `NeedTotalXPList` (`@154`).
- **Init(CurrentXP, CurrentLevel)** (`@182`) writes the event arguments into persistent `CurrentLevel`/`CurrentXP` (`@187`/`@214`), then calls `Update Next XP` (`@241`) and `Update Text` (`@256`).
- **Start Update** (`@271`) binds the timer tick delegate (`@271`), sets a 0.05 s timer (`@294`), and plays managed SE `ExpGaugeLoop` (`ExpGauge_Loop`) owned by `ProgressBar` (`@378`).
- **Tick** (`@463`): condition `InRange(CurrentLevel, 0, len(NeedTotalXPList)) AND (CurrentXP != GetTotalXP())`. If true: `CurrentXP += 1` (`@737`), `Update Text` (`@838`), then returns to the level-up check at `@1121`. If false: finish path `@853`-`@1044` — guarded `OnFinishUpdate` broadcast (`@899`), clear timer (`@918`), `StopManagedSEOfOwner(ProgressBar)` (`@968`), managed SE `ExpGauge_Stop` (`@1044`) — then reaches the same level-up check.
- **Level-up** (`@1121`, `@1259`): when `CurrentXP == NeedTotalXPList[CurrentLevel]` and `CurrentLevel in [0, GetMaxPlayerLevel())`: `CurrentLevel += 1` (`@1319`), `Update Next XP` (`@1415`), `Update Text` (`@1429`), `OnLevelUp(CurrentLevel-1, CurrentLevel)` (`@1486`), `PlayAnimation(LevelUp, 0.5)` (`@1523`), managed SE `LevelUp` (`@1608`), managed SE `LevelCountUp` (`@1714`).
- **Update Next XP** (`@1816`): `NextXP = (CurrentLevel == 0) ? NeedTotalXPList[0] : NeedTotalXPList[m] - NeedTotalXPList[m-1]` where `m = min(CurrentLevel, lastIndex)`.
- **Update Text** (`@2139`): `within = (CurrentLevel == 0) ? CurrentXP : CurrentXP - NeedTotalXPList[m-1]`; `display = min(within, NextXP)`; `Text_CurrentXP = display`; `Text_NextXP = NextXP`; `ProgressBar.SetPercent(display / double(NextXP))` (`@3168`); `Text_CurrentLevel = CurrentLevel`; `Text_MaxLevel = GetMaxPlayerLevel()`.
- **SkipToEnd** (stub `@4088`): `SkipStartLevel = CurrentLevel` (`@4088`); `CurrentXP = GetTotalXP()` (`@3976`-`@4056`); `CurrentLevel = GetPlayerLevel()` (`@3696`-`@3776`); `Update Next XP` (`@3803`); `Update Text` (`@3817`); if `SkipStartLevel != CurrentLevel`: `OnLevelUp(SkipStartLevel, CurrentLevel)` (`@3879`) and `PlayAnimation(LevelUp, 0.5)` (`@3916`); then managed SE `LevelUp` (`@3615`) and `LevelCountUp` (`@3508`) before returning.
- Widget defaults: `Text_CurrentXP="50"`, `Text_NextXP="100"`, `Text_CurrentLevel="10"`, `Text_MaxLevel="10"`, label `TextBlock_55` = `SYS_05BTN_MNU_015` ("LEVEL"), animation `LevelUp_INST`.

**[CONFIRMED — p72, native `GetCumulativeXPTable` `0x144E0A7B0`, thunk `0x144D1EAC0`]** `GetCumulativeXPTable(Difficulty)` returns empty when subsystem `+0x2d8` is null. Otherwise it loops `i = 1..GetMaxPlayerLevel()`, looks up the decimal-level row with helper `0x144E0B130`, stops on a null row, takes `XPToThisLevelHard` (`row+0xc`) for Hard when non-negative else `XPToThisLevel` (`row+0x8`), and prefix-sums with wrapping int32 addition. Normal cumulative table: `0, 30, 63, 100, 141, 186, 236, 290, 349, 413, 482, 557, 637, 723, 815, 913, 1018, 1129, 1247, 1372`; Hard: `0, 33, 71, 115, 165, 222, 286, 357, 436, 523, 619, 724, 838, 962, 1096, 1241, 1397, 1564, 1743, 1934`. Implemented as `native_cumulative_xp_table` / `resolve_cumulative_xp_table` and covered by `p72_rule_vectors`.

**[CONFIRMED — p72, native `GetMaxPlayerLevel` `0x144E0B670`, thunk `0x144D20150`]** `base = (subsystem+0x2d8 != null) ? level_table.size() : 20`; clamp `base >= 1`; return `(MaxPlayerLevelOverride >= 1) ? min(base, override) : base`. `DA_MainGameRule` CDO (`0x144D0F1C0`) defaults `MaxPlayerLevelOverride` at `+0x180` to 0, and `0x144480680` (`xor al,al; ret`) confirms the difficulty/override bypass predicate is always false. Implemented as `native_max_player_level` / `max_player_level` and covered by `p72_rule_vectors`.

## 4. Result / growth screen flow

**[CONFIRMED] `WB_GameOver`** (parent `BCS_GrowthScreenWidget`, 15 functions; `bPlayFadeIn=true` default):

1. `Init`: `WB_GameOver_Gauge.Init(GetTotalXP(), GetPlayerLevel())` (`@30` GetPlayerLevel, `@80` GetTotalXP, `@130` call).
2. `Construct` (`@2338`): `SkipButton.SetSkipAvailable`; if `bChallengeChoiceOnly` hides `VerticalBox_67` and `SkipButton` (`SetVisibility(1)`); calls `Init` (`@2471`); optional proxy `FadeIn` animation (`@2500`); `Delay(0.2)` (`@2660`).
3. Span loop over `GetLevelParams(GetPlayerLevel())` (`@85`–`@1217`) calling `Add Status Up Item(DisplayName, OldValue, NewValue)` for each row.
4. `GetRunAlcoholConsumed()` (`@710`) → `AddBattleXP(...)` (`@760`); return stored in `Status Up Param` (`@819`). **[HYPOTHESIS H3/H4]** semantics of `GetLevelParams` rows and `AddBattleXP` return are native.
5. `WB_GameOver_Gauge.Start Update` (`@846`); bind `OnFinishUpdate` (`@905`) and `OnLevelUp` (`@969`); `AsyncSaveData` (`@1040`); `SkipButton.ResetSkip` (`@1082`); `SetSkipAvailable` (`@1114`).
6. `OnLevelUp(Old,New)` loops `GetLevelUpParamDiff(Old,New)` and calls `Add Status Up Item` for each `BCS_LevelUpParamDiff {ParameterName, DisplayName, OldValue, NewValue}`.
7. `Add Status Up Item` (`@3323`): deduplicates by category text using `StatsUpWidgetMap`; otherwise creates `WB_GameOver_StatusUp_C`, sets `Category Text`, `Old Value`, `New Value`, adds to `VerticalBox_StatusUpRoot`, adds to map.
8. `WB_GameOver_StatusUp` (PreConstruct `@737`→`@20`, Update `@742`→`@15`): sets `Text_Category`/`Text_Old`/`Text_New`, then checks `NewValue == OldValue` via `InRange_IntInt(NewValue, OldValue, OldValue, InclusiveMin=true, InclusiveMax=true)` at `@290`. If equal: sets `Image_Arrow` and `Text_New` to `Hidden` (2) (`@353`/`@391`), plays `FadeIn` (`@493`) and skips `StatUp`. If not equal: sets both to `Visible` (0) (`@660`/`@698`), plays managed SE `StatUp` (`@579`), then plays `FadeIn` (`@493`). This resolves the earlier branch-polarity question (UE `ESlateVisibility`: 0=Visible, 1=Collapsed, 2=Hidden, 3=HitTestInvisible, 4=SelfHitTestInvisible).
9. `OnFinishUpdate` (`@4367`): `SkipButton.SetSkipAvailable`, `Delay(0.2)` (`@4400`). `Show Choise UI` (`@2771`) creates `WB_Choise_C`: `Text_Left = SYS_05BTN_END_000` ("Title Screen"), `Text_Right = ResolveRetryButtonText(MakeLiteralText(SYS_05BTN_TTL_000 "New Game"))`, `UseMoney=true`, binds `OnPressedLeftFast` / `OnPressedRightFast`, `AddToPlayerScreen(0)`.
10. Retry (`@1222`–`@1593`): `ResetProgressForNewGame`, `AsyncSaveData`, `bStartNewGame = !bChallengeChoiceOnly`, `GetRetryOpenLevelOptions()`, `OpenLevelBySoftObjectPtr('/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame')`.
11. Title (`@1594`): `OpenLevelBySoftObjectPtr('/Game/Bacchus/Maps/Boot.Boot', 'From=Menu?')`.
12. `IsLevelUpOnly()` → `NotifyGrowthFinished` (`@1650`–`@1684`). `FadeOut` proxies use 0.5 s, then `Delay(0.6)`.
13. `SkipGrowth` → `WB_GameOver_Gauge.SkipToEnd`.
14. `Get Display Growth Name`: `BCS_RewardEffect_AddPlayerLimit` → `SYS_05BTN_MNU_020`; `BCS_RewardEffect_AddInitialActiveTrickCount` → `SYS_05BTN_MNU_022`; else `GetClassDisplayName`.

**[CONFIRMED] `GA_MainGameState_GameOver`**: `RunScriptAsync(CS_Battle_GameOver)`; on `OnFailed` creates `WB_GameOver_C`, calls `SetupChallengeGameOver`, sets `bPlayFadeIn=true`, adds to player screen. State machine: `BustPlayer` → `GameOver` when `GetLP()==0` (`GA_MainGameState_BustPlayer` `@893`/`@943`, also `@3734`/`@3784`), else runs `CS_Battle_Lose` and after `WaitDelay(2)` uses `RandomBool()` → `WB_CoinFlipResult.IsFront`.

**[CONFIRMED] `WB_Ending_Kari`**: creates `WB_GameOver_C`, adds it, runs `CS_Battle_GameOver`, sets `TextBlock_EndingID = Format("Ending ID {ID}")` and `TextBlock_EndingMessage`, `Delay(5)`, then `AchieveEnding(EndingID)`.

## 5. Coins and in-play scoring UI

**[CONFIRMED] `WB_Coin`** (`Common/WB_Coin`, 9 functions, animations `In`, `Out`, `Update`, `ShowChangeValue`):

- `Construct` (stub `@2880` → jump `@1737`) binds `BCS_PlayerProgressSubsystem.OnCoinChanged` → `On Update Coin` (`@1790`) and calls `Sync Coin` (`@1831`); `Sync Coin` reads `GetCoin()` into `Money_text`.
- `Start` (entry `@1846`): checks `IsVisible`; if not visible, jumps to `@2102` to stop `ShowChangeValue` and collapse `Money_text_ChangeValue` (`@2121`), then continues at `@1880`. Initializes `bCoinShown`/`WaitEndCountTimer`, calls `Sync Coin` (`@1907`), plays the `In` animation via `WidgetAnimationPlayCallbackProxy` (StartAtTime 0, 1 loop, PlayMode Forward=0, PlaybackSpeed 1.0, `@1922`), binds its completion handler (`@2021`/`@2044`), and calls `SetVisibility(4=SelfHitTestInvisible)` (`@2085`).
- `On Update Coin(OldCoin, NewCoin)` (`@15`): `Current=OldCoin`, `Goal=NewCoin`, `IsLose = Current > Goal`; `Step = max(1, (abs(Goal - Current) + 24) / 25)` (`@251` integer divide, `@293` max with 1). If visible: builds change label (`Format("+{vale}")` for gain at `@805`, negative handling via Select), plays `ShowChangeValue` (`@1474`), plays managed SE `LoseCoins` or `GainCoins` (`@1066`, duplicated `@1616`). Resets `Current=NewCoin`, `Goal=NewCoin`, `Sync Coin` (`@1186`-`@1240`); clears timer (`@1255`), sets `Money_text=Current` (`@1275`-`@1324`), starts 0.02 s timer (`@1392`).
- Timer tick (`Update Coin Text`, entry `@2448`): `Current = Clamp(Current - Step, Current + Step, Goal)` (`@2448`-`@2595`), `Money_text = Current` (`@2671`), plays `Update` animation (`@2716`); when `Current == Goal` (`@2771`) clears timer (`@2819`) and calls `End` if `WaitEndCountTimer` (`@2849`).
- `End` (entry `@2164`): if visible, updates `bCoinShown`/`WaitEndCountTimer` and handles a valid `Count Timer` (`@2194`-`@2260`); plays the `In` animation via `WidgetAnimationPlayCallbackProxy` with PlayMode PingPong=1 and PlaybackSpeed 2.0 (`@2271`) rather than `Out`, binding `Finished_F322...` (`@2366`/`@2389`); that handler (`@2864`) branches on `bCoinShown` and can call `SetVisibility(1=Collapsed)` (`@2431`). `Out_INST` exists in the layout with 0 animation bindings and is not referenced by the probed bytecode; the intent of replaying `In` in PingPong mode at 2x during `End` is unresolved.

**[CONFIRMED] `GA_MainGameState_BustBartender`**: `@1596 CalcVictoryCoinReward` (on `BCS_MainGameSubsystem`) → `@1646 AddCoin(reward)`; `Delay(3)` (`@1687`); timeline `CurveFloat_WinItemDrop` (`@3758`) with `OnTimelineUpdate`/`OnTimelineFinished`; `MarkFamWon` (`@4349`); runs `CS_Battle_Win` (`@4429`); further delays 2 s / 2 s / 0.5 s. `CurveFloat_WinItemDrop` keys (in `curves.json`): `(Time 0.0, Value 0.0, cubic, tangent 9.4250555)` and `(Time 0.3, Value 1.0, cubic, tangent 0.2632757)`.

**[CONFIRMED] `WB_MainGame_Board_Score`** (score/alcohol HUD; CDO defaults: Name `FAM`, Score `47`, MAX `50`, color `FF00DC`, animations `Change`, `Change_OLD_INST`):

- `Initialize(InStatusComponent)` binds `OnUpdatedAlcohol`/`OnUpdatedAlcoholMax` (`@222`/`@286`), sets `TextBlock_Score = AlcoholCurrent` (`@328`), `TextBlock_MAX = AlcoholMax` (`@444`).
- On alcohol update: `CountUpCurrent = AlcoholPrevious`; `CountUpLength = abs(AlcoholCurrent - AlcoholPrevious)`; computes a `PlayRate` from `Change.GetEndTime()`, `CountUpLength`, and `MainGameRule.GetAlcoholUpdateEffectDuration(CountUpLength)` (`@1166`-`@1560`; fallback 1.0). The exact PlayRate algebra is **[UNRESOLVED]**. If `CountUpLength > 0`: `CountUpCount = 1`, calls `CountUp`.
- `CountUp` (`@1766`): steps `CountUpCurrent` by ±1 toward `AlcoholCurrent`; for each step plays `SC_MainGame_Board_Count_Up` or `SC_MainGame_Board_Count_Down` with `SetIntParameter("Index", CountUpCount)`, increments `CountUpCount`, calls `ShakeBoard` on `BP_Board_C`, updates `TextBlock_Score`, plays `Change` animation with computed PlayRate, updates `TextBlock_MAX`.

**[CONFIRMED] `WB_MainGame_DrinkDeckBonus`** (score popup; Heading default text key `SYS_05BTN_ING_010` "Challenge Bonus"; animations `FadeIn`, `FadeOut_INST`):

- Calls native `BCS_MainGameSubsystem.CalcDrinkDeckBonus(OutSumAlcohol, OutSpecialDrinkCount, OutSameAlcoholCount, OutBonusResult)` (`@60`).
- `TextBlock_Basic` = `Format("{Basic} : {Count}")` with `Basic = literal SYS_05BTN_ING_011` ("Base Score") and `Count = OutSumAlcohol` (`@400`–`@836`).
- `TextBlock_Special` = same format with `Basic = SYS_05BTN_ING_013` ("House Special") and `Count = OutSpecialDrinkCount * 5` (`@881`–`@1621`).
- `TextBlock_SameAlcohol` = `Format("{Basic} : {Rate}")` with `Basic = SYS_05BTN_ING_012` ("Type Bonus") and `Rate` selected from `OutSameAlcoholCount`: 0→`"0"`, 1→`"0"`, 2→`"x 1.5"`, 3→`"x 2"` (`@1812`–`@2737`).
- `TextBlock_CoinBonus` = `BCS_NumberDisplayLibrary.MakeSignedNumberText(OutBonusResult)` (`@2787`–`@2825`).
- If `OutSameAlcoholCount == 3`: `PlaySE(ChallengeBonus, 1.0)` (`@2871`–`@2915`).
- Plays `FadeIn` (`@2951`), managed SE `OpenInfoPanel` (`@3036`), binds culture-changed refresh (`@3166`), fades out (`@3263`) and removes itself (`@15`).
- **[UNRESOLVED]** the actual bonus formula is entirely in native `CalcDrinkDeckBonus`.

**[CONFIRMED] `WB_MainGame_DrinkResult`**: Bartender `GetLastDrink` → `DrinkedFam`; plays `JudgeBottleSlotin`; image updates + `Show Number Imager` per drink (Bartender values `ResultAlcohol`/`FinalAlcohol`); `FadeIn_Fam`; Player side mirrors it (`DrinkedPlayer`, `ResultAlcohol`) with `FadeIn_Player`.

**[CONFIRMED] `WB_OverkillBonus`**: only 3 exports; no functions and no widget tree in the layout JSON. CDO defaults: `BandBrush` texture `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi` (430×34), `TextFont = Font_Heading` size 20, `BandPosition (36, 290)`, `BandSize (430, 34)`. Native declares `BandBrush, TextFont, TextColor, BandPosition, BandSize, SlideInDuration, SlideInOffsetX, FadeOutDuration, BonusText`. Shown by event scripts with text `SYS_05BTN_ING_070` "Overkill Bonus". **[UNRESOLVED]** all runtime behaviour and formatting.

**[CONFIRMED] Coin flip widgets**: `WB_CoinFlip` selects flipbook via `CoinFlipAnimation` enum + `BCS_CoinFlipAssetLibrary.GetCoinFlipFlipbook`; fallback sets `bUseFallbackResult=true`, `bFallbackFront=RandomBool()`; `IsCurrentFront?` = fallback ? `bFallbackFront` : (frame in `[0,5)` or `frame >= 15`). `WB_CoinFlipResult` sets `Image_Coin` from `GetCoinFlipResultTexture(IsFront)` and plays `Start`. `BCS_CoinFlipAssetSettings` (DeveloperSettings) holds `Flipbooks : Map<Enum, SoftObject>`, `ResultTextureFront`, `ResultTextureBack`, `CoinFlipWidgetClass`, `CoinFlipResultWidgetClass` (values not extracted).

## 6. Rule and level constants that feed scoring

**[CONFIRMED] `DA_MainGameRule`** serializes 21 of its 51 declared properties. Key values: `InitialAlcoholMax=14`, `MaxSearchAvailableCount=4`, `SearchAvailableCountDenominator=5`, `SelfDestructUseCount=3`, `SelfDestructTrick=DA_SkillItemV2_0003`, `CheckSkillItem=DA_SkillItemV2_0001`, `InitialUnlockedDrinks=[DA_Drink_0010, DA_Drink_0020]`, 18 `FamSkillItemDataAssets`, 3 `EscapeSpecialSouls` (`Ice01..03`). 30 properties are un-serialized/unknown, including `InitialCoins`, `ChallengeInitialCoins`, `MaxCoins`, `HandDiscardCoinPerCard`, `OverkillAlcoholMargin`, `OverkillCoinPerAlcohol`, `MaxAlcoholMax`, `MaxPlayerLevelOverride`, `FinalLevelClearedScript`, `AlcoholUpdateEffectDuration`, `FamRuleGaugeMax`, `ChallengeUnlockEndingID`, `TripDeathEndingID`, `OneNightEndingCount`.

**[CONFIRMED] Deck/drink generation constants**:
- `DrinkDeckPatterns`: `{1 Strong, 2 Weak} w=45`, `{2 Strong, 1 Weak} w=45`, `{0 Strong, 3 Weak} w=5`, `{3 Strong, 0 Weak} w=5`.
- `DeckTemplates`: `DA_DeckTemplate00 Rate=60 3S/3W`; `01 Rate=40 4S/2W`; `02 (Rate unset) 5S/1W`; `03 (Rate unset) 6S/0W`.
- `DrinkTransformRules`: `DA_Drink_0010 → DA_Drink_0030 (Rate=30)` and `DA_Drink_0010 → DA_Drink_0040 (Rate=100)`, both `SourceType=SpecificDrink`, `SourceAlcoholType=Weak`, `bRequireTargetUnlocked=true`.

**[CONFIRMED] `BCS_GameLevelDataAsset` levels** (`game_levels.json`):

| Level | LevelIndex | RerollCostBase | Rounds (InternalLevel, FamTableLevel, FamAlcoholMax, Override) | AdvanceCondition | BGM thresholds | SearchBGM | FamSkillItems / Combos (base chance) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DA_GameLevel_01` | *(unset)* | *(unset)* | 3 rounds `(0,0,6..18,0)` i.e. 6/12/18 | enabled, `RequiredKeyItems=[Silver]` | 0→bgm020-1, 7→bgm020-2, 14→bgm020-4 | bgm070 | 5 / 0 *(base chance unset)* |
| `DA_GameLevel_02` | 2 | 20 | 3 rounds `(0,0,36/42/48,0)` | enabled, `RequiredKeyItems=[Gold]` | 0/14/27→bgm030-1/-2/-4 | bgm080 | 7 / 6 (0.4) |
| `DA_GameLevel_03` | 3 | 30 | 3 rounds `(0,0,66/72/78,0)` | enabled, `bRequireScriptApproval=true`, `RequiredKeyItems=[GoddessFragment]`, `RequiredLevelWinCount=3` | 0/21/41→bgm040-1/-2/-4 | bgm090 | 11 / 9 (0.7) |
| `DA_GameLevel_04` | 4 | 40 | 3 rounds `(0,0,108/138/168,0)` | enabled, `RequiredLevelWinCount=3` | 0/27/54→bgm050-1/-2/-4 | bgm100 | 14 / 15 (1.0) |
| `DA_GameLevel_05` | 5 | 50 | 99 rounds `(InternalLevel 1..12, FamTableLevel 1..3, FamAlcoholMax 6..258, override 0→60 at idx 10)` | enabled, `RequiredLevelWinCount=99` | 0/28/55→bgm060_1, bgm060_2, bgm060_4 | bgm140 | 14 / 0 *(base chance unset)* |

- `DA_GameLevel_03` also serializes `KeyItemsLostOnLevelStart=[Silver, Gold]` and `KeyItemsReturnedOnWin=[{LevelWinCount:3, KeyItems:[Silver, Gold]}]`. `DA_GameLevel_04` sets `SearchFamTexture=T_FAM_STAND2_I_TYPEA`, `LevelLook=DA_LevelLook_L4`; `DA_GameLevel_05` lookup fields absent.
- `DA_GameLevel_05` run-length structure: idx 0–7 IL1 FT1 A6–13 OV0; 8–9 IL2 FT1 A23–24 OV0; 10–16 IL2 FT1 A25–31 OV60; 17–25 IL3 FT1 A42–50; 26–34 IL4 FT2 A62–70; 35–43 IL5 FT2 A83–91; 44–52 IL6 FT2 A105–113; 53–61 IL7 FT3 A128–136; 62–70 IL8 FT3 A152–160; 71–79 IL9 FT3 A177–185; 80–88 IL10 FT3 A203–211; 89–97 IL11 FT3 A230–238; 98 IL12 FT3 A258 (all OV60 after idx 10). Total 99.
- **[UNRESOLVED]** `VictoryCoinMultiplier` is un-serialized in all 5 levels; `ChallengeSkipOptions`, `SoulDropCount`, `UniqueSoulDrawRate`, `SoulSpotCandidates`, `RandomFamSkillPairCostPercent` are un-serialized in all 5. `DA_GameLevel_01` is treated as level 1 only by array order/inference (LevelIndex absent).

**[CONFIRMED] Skill item ranks / draw rates** (`DA_SkillItemV2_0001..0010`, 4 rank thresholds each; labels `Lv. 1 / Lv. 2 / Lv. 3 / Lv. MAX`):

| ID | Name | RequiredAlcohol | RandomDrawRate | HandCountDrawDecay | RankRequiredAlcohol | Flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Check | 1 | 70 | — | [1, 13, 25, 37] | bRequiresUnopenedGlass |
| 2 | Double-Fist | 2 | 20 | 0.7 | [2, 14, 26, 38] | — |
| 3 | Cool Off | 2 | 10 | 0.7 | [2, 14, 26, 38] | — (also `SelfDestructTrick`) |
| 4 | Demon's Blessing | 10 | — | — | [10, 22, 34, 46] | bIsSpecial |
| 5 | Bell of Confusion | 10 | — | — | [10, 22, 34, 46] | bIsSpecial, bNoFadeOnMovieFinish |
| 6 | Breakthrough | 2 | — | — | [2, 14, 26, 38] | bIsSpecial |
| 7 | Doping | 1 | — | — | [1, 13, 25, 37] | bIsSpecial |
| 8 | Heaven or Hell | 2 | — | — | [2, 14, 26, 38] | bIsSpecial |
| 9 | Pukey Kiss | *(unset)* | — | — | [-4, -3, -2, -1] (`OffsetFromAlcoholMax`) | bIsSpecial |
| 10 | Resetting Shot | 2 | — | — | [2, 14, 26, 38] | bIsSpecial |

Other 11 assets: buff/debuff `DA_SkillItemV2_0101..0104`, `0201..0204`; key items `DA_SkillItem_0006/0007/0008` (Silver/Gold/Fam keys). Trick UI strings: `SYS_05BTN_MNU_051` "Required Intoxication: {0}", `SYS_05BTN_ING_021` "Required Intoxication", `SYS_05BTN_MNU_050` "???", `SYS_05BTN_MNU_030` "NEW".

## 7. Event scripts, endings and coins

**[CONFIRMED] Event scripts (67 relevant command instances extracted across scripts)**:

- `CS_Search_Rabbit`: `AddCoin Amount=50` — the only decoded script with an explicit numeric coin amount.
- `CS_Battle_Win`, `CS_Battle_Draw`, `CS_EVENT_010_00`, `CS_EVENT_110_00`: run `BP_ChobiCommand_AddCoinBattleWin_C` and/or `BP_ChobiCommand_HideCoinUI_C`, whose classes are generic unknowns with no mapped schema fields. Win scripts also run `ShowOverkillBonus(Text=SYS_05BTN_ING_070)`, `HideOverkillBonus`, `ShowLevelUp`, `TiltBoard`, `StartSearchMode`; conditions `BCS_ChobiCondition_FamOverkill`.
- `CS_Battle_Draw` (BustBoth): `AddCoinBattleWin_C` + `HideCoinUI_C` + `RestartMainGame`.
- `CS_Battle_Lose`: `StartSearchMode(Win=false)`, no `AddCoin`.
- `CS_Search_FamTalk_Normal`: `AdvanceChallengeRounds Count=10` and `SetChallengeBGMLevel` commands.
- `CS_Search_StartFromLose`: `ShowLevelUp`.
- World/rule text hints (design intent, not code): `SYS_01RUL_01_01` coins earned/spent doubled, `_02_01` tripled, `_05_01` House Special twice as likely, `_14_01` Overkill = exceeding Max Intoxication by +10 and non-Overkill resets Femme to Max-6, `_17_01` Max Intoxication −10 unless drink stronger; `SOULS_COMMON_MISER01_TEXT` coins gained doubled next round; `SOULS_SILVER01/GOLD01_TEXT` max hand size +1. `BCS_MainGameSubsystem` declares `CoinGainedMultiplier`, `CoinUsedMultiplier`, `FamCoinGainedMultiplier`.
- `BP_SkillEffect_AddCoin`: `RandomIntegerInRange(CoinMin, CoinMax)` → `AddCoin`.

**[CONFIRMED] Endings** (11 entries; `BCS_ChobiCommand_AchieveEnding` + `ShowEnding`):

| ID | Script | Name key / English | Heading | ShowEnding notes | Follow-up |
| --- | --- | --- | --- | --- | --- |
| 1 | `CS_Battle_GameOver` | END_000 PERDITION | BAD END | Fade 0.3 | — (runs on game-over) |
| 2 | `CS_EVENT_100_00` | END_010 LUSSURIA | BAD END | Fade 0.3 | ShowGrowthScreen(RetryText=`SYS_05BTN_END_020` "Continue") |
| 3 | `CS_EVENT_END02_00` | END_020 RIVEDER LE STELLE | TRUE END? | Fade 0.3 | ShowGrowthScreen(Continue) |
| 4 | `CS_EVENT_END03_00` | END_030 COCYTUS | BAD END | Fade 0.3 | ShowGrowthScreen(Continue) |
| 5 | `CS_EVENT_END05_00` | END_040 DARLING DIED | BAD END | Fade 0.0 | ShowGrowthScreen(Continue) |
| 6 | `CS_EVENT_END06_00` | END_050 SELF-POLLUTION | BAD END | Fade 0.3 | ShowGrowthScreen(Continue) |
| 7 | `CS_EVENT_END07_01` | END_060 PANDORA'S BOX | BAD END | Fade 0.3 | ShowGrowthScreen(Continue) |
| 8 | `CS_EVENT_END08_00` | END_070 BEHOLD, HELL IS WITHIN YOU | BAD END | Fade 0.3 | ShowGrowthScreen(Continue) |
| 9 | `CS_EVENT_END09_00` | END_080 GODDESS REGAINED | TRUE END | Fade 0.3 | ShowGrowthScreen(Continue) |
| 10 | `CS_EVENT_END10_00` | END_090 PARADISE LOST | HAPPY END | Fade 0.3, Layout=Full, Zoom=1.55, FocusX=0.458, FocusY=0.425 | ShowGrowthScreenLeftOnly |
| 11 | `CS_EVENT_CHALLENGE_100_00` | END_100 A TOAST TO HELL | HAPPY END | Fade 0.0, Layout=Full | ShowGrowthScreenLeftOnly |

`WB_Ending` has no layout animations; defaults `NameText="PERDITION"`, `HeadingText="BAD END"`.

## 8. Audio triggers

All waves below are BINKA 48 kHz stereo under `/Game/Bacchus/Audio/SE/` per `cues.json`:

| Asset | Trigger | Duration (s) |
| --- | --- | --- |
| `ExpGauge_Loop` (looping) | `WB_GameOver_Gauge` gauge tick loop (owner `ProgressBar`) | 0.625 |
| `ExpGauge_Stop` | gauge finish after `StopManagedSEOfOwner(ProgressBar)` | 0.17177083 |
| `LevelUp` | gauge level-up (`@1608`; skip path `@3615`) | 2.21875 |
| `LevelCountUp` | gauge level-up (`@1714`; skip path `@3508`) | 1.53125 |
| `StatUp` | `WB_GameOver_StatusUp` Update changed-value branch (`@579`) | 1.513 |
| `SwitchPhase` | `BP_MainGame_AudioDirector` on main-game/search phase start | 1.8279583 |
| `ChallengeBonus` | `WB_MainGame_DrinkDeckBonus` when `OutSameAlcoholCount==3` (`@2915`) | 1.4378333 |
| `JudgeBottleSlotin` | `WB_MainGame_DrinkResult` (bartender + player) | 0.92266667 |
| `GainCoins` / `LoseCoins` | `WB_Coin` On Update Coin, selected by `IsLose` | 1.5 / 1.7572708 |
| `CancelSelected` | `WB_TrickList.ReturnSound` default | 0.6446875 |
| `FocusButton` | `WB_DifficultyCard` / `WB_TrickList_Card` navigated sound default | 0.2415 |

SoundCues `SC_MainGame_Board_Count_Up` and `SC_MainGame_Board_Count_Down` (`/Game/Bacchus/Audio/SE/SoundCue/`, class `SC_SE`, duration 0.5 s) are SoundNodeSwitch graphs on integer `Index` selecting `Baccuhs_NumberUp_1..9` / `Baccuhs_NumberDown_1..9`; `WB_MainGame_Board_Score` sets `Index = CountUpCount`.

## 9. Save and progression fields

**[CONFIRMED]** `BCS_SaveGame` properties include `Difficulty (EBCS_Difficulty)`, `RunAlcoholConsumed`, `Coins`, `PlayerLevel`, `TotalXP`, `GameLevel`, `LevelWinCount`, `ClearRoundIndex`, `ChallengeMaxStartedInternalLevel`, `ChallengeBattleRound`, `bChallengeBattleUsesLevel4`, `ChallengeBGMGameLevel`, `EachRoundWinCounts`, `AchievedEndingIDs`, `EndingIDsReachedThisRun`, `UnlockedDrinkIDs`, `CurrentSkillItemIDs`, `SkillItemRanks`, `SeenSkillRanks`, `LP`, `InitialActiveTrickCount`, `PersistentAlcoholMaxBonus`. Note: `save_schema.json` scan does not list `Difficulty`, but `b20_token_evidence.json` (native property reflection) does; recorded as a discrepancy.

**[CONFIRMED]** `BCS_PlayerProgressSubsystem` declared state: `CurrentCoins`, `CurrentPlayerLevel`, `CurrentTotalXP`, `CurrentRunAlcoholConsumed`, `CurrentLP`, `CurrentMaxLP`, `CurrentAlcoholMax`, `CurrentGameLevel`, `CurrentRound`, `ClearedRound`, `CurrentLevelWinCount`, `InitialActiveTrickCount`, `InitialActiveTrickCountBonus`, `PersistentAlcoholMaxBonus`, `CurrentSoulCapacity`, `CurrentSoulVariety`, `CurrentEachRoundWinCounts`; delegates `OnCoinChanged`, `OnXPChanged`, `OnLevelUp`, `OnEndingAchieved`, etc. Methods observed at call sites (all native): `StartNewGameWithDifficulty`, `PrepareNormalContinueFromTitle`, `StartChallengeFromTitle`, `GetLP`, `AddCoin`, `MarkFamWon`, `GetRunAlcoholConsumed`, `AddBattleXP`, `GetLevelUpParamDiff`, `SetCurrentRoundIndex`, `AchieveEnding`, `GetCoin`, `GetPlayerLevel`, `GetTotalXP`, `GetMaxPlayerLevel`, `GetDifficulty`, `GetCumulativeXPTable`, `GetLevelParams`, `ResetProgressForNewGame`, `AsyncSaveData`.

## 10. Hypotheses (not yet confirmed)

| ID | Topic | Hypothesis | Cheapest verification |
| --- | --- | --- | --- |
| H1 | XP table | **RESOLVED (p72)** native `0x144E0A7B0`: wrapping int32 prefix sum of Normal/Hard column (Hard negative falls back to Normal), empty when subsystem table is null, stops at first missing level | Confirmed in `src/gameplay/scoring.cpp` + `p72_rule_vectors` |
| H2 | Level indexing | **RESOLVED (p72)** native `0x144E0B670`: row count or 20 fallback, clamp `>=1`, override capped `min(base, override)` only when override `>=1` | Confirmed in `src/gameplay/scoring.cpp` + `p72_rule_vectors` |
| H3 | Run XP | XP comes from `AddBattleXP(GetRunAlcoholConsumed())`; Hard uses Hard column and possibly un-serialized `XPMultiplier` | Native `AddBattleXP`; save before/after run |
| H4 | Growth rows | `GetLevelParams(level)` returns current-level stat rows; `GetLevelUpParamDiff(old,new)` returns per-parameter old/new rows | Native methods; runtime growth screen capture |
| H5 | LP column | Table `LP` is additive/delta (0 at Lv 1–2) on top of a base life count, or native base LP exists elsewhere | Native `GetLP` / fresh-save LP value |
| H6 | Hard scope | Hard uses Hard XP column + serialized HardModifiers; other 7 modifiers unknown (possibly 1.0) | Read CDO defaults in original build |
| H7 | Coin reward | `CalcVictoryCoinReward` combines alcohol/score with per-level `VictoryCoinMultiplier` (un-serialized), possibly overkill knobs; `AddCoin` applies gained multipliers | Decompile `CalcVictoryCoinReward`/`AddCoin`; instrumented run |
| H8 | Deck bonus | `OutBonusResult` = some composition of `OutSumAlcohol`, `5 * OutSpecialDrinkCount`, and `1 / 1 / 1.5 / 2` same-alcohol factor (exact composition native) | Decompile `CalcDrinkDeckBonus`; controlled combo test |
| H9 | Overkill | Threshold is Max Intoxication +10 (text), checked by `BCS_ChobiCondition_FamOverkill` (Fam side) and rewarded via native coin formula + `WB_OverkillBonus` | Decompile condition/widget/coin native code |
| H10 | Lose/draw coins | Lose grants no direct coin command; Draw runs `AddCoinBattleWin_C` before `RestartMainGame`; `BustPlayer` LP>0 `RandomBool` flip decides branch consequences | Decode `BP_ChobiCommand_AddCoinBattleWin_C`; runtime draw/lose test |

## 11. Unresolved and next extraction steps

**Unresolved now** (p72 resolved only U01 `GetCumulativeXPTable` and U02 `GetMaxPlayerLevel`; U03–U20 remain): remaining `BCS_PlayerProgressSubsystem` / `BCS_MainGameSubsystem` / `BCS_GrowthScreenWidget` / `BCS_DifficultySelectDialog` / `BCS_OverkillBonusWidget` / `BCS_CoinFlipAssetLibrary` native methods (`CalcLevelForXP 0x144E07FB0`, `GetLevelParams 0x144E0B060`, `GetLevelUpParamDiff 0x144E0B1C0`, `GetDifficultyPreview 0x144E0ABB0`, `AddBattleXP 0x144E05570`, `GetEffectiveTotalXP 0x144E0AD70`, `GetDifficulty 0x144E0AAD0`, `CalcDrinkDeckBonus 0x144DECDE0`, `CalcVictoryCoinReward 0x144DED2B0`, `IsFamOverkill 0x144DF26B0`, `MakeSignedNumberText 0x144E57270` are located but not yet implemented in `src/gameplay/scoring.cpp`); `BP_ChobiCommand_AddCoinBattleWin_C` and `HideCoinUI_C` graphs; 30 un-serialized `DA_MainGameRule` props; 7 un-serialized `BCS_DifficultyModifiers` fields; per-level un-serialized fields (notably `VictoryCoinMultiplier`); `Difficulty` save-schema discrepancy; exact `PlayRate` algebra in `WB_MainGame_Board_Score`; semantic intent of the `In` PingPong/2.0 animation during `WB_Coin.End` and its unreferenced `Out_INST`.

**Next extraction steps (concrete)**:

1. Implement the remaining located `BCS_PlayerProgressSubsystem` natives in `src/gameplay/scoring.cpp` (priority: `GetLevelParams 0x144E0B060`, `GetLevelUpParamDiff 0x144E0B1C0`, `AddBattleXP 0x144E05570`, `GetEffectiveTotalXP 0x144E0AD70`, `CalcVictoryCoinReward 0x144DED2B0`, `CalcDrinkDeckBonus 0x144DECDE0`, `IsFamOverkill 0x144DF26B0`, `MakeSignedNumberText 0x144E57270`) and remove their `ScoringHooks` entries.
2. Decompile `BCS_MainGameSubsystem.CalcVictoryCoinReward` and `CalcDrinkDeckBonus`; capture outputs for controlled drink combos to verify H7/H8.
3. Extract bytecode for `BP_ChobiCommand_AddCoinBattleWin_C` and `BP_ChobiCommand_HideCoinUI_C` with the existing state-probe pipeline (they are currently `generic_unknown` in `event_command_handlers.json`).
4. Decompile `BCS_OverkillBonusWidget` native methods and `BCS_ChobiCondition_FamOverkill` to obtain slide/fade timings, `BonusText` format and threshold.
5. Dump CDO defaults/constructor values for `BCS_MainGameRuleDataAsset`, `BCS_DifficultyModifiers`, and `BCS_GameLevelDataAsset` (all five levels) to recover un-serialized props (coin/overkill/multiplier defaults).
6. Run a runtime validation matrix on the original build (fresh Normal, fresh Hard, level-up, bartender bust, player bust at LP>0 and LP==0, draw, each ending): record SaveGame values (`Coins`, `TotalXP`, `PlayerLevel`, `RunAlcoholConsumed`, `LP`) before/after and the growth-screen rows and coin animation.
7. Runtime-verify UI/audio details: board count-up `Index` range, `WB_Coin.End` animation behaviour (`In` PingPong/2.0 vs unused `Out_INST`), exact `ExpGauge` start/stop/finish ordering, and whether `OnFinishUpdate` fires before the `ExpGauge_Stop` sound in normal play.
