# Save data, settings and persistence clues (task b08; b20 runtime-token resolution)

Clean-room analysis of the original Windows Steam build of **PUKEY GODDESS SHOT TRICK**
(project version `1.0.2`, Steam AppID `4150720`). Sources are limited to
`C:\dgps4-cache\original` and public tooling. No iOS-port artifacts were read, and all EOS
credential values are redacted.

- Machine-readable schemas:
  - [`analysis/gameplay/save_schema.json`](../../analysis/gameplay/save_schema.json) (b08 baseline + `b20_token_resolution` addendum)
  - [`analysis/gameplay/b20_token_evidence.json`](../../analysis/gameplay/b20_token_evidence.json) (full 39-token b20 evidence)
- Deterministic verifiers:
  - [`tools/gameplay/scan_save_clues.py`](../../tools/gameplay/scan_save_clues.py) (b08 scanner/invariants)
  - [`tools/gameplay/verify_b20_token_evidence.py`](../../tools/gameplay/verify_b20_token_evidence.py) (b20 token/evidence/docs cross-check)
- Verification result (b08 baseline): `verified evidence entries: exe=560 config=158 utoc_asset=13; invariants=36; errors=0` (`SCHEMA VERIFICATION: OK`, as reported by b08; full rerun requires `repak` config extraction)
- Verification result (b20, run with `--original C:\dgps4-cache\original --mappings <dump>`): `B20_VERIFICATION: OK tokens=39 required=17 not_required=22 unknown=0 exe_offsets=47 mappings_classes=11 checks=1264 errors=0`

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
The redirects are the only property-ownership facts directly confirmed by config in b08. Task
b20 additionally decoded `BCS_SaveGame` and related classes from the shipping exe's usmap
payload: `BCS_SaveGame` has 46 own UPROPERTYs (all 33 b08 fields + 13 more), `BCS_SearchSaveState`
has 12, and the nested/related owner classes are in `analysis/gameplay/b20_token_evidence.json`.
Native UPROPERTY offsets, runtime default values and function bodies remain undecoded; clean-room
JSON types remain explicit choices. Native types now known for existing r04 fields are listed in
section 3.2.1.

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

### 3.2 Runtime/transient token resolution (39; task b20)

Task **b20** evaluated all 39 b08 hypothesized transient/runtime tokens against: (a) native
usmap reflection generated from the shipping exe with
`tools/gameplay/state_probe --dump-mappings` (11,593 types / 2,079 enums), (b) Blueprint kismet
probe across 267 loaded Bacchus packages, (c) `event_scripts_decoded.json`,
`state_machine.json` and `data_assets.json`, and (d) shipping exe string/neighbor evidence.
Full per-token JSON evidence: [`analysis/gameplay/b20_token_evidence.json`](../../analysis/gameplay/b20_token_evidence.json)
(machine-readable addendum: `b20_token_resolution` in `save_schema.json`).

**Resolution counts: 39 total — 17 required, 22 not required, 0 unknown.**

Breakdown of the 17 required tokens:

- **7 direct `BCS_SaveGame` UPROPERTYs**: `bHasWonAgainstFam`, `bBarDrinkBonusPending`,
  `bFamRoomMorningTalkPending`, `LevelWinCount`, `SkillItemRanks`, `SeenSkillRanks`, `bFamInRoom`.
- **10 runtime mirrors of persisted fields**: `CurrentCoins`, `CurrentPlayerLevel`,
  `CurrentTotalXP`, `CurrentLevelWinCount`, `CurrentGameLevel`, `CurrentRunAlcoholConsumed`,
  `ClearedRound`, `CurrentEachRoundWinCounts`, `SearchAssignments`, `CurrentSkillItems`.
  - 8 are covered by existing r04 `ProfileSave` fields: `coins`, `playerLevel`, `totalXP`,
    `runAlcoholConsumed`, `clearRoundIndex`, `eachRoundWinCounts`, `search.soulAssignments`,
    `currentSkillItemIDs`.
  - 9 required tokens need new storage and map to **8 new `ProfileSave` v2 fields** (7 direct
    properties + `GameLevel` for `CurrentGameLevel`; `LevelWinCount` and `CurrentLevelWinCount`
    share `levelWinCount`).
