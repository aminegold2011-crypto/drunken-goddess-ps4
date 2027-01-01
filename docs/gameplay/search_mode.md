# Search Mode and Collection Mechanics

> **Historical original-build research (task b10).** Statements below about
> clean-room fallbacks/implementation describe the wave 1-4 prototype, which
> wave 5 supersedes. Wave-5 recovered search rules/dossiers are on branches
> `p06`/`p41`/`p59`; replacement runtime integration (`p16`) is still claimed
> and unmerged. Current status: [project_status.md](../project_status.md);
> wave-5 plan: [real_port_plan.md](../ps4/real_port_plan.md).

Research deliverable for task **b10**. This document inventories the Search mode of the original UE5 Windows build and reconstructs its user flow and rules from the cooked package JSON export.

- Machine-readable companion: [`analysis/gameplay/search_mode.json`](../../analysis/gameplay/search_mode.json) (1,358,834 bytes, SHA256 `C01D12EA01316188477FBEA66C5810819DA440B4541FCD19596EE76FF21AF7A6`)
- Deterministic extractor: [`tools/gameplay/extract_search_mode.py`](../../tools/gameplay/extract_search_mode.py)
- Input export: cooked JSON mirror of 3,672 packages (`cooked_json`, manifest SHA256 `f99678263fcc01a061e1a90dca485f8cb0e6736b393574f9989366f43f95c2b5`, reproduced by agent 55; see `reports/tasks/b10.md`). No original binaries or media are committed.

Evidence labels used throughout:

- **[V] Verified** — directly read from the cooked package JSON, localization tables, or the generated `search_mode.json`.
- **[H] Hypothesis** — inferred from names, fields, script context, or conventions; not executable in the exported data.
- **[B] Blocker / unresolved** — data is missing, opaque, or not decoded.

---

## 1. Inventory at a glance

Counts from `analysis/gameplay/search_mode.json` (`counts` section):

| Area | Count | Notes |
|---|---:|---|
| Cooked packages indexed | 3,672 | `.uasset.json` / `.umap.json` under `cooked_json` |
| Core Search-mode UI widgets (`Art/UI/SeachMode`) | 9 | directory is misspelled **`SeachMode`** in the game |
| Related UI widgets | 10 | dialogue, tips, tutorial, choices, black belt, autosave, menu soul button |
| Search Event scripts (`EventScript/Search`) | 27 | all present; 1,897 command nodes, 367 comment nodes (comment text absent) |
| Referenced Event scripts (direct + transitive) | 19 | 18 present with 837 command nodes; `EVENT_060/CS_EVENT_060_00` missing |
| InteractPoint DataAssets | 14 | `BCS_InteractPointDataAsset` |
| Map interact actors | 30 | 21 `BP_InteractObjectReward_C`, 8 `BP_InteractObject_Rabbit_C`, 1 `BP_ApproachMessage_C` |
| Key-item packages | 9 | 3 `DA_KeyItem_*`, 3 `BP_EVE*`, 2 `MI_EVE110_KeyFade_*`, 1 master material |
| GameLevel DataAssets | 5 | `DA_GameLevel_01`..`05` |
| Souls | 54 | 11 Common, 2 Special, 41 Unique |
| Tips | 1 asset / 17 entries | 14 `Memo*` + 3 `PaintingMemo*` |
| MainGame maps (`.umap`) | 20 | 1 persistent + 5 always-loaded + 14 dynamic sublevels |
| `Gameplay/Search` packages | 27 | player, abilities, interact objects, rabbit, targeting, data |
| `Gameplay/Character/Fam` packages | 91 | directory census only; individual Fam assets appear where referenced |
| Localization tables | 17 tables / 15 languages | 672 distinct text tokens referenced; 646 resolved, 26 unresolved Base placeholders |
| Referenced packages (all extracted refs) | 384 | 382 present, 2 missing |
| Audio packages reachable from Search scripts | 76 | 72 `SoundWave`, 3 `SoundCue`, 1 `SoundAttenuation` |
| Movie media packages | 11 | `FileMediaSource` records; actual `.mp4` files are original media, not committed |
| Materials / post-process assets | 10 | all present in export |

### 1.1 Directory / package census (verified)

| Inventory key | Package prefix | Packages |
|---|---|---:|
| `ui_search_mode` | `/Game/Bacchus/Art/UI/SeachMode` | 9 |
| `event_scripts_search` | `/Game/Bacchus/EventScript/Search` | 27 |
| `gameplay_search` | `/Game/Bacchus/Gameplay/Search` | 27 |
| `interact_points` | `/Game/Bacchus/Gameplay/MainGame/InteractPoint` | 14 |
| `souls` | `/Game/Bacchus/Gameplay/MainGame/Soul` | 54 |
| `key_items` | `/Game/Bacchus/Gameplay/MainGame/KeyItem` | 9 |
| `game_levels` | `/Game/Bacchus/Gameplay/MainGame/Level` | 5 |
| `tips` | `/Game/Bacchus/Gameplay/MainGame/Tips` | 1 |
| `maps_main_game` | `/Game/Bacchus/Maps/Sandbox/MainGame` | 20 |
| `text_tables` | `/Game/Bacchus/Text` | 17 |

The complete sorted package lists and cooked class names are in `inventory` and the individual sections of the JSON.

---

## 2. UI inventory

All widgets below are `WidgetBlueprintGeneratedClass` packages. "Widgets" counts direct children of the `WidgetTree` export; "Slots" counts slot exports carrying a `Content` reference. Animations are `WidgetAnimation` export names (typically `*_INST` instances).

### 2.1 Core Search-mode widgets (`/Game/Bacchus/Art/UI/SeachMode/`)

| Widget | Exports | Widgets / slots | Animations | Key content and text bindings **[V]** |
|---|---:|---:|---|---|
| `WB_InteractInputButton` | 41 | 6 / 5 | `FadeIn_INST`, `FadeOut_INST` | `CanvasPanel_24`, `DialogueBox`, `HorizontalBox_0`, `KeyGlyph`, `Overlay_31`, `TextBlock_55`; `KeyGlyph.Text` = `Base:TextBlockDefaultValue` (unresolved) |
| `WB_ItemGet` | 17 | 6 / 5 | — | `Backdrop`, `Dialogue_Frame`, `Image_Item`, `OkButton`, `Root`, `ScaleBox_0`; `OkButton.ComponentText` = `SYS_05BTN_MNU_060` ("OK"); frame mounts `WB_CommonDialogue_ForSearch` |
| `WB_RewardAcceptDialogue` | 15 | 5 / 4 | — | `DialogueBox_sub`, `Root`, `Text_DescMain`, `Text_DescSub`, `Text_Heading`; all three text blocks are unresolved Base placeholders (likely set at runtime) |
| `WB_SearchLevelRoundBanner` | 36 | 6 / 5 | `In_INST`, `Out_INST` | `HorizontalBox_LevelRound`, `Image_Obi`, `Overlay_Round`, `Root`, `TextBlock_Level`, `TextBlock_Round`; CDO format texts `SYS_05BTN_TURN_000` ("Level {0}") and `SYS_05BTN_TURN_010` ("Round {0}") |
| `WB_SearchMode` | 17 | 3 / 2 | `FadeInMessage_INST` | `CanvasPanel_21`, `WB_Coin`, `WB_MainGame_DialogueText`. This is `BP_Player_Search`'s `Search Mode UI Class` |
| `WB_SoulResult` | 114 | 56 / 55 | — | `WB_Common_Frame` frame, `BackgroundBlur`, `Dim`, `SoulPopup`, `SoulPopupNameText`, `SoulPopupDescriptionText`, `StatusList`; stat rows for `Label_Alcohol` (`SYS_05BTN_MNU_020` "Max Intoxication"), `Label_LP` (`SYS_05BTN_MNU_021` "Lives (number of candles)"), `Label_InitialHand` (`SYS_05BTN_MNU_022` "Starting Hand Size"), `Label_HandLimit` (`SYS_05BTN_MNU_023` "Max Hand Size"); `OkButton` (`SYS_05BTN_MNU_060` "OK"); `WB_SoulResult_SoulIcon` |
| `WB_SoulResult_SoulIcon` | 6 | 2 / 1 | — | `SizeBox_Root`, `SoulIcon` |
| `WB_SoulTrickHelpDialog` | 14 | 6 / 5 | — | `DialogBox`, `Dim`, `OkButton`, `RankPanelBox`, `RankPanelScale`, `Root`; CDO texts `SYS_05BTN_MNU_051` ("Required Intoxication: {0}"), `SYS_05BTN_ING_021` ("Required Intoxication"), `OkButton` "OK" |
| `WB_SoulTrickResult` | 34 | 16 / 15 | — | `BackButton` (`SYS_05BTN_MNU_014` "Back"), `OkButton` "OK", `WB_Common_Frame` (`SYS_05BTN_MNU_010` "Drunken Deception"), `BackGuideGlyph`, `CardArea`, `TrickImageOnRight`, `RankPopupOnRight`, `UnknownText` (`SYS_05BTN_MNU_050` "???"); CDO help labels `SYS_05BTN_MNU_051` / `SYS_05BTN_ING_021` |

### 2.2 Related UI widgets

| Widget | Package suffix | Exports | Widgets / slots | Animations | Notes **[V]** |
|---|---|---:|---:|---|---|
| `WB_CommonDialogue_ForSearch` | `Art/UI/Common` | 39 | 17 / 16 | — | Dialogue frame with `DialogueBox`, `DialogueBox_Obi`, `Text_Heading`, `Text_Sub`, `SoulTrickHelpButton` (`WB_Guide_Button`), spacers; used as `WB_ItemGet` frame |
| `WB_GameMenu_SoulButton` | `Art/UI/GameMenu` | 8 | 3 / 2 | — | `NavButton`, `SizeBox_Root`, `SoulIcon` |
| `WB_TipsList` | `Art/UI/Tips` | 30 | 14 / 13 | — | `EntryGrid`, `EntryScroll`, page controls (`NextPageButton`, `PreviousPageButton`, `PageText`), `BackButton`; frame text `SYS_BAR_TIPS` ("Notes" / "NOTES") |
| `WB_TipsList_Entry` | `Art/UI/Tips` | 15 | 5 / 4 | — | `EntryText`, `NavButton`, `NewBadge` (`SYS_05BTN_MNU_030` "NEW"), `Overlay_Entry`, `SizeBox_Root` |
| `WB_TutorialDialog` | `Art/UI/Common` | 26 | 12 / 11 | — | `Text_Title`, `Text_Body`, `Text_SubTitle`, `OkButton`, title obi/frame; runtime text binding unresolved |
| `WB_MessageBlackBelt` | `Art/UI/Common` | 19 | 3 / 2 | `Start_INST` | `Image_23`, `Overlay_18`, `TextBlock_38`; used by `ShowBlackBelt` commands |
| `WB_AutoSaveToast` | `Art/UI/Common` | 32 | 4 / 3 | `In_INST`, `Out_INST` | `TextBlock_AutoSave` = `SYS_AUTOSAVE_000`; named by `DA_MainGameRule.AutoSaveToastClass` |
| `WB_ChoiseSimple` | `Art/UI/Choice` | 6 | 2 / 1 | — | `CanvasPanel_25`, `ChoicePanel`; the choice widget used by every `WaitChoice` / `WaitChoiceWithHelp` in Search scripts |
| `WB_Common_TrickCancelButton` | `Art/UI/Common` | 8 | 3 / 2 | — | `LabelText` = `SYS_05BTN_MNU_014` "Back", `SkipButton`, `RootSize`; named by `DA_MainGameRule.TrickCancelButtonClass` with offset `(-190, -170)` |
| `WB_Guide_Button` | `Art/UI/Common` | 8 | 3 / 2 | — | `OpenButton`, `Overlay_0`, `SizeBox_0`; mounted by `WB_CommonDialogue_ForSearch.SoulTrickHelpButton` |

**[H]** Exact runtime mounting of widgets not directly referenced by a script (e.g. `WB_SoulResult`, `WB_SoulTrickResult`, `WB_RewardAcceptDialogue`, `WB_ItemGet`) is executed by native/Blueprint `ShowItemGet`, `ShowSoulResult`, etc.; the mapping is inferred from command names and widget purpose, not from decompiled Blueprint bytecode.

---

## 3. Maps, interactables and key items

### 3.1 MainGame map set and persistent map

`/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame` references 19 streaming sublevels (all present):

