# H07 — G11 front-end wiring audit after G05/G06 merge

**Unit:** H07 (follow-up; NOT a G package, NOT part of the v1.2 20-unit / F ledger)
**Owner:** agent-7 (G11 owner)
**Canonical base:** main `ccb606a` (G01–G14 merged except G03); workspace `Sources/` was refreshed to `ccb606a` before this audit (`native/Sources` is the untouched snapshot, `Sources/` is the working copy).
**Status:** **COMPLETE (source audit + minimal in-scope back-swipe wiring)**. Only `Sources/FrontEnd.swift` (+13 / −0) and `Sources/SettingsUI.swift` (+13 / −0) were edited; all other files are byte-identical to `native/Sources` (`g11_cmp.py`). Tree-sitter Swift parse: 0 errors on all 49 files.
**Compile / simulator / device verification:** **PENDING MAC** — this host is Windows RDP with no Xcode, `xcrun`, Swift toolchain or simulator. Static checks only.

---

## 1. Scope & rules honoured

| Allowed to edit | Edited? | Delta |
|---|---|---|
| `Sources/FrontEnd.swift` | yes (navigation/back wiring only) | +13 / −0 lines (1,189 → 1,202) |
| `Sources/SettingsUI.swift` | yes (navigation/back wiring only) | +13 / −0 lines (662 → 675) |
| `Sources/Flow.swift`, `EndingScene.swift`, `CreditsScene.swift`, `ChoiceUI.swift`, `WBView.swift`, G06 UI files | **read-only** — no edits | 0 |

