# UI / UMG screen-flow and widget-behavior dossier (p44)

Status: **delivered (owner agent-22, branch `agent-22/p44`)**.
Scope: reverse-engineered, evidence-backed description of the original UE 5.8
UMG/UI layer of *Drunken Goddess Reflux* (Windows shipping build), for the
faithful PS4 port (wave 5). Everything here comes from the original game's
shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes), its cooked `.pak` data, and committed derived inventories in
this repository. **No original game binary or media is committed.**

Confidence labels used below:

- **CONFIRMED**: observed directly in exe disassembly/reflection, cooked asset
  properties, or vertical-slice bytecode pseudo-instructions (with function +
  bytecode offset).
- **HIGH**: direct consequence of CONFIRMED artifacts with one small inference
  (e.g., standard UE5 enum order, or a call-site relationship stated explicitly).
- **HYPOTHESIS**: plausible from names/structure, not yet observed at runtime.
- **BLOCKED / OPEN**: requires runtime capture, console trace, or a data source
  that is not available locally.

---

## 1. Deliverables and reproduction

| Artifact | Schema | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| `analysis/rev/ui_functions.json` | `dgps4.rev.ui_functions/1` | 1,383,662 | `e758cfe9214e618eb5d4d45a4ed7d316bbf44280475af87f43dd8bb6e7bc139d` |
| `analysis/rev/ui_blueprint_behavior.json` | `dgps4.rev.ui_blueprint_behavior/1` | 679,613 | `75b02cb3768499ef76b201823d9a69957cd16b9bda0b4884ad4684bf303dd5f6` |
| `analysis/rev/ui_nav_rules.json` | `dgps4.rev.ui_nav_rules/1` | 34,993 | `493e71edfe2f0023e11ab3a450d67947857ae9179aba3ec418994c40a62fede5` |
| `docs/rev/ui_dossier.md` (this file) | — | — | — |

Deterministic reproduction (run from repo root; intermediate dumps stay outside
git, e.g. under `C:\dgps4-cache\work`):

```powershell
# 0. Original inputs: shipping exe + Content/Paks under C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK
# 1. Probe 218 cooked UI packages (layouts, classes, text, properties) - CUE4Parse 1.2.2.202612
UiProbe.exe --paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks --out C:\dgps4-cache\work\ui_probe_raw.json
#    -> 4,285,985 B sha256 10d8ba07e56ab82dbfa1244df0350255368efe9f7ef330d31d943d509b4a437a
#    4201 packages scanned, ui_packages=218, localization_entries=1447, widget_mapping_types=164
# 2. Dump Blueprint Kismet bytecode for every package that has functions
UiKismetDump.exe --all --out C:\dgps4-cache\work\ui_kismet_allpackages.json
#    -> 2,200,410 B sha256 240ea80d7538229a1366fd06032049fc4c3c73b09c1f3a9cbda917d0c6bbb7c7
#    4201 scanned/matched, 205 packages with functions, 1314 functions with bytecode, 0 failed
# 3. Native UI/UMG class manifest from exe reflection + function tables + disassembly (capstone 5.0.9)
python tools/rev/extract_ui_functions.py --out analysis/rev/ui_functions.json
# 4. Select + summarize UI Blueprint bytecode (753 functions in 82 packages)
python tools/rev/summarize_ui_blueprints.py --kismet C:\dgps4-cache\work\ui_kismet_allpackages.json
# 5. Serialized + runtime navigation rules
python tools/rev/extract_ui_nav_rules.py --ui-probe C:\dgps4-cache\work\ui_probe_raw.json --blueprint analysis/rev/ui_blueprint_behavior.json --out analysis/rev/ui_nav_rules.json
```

Tooling note: `extract_ui_functions.py` resolves UE 5.8 UHT thunks both as
`tail_jmp` stubs and as `thunk_call` (direct `call impl` after `xor rcx, rsp`,
excluding `__security_check_cookie`), records `impl_resolution` per function,
and includes curated classes `BCS_DialogueSubsystem` and
`BCS_SearchModeSubsystem` (search-mode HUD). `tools/rev/ui_kismet_dump` is a
derived, deterministic CUE4Parse 1.2.2.202612 dumper (`GAME_UE5_8`).

---

## 2. Native UI manifest (`analysis/rev/ui_functions.json`)