| Type | Sublevels **[V]** |
|---|---|
| `LevelStreamingAlwaysLoaded` (5) | `LV_Sandbox_MainGame_Env`, `_GamePlay`, `_Prop`, `_InteractObject`, `LV_Sandbox_Opening_Env` |
| `LevelStreamingDynamic` (14) | `_Sequencer`, `_Collision`, `_Light_MainGame_Backup`, `_Light_Search_Backup`, `Opening_Prop`, `Opening_Light`, `_Light_Search`, `_Light_MainGame`, `_Fog_MainGame`, `_Fog_Seach_Lose`, `_Fog_Seach_Win`, `LV_Sandbox_SearchMode_Fam`, `_Light_Event000`, `_Fog_Event000` |

Verified warp points (tag / relative location / yaw):

| Map | Actor | Tag(s) | Location (X, Y, Z) | Yaw |
|---|---|---|---|---:|
| `LV_Sandbox_MainGame_GamePlay` | `Actor_3` | `Lose` | (-1410.85, -633.32, -500.0) | -30 |
| `LV_Sandbox_MainGame_GamePlay` | `BP_WarpPoint_C_1` | `AfterInteractGlass` | (0, 0, 74.001) | -90 |
| `LV_Sandbox_MainGame_GamePlay` | `BP_WarpPoint_C_2` | `OP_DoorOutSide` | (808.92, -181.34, 80.0) | 150 |
| `LV_Sandbox_MainGame_GamePlay` | `BP_WarpPoint_C_3` | `OP_DoorInSide` | (609.74, -66.34, 170.0) | 150 |
| `LV_Sandbox_MainGame_GamePlay` | `BP_WarpPoint_C_4` | `OP_EnterBar` | (539.55, 17.66, 4.0) | -160 |
| `LV_Sandbox_MainGame` | `BP_WarpPoint_C_0` | `OP_SitChair` | (1.60, -19.20, 154.94) | -90 (pitch -50) |

- `LV_Sandbox_MainGame_GamePlay` contains the Search player actor `BP_Player_Search_C_1` at `(0, 0, 94.001)`, yaw `-90`.
- Every `BP_WarpPoint_C` carries a `CameraComponent` (blueprint default `FieldOfView = 80`, relative Z `155`).
- `LV_Sandbox_SearchMode_Fam` (Fam room sublevel) contains only two extracted BP actors: `BP_LookPlayerCamera_C_1` and `BP_SendEventVolume_C_1` (`[H]` logic for room state/volume events lives in Blueprint bytecode).
- `LV_Sandbox_MainGame_InteractObject` contains the 30 search interaction actors listed below. Map actor placement transforms are stored as component-relative properties; world-space composition was not simulated **[B]**.

### 3.2 InteractPoint DataAssets and bound actors

All 14 assets are `BCS_InteractPointDataAsset`. `bIsEnabled` defaults to true when the property is omitted in the export.

| DataAsset (short) | SpotID enum | Script | Notable stored fields **[V]** |
|---|---|---|---|
| `DA_InteractPoint_BackRoomDoor` | `BackRoomDoor` | `CS_Search_FamRoomDoor` | — |
| `DA_InteractPoint_BarPainting` | `BarPainting` | `CS_Search_Painting_Bar` | `HiddenPaintingMaterial = MI_SPECIALART_Blank`; `HiddenPaintingSourceMaterials = [MI_SPECIALART_020, MI_Picture02]` |
| `DA_InteractPoint_BookPile` | `BookPile` | `CS_Search_Tips` | `AppearOn = EBCS_SoulSearchResult::Win` |
| `DA_InteractPoint_DoorToBar` | `DoorToBar` | `CS_Search_DoorToBar` | — |
| `DA_InteractPoint_DoorToToilet` | `DoorToToilet` | `CS_Search_DoorToToilet` | `bIsEnabled = false` |
| `DA_InteractPoint_FamRoomDocuments` | `FamRoomDocuments` | `CS_Search_FamRoomDocuments` | `bIsEnabled = false` |
| `DA_InteractPoint_FamRoomDoorInside` | `FamRoomDoorInside` | `CS_Search_FamRoomExit` | — |
| `DA_InteractPoint_FamRoomMemo` | `FamRoomMemo` | `CS_Search_FamRoomMemo` | `bIsEnabled = false` |
| `DA_InteractPoint_FamRoomPainting` | `FamRoomPainting` | `CS_Search_Painting_FamRoom` | — |
| `DA_InteractPoint_KeyGoddessFragment` | `SpecialPoint00` | `CS_Search_KeyItem_GoddessFragment` | — |
| `DA_InteractPoint_KeyGold` | `KeyItemSpot01` | `CS_Search_KeyItem_Gold` | — |
| `DA_InteractPoint_KeySilver` | `KeyItemSpot00` | `CS_Search_KeyItem_Silver` | — |
| `DA_InteractPoint_Stool` | `Stool` | `CS_Serach_ConfirmFinishSearch` | script name contains the shipped misspelling `Serach` |
| `DA_InteractPoint_ToiletPainting` | `ToiletPainting` | `CS_Search_Painting_Toilet` | `HiddenPaintingMaterial = MI_SPECIALART_Blank`; `HiddenPaintingSourceMaterials = [MI_SPECIALART_010]` |

Map actors in `LV_Sandbox_MainGame_InteractObject`:

| Actor | Class | SpotID | Bound DataAsset | Stored flags / text **[V]** |
|---|---|---|---|---|
| `BP_InteractObjectReward_C_0` | Reward | `DoorToToilet` | `DA_InteractPoint_DoorToToilet` | `FocusingText = SYS_BAR_TOILET_DOOR`; action text `SYS_05BTN_INT_000`; outline material `MI_OverlayOutline_Red` |
| `..._1` | Reward | `Stool` | `DA_InteractPoint_Stool` | action text `SYS_BAR_FEMME` ("Talk"); `InteractActionTextWhileFamInRoom = SYS_BAR_NOFEMME` ("Where's Femme?") |
| `..._2` | Reward | `Gramophone` | none | action text `SYS_05BTN_INT_000` |
| `..._3` | Reward | `KeyItemSpot00` | `DA_InteractPoint_KeySilver` | `Delta Location (0,15,0)`, effect scale 0.05 |
| `..._4` | Reward | `GramophoneBox` | none | action text `SYS_05BTN_INT_000` |
| `..._5` | Reward | `BookPile` | `DA_InteractPoint_BookPile` | focus outline `MI_OverlayOutline_Focus_Glow_Gray`; hint outline `MI_OverlayOutline_Hint_SoulGlow_M2_Gray`; `Effect Offset (0,0,-20)`; `Effect Scale 0.05`; `bShowHintOutlineWithoutAura = true`; `bInteractOnlyFromFront = true`; `InteractFrontYawOffset = 50` |
| `..._6` | Reward | `WallMirror` | none | `Delta Location (0,15,0)`; focus outline `MI_OverlayOutline_Focus_Glow_Mirror`; hint outline `MI_OverlayOutline_Hint_SoulGlow_M2_Mirror`; special key souls use `WallMirror` as `FixedSpotCandidates` |
| `..._7` | Reward | `PaintingRight` | none | — |
| `..._8` | Reward | `PaintingLeft` | none | `Delta Location (0,5,0)` |
| `..._9` | Reward | `Armor` | none | — |
| `..._10` | Reward | `KeyItemSpot01` | `DA_InteractPoint_KeyGold` | `Delta Location (0,15,0)` |
| `..._11` | Reward | `CounterShelf` | none | `Delta Location (0,15,0)`; `Effect Offset (0,0,-18.06133)`; `Effect Scale 0.05` |
| `..._12` | Reward | `FamWallet` | none | — |
| `..._13` | Reward | `SpecialPoint00` | `DA_InteractPoint_KeyGoddessFragment` | `Delta Location (0,15,0)` |
| `..._14` | Reward | `ToiletMirror` | none | `bCanInteractWhenLose = true`; Ice01–03 use `ToiletMirror` as fixed spot |
| `..._15` | Reward | `DoorToBar` | `DA_InteractPoint_DoorToBar` | `bCanInteractWhenLose = true`; hint `..._Gray`; `bShowHintOutlineWithoutAura = true`; action text `SYS_05BTN_INT_010` ("Back to the Bar"); `Delta Location (0,0,680.8443)` |
| `..._16` | Reward | `BackRoomDoor` | `DA_InteractPoint_BackRoomDoor` | `bInteractOnlyFromFront = true` |
| `..._17` | Reward | `FamRoomDoorInside` | `DA_InteractPoint_FamRoomDoorInside` | `bInteractOnlyFromFront = true`; `bInsideFamRoom = true` |
| `..._20` | Reward | `BarPainting` | `DA_InteractPoint_BarPainting` | — |
| `..._21` | Reward | `ToiletPainting` | `DA_InteractPoint_ToiletPainting` | `bCanInteractWhenLose = true` |
| `..._22` | Reward | `FamRoomPainting` | `DA_InteractPoint_FamRoomPainting` | `bInsideFamRoom = true` |
| `..._0` | Rabbit | `RabbitBarTable` | — | — |
| `..._1` | Rabbit | `RabbitBox` | — | — |
| `..._2` | Rabbit | `RabbitFamRoomSide` | — | — |
| `..._3` | Rabbit | `RabbitUnderFamTable` | — | — |
| `..._4` | Rabbit | `RabbitTreasureBox` | — | — |
| `..._5` | Rabbit | `RabbitToilet` | — | `AppearOn = EBCS_SoulSearchResult::Lose`; `bCanInteractWhenLose = true` |
| `..._6` | Rabbit | `RabbitFamRoomChair` | — | `RequiredKeyItemID = KEY_GODDESS_FRAGMENT`; `bInsideFamRoom = true` |
| `..._7` | Rabbit | `RabbitArmorStool` | — | — |
| `..._0` | ApproachMessage | — | — | `ApproachMessage = SYS_BAR_TOILET_DOOR` |

Notes:

- Reward actor numbering skips 18 and 19.
- None of the 8 rabbit actors is bound to a `DA_InteractPoint_*`; their shared Blueprint `BP_InteractObject_Rabbit` supplies `Script = CS_Search_Rabbit`, `FocusSound = SearchFocus`, `InteractSound = CheckButton`, `InteractActionText = SYS_05BTN_INT_000`, plus `InteractBox` (55×55×100), `RabbitSprite`, `MemoSprite`, `SmokeFlipbook`.
- Actors without a `DA_InteractPoint_*` (Gramophone, GramophoneBox, WallMirror, PaintingLeft/Right, Armor, CounterShelf, FamWallet, ToiletMirror, all rabbits) are still interactable by class/ID; their gameplay behavior either lives in native code or is unused. Only `WallMirror`/`ToiletMirror` have explicit soul-data spot links **[V]**; the rest is **[H]/[B]**.
- **Interesting misspelling:** the UI folder is `SeachMode`, the script `CS_Serach_ConfirmFinishSearch` is misspelled, and sublevels are `Fog_Seach_Lose` / `Fog_Seach_Win`; clean-room code should use corrected names internally and keep only asset lookup tables mapping the original names.

### 3.3 Key items

| Package | Class | KeyItemID | Name / description text | Display spot / icon / hooks **[V]** |
|---|---|---|---|---|
| `DA_KeyItem_Silver` | `BCS_KeyItemDataAsset` | `KEY_SILVER` | `SYS_00KEY_01_00` "Silver Key" / `SYS_00KEY_01_01` "Key of Sin. Opens and closes Hell." | `KeyItemSpot00`; icon `Skillcard_SilverKey_KARI` |
| `DA_KeyItem_Gold` | `BCS_KeyItemDataAsset` | `KEY_GOLD` | `SYS_00KEY_02_00` "Golden Key" / `SYS_00KEY_02_01` "Key of Absolution. Opens and closes Hell." | `KeyItemSpot01`; icon `Skillcard_GoldKey_KARI` |
| `DA_KeyItem_GoddessFragment` | `BCS_KeyItemDataAsset` | `KEY_GODDESS_FRAGMENT` | `SYS_00KEY_03_00` "Goddess Fragment" / `SYS_00KEY_03_01` "Key of the Mother. Seals the demon and opens the Goddess." | `SpecialPoint00`; no `Icon` property; `UnlockDrinksOnFirstGrant = [DA_Drink_0120]`; `GrantOnFamDefeatedBy = DA_SkillItemV2_0009` |
| `BP_EVE110_Key_Gold` | `BlueprintGeneratedClass` | — | — | Cutscene/item BP stub in package (only construction script marker exported) |
| `BP_EVE110_Key_Silver` | `BlueprintGeneratedClass` | — | — | same |
| `BP_EVE_GoddessFragment` | `BlueprintGeneratedClass` | — | — | same |
| `MI_EVE110_KeyFade_Gold` / `_Silver` | `MaterialInstanceConstant` | — | — | parent `M_EVE110_KeyFade`; texture parameter to `T_KEY_I_01_GoldKey` / `T_KEY_I_00_SilverKey` |
| `M_EVE110_KeyFade` | `Material` | — | — | translucent, unlit, two-sided key fade material |

