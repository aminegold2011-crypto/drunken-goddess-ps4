# p15 / agent-34 — B-T29 Blueprint ending trigger static closure

**Scope:** `p15` helper slice `B-T29-BLUEPRINT-ENDING-TRIGGER` — reachability of
`GA_MainGameState_Ending`, `GA_MainGameState_Ending_01` and
`GA_MainGameState_Ending_02` in the shipped Windows UE 5.8 build, plus the
complete 22-state `NextStateAbilityClass` graph, full-package import/NameMap
scan, native ending anchors and EventScript ending commands.

**Static verdict (high confidence, runtime breakpoint confirmation pending):**
`GA_MainGameState_Ending_01` and `GA_MainGameState_Ending_02` are **dead Blueprint
assets** in the shipped build. No static trigger path exists from any cooked
package, the shipping executable, any state asset or any EventScript. The shipped
ending path is EventScript `AchieveEnding` / `ShowEnding` / `HideEnding` commands
(ending IDs 1..11) backed by native implementations, plus direct Blueprint
presentation of `WB_Ending_Kari_C` in `GA_MainGameState_BustBartender`
(ending IDs 5 and 6) and in the unreachable `GA_MainGameState_Ending_01`
(ending ID 1 via inherited CDO).

This document accompanies the machine-checked evidence in
`analysis/gameplay/p15_agent34_ending_closure.json`
(128,488 bytes, file sha256
`b16a3d9a1624a61ca8db97258b9405549dbd46daa3072002041ecd87d3093446`,
`self_digest` `sha256:c6e7f3cfff78f6ed6dabcd071f61c198eefcba55511dd0ebf471a34e52d5d60e`).
The p05 input hash/size was refreshed by the agent-23 helper fold of the
T12/T13 Kismet decode (p05 JSON sha256
`4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa`, 341,299
bytes; the conclusion is unchanged).
Raw probe outputs and the original executable stay outside git; their hashes
and counts are recorded in the derived evidence.

## Inputs and provenance

| Input | Identity / result |
|---|---|
| Fresh StateProbe (`dgps4.state_probe/1`) | 31 requested / 31 loaded / 0 failed; CUE4Parse 1.2.2.202612; `GAME_UE5_8`; sha256 `c73b378f6928b13abe7468fc776ab9692ecf78eef485d88d5aaad5cbb4a3eb26`; 2,540,213 bytes |
| Fresh P15Probe package scan (`dgps4.agent34_import_scan/1`) | `IoPackage.ImportMap` + `NameMap` over all 4,201 cooked `.uasset`/`.umap` packages; pattern `GA_MainGameState_\|WB_Ending`; 54 import matches, 28 package NameMap matches, 0 failed; sha256 `546e0273c49f338f49c9e865e94d0962d00a9d7b147815be825a65d8bac9f300`; 43,423 bytes |
| Shipping executable | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`; 151,393,064 bytes; sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; image base `0x140000000` |
| EventScript decoded data | `analysis/gameplay/event_scripts_decoded.json`, sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`; 126 assets, 6,547 exported objects decoded |
| p05 recovered machine (T12/T13 amended by agent-23) | `analysis/gameplay/bar_state_machine_recovered.json`, sha256 `4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa` |
| Blueprint probe | `analysis/gameplay/blueprint_probe.json`, sha256 `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` |
| IoStore inventory | `analysis/iostore/packages.jsonl`, sha256 `1e40feb537a887c91263763f2f5f4f7043ff527c775c52416dba523513299b18`; 4,179 `.uasset` + 22 `.umap` = 4,201 packages; 16 ending-related packages |

The 31 fresh StateProbe assets cover all 22 `GA_MainGameState_*` assets,
`Ending`, `Ending_01`, `Ending_02`, `WB_Ending_Kari`, `WB_Ending`,
`DA_LocalizeTextData_EndingCall`, `DA_LevelLook_L4`, `T_ENDING_000`,
`DA_StaffRoll_Ending`, `DT_StaffRoll_Ending`, `DA_MainGameRule` and
`CS_Battle_GameOver`.

