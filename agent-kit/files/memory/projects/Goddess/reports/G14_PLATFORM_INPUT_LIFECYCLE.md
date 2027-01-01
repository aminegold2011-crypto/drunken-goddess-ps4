# G14 — Platform / Input / Lifecycle Integration + Device-Readiness Fidelity

**Workspace:** `C:\agent-kit` (Windows RDP host)
**Scope:** G14 is outside the v1.2 20-unit / F-series ledger. No task files, progress files,
`set-progress.sh`, queue files, `.agent/*`, rule logic, save format, or version metadata were
touched. Only additive platform/input/lifecycle code and minimal hooks in existing views.
**Status:** Source implementation complete and statically checked on Windows.
**`xcrun swiftc -parse`, simulator build/run, and device build/install are PENDING MAC/DEVICE.**
Nothing in this report claims a Mac/device test result.

---

## 1. Summary of changes

| File | Change |
|---|---|
| `Sources/InputRouter.swift` (new, 205 lines) | `DGInputRules` (constants from `DGTouch.cpp:21-22,37,45,54,56,63`), `DGInputRouter` (per-finger `Job` state machine `nothing/walk/look/menu`, down/move/up/reset/clear, stick in `(-V.Y, V.X)` with dead-zone `<.15` and knob clamped to `Reach=130`), `DGTouchPointer` (last pointer in window points, `noteRemoteTouch`), `DGWindow: UIWindow` (records `sendEvent` touches for `DGTouchPointer`). |
| `Sources/PlatformLifecycle.swift` (new, 247 lines) | Singleton observing `willResignActive`, `didEnterBackground`, `willEnterForeground`, `didBecomeActive`, `willTerminate`, `AVAudioSession.interruptionNotification`, `UIApplication.didReceiveMemoryWarningNotification`; ref-counted `reasons: Set<SuspendReason>` (`inactive`, `background`, `interruption`); `DGPlatformSuspendable` post-order tree walk of `StageVC.current?.stage` + explicit `StageVC` suspend/resume; `registerSuspendHook`/`registerResumeHook` for G06; `whenResumed(_:)` deferred queue; `noteProgressLoaded()`; `persistProgress()` (`progress_save()` only after load and only with an active `StageVC`); audio category `.playback` assumption + activation/deactivation + interruption `shouldResume` handling; `handleMemoryWarning()` (`Res.trimCaches()` + `URLCache`). |
| `Sources/main.swift` | Uses `DGWindow` as the key window (line 9); calls `PlatformLifecycle.shared.start()` (line 14); `DGControlServer.shared.start()` wrapped in `#if targetEnvironment(simulator)` (lines 17-19). |
| `Sources/Core.swift` | `Res.trimCaches()` (lines 158-165) clearing `imageCache`/`tintCache` under lock. |
| `Sources/Flow.swift` | `noteProgressLoaded()` after `progress_load()` (line 156); `dgRemoteTouch` rejects events while `PlatformLifecycle.shared.suspended` and notes `DGTouchPointer` (lines 211-243); remote touch dispatch through `DGRemoteTouchable` unchanged; `after`/`animate` hold during suspension in `dgDeferred`, flushed on resume with `screenToken` guard (lines 284-321); poll timer skips while suspended (lines 1305-1311); `StageVC: DGPlatformSuspendable` (lines 1408-1431: drop remote captures, clear pointer, pause/resume running `DialogueRunner`, flush `dgDeferred`); walk opening wires `walk.onTap`/`walk.onMenuTap` to log hooks (lines 847-856). |
| `Sources/Walk.swift` | `BarWalkController` uses `DGInputRouter` for local touches (positive ids) and remote touches (`remoteKey(id) = -1-id`): `touchesBegan/Moved/Ended/Cancelled`, `dgRemoteTouchBegan/Moved/Ended` (lines 189-286); `lookSens = Settings.shared.lookDegreesPerPoint`, `lookInvert = Settings.shared.lookInvertFactor` (lines 130-131); capture grace `.25s` since `enabled` became true or `start()` (lines 97-106, 216-229); `update()` uses `router.stick` (line 301); `draw()` renders the original overlay: menu circle at `(W-90,80)` radius 46 with 3 bars, Reach ring radius 130 at `walkFrom ?? (300,H-290)`, knob radius 48 (lines 394-424); `extension BarWalkController: DGPlatformSuspendable` pauses display link, clears input, resets `lastTime` on resume (lines 430-442). |
| `Sources/MatchUI.swift` | `BattleView: DGPlatformSuspendable` (line 66); `platformSuspended` flag (line 180); `after()` holds while `menuPaused || platformSuspended` in `pausedActions` (lines 208-220); `cancelAll()` resets flag (line 241); `dgPlatformSuspend`/`dgPlatformResume` (lines 253-280) restore the game-menu pause state or unpause and flush held actions; `gameMenuOpen` ignores input while suspended (line 657); `teardownGameMenu` respects `platformSuspended` (lines 862-868); `animate` and `filmFade` completions also queue into `pausedActions` while held (lines 288, 1200). |
| `Sources/MatchFlowUI.swift` | Choice/film/coin timers gated by `PlatformLifecycle.shared.whenResumed` / `suspended` (lines 26, 218, 308, 353); coin flip elapsed does not advance while away. |
| `Sources/MatchCards.swift` | Right-hand 0.3 s / 0.8 s callbacks gated by `whenResumed` (lines 132-143). |
| `Sources/Widgets.swift` | `StoryText` typewriter timer (line 166) and `FrameMovieView` clip timer (line 276) skip while suspended (no `onEnd` while away). |
| `Sources/BarView.swift` | `FamMoviePlayer` suspend/resume (`dgSuspendPlayback`/`dgResumePlayback`, lines 133-146; end/loop observers respect `dgSuspended`, lines 96-118); `BarStageView: DGPlatformSuspendable` snapshots `(dgPaused, isPaused)`, pauses MTK draw loop + Fam player, resets `lastTime` (lines 249, 290-304). |
| `Sources/MatchWorld.swift` | `MatchWorldView: DGPlatformSuspendable` snapshots `paused`, freezes sprites, resets `lastT` on resume (lines 166-238). |
| `Sources/WBView.swift` | `WBTreeView: DGPlatformSuspendable` snapshots `tickPaused`, cancels local touch, clears `remoteTouchId`, resets `lastTime` on resume (lines 1039-1053). |
| `Sources/MovieView.swift` | `MovieView: DGPlatformSuspendable` pauses AVPlayer if playing and resumes on return (lines 5-77); loop observer respects `dgSuspended`. |

