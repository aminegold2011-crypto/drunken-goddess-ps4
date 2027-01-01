# H03 — G07 Match Integration Regression Audit (after G05/G06/G12 merge)

- **Owner:** agent-3 (unit H03)
- **Canonical base:** `ccb606a` (G01–G14 merged except G03; older snapshots in old reports ignored)
- **Date:** 2026-12-26 (Windows RDP host, no Xcode / `xcrun` / `swiftc` / simulator)
- **Status:** source edits applied in `Sources/MatchUI.swift` (2 in-scope fixes); **Mac compile / simulator / device regression PENDING MAC**; no runtime evidence claimed.
- **Goal:** verify the G07 match-flow work (`MatchUI.swift`, `MatchCards.swift`, `MatchWorld.swift`, `MatchFlowUI.swift` — hand cards, pick-glass, card film/use, discard, draw, round-end / Growth / game-over / SaveRun / autosave toast, GameMenu / TrickList / first help / View Hand pause) still matches the C++ reference (`reference/reflux-player/Player/Source/DrunkenGoddess/*.cpp`) after the G05 (EndingDirector), G06 (save system, autosave toast, TrickList/Tutorial/Help, first help) and G12 (progression / save_run / sync_progress) changes.

## 1. Scope and method

- **Editable:** `Sources/MatchUI.swift`, `Sources/MatchCards.swift`, `Sources/MatchWorld.swift`, `Sources/MatchFlowUI.swift`. Only `Sources/MatchUI.swift` needed changes (round-end / Growth / game-over / SaveRun region; HUD widget-binding regions owned by H09 were **not** touched).
- **Read-only (traced, reported not edited):** `Rules.swift`, `Flow.swift`, `FrontEnd.swift`, `EndingScene.swift`, `EventScene.swift`, G06 files (`SaveSystem.swift`, `ToastUI.swift`, `TipsUI.swift`, `TrickListUI.swift`, `HelpUI.swift`), `ScriptParser.swift`, `ScriptRuntime.swift`, `WBView.swift`.
- **Reference:** `DGMatch.cpp` (Match 122-154, LoadingPause 383-389, Growth 506-532, SaveRun 553-561, NewGame/NewChallenge 571-577), `DGScript.cpp` (AchieveEnding 769, ShowEnding 916-926, HideEnding 927-933, StartMainGame/RestartMainGame 763, RetryFrom 770), `DGSearch.cpp` (SearchSetup 164-175, StartSearchMode 419), `DGMatchUI.cpp` (UDGChoice Set 212, Pressed 171-258), `DGUI.cpp:455` (`UDGUI::Save()` = save only, **no** SavedToast), `DGDirector.h:28` (`FDGShade::To`), `Scripts.json` rows (`CS_Battle_GameOver` 7 rows, `CS_EVENT_020_00` 40 rows, `CS_Battle_Lose`, `CS_Battle_Draw`), `WB_GameOver.json` (`VerticalBox_67` present, default visible, wraps gauge/status root).
- **Headline result:** two behavioral gaps found in the in-scope round-end path and fixed in `Sources/MatchUI.swift`:
  1. **FAIL → fixed:** Growth(over) after the game-over ending ignored the original `bEndBack` / `bCut` / `bOnly` cut logic (`DGMatch.cpp:508-510`) — it always played `FadeIn`, always waited 0.7 s, always built the 4 status rows, always ran `apply_xp()` and the gauge loop, and never hid `VerticalBox_67` (challenge Run after an ending must skip all of that: `bOnly = bCut && G.challenge && Retry.IsEmpty()`).
  2. **FAIL → fixed:** Growth (both `DGMatch.cpp:516` and `:524`) and the game-over bridge (`DGMatch.cpp:150` has no SaveRun) called `save_run()` instead of `sync_progress(); progress_save()`. `save_run()` also snapshots the Run and fires `g06NotifySaveRun()` → a spurious `WB_AutoSaveToast` where the original only does `Sync(); U->Save()` (no toast, no Run snapshot).
- **One read-only patch requested:** `EventScene.swift:770` (`AchieveEnding`) also calls `save_run()` where `DGScript.cpp:769` is `Sync(); U->Save()` (fires a spurious autosave toast on every script `AchieveEnding`, including `CS_Battle_GameOver` row 0). Diff in §4; owner G04/H11.
- **Disclosures (not edited, reported):** G06 autosave toast is hosted on `BattleView`, so the `over → result=1 → Title` SaveRun toast is dropped by `clearStage()/cancelAll()` before it can be seen (original Z90 overlay survives the title switch); U14 deliberate View Hand GameMenu divergence; `ShowGrowthScreen` / `ShowGrowthScreenLeftOnly` script commands still only log in `EventScene.swift:788-796`; `RetryFrom` / `SnapBattle` / `SnapSearch` / `SnapPrev` restore not implemented in the port over path. See §5.

## 2. Findings table

Line numbers are against the workspace tree as edited (MatchUI.swift current). Original base line refs from `ccb606a` are given where the edit shifted them.