Counts (from the file's `counts` object):

| Metric | Value |
| --- | ---: |
| Selected UI/UMG-related native classes | 123 (89 from `analysis/gameplay/classes.json`, 34 from UINav reflection) |
| Classes with decoded function tables | 74 |
| Classes without tables (`no_init_callback`) | 49 |
| Functions total | 497 |
| Functions with resolved implementation VA | 422 (`thunk_call` or `tail_jmp`) |
| Functions without resolved impl (tiny inline exec thunks) | 75 |
| Curated full disassemblies embedded | 172 |
| Distinct code VAs analyzed | 896 |
| Decode problems | 0 |
| PE runtime functions in `.pdata` scanned | 458,666 |
| Reflected records scanned | 13,525 |
| Common registration-helper target | `0x1413ec640` (123/123 classes) |

Category split: 58 `ui_widget`, 34 `ui_navigation_plugin`, 14 `event_script`,
6 `subsystem`, 6 `view_model`, 2 `function_library`, 1 `interface`,
1 `ui_support`, 1 `settings`. Tags: `ui` 99, `ui_navigation` 63, `uinav` 34,
`chobi` 16, `event_script` 16, `media` 7, `subsystem` 6, `dialogue` 5, etc.

Each function record carries: `name`, `exec_thunk_va` (the UFUNCTION exec thunk
address in the exe), `exec_thunk_pdata_size`, `impl_va` (actual implementation),
`impl_resolution` (`thunk_call` / `tail_jmp` / null), `analyzed_va`,
`analyzed_size`, `summary` (calls/strings/constants extracted from the body),
and `curated_disassembly` (annotated instructions for the 172 curated bodies).
`analyzed_via` distinguishes exec-thunk vs implementation analysis.

Cross-reference gap: p41's `native_vtables.json` was not available in this
workspace (`ssh agent-28` timed out; not yet pushed to origin), so
`vtables_cross_reference.present = false`. All addresses above are image-base
VAs (image base `0x140000000`) and are directly usable without vtable data.

### 2.1 Key native UI classes and function addresses (CONFIRMED)

Convention: `Class::Function` — exec thunk VA -> implementation VA
(`tail_jmp` where marked).

**Dialogue subsystem / text widget**

| Class::Function | Exec VA | Impl VA |
| --- | --- | --- |
| `BCS_DialogueSubsystem::AllocateDialogueRequestId` | `0x144cf69f0` | `0x144de28c0` |
| `BCS_DialogueSubsystem::BroadcastFinishDialogueTextAnimation` | `0x144cf6c40` | `0x144de28d0` (tail_jmp) |
| `BCS_DialogueSubsystem::BroadcastFinishDialogueTextAnimationForRequest` | `0x144cf6c60` | `0x144de2940` |
| `BCS_DialogueSubsystem::ChangeCurrentDialogueForRequest` | `0x144cf6d60` | `0x144de29b0` |
| `BCS_DialogueSubsystem::ChangeCurrentDialogueText` | `0x144cf6e30` | `0x144de2aa0` |
| `BCS_DialogueSubsystem::ChangeCurrentDialogueTextForRequest` | `0x144cf6ef0` | `0x144de2b10` |
| `BCS_DialogueSubsystem::GetApproachMessage` | `0x144cf7870` | `0x144de2fc0` |
| `BCS_DialogueSubsystem::GetCurrentDialogueRequest` | `0x144cf7c90` | unresolved (inline getter) |
| `BCS_DialogueSubsystem::GetDialogueRequestId` | `0x144cf7e70` | unresolved (inline getter) |
| `BCS_DialogueSubsystem::HideApproachMessage` | `0x144cf8a70` | `0x144de3010` |
| `BCS_DialogueSubsystem::IsDialogueVisible` | `0x144cf8d70` | `0x144cf8de6` (tail_jmp) |
| `BCS_DialogueSubsystem::IsWaitingForNext` | `0x144cf8fd0` | `0x144de3110` |
| `BCS_DialogueSubsystem::NotifyDialogueTextRevealed` | `0x144cf9210` | `0x144de32f0` (tail_jmp) |
| `BCS_DialogueSubsystem::RequestCompleteDialogueTextReveal` | `0x144cf9e90` | `0x144de3660` |
| `BCS_DialogueSubsystem::SetDialogueVisible` | `0x144cfa820` | `0x144de3690` |
| `BCS_DialogueSubsystem::ShowApproachMessage` | `0x144cfac90` | `0x144cfadee` (tail_jmp) |
| `BCS_DialogueTextWidget::HandleDialogueRequest` | `0x144cf83c0` | `0x144d988d0` |
| `BCS_DialogueTextWidget::HandleDialogueVisibleChanged` | `0x144cf8560` | `0x144d98f60` |

**Search-mode HUD / native widget bases**

| Class::Function | Exec VA | Impl VA |
| --- | --- | --- |
| `BCS_SearchModeSubsystem::Start` | `0x144d2a550` | `0x144e200f0` |
| `BCS_SearchModeSubsystem::ForceEndSearch` | `0x144d1e130` | `0x144e1a020` |
| `BCS_SearchModeSubsystem::FindInteractObject` | `0x144d1de70` | `0x144e19a50` |
| `BCS_SearchModeSubsystem::ActivateInteractPoints` | `0x144d1ade0` | `0x144d13f70` |
| `BCS_SearchModeSubsystem::ActivateInteractPointsByWin` | `0x144d1af90` | `0x144e16190` |
| `BCS_SearchModeSubsystem::ActivateInteractPointsByLose` | `0x144d1af70` | `0x144e15ce0` |
| `BCS_SearchModeSubsystem::HandleCoinChanged` | `0x144d22170` | `0x144e1cf00` |
| `BCS_SearchModeSubsystem::RefreshSoulInteractPoints` | `0x144d26590` | `0x144e1cf00` |
| `BCS_SearchModeSubsystem::ReduceSearchCount` | `0x144d264f0` | `0x144e1b8d0` |
| `BCS_SearchModeSubsystem::HandleKeyItemsChanged` | `0x144d22610` | `0x144e1b940` |
| `BCS_SearchModeSubsystem::RefreshKeyItemDisplays` | `0x144d26570` | `0x144e1b940` |
| `BCS_SearchModeSubsystem::IsCanSearch` | `0x144d23670` | `0x144e0c2c0` |
| `BCS_SearchModeSubsystem::CanResumeFromSave` | `0x144d1cd00` | `0x144e181a0` |
| `BCS_SearchModeSubsystem::ResumeFromSave` | `0x144d27630` | `0x144e1e040` |
| `BCS_SearchModeSubsystem::HandleSoulAcquired` | `0x144d22950` | `0x144e1a700` |
| `BCS_SearchModeSubsystem::HandleInteractPointRewardRejected` | `0x144d22580` | `0x144e1a480` |
| `BCS_SearchModeSubsystem::GetActiveRabbitSpot` | `0x144d1e240` | `0x144e07e80` |
| `BCS_SearchModeSubsystem::IsRabbitFoundInSearch` | `0x144d23cf0` | `0x144dd1290` |
| `BCS_SearchModeSubsystem::IsResumedFromSave` | `0x144d23d10` | `0x144dd1290` |
| `BCS_SearchModeSubsystem::OnUpdateAlcohol` | `0x144d25a00` | `0x144e20da0` |
| `BCS_SearchModeSubsystem::SkipNextSearchCostReduction` | `0x144d2a470` | `0x144e200e0` |
| `BCS_SearchModeSubsystem::IsSkippingNextSearchCostReduction` | `0x144d240f0` | `0x144d2416e` |
| `BCS_SearchModeSubsystem::IsLoseSearch` | `0x144d23b70` | unresolved |
| `BCS_SearchModeSubsystem::HandleEndingAchievedForPaintings` | `0x144d222e0` | `0x144e1a470` |
| `BCS_SearchModeSubsystem::HandleProgressLoadedForPaintings` | `0x144d22750` | `0x144e1c1b0` |
| `BCS_SearchModeSubsystem::SetKeyItemDisplaysForceHidden` | `0x144d28ab0` | `0x144e20080` |
| `BCS_InputGuideWidget::ShowGuide` | `0x144d29e40` | `0x144e4bd30` |
| `BCS_InputGuideWidget::HideGuide` | `0x144d23080` | `0x144e4bb80` (tail_jmp) |
| `BCS_InputGuideWidget::SetHideOnPlayerMove` | `0x144d288b0` | `0x144e4bd20` |
| `BCS_ItemGetWidget::Confirm` | `0x144d1d6e0` | `0x144d9a880` (tail_jmp) |
| `BCS_ItemGetWidget::SetItemInfo` | `0x144d28940` | `0x144d9ace0` |
| `BCS_LevelRoundBannerWidget::ShowBanner` | `0x144d29e00` | `0x144e755c0` (tail_jmp) |
| `BCS_LevelRoundBannerWidget::GetLevelLabelText` | `0x144d1fc40` | `0x144e75120` |
| `BCS_LevelRoundBannerWidget::HandleSearchEnded` / `HideBannerNow` (alias) | `0x144d22820` | `0x144e752a0` (tail_jmp) |

**Menu root / dialogs / settings / widgets**

| Class::Function | Exec VA | Impl VA |
| --- | --- | --- |
| `BCS_MenuRootWidget::OpenConfirmDialog` | `0x144d25c30` | `0x144e3b0a0` |
| `BCS_MenuRootWidget::OpenChoiceDialog` | `0x144d25a90` | `0x144e3ae00` |
| `BCS_MenuRootWidget::OpenCreditsDialog` | `0x144d25e00` | `0x144e3b270` |
| `BCS_MenuRootWidget::OpenDifficultySelect` | `0x144d25ef0` | `0x144e3b2f0` |
| `BCS_MenuRootWidget::HandleChoiceDialogResult` | `0x144d220c0` | `0x144e39df0` |
| `BCS_MenuRootWidget::HandleInputTypeChanged` | `0x144d22480` | `0x144e39f80` |
| `BCS_MenuRootWidget::IsMenuInputLocked` | `0x144d23ba0` | `0x144e3a570` |
| `BCS_MenuRootWidget::SetMenuInputLocked` | `0x144d28f10` | `0x144e3bee0` |
| `BCS_ChoiceListWidget::SetChoices` | `0x144cfa690` | `0x144e4f520` |
| `BCS_ChoiceListWidget::GetChoiceCount` | `0x144cf7a50` | `0x144e4e0d0` |
| `BCS_ChoiceListWidget::HandleHelpClosed` | `0x144cf86d0` | `0x144e4e240` |
| `BCS_GameMenuWidget::OpenTrickList` | `0x144d260e0` | `0x144e60d70` |
| `BCS_GameMenuWidget::HandleOutAnimationFinished` | `0x144d22710` | `0x144e60320` |
| `BCS_GameMenuOpenButton::HandleOpenButtonClicked` / `OpenGameMenu` (alias) | `0x144d226f0` | `0x144e5dcd0` |
| `BCS_SettingConfirmDialog::SetMessage` | `0x144d28fa0` | `0x144e7b100` |
| `BCS_SettingMenuWidget::RequestClose` | `0x144d270b0` | `0x144e7ac70` |
| `BCS_SettingMenuWidget::ResetCurrentTabToDefaults` | `0x144d27340` | `0x144e7aed0` |
| `BCS_SettingMenuWidget::HandleTabClicked` | `0x144d22a40` | `0x144e78750` |
| `BCS_SettingMenuWidget::HandlePendingChanged` | `0x144d22730` | `0x144e78650` |
| `BCS_SettingMenuWidget::OpenControllerConfig` | `0x144d25de0` | `0x144e7a2c0` |
| `BCS_SettingVolumeRow::HandleLeftArrowClicked` | `0x144d226b0` | `0x144e7bbf0` |
| `BCS_SettingVolumeRow::HandleRightArrowClicked` | `0x144d227e0` | `0x144e7bc00` |
| `BCS_SettingChoiceButton::SetChoiceSelected` | `0x144d27ef0` | `0x144e7c8f0` |
| `BCS_DifficultySelectDialog::GetSelectedDifficulty` | `0x144cf82d0` | `0x144cf8346` (tail_jmp) |
| `BCS_DifficultySelectDialog::SelectDifficulty` | `0x144cfa360` | `0x144e5d900` |
| `BCS_CreditsDialog::HandleBackClicked` | `0x144cf8380` | `0x144e81b60` |
| `BCS_CreditsDialog::HandleSliderChanged` | `0x144cf8960` | `0x144e81d60` |
| `BCS_CreditsDialog::HandleUpClicked/DownClicked` | `0x144cf89e0` / `0x144cf8630` | `0x144e81de0` / `0x144e81ba0` |
| `BCS_ComicEventWidget::HandleDialogueVisibleChanged` | `0x144cf8490` | `0x144d95370` |
| `BCS_ComicEventWidget::ShowChromaKeyImage` | `0x144cfad90` | `0x144d973e0` |
| `BCS_ComicEventWidget::ShowOverlayImage` | `0x144cfae30` | `0x144d97980` |
| `BCS_ComicEventWidget::ResetChromaKey` / `ResetImageMove` | `0x144cf9f80` / `0x144cf9fa0` | `0x144d96ac0` / `0x144d96c00` |
| `BCS_SkipButton::HandleButtonClicked` | `0x144d220a0` | `0x144e59d40` |
| `BCS_SkipButton::IsSkipAvailable` / `IsSkipPressed` | `0x144d240b0` / `0x144d240d0` | `0x144d2416e` (shared) |
| `BCS_SkipButton::IsFocusedByNavigation` | `0x144d23a00` | `0x144e0c540` |
| `BCS_ChobiComicSkipSubsystem::CanSkip` | `0x144ccd630` | `0x144d55d60` |
| `BCS_ChobiComicSkipSubsystem::RequestSkip` | `0x144cd18e0` | `0x144d56180` |
| `BCS_ChobiComicSkipSubsystem::NotifyComicStarted/Ended` | `0x144ccfa00` / `0x144ccf970` | `0x144d560c0` / `0x144d56080` |
| `BCS_ChobiCommand_ShowTipsList::HandleCloseRequested` | `0x144ce3c40` | `0x144d8b5b0` |
| `BCS_ChobiCommand_WaitChoice::HandleChoiceSelected` | `0x144ce3bb0` | `0x144d8cef0` |
| `BCS_AutoSaveToastWidget::ShowToast` | `0x144cd2480` | `0x144e6a080` |
| `BCS_ApproachMessageWidget::HandleApproachMessageChanged` | `0x144cceee0` | `0x144e763e0` |
| `BCS_BootNoticeWidget::BeginLogoMovie` | `0x144ccd5a0` | `0x144e48530` |
| `BCS_BootNoticeWidget::GetLocalizedLogoMovie` | `0x144cce4a0` | `0x144e488c0` |
| `BCS_BootNoticeWidget::HandleLogoMovieEndReached` | `0x144ccf220` | `0x144e48af0` |
| `BCS_CommonFrameWidget::SetHeading` | `0x144cfa8f0` | `0x144e375e0` |
| `BCS_CommonFrameWidget::SetHeadingOpacity` | `0x144cfaa20` | `0x144e376a0` |
| `BCS_FitTextBlock::SetFitToBox` | `0x144e92000` | `0x144e910a0` |
| `BCS_GrowthScreenWidget::HandleLevelHelpClosed` | `0x144d226d0` | `0x144e65bf0` |
| `BCS_GrowthScreenWidget::NotifyGrowthFinished` | `0x144d24c40` | `0x144e65e80` |
| `BCS_GrowthScreenWidget::SetupChallengeGameOver` | `0x144d29d10` | `0x144e65fd0` |
| `BCS_GrowthScreenWidget::GetRetryOpenLevelOptions` | `0x144d208e0` | `0x144e65a70` |
| `BCS_HelpDialogLibrary::ShowHelp` / `CanShowHelp` | `0x144d2a110` / `0x144d1cd30` | `0x144e67fc0` / `0x144e673a0` |
| `BCS_HelpOpenButton::HandleClicked` / `OpenHelp` (alias) | `0x144d22150` / `0x144d25fe0` | `0x144e69890` |
| `BCS_HandCardsWidget::ConfirmDiscard` | `0x144d1d740` | `0x144e6c610` |
| `BCS_HandCardsWidget::HandleDiscardCardSelected` | `0x144d22240` | `0x144e6e270` |
| `BCS_RunSkillWidget::StopSkillScript` | `0x144d2a720` | `0x144e7e3f0` |
| `BCS_GameMenuSoulButton::SetSoul` | `0x144d299e0` | `0x144e61f10` |
| `BCS_OperateGuideItem::SetAction` | `0x144d27c30` | `0x144e4bdd0` |
| `BCS_ButtonGuideGlyph::SetAction` | `0x144cd1b60` | `0x144e4a3c0` |
| `BCS_TrickRankPanel::` / misc one-off widgets | see JSON | see JSON |

Other class families fully tabulated in the JSON: 14 Chobi commands /
`BCS_ChobiWidgetInterface` / `BCS_ChobiComicSkipSubsystem`,
6 MVVM view-models (`BCS_ViewModel_Setting` 26 funcs,
`BCS_ViewModel_SkillItemCard` 10, `BCS_ViewModel_DrinkCard` 6,
`BCS_ViewModel_MainGameDialogue` 5, `BCS_ViewModel_MainGameDrinkerStatus` 3),
`BCS_GameUserSettings` 31 funcs, `BCS_UserSettingsSubsystem` 18,
`BCS_HelpDialogLibrary`, `BCS_ButtonGuideLibrary` 5,
`BCS_UINavTravelCleanupSubsystem` (0), plus the 34 UINav plugin classes
(`UINavPCComponent` 67, `UINavWidget` 45, `UINavBlueprintFunctionLibrary` 22,
`UINavComponent` 15, `UINavSlider` 14, `UINavInputContainer` 10,
`UINavHorizontalComponent` 8, ...). The 49 classes without tables are
`no_init_callback` marker/base classes (Chobi command subclasses, MVVM bases,
empty widget shells); they carry registration VAs in `validation` and are not
errors.

---

## 3. Cooked Blueprint behavior corpus (`analysis/rev/ui_blueprint_behavior.json`)

- 4,201 packages scanned; **205 packages / 1,314 functions** carry Kismet
  bytecode in the cooked build; the summary selects **82 UI packages / 753
  functions** (the complete set relevant to UI flow, widget graphs, gameplay
  state widgets). Full per-package index of all 205 packages is included.
- Summary: 97 signature handlers with line evidence, 35 distinct string-table
  text keys referenced only from bytecode, 4 URLs (all in `WB_Title`), 5
  runtime navigation overrides.
- Each selected package carries `function_count`, `call_tags` (all native/BP
  calls, e.g. `WB_Title` has 49 functions and 52 call tags), `object_refs`,
  `significant_handlers`, `text_keys`, `urls`.

### 3.1 Visibility enum values used by Blueprint bytecode (HIGH confidence)

`SetVisibility(<raw int>)` in cooked bytecode uses `ESlateVisibility`:

| Raw | UE5 name | Meaning |
| ---: | --- | --- |
| 0 | `Visible` | visible, hit-testable |
| 1 | `Collapsed` | hidden, takes no layout space |
| 2 | `Hidden` | hidden, keeps layout space |
| 3 | `HitTestInvisible` | visible, neither widget nor children hit-testable |
| 4 | `SelfHitTestInvisible` | visible, widget itself hit-testable, children not |

Evidence: UE 5.x public `SlateWrapperTypes.h` enum order (engine source is not
in the cooked data), cross-checked against observed call sites — hide paths use
1 on widgets whose cooked default is Collapsed (`WB_Title.Overlay_Issue` @175,
`Box_StreamGuide` @213, `Button_Challenge` locked @253, `WB_Coin` End @2431,
DrinkResult runtime reset @885–@1495); explicit show uses 0
(`WB_Choise.NavButtonRight` @5116, `WB_GameOver_StatusUp.Image_Arrow` @660);
`Hidden` 2 is used for layout-preserving hide (`WB_GameOver_StatusUp` equal
branch @353/@391); 3 on overlays/badges (`WB_Title.ChallengeNewBadge` @210,
`WB_MainGame_DrinkResult.Update Image`, `WB_MainGame_Board_Drink` active
points, `WB_Boot.AA_logo` @15); 4 on widgets that must stay drawn/clickable
(`WB_Coin.Start` self @2085, `WB_MainGame_DrinkResult.Show Number Imager`
`UI.SetVisibility(4)`, `WB_Title.Button_Challenge` unlocked @86). Label:
**HIGH** (enum definition inferred from UE version, semantics consistent at
every observed site).

---

## 4. Navigation rules (`analysis/rev/ui_nav_rules.json`)

Summary: 218 cooked UI packages scanned; **3 packages** contain serialized
`WidgetNavigation`; **14 owners** (13 with rules + `WB_Setting.LanguageButtonPanel`
with a Navigation export but no serialized directions); 22 direction bindings
configured, 34 unset; rule kinds **Custom 4, Explicit 13, Stop 1, Wrap 4**;
18 explicit edges total = 13 serialized + 5 from runtime
`SetNavigationRuleExplicit` calls; diagnostics 0.

### 4.1 Serialized rules (CONFIRMED, cooked `WidgetNavigation` properties)

| Package | Owner widget | Configured directions | Unset |
| --- | --- | --- | --- |
| `WB_Title` | `Button_Credits` | Down -> `Button_StreamGuide` | Left, Right, Up |
| `WB_Title` | `Button_DeleteSaveGame` | Left -> `Button_NewGame` | Right, Up, Down |
| `WB_Title` | `Button_Discord` | Up -> `Button_StreamGuide` | Left, Right, Down |
| `WB_Title` | `Button_Exit` | Down -> `Button_NewGame` | Left, Right, Up |
| `WB_Title` | `Button_NewGame` | Up -> `Button_Exit` | Left, Right, Down |
| `WB_Title` | `Button_StreamGuide` | Down -> `Button_Discord`, Right -> `Button_NewGame`, Up -> `Button_Credits` | Left |
| `WB_Title` | `VerticalBox_0` | Down Wrap, Up Wrap, Left -> `Button_Discord`, Right -> `Button_DeleteSaveGame` | — |
| `WB_Title` | `VerticalBox_1` | Down Wrap, Up Wrap, Right -> `Button_NewGame` | Left |
| `WB_Setting` | `DefaultButton` | Up Stop | Left, Right, Down |
| `WB_Setting` | `LanguageButtonPanel` | (none serialized) | Left, Right, Up, Down |
| `WB_Setting` | `Row_Quality` | Up -> `DefaultButton` | Left, Right, Down |
| `WB_Setting` | `Row_VolumeMaster` | Up -> `DefaultButton` | Left, Right, Down |
| `WB_MainGame_BeforeStart_V2` | `Card_11` | Left Custom -> `CustomNav_ToHand`, Right Custom -> `CustomNav_ToHand` | Up, Down |
| `WB_MainGame_BeforeStart_V2` | `WB_ChoiseHandItem_Right` | Left Custom -> `CustomNav_ToCard`, Right Custom -> `CustomNav_ToCard` | Up, Down |

### 4.2 Runtime `SetNavigationRuleExplicit` overrides (CONFIRMED, bytecode)

| Package / offset | Owner | Direction (enum value) | Target |
| --- | --- | --- | --- |
| `WB_Title` ExecuteUbergraph @251 | `Button_Discord` | Up (2) | `Button_Credits` |
| `WB_Title` ExecuteUbergraph @294 | `Button_Credits` | Down (3) | `Button_Discord` |
| `WB_MainGame_BeforeStart_V2` ExecuteUbergraph @3802 | `local:CallFunc_Array_Get_Item_1` (array elem) | Left (0) | `local:CallFunc_Array_Get_Item_2` (array elem; widget name not resolved in pseudo) |
| `WB_MainGame_BeforeStart_V2` ExecuteUbergraph @4217 | `local:CallFunc_Array_Get_Item_1` | Right (1) | `local:CallFunc_Array_Get_Item_3` (widget name not resolved) |
| `WB_MainGame_BeforeStart_V2` ExecuteUbergraph @4370 | `local:CallFunc_Array_Get_Item_1` | Right (1) | `WB_ChoiseHandItem_Right` |

Note the two runtime `WB_Title` overrides supersede the serialized vertical
links on those buttons: at runtime `Button_Discord` Up jumps directly to
`Button_Credits`, and `Button_Credits` Down jumps directly to `Button_Discord`
(while `Button_StreamGuide` keeps serialized links to credits/discord/new game).
Direction enum order in bytecode is confirmed by these calls: Left=0, Right=1,
Up=2, Down=3.

### 4.3 x07 bundle comparison

x07 (`analysis/ui/runtime/ui_layouts_bundle.json`) found **14 navigation
widgets with 0 extracted rules**. Those 14 are exactly the 14 owners in §4.1
(8 Title + 4 Setting + 2 BeforeStart_V2). This dossier supplies the missing
serialized directions plus 5 runtime overrides. The remaining `nav.*` gap is
UINav's runtime focus-traversal fallback/order policy (engine behavior of
`UINavPCComponent`/`UINavWidget`), which is not serialized in cooked data and
requires runtime capture or deeper native disassembly of the 45/67 UINav
functions in `ui_functions.json`.

