# Save data, settings and persistence clues (task b08)

Clean-room analysis of the original Windows Steam build of **PUKEY GODDESS SHOT TRICK**
(project version `1.0.2`, Steam AppID `4150720`). Sources are limited to
`C:\dgps4-cache\original` and public tooling. No iOS-port artifacts were read, and all EOS
credential values are redacted.

- Machine-readable schema: [`analysis/gameplay/save_schema.json`](../../analysis/gameplay/save_schema.json)
- Deterministic scanner/verifier: [`tools/gameplay/scan_save_clues.py`](../../tools/gameplay/scan_save_clues.py)
- Verification result: `verified evidence entries: exe=560 config=158 utoc_asset=13; invariants=36; errors=0` (`SCHEMA VERIFICATION: OK`)

## 1. Evidence base

### 1.1 Original artifacts

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `exe` | 151393064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `utoc` | 849459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `pak` | 592471391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `steam_achievements_json` | 8110 | `5219e575021e2e45a2ce104b67c6e62b5acccc2cc74c65750e3a07888afbfa18` |
| `steam_stats_json` | 3063 | `75a081d01e616100dad84fbe421f32ae0763d485143d7333138def63972ee52e` |
| `steam_supported_languages_txt` | 117 | `4e615a6d24bf669bb98fdcc4bcb9f6268e439236d6dbbfcffe145f5de849edd2` |
| `steam_configs_user_ini` | 89 | `ea5f9134c822d7d2ef9bc79d2a7a66891bd47d3160a2807973f0c5d4634e9a2f` |
| `steam_configs_app_ini` | 77 | `94519819d97c8e627e655266721bba7104eae23dc0076d889ac3480a3e319419` |
| `steam_appid_txt` | 8 | `f609cbc5e0005ddcec8b4446c55d70f6ebd645b467d33db8dba839f2ed607feb` |
| `steam_input_vdf` | 2961 | `008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4` |

### 1.2 Config files extracted from the IoStore pak with `repak` (v11, 4,633 entries, 70 `.ini` entries)

