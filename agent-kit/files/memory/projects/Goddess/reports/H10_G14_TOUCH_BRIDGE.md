# H10 - G14 platform/input: remote `/touch` bridge root-cause + lifecycle audit (follow-up)

**Workspace:** `C:\agent-kit` (Windows RDP host; canonical base `ccb606a` sources)
**Scope:** H10 follow-up only (not a G package / not in the v1.2 20-unit ledger). Edits limited to
remote-touch / bridge areas of `Sources/Flow.swift`, `Sources/DGControl.swift`, `Sources/WBView.swift`.
`Sources/PlatformLifecycle.swift` was audited read-only and **not edited** (no concrete hook bug found).
**Status:** Source diagnostics + stale-touch recovery edits complete and statically parsed on Windows.
**`xcrun swiftc -parse`, simulator build/run, wave-4 `/touch`, and device verification are PENDING MAC/DEVICE.**
Nothing below claims a Mac or device test result. The wave-4 commands and expected log lines are a
checklist to run on the Mac host, not observed output.

---

## 1. Bottom line

- **No coordinate-space or `hitTest`/`convert` defect was found in the bridge.** `/touch` x/y are
  normalized 0..1, clamped, multiplied by 1920/1080 (`Flow.swift:369-378`), `stage.hitTest(sp)` is in
  the 1920x1080 `stage` bounds, targets receive `convert(sp, from: stage)`, and the stage transform is
  uniform scale centered (`Flow.swift:318-327`). `SearchStageView.isUserInteractionEnabled = false`
  (`SearchStageView.swift:54-55`) correctly lets searches hit the parent `SearchSceneController`.
- **Wave-2 was largely unobservable and had two real remote-id stall hazards.** The old bridge:
  - silently returned on a missing active capture, wrong id, nil hit, or suspended app (`Flow.swift`,
    `WBView.swift`), and `DGControl.swift:132-140` returned HTTP 400 on malformed JSON with no log;
  - discarded `remoteTouches` on `clearStage`/suspend without telling the target (`Flow.swift:384`,
    `Flow.swift:1567` in the pre-H10 snapshot), so a `WBTreeView` remote press/slider could remain
    stuck;
  - in `WBTreeView.dgRemoteTouchBegan` returned forever when `remoteTouchId != nil`; a lost `ended`
    with the same id permanently blocked that tree; `StageVC.dgRemoteTouch` also ignored a repeated
    `began` id instead of cancelling the old capture.
  H10 adds rate-limited `DGTOUCH`/`WBTOUCH` diagnostics and recovers stale ids without changing normal
  coordinate/hit behavior.
- **Lock In / button presses (likely main cause of wave-2 "focus only"):** `MatchChoiceController`
  sets `needsFocusFirst = true` on both hand buttons (`MatchFlowUI.swift:59-65`), matching reference
  touch behavior (`DGMatchUI.cpp:201-207`, `DGScreen.cpp:67-70`): under touch, the **first tap only
  focuses** (`FocusHand`/`Look`), and a **second tap** activates `Pressed`. So wave-2 likely sent one
  tap and observed only focus (not a bridge loss). Wave-4 must use two taps at the right-hand button
  center; H10 logs will show `focusOnly` on tap 1 and `press`/`lock_in` after tap 2. If two taps still
  fail, the new logs identify the exact stage (HTTP parse, hit, responder, focus, press callback).
- **Out-of-scope fidelity bug found while auditing the same path:** `MatchFlowUI.focusChanged`
  (`MatchFlowUI.swift:125-142`) compares the focused **child** button view returned by
  `h.button(in:s,named:)` against the component **root** views returned by `h.find(s,"NavButtonLeft/Right")`.
  Those never match, so `Look(hand, ...)` animations / hand color / `Match: SE FocusHand` log do not run
  on focus changes. Details and exact proposed patch are in section 4; **not applied** (outside H10 scope).
- **Search drags:** static chain is intact; `SearchSceneController` is the hit target and
  `applyLook` changes yaw/pitch (`SearchScene.swift:352-359,671-704`), but there is **no pose/look log**
  in `SearchScene` (H05 scope), and drags are ignored if `DG_SEARCHNOCTRL` is set, if paused, or if
  `walking` is false (`SearchScene.swift:282,671-694`). H10 bridge logs now prove whether events
  reached `SearchSceneController`; an H05 pose-log patch proposal is in section 4.
- **Lifecycle audit:** no concrete hook bug found. Suspend/resume ref-counting, deferred Flow callback
  flush, and G06 SaveSystem hook installation are single-shot/idempotent (section 3). No
  `PlatformLifecycle.swift` edit; remote captures are now cancelled+logged on `suspend` and `clearStage`.

---

## 2. Root-cause / chain audit (file:line)

Reference paths are under `reference/reflux-player/Player/Source/DrunkenGoddess/`.

### 2.1 HTTP ingest and suspended/no-stage handling