---

## 5. Screen and widget behavior dossiers

All bytecode offsets below are decimal offsets inside the named function's
Kismet pseudo stream (`ui_kismet_allpackages.json`) and are reproducible with
the `tools/rev/ui_kismet_dump` dumper; function VAs refer to the shipping exe.
Layout widget trees are in `analysis/ui/layouts/widgets/...` (x07/e06).

### 5.1 `WB_Title` — title screen, media and outbound links (p69 Q4 CONFIRMED)

Layout (cooked `Bacchus/Art/UI/Title/WB_Title.json`): root `Root` CanvasPanel
containing `Root/Movie` Image (full-screen title movie, material
`/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript`),
`Root/VerticalBox_0/{Button_NewGame, Button_Continue, Overlay_Challenge/
{Button_Challenge (Collapsed), ChallengeNewBadge (Collapsed)}, Button_Setting,
Button_Exit}`, `Root/VerticalBox_1/{Button_Discord, Button_Twitter,
Overlay_Issue/{Button_Issue, Text_Issue} (Visible), Button_Credits}`,
`Root/Box_StreamGuide/{Overlay_StreamGuide/{Button_StreamGuide,
Text_StreamGuide}}` (Visible), `Root/Version`, `Root/©Alliance Arts Inc.`,
`Root/WB_Title_Logo`, `Root/Button_DeleteSaveGame`, `Root/WB_Common_Frame`,
`Root/Black` (SelfHitTestInvisible), `Root/WB_MainGame_DialogueText` (Visible),
`Root/ChoiceDialogDim` (Collapsed).

Media chain for `Root/Movie`:

- Material `M_EventScript` samples MediaTexture
  `/Game/Bacchus/Movie/Event/MT_EventScript` -> MediaPlayer
  `/Game/Bacchus/Movie/Event/MP_EventScript` -> FileMediaSource
  `/Game/Bacchus/Movie/Event/T_PRERENDER_TITLE.mp4`.
- `T_PRERENDER_TITLE.mp4`: 3,344,485 bytes, sha256 `779cd44b...` (full hash in
  `analysis/ui/layouts` / media inventory), 1920x1080 High@L4.2, 30 fps,
  113 frames, 3.7667 s.
- The CDO `Default__WB_Title_C.MediaPlayer` is `MP_EventScript`.
- A second movie `/Game/Bacchus/Movie/Event/T_PRERENDER_DOOR_OPEN.mp4`
  (3,223,201 bytes, sha256 `a5c596a9...`) is opened by the title's
  "open door" transition (`Play Movie OpenDoor`).

Graph behavior (`WB_Title.ExecuteUbergraph_WB_Title`, 49 functions total):

- Construct path @337–@726 builds
  `MediaPlayerOptions{Tracks={0,-1,-1,-1,-1,-1,0}, TracksByLanguage={"","","",""},
  TrackSelection=1, SeekTime=0, SeekTimeType=1, PlayOnOpen=1, Loop=1}` and calls
  `OpenSourceLatent(self, LatentActionInfo{-1, -1799874598,
  'ExecuteUbergraph_WB_Title', self}, Object<T_PRERENDER_TITLE>, opts, bSuccess)`.
  So the title background loops `T_PRERENDER_TITLE` on open (Loop=1).
- `Play Movie OpenDoor` (function entry @6159, invoked from title button paths
  @2757, @4257, @5449) builds `MediaPlayerOptions_1` with `PlayOnOpen=1,
  Loop=2` and calls `OpenSourceLatent(self, LatentActionInfo{-1, -296306426,
  'ExecuteUbergraph_WB_Title', self}, Object<T_PRERENDER_DOOR_OPEN>, opts1,
  bSuccess_1)` at @6526, then `Delay(self, 2f, ...)` at @6625.