- Breakdown of the 22 not-required tokens: 11 runtime transient/getter (`WasTrickAfterCheerScriptPlayedThisTurn`,
  `WasTrickUsedThisRound`, `FirstUsedTrickSkillItemID`, `LevelRoundIndex`, `KeyItemsReturnedThisWin`,
  `KeyItemsSpitThisWin`, `UnlockedSkillItems`, `RetiredSkillItems`, `bWonCoinFlip`, `CurrentTurn`,
  `bLevelAdvancedOnThisStart`), 4 rule/data-asset config (`OneNightEndingCount`, `KeyItems`,
  `InternalLevel`, `FamTableLevel`), 4 runtime caches (`KeyItemCache`, `SkillItemCache`,
  `DrinkCache`, `SoulCache`), 2 derived runtime values (`CurrentSoulCapacity`,
  `CurrentSoulVariety`), and 1 settings/UI flow flag (`bChooseBorderlessResolution`). None
  requires persistence; the clean-room runtime recomputes/resets them, with no schema or
  migration change.

#### Token-by-token evidence (39/39)

| # | Token | b20 classification | Native reflection (usmap) | Consumer evidence | Persistence need / schema & migration impact |
|---|---|---|---|---|---|
| 1 | `WasTrickAfterCheerScriptPlayedThisTurn` | not required (runtime transient/getter) | none (no UPROPERTY match in usmap) | BP kismet x14 (GA_MainGameState_Cheer.uasset:14); BP detail: CallFunc_WasTrickAfterCheerScriptPlayedThisTurn called on BCS_MainGameSubsystem in the Cheer state graph; exe neighbors: PlayTrickAfterCheerScript at exe 0x78d2e80; NotifyTrickUsed at exe 0x78cdaa0 | **Not persisted; no schema/migration change**: per-turn cheer/trick guard state; can be recomputed/reset on state entry; not needed to resume a saved profile |
| 2 | `WasTrickUsedThisRound` | not required (runtime transient/getter) | none (no UPROPERTY match in usmap) | exe neighbors: NotifyTrickUsed at exe 0x78cdaa0; CanUseTrick at exe 0x78e4250; exe string near PlayerLevel/TotalXP/RunAlcoholConsumed cluster and trick-use API names; 0 BP kismet hits | **Not persisted; no schema/migration change**: tracks whether a trick was used in the current round; transient trick-use state, not a SaveGame property |
| 3 | `bHasWonAgainstFam` | **required** (direct SaveGame property) | `BCS_SaveGame.bHasWonAgainstFam`: `BoolProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `has_won_against_fam` (JSON `bHasWonAgainstFam`, bool, default false); v1->v2 migration fills default, all v1 fields preserved. |
| 4 | `bBarDrinkBonusPending` | **required** (direct SaveGame property) | `BCS_SaveGame.bBarDrinkBonusPending`: `BoolProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `bar_drink_bonus_pending` (JSON `bBarDrinkBonusPending`, bool, default false); v1->v2 migration fills default, all v1 fields preserved. |
| 5 | `bFamRoomMorningTalkPending` | **required** (direct SaveGame property) | `BCS_SaveGame.bFamRoomMorningTalkPending`: `BoolProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `fam_room_morning_talk_pending` (JSON `bFamRoomMorningTalkPending`, bool, default false); v1->v2 migration fills default, all v1 fields preserved. |
| 6 | `FirstUsedTrickSkillItemID` | not required (runtime transient/getter) | `BCS_MainGameSubsystem.FirstUsedTrickSkillItemID`: `IntProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: runtime first-trick bookkeeping; no SaveGame field and no BP consumer; reset with main-game state |
| 7 | `OneNightEndingCount` | not required (rule/data-asset config) | `BCS_MainGameRuleDataAsset.OneNightEndingCount`: `IntProperty` | state_machine x3: listed in BCS_MainGameRuleDataAsset key properties and ending-logic notes; asset_probe x1 | **Not persisted; no schema/migration change**: rule data asset threshold; derived from data assets at runtime; persisted run counter is OneNightCount |
| 8 | `LevelWinCount` | **required** (direct SaveGame property) | `BCS_KeyItemReturnOnWin.LevelWinCount`: `IntProperty`<br>`BCS_SaveGame.LevelWinCount`: `IntProperty` | state_machine x2: listed in BCS_SaveGame properties and in level AdvanceCondition {RequiredLevelWinCount} | **New profile v2 field** `level_win_count` (JSON `levelWinCount`, int [0, 1000000000], default 0); v1->v2 migration fills default, all v1 fields preserved. |
| 9 | `KeyItems` | not required (rule/data-asset config) | `BCS_KeyItemReturnOnWin.KeyItems`: `ArrayProperty inner=SoftObjectProperty` | event scripts x32: BCS_ChobiCondition_KeyItemsReturnOnWin / KeyItemSpitOnWin condition classes and event script exports; data assets x2: BCS_GameLevelDataAsset properties KeyItemsLostOnLevelStart, KeyItemsReturnedOnWin | **Not persisted; no schema/migration change**: event-condition/data-asset key item list; runtime evaluation of this win/loss uses level config; persisted IDs live in OwnedKeyItemIDs/EverAcquiredKeyItemIDs |
| 10 | `KeyItemCache` | not required (runtime cache) | `BCS_SoulSubsystem.KeyItemCache`: `MapProperty inner=NameProperty value=ObjectProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: asset/object cache; deterministic rebuild from IDs; no serialized payload |
| 11 | `CurrentCoins` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentCoins`: `IntProperty` | BP kismet accessors: AddCoin x120, GetCoin_substring x104; state_machine: BCS_PlayerProgressSubsystem key properties/methods list SaveData, AddCoin | **Covered by existing r04 profile field** `coins` (JSON `coins`); no schema/migration change. |
| 12 | `CurrentPlayerLevel` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentPlayerLevel`: `IntProperty` | BP kismet accessors: GetPlayerLevel x31 (WB_GameOver.uasset, WB_GameOver_Gauge.uasset) | **Covered by existing r04 profile field** `player_level` (JSON `playerLevel`); no schema/migration change. |
| 13 | `CurrentTotalXP` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentTotalXP`: `IntProperty` | BP kismet accessors: GetTotalXP x25 (WB_GameOver_Gauge.uasset, WB_GameOver.uasset) | **Covered by existing r04 profile field** `total_xp` (JSON `totalXP`); no schema/migration change. |
| 14 | `CurrentLevelWinCount` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentLevelWinCount`: `IntProperty` | exe neighbors: GetCurrentLevelWinCount near exe 0x78f5b98; WriteToSaveData exe 0x78f5be0 | **Covered by new profile v2 field** `level_win_count` (JSON `levelWinCount`); no extra field; v1->v2 migration default. |
| 15 | `CurrentGameLevel` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentGameLevel`: `IntProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `game_level` (JSON `gameLevel`, int [0, 1000000000], default 0); v1->v2 migration fills default, all v1 fields preserved. |
| 16 | `InternalLevel` | not required (rule/data-asset config) | `BCS_GameLevelRoundData.InternalLevel`: `IntProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: level/round data asset property; selected from current GameLevel and round config, not serialized directly |
| 17 | `FamTableLevel` | not required (rule/data-asset config) | `BCS_GameLevelRoundData.FamTableLevel`: `IntProperty` | event scripts x42: BCS_ChobiCondition_FamTableLevel used across Battle event scripts (Start/Win/Draw/FamRule_CutIn/Bottle_Wait_Select); classes x4 | **Not persisted; no schema/migration change**: level/round data asset property consumed by BCS_ChobiCondition_FamTableLevel events; recomputed from current GameLevel/round |
| 18 | `LevelRoundIndex` | not required (runtime transient/getter) | none (no UPROPERTY match in usmap) | BP note: SetCurrentRoundIndex occurs 2 times in GA_MainGameState_Start.uasset; exe neighbors: SetCurrentRoundIndex exe 0x78ee4d8; GetCurrentLevelRoundIndex exe 0x78f5738 | **Not persisted; no schema/migration change**: round-index token is not a reflected UPROPERTY; current round progress is derivable from ClearRoundIndex/EachRoundWinCounts and level round tables |
| 19 | `CurrentRunAlcoholConsumed` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentRunAlcoholConsumed`: `IntProperty` | BP kismet accessors: GetRunAlcoholConsumed x9 (WB_GameOver.uasset) | **Covered by existing r04 profile field** `run_alcohol_consumed` (JSON `runAlcoholConsumed`); no schema/migration change. |
| 20 | `ClearedRound` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.ClearedRound`: `IntProperty` | BP kismet x11 (GA_MainGameState_Start.uasset:9, GA_SearchMode_Player_StartFromWin.uasset:2); BP detail: GetClearedRound 9 occurrences in GA_MainGameState_Start; exe neighbors: CoreRedirect ClearRound -> ClearRoundIndex (DefaultEngine.ini:146) | **Covered by existing r04 profile field** `clear_round_index` (JSON `clearRoundIndex`); no schema/migration change. |
| 21 | `CurrentEachRoundWinCounts` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentEachRoundWinCounts`: `MapProperty inner=IntProperty value=IntProperty` | none beyond native reflection (no BP/event hits) | **Covered by existing r04 profile field** `each_round_win_counts` (JSON `eachRoundWinCounts`); no schema/migration change. |
| 22 | `SearchAssignments` | **required** (runtime mirror) | `BCS_SoulSubsystem.SearchAssignments`: `MapProperty inner=EnumProperty value=NameProperty` | exe strings: SearchAssignments, SearchAssignments_Key, BuildSearchAssignments, ClearSearchAssignments | **Covered by existing r04 profile field** `search.soul_assignments` (JSON `search.soulAssignments`); no schema/migration change. |
| 23 | `SkillItemRanks` | **required** (direct SaveGame property) | `BCS_PlayerProgressSubsystem.SkillItemRanks`: `MapProperty inner=IntProperty value=IntProperty`<br>`BCS_SaveGame.SkillItemRanks`: `MapProperty inner=IntProperty value=IntProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `skill_item_ranks` (JSON `skillItemRanks`, object canonical decimal ID token -> int [0, 1000000000], default {}); v1->v2 migration fills default, all v1 fields preserved. |
| 24 | `SeenSkillRanks` | **required** (direct SaveGame property) | `BCS_PlayerProgressSubsystem.SeenSkillRanks`: `MapProperty inner=IntProperty value=IntProperty`<br>`BCS_SaveGame.SeenSkillRanks`: `MapProperty inner=IntProperty value=IntProperty` | none beyond native reflection (no BP/event hits) | **New profile v2 field** `seen_skill_ranks` (JSON `seenSkillRanks`, object canonical decimal ID token -> int [0, 1000000000], default {}); v1->v2 migration fills default, all v1 fields preserved. |
| 25 | `SkillItemCache` | not required (runtime cache) | `BCS_PlayerProgressSubsystem.SkillItemCache`: `MapProperty inner=IntProperty value=ObjectProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: asset/object cache; deterministic rebuild from IDs/ranks; no serialized payload |
| 26 | `DrinkCache` | not required (runtime cache) | `BCS_PlayerProgressSubsystem.DrinkCache`: `MapProperty inner=IntProperty value=ObjectProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: asset/object cache; deterministic rebuild from IDs; no serialized payload |
| 27 | `SoulCache` | not required (runtime cache) | `BCS_SoulSubsystem.SoulCache`: `MapProperty inner=NameProperty value=ObjectProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: asset/object cache; deterministic rebuild from saved soul collections; no serialized payload |
| 28 | `KeyItemsReturnedThisWin` | not required (runtime transient/getter) | `BCS_SoulSubsystem.KeyItemsReturnedThisWin`: `ArrayProperty inner=NameProperty` | event scripts: condition class BCS_ChobiCondition_KeyItemsReturnOnWin | **Not persisted; no schema/migration change**: per-win transient list consumed by Battle Win scripts/conditions; persistent key-item ownership lives in OwnedKeyItemIDs/EverAcquiredKeyItemIDs |
| 29 | `KeyItemsSpitThisWin` | not required (runtime transient/getter) | `BCS_SoulSubsystem.KeyItemsSpitThisWin`: `ArrayProperty inner=NameProperty` | event scripts: condition class BCS_ChobiCondition_KeyItemSpitOnWin | **Not persisted; no schema/migration change**: per-win transient list consumed by Battle Win scripts/conditions; persistent key-item state lies in SaveGame ID lists |
| 30 | `UnlockedSkillItems` | not required (runtime transient/getter) | `BCS_PlayerProgressSubsystem.UnlockedSkillItems`: `ArrayProperty inner=ObjectProperty` | exe strings: GetUnlockedSkillItems, MarkAllUnlockedSkillItemsSeen | **Not persisted; no schema/migration change**: runtime UObject list; no SaveGame array of unlocked skill items; saved data is CurrentSkillItemIDs plus rank maps (now persisted) |
| 31 | `CurrentSkillItems` | **required** (runtime mirror) | `BCS_PlayerProgressSubsystem.CurrentSkillItems`: `ArrayProperty inner=ObjectProperty` | BP kismet x59 (GA_MainGameState_SelectTrickCard.uasset:34, BP_SkillItemPlacementHandler.uasset:14, GA_MainGameState_DrawCard.uasset:9); BP detail: GetCurrentSkillItems occurs 57 times across SelectTrickCard/PlacementHandler/DrawCard; exe strings: SaveCurrentSkillItemsToSaveData, RestoreCurrentSkillItemsFromSaveData | **Covered by existing r04 profile field** `current_skill_item_ids` (JSON `currentSkillItemIDs`); no schema/migration change. |
| 32 | `RetiredSkillItems` | not required (runtime transient/getter) | `BCS_PlayerProgressSubsystem.RetiredSkillItems`: `ArrayProperty inner=ObjectProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: runtime retired/evicted skill item list; no SaveGame array; derived from current skill items/ranks and rules |
| 33 | `CurrentSoulCapacity` | not required (derived runtime value) | `BCS_PlayerProgressSubsystem.CurrentSoulCapacity`: `IntProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: derived from acquired/owned souls and soul data/config; reconstructed from saved soul collections |
| 34 | `CurrentSoulVariety` | not required (derived runtime value) | `BCS_PlayerProgressSubsystem.CurrentSoulVariety`: `IntProperty` | none beyond native reflection (no BP/event hits) | **Not persisted; no schema/migration change**: derived from distinct acquired souls/soul counts; reconstructed from saved soul collections |
| 35 | `bWonCoinFlip` | not required (runtime transient/getter) | `BCS_MainGameSubsystem.bWonCoinFlip`: `BoolProperty` | BP kismet x4 (GA_MainGameState_CoinFlip.uasset:4) | **Not persisted; no schema/migration change**: per-battle coin flip state consumed by GA_MainGameState_CoinFlip; reset each battle and not part of SaveGame |
| 36 | `CurrentTurn` | not required (runtime transient/getter) | `BCS_MainGameSubsystem.CurrentTurn`: `IntProperty` | BP kismet x8 (WB_MainGame_RountTurnCount.uasset:4, GA_MainGameState_ReduceAlcohol.uasset:2, GA_MainGameState_SuggestChangeRules.uasset:2); state_machine x6: BCS_MainGameSubsystem property and AddCurrentTurn method; event scripts x3: BCS_ChobiCondition_CurrentTurn condition class used by CS_Battle_Glass_Wait_Select | **Not persisted; no schema/migration change**: per-battle turn counter on main-game subsystem; persistent progress is ClearRoundIndex/EachRoundWinCounts, not in-battle turn |
| 37 | `bFamInRoom` | **required** (direct SaveGame property) | `BCS_SaveGame.bFamInRoom`: `BoolProperty` | event scripts: BCS_ChobiCondition_FamInRoom condition appears in CS_Battle_Start/CS_Battle_Win (condition class name, not raw token count) | **New profile v2 field** `fam_in_room` (JSON `bFamInRoom`, bool, default false); v1->v2 migration fills default, all v1 fields preserved. |
| 38 | `bLevelAdvancedOnThisStart` | not required (runtime transient/getter) | `BCS_MainGameSubsystem.bLevelAdvancedOnThisStart`: `BoolProperty` | state_machine x2: BCS_MainGameSubsystem property listing and reset note | **Not persisted; no schema/migration change**: per-start flag used while starting a game level (BCS_ChobiCondition_LevelAdvanced); recomputed each start |
| 39 | `bChooseBorderlessResolution` | not required (settings/UI flow) | none; related `BCS_GameUserSettings.BorderlessRenderResolution`: `StructProperty<IntPoint>` | exe neighbors: near UI method strings GetSkillEffects/OpenTrickList/RequiredSkillItems/GetLevelUpParamDiff (exe 0x78fe0b0..0x78fe258) and RunQualityBenchmark (exe 0x78fe4b0) | **Not persisted; no schema/migration change**: settings UI/flow local flag; no native UPROPERTY; display preference persistence is represented separately by BCS_GameUserSettings.BorderlessRenderResolution (settings schema), not profile save |

#### 3.2.1 Native reflection summary (usmap generated from the shipping exe)

- `BCS_SaveGame` has **46 own UPROPERTYs**: all 33 b08 confirmed-name fields are present, plus 13
  newly exposed properties. Of the 13: the 7 direct b20 tokens above, `GameLevel`
  (`IntProperty`, mirrored by `CurrentGameLevel`), and 5 out-of-scope properties (`AlcoholMax`,
  `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount` are `IntProperty`; `Difficulty` is
  `EnumProperty<EBCS_Difficulty>`).
- Native types resolved for existing r04 fields:
  - `LastSavedTime` is `StructProperty<DateTime>` (r04 stores a printable string; format remains a
    clean-room choice).
  - `UnlockedDrinkIDs`, `CurrentSkillItemIDs`, `AchievedEndingIDs`, `EndingIDsReachedThisRun` are
    `ArrayProperty` with `inner=IntProperty`; `AcquiredTipIDs`, `ReadTipIDs`, `SeenPaintingIDs`,
    `OwnedKeyItemIDs`, `EverAcquiredKeyItemIDs`, `PendingNextRoundSoulIDs`, `RecentAcquiredSoulIDs`
    are `ArrayProperty` with `inner=NameProperty`. r04 stores all ID lists as canonical string
    tokens (native `int32` IDs accepted and normalized on read) — unchanged in b20.
  - `AcquiredSoulCounts` is `MapProperty` `NameProperty -> IntProperty`; `EachRoundWinCounts` is
    `MapProperty` `IntProperty -> IntProperty`. r04 stores decimal-string keys — unchanged.
  - `RunAlcoholConsumed` is `IntProperty` (r04 uses JSON number/double for forward flexibility —
    unchanged in b20).
  - `SearchState` is `StructProperty<BCS_SearchSaveState>` with 12 own UPROPERTYs:
    `bInProgress`, `bWin`, `PlayerAlcohol` (`IntProperty`), `FamAlcohol` (`IntProperty`),
    `RemainingSearchCount`, `MaxSearchCount`, `SoulAssignments` (`ArrayProperty` of
    `BCS_SearchSavedSoulAssignment`), `RabbitSpotName`, `bRabbitFound`, `RabbitAssignments`
    (`ArrayProperty` of `BCS_SearchSavedRabbitAssignment`), `bFamRoomDocumentsRead`, `bBarDrinkUsed`.
  - Nested `BCS_SearchSavedSoulAssignment` = `{SpotName: NameProperty, SoulID: NameProperty}`;
    `BCS_SearchSavedRabbitAssignment` = `{SpotName: NameProperty, MemoID: NameProperty, bFound: BoolProperty}`.
- Related owner classes confirmed by usmap: `BCS_PlayerProgressSubsystem` (57 properties),
  `BCS_SoulSubsystem` (17), `BCS_MainGameSubsystem` (52), `BCS_GameLevelRoundData` (4),
  `BCS_KeyItemReturnOnWin` (2), `BCS_MainGameRuleDataAsset` (51, including
  `OneNightEndingCount: IntProperty`), `BCS_GameUserSettings` (18, including
  `BorderlessRenderResolution: StructProperty<IntPoint>`).

#### 3.2.2 New `ProfileSave` schema v2 fields (8)

| C++ field (`ProfileSave`) | JSON key | Native `BCS_SaveGame` property / usmap type | Source token(s) | Clean-room JSON type / default / rule |
|---|---|---|---|---|
| `game_level` | `gameLevel` | `GameLevel`: `IntProperty` | `CurrentGameLevel` (runtime mirror) | int [0, 1e9], default 0 |
| `level_win_count` | `levelWinCount` | `LevelWinCount`: `IntProperty` | `LevelWinCount` (direct), `CurrentLevelWinCount` (runtime mirror) | int [0, 1e9], default 0 |
| `skill_item_ranks` | `skillItemRanks` | `SkillItemRanks`: `MapProperty inner=IntProperty value=IntProperty` | `SkillItemRanks` (direct) | object: canonical decimal int32 ID token -> int [0, 1e9], max 1024 keys, default `{}` |
| `seen_skill_ranks` | `seenSkillRanks` | `SeenSkillRanks`: `MapProperty inner=IntProperty value=IntProperty` | `SeenSkillRanks` (direct) | same as `skillItemRanks` |
| `has_won_against_fam` | `bHasWonAgainstFam` | `bHasWonAgainstFam`: `BoolProperty` | `bHasWonAgainstFam` (direct) | bool, default false |
| `bar_drink_bonus_pending` | `bBarDrinkBonusPending` | `bBarDrinkBonusPending`: `BoolProperty` | `bBarDrinkBonusPending` (direct) | bool, default false |
| `fam_room_morning_talk_pending` | `bFamRoomMorningTalkPending` | `bFamRoomMorningTalkPending`: `BoolProperty` | `bFamRoomMorningTalkPending` (direct) | bool, default false |
| `fam_in_room` | `bFamInRoom` | `bFamInRoom`: `BoolProperty` | `bFamInRoom` (direct) | bool, default false |

The other 8 tokens covered by existing r04 fields need no schema change: `CurrentCoins` -> `coins`,
`CurrentPlayerLevel` -> `playerLevel`, `CurrentTotalXP` -> `totalXP`,
`CurrentRunAlcoholConsumed` -> `runAlcoholConsumed`, `ClearedRound` -> `clearRoundIndex`,
`CurrentEachRoundWinCounts` -> `eachRoundWinCounts`, `SearchAssignments` -> `search.soulAssignments`,
`CurrentSkillItems` -> `currentSkillItemIDs`.

#### 3.2.3 Profile schema v1 -> v2 and migration impact

- `kProfileSchemaVersion` changes from 1 to 2 in `src/save/include/dg/save/gameplay.hpp`.
- `make_profile_codec()` registers deterministic pure migration `1 -> 2`
  (`migrate_profile_v1_to_v2` in `src/save/src/gameplay.cpp`): parse the v1 payload with the 8 new
  fields optional, emit the v2 JSON shape, preserve every existing r04 field. Missing new fields
  take documented defaults (`0`, `{}`, `false`); invalid v1 payloads fail with `MigrationFailed`
  rather than silently defaulting. On-disk v1 `profile.sav` files load through `ProfileStore`
  with status `Loaded` and migrated values.
- `ChallengeSave`, `SystemSave` and `AchievementsSave` remain at schema v1: no b20 token proves a
  new challenge/system/achievement field, and their codecs gain no migration.
- The 22 not-required tokens have **no** schema or migration impact (runtime caches/derived values
  are rebuilt and transient flags reset).
- Host tests cover v2 round-trip/validation/clamping in `ProfileSaveRoundTripAndValidation` and a
  new `ProfileSaveV1Migration` case (codec v1 decode, on-disk `ProfileStore` migration, invalid
  v1 -> `MigrationFailed`).

#### 3.2.4 r04 schema discrepancies and follow-ups found by b20 reflection

These are documented but intentionally **not** changed by b20 (b20 scope is the 39 runtime tokens;
r04 schema changes need a separate migration decision):

- `BCS_SearchSaveState` native has 12 UPROPERTYs and does **not** contain `LockDrink` or
  `bResetGlassLocation`; r04 `SearchState` models both from b08 string-cluster evidence.
- Native `BCS_SearchSavedSoulAssignment` fields are `SpotName` (`NameProperty`) and `SoulID`
  (`NameProperty`); r04 uses JSON keys `spotID`/`soulID`. Native `SpotID` is not reflected.
- Native `BCS_SearchSavedRabbitAssignment` fields are `SpotName` (`NameProperty`), `MemoID`
  (`NameProperty`), `bFound` (`BoolProperty`); r04 models `spotName`/`memoID`/`bFaceDown`.
- Native `BCS_SearchSaveState.PlayerAlcohol`/`FamAlcohol` and `BCS_SaveGame.RunAlcoholConsumed`
  are `IntProperty`; r04 stores them as JSON numbers (double).
- `BCS_GameUserSettings.BorderlessRenderResolution` is `StructProperty<IntPoint>` and there is no
  `bChooseBorderlessResolution` UPROPERTY anywhere in the usmap dump. Also b08's second exe offset
  for `bChooseBorderlessResolution` (`0x78fe4b0`) is actually the neighbor string
  `RunQualityBenchmark`, not the token; only `0x78fe100` is a real token offset.
- Five newly exposed `BCS_SaveGame` properties are outside b20 scope: `AlcoholMax`,
  `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount` (`IntProperty`) and `Difficulty`
  (`EnumProperty<EBCS_Difficulty>`). They remain follow-up candidates for a future profile schema
  review.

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
- `not_persisted` (b08 hypothesis; resolved by b20): of the 39 runtime-cluster tokens, 17 are required (8 new `ProfileSave` v2 fields + 8 existing r04 fields covering 10 runtime mirrors) and 22 are not persisted/recomputed; see section 3.2.
- `compile_time_only`: developer_defaults_schema.fields + achievement/stat definitions + enum values

### 8.6 Platform adaptations

- PS4 has fixed system-managed output; WindowMode/Resolution/FrameRate/BorderlessRenderResolution/VSync (and most engine PC display fields) are not exposed as user settings. QualityIndex/TextSpeed/volumes/look/search options remain relevant.
- Keyboard layouts/key mappings are N/A for controller-only PS4 play; keep reserved arrays for optional USB keyboard support.
- No Steam/EOS SDK login on PS4; use local achievement records (BCS_AchievementBackend_Null-style) and keep pending flag/delta fields for a future platform bridge.
- SteamLanguage aliases remain lookup metadata only; persist CultureName among the 15 supported values and fall back to system language or first-run prompt.
- LastWindowTitle is PC window-manager specific; reserve key and write empty on PS4.
- Cap saved collections (e.g. known IDs/counts) defensively on load to avoid memory abuse from modified files.

## 9. Unknowns and next steps

- **Resolved by b20:** class ownership and native reflected types for `BCS_SaveGame` (46 own
  UPROPERTYs), `BCS_SearchSaveState` (12), its nested assignment structs, related subsystems and
  `BCS_MainGameRuleDataAsset` were decoded from the shipping exe usmap; transient-vs-persisted
  membership of all 39 runtime-cluster tokens is resolved (17 required, 22 not required, 0
  unknown; see section 3.2).
- **Still unresolved:** native UPROPERTY offsets and runtime default values, numeric enum values,
  function bodies (e.g. exact recomputation rules), and r04 discrepancies listed in section 3.2.4
  (`LockDrink`/`bResetGlassLocation`, `SpotID`/`SpotName`, `bFaceDown`/`bFound`, int-vs-double
  alcohol fields, and 5 out-of-scope native `BCS_SaveGame` properties).
- No game-specific save slot name literals were found; `SystemData` is a candidate, not proven as a slot name.
- `BCS_SystemSaveGame` serialized layout and contents are unknown.
- Storage location of selected language and boot-flow state (SystemSaveGame vs GameUserSettings vs INI) is unresolved.
- `BCS_AchievementRecord`/`StatRecord` full fields and `AchievementPending_EOS.sav` format/path are unknown.
- Whether save data is saved by `MySaveModule` vs engine `SaveGameSystem` was not determined beyond the module name config.
- Playtesting on a legal PC run is still useful to confirm that recomputed runtime state (caches,
  `CurrentTurn`, `bWonCoinFlip`, skill/trick transient flags) behaves identically after resume and
  to validate clean-room defaults.

Recommended next steps for the PS4 port:
1. Runtime integration should serialize `ProfileSave` schema v2 (8 new b20 fields) and rely on
   the registered v1->v2 migration for older host files; keep `ChallengeSave`/`SystemSave`/
   `AchievementsSave` at v1.
2. Validate the writable PS4 homebrew data path on target hardware and lock the root constant in one module.
3. Re-run `tools/gameplay/scan_save_clues.py --repak <repak.exe> --verify-schema analysis/gameplay/save_schema.json`
   (with `repak` available for config extraction) and `python tools/gameplay/verify_b20_token_evidence.py`
   in CI to detect drift if the original build or evidence files change.
4. Follow-up schema review: decide whether to align r04 `SearchState` with native
   `BCS_SearchSaveState`/nested struct fields and add the 5 newly exposed `BCS_SaveGame` properties
   (requires a profile/challenge schema bump and migration), and consider storing `RunAlcoholConsumed`
   as integer in a later schema version.
5. Optional deeper reverse engineering (runtime instrumentation of a legal PC run or function-body
   decode) to confirm recomputation rules and native UPROPERTY offsets/defaults.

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

# 4. b20 39-token evidence verifier (exe offsets, owner usmap dump, save_schema.json addendum,
#    docs table):
python tools\gameplay\verify_b20_token_evidence.py `
  --original C:\dgps4-cache\original `
  --mappings $env:TEMP\b20_mappings_all.txt
# Optional --mappings dump generation:
# tools\gameplay\state_probe\bin\Release\net10.0\StateProbe.exe --dump-mappings `
#   "^(BCS_(SaveGame|SearchSaveState|SearchSavedRabbitAssignment|SearchSavedSoulAssignment|PlayerProgressSubsystem|SoulSubsystem|MainGameSubsystem|KeyItemReturnOnWin|GameLevelRoundData|GameUserSettings|MainGameRuleDataAsset))$"
```

No original game binaries, media, or EOS credential values are stored in this repository.