`Info.plist`, `build.sh`, `package.sh`, `Sources/Rules.swift`, `Sources/Settings.swift`,
`Sources/SettingsUI.swift`, `Sources/GameData.swift`, `Sources/DGControl.swift`, `Sources/WB.swift`
are **byte-identical** to the `native/` snapshot (except `DGControl.swift` untouched; the simulator
gating is in `main.swift`).

---

## 2. Evidence matrix (original C++ -> current Swift)

Reference paths are under `reference/reflux-player/Player/Source/DrunkenGoddess/`. Status:
**Implemented** = source port complete; **Partial** = hook exists but downstream UI/asset is missing;
**Declarative** = Info.plist/UIKit override present, runtime behavior not verifiable on Windows.

| Area | Original evidence | Current Swift | Status | Notes / gaps |
|---|---|---|---|---|
| Touch routing & priority | `DGTouch.cpp:39-48` (`Down`: Menu corner hit `MenuR*1.4*S`; else left `42%` and no Walk finger -> Walk; else no Look finger -> Look; else Nothing); `DGTouch.cpp:49-65` `Move`/`Up`; `DGUI.cpp:65-70` Slate hooks call `FDGTouch::Down/Move/Up` before widgets while walking | `InputRouter.swift:76-166` (`down`/`move`/`up`/`reset`/`clear`, `has`, `fingers`); `Walk.swift:189-286`; `Flow.swift:211-243` remote bridge | Implemented | Exact priority and one-walk/one-look rule. While not walking, touches go to native UIKit widgets (matches original "Everywhere else a finger works like the mouse", `DGTouch.cpp` header/DGTouch.h:9-11). |
| Drag / click thresholds | `DGTouch.cpp:21` `Reach=130`, `Dead=14`; `:53` moved if `|Off| > Dead`; `:63` tap if `!bMoved && elapsed < .4s`; `:67` `Reset` | `InputRouter.swift:10-30` constants, `:102` dead check, `:143-145` tap logic, `:151-165` reset/clear; `Walk.swift:216-223` `applyLookDelta` with `.25s` capture grace | Implemented | `Dead` and `Reach` measured in 1080-line picture points (`Off = (point - from)/S`). `cancelled` touches never click. `applyLook` multiplies drag by `lookDegreesPerPoint` (`Settings.swift:280-281` = `.07 * factor`), matching `DGSearch.cpp:67`. |
| Multi-touch | `DGTouch.cpp:43-46` (`Has(Walk)`/`Has(Look)`), `:56` per-finger look accumulator; `DGTouch.h:34-36` `TMap<int32, FFinger>` | `InputRouter.swift:37-166`; `Walk.swift:123-147, 189-286`; `Flow.swift:211-243` (`remoteTouches[id]`) | Implemented | Local touches keyed by `ObjectIdentifier(UITouch)` -> positive ids; remote viewer ids mapped to `-1-id` so they never collide. `isMultipleTouchEnabled = true` (`Walk.swift:147`). Additional fingers beyond one walk/one look become `.nothing` and cannot click. |
| Edge gestures / system UI | No game-level edge gesture in reference; original Android/mobile full-screen; current UIKit overrides | `Flow.swift:203-204` `preferredScreenEdgesDeferringSystemGestures = .all`, `prefersHomeIndicatorAutoHidden = true`; `Flow.swift:202` `prefersStatusBarHidden = true`; `Info.plist:27-32` `UIRequiresFullScreen`, `UIStatusBarHidden`, `UIViewControllerBasedStatusBarAppearance` | Declarative | No explicit edge-swipe navigation handler (original has none). Whether iOS defers Control Center/home gestures exactly as intended is **PENDING DEVICE**. |
| Input mapping — search/walk | `DGTouch.cpp:39-65`, `DGSearch.cpp:61-91` (look sensitivity `Steps[idx]*3.75`, `.07` per point, invert, FOV, speed, `Walking()`), `DGSearch.cpp:85-90` (`ADGWalker::Key`: LeftMouse/E/Enter/Space/FaceBottom/FaceLeft), `DGSearch.cpp:434` guide | `Walk.swift:118-311, 394-424`; `Flow.swift:770-795` settings (`searchFOV`, `searchSpeedScale`), `849-856` tap/menu hooks; `Settings.swift:271-288` | Partial | Stick/drag/menu/tap routing and look sensitivity/invert/FOV/speed are ported. The opening walk scene has no examine spot and no `WB_GameMenu` overlay, so `onTap`/`onMenuTap` log only (`Flow.swift:847-856`). Disclosed gap. |
| Input mapping — match | Original match uses UE widget hits (`DGMatch.cpp:187` bottle pointer via `FDGTouch::Pointer`; `DGMatchUI.cpp:283` pick glass/hand) | Native UIKit handlers in `MatchUI.swift` / `MatchCards.swift` / `HandsOverlay` unchanged in behavior; `DGTouchPointer` records last point (`InputRouter.swift:173-205`, `main.swift:8-9`, `Flow.swift:218`) | Partial | Match touch UI remains native (owned by U13/U14). `DGTouchPointer` is populated but **not yet wired** to `MatchWorldView.bottleAt` / `setBottleHot` (`MatchWorld.swift:422,435`) for bottle hover highlight. Disclosed gap. |
| Input mapping — bar | Walk scene ends before main bar; opening walk is the only free-roam scene in the port | Native `WBView`/`BarStageView` (untouched) | N/A / unchanged | No original free-roam outside `DGSearch` (`Walking()` = `bRunning && !Busy && bControl && Walker && WB_SearchMode/…`, `DGSearch.cpp:91`). |
| Orientation | Original app mobile landscape full-screen; no orientation code in recovered C++ (engine-level) | `Info.plist:33-42` landscape L/R for iPhone + iPad; `main.swift:23-25` `.landscape`; `Flow.swift:205-206` `.landscape`, `shouldAutorotate = true` | Declarative | Runtime rotation L <-> R and stage re-layout **PENDING DEVICE**. `UISupportedInterfaceOrientations~ipad` provided. |
| Safe areas / notch | None in original C++ (engine handles full-screen) | `StageVC` lays out the 1920x1080 `stage` against `view.bounds` (`Flow.swift:150,192-201`), ignores `safeAreaInsets`, hides home indicator and status bar | Declarative | Full-bleed design intentionally ignores safe area; verify HUD/menu corner visibility on notch/Dynamic Island devices is **PENDING DEVICE**. |
| Scaling / design resolution | `DGTouch.cpp:33-37` `Scale = min(Size.X/1920, Size.Y/1080)`; `DGUI.cpp:88-90` mobile surface note | `Flow.swift:150,192-201` `stage` 1920x1080, `scale = min(w/1920, h/1080)`; `InputRouter.swift:66-70` same formula; `Flow.swift:211-216` remote client normalized -> 1920x1080 | Implemented | Because `stage.transform` scales the 1920x1080 bounds, `Walk` view bounds are 1920x1080 and `DGInputRouter.scale` evaluates to 1, matching original `Area()` relative to the 1080-line picture. `applyLookDelta` drops the first `.25s` after entering walk (`enabled` transition or `start`, mirroring `DGUI.cpp:222` `CaptureT`). |
| Pause on background / inactive / interruption, resume | Recovered C++ has no app-level lifecycle code (UE handles it); game pause concept is `SetGamePaused` (`DGMenus.cpp:522,536,542`), `UDGDirector::Walking()` frozen by `bRunning/bControl` | `PlatformLifecycle.swift:29-246`; `main.swift:14`; `Flow.swift:1408-1431`; `Walk.swift:430-442`; `BarView.swift:133-146,290-304`; `MatchUI.swift:253-280,288,1200`; `MatchWorld.swift:229-238`; `WBView.swift:1041-1053`; `MovieView.swift:64-77`; `MatchFlowUI.swift:26,218,308,353`; `MatchCards.swift:132-143`; `Widgets.swift:166,276`; `Flow.swift:289-320,1308` | Implemented | Ref-counted suspend reasons avoid un-freezing while a second reason (e.g. audio interruption + background) is still active. Resume order is children-first then `StageVC`, then hooks, then deferred queue. Game-menu pause state is preserved across suspend (`BattleView.dgPlatformResume`). |
| Audio session category / interruption | UE engine-level in original; recovered C++ only has volume setters (`DGUI.cpp:357-373`, `DGScript.cpp:732-733`) | `PlatformLifecycle.swift:44-54,127-147,197-228`; `main.swift:14` | Implemented (assumption) | Category `.playback`, mode `.default`, options `[]` chosen so movie/BGM audio plays with the silent switch as a console-style game. This is a **disclosed assumption**; G01 can override `audioCategory`/`call configureAudioSession()`. Interruption `.began` suspends; `.ended` lifts interruption reason and reactivates only if `.shouldResume` (app/background resume always reactivates). `AVAudioSession` runtime behavior **PENDING DEVICE**. |
| Lifecycle persistence hooks | `Rules.swift:508-520` `progress_load`/`progress_save` (UserDefaults key `dg.progress.v12`); original `SaveRun` in C++ flows | `PlatformLifecycle.swift:65-66,162,179,233-239`; `Flow.swift:156` (`noteProgressLoaded`); called on `didEnterBackground` and `willTerminate` | Implemented (minimal) | Calls only `progress_save()` after `progress_load()` and with active `StageVC`; never creates a new run snapshot. G06 SaveSystem can attach full run snapshots through `registerSuspendHook(id:)` / `registerResumeHook(id:)` and `whenResumed`. |
| Memory warning | No original C++ handler | `PlatformLifecycle.swift:102-104,242-246`; `Core.swift:158-165` | Implemented | Drops re-loadable `imageCache`/`tintCache` and `URLCache`; no rules/state touched. Actual jetsam/memory-warning test **PENDING DEVICE**. |
| Info.plist keys / orientation / minimum OS | Device-readiness audit (original app is UE mobile, not plist-based) | `Info.plist:1-47`; `build.sh:8-23` | Audited / unchanged | See section 3. |
| Guarded APIs | n/a | `main.swift:17-19` `#if targetEnvironment(simulator)` around `DGControlServer.shared.start()` | Implemented | Keeps live-viewer HTTP bridge (`127.0.0.1:8091`, `DGControl.swift:17-25`) simulator-only; device build opens no listening socket. `DG_*` env hooks are unaffected on device. |
| Existing `DG_*` hooks | Debug flags in `Flow.swift`/`Walk.swift` etc. | All previous names still present (script diff: removed `[]`, added `[]`); key hooks verified: `DG_INSTANT`, `DG_WALKLOOK`, `DG_WALKPOS`, `DG_WALKAUTO`, `DG_WALKFOV`, `DG_WALKSPEED`, `DG_V12SELFTEST`, `DG_V12SETTEST`, `DG_SCREEN`, `DG_RESET_PROGRESS`, `DG_NOPERSIST`, `DG_NOGUIDE`, `DG_BAREXP` | Preserved | `DG_WALKLOOK` still calls `walk.applyLook(dx:dy:)` (`Flow.swift:788-795`); `DG_WALKAUTO` still drives `updateAuto` (`Walk.swift:299`). Remote viewer still uses `dgRemoteTouch` (gated during suspension). |