Item-get images used in scripts: `T_KEY_I_01_GoldKey`, `T_KEY_I_00_SilverKey`, `T_KEY_I_02_GoddessKey`.

---

## 4. Player, input, camera and interaction targeting

- **Player Blueprint** `BP_Player_Search` (`/Game/Bacchus/Gameplay/Search/Player/BP_Player_Search`): 32 exports, 15 functions (including `Start Search Phase`, `End Search Mode`, `On Serach Exhaused`, `OnChangeSearchableCount`, `SetupLight`, `Talk Last Search Turn`, and Enhanced Input handlers for `IA_Move` / `IA_Look` / `IA_Interact`).
- **CDO defaults [V]:** `Search Mode UI Class = WB_SearchMode`; `SearchModeCharacterDataAsset = Data_PlayerSearch`; `Is Won = true`; `Timer Check Distance` handler 0; neutral spawn transform (`Rotation W=1`, `Scale 1`).
- **Key components [V]** (full list in JSON: `AbilitySystem`, `Arrow1_GEN_VARIABLE`, `CharacterMesh0`, `CharMoveComp`, `CollisionCylinder`, `DefaultSceneRoot_GEN_VARIABLE`, `GameplayCamera_GEN_VARIABLE`, `SpotLight_GEN_VARIABLE`):
  - `CharMoveComp` (`CharacterMovementComponent`): `MaxWalkSpeed = 105`, `MaxWalkSpeedCrouched = 105`.
  - `CollisionCylinder` (`CapsuleComponent`): `CapsuleHalfHeight = 90`.
  - `GameplayCamera_GEN_VARIABLE` (`GameplayCameraComponent`): relative location `(0, 0, 65)`.
  - `SpotLight_GEN_VARIABLE` (`SpotLightComponent`): `OuterConeAngle = 30`, `AttenuationRadius = 500`, `Intensity = 0`, `SoftSourceRadius = 150`, `CastShadows = false`, `bVisible = false`, `bUseInverseSquaredFalloff = false`, relative location `(-0.0017, -2.0792, 173.3515)`, rotation `(-89.069, -630.046, 540)` — an inactive/non-shadowed cone (likely used by focus code) **[H]**.
- **Data asset** `Data_PlayerSearch` (`BCS_SearchModeCharacterDataAsset`): `PropertyBag` declares two `Float` properties, `MoveSpeed` and `CameraRotationSpeedRate`, with `SerialSize = 10`; their serialized values are not decoded in the JSON export **[B]**.
- **Abilities** (`Gameplay/Search/Player/Ability/`, 4 Blueprint classes):
  - `GA_SearchMode_Player` — activation graph + `ExecuteUbergraph`.
  - `GA_SearchMode_Player_SearchInteractObject` — functions `OnRejected`, `OnTargetReady_...`, `K2_ActivateAbility`, `K2_OnEndAbility`, event receivers.
  - `GA_SearchMode_Player_StartFromLose` — functions `DecreseFamAlcohol` [shipped typo], `On Intearcted Door To Bar` [shipped typo], four `OnFinish_*` callbacks.
  - `GA_SearchMode_Player_StartFromWin`.
  - Kismet bytecode bodies are not disassembled **[B]**.
- **Camera rigs:** `CR_FirstPerson_Search` (8 exports; array of BoomArm `Vector3dCameraVariable_0`, SetRotation, FieldOfView, AutoFocus), `CR_FirstPerson_Search_Toilet` (wraps `CR_FirstPerson_Search` plus an Offset node), and `CSV_PlayerCamera_Search` with 5 variables: bool `true`, float `80`, vector `(0,0,25)`, rotator `(-10,-90,0)`, vector `(0,0,-40)`.
- **Input Mapping Context** `IMC_Search` (`/Game/Bacchus/Gameplay/Input/IMC_Search`): 15 default mappings:
  - `IA_Move` (9): `W` + Swizzle; `S` + Swizzle + Negate; `A` + Negate; `D`; `Up` + Swizzle; `Down` + Swizzle + Negate; `Right`; `Left` + Negate; `Gamepad_Left2D` + DeadZone + Scalar.
  - `IA_Interact` (4): `E`, `SpaceBar`, `Enter`, `Gamepad_FaceButton_Bottom`.
  - `IA_Look` (2): `Mouse2D` + `BCS_InputModifier_LookSettings`; `Gamepad_Right2D` + Negate + DeadZone + `BCS_InputModifier_LookSettings`.
  - All mappings use `InheritSettingsFromAction` and `PlayerMappableKeySettings = None`.
- **Interaction targeting preset** `DT_TargetPreset_Interact` (5 ordered tasks):
  1. `TargetingSelectionTask_Trace_0`: sphere trace, channel `TraceTypeQuery3`, `CollisionProfileName = NoCollision`, swept radius `5`, trace length `100`, source offset `(0,0,80)`, complex trace, ignore source actor.
  2. `TargetingFilterTask_ActorClass_0`: require `BP_InteractObjectReward` or `BP_InteractObject_Rabbit`.
  3. `BCS_TargetingFilterTask_InteractSide_0`.
  4. `BCS_TargetingFilterTask_Occluded_0` with `SourceOffset (0,0,80)`.
  5. `TargetingFilterTask_SortByDistance_0`.
- **`BP_InteractObjectReward`** (45 exports, 30 functions):
  - Exact functions (30): `ApplyFocusOverlay`, `ApplyHintOutline`, `BeginFocusExit`, `CanGetAnyAward`, `CanInteract`, `ChobiStopAura`, `ClearHintOutline`, `EndFocus`, `ExecuteUbergraph_BP_InteractObjectReward`, `HasAnyWardData`, `HideDialogueForSearch`, `HideSoul`, `Interacted`, `On Confierm Reward` [shipped typo and spaces], `OnAccept`, `OnEndSearchMode`, `OnEndedDelegate_Event`, `OnReject`, `OnStartSearchMode`, `ReceiveBeginPlay`, `ReducePlayerAlcohol`, `RefreshHintOutline`, `Remove Widgets`, `ShowChoiseWidget`, `ShowDialogueForSearch`, `StartFocus`, `Stop Aura`, `StopSoulLoopSE`, `UpdateSoulTransform`, `UserConstructionScript`. There is no `ShowSoul` function.
  - Components: `Arrow_GEN_VARIABLE`, `Box_GEN_VARIABLE`, `DefaultSceneRoot_GEN_VARIABLE`, `SoulRoot_GEN_VARIABLE`, `SoulAura_Loop_GEN_VARIABLE` (AudioComponent, `Sound = SoulAura_Loop`, `bAutoActivate = false`), `PF_GHOST_A_GEN_VARIABLE` (PaperFlipbookComponent, relative rotation yaw 90, scale 0.01).
  - CDO defaults: `System Template = NS_AnimeAura_Noise_Hard_Blue`, `Outline Material = MI_OverlayOutline_Focus_Glow`, `HintOutlineMaterial = MI_OverlayOutline_Hint_SoulGlow_M2`, `FocusScale = 1.0`, `FocusLiftHeight = 5.0`, `Effect Scale = 0.1`, `Effect Offset = (0,0,0)`, `Delta Location = (0,0,0)`, `InteractActionText = Base:0830083D40E79686120BA7912E6785FD` (unresolved placeholder).
- **`BP_ApproachMessage`**: 2 functions (`ReceiveActorBeginOverlap`, `ExecuteUbergraph`); `Trigger` box extent `(90, 90, 120)`. Used once in the map for the toilet door message.
- **`BP_WarpPoint`**: no exported functions; `CameraComponent` FOV 80, relative Z 155.

---

## 5. Global Search / MainGame rules

`DA_MainGameRule` (`/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule`, 21 properties) is the top-level rule asset:

| Property | Value **[V]** |
|---|---|
| `LevelRoundBannerClass` | `WB_SearchLevelRoundBanner` |
| `AutoSaveToastClass` | `WB_AutoSaveToast` |
| `TrickCancelButtonClass` | `WB_Common_TrickCancelButton` |
| `TrickCancelButtonOffset` | `X = -190`, `Y = -170` |
| `InitialAlcoholMax` | `14` |
| `InitialUnlockedDrinks` | `DA_Drink_0010`, `DA_Drink_0020` |
| `GameLevelDatas` | 5 entries: `DA_GameLevel_01`..`05` |
| `FamAnimationChooserTable` | `CT_MovieSource_Fam_V3` |
| `PlayerLevelDataTable` | `DT_PlayerLevelStatus` |
| `NegaPulse` | `DA_NegaPulse` |
| `LevelLookSrsOutlineMaterial` | `MI_PP_SRSOutline` (note: Search-specific level-look material instances `MI_PP_SRSOutline_Search`, `MI_PP_LevelLook_L2/L3/L4_Search` also exist) |
| `HardModifiers` | `FamSkillsIgnoringFamAlcoholCondition = [DA_FamSkillItem_0006]`; `FamSkillComboWeightMultipliers = [{SkillItem: DA_FamSkillItem_0006, Multiplier: 2.0}]`; `FamAlcoholMaxMultiplier = 1.5` |
| `DrinkTransformRules` | 2 rules: `DA_Drink_0010` (Weak) → `DA_Drink_0030` at `Rate = 30`; `DA_Drink_0010` → `DA_Drink_0040` at `Rate = 100`; both require target drink unlocked |
| `DrinkDeckPatterns` | 4 weighted patterns: `(Strong 1, Weak 2, Weight 45)`, `(2, 1, 45)`, `(0, 3, 5)`, `(3, 0, 5)` |
| `FamSkillItemDataAssets` | 18 entries: `DA_FamSkillItem_0001`..`0009`, `0011`..`0019` (0006 named in HardModifiers) |
| `CheckSkillItem` | `DA_SkillItemV2_0001` |
| `MaxSearchAvailableCount` | `4` |
| `SearchAvailableCountDenominator` | `5` |
| `EscapeSpecialSouls` | `DA_Soul_Unique_Ice01`, `Ice02`, `Ice03` |
| `SelfDestructTrick` / `SelfDestructUseCount` | `DA_SkillItemV2_0003` / `3` |

**[H]** Field names suggest `MaxSearchAvailableCount` and `SearchAvailableCountDenominator` govern how many choices/items are offered per search round, `EscapeSpecialSouls` are the lose-escape reward chain, and `SelfDestructTrick` is a limited-use trick during Search; exact consumption logic is not in the exported scripts/bytecode. **[B]**

### 5.1 Game levels

| Asset | LevelIndex | Reroll cost | Rounds (FamAlcoholMax) | Advance condition **[V]** | Search BGM | Battle BGM by min alcohol | Fam skill items / combos | Look / texture |
|---|---:|---:|---|---|---|---|---|---|
| `DA_GameLevel_01` | omitted (1) | omitted | 3: 6, 12, 18 | enabled; requires `KEY_SILVER` (`DA_KeyItem_Silver`) | `bgm070` | `bgm020-1` @0, `bgm020-2` @7, `bgm020-4` @14 | 5 items / 0 combos | — |
| `DA_GameLevel_02` | 2 | 20 | 3: 36, 42, 48 | enabled; requires `KEY_GOLD` | `bgm080` | `bgm030-1` @0, `bgm030-2` @14, `bgm030-4` @27 | 7 / 6, base chance 0.4 | `DA_LevelLook_L2` |
| `DA_GameLevel_03` | 3 | 30 | 3: 66, 72, 78 | enabled; `bRequireScriptApproval = true`; requires `KEY_GODDESS_FRAGMENT` and `RequiredLevelWinCount = 3`; `KeyItemsLostOnLevelStart = [Silver, Gold]`; `KeyItemsReturnedOnWin = [{LevelWinCount: 3, KeyItems: [Silver, Gold]}]` | `bgm090` | `bgm040-1` @0, `bgm040-2` @21, `bgm040-4` @41 | 11 / 9, chance 0.7 | `DA_LevelLook_L3` |
| `DA_GameLevel_04` | 4 | 40 | 3: 108, 138, 168 | enabled; `RequiredLevelWinCount = 3` (no key-item requirement) | `bgm100` | `bgm050-1` @0, `bgm050-2` @27, `bgm050-4` @54 | 14 / 15, chance 1.0 | `DA_LevelLook_L4`; `SearchFamTexture = T_FAM_STAND2_I_TYPEA` |
| `DA_GameLevel_05` | 5 | 50 | **99** entries across `InternalLevel` 1–12: internal 1 (`FamTableLevel` 1) 8 entries, alcohol 6..13; internal 2 (table 1) 9 entries, 23..31; internal 3 (table 1) 9 entries, 42..50; internal 4–6 (table 2) 9 each, 62..70 / 83..91 / 105..113; internal 7–11 (table 3) 9 each, 128..136 / 152..160 / 177..185 / 203..211 / 230..238; internal 12 (table 3) 1 entry, 258. `RerollCostBaseOverride` is 0 for entries 0–9 and 60 from entry 10 onward | enabled; `RequiredLevelWinCount = 99` | `bgm140` | `bgm060_1` @0, `bgm060_2` @28, `bgm060_4` @55 | 14 / 0 | — |