| Entry | Bytes | Lines | SHA-256 |
|---|---:|---:|---|
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultEngine.ini` | 31594 | 279 | `ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8` |
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultGame.ini` | 52843 | 671 | `186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881` |
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultGameplayTags.ini` | 8199 | 92 | `bea22fc4d7e5c94100ceccbf74c68ca067566cf55a1a9393c7602e9c48a239d3` |
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultInput.ini` | 8954 | 84 | `846ec0925e84ef78b0e1390b87b846c2efa2fd1401c3e84da4890765b107b1cb` |
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultScalability.ini` | 1556 | 49 | `1dec35eafb3166487772b9fef03e5d5e217734c4fd20aa3c4264500bae76f9bd` |
| `PUKEY_GODDESS_SHOT_TRICK/Config/DefaultUINavSettings.ini` | 194 | 7 | `caaceb01e1b06acef0345d18dd6a331e73b48da835a472bf17ea1627a9a6a817` |
| `Engine/Config/BaseGameUserSettings.ini` | 64 | 2 | `0e5af97f1f324c64c59328aee32c15d0b42c5fc0f12e2ee8c4384347c6720fea` |

### 1.3 Classification used in this document and in the JSON

- **confirmed** - the exact name, value, config line, filename literal or class mapping was
  directly observed in the original PC artifacts (Shipping exe strings, pak configs, utoc
  asset refs, Steam settings). `confirmed` does **not** mean the UE binary struct offset was
  decoded; per-field type/default/owner entries are labelled as hypotheses.
- **hypothesized** - persistence membership, ownership, type, default or slot usage was inferred
  from string clustering, naming, accessor methods, or UE conventions. The name can be an
  observed string (runtime candidate) or an inferred name that was not observed (`FrameRateIndex`,
  `saved_language`, etc.).
- **unknown** - no direct evidence located.

Totals in the JSON: **144 confirmed fields**, **50 hypothesized observed fields**, **6 inferred
hypothesized fields** (200 field entries total), plus 35 achievement definitions, 53 stat
definitions, 15 supported languages, 20 file/literal entries, 14 classes and 24 save API tokens.

## 2. Key findings

### 2.1 Do original save paths/names appear as `UC_*` names?

**No.** Counts from the scan:

| Check | Result |
|---|---|
| Shipping exe ASCII `UC_` occurrences | 0 |
| Shipping exe UTF-16LE `UC_` occurrences | 0 |
| `.utoc` ASCII / UTF-16LE `UC_` occurrences | 0 / 0 |
| `.utoc` asset refs (unique printable `*.uasset|umap|ubulk|uexp`) | 5,335 refs (4,155 `.uasset`, 4,177 unique stems), 0 containing `UC_` |
| `repak list` entries / paths containing `UC_` | 4,633 / 0 |
| `.sav` entries inside pak | 0; `Engine/Config/BaseGameUserSettings.ini` is the only `GameUserSettings.ini` entry |
| Raw pak byte occurrences of `UC_` | 32, **not meaningful**: payloads are compressed/encrypted; the authoritative listing has none |

The only `.sav`-shaped filename literal in the game module is `AchievementPending_EOS.sav`
(wide string `0x793a530`, EOS pending-achievement queue). No game save slot-name literals were
found. `SystemData` (wide `0x7939c88`) is the only candidate system-save identifier.

### 2.2 Persistence containers discovered

| Container | Direct evidence | Classification | Notes |
|---|---|---|---|
| `BCS_SaveGame` (`UBCS_SaveGame`) | UClass wide `0x78e4220`, reflection `0x79196e8`; redirect `BCS_SaveGame.ClearRound -> ClearRoundIndex` (`DefaultEngine.ini:146`); save API/field clusters | class + `ClearRoundIndex` confirmed; fields confirmed by name; layout hypothesized | Normal-mode (`NormalSaveData`) and challenge-mode (`ChallengeSaveData`) payloads; embeds `SearchState` (`BCS_SearchSaveState`). Slot/file name is not present as a game literal. |
| `BCS_SystemSaveGame` (`UBCS_SystemSaveGame`) | UClass wide `0x7926918`, reflection wide `0x7930f40`; nearby `SystemData` wide `0x7939c88` | class confirmed by name; contents hypothesized | No extra UPROPERTY-name cluster found next to class strings. |
| `BCS_GameUserSettings` | `GameUserSettingsClassName = /Script/Bacchus.BCS_GameUserSettings` (`DefaultEngine.ini:79`); UClass wide `0x78d37d0`, reflection wide `0x79059e0`; field cluster `0x78d1ad8..0x78d1ec8`; `BCS_UserSettingsSubsystem` | class mapping + field names confirmed; layout/INI mechanism hypothesized | Inherits engine `UGameUserSettings` (`/Script/Engine.GameUserSettings`); likely persisted through the standard `GameUserSettings.ini` path (runtime-generated, not present in the pak). |
| `BCS_AchievementSubsystem` + records | class wide `0x784aed0` / `0x78568a0`; `BCS_AchievementRecord`, `BCS_AchievementStatRecord`, definitions; 35 achievements / 53 stats (`DefaultGame.ini:561-651`); Steam metadata matches | definitions confirmed; record layout hypothesized | Steam backend (`BCS_AchievementBackend_Steam`) + EOS backend (`BCS_AchievementBackend_EOS`); `AchievementPending_EOS.sav` is the EOS retry queue literal. |
| `BacchusBenchmarkInProgress.txt` | wide literal `0x7939b48`; errors `previous benchmark did not finish` (`0x7939d40`), `benchmark result is invalid` (`0x7939d88`) | filename confirmed | Temporary benchmark crash marker; results likely live in benchmark fields on user settings (hypothesized). |

### 2.3 Save paths, slot names and config facts

- `DefaultEngine.ini:268`: `SaveGameSystemModule = MySaveModule` (custom save-game system module).
  The module name is confirmed in config; its runtime behavior and storage path are not decoded.
- Engine generic strings appear only in engine/plugin regions: `%sSaveGames/%s.sav` (wide
  `0x705ece0`), `SaveGames/` (`0x705ecb8`), `*.sav` (`0x705ecd0`), `GetSaveSlotName`
  (`0x6ecd808`), `SaveSlotName` (`0x6ed09d0`), `InputSettingsSaveSlotName` (`0x758e6a0`).
  These are generic UE defaults, not game slot names.
- Game-region literals: `AchievementPending_EOS.sav`, `BacchusBenchmarkInProgress.txt`,
  `SystemData`, `NoLanguageSelect`, `LastWindowTitle`. No `NormalSave.sav`/`ChallengeSave.sav`/
  `Settings.sav` literal exists.
- CoreRedirects (`DefaultEngine.ini:146-148`):
  `BCS_SaveGame.ClearRound -> BCS_SaveGame.ClearRoundIndex`;
  `BCS_PlayerProgressSubsystem.CurrentClearRoundIndex/ClearedRoundIndex -> ClearedRound`.
- `DefaultUINavSettings.ini:4`: `EnhancedInputContext=/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu`.
- `DefaultInput.ini` contains only axis mappings; `DefaultScalability.ini` contains quality groups;
  neither holds user save fields.
- Gallery/collection clues: no `Gallery` or `Collection` asset name exists in the utoc. Persistence
  clues are `SeenPaintingIDs`, `AcquiredTipIDs`/`ReadTipIDs`, `AchievedEndingIDs`/
  `EndingIDsReachedThisRun`, `EachRoundWinCounts`/`OneNightCount`, plus utoc assets
  `CS_Search_Painting_Bar/FamRoom/Toilet`, `DA_Tips`, `WB_TipsList`, `WB_TipsList_Entry`,
  `T_ENDING_*`, `DA_LocalizeTextData_Trophy` (observed manually; not part of the automated
  evidence count). No separate gallery-unlock container was identified.

## 3. SaveGame schema (`BCS_SaveGame`)

Owner evidence: UClass/reflection exe(w) 0x78e4220, exe(w) 0x79196e8;
redirect DefaultEngine.ini:146; normal/challenge payload
tokens exe 0x78f8a00, exe 0x78f8a20.
The redirects are the only property-ownership facts directly confirmed by config. Other field
names are observed strings in the save cluster; ownership/type/default remain hypotheses.

### 3.1 Confirmed-name progress/unlock fields (33)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `SaveDataVersion` | confirmed | exe 0x78e0680 | int32 (hypothesized) | Save schema version used for migrations |
| `LastSavedTime` | confirmed | exe 0x78e1ec8, exe 0x78fd5c0 | FDateTime or int64 ticks (hypothesized) | Timestamp of last save; exposed via GetLastSavedTime |
| `ClearRoundIndex` | confirmed | exe 0x78e0748, DefaultEngine.ini:146 | int32 (hypothesized) | Cleared round index (renamed from ClearRound) |
| `UnlockedDrinkIDs` | confirmed | exe 0x78e0e70 | TArray<int32> or TSet<int32> (hypothesized) | IDs of unlocked drinks (collection/unlock progress) |
| `CurrentSkillItemIDs` | confirmed | exe 0x78e0e88 | TArray<int32> (hypothesized) | Skill item IDs currently owned in the run |
| `AchievedEndingIDs` | confirmed | exe 0x78e1088 | TArray<int32> or TSet<int32> (hypothesized) | Ending IDs achieved across saves |
| `EndingIDsReachedThisRun` | confirmed | exe 0x78e10a0 | TArray<int32> (hypothesized) | Ending IDs reached in the current run |
| `AcquiredTipIDs` | confirmed | exe 0x78e14c0 | TArray<int32> or TSet<int32> (hypothesized) | Tip IDs acquired (collection/gallery clue) |
| `ReadTipIDs` | confirmed | exe 0x78e1518 | TArray<int32> or TSet<int32> (hypothesized) | Tip IDs already read |
| `SeenPaintingIDs` | confirmed | exe 0x78e15c0 | TArray<int32> or TSet<int32> (hypothesized) | Painting/gallery IDs already viewed |
| `OwnedKeyItemIDs` | confirmed | exe 0x78e1fd8 | TArray<int32> (hypothesized) | Key item IDs currently owned |
| `EverAcquiredKeyItemIDs` | confirmed | exe 0x78e2090 | TArray<int32> or TSet<int32> (hypothesized) | Key item IDs ever acquired |
| `PendingNextRoundSoulIDs` | confirmed | exe 0x78e2138 | TArray<int32> (hypothesized) | Soul IDs queued for the next round |
| `RecentAcquiredSoulIDs` | confirmed | exe 0x78e21e0 | TArray<int32> (hypothesized) | Recently acquired soul IDs |
| `AcquiredSoulCounts` | confirmed | exe 0x78e1ef0, exe 0x78e1f30 | TMap<key,int32> (hypothesized) | Soul acquisition counter map |
| `EachRoundWinCounts` | confirmed | exe 0x78e0de0, exe 0x78e0df8 | TMap<key,int32> (hypothesized) | Win counter map by round |
| `SearchState` | confirmed | exe 0x78e22d8, exe 0x78dda30 | BCS_SearchSaveState struct (hypothesized) | Embedded search-mode state snapshot (struct BCS_SearchSaveState) |
| `bHasSeenFamRuleSuggest` | confirmed | exe 0x78e11b0 | bool | Onboarding flag: fam rule suggestion shown |
| `bHasSeenDrinkDeckHelp` | confirmed | exe 0x78e1248 | bool | Onboarding flag: drink deck help shown |
| `bHasSeenFirstPlayHelp` | confirmed | exe 0x78e12d0 | bool | Onboarding flag: first-play help shown |
| `bHasSeenLevelHelp` | confirmed | exe 0x78e1320 | bool | Onboarding flag: level help shown |
| `bHasSeenFamTrickHelp` | confirmed | exe 0x78e13b8 | bool | Onboarding flag: fam trick help shown |
| `bHasAcquiredRabbitMemo` | confirmed | exe 0x78e1460 | bool | Flag: rabbit memo acquired |
| `bHasPressedChallengeButton` | confirmed | exe 0x78e16d8 | bool | Flag: challenge button pressed at least once |
| `OneNightCount` | confirmed | exe 0x78e17e8 | int32 (hypothesized) | Counter for 'one night' playthroughs |
| `Coins` | confirmed | exe 0x78e19e8 | int32 (hypothesized) | Meta currency balance (coins) |
| `PlayerLevel` | confirmed | exe 0x78e1ba0 | int32 (hypothesized) | Player level |
| `TotalXP` | confirmed | exe 0x78e1c00 | int32 (hypothesized) | Accumulated experience |
| `ChallengeMaxStartedInternalLevel` | confirmed | exe 0x78e0a08 | int32 (hypothesized) | Challenge mode: highest internal level started |
| `ChallengeBattleRound` | confirmed | exe 0x78e0b00 | int32 (hypothesized) | Challenge mode: battle round |
| `bChallengeBattleUsesLevel4` | confirmed | exe 0x78e0ca0 | bool | Challenge mode: battle uses level 4 |
| `ChallengeBGMGameLevel` | confirmed | exe 0x78e0d08 | int32 (hypothesized) | Challenge mode: BGM game level |
| `RunAlcoholConsumed` | confirmed | exe 0x78e1d48 | int32/float (hypothesized) | Alcohol consumed in the current run |

### 3.2 Hypothesized transient/runtime candidates (39; not assumed persisted)

These tokens sit in the main-game/runtime clusters near save code (`0x78e7xxx..0x78f9xxx`, plus
five run/transient flags inside the main cluster). Persistence membership is hypothesized;
the clean-room runtime should recompute them unless playtesting proves a resume need.

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `WasTrickAfterCheerScriptPlayedThisTurn` | hypothesized | exe 0x78e0ef0 | bool | Per-turn trick/cheer script flag (likely transient) |
| `WasTrickUsedThisRound` | hypothesized | exe 0x78e1c58 | bool | Per-round trick-used flag (likely transient) |
| `bHasWonAgainstFam` | hypothesized | exe 0x78e18d0 | bool | Run flag: won against fam |
| `bBarDrinkBonusPending` | hypothesized | exe 0x78e1de8 | bool | Run flag: bar drink bonus pending |
| `bFamRoomMorningTalkPending` | hypothesized | exe 0x78e1768 | bool | Run flag: fam room morning talk pending |
| `FirstUsedTrickSkillItemID` | hypothesized | exe 0x78e7ae8 | int32 (hypothesized) | ID of first used trick skill item |
| `OneNightEndingCount` | hypothesized | exe 0x78e7d90 | int32 (hypothesized) | Ending count for one-night runs |
| `LevelWinCount` | hypothesized | exe 0x78e7f98 | int32 (hypothesized) | Win count for the current level |
| `KeyItems` | hypothesized | exe 0x78e8018 | TArray/map (hypothesized) | Runtime key item list/map |
| `KeyItemCache` | hypothesized | exe 0x78f9000, exe 0x78f9010 | TMap (hypothesized) | Key item cache map |
| `CurrentCoins` | hypothesized | exe 0x78f7f00 | int32 (hypothesized) | Runtime current coins mirror |
| `CurrentPlayerLevel` | hypothesized | exe 0x78f80b8 | int32 (hypothesized) | Runtime current player level mirror |
| `CurrentTotalXP` | hypothesized | exe 0x78f80f0 | int32 (hypothesized) | Runtime current total XP mirror |
| `CurrentLevelWinCount` | hypothesized | exe 0x78f82a8 | int32 (hypothesized) | Runtime current level win count |
| `CurrentGameLevel` | hypothesized | exe 0x78f7ac0 | int32 (hypothesized) | Runtime current game level |
| `InternalLevel` | hypothesized | exe 0x78ec180 | int32 (hypothesized) | Runtime internal level |
| `FamTableLevel` | hypothesized | exe 0x78ec190 | int32 (hypothesized) | Runtime fam table level |
| `LevelRoundIndex` | hypothesized | exe 0x78ee5a0 | int32 (hypothesized) | Runtime level round index |
| `CurrentRunAlcoholConsumed` | hypothesized | exe 0x78f8150 | int32 (hypothesized) | Runtime alcohol consumed this run |
| `ClearedRound` | hypothesized | exe 0x78f8270 | int32 (hypothesized) | Runtime cleared round mirror (see redirect for subsystem property) |
| `CurrentEachRoundWinCounts` | hypothesized | exe 0x78f8420, exe 0x78f8460 | TMap (hypothesized) | Runtime per-round win counts map |
| `SearchAssignments` | hypothesized | exe 0x78f8da8, exe 0x78f8de0 | TMap (hypothesized) | Runtime search assignments map |
| `SkillItemRanks` | hypothesized | exe 0x78f87c0, exe 0x78f87f8 | TMap (hypothesized) | Runtime skill item ranks map |
| `SeenSkillRanks` | hypothesized | exe 0x78f88c0, exe 0x78f8938 | TMap (hypothesized) | Runtime seen skill ranks map |
| `SkillItemCache` | hypothesized | exe 0x78f8b78, exe 0x78f8b88 | TMap (hypothesized) | Runtime skill item cache map |
| `DrinkCache` | hypothesized | exe 0x78f8a80, exe 0x78f8ae0 | TMap (hypothesized) | Runtime drink cache map |
| `SoulCache` | hypothesized | exe 0x78f8f28, exe 0x78f8fa8 | TMap (hypothesized) | Runtime soul cache map |
| `KeyItemsReturnedThisWin` | hypothesized | exe 0x78f8bb8 | int32/array (hypothesized) | Runtime key items returned this win |
| `KeyItemsSpitThisWin` | hypothesized | exe 0x78f8bd0 | int32/array (hypothesized) | Runtime key items spat this win |
| `UnlockedSkillItems` | hypothesized | exe 0x78f8580 | TArray/TSet (hypothesized) | Runtime unlocked skill item set |
| `CurrentSkillItems` | hypothesized | exe 0x78f8618 | TArray (hypothesized) | Runtime current skill items |
| `RetiredSkillItems` | hypothesized | exe 0x78f8658 | TArray (hypothesized) | Runtime retired skill items |
| `CurrentSoulCapacity` | hypothesized | exe 0x78f8170 | int32 (hypothesized) | Runtime soul capacity |
| `CurrentSoulVariety` | hypothesized | exe 0x78f81a0 | int32 (hypothesized) | Runtime soul variety counter |
| `bWonCoinFlip` | hypothesized | exe 0x78e76e8 | bool | Per-run coin flip outcome flag |
| `CurrentTurn` | hypothesized | exe 0x78e75e8 | int32 (hypothesized) | Runtime current turn |
| `bFamInRoom` | hypothesized | exe 0x78e1710 | bool | Per-turn fam-in-room flag |
| `bLevelAdvancedOnThisStart` | hypothesized | exe 0x78e7a38 | bool | Run flag: level advanced on this start |
| `bChooseBorderlessResolution` | hypothesized | exe 0x78fe100, exe 0x78fe4b0 | bool | Settings UI flow flag (may be transient) |

### 3.3 Embedded search state (`BCS_SearchSaveState`)

Struct evidence: exe(w) 0x78ddb30, exe 0x78dda30.
Field names form a tight cluster (`0x78dd250..0x78dd640`); types are hypothesized.

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `bInProgress` | confirmed | exe 0x78dd250 | bool | Search minigame in progress |
| `bWin` | confirmed | exe 0x78dd300 | bool | Search minigame won |
| `PlayerAlcohol` | confirmed | exe 0x78dd308 | int32/float (hypothesized) | Player alcohol level in search |
| `FamAlcohol` | confirmed | exe 0x78dd328 | int32/float (hypothesized) | Fam alcohol level in search |
| `RemainingSearchCount` | confirmed | exe 0x78dd380 | int32 (hypothesized) | Remaining searches |
| `MaxSearchCount` | confirmed | exe 0x78dd440 | int32 (hypothesized) | Maximum searches for the session |
| `LockDrink` | confirmed | exe 0x78dd318 | unknown (bool or id; hypothesized) | Unknown lock-drink marker/id |
| `bResetGlassLocation` | confirmed | exe 0x78dd450 | bool | Reset glass location flag |
| `SoulAssignments` | confirmed | exe 0x78dd480 | TArray<BCS_SearchSavedSoulAssignment> (hypothesized) | Saved soul placement assignments |
| `RabbitSpotName` | confirmed | exe 0x78dd4b0 | FName/string (hypothesized) | Rabbit hiding spot name |
| `bRabbitFound` | confirmed | exe 0x78dd500 | bool | Rabbit found flag |
| `RabbitAssignments` | confirmed | exe 0x78dd510 | TArray<BCS_SearchSavedRabbitAssignment> (hypothesized) | Saved rabbit assignments |
| `bFamRoomDocumentsRead` | confirmed | exe 0x78dd550 | bool | Fam room documents read flag |
| `bBarDrinkUsed` | confirmed | exe 0x78dd640 | bool | Bar drink used flag |

Nested `BCS_SearchSavedRabbitAssignment` (exe(w) 0x78db400):
| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `SpotName` | confirmed | exe 0x78db288 | FName/string (hypothesized) | Rabbit spot name |
| `MemoID` | confirmed | exe 0x78db294 | int32/FName (hypothesized) | Rabbit memo ID |
| `bFaceDown` | confirmed | exe 0x78db2e0 | bool | Rabbit card face-down flag |

Nested `BCS_SearchSavedSoulAssignment` (exe(w) 0x78dc4c0):
| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `SpotID` | hypothesized | exe 0x78deae8 | int32/FName (hypothesized) | Search spot ID in saved soul assignment |
| `SoulID` | hypothesized | exe 0x78d9458 | int32/FName (hypothesized) | Soul ID in saved soul assignment |

The soul-assignment field names are weak candidates: their offsets (`0x78deae8`, `0x78d9458`)
are outside the tight struct cluster, so `SpotID`/`SoulID` membership is hypothesized.

Save API evidence: exe 0x78e9548, exe 0x78f5be0, exe 0x78f1f78, exe 0x78ec170, exe 0x78ed3f0, exe 0x78ecc28, exe 0x78ee1d0, exe 0x78f42d8, exe 0x78fd5c0, exe 0x78f7a50; events
exe 0x78f69b0, exe 0x78f6ab0, exe 0x78f7c28; title flow exe 0x78e6e38, exe 0x78e7e90, exe 0x78e7740, exe 0x78f0fd0, exe 0x78eaf80.
Auto-save UI clue: utoc `WB_AutoSaveToast.uasset`; utoc payload also contains `AutoSave` bytes.

## 4. User settings schema (`BCS_GameUserSettings`)

Class evidence: config mapping DefaultEngine.ini:79;
UClass/reflection exe(w) 0x78d37d0, exe(w) 0x79059e0;
subsystem exe(w) 0x79339f0.
Persistence hypothesis: BCS_GameUserSettings is mapped as GameUserSettingsClassName, so the engine's GameUserSettings persistence path (Saved/Config/<Platform>/GameUserSettings.ini) is the most likely PC storage. No game-specific GameUserSettings.ini exists inside the pak (only Engine/Config/BaseGameUserSettings.ini was listed/extracted), which is consistent with runtime-generated per-user config. Lua/JSON/binary storage beyond standard INI is not observed. Exact save slot/ini name for game fields is therefore hypothesized.

### 4.1 Engine `UGameUserSettings` base fields (observed; PC-oriented)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `ResolutionSizeX` | confirmed | exe 0x6ef2170 | typed engine UPROPERTY (type not decoded) | Window resolution width |
| `ResolutionSizeY` | confirmed | exe 0x6ef2180 | typed engine UPROPERTY (type not decoded) | Window resolution height |
| `LastUserConfirmedResolutionSizeX` | confirmed | exe 0x6ef2190 | typed engine UPROPERTY (type not decoded) | Last user-confirmed resolution width (display dialog fallback) |
| `LastUserConfirmedResolutionSizeY` | confirmed | exe 0x6ef21b8 | typed engine UPROPERTY (type not decoded) | Last user-confirmed resolution height |
| `PreferredFullscreenMode` | confirmed | exe 0x6ef2270 | typed engine UPROPERTY (type not decoded) | Preferred fullscreen/window mode enum |
| `FullscreenMode` | confirmed | exe 0x6ef2240 | typed engine UPROPERTY (type not decoded) | Current fullscreen/window mode enum |
| `FrameRateLimit` | confirmed | exe 0x6ef23b0 | typed engine UPROPERTY (type not decoded) | Frame rate cap (0 = uncapped) |
| `bUseVSync` | confirmed | exe 0x6ef2148 | typed engine UPROPERTY (type not decoded) | VSync toggle |
| `AudioQualityLevel` | confirmed | exe 0x6ef2308 | typed engine UPROPERTY (type not decoded) | Engine audio quality level |
| `bUseDynamicResolution` | confirmed | exe 0x6ef2158 | typed engine UPROPERTY (type not decoded) | Dynamic resolution toggle |
| `LastCPUBenchmarkResult` | confirmed | exe 0x6ef2568 | typed engine UPROPERTY (type not decoded) | Cached CPU benchmark result |
| `LastGPUBenchmarkResult` | confirmed | exe 0x6ef2580 | typed engine UPROPERTY (type not decoded) | Cached GPU benchmark result |

### 4.2 Confirmed-name BCS settings fields (21)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `TextSpeedType` | confirmed | exe 0x78d1ad8, exe 0x7928340, exe 0x78f50f8 | EBCS_TextSpeedType enum (Slow/Normal/Fast/Maximum); int8 (hypothesized) | Dialogue text speed preset |
| `SoundVolumeMaster` | confirmed | exe 0x78d1ae8, DefaultGame.ini:548, exe 0x7928608 | int32/int8 0..100 (hypothesized) | Master volume |
| `SoundVolumeBGM` | confirmed | exe 0x78d1b00, DefaultGame.ini:548 | int32/int8 0..100 (hypothesized) | BGM volume |
| `SoundVolumeSE` | confirmed | exe 0x78d1b10, DefaultGame.ini:548 | int32/int8 0..100 (hypothesized) | Sound effect volume |
| `SoundVolumeVoice` | confirmed | exe 0x78d1b60, DefaultGame.ini:548 | int32/int8 0..100 (hypothesized) | Voice volume |
| `LookSensitivityMouse` | confirmed | exe 0x78d1b88, exe 0x78fa170 | float (hypothesized) | Look sensitivity for mouse |
| `LookSensitivityGamepad` | confirmed | exe 0x78d1ba0, exe 0x78fa170 | float (hypothesized) | Look sensitivity for gamepad |
| `bSpecialScreenEffect` | confirmed | exe 0x78d1c20, exe 0x78fdd38 | bool | Special screen effect enabled |
| `SearchFieldOfView` | confirmed | exe 0x78d1c38, exe 0x78fb7a0 | float (hypothesized) | Search mode field of view |
| `SearchMoveSpeedPercent` | confirmed | exe 0x78d1c50, exe 0x78fbe10 | int32/float (hypothesized) | Search mode move speed percent |
| `bInvertLookYMouse` | confirmed | exe 0x78d1c68, exe 0x78fd828 | bool | Invert Y axis for mouse look |
| `bInvertLookYGamepad` | confirmed | exe 0x78d1cc0, exe 0x78fd828 | bool | Invert Y axis for gamepad look |
| `MoveKeyPreset` | confirmed | exe 0x78d1cd8, exe 0x78fabf0, exe 0x78fb018 | int32 index or BCS_MoveKeyPreset id (hypothesized) | Selected movement key preset |
| `BorderlessRenderResolution` | confirmed | exe 0x78d1ce8, exe 0x78f9028, exe 0x78ff2d0 | EBCS_ScreenResolutionType or resolution struct (hypothesized) | Borderless render resolution setting |
| `DialogueTextSpeedScale` | confirmed | exe 0x78d1d08, exe 0x78fca60, exe 0x7928340 | float (hypothesized) | Scaled dialogue text speed used by text reveal |
| `bDialogueIgnoreUserTextSpeed` | confirmed | exe 0x78d1d78, exe 0x78fca60 | bool | If true, dialogue ignores the user text speed setting |
| `bBacchusDefaultsApplied` | confirmed | exe 0x78d1e30 | bool | Flag: Bacchus default settings have been applied once |
| `bMoveKeyPresetInitialized` | confirmed | exe 0x78d1ec8 | bool | Flag: movement key preset initialized |
| `KeyMappings` | confirmed | exe 0x789e8f0, exe(w) 0x789e158 | TArray<BCS_KeyMapping> (hypothesized) | Custom key mappings list/set |
| `KeySwaps` | confirmed | exe 0x789e8c0, exe(w) 0x789d4c0 | TArray<BCS_KeySwap> (hypothesized) | Custom key swap list |
| `AutoSelectLayoutKeys` | confirmed | exe 0x789e950 | bool | Auto-select key mapping by keyboard layout |

### 4.3 Inferred settings fields (not observed as exact names; hypothesized)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `FrameRateIndex` (inferred name) | hypothesized | exe 0x78cbbb8, exe 0x78f9a28, exe 0x7928708, exe 0x7928040, exe 0x78a42e8, exe 0x78a41e0 | int32 (hypothesized) | Selected frame-rate option index |
| `WindowModeIndex` (inferred name) | hypothesized | exe 0x78d0320, exe 0x78fd2a8, exe 0x7928fe8, exe 0x7928468, exe 0x78a4290 | int32 (hypothesized) | Selected window display mode option index |
| `QualityIndex` (inferred name) | hypothesized | exe 0x78ce970, exe 0x78fb448, exe 0x78a3a08, exe 0x78a3a70, exe 0x78a4180 | int32 0..3 (hypothesized) | Selected graphics quality preset index |

### 4.4 Input-mapping struct candidates (`BCS_KeyMapping`/`BCS_KeySwap`/`BCS_MoveKeyPreset`)

Types and fields are inferred; `KeyMappings`/`KeySwaps`/`AutoSelectLayoutKeys` appear near the
key-mapping type cluster (`0x789d4xx..0x789e9xx`).

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `FromKey` | hypothesized | exe 0x789de40, exe(w) 0x789e158 | FKey (hypothesized) | Key mapping source key (candidate field) |
| `KeyA` | hypothesized | exe 0x789d2f0, exe(w) 0x789d4c0 | FKey (hypothesized) | Key swap key A / mapping key (candidate field near BCS_KeySwap) |
| `KeyB` | hypothesized | exe 0x789d330, exe(w) 0x789d4c0 | FKey (hypothesized) | Key swap key B / mapping key (candidate field near BCS_KeySwap) |

Supporting struct fields observed:

**`BCS_SettingLanguage`** (exe(w) 0x78a0348)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `CultureName` | confirmed | exe 0x789f9f0 | FString/FName (hypothesized) | Culture name (e.g. en, ja, zh-Hans) |
| `SteamLanguage` | confirmed | exe 0x789fa80 | FString (hypothesized) | Steam language alias string (e.g. english) |

**`BCS_TextSpeedParam`** (exe(w) 0x78a1180)

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `CharsPerStep` | confirmed | exe 0x78a0f10 | int32/float (hypothesized) | Characters revealed per text-speed step |
| `bInstant` | confirmed | exe 0x78a0fe0 | bool (hypothesized) | Instant text reveal flag |

**`BCS_SoundVolumes`** (exe(w) 0x7928370):
type token observed, but no member field names were found next to it.

### 4.5 Enums and keyboard layouts

- **EBCS_TextSpeedType** (confirmed): `EBCS_TextSpeedType_Slow`, `EBCS_TextSpeedType_Normal`, `EBCS_TextSpeedType_Fast`, `EBCS_TextSpeedType_Maximum`
- **EBCS_ScreenResolutionType** (confirmed): `EBCS_ScreenResolutionType_480p`, `EBCS_ScreenResolutionType_576p`, `EBCS_ScreenResolutionType_720p`, `EBCS_ScreenResolutionType_900p`, `EBCS_ScreenResolutionType_1080p`, `EBCS_ScreenResolutionType_1440p`, `EBCS_ScreenResolutionType_4K`
- **EBCS_SettingItem** (confirmed): `EBCS_SettingItem::Quality`, `EBCS_SettingItem::WindowMode`, `EBCS_SettingItem::Resolution`, `EBCS_SettingItem::FrameRate`, `EBCS_SettingItem::TextSpeed`, `EBCS_SettingItem::VolumeMaster`, `EBCS_SettingItem::VolumeBGM`, `EBCS_SettingItem::VolumeSE`, `EBCS_SettingItem::VolumeVoice`, `EBCS_SettingItem::Language`, `EBCS_SettingItem::LookSensitivity`, `EBCS_SettingItem::LookInvert`, `EBCS_SettingItem::KeyboardLayout`, `EBCS_SettingItem::SpecialScreenEffect`, `EBCS_SettingItem::SearchFieldOfView`, `EBCS_SettingItem::SearchMoveSpeed`
- **EBCS_SettingTab** (confirmed): `EBCS_SettingTab::Basic`, `EBCS_SettingTab::Sound`, `EBCS_SettingTab::Language`
- **EBCS_LookInputDevice** (confirmed): `EBCS_LookInputDevice::Mouse`, `EBCS_LookInputDevice::Gamepad`
- **keyboard_layouts** (confirmed): `QWERTY`, `COLEMAK`, `DVORAK`, `ZQSD`, `AZERTY`

### 4.6 Settings/UI/audio asset clues

utoc `WB_Setting.uasset`, utoc `WB_Setting_ChoiceButton.uasset`, utoc `WB_Setting_ChoiceButtonLang.uasset`, utoc `WB_Setting_Confirm.uasset`, utoc `WB_Setting_OptionList.uasset`, utoc `WB_Setting_OptionRow.uasset`, utoc `WB_Setting_TabButton.uasset`, utoc `WB_Setting_VolumeRow.uasset`, utoc `SMix_UserSettings.uasset`, utoc `IMC_SettingMenu.uasset`, utoc `IA_OpenSettingMenu.uasset`

Config-bound sound classes: `MasterSoundClass=/Game/Bacchus/Audio/SC_Master.SC_Master`,
`BGMSoundClass=...SC_BGM`, `SESoundClass=...SC_SE`, `VoiceSoundClass=...SC_Voice`,
`UserSettingsSoundMix=/Game/Bacchus/Audio/SMix_UserSettings.SMix_UserSettings` (`DefaultGame.ini:519-523`).
`DefaultVolume=100` (`DefaultGame.ini:548`) anchors the volume range as 0..100 (hypothesized unit).

### 4.7 Developer defaults (`BCS_DeveloperSettings_UserSettings`)

Class evidence: exe(w) 0x78a5e10, exe(w) 0x78bb300.
Defaults cluster `0x78a3a08..0x78a53a8`. Most values are not rendered as strings near the token;
only config-backed values are confirmed.

| Field | Class | Evidence | Default / value |
|---|---|---|---|
| `DefaultQualityIndex` | confirmed | exe 0x78a3a08 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `bAutoQualityByBenchmark` | confirmed | exe 0x78a3a70 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkGPUThresholds` | confirmed | exe 0x78a3ae8 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkGPUThresholdFor60FPS` | confirmed | exe 0x78a3b98 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkDiscreteGPUMultiplier` | confirmed | exe 0x78a3c80 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkReferenceResolution` | confirmed | exe 0x78a3d68 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkResolutionExponent` | confirmed | exe 0x78a3f68 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkMaxResolutionBoost` | confirmed | exe 0x78a3fe0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BenchmarkMinRenderHeight` | confirmed | exe 0x78a4020 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `bBenchmarkLowersRenderResolutionFirst` | confirmed | exe 0x78a4060 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `TopQualityResolutionPercent` | confirmed | exe 0x78a40a8 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `TopQualityEffectsLevel` | confirmed | exe 0x78a40f8 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `bUseSteamDeckFirstRunDefaults` | confirmed | exe 0x78a4158 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SteamDeckQualityIndex` | confirmed | exe 0x78a4180 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SteamDeckFrameRateIndex` | confirmed | exe 0x78a41e0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SteamDeckMaxRenderResolution` | confirmed | exe 0x78a4210 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultResolution` | confirmed | exe 0x78a4248 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultWindowModeIndex` | confirmed | exe 0x78a4290 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultFrameRateIndex` | confirmed | exe 0x78a42e8 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `TextSpeeds` | confirmed | exe 0x78a4320 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultTextSpeedIndex` | confirmed | exe 0x78a43b8 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `LookSensitivityScalesMouse` | confirmed | exe 0x78a43d0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `LookSensitivityScalesGamepad` | confirmed | exe 0x78a43f0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultLookSensitivityStep` | confirmed | exe 0x78a4490 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `bDefaultSpecialScreenEffect` | confirmed | exe 0x78a4568 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `MinSearchFieldOfView` | confirmed | exe 0x78a4610 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `MaxSearchFieldOfView` | confirmed | exe 0x78a4730 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SearchFieldOfViewInterval` | confirmed | exe 0x78a47f0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultSearchFieldOfView` | confirmed | exe 0x78a48d0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `BaseSearchFieldOfView` | confirmed | exe 0x78a4a08 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `MinSearchMoveSpeedPercent` | confirmed | exe 0x78a4b40 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `MaxSearchMoveSpeedPercent` | confirmed | exe 0x78a4c00 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SearchMoveSpeedPercentInterval` | confirmed | exe 0x78a4cb0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultSearchMoveSpeedPercent` | confirmed | exe 0x78a4d20 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `MoveKeyPresets` | confirmed | exe 0x78a4d90 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `DefaultVolume` | confirmed | exe 0x78a4e60, DefaultGame.ini:548 | 100 |
| `MasterSoundClass` | confirmed | exe 0x78a4ec8, DefaultGame.ini:519 | /Game/Bacchus/Audio/SC_Master.SC_Master |
| `BGMSoundClass` | confirmed | exe 0x78a4f78, DefaultGame.ini:520 | /Game/Bacchus/Audio/SC_BGM.SC_BGM |
| `SESoundClass` | confirmed | exe 0x78a4fd8, DefaultGame.ini:521 | /Game/Bacchus/Audio/SC_SE.SC_SE |
| `VoiceSoundClass` | confirmed | exe 0x78a5110, DefaultGame.ini:522 | /Game/Bacchus/Audio/SC_Voice.SC_Voice |
| `UserSettingsSoundMix` | confirmed | exe 0x78a5168, DefaultGame.ini:523 | /Game/Bacchus/Audio/SMix_UserSettings.SMix_UserSettings |
| `SupportedLanguages` | confirmed | exe 0x78a51e0 | unknown (default not rendered as text near token; UObject default may be numeric) |
| `SettingMenuWidgetClass` | confirmed | exe 0x78a5240, DefaultGame.ini:524 | /Game/Bacchus/Art/UI/Setting/WB_Setting.WB_Setting_C |
| `GameMenuWidgetClass` | confirmed | exe 0x78a5268, DefaultGame.ini:525 | /Game/Bacchus/Art/UI/GameMenu/WB_GameMenu.WB_GameMenu_C |
| `TitleMap` | confirmed | exe 0x78a5288, DefaultGame.ini:526 | /Game/Bacchus/Maps/Boot.Boot |
| `MainGameMap` | confirmed | exe 0x78a52b0, DefaultGame.ini:527 | /Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame |
| `OpenSettingMenuAction` | confirmed | exe 0x78a52c0, DefaultGame.ini:528 | /Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu.IA_OpenSettingMenu |
| `OpenSettingMenuMappingContext` | confirmed | exe 0x78a5310, DefaultGame.ini:529 | /Game/Bacchus/Gameplay/Input/IMC_SettingMenu.IMC_SettingMenu |
| `OpenSettingMenuMappingPriority` | confirmed | exe 0x78a5348, DefaultGame.ini:530 | -10 |
| `DebugMappingContext` | confirmed | exe 0x78a5380, DefaultGame.ini:531 | /Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug |
| `DebugMappingPriority` | confirmed | exe 0x78a53a8, DefaultGame.ini:532 | 100 |