## 1. Blueprint ending assets

### `GA_MainGameState_Ending` (base ability, 3 exports)

- Parent from CDO `Class.Super`: `BCS_MainGameStateAbility` (`blueprint_probe`).
- Exports: `GA_MainGameState_Ending_C`, `GetDisplayText`, CDO
  `Default__GA_MainGameState_Ending_C`.
- Only function: `GetDisplayText` (export 1, 21 script expressions / 21 Kismet
  entries). It formats FText key `976ECF63436FBECE0BE87BA4FB1E4DC1` with source
  string `ED:{ID}-{Name}` and arguments `Name`, `ID` in that order.
- CDO properties: `Ending ID = -1`; no `Ending Name`.
- No `NextStateAbilityClass`; zero outbound state/object-const links.
- Imports of its class/CDO across all 4,201 packages: only its two Blueprint
  subclasses `GA_MainGameState_Ending_01` and `GA_MainGameState_Ending_02`.

### `GA_MainGameState_Ending_01` (4 exports, 2 functions, 14 expressions)

- Parent: `GA_MainGameState_Ending_C`.
- CDO: `Ending ID = 1`, `Ending Name = 敗北`.
- `K2_ActivateAbility` (3 expressions) is a thin override calling
  `ExecuteUbergraph_GA_MainGameState_Ending_01`.
- `ExecuteUbergraph_GA_MainGameState_Ending_01` (11 Kismet expressions):
  - K1 creates `WidgetBlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.WB_Ending_Kari_C'`.
  - K2 sets `Ending ID` on that widget from the inherited `self.Ending ID`
    instance variable (CDO value 1).
  - K3 carries formatted text key `D7C4F3C04187C6B2839848BE2A35306E`, source
    string `アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`.
  - K4 sets widget property `Message`; K5 calls `UserWidget:AddToPlayerScreen(0)`;
    K7 calls parent `GameplayAbility:K2_ActivateAbility`.
- **Zero external hard importers or NameMap hits** for
  `GA_MainGameState_Ending_01_C` / `Default__GA_MainGameState_Ending_01_C`
  across all 4,201 packages.

### `GA_MainGameState_Ending_02` (2 exports, 0 functions)

- Parent: `GA_MainGameState_Ending_C`.
- Exports are only `GA_MainGameState_Ending_02_C` and CDO
  `Default__GA_MainGameState_Ending_02_C`; no functions, 0 script expressions.
- CDO: `Ending ID = 2`, `Ending Name = 通常勝利`.
- **Zero external hard importers or NameMap hits** for
  `GA_MainGameState_Ending_02_C` / `Default__GA_MainGameState_Ending_02_C`
  across all 4,201 packages.

### Related Blueprint assets probed

- `WB_Ending_Kari` (17 exports, 3 functions, 39 expressions, parent
  `UserWidget`): see shipped presentation path below.
- `WB_Ending` (26 exports, 0 functions, parent `BCS_EndingWidget`): no functions,
  only its own package's NameMap mentions `WB_Ending`.
- `DA_MainGameRule` fresh CDO has 21 properties; none has `ending` in its name
  (`ending_named_properties = []`). The p05 note suggesting ending-ID fields on
  `DA_MainGameRule` is not supported by the fresh CDO probe.

## 2. Exhaustive import and NameMap scan (4,201 packages)

The custom P15Probe read `IoPackage.ImportMap` and `NameMap` for every cooked
`.uasset`/`.umap` package (not just `/Game/Bacchus`), resolving package imports
through `ResolveObjectIndex`. Scan failed on 0 packages.

- 54 import matches from 19 importer packages; 28 package NameMap matches.
- `GA_MainGameState_Ending_C` and `Default__GA_MainGameState_Ending_C` are
  imported only by `Ending_01` and `Ending_02` (inheritance).
- `WB_Ending_Kari_C` and `Default__WB_Ending_Kari_C` are imported only by
  `Ending_01` and `GA_MainGameState_BustBartender`.
