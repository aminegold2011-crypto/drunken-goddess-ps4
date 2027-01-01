# H12 — G08 flow transitions / overlay lifecycle audit

- **Unit:** H12 (overall-fidelity follow-up; not a G package, not counted in task4 X/20)
- **Owner:** agent-12 (G08 owner)
- **Canonical base:** main `ccb606a` (workspace `Sources` refreshed to `ccb606a`; G01–G14 merged except G03)
- **Date:** 2026-12-26
- **Status:** Source audit + minimal Flow fixes complete on Windows (static checks pass). **Swift compile / simulator / device runtime verification PENDING MAC.**
- **Files modified:** `Sources/Flow.swift` ONLY.
- **Read-only files inspected:** `EventScene.swift`, `EndingScene.swift`, `CreditsScene.swift`, `MatchUI.swift`, `MatchFlowUI.swift`, `MatchCards.swift`, `MatchWorld.swift`, `FrontEnd.swift`, `SettingsUI.swift`, `WBView.swift`, `Widgets.swift`, `MovieView.swift`, `BarView.swift`, `Walk.swift`, `SearchScene.swift`, `SearchStageView.swift`, `ScriptRuntime.swift`, `PlatformLifecycle.swift`, G06 UI controllers.
- **Not touched:** `dgRemoteTouch` (H10), `DG_SCREEN` ending/credits cases (H11), search/match logic, `.agent/queue.json`, `.agent/current-task.json`, task-progress files, GitHub/remotes/uploads.

---

## 1. Fixes made (all in `Sources/Flow.swift`)

### H12-F1 — `clearStage()` now drops G14 deferred work and stale runner-pause snapshot

- **Location:** `Sources/Flow.swift:406-411` (new lines 408–411 inside `clearStage()`).
- **Change:**
  - `dgRunnerWasRunning = false`
  - `dgDeferred.removeAll()`
- **Why (evidence):**
  - `after(_:_:)` (`Flow.swift:431-445`) and `animate(_:_:then:)` (`Flow.swift:448-468`) append closures to `dgDeferred` while `PlatformLifecycle.shared.suspended`; `dgPlatformSuspend()` (`Flow.swift:1581-1588`) sets `dgRunnerWasRunning = true` and pauses `runner`.
  - Before this fix `clearStage()` cancelled/released the screen's runner but left `dgRunnerWasRunning` and `dgDeferred` populated. A clear while suspended (or after a suspend snapshot) could leave a stale `dgRunnerWasRunning` flag that later resumes a new screen's runner on `dgPlatformResume()` (`Flow.swift:1589-1593`), and the old screen's deferred closures/views stayed retained until resume even though their `screenToken` guard made them dead work.
  - Resetting both in `clearStage()` keeps G14 resume hooks working for the live screen while ensuring the outgoing screen cannot retain closures or resume a runner it no longer owns.

### H12-F2 — `showWalkOpening()` guide FadeOut closure no longer retains its own `WBTreeView`

- **Location:** `Sources/Flow.swift:851-855` (line 854).
- **Change:**
  - Before: `guide.play("FadeOut", done: { guide.removeFromSuperview() })`
  - After: `guide.play("FadeOut", done: { [weak guide] in guide?.removeFromSuperview() })`
- **Why (evidence):**
  - `WBTreeView.play(...)` (`WBView.swift:1677-1684`) appends an `AnimPlay` containing `done` to `guide.plays`; a strong capture of `guide` creates the cycle `guide -> plays -> done -> guide`.
  - If the screen is cleared while the FadeOut animation is still running (or the guide is removed from the stage before the animation completes), `WBTreeView.tick` never reaches its `doneFns`/`plays.remove(at:)` cleanup for that animation and the guide tree leaks. The weak capture lets the guide deallocate normally.

### H12-F3 — `showWalkOpening()` subtitle typing callback no longer keeps `StoryText`/`StageVC` alive after screen clear

- **Location:** `Sources/Flow.swift:898-903` (typing completion closure inside `showWalkOpening()`).
- **Change:**
  - Outer `text.startTyping(cps: 14)` callback now captures `[weak self, weak text]` and guards both.
  - Nested `self.after(1.0)` callback captures `[weak self, weak walk, weak text]` and uses `text?.stop()` / `text?.storyLines = []`.
- **Why (evidence):**
  - `StoryText.startTyping` stores `onTyped` (`Widgets.swift:154-176`) and creates a repeating 1/30 s Timer that weakly references the text. The previous closure strongly captured both `self` and `text`, giving a `StoryText -> onTyped -> StoryText` cycle plus a strong `StageVC` capture until typing completed.
  - If `clearStage()` removed the walk subtitle mid-typing, the detached text/timer would keep running until the full line typed out, and then schedule `self.after(1.0)` against the *new* screen token (the callback would still be saved by the later `walkVC === walk` check, but it is stale work after a screen transition). With weak captures, the text deallocates on stage removal, `StoryText.deinit` (`Widgets.swift:205`) invalidates its timer, and no stale callback is scheduled.
  - Normal in-scene behavior is unchanged because both references are alive until the line finishes.