### 4.8 Supported languages (15; `DefaultGame.ini:533-547`)

| CultureName | SteamLanguage | Display key | Config line |
|---|---|---|---|
| `en` | `english` | `SYS_05BTN_LNG_000` | 533 |
| `ja` | `japanese` | `SYS_05BTN_LNG_010` | 534 |
| `zh-Hans` | `schinese` | `SYS_05BTN_LNG_020` | 535 |
| `zh-Hant` | `tchinese` | `SYS_05BTN_LNG_030` | 536 |
| `ko` | `koreana` | `SYS_05BTN_LNG_040` | 537 |
| `ru` | `russian` | `SYS_05BTN_LNG_050` | 538 |
| `fr` | `french` | `SYS_05BTN_LNG_060` | 539 |
| `de` | `german` | `SYS_05BTN_LNG_070` | 540 |
| `es-ES` | `spanish` | `SYS_05BTN_LNG_080` | 541 |
| `es-419` | `latam` | `SYS_05BTN_LNG_090` | 542 |
| `it` | `italian` | `SYS_05BTN_LNG_100` | 543 |
| `pt-BR` | `brazilian,portuguese` | `SYS_05BTN_LNG_110` | 544 |
| `pl` | `polish` | `SYS_05BTN_LNG_120` | 545 |
| `tr` | `turkish` | `SYS_05BTN_LNG_130` | 546 |
| `th` | `thai` | `SYS_05BTN_LNG_140` | 547 |