---

## 3. Info.plist / build.sh / package.sh audit

Files are byte-identical to `native/` (`sha256` parity verified). Status: **audited, no changes**
(version metadata 1.0.2 / 1 owned by U15/U18).

### Info.plist (`CFBundleShortVersionString 1.0.2`, `CFBundleVersion 1`)
| Key / aspect | Value / line | Assessment |
|---|---|---|
| Bundle id / executable / name | `com.pukey.drunkengoddessreflux` / `DrunkenGoddess` / `DrunkenGoddess` (lines 5-18) | Matches `Sources/main.swift` `@main final class AppDelegate` product module name `DrunkenGoddess` (`build.sh:18` `-module-name DrunkenGoddess`). |
| Min OS | `MinimumOSVersion 16.0` (lines 23-24) | Matches `build.sh:8,10` targets `arm64-apple-ios16.0[-simulator]` / x86_64 simulator. All new APIs (`AVAudioSession.setCategory(_:mode:options:)`, `UIApplication` notifications, `CADisplayLink`, `MTKView`, `AVPlayerItemVideoOutput`, `UIGraphicsImageRenderer`) are iOS 16-safe. No `@available`-guarded APIs needed. |
| Orientations | `UISupportedInterfaceOrientations` + `~ipad`: LandscapeLeft, LandscapeRight (lines 33-42) | Consistent with AppDelegate `.landscape` (`main.swift:23-25`) and StageVC `.landscape` (`Flow.swift:205`). Portrait omitted on both families. |
| Status bar | `UIStatusBarHidden true`, `UIViewControllerBasedStatusBarAppearance true` (lines 29-32) | Matches `StageVC.prefersStatusBarHidden` (`Flow.swift:202`). |
| Full screen | `UIRequiresFullScreen true` (lines 27-28) | Required for landscape-only iPad without multitasking/Split View. |
| Launch screen | `UILaunchScreen = <dict/>` (lines 43-44) | Valid iOS 14+ plist launch screen (blank system background). **No launch storyboard/asset**; on a full-screen landscape device this should satisfy the launch-screen requirement, but runtime appearance is **PENDING DEVICE**. |
| Scene manifest | `UIApplicationSceneManifest = {UIApplicationSupportsMultipleScenes: false}` (line 45) | No `UISceneConfigurations`; app uses legacy `AppDelegate.window` (`main.swift:5-13`). Should run single-window; confirm on iOS 16+ **PENDING DEVICE**. |
| Bundle metadata gaps | No `CFBundleIcon*` / asset catalog, no `UIRequiredDeviceCapabilities` (e.g. `metal`), no `UIInterfaceOrientation` legacy key, no `ITSAppUsesNonExemptEncryption` | Not blocking for unsigned/TrollStore install; noted as **PENDING ASSET/UNKNOWN** (icon absent in this kit). |