### H12-F4 — `presentEvent()` cleans up a missing-script `EventScene` instead of leaving it mounted

- **Location:** `Sources/Flow.swift:1528-1540` (new lines 1533–1539 inside `presentEvent()`).
- **Change:** On `scene.run(...) == false`, capture `let stillMounted = scene.superview != nil` before clearing ownership, and if it is still mounted clear `scene.onEventFinished = nil` and call `scene.cancel()`.
- **Why (evidence):**
  - `EventScene.run()` (`EventScene.swift:134-147`) sets `rt.onFinish` and calls `ScriptRuntime.start`; for a missing script, `ScriptRuntime.start` calls `finishRoot()` (`ScriptRuntime.swift:238-241, 267-279`) which **does** synchronously fire `rtFinished` and `rt.onFinish` -> `EventScene.scriptDone` (`EventScene.swift:207-216`).
  - `presentEvent` added `scene` to `stage` and set `current = scene` before calling `run` (`Flow.swift:1524-1527`). On failure the old code only nil'd `eventScene`/`current`; it never removed or cancelled `scene`. Unless the finish callback replaced the stage (debug `event`/`ending` returning to title) or `preserveStage` cancelled the scene in its completion closure (`Flow.swift:1512-1516`), the finished `EventScene` remained as an orphan stage subview with no owner.
  - The cleanup is conditional on `scene.superview != nil`: when `onEventFinished` already transitioned away (`showTitle()`/`clearStage()` or next `presentEvent`) or the preserveStage path already called `scene.cancel()`, the superview is nil and the new code does nothing, so it cannot disturb a freshly built screen or its audio.
  - `EventScene.cancel()` (`EventScene.swift:150-158`) stops the runtime, runs `resetPresentation()` (`EventScene.swift:160-205`), ends event audio and removes the view. Calling it after `scriptDone` already ran is idempotent (`resetPresentation` cleans already-nil layers).

---

## 2. Lifecycle matrix (screen/owner -> created -> cleared/cancelled at `clearStage()`)

`StageVC.clearStage()` is `Sources/Flow.swift:383-429`. Unless noted, line numbers in the first column are `Flow.swift`; other files are cited as `File:line`.