- No `.agent/queue.json`, `.agent/current-task.json`, task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`), no GitHub/push/upload, no secrets.
- `native/` untouched.
- All widget trees were checked against the actual `Resources/wb/*.json` (99 screens, 655 unique node names) rather than assumed names.

---

## 2. Fixes applied (in scope)

### 2.1 `Sources/FrontEnd.swift` — difficulty modal back path (UDGDifficulty / UDGTutorial OnBack)

**Why:** `openDifficulty()` built the `WB_DifficultySelect` tree and wired `YesButton`/`NoButton`/cards/HelpButtons, but never assigned `tree.onBackSwipe`. The original routes Back/Escape to the top screen: `UDGTutorial::OnBack()` (`DGMenus.cpp:224`, fade out, ignored while `Age < .2 || Out >= 0`) when the help tutorial is open, otherwise `UDGDifficulty::OnBack()` (`DGMenus.cpp:476`, `CancelSelected` + close = port `noPressed()`). Without this, the settings/difficulty/confirm trees were inconsistent with `presentConfirm` (which already assigns `onBackSwipe`, `FrontEnd.swift:544`).

| New line | Change |
|---|---|
| `FrontEnd.swift:342` | `private var helpCtl: TutorialDialogController?` on `DifficultyController` (tracks the open help tutorial) |
| `FrontEnd.swift:444` | `self.helpCtl = nil` inside the tutorial `onBack` closure (focus-restore path unchanged) |
| `FrontEnd.swift:448` | `helpCtl = ctl` after creating the tutorial controller in `helpPressed(_:)` |
| `FrontEnd.swift:458–464` | new `func backPressed()`: `guard !closed`; if `helpCtl != nil` → `h.pressOk()` (UDGTutorial::OnBack), else `noPressed()` (UDGDifficulty::OnBack) |
| `FrontEnd.swift:469` | `helpCtl = nil` in `close(restoreFocus:)` |
| `FrontEnd.swift:1189` | `tree.onBackSwipe = { [weak ctl] in ctl?.backPressed() }` in `openDifficulty()` |

```swift
// FrontEnd.swift:458-464
/// Back / Escape while top of stack: UDGTutorial::OnBack (fade out) when a tutorial is open
/// (DGMenus.cpp:224), else UDGDifficulty::OnBack (CancelSelected + Close, DGMenus.cpp:476).
func backPressed() {
    guard !closed else { return }
    if let h = helpCtl { h.pressOk(); return }
    noPressed()
}
```

`pressOk()` already mirrors `UDGTutorial::OnBack` (`guard !done, out < 0, age >= 0.2`; `FrontEnd.swift:316–319`). `noPressed()` plays `CancelSelected` and `close(restoreFocus: true)` (`FrontEnd.swift:427–430`). Double-callback is impossible: `close()` is guarded by `closed`; `pressOk()` is guarded by `out < 0`/`done`.

### 2.2 `Sources/SettingsUI.swift` — settings / option-list / confirm back path (UDGSettingMenu / UDGOptionList / UDGConfirm OnBack)

**Why:** the G06 `presentConfirm` (`FrontEnd.swift:544`) assigns `onBackSwipe` → No, but the three settings-owned dialogs did not:
- `WB_Setting` tree had `BackButton` only; original `UDGSettingMenu::OnBack` (`DGMenus.cpp:313–319`) is the same function (`!Dirty() → Shut()`, else `Confirm(SYS_05BTN_SET_060)` → Yes applies+saves, then `Shut()`).
- `WB_Setting_OptionList` tree had `onBackgroundTap` → CancelSelected + close (`SettingsUI.swift:304–307`); original `UDGOptionList::OnBack` (`DGMenus.cpp:354`) is identical.
- `WB_Setting_Confirm` (`SettingsUI.swift:404–433`) wired Yes/No but not `onBackSwipe`; original `UDGConfirm::OnBack() { Give(false); }` (`DGMenus.h:31`) → `Answer(false)` → `Shut()` discards pending changes and closes (`DGMenus.cpp:318`), i.e. identical to NoButton.

| New line | Change |
|---|---|
| `SettingsUI.swift:154–155` | `tree.onBackSwipe = { [weak self] in self?.back() }` in `bindTabsAndFooter()` (after `BackButton` at 153). `back()` (391–402) already handles option-list-first, dirty→confirm, clean→close |
| `SettingsUI.swift:308–312` | `list.onBackSwipe` = CancelSelected + `closeOptionList()` (same as the existing `onBackgroundTap`) |
| `SettingsUI.swift:422–427` | `dlg.onBackSwipe` in `showConfirm()` = `closeConfirm(); close()` (same as NoButton at 417–421, discards pending) |

No single-shot regression: `closeConfirm()` removes the dialog and nils `confirmTree`; `close()` is guarded by `didClose` (`SettingsUI.swift:441`). `applyPending()` runs only on the Yes path (`411–416`).

### 2.3 Shared dependency: `WBView.onBackSwipe` is never invoked (out-of-scope patch, see §6.1)

All `onBackSwipe` assignments in the port (`FrontEnd.swift:544`, `FrontEnd.swift:1189`, `SettingsUI.swift:155,309,423`, `HelpUI.swift:76`, `MatchUI.swift:886,923,977`, `RewardAcceptUI.swift:49`, `SearchHudUI.swift:41`, `SoulResultUI.swift:162`, `TipsUI.swift:71,176`) are **inert on current main** because `WBTreeView.onBackSwipe` is declared at `WBView.swift:1098` but no code path ever calls it. `touchesBegan/Moved/Ended/Cancelled` (`WBView.swift:1449–1522`) handle buttons, sliders and background taps only; there is no edge-pan gesture recognizer, no `pressesBegan`, and no `UIKeyCommand` anywhere in `Sources/`. The original dispatches Back/Escape via `DGUI::HandleKey` → `S->OnBack()` (`DGUI.cpp:254,274`).

`WBView.swift` is read-only for H07, so the exact patch is reported in §6.1 rather than applied. The two in-scope edits above are the front-end halves of that path and are correct per the reference; they become live as soon as the WBView patch (or an equivalent trigger) lands.

---

## 3. Wiring matrix (`widget → handler → file:line`)

Line numbers are post-edit (`Sources/FrontEnd.swift` 1,202 lines, `Sources/SettingsUI.swift` 675 lines). "✔" = static evidence matches reference; all runtime behavior is **PENDING MAC**.

### 3.1 Title — `WB_Title` (`Resources/wb/WB_Title.json`, 11 clickable widgets)

Entry: `Flow.swift:200` (`showTitle()` for debug/self-test launches) or `bootFinish` (`FrontEnd.swift:749–760`); `StageVC.showTitle()` at `FrontEnd.swift:793–850`.

| Widget (WB tree) | State / visibility | Handler | file:line | Reference check |
|---|---|---|---|---|
| `Button_NewGame` | visible | `titleNewGamePressed()` | `FrontEnd.swift:838` → `860–867` | `DGMenus.cpp:158`: `HasSave ? Confirm(UI, SYS_05BTN_TTL_080, Difficulty) : Difficulty`; port `863` `presentConfirm(uiT("SYS_05BTN_TTL_080"), onYes: openDifficulty, onNo: {})` |
| `Button_Continue` | enabled iff `progress_has_save()`; disabled tint | `titleContinuePressed()` | `839` → `870–874` | `DGMenus.cpp:152,159`: disabled without save; `bChallenge=false; StartGame(false)`. Port `816` `setEnabled`, `872–873` sets `bChallenge=false` + `startTitleGame(bNew:false, challenge:false)` |
| `Button_Challenge` (inside `Overlay_Challenge`) | shown iff `dgProgress.challengeUnlocked` | `titleChallengePressed()` | `840` → `878–895` | `DGMenus.cpp:150,162–175`: seen flag + save + hide badge; `Wins < 0` → `bChallenge=true; StartGame(false)`; else `WB_ChoiseSimple` |
| `Button_Setting` | visible | `titleSettingsPressed()` | `841` → `965–980` | `DGMenus.cpp:178`: `Open(WB_Setting,120)` + `TitleRemark(CS_Title_Settings)`; `openSettings()` then `onClose = titleSettingsClosed` (`969`, `982–990` refreshes texts + language logo) |
| `Button_Credits` | visible | `titleCreditsPressed()` | `842` → `993–1000` | `DGMenus.cpp:179`: `Open(WB_Credits,120)` → `CreditsController.shared.presentCredits(on: stage)` (`CreditsScene.swift:289`) |
| `Button_Discord` | visible | `openExternal("https://alliance-arts.co.jp/redirect/whoyou_discord/")` | `843` → `852–857` | `DGMenus.cpp:180` URL identical |
| `Button_Twitter` | visible | `openExternal("https://x.com/pukeygoddess")` | `844` → `852–857` | `DGMenus.cpp:181` URL identical |
| `Button_Exit` | visible | `titleExitPressed()` | `845` → `1004–1007` → `startTitleExit()` `1009–1054` | `DGMenus.cpp:182–189`: Confirm `SYS_05BTN_TTL_090`; Yes: lock, `FadeInV2` reverse ×1.5, `StopBGM(3)`, frame `FadeOut`, `TitleLine(CS_Title_Exit → QuitGame)`; port shows `WB_GameMenu_QuitDialogue` + `SYS_EXIT_*` then `exit(0)` after 0.15 s (`1040`; disclosed iOS QuitGame stand-in) |
| `Button_Issue` | hidden (`Overlay_Issue`) | no-op | `846`, hidden `804` | `DGMenus.cpp:150`: `Show("Overlay_Issue", false)` |
| `Button_StreamGuide` | hidden (`Box_StreamGuide`) | no-op | `847`, hidden `805` | `DGMenus.cpp:150`: `Show("Box_StreamGuide", false)` |
| `Button_DeleteSaveGame` | hidden, unwired | — | hidden `806` | `DGMenus.cpp:150`: `Show("Button_DeleteSaveGame", false)` (no handler in original either) |

Other title nodes: `ChallengeNewBadge` collapsed unless `unlocked && !seen` (`FrontEnd.swift:812`); `ChoiceDialogDim` collapsed until asking (`833`); `WB_MainGame_DialogueText` prepared by `TitleDialogue.ready` (`828–832`); `tree.onBackgroundTap → titleDialogue?.tap()` (`834`); `FadeInV2` + `bgm010` (`848–849`).

**Title challenge choice — `WB_ChoiseSimple`** (`WB_ChoiseSimple.json`: only `ChoicePanel`, buttons are dynamic `WB_ChoiseSimpleButton` → `NavButton`/`NavText`):

| Widget | Handler | file:line | Reference |
|---|---|---|---|
| dynamic `ChoiceSimple_0` (`NavButton`) | `challengeChoicePressed(0)` → close, `DoorBell`, `bChallenge=true`, `startTitleGame(bNew:false, challenge:true)` | `919` → `940–963` | `DGMenus.cpp:168–173`: `Close(C); SE(DoorBell); bChallenge=true; StartGame(false)` |
| dynamic `ChoiceSimple_1` (`NavButton`) | `challengeChoicePressed(1)` → close, `presentConfirm(SYS_05BTN_TTL_081)`: Yes resets `dgProgress.runChallenge`, saves, `bChallenge=true`, `startTitleGame(false, challenge:true)`; No hides dim + focuses `Button_Challenge` | `919` → `948–960` | `DGMenus.cpp:173`: `Confirm(UI, SYS_05BTN_TTL_081, [b]{ if (b) { RunChallenge.Reset(); bChallenge=true; StartGame(false); } })` |
| choice panel back | **no `onBackSwipe`** | — | `U->Open(WB_ChoiseSimple)` is a plain `UDGScreen`; `UDGScreen::OnBack()` default is empty (`DGScreen.h:116`). No fix needed |
| labels / sounds | `SYS_05BTN_TTL_010 + " " + SYS_05BTN_TURN_010(wins+1)` / `SYS_05BTN_TTL_000`; `soundClick=ClickButton_Important`, `soundFocus=FocusButton`; focus `ChoiceSimple_0` | `901–925` | `DGMenus.cpp:166–171` |

**Title exit overlay — `WB_GameMenu_QuitDialogue`** (`WB_GameMenu_QuitDialogue.json`: 0 clickable widgets): added in `startTitleExit` (`1013–1027`), hosts `WB_MainGame_DialogueText` (`1045`), auto dialogue `SYS_EXIT_000/010/020` (`1047–1053`).

### 3.2 Language select — `WB_LanguageSelect` (`LanguageSelect`: 2 static clickable + dynamic `Lang_<i>`)

| Widget | Handler | file:line | Reference |
|---|---|---|---|
| `DecideButton` | `languageDecide()` → `showBoot()` | `603` → `638–647` | `DGMenus.cpp:109–112` |
| dynamic `Lang_<i>` (`WB_Setting_ChoiceButtonLang` → `NavButton`) | `languagePicked(i)` (marks selected + refreshes texts) | created `583–600`, `onPress` `594` → `626–636` | `DGMenus.cpp:103–106` (`FillLanguages` + `Chosen/SetLanguage/Mark/RefreshTexts`) |
| `markLanguage` visuals | `SelectedImage` visibility/opacity per chosen index | `609–624` | `Pick()` `DGMenus.cpp:80–82` |

Startup routing: `Flow.swift:201–205` — empty stored language → `showLanguageSelect()`, else `showBoot()`. Boot → Title via `bootFinish()` (`FrontEnd.swift:749–760`).

### 3.3 Boot — `WB_Boot` (1 clickable widget: `SkipButton`; `Start`/`Attention`/`Fam`/`AA_logo` are images/animations)

| Widget | Handler | file:line | Reference |
|---|---|---|---|
| `SkipButton` | `bootFinish()` (hidden until `bootLogo` phase 1) | `691`; visibility `688`, `725`; relabel `SYS_05BTN_EVT_000` `726–728` | `DGMenus.cpp:42–77` `UDGBoot` |
| background tap | `bootKey()` (age ≥ 0.15; phase 0 → `bootLogo()`, phase 1 → `bootFinish()`) | `690` → `702–711` | `UDGBoot::OnKey` |
| `Start` animation done | `bootLogo()` | `697` → `715–746` | `UDGBoot::Logo` |
| OP movie end / missing asset | `bootFinish()` | `739–744` | `Logo/T_PRERENDER_OP_{JP,SC,EN}` **PENDING ASSET** (logged, falls through to Title) |

### 3.4 Difficulty modal — `WB_DifficultySelect` + components `WB_Coin` / `WB_GameOver_Gauge` / `WB_TutorialDialog`

Entry: `openDifficulty()` `FrontEnd.swift:1174–1200` (called from `titleNewGamePressed` confirm Yes `863`, or `Flow.swift:216` `DG_SCREEN=difficulty`). `DifficultyController` `336–483`.

| Widget | Handler | file:line | Reference |
|---|---|---|---|
| `Card_Normal` (→ `WB_DifficultyCard/NavButton`) | `cardPressed(0)` → `choose(0)` | `1185` → `371–374`, `378–386` | `DGMenus.cpp:458–474` `Choose(D)`: `Image_Check` visibility, gauge + stats |
| `Card_Hard` | `cardPressed(1)` | `1186` | same |
| `YesButton` | `yesPressed()` → `close(restoreFocus:false)`, `pendingNewDifficulty/runPrepared`, `native_new_game(d)`, `startTitleGame(bNew:true, challenge:false)` | `1187` → `412–424` | `DGMenus.cpp:157` `Picked` → `UDGUI::NewGame(N); StartGame(true)` |
| `NoButton` | `noPressed()` → `CancelSelected` + `close(restoreFocus:true)` | `1188` → `427–430` | `UDGDifficulty::OnBack` `DGMenus.cpp:476`; returns focus to `Button_Continue`/`Button_NewGame` (`476–479`) |
| `WB_Coin/HelpButton` | `helpPressed("HELP_030")` | `1192` → `434–456` | `DGMenus.cpp:212–224` tutorial |
| `WB_GameOver_Gauge/HelpButton` | `helpPressed("HELP_060")` | `1195` | same |
| dynamic `WB_TutorialDialog/OkButton` | `TutorialDialogController.pressOk()` | `449–451` → `316–319` | `UDGTutorial::Ready` `DGMenus.cpp:216` `OnClick(OkButton, OnBack)` |
| back / Escape | `tree.onBackSwipe → backPressed()`: tutorial open → `pressOk()`, else `noPressed()` | **`1189` → `460–464`** (H07 fix) | `DGMenus.cpp:224` + `476` |
| non-clickable stat rows | `Text_AlcoholMax`, `Text_LP`, `Text_InitialHandCount`, `Text_HandLimit`, `Text_CurrentXP/NextXP/CurrentLevel/MaxLevel`, `ProgressBar` | `397–408` | `DGMenus.cpp:468–474` (note: these are under `Row_*` wrappers in `WB_DifficultySelect.json`, not inside `WB_GameOver_Gauge`; `tree.setText` finds them tree-wide) |

Modal isolation: `title.tickPaused = true` on open (`1179`), cleared in `close` (`475`); `tree.modalScope = scope` while a tutorial is open (`452`) so background hits cannot reach cards (`WBView.swift:1411–1425`).

### 3.5 Settings — `WB_Setting` (8 static clickable + dynamic rows/buttons)

Entry: `StageVC.openSettings()` (`SettingsUI.swift:625–631`), from `titleSettingsPressed` (`FrontEnd.swift:967`) or match game menu `SettingButton` → `bv.onOpenSettings` (`Flow.swift:1479`, `MatchUI.swift:853–861`). `SettingsController` `SettingsUI.swift:15–453`.

| Widget | Handler | file:line | Reference |
|---|---|---|---|
| `TabBasic` / `TabSound` / `TabLanguage` (`SectionButton`, `soundClick=SwitchTab`) | `setTab(i)` | `143–150` → `233–246` | `DGMenus.cpp:283–284, 290–297` |
| `DefaultButton` | `resetDefaults()` (tab-scoped; language tab → `"en"`) | `151` → `360–372` | `DGMenus.cpp:285, 306–312` |
| `DecideButton` (enabled iff dirty) | `decide()` → `applyPending()` (`Settings.apply` + `save` + `reloadVolumes` + refresh texts) | `152` → `386–389`, `374–384`; enable `228` | `DGMenus.cpp:286, 298–303` |
| `BackButton` | `back()`: option list open → CancelSelected + close list; dirty → `showConfirm()`; clean → `close()` | `153` → `391–402` | `DGMenus.cpp:287, 313–319` |
| `tree` back-swipe | `back()` | **`155`** (H07 fix) | `UDGSettingMenu::OnBack` |
| `Row_*/NavButton` (option rows, `WB_Setting_OptionRow`) | `showOptionList(for:rowView:)` | `89–103` → `250–315` | `DGMenus.cpp:242–253, 326–330` |
| `Row_WindowMode`, `Row_KeyboardLayout` | hidden on phone (`hiddenOnPhone`) | `91–94` | `DGMenus.cpp:279` (no windowed mode on phone) |
| `Row_*/LeftArrowButton`, `RightArrowButton` (`soundClick=MoveSlider`) | `stepVolume(item, ±1)` | `113–118` → `332–349` | `DGMenus.cpp:254–274` |
| `Row_*/NavButton` on volume rows | empty `onPress`, `soundClick=FocusButton` | `108–112` | `DGMenus.cpp:257` |
| `Row_*/Slider` | `onSliderChange` → `handleSlider` → `setVolume` (step-quantised) | `65` → `344–351` → `337–358` | `DGMenus.cpp:267, 273` |
| dynamic `LanguageButtonPanel/Lang_<i>` (`WB_Setting_ChoiceButtonLang/NavButton`) | `pickLanguage(i)` (pending only until Decide/Yes) | `125–140` → `209–212` | `DGMenus.cpp:282` (`FillLanguages`, sets `Lang` + `Changed`) |
| `WB_Setting_OptionList` dynamic `Item_<i>` (`WB_Setting_ChoiceButton/NavButton`) | `pickOption(s, i)` | `258–275` → `322–330` | `DGMenus.cpp:331–343` |
| `WB_Setting_OptionList` background tap | CancelSelected + `closeOptionList()` | `304–307` | `DGMenus.cpp:354` |
| `WB_Setting_OptionList` back-swipe | same | **`309–312`** (H07 fix) | `DGMenus.cpp:354` |
| `WB_Setting_Confirm` `YesButton` | `closeConfirm(); applyPending(); close()` | `411–416` | `DGMenus.cpp:318` `if (b) { ApplySettings; SaveSettings; } Shut()` |
| `WB_Setting_Confirm` `NoButton` | `closeConfirm(); close()` (discard) | `417–421` | `DGMenus.cpp:318` |
| `WB_Setting_Confirm` back-swipe | same as No | **`423–427`** (H07 fix) | `DGMenus.h:31` `OnBack → Give(false)` |
| confirm open cue | `Opendialog` SE + `FadeIn` anim | `431–432` | `DGMenus.cpp:208` |
| close cue / owner cleanup | `close()`: `didClose` guard, `CancelSelected`, remove tree, nil `stageVC.settings`, call `onClose` only if owner | `440–453` | `DGMenus.cpp:316` `Shut()` |

Settings return-to-title: `titleSettingsPressed` sets `c.onClose = titleSettingsClosed` (`FrontEnd.swift:969`); `titleSettingsClosed` (`982–990`) cancels the title remark, refreshes texts, relayouts and updates the title language logo. `Flow.clearStage()` nils `settings?.onClose` and `settings` (`Flow.swift:397, 415`).

### 3.6 Gallery / comics / CG / credits / endings

| Screen / entry | Clickable / interactive widget | Handler | file:line | Notes |
|---|---|---|---|---|
| `WB_ComicEvent` (`WB_ComicEvent.json`: `SkipButton` only; `SkipConfirmDim` is a dim image) | `SkipButton` (hit-tested, **not** a WB `onClick`) | `TouchCatcher.onTap` → `skipHitRect(host.tree).contains(p)` → `confirmSkip()` | `Flow.swift:600–616`, `676–686`, `680–681`; inline variants `Flow.swift:761`, `1280` | `skipHitRect` uses `SkipButton`'s stage rect inset −24 (or fallback `(1480,810,380,150)`); `presentComic(showSkip:false)` hides the button (`Flow.swift:661`) but no caller currently passes `showSkip:false` (latent, §6.3) |
| `WB_Setting_Confirm` opened from comic skip | `YesButton` / `NoButton` / back-swipe | `confirmSkip()` → `presentConfirm(msg SYS_CONTINUE_EVE_SKIP_NORMAL, onYes: dim off + cancel runner + `startMatch()`, onNo: dim off + `runner?.resume()`)` | `Flow.swift:621–635`; `FrontEnd.swift:532–549` | Matches `DGScript.cpp:429`; full-stage dialog swallows touches so a second Skip tap cannot stack a second dialog (`WBView.swift:1449–1485`, dlg added on top at `FrontEnd.swift:528`) |
| `WB_ComicEvent` `SkipConfirmDim` | visibility 3 while confirm open, 1 on answer | `confirmSkip` / callbacks | `Flow.swift:623, 628, 632` | `WB_ComicEvent.json` `SkipConfirmDim` Visibility=1 default; `makeComicTree` hides it (`Flow.swift:604–606`) |
| `showFullCG` (`CS_EVENT_000_01` full-bleed CG) | same `WB_ComicEvent` skip hit rect via `wireComic` | `showFullCG()` → `wireComic(host, runner: dr)` | `Flow.swift:1401–1453` (`wireComic` `1441`; catcher `1420–1421`) | Uses `makeComicTree()` (`1412`), `FadeIn` is not played here; `SkipButton` visible; on finish black fade + `startMatch()` (`1426–1437`). Reachable via `DG_SCREEN=fullcg` (`Flow.swift:231`) and script path |
| `WB_ComicEvent` dialogue advance | tap anywhere outside skip rect | `host.catcher.onTap` → `runner?.tap()` | `Flow.swift:682–684` | `fadeOutComic` plays `FadeOut` + 0.32 s fade (`688–694`) |
| `WB_Credits` (`WB_Credits.json`: `BackButton`, `ScrollUpButton`, `ScrollDownButton`, `ScrollBar`; **no** `SkipButton` node in shipped tree) | `BackButton` | `onBack()`: non-staff-roll → `CancelSelected` + teardown; staff roll → `CancelSelected` + `finishStaffRoll()` | `CreditsScene.swift:331` → `434–444` | `DGMenus.cpp:410` `UDGCredits::OnBack`; `presentCredits` from title (`CreditsScene.swift:289`) |
| | `ScrollUpButton` / `ScrollDownButton` | `scroll(by: ∓200)` (`wait = 2`) | `CreditsScene.swift:333–334` → `415–423` | `DGMenus.cpp:398` |
| | `ScrollBar` (slider) | `sliderChanged(v)` → `pos = (1−v)·M; wait = 2` | `CreditsScene.swift:336` → `425–432` | `DGMenus.cpp:399–401` |
| | `SkipButton` (only staff-roll mode, attached `WB_Common_SkipButton` component) | `onBack()` | `CreditsScene.swift:338–354` | `UDGStaffRoll::Ready` `DGMenus.cpp:416`; not present on title credits (matches `WB_Credits.json`) |
| | back-swipe | **not wired** (out of scope, §6.2) | — | `UDGCredits::OnBack` is `DGMenus.cpp:410` |
| `WB_Ending` (`WB_Ending.json`: 0 clickable widgets) | background tap | `EndingDirector.showEnding` sets `tree.onBackgroundTap → ov?.handleBackgroundTap()` | `EndingScene.swift:374` → `200` | `EndingDirector` `314–450`; overlay tap forwarded to `onTapAfterNext` |
| `WB_Ending_Kari` | — | unreferenced | — | asset exists in `Resources/wb/` but no Swift or other WB JSON references it; ending layout uses `WB_Ending` + `EndingCatalog` |
| `EndingGalleryStore` | no UI | write-only viewed flags: `markViewed(spec.id)` at `EndingScene.swift:379`; `clear()` from `Rules.swift:538` (`progress_load` reset) and `552` (`progress_clear`) | `EndingScene.swift:107–136` | No gallery screen exists in the reference build (§5) |
| `progressionHasEnding` / `progressionUnlockedEndings` | no UI caller | `Progression.swift:133, 135` | — | `progressionUnlockedEndings()` has no callers in `Sources/`; `progressionAchieveEnding` (`Progression.swift:120`) is called by `EndingDirector.achieveEnding` (`EndingScene.swift:322–329`) |
| `WB_GameMenu_QuitDialogue` | 0 clickable | — | — | title exit overlay only |
| `ChoiceUI.G06ChoiceSimpleController` | debug-only | `Flow.swift:281–283` (`DG_SCREEN=choicesimple`) | `ChoiceUI.swift:13–128` | Title challenge uses the inline `FrontEnd.showChallengeChoice` path, not this controller (matches G11 design) |

### 3.7 Debug / self-test entry points (G06 hooks on current main)

| Hook | Entry | file:line |
|---|---|---|
| `DG_SCREEN=titleconfirm` | `presentConfirm(uiT("SYS_05BTN_TTL_080"), onYes: log answer=1, onNo: log answer=0)` | `Flow.swift:294–297` |
| `DG_SCREEN=challenge` | `titleChallengePressed()` (title already shown by `debugTitle`, `Flow.swift:198–200`) | `Flow.swift:298–299` |
| `DG_SCREEN=settings` + `DG_STEP` | `openSettings()` + `settingsDebugStep(step)` (`step 6` runs `runUITest`) | `Flow.swift:247–249`; `SettingsUI.swift:641–674`, `runUITest` `457–622` |
| `DG_SCREEN=difficulty`, `boot`, `language`, `comic0/1/080/095/100`, `fullcg`, `ending` | `openDifficulty` / `showBoot` / `showLanguageSelect` / `showComic*` / `showFullCG` / `presentEvent("CS_Battle_GameOver")` | `Flow.swift:216–238` |
| `DG_V12SETTEST` | `v12_settings_selftest()` | `Flow.swift:207` |
| `DG_V12SELFTEST` | `v12_rules_selftest()` | `Flow.swift:206` |

---

## 4. Confirm dialog behavior audit (`presentConfirm`, `FrontEnd.swift:519–551`)

Mechanics (post-edit lines):
- `519–525`: guard `WBStore.shared.component("WB_Setting_Confirm")`; missing → log `FE: WB_Setting_Confirm component missing` and call `onNo()` once, return nil (no crash, no dead callers).
- `526–530`: full-stage `WBTreeView(component:)` added to `stage`, `MessageText` set, `Opendialog` SE (`529`), `FadeIn` anim (`530`).
- `531–549`: local `var answered = false`; `YesButton` (`532–537`) and `NoButton` (`538–543`) both `guard !answered`, set `answered = true`, remove the dialog synchronously, then call `onYes()` / `onNo()`; `onBackSwipe` (`544–549`) does the same and calls `onNo()`.
- No `onBackgroundTap` is assigned. `WB_Setting_Confirm.json` contains only `Dim`, `DialogBox`, `MessageText`, `YesButton`, `NoButton` (both `WB_TutorialDialogButton`), so a tap outside the box hits no button and does nothing (matches `UDGConfirm::Ready`, `DGMenus.cpp:206–211`). The full-stage dialog view is on top of the stage and receives all touches, so there is **no click-through** to title buttons, comic skip catcher, or match HUD underneath.

Callers:

| # | Call site | Message | `onYes` | `onNo` | Reference | Double-callback / dead-button verdict |
|---|---|---|---|---|---|---|
| 1 | `FrontEnd.swift:863` `titleNewGamePressed` (only when `progress_has_save()`) | `SYS_05BTN_TTL_080` | `openDifficulty()` | `{}` | `DGMenus.cpp:158` | Single-shot OK; No = no-op (same as original `if (b) Difficulty()`). Yes opens difficulty modal; guard `diffVC == nil` in `openDifficulty` (`1175`) |
| 2 | `FrontEnd.swift:948–959` `challengeChoicePressed(1)` (restart challenge) | `SYS_05BTN_TTL_081` | clear `dgProgress.runChallenge`, `progress_save()`, `bChallenge=true`, `startTitleGame(bNew:false, challenge:true)` | `titleAsking=false`, `ChoiceDialogDim` → 1, focus `Button_Challenge` | `DGMenus.cpp:173` | Single-shot OK; choice was already closed before confirm (`941`), No restores dim/focus (original `Asking` already closed, `Tick1` hides dim) |
| 3 | `FrontEnd.swift:1006` `titleExitPressed` | `SYS_05BTN_TTL_090` | `startTitleExit()` | `{}` | `DGMenus.cpp:182` | Single-shot OK; `startTitleExit` guarded by `titleLocked` (`1010`) |
| 4 | `Flow.swift:294–297` `DG_SCREEN=titleconfirm` (debug) | `SYS_05BTN_TTL_080` | log `answer=1` | log `answer=0` | G06 debug hook | Single-shot OK; logs only |
| 5 | `Flow.swift:621–635` `confirmSkip` (comic `SkipButton`) | `SYS_CONTINUE_EVE_SKIP_NORMAL` (fallback `SYS_CONTINUE_EVE_SKIP`) | `SkipConfirmDim` → 1, `runner?.cancel()`, `startMatch()` | `SkipConfirmDim` → 1, `runner?.resume()` | `DGScript.cpp:429` | Single-shot OK; `runner` is paused on open (`622`); returning `dlg` is not stored but retained by `stage.addSubview` (`528`) until removed in the handler; full-stage dialog blocks a second skip tap, so two dialogs cannot stack |

**Dead-button / back-swipe finding:** the only dead path on current main is `dlg.onBackSwipe` (`FrontEnd.swift:544`) — correctly wired to No (original `UDGConfirm::OnBack() { Give(false); }`, `DGMenus.h:31`) but never invoked because `WBView.swift` has no dispatcher (§6.1). Settings confirm now has the same wiring (`SettingsUI.swift:423–427`). No caller has a double-callback path: each dialog's `answered` flag is per-instance and the dialog is removed before the callback runs; settings `close()` has `didClose`.

**Hardware-keyboard / Escape note:** the original `DGUI::HandleKey` maps `Escape`/`Android_Back` to `S->OnBack()` (`DGUI.cpp:254,274`). On iOS there is no Android back; the proposed WBView patch (§6.1) uses a left-edge `UIScreenEdgePanGestureRecognizer`, which is a disclosed iOS-idiomatic trigger, not an original control.

---

## 5. Gallery / comics findings

1. **No gallery / CG-list / replay screen exists in the reference build.** Searched the reference source (`DGMenus.cpp/.h`, `DGUI.cpp`, `DGScript.cpp`) and all 99 `Resources/wb/*.json` for `Gallery`, `ComicList`, `CGList`, `Replay`, `SpecialArt`, `EndingList`, `PictureBook` → 0 hits. The only ending-related screens are `WB_Ending` (shown by `EndingDirector.showEnding`, `EndingScene.swift:332–394`) and `WB_Credits` (credits roll, `CreditsScene.swift:302–379`).
2. **`EndingGalleryStore`** (`EndingScene.swift:107–136`) was added by G05 as persistence for ending pictures that were actually shown: `markViewed(spec.id)` is called from `EndingDirector.showEnding` (`EndingScene.swift:379`); `clear()` is called from `Rules.swift:538` (`progress_load` reset path) and `Rules.swift:552` (`progress_clear`). There is no read/UI entry because the reference has none; `isUnlocked`/`isViewed`/`viewedIDs`/`unlockedIDs` are currently unused outside the store.
3. **`progressionUnlockedEndings()`** (`Progression.swift:135`) has no callers; `progressionHasEnding` (`133`) likewise. `progressionAchieveEnding` (`120`) is called by `EndingDirector.achieveEnding` (`EndingScene.swift:322–329`). This is consistent with no gallery screen; **no wiring fix is warranted** (inventing a gallery would violate faithful reconstruction).
4. **Comics / CG viewer navigation:** both the event comics (`presentComic` + `wireComic`, `Flow.swift:647–686`) and the full CG (`showFullCG`, `Flow.swift:1401–1453`) share the `WB_ComicEvent` tree built by `makeComicTree()` (`600–608`) and the same `TouchCatcher` skip rect → `confirmSkip()` → `presentConfirm` (Yes = cancel + `startMatch`, No = resume). Inline variants at `Flow.swift:761` and `1280` duplicate the same `skipHitRect` check. Dialogue advance = tap outside the skip rect (`682–684`). Fade-in/out animations are played on the tree (`660`, `692`).
5. **Ending flow navigation:** `EndingDirector.showEnding` wires `tree.onBackgroundTap → handleBackgroundTap()` (`EndingScene.swift:374`), `EndingScene.swift:200`; `hideEnding`/`playStaffRoll`/`presentGameOverEnding` (`396–431`) are driven by G04 `EventScene` and `MatchUI` game-over path. `Flow.clearStage()` resets `EndingDirector.shared.reset()` and `CreditsController.shared.cancelAll()` (`Flow.swift:385–386`).
6. **Credits navigation:** title `Button_Credits` → `titleCreditsPressed` (`FrontEnd.swift:993–1000`) → `CreditsController.presentCredits(on: stage)` (`CreditsScene.swift:289`) → `open(...)` (`302–379`) binds `BackButton`, `ScrollUpButton`, `ScrollDownButton`, `ScrollBar` slider; `onBack()` (`434–444`) tears down and plays `CancelSelected` (`DGMenus.cpp:410`). `WB_Credits.json` has no `SkipButton` node; only staff-roll mode attaches `WB_Common_SkipButton` (`CreditsScene.swift:338–354`). `titleCreditsPressed`'s guard does not test `CreditsController.shared.isPresented`, but the full-stage credits tree sits above the title tree and swallows touches, so `Button_Credits` cannot be re-triggered while credits are open (verified by tree order + `WBView` hit-testing; PENDING MAC click-through).
7. **`WB_Ending_Kari.json`** exists in `Resources/wb/` but is referenced by no Swift file and no other WB JSON; it is an unused asset.

---

## 6. Out-of-scope patches (read-only files — reported, not applied)

### 6.1 `Sources/WBView.swift` — dispatch `onBackSwipe` (blocks all back wiring above)

Current state: `var onBackSwipe: (() -> Void)? = nil` at `WBView.swift:1098`; never read anywhere. `WBTreeView` has two inits (`1121–1136` screen, `1138–1152` component), both setting `isUserInteractionEnabled = true` (`1129`, `1144`).

Exact patch (left-edge swipe; needs Mac compile + gesture-conflict check with left-edge sliders):

```swift
// 1) after WBView.swift:1098
var onBackSwipe: (() -> Void)? = nil
private lazy var backEdgePan: UIScreenEdgePanGestureRecognizer = {
    let g = UIScreenEdgePanGestureRecognizer(target: self, action: #selector(onBackEdgePan(_:)))
    g.edges = .left
    return g
}()
@objc private func onBackEdgePan(_ g: UIScreenEdgePanGestureRecognizer) {
    guard g.state == .ended else { return }
    onBackSwipe?()
}

// 2) in init(screen:rootSize:) after WBView.swift:1129  isUserInteractionEnabled = true
addGestureRecognizer(backEdgePan)

// 3) in init(component:treeOwner:) after WBView.swift:1144  isUserInteractionEnabled = true
addGestureRecognizer(backEdgePan)
```

Caveats to verify on Mac:
- The edge pan starts with a touch on the tree, so `beginTouch` (`WBView.swift:1465–1485`) may run once before UIKit cancels the touch (`touchesCancelled → cancelTouch`, `1518–1522`), which resets `pressCandidate` (no button press fires) but can fire `onBackgroundTap` (title dialogue tap, boot key, ending next) before the back action. If that is observable, gate `beginTouch` while a back-edge pan is active, or use `gestureRecognizer(_:shouldReceive:)` to reject touches starting within the edge zone.
- The left edge overlaps the `WB_Setting` option-row/slider areas on the 1920×1080 stage; a 20 pt edge zone is small, but confirm no volume slider or card is hard to reach in simulator.
- Alternative trigger for hardware keyboards/iPad: `pressesBegan` for `.keyboardEscape` on `StageVC` forwarding `onBackSwipe?()` to the topmost child `WBTreeView` (matches `DGUI.cpp:254` Escape). Not added here because the file is read-only for H07.

### 6.2 `Sources/CreditsScene.swift` — credits back-swipe

`open(...)` (`CreditsScene.swift:302–379`) does not assign `tree.onBackSwipe`. Original `UDGCredits::OnBack` (`DGMenus.cpp:410`) is the same function as `onBack()` (`434–444`). Patch after `CreditsScene.swift:336`:

```swift
// DGMenus.cpp:410 UDGCredits::OnBack (also for staff roll: UDGStaffRoll::OnBack -> finishStaffRoll)
tree.onBackSwipe = { [weak self] in self?.onBack() }
```

### 6.3 `Sources/Flow.swift` — latent `showSkip:false` skip-rect fallback

`presentComic(..., showSkip: false)` hides `SkipButton` (`Flow.swift:661`) but `wireComic` (`676–686`) still calls `skipHitRect`; when `SkipButton` is collapsed its rect is zero-sized and `skipHitRect` falls back to the hard-coded `(1480, 810, 380, 150)` (`Flow.swift:615`), which would still open `confirmSkip()` on a comic with skip disabled. **No current caller passes `showSkip:false`** (all `presentComic` calls at `Flow.swift:700, 727, 1269, 1288, 1349` use the default), so this is latent only. Suggested guard:

```swift
// Flow.swift:610-616
func skipHitRect(_ tree: WBTreeView) -> CGRect {
    guard let sv = tree.find("SkipButton"), !sv.collapsed, !sv.isHidden else { return .null }
    let r = sv.convert(sv.bounds, to: stage)
    return (r.width > 20 && r.height > 10) ? r.insetBy(dx: -24, dy: -24) : .null
}
```
(then `CGRect.null.contains(p)` is false, so `wireComic` falls through to `runner?.tap()`). Note `skipHitRect` returning `.null` must be checked against the two inline callers at `Flow.swift:761` and `1280` (they use `.contains(p)` too, so `.null` is safe).

### 6.4 Not a bug (no patch)

- `FrontEnd.swift:1165` (`playTitleResult` Continue with `resumePoint == .search`): logs the disclosed stand-in and resumes the match instead of `showSearchScene()`. This matches G02's own disclosure (`SearchHudUI.swift:5`: 3D search scene not wired into Flow; G03 owns flow integration) and is not a G11 regression. No change.
- `titleCreditsPressed` guard without `isPresented` (§5.6): unreachable double-open due to full-stage credits tree.

---

## 7. Static checks (Windows RDP — commands + results)

All run from `C:\agent-kit` with Python 3 (tree-sitter 0.27.0 + tree-sitter-swift 0.7.4 installed earlier via pip):

| Check | Command | Result |
|---|---|---|
| Swift parse (all 49 files) | `python %TEMP%\g11_ts.py C:\agent-kit\Sources` | `C:\agent-kit\Sources files with errors: 0` |
| Duplicate top-level scan | `python %TEMP%\g11_dup.py C:\agent-kit\Sources` | Only known false positives: `FrameU/LightU/ObjectU/VIn/VOut/PostU` struct names inside shader source string literals (`BarShaders.swift`, `SearchShaders.swift`); `g06ShowTutorial` overloads (`TipsUI.swift:116,122`). No new duplicates |
| `StageVC` member cross-check | `python %TEMP%\g11_mem2.py` | `StageVC props=105 funcs=49 self/stage refs=29 unresolved=['addSubview','backgroundColor','bounds','insertSubview']` (all UIKit members, unchanged baseline) |
| Delta vs canonical snapshot | `python %TEMP%\g11_cmp.py` | Only `FrontEnd.swift changed +13 -0` and `SettingsUI.swift changed +13 -0`; all other 47 files identical; `only base: []`, `only cur: []` |
| Exact edit lines | `python %TEMP%\h07_diff.py` | 6 inserted hunks in `FrontEnd.swift` (lines 342, 444, 448, 458–465, 469, 1189); 3 in `SettingsUI.swift` (154–155, 308–312, 422–427) |
| Widget-name audit | `python %TEMP%\h07_names.py` / `h07_tree.py` / `h07_comp.py` | Every literal widget name used by `FrontEnd.swift`/`SettingsUI.swift` exists in the WB trees/components or is an anim/prop/SE/text key; `WB_Setting_Confirm`, `WB_Setting_OptionList`, `WB_ChoiseSimpleButton`, `WB_Setting_ChoiceButtonLang`, `WB_TutorialDialog`, `WB_Common_SkipButton`, `WB_Coin`, `WB_DifficultyCard`, `WB_Setting_TabButton/OptionRow/VolumeRow/ChoiceButton` all contain the expected child nodes |
| Reference cross-check | `DGMenus.cpp:140–230, 275–360, 456–477`; `DGMenus.h:28–32`; `DGScreen.h:115–116`; `DGUI.cpp:254,274` | Handlers/visibility/sounds/URLs listed in §3 match |

**Not run on this host (PENDING MAC):** `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, `sh build.sh device`, simulator screenshots, device smoke.

---

## 8. Mac wave-4 click-through checklist (PENDING MAC)

Pre-req: apply the §6.1 WBView patch (and §6.2 CreditsScene patch if credits back-swipe is in wave 4), then `xcrun swiftc -parse Sources/*.swift` and simulator build.

**A. Title (`DG_SCREEN=title`; also normal cold boot)**
1. `Button_NewGame` with no save → opens `WB_DifficultySelect`; with a save → `WB_Setting_Confirm` `SYS_05BTN_TTL_080`; Yes → difficulty, No → title unchanged; tapping outside the dialog does nothing; title buttons behind the dialog do not react.
2. `Button_Continue` disabled (dim) with no save; with save → door transition + `CS_Title_Continue` line + match.
3. `Button_Challenge` hidden when locked; visible with badge when unlocked/unseen; press hides badge + saves; no in-progress challenge → starts challenge run; with `runChallenge` wins ≥ 0 → `WB_ChoiseSimple` shows two buttons (`SYS_05BTN_TTL_010 <turn>` / `SYS_05BTN_TTL_000`), dim behind, option 0 → `DoorBell` + challenge start, option 1 → `SYS_05BTN_TTL_081` confirm, Yes clears `runChallenge` + starts, No hides dim + focuses `Button_Challenge`.
4. `Button_Setting` → `WB_Setting` opens with `CS_Title_Settings` remark; closing it refreshes title texts + language logo.
5. `Button_Credits` → `WB_Credits` roll; Back closes with `CancelSelected`; credits tree blocks title buttons.
6. `Button_Discord` / `Button_Twitter` open the exact URLs (simulator Safari).
7. `Button_Exit` → `SYS_05BTN_TTL_090`; No returns to title; Yes fades, plays `me007`, shows `WB_GameMenu_QuitDialogue` + `SYS_EXIT_*`, then process exits (expected).
8. Hidden `Button_Issue`, `Button_StreamGuide`, `Button_DeleteSaveGame` absent.
9. `Button_Challenge` choice back-swipe: does nothing (plain `UDGScreen` default) — confirm no accidental close.

**B. Difficulty (`DG_SCREEN=difficulty`)**
10. `Card_Normal`/`Card_Hard` toggle `Image_Check`, update XP gauge + stat rows; `WB_Coin` shows `dgProgress.coins`.
11. `HelpButton` in `WB_Coin` → `HELP_030` tutorial; `HelpButton` in gauge → `HELP_060`; `OkButton` fades out after 0.2 s; before 0.2 s ignored; focus returns to previous card/button.
12. With tutorial open, left-edge back-swipe (after §6.1) dismisses the tutorial only (not the difficulty screen); with tutorial closed, back-swipe plays `CancelSelected` and returns to title with focus on Continue/NewGame.
13. `NoButton` → `CancelSelected` + return to title; `YesButton` → `NewGame(d)` + `CS_Title_NewGame` door transition → opening comic → match.

**C. Language select (`DG_SCREEN=language`, or clear app data first launch)**
14. Language buttons fill 4-column grid with `SYS_05BTN_LNG_*` labels; tap highlights selection; `DecideButton` → boot.
15. Cold boot with empty stored language → language select; after deciding → boot → title; title logo switches per language (`WidgetSwitcher_20` index 0/1/2).

**D. Boot (`DG_SCREEN=boot`)**
16. Tap/background before 0.15 s ignored; after 0.15 s phase 0 → logo, phase 1 → title; `SkipButton` appears only in phase 1; OP movie missing → logged `PENDING ASSET` and auto-advances to title (media absent from kit).

**E. Settings (`DG_SCREEN=settings`; `DG_STEP=6` runs `V12UITEST` NSLog lines)**
17. Tabs Basic/Sound/Language switch pages + `DescriptionText` `SYS_05BTN_SET_02{0,1,2}`; `Row_WindowMode` and `Row_KeyboardLayout` absent on phone.
18. Option rows open `WB_Setting_OptionList` under/above the row; pick updates `ValueText` and enables `DecideButton`; tapping outside list closes it with `CancelSelected`; back-swipe on list (after §6.1) closes list only.
19. Volume rows: arrows step with `MoveSlider`; slider drag steps + updates `NavText`/`Slider`; row `NavButton` plays `FocusButton` only.
20. `DefaultButton` resets current tab (Language tab → `"en"`), marks dirty; `DecideButton` applies + saves + disables.
21. `BackButton` clean → closes with `CancelSelected`, returns to title (or match menu) and refreshes title texts; dirty → `WB_Setting_Confirm` `SYS_05BTN_SET_060`; Yes applies+saves+closes; No discards+closes; back-swipe on confirm (after §6.1) behaves as No; back-swipe on settings (after §6.1) behaves as BackButton.
22. In-match Settings from game menu: opens over the paused game menu, closes back to the menu (no title refresh side effects).

**F. Comics / CG / endings / credits**
23. `DG_SCREEN=comic0` (and `comic1`, `comic080`, `comic095`, `comic100`): tap advances dialogue; tap bottom-right skip rect opens `WB_Setting_Confirm` with `SYS_CONTINUE_EVE_SKIP_NORMAL`, dims comic, pauses dialogue; No resumes where paused; Yes cancels comic and starts match; double-tap skip does not stack dialogs; back-swipe on confirm behaves as No (after §6.1).
24. `DG_SCREEN=fullcg` (+ `DG_STEP=1` refuse variant): CG + frame + 3 lines; skip rect opens confirm; Yes starts match; No resumes; natural end fades to black → match.
25. `DG_SCREEN=ending`: `WB_Ending` overlay tap advances/hides per `EndingDirector`; `EndingGalleryStore` viewed key updated in UserDefaults when persisted; `progress_clear` removes it.
26. Credits: `ScrollUp/Down`, slider drag, Back; staff-roll mode (from script `PlayStaffRoll`) shows attached `SkipButton` labelled `SYS_05BTN_EVT_000` and finishes the roll; back-swipe (after §6.2) same as Back.
27. Confirm the absence of any gallery menu entry on title (matches reference).

**G. Regressions to watch**
28. `titleconfirm` debug hook (`DG_SCREEN=titleconfirm`): Yes logs `answer=1`, No logs `answer=0`, each exactly once; no log on background tap.
29. `challenge` debug hook (`DG_SCREEN=challenge`) still starts challenge match directly.
30. Existing G06/G11 self-tests: `DG_V12SETTEST`, `DG_STEP=6` settings UITest summary all PASS.

---

## 9. Evidence ledger

| Item | Status |
|---|---|
| Widget → handler matrix for title/difficulty/language/boot/settings/comics/CG/credits/ending | **Verified (static)** — every clickable widget in `WB_Title`, `WB_LanguageSelect`, `WB_Boot`, `WB_DifficultySelect`, `WB_Setting` (+OptionList/Confirm), `WB_ChoiseSimple` (dynamic), `WB_ComicEvent`, `WB_Credits`, `WB_Ending` maps to a handler or is intentionally hidden/no-op per `DGMenus.cpp` |
| `presentConfirm` single-shot / fallback / no click-through | **Verified (static)**; runtime PENDING MAC |
| Settings back/confirm/option-list semantics vs `DGMenus.cpp:275–354` | **Verified (static)**; runtime PENDING MAC |
| No gallery/CG-list screen in reference | **Verified (source + resources search)** |
| `EndingGalleryStore` / `progressionUnlockedEndings` usage | **Verified (static)** — write-only store, no UI caller; no fix needed |
| `onBackSwipe` dead dispatch on current main | **Verified (static)** — declared `WBView.swift:1098`, assigned 13×, invoked 0×; patch reported (§6.1) |
| H07 edits (`FrontEnd.swift` +13, `SettingsUI.swift` +13) | **Static checks passed**; compile/simulator/device **PENDING MAC** |
| `showSkip:false` latent skip-rect fallback (`Flow.swift:610–616`) | **Verified (static, latent)** — no current caller passes `showSkip:false`; patch reported (§6.3) |
| `CreditsScene` back-swipe | **Verified (static, missing)** — patch reported (§6.2) |
| OP movie / Fam movies / door movie / title BG media | **PENDING ASSET** (no binary media in kit; existing PENDING ASSET logs unchanged) |
| `xcrun swiftc -parse`, simulator build, wave-4 click-through, screenshots, device run | **PENDING MAC** |

### Disclosures / decisions
- The two in-scope edits wire `onBackSwipe` on the difficulty, settings, option-list and settings-confirm trees to match `UDGDifficulty::OnBack`, `UDGTutorial::OnBack`, `UDGSettingMenu::OnBack`, `UDGOptionList::OnBack` and `UDGConfirm::OnBack`. They are inert until the read-only `WBView.swift` dispatcher (§6.1) is applied by the main agent; no behavior changes on current main without that patch.
- Left-edge swipe is an iOS-idiomatic trigger for the original Escape/Android-Back `OnBack`; it is not an original touch control and must be validated for conflicts on the Mac simulator.
- No gallery UI was added: the reference build has no gallery screen, so adding one would be an invention rather than a wiring fix.
- `titleCreditsPressed` lacks an `isPresented` guard; unreachable double-open today, left unchanged to keep the diff minimal.
- `Flow.swift:1165` `.search` resume remains the disclosed G02/G03 stand-in; not a G11 wiring regression.