| Stage | Code | Finding |
|---|---|---|
| `DGControlServer` guard | `Sources/main.swift:17-19` `#if targetEnvironment(simulator)` around `DGControlServer.shared.start()` | Intact/unchanged; device build does not start port 8091. |
| `/touch` route | `Sources/DGControl.swift:121-123`, `131-154` | Malformed JSON was dropped with only HTTP 400 and no log. Missing `StageVC.current` was silently ignored. H10 now logs both cases (`DGControl.swift:131-152`). |
| `PlatformLifecycle.suspended` gate | `Sources/Flow.swift:371-375` | Suspended app drops touches (correct G14 freeze); previously silent. H10 logs rate-limited `DGTOUCH bridge dropped ... reason=suspended`. |
| Normalized coords | `Sources/Flow.swift:376-379` | `x,y` clamped to 0..1 and scaled to 1920x1080; consistent with `stage` bounds set in `StageVC.viewDidLoad`/`viewDidLayoutSubviews` (`Flow.swift:192-201,318-327`). No bug. |

### 2.2 Hit testing / responder dispatch / coordinate conversion

- `Flow.swift:390` calls `stage.hitTest(sp, with: nil)`. `stage` is the 1920x1080 container whose
  transform is a centered uniform scale; `hitTest` expects the receiver (`stage`) coordinate space,
  and `sp` is already in stage points. **No bug.**
- Hit view may be an inner view; the loop at `Flow.swift:394-404` walks `superview` until a
  `DGRemoteTouchable` is found, stores that target as the capture, and sends
  `cur.convert(sp, from: stage)` (`Flow.swift:400`). `convert(_:from:)` is correct across the scaled
  stage and for `WBTreeView`/`SearchSceneController`/`TouchCatcher` overlays.
- `WBTreeView.buttonHit` (`WBView.swift:1415-1430`) uses `modalScope ?? rootView`, checks
  `isButtonClass` + `onPress != nil` + `bounds.contains(convert(point,from:self))` +
  `isInteractive` (not collapsed/hidden/opacity 0). It works in `WBTreeView` coordinates (the point
  converted from stage at the bridge). **No coordinate bug.**
- `WBTreeView` logs now resolve the actual blueprint button child; expanded components keep the
  instance name on the component root (e.g. `NavButtonRight`) and the button child is named
  `NavButton`, so `dgNodeName` (`WBView.swift:1557-1568`) logs `NavButtonRight/NavButton`
  (and `GameMenuOpenButton/OpenButton`) for unambiguous wave-4 evidence.
- `modalScope`: while a tutorial/guide/help scope is open (`MatchUI.swift:3078,3101`), buttons outside
  that scope are intentionally unreachable. `WBTreeView.beginTouch` logs `hit=none background
  modalScope=0|1` when nothing is hit (`WBView.swift:1498-1501`, new H10 log). If wave-4 enters such
  a scope, the log will show it.
- Other remote responders: `TouchCatcher` (`MatchUI.swift:4-16`) overlays the stage during pick/drag
  interactions; `SearchSceneController` (`SearchScene.swift:671-704`) covers the search scene;
  `MatchWorldView`/`EventScene` etc. have handlers. If a `TouchCatcher` is mounted, it is expected to
  be the topmost hit target; H10's `target=` log will show it.

### 2.3 Remote touch id tracking (real bridge hazards fixed)

- **Pre-H10 `StageVC`:** `remoteTouches: [Int: UIView]`; `clearStage()` did `remoteTouches.removeAll()`
  and `dgPlatformSuspend()` did the same (`Flow.swift` baseline), with **no cancel callback** to the
  captured target (`WBTreeView` kept `pressCandidate`/`sliderDrag`/`remoteTouchId` until its own
  `dgPlatformSuspend` ran, and a target not in the walk or a press started while suspended could
  linger). Also, a second `began` for an id already in `remoteTouches` was ignored, leaving the old
  capture active if the viewer re-sent `began` after a lost `ended`.
- **Pre-H10 `WBTreeView`:** `dgRemoteTouchBegan` had `guard remoteTouchId == nil else { return }`.
  Any lost `ended` (viewer reload, dropped socket event, app pause) left `remoteTouchId` non-nil and
  **blocked every future remote touch on that tree**, including Lock In/menu/search-adjacent HUD
  trees. `dgRemoteTouchMoved/Ended` with a mismatched id were silently ignored.
- **H10 fix:** `StageVC` stores `RemoteCapture { target, lastStagePoint, moves }` and, on suspend or
  `clearStage`, sends `dgRemoteTouchEnded(cancelled: true)` to each target and logs `DGTOUCH bridge drop`.
  A repeated `began` id cancels the prior capture before starting the new one (`Flow.swift:354-364,384-404`).
  `WBTreeView` cancels a stale active id on a new `began` for that same id (`WBView.swift:1576-1595`);
  a different active id is still ignored (one remote finger per tree) but logged rate-limited.
  Normal behavior, coordinates, and one-touch-per-tree semantics are preserved.

### 2.4 Button presses / Lock In (wave-2 "focus hover works, press unconfirmed")