| Screen / owner | Created / mounted | Cleared / cancelled at `clearStage()` | Verified teardown behavior |
|---|---|---|---|
| **Ending overlay** — `EndingDirector.shared` / `EndingOverlay` | `EndingDirector.showEnding` `EndingScene.swift:332-381` (tree added to stage `376`); EventScene delegate `EventScene.swift:495-505` | `Flow.swift:385` `EndingDirector.shared.reset()` | `reset` -> `teardown` `EndingScene.swift:432-444` removes `overlay.tree` from superview and nils `overlay`; does not fire `onNext`/hide completions. EventScene `resetPresentation` also calls `cancelCurrent` when delegated (`EventScene.swift:168-171`). |
| **Credits / staff roll** — `CreditsController.shared` | `CreditsController.open` `CreditsScene.swift:302-379` (tree added to stage `318`, tick handler `356`); title path `FrontEnd.swift:981-988`; EventScene `EventScene.swift:519-533` | `Flow.swift:386` `CreditsController.shared.cancelAll()` | `cancelAll` -> `teardown` `CreditsScene.swift:382-396`: `tickHandlers.removeAll()`, tree removed, `tree/clip/data/onFinish` nil, state flags reset. EventScene also calls `cancelAll` when staff roll active (`EventScene.swift:173-175`). Double-call is harmless. |
| **Event host** — `eventScene` (G04 `EventScene`) | `presentEvent` `Flow.swift:1500-1541` (created `1509`, added `1526`, `eventScene`/`current` set `1524-1527`); `presentEvents` `1544-1554`; post-match `preserveStage:true` `1486-1489` | `Flow.swift:420-422` `onEventFinished = nil`; `cancel()`; `eventScene = nil` | `EventScene.cancel()` `EventScene.swift:150-158`: gen++, `rt.onFinish=nil`, `rt.stop()` (`ScriptRuntime.swift:251-261` invalidates waitTimer/clears frames), `resetPresentation()` `EventScene.swift:160-205` (autoTimer, ending delegation, credits delegation, dialogue.stop/lines clear, choice/panel/confirm trees, movieView pause+remove, flipView stop+remove, screen/overlay/glow views, background/layer reset), `AudioEngine.scriptEnds(owner)` + `stopVoice`, `removeFromSuperview()`. Missing-script leftover now cleaned at `Flow.swift:1528-1540` (F4). |
| **Battle / match** — `battle` (`BattleView`) | `startMatch` `Flow.swift:1462-1494` (created `1472`, added `1490`, `battle/current` `1491-1492`) | `Flow.swift:424-425` `current = nil; battle = nil`; stage loop `428` removes the view | `BattleView.didMoveToWindow` `MatchUI.swift:210-218` calls `cancelAll()` when window == nil; `deinit` `208` also calls it. `cancelAll` `MatchUI.swift:241-269`: cancelled flag + dispatch timers, `bar.wallLoop=false`, `filmCtl/coinCtl.cancelForExit()`, pick overlay/button, `growthCleanup`, game-menu confirm/trick-list/game-menu trees, `firstHelpCtl.closeNow()`, G06 save-toast cleanup, clears `pausedActions`, resets menu/platform pause and HUD tick-pause. `MatchChoiceController.deinit` cancels timers (`MatchFlowUI.swift:22`); `MatchFilmController.cancelForExit` (`381-385`) and `MatchCoinFlipController.cancelForExit` (`514+`) clear overlays/timers. No callbacks (`onExitToTitle`, etc.) are invoked by teardown. |
| **Title screen** — `titleTree` (`WB_Title`), `titleBG`, `titleDialogue`, `titleLocked/titleAsking/challengeChoice` | `showTitle` `FrontEnd.swift:781-838`; `addTitleBG` `Flow.swift:507-522`; `TitleDialogue` `FrontEnd.swift:59-283`; challenge choice `FrontEnd.swift:885-915` | `Flow.swift:388-395`: `titleDialogue.cancel()` + nil; `(titleBG as? MovieView)?.pause()` + nil; `titleTree = nil`; `titleLocked = false`; `titleAsking = false`; `challengeChoice = nil` | `TitleDialogue.cancel()` `FrontEnd.swift:269-282` clears script/fade state, stops `WaitLoop`, hides wait marker, restores `Ready` layout. `titleTree`/confirm/choice trees are stage subviews removed at `Flow.swift:428`; `WBTreeView.didMoveToWindow(window==nil)` invalidates its display link (`WBView.swift:1156-1161`). `titleBG` `MovieView` paused explicitly and deinit pauses/removes item (`MovieView.swift:57-61`); `FrameMovieView` fallback (`Flow.swift:511-514`) is stopped by `didMoveToWindow` on removal (`Widgets.swift:275-278`) and deinit invalidates its timer (`304`). |
| **Difficulty modal** — `diffVC` (`DifficultyController`) + its `WB_DifficultySelect` tree | `openDifficulty` `FrontEnd.swift:1162-1188` (tree added to stage `1168`) | `Flow.swift:396` `diffVC = nil`; tree removed by stage loop `428` | `close(restoreFocus:)` (`FrontEnd.swift:455-470`) is not called, but its only UI effects are tree removal and `titleTree.tickPaused=false`; both the difficulty tree and `titleTree` are removed/released here, so no timer or focus callback survives. Help tutorial tree/controller is owned by the difficulty tree (`FrontEnd.swift:433-452`) and releases with it. |
| **Settings** — `settings` (`SettingsController`) + main/option-list/confirm trees | `openSettings` `SettingsUI.swift:612-618`; option list `306`; confirm `416` | `Flow.swift:397` `settings?.onClose = nil`; `Flow.swift:419` `settings = nil`; all trees removed by stage loop `428` | `onClose` is cleared **before** release so title settings callback cannot fire. `SettingsUI.close()` (`427-440`) is not required: `optionListTree`, `confirmTree` and main `tree` are all added to the stage (`306`, `416`, `616`) and removed at `428`; `WBTreeView` display links invalidate on removal. No timers in `SettingsController`. |
| **Language select** — `langTree`, `langFam` | `showLanguageSelect` `FrontEnd.swift:543-594` (`tree` `548-550`, `langFam` MovieView added to stage `557-564`) | `Flow.swift:398-400`: `langTree=nil`, `langChosen=0`, `langFam=nil`; stage loop removes both | `langTree` is a stage subview removed at `428` (display link invalidates via `WBView.swift:1156-1161`). `langFam` `MovieView` is still retained by `stage.subviews` until `428`; on removal it deallocates and `MovieView.deinit` (`MovieView.swift:57-61`) removes the AVPlayer end observer, pauses and replaces the item. Residual note: no explicit `pause()` call before nil (unlike `bootMovie`), but no lasting playback/observer leak because the view is removed in the same `clearStage` call. |
| **Boot** — `bootTree`, `bootFam` (+ wrapper view), `bootMovie`, `bootPhase` | `showBoot` `FrontEnd.swift:638-687`; `bootLogo` `703-734` (movie `720-728`) | `Flow.swift:401-405`: `bootTree=nil`, `bootFam=nil`, `bootMovie?.pause()`, `bootMovie=nil`, `bootPhase=0`; stage loop `428` | `bootTree` display link/animations stop on removal (`WBView.swift:1156-1161`); `bootMovie` paused explicitly; `bootFam` is inside a wrapper subview removed at `428` and `MovieView.deinit` handles observer/player; boot `after(0.01)` transition is token-guarded by `after` (`431-445`), and `bootFinish` guards `bootPhase`/`bootTree` (`FrontEnd.swift:737-738`) so a late `onEnded` after clear cannot navigate. |
| **Dialogue / comic / opening overlays** — `runner` (`DialogueRunner`), `comicHost`, `StoryText`, `HandsOverlay`, `TouchCatcher`, comic `WB_ComicEvent` tree | `showDoorCard` `537-588`; `presentComic`/`wireComic` `651-686`; scenes `showComicOpen` `702-727`, `showComicKeys` `729-770`, `showComicHome` `1272-1288`, `showLaughScene` `1290-1348`, `showComicTempt` `1351-1393`, `showFullCG` `1406-1457` | `Flow.swift:406-407` `runner?.cancel(); runner=nil`; `Flow.swift:412` `comicHost=nil`; remaining views removed by stage loop `428` | `DialogueRunner.cancel()` `Flow.swift:120-125` sets cancelled/finished, stops voice and `text.stop()`; `StoryText.stop()` (`Widgets.swift:199-203`) invalidates typewriter timer and clears `onTyped`; deinit also invalidates (`205`). `TouchCatcher` (`MatchUI.swift:4-16`) and `HandsOverlay` (`Widgets.swift:328-408`) hold only closures/weak StageVC captures and release with the stage subviews. `confirmSkip` dialog is a stage subview removed at `428`. The repeating 0.15 s poll timer in `showComicTempt` (`Flow.swift:1385-1391`) sees the incremented `screenToken` and self-invalidates on its next tick; bounded transient only (see disclosures). |
| **Walk opening** — `walkVC` (`BarWalkController`), `walkGuide` (`WB_InteractInputButton`), walk bar (`makeBarView` -> `BarStageView`), walk subtitle `StoryText`, HUD `MenuGlyphView` | `showWalkOpening` `Flow.swift:777-916` (bar `781`, walk added `847`, guide `826-839`, subtitle `820-823`, guide fade closure fixed `854`, text callbacks fixed `898-903`) | `Flow.swift:413-414` `walkVC=nil; walkGuide=nil`; `Flow.swift:415` `barView=nil`; stage loop `428` removes walk, guide, bar, subtitle, HUD | `BarWalkController.removeFromSuperview` `Walk.swift:161-166` invalidates display link and clears input; `deinit` `173` also invalidates. Guide tree display link invalidates on removal (`WBView.swift:1156-1161`); weak FadeOut callback (F2) avoids AnimPlay cycle. Subtitle `StoryText.deinit` invalidates timer; weak typing callback (F3) avoids detached timer/stale scheduling. `BarStageView` dealloc releases renderer + `FamMoviePlayer` (`BarView.swift:34-169`, deinit `59-63` removes end observer, pauses/replaces item). |
| **Bar / glass select stage** — `BarStageView` (`barView`), `runner`, `selectGuide`, `handTree`, glass/wave/wall markers | `showBarScene` `Flow.swift:1081-1126` (`makeBarView` sets `current=bar` and adds subview); `enterSelectStage` `1131-1166` (`setWallGlowLoop(true)` `1137`, `spawnGlass` `1138`); `pickGlass` `1169-1186` (`setWallGlowLoop(false)` `1173`); `startPostSelect` `1209-1232`; `showGlassCheersScene` `1268` -> `showBarScene(step:4)` | `clearStage()` at start of `showBarScene` (`1082`), then all bar/guide/hand/scene owners cleared by `Flow.swift:406-407`, `413-418`, stage loop `428` | `BarStageView` is a stage subview; removal/dealloc releases Metal renderer, textures, wave/glass state and `FamMoviePlayer` (deinit `BarView.swift:59-63`). `selectGuide` and `handTree` `WBTreeView`s release with superview removal; display links invalidate. `runner?.cancel()` stops dialogue/voice. Wall-glow loop and glass/wave markers are per-view properties, so a cleared bar cannot leak loop state into the next bar; `pickGlass` also explicitly turns the loop off. |
| **Search scene** — `searchScene` (`SearchSceneController` + `SearchStageView`) | `showSearchScene` `Flow.swift:1058-1078` (controller created `1060`, added `1062`, `startSearch` `1071`) | `Flow.swift:416` `searchScene = nil`; stage loop `428` removes controller view | `SearchSceneController.removeFromSuperview` `SearchScene.swift:158-166` invalidates display link, clears touch/remote-stick IDs; `deinit` `122` also invalidates. Controller releases its `SearchStageView` (`let stageView` `29`); `SearchStageView` is an `MTKView` idling when no render request. `stopSearch` is not called from `clearStage`, but removal/dealloc releases all controller/stage resources; remote touch table is reset at `Flow.swift:387`. |
| **G06 debug / toast / trick list / tutorial / first-help** — `g06DebugHold` and `BattleView`-owned G06 overlays | `g06DebugScreen` `Flow.swift:260-307` (controllers appended to `g06DebugHold`); match overlays: `BattleView.firstHelpCtl` / `trickListCtl` (`MatchUI.swift:193-195`, gameMenu/tricklist `967-994`); toast via `G06AutoSaveToastController` (`ToastUI.swift:12+`) | `Flow.swift:426` `g06DebugHold.removeAll()`; stage loop `428` removes controller trees; match path: `BattleView.cancelAll()` (`MatchUI.swift:241-269`) calls `trickListDismiss()` `252/989-994`, `firstHelpCtl?.closeNow()` `255`, and `g06AutoSaveToastDismiss()` `260` | G06 controllers use weak self in tick handlers/async callbacks (e.g., `TrickListUI.swift:85`, `ToastUI.swift:63,69`), and their trees are stage subviews; removing `g06DebugHold` + stage loop releases controllers and trees. `G06TutorialController.closeNow`/`G06TrickListController.close` remove their trees and clear `onClose` before invoking. |
| **Live-viewer remote touches** — `remoteTouches` | `dgRemoteTouch` `Flow.swift:328-360` stores `[id: UIView]` target views | `Flow.swift:387` `remoteTouches.removeAll()` | Strong target references are dropped, so no view is retained past the stage clear. **H10-owned observation (not edited):** `clearStage()` does not send `dgRemoteTouchEnded(id:point:cancelled: true)` to captured targets, and does not call `DGTouchPointer.shared.clear()` (the suspend path at `Flow.swift:1583` does). Targets normally clear internal state in `removeFromSuperview`/deinit, so no steady leak was proven, but active-touch cancellation semantics belong to H10's `dgRemoteTouch` work; see §5. |
| **G14 flow scheduling / suspend state** — `dgDeferred`, `dgRunnerWasRunning` | `after` `Flow.swift:431-445`, `animate` `448-468` (append to `dgDeferred` while suspended); `dgPlatformSuspend` `1581-1588` sets `dgRunnerWasRunning=true` + `runner.pause()` | `Flow.swift:410-411` (new) resets both; `clearStage()` also bumps `screenToken` at `427` and removes subviews at `428` | Token guards on every deferred closure (`Flow.swift:434,438,452,458,461`) invalidate old-screen work; new reset drops closures immediately rather than retaining old views until resume. `dgPlatformResume` (`1589-1598`) still restores the live runner and flushes only live deferred work. |
| **Pending stage subviews generally** — `current`, `screenToken`, `stage.subviews` | All show helpers build into `StageVC.stage` (`Flow.swift:132`, `190`, etc.) | `Flow.swift:424-428`: `current=nil`, `battle=nil` (425), `g06DebugHold.removeAll()` (426), `screenToken += 1` (427), then every remaining stage subview removed (428) | `screenToken` increments **before** subview removal, so teardown-triggered callbacks and any `after`/`animate` completion see the new token and no-op; every owner property is nilled before/alongside removal so no view remains strongly owned by `StageVC`. |