### build.sh
- Mode selects `iphonesimulator` (arm64 / x86_64) or `iphoneos` arm64, both `ios16.0` (`build.sh:8-10`).
- Copies `Info.plist` and `Resources/.` into `.app` (`build.sh:12-13`) — `Resources` on this Windows kit contains only `data/`, `text/`, `wb/`; full `bar/`, `img/`, `fonts/`, `frames/` live on the Mac host (see section 6).
- `PlistBuddy` injects `CFBundleSupportedPlatforms`, `DTPlatformName`, `UIDeviceFamily [1, 2]` (`build.sh:14-17`).
- Compiles `Sources/*.swift` (glob automatically includes new `InputRouter.swift`, `PlatformLifecycle.swift`) with `-parse-as-library -O -module-name DrunkenGoddess` and frameworks: UIKit, AVFoundation, CoreImage, CoreMedia, Metal, MetalKit, QuartzCore, CoreVideo (`build.sh:18-21`). New code only uses UIKit/AVFoundation/QuartzCore/Foundation (already linked).
- Device builds ad-hoc sign: `codesign --force --sign - --timestamp=none` (`build.sh:22`).
- `sh -n build.sh` passed on Windows (Git sh).

### package.sh
- Packages `build/device/DrunkenGoddess.app` into `Payload/` and zips to `DrunkenGoddess.ipa` in cwd (or `$1`), prints `shasum` + `unzip -l` (`package.sh:1-13`). `sh -n package.sh` passed.
- Disclosed operational note: default output is `./DrunkenGoddess.ipa`, not the Mac host canonical `/var/jb/tmp/dg/DrunkenGoddess.ipa`; the Mac build host must keep a single canonical IPA as per project rules. No duplicate IPAs were created here (Windows host, no IPA built).