- @175 `Overlay_Issue.SetVisibility(1)` (Collapsed) and @213
  `Box_StreamGuide.SetVisibility(1)` (Collapsed) — these are hidden at runtime
  under conditions in the construct/init path (cooked defaults are Visible).
- @4990 `ChallengeNewBadge.SetVisibility(1)`; challenge gating is
  `RefreshChallengeButton`: `GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)`
  -> `IsChallengeUnlocked()`; if unlocked: `Button_Challenge.SetVisibility(4)`
  (SelfHitTestInvisible = shown and clickable), then if `IsChallengeNew()` ->
  `ChallengeNewBadge.SetVisibility(3)` else `SetVisibility(1)`; if locked:
  `Button_Challenge.SetVisibility(1)` (Collapsed), then execution still reaches
  the `IsChallengeNew()` check at @124 (badge set 3/1 accordingly). Cooked
  default for both is Collapsed.
- @7583 `Button_Continue.SetIsEnabled(DoesSaveDataExist())`.
- Shared-dialog calls (native `BCS_MenuRootWidget` methods, see §2):
  - @2428 `OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, 'NewGame', 120)`
  - @2475 `OpenDifficultySelect(WB_DifficultySelect_C, 120)`
  - @4695 `OpenChoiceDialog(WB_ChoiseSimple_C, <choices array>, 'ChallengeChoice', 120)`
  - @6696 `OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, 'Exit', 120)`
  - @6912 `OpenConfirmDialog(..., DeleteSaveConfirmMessage, 'DeleteSaveData', ...)`
  - @8669 `OpenConfirmDialog(..., 'ChallengeNewGame', 120)`
  - Other native menu calls in the same graph: @6024 `OpenSettingMenu(...)`,
    @7711 `RefreshChallengeButton()`, @8063
    `OpenDifficultySelect(WB_DifficultySelect_C, 120)`, @8276
    `OpenCreditsDialog(WB_Credits_C, 120)`.
- Challenge-related handlers present: `MarkChallengeSeen`,
  `GetChallengeStartMapOptions`, `GetChallengeContinueLabel`,
  `StartChallengeNewGame`, `StartChallengeFromTitle`,
  `StartChallengeContinue`, `PrepareChallengeContinueFromTitle`,
  `PrepareNormalContinueFromTitle`, `StartNewGameWithDifficulty`,
  `Start New Game`, `Start Quit`, `QuitGame`, `OpenLevelBySoftObjectPtr`,
  `RunScriptAsync`, `DeleteSaveData`, `DeleteSavedLanguage`,
  `DoesChallengeSaveExist`, `SetBGM`, `StopAllBGM`, `PlayManagedSE` (calls list
  in JSON).

Outbound URLs (`LaunchURL`, `WB_Title.ExecuteUbergraph`):

| URL | Offset | Purpose (label from call context) |
| --- | ---: | --- |
| `https://alliance-arts.co.jp/redirect/whoyou_discord/` | @6743 | Discord button |
| `https://x.com/pukeygoddess` | @6809 | X / Twitter button |
| `https://steamcommunity.com/app/4150720/discussions/` | @6848 | Steam discussions / issue link |
| `https://alliance-arts.co.jp/news-detail/2793/` | @8716 | News / stream-guide link |

Note: the raw bytecode literal for the Discord URL is
`"https://alliance-arts.co.jp/redirect/whoyou_discord/ "` with a trailing
space (the summary `urls` array trims it); the other three have no trailing
whitespace.

### 5.2 `WB_MainGame` and `WB_Coin` — in-game HUD + coin counter

`WB_MainGame` (6 graph functions): Construct -> `WB_Coin.End()` at @15
(collapse coin UI on construction); `Pop Coin UI` -> `WB_Coin.Start()` at @60.
PreConstruct as well. No other graph logic; child widgets are placed in the
layout.

`WB_Coin` (`Bacchus/Art/UI/Common/WB_Coin.json`) — 6 widgets: root `Overlay_24`
Visible; `Money_obi` Image (HitTestInvisible), `Money_text` TextBlock
(HitTestInvisible, variable, initial `"XXXXXXXX"`-style placeholder from
layout), `Overlay_0` Visible -> `Money_text_ChangeValue` TextBlock (Collapsed,
variable), `HelpButton` `WB_Guide_Button_C` Visible. Animations (4):
`In_INST` (binds `WB_Coin_C_12`), `Out_INST` (no binding listed),
`Update_INST` (`Money_text`), `ShowChangeValue_INST` (`Overlay_0`,
`Money_text_ChangeValue`).

`WB_Coin.ExecuteUbergraph_WB_Coin` behavior (9 functions):
- `Sync Coin` / `Update Coin Text`: `GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem).GetCoin()`
  -> `Conv_IntToText` -> `Money_text.SetText`.
- `Start` (@1846): if `IsVisible()`: `bCoinShown=true`, `WaitEndCountTimer=false`,
  `Sync Coin()`, `NewPlayAnimationProxyObject(In, ...)` bind
  `Finished_D4A8CBD64290F3620AFD11832018BAF0`, then `self.SetVisibility(4)`
  (SelfHitTestInvisible, @2085). Else branch: `StopAnimation(ShowChangeValue)`
  and `Money_text_ChangeValue.SetVisibility(1)` (@2121). (Control-flow pseudo
  has branch-merge artifacts; see OPEN item in §9 about who first flips the
  Collapsed `WB_SearchMode/WB_Coin` child visible.)
- `End` (@2164): if visible: stop/close path; @2431 `SetVisibility(1)`
  (Collapsed); clears timers (`K2_ClearAndInvalidateTimerHandle(Count Timer)`),
  `WaitEndCountTimer` check @2839 -> calls `End()` again.
- `On Update Coin(OldCoin, NewCoin)`: shows change value animation and updates
  text/timers (`Less/Greater/Clamp/Abs/Format` calls).
- `Finished_F322A3BB4AEB9C62A68ECF8144F5921C` and
  `Finished_D4A8CBD64290F3620AFD11832018BAF0` animation proxy callbacks.

Callers of `WB_Coin.Start()` / `End()` (CONFIRMED from bytecode across all 205
packages):
- `WB_MainGame` @15/End, @60/Start (Pop/Out Coin UI).
- `WB_MainGame_BeforeStart_V2` @1509–@1584: casts an element of
  `GetAllChildren()` result to `WB_Coin_C`, then calls `Start()`
  (the before-start screen contains `CanvasPanel_32/TrickTaxCoin` as
  `WB_Coin_C`, default Collapsed).
- `BP_InteractObjectReward` @2462/@2569, @4323/@4430 (`End`) and
  @5757/@5864 (`Start` when `InteractPointData.RequiredCoin > 0`), each via
  `GetAllWidgetsOfClass(WB_SearchMode_C)` -> `Array_Get(0)` -> `WB_Coin`.
- `BP_InteractObject_Rabbit::ShowCoinPanel` (`Start`) / `HideCoinPanel` (`End`)
  over all `WB_SearchMode_C` widgets.
- Chobi commands (CONFIRMED in full 205-package dump):
  `BP_ChobiCommand_HideCoinUI.ExecuteUbergraph` @36
  `GetAllWidgetsOfClass(self, ..., WB_MainGame_C, true)` -> @208
  `Array_Get(0).Out Coin UI()`; `BP_ChobiCommand_AddCoinBattleWin` @203
  `GetAllWidgetsOfClass(self, ..., WB_MainGame_C, true)` -> @310
  `Array_Get(0).Pop Coin UI()` (then `Delay(self, 0.5f)` @346). These invoke
  the two `WB_MainGame` graph functions that call `WB_Coin.End()`/`Start()`.

### 5.3 Search mode HUD and widgets (p69 Q1 answer)

**Who creates/adds the search HUD?** Only two owners in the 205-package
bytecode corpus create/add search-mode HUD widgets; a third creates the coin
layer indirectly by calling into the `WB_SearchMode` children:

1. **`BP_Player_Search`** (search-mode pawn, class default
   `Search Mode UI Class = /Game/Bacchus/Art/UI/SeachMode/WB_SearchMode`)
   - `ExecuteUbergraph_BP_Player_Search` in the `Start Event Phase` entry
     (@5969: push @133 -> @133–@375): `LoadClassAsset_Blocking(Search Mode UI
     Class)` -> `Conv_SoftClassReferenceToClass` -> cast `UserWidget` ->
     `WidgetBlueprintLibrary::Create(self, <WB_SearchMode_C>, NoObject)` @256
     -> store `var:Serach Mode UI` @309 ->
     `AddToPlayerScreen(0)` @328.
   - The same creation is present in the normal path at @2550–@2792
     (`Create` @2673, store @2726, `AddToPlayerScreen(0)` @2745, then
     `SetupLight()` @2792; if `Is Won` then `Reset Talk Last()` @2817).
   - `End Search Mode` / teardown: `RemoveFromParent()` on `var:Serach Mode UI`
     @4148, validity check @4185.
   - The menu graph entry points that lead to these blocks are exposed as BP
     functions `On Start Search` (graph @4527 -> @1561),
     `Start Event Phase` (@5969), `Start Search Phase` (@5964),
     `End Search Mode` (@4532), `On Serach Exhaused` (@5433),
     `OnChangeSearchableCount` (@5671), `ReceiveBeginPlay` (@4229), etc.
   - `BP_Player_Search` also activates
     `GA_SearchMode_Player_SearchInteractObject_C` via
     `AbilitySystem.K2_GiveAbilityAndActivateOnce` in `SetupCommon` (@255).
2. **`GA_SearchMode_Player_SearchInteractObject`** (ability; 7 functions)
   - `ExecuteUbergraph_...` creates `WB_InteractInputButton_C` at @594
     (`WidgetBlueprintLibrary::Create(self, Object<WB_InteractInputButton_C>,
     NoObject)`), adds it via `AddToPlayerScreen(0)` @666, then calls
     `WB_InteractInputButton.Start(CurrentInteractableObject.GetInteractActionText())`
     @753/@803; on end/focus loss it removes it with `RemoveFromParent()` @888
     and calls `End()` @964/@1269.
   - `WB_InteractInputButton` (parent **`BCS_InputGuideWidget`**, 6 widgets):
     `CanvasPanel_24` Visible -> `Overlay_31` **Collapsed** ->
     `DialogueBox` Image, `HorizontalBox_0` -> `KeyGlyph`
     (`BCS_ButtonGuideGlyph`), `TextBlock_55`; animations `FadeIn_INST`,
     `FadeOut_INST`. BP functions: `Start(Action)` (sets `TextBlock_55`,
     plays `FadeIn`; `ExecuteUbergraph` offsets around @144? see JSON),
     `OnShowGuide(Text)`, `OnHideGuide`, `End` (wired to native base
     `ShowGuide` exec `0x144d29e40` -> impl `0x144e4bd30`, `HideGuide`
     `0x144d23080` -> `0x144e4bb80`, `SetHideOnPlayerMove`
     `0x144d288b0` -> `0x144e4bd20`).