### Ordering / state review across transitions

- **`clearStage()` order (`Flow.swift:383-429`)** is sound: G05 directors reset first (`385-386`), touch map and title/dialogue/movie overlay state released (`387-405`), runner cancelled and G14 state reset (`406-411`), scene owners nilled (`412-422`), `current/battle/g06DebugHold` released (`424-426`), `screenToken` bumped (`427`), then all remaining stage subviews removed (`428`). EventScene cancellation (`420-422`) also calls into G05 reset paths (`EventScene.swift:168-175`) after the directors were already reset; both are idempotent (verified: `EndingDirector.teardown` nils overlay/tree; `CreditsController.teardown` clears tickHandlers + nils state).
- **`runPrepared`**: intentionally **not** cleared by `clearStage()` because it tracks whether the current run was prepared across the intro scenes; it is reset in `showTitle` (`FrontEnd.swift:783`), `showLanguageSelect` (`545`), `showBoot` (`640`), and set after `startMatch` prepares/loads the run (`Flow.swift:1464-1466`; also `playTitleResult` `FrontEnd.swift:1119-1148`). No stale run flag introduced by the H12 edits.
- **`debugScreen`**: set once in `viewDidLoad` (`Flow.swift:208-212`) and intentionally retained for debug-session routing (`afterEventScript` `Flow.swift:1562-1566`, H11-owned `DG_SCREEN` ending/credits cases untouched). It is not screen ownership state and does not retain views.
- **`titleTree` / `titleLocked` / `titleAsking` / `challengeChoice`**: all reset in `clearStage()` (`392-395`); title screen callbacks capture `weak self` and `WBTreeView` fades/animations stop on removal.
- **`screenToken` guards** in `after`/`animate`: all deferred paths re-check the captured token before running (`Flow.swift:434,438,452,458,461`); the new `dgDeferred.removeAll()` in `clearStage()` removes stale closures earlier.
- **`startMatch` teardown**: `clearStage()` runs before constructing the new `BattleView` (`Flow.swift:1469`, `1471-1494`), so the previous match's `BattleView.cancelAll()` finishes before the new battle is created; `bv.onExitToTitle`/`onRematch`/`onNextLevel`/`onOpenSettings`/`postMatchEvent` are all `[weak self]` and are released with the old `BattleView`. Match/event/search internals are read-only for H12 and were not modified.
- **`presentEvent` with `preserveStage:true`**: existing code cancels the previous event and restores `current = battle` on finish (`Flow.swift:1503-1517`); missing-script path now also cleans up only if the scene is still mounted (F4), so chained `presentEvents`/post-match Growth routing is unaffected.