- **`GA_MainGameState_Ending_01_C` / `Default__GA_MainGameState_Ending_01_C`
  and `GA_MainGameState_Ending_02_C` /
  `Default__GA_MainGameState_Ending_02_C` have zero importers in all 4,201
  packages** (class importers, CDO importers, all/external importers all empty).
- **`Ending_01` / `Ending_02` tokens also have zero NameMap hits outside their
  own packages.** Each appears only in its own package NameMap (which also
  contains its parent package path).
- Non-`GA_MainGameState_*` NameMap matches are exactly:
  `DA_LevelLook_L4` (lists five states, no ending states), `WB_Ending`
  (self-only), `CS_Search_DoorToBar`, `CS_Serach_ConfirmFinishSearch`,
  `BP_Drinker_Player` (all three reference `GA_MainGameState_Start`), and
  `WB_Ending_Kari` (self-only). None references `Ending_01`/`Ending_02`.

## 3. Complete 22-state graph (fresh CDOs + object constants + import scan)

Of the 22 states, **10 carry `NextStateAbilityClass`** and 12 do not
(`SelectGlassPlayer`, `SelectGlassBartender`, `1stCheers`, `CoinFlip`, `Cheer`,
`BustPlayer`, `BustBartender`, `BustBoth`, `GameOver`, `Ending`, `Ending_01`,
`Ending_02`). Object-constant state references add 14 further outbound edges
from 9 states. For every state, the import scan's imported state targets match
the CDO/Bytecode outbound targets; `Ending_01`/`Ending_02` import only their
parent `Ending` for inheritance.

- `NextStateAbilityClass` links (10):
  `Start → PlayDrinkToBoard`, `PlayDrinkToBoard → ShuffleDrinksOnBoard`,
  `ShuffleDrinksOnBoard → SelectTrickCard`, `SelectTrickCard → SelectGlassPlayer`,
  `SelectedGlassBoth → DrawCard`, `DrawCard → SuggestChangeRules`,
  `SuggestChangeRules → PlayDrinkToBoard`, `ChoiseSkillItem → SuggestChangeRules`,
  `ReduceAlcohol → PlayDrinkToBoard`, `CustomDeck → 1stCheers`.
- Object-constant state refs: `1stCheers → SelectGlassBartender`;
  `BustBartender → ChoiseSkillItem`;
  `BustPlayer → ChoiseSkillItem, GameOver`;
  `Cheer → BustBartender, BustBoth, BustPlayer`;
  `CoinFlip → SelectGlassBartender, SelectGlassPlayer`;
  `SelectGlassBartender → SelectGlassPlayer, SelectedGlassBoth`;
  `SelectGlassPlayer → SelectGlassBartender`;
  `SelectedGlassBoth → Cheer`; `ShuffleDrinksOnBoard → SelectTrickCard`.
- **Ending, Ending_01 and Ending_02 have zero inbound links (no state to any
  ending state) and zero outbound links.** No T29 edge exists in the recovered
  CDO graph.
- States with no outbound links at all: `BustBoth`, `Ending`, `Ending_01`,
  `Ending_02`, `GameOver`.