`steam_settings/supported_languages.txt` (15 tokens) matches all entries except `pt-BR`, whose
config SteamLanguage is `brazilian,portuguese` while the txt lists only `brazilian` (observed
consistency check: `steam_file_languages_all_in_config=true`,
`supported_languages_exact_match=false`, extra token `portuguese`). Steam user config language is
`english`.

## 5. System save schema (`BCS_SystemSaveGame`)

Class evidence: exe(w) 0x7926918, exe(w) 0x7930f40.
No UPROPERTY-name cluster was found next to the class strings, so everything below is a
hypothesized field/role unless marked otherwise.

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `SystemData` | hypothesized | exe 0x7650458, exe(w) 0x7939c88 | unknown (could be slot name or serialized property name) | System save payload/slot identifier candidate; likely content root name used by BCS_SystemSaveGame |
| `LastWindowTitle` | hypothesized | exe(w) 0x7554a70 | FString (hypothesized) | Last application window title restored on boot (PC window management) |
| `NoLanguageSelect` | hypothesized | exe(w) 0x7939dc0, exe 0x79290d0 | bool or sentinel enum/string (hypothesized) | Sentinel/flag meaning no language has been selected yet (first-run language prompt) |
| `saved_language` (inferred name) | hypothesized | exe 0x789f9f0, exe 0x789fa80, exe(w) 0x7939dc0, exe 0x79298f8, exe 0x79289d0, exe 0x7928b50, exe 0x7929a48, exe 0x79290d0, DefaultGame.ini:533, DefaultGame.ini:547 | CultureName string (15 allowed values) or index (hypothesized) | Selected display language persisted between sessions (culture name / Steam language alias) |
| `bootFlowPlayed` (inferred name) | hypothesized | exe 0x784a058, exe 0x784a480, exe 0x7868fd0, exe(w) 0x784a6f8, exe(w) 0x785bdd0 | bool (hypothesized) | Whether the boot flow has completed at least once |
| `systemDataVersion` (inferred name) | hypothesized | exe(w) 0x7930f40, exe(w) 0x7939c88, exe 0x78e0680 | int32 (hypothesized) | Schema version for the system save payload |