**[H]** Level order is `01`→`05` by `LevelIndex` (L1 omits `LevelIndex`, so default 1 is inferred from naming/order). L3's key-item loss/return fields imply Silver and Gold are temporarily removed during L3 and restored after three level wins; exact state mutation lives in code. L5 is a 99-round challenge ladder with varying Fam alcohol ceilings.

---

## 6. Soul and collection mechanics

### 6.1 Catalog summary (verified)

`souls.summary` from all 54 `DA_Soul_*` DataAssets (`BCS_SoulDataAsset`):

- Categories: `Common: 11`, `Special: 2`, `Unique: 41`. Category comes from optional `Category` enum on Special assets, otherwise from filename prefix (`Common_`, `Unique_`).
- `RequiredCoin`: `50` on 49 souls, `10` on 3 (Ice01–03), absent (`null`) on 2 (Gold01, Silver01).
- `AppearOn = Lose`: 3 (`Ice01`..`Ice03`).
- `bGuaranteedWhenAvailable = true`: 5 (Gold01, Silver01, Ice01, Ice02, Ice03).
- `DrawSeriesID` counts: `Virtue` 7, `Dareka` 3, `Envy/Gluttony/Greed/Lust/Pride/Sloth/Wrath` each 4.
- `AcquireScript` only on Gold01 (`CS_Search_GetKey_Gold`) and Silver01 (`CS_Search_GetKey_Silver`).
- `AppearOn` is `Lose` on exactly 3 souls (Ice01–03); the other 51 omit it. The 5 guaranteed souls are Special Gold01, Special Silver01 and Unique Ice01–03; **no Common soul is guaranteed**.

### 6.2 Common souls (11)

All cost 50 coins (`RequiredCoin = 50`) and have no `DrawSeriesID`/`DrawWeight`.

| Soul | Effect fields **[V]** |
|---|---|
| `Common_Blessed01` | `NextRoundEffect`: `RequiredAlcoholOffset = -3`, `DrawSkillItemCount = 1`, `DrawSkillItemCandidates` = weighted `DA_SkillItemV2_0001/0002/0003` (weight 1 each) |
| `Common_Drunkard01` | `NextRoundEffect.AlcoholMaxBonus = 6` |
| `Common_Miser01` | `NextRoundEffect.CoinGainedMultiplier = 2.0` |
| `Common_Rejection01` | `NextRoundEffect.FreeChangeCountBonus = 1` |
| `Common_Envy05` | requires `SOULS_UNIQUE_ENVY04`; `SpecialDrinkRateBoosts` `DA_Drink_0100` ×2.0 |
| `Common_Gluttony05` | requires `SOULS_UNIQUE_GLUTTONY04`; `DA_Drink_0110` ×2.0 |
| `Common_Greed05` | requires `SOULS_UNIQUE_GREED04`; `DA_Drink_0090` ×2.0 |
| `Common_Lust05` | requires `SOULS_UNIQUE_LUST04` + `RequiredTipID = LustSoul`; `DA_Drink_0070` ×2.0 |
| `Common_Pride05` | requires `SOULS_UNIQUE_PRIDE04`; `DA_Drink_0050` ×2.0 |
| `Common_Sloth05` | requires `SOULS_UNIQUE_SLOTH04`; `DA_Drink_0060` ×2.0 |
| `Common_Wrath05` | requires `SOULS_UNIQUE_WRATH04`; `DA_Drink_0080` ×2.0 |

### 6.3 Special key souls (2)

Both are guaranteed when available, use `FixedSpotCandidates = [EBCS_SearchModeInteractPointID::WallMirror]`, grant a key item, run a dedicated acquisition script, and give `PassiveEffect.HandLimitBonus = 1`. Both define `ChoiceAcceptText = SYS_05BTN_DRK_SOUL_000` ("Swallow") and `ChoiceRejectText = SYS_05BTN_DRK_SOUL_010` ("Don't swallow").

| Soul | AppearCondition **[V]** | AcquireEffect / script | Icons **[V]** |
|---|---|---|---|
| `DA_Soul_Special_Silver01` | `AllowedGameLevels = [1]`; `RequiredLevelWinCount = 3` | `GrantKeyItems = [DA_KeyItem_Silver]`; `AcquireScript = CS_Search_GetKey_Silver` | `PF_GHOST_A_00_SilverKey` / `..._Menu` |
| `DA_Soul_Special_Gold01` | `MinGameLevel = 2`; `AllowedGameLevels = [2]`; `RequiredLevelWinCount = 3` | `GrantKeyItems = [DA_KeyItem_Gold]`; `AcquireScript = CS_Search_GetKey_Gold` | `PF_GHOST_A_00_GoldKey` / `..._Menu` |

Both share `WallMirror` with no `DA_InteractPoint_*` asset; the actor `BP_InteractObjectReward_C_6` has that SpotID and the Mirror hint outline, which is consistent with the special soul appearing there **[H: mounting/award wiring is code-side]**.

### 6.4 Unique souls (41)

| Group | Count | RequiredCoin / DrawWeight / Series | Verified mechanics |
|---|---:|---|---|
| `Ice01`–`Ice03` | 3 | 10 / no weight / no series | `AppearOn = Lose`; guaranteed; `FixedSpotCandidates = [ToiletMirror]`; chain `Ice01 → Ice02 → Ice03` via `AppearCondition.RequiredSoulIDs`; `PassiveEffect`: `AlcoholMaxBonus` 5 / 8 / 12 plus `FreeChangeCountBonus = 1` |
| Virtues: `Charity01`, `Courage01`, `Faith01`, `Hope01`, `Justice01`, `Order01`, `Prudence01` | 7 | 50 / 10 / `Virtue` | `PassiveEffect.AlcoholMaxBonus = 5` on all 7; `AppearCondition.MinGameLevel`: Hope 2, Faith 3, Justice 4, Prudence 4, Courage 5, Order 5, Charity none (always available); icons `PF_GHOST_A_02_PassiveNormal` |
| `Dareka01`–`Dareka03` | 3 | 50 / 10 / `Dareka` | `AcquireEffect`: `RankUpSkillItems` (`DA_SkillItemV2_0001/0002/0003`) + `RankUpTo` 1 / 2 / 3; chain `Dareka01 → 02 → 03` through `RequiredSoulIDs`; icons `PF_GHOST_A_01_NormalTrick` |
| Seven sin series: `Envy`, `Gluttony`, `Greed`, `Lust`, `Pride`, `Sloth`, `Wrath`, each `01`–`04` | 28 | 50 / weight 5 (Envy, Lust), 10 (Gluttony, Sloth), 15 (Greed, Pride), 20 (Wrath) / series = sin name | Chain `01 → 02 → 03 → 04` through `RequiredSoulIDs`; `01` `AcquireEffect.UnlockDrinks` = `DA_Drink_0100` (Envy), `0110` (Gluttony), `0090` (Greed), `0070` (Lust), `0050` (Pride), `0060` (Sloth), `0080` (Wrath); `02`/`03`/`04` grant `RankUpSkillItems` + `RankUpTo` 1/2/3 with the sin's skill item — Envy `DA_SkillItemV2_0010`, Gluttony `0007`, Greed `0004`, Lust `0009`, Pride `0008`, Sloth `0005`, Wrath `0006`; `Envy01` requires `RequiredUnlockedSpecialDrinkCount = 4`; Lust-line assets carry `TipID = LustSoul`; icons `PF_GHOST_A_01_SpecialTrick_050..110` (Pride 050, Sloth 060, Lust 070, Wrath 080, Greed 090, Envy 100, Gluttony 110) |
| `Dareka` / `Virtue` draw weights | — | weight 10 | Higher weight values presumably mean higher draw frequency; exact roll algorithm is not exported **[H]/[B]** |

`AcquireEffect` / `PassiveEffect` / `NextRoundEffect` / `AppearCondition` field names are data; how the game combines them into hand size, alcohol, coin, and skill-item effects is outside the readable scripts **[H]/[B]**.

### 6.5 Tips list

`DA_Tips` contains exactly 17 entries. Every entry stores `{ID, Title, TextKey, TextTable, Body, bOverrideListText, ListText}`; `Title`/`Body` are inline FText None placeholders and `TextKey` carries the runtime key.

- `Memo###` entries (14): `Memo000, Memo010, Memo020, Memo030, Memo040, Memo050, Memo060, Memo070, Memo080, Memo090, Memo100, Memo110, Memo120, Memo140` — `TextKey = SYS_MEMO_###`, `TextTable = None`.
- `PaintingMemo01/02/03` — `TextKey = SYS_DIALOGUE_FEMMEART_01/02/03`, `TextTable = DA_LocalizeTextData_UI`.
- `SYS_MEMO_130_TITLE` / `SYS_MEMO_130_TEXT` exist but `Memo130` is **not** in `DA_Tips`; it is shown as a tutorial by `CS_Search_FamRoomMemo` ("Femme Soule's Note": "Good morning, Darling. / You had sweet dreams, didn't you?").

**[H]** `Memo` keys (`SYS_MEMO_*`) are expected to resolve against `DA_LocalizeTextData_Item` at runtime (they are not present as FText table refs in `DA_Tips`; the JSON keeps the original `TextTable=None`). All 17 `TextKey`s are strings, not localized tokens, so the localization `tables` reference counts do not include them.

---

## 7. Audio, movies, comic and visual assets

### 7.1 Search-relevant audio cues (verified SoundWave fields unless noted)

Breakdown of the 76 `audio` packages by class: 72 `SoundWave` + 3 `SoundCue` + 1 `SoundAttenuation`. `SoundClassObject` resolves to `SC_SE` or `SC_BGM`:
- Effects: 45 `SoundWave` + 2 `SoundCue` with `SoundClassObject = SC_SE` (47 total). 41 of the 45 `SoundWave` effects are one-shots; the 4 looping ones are `SoulAura_Loop`, `TextType_SOUL`, `T_PRERENDER_PAINFUL` and `Footstep_Outside`. Only `SoulAura_Loop` sets `MaxDistance = 400` and an attenuation (`SA_Seach_Soul`, the sole `SoundAttenuation` package, no overridden properties); all other effects have no attenuation override.
- BGM: 27 looping `SoundWave` (`SoundClassObject = SC_BGM`, `bLooping = true`) + 1 non-looping `SoundCue` (`SC_bgm010_Once`, 120 s, `MaxDistance = 2097152`, `VolumeMultiplier = 1.0`), no attenuation.

| Package / cue | Duration (s) | Notes |
|---|---:|---|
| `SE/SearchFocus` | 0.522 | focus sound on interactable rabbit (BP default) |
| `SE/Soul_Interact` | 1.923 | soul interaction |
| `SE/Soul_Confess` | 2.498 | soul confess (before drink) |
| `SE/Soul_Gain` | 1.864 | soul gained |
| `SE/SoulAura_Loop` | 10.667 | looping; `MaxDistance = 400`; attenuation `SA_Seach_Soul` (typo in original) |
| `SE/TextType_SOUL` | 1.508 | looping dialogue typing voice |
| `SE/SoundCue/SC_MainGame_Serach_FootStep` | 0.846 (SoundCue) | name misspelled `Serach`; SC_SE, VolumeMultiplier 1.0 |
| `SE/Drinking` | 0.397 | drink gulp |
| `SE/KeyPuke`, `SE/KeyReveal` | 3.430 / 1.493 | key acquisition puke/reveal |
| `SE/Book_Open`, `SE/Memo_Open` | 0.928 / 0.357 | tips / note UI |
| `SE/TrickCardVanish` | 1.0 | rabbit vanish |
| `SE/SitDown` | 1.269 | stool sit |
| `SE/DoorIsLocked`, `SE/OpenFamDoor`, `SE/CloseFamDoor`, `SE/OpenToiletDoor`, `SE/OpenBarDoor_Entrance`, `SE/TOILET_STAIRS` | 0.981 / 1.5 / 1.0 / 2.494 / 1.453 / 4.625 | door and stairs cues |
| `SE/CRIME`, `SE/T_PRERENDER_PUNISHMENT` | 6.233 / 6.467 | key cutscene audio (note: `T_PRERENDER_PUNISHMENT` also exists as a movie `FileMediaSource` — same basename, different asset) |
| BGM `bgm070`, `bgm080`, `bgm090` | 104.727 each | L1 / L2 / L3 Search BGM |
| BGM `bgm100` | 89.885 | L4 Search BGM |
| BGM `bgm110` | 94.857 | Fam-room painting return BGM |
| BGM `bgm120` | 105.931 | Challenge mode Fam talk BGM |
| BGM `bgm140` | 74.667 | L5 Search BGM |
| BGM `bgm150_2` | 60.923 | normal Fam talk BGM (non-L4) |
| BGM `bgm160` | 141.818 | painting/comic BGM |
| BGM `bgm180` | 98.0 | L4 / challenge level 4 Fam talk BGM |