---

## 4. Static verification actually run on this Windows host

Environment: Windows RDP, no Xcode/xcrun/swift/swiftc/iOS SDK/simulator. Available: Node 22.24.0,
Python 3.12.10, Git 2.56.1 (`sh`, `diff`). Temporary tooling was installed under
`C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode` (`tree-sitter` 0.22.4 + `tree-sitter-swift` 0.7.1).

| Check | Command | Result |
|---|---|---|
| Swift syntax parse (grammar-level, not typecheck) | `node swiftparse.js C:\agent-kit\Sources` | **24/24 files OK, `TOTAL ERRORS: 0`** (`Walk.swift` final re-check after last edits OK). |
| Delimiter/token balance (strings, nested comments, interpolation) | `python swiftcheck.py C:\agent-kit\Sources` | **24/24 files OK, `TOTAL ERRORS: 0`**. |
| Info.plist parse/values | `python -c "import plistlib; ..."` | Valid plist; keys printed and consistent with audit above. |
| Shell script syntax | `sh -n build.sh; sh -n package.sh` | exit 0 both. |
| `DG_*` hook preservation | regex diff of `DG_[A-Z0-9_]+` over `native/Sources` vs `Sources` | removed `[]`, added `[]`; key knobs present (`DG_WALKLOOK`, `DG_WALKPOS`, `DG_WALKAUTO`, `DG_V12SELFTEST`, `DG_V12SETTEST`, `DG_INSTANT`, `DG_SCREEN`, `DG_RESET_PROGRESS`, `DG_NOPERSIST`, etc.). |
| Changed-file inventory | `git diff --no-index --numstat native/Sources Sources` | 14 files changed (see section 1), 2 new files; all other Swift files unchanged. |