---

## 3. G08 preservation verification

All G08 intro/bar/walk/glass wiring is intact in the refreshed `ccb606a` Flow after the H12 edits (counts from Python over `Sources/Flow.swift`):

| G08 behavior | Evidence (`Sources/Flow.swift` unless noted) | Status |
|---|---|---|
| Intro entry (`startIntro` -> door card) | `startIntro` `533-535`, `showDoorCard` `537-588` | Intact |
| Walk opening: Event000 `BarStageView`, DOF 0, Fam home, debug Fam anim | `showWalkOpening` `777-794`; `applyDebugFamAnim` calls `791`, `1005`, `1094`; definition `1004-1019` | Intact |
| Walking settings plumbing (FOV speed look-sens/invert/special effect) | `797-801` (`st.searchFOV`, `st.searchSpeedScale`, `lookSensitivityFactor`, `lookInvertFactor`, `specialEffect`), overrides `DG_WALKFOV`/`DG_WALKSPEED` | Intact |
| Move guide glyph `Action=4` | `834` `g.setProp("KeyGlyph", "Action", 4)` (count = 1) | Intact |
| Wave marker lifecycle | `894` `bar?.spawnWave()` inside token-guarded `after(0.8)` with `walkVC === walk`; `BarView.swift:367` `spawnWave`, `381` `stopWave` | Intact |
| Bar/glass stage wiring | `showBarScene` `1081-1126`; `enterSelectStage` `1131-1166`; `pickGlass` `1169-1186`; `setWallGlowLoop(true)` `1137` and `false` `1173`; `spawnGlass` `1138`; `removeGlasses` `1209`/`BarView.swift:408`; `showGlassCheersScene` `1268` | Intact |
| Post-select hand/cheer/drink sequence | `startPostSelect` `1209-1232`, `postSelectCheers` `1237+`, `enterComicFromBar` `1258-1266` | Intact |
| G14 resume hooks | `dgRunnerWasRunning` declaration `177`, suspend/resume `1581-1598`; H12-F1 only resets outgoing state in `clearStage` | Intact + hardened |
| Deferred resume hooks | `after` `431-445`, `animate` `448-468`, resume flush `1594-1597`; H12-F1 clears outgoing deferred work in `clearStage` | Intact + hardened |