System/first-run APIs: exe 0x79290d0, exe 0x79298f8, exe 0x79289d0, exe 0x7928b50, exe 0x7929a48, exe 0x7928c28, exe 0x784e3f0, exe 0x784ea08, exe 0x78dd778, exe 0x784e3a8.
Boot flow: exe 0x784a058, exe 0x784a480, exe 0x7868fd0, exe(w) 0x784a6f8, exe(w) 0x785bdd0.
Benchmark: exe(w) 0x7939b48, exe(w) 0x7939d40, exe(w) 0x7939d88, exe 0x78fe4b0.

Open questions:
- SystemData contents and whether SystemData is a slot name or payload property are unknown.
- Slot/file name of BCS_SystemSaveGame is not present as a separate game literal.
- Whether language/boot-flow state lives in BCS_SystemSaveGame, BCS_GameUserSettings, or another INI is unresolved.

The first-language-select flow is clearly evidenced (`NeedsFirstLanguageSelect`,
`SaveCurrentLanguageIfNotSaved`, `DeleteSavedLanguage`, `GetCurrentLanguageIndex`,
`SetLanguageByIndex`, `BCS_AsyncAction_FirstLanguageSelect`/`BCS_FirstLanguageSelectFinished`
delegate), but which container stores the selected language is not proven. The proposed
clean-room plan stores it in `system.sav` and mirrors it as metadata in `settings.sav`.