| State | Class | Exports / funcs / exprs | Ending ID | Ending Name | NextStateAbilityClass | Object-const state refs | Imported state targets |
|---|---|---|---|---|---|---|---|
| 1stCheers | `GA_MainGameState_1stCheers_C` | 9 / 7 / 112 | – | – | – | SelectGlassBartender | SelectGlassBartender |
| BustBartender | `GA_MainGameState_BustBartender_C` | 31 / 29 / 427 | – | – | – | ChoiseSkillItem | ChoiseSkillItem |
| BustBoth | `GA_MainGameState_BustBoth_C` | 8 / 6 / 47 | – | – | – | – | – |
| BustPlayer | `GA_MainGameState_BustPlayer_C` | 19 / 17 / 218 | – | – | – | ChoiseSkillItem, GameOver | ChoiseSkillItem, GameOver |
| Cheer | `GA_MainGameState_Cheer_C` | 45 / 43 / 745 | – | – | – | BustBartender, BustBoth, BustPlayer | BustBartender, BustBoth, BustPlayer |
| ChoiseSkillItem | `GA_MainGameState_ChoiseSkillItem_C` | 20 / 18 / 228 | – | – | SuggestChangeRules | – | SuggestChangeRules |
| CoinFlip | `GA_MainGameState_CoinFlip_C` | 7 / 5 / 100 | – | – | – | SelectGlassBartender, SelectGlassPlayer | SelectGlassBartender, SelectGlassPlayer |
| CustomDeck | `GA_MainGameState_CustomDeck_C` | 4 / 2 / 9 | – | – | 1stCheers | – | 1stCheers |
| DrawCard | `GA_MainGameState_DrawCard_C` | 14 / 12 / 204 | – | – | SuggestChangeRules | – | SuggestChangeRules |
| Ending | `GA_MainGameState_Ending_C` | 3 / 1 / 21 | -1 | – | – | – | – |
| Ending_01 | `GA_MainGameState_Ending_01_C` | 4 / 2 / 14 | 1 | 敗北 | – | – | Ending (parent) |
| Ending_02 | `GA_MainGameState_Ending_02_C` | 2 / 0 / 0 | 2 | 通常勝利 | – | – | Ending (parent) |
| GameOver | `GA_MainGameState_GameOver_C` | 8 / 6 / 51 | – | – | – | – | – |
| PlayDrinkToBoard | `GA_MainGameState_PlayDrinkToBoard_C` | 15 / 13 / 294 | – | – | ShuffleDrinksOnBoard | – | ShuffleDrinksOnBoard |
| ReduceAlcohol | `GA_MainGameState_ReduceAlcohol_C` | 6 / 4 / 33 | – | – | PlayDrinkToBoard | – | PlayDrinkToBoard |
| SelectGlassBartender | `GA_MainGameState_SelectGlassBartender_C` | 12 / 10 / 93 | – | – | – | SelectGlassPlayer, SelectedGlassBoth | SelectGlassPlayer, SelectedGlassBoth |
| SelectGlassPlayer | `GA_MainGameState_SelectGlassPlayer_C` | 16 / 14 / 258 | – | – | – | SelectGlassBartender | SelectGlassBartender |
| SelectTrickCard | `GA_MainGameState_SelectTrickCard_C` | 28 / 26 / 369 | – | – | SelectGlassPlayer | – | SelectGlassPlayer |
| SelectedGlassBoth | `GA_MainGameState_SelectedGlassBoth_C` | 13 / 11 / 155 | – | – | DrawCard | Cheer | Cheer, DrawCard |
| ShuffleDrinksOnBoard | `GA_MainGameState_ShuffleDrinksOnBoard_C` | 7 / 5 / 110 | – | – | SelectTrickCard | SelectTrickCard | SelectTrickCard |
| Start | `GA_MainGameState_Start_C` | 16 / 14 / 145 | – | – | PlayDrinkToBoard | – | PlayDrinkToBoard |
| SuggestChangeRules | `GA_MainGameState_SuggestChangeRules_C` | 28 / 26 / 304 | – | – | PlayDrinkToBoard | – | PlayDrinkToBoard |

## 4. Shipped ending paths

### 4.1 EventScript ending commands (11 scripts, ending IDs 1..11)

Decoded EventScript JSON contains 11 `BCS_ChobiCommand_AchieveEnding`, 11
`BCS_ChobiCommand_ShowEnding` and 11 `BCS_ChobiCommand_HideEnding` exports, one
of each in each of 11 scripts. Every ending ID 1..11 appears exactly once.
For each script the semantic order is `AchieveEnding` before `ShowEnding` before
`HideEnding`; thumbnail `T_ENDING_{(id-1)*10:03d}` and text keys
`END_{(id-1)*10:03d}` / `_VOICE` + a heading key in
`DA_LocalizeTextData_EndingCall` are exact for all 11.