No changes were made to `Sources/BarView.swift`, `Sources/Walk.swift`, or `Sources/MovieView.swift`; no concrete G08-owned lifecycle defect requiring edits was found in them. Their teardown paths (`BarView.swift:34-63/148-151/301-315`, `Walk.swift:161-166/173`, `MovieView.swift:57-77`) cover the flows inspected.

---

## 4. Static checks performed on Windows

No Xcode/Swift compiler or simulator exists on this Windows host; all checks below are static source checks only.

| Check | Command / tool | Result |
|---|---|---|
| Swift syntax parse of entire source tree | `python %LOCALAPPDATA%\Temp\opencode\g08\swift_parse_check.py Sources` (tree-sitter-swift; parses `Sources/*.swift`) | **PASS** — `parsed 49 swift files, error nodes: 0` |
| Metal shader / delimiter balance | `python %LOCALAPPDATA%\Temp\opencode\g08\msl_check.py Sources` | **PASS** — MSL blocks `scene` 12891 chars, `fam` 2489, `post` 7130 all `BALANCED`; `BarShaders.swift`, `BarRenderer.swift`, `BarView.swift`, `Flow.swift`, `WBView.swift`, `Widgets.swift` all `BALANCED`; `smpDepth decl:1 uses:1`, `combine_frag uses smp for color: 1 1` |
| Encoding / line endings | Python read of `Sources/Flow.swift` | **PASS** — 1633 lines, LF only (`CRLF 0`), UTF-8 readable |
| G08 marker counts | Python substring counts in `Sources/Flow.swift` | **PASS** — `KeyGlyph Action=4` 1, `setWallGlowLoop(true)` 1, `setWallGlowLoop(false)` 1, `spawnWave()` 1, `spawnGlass(` 1, `applyDebugFamAnim` 3, `dgPlatformSuspend/Resume` 1 each, `dgDeferred.removeAll()` 2 (clearStage + resume) |
| Changed-hunk review | Python line dump of `Flow.swift:383-429`, `851-855`, `898-904`, `1501-1541` | **PASS** — exact intended edits present; no unrelated changes |