3. **`BP_InteractObjectReward`** (interact-point reward actor, 30 functions):
   - @4591 creates `WB_CommonDialogue_ForSearch_C` via `Create(self,
     Object<WB_CommonDialogue_ForSearch_C>, NoObject)`; @4644
     `SetStructurePropertyByName(widget, 'InteractPointData', var:InteractPointData)`;
     @4707 stores `var:WB Dialoge`; @4726 `AddToPlayerScreen(0)`.
   - @4774 creates `WB_Choise_C` via `Create(self, Object<WB_Choise_C>,
     NoObject)`, wires `OnPressedLeft`/`OnPressedRight`, stores `var:WB Choise`
     @5636, `AddToPlayerScreen(0)` @5589.
   - When `InteractPointData.RequiredCoin > 0` (@5693), @5757
     `GetAllWidgetsOfClass(WB_SearchMode_C)` -> `Array_Get(0)` -> `WB_Coin` ->
     `Start()` @5864; hides dialog/coin via `RemoveFromParent()` @2009/@4276,
     `HideDialogueForSearch` @43, `Remove Widgets` @53/@128, and
     `WB_Coin.End()` @2569/@4430.
   - Creates `WB_RewardAcceptDialogue`? **Not found** in bytecode (see below).
   - `BP_InteractObject_Rabbit` (`ShowCoinPanel`/`HideCoinPanel`) similarly
     finds the active `WB_SearchMode_C` via `GetAllWidgetsOfClass` and calls
     `WB_Coin.Start()`/`End()`.

**What widgets exist in search mode, and what are their defaults/states?**

| Widget package | Native/parent | Layout widgets (key) | Default visibility | Animation / BP graph |
| --- | --- | --- | --- | --- |
| `WB_SearchMode` | `UserWidget` (BP) | 3: `CanvasPanel_21`, child `WB_Coin`, child `WB_MainGame_DialogueText` | root **Visible**; **both children Collapsed** | 1 animation `FadeInMessage` bound to `WB_MainGame_DialogueText` (range 0..12001); graph has only Construct + empty ExecuteUbergraph (no logic) |
| `WB_Coin` | `UserWidget` (BP) | 6 (see §5.2) | root Visible; `Money_text_ChangeValue` Collapsed | 4 animations (`In`, `Out`, `Update`, `ShowChangeValue`); 9 graph functions |
| `WB_MainGame_DialogueText` | **`BCS_DialogueTextWidget`** (native) | 15: `Overlay_0/HorizontalBox_0/WidgetSwitcher_0` with 1-line and 2-line text sets (`TextBlock_1Line`, `TextBlock_1Line_Size`, `TextBlock_2Line_0`, `TextBlock_2Line_Size_0`, `TextBlock_2Line_1`, `TextBlock_2Line_Size_1`, `Image_WaitNext`) | root Visible; text blocks HitTestInvisible; `*_Size` blocks Hidden; `Image_WaitNext` HitTestInvisible | 3 animations; 13 graph functions (`Construct`, `PreConstruct`, `Tick`, `Update Text`, `CompleteTextReveal`, `Out`, `Auto Out`, `On FinishRead`, `OnChangedCulture`, `OnChangedCurrentDialogueText_Event`, ...) + native `HandleDialogueRequest` (impl `0x144d988d0`) / `HandleDialogueVisibleChanged` (impl `0x144d98f60`) driven by `BCS_DialogueSubsystem` (`SetDialogueVisible` impl `0x144de3690`, `ChangeCurrentDialogueText` impl `0x144de2aa0`, delegates `OnChangedCurrentDialogueText`/`OnRequestCompleteDialogueTextReveal` bound @3980/@4074) |
| `WB_InteractInputButton` | **`BCS_InputGuideWidget`** (native) | 6: `CanvasPanel_24` Visible -> `Overlay_31` **Collapsed** -> `DialogueBox`, `HorizontalBox_0` -> `KeyGlyph` (`BCS_ButtonGuideGlyph`), `TextBlock_55` | inner `Overlay_31` initially **Collapsed** (shown by `Start`/`ShowGuide`) | 2 animations `FadeIn`, `FadeOut`; 5 graph funcs (`Start`, `OnShowGuide`, `OnHideGuide`, `End`, ...) |
| `WB_CommonDialogue_ForSearch` | `UserWidget` (BP) | 3 graph funcs | layout fields `Text_Heading`, `Text_Sub` set from `InteractPointData.RewardChoiceTitle` / `RewardChoiceDescriptionSub`; optional `PlayManagedSE(OpenInfoPanel, 'OpenInfoPanel', self, 1f, 0f, false)` | — |
| `WB_RewardAcceptDialogue` | `UserWidget` (BP) | `Root/DialogueBox_sub`, `Text_Heading`, `Text_DescMain`, `Text_DescSub` (all Visible) | Visible | 3 graph funcs, sets the 3 texts from vars; **no creator found in 205-package bytecode** |
| `WB_ItemGet` | **`BCS_ItemGetWidget`** (native, parent chain -> `BCS_MenuRootWidget` -> `UINavWidget`) | 6: `Root` Visible; `Backdrop` HitTestInvisible; `Dialogue_Frame` (`WB_CommonDialogue_ForSearch_C`) HitTestInvisible; `ScaleBox_0` HitTestInvisible -> `Image_Item` Visible; `OkButton` (`WB_UINavButton_Text_C`) Visible; text key `SYS_05BTN_MNU_060` | Visible | no BP graph logic (native `SetItemInfo` impl `0x144d9ace0`, `Confirm` impl `0x144d9a880`); **no creator found in bytecode** |
| `WB_SearchLevelRoundBanner` | **`BCS_LevelRoundBannerWidget`** (native) | `Root`, `Overlay_Round/HorizontalBox_LevelRound/TextBlock_Level`, `TextBlock_Round` etc.; text keys `SYS_05BTN_TURN_000`/`SYS_05BTN_TURN_010`, literal `"Level {0}"`/`"Round {0}"`; animations `In`, `Out` | — | no BP graph logic (native `ShowBanner` impl `0x144e755c0`, `GetLevelLabelText` `0x144e75120`, `HandleSearchEnded`/`HideBannerNow` `0x144e752a0`); **not present in the 205-package bytecode dump** |
| `WB_SoulResult` / `WB_SoulTrickResult` / `WB_SoulTrickHelpDialog` | native `BCS_SoulResultWidget` / `BCS_SoulTrickResultWidget` / `BCS_SoulTrickHelpDialogWidget` | layouts present under `SeachMode`; `RequiredAlcoholFormat` etc. (see §6) | — | no BP bytecode refs in 205-package dump |

Bottom line for p69 Q1: the search HUD is **not** built by a single C++ HUD
controller. `BP_Player_Search` creates and adds the `WB_SearchMode` container
(whose two children are cooked Collapsed and whose BP graph is empty);
`GA_SearchMode_Player_SearchInteractObject` adds the interact-input prompt on
demand; `BP_InteractObjectReward` adds the reward dialogue (`WB_CommonDialogue_ForSearch`)
and `WB_Choise` choice overlay and drives the `WB_Coin` child; `BP_InteractObject_Rabbit`
drives the coin child during rabbit spots. Native bases
(`BCS_DialogueTextWidget`, `BCS_InputGuideWidget`, `BCS_ItemGetWidget`,
`BCS_LevelRoundBannerWidget`, `BCS_MenuRootWidget`) hold the engine-facing
show/hide/confirm logic and their VAs are tabulated above. Open sub-question
(§9): how the Collapsed `WB_SearchMode/WB_Coin` and
`WB_SearchMode/WB_MainGame_DialogueText` children become visible at runtime
(the show/hide calls are inside native `HandleDialogueVisibleChanged` and/or
under the `WB_Coin.Start` branch whose exact bytecode control flow is not fully
resolved by the pseudo printer; a runtime capture or disassembly of
`0x144d98f60`/`0x144d98f60` will close it).

### 5.4 `WB_MainGame_DrinkResult` and `WB_MainGame_DrinkResult_Number` (p69 Q2 answer)

`WB_MainGame_DrinkResult` layout (19 widgets, root `CanvasPanel_25`):

- `HorizontalBox_Player` (Visible) -> `Overlay_0` (Visible) -> `SizeBox_0` ->
  `Image_Drink_Player_01` (Image, **Collapsed**, no static Brush) +
  `NumberPlayer01` (`WB_MainGame_DrinkResult_Number_C`, **Collapsed**);
  `Overlay_1` -> `SizeBox_1` -> `Image_Drink_Player_00` (Collapsed, no Brush) +
  `NumberPlayer00` (Collapsed).
- `HorizontalBox_Fam` (Visible) -> `Overlay_2` -> `SizeBox_2` ->
  `Image_Drink_Fam_00` (Collapsed, no Brush) + `NumberFam00` (Collapsed);
  `Overlay_3` -> `SizeBox_3` -> `Image_Drink_Fam_01` (Collapsed, no Brush) +
  `NumberFam01` (Collapsed).
- Animations: `FadeIn` (binds `CanvasPanel_25`), `FadeIn_Fam` (binds
  `HorizontalBox_Fam`), `FadeIn_Player` (binds `HorizontalBox_Player`).
- No static Brush on any `Image_Drink_*`: the image is assigned at runtime
  from `Drinked[].Icon` via `SetBrushFromTexture`.