- Reference `UDGChoice::Ready` gives both hand buttons `SoundClick = "ClickHand"`,
  `SoundFocus = "FocusHand"`, `bDrops = true`, and `OnPress -> Pressed(R)`
  (`DGMatchUI.cpp:201-211`). `UDGButton::HClicked` (`DGScreen.cpp:65-70`): when `FDGTouch::On()` and
  `bDrops` and the focused button is not this one, it only focuses and returns; a later click calls
  `Press()`. On mobile `FDGTouch::On()` is true (`DGTouch.cpp:25-31`), so **under touch the first tap
  on an unfocused hand button focuses it; the second tap activates it**. `UDGChoice::FirstFocus()`
  returns `NavButtonRight` (`DGMatchUI.cpp:259`), used by keyboard/gamepad `Navigate`
  (`DGScreen.cpp:327-349`).
- Current Swift faithfully encodes that for touch: `present` sets `needsFocusFirst = true`, `onPress`,
  and `h.onFocusChange` (`MatchFlowUI.swift:47-71,125-142`); `beginTouch` focuses an unfocused button
  and returns without arming when `needsFocusFirst` (`WBView.swift:1483-1494`); `endTouch` invokes
  `onPress` and plays the click sound (`WBView.swift:1522-1540`).
- Reference choice-open callers (`DGMatch.cpp:200-211,494,525`) do **not** auto-focus `WB_Choise`;
  the first tap focusing is expected reference touch behavior, not a missing hook. **Do not expect a
  single wave-4 tap to produce Lock In.** Two taps are required; wave-4 commands in section 5 do that.
- Two related fidelity gaps (outside H10 edit scope; exact patches in section 4):
  1. `MatchFlowUI.focusChanged` compares child button views to root component views, so visual hand
     focus animation/`Match: SE FocusHand` log does not run even though `WBTreeView.focus()` applies
     button nav style and plays `FocusButton`. This likely explains why wave-2 showed only generic
     focus hover and no `FocusHand` log.
  2. `MatchChoiceController.present` never sets `soundClick = "ClickHand"` / `soundFocus = "FocusHand"`
     and `pressed()` only logs `Match: SE ClickHand` without playing it. Current audio is
     `ClickButton`/`FocusButton` (`WBView.swift:1373,1532`). H10 press logs show the actual
     `click=...` value, so this is observable.

### 2.5 Search camera drags (wave-2 unconfirmed)

- `Flow.showSearchScene` adds `SearchSceneController` full-stage, calls `startSearch`, then
  `setControlEnabled(true)` unless env `DG_SEARCHNOCTRL` is set (`Flow.swift:1130-1150`).
- `SearchStageView` disables its own interaction (`SearchStageView.swift:54-55`); the controller is
  the `DGRemoteTouchable`. `walking = searchActive && !paused && controlEnabled`
  (`SearchScene.swift:282`). Remote handlers ignore events unless `walking` (`SearchScene.swift:671-694`).
  Left half (`p.x < width/2`) is the remote stick; right half is remote look (`remoteLookId`).
- A right-half `moved` computes `dx/dy` from the last point and calls `applyLook(dx:dy:)`
  (`SearchScene.swift:690-694,352-359`), `lookDegreesPerPoint = 0.07 * lookSensitivityFactor`
  (default `0.07 * 2.25 = 0.1575 deg/pt`, `Settings.swift:276-281`). Static path is correct; **no
  pose/look log exists in SearchScene** (H05 scope), so wave-2 could not confirm a pose change.
- Wave-4 must launch without `DG_SEARCHNOCTRL`, avoid pause/menu, and use a right-half drag. H10
  `DGTOUCH` lines confirm the bridge hit/move counts; the H05 patch in section 4 adds the pose log.

---

## 3. Lifecycle audit (read-only; no `PlatformLifecycle.swift` edit)

Files read: `Sources/PlatformLifecycle.swift`, `Sources/Flow.swift`, `Sources/PlatformLifecycle` call
sites, `Sources/SaveSystem.swift`.

| Check | Evidence | Result |
|---|---|---|
| Ref-counted suspend reasons | `PlatformLifecycle.swift:151-164` inserts `reason`; returns early if already `suspended` (logs `already suspended`). Only the first reason calls `StageVC.dgPlatformSuspend`, walks the stage tree post-order, and runs suspend hooks. | Correct; no duplicate participant freeze/hook. |
| Ref-counted resume | `PlatformLifecycle.swift:166-185` removes only a held reason; returns unless `reasons.isEmpty && suspended`; snapshots & clears `deferred` before invoking each callback once. | Correct; unmatched resume ignored; no duplicate flush. |
| Flow deferred timers | `Flow.swift:504-541` (`after`/`animate`) queues callbacks into `StageVC.dgDeferred` only when suspended; `StageVC.dgPlatformSuspend/Resume` (`Flow.swift:1646-1663`) and `PlatformLifecycle.deferred` are separate queues, each flushed once. `screenToken` guards stale callbacks after screen changes (`Flow.swift:505-512,524-535`). | Single flush; stale flow callbacks dropped by `screenToken`. |
| G06 SaveSystem hooks | `Flow.swift:202` calls `g06SaveSystemInstall()` once in `viewDidLoad`; `SaveSystem.swift:44,70-84` has `g06SaveSystemInstalled` guard; hooks keyed by `"g06.save"` (`PlatformLifecycle.swift:65-66` dictionary assign). | Not double-registered. |
| G05/other reset paths | Only `SaveSystem.swift` calls `registerSuspendHook`/`registerResumeHook`; no reset path re-registers hooks. | No duplicate registration found. |
| Remote captures across suspend | Pre-H10 only cleared the dictionary silently. H10 `StageVC.dgPlatformSuspend` (`Flow.swift:1646-1648`) now calls `dgDropRemoteTouches(reason:"suspend")`, which cancels each target and logs; `clearStage` (`Flow.swift:464`) does the same with `reason=clearStage`. `WBTreeView.dgPlatformSuspend` (`WBView.swift:1108-1114`) still cancels local touches and clears `remoteTouchId`. | Fixed without editing `PlatformLifecycle.swift`. |