| ID | Script | Export idx A/S/H | Exec pos A/S/H | Thumbnail | Name key | Heading key | Show fade / layout / zoom | Hide fade / keep |
|---|---|---|---|---|---|---|---|---|
| 1 | `Battle/CS_Battle_GameOver` | 0 / 4 / 2 | 5 / 7 / 18 | `T_ENDING_000` | `END_000` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.2 |
| 2 | `Event/EVENT_100/CS_EVENT_100_00` | 0 / 15 / 7 | 30 / 31 / 36 | `T_ENDING_010` | `END_010` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.7 |
| 3 | `Event/EVENT_END02/CS_EVENT_END02_00` | 0 / 61 / 34 | nested: 107 / 108 / 112 | `T_ENDING_020` | `END_020` | `END_HEADING_TRUE_Q` | 0.3 / – / – | 0.3 / 0.7 |
| 4 | `Event/EVENT_END03/CS_EVENT_END03_00` | 0 / 32 / 17 | 67 / 68 / 73 | `T_ENDING_030` | `END_030` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.7 |
| 5 | `Event/EVENT_END05/CS_EVENT_END05_00` | 0 / 15 / 7 | 31 / 32 / 37 | `T_ENDING_040` | `END_040` | `END_HEADING_BAD` | 0.0 / – / – | 0.3 / 0.7 |
| 6 | `Event/EVENT_END06/CS_EVENT_END06_00` | 0 / 24 / 7 | 47 / 48 / 53 | `T_ENDING_050` | `END_050` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.7 |
| 7 | `Event/EVENT_END07/CS_EVENT_END07_01` | 0 / 38 / 14 | 76 / 77 / 82 | `T_ENDING_060` | `END_060` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.7 |
| 8 | `Event/EVENT_END08/CS_EVENT_END08_00` | 0 / 41 / 20 | 63 / 64 / 71 | `T_ENDING_070` | `END_070` | `END_HEADING_BAD` | 0.3 / – / – | 0.3 / 0.7 |
| 9 | `Event/EVENT_END09/CS_EVENT_END09_00` | 0 / 31 / 13 | 76 / 77 / 82 | `T_ENDING_080` | `END_080` | `END_HEADING_TRUE` | 0.3 / – / – | 0.3 / 0.7 |
| 10 | `Event/EVENT_END10/CS_EVENT_END10_00` | 0 / 45 / 28 | 92 / 93 / 98 | `T_ENDING_090` | `END_090` | `END_HEADING_HAPPY` | 0.3 / `EBCS_EndingLayout::Full` / 1.55 | 0.3 / 0.7 |
| 11 | `Event/EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00` | 0 / 34 / 18 | 47 / 48 / 56 | `T_ENDING_100` | `END_100` | `END_HEADING_HAPPY` | 0.0 / `EBCS_EndingLayout::Full` / – | 0.3 / 1.0 |

Ending 10 also has `FocusX = 0.458`, `FocusY = 0.425` on ShowEnding. Ending 3
is the exception for linear top-level execution: its three ending commands are
nested in the `ElseCommands` array of top-level `CBS_Command_If_1` (export 117,
top-level exec position 32) at branch indexes 107 (Achieve), 108 (Show), 112
(Hide). All other ending commands are direct top-level entries.

Ending-related conditions in decoded scripts (15 total):

- `BCS_ChobiCondition_EndingAchieved` (6): `EVENT_120` exports 60/61/62 →
  EndingID 3 (non-negated); `CS_Search_Painting_Bar` export 23,
  `CS_Search_Painting_FamRoom` export 28 and `CS_Search_Painting_Toilet`
  export 26 → EndingID 7 with `bNegate = true`.
- `BCS_ChobiCondition_EndingReachedThisRun` (8, all `bNegate = true`):
  `EVENT_090` export 40 → EndingID 2; `EVENT_120` exports 63/66 → ID 4,
  64/67 → ID 3, 65/68/69 → ID 8.
- `BCS_ChobiCondition_OneNightEnding` (1): `EVENT_090` export 41.

Decoded EventScript JSON contains **zero** occurrences of
`GA_MainGameState_Ending`, `GA_MainGameState_Ending_01`,
`GA_MainGameState_Ending_02`, `WB_Ending_Kari` or `WB_Ending`. Its only four
`GA_MainGameState_` occurrences are `GA_MainGameState_Start` references in two
EventScript assets.