**Not performed here (cannot be done on Windows):**
`xcrun swiftc -parse`, simulator/device build, `codesign`, simulator launch, device install/run,
screenshots, plist runtime behavior, Instruments/memory warning. All are **PENDING MAC/DEVICE**.

---

## 5. PENDING MAC / DEVICE test checklist

Mark each item with command/result on the Mac/device host; do not mark done from this report alone.

### Mac host — build & static compile
- [ ] `xcrun swiftc -parse Sources/*.swift` clean (type/API check; tree-sitter is not a compiler).
- [ ] `sh build.sh simulator` clean; launch simulator app.
- [ ] `sh build.sh device` clean; `codesign` succeeds; `package.sh` produces single canonical IPA (keep one IPA at canonical path; do not leave duplicates).
- [ ] Verify full `Resources/` (`bar/`, `img/`, `fonts/`, `frames/`, `data/`, `text/`, `wb/`) is copied into `.app` on Mac host.

### Simulator / device — lifecycle
- [ ] Background/foreground during **walk scene**: stick/look frozen; resume continues at same pose; walk overlay redrawn; no stray tap on return.
- [ ] Background/foreground during **bar scene** and **movie/video**: `FamMoviePlayer`/`MovieView`/`BarStageView`/`MatchWorldView` continue where paused (frame does not jump more than one frame; reset `lastTime` prevents 0.1 s jump).
- [ ] Background/foreground during **match** (idle, cards, coin flip, hand open, loading pause): timers hold and resume, coin flip does not fast-forward, HUD/world freeze.
- [ ] Open **game menu** -> background -> foreground: menu and frozen state remain; closing menu resumes match. Also background while menu is closing (`teardownGameMenu` while suspended).
- [ ] **Audio interruption**: play movie/BGM, trigger phone call/Siri/alarm; game suspends; on `.ended` with `.shouldResume` resumes + audio reactivates; verify behavior without `.shouldResume` (game unfreezes, audio may stay inactive until next activation).
- [ ] Multiple suspend reasons overlap (audio interruption then background, etc.): stays frozen until all reasons clear.
- [ ] **Relaunch** after force-quit / OS termination: starts fresh at title; progress loaded from `UserDefaults` (`dg.progress.v12`) intact; `didEnterBackground`/`willTerminate` wrote `progress_save()` only after `progress_load()`; first-launch title does not create bogus save.
- [ ] Memory warning (Simulator menu or device): app continues; images reload from bundle (`Res.trimCaches`).