---

## 4. Changes made in H10 (edits applied)

### 4.1 `Sources/Flow.swift` (bridge/diagnostics only)

| Lines (current) | Change |
|---|---|
| `134-142` | `RemoteCapture { target, lastStagePoint, moves }`; `remoteTouches: [Int: RemoteCapture]`; `remoteLogAt` rate-limit keys; `remoteOrphanMoves` counter. |
| `336-340` | `dgDescribeView` logs `WBTreeView(<screenName>)`, `WBNodeView(<name>)`, or class name. |
| `343-350` | `dgRemoteLog(rateKey:minInterval:_:)` rate-limited `dgLog("DGTOUCH " + ...)`. |
| `354-364` | `dgDropRemoteTouches(reason:)` sorts active ids, removes captures/log keys, sends `dgRemoteTouchEnded(id:point:cancelled:true)` to each target, logs `DGTOUCH bridge drop id=.. target=.. moves=.. reason=..`. |
| `369-437` | `dgRemoteTouch`: suspended drops logged (1 s key); `began` cancels a stale same-id capture and logs `stale target=... -> cancelled`, logs hit/target or `hit=nil dropped` / `target=none dropped`; `moved` logs rate-limited orphan (1 s) and delivered moves (first + at most every 0.5 s, logs `target` + cumulative `moves=`); `ended`/`cancelled` logs rate-limited orphan (0.5 s) or delivered `target moves= inside=0|1`; unknown phase logs rate-limited dropped. Coordinates, clamping, hitTest, convert unchanged. |
| `464` | `clearStage()` calls `dgDropRemoteTouches(reason: "clearStage")` replacing silent `remoteTouches.removeAll()`. |
| `1647` | `dgPlatformSuspend()` calls `dgDropRemoteTouches(reason: "suspend")` replacing silent `remoteTouches.removeAll()`. |

`showSearchScene` (`Flow.swift:1130-1150`) and all other Flow logic were left unchanged.

### 4.2 `Sources/DGControl.swift`

| Lines (current) | Change |
|---|---|
| `131-141` | Malformed JSON now logs `DGTOUCH http bad json bytes=<n> body=<96-byte sanitized preview>` before the existing HTTP 400 response (newlines replaced). |
| `146-152` | If `StageVC.current == nil`, logs `DGTOUCH http drop phase=.. id=.. reason=no-stage` and returns; otherwise calls `stage.dgRemoteTouch` exactly as before. |

### 4.3 `Sources/WBView.swift` (remote-touch diagnostics + stale-id recovery)

| Lines (current) | Change |
|---|---|
| `1092-1095` | `remoteMoveLogAt`, `remoteMoveLogCount`, `remoteMismatchLogAt` diagnostics state. |
| `1469-1503` | `beginTouch(at:remoteId:)` optional remote id for logs only. Same behavior for local touches. Remote logs: slider hit, disabled button ignored, focus-only (`needsFocusFirst=1 prev=...`), focus then arm, already-focused arm, background/no button (`modalScope=0|1`). |
| `1514-1548` | `endTouch(at:remoteId:)` optional remote id for logs only. Same behavior for local touches. Remote logs: slider end, press (`button`, `click`, `hit`), release cancelled (`hit` mismatch), dropped (`inBounds`/`interactive`), or no press/slider. |
| `1557-1568` | `dgNodeName` now prefixes the owning expanded component instance name for direct blueprint children (`NavButtonRight/NavButton`, `GameMenuOpenButton/OpenButton`) so remote logs distinguish left/right hand buttons and HUD menu button. |
| `1569-1574` | `dgTouchPoint`, `dgPointerLog("WBTOUCH \(screenName) ...")`. |
| `1576-1595` | `dgRemoteTouchBegan`: if `remoteTouchId` is the same id (lost prior end), logs `began id=.. stale active=.. -> cancel`, calls `cancelTouch()`, clears id, and accepts the new began; if a different id is active, logs rate-limited ignore and returns (behavior unchanged). Resets move log counters; calls `beginTouch(at:remoteId:)`. |
| `1596-1616` | `dgRemoteTouchMoved`: mismatched id logs rate-limited ignore; active id logs first move then at most once per 0.5 s with `slider=...`, `button=... navPressed=...`, or `none(no press/slider)` and `total=N`; calls `moveTouch` unchanged. |
| `1617-1635` | `dgRemoteTouchEnded`: mismatched id logs rate-limited ignore; cancelled logs if a press/slider was active then `cancelTouch()`; normal end calls `endTouch(at:remoteId:)`. |