## 6. Achievements and stats persistence

- `DefaultGame.ini:562`: `BackendClasses=/Script/Bacchus.BCS_AchievementBackend_Steam`
- `DefaultGame.ini:563`: `EpicBackendClasses=/Script/Bacchus.BCS_AchievementBackend_EOS`
- 35 achievement definitions (`DefaultGame.ini:564-598`) and 53 stat definitions
  (`DefaultGame.ini:599-651`) parsed from config; IDs match Steam `achievements.json` (35) and
  `stats.json` (53) exactly. Steam stats all default/global `0`; all 35 achievements are
  non-hidden in the Steam metadata. `DA_LocalizeTextData_Trophy.uasset` exists in the utoc.
- Subsystem/record evidence: exe(w) 0x784aed0, exe(w) 0x78568a0, exe 0x784d8c8
- APIs: exe 0x7849f78, exe 0x784a2b8, exe 0x784a840, exe 0x784a890, exe 0x784a7b0, exe 0x7849dc0, exe 0x7849c08, exe 0x784ab20, exe 0x78d2da8, exe 0x784a590, exe 0x784a678
- Pending file literal: `AchievementPending_EOS.sav` (exe(w) 0x793a530).

### 6.1 Record and definition fields

| Field | Class | Evidence | Type (hypothesis) | Role / notes |
|---|---|---|---|---|
| `UnlockedAtUtc` | hypothesized | exe 0x784cef8 | FDateTime or string (hypothesized) | UTC timestamp when achievement was unlocked (record persistence candidate) |
| `bPending` | hypothesized | exe 0x784cf28 | bool | Pending platform-sync flag for an unlocked achievement record |
| `PendingDelta` | hypothesized | exe 0x784d7a0 | int32 (hypothesized) | Queued stat delta waiting for backend flush |
| `PlatformApiName` | confirmed | exe 0x784c2e0, DefaultGame.ini:564 | FString (hypothesized) | Backend/platform API name on achievement/stat definition |
| `StatIds` | confirmed | exe 0x784c790, DefaultGame.ini:566 | TArray<FName/string> (hypothesized) | List of stat IDs contributing to an achievement |
| `StatThreshold` | confirmed | exe 0x784c798, DefaultGame.ini:565 | int32 (hypothesized) | Threshold for stat-based achievement unlock |
| `DrinkID` | confirmed | exe 0x784c2f0, DefaultGame.ini:599 | int32 | Drink ID bound to a stat definition |
| `EndingID` | confirmed | exe 0x784c2f8, DefaultGame.ini:611 | int32 | Ending ID bound to a stat definition |
| `SourceAchievementIds` | confirmed | exe 0x784c308 | TArray<FName/string> (hypothesized) | Achievement IDs that feed a derived stat (e.g. UnlockedCount) |

Stat kinds: `EBCS_AchievementStatKind` = `Sum`, `UnlockedCount`, `Max` (members at
`0x784be20`, `0x784be40`, `0x784be78`; numeric values not decoded). All stats use `Kind=Sum`
except `MAX_LEVEL` (`Kind=Max`).

Persistence model hypothesis: Steam/EOS backends receive stat/unlock updates; locally the subsystem likely keeps BCS_AchievementRecord entries (unlocked flag/time + pending flag) and BCS_AchievementStatRecord values with PendingDelta, with 'AchievementPending_EOS.sav' as an EOS retry queue. Exact serialization container and ownership are hypothesized.

### 6.2 Achievements (35; Id, Steam display name, stat condition, config line)