The JSON `audio` array lists 76 packages total (including battle BGMs `bgm020..060`, event cues and transitive references) with every `referenced_by` source.

### 7.2 Movies and comic playback

`movies` lists 11 `FileMediaSource` packages with relative file paths:

- Event: `T_PRERENDER_PUKEY.mp4`, `T_PRERENDER_TOILET_STAIRS.mp4`, `T_PRERENDER_TOILET_STAIRS_DEATH.mp4`, `T_SPECIALART_000/010/020/030.mp4`.
- Player: `T_PLAYER_BLOODVOMIT_A.mp4`, `T_PLAYER_PRAY_SOUL_A.mp4`, `T_PRERENDER_CRIME.mp4`, `T_PRERENDER_PUNISHMENT.mp4`.

Comic assets:

- `DA_ComicMovie_SpecialArt000/010/020/030` are `BCS_FamAnimationDataAsset`; each `FamAnimationData.MediaSource` points to the matching `T_SPECIALART_0xx` movie, with media player track options (Video=0, Audio=0, other tracks=-1).
- `MT_Comic_Movie` (`MediaTexture`, `NewStyleOutput = true`) references `MP_Comic_Movie` (`MediaPlayer`).
- Scripts `Painting_*` play the `DA_ComicMovie_*` source into `MT_Comic_Movie` via `PlayMovie` / `ChangeComicImage`, wrap in `CS_Comic_EnterToMovie` → `CS_Comic_ImageIn` → `CS_Comic_Exit` (comic scripts were extracted in `comic_and_movies.comic_scripts`; their `CS_Comic_ExitToSetup` / other branches are listed in referenced Event scripts).

### 7.3 Materials and post-process

Exactly 10 assets are listed in `materials_and_postprocess`:

| Asset | Class | Parent / purpose |
|---|---|---|
| `DA_PPDark_SearchLose` | `BCS_PostProcessDarkBlendable` | post-process darkening for Search-lose state |
| `MI_PP_LevelLook_L2_Search`, `_L3_Search`, `_L4_Search` | `MaterialInstanceConstant` | search variants of `MI_PP_LevelLook_L2/L3/L4` |
| `MI_PP_SRSOutline_Search` | `MaterialInstanceConstant` | parent `M_PP_SRSCelOutline`; references missing `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient` **[B]** |
| `bottlelight_InstSearch` | `MaterialInstanceConstant` | parent `bottlelight` |
| `BaseM_OverlayOutline_SoulGlow` | `Material` | base soul-glow outline material (two-sided) |
| `MI_OverlayOutline_Hint_SoulGlow_M2` | `MaterialInstanceConstant` | parent `BaseM_OverlayOutline_SoulGlow`; default soul hint outline |
| `MI_OverlayOutline_Hint_SoulGlow_M2_Gray` | `MaterialInstanceConstant` | parent `..._M2`; used by BookPile / DoorToBar hint outlines |
| `MI_OverlayOutline_Hint_SoulGlow_M2_Mirror` | `MaterialInstanceConstant` | parent `..._M2`; used by WallMirror |
| *(outside the 10)* `MI_OverlayOutline_Focus_Glow`, `_Focus_Glow_Gray`, `_Focus_Glow_Mirror`, `_Red` | `MaterialInstanceConstant` | referenced by `BP_InteractObjectReward` CDO and reward actors; these 4 packages are present in `asset_reference_check.present_packages` but are **not** part of the 10-entry `materials_and_postprocess` list |

---

## 8. Reconstructed user flow

All flows below are **[V]** from the serialized command trees unless marked otherwise. The full trees (including all branches and props) are in `event_scripts` and `comic_and_movies.comic_scripts` of the JSON.

### 8.1 Entry, resume, lose and win transitions

```text
CS_Search_Continue
├─ IF CanResumeSearch()
│  ├─ ResumeSearchMode
│  ├─ ShowMainGameHud(WB_MainGame, Initialize)
│  ├─ HideBoard(Speed=10)
│  ├─ IF FamInRoom(): HideSubLevel(LV_Sandbox_SearchMode_Fam)
│  ├─ Wait 1.0
│  ├─ FadeIn
│  └─ ShowLevelRoundBanner
└─ ELSE: StartMainGame

CS_Search_StartFromLose
├─ Dialogue
├─ WarpPlayer(Lose)
├─ ResetCameraOffset; ResetDepthOfField(0.0)
├─ IF SearchResumed(bNegate=True)
│  ├─ HideSubLevel(Light_MainGame_Backup, 3.0)
│  ├─ HideSubLevel(Fog_MainGame, 3.0)
│  ├─ ShowSubLevel(Light_Search_Backup, 5.0)
│  ├─ Wait 0.3
│  ├─ PlaySequence(LS_PukePlayer)
│  └─ ShowLevelUp
├─ ShowSubLevel(Fog_Seach_Lose, 5.0)
└─ IF SearchResumed(bNegate=True): FadeIn(0.5)

CS_Search_StartFromWin
└─ ResetDepthOfField(0.1)
```

- `ShowSubLevel(Fog_Seach_Lose)` runs unconditionally. When `SearchResumed` is **false** (`bNegate = true` branch, i.e. a fresh start from a lose): swaps `Light_MainGame_Backup` and `Fog_MainGame` off, enables `Light_Search_Backup`, waits 0.3, plays `LS_PukePlayer`, shows the level-up banner, then fades in 0.5. When `SearchResumed` is **true** (already active search resumed): the lighting swap, puke sequence, level-up banner and FadeIn are all skipped; only `Fog_Seach_Lose` is shown.
- **[H]** The four `GA_SearchMode_Player*` abilities and native state machine call these entry scripts; exact activation triggers are in Blueprint/native bytecode **[B]**.

### 8.2 Exploration and interaction loop

1. Player is `BP_Player_Search` (first-person, walk speed 105, `WB_SearchMode` HUD). Input: WASD/arrows/left stick move, mouse/right stick look, E/Space/Enter/Gamepad South interact (`IMC_Search`).
2. Every frame/poll, targeting uses `DT_TargetPreset_Interact`: sphere trace from `(0,0,80)` forward 100 units, radius 5, `TraceTypeQuery3`, filters to `BP_InteractObjectReward` / `BP_InteractObject_Rabbit`, then interact-side filter, occlusion filter, and nearest-distance sort.
3. `BP_InteractObjectReward` manages focus/hint outlines (`StartFocus`, `RefreshHintOutline`, `ApplyHintOutline`, `ApplyFocusOverlay`, `EndFocus`, `BeginFocusExit`), a soul aura loop (`SoulAura_Loop` at 400 max distance), and the `PF_GHOST_A` flipbook.
4. Interacting triggers the spot's `DA_InteractPoint_*` script or, for rabbits, `CS_Search_Rabbit`.
5. Interactable availability changes by state: e.g. `DoorToBar`, `ToiletPainting`, `ToiletMirror`, `RabbitToilet` have `bCanInteractWhenLose = true`; `FamRoomDoorInside`, `FamRoomPainting`, `RabbitFamRoomChair` are marked `bInsideFamRoom`; `BookPile` has `AppearOn = Win`; `FamRoomDocuments`/`FamRoomMemo`/`DoorToToilet` DataAssets are disabled by default and activated by event scripts **[V flags; H for who toggles them — `EVENT_090/CS_EVENT_090_00` run data references `CS_Search_FamRoomMemo`, and event scripts toggle flags in bytecode]**.

### 8.3 Soul encounter and collection

```text
Interact soul actor (BP_InteractObjectReward)
└─ CS_Search_InteractSoul
   ├─ ChoiceDialogue (voice TextType_SOUL)
   ├─ ShowDialogueForSearch
   └─ ShowChoiseWidget
      ├─ Accept ("Swallow" for key souls) ──► CS_Search_AcquireSoul
      │  ├─ HideDialogueForSearch
      │  ├─ Dialogue
      │  ├─ PlaySE(Soul_Confess)
      │  ├─ PlaySkillMovie(T_PLAYER_PRAY_SOUL_A)
      │  ├─ HideSoul
      │  ├─ PlayPlayerAnim(T2DArray_Player_Drink, MaxFrame=1, AutoRemove=False)
      │  ├─ AcceptDialogue(voice TextType_SOUL)
      │  ├─ Dialogue
      │  ├─ PlayPlayerAnim(T2DArray_Player_Drink, MaxFrame=35)
      │  ├─ Wait 0.22; PlaySE(Drinking); Wait 1.5; PlaySE(Soul_Gain)
      │  └─ ShowSoulResult
      └─ Reject ──► handled by BP_InteractObjectReward.OnReject (no script body exported) [B]

For Special Gold01 / Silver01 (AcquireScript override):
CS_Search_GetKey_Gold  ──► CS_EVENT_050/CS_EVENT_050_00
CS_Search_GetKey_Silver ─► CS_EVENT_030/CS_EVENT_030_00
```

**Key-soul acquisition sequence (`GetKey_Gold` / `GetKey_Silver`):**

1. Hide dialogue UI, hide key item display, dialogue line, stop soul aura loop, hide coin UI.
2. **Gold:** `IF DemoBuild()` plays `T_PRERENDER_CRIME` with `CRIME` SE; `ELSE` plays `T_PRERENDER_PUNISHMENT` with its SE. **Silver:** always plays `T_PRERENDER_CRIME` with `CRIME` SE (no demo branch).
3. WhiteOut 0.65s → wait fullscreen movie → `HideSoul` → drink frame 1 → wait 1.0 → HideWhiteOut 0.65 → wait 0.25 → soul voice `AcceptDialogue` → dialogue → drink animation to frame 35 → wait 0.22 → `Drinking` SE → wait 1.5.
4. FadeOut 0.35; camera offset pitch -60 (no override location); wait 0.65; `KeyPuke` SE; wait 0.25; play `T_PLAYER_BLOODVOMIT_A` (chroma-key, keep-on-end); wait 1.2; FadeIn 0.5; wait 0.9; `KeyReveal` SE.
5. `ShowScreenImage` key texture at `(57.8, 44.4)`, height `93.4`, angle `45`, fade 0.7 → `WaitNext` → WhiteOut 0.35 → hide image/movie → reset camera offset → wait 0.6 → BGM volume 0.3 over 0.3 → `me006` SE → HideWhiteOut 0.3.
6. `ShowItemGet` (Title/Text/Image from key data) → reveal key display (`bHidden = false`) → `RunScript` key event script.

- Gold key screen image/texture: `T_KEY_I_01_GoldKey`; Silver: `T_KEY_I_00_SilverKey`.
- The simple pickup scripts `CS_Search_KeyItem_Gold/Silver/GoddessFragment` simply call `ShowItemGet` with the corresponding title/description/image (Goddess image `T_KEY_I_02_GoddessKey`); they are separate from the soul acquisition scripts. **[H]** They cover re-viewing/spot display after acquisition.

### 8.4 Bar drink ("One Drink, One Chat")

`CS_Search_BarDrink`:

1. Dialogue, `UseBarDrink`, FadeOut 0.3, `PrepareBoardDrinkPreview`, camera FOV 70, offset `(-20, 0, -36.15)`, vignette 1.25, hide Fam-room sublevel.
2. `PlayFamAnim` tag `Bacchus.Anim.Fam.MainGame.Cheers.1frame`; wait 0.2; FadeIn 0.5; `ShowBoard`; `AddGlass(DrinkID=10)`; `SetGlassLabel(DrinkID=10, Text = Base:c4ca4238a0b923820dcc509a6f75849b)` **[B: unresolved Base FText — glass label not localized in export]**.
3. `ShowSelectGlassGuide` (BP_ChobiCommand) → `WaitSelectGlass` → hide guide → `ResetVignette` → wait 0.3 → remove glasses.
4. Player cheer frame 1; camera offset `(-2, 0, -21.15)` over 0.2; cheer animation to frame 24; Fam cheers anim + `CS_Search_BarDrink_CheersVoice` script (random voice lines by mode).
5. `PlayFamAnimKeepCamera` with player drink anim to frame 35, `CS_Search_BarDrink_DrinkVoice`, Fam tag `Bacchus.Anim.Fam.MainGame.Drink.Strong`; wait 0.6 → hide player anim → `PlayFamAnimKeepCamera` tag `Result.Strong` with camera offset `(63, 60, -11.15)` → `ShowBoardDrinkPreview`, `BoardFaceToCamera`, wait 2.8, FadeOut 0.3.
6. `BoardEndFaceToCamera`, `HideBoard`, `EndBoardDrinkPreview`, restore Fam sublevel, reset FOV, camera offset `(90, -60, 10)`; `RunScript(CS_Search_BarDrinkTalk)`.
7. Close dialogue/FadeOut 0.3 → dialogue → reset DOF 0.1 → `HideSearchFam` → reset camera offset → player location `(0, 0, 94)`, yaw `-90` → wait 0.2 → FadeIn 0.5.

**`CS_Search_BarDrinkTalk`** has a 12-case top-level switch keyed on game mode/level/tips. Across all cases there are **356 `Dialogue` commands referring to 200 distinct `BAR_TALK_*` keys** (each key appears roughly twice — normal + voice/echo variant); all 200 keys resolve in `DA_LocalizeTextData_BarTalk`:

| Case | Condition **[V]** | Dialogue family / dialogue commands |
|---:|---|---|
| 1 | `ChallengeMode` AND `FamTableLevel >= 4` AND `TipAcquired(LustSoul)` | `BAR_TALK_PHASE030_000..120` (26) |
| 2 | `ChallengeMode` AND `FamTableLevel >= 4` AND `NOT TipAcquired(LustSoul)` | `BAR_TALK_PHASE030_*` without `_090` (24) |
| 3 | `ChallengeMode` (fallback for challenge) | `BAR_TALK_CHALLENGE_*` (54) |
| 4 | `GameLevel` with no value (level 1 / default) | `BAR_TALK_PHASE000_000..250` (52) |
| 5 | `GameLevel == 2` | `BAR_TALK_PHASE010_000..180` (38) |
| 6 | `GameLevel == 3` AND `TipAcquired(Memo010)` AND `EverAcquiredKey(KEY_SILVER)` | `BAR_TALK_PHASE020_000..140` (30) |
| 7 | `GameLevel == 3` AND `NOT Memo010` AND `EverAcquiredKey(KEY_SILVER)` | `BAR_TALK_PHASE020_*` without `_130` (28) |
| 8 | `GameLevel == 3` AND `TipAcquired(Memo010)` AND `NOT EverAcquiredKey(KEY_SILVER)` | `BAR_TALK_PHASE020_*` without `_140` (28) |
| 9 | `GameLevel == 3` AND `NOT Memo010` AND `NOT EverAcquiredKey(KEY_SILVER)` | `BAR_TALK_PHASE020_000..120` (26) |
| 10 | `GameLevel == 4` AND `TipAcquired(LustSoul)` | `BAR_TALK_PHASE030_*` (26) |
| 11 | `GameLevel == 4` AND `NOT TipAcquired(LustSoul)` | `BAR_TALK_PHASE030_*` without `_090` (24) |
| 12 | unconditional `CASE []` | empty fallback (0 commands) |

During each branch, `PlaySearchFamAnim` selects standby animations `DA_FamAnim_STANDBY_A_TYPEA_01`..`_15` (commonly 01–06, 10, 11, 14, 15) between dialogue lines.

`CS_Search_BarDrink_CheersVoice` switch (3 cases):
- `ChallengeMode` AND `FamTableLevel >= 4` → random `BATTLE_CHEERS_PHASE040_040` / `_050`;
- `NOT ChallengeMode` AND `GameLevel == 4` → same random `BATTLE_CHEERS_PHASE040_040` / `_050`;
- default (`CASE []`) → random `BATTLE_CHEERS_PHASE000_000` / `_010` / `_020`.

`CS_Search_BarDrink_DrinkVoice`: wait 0.22, `PlaySE(Drinking)`; IF `NOT ChallengeMode` AND `GameLevel == 4` → `Log` + wait 3.18 s, ELSE → `Log` + wait 1.98 s; then switch: (`ChallengeMode` AND `FamTableLevel >= 4`) OR (`NOT ChallengeMode` AND `GameLevel == 4`) → random `BATTLE_D-HIGH_PHASE040_020` / `_030`; default → random `BATTLE_D-HIGH_PHASE000_020` / `_030`.

### 8.5 Fam room, memo, documents and stool

- **Entering the Fam room** — `CS_Search_FamRoomDoor` (`BackRoomDoor`):
  - If `FamInRoom` is false (`bNegate = true`): `DoorIsLocked` SE + black belt `SYS_BAR_FAMROOM_DOOR` ("It's locked.").
  - Else: dialogue `BAR_F_NEXTBATTLE_PHASE000_110`, choice `BAR_F_NEXTBATTLE_PHASE000_115/125/135` (`WB_ChoiseSimple`), then a 3-case switch on `CBS_Condition_ResultIndex`. Note: the export serializes each condition as the class name only (`CBS_Condition_ResultIndex`), with no properties; by serialization order (first case has no `Value`) the first case is the default/first choice (result index 1), the second has `Value = 2`, the third `Value = 3` **[H: 1-based mapping inferred from order; raw conditions in JSON]**:
    - first case / default (choice 1): dialogue 120, FadeOut 0.3, dialogue, `SetFamInRoom` (no serialized arg; entering), `ShowSubLevel(LV_Sandbox_SearchMode_Fam)`, player loc `(0,0,95)` yaw -90, FadeIn 0.5.
    - `Value = 2` (choice 2): dialogue 130 + dialogue.
    - `Value = 3` (choice 3): dialogue + `RunScript(EVENT_090/CS_EVENT_090_00)`.
- **Fam-room content**: `FamRoomMemo` (DataAsset disabled by default) runs `CS_Search_FamRoomMemo` → `ShowTutorial(SYS_MEMO_130_TITLE, SYS_MEMO_130_TEXT)`; `FamRoomDocuments` (disabled by default) runs `CS_Search_FamRoomDocuments` → choice `SYS_BAR_FAMROOM_DOCUMENTS_READ` ("Read") / `SYS_BAR_FAMROOM_DOCUMENTS_CANCEL` ("Cancel") → IF `CBS_Condition_ResultIndex` (serialized with no properties, i.e. default/first choice) runs `EVENT_END07/CS_EVENT_END07_00`. **[H]** `EVENT_090/CS_EVENT_090_00` enables these spots / runs room scene (its extracted token list references `CS_Search_FamRoomMemo`, comic commands and `CS_EVENT_100_00`).
- **Leaving** — `CS_Search_FamRoomExit` (`FamRoomDoorInside`): choice `EVE_090_033` / `EVE_090_036`; IF `CBS_Condition_ResultIndex` (no properties, i.e. default/first choice): `OpenFamDoor` SE, FadeOut 0.4, player loc `(-156,-289,96)` yaw 55, `SetPlayerInFamRoom` (no serialized arg; exit), wait 0.3, `CloseFamDoor` SE, `StopBGM`; if `FamRoomMorningTalk()` then `RunScript(EVENT_090/CS_EVENT_090_01)` else FadeIn 0.4. No branch is serialized for the second choice.
- **Finish/search stool** — `CS_Serach_ConfirmFinishSearch` (`Stool`):
  - If `FamInRoom`: black belt `SYS_BAR_FAMROOM_STOOL` ("Femme is resting in the back room.").
  - Else: `SitDown` SE, FadeOut 0.2, `PreloadClass(GA_MainGameState_Start_C)`, DOF `MainGameFam` Fstop 0.8 over 0.15, Fam idle anim `DA_FamAnim_Idle_A_02`, show Search Femme, player loc `(0,0,95)` yaw -90, camera offset `(90,-60,10)`.
  - Branch switch (in order):
    1. `DemoBuild() AND HasKey(KEY_GOLD)` → `EVENT_060/CS_EVENT_060_00` **[B: package missing from export]**
    2. `HasKey(KEY_SILVER) AND GameLevel()` (level 1) → `EVENT_040/CS_EVENT_040_00`
    3. `HasKey(KEY_GOLD) AND GameLevel == 2` → `EVENT_070/CS_EVENT_070_00`
    4. `GameLevel == 3 AND HasKey(SILVER) AND HasKey(GOLD)` → `EVENT_120/CS_EVENT_120_00`
    5. default → `CS_Search_FamTalk_Normal`
- **`EVENT_040/CS_EVENT_040_00`** (31 nodes) runs `CS_Search_BarDrink`; **`EVENT_070/CS_EVENT_070_00`** runs `CS_EVENT_060_01` and `CS_Search_BarDrink`; **`EVENT_120/CS_EVENT_120_00`** references `EVENT_200_00`, `EVENT_END02_00`, `CS_Search_BarDrink`; **`EVENT_060/CS_EVENT_060_01`** exists (19 nodes) but its caller `_00` is missing. These branches therefore remain partly data-only checkpoints **[V facts, H runtime outcomes]**.

### 8.6 Fam talk, difficulty, challenge and starting the main game

`CS_Search_FamTalk_Normal` (223 command nodes):

1. BGM selection switch (5 cases, in order):
   - `ChallengeBGMLevel == 4` → `bgm180`;
   - `ChallengeBGMLevel >= [no serialized Value]` AND `ChallengeBGMLevel <= 3` → `bgm150_2` (the lower bound `GreaterOrEqual` has no explicit Value in JSON; presumably 1 **[B/H]**);
   - remaining `ChallengeMode` → `bgm120`;
   - `GameLevel == 4` → `bgm180`;
   - default (`CASE []`) → `bgm150_2`.
2. Wait 0.2, FadeIn 0.5 (async), then random opening line from 10 `BAR_F_NEXTBATTLE_PHASE000_000..090` dialogue keys (`DA_LocalizeTextData_Bar_Femme`).
3. Mode choice switch has **five branches**, and each branch is wrapped in `IF BarDrinkUsed()`:
   - When `BarDrinkUsed()` is **true**: plain `WaitChoice` with the "One Drink, One Chat" option omitted.
   - When **false**: `WaitChoiceWithHelp` including "One Drink, One Chat"; the `Help` array is `EBCS_HelpKind::None` for every option except One Drink, which is `EBCS_HelpKind::BarDrink`. Widget is `WB_ChoiseSimple` throughout.
   - Branches:
     - **Challenge + `ChallengeCanAdvance5` + `ChallengeCanAdvance10`:** "Challenge the Next Round" (`SYS_DIALOGUE_99inHELL_CHOICE01`), "Challenge 5 Rounds Ahead (400 coins)" (`CHOICE02`), "Challenge 10 Rounds Ahead (800 coins)" (`CHOICE03`), "Continue Exploring" (`SYS_05BTN_CHO_010`), [One Drink, One Chat (`SYS_05BTN_CHO_020`)], "Change the Mood" (`SYS_05BTN_CHO_99`).
     - **Challenge + `ChallengeCanAdvance5`:** Challenge the Next Round, Challenge 5 Rounds Ahead (400 coins), Continue Exploring, [One Drink, One Chat], Change the Mood.
     - **Challenge + `ChallengeCanAdvance10`:** Challenge the Next Round, Challenge 10 Rounds Ahead (800 coins), Continue Exploring, [One Drink, One Chat], Change the Mood.
     - **Other `ChallengeMode`:** Challenge the Next Round, Continue Exploring, [One Drink, One Chat], Change the Mood.
     - **Normal (default):** "Challenge Femme" (`SYS_05BTN_CHO_000`), "Continue Exploring" (`SYS_05BTN_CHO_010`), [One Drink, One Chat].
   - Result switch (keyed on `CBS_Condition_ResultIndex`, same no-property first case = default index 1 convention; the option index is the position in the shown list):
     - "Challenge the Next Round"/"Challenge Femme" (case default): `FadeOut(0.3)` → `Dialogue` → `ResetDepthOfField(0.1)` → `SetCameraOffset` → `StartMainGame`.
     - 5-round advance (case `Value = 2` in the 5+10 and 5-only branches): `AdvanceChallengeRounds` (no serialized count) → same FadeOut/Dialogue/ResetDOF/SetCameraOffset/`StartMainGame`.
     - 10-round advance (`Value = 3` in 5+10, `Value = 2` in 10-only): `AdvanceChallengeRounds(Count = 10)` → same FadeOut/Dialogue/ResetDOF/SetCameraOffset/`StartMainGame`.
     - "Continue Exploring": `ResetDepthOfField(0.1)` → `FadeOut(0.2)` → `StopBGM` → `HideSearchFam` → `SetCameraOffset` → Wait 0.2 → `FadeIn(0.2, async)` → `Dialogue`.
     - "One Drink, One Chat" (only reachable when `NOT BarDrinkUsed`): `Dialogue` → `StopBGM` → `RunScript(CS_Search_BarDrink)`.
     - "Change the Mood" (Challenge branches only): `Jump` to label `雰囲気を変える`; when `BarDrinkUsed` is true the case for the last option index + `BarDrinkUsed` jumps there instead of running the drink branch.