### Simulator / device — input & layout
- [ ] **Multi-touch**: left-thumb walk stick + right-thumb look simultaneously; second left-half finger does not steal walk; third look finger ignored; menu-corner touch priority over walk/look; lifting one finger does not reset the other.
- [ ] Stick dead-zone `<.15`, full speed at `Reach=130` picture points, knob clamp; `(-V.Y, V.X)` axes correspond to forward/strafe; `Walk: tap` fires only for short (<.4 s) non-moved touch; long drag/cancelled touch does not.
- [ ] `DG_WALKAUTO=1`, `DG_WALKLOOK=dx,dy`, `DG_WALKPOS=x,y,yaw,pitch`, `DG_V12SELFTEST=1`, `DG_V12SETTEST=1`, `DG_INSTANT=1`, `DG_SCREEN=...` still behave as before.
- [ ] **Rotation / aspect**: rotate device landscape L <-> R (iPhone + iPad); stage stays 1920x1080 scaled `min(w/1920,h/1080)` centered; no portrait; touch coordinates still align with stage after rotation.
- [ ] **Safe areas**: notch/Dynamic Island iPhone and iPad; menu corner at `(W-90,80)` and top-left HUD not clipped/under system UI; home indicator hidden; edge gestures deferred as intended.
- [ ] **Live viewer remote bridge**: simulator only (`#if targetEnvironment(simulator)`); `/touch` events route to walk/look/menu/tap; remote touches ignored while suspended; device build opens no port 8091 (verify with `lsof`/network inspector equivalent).
- [ ] Match **bottle hover**: confirm `DGTouchPointer` is not wired yet (no hover highlight from bottle pointing); design G13/G14 follow-up to call `MatchWorldView.bottleAt`/`setBottleHot`.
- [ ] `DG_MATCHPHASE`/bottle and other match debug flows unaffected; `Wide`/`Bar` scenes show no regression.
- [ ] Audio: verify category `.playback` plays with silent switch; confirm whether G01 wants different category/options (override `PlatformLifecycle.shared.audioCategory` before `start()` or reconfigure).