`moveTouch` (`WBView.swift:1504-1513`), local `touchesBegan/Moved/Ended/Cancelled` (`:1453-1467`),
focus/button/slider hit logic were not changed except the added log path. `PlatformLifecycle.swift` was
not edited.

### 4.4 Scope inventory

Only these three Swift files were modified in this H10 session:
`Sources/Flow.swift`, `Sources/DGControl.swift`, `Sources/WBView.swift`.
No task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`), queue/current-task files, or other
agents' workspaces were touched. `native/` is an older snapshot and was not edited.

---

## 5. Read-only patch proposals (other owners / out of H10 scope; NOT applied)

### 5.1 H05 - `Sources/SearchScene.swift` pose/look logging + ignored remote log

Current `applyLook` (`SearchScene.swift:352-359`) and remote handlers (`:671-704`) have no logs, so a
wave-4 drag cannot be proven to change yaw/pitch from logs alone. Proposed patch (needs H05 owner):

```swift
// Around SearchSceneController properties near line 83:
private var lookLogAt: CFTimeInterval = 0
private var lookMoveCount = 0

// Replace applyLook (lines 352-359):
/// Mouse / touch drag look in points (dx right, dy down).
/// Original: mouse delta * .07 * (Steps[idx] * 3.75); pitch clamps to +/-89 with look invert.
func applyLook(dx: Float, dy: Float) {
    let sens = Settings.shared.lookDegreesPerPoint
    let inv = Settings.shared.lookInvertFactor
    let yaw0 = pose.yaw, pitch0 = pose.pitch
    pose.yaw += dx * sens
    pose.pitch = min(Self.pitchLimit, max(-Self.pitchLimit, pose.pitch - dy * sens * inv))
    lookMoveCount += 1
    let now = CACurrentMediaTime()
    if lookMoveCount <= 2 || now - lookLogAt >= 0.5 {
        lookLogAt = now
        dgLog("SearchScene: look moves=\(lookMoveCount) dx=\(dx) dy=\(dy) yaw=\(yaw0)->\(pose.yaw) pitch=\(pitch0)->\(pose.pitch) sens=\(sens) inv=\(inv) walking=\(walking ? 1 : 0) control=\(controlEnabled ? 1 : 0) paused=\(paused ? 1 : 0) active=\(searchActive ? 1 : 0)\n")
    }
}

// In dgRemoteTouchBegan (line 671): replace guard with:
guard searchActive, !paused, walking else {
    dgLog("SearchScene: remote began ignored id=\(id) at=(\(Int(p.x)),\(Int(p.y))) active=\(searchActive ? 1 : 0) paused=\(paused ? 1 : 0) walking=\(walking ? 1 : 0) control=\(controlEnabled ? 1 : 0)\n")
    return
}