Runtime wiring in `WB_MainGame_DrinkResult.ExecuteUbergraph` (8 graph funcs:

- `Construct` entry @1370; `End` @1098 `RemoveFromParent()`.
- Fam branch: `FadeIn_Fam` played at @1042 after @885–@999 set all four
  `Image_Drink_Fam_00/01` and `NumberFam00/01` to `SetVisibility(1)`
  (Collapsed) first; `Show Result Fam` @1785.
- Player branch: `FadeIn_Player` played at @1729 after @1381–@1495 collapse
  `Image_Drink_Player_00/01` and `NumberPlayer00/01`; `Show Result Player`
  @1371.
- Reads `BCS_MainGameSubsystem` -> `Bartender`/`Player` ->
  `DrinkerStatus.GetLastDrink()` -> `.Drinks`; plays SE
  `JudgeBottleSlotin` with volume 1.0f.
- `Update Image(Array, dim, Image, out Output)`: `Image.SetVisibility(3)`
  (HitTestInvisible), `Array_Get(Array, dim)` -> `Image.SetBrushFromTexture(Icon,
  true)` -> `Output = Array_Get(...)`.
- `Show Number Imager(UI, Number)`: `UI.SetVisibility(4)`
  (SelfHitTestInvisible), `UI.Init(Number)`.
- Creation site: `GA_MainGameState_Cheer` ExecuteUbergraph @4442
  `WidgetBlueprintLibrary::Create(self, WB_MainGame_DrinkResult_C, NoObject)`
  (also found via Kismet search across all packages; only Create site).

`WB_MainGame_DrinkResult_Number` layout (7 widgets, root `Overlay_0` Visible):

- `Overlay_0/WidgetSwitcher_0` -> `Image00` (default Visible) and
  `HorizontalBox_11` -> `ImageLead` (Collapsed), `Image10` (Visible),
  `Image11` (Visible).
- Animation `FadeIn` (root binding).
- Graph (`ExecuteUbergraph_WB_MainGame_DrinkResult_Number`):
  - `Init(Number)` clamps the input to `-99..999`;
    `if (Number >= 10 || Number < 0)` -> `WidgetSwitcher_0.SetActiveWidgetIndex(1)`
    and `SetDigitImages(ImageLead, Image10, Image11, NumberTextures,
    N2_-_Number_blackborder, Number)`; else
    `SetActiveWidgetIndex(0)` -> `GetNumberTexture(Number)` ->
    `Image00.SetBrushFromTexture(tex, false)`.
  - Then `PlayAnimation(FadeIn, 0f, 1f, 0, 1f, false)` (start 0, length 1x,
    loop 0, play rate 1, restore state false) — i.e. every number slot plays
    its own fade-in after Init.
- Positions/anchors and sizes are in the layout JSON; `NumberPlayer01` etc.
  are placed as siblings over the drink image and are **Collapsed until the
  graph's `Show Number Imager` runs**, where they switch to 4
  (SelfHitTestInvisible) and `Init` is called.

### 5.5 Board widgets: `WB_MainGame_Board`, `_Back`, `_Drink`, `_Score` (p69 Q3 answer)

**Actor glue (`BP_Board`, actor):**

- Loads soft class `WB Main Game Board Class` (`LoadClassAsset_Blocking`
  @120) and calls `SetWidget` on the front component (`Widget`) with the
  resulting `WB_MainGame_Board_C`.
- Reads back component `WidgetBack.GetUserWidgetObject()` -> casts to
  `WB_MainGame_Board_Back_C` -> stores `WB Main Game Board Back`.
- Cursor-over `BP_Drink` and "opened" `BP_Glass` call
  `WB_MainGame_Board_Back.WB_MainGame_Board_Drink.Change DrinkData(DrinkData, GlassEffect)`;
  end/hide calls `.Reset()` on the drink panel (offsets in `board_refs.txt`
  / kismet dump).

**Layout/switcher semantics:**

| Widget | Widgets | Layout / switcher structure | Animations | Kismet |
| --- | ---: | --- | --- | --- |
| `WB_MainGame_Board` | 13 | root `CanvasPanel_24` -> `WidgetSwitcher_117` -> index 0 `Overlay_Score` -> `HorizontalBox_65` -> `Spacer_49`, `SizeBox_0` -> `Score_Fam` (`WB_MainGame_Board_Score_C`), `Spacer`, `Image_55`, `Spacer_1`, `SizeBox_1` -> `Score_Player` (`WB_MainGame_Board_Score_C`), `Spacer_2` | none | 4 functions (`Construct`, `Initialize`, `OnStartGamePhase`, `ExecuteUbergraph`) |
| `WB_MainGame_Board_Back` | 4 | root `CanvasPanel_24` -> `WidgetSwitcher_117` -> index 0 `Overlay_Drink` -> `WB_MainGame_Board_Drink_C` | none | **no Kismet functions** |
| `WB_MainGame_Board_Drink` | 9 | root `Overlay_Score` -> `SizeBox_0` (W=664, H=604) -> `VerticalBox_28` -> `SizeBox_1` -> `Image_67`; `Image_0` (`Image_Line0`); `HorizontalBox_20` -> `TextBlock_Name` (var, default `"XXXXXXXX"`) + `TextBlock_Plus` (var, default `"+5"`) ; `Points` array (7 entries) | none | 2 graph functions (`Change DrinkData`, `Reset`) + `Construct`/`PreConstruct` wrappers |
| `WB_MainGame_Board_Score` | 6 | `Overlay_Score` -> `VerticalBox` -> `TextBlock_Name`, `TextBlock_Score`, `Image_135`, `TextBlock_MAX` | `Change` and `Change_OLD` both bound to `TextBlock_Score` | 10 functions (`Initialize`, `OnUpdatedAlcohol_Event`, `OnUpdatedAlcoholMax_Event`, `SetBCS_ViewModel_MainGameDrinkerStatus`, `ShakeBoard`/CountUp helpers...) |

- `WB_MainGame_Board` graph: `Construct` @481 -> `DelayFrames(1)` ->
  `BCS_MainGameSubsystem` -> `Score_Player.Initialize(Player.DrinkerStatus)`
  @221 and `Score_Fam.Initialize(Bartender.DrinkerStatus)` @266; then
  `GetWorldSubsystem` + `IsValid` + `AddDelegate(OnStartGamePhase)` @411/@434
  (entry jumps @476 -> @312, binding again). Thus both score widgets are
  populated from the `BCS_MainGameSubsystem` drinker statuses on construct; the
  switcher index is left at its static default 0 (`Overlay_Score`).
- `WB_MainGame_Board_Drink`: `PreConstruct` @923 (called from `Construct`
  @966) -> `Change DrinkData(CurrentDrinkData, BCS_GlassEffectToDrink{1f})`;
  `Change DrinkData` @971: if `CurrentDrinkData` valid ->
  `TextBlock_Name.SetText(DrinkName)`, `Image_67.SetBrushFromTexture(Icon,
  true)`; first loop collapses all `Points` (`SetVisibility(1)` @79); second
  loop sets each point's visibility with
  `Switch(local:Temp_bool_Variable) {false=>Temp_byte_Variable,
  true=>Temp_byte_Variable_1}` where the boolean derives from
  `Points index + 1 >= CurrentDrinkData.TP` (pseudo @581 etc.; the raw
  byte-constant values are not printed by the pseudo and need runtime/bytecode
  constant inspection — see OPEN). `Reset` @1198 sets `TextBlock_Name` and
  `TextBlock_Plus` to empty `TextConst` and collapses all `Points`.
  Cooked defaults include `Current DrinkData = DA_Drink_0040`.
- `WB_MainGame_Board_Score`: `Initialize(Status)` binds
  `OnUpdatedAlcohol`/`OnUpdatedAlcoholMax` to the status, sets
  `TextBlock_Score = AlcoholCurrent`, `TextBlock_MAX = AlcoholMax`, fills
  `TextBlock_Name` from `Name`; `OnUpdatedAlcohol_Event` runs `CountUp` from
  `AlcoholPrevious` to `AlcoholCurrent`, plays SE
  `SC_MainGame_Board_Count_Up` / `SC_MainGame_Board_Count_Down` with index,
  calls `ShakeBoard()` on the first `BP_Board` actor, updates
  `TextBlock_Score` from the CountUp result, and plays animation `Change`
  with a PlayRate computed from the CountUp duration vs animation end time;
  `OnUpdatedAlcoholMax_Event` sets `TextBlock_MAX`;
  `SetBCS_ViewModel_MainGameDrinkerStatus` uses
  `GetExtension(MVVMView).SetViewModel('BCS_ViewModel_MainGameDrinkerStatus', Viewmodel)`.
- `WB_MainGame_Board_Back`/`Board_Drink` use the `WidgetSwitcher_117` with a
  single serialized `Overlay_Drink` child over the game's board; the "Board"
  versus "Board_Back" distinction is the front/back widget pair set on
  `BP_Board`'s two widget components (front `Widget` = score board, back
  `WidgetBack` = drink detail panel), not a switcher with two populated
  indices. `WB_MainGame_Board_Drink` lives nested inside
  `WB_MainGame_Board_Back` (`Overlay_Drink` -> `WB_MainGame_Board_Drink_C`).

### 5.6 `WB_GameOver`, `WB_Ending_Kari`, and other flow facts captured in passing

- `WB_GameOver` (15 graph functions): @2385 `VerticalBox_67.SetVisibility(1)`,
  @2423 `SkipButton.SetVisibility(1)`, @2771
  `WidgetBlueprintLibrary::Create(self, WB_Choise_C, NoObject)`,
  @3275 `AddToPlayerScreen(0)` on that choice widget, @3595
  `Create(self, WB_GameOver_StatusUp_C, NoObject)` (dynamic status rows).
  This confirms `flow.game_over_choice_runtime_created`: the game-over choice
  overlay is a runtime-created `WB_Choise_C` added by `WB_GameOver`, and the
  skip/vertical-box widgets are collapsed by its graph.
- `WB_Ending_Kari` (3 functions): @15 `RemoveFromParent()`; @45
  `Create(self, WB_GameOver_C, NoObject)`; @98 `AddToPlayerScreen(0)`. This
  confirms the r13 `ending_kari_finished -> game_over` relation (the ending
  widget itself creates the game-over screen).
- `WB_Boot` (7 functions): @15 `AA_logo.SetVisibility(3)` (HitTestInvisible).
- `WB_ComicEvent` (20 functions): `Update Display Image` selects
  `Image`/`ImageFull`/`DialogueShadow` visibility through
  `Switch(Temp_bool)` byte locals (@78, @226, @315); `ExecuteUbergraph`
  @1119 `RemoveFromParent()`; native skip subsystem VAs in §2.1.
- `BP_PlayerController_MainGame` (27 graph functions): input actions
  (`Next`, `Interact`, `Select`, `Back`, arrow navigation, thumbstick cursor),
  `OnActiveWidgetChanged`, `OnRootWidgetAdded`/`Removed`, `OnNavigated`,
  `OnNext`/`OnPrevious`/`OnReturn`/`OnSelect`, `OnInputDeviceTypeChanged`; its
  full handler list is in `ui_blueprint_behavior.json`.
- `BP_PlayerController_Boot` (14 graph functions): @347
  `SetInputMode_GameAndUIEx(self, UINavPC.ActiveWidget, 1, true, false)`;
  @461 `SetInputMode_GameOnly(self, false)`; `UINavPC` component drives
  focus/navigation.
- `BP_Player_Search` setup: `SetupCommon` acquires the local player's
  `EnhancedInputLocalPlayerSubsystem` and `AddMappingContext(IMC_Search, 1,
  ...)`, possesses the player controller, gives/activates
  `GA_SearchMode_Player_SearchInteractObject_C`, sets `SpotLight` visible.
  `SetupLight` loads the search streaming levels. `ReceiveBeginPlay` binds
  `OnStartGamePhase` -> `On Start Search` and `OnEndGamePhase` ->
  `End Search Mode` and stores `Save Spawn Transform`.

---

## 6. Localization and text (for p55)

- Native `BCS_LocalizedTextSubsystem` (parent `EngineSubsystem`, 1 function):
  - `GetLocalizedText` — exec thunk `0x144d1ff30` -> impl `0x144e92e00`.
- Native `BCS_UserSettingsSubsystem` (GameInstanceSubsystem, 18 functions)
  language/culture surface:
  | Function | Exec VA | Impl VA |
  | --- | --- | --- |
  | `GetCurrentLanguageIndex` | `0x144d34990` | `0x144dbdcd0` |
  | `SetLanguageByIndex` | `0x144d36bc0` | `0x144dc1ef0` |
  | `GetDefaultCulture` | `0x144d34b40` | `0x144dbddb0` |
  | `DeleteSavedLanguage` | `0x144d347f0` | `0x144dbd7d0` |
  | `SaveCurrentLanguageIfNotSaved` | `0x144d36600` | `0x144dc19c0` |
  | `NeedsFirstLanguageSelect` | `0x144d35a80` | `0x144dc0750` |
  | `OpenGameMenu` / `OpenSettingMenu` | `0x144d35ef0` / `0x144d36040` | `0x144dc0aa0` / `0x144dc0e80` |
  | `RunGameMenuScript` / `RunSettingMenuScript` | `0x144d36460` / `0x144d36530` | `0x144dc1330` / `0x144dc1620` |
  | `AddGameMenuBlock` / `RemoveGameMenuBlock` / `CanOpenGameMenu` | `0x144d34230` / `0x144d36290` / `0x144d34560` | `0x144dbcac0` / `0x144dc1250` / `0x144dbd420` |
  | `ApplySoundVolumes` / `ApplySavedSoundVolumes` / `GetSavedSoundVolumes` | `0x144d342e0` / `0x144d342c0` / `0x144d34fe0` | `0x144dbd280` / `0x144dbd220` / `0x144dbef50` |
  | `IsGameMenuOpen` / `IsSettingMenuOpen` | `0x144d358f0` / `0x144d35a30` | unresolved inline getters |