### 4.2 Ending localization and thumbnails

- `DA_LocalizeTextData_EndingCall`: 26 keys × 15 languages (`ja`, `en`,
  `zh-hans`, `zh-hant`, `ko`, `fr`, `de`, `pl`, `ru`, `pt-br`, `es`, `es-419`,
  `it`, `tr`, `th`). Keys: `END_000`, `END_000_VOICE`, …, `END_100`,
  `END_100_VOICE`, `END_HEADING_BAD`, `END_HEADING_TRUE_Q`,
  `END_HEADING_TRUE`, `END_HEADING_HAPPY`. All script keys exist.
- `T_ENDING_000`..`T_ENDING_100` (step 10) are all present as Texture2D
  packages in IoStore; every ShowEnding thumbnail path points to the matching
  ID's texture.
- `CS_Battle_GameOver` fresh probe (20 exports) matches the decoded ending
  commands on class/export index/property names and numeric values
  (`AchieveEnding` export 0 EndingID 1, `HideEnding` export 2 0.3/0.2,
  `ShowEnding` export 4 fade 0.3). StateProbe flattens FText table keys and
  instanced Image paths, so keys/thumbnails are taken from decoded JSON.

### 4.3 `WB_Ending_Kari` presentation flow

- 17 exports, 3 functions (`Construct`, `ExecuteUbergraph_WB_Ending_Kari`,
  `To GameOver`), parent `UserWidget`; widgets include
  `TextBlock_EndingID` and `TextBlock_EndingMessage`.
- Flow: creates `WB_GameOver_C`; runs
  `CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_GameOver.CS_Battle_GameOver'`
  via `CBS_ScriptLibrary:RunScript`; formats FText key
  `A277EB524F4944BE08AEC28EB59328A1` source `Ending ID {ID}` with argument `ID`
  from `Ending ID` (int→int64); sets `TextBlock_EndingID` then
  `TextBlock_EndingMessage` (from `Message`); delays 5.0 s; gets
  `BCS_PlayerProgressSubsystem`; calls `AchieveEnding(Ending ID)`.
- Virtual calls in `ExecuteUbergraph_WB_Ending_Kari`: `RemoveFromParent`,
  `To GameOver`, `SetText`.

### 4.4 Direct Blueprint ending presentation in `BustBartender`

`GA_MainGameState_BustBartender.ExecuteUbergraph_GA_MainGameState_BustBartender`
(334 expressions) directly creates `WB_Ending_Kari_C` twice, bypassing
`Ending_01`/`Ending_02`:

- K290 Create `WB_Ending_Kari_C` → K291 `SetIntPropertyByName Ending ID = 5` →
  K292 `AddToPlayerScreen`.
- K294 Create `WB_Ending_Kari_C` → K295 `SetIntPropertyByName Ending ID = 6` →
  K296 `AddToPlayerScreen`.
- K298 then creates `WB_Choise_C` (`/Game/Bacchus/Art/UI/Choice/WB_Choise.WB_Choise_C`).

## 5. Native executable anchors

Original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064, image base `0x140000000`.

### String probes (all occurrences in the exe file)

- Blueprint ending probes absent in both ASCII and UTF-16: every probe has 0/0
  hits — `GA_MainGameState_Ending`, `GA_MainGameState_`, `Ending_01`,
  `Ending_02`, `WB_Ending_Kari`, `WB_Ending`, `EndingCall`,
  `MainGame/State/ED`, `GA_MainGameState_Start`.
- Native ending names present:
  - `AchieveEnding`: ASCII `0x1478d1270`; UTF-16 `0x147840b34`, `0x14785e5d2`.
  - `ShowEnding`: UTF-16 `0x147867694`, `0x147881b62`, `0x1479393e8`.
  - `HideEnding`: UTF-16 `0x14784a2c4`, `0x1478662ca`, `0x147938fa0`.
  - `NextStateAbilityClass`: ASCII `0x1478d3960`.
  - `TransitionToNextState`: ASCII `0x1478d2d38`.
  - `GetDisplayText`: ASCII `0x147579b70`, `0x147579bf8`; UTF-16
    `0x147579b10`, `0x147579b80`.