// In dgRemoteTouchEnded (line 701): add a log after clearing remoteLookId:
} else if remoteLookId == id {
    remoteLookId = nil
    dgLog("SearchScene: remote look end id=\(id)\n")
}
```

This does not change gameplay behavior; it makes the pose change observable. Note `walking` is
`searchActive && !paused && controlEnabled` (`SearchScene.swift:282`), so `DG_SEARCHNOCTRL` launches
will log `ignored ... control=0` by design.

### 5.2 `Sources/MatchFlowUI.swift` focusChanged lookup bug (fidelity, out of H10 scope)

`focusChanged` (`MatchFlowUI.swift:125-142`) does:

```swift
let left = h.find(s, "NavButtonLeft")
let right = h.find(s, "NavButtonRight")
```

`h.find` returns the expanded component **root** `WBNodeView` named `NavButtonLeft/Right`
(`WB.swift:127-156`), while `MatchChoiceController.present` focused the **button child** returned by
`h.button(in: s, named: "NavButtonRight")` (`WBView.swift:1262-1274,1676-1680`, blueprint child
`NavButton`). Therefore `b === left` / `b === right` are false, `prevFocusSide` stays `nil`, and
`look(new, true)` + `Match: SE FocusHand Right/Left` never run. Proposed fix:

```swift
// MatchFlowUI.swift:127-128
let left = h.button(in: s, named: "NavButtonLeft")
let right = h.button(in: s, named: "NavButtonRight")
```

Optional audio fidelity in the same file (reference `DGMatchUI.cpp:206,240-242` plays `ClickHand` as
button `SoundClick` and `FocusHand` as `SoundFocus`): in `present` after lines 60/64 add
`bl.soundClick = "ClickHand"; bl.soundFocus = "FocusHand"; br.soundClick = "ClickHand"; br.soundFocus = "FocusHand"`.
Keep `pressed`'s `Match: SE ClickHand` log, but note with `soundClick` set the actual SE is played by
`WBTreeView.endTouch` at press time; currently the log line is emitted while audio plays `ClickButton`.

**Initial focus:** Reference `DGMatch.cpp:200-211,494,525` does not auto-focus `WB_Choise`; under touch
the first tap focuses only, so no patch is proposed here for wave-4. If the product later decides that
single-tap Lock In should replace reference touch semantics, add a quiet initial-focus helper in
`MatchChoiceController` that sets `h.focus(br, quiet: true)` plus `prevFocusSide = true; look(true, true)`
(no `SE FocusHand`) and call it after each `present` site (`MatchUI.swift:1148,1234,2564,2956,2964`).
That is a deliberate gameplay deviation and should not be presented as a wave-2 bug fix without Mac
evidence.

---

## 6. Static checks actually run on this Windows host

Environment: Windows RDP, no Xcode/`xcrun`/`swift`/`swiftc`/simulator. Python 3.12.10, Node 22, Git/sh.
Temporary tooling under `C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode`:
`tb` tree-sitter + `tree-sitter-swift` grammar parser (`swiftparse.py`).

| Check | Command | Result |
|---|---|---|
| Swift grammar parse (all workspace sources) | `python C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode\swiftparse.py` after final edit | **`parsed 49 files, errors in 0`** (syntax/grammar only; not a typecheck) |
| Simulator-only bridge guard | `Select-String Sources\main.swift -Pattern targetEnvironment` | `main.swift:17 #if targetEnvironment(simulator)`, `:18 DGControlServer.shared.start()`, `:19 #endif` intact |
| Remote clear-on-suspend/clearStage | grep `dgDropRemoteTouches` | calls at `Flow.swift:464` and `Flow.swift:1647`; helper at `Flow.swift:354` |
| Modified-file inventory | `Get-ChildItem Sources -File \| Sort LastWriteTime -Descending` | only `WBView.swift`, `DGControl.swift`, `Flow.swift` modified in this session; all other source timestamps unchanged |
| Bridge log prefixes present | grep source | `DGTOUCH http` (`DGControl.swift:138,148`), `DGTOUCH bridge` (`Flow.swift:343-431`), `WBTOUCH` (`WBView.swift:1573-1634`) |
| H10 edit diff reviewed | `git --no-pager diff --no-index native/Sources/<f> Sources/<f>` for Flow/WBView/DGControl | only intended bridge/log regions changed; no unrelated logic touched (note `native/` is an older snapshot; use H10 session timestamps for scope) |

**Not performed here (PENDING MAC/DEVICE):** `xcrun swiftc -typecheck`/`-parse`, simulator build,
simulator launch, live viewer relay, `/touch` execution, screenshots, device build/sign/install,
background/interruption runtime, AVAudioSession behavior, and wave-4 log evidence. Tree-sitter parsing
cannot detect Swift type errors, missing imports, or linkage problems; the H10 edits were also reviewed
manually for types/argument labels, but **compile remains PENDING MAC**.

---

## 7. Mac wave-4 `/touch` verification commands (to run on the Mac simulator host)

Preconditions: app installed in the booted simulator as `com.pukey.drunkengoddessreflux`; full
`Resources/` present on the Mac host; no other process on `127.0.0.1:8091`; launch **without**
`DG_SEARCHNOCTRL`; app active (not paused/background). Logs go to `NSTemporaryDirectory()/dg.log`
inside the app data container (`BarRenderer.swift:8-17`; also mirrored as `NSLog` `DGLOG ...`).

```sh
BUNDLE=com.pukey.drunkengoddessreflux
DATA=$(xcrun simctl get_app_container booted "$BUNDLE" data)
LOG="$DATA/tmp/dg.log"

dg_touch() { # phase id x y   (x,y normalized 0..1 stage coords)
  curl -sS -X POST "http://127.0.0.1:8091/touch" \
    -H 'Content-Type: application/json' \
    -d "{\"phase\":\"$1\",\"id\":$2,\"x\":$3,\"y\":$4}"; echo
}
```

### 7.1 Lock In button press (two taps, bottle choice)

```sh
xcrun simctl terminate booted "$BUNDLE" 2>/dev/null || true
rm -f "$LOG"
SIMCTL_CHILD_DG_SCREEN=match SIMCTL_CHILD_DG_NOGUIDE=1 \
  xcrun simctl launch booted "$BUNDLE"
sleep 4
curl -sS http://127.0.0.1:8091/health; echo
grep -E 'Match: (choice open|bottles ready)|Flow: search' "$LOG" | tail -n 5

# Right-hand NavButton center derived from Resources/wb/WB_Choise.json:
# stage ≈ (1718, 859) -> normalized (0.895, 0.796).
# Tap 1: focuses the right hand only (needsFocusFirst=1; reference touch semantics).
dg_touch began 1 0.895 0.796; sleep 0.12; dg_touch ended 1 0.895 0.796
sleep 0.6
# Tap 2: presses Lock In; then ClickRightHand2 (+0.3 s) and lock_in (+0.8 s).
dg_touch began 2 0.895 0.796; sleep 0.12; dg_touch ended 2 0.895 0.796
sleep 1.8
grep -E 'DGTOUCH|WBTOUCH|Match: (SE|lock_in|choice|SE PutGlass)' "$LOG" | tail -n 40
```