- `BCS_GameUserSettings` (parent `GameUserSettings`, 31 functions) includes
  text/settings functions: `GetTextRevealIntervalSeconds` exec `0x144d21970`
  -> impl `0x144db7e00`, `GetLookSensitivity` / `SetLookSensitivity`,
  `SetQualityIndex`, `SetFrameRateIndex`, `SetWindowModeIndex`,
  `SetBorderlessRenderResolution`, etc. (full table in JSON).
- Widget BP `WB_MainGame_DialogueText` reads text reveal interval via
  `GetTextRevealIntervalSeconds`-like call in its graph (`GetTextRevealIntervalSeconds`
  appears in `call_tags`), handles culture change (`OnChangedCulture`) and
  font change (`Change TextBlock Font`, `Get Culture Font`), and exposes
  `Goal String`, `Current String Count`, `Update Text Timer`,
  `CompleteTextReveal`, `Update Text`, `Out`, `Auto Out`, `On FinishRead`
  (graph offsets in kismet dump / `ui_blueprint_behavior.json`).
- **Widget format properties (CONFIRMED from cooked layout properties):**

  | Widget | Property | Value (table:key) |
  | --- | --- | --- |
  | `WB_TrickList` | `RequiredAlcoholFormat` | `DA_LocalizeTextData_UI:SYS_05BTN_MNU_051` |
  | `WB_TrickList` | `RequiredAlcoholLabel` | `DA_LocalizeTextData_UI:SYS_05BTN_ING_021` |
  | `WB_SoulTrickHelpDialog` | `RequiredAlcoholFormat` | `DA_LocalizeTextData_UI:SYS_05BTN_MNU_051` |
  | `WB_SoulTrickHelpDialog` | `RequiredAlcoholLabel` | `DA_LocalizeTextData_UI:SYS_05BTN_ING_021` |
  | `WB_SoulTrickResult` | `RequiredAlcoholFormat` | `DA_LocalizeTextData_UI:SYS_05BTN_MNU_051` |
  | `WB_SoulTrickResult` | `RequiredAlcoholLabel` | `DA_LocalizeTextData_UI:SYS_05BTN_ING_021` |
  | `WB_SearchLevelRoundBanner` | `LevelFormat` | `DA_LocalizeTextData_UI:SYS_05BTN_TURN_000` |
  | `WB_SearchLevelRoundBanner` | `RoundFormat` | `DA_LocalizeTextData_UI:SYS_05BTN_TURN_010` |

  `WB_SearchLevelRoundBanner` also carries literal-string `Text` bindings
  `TextBlock_Level` key `2241E96B4B9BA2373A49829A56D1F274` = `"Level {0}"` and
  `TextBlock_Round` key `1B83D6EA4AF10A9C1D3103BF4A1307E5` = `"Round {0}"`.
  These are the `{0}` format templates the native `BCS_LevelRoundBannerWidget`
  and trick widgets pass through `BCS_LocalizedTextSubsystem::GetLocalizedText`.
- Runtime-only string-table keys referenced from Blueprint bytecode: 35
  distinct keys in `analysis/rev/ui_blueprint_behavior.json` `text_keys`, each
  with `{package, function, offset}` references (e.g.
  `0BB4363546FB9AD37A0EE494BCE17DB3` in `WB_Coin.ExecuteUbergraph` @805,
  `0ECFB23548E6A9AF265DF18EDCE19CC0` in
  `WB_MainGame_DrinkDeckBonus.ExecuteUbergraph` @1694,
  `19CA362E47597335E71542A27BE86C91` in `WB_CommonDialogue` @581,
  `329DBDA24EFFB978F1DAADAC51F23AA6` in `GA_MainGameState_CoinFlip` @1634).
  These are GUID-style cooked string-table keys; resolving them to localized
  strings is a data-table lookup (not done in this task beyond the 35 captured
  refs). The two r13 runtime-only `SYS_05BTN_END_000` keys remain documented in
  r13.

---

## 7. Widget behavior handler inventory (for p53)

- **Graph handler tables** are embedded per package/function in
  `ui_blueprint_behavior.json` (`significant_handlers`, 97 entries with
  line/offset evidence) and raw pseudocode in
  `ui_kismet_allpackages.json` (205 packages / 1314 functions). Kinds captured:
  button `OnPressed/OnClicked/OnHovered/OnUnhovered` bound events
  (e.g. `WB_Title` 49 funcs, `WB_Choise` 34, `WB_MainGame_BeforeStart_V2` 16,
  `WB_PlayerAnimation` 16, `WB_GameOver` 15,
  `WB_PlayerController_MainGame` 27), construct/tick/overlay events, and
  animation Finished callbacks (`Finished_*` proxy delegates, e.g. `WB_Coin`
  `Finished_D4A8CBD64290F3620AFD11832018BAF0` / `Finished_F322A3BB4AEB9C62A68ECF8144F5921C`).
- **Native handler addresses** for visibility/show-hide/animation/timer/input
  behavior are in `ui_functions.json` (422 functions with resolved impls).
  Useful entry points:
  - Show/hide/dialog: `BCS_MenuRootWidget::OpenConfirmDialog` (`0x144e3b0a0`),
    `OpenChoiceDialog` (`0x144e3ae00`), `OpenDifficultySelect` (`0x144e3b2f0`),
    `OpenCreditsDialog` (`0x144e3b270`), `HandleChoiceDialogResult`
    (`0x144e39df0`); `BCS_DialogueTextWidget::HandleDialogueRequest`
    (`0x144d988d0`), `HandleDialogueVisibleChanged` (`0x144d98f60`);
    `BCS_InputGuideWidget::ShowGuide` (`0x144e4bd30`) / `HideGuide`
    (`0x144e4bb80`); `BCS_LevelRoundBannerWidget::ShowBanner` (`0x144e755c0`) /
    `HideBannerNow` (`0x144e752a0`); `BCS_ItemGetWidget::SetItemInfo`
    (`0x144d9ace0`) / `Confirm` (`0x144d9a880`);
    `BCS_GameMenuWidget::HandleOutAnimationFinished` (`0x144e60320`);
    `BCS_GrowthScreenWidget::NotifyGrowthFinished` (`0x144e65e80`);
    `BCS_ComicEventWidget::ShowChromaKeyImage` (`0x144d973e0`) /
    `ShowOverlayImage` (`0x144d97980`);
    `BCS_AutoSaveToastWidget::ShowToast` (`0x144e6a080`);
    `BCS_ChobiComicSkipSubsystem::RequestSkip` (`0x144d56180`).
  - Timer/anim-related BP helpers are UMG engine calls (`NewPlayAnimationProxyObject`,
    `PlayAnimation`, `StopAnimation`, `K2_SetTimerDelegate`,
    `K2_ClearAndInvalidateTimerHandle`, `K2_IsValidTimerHandle`, `Delay`,
    `DelayFrames`, `OpenSourceLatent`) recorded per function in the kismet dump;
    the UMG engine module itself is statically linked in the shipping exe and is
    not part of `analysis/gameplay/classes.json`, so engine-internal UMG
    function VAs are not in `ui_functions.json` (only game/UINav classes are).
  - UINav plugin: 34 classes / 423 functions in `ui_functions.json`
    (`UINavPCComponent` 67, `UINavWidget` 45,
    `UINavBlueprintFunctionLibrary` 22, `UINavComponent` 15, `UINavSlider` 14,
    ...), including `SetNavigationRuleExplicit` calls emitted by Blueprints and
    the focus/navigation runtime.
- Animation timeline data (77 animations in 33 packages, 183 tracks/sections,
  829 keyframes, 139 bindings) is in the x07 runtime bundle
  (`analysis/ui/runtime/ui_layouts_bundle.json`) and layout JSONs; r13/r06 use
  those extracted layouts. This task adds the structural facts (which widgets
  are bound, which proxy callbacks exist, default visibility, SetVisibility
  enum values).

---

## 8. r13 19-item unknown register cross-check