- Command class name strings (UTF-16 only, 2 occurrences each, `kismet`-style
  metadata): `BCS_ChobiCommand_AchieveEnding` at `0x147840b12`/`0x14785e5b0`,
  `BCS_ChobiCommand_ShowEnding` at `0x147867672`/`0x147881b40`,
  `BCS_ChobiCommand_HideEnding` at `0x14784a2a2`/`0x1478662a8`.

### Function anchors, callers and data references

| Function | Range / entry | E8 callers | Qword refs (vtable/data) |
|---|---|---|---|
| `TransitionToNextState` | `0x144e03940`–`0x144e03a6b` | none | none |
| Generic transition resolver | `0x144d38f20`–`0x144d39048` | `0x144ccec85`, `0x144e03a45` | none |
| Resolver UFunction thunk | `0x144ccea50`–`0x144cced27` | none | `0x147852228` |
| `AchieveEnding` impl | `0x144e051a0` | `0x144d1abde`, `0x144d72391` | none |
| `AchieveEnding` exec thunk | `0x144d1ab70`–`0x144d1abf3` | none | `0x147919318` |
| `AchieveEnding` command wrapper | `0x144d72190`–`0x144d723ae` | none | `0x14785e568` |
| `ShowEnding` | `0x144d86610`–`0x144d8693d` | none | `0x147881af8` (vtable+0x2a0) |
| `HideEnding` | `0x144d7f010`–`0x144d7f1eb` | none | `0x147866260` (vtable+0x2a0) |

RIP-relative string references: `ShowEnding` references string VA
`0x1479393e8` 4 times (`0x144d866ef`, `0x144d8672f`, `0x144d867c3`,
`0x144d86805`); `HideEnding` references string VA `0x147938fa0` twice
(`0x144d7f092`, `0x144d7f119`).

### Recovered instruction-level semantics

- **Generic resolver `0x144d38f20`** (args: `rcx` out int*, `rdx` object,
  `r8` ptr, `r9` out struct, stack arg5 `[rsp+0x1b0]`, arg6 `[rsp+0x1b8]`):
  null `rdx` writes `*out = -1` (`0x144d38f5a`/`0x144d38f5f`). Otherwise calls
  virtual `[vtable+0x790](obj, &ctx, r8, arg5, arg6)` (`0x144d38f84` load,
  `0x144d38fac` call). It compares result index `[ptr+0xc]` against global
  `0x14891bb08` and tests a flags dword from table `0x14891bb00` with mask
  `0x10200000` (`0x144d38fd8`/`0x144d38ff2`); invalid/flagged results branch to
  `0x144d3900e` and write `*out = -1`. Valid results call `0x1448dee70`
  (`0x144d39007`), then cleanup calls `0x144863ab0`/`0x144863fd0`.
- **`TransitionToNextState` `0x144e03940`**: stores `this` in `rbx`; tests
  manager flag `byte[mgr+0x18d] & 8` (`0x144e0399c`) and skips at `0x144e03a4a`.
  Reads source state class ptr from `[rbx+0x490]` (`0x144e039a9`), loads
  `lea` class ptr `0x1476a4fb0` (`0x144e039b0`), zeroes `edi` (`0x144e039b7`),
  calls `0x14487b540` (`0x144e03a25`), then invokes resolver at `0x144e03a45`
  with out `&[rbp+0x67]`, rdx from call result, r8 `&[rbp+0x6f]`, r9
  `&[rbp-0x59]`, stack arg5 `edi` (=0), stack arg6 `-1` (`0x144e03a2e`), and
  tail-jumps `[vtable+0x430]` at `0x144e03a64`. This is the generic
  `NextStateAbilityClass` transition path; it has no Blueprint-ending special
  case and is not called for the dead ending assets.