Expected evidence (exact lines depend on current focused button / earlier focus, but shapes are):

```text
DGTOUCH bridge began id=1 at=(1718,859) hit=WBTreeView(WB_Choise) target=WBTreeView(WB_Choise)
WBTOUCH WB_Choise id=1 at=(1718,859) hit button=NavButtonRight/NavButton focusOnly needsFocusFirst=1 prev=none
WBTOUCH WB_Choise id=1 at=(1718,859) end no pressCandidate/slider
DGTOUCH bridge ended id=1 at=(1718,859) target=WBTreeView(WB_Choise) moves=0 inside=1
...
WBTOUCH WB_Choise id=2 at=(1718,859) hit button=NavButtonRight/NavButton alreadyFocused arm needsFocusFirst=1
WBTOUCH WB_Choise id=2 at=(1718,859) press button=NavButtonRight/NavButton click=ClickButton hit=NavButtonRight/NavButton
Match: SE ClickHand Right
Match: SE ClickRightHand2
Match: lock_in bonus=<N> coins=<C> bottles=<B>
Match: SE PutGlass glasses=...
```

Notes:
- `click=ClickButton` is the current audio fidelity gap; if the `MatchFlowUI` `soundClick` patch is
  later applied it becomes `click=ClickHand`.
- If tap 1 logs `hit=none background` or `hit button=...` at a different node, adjust coordinates or
  inspect the logged `hit=WBTreeView(...)`. If tap 2 logs no `press`, check whether `focusOnly` logged
  again (`needsFocusFirst` not cleared) or an `ignored active=` line points to a stale remote id; H10
  stale-id recovery is expected to log `stale active=... -> cancel` instead.
- A single tap is expected to produce only focus (`focusOnly`) and **no** `lock_in`.

### 7.2 Search camera drag (right half) + pose log

```sh
xcrun simctl terminate booted "$BUNDLE" 2>/dev/null || true
rm -f "$LOG"
# No DG_SEARCHNOCTRL here: Flow.showSearchScene enables control unless it is set.
SIMCTL_CHILD_DG_SCREEN=search SIMCTL_CHILD_DG_STEP=0 \
  xcrun simctl launch booted "$BUNDLE"
sleep 2.5
grep -E 'Flow: search scene|SearchScene:' "$LOG" | tail -n 10

# Right-half drag: (0.65,0.50) -> (0.80,0.50) over 0.8 s = dx 288 stage pt
# (~45.4 deg yaw at default 0.07 * 2.25 = 0.1575 deg/pt).
dg_touch began 10 0.65 0.50; sleep 0.10
for x in 0.67 0.69 0.71 0.73 0.75 0.77 0.79 0.80; do
  dg_touch moved 10 "$x" 0.50
  sleep 0.10
done
dg_touch ended 10 0.80 0.50
sleep 0.6
grep -E 'DGTOUCH|SearchScene: (look|remote)' "$LOG" | tail -n 40
```

Expected H10 bridge evidence (SearchSceneController is the target; WBTOUCH is not involved):

```text
DGTOUCH bridge began id=10 at=(1248,540) hit=SearchSceneController target=SearchSceneController
DGTOUCH bridge moved id=10 at=(<x>,540) target=SearchSceneController moves=1
DGTOUCH bridge moved id=10 at=(<x>,540) target=SearchSceneController moves=5   # ~0.5 s cadence
DGTOUCH bridge ended id=10 at=(1536,540) target=SearchSceneController moves=8 inside=1
```

Expected pose evidence **after H05 applies the section 5.1 patch** (not present in the current tree):

```text
SearchScene: look moves=1 dx=38.4 dy=0.0 yaw=<y0>-><y0+6.05> pitch=<p0>-><p0> sens=0.1575 inv=1.0 walking=1 control=1 paused=0 active=1
...
```

If bridge shows `target=SearchSceneController` and `moves=8` but no pose change, verify no pause/modal
scope and inspect `SearchScene.applyLook`/`dgRemoteTouchMoved`; if `hit=nil` or `target=none`, capture
`DGTOUCH bridge began ... hit=...` and check `stage.hitTest`/scene mounting. If launch has no
`Flow: search scene`, check `DG_SCREEN=search` reached `showSearchScene` and control is enabled (not
`DG_SEARCHNOCTRL`).

### 7.3 Menu tap (`GameMenuOpenButton` / HUD menu)