| # | Area / trace | file:line | Status | Evidence / finding |
|---|---|---|---|---|
| 1 | Round over — win (r=1) | `MatchUI.swift:2162-2191`, `setupAfterWin` `2299-2309`; ref `DGMatch.cpp:144-146`, `DGSearch.cpp:164-175` (`:168`) | PASS | `victory_coins` + `add_coins`, `first = !G.challenge && G.level == 1 && !G.fam_won`, `fam_won = true`, `search_win = true`, script `CS_EVENT_010_00` / `CS_Battle_Win` with `bOverkill/bSealed` flags, then `setupAfterWin` = `level_won(); search_begin(true); musicLevel(1,.3); SE SwitchPhase; searchMusic(true); where_=1; in_room=false; save_run()`; non-over Growth → `onNextLevel` → Flow `startMatch(tutorial:false)`. State order matches `SearchSetup` line 168 (`where/in_room` before `SaveRun`). Minor cosmetic order difference only: original plays SE SwitchPhase (`:166`) before `level_won` and SaveRun before `searchMusic`; port calls SE after `search_begin` and saves after `searchMusic` — no state impact. |
| 2 | Round over — lose, lives > 0 (r=2) | `MatchUI.swift:2251-2271`, `setupAfterLose` `2314-2325`; ref `DGMatch.cpp:151`, `DGSearch.cpp:168` | PASS | `CS_Battle_Lose` with flags, then `G.lives -= 1; search_begin(false); musicLevel/SE/searchMusic(false); where_=1; in_room=false; save_run()` → Growth(bOver=false) → `onNextLevel`. Fallback audio (`musicLevel(0,.3)` + `me004`) matches `CS_Battle_Lose:1-2`. |
| 3 | Round over — draw (r=3) | `MatchUI.swift:2273-2293`; ref `DGMatch.cpp:153` | PASS | `victory_coins` + `add_coins` → `CS_Battle_Draw` → `onRematch`; fallback `musicLevel(0,.3)+me004` → 0.8 s → `musicLevel(1,.3)` → `onRematch` (`RestartMainGame` → `Next = Match`). `filmLayer` reset at `2157-2160` (r != 3) and a new `BattleView` is created on rematch/title, so no stale black fade. |
| 4 | Game over script path (r=2, lives <= 0) | `MatchUI.swift:2193-2250`, `setupAfterWin/Lose` untouched | PASS | `postMatchThen(["CS_EVENT_020_00","CS_Battle_GameOver"], …)` via `Flow.presentEvents` (preserveStage); rows run in order `AchieveEnding(1)` → `ShowEnding T_ENDING_000` → `FadeIn .5` → `SetBGMVolume .3/.3` → `Wait 2.0` → `WaitNext` → `HideEnding .3/.2` (delegated to `EndingDirector` by `EventScene.swift:485-516,762-777`, `EndingScene.swift:332-429`); `then` → `finishGameOverState()` → `showGrowth(cut)`. Flow cancels EventScene / removes the black overlay before Growth (`Flow.swift:1496-1542`). |
| 5 | Game over fallback path (no G04 gate) | `MatchUI.swift:2238-2250`; ref `CS_EVENT_020_00:0-2,17-18`, `CS_Battle_GameOver:0-6` | PASS | Audio stand-ins `musicLevel(0,.3)`, `me004`, `Playerlimit`, `scriptPlayBGM(bgm200 …)`, `musicLevel(1,.5)`; `EndingDirector.shared.presentGameOverEnding(onDone: { showGrowth(true) })` plays `T_ENDING_000` + hold continuation (`FadeIn .5` + `SetBGMVolume .3` + `Wait 2.0` → `WaitNext` → `HideEnding .3/.2`, `EndingScene.swift:416-429`), or `showGrowth(false)` if the overlay cannot be shown. |
| 6 | Game over bridge save | `MatchUI.swift:2223-2227` (was `ccb606a` `:2217`) | **FAIL → fixed** | Called `save_run()` after `progressionAchieveEnding(1)` fallback. Original `DGMatch.cpp:150` has no SaveRun between the game-over scripts and Growth; `AchieveEnding` (`DGScript.cpp:769`) and Growth (`:516/:524`) are `Sync(); U->Save()` = progress save without toast/Run snapshot. Changed to `sync_progress(); progress_save()`. (The fallback `progressionAchieveEnding(1)` at `:2223` is itself sync + `progress_save`, no toast.) |
| 7 | Growth cut / `bOnly` logic | `MatchUI.swift:2377-2410` (was `ccb606a` `:2361-2396`), `growthOpen` `2413-2420`; ref `DGMatch.cpp:508-510` | **FAIL → fixed** | Original: `bCut = bOver && bEndBack; bOnly = bCut && G.challenge && Retry.IsEmpty(); bEndBack = false; if (!bCut) Play(FadeIn); if (bOnly) Show(VerticalBox_67,false); Gg->Init(X0,L0,diff); Wait(bCut ? .2 : .7); if (!bOnly && S.IsValid()) { rows + apply_xp + Sync + U->Save + gauge loop }`. Port lacked `bEndBack`, `bCut`, `bOnly`, always played `FadeIn`, waited 0.7 s, and always built rows / `apply_xp` / SkipButton / gauge loop, and never hid `VerticalBox_67`. Fixed: added `bEndBack` state (`MatchUI.swift:184-185`) and `MatchGrowthBox.bOnly` (`:43`); `showGrowth(cut:)` sets `bEndBack = cut` (`:2201-2204`); script path cut = `CS_Battle_GameOver` contains op `HideEnding` (`:2200`); fallback cut only in `presentGameOverEnding(onDone:)` (`:2247`). `growth()` computes/reset `bCut/bOnly` **after** the `!bOver && run_xp <= 0` early return (same order as original), skips `FadeIn` when `bCut`, hides `VerticalBox_67` (vis 1 = collapsed) when `bOnly`, waits `bCut ? 0.2 : 0.7` (dgFast 0.05), keeps `udgGaugeInit(X0)` before the wait. `growthOpen` returns through `growthAfterXp(box)` immediately when `box.bOnly` (skips rows, `apply_xp`, SkipButton, ExpGauge_Loop/Stop), still does `Sync + U->Save` then opens `WB_Choise`. |
| 8 | Growth `Sync(); U->Save()` saves | `MatchUI.swift:2434-2437`, `2535-2539` (was `ccb606a` `:2415-2416`, `:2516-2517`) | **FAIL → fixed** | Both called `save_run()` (Run snapshot + SavedToast). Original `DGMatch.cpp:516` and `:524` are `Sync(); U->Save()` (`DGUI.cpp:455`: save only, no toast). Changed both to `sync_progress(); progress_save()`. Confirmed `progress_save()`/`sync_progress()` are the Rules.swift primitives (`Rules.swift:544`, `:578`) and `save_run()` (`Rules.swift:602-610`) = sync + snap + save + `g06NotifySaveRun()` toast. |
| 9 | Growth non-over flow | `MatchUI.swift:2372-2633` (`growthOpen` `2413-2466`, `growthPut1` `2468`, `growthUp` `2482`, `growthTick` `2502`, `growthFinishTick` `2521`, `growthAfterXp` `2535`, `growthOkPressed` `2611`, `growthFinishNonOver` `2625`); ref `DGMatch.cpp:508-524` | PASS | `!bOver && G.run_xp <= 0` skip; `SkipButton` hidden initially, `BK` hidden when `!bOver`; rows use `VerticalBox_StatusUpRoot` + `WB_GameOver_StatusUp` (4 categories, old/new, arrows hit-test-invisible only when changed, StatUp SE); `ExpGauge_Loop` named loop on `Exp`, 1 XP per 0.05 s tick, `LevelUp`/`LevelCountUp`; `ExpGauge_Stop`; `WB_LevelUpOk` (48) with `OkButton` focus + `HelpNav` hidden + `FadeOut`; `growthOkPressed` removes ok scope, FadeOut .5 → remove scope → `growthFinishNonOver` cb(0) → caller `onNextLevel`. |
| 10 | Growth over choice | `MatchUI.swift:2573-2667`; ref `DGMatch.cpp:524-526`, `DGMatchUI.cpp:171-258` | PASS | `Retry` default `SYS_05BTN_TTL_000`; left `SYS_05BTN_END_000`, right `""` when `bLeftOnly`; `c.leftKeeps = false` matches `UDGChoice` default (`DGMatchUI.h:41`: false → No + 0.8 s then `OnPick(false)` = left/1; right = 2); `growthOverPick` (`:2635`) closes choice, FadeOut .5, wait 1.0, `fadeLayer` black alpha 1, remove scope → `growthFinishOver` (`:2650`) cb(result). `MatchUI.swift:2591-2599`: `WB_Choise` missing → result 1 + auto pick (original initialises `Result = 1`). |
| 11 | Growth over result actions | `MatchUI.swift:2204-2217` (was `ccb606a` `:2198-2211`); ref `DGMatch.cpp:528-530`, `:571-577` | PASS | After choice: `G.challenge ? native_new_challenge() : native_new_game(G.difficulty)` (**both** branches run before the result check, matching original line 528 `if (bOver && !bLeftOnly) NewGame/NewChallenge` — NewGame/NewChallenge internally call `SaveRun` at `Rules.swift:647`/`:662`, toast expected); `result == 1`: `save_run()` (`DGMatch.cpp:528 SaveRun(); Next=Title` — second SaveRun, matches original) → `onExitToTitle` (Title); `result == 2`: `seen_opening = true; retry = true` → `onRematch` (`RestartMainGame` → `Match`). No extra SaveRun in result==2, matches original. |
| 12 | `RetryFrom` / snapshot restore | `MatchUI.swift:2204-2217`; ref `DGMatch.cpp:526-529`, `:536-538` | PARTIAL (existing gap, out of G07 regression scope) | Original `Growth` line 526-529 restores `SnapBattle`/`SnapSearch`/`SnapPrev` when `RetryFrom != 0`. The port has no `RetryFrom` state or `SnapBattle/SnapSearch/SnapPrev` buffers (`grep` over `Sources/*.swift` finds none); the over path always does NewGame/NewChallenge. This predates G05/G06/G12 and is not introduced by the merge; noted as a remaining fidelity gap for a later unit (not edited; would need a new snapshot mechanism). |
| 13 | `CS_Battle_GameOver` ending rows via EventScene | `EventScene.swift:762-777,485-516` (read-only); `Scripts.json` | PASS (with patch request #1) | `AchieveEnding(1)` sets `G.endings` bit, `G.endings_run` bit, `dgProgress.endings`, `endingAchieved`, logs then `save_run()` at `:770` → **read-only finding**: original `DGScript.cpp:769` is `Sync(); U->Save()` (no toast/Run snapshot). Wrong toast on every game-over ending. Patch requested in §4. `ShowEnding`/`HideEnding` delegate to `EndingDirector` (`EndingScene.swift:332-399`); `HideEnding` completion clears `endingDelegated` and calls `done()`. `CS_Battle_GameOver` rows verified in `Resources/data/Scripts.json`: index 0 AchieveEnding 1, 1 ShowEnding T_ENDING_000 (FadeSeconds .3, Heading/Voice/Name), 2 FadeIn .5, 3 SetBGMVolume .3/.3, 4 Wait 2.0, 5 WaitNext, 6 HideEnding FadeSeconds .3 KeepBackSeconds .2. |
| 14 | `ShowGrowthScreen` / `ShowGrowthScreenLeftOnly` | `EventScene.swift:788-796` (read-only); `Scripts.json` (`CS_EVENT_100_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END02..END10`, `CS_Battle_Win:148 ShowLevelUp`, `CS_EVENT_010_00:33 ShowLevelUp`, `CS_Search_StartFromLose:10 ShowLevelUp`) | PARTIAL (out-of-scope gap, G04/H11) | EventScene only logs `onShowGrowth`; Flow/MatchUI never wire `onShowGrowth` (`grep`), so script-driven `ShowGrowthScreen`/`ShowGrowthScreenLeftOnly`/`ShowLevelUp` rows in late-game/challenge event scripts do not open Growth. Not used by `CS_Battle_GameOver`; `CS_Battle_Win:148`'s `ShowLevelUp` also currently no-ops in EventScene. Report only (EventScene is read-only for H03; owner G04/H11). |
| 15 | Autosave toast trigger points | `MatchUI.swift:514-521`, `462-512` (`save_run` at `:496`), `2208`, `2301`, `2316`; `SaveSystem.swift:47-50,59-63,70-84`; `ToastUI.swift:25-37,51-74,77-84,91-93` | PASS (logic) / PARTIAL (host, see #16) | Original `SaveRun` (`DGMatch.cpp:553-561`) = `Sync + Snap + U->Save() + if Mode==Match/Search SavedToast`. Real SaveRun checkpoints in the port after fixes: (a) match head `setupRound` `MatchUI.swift:496` (`DGMatch.cpp:124`), (b) win `setupAfterWin` `:2301` / lose `setupAfterLose` `:2316` (`DGSearch.cpp:168`), (c) NewGame `Rules.swift:647` / NewChallenge `Rules.swift:662` (`DGMatch.cpp:575/577`), (d) Growth over result==1 `MatchUI.swift:2208` (`DGMatch.cpp:528`). Growth (`:2436`, `:2538`), game-over bridge (`:2225`), and first help (`:1086`, `progress_save` only; original `DGMatch.cpp:215 U->Save`) are now/toast-free. `beginMatch` sets `g06RunInProgress`/`g06OwnsRuntime`/`g06ActiveSaveToast` before `setupRound` save (`:514-521`); `ToastUI.show(host:notSaved:)` reuses a live toast on the same host and the 2.65 s timer → Out → 0.31 s drop matches `DGMatch.cpp:553-560`. |
| 16 | Autosave toast lifetime across `over → Title` | `MatchUI.swift:2208-2210`, `244-265`; `FrontEnd.swift:781-789`, `Flow.swift:383-425`; `ToastUI.swift:91-93`; ref `DGMatch.cpp:528,553-561` | PARTIAL (G06 read-only disclosure) | On `result == 1` the port calls `save_run()` (`:2208`, triggers toast on the `BattleView` host) and immediately `onExitToTitle?()` → `Flow.showTitle()` → `clearStage()` → `battle = nil` / stage subviews removed → `BattleView.deinit`/`didMoveToWindow` → `cancelAll()` → `g06AutoSaveToastDismiss()` drops the live toast. In the original the toast is a Z90 overlay (`DGMatch.cpp:555-561`) owned above the match screen and stays 2.65 s across the switch to Title. G06-owned fix: host the toast above the stage (e.g. `StageVC.view`) or defer dismiss across `clearStage`; MatchUI code in scope is not the right place. Reported for G06 owner (H04). |
| 17 | GameMenu open/close/leave | `MatchUI.swift:766-1040`; ref `DGMenus.cpp:505-541` | PASS | Open guards `!cancelled, matchBegan, !ended, !menuPaused, !platformSuspended, gameMenuTree == nil, gameMenuConfirm == nil, phase != .over`; plays `OpenMenu` (UI); pauses `menuPaused`, hud `tickPaused` + interaction off, world paused, bar `dgPaused`/`isPaused`, `AudioEngine.setGamePaused(true)`; `TrickListButton` → `gameMenuOpenTrickList` (`:970`, click at `:855`), `SettingButton` → `onOpenSettings` (`:856-864`), `TitleButton` → confirm `SYS_05BTN_MNU_040` → `gameMenuLeave` → `onExitToTitle` (`:865-875`), `QuitButton` → confirm `SYS_05BTN_MNU_041` → Title stand-in (`:876-887`), `BackButton`/`onBackSwipe` → `gameMenuClose` (`:888-889`); focus `TrickListButton` (`:890`); plays `In` (`:891`). Close: `menuClosing`, `isUserInteractionEnabled = false`, `CancelSelected`, `Out` → `teardownGameMenu(resumeActions: true)` (unpause + resume held timers in order); Leave: `stopBGM(1)` then `Exit` (1.0 s) → teardown → transition. `cancelAll` (`:244-272`) ordering is idempotent (cancelled, timers, film/coin, pick overlays, `growthCleanup`, confirm dismiss, `trickListDismiss`, menu tree/confirm removal, firstHelp `closeNow`, toast clear, pausedActions, flags, fam overlays, `menuClosing = false`, hud unpause). No double-dismiss path found. Note: opening the menu during first-help/trick-list/loadingPause/fam overlays is not blocked by the guard, but the full-bounds overlay trees sit above the HUD and consume touches. |
| 18 | TrickList from GameMenu | `MatchUI.swift:970-1001`, `TrickListUI.swift:1-246`; ref `DGMenus.cpp:479-615` | PASS | `G06TrickListController(screenName:"WB_TrickList")`, ready records `seenRanks[100]` + `progress_save()` (no toast) and refreshes `TrickNewBadge`; added above `WB_GameMenu`; `tree.onBackSwipe` overridden → `trickListCtl?.handleBack()` (closes rank popup first, `TrickListUI.swift:225`); `onClose` clears controller, refreshes `TrickNewBadge`, refocuses `TrickListButton`; `trickListDismiss` nils `onClose` before close; `teardownGameMenu` + `cancelAll` dismiss safe. |
| 19 | First help HELP_000 | `MatchUI.swift:1077-1091`, `TipsUI.swift:46-115`; ref `DGMatch.cpp:215` | PASS | Scheduled `dgFast ? 0.2 : 0.55` after `presentBottleTray` (original `Calm + .5` with other overlays resetting Calm); guards `!cancelled, showTutorialOnStart, !dgFast, !dgProgress.firstHelp, phase == .bottles, choiceCtl != nil, !menuPaused, trickListCtl == nil, firstHelpCtl == nil, famHelpScope == nil, famTutorialScope == nil, !loadingPauseOpen, !ended`; sets `dgProgress.firstHelp = true` + `progress_save()` (no toast, matches `U->Save()`), opens `WB_TutorialDialog` `HELP_000_TITLE/TEXT`; `cancelAll` calls `firstHelpCtl?.closeNow()`. |
| 20 | LoadingPause / View Hand | `MatchUI.swift:1175-1180`, `3276-3335` (`loadingPausePresent` `:3276`, `BackButton` `:3299-3304`, `loadingPauseClose` `:3306`); ref `DGMatch.cpp:383-389` | PASS (deliberate U14 divergence disclosed) | Original `LoadingPause` hides `GameMenuOpenButton`, `StatusCheckButton`, `WB_ChoiseHandItem_Right` (and other overlays) while viewing the hand. Port intentionally keeps `GameMenuOpenButton` usable on the View Hand card screen (`U14 (1.0.1): MENU stays usable on the View Hand card screen during Femme's Deception`, vis 3; `onBack → gameMenuOpen`); hides `WB_ChoiseHandItem_Right` (`hideRight: true`) and `StatusCheckButton`; `handCtl.readOnly = true`, `close()` resets it (`MatchCards.swift:96`, close around `:265`); `loadingPauseBackScope` `WB_MainGame_StatusCheck` `BackButton` → `loadingPauseClose`; close restores `onPick`/`onPickGlass`/`onBack`. Opening the menu during View Hand pauses and returns to View Hand (needs Mac/simulator confirm, item in §7). |
| 21 | G07 in-match flows intact after merge | `MatchUI.swift:1419-1860`, `2721-2860` (`presentDrawOverlay` `:2721`, `drawDiscardPhase` `:2795`, `drawFinish` `:2848`), `3369-3465` (`pickGlass` `:3369`, `pickGlassTap` `:3434`, `pickGlassFinish` `:3441`); `MatchCards.swift`, `MatchWorld.swift`, `MatchFlowUI.swift` | PASS (static) / **PENDING ASSET** `MP_MainGame_RunSkill` | `presentCardsHand` (`:1419`) / `cardPicked` (`:1471`) / `runUseCard` (`:1502`, `card_needs_glass` → `pickGlass(guide:"SYS_BATTLE_GRASSCHOSEN", cancel:true)`, cancel → `cancelCardUse("pick-cancel")`) / `cardFilmThenUse` (`:1527`, `MatchFilmController`, Film0, `present(card:bCard:true,total: dgFast ? 0.45 : 0.9)`, back → `CancelSelected` + glass loop + `cancelCardUse("card-back")`) / `cardCommit` (`:1568`, coin flip, `drinkPickNext`) / `pickGlass` + tap + finish (`selectGlass`/`CancelSelected` once) / `drawDiscardPhase` (`need = max(0, min(over, G.hand_n - buzz.count))`, `hc.beginDiscard(need:kept:)`, `DG_DISCARD` hook) / `drawDiscardDone` / `drawFinish` / `presentDrawOverlay` all unchanged by H03. `MatchFilmController` still uses the run-skill stand-in: `Resources/img` has `t_maingame_runskillframe.png` (1) but `MP_MainGame_Runskill` = 0 and `T_PLAYER_*.mp4` = 0 → **PENDING ASSET** (same as G07 report). |
| 22 | `fadeLayer` reset across rounds | `MatchUI.swift:2157-2160`, `2634-2648`, `346-371` | PASS (static) | Set black only in `growthOverPick` right before leaving the over screen; rematch/next-level goes through `Flow.startMatch` → new `BattleView` (new `fadeLayer` alpha reset to clear), title goes through `clearStage()` removing all stage subviews. No stale black fade path found. |
| 23 | G06/G05/G12 merge regression on in-scope files | `MatchUI.swift`, `MatchCards.swift`, `MatchWorld.swift`, `MatchFlowUI.swift`; G06 `SaveSystem.swift:1-96`, `ToastUI.swift:1-93`; G05 `EndingScene.swift`, `EventScene.swift`; G12 `Rules.swift:578-610,629-663,1383-1489` | PASS (static) / **PENDING MAC** | Call sites compile-consistent by inspection: `save_run()`, `sync_progress()`, `progress_save()`, `g06NotifySaveRun()`, `g06ActiveSaveToast`, `g06AutoSaveToastDismiss()` exist with the signatures used (`Rules.swift:544,578,602`; `SaveSystem.swift:47-50`; `ToastUI.swift:25-37,91-93`); `ScriptLib.shared.script(_:)` returns `[ScriptCmd]?` and `ScriptCmd.kind/.name` exist (`ScriptParser.swift:14-20,186`); `EndingDirector.shared.presentGameOverEnding(onDone:) -> Bool` (`EndingScene.swift:417`). No Swift compiler on this host → real type-check/compile pending Mac. |

## 3. Fixes made (in scope: `Sources/MatchUI.swift` only)

### Fix 1 — Growth(over) cut logic after the game-over ending (`bEndBack` / `bCut` / `bOnly`)

Reference `DGMatch.cpp:508-510`:
```cpp
const bool bCut = bOver && bEndBack, bOnly = bCut && G.challenge && Retry.IsEmpty(); bEndBack = false;
if (!bCut) S->Play(TEXT("FadeIn")); if (bOnly) S->Show(TEXT("VerticalBox_67"), false);
... Wait(bCut ? .2f : .7f);
if (!bOnly && S.IsValid()) { /* rows, apply_xp, Sync, U->Save, gauge loop */ }
```
`bEndBack` is set true at the end of `HideEnding` (`DGScript.cpp:932`) and cleared by `ShowEnding` (`:918`) and by `Growth` (`:508`).

Port before: no `bEndBack`/`bCut`/`bOnly`; `growth()` unconditionally played `FadeIn`, always waited 0.7 s, and `growthOpen()` always built the 4 `WB_GameOver_StatusUp` rows, always called `apply_xp()`, always showed `SkipButton`, and always ran the XP gauge loop; `VerticalBox_67` was never hidden.

Port after:
- `MatchUI.swift:43` — `MatchGrowthBox.bOnly` flag.
- `MatchUI.swift:184-185` — `private var bEndBack = false` on `BattleView` ("true once HideEnding completed; Growth over consumes it").
- `MatchUI.swift:2198-2204` — `gameOverCut` (script path = `postMatchEvent != nil` and `CS_Battle_GameOver` contains op `HideEnding`) and `showGrowth(cut:)` setting `self.bEndBack = cut` before calling `growth(bOver: true)`.
- `MatchUI.swift:2234-2237` — script path calls `showGrowth(gameOverCut)`.
- `MatchUI.swift:2247-2249` — fallback path: `presentGameOverEnding(onDone: { showGrowth(true) })`, or `showGrowth(false)` if the overlay cannot be shown.
- `MatchUI.swift:2377-2380` — `growth()` computes `bCut = bOver && bEndBack`, `bOnly = bCut && G.challenge && retry.isEmpty()`, then `bEndBack = false` (placed after the `!bOver && G.run_xp <= 0` early return, matching original statement order).
- `MatchUI.swift:2402-2410` — `if !bCut { h.play("FadeIn", scope: sc) }`; `if bOnly { h.setVis(sc, "VerticalBox_67", 1) }` (vis 1 = collapsed; `WB_GameOver.json` has `VerticalBox_67` visible by default and wrapping the gauge/status root); `udgGaugeInit` still runs before the wait (original line 509); delay `dgFast ? 0.05 : (bCut ? 0.2 : 0.7)`; log adds `bCut/bOnly`.
- `MatchUI.swift:2415-2420` — `growthOpen()`: `if box.bOnly { dgLog("Growth: bOnly skip rows/apply_xp/gauge loop\n"); growthAfterXp(box); return }` → skips rows / `apply_xp` / `SkipButton` / `ExpGauge_Loop` / gauge loop, still does `Sync + U->Save` (now `sync_progress(); progress_save()`) and opens `WB_Choise` (`DGMatch.cpp:524-525`). Note `bOnly` implies `bOver == true` (definition), so the over choice branch in `growthAfterXp` is always taken.

Effect: non-challenge game over (or challenge with a non-empty Retry) now fades in directly over the black ending backdrop (no `FadeIn` re-animation) and waits 0.2 s; challenge run after an ending (`G.challenge && Retry.IsEmpty()`) additionally hides `VerticalBox_67` and skips rows/`apply_xp`/gauge loop while still saving progress and showing the choice. Normal non-over Growth is unchanged (FadeIn, 0.7 s).

### Fix 2 — Silent progress saves for Growth and the game-over bridge

Reference: `DGMatch.cpp:516` `apply_xp(); Sync(); U->Save();` and `:524` `Sync(); U->Save();` — `UDGUI::Save()` (`DGUI.cpp:455`) only saves; unlike `SaveRun` (`DGMatch.cpp:553-561`) it takes no Run snapshot and shows no `SavedToast`. `DGMatch.cpp:150` has no `SaveRun` at all.

Port before: `MatchUI.swift` called `save_run()` at:
- `ccb606a:2416` (Growth after `apply_xp`),
- `ccb606a:2517` (Growth after gauge / before non-over Ok or over choice),
- `ccb606a:2217` (game-over bridge `finishGameOverState`).

Each of those fired `g06NotifySaveRun()` (autosave toast where none exists in the original) and overwrote `dgProgress.run`/`runChallenge` with a snapshot the original does not take at those points.

Port after:
- `MatchUI.swift:2434-2437` — `sync_progress(); progress_save()` after `apply_xp()` (was `save_run()`).
- `MatchUI.swift:2535-2539` — `sync_progress(); progress_save()` in `growthAfterXp` (was `save_run()`).
- `MatchUI.swift:2223-2226` — `sync_progress(); progress_save()` in `finishGameOverState` (was `save_run()`).

`save_run()` retained where the original really calls `SaveRun`: `:496` (match head, `DGMatch.cpp:124`), `:2208` (over result==1, `DGMatch.cpp:528`), `:2301` (SearchSetup win, `DGSearch.cpp:168`), `:2316` (SearchSetup lose, `DGSearch.cpp:168`), plus `Rules.swift:647/662` inside `native_new_game`/`native_new_challenge` (`DGMatch.cpp:575/577`). Result==2 path (rematch) still has no extra SaveRun (NewGame/NewChallenge internal SaveRun only), matching original line 530.

### Unified diff (base `ccb606a` `Sources/MatchUI.swift`) — 35 insertions, 10 deletions, net +25 lines

```diff
--- a/Sources/MatchUI.swift (ccb606a)
+++ b/Sources/MatchUI.swift
@@ -41,4 +41,5 @@
     var bOver = false
     var bLeftOnly = false
+    var bOnly = false     // DGMatch.cpp:508 bOnly (challenge after an ending): skip rows/apply_xp/gauge
     var retry = ""
     var scope: WBNodeView?
@@ -181,4 +182,6 @@
     private var ended = false
     private var growthBox: MatchGrowthBox?
+    // DGMatch.cpp:508/509 + DGScript.cpp:932: true once HideEnding completed; Growth over consumes it.
+    private var bEndBack = false
     // Pause menu (U14: UDGGameMenu / WB_GameMenu)
     private var gameMenuTree: WBTreeView?
@@ -2193,6 +2196,10 @@
                 // commands to it; the non-script fallback drives presentGameOverEnding directly).
                 let flags: [String: Double] = ["bOverkill": 0, "bSealed": 0]
-                let showGrowth = { [weak self] in
+                // DGMatch.cpp:508 bCut = bOver && bEndBack. HideEnding (DGScript.cpp:932) sets bEndBack on the
+                // script path; the EndingDirector fallback sets the same cut when its HideEnding completes.
+                let gameOverCut = (postMatchEvent != nil) && (ScriptLib.shared.script("CS_Battle_GameOver")?.contains { $0.kind == .op && $0.name == "HideEnding" } ?? false)
+                let showGrowth = { [weak self] (cut: Bool) in
                     guard let self = self, !self.cancelled else { return }
+                    self.bEndBack = cut
                     self.growth(retry: "", bLeftOnly: false, bOver: true) { [weak self] result in
                         guard let self = self, !self.cancelled else { return }
@@ -2215,5 +2222,7 @@
                     // Fallback only if the script was unavailable or did not reach it.
                     if ((G.endings >> 1) & 1) == 0 || !dgProgress.endings.contains(1) { progressionAchieveEnding(1) }
-                    save_run()
+                    // DGMatch.cpp:150 has no SaveRun here (AchieveEnding / Growth use Sync + U->Save, no toast).
+                    sync_progress()
+                    progress_save()
                     rules_trace("game_over ending=1")
                     dgLog("Match: game over ending=1 lives=\(G.lives) run_xp=\(G.run_xp) xp=\(G.xp)\n")
@@ -2225,5 +2234,5 @@
                     postMatchThen(["CS_EVENT_020_00", "CS_Battle_GameOver"], flags: flags) { [weak self] in
                         finishGameOverState()
-                        showGrowth()
+                        showGrowth(gameOverCut)
                     }
                 } else {
@@ -2236,6 +2245,6 @@
                     AudioEngine.shared.musicLevel(1, duration: 0.5)
                     finishGameOverState()
-                    if !EndingDirector.shared.presentGameOverEnding(onDone: showGrowth) {
-                        showGrowth()
+                    if !EndingDirector.shared.presentGameOverEnding(onDone: { showGrowth(true) }) {
+                        showGrowth(false)
                     }
                 }
@@ -2366,4 +2375,8 @@
             return
         }
+        // DGMatch.cpp:508: bCut = bOver && bEndBack; bOnly = bCut && G.challenge && Retry.IsEmpty(); bEndBack = false.
+        let bCut = bOver && bEndBack
+        let bOnly = bCut && G.challenge && retry.isEmpty()
+        bEndBack = false
         guard let h = hud else { dgLog("Growth: no hud\n"); done(bOver ? 1 : 0); return }
         growthCleanup()
@@ -2371,4 +2384,5 @@
         box.bOver = bOver
         box.bLeftOnly = bLeftOnly
+        box.bOnly = bOnly
         box.retry = retry
         box.L0 = G.p_level
@@ -2386,14 +2400,23 @@
         h.setVis(sc, "SkipButton", 1)
         if !bOver { h.setVis(sc, "BK", 1) }
-        h.play("FadeIn", scope: sc)
+        // DGMatch.cpp:508: if (!bCut) S->Play(FadeIn); if (bOnly) S->Show(VerticalBox_67, false).
+        if !bCut { h.play("FadeIn", scope: sc) }
+        if bOnly { h.setVis(sc, "VerticalBox_67", 1) }
         let gauge = h.find(sc, "WB_GameOver_Gauge")
         box.gauge = gauge
         udgGaugeInit(gauge, xp: box.X0, level: box.L0, diff: G.difficulty)
-        dgLog("Growth: open bOver=\(bOver) bLeftOnly=\(bLeftOnly) L0=\(box.L0) X0=\(box.X0) run_xp=\(G.run_xp) xp=\(G.xp) coins=\(G.coins) lives=\(G.lives) diff=\(G.difficulty)\n")
-        gAfter(dgFast ? 0.05 : 0.7, box) { [weak self] in self?.growthOpen(box) }
+        dgLog("Growth: open bOver=\(bOver) bLeftOnly=\(bLeftOnly) bCut=\(bCut) bOnly=\(bOnly) L0=\(box.L0) X0=\(box.X0) run_xp=\(G.run_xp) xp=\(G.xp) coins=\(G.coins) lives=\(G.lives) diff=\(G.difficulty)\n")
+        // DGMatch.cpp:509: Wait(bCut ? .2f : .7f).
+        gAfter(dgFast ? 0.05 : (bCut ? 0.2 : 0.7), box) { [weak self] in self?.growthOpen(box) }
     }
 
     private func growthOpen(_ box: MatchGrowthBox) {
         guard let h = hud, let sc = box.scope else { return }
+        if box.bOnly {
+            // DGMatch.cpp:510-523: bOnly skips rows / apply_xp / SkipButton / gauge loop; straight to Sync + U->Save + choice.
+            dgLog("Growth: bOnly skip rows/apply_xp/gauge loop\n")
+            growthAfterXp(box)
+            return
+        }
         // the four values of the level stand there from the start; a level gained puts arrows and new numbers beside them
         let cats = ["SYS_05BTN_MNU_020", "SYS_05BTN_MNU_022", "SYS_05BTN_MNU_023", "SYS_05BTN_MNU_021"]
@@ -2410,6 +2433,7 @@
         }
         let gained = apply_xp()
+        // DGMatch.cpp:516: apply_xp(); Sync(); U->Save() — progress-only save, no SaveRun/toast.
         sync_progress()
-        save_run()
+        progress_save()
         box.X1 = G.xp
         box.curX = box.X0
@@ -2511,6 +2535,7 @@
     private func growthAfterXp(_ box: MatchGrowthBox) {
         guard let h = hud, box.active else { return }
+        // DGMatch.cpp:524: Sync(); U->Save() — progress-only save, no SaveRun/toast.
         sync_progress()
-        save_run()
+        progress_save()
         rules_trace("growth end")
         let env = ProcessInfo.processInfo.environment
```

(Exact machine-generated copy of this diff saved at `%TEMP%\opencode\h03\matchui_diff.patch`; line numbers verified against `native\Sources\MatchUI.swift`, which differs from the pre-edit `Sources\MatchUI.swift` only by these hunks.)

## 4. Read-only patch request — `Sources/EventScene.swift:770` (owner G04/H11)

Finding: `AchieveEnding` calls `save_run()` where the reference only syncs and saves progress.

Reference `DGScript.cpp:769`:
```cpp
if (C == TEXT("AchieveEnding")) { const int32 N = O.F(0, TEXT("ID")); G.endings |= 1 << N; G.endings_run |= 1 << N; U->Progress->Endings.AddUnique(N); if (N >= 10 && !U->Progress->bChallengeUnlocked) ...; Sync(); U->Save(); return true; }
```
`U->Save()` is `UDGUI::Save()` (`DGUI.cpp:455`) — no `SavedToast`, no Run snapshot. `EventScene.swift:762-771`:
```swift
        case "AchieveEnding":
            ...
            dgLog("EventScene: AchieveEnding \(n) endings=\(G.endings) run=\(G.endings_run)\n")
            save_run()
            done(); return true
```
Effect: every script `AchieveEnding` (including `CS_Battle_GameOver` row 0 on every game over, and all event-script endings) fires a spurious `WB_AutoSaveToast` through `g06NotifySaveRun()` and overwrites the Run snapshot. With H03 Fix 2 applied, this is the last spurious toast left in the game-over path.

Requested diff (not applied — `EventScene.swift` is read-only for H03):
```diff
--- a/Sources/EventScene.swift
+++ b/Sources/EventScene.swift
@@ -767,7 +767,9 @@
             if n >= 10 { dgProgress.challengeUnlocked = true }
             if !endingAchieved.contains(n) { endingAchieved.append(n) }
             dgLog("EventScene: AchieveEnding \(n) endings=\(G.endings) run=\(G.endings_run)\n")
-            save_run()
+            // DGScript.cpp:769: Sync(); U->Save() — progress-only save, no SaveRun/toast.
+            sync_progress()
+            progress_save()
             done(); return true
```
(`sync_progress()` at `Rules.swift:578`, `progress_save()` at `Rules.swift:544`, both global functions already in the same module.) Note the game-over bridge already force-syncs progress in `finishGameOverState` (`MatchUI.swift:2225`), so even before this patch the persisted progress is correct; the only defect left is the toast + Run snapshot.

## 5. Disclosures (not edited — out of editable scope or deliberate prior decisions)

1. **G06 autosave toast host (`ToastUI.swift`, `SaveSystem.swift`; read-only):** toast lives on the `BattleView` host (`g06ActiveSaveToast`), so `over → result=1 → SaveRun → onExitToTitle` drops the toast immediately in `clearStage()`/`cancelAll()`/`g06AutoSaveToastDismiss()` (`MatchUI.swift:244-272`, `Flow.swift:383-425`, `FrontEnd.swift:782`). Original `WB_AutoSaveToast` is a top-level overlay (`DGMatch.cpp:555-561`) and remains visible ~2.65 s over the title screen. Fix belongs to G06 (host above stage or delay dismiss across stage clear). MatchUI's `:2208` SaveRun is the correct original call site.
2. **U14 View Hand pause divergence (deliberate, `MatchUI.swift:1175-1180`, `3140-3186`):** `GameMenuOpenButton` stays usable on the View Hand card screen (1.0.1 change per comment); original `DGMatch.cpp:385` collapses it. Everything else (`StatusCheckButton` hidden, `WB_ChoiseHandItem_Right` hidden, `readOnly` hand, BackButton closes) matches. Needs a visual/simulator check in §7.
3. **`ShowGrowthScreen` / `ShowGrowthScreenLeftOnly` / `ShowLevelUp` script ops:** `EventScene.swift:788-796` only logs through `onShowGrowth`, which Flow/MatchUI never set; late-game/challenge event scripts (`CS_EVENT_100_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END02..END10`, `CS_Battle_Win:148`, `CS_EVENT_010_00:33`, `CS_Search_StartFromLose:10`) therefore do not open Growth from those rows. Not part of the `CS_Battle_GameOver` path audited here; reported for G04/H11.
4. **`RetryFrom` snapshot restore (`DGMatch.cpp:526-529`):** port has no `RetryFrom` / `SnapBattle` / `SnapSearch` / `SnapPrev` mechanism; Growth over always does NewGame/NewChallenge. Pre-existing gap, unchanged by this merge.
5. **Win/lose SearchSetup ordering (cosmetic):** port plays `SwitchPhase` after `search_begin` and calls `save_run()` after `searchMusic`; original does SE before `level_won` and SaveRun before `SearchMusic` (`DGSearch.cpp:166-170`). State written is identical (verified field order in `setupAfterWin`/`setupAfterLose`), only SE/BGM start ordering may differ by a frame.
6. **Challenge unlock via `AchieveEnding`:** `EventScene.swift:767` sets `dgProgress.challengeUnlocked = true` for `n >= 10`; `MatchUI.swift` game-over uses ending id 1 and never touches it. Consistent.
7. **`MatchFilmController` run-skill stand-in:** `MP_MainGame_Runskill` absent from manifest → PENDING ASSET (unchanged from G07).

## 6. Static checks (run on Windows RDP, 2026-12-26)

- **Swift syntax parse (tree-sitter 0.27.0 + tree-sitter-swift 0.7.4, Python 3.12.10):** `python %TEMP%\opencode\g07\parse_check.py` over `C:\agent-kit\Sources\*.swift` after edits:
  `parsed 49 swift files, 1236168 bytes, files_with_errors=0`
  (Parse-only; **not** a type-check. `xcrun swiftc -parse Sources/*.swift` remains PENDING MAC.)
- **JSON data:** `json_check.py` → `json checked 365 bad 0`.
- **Manifest / asset counts unchanged by H03:** `manifest_check.py` → `manifest lines 1372`, `MP_MainGame_Runskill: 0`, `T_PLAYER_\w+\.mp4: 0`, `DG_Pick: 0`, `M_UI_BurnFireField: 0`, `ChromaKey: 0`, `t_choise_\w+\.png: 15`, `t_num_10: 1`, `t_maingame_runskillframe: 1`, `WB_MainGame_Board\w*\.json: 4`, `\.mp4$: 62`, `wb json 99` (sampled WB screens `WB_MainGame_RunSkill.json`, `WB_Common_TrickCancelButton.json`, `WB_Common_SkipButton.json`, `WB_MainGame_StatusCheckButton.json`, `WB_MainGame_SelectGlassGuide.json`, `WB_MainGame_Board*.json`, `WB_Choise.json`, `WB_CardBurnFX.json`, `WB_Boot.json` all parse true).
- **Diff scope check:** `Sources/MatchUI.swift` vs `native\Sources\MatchUI.swift` diff (pre-edit base) contains exactly the hunks in §3 — no other file was modified by H03 (`MatchCards.swift`, `MatchWorld.swift`, `MatchFlowUI.swift`, read-only files untouched; G07's own edits to `MatchFlowUI.swift`, `BarView.swift`, `BarRenderer.swift` remain as verified in `G07_MATCH_ASSET_FIDELITY.md`).
- **No compiler / simulator on this host:** `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, simulator run and device build are **PENDING MAC** (wave-4 on the full build host).

## 7. Mac wave-4 regression checklist (PENDING MAC)

Prereqs: clean parse `xcrun swiftc -parse Sources/*.swift`; compile `sh build.sh simulator` (or Xcode simulator build of the workspace); use `Scripts.json`-driven path (`postMatchEvent` wired via Flow) unless a case says "fallback". Useful debug env already in code: `DG_SCREEN`, `DG_STEP`, `DG_CHOICE=left|right`, `DG_GROWTH_SKIP`, `DG_OK`, `DG_FAST`/`dgFast`.

1. **Win → script → SearchSetup → Growth non-over → next match:** win a round (first win: `CS_EVENT_010_00`; later: `CS_Battle_Win`). Expect: coins + `GainCoins`, script rows play, log `search_setup win`, **one** autosave toast (SearchSetup `save_run`), `WB_GameOver` fades in (FadeIn visible), waits ~0.7 s, 4 status rows, XP gauge ticks with `ExpGauge_Loop`, level-up arrows + `StatUp`/`LevelUp`/`LevelCountUp`, SkipButton works, `ExpGauge_Stop`, `WB_LevelUpOk` (no HelpNav) → Ok fades Growth out → next match starts (Search stand-in). **No** toast on Growth open/close. Shot: Growth rows + gauge mid-tick; shot: WB_LevelUpOk; log lines `Growth: open ... bCut=false bOnly=false`, `Growth: apply_xp ...`, `Growth: closed (non-over)`.
2. **Lose, lives > 0 → CS_Battle_Lose → SearchSetup(false) → Growth → next match:** lose a round with lives ≥ 2. Expect `search_setup lose`, one toast, Growth non-over, next match. Shot: Growth after lose.
3. **Game over script path (lives 0, normal run):** lose with 1 life remaining. Expect: `CS_EVENT_020_00` comic rows (or gate/tap-through), then `AchieveEnding(1)` (no extra toast — check `EventScene` patch applied; if not yet applied, expect 1 spurious toast here, note it), `ShowEnding T_ENDING_000` WB_Ending card, tap Next → `FadeIn .5` + BGM .3 + 2.0 s hold → WaitNext → `HideEnding .3/.2` → black → `WB_GameOver` **without** FadeIn re-animation, status rows visible (non-challenge), gauge ticks, Growth over choice `WB_Choise` left `SYS_05BTN_END_000` / right `SYS_05BTN_TTL_000`. Choose left (`DG_CHOICE=left`): FadeOut .5 + 1.0 s + black → `NewGame` SaveRun (toast **intended** here; note G06 host drop disclosure if it vanishes with `DS_GL_TITLE`) → Title. Logs: `Growth: open ... bCut=true bOnly=false`, `Growth: closed (over) result=1`. Shots: WB_Ending card, Growth over choice, Title after.
4. **Game over → retry (`DG_CHOICE=right`):** same as #3 but pick right → `NewGame` internal SaveRun (toast intended), then rematch (`seen_opening=true`, `retry=true`), Growth closed `result=2`, no extra SaveRun. Shot: rematch HUD.
5. **Game over fallback path:** force `postMatchEvent = nil` (or run before G04 gate) and lose last life. Expect stand-in audio then `presentGameOverEnding` (`T_ENDING_000` hold continuation) → Growth over with `bCut=true` (same visual as #3: no FadeIn, 0.2 s). If `EndingDirector` overlay cannot present, Growth opens immediately with `bCut=false` (FadeIn + 0.7 s).
6. **Challenge game over (`bOnly`):** unlock challenge + start challenge run (or set `G.challenge=true` via debug/known state), reach lives 0 and finish ending. Expect: `WB_GameOver` appears with title/gradient only, **`VerticalBox_67` collapsed** (no gauge/status rows), no `FadeIn`, ~0.2 s wait, **no** rows/`apply_xp`/`ExpGauge`, then `WB_Choise`; `Log: Growth: open ... bCut=true bOnly=true` and `Growth: bOnly skip rows/apply_xp/gauge loop`; progress still saved (`progress_save`), no autosave toast at growth (only the intended SaveRun after NewChallenge / result==1). Shots: challenge over screen without gauge, WB_Choise, Title.
7. **Draw → rematch:** reach a draw round. Expect `CS_Battle_Draw`, coins, return to match (new round), no Growth, no leftover black `fadeLayer`; log `Match: result ...` absent Growth lines.
8. **Autosave toast matrix:** verify toast (WB_AutoSaveToast, ~2.65 s, reuse on rapid saves) appears **only** at: match head (new match/rematch start), SearchSetup win/lose, NewGame/NewChallenge, Growth over result==1. Verify **no** toast at Growth open/close, game-over bridge, `AchieveEnding` (with §4 patch), first help `HELP_000`. Verify the `over result==1 → Title` toast (known G06 host limitation: may vanish on `clearStage`; record actual behavior).
9. **GameMenu during every phase:** open via GameMenuOpenButton / BackSwipe during bottles, card fan, pick-glass guide, card film, coin flip, discard overlay, famRule, drink loop, fam tutorial/help overlays. Expect: `OpenMenu` SE, world/AudioEngine/hud paused, `TrickListButton` focused; BackButton/BackSwipe → `CancelSelected` + Out (0.2 s) → unpause and timers resume; SettingButton opens settings; TitleButton → confirm (`SYS_05BTN_MNU_040`) → stopBGM(1) + Exit (1.0 s) → Title; QuitButton → confirm → Title stand-in. No double-dismiss/crash; no menu open in `.over`. Logs: `Match: GameMenu open ...`, `Match: GameMenu back ...`.
10. **TrickList from GameMenu:** open TrickList → 10 cards, first focus lowest unseen, description panel, rank popup on card press, Back closes popup then list (not the menu), `TrickNewBadge` refreshes on return, TrickListButton refocused; `seenRanks[100]` persisted via `progress_save` **without** toast. Also open during View Hand LoadingPause and close; GameMenu remains consistent.
11. **First help HELP_000:** fresh save, first match, bottles phase: after ~0.55 s (non-fast) `WB_TutorialDialog` HELP_000 appears once (OpenInfoPanel SE), saved `firstHelp=true` without toast, does not reappear next match; closing it resumes bottles; opening GameMenu before it fires suppresses it; `cancelAll` clean.
12. **View Hand LoadingPause (U14 divergence):** press HandCheckButton → hand cards visible read-only, `GameMenuOpenButton` visible/usable, `StatusCheckButton` hidden, right-hand choise item hidden; Back closes back to famRule/bottles; opening GameMenu from View Hand then Back returns to View Hand with cards still read-only and usable; selecting a card is blocked while read-only; after close, card picking works again.
13. **G07 in-match flows quick pass (regression):** present hand cards, pick glass (cancel/select one `SelectGlass`/`CancelSelected`), card film (`MatchFilmController`, stand-in — `MP_MainGame_Runskill` PENDING ASSET), card commit + coin flip, discard overlay (`DG_DISCARD`, need = over − kept), draw overlay → draw finish; all taps/SE/focus behave as in G07 report.
14. **Save/snapshot sanity after fixes:** after a Growth non-over with level-up, kill/relaunch mid-run (or inspect `dgProgress` in debug): `level/totalXP/coins/gameLevel/round/difficulty` updated by `sync_progress(); progress_save()`, while `dgProgress.run/runChallenge` still reflect the last real `SaveRun` (match head / SearchSetup / NewGame) — i.e. Growth no longer overwrites the Run snapshot. Verify Title "Continue" still restores the last real run.

### Required screenshots (Mac wave-4, simulator)

- `H03_01_win_growth_nonover_rows_gauge.png` — Growth non-over rows + gauge mid-tick.
- `H03_02_win_levelupok.png` — `WB_LevelUpOk` without HelpNav.
- `H03_03_gameover_ending_card.png` — `WB_Ending` T_ENDING_000.
- `H03_04_gameover_growth_over_choice.png` — Growth over after ending (no FadeIn), `WB_Choise` left/right labels.
- `H03_05_challenge_gameover_bonly_no_gauge.png` — challenge over Growth with `VerticalBox_67` hidden.
- `H03_06_gamemenu_pause.png` — GameMenu over paused match (TrickListButton focused).
- `H03_07_tricklist_rank_popup.png` — TrickList rank popup then Back flow.
- `H03_08_first_help_help_000.png` — HELP_000 tutorial dialog on first match.
- `H03_09_viewhand_loadingpause_menu.png` — View Hand card screen with MENU usable (U14).
- `H03_10_autosave_toast_checkpoint.png` — WB_AutoSaveToast during a real SaveRun checkpoint.

## 8. Summary

- Audited the G07 match integration at base `ccb606a` against `DGMatch.cpp`, `DGScript.cpp`, `DGSearch.cpp`, `DGMatchUI.cpp`, `DGUI.cpp` and `Scripts.json`.
- Fixed two in-scope gaps in `Sources/MatchUI.swift` (25 net new lines, exact diff in §3):
  1. restored `bEndBack` / `bCut` / `bOnly` semantics in Growth(over) after the game-over ending (no FadeIn + 0.2 s wait when cut; hide `VerticalBox_67` and skip rows/`apply_xp`/SkipButton/gauge loop for challenge runs after an ending);
  2. replaced three misused `save_run()` calls (Growth open/close, game-over bridge) with `sync_progress(); progress_save()` so they no longer show autosave toasts or overwrite the Run snapshot.
- Requested one read-only patch: `EventScene.swift:770` `save_run()` → `sync_progress(); progress_save()` (G04/H11) — the remaining spurious toast in the game-over path.
- Disclosed: G06 autosave toast host drop on `over → Title`; U14 View Hand GameMenu divergence; unwired `ShowGrowthScreen(LeftOnly)`/`ShowLevelUp` script ops; missing `RetryFrom` snapshot restore; cosmetic SearchSetup SE/save ordering; `MP_MainGame_Runskill` still PENDING ASSET.
- Static verification: 49/49 Swift files tree-sitter parse clean (0 errors, 1,236,168 bytes), 365/365 JSON OK, manifest counts unchanged.
- **PENDING MAC:** `xcrun swiftc -parse Sources/*.swift`, simulator build, all 14 wave-4 regression cases and the 10 screenshots in §7. No runtime/compile evidence is claimed from this Windows host.