| ID | Steam display name | Stat condition | Config line |
|---|---|---|---|
| `TROPHY_01` | First Toast | (no stat condition in config; trigger not specified) | 564 |
| `TROPHY_02` | Pukey | `FAM_WIN` >= 1 (single stat) | 565 |
| `TROPHY_03` | Drunken Deception | `TRICK_0001` + `TRICK_0002` + `TRICK_0003` + `TRICK_0004` + `TRICK_0005` + `TRICK_0006` + `TRICK_0007` + `TRICK_0008` + `TRICK_0009` + `TRICK_0010` (all >= 1) | 566 |
| `TROPHY_04` | Water | `DRINK_0030` >= 1 (single stat) | 567 |
| `TROPHY_05` | PERDITION | `END_000` >= 1 (single stat) | 568 |
| `TROPHY_06` | LUSSURIA | `END_010` >= 1 (single stat) | 569 |
| `TROPHY_07` | RIVEDER LE STELLE | `END_020` >= 1 (single stat) | 570 |
| `TROPHY_08` | I'm In | `END_030` >= 1 (single stat) | 571 |
| `TROPHY_09` | DARLING DIED | `END_040` >= 1 (single stat) | 572 |
| `TROPHY_10` | SELF-POLLUTION | `END_050` >= 1 (single stat) | 573 |
| `TROPHY_11` | PANDORA'S BOX | `END_060` >= 1 (single stat) | 574 |
| `TROPHY_12` | BEHOLD, HELL IS WITHIN YOU | `END_070` >= 1 (single stat) | 575 |
| `TROPHY_13` | GODDESS REGAINED | `END_080` >= 1 (single stat) | 576 |
| `TROPHY_14` | PARADISE LOST | `END_090` >= 1 (single stat) | 577 |
| `TROPHY_15` | Lucifabsinthe | `DRINK_0050` >= 1 (single stat) | 578 |
| `TROPHY_16` | Mammotreau | `DRINK_0090` >= 1 (single stat) | 579 |
| `TROPHY_17` | Asmoretto | `DRINK_0070` >= 1 (single stat) | 580 |
| `TROPHY_18` | Leviavit | `DRINK_0100` >= 1 (single stat) | 581 |
| `TROPHY_19` | Beelzebourbon | `DRINK_0110` >= 1 (single stat) | 582 |
| `TROPHY_20` | Satavodka | `DRINK_0080` >= 1 (single stat) | 583 |
| `TROPHY_21` | Belphemead | `DRINK_0060` >= 1 (single stat) | 584 |
| `TROPHY_22` | Hellspirytus | `DRINK_0040` >= 1 (single stat) | 585 |
| `TROPHY_23` | Astaquila | `DRINK_0120` >= 1 (single stat) | 586 |
| `TROPHY_24` | Engagement Shot | `MAX_LEVEL` >= 5 (single stat) | 587 |
| `TROPHY_25` | Bad Buzz | `HANGOVER` >= 1 (single stat) | 588 |
| `TROPHY_26` | Pukey Kiss | `TRICK_0009` >= 1 (single stat) | 589 |
| `TROPHY_27` | One-Night Stand | `ONE_NIGHT` >= 1 (single stat) | 590 |
| `TROPHY_28` | 99 | `GLASS_99` >= 1 (single stat) | 591 |
| `TROPHY_29` | Silver Key | `KEY_SILVER` >= 1 (single stat) | 592 |
| `TROPHY_30` | Golden Key | `KEY_GOLD` >= 1 (single stat) | 593 |
| `TROPHY_31` | Goddess Fragment | `KEY_GODDESS_FRAGMENT` >= 1 (single stat) | 594 |
| `TROPHY_32` | Bunny | `RABBIT_FOUND` >= 1 (single stat) | 595 |
| `TROPHY_33` | COCYTUS | `TOILET_SEARCH` >= 1 (single stat) | 596 |
| `TROPHY_34` | DELIRIUM | `MAX_LEVEL` >= 4 (single stat) | 597 |
| `TROPHY_35` | Flat Broke | `COIN_ZERO` >= 1 (single stat) | 598 |

### 6.3 Stats (53)

- DRINK stats (12): `DRINK_0010` (DrinkID=10), `DRINK_0020` (DrinkID=20), `DRINK_0030` (DrinkID=30), `DRINK_0040` (DrinkID=40), `DRINK_0050` (DrinkID=50), `DRINK_0060` (DrinkID=60), `DRINK_0070` (DrinkID=70), `DRINK_0080` (DrinkID=80), `DRINK_0090` (DrinkID=90), `DRINK_0100` (DrinkID=100), `DRINK_0110` (DrinkID=110), `DRINK_0120` (DrinkID=120)
- END stats (11): `END_000` (EndingID=1), `END_010` (EndingID=2), `END_020` (EndingID=3), `END_030` (EndingID=4), `END_040` (EndingID=5), `END_050` (EndingID=6), `END_060` (EndingID=7), `END_070` (EndingID=8), `END_080` (EndingID=9), `END_090` (EndingID=10), `END_100` (EndingID=11)
- TRICK stats (10): `TRICK_0001`, `TRICK_0002`, `TRICK_0003`, `TRICK_0004`, `TRICK_0005`, `TRICK_0006`, `TRICK_0007`, `TRICK_0008`, `TRICK_0009`, `TRICK_0010`
- FAM/PLAYER stats (6): `FAM_WIN`, `FAM_LOSE`, `FAM_DRINK`, `FAM_ALCOHOL_TOTAL`, `PLAYER_DRINK`, `PLAYER_ALCOHOL_TOTAL`
- Other stats (14): `HANGOVER` (Kind=Sum), `ONE_NIGHT` (Kind=Sum), `GLASS_99` (Kind=Sum), `KEY_SILVER` (Kind=Sum), `KEY_GOLD` (Kind=Sum), `KEY_GODDESS_FRAGMENT` (Kind=Sum), `RABBIT_FOUND` (Kind=Sum), `TOILET_SEARCH` (Kind=Sum), `MAX_LEVEL` (Kind=Max), `COIN_ZERO` (Kind=Sum), `MATCH_COUNT` (Kind=Sum), `SOUL_GET` (Kind=Sum), `SEARCH_COUNT` (Kind=Sum), `COIN_EARNED` (Kind=Sum)

All stat IDs and kinds are parsed in `save_schema.json` under
`achievements_persistence_schema.config_evidence.stats` with per-line config evidence.

## 7. Observed files, path literals and class tokens

### 7.1 Files and literals

| Token | Class | Evidence | Role hypothesis |
|---|---|---|---|
| `AchievementPending_EOS.sav` | confirmed | exe(w) 0x793a530 | Game-specific pending EOS achievement queue filename |
| `BacchusBenchmarkInProgress.txt` | confirmed | exe(w) 0x7939b48, exe(w) 0x7939d40, exe(w) 0x7939d88 | Temporary benchmark-in-progress marker filename |
| `SystemData` | hypothesized | exe(w) 0x7939c88, exe 0x7650458 | System save slot/payload candidate (role inferred) |
| `NormalSaveData` | hypothesized | exe 0x78f8a00 | Normal-mode save data member/container candidate (not proven slot name) |
| `ChallengeSaveData` | hypothesized | exe 0x78f8a20 | Challenge-mode save data member/container candidate (not proven slot name) |
| `SaveData` | hypothesized | exe 0x78d8a98 | Save data holder/API token |
| `AsyncSaveData` | hypothesized | exe 0x78e9fd8 | Async save data holder/API token |
| `MySaveModule` | confirmed | exe(w) 0x7e4c468, DefaultEngine.ini:268 | Configured SaveGameSystemModule name (config line 268) |
| `SaveGameSystemModule` | confirmed | exe(w) 0x754f1a0, DefaultEngine.ini:268 | Engine config key for save system module |
| `SystemData` | hypothesized | exe 0x7650458 | ASCII occurrence of SystemData (possibly unrelated engine copy) |
| `SaveGames/` | confirmed | exe(w) 0x705ecb8 | Engine generic save directory fragment (engine region, not game slot name) |
| `*.sav` | confirmed | exe(w) 0x705ecd0 | Engine generic save file wildcard (engine region) |
| `%sSaveGames/%s.sav` | confirmed | exe(w) 0x705ece0 | Engine generic save path format string (engine region) |
| `GetSaveSlotName` | confirmed | exe 0x6ecd808 | Engine generic save-slot API token (engine region) |
| `SaveSlotName` | confirmed | exe 0x6ed09d0 | Engine generic save-slot property token (engine region) |
| `InputSettingsSaveSlotName` | confirmed | exe 0x758e6a0 | Engine EnhancedInput settings slot name constant (engine/plugin) |
| `SavedEnhancedInputMappings` | confirmed | exe 0x7826510 | EnhancedInput saved mappings token (plugin/engine) |
| `EnhancedInput.SaveKeyProfilesToSlot` | confirmed | exe(w) 0x7581250 | EnhancedInput key profile save message |
| `GameUserSettings` | confirmed | exe 0x6955350, exe(w) 0x6962818 | Engine GameUserSettings identifier |
| `/Script/Engine.GameUserSettings` | confirmed | exe 0x6eeb270 | Engine base GameUserSettings script path |

### 7.2 Class catalog