---

## 6. PENDING ASSET / unknowns / disclosures

1. **PENDING MAC/DEVICE**: no Xcode/`swiftc`/simulator/device on Windows; compile, runtime,
   screenshot, and device acceptance are not verified here. `tree-sitter-swift` parse and Python
   delimiter checks are syntax-level only and cannot catch type errors or linkage issues.
2. **Assets**: this Windows workspace has only `Resources/data`, `Resources/text`, `Resources/wb`
   (plus `native/` snapshot); `Resources/bar`, `img`, `fonts`, `frames` listed in
   `reference/resources-manifest.txt` are absent here and must be present on the Mac build host.
   Without `bar/bar_walk.json`, the walk grid falls back to open movement; without `bar_movies`
   the Fam movie does not play. This is an asset-delivery gap, not a code change.
3. **Walk scene interaction**: the ported opening walk has no examine target (`ADGWalker::Key`
   -> `Examine(At)`) and no `WB_GameMenu` overlay; `onTap`/`onMenuTap` are exposed and wired to
   log only (`Flow.swift:847-856`). `FDGTouch::Draw` overlay is drawn in `BarWalkController.draw`.
4. **Bottle pointer**: `DGTouchPointer` is recorded from `DGWindow.sendEvent` and remote touches
   but not yet consumed by `MatchWorldView.bottleAt`/`setBottleHot` (`MatchWorld.swift:422,435`);
   match glass hover (`pickGlassHover`) uses its own overlay path unchanged.
5. **Audio**: `.playback` category/mode/options is an assumption (UE original had no explicit
   AVAudioSession code in recovered C++). Volume settings (`volMaster/BGM/SE/Voice`) are parsed
   and tested by `Settings.swift` but not applied to `AVPlayer` instances by G14 (G01/media layer
   concern); `bar` movie player sets `isMuted = true` for the Fam overlay by design.
6. **Lifecycle persistence scope**: only `progress_save()` is called on background/terminate;
   full run snapshots are left to G06 via `registerSuspendHook`/`registerResumeHook`/`whenResumed`.
   State restoration is not enabled (relaunch starts fresh at title, matching default).
7. **Platform scope**: `PlatformLifecycle` walks `StageVC.current?.stage` subviews for
   `DGPlatformSuspendable`; any future view added outside `stage` (e.g. window-level overlay) must
   register itself or be added under `stage` to freeze/resume automatically. Deferred callbacks
   queued via `PlatformLifecycle.whenResumed` are flushed in FIFO order on resume; `dgDeferred`
   and `BattleView.pausedActions` are cleared on `clearStage()`/`cancelAll()`.
8. **Deprecated API warning**: `UIScreen.main.bounds` in `main.swift:9` is deprecated in newer
   SDKs (warning only on iOS 16 target); left unchanged to avoid shifting window initialization
   owned by existing bootstrap.