4. Label `雰囲気を変える` ("Change the Mood"): `Dialogue(BATTLE_B-CANCEL_PHASE000_010)` ("Fine by me.") → `WaitChoice` `SYS_05BTN_CHO_99_LEVEL1..5` ("Breezy Mood", "Hellish Mood", "Solemn Mood", "Wild Vibe", "Challenging Mood") → switch on result index 1..5 → `SetChallengeBGMLevel(Level = 1..5)` → `ResetDepthOfField(0.1)` → `FadeOut(0.2)` → `StopBGM` → `HideSearchFam` → `SetCameraOffset` → Wait 0.2 → `FadeIn(0.2, async)` → `Dialogue`.
5. Every result path jumps to label `会話の終わり` (end of conversation, script end).

**[H]** Choosing Challenge Femme presumably starts the main card battle at the current level; `StartMainGame` is the only serialized handoff. `ChallengeCanAdvance5/10`, `AdvanceChallengeRounds` count semantics, `BarDrinkUsed`, `SetChallengeBGMLevel`, `ChallengeBGMLevel`, `ChallengeMode`, `GameLevel`, `GameLevel()` are engine/Blueprint predicates whose internals are not exported **[B]**; their names and conditions are verified. "Challenge 5/10 Rounds Ahead" labels mention coin prices (400/800) but no coin deduction command appears in the script (handled inside `AdvanceChallengeRounds` or native code) **[H]**.

### 8.7 Paintings and third-eye/comic memories

All three paintings:

1. `PlayBGM(bgm160, FadeInTime=0.5, FadeOutTime=0.5)` — unconditional for Bar and FamRoom; for Toilet it is wrapped in `IF NOT LoseSearch`.
2. `CS_Comic_EnterToMovie` → `SetVoiceEffect(Abyss)` → `PlayMovie(DA_ComicMovie_SpecialArt0xx)` → `StartComic` → `ComicBlackOut(0)` → `ChangeComicImage(MT_Comic_Movie, FullMode=True)` → `SetComicDialoguePosition(50, 47.7)` → `CS_Comic_ImageIn` → Wait 0.3.
3. `DialogueNoVoice` sequence with per-line position tweaks `(50, 47.7)`, `(50, 47.4)`, sometimes `(50, 47.1)` (exact per-line positions in JSON).
4. `CS_Comic_Exit` → `ClearVoiceEffect` → post-comic BGM (see table) → `FadeIn 0.3`.
5. `IF NOT ChallengeMode` → `MarkTipAcquired(PaintingMemo0x)`; unconditionally `MarkPaintingSeen(PaintingID)`.
6. `IF NOT ChallengeMode AND NOT EndingAchieved(EndingID=7)` → `ShowTutorial` with `SYS_DIALOGUE_FEMMEART_0x_TITLE/TEXT`; only Bar also runs `CS_EVENT_END07_01` inside this same IF.

| Painting spot / script | Comic data | Movie | Lines | Post-comic specifics **[V]** |
|---|---|---|---:|---|
| `BarPainting` / `CS_Search_Painting_Bar` | `DA_ComicMovie_SpecialArt020` | `T_SPECIALART_020` | 7: `PAST_020_000`..`_060` | `StopBGM(FadeOutTime=0.5)` (no restart); `MarkTipAcquired(PaintingMemo03)`; `MarkPaintingSeen(BarPainting)`; tutorial `FEMMEART_03` ("Goddess of Fertility"); **`RunScript(EVENT_END07/CS_EVENT_END07_01)`** inside the non-challenge, non-ending-7 IF |
| `FamRoomPainting` / `CS_Search_Painting_FamRoom` | `DA_ComicMovie_SpecialArt000` | `T_SPECIALART_000` | 9: `PAST_000_000`..`_080` | `PlayBGM(bgm110, FadeInTime=0.5, FadeOutTime=0.5, bKeepAfterScriptEnd=true)`; `MarkTipAcquired(PaintingMemo01)`; `MarkPaintingSeen(FamRoomPainting)`; tutorial `FEMMEART_01` ("The Demon of Drink"); no EVENT_END07 RunScript |
| `ToiletPainting` / `CS_Search_Painting_Toilet` | `DA_ComicMovie_SpecialArt010` | `T_SPECIALART_010` | 10: `PAST_010_000`..`_090` | `IF NOT LoseSearch` → `StopBGM(FadeOutTime=0.5)`; `MarkTipAcquired(PaintingMemo02)`; `MarkPaintingSeen(ToiletPainting)`; tutorial `FEMMEART_02` ("Decay"); no EVENT_END07 RunScript |

Tutorial texts describe a triptych: seeing the first reveals the second in a frozen place (Toilet mirror), the second reveals the third beside the guardian (Bar painting), and knowing all three causes Femme Soule to kill/end the player.

### 8.8 Tips, rabbits and misc interactions

- **Tips (`BookPile`, `AppearOn = Win`):** `CS_Search_Tips` → `PlaySE(Book_Open)` → `ShowTipsList(WidgetClass = WB_TipsList)` (serialized property `WidgetClass`, no `_C` suffix). The list widget has paging controls and an entry grid bound to the 17 `DA_Tips` rows.
- **Rabbit (8 map actors):** `CS_Search_Rabbit` →
  1. `Achievement(TROPHY_32)`.
  2. `PlaySE(TrickCardVanish)` → `PlayVanish` → Wait 0.7 → `ShowCoinPanel` → Wait 0.4 → `AddCoin(50)` → Wait 1.0 → `HideCoinPanel`.
  3. If `NOT ChallengeMode` AND `RabbitHasMemo()`: black belt `SYS_BAR_DISCOVERYUSAGI` ("You found some kind of note where the bunny was."), Wait 2.0, `PlaySE(Memo_Open)`, `ShowRabbitMemo`.
  - Each rabbit can therefore award +50 coins once? The script itself has no per-rabbit consumed flag; the map has 8 spots and `RabbitToilet` only appears on Lose, `RabbitFamRoomChair` requires Goddess Fragment and inside-Fam-room state. Replay/once gating is not visible in the script **[H]/[B]**.
- **Toilet door (`DoorToToilet`, DataAsset disabled):** `CS_Search_DoorToToilet` → black belt `SYS_BAR_TOILET_DOOR` ("The door to the restroom. It won't open right now.").
- **Approach message:** `BP_ApproachMessage_C_0` near the toilet door shows `SYS_BAR_TOILET_DOOR` when overlapping.

### 8.9 Door to the bar, lose state and transition to main game

`CS_Search_DoorToBar` (actor `BP_InteractObjectReward_C_15` has `bCanInteractWhenLose = true`; the script itself branches on `LoseSearch` for the camera offset and on `TripDeath` for `EVENT_END05`):

1. `PlaySE(OpenToiletDoor)` → FadeOut 0.5 → BGM volume 0 over 1.5.
2. If `NOT DemoBuild` AND `TripDeath`: `RunScript(EVENT_END05/CS_EVENT_END05_00)`.
3. Play `T_PRERENDER_TOILET_STAIRS` fullscreen (wait 0.2) + `TOILET_STAIRS` SE → wait 2.9 → `PlayBGM(bgm070)` → wait 0.1 → BGM volume restore over 1.0 → wait 1.0.
4. `PreloadClass(GA_MainGameState_Start_C)`; `WarpPlayer(AfterInteractGlass)`; wait 1.0; `PlaySE(OpenBarDoor_Entrance)`; depth of field `MainGameFam` Fstop 0.8/0.15; Fam idle `DA_FamAnim_Idle_A_02`; `ShowSearchFam`; player loc `(0,0,95)` yaw -90; camera offset `(90,-60,50)` if `LoseSearch` else `(90,-60,10)`; FadeIn 0.5.
5. `SWITCH` on `RemainLife`:
   - `RemainLife` `Value = 0`: `DA_FamAnim_STANDBY_A_TYPEA_05` + `EVE_021_020`; `_02` + `EVE_021_030`; `_03` + `EVE_021_040`.
   - `RemainLife` with **no serialized Value** (second case, ordered between `== 0` and `>= 2`; presumably `== 1` **[H]**): `_02` + `EVE_022_020`; `_03` + `EVE_022_030`.
   - `RemainLife >= 2`: `_05` + `EVE_023_030`; `_02` + `EVE_023_040`; `_03` + `EVE_023_050`.
6. FadeOut 0.3 → `StartMainGame` → `ResetDepthOfField(0.1)` → FadeIn 2.0 (async) → dialogue → reset camera offset → `HideSearchFam`.

**Lose-state details (verified data):**

- `ToiletMirror` is enabled when lost; `Ice01`→`Ice02`→`Ice03` are `AppearOn = Lose`, cost 10 coins each, guaranteed, fixed at ToiletMirror, each giving increasing `AlcoholMaxBonus` (5/8/12) and +1 `FreeChangeCountBonus`, chained by `RequiredSoulIDs`.
- `ToiletPainting` and `RabbitToilet` are also interactable when lost.
- `StartFromLose` warps to the `Lose` point and always enables `Fog_Seach_Lose`; only when `SearchResumed` is false does it swap lighting/fog sublevels, play `LS_PukePlayer`, show level-up, and FadeIn 0.5 (when already resumed it skips those). `DoorToBar` moves the player back to the bar and starts the main game with life-state-specific Femme dialogue (`RemainLife` switch).
- **[H]** `StartFromLose`/`StartFromWin` are invoked after battle result; the `Is Won` flag on `BP_Player_Search` and `RemainLife` dialogue branches show that losing sends the player to the toilet/lose corridor to collect Ice souls, while winning returns to normal Search state. The write that sets `Is Won` is in Blueprint bytecode **[B]**.

### 8.10 Localization and unresolved texts

- 17 tables, 15 languages (`ja, en, zh-hans, zh-hant, ko, fr, de, pl, ru, pt-br, es, es-419, it, tr, th`). See `localization.tables` for character/key counts.
- 672 distinct tokens referenced; 646 resolved, 26 unresolved Base keys:
  - 23 GUID placeholders from widget defaults (e.g. `Base:8DCE7800491412A211031EB408FD95B5`, `Base:2241E96B4B9BA2373A49829A56D1F274`),
  - `Base:TextBlockDefaultValue`,
  - `Base:None` (several widget/state defaults),
  - `Base:c4ca4238a0b923820dcc509a6f75849b` (bar drink preview glass label in `CS_Search_BarDrink`).
- Resolved texts in JSON include `en` and `ja`; the other 13 languages remain in the original text tables and are not duplicated per token (source tables are in the export).

---

## 9. Verified vs hypothesis vs blockers

### 9.1 Verified (directly observed in export / extracted JSON)

- Complete package inventory for the target directories (counts and classes above).
- All 27 Search Event scripts, their full command/condition trees, call targets, sound/movie references, and text keys (1,897 command nodes, 367 comments).
- All 14 `DA_InteractPoint_*` bindings and flags, all 30 interact actors and their SpotIDs/flags/text, the 19 streaming sublevels and 6 warp points, player and camera/component defaults, `IMC_Search` 15 mappings, `DT_TargetPreset_Interact` 5-task chain.
- 54 Soul DataAssets, their IDs, categories, coins, weights, series, effects, conditions, scripts, icons.
- 5 GameLevel DataAssets and their rounds/advance/BGM/level-look/skill-item fields; `DA_MainGameRule` fields.
- 17 `DA_Tips` entries; 17 text tables / 15 languages / 672 tokens (646 resolved).
- 76 reachable audio packages, 11 movie sources, 10 materials/post-process assets, 9 key-item packages.
- 18 present referenced Event scripts (transitive closure through `RunScript`), and the exact missing reference `EVENT_060/CS_EVENT_060_00`.
- 382 of 384 referenced packages present; missing packages are exactly `EVENT_060/CS_EVENT_060_00` and `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`.

### 9.2 Hypotheses / inferences (not directly proven by readable data)