```sh
# Any active match with HUD visible (fresh launch or after 7.1; no tutorial/guide scope).
# GameMenuOpenButton rect from Resources/wb/WB_MainGame.json: x=40..165, y=30..80
# -> stage center (102,55) -> normalized (0.0534, 0.0509).
dg_touch began 20 0.0534 0.0509; sleep 0.12; dg_touch ended 20 0.0534 0.0509
sleep 0.6
grep -E 'DGTOUCH|WBTOUCH WB_MainGame|Match: GameMenu|WB_GameMenu' "$LOG" | tail -n 30
```

Expected evidence:

```text
DGTOUCH bridge began id=20 at=(102,55) hit=WBTreeView(WB_MainGame) target=WBTreeView(WB_MainGame)
WBTOUCH WB_MainGame id=20 at=(102,55) hit button=GameMenuOpenButton/OpenButton focus prev=<none|NavButton...> then arm needsFocusFirst=0
WBTOUCH WB_MainGame id=20 at=(102,55) press button=GameMenuOpenButton/OpenButton click=ClickButton hit=GameMenuOpenButton/OpenButton
Match: GameMenuOpenButton pressed phase=bottles
Match: GameMenu open phase=bottles ...
```

If the previous choice left `focusedButton` on a hand button, the line may say `alreadyFocused ...`
only if the HUD button was already focused; normally it is `focus prev=... then arm needsFocusFirst=0`.
If logs say `hit=none background modalScope=1`, a guide/tutorial scope is blocking input; close it first.

### 7.4 Lifecycle / remote-capture drop check (optional wave-4 addition)

```sh
# Start a remote drag and leave the finger down, then background the app
# (Simulator Hardware > Home, or opening another app).
dg_touch began 30 0.65 0.50
# ... press Home / launch another simulator app ...
sleep 1
grep -E 'DGTOUCH bridge drop|Platform: suspend|WBTOUCH.*(cancelled|stale)' "$LOG" | tail -n 20
# Return to the app:
grep -E 'Platform: resume|DGTOUCH|WBTOUCH' "$LOG" | tail -n 20
```

Expected: `DGTOUCH bridge drop id=30 target=SearchSceneController moves=0 reason=suspend`,
`Platform: suspend reason=inactive ...` (and subsequent `already suspended` if background also fires),
and no stuck remote touch after resume. On a non-search tree, `WBTreeView.dgPlatformSuspend` also
cancels local touch state (`WBView.swift:1108-1114`). These lifecycle runtime checks remain
**PENDING DEVICE/MAC** until executed.

### 7.5 Device/simulator guard check

- Simulator: `lsof -nP -iTCP:8091 -sTCP:LISTEN` should show the app process; device build must not
  listen on 8091 (`#if targetEnvironment(simulator)` at `Sources/main.swift:17-19`). Device test is
  **PENDING DEVICE**.

---

## 8. Residual limitations / disclosures

1. **PENDING MAC/DEVICE:** no `xcrun swiftc`, simulator, or device exists on this Windows host.
   `tree-sitter-swift` parsed all 49 files with 0 grammar errors; this is not a typecheck. Compile,
   link, runtime, wave-4 `/touch`, screenshots, and device acceptance must be run on the Mac/device
   host. None of the expected logs in section 7 have been observed yet.
2. **Two-tap touch semantics:** Reference mobile behavior requires focus-then-press on unfocused
   `bDrops` buttons; current Swift matches this via `needsFocusFirst`. Wave-4 Lock In test therefore
   uses two taps. A single tap producing only focus is expected, not proof of a bridge bug. Auto-focusing
   Lock In for single-tap play would be a deliberate deviation from reference touch behavior and was
   not applied.
3. **Out-of-scope fixes not applied:** `MatchFlowUI.focusChanged` root-vs-child mismatch and missing
   `ClickHand`/`FocusHand` sound overrides remain in the current tree (patches in section 5.2).
   Wave-4 logs will show `click=ClickButton` and may lack `Match: SE FocusHand` until that file is fixed
   by its owner.
4. **Search pose telemetry:** `SearchScene` still has no look/pose log; H10 only added bridge telemetry.
   The pose log lines in section 7.2 require H05's patch (section 5.1) or screenshot/manual camera
   observation. `DG_SEARCHNOCTRL`, pause state, and `controlEnabled` all gate input and are logged by
   H10 only at bridge level until the H05 patch adds SearchScene ignore logs.
5. **Telemetry volume:** `DGTOUCH` moved logs are first-move + every 0.5 s; `WBTOUCH` moved logs first +
   every 0.5 s per tree; mismatch/orphan logs throttled (0.5-1 s). Per-event high-frequency logs are
   intentionally avoided; cumulative `moves=N` is printed on end. `WBTOUCH` diagnostics only apply to
   remote touches (`remoteId != nil`); local touches keep the original behavior. `dgNodeName` prefixes
   only direct children of an expanded component root (covers the hand NavButtons and HUD OpenButton).
6. **`native/` snapshot:** `native/` is older than the canonical workspace `Sources/`; the H10 diff
   was reviewed against it, and modified-file timestamps were used to confirm only the three H10 files
   changed in this session.
7. **No task/progress edits:** no `task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`, queue,
   or other-agent files were modified. No GitHub repo/remote/upload was created.