| Class token | Role | Evidence |
|---|---|---|
| `UBCS_SaveGame` | SaveGame UClass | exe(w) 0x78e4220 |
| `BCS_SaveGame` | SaveGame reflection/class name | exe(w) 0x79196e8 |
| `UBCS_SystemSaveGame` | SystemSaveGame UClass | exe(w) 0x7926918 |
| `BCS_SystemSaveGame` | SystemSaveGame reflection/class name | exe(w) 0x7930f40 |
| `UBCS_GameUserSettings` | GameUserSettings UClass | exe(w) 0x78d37d0 |
| `BCS_GameUserSettings` | GameUserSettings reflection/class name | exe(w) 0x79059e0 |
| `UBCS_UserSettingsSubsystem` | UserSettings subsystem UClass | exe(w) 0x792aa08 |
| `BCS_UserSettingsSubsystem` | UserSettings subsystem reflection | exe(w) 0x79339f0 |
| `UBCS_AchievementSubsystem` | Achievement subsystem UClass | exe(w) 0x784aed0 |
| `BCS_AchievementSubsystem` | Achievement subsystem reflection | exe(w) 0x78568a0 |
| `UBCS_BootFlowSubsystem` | BootFlow subsystem UClass | exe(w) 0x784a6f8 |
| `BCS_BootFlowSubsystem` | BootFlow subsystem reflection | exe(w) 0x785bdd0 |
| `UBCS_AutoSaveToastSubsystem` | AutoSaveToast subsystem UClass | exe(w) 0x78418f0 |
| `BCS_AutoSaveToastSubsystem` | AutoSaveToast subsystem reflection | exe(w) 0x785a960 |

Save API tokens (24, all with offsets in JSON `save_api_catalog`):
exe 0x78e9548, exe 0x78f5be0, exe 0x78f1f78, exe 0x78ec170, exe 0x78ed3f0, exe 0x78ecc28, exe 0x78ee1d0, exe 0x78f42d8, exe 0x78fd5c0, exe 0x78f7a50, exe 0x78f69b0, exe 0x78f6ab0, exe 0x78f7c28, exe 0x78e6e38, exe 0x78e7e90, exe 0x78e7740, exe 0x78f0fd0, exe 0x78eaf80, exe 0x78d85a8, exe 0x78d8c70, exe 0x78eb760, exe 0x78eb890.

## 8. PS4 storage path plan (proposed clean-room format)

Status: **proposed clean-room format; not run on PS4 hardware in b08**.

Proposed root: `/data/DGR-PS4`. Use the writable per-title homebrew storage area. Path resolution is isolated in one runtime module so the exact mount (/data/DGR-PS4 or a per-title directory) can be confirmed on target hardware. Never read or write original Windows Saved/ paths.

### 8.1 Files

| PS4 path | Replaces (original clue) | Format |
|---|---|---|
| `/data/DGR-PS4/save/profile.sav` | Normal-mode BCS_SaveGame (NormalSaveData) + embedded BCS_SearchSaveState | DGRS binary envelope with JSON payload (UTF-8) |
| `/data/DGR-PS4/save/challenge.sav` | Challenge-mode BCS_SaveGame (ChallengeSaveData) challenge fields | DGRS binary envelope with JSON payload (UTF-8) |
| `/data/DGR-PS4/save/system.sav` | BCS_SystemSaveGame / SystemData candidate | DGRS binary envelope with JSON payload (UTF-8) |
| `/data/DGR-PS4/config/settings.sav` | BCS_GameUserSettings (GameUserSettings.ini equivalent) | DGRS binary envelope with JSON payload (UTF-8) |
| `/data/DGR-PS4/config/achievements.sav` | BCS_AchievementSubsystem local records/stats + pending queue | DGRS binary envelope with JSON payload (UTF-8) |
| `/data/DGR-PS4/config/benchmark_in_progress.txt` | BacchusBenchmarkInProgress.txt | plain text marker |

### 8.2 Envelope

- Magic: `DGRS (4 bytes ASCII)`
- Envelope version: uint16 LE = 1
- Payload encoding: uint16 LE = 1 (JSON UTF-8)
- Payload length: uint32 LE
- Checks: uint32 LE + 32 bytes
- Payload: UTF-8 JSON object
- Rationale: Detects truncation/corruption and gives explicit migration hooks; JSON keeps host tests easy.

### 8.3 Atomic write procedure

1. Serialize payload to memory; compute length, CRC32 and SHA-256.
2. Write complete envelope to <target>.tmp in the same directory; flush and fsync.
3. If <target> exists, rename current file to <target>.bak (or rotate one backup).
4. Rename <target>.tmp to <target>; fsync directory where supported.
5. On load: validate magic/version/length/hash; if primary fails, load .bak and report recovery.

### 8.4 Migration policy

- Envelope version gates file framing; payload SaveDataVersion/schemaVersion gates JSON fields.
- Unknown newer version: refuse to overwrite, surface error and keep backup.
- Older SaveDataVersion: migrate through deterministic pure functions tested on host.
- Missing fields on load take documented defaults (all collections empty; bools false; defaults based on BCS_DeveloperSettings_UserSettings).

### 8.5 Field mapping summary

- `profile.sav`: savegame_schema.fields (except challenge-only targets) + savegame_schema.search_state
- `challenge.sav`: savegame_schema.fields with ps4_target starting challenge.sav
- `system.sav`: system_save_schema.fields + inferred_fields
- `settings.sav`: game_user_settings_schema.fields + selected engine_base_fields + inferred_fields
- `achievements.sav`: achievements_persistence_schema.record_fields/stat_record_fields + config definitions as compile-time tables
- `not_persisted`: savegame_schema.hypothesized_transient_or_runtime_fields (recompute at runtime unless playtest proves resume need)
- `compile_time_only`: developer_defaults_schema.fields + achievement/stat definitions + enum values

### 8.6 Platform adaptations

- PS4 has fixed system-managed output; WindowMode/Resolution/FrameRate/BorderlessRenderResolution/VSync (and most engine PC display fields) are not exposed as user settings. QualityIndex/TextSpeed/volumes/look/search options remain relevant.
- Keyboard layouts/key mappings are N/A for controller-only PS4 play; keep reserved arrays for optional USB keyboard support.
- No Steam/EOS SDK login on PS4; use local achievement records (BCS_AchievementBackend_Null-style) and keep pending flag/delta fields for a future platform bridge.
- SteamLanguage aliases remain lookup metadata only; persist CultureName among the 15 supported values and fall back to system language or first-run prompt.
- LastWindowTitle is PC window-manager specific; reserve key and write empty on PS4.
- Cap saved collections (e.g. known IDs/counts) defensively on load to avoid memory abuse from modified files.

## 9. Unknowns and next steps

- Native UPROPERTY offsets/types/defaults and class ownership were not decoded (no working UE reflection parser).
- No game-specific save slot name literals were found; SystemData is a candidate, not proven as a slot name.
- BCS_SystemSaveGame serialized layout and contents are unknown.
- Storage location of selected language and boot-flow state (SystemSaveGame vs GameUserSettings vs INI) is unresolved.
- BCS_AchievementRecord/StatRecord full fields and AchievementPending_EOS.sav format/path are unknown.
- Whether save data is saved by MySaveModule vs engine SaveGameSystem was not determined beyond the module name config.
- Transient vs persisted membership of runtime-cluster candidates must be validated by playtesting/instrumentation on a legal PC run or reconstructed behavior.

Recommended next steps for the PS4 port:
1. Implement the proposed envelope + `profile.sav`/`challenge.sav`/`system.sav`/`settings.sav`/
   `achievements.sav` round-trip in host C++ with tests covering corrupt/truncated/older-version files.
2. Validate the writable PS4 homebrew data path on target hardware and lock the root constant in one module.
3. Re-run `tools/gameplay/scan_save_clues.py --repak <repak.exe> --verify-schema analysis/gameplay/save_schema.json`
   in CI to detect drift if the original build or schema changes.
4. Optional deeper reverse engineering (UE reflection metadata decode or runtime instrumentation of a
   legal PC run) to confirm class ownership/type/offsets for the hypothesized runtime candidates and
   the `BCS_SystemSaveGame` payload.

## 10. Reproducing this analysis

```powershell
# 1. Optional: obtain official repak CLI 0.2.3 and point --repak at it.
# 2. Run the deterministic scan and verify the checked-in schema against the live original cache:
python repo\tools\gameplay\scan_save_clues.py `
  --original C:\dgps4-cache\original `
  --repak C:\path\to\repak.exe `
  --verify-schema repo\analysis\gameplay\save_schema.json `
  --out $env:TEMP\save_scan_report.json
# Observed output:
#   verified evidence entries: exe=560 config=158 utoc_asset=13; invariants=36; errors=0
#   SCHEMA VERIFICATION: OK

# 3. Scan without --repak still checks exe/utoc/Steam metadata and raw pak bytes; config parsing
#    and config-evidence verification are skipped when repak is unavailable.
```

No original game binaries, media, or EOS credential values are stored in this repository.