- Mapping from C++/Blueprint command names (`ShowItemGet`, `ShowSoulResult`, `ShowTipsList`, `ShowTutorial`, `ShowBlackBelt`, etc.) to runtime widget instantiation — inferred from widget names/text.
- `SetFamInRoom` / `SetPlayerInFamRoom` with no serialized props: inferred to set state true when entering Fam room and false when exiting, from script placement; property value is not stored in the JSON.
- `MaxSearchAvailableCount`/`SearchAvailableCountDenominator` draw/presentation semantics; `SelfDestructTrick` and `EscapeSpecialSouls` use; `HardModifiers` effects; soul weight probability formula; rank-up and unlock semantics.
- Key item spot scripts vs soul-acquisition scripts: repeated viewing vs first grant, not explicit outside branch conditions.
- Event scripts `EVENT_040/050/060/070/090/120/...` internal behavior beyond their extracted node counts/refs (their trees are not included as top-level trees; only tokens, run scripts, refs, call functions were extracted for transitively referenced events).
- "Once per rabbit" coin/memo gating; not visible in `CS_Search_Rabbit` command tree.
- Which actors without `DA_InteractPoint_*` are decorative vs handled by native code.

### 9.3 Blockers and unresolved limitations

- **Blueprint Kismet bytecode not disassembled.** Function names, CDO defaults, component defaults, imports, and assets are extracted; control-flow bodies are opaque. This affects player abilities, reward object accept/reject/ward logic, event scripts, and UI animation/visibility logic.
- **Data_PlayerSearch values:** PropertyBag floats `MoveSpeed`, `CameraRotationSpeedRate` are declared but serialized payload (`SerialSize = 10`) values are undecoded.
- **Missing package:** `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` is referenced by `CS_Serach_ConfirmFinishSearch` (DemoBuild + Gold key branch) but absent; only `EVENT_060_01` exists (used by `EVENT_070`). Demo-build Gold branch behavior cannot be confirmed.
- **Missing plugin texture:** `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient` referenced by `MI_PP_SRSOutline_Search` is not present in the export. Clean-room material can use a flat gradient fallback **[H]**.
- **Unresolved FText placeholders:** 26 Base tokens (23 GUIDs, widget defaults, `Base:None`, and the bar glass label hash) have no table entry.
- **Missing `CS_EVENT_060_00` tree and other Event script trees:** transitive Event scripts only have summary metadata (node counts, run/call/ref/text tokens), not full trees, to keep JSON focused; full source packages are in the export if needed later.
- **FText comment text:** `CBS_Command_Comment` nodes exist (367 in Search scripts, 401 in referenced events) but carry no readable text in the cooked export.
- **Map actor transforms** are component-relative values only; world transforms/volumes and actual player navigation were not simulated.
- **Original media files** (`.mp4`, textures, audio waves, fonts) are not in the git repo and must be sourced separately from the original game cache for any PC-side comparison; clean-room PS4 assets need to be produced independently.

---

## 10. Required assets checklist for the PS4 port

Status legend: **In export** = cooked package metadata present; **Clean-room needed** = behavior/asset must be rebuilt or replaced; **Gap** = missing/unresolved in original export.

| Category | Required items | Status / notes |
|---|---|---|
| Core Search UI | `WB_SearchMode`, `WB_InteractInputButton` (+FadeIn/FadeOut), `WB_SearchLevelRoundBanner` (+In/Out), `WB_SoulResult`, `WB_SoulResult_SoulIcon`, `WB_ItemGet`, `WB_RewardAcceptDialogue`, `WB_SoulTrickHelpDialog`, `WB_SoulTrickResult` | **In export** as UMG metadata; **Clean-room needed** for runtime widgets/animations and PS4-safe UI (font/texture media not committed) |
| Related UI | `WB_CommonDialogue_ForSearch`, `WB_GameMenu_SoulButton`, `WB_TipsList`, `WB_TipsList_Entry`, `WB_TutorialDialog`, `WB_MessageBlackBelt`, `WB_AutoSaveToast`, `WB_ChoiseSimple`, `WB_Common_TrickCancelButton`, `WB_Guide_Button` | **In export** metadata; `WB_*` BP-specific animations (`Start_INST`, `In/Out_INST`, `FadeInMessage_INST`) need clean-room reimplementation |
| Flow scripts | 27 `EventScript/Search` scripts: `Continue`, `StartFromLose`, `StartFromWin`, `InteractSoul`, `AcquireSoul`, key-item scripts, `GetKey_Gold/Silver`, `BarDrink*`, `DoorToBar/Toilet`, `FamTalk_Normal`, `FamRoom*`, `Painting*`, `Tips`, `Rabbit`, `ConfirmFinishSearch` | **In export** trees; port to engine-neutral data-driven script runtime; fix typo names in clean-room tables |
| Event hand-offs | `EVENT_030_00`, `EVENT_040_00`, `EVENT_050_00`, `EVENT_060_01`, `EVENT_070_00`, `EVENT_090_00/01`, `EVENT_100_00`, `EVENT_120_00`, `EVENT_200_00`, `EVENT_220_00`, `EVENT_END02_00`, `EVENT_END03_00`, `EVENT_END05_00`, `EVENT_END07_00/01`, `EVENT_END08_00`, `EVENT_020_Vomit` | **In export** package present (18 scripts); trees only partially summarized — extract full trees if porting all branches. `EVENT_060_00` is a **Gap** |
| Search rules | `DA_MainGameRule`, `DA_GameLevel_01..05`, `Data_PlayerSearch`, `DT_TargetPreset_Interact`, `IMC_Search`, `CR_FirstPerson_Search(_Toilet)`, `CSV_PlayerCamera_Search` | **In export**; `Data_PlayerSearch` float values and Bytecode consumers are **Gap**; PS4 input mapping/rebinding needed |
| Souls | 54 `DA_Soul_*` data assets, soul icons `PF_GHOST_A_*` (`00_Gold/SilverKey`, `01_NormalTrick`, `01_SpecialTrick_050..110`, `02_PassiveNormal`, `02_PassiveSpecial`), result/trick UI icons (`T_GHOST_A_Menu_0001` etc.) | **In export** metadata; icon flipbooks/textures are original character art and must be replaced or legally sourced for PS4 build; full flipbook lists are in each soul's `IconFlipbook`/`MenuIconFlipbook` refs |
| Interactables / key items | 14 `DA_InteractPoint_*`; 3 `DA_KeyItem_*`; `BP_InteractObjectReward`, `BP_InteractObject_Rabbit`, `BP_ApproachMessage`, `BP_WarpPoint`; key meshes/textures `T_KEY_I_00/01/02_*`, `Skillcard_SilverKey_KARI`, `Skillcard_GoldKey_KARI`; `MI_EVE110_KeyFade_Gold/Silver`, `M_EVE110_KeyFade`; outline materials `MI_OverlayOutline_Focus_Glow`, `MI_OverlayOutline_Red`, `MI_OverlayOutline_Hint_SoulGlow_M2(_Gray/_Mirror)` | **In export** metadata; blueprint logic needs clean-room reimplementation from extracted function names + flows; **9 Reward actors** (Gramophone, GramophoneBox, WallMirror, PaintingLeft, PaintingRight, Armor, CounterShelf, FamWallet, ToiletMirror) have no dedicated `DA_InteractPoint_*` (only WallMirror/ToiletMirror link to soul fixed spots; other behavior is **[H]/[B]**), and all **8 rabbits** use the shared `BP_InteractObject_Rabbit` script rather than a per-spot DA |
| World art / maps | `LV_Sandbox_MainGame` + 19 sublevels (Env, Prop, GamePlay, InteractObject, Opening, Light/Fog backups, SearchMode_Fam, Collision, Sequencer), warp points, level-look materials `MI_PP_LevelLook_L2/L3/L4_Search`, `MI_PP_SRSOutline_Search`, `DA_PPDark_SearchLose`, `bottlelight_InstSearch` | **In export** map structure/transforms; level geometry/textures/fonts are original media, **Clean-room needed** for PS4; `T_SRS_G_NoGradient` **Gap** |
| Character / animation | Search player model/camera; Fam standby/idle animations `DA_FamAnim_Idle_A_02`, `DA_FamAnim_STANDBY_A_TYPEA_01..15`, `Bacchus.Anim.Fam.MainGame.Cheers/Cheers.1frame/Drink.Strong/Result.Strong` tags; player anim arrays `T2DArray_Player_Drink/Cheer`; `CT_MovieSource_Fam_V3`; `DT_PlayerLevelStatus` | **In export** references/metadata (91 packages in `Gameplay/Character/Fam`); animation assets/media **Clean-room needed** |
| Audio | 76 reachable audio packages (all `bgm*` Search/talk cues, `SoulAura_Loop` + `SA_Seach_Soul`, `Soul_Confess`, `Soul_Gain`, `Soul_Interact`, `TextType_SOUL`, `SearchFocus`, doors, keys, footstep cue, etc.) | **In export** wave metadata/durations; raw `.wav`/`.uasset` audio is original media and not committed; PS4 audio bank must be rebuilt/replaced; names/loop/duration/attenuation facts in JSON |
| Video / comic | 11 `FileMediaSource` packages (`T_PLAYER_PRAY_SOUL_A`, `T_PLAYER_BLOODVOMIT_A`, `T_PRERENDER_CRIME`, `T_PRERENDER_PUNISHMENT`, `T_PRERENDER_TOILET_STAIRS(_DEATH)`, `T_PRERENDER_PUKEY`, `T_SPECIALART_000/010/020/030`), `DA_ComicMovie_SpecialArt000/010/020/030`, `MT_Comic_Movie`, `MP_Comic_Movie` | **Gap/clean-room media needed**: only media source paths/metadata in export; PS4 video playback (Media Foundation/AVPlayer replacement) must be implemented; `T_SPECIALART_030` exists as a data asset but is not used by the three Search painting scripts in the exported trees **[H: possibly ending/future content]** |
| Localization | 17 text tables, 15 languages; 672 referenced tokens (646 en/ja resolved in JSON); 17 `DA_Tips` keys; fallback keys for 26 unresolved Base tokens | **In export** strings; 26 Base placeholders **Gap**; fonts/localization packaging **Clean-room needed** |
| Scripts / tools | `tools/gameplay/extract_search_mode.py`; JSON schema `dgps4.search_mode.v1` | **Ready**; rerun command documented below |

---

## 11. Reproducing this data

```powershell
python tools\gameplay\extract_search_mode.py `
  --export-root C:\dgps4-cache\extracted\cooked_json `
  --out analysis\gameplay\search_mode.json
```

The extractor is stdlib-only, deterministic (sorted inventories, no timestamps or absolute paths, `indent=2`, UTF-8, LF), and verified by two independent runs producing byte-identical output (1,358,834 bytes, SHA256 `C01D12EA01316188477FBEA66C5810819DA440B4541FCD19596EE76FF21AF7A6`).

### JSON map

| JSON section | Contents |
|---|---|
| `search_mode_settings` | `DA_MainGameRule` normalized properties |
| `ui_search_mode_widgets`, `ui_related_widgets` | Widget tree children, slots, animations, text bindings, external imports |
| `interact_points`, `key_items`, `game_levels`, `tips`, `souls` | DataAsset inventories with normalized properties; `souls.summary` aggregates |
| `event_scripts` | 27 Search scripts with full command trees and summary refs; `referenced_event_scripts` transitive event summary |
| `player`, `targeting_preset`, `input_imc_search`, `search_blueprints` | Blueprint classes/components/functions/CDO defaults, targeting tasks, IMC mappings |
| `maps` | `main_map` (streaming levels, warp points), `gameplay_map`, `interact_object_map` (30 actors bound to DataAssets), `fam_map` |
| `materials_and_postprocess`, `comic_and_movies`, `audio`, `movies` | Asset metadata and `referenced_by` source lists |
| `inventory` | Directory census |
| `localization` | Language order, table stats, per-token resolved `{table,key,resolved,en,ja}`, unresolved list |
| `asset_reference_check` | 384 referenced packages: sorted present list and missing-with-referrers list |
| `counts`, `limitations` | Aggregate counts and evidence caveats |

Notation in JSON: FText values are `@text:<table>:<key>` (or `@text:Base:<key>` when no table key exists); package references are `@ref:/Game/...` (normalized package path, no `.Object`/subobject suffix); same-package subobjects are `@local:<path fragment>`; `{count, items}` wrappers are flattened to arrays; `Props` objects are normalized dictionaries. Script tree nodes use `{cmd, props, conditions, then, else, cases, candidates, commands}` with `BCS_ChobiCommand_` / `BCS_ChobiCondition_` / `BP_ChobiCommand_` / `CBS_Command_` prefixes stripped; comment nodes (`CBS_Command_Comment`) are counted but omitted because their text is not readable.