- **Resolver UFunction thunk `0x144ccea50`**: loads class ptr `0x1476a4fb0`
  (`0x144cceb12`), fills the resolver context, calls helper `0x144862630`
  (`0x144ccec46`) then resolver at `0x144ccec85`, writes returned int to
  `[r14]` (`0x144ccec99`).
- **`AchieveEnding` wrapper `0x144d72190`**: reads `EndingID` at `[rsi+0x98]`
  (`0x144d722b1`); non-positive (`<= 0`) branches to `0x144d7235d`; scans
  array at `[rax+0x68]` count `[rax+0x70]` (`0x144d722bf`/`0x144d722c5`) with
  `imul rdx, rax, 0x38` (`0x144d72328`), requiring entry `byte[+0x18]==0`
  (`0x144d72334`) and `dword[+0x20]==EndingID` (`0x144d72339`). Only when an
  entry is found does it call `0x144cc7f10` (`0x144d72373`), pass gate
  `0x144d7238a` → `0x144d72396`, and call `AchieveEnding` impl at `0x144e051a0`
  (`0x144d72391`).
- **`AchieveEnding` impl head `0x144e051a0`**: tests `edx` (`EndingID`) and
  jumps to `0x144e05387` if zero (`0x144e051a0`/`0x144e051a2`), else calls
  `0x144e09c70` (`0x144e051bd`). Its two E8 callers are the command exec thunk
  (`0x144d1abde`) and the command wrapper gate (`0x144d72391`).
- **`ShowEnding` / `HideEnding`** are distinct native command functions with
  vtable/data qword slots at `0x147881af8` / `0x147866260` and internal
  references to their own UTF-16 command-class strings; no Blueprint ending
  asset names are referenced anywhere in the executable.

## 6. Classification and remaining runtime gate

**Static classification:** `B-T29-BLUEPRINT-ENDING-TRIGGER` is statically
closed as `blueprint_ending_abilities_unreachable_dead_assets_in_shipped_build`.
`GA_MainGameState_Ending_01/_02` are unreachable dead Blueprint assets; the
shipped ending implementation is EventScript commands + native commands +
direct `WB_Ending_Kari_C` presentation in `BustBartender`.

**Confidence and limitation:** high static confidence. No live game process or
debugger breakpoint was captured in this helper slice, so the p05 next probe
remains the final runtime gate:

1. Break on `0x144e051a0` (and caller `0x144d72391` / wrapper `0x144d72190`),
   `0x144d86610` (ShowEnding), `0x144d7f010` (HideEnding),
   `0x144d38f20` (resolver) and `0x144e03940` (TransitionToNextState).
2. Play GameOver (`BustPlayer → GameOver`), normal clear and challenge clear.
3. Expect hits in AchieveEnding/ShowEnding/HideEnding/`WB_Ending_Kari` for
   endings; expect **zero** loads/hits for `GA_MainGameState_Ending_01_C` /
   `_02_C`. If either loads, capture its caller and reopen T29.

Outstanding static limits: IoStore scan reads import/NameMap metadata, not
Blueprint bytecode execution; a runtime path constructed purely from a string
not present in the exe or any NameMap would evade the scan. StateProbe
flattens FText table keys and instanced Image structs; keys/thumbnails come from
committed decoded EventScript JSON and agree with the fresh
`CS_Battle_GameOver` probe on class/export/property/numeric values. Native
pseudocode is instruction-level (no symbolic UE property-name recovery inside
the resolver virtual call beyond the observed vtable slot/global offsets).

## Reproduction

Run from `repo/` (offline check needs only Python stdlib):

```powershell
python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check
python -X utf8 tests/gameplay/test_p15_agent34_ending_closure.py -v
```

Deep exe verification (requires `pefile` + `capstone` and original exe outside
git):

```powershell
python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check --verify-exe `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
```

Re-emit derived evidence from raw probes in the temp workspace:

```powershell
python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --emit `
  --state-probe "$env:TEMP\opencode\p15_agent34\state_probe.json" `
  --import-scan "$env:TEMP\opencode\p15_agent34\import_scan_all.json" `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
  --out analysis/gameplay/p15_agent34_ending_closure.json
```
