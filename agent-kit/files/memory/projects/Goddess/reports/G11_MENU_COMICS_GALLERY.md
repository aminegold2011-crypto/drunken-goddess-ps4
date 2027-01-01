# G11 - Title / menu / comics-CG gallery + transition fidelity

**Status:** SOURCE EDITS COMPLETE on Windows RDP (`C:\agent-kit`). Static verification passed (bracket balance, duplicate-declaration scan, StageVC/tree member cross-check, tree-sitter Swift parse = 0 errors). **`xcrun swiftc -parse`, simulator build, screenshots and device checks are PENDING MAC** (this host has no Xcode/`xcrun`/simulator).

**Unit:** G11 (overall-fidelity package; NOT part of the v1.2 20-unit / F-series ledger; never counted in task4 X/20). No task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`) or `set-progress.sh` were touched, and no units were assigned/queued.

**Files changed vs `native/Sources` baseline** (verified by byte comparison of every `Sources/*.swift`):

| File | Change |
|---|---|
| `Sources/FrontEnd.swift` | **NEW** (51,415 bytes, 1,176 lines) — full front end: `FrontEndAudio` forwarding, `TitleDialogue` (UDGDialogue), `TutorialDialogController`, `DifficultyController`, and the StageVC screens: confirm, language select, boot, title, challenge choice, settings remark, exit, start-game transition, difficulty open. |
| `Sources/Flow.swift` | **MODIFIED** (+66 / -173 lines vs `native/Sources/Flow.swift`, now 1,434 lines) — removed old `showTitle`/`showDifficulty`/`continueRun`/`setCardCheck`; added front-end state vars, startup routing, `DG_SCREEN` cases, `clearStage()` resets, WB_ComicEvent fade/skip-confirm/dim wiring. |
| `Sources/SettingsUI.swift` | **MODIFIED** (+10 / -1 lines, now 662 lines) — `onClose`/`didClose`, confirm `FadeIn`, idempotent `close()` calling `onClose` only for the owner. |
| All other `Sources/*.swift` | **byte-identical** to `native/Sources` (includes `BarRenderer.swift`, `BarShaders.swift`, `BarView.swift`, `BarData.swift`, `Search*` — untouched as required). |

Reference evidence base: `reference/reflux-player/Player/Source/DrunkenGoddess/DGMenus.cpp`, `DGScript.cpp`, `DGUI.cpp`, `DGMatch.cpp`, `DGScreen.cpp`; `Resources/wb/*.json` (17 G11-relevant screens/components present in the kit, see below); `Resources/data/Scripts.json`; `Resources/text/*.json` (17 tables incl. `System.json`, `UI.json`, `Help.json`); `reference/resources-manifest.txt`.

---

## 1. Evidence matrix (original behaviour vs port)

### 1.1 Startup routing (UDGUI)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| Language when `Settings->Language.IsEmpty()`, else Boot; `DG_SCREEN` overrides (`Title`, `Boot`, `Language`, `Difficulty`, ...) | `DGUI.cpp:177-180` (`GoTitle`/`GoBoot`/`GoLanguage`), `DGUI.cpp:287-288`, `DGUI.cpp:296` | `Flow.swift:187-197` (debug/self-test launches keep straight-to-Title; else empty language → `showLanguageSelect()`, else `showBoot()`); `Flow.swift:208-210` adds `DG_SCREEN` cases `"difficulty"` → `openDifficulty()`, `"boot"` → `showBoot()`, `"language"` → `showLanguageSelect()` (old `"difficulty"` called removed `showDifficulty`) | Implemented |

### 1.2 Language select (`WB_LanguageSelect`, UDGLanguageSelect)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| Fam standby on `Fam` image (`MI_Boot_Fam_ChromaKey`) plays `Fam/T_FAM_STANDBY_A_TYPEC_07` | `DGMenus.cpp:84` (`FemmeBoot`), `DGMenus.cpp:101-104`; `WB_LanguageSelect.json` `Fam` brush | `FrontEnd.swift:545-563` — `tree.relayout()` first, `Fam` frame (fallback `stage.bounds`), `MovieView("Fam/T_FAM_STANDBY_A_TYPEC_07", loop:true)` behind the tree, original `Fam` image hidden (`vis 1`) and `black` hidden so stage black shows through; logs `FE: PENDING ASSET` when movie missing | Implemented (movie PENDING ASSET) |
| Fill language grid from `Settings.languages` with `WB_Setting_ChoiceButtonLang`, `ComponentText = UI/SYS_05BTN_LNG_<key>`, 4 columns in `LanguageButtonBox` | `DGMenus.cpp:88-99` (`FillLanguages`), `DGMenus.cpp:101-109` | `FrontEnd.swift:567-580` — dynamic children `Lang_<i>`, press → `languagePicked(i)`; `relayout()` after fill | Implemented |
| `Mark()` selected image: `Visibility = HitTestInvisible(3)` + `RenderOpacity 1` when selected, `Collapsed(1)` + `0` otherwise | `DGMenus.cpp:87` (`Pick`), `DGMenus.cpp:110` | `FrontEnd.swift:591-605` (`markLanguage`) sets `visOverride`, clears anim opacity/visibility, `props["RenderOpacity"]`, `applyVisual`, relayout | Implemented |
| Press language: `Chosen = I`, `SetLanguage(key)`, `Mark()`, `RefreshTexts()`; focus chosen button | `DGMenus.cpp:101-110` | `FrontEnd.swift:608-617` (`languagePicked`) — `Settings.setLanguage`, `refreshAllTexts()`, `markLanguage`, quiet focus | Implemented |
| `DecideButton`: set/save language, go Boot; button click sound played once | `DGMenus.cpp:101-109`; click SE from `WBTreeView.endTouch` (`WBView.swift:1465`) | `FrontEnd.swift:620-628` (`languageDecide`) → `showBoot()`; **removed duplicate explicit `FrontEndAudio.se("ClickButton")`** | Implemented |

### 1.3 Boot notice + logo film (`WB_Boot`, UDGBoot)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `Movie("Fam", FemmeBoot, true, true)`; `Show("SkipButton", false)`; `Play("Start", Logo)`; SkipButton click → Finish | `DGMenus.cpp:114-119`; `WB_Boot.json` anim `Start` 5.50002 s | `FrontEnd.swift:632-681` — Fam movie in clear clipped wrapper at Fam frame (fallback `stage.bounds`), `SkipButton`/`AA_logo` hidden, `onBackgroundTap` → `bootKey()`, `SkipButton` click → `bootFinish()`, `tree.play("Start", done: bootLogo)`; wrapper alpha tracks `Fam` node alpha during `Start` | Implemented (movie + `MI_Boot_Fam_ChromaKey` PENDING ASSET) |
| Tap/click during notice after age ≥ 0.15 s: Phase 0 → stop Start + Logo; Phase 1 → Finish | `DGMenus.cpp:114-130` (`OnKey`) | `FrontEnd.swift:684-693` (`bootKey`) | Implemented |
| `Logo()`: Phase 1; `StopMovies`; hide Fam/Attention; show `AA_logo` (3) + `SkipButton` (3); `SkipButton.LabelText = UI/SYS_05BTN_EVT_000`; movie `Logo/T_PRERENDER_OP_{JP,SC,EN}` by language; on end → Finish | `DGMenus.cpp:121-129` | `FrontEnd.swift:697-728` (`bootLogo`) — language suffix `ja→JP`, `zh-hans→SC`, else `EN`; movie below WB_Boot tree, `onEnded → bootFinish`; if movie missing (not in manifest, see §7) logs `FE: PENDING ASSET` and calls `bootFinish()` | Implemented (OP movie PENDING ASSET, no movie in manifest) |
| `Finish()`: Phase 2; `StopMovies`; `After(.01)` → `GoTitle` | `DGMenus.cpp:130` | `FrontEnd.swift:731-743` (`bootFinish`) → `after(0.01) { showTitle() }` | Implemented |

### 1.4 Title (`WB_Title`, UDGTitle)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `Movie(Movie, Event/T_PRERENDER_TITLE, loop)`; Version text; hide `Overlay_Issue`, `Box_StreamGuide`, `Button_DeleteSaveGame` | `DGMenus.cpp:144-152`; `WB_Title.json` | `FrontEnd.swift:775-788`; `addTitleBG()` at `Flow.swift:420-440`: `MovieView("Event/T_PRERENDER_TITLE", loop:true)` → fallback `FrameMovieView("frames_title_", fps 5, loop)` → fallback first still → nil | Implemented (movie/frames PENDING ASSET in kit) |
| `Button_Challenge` visible iff `bChallengeUnlocked`; `ChallengeNewBadge` iff unlocked && `!bChallengeSeen` (HitTestInvisible) | `DGMenus.cpp:150` | `FrontEnd.swift:789-794` (`3` / `1`) | Implemented |
| `Button_Continue` enabled iff `HasSave` | `DGMenus.cpp:152` | `FrontEnd.swift:796-807` (`setEnabled`, disabled tint) | Implemented |
| `LanguageChanged()`: Version/copyright + `WB_Title_Logo` switcher per language | `DGMenus.cpp:139-143` | `FrontEnd.swift:755-773` (`applyTitleLocalized`) — `Version = sysT(SYS_VERSION_000)`, `©Alliance Arts Inc. = sysT(SYS_COPYRIGHT)` (+ existing baseline font 24 / offset -178 tweak), `WB_Title_Logo/WidgetSwitcher_20` index `ja→1, zh-hans→2, else 0` | Implemented |
| `Play("FadeInV2")`; `BGM("bgm010")` | `DGMenus.cpp:153-154`; `WB_Title.json` `FadeInV2` 1.20002 s | `FrontEnd.swift:830-831` (`tree.play("FadeInV2")`, `FrontEndAudio.bgm("bgm010")` → `AudioEngine.playBGM(fade:1)`) | Implemented |
| `Ready` dialogue state (`UDGDialogue::Ready`: `TextBlock_1Line = ""`, `Hidden(2)`) | `DGMenus.cpp:40` | `FrontEnd.swift:808-815` — `TitleDialogue.ready(on:scope:)` (line 99-102) on `WB_MainGame_DialogueText`; `ChoiceDialogDim` collapsed (1) | Implemented |
| `FirstFocus()` = Continue if `HasSave` else NewGame | `DGMenus.cpp:189` | `FrontEnd.swift:817-819` quiet focus | Implemented (see disclosure 10 re older status.md video note) |
| `Button_NewGame`: `HasSave` ? `Confirm(UI, SYS_05BTN_TTL_080, { if b Difficulty() })` : Difficulty | `DGMenus.cpp:158` | `FrontEnd.swift:842-849` (`titleNewGamePressed`) → `presentConfirm` / `openDifficulty` | Implemented |
| `Button_Continue`: `bChallenge=false; StartGame(false)` | `DGMenus.cpp:159` | `FrontEnd.swift:852-856` (guard `progress_has_save()`) | Implemented |
| `Button_Challenge`: `bChallengeSeen=true; Save; Show(ChallengeNewBadge,false)`; `Wins = ChallengeWins()`; `Wins<0` → `bChallenge=true; StartGame(false)`; else `WB_ChoiseSimple` asking | `DGMenus.cpp:161-178`; `DGMatch.cpp:564` (`ChallengeWins` = `RunChallenge` decoded `game_t.level_wins`, `< sizeof(game_t)` → -1) | `FrontEnd.swift:860-877` (`titleChallengePressed`, decodes `dgProgress.runChallenge` JSON `GameState.level_wins`; missing/undecodable stays -1); choice at `879-909`: `ChoiceDialogDim` 3, `addComponent("WB_ChoiseSimple", fullStage:true)`, two dynamic `WB_ChoiseSimpleButton` children under `ChoicePanel`, padding Top/Bottom 8, labels `"<SYS_05BTN_TTL_010> <SYS_05BTN_TURN_010(wins+1)>"` and `SYS_05BTN_TTL_000`, `NavButton.soundClick = "ClickButton_Important"`, `soundFocus = "FocusButton"`, first button quiet focus, relayout | Implemented |
| Choice press `I`: close C; `!I` → `SE DoorBell; bChallenge=true; StartGame(false)`; `I` → `Confirm(UI, SYS_05BTN_TTL_081)`: Yes → `RunChallenge.Reset(); bChallenge=true; StartGame(false)` | `DGMenus.cpp:170-177` | `FrontEnd.swift:911-944` (`closeChallengeChoice`, `challengeChoicePressed`) — Yes clears `dgProgress.runChallenge`, saves, `bChallenge=true`, `startTitleGame(bNew:false, challenge:true)`; No restores focus + dim collapsed | Implemented |
| `Button_Setting`: `Open("WB_Setting")` + `TitleRemark("CS_Title_Settings")`; closing refreshes title texts/language logo | `DGMenus.cpp:179`; `DGScript.cpp:118-123` | `FrontEnd.swift:947-972` (`titleSettingsPressed`, `titleSettingsClosed`) + `SettingsUI.swift:24-25, 427-440`; `openSettings()` at `SettingsUI.swift:612-618` | Implemented |
| `Button_Credits`: `Open("WB_Credits")` | `DGMenus.cpp:180` | `FrontEnd.swift:975-979` — **G05 hook only** (log + toast `SYS_05BTN_TTL_061`) | Partial by ownership (G05 owns credits roll) |
| `Button_Discord` / `Button_Twitter`: `LaunchURL` | `DGMenus.cpp:181` region | `FrontEnd.swift:825-826, 834-839` (`UIApplication.shared.open`) | Implemented |
| `Button_Issue` / `Button_StreamGuide`: release build hides both | `DGMenus.cpp:149` | hidden (1) at `FrontEnd.swift:786-787`; handlers no-op `828-829` | Implemented |
| `Button_Exit`: `Confirm(UI, SYS_05BTN_TTL_090)` → Yes: `LockInput(true); Play(FadeInV2, 1.5, reverse); StopBGM(3); WB_Common_Frame.Play(FadeOut); TitleLine("CS_Title_Exit", QuitGame)` | `DGMenus.cpp:182-187` | `FrontEnd.swift:983-986` (`titleExitPressed`), `988-1033` (`startTitleExit`) | Implemented |
| TitleLoop dim: `Show(ChoiceDialogDim, Asking.IsValid() && Asking->IsInViewport())` | `DGMenus.cpp:191` | `FrontEnd.swift:882` (set 3 on open), `885/916/939/1047` (set 1 on close/failure) | Implemented (see disclosure 11) |

### 1.5 Confirmation dialog (`WB_Setting_Confirm`, UDGConfirm)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `SE Opendialog`; `Play FadeIn`; Yes/No → close then answer once | `DGMenus.cpp:206-211`; `WB_Setting_Confirm.json` anim `FadeIn` 0.20002 s | `FrontEnd.swift:507-533` (`presentConfirm`) — component tree full stage, `MessageText`, `Opendialog`, `dlg.play("FadeIn")` if anim exists, `answered` once-guard, remove from superview then callback. Shared by Title confirms, challenge restart confirm, comic skip confirm | Implemented |

### 1.6 Tutorial dialog (`WB_TutorialDialog`, UDGTutorial)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `Ready`: SE `OpenInfoPanel`, opacity 0; `Tick1`: fade in `.2 s` (`Age/.2`); `OnBack` ignored while `Age < .2`, fades out `.2 s` then close | `DGMenus.cpp:212-224`; `WB_TutorialDialog.json` | `FrontEnd.swift:287-332` (`TutorialDialogController`) + `433-453` (`DifficultyController.helpPressed`) — `addComponent`, `Text_Title`/`Text_Body` from `Help` table `HELP_030` (WB_Coin) / `HELP_060` (WB_GameOver_Gauge), `OpenInfoPanel`, opacity 0, OkButton → `pressOk`, modal scope, quiet focus, close restores prior focus | Implemented |

### 1.7 Difficulty select (`WB_DifficultySelect`, UDGDifficulty + UDGGauge + UDGCoin)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| Modal over Title (`Open("WB_DifficultySelect", 120)`), `Sel = Progress->Difficulty`, `Choose(Sel)`, `FirstFocus = card[Sel]` | `DGMenus.cpp:458-466, 477` | `FrontEnd.swift:1149-1175` (`openDifficulty`) — full-stage `WB_DifficultySelect` over paused title (`tickPaused`), `sel: dgProgress.difficulty`; `DifficultyController` `336-471` | Implemented |
| `Ready`: `SE Opendialog` | `DGMenus.cpp:460` | `FrontEnd.swift:359` | Implemented |
| `WB_Coin::Ready`: `Pose("In", 10)`, `Show("Overlay_0", false)`, `Set(Progress->Coins)` | `DGMenus.cpp:435-442`; `WB_Coin.json` anim `In` 0.55 s | `FrontEnd.swift:360-364` — `tree.pose("In", 10, scope: coin)`, `Overlay_0` collapsed, `Money_text = "\(dgProgress.coins)"` | Implemented |
| `Choose(D)`: `Image_Check` on selected card `HitTestInvisible(3)` else `Hidden(2)`; Gauge + stats from `LevelAt(TotalXP, D)` and `LevelRow(L)` | `DGMenus.cpp:468-475, 477` | `FrontEnd.swift:370-408` (`cardPressed`, `choose`, `refreshGaugeAndStats`) — XP current/next from `xp_for`/`level_at`, level/max, ProgressBar percent, `Text_AlcoholMax`, `Text_LP`, `Text_InitialHandCount` (`trickCount`), `Text_HandLimit`; both diagnosed stat rows come from one level row (original `Stat(..., L)`) | Implemented (source-verified; visual values PENDING MAC) |
| `YesButton`: close dialog then `Picked(Sel)` → Title `NewGame(Sel)` + `StartGame(true)` | `DGMenus.cpp:462, 196-204` | `FrontEnd.swift:411-423` (`yesPressed`) — closes dialog (unpauses title), `difficultyChosen`, `pendingNewDifficulty`, `native_new_game(d)`, `runPrepared=true`, `startTitleGame(bNew:true, challenge:false)` | Implemented |
| `NoButton`: `SE CancelSelected`; back to title | `DGMenus.cpp:463, 476` | `FrontEnd.swift:426-430` — `CancelSelected`, close, restore focus | Implemented |
| Help buttons in `WB_Coin` / `WB_GameOver_Gauge` | `DGMenus.cpp:435, 462+` | `FrontEnd.swift:1165-1170` → `helpPressed("HELP_030")` / `helpPressed("HELP_060")` | Implemented |
| `WB_Common_Frame` heading | `WB_Common_Frame.json` anim `FadeIn` | `FrontEnd.swift:1171-1172` `tree.play("FadeIn", scope: frame)` | Implemented |

### 1.8 Dialogue driver (`WB_MainGame_DialogueText`, UDGDialogue + UDGDirector::Say / TitleLine / TitleRemark)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `Ready`: `TextBlock_1Line=""`, `Hidden(2)` (not collapsed; settings layout depends on height) | `DGMenus.cpp:40` | `FrontEnd.swift:99-102` (`TitleDialogue.ready`) | Implemented |
| `Say`: split first `\n`; rest newlines in line 2 → spaces; switcher `bTwo?1:0`; `*_Size` blocks hold full L0/L1; `Image_WaitNext` opacity 0; `Stop(WaitLoop)`; root vis `3`, opacity 1; `bOn=true`; `Put()`; FadeIn only if `!bWas` | `DGMenus.cpp:41-51` | `FrontEnd.swift:105-144` (`start`) — `split(separator:"\n", maxSplits:1, omittingEmptySubsequences:false)`, `l1` newline→space, `len = l0.count+l1.count`, switcher, `TextBlock_2Line_Size_0/1` or `TextBlock_1Line_Size`, `setOpacity(waitNode, 0)`, `stop("WaitLoop")`, vis 3, opacity 1, `put()`, manual FadeIn when `!wasOn` | Implemented |
| `Put`: two-line prefixes `TextBlock_2Line_0/1`; one-line `TextBlock_1Line` = `L0.Left(Shown)` | `DGMenus.cpp:53-57` | `FrontEnd.swift:146-158` | Implemented |
| `Complete`: `Shown=Len; T=0; Put()`; `Hide`: `bOn=false; Hidden(2)` | `DGMenus.cpp:58-59` | `FrontEnd.swift:160-170` | Implemented |
| `Tick1`: `T+=Dt`; while `Shown<Len`: `PerLetter={.2,.1,.1/3,0}` by `TextSpeed`; `N=min(Len, floor(T/D))`; on finish `T=0` and if `Stay<0` WaitLoop loop + `From(.7)`; else if `Stay>=0`: fade root over `.2 s` past `Stay`, hide at `Stay+.2` | `DGMenus.cpp:60-77` | `FrontEnd.swift:177-228` — uses `Settings.textSpeedPerLetter = [0.2, 0.1, 1/30, 0]` (fixed from an interim `1/3` typo during audit); WaitLoop: `play("WaitLoop", scope:, loops:0)` then `plays.last(...)?.t = 0.7`; stay fade-out implemented | Implemented |
| `Typing()`, `Read() = Shown>=Len && T>=1` | `DGMenus.cpp:79-81` | `FrontEnd.swift:172-174` | Implemented |
| `UDGDirector::Say`: empty text → `Hide()`; `Hold = bAutoNext ? 1e9 : -1`; auto waits `Read()` or tap (`Typing → Complete`, else cut `bCut`); after: optional script `Wait`; manual tap plays `TextNext` once not typing | `DGScript.cpp:321-338` | `FrontEnd.swift:105-110` (empty → hide + script end), `112` (`stay`), `177-256` (`tick`, `afterSay`, `finishScript`, `scriptEnd`), `258-267` (`tap`) | Implemented |
| `TitleLine`: `_Exit` → `Shared = Overlay("WB_GameMenu_QuitDialogue", 60)`; `Spawn(Run(S))`; `After(.01, Done)`; wait forever | `DGScript.cpp:141-145` | `FrontEnd.swift:482-501` (`runTitleDialogue` schedules `done` after 0.01 s) + `startTitleExit` overlay (`988-1033`) | Implemented |
| `TitleRemark`: same without Done | `DGScript.cpp:118-123` | `runTitleDialogue(..., done: nil)` in `titleSettingsPressed` | Implemented |

**CS_Title_* rows** (`Resources/data/Scripts.json`, exact rows verified):

| Script | Exact rows | Port call |
|---|---|---|
| `CS_Title_NewGame` | `["do","Dialogue",[SYS_NEWGAME_000],{"Auto":true}]` | `FrontEnd.swift:1089-1091, 1099` — `key="SYS_NEWGAME_000"`, auto, no trailing wait, no hide |
| `CS_Title_Continue` | `SetBGMVolume(0.3,0.3)`, `PlaySE me001`, `pick 1/3` `SYS_CONTINUE_000/010/020`, `Dialogue Auto:true` | `FrontEnd.swift:1092-1097, 1099` — `setBGMVolume(0.3,0.3)`, `se("me001")`, `.randomElement()` of the 3 keys |
| `CS_Title_Settings` | `pick 1/4` `SYS_SETTINGS_000/010/020/030`, `Dialogue Auto:true`, `Wait 0.5`, `Dialogue ""` | `FrontEnd.swift:954-961` — `TitleDialogue.ready`, random pick, `runTitleDialogue(auto:true, trailingWait:0.5, hideAtEnd:true, done:nil)` |
| `CS_Title_Exit` | `SetBGMVolume(0,0.3)`, `PlaySE me007`, `FadeOut 3.0 Wait:false`, `pick 1/3` `SYS_EXIT_000/010/020`, `Dialogue Auto:true`, `Wait 1.25` | `FrontEnd.swift:1010-1032` — `setBGMVolume(0,0.3)`, `se("me007")`, 3 s black shade, random pick, `runTitleDialogue(auto:true, trailingWait:1.25, hideAtEnd:false)`, done → 0.15 s grace → `exit(0)` |

### 1.9 StartGame (New Game / Continue door transition)

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `LockInput(true)`; new → `SE DoorBell`, else `StopBGM(3)`; `Play(FadeInV2, 1.5, reverse)`; `WB_Common_Frame FadeOut`; `Movie(Movie, Event/T_PRERENDER_DOOR_OPEN, false)`; `T0=Seconds`; `After(2, Play("BlackIn"))` | `DGMenus.cpp:192-201` | `FrontEnd.swift:1040-1087` (`startTitleGame`) — `titleLocked`, closes challenge choice/cancels dialogue, sounds, `FadeInV2` speed 1.5 reverse, frame `stop("FadeIn")` + `play("FadeOut")`, pauses title BG, door `MovieView` inserted below WB_Title tree (aspect fill, black bg) / `frames_door_` fallback / first still fallback / PENDING log; `t0 = CACurrentMediaTime()`; `after(2.0)` → `tree.play("BlackIn")` guarded by `titleLocked` | Implemented (movie/frames PENDING ASSET in kit) |
| `TitleLine(bNew ? CS_Title_NewGame : CS_Title_Continue, done: After(max(.05, 3.05-(Seconds-T0)), Play(bNew)))` | `DGMenus.cpp:201-204` | `FrontEnd.swift:1088-1104` — dialogue above door (WB_Title dialogue is after `Black` in tree order); done → `remain = max(.05, 3.05 - elapsed)` → `playTitleResult(bNew, challenge)` | Implemented |
| `Play(bNew)` after transition | `DGUI.cpp:290`; `DGScript.cpp`/opening owned by G04/G06 | `FrontEnd.swift:1107-1145` (`playTitleResult`) — challenge → `load_run(true)`/`native_new_challenge` → `startMatch`; new → `showComicOpen()` (`Flow.swift:615`); continue → `load_run(false)` fallback new game → `startMatch` | Implemented (preserves existing baseline routing; opening 3D/search scenes out of scope G04/G06/G08) |

### 1.10 Exit / QuitGame

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| Title `Button_Exit` Yes: `LockInput`, `FadeInV2` reverse ×1.5, `StopBGM(3)`, frame `FadeOut`, `TitleLine("CS_Title_Exit", QuitGame)` | `DGMenus.cpp:182-187` | `FrontEnd.swift:988-1033` (`startTitleExit`) | Implemented |
| `TitleLine("CS_Title_Exit")`: Shared overlay `WB_GameMenu_QuitDialogue` (Z60); script gives `SetBGMVolume(0,.3)`, `me007`, global `FadeOut 3.0`, goodbye line, `Wait 1.25`; `Done` `.01 s` → `QuitGame`; line stays visible | `DGScript.cpp:118-145, 883`; `WB_GameMenu_QuitDialogue.json` (`Root/CanvasPanel` → `WB_MainGame_DialogueText`) | `FrontEnd.swift:999-1032` — WB_GameMenu_QuitDialogue full-stage tree over title; black `UIView` shade inserted below it animating alpha 0→1 over 3.0 s (fallback: `WB_Title` `BlackIn` + title dialogue when screen missing); `TitleDialogue.ready`; auto line with trailing 1.25 s; done → `after(0.15) { exit(0) }` | Implemented (see disclosures 5–6) |

### 1.11 Comics / full CG viewer (`WB_ComicEvent`, Flow.swift)

No original gallery / CG-list / replay screen exists in the reference build (searched `Gallery`, `ComicList`, `CGList`, `Replay`, `SpecialArt` across the decompiled player); the only comic/CG viewer is `WB_ComicEvent` used by event scripts (G04 scopes the scripts). G11 wires the presentation and transitions only.

| Item | Original evidence | Port implementation | Status |
|---|---|---|---|
| `ComicOpen`: `Overlay("WB_ComicEvent", 40)`; hide `Image`, `ImageFull`, `KeyLayer`, `DialogueShadow`, `SkipConfirmDim`; `StartComic` plays `FadeIn` | `DGScript.cpp:427-428, 736`; `WB_ComicEvent.json` anims `ChangeImage` .2, `FadeIn` .30002, `FadeOut` .30002 | `Flow.swift:517-525` (`makeComicTree` hides nodes), `Flow.swift:564-591` (`presentComic`: adds tree, `tree.play("FadeIn")`, optional SkipButton visibility) | Implemented |
| `ComicClose`: `Play(FadeOut)` + frame/overlay fade | `DGScript.cpp:447-450` | `Flow.swift:605-611` (`fadeOutComic`: `host.tree.play("FadeOut")` + 0.32 s iv/text alpha fade) | Implemented |
| Skip hit area (`SkipButton` frame) | `WB_ComicEvent.json` `SkipButton` (`WB_Common_SkipButton`) | `Flow.swift:527-533` (`skipHitRect`: `SkipButton` bounds converted to stage, 24 pt inset, fallback `1480,810,380,150`) | Implemented |
| Skip confirm: `WB_Setting_Confirm` with `UI/SYS_CONTINUE_EVE_SKIP_NORMAL`, `SkipConfirmDim` shown, dialogue paused; Yes cancels & enters match, No resumes | `DGScript.cpp:427-429, 910` (`WaitConfirm`); `WB_ComicEvent.json` `SkipConfirmDim`; `WB_Setting_Confirm.json` `SkipConfirmMessage` | `Flow.swift:538-552` (`confirmSkip`: pause, dim `vis 3`, `presentConfirm` with text fallback `SYS_CONTINUE_EVE_SKIP`, Yes → dim 1 + cancel + `startMatch()`, No → dim 1 + resume) | Implemented |
| Opening comic pages `t_event_000_020 → 040 → 050` and dialogue `EVE_000_000/010` | `DGScript.cpp:438` (`T_EVENT_000_020`), `CS_EVENT_000_00` lines 3–25 (as documented in Flow comments) | `Flow.swift:615-683` (`showComicOpen`, `showComicKeys`; uses `presentComic`/`fadeOutComic`, `wireComic` at `593-603`) | Existing baseline + G11 fade/skip wiring; assets PENDING in kit |
| Full CG `t_event_000_120` with lines `EVE_000_130/120, 140, 150`; `ArtNext`; finish fade → `eventBGMEnd(1)` → match | `CS_EVENT_000_01` lines 81–99 (documented in Flow comments); `Resources/img/t_event_000_120.png` in manifest | `Flow.swift:1291-1343` (`showFullCG`: full-stage image, `makeComicTree`, StoryText, `DialogueRunner`, black .6 s fade → match) | Existing baseline + G11 tree helper/FadeOut; assets PENDING in kit |

---

## 2. Detailed `TitleDialogue` state machine (new in `FrontEnd.swift:59-285`)

- **State:** `l0/l1/two/len/shown/t/on/stay` (UDGDialogue); `fadeT/fadeLen` (manual root FadeIn); `waitT/phase/cancelled/scriptDone` (script driver). `enum Stage { reading, trailing, finished }`.
- **`start()`**: `\r` stripped; empty → `hide()` + `scriptEnd()`; else split first `\n`, `l1` extra newlines → space, `len = l0.count + l1.count`, switcher, `*_Size` text, WaitNext opacity 0, `stop("WaitLoop")`, vis 3, opacity 1, `on=true`, `put()`; if `!wasOn` captures `fadeLen = animDef("FadeIn")["len"]` (0.2 fallback), `fadeT=0`, root opacity 0.
- **`tick(dt)`**: manual fade first; if `on`: `t += dt`; while `shown < len`: `N = min(len, floor(t / D))` with `D = Settings.textSpeedPerLetter[clamp(textSpeed,0,3)]`; on reaching `len`: `t = 0`, and if `stay<0` plays `WaitLoop` loops 0 and sets `t=0.7`; else if `stay>=0`: root opacity `clamp(1-(t-stay)/.2)` past `stay`, `hide()` past `stay+.2`; then driver: `.reading` + `auto` + `read` (`shown>=len && t>=1`) → `afterSay()`; `.trailing` accumulates `waitT` until `trailingWait` → `finishScript()`.
- **`afterSay()`**: `trailingWait > 0` → `.trailing`, else `finishScript()`.
- **`finishScript()`**: if `hideAtEnd` → `hide()`; `.finished`; `scriptEnd()` (invokes `onScriptEnd` once, guarded by `scriptDone`).
- **`tap()`**: ignored unless `.reading` and not done; `shown < len` → `complete()`; else manual plays `TextNext`; `afterSay()` (auto cut; trailing Wait still runs).
- **`cancel()`**: `cancelled=true`, `scriptDone=true`, `on=false`, clears callback, stops `WaitLoop`, WaitNext opacity 0, root opacity 1, `ready()`.

`runTitleDialogue` (`FrontEnd.swift:482-501`): requires `WB_MainGame_DialogueText` scope (logs + calls `done` after 0.01 s if absent); cancels any previous dialogue; creates controller whose `onScriptEnd` calls `done` via `after(0.01)` (TitleLine); appends a weak tick handler; starts; stores in `StageVC.titleDialogue`. `clearStage()` (`Flow.swift:310-311`) cancels it and pauses `titleBG` movie; `startTitleGame` also cancels before starting a new line.

---

## 3. Exact file:line change list

### 3.1 `Sources/FrontEnd.swift` (new, 1,176 lines)

| Lines | Contents |
|---|---|
| 1–39 | File header/comments; `FrontEndAudio` (`se`, `bgm`, `stopBGM`, `setBGMVolume`) forwarding to `AudioEngine.shared` (G01 stays owner of audio) |
| 41–285 | `TitleDialogue` (Ready/Say/Put/Complete/Hide/Tick1/Read/Tap/Cancel + auto/manual script driver) |
| 287–332 | `TutorialDialogController` |
| 336–471 | `DifficultyController` (`ready` 358, `choose` 377, gauge/stats 388, `yesPressed` 411, `noPressed` 426, `helpPressed` 433, `close` 455) |
| 477–501 | `StageVC.runTitleDialogue` |
| 503–533 | `StageVC.presentConfirm` |
| 535–628 | Language select: `showLanguageSelect` 537, `markLanguage` 591, `languagePicked` 608, `languageDecide` 620 |
| 630–743 | Boot: `showBoot` 632, `bootKey` 684, `bootLogo` 697, `bootFinish` 731 |
| 745–832 | Title: `titleLogoIndex` 747, `applyTitleLocalized` 755, `showTitle` 775 |
| 834–877 | `openExternal` 834, `titleNewGamePressed` 842, `titleContinuePressed` 852, `titleChallengePressed` 860 |
| 879–944 | `showChallengeChoice` 879, `closeChallengeChoice` 911, `challengeChoicePressed` 922 |
| 945–972 | `titleSettingsPressed` 947, `titleSettingsClosed` 964 |
| 974–1033 | `titleCreditsPressed` 975, `titleExitPressed` 983, `startTitleExit` 988 |
| 1035–1145 | `startTitleGame` 1040, `playTitleResult` 1107 |
| 1147–1176 | `openDifficulty` 1149 |

### 3.2 `Sources/Flow.swift` vs `native/Sources/Flow.swift`

| Current lines | Hunk |
|---|---|
| 154–170 | `runPrepared` made internal; added `titleTree`, `titleBG`, `titleDialogue`, `titleLocked`, `titleAsking`, `bChallenge`, `pendingNewDifficulty`, `challengeChoice`, `diffVC`, `langTree`, `langChosen`, `langFam`, `bootTree`, `bootFam`, `bootMovie`, `bootPhase` |
| 187–197 | Startup routing: debug/self-test env → Title; empty language → `showLanguageSelect()`; else `showBoot()` |
| 207–210 | `DG_SCREEN`: `"difficulty"` → `openDifficulty()`; added `"boot"` → `showBoot()`, `"language"` → `showLanguageSelect()` |
| 308–328 | `clearStage()`: cancels `titleDialogue`, pauses `titleBG`, clears title/challenge/diff/settings callback/lang/boot state |
| 442 | Old `showTitle`/`showDifficulty`/`continueRun`/`setCardCheck` removed (moved/replaced in `FrontEnd.swift`) |
| 517–525 | `makeComicTree()` (WB_ComicEvent tree; hides `BK`, `Image`, `ImageFull`, `KeyLayer`, `OverlayImage`, `DialogueShadow`, `WB_MainGame_DialogueText`, `SkipConfirmDim`) |
| 527–533 | `skipHitRect(_:)` |
| 535–552 | `confirmSkip()` via shared `presentConfirm` + `SkipConfirmDim` 3/1 |
| 575–577 | `presentComic`: `tree.play("FadeIn")` |
| 605–611 | `fadeOutComic`: `host.tree.play("FadeOut")` + 0.32 s alpha fade |

### 3.3 `Sources/SettingsUI.swift` vs `native/Sources/SettingsUI.swift`

| Current lines | Change |
|---|---|
| 24–25 | `var onClose: (() -> Void)? = nil`; `private var didClose = false` |
| 418–419 | `WB_Setting_Confirm`: `if dlg.animDef("FadeIn", scope: nil) != nil { dlg.play("FadeIn") }` |
| 427–440 | `close()`: `if didClose { return }; didClose = true`; existing G01 `CancelSelected` kept; `wasOwner = stageVC?.settings === self`; `stageVC?.settings = nil` only when owner; `if wasOwner { onClose?() }` after removal |

Unchanged: `openSettings()` in `SettingsUI.swift:612-618` (used by Title `Button_Setting`); G01 audio calls; G05/G14 code.

---

## 4. Static verification (Windows host — commands and actual results)

Tooling installed in temp (not in the repo): `C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\g11_static_check.py` (bracket balance, duplicate top-level/type declarations across `Sources/*.swift`, StageVC member cross-check for `FrontEnd.swift`, `WBTreeView`-member call check) and `g11_ts_parse.py` (tree-sitter Swift parser).

1. `python ...\g11_static_check.py`
   ```
   == bracket balance ==
   Sources/FrontEnd.swift OK
   Sources/Flow.swift OK
   Sources/SettingsUI.swift OK
   == duplicate top-level/type decls across Sources ==
   (none)
   == StageVC members referenced in FrontEnd.swift ==
   referenced: 24 missing-decl: []
   == methods called on WBTreeView-ish receivers in FrontEnd ==
   tree-ish members not found globally: []
   == G11-touched funcs in Flow present/absent ==
   showTitle ['Sources/FrontEnd.swift']
   showDifficulty []
   continueRun []
   setCardCheck []
   confirmSkip ['Sources/Flow.swift']
   presentComic ['Sources/Flow.swift']
   fadeOutComic ['Sources/Flow.swift']
   openDifficulty ['Sources/FrontEnd.swift']
   ```
   (An earlier run flagged `enum Phase` colliding with `Sources/MatchUI.swift`; renamed to `Stage` inside `TitleDialogue` — re-run is clean.)
2. `python ...\g11_ts_parse.py FrontEnd.swift Flow.swift SettingsUI.swift`
   ```
   FrontEnd.swift: root_has_error=False errors=0
   Flow.swift: root_has_error=False errors=0
   SettingsUI.swift: root_has_error=False errors=0
   ```
3. Byte comparison of `Sources/*.swift` vs `native/Sources/*.swift`: only `Flow.swift` (+66/-173), `SettingsUI.swift` (+10/-1) changed; `FrontEnd.swift` new; every other file identical (including `BarRenderer.swift`, `BarShaders.swift`, `Search*`). `grep '(showDifficulty|continueRun|setCardCheck)'` returns no remaining references.
4. Reference/API spot checks: `WBView.swift` `setVis` 1570, `setOpacity` 1614, `setText` 1548, `setSwitcher` 1575, `animDef` 1626, `play` 1632, `stop` 1640, `endTouch` 1451-1471 (plays `pc.soundClick ?? "ClickButton"` before `onPress`); `AnimPlay.t` mutable (`Anim.swift:44`); `plays` internal (`WBView.swift:1039`); `Settings.textSpeedPerLetter = [0.2, 0.1, 1.0/30.0, 0]` (`Settings.swift:109`); reference `PerLetter = {.2f, .1f, .1f/3, 0.f}` (`DGMenus.cpp:66`); `CS_Title_*` rows read directly from `Resources/data/Scripts.json`; `UDGTitle::FirstFocus` = `DGMenus.cpp:189`.
5. G11 WB JSON/resources present in kit: `WB_Title`, `WB_Title_Logo`, `WB_Boot`, `WB_LanguageSelect`, `WB_DifficultySelect`, `WB_DifficultyCard`, `WB_Coin`, `WB_GameOver_Gauge`, `WB_Setting`, `WB_Setting_Confirm`, `WB_Setting_ChoiceButtonLang`, `WB_ChoiseSimple`, `WB_ChoiseSimpleButton`, `WB_TutorialDialog`, `WB_GameMenu_QuitDialogue`, `WB_ComicEvent`, `WB_MainGame_DialogueText` (all present, 99 `Resources/wb` JSON total; `Resources/text` 17 tables incl. `System.json`, `UI.json`, `Help.json`; `Resources/data/Scripts.json` present). Resource animations confirmed: `WB_Title` `BlackIn` 1.00002 / `FadeInV2` 1.20002 / `FadeOut` 3.00002; `WB_Boot` `Start` 5.50002; `WB_Setting_Confirm` `FadeIn` 0.20002; `WB_ComicEvent` `ChangeImage` 0.2 / `FadeIn` 0.30002 / `FadeOut` 0.30002; `WB_DifficultySelect`, `WB_Setting`, `WB_LanguageSelect` have no screen-level anims.

**Not run here (no toolchain):** any Swift type-check/compile, simulator run, screenshots, device run. No test output is claimed beyond the above.

---

## 5. PENDING MAC checklist

- [ ] `cd <mac workspace> && xcrun swiftc -parse Sources/*.swift` — must be clean (then `sh build.sh simulator`).
- [ ] Full build → simulator install.
- [ ] **Language select** (fresh install / cleared `UserDefaults`): `WB_LanguageSelect` appears instead of Title; `Fam` standby movie shows where the `MI_Boot_Fam_ChromaKey` image sat; 15 language buttons in the 4-column `LanguageButtonBox`; selected marker (`SelectedImage`) follows picks; text refreshes on pick; `DecideButton` plays exactly one `ClickButton` and opens `WB_Boot`.
- [ ] **Boot**: notice `Start` (5.5 s) fades `Attention`/Fam wrapper together; tap after 0.15 s or completion → logo phase (Fam/Attention hidden, `AA_logo` + `SkipButton` shown, Skip label `SYS_05BTN_EVT_000`); language-specific `Logo/T_PRERENDER_OP_{JP,SC,EN}` plays and ends → Title after 0.01 s (or tap skips). With the OP movie absent: boot must reach Title immediately with `FE: PENDING ASSET ...` in the log.
- [ ] **Title**: `Event/T_PRERENDER_TITLE` (or `frames_title_` fallback) behind `WB_Title`; `FadeInV2` 1.2 s; logo switcher EN/JP/SC after changing language in settings; Version/copyright texts; `Button_Continue` grey/disabled without save and enabled with save; Challenge button/badge visibility toggled by progress; Issue/StreamGuide/DeleteSave hidden; one click sound per button; Discord/Twitter URLs open; initial focus Continue (with save) / NewGame (no save) — compare against reference video r_006.00 (see disclosure 10).
- [ ] **New Game**: no save → `WB_DifficultySelect` directly; with save → `WB_Setting_Confirm` (`Opendialog`, FadeIn, `SYS_05BTN_TTL_080`), Yes → Difficulty, No → title unchanged.
- [ ] **Difficulty**: modal over paused title; `WB_Coin` In pose, coins count; card selection check indicator; gauge XP/level and 4 stat values for Normal and Hard; `HELP_030`/`HELP_060` tutorial dialogs fade in/out over 0.2 s and accept Ok only after 0.2 s; `NoButton` plays `CancelSelected` and returns focus; `YesButton` closes and starts door transition.
- [ ] **New Game transition**: `DoorBell`, `FadeInV2` reverse ×1.5, frame `FadeOut`, door movie below title widgets, `SYS_NEWGAME_000` fades in and types at selected text speed (instant/3-per-.1 s/1-per-.1 s/1-per-.2 s), stays above `BlackIn` at 2 s, tap completes typing / cuts after typing, transition to opening comic at `max(0.05, 3.05 - elapsed)` after line Read.
- [ ] **Continue**: `StopBGM(3)`, `me001`, random `SYS_CONTINUE_000/010/020` line, BGM level 0.3, transition to match with save; without save button disabled.
- [ ] **Challenge**: press saves `challengeSeen` and hides badge; no run → challenge start without DoorBell; with run → `WB_ChoiseSimple` with dim, two padded buttons (`… <turn wins+1>`, restart), `ClickButton_Important`/`FocusButton` sounds, first focused; option 0 → DoorBell + challenge start; option 1 → confirm `SYS_05BTN_TTL_081`, Yes clears challenge run + starts, No returns to title.
- [ ] **Settings remark**: `Button_Setting` opens `WB_Setting`; one of `SYS_SETTINGS_000/010/020/030` types, holds ≥1 s, hides 0.5 s after Read; closing settings cancels any running line and refreshes Title texts/logo.
- [ ] **Exit**: confirm `SYS_05BTN_TTL_090`; Yes → `FadeInV2` reverse, BGM fade, frame fade, `WB_GameMenu_QuitDialogue` overlay above a black shade fading over 3 s, `me007`, one of `SYS_EXIT_000/010/020`, `Wait 1.25` after Read, app exits ~0.15 s later; No → title unchanged.
- [ ] **Comics**: opening comic `t_event_000_020` fades in (`WB_ComicEvent` `FadeIn`), dialogue `EVE_000_000/010`, SkipButton hit area → confirm (`Opendialog`, FadeIn, `SYS_CONTINUE_EVE_SKIP_NORMAL`, dim), No resumes / Yes cancels and enters match; `t_event_000_040/050` FadeOut; full CG `t_event_000_120` with `EVE_000_130/120 → 140 → 150`, fade to match.
- [ ] **Regressions**: G01 audio cues (`CancelSelected`, `Opendialog`, `DoorBell`, `me001`, `me007`, `bgm010`, `TextNext`, `OpenInfoPanel`); G05 credits hook `toast(SYS_05BTN_TTL_061)`; G14 background/resume during `after(...)` timers and movies; U14 game menu unaffected; `DG_SCREEN=difficulty|boot|language|door|settings` debug paths.

Suggested screenshots: language select (default + picked), boot notice, boot logo, title (no save, with save + challenge badge), new-game confirm, difficulty normal/hard + help tutorial, settings remark line, door transition mid-line + black, exit overlay + black, comic skip confirm, full CG.

---

## 6. PENDING ASSET (main must supply / full host staging)

This Windows kit contains **no binary media**: `Resources/` holds only `data/` (266 files), `text/` (17), `wb/` (99); `0` of the `683` media files in `reference/resources-manifest.txt` exist here (they live on the full host / `native2`). The G11 code paths expect:

| Original name / path | Manifest / source evidence | Used by | State |
|---|---|---|---|
| `Resources/bar/movies/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4` (445,146 B) | `reference/resources-manifest.txt`; `DGMenus.cpp:84` `Fam/T_FAM_STANDBY_A_TYPEC_07` | LanguageSelect `Fam`, Boot `Fam` (`FrontEnd.swift:551, 653`) | **PENDING ASSET** (in manifest; absent from kit) |
| `Resources/bar/movies/Event/T_PRERENDER_TITLE.mp4` (3,344,485 B) | manifest; `DGMenus.cpp:145` `Event/T_PRERENDER_TITLE` | Title background (`Flow.swift:421`) | **PENDING ASSET** (in manifest; absent from kit) |
| `Resources/frames/frames_title_0..5.jpg` (6 files) | manifest; fallback sampler | Title background fallback (`Flow.swift:428-438`) | PENDING ASSET fallback (in manifest; absent from kit) |
| `Resources/bar/movies/Event/T_PRERENDER_DOOR_OPEN.mp4` (3,223,201 B) | manifest; `DGMenus.cpp:199` `Event/T_PRERENDER_DOOR_OPEN` | StartGame door (`FrontEnd.swift:1060`), `showDoorCard` (`Flow.swift:455`) | **PENDING ASSET** (in manifest; absent from kit) |
| `Resources/frames/frames_door_0..5.jpg` (6 files) | manifest; fallback sampler | Door fallback (`FrontEnd.swift:1067-1077`, `Flow.swift:462-469`) | PENDING ASSET fallback (in manifest; absent from kit) |
| `Logo/T_PRERENDER_OP_JP`, `Logo/T_PRERENDER_OP_SC`, `Logo/T_PRERENDER_OP_EN` (movies) + `WB_Boot` `AA_logo` brush `/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat` | `DGMenus.cpp:127`; `WB_Boot.json` `AA_logo` brush | Boot logo phase (`FrontEnd.swift:711-727`) | **PENDING ASSET — NOT in reference manifest** (0 hits for `PRERENDER_OP` / `MP_Logo_Video_Mat`). Without it the port skips to Title with `FE: PENDING ASSET ...`; supply if available from the shipped game. |
| `MI_Boot_Fam_ChromaKey` (`/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey`) on `WB_Boot`/`WB_LanguageSelect` `Fam` image | `WB_Boot.json` brush; `DGMenus.cpp:115, 126` `StopMovies`/`Show(Fam, false)` | Replaced by the `T_FAM_STANDBY_A_TYPEC_07` movie wrapper; original image hidden | **PENDING ASSET (material/texture not in manifest)** — only needed if the movie cannot be supplied |
| `Resources/img/t_event_000_020.png` (493,612 B), `t_event_000_040.png` (146,297 B), `t_event_000_050.png` (211,170 B), `t_event_000_120.png` (2,459,151 B) | manifest; `CS_EVENT_000_00` / `CS_EVENT_000_01` | Comics / full CG (`Flow.swift:617, 644, 651, 666, 1295`) | **PENDING ASSET** (in manifest; absent from kit) |
| `Resources/img/t_event_000_060_wave.png`, `t_event_000_095.png` etc. (other event pages) | manifest | Opening walk / later comics (G04/G08 paths) | PENDING ASSET staging (not G11-owned) |
| Fonts (7) / PNGs (482) / sampled frames (108) generally | `context/release_notes.md:11` | All WB UI text/brushes | Full-host staging prerequisite; not present in this Windows kit |

---

## 7. Disclosures / deviations

1. **No original gallery / CG list / replay screen exists** in the reference build; none was invented. Comics/CG viewing is the original `WB_ComicEvent` flow in `Flow.swift` (event-script content remains G04's scope).
2. **Credits:** `Button_Credits` is a G05 integration hook only (log + `toast(SYS_05BTN_TTL_061)`); no placeholder art/text was added.
3. **Title background** uses `MovieView` with the original path, falling back to sampled `frames_title_` at 5 fps and then a still (pre-existing fallback logic kept). Title background movie is now explicitly paused when transitioning away (`FrontEnd.swift:1057`).
4. **Door transition layering:** the door movie is a full-stage `MovieView` inserted below the `WB_Title` tree (the reference plays it on `WB_Title`'s own `Movie` image node, also behind the title widgets and under `Black`). `showDoorCard()` (`Flow.swift:450-501`, used by `DG_SCREEN=door`/`startIntro`) still uses its own 2.2 fps frame fallback + StoryText presentation; the title flow uses `WB_Title` + `TitleDialogue`.
5. **Exit black fade:** implemented as a `UIView` black shade animated over 3.0 s below the `WB_GameMenu_QuitDialogue` overlay (NOT the original global director `FadeOut` render pass). If `WB_GameMenu_QuitDialogue` is missing, falls back to `WB_Title`'s `BlackIn` with the title dialogue scope. The `FadeOut 3.0 Wait:false` script command is non-blocking, so a long goodbye line can finish after the shade reaches black — same as the original.
6. **QuitGame on iOS:** there is no `UKismetSystemLibrary::QuitGame` API; after `TitleLine` Done the port waits 0.15 s (log flush grace) then calls `exit(0)`.
7. **Dialogue FadeIn/FadeOut anims:** `WB_MainGame_DialogueText`'s tracks target component-root binding names (`WB_MainGame_Dialogue_C_48` / `_C_24`) that `WBView.pose` does not map, so root FadeIn is animated manually over `animDef("FadeIn")?.len` (~0.20002 s). `FadeOut` is unused because auto lines (`Stay=1e9`) never auto-hide; `Dialogue ""` calls `Hide()` immediately, matching the reference.
8. **WaitLoop `From(.7)`:** emulated by setting the started `AnimPlay.t = 0.7` after `tree.play("WaitLoop", loops: 0)` (the original plays WaitLoop with `From(.7)`). Only reached on manual (`stay < 0`) dialogue; all current `CS_Title_*` statements are `Auto: true`. Title scripts hide `Image_WaitNext` (opacity 0) per `Say`.
9. **Text speed:** third tier is `1/30 s` per letter (`PerLetter = {.2, .1, .1/3, 0}` in `DGMenus.cpp:66`, using `Settings.textSpeedPerLetter`), i.e. 3 letters per 0.1 s. An interim `1/3` typo in the new code was found by this audit and fixed before completion.
10. **Title initial focus:** follows reference source `UDGTitle::FirstFocus()` (`DGMenus.cpp:189`) = Continue when `HasSave` else NewGame. This differs from the older `context/status.md:23` note that recorded Quit Game hovered in video r_006.00 and from the pre-rebase baseline (which focused Exit without a save). Flagged for visual comparison on the Mac; if the video is authoritative the one-line fallback in `showTitle` (`FrontEnd.swift:818-819`) can target `Button_Exit`.
11. **Challenge dim:** `ChoiceDialogDim` is set imperatively (3 while `WB_ChoiseSimple` asks, 1 when closed/failed) instead of `UDGTitle::Tick1` per-frame visibility; equivalent steady-state, no per-frame check of the panel's viewport.
12. **`runTitleDialogue` fallback:** if no `WB_MainGame_DialogueText` scope is found it logs and schedules `done` after 0.01 s defensively (all shipped screens/overlay have the scope).
13. **`presentConfirm`** is shared by title/challenge/comic-skip confirms; callbacks are once-guarded (`answered`) and `FadeIn` is played only when the component defines it.
14. **Random picks** (Continue 1/3, Settings 1/4, Exit 1/3) use `.randomElement()`; script `pick` weights in `Scripts.json` are all equal (1.0).
15. **Comic/CG logic** in `Flow.swift` (`showComicOpen`, `showComicKeys`, `showFullCG`, `presentComic`) is the existing baseline implementation; G11 added only the `WB_ComicEvent` `FadeIn`/`FadeOut` plays, `SkipConfirmDim` show/hide, shared `WB_Setting_Confirm` skip prompt, skip hit rect from `SkipButton` layout, and the dialogue-node hiding in `makeComicTree`. `showFullCG` keeps its baseline immediate full-stage image (`scaleToFill`) with no separate fade-in.
16. **Audio (G01):** untouched except forwarding through `FrontEndAudio` to `AudioEngine.shared`; removed two explicit duplicate `ClickButton` plays (`languageDecide`, `titleSettingsPressed`) because `WBTreeView.endTouch` (`WBView.swift:1451-1471`) already plays the pressed button's `soundClick ?? "ClickButton"`. G01's `CancelSelected` in `SettingsController.close()` is preserved.
17. **Test scope:** all verification here is static/syntactic (Python bracket/decl/member scans, tree-sitter Swift parse, JSON/script inspection). No compile/runtime claim is made.

---

## 8. Remaining gaps / out of scope

- **Credits roll** (`WB_Credits`, UDGCredits): G05. Hook only.
- **Event script runtime / opening 3D & search scenes / endings**: G04, G06, G08. `playTitleResult` keeps the existing baseline destinations (`showComicOpen` for new game, `startMatch` for Continue/challenge); the Continue `where_ == 1` 3D search scene has no port equivalent (pre-existing disclosed stand-in).
- **Bar renderer / shaders / Search\***: untouched (G08/G02/G03).
- **OP logo movie & `MI_Boot_Fam_ChromaKey`**: not in the reference manifest; boot skips to Title with a log line until main supplies media.
- **Mac verification**: `xcrun swiftc -parse`, simulator build/screenshots and device checks all PENDING MAC per §5.

---

## 9. Reproduction / artifacts

- Pre-rebase backups: `C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\g11_backup\`.
- Unified diffs vs baseline: `C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\g11_flow.diff`, `g11_settings.diff`.
- Static checkers: `C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\g11_static_check.py`, `g11_ts_parse.py`.