| # | r13 unknown item | Status after p44 | Evidence / remaining gap |
| ---: | --- | --- | --- |
| 1 | `nav.rules_not_serialized` | **RESOLVED** | `ui_nav_rules.json`: all 14 x07 navigation owners covered (3 packages); 22 configured directions, explicit 13 serialized + 5 runtime, Custom 4 / Wrap 4 / Stop 1; see §4. |
| 2 | `nav.focus_order_policy` | **PARTIAL** | Serialized/runtime edges now known; UINav fallback/focus traversal remains engine runtime semantics (`UINavPCComponent` 67 / `UINavWidget` 45 functions in JSON). r13's declaration-order fallback is still an approximation for unset directions; runtime trace or targeted UINav disassembly needed. |
| 3 | `layout.game_menu_quit_dialogue_incomplete` | **OPEN** | Layout still incomplete in cooked extraction (r13/r17/x07 agree); native `BCS_MenuRootWidget::OpenConfirmDialog` (`0x144d25c30`->`0x144e3b0a0`) + Title dialog calls show runtime confirm dialog generation (likely reused here); needs WB_GameMenu/BCS_GameMenuWidget analysis. |
| 4 | `flow.game_over_choice_runtime_created` | **RESOLVED** | `WB_GameOver.ExecuteUbergraph` @2771 `Create(self, WB_Choise_C, NoObject)`, @3275 `AddToPlayerScreen(0)`, @2385/@2423 hides `VerticalBox_67`/`SkipButton`, @3595 creates `WB_GameOver_StatusUp_C` rows. |
| 5 | `flow.game_menu_bindings_unresolved` | **OPEN** | `WB_GameMenu` (3 graph funcs) has no Create/dialog hits; native `BCS_GameMenuWidget::OpenTrickList` (`0x144d260e0`->`0x144e60d70`) and `BCS_GameMenuOpenButton::HandleOpenButtonClicked`/`OpenGameMenu` (`0x144d226f0`->`0x144e5dcd0`) recorded for follow-up; not reversed further here. |
| 6 | `flow.confirm_dialog_reuse` | **RESOLVED** | Native shared `BCS_MenuRootWidget::OpenConfirmDialog` (`0x144e3b0a0`) called by `WB_Title` with `WB_Setting_Confirm_C` and request ids `'NewGame'` @2428, `'Exit'` @6696, `'DeleteSaveData'` @6912 (message = `DeleteSaveConfirmMessage`), `'ChallengeNewGame'` @8669, all timeout 120; `OpenDifficultySelect(WB_DifficultySelect_C,120)` @2475; `OpenChoiceDialog(WB_ChoiseSimple_C, choices, 'ChallengeChoice',120)` @4695. |
| 7 | `flow.settings_option_domains` | **OPEN** | Not analyzed in this pass; native `BCS_SettingMenuWidget` (9 funcs), `BCS_SettingVolumeRow`, `BCS_SettingChoiceButton`, `BCS_ViewModel_Setting` (26 funcs) and `BCS_GameUserSettings` (31 funcs) VAs are in the manifest. |
| 8 | `flow.settings_confirm_apply_semantics` | **OPEN** | Same; `BCS_SettingConfirmDialog::SetMessage` (`0x144d28fa0`->`0x144e7b100`) and `BCS_SettingMenuWidget::RequestClose` (`0x144d270b0`->`0x144e7ac70`) recorded; no behavior reversed. |
| 9 | `flow.challenge_options_unresolved` | **PARTIAL** | `WB_Title` has challenge flow calls (`OpenChoiceDialog(WB_ChoiseSimple_C, ..., 'ChallengeChoice', 120)` @4695, `GetChallengeStartMapOptions`, `GetChallengeContinueLabel`, `StartChallengeNewGame`, `StartChallengeFromTitle`, `StartChallengeContinue`), `RefreshChallengeButton` gating (`IsChallengeUnlocked`/`IsChallengeNew`/`MarkChallengeSeen`), and `StartChallengeNewGame` path; actual option strings/arrays and resulting maps still need extraction from WB_Title functions. |
| 10 | `flow.social_urls_unresolved` | **RESOLVED** | 4 URLs in §5.1 (`alliance-arts.co.jp/redirect/whoyou_discord/`, `x.com/pukeygoddess`, `steamcommunity.com/app/4150720/discussions/`, `alliance-arts.co.jp/news-detail/2793/`), with offsets. |
| 11 | `flow.ending_trigger_unresolved` | **PARTIAL** | `WB_Ending_Kari` @15 RemoveFromParent, @45 `Create(WB_GameOver_C)`, @98 `AddToPlayerScreen(0)` confirms ending_kari -> GameOver; `GA_MainGameState_Ending`/`Ending_01` and `WB_Ending_Kari` are in the bytecode corpus (unanalyzed). Entry trigger to ending still open. |
| 12 | `flow.tips_entry_unresolved` | **OPEN** | Not analyzed; native `BCS_ChobiCommand_ShowTipsList::HandleCloseRequested` (`0x144ce3c40`->`0x144d8b5b0`), `BCS_TipsListWidget`/`BCS_TipsEntryButton` classes recorded; `WB_TipsList_Entry` (3 graph funcs) in corpus. |
| 13 | `flow.comic_skip_semantics` | **PARTIAL** | Native skip subsystem VAs recorded: `CanSkip` (`0x144d55d60`), `RequestSkip` (`0x144d56180`), `NotifyComicStarted` (`0x144d560c0`), `NotifyComicEnded` (`0x144d56080`), `IsSkipping` (exec `0x144ccf7b0`, inline unresolved), `BCS_SkipButton::HandleButtonClicked` (`0x144e59d40`) / `IsSkipAvailable` / `IsSkipPressed` / `IsFocusedByNavigation`; `WB_ComicEvent` (20 funcs) and `WB_ComicEvent.Update Display Image` visibility at @78/@226/@315. Exact two-step skip rule still needs disassembly/runtime confirmation. |
| 14 | `layout.native_rooted_overkill_bonus` | **CONFIRMED OPEN (by design)** | `WB_OverkillBonus` has 0 serialized widgets in e06/x07 layouts; native base `BCS_OverkillBonusWidget` is a **0-function** reflected class (empty shell in `classes.json`), matching r17's finding. No layout extraction bug; recovery needs runtime widget tree or native construction discovery. |
| 15 | `layout.runtime_text_overrides` | **PARTIAL** | 35 distinct runtime string-table keys captured with function/offset in `ui_blueprint_behavior.json` `text_keys`; e.g. keys listed in §6. Mapping each override onto screen controls remains for the UI renderer task; the two r13 runtime-only `SYS_05BTN_END_000` refs are unchanged. |
| 16 | `text.runtime_only_keys` | **PARTIAL** | Same 35 keys enumerated (GUID-style keys); plus static layout text keys already resolved by x07 (91 keys). Keys are captured but not yet resolved to localized strings in this task. |
| 17 | `flow.difficulty_default_selection` | **OPEN** | `BCS_DifficultySelectDialog::GetSelectedDifficulty` (`0x144cf82d0`->`0x144cf8346`) / `SelectDifficulty` (`0x144cfa360`->`0x144e5d900`) and `BCS_DifficultyCard` (`IsCardSelected`, `SetCardSelected` `0x144cfa600`->`0x144e5d0b0`) recorded; `WB_DifficultySelect` (2 graph funcs); default selection still policy. |
| 18 | `flow.modal_back_policy` | **PARTIAL** | Native `BCS_MenuRootWidget::HandleChoiceDialogResult` (`0x144e39df0`), `IsMenuInputLocked` (`0x144e3a570`), `SetMenuInputLocked` (`0x144e3bee0`), `HandleInputTypeChanged` (`0x144e39f80`) recorded; `WB_Setting_Confirm` (2 graph funcs) and `BP_PlayerController_MainGame` input handlers in corpus; exact Back/close semantics still need analysis. |
| 19 | `flow.level_screen_grouping_inferred` | **PARTIAL** | Native `BCS_LevelRoundBannerWidget` (ShowBanner `0x144e755c0`, GetLevelLabelText `0x144e75120`, HandleSearchEnded/HideBannerNow `0x144e752a0`) and cooked `WB_SearchLevelRoundBanner` (LevelFormat/RoundFormat, `"Level {0}"`/`"Round {0}"`, animations In/Out) identified; spawn/grouping call sites not found in 205-package BP bytecode (likely native/C++). r13 grouping remains inferred. |

Summary: 4 resolved (#1, #4, #6, #10), 8 partial (#2, #9, #11, #13, #15, #16, #18, #19),
7 still open (#3, #5, #7, #8, #12, #17, plus #14 which is a confirmed data
gap rather than an unknown). Note #14 counts as confirmed-open.

### x07 / r17 cross-check

- x07: 101 layout packages, 1028 widgets, 77 animations, 17 screen groups;
  14 navigation widgets previously `navigation_rules_extracted=0` — now
  resolved by §4 (all 14 owners matched; 13 with serialized dirs, 1 empty;
  plus 5 runtime overrides).
- r17: `WB_OverkillBonus` confirmed 0-widget layout (matches r17
  `bind_overkill` returning `runtime_bindable=false`); `WB_Choise/HandCheckButton`
  is an embedded `WB_MainGame_HandCheckButton_C` placeholder in layouts
  (r17 finding unaffected); `EndingCall` localization table lives separately
  from UI/System (r17 finding unaffected).

---

## 9. Open items, blockers, and next probes

1. **Native `BCS_DialogueTextWidget::HandleDialogueVisibleChanged`
   (impl `0x144d98f60`) and `WB_Coin.Start` branch control flow**: exact call
   that turns the Collapsed `WB_SearchMode` children visible needs confirmed
   disassembly/CFG or runtime capture. Next probe: disassemble
   `0x144d98f60` and `0x144d988d0` (curated) and dump `WB_Coin` raw bytecode
   jump table / run a PIE capture of search mode (toggle `WB_Coin`/dialogue
   text visibility).
2. **UINav fallback/focus order**: only explicit/runtime edges are cooked;
   default directional fallback and focus trapping live in `UINavWidget` /
   `UINavPCComponent`. Next probe: runtime trace of focus changes on Title,
   Settings, BeforeStart hand selection; or targeted disassembly of
   `UINavWidget`/`UINavPCComponent` functions marked in `ui_functions.json`.
3. **`WB_Coin` in `WB_SearchMode` default Collapsed** vs `BP_InteractObjectReward`/
   `Rabbit` calling `WB_Coin.Start()` directly: verify at runtime or from
   bytecode whether some native/other graph sets the child visible before
   `Start()`; current evidence records the cooked Collapsed default and the
   observed `Start` path. This is the main residual of p69 Q1.
4. **Native `C++`-spawned widgets with no BP bytecode references**
   (`WB_RewardAcceptDialogue`, `WB_ItemGet`, `WB_SoulResult`,
   `WB_SoulTrickResult`, `WB_SoulTrickHelpDialog`, `WB_SearchLevelRoundBanner`):
   likely spawned from native functions not present in the 205 BP packages or
   via blueprint-package bytecode outside the UI corpus; next probe: xref
   native string/class references in the exe for `BCS_*Widget` spawn calls or
   capture runtime widget tree.
5. **`WB_MainGame_Board_Drink` points switch constants**: pseudo does not
   print the `Temp_byte_Variable`/`Temp_byte_Variable_1` literal values; next
   probe: read the BP CDO local default bytes or runtime capture to confirm
   active/inactive visibility numeric values (likely Collapsed vs
   HitTestInvisible/Visible).
6. **r13 open items #3, #5, #7, #8, #12, #17** remain to be closed by
   dedicated native disassembly of the VAs listed in §8 (settings, game menu,
   tips, difficulty default, quit dialogue).
7. **p41 native vtable cross-reference** absent in this workspace
   (`ssh agent-28` timed out; files exist on agent-28 at
   `C:\dgps4-a28\repo\tools\rev` / `analysis\rev`, not yet on origin). Optional
   cross-check only; all function VAs in this dossier come from exe reflection
   and `.pdata`/function-table decoding, not vtables.

---

## 10. File/child notes for downstream integrators

- `ui_functions.json` is self-contained (no original binaries needed at read
  time): class table, function VAs, impl resolutions, summaries, curated
  disassemblies, validation list. It embeds `inputs` hashes (exe sha256,
  classes.json sha256) for provenance.
- `ui_blueprint_behavior.json` indexes all 205 bytecode packages; selected 82
  packages include `WB_Title`, `WB_SearchMode`, `WB_Coin`,
  `WB_MainGame_DrinkResult`, `WB_MainGame_Board*`, `WB_GameOver`,
  `WB_Ending_Kari`, `WB_MainGame_DialogueText`, `WB_InteractInputButton`,
  `WB_ItemGet`, `BP_Player_Search`, `GA_SearchMode_Player_*`,
  `BP_InteractObjectReward`, `BP_InteractObject_Rabbit`,
  `BP_PlayerController_Boot`, `BP_PlayerController_MainGame`, and all
  `GA_MainGameState_*` flow abilities.
- `ui_nav_rules.json` includes `explicit_edges` (all 18), `rules` (14 owners),
  `runtime_overrides` (5 with raw lines), `package_summary`, `diagnostics`,
  and reproduction commands. No clean-room guesses are stored as rules; unset
  directions are explicitly listed.
- This dossier supersedes no r13 code; it supplies data for r13/r06/r17
  owners to replace clean-room navigation/focus policy and to bind native
  dialog/menu calls. Report: `reports/tasks/p44.md`.