**PENDING MAC:** `xcrun swiftc -parse Sources/*.swift`, full compile/build, simulator run, device run, memory/leak instrumentation, and runtime behavior checks.

---

## 5. Disclosures / residual observations (not edited, out of H12 scope or non-defect)

1. **H10-owned `dgRemoteTouch` cancellation (Flow.swift:387, 328-360):** `clearStage()` drops `remoteTouches` and stage views remove targets, but does not call `dgRemoteTouchEnded(..., cancelled: true)` for active touch IDs and does not call `DGTouchPointer.shared.clear()`. `dgRemoteTouch` is explicitly out of H12 scope (H10); recommend H10 confirm whether a screen transition with an active viewer pointer should synthesize a cancelled ending/cancel pointer overlay. No steady leak proven because targets are removed and deallocated.
2. **`langFam`/`bootFam` explicit pause:** unlike `bootMovie`, `clearStage()` nils these `MovieView`s without an explicit `pause()` before stage teardown; `MovieView.deinit` (`MovieView.swift:57-61`) and stage removal stop them in the same call, so no lasting playback/observer leak was found. (`titleBG` pause applies only to `MovieView`; its `FrameMovieView` fallback is stopped by `didMoveToWindow(window==nil)` on removal, `Widgets.swift:275-278`.)
3. **`showComicTempt` repeating poll timer (`Flow.swift:1385-1391`):** the 0.15 s Timer captures a nested `presentChoice` closure strongly (and thus `self`/`host`), but the closure begins with `screenToken == tok`; after `clearStage()` increments `screenToken`, the timer invalidates on its next tick (max ~0.15 s retained). It cannot survive a screen clear indefinitely.
4. **`WBTreeView` starts its display link in `init` even when `window == nil` (`WBView.swift:1141/1150`), while invalidation depends on `didMoveToWindow(window==nil)`/`deinit` (`1154-1168`).** Normal screens are built in `StageVC.viewDidLoad` and attached to the window; a tree created and cleared entirely before ever attaching could keep its display link/target cycle. This is in read-only `WBView.swift` and was not observed as a leak in normal flow.
5. **`EventScene.cancel()` calls `resetPresentation()` after `scriptDone` already did**, incrementing `gen` twice and issuing duplicate `scriptEnds`/`stopVoice`; verified idempotent from source, benign.
6. **`DifficultyController`/`SettingsController` are dropped without calling their `close()` methods** in `clearStage()`; all their trees are stage subviews removed at `428`, and title settings `onClose` is nil'd first. No lingering callbacks/timers found.
7. **`WBTreeView` tick handlers in `DifficultyController.helpPressed` capture `[ctl]` strongly (`FrontEnd.swift:451`),** but the controller only weakly owns the tree and the tree is released with the stage; no cycle was proven.

---

## 6. Mac wave-4 regression checklist (PENDING MAC)

Run after compiling the `ccb606a` + H12 source on the Mac host. Do not mark any item passing until observed on simulator/device.

### A. Canonical flow transitions
- [ ] Clean install: Language -> Boot (Fam standby, Skip/auto logo) -> Title (Fam/title movie + FadeInV2 + bgm010).
- [ ] Title -> NewGame -> Difficulty (Normal/Hard, Help tutorial inside difficulty) -> Yes -> TitleLine (NewGame) -> door movie/card -> comic open (020) -> comic keys (040/050) -> **walk opening** (Event000 bar, wave flipbook at ~0.8 s, "This way." subtitle typing, Move guide FadeOut on first move, control enabled after guide).
- [ ] Walk reach -> fade -> **bar scene** (MainGame lights, EVE_000_030/040, camera offset) -> **glass select** (`setWallGlowLoop(true)`, glass spawn, SelectGlassGuide In) -> tap glass (`setWallGlowLoop(false)`, SelectGlass SE, guide Out, glass removed, Player_Cheer/Cheer/Drink sequence, wall glow returns steady) -> comic home (080) -> laugh movie (090) -> comic tempt (100) with EVE_000_110 typing and left/right hands choice -> FullCG (120) -> match.
- [ ] `DG_SCREEN=glass` (glass stage freeze) and `DG_SCREEN=walk DG_STEP=...` still show G08 markers; compare against G08 snapshots/logs (wave, glass position, wall-glow loop toggles, guide glyph Action=4).
- [ ] Settings changes: edit Search FOV / Search Move Speed / Look Sensitivity / Look Invert / Special Effect, close Settings, start NewGame/walk; confirm `Walk: settings fov=... speedMul=... lookSens=... invert=... specialEffect=...` log reflects settings and walker/search feel matches; re-open settings on title and during match game menu.

### B. Bar -> walk -> search -> match -> event -> ending -> title transitions
- [ ] From bar/glass stage, transition to comic/match and back to title; then trigger walk/search again; confirm no stale guide, glass, wall-glow, subtitle, or hand overlay appears.
- [ ] `DG_SCREEN=search DG_STEP=0/1/2` -> confirm search controller display link/stop on leaving to title/match; no search HUD/status overlay remains.
- [ ] Match -> post-match event scripts (`preserveStage:true`) -> ending/credits overlays -> Growth -> next match; then Exit/Title. Confirm `EndingDirector.shared`/`CreditsController.shared` overlay trees are gone after transition, credits tick handlers stop, and `current` is restored to `battle` only while match preserves stage.
- [ ] **Missing script check (F4):** `DG_SCREEN=event DG_EVENT=NoSuchEventScript` on simulator; confirm log `StageVC: event script missing NoSuchEventScript`, `EventScene: finished NoSuchEventScript ...`, and the debug event returns to Title (`afterEventScript`) with no orphan `EventScene` subview/screen. Repeat for a non-debug path or inspect view hierarchy immediately after a missing-script `presentEvent` to verify it is removed. Also test a post-match `presentEvents(... preserveStage:true)` containing a missing script: Growth must still continue.
- [ ] Title -> Credits (G05) and Event ShowEnding/StaffRoll (G04/G05): transition away mid-roll/ending via debug/title route; confirm overlay removed and no completion callback fires after `clearStage()`.

### C. Platform suspend / resume (G14 + H12-F1)
- [ ] During active dialogue runner (door/comic/bar/subtitle typed): background/inactive/audio interruption -> foreground; runner resumes and advances correctly (existing G14 behavior).
- [ ] During walk/bar/glass scene: suspend/resume restores BarStageView/FamMoviePlayer/walk state; wave/glass timers do not jump or duplicate.
- [ ] During EventScene (auto timers/dialogue/movie/ending/credits) and BattleView (game menu pause + timers): suspend/resume ordering (`PlatformLifecycle.swift:158-179`) restores child views then StageVC; existing HUD/world/bar freeze tests should still pass.
- [ ] Confirm `clearStage()` while suspended (if reproducible via test hook) does not resume a new screen's runner via a stale `dgRunnerWasRunning` and does not retain old screen closures in `dgDeferred`; inspect logs for `resume flushed deferred actions` count matching only the live screen.

### D. Repeated visits / leak checks
- [ ] Repeat Title -> NewGame intro (walk -> bar -> glass selection) -> exit/return Title at least 3–5 cycles; watch Xcode Memory graph / Instruments Leaks & Allocations for duplicate `WBTreeView`, `BarStageView`, `FamMoviePlayer`, `StoryText`, `TouchCatcher`, `SearchSceneController`, `EventScene`, `EndingOverlay`, `CreditsController` trees surviving.
- [ ] Specifically verify H12-F2: start walk, move to trigger guide FadeOut, immediately transition/clear before FadeOut ends; confirm guide tree deallocates (no `WB_InteractInputButton` retained) and its display link is gone.
- [ ] Specifically verify H12-F3: during walk subtitle typing (~EVE_000_020), trigger clearStage/transition before typing finishes; confirm no detached `StoryText` remains, no timer fires after clear, and no `Walk: control enabled` or delayed callback executes on the new screen.
- [ ] Confirm `TouchCatcher` overlays and `HandsOverlay` choice hands disappear and do not intercept touches after transition.
- [ ] Confirm no duplicate/stacked screen subviews remain in `stage` on any debug route after `clearStage()` (use Xcode view debugger or log `stage.subviews.count`).

### E. Compile/test commands on Mac host
- [ ] `xcrun swiftc -parse Sources/*.swift` (must be clean).
- [ ] Build/run simulator with wave-4 flow; capture logs for `Flow:`, `EventScene:`, `Ending:`, `Credits:`, `Platform:`, `FE:` and verify no missing-script/orphan warnings, no assertion/exception, and expected transition logs.
- [ ] Run existing self-tests (`DG_V12SELFTEST`, `DG_V12SETTEST` as applicable) and wave-4 flow recording on device/simulator.
