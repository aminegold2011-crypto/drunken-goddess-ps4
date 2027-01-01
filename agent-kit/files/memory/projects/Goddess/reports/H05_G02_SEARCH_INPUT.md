# H05 — G02 search scene: walk/look drag + debug hooks + settings / prop-state audit (follow-up)

**Status: DONE at source level on Windows RDP (static evidence only).**
**PENDING MAC:** `xcrun swiftc -parse Sources/*.swift`, real `swiftc` type-check, Metal shader compile, simulator build/run, real `/touch` drags + screenshots cannot be done on this host (no Xcode, `xcrun`, simulator or Swift toolchain; Python 3.12 + Node 22 were used, and `tree-sitter` / `tree-sitter-swift` were installed with pip for syntax checks). See [PENDING MAC](#pending-mac).

**Scope / edit set:** only the 5 G02 files (`Sources/SearchScene.swift`, `Sources/SearchTypes.swift`, `Sources/SearchRenderer.swift`, `Sources/SearchShaders.swift`, `Sources/SearchStageView.swift`). Changes are confined to **`Sources/SearchScene.swift`** and **`Sources/SearchTypes.swift`**; `SearchRenderer.swift`, `SearchShaders.swift`, `SearchStageView.swift` are unchanged. No edits to `Flow.swift`, `Walk.swift`, `InputRouter.swift`, `DGControl.swift`, `Settings.swift`, `SearchHudUI.swift`, task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`), `.agent/*`, queue/current-task files, or any G03 file. No GitHub repo/push/upload, no secrets written.

**Canonical base check (2026-12-26):** `C:/agent-kit/Sources` now matches `C:/agent-kit/native/Sources` (snapshot `2026-12-25T01:13:34Z`, main `ccb606a`) for all 47 other `.swift` files (CRLF-normalised); only `SearchScene.swift` (+276/−104 lines vs native) and `SearchTypes.swift` (+8 lines) differ — exactly the H05 edits below. **Merge = copy these two files into main `Sources/`.** Row numbers cited for read-only files are from the identical workspace/native copies; `Flow.swift` already contains `showSearchScene` (`Flow.swift:1049-1074`) and `DG_SCREEN=search` routing (`Flow.swift:208-225`).

---

## 1. Root-cause analysis: why simulator wave-2 `/touch` drag showed no logged pose change

### 1.1 Full touch path traced statically (main `ccb606a`)

| Step | Evidence (`file:line`) | What happens |
|---|---|---|
| 1 | `Sources/DGControl.swift:121-145` | HTTP `POST /touch` JSON `{phase, id, x, y}` → `handleTouch` defaults `phase="began"`, `id=1`, `x/y=0.5`; dispatches `StageVC.current?.dgRemoteTouch(phase:id:nx:ny:)` on the main queue. |
| 2 | `Sources/Flow.swift:130-131,185` | `StageVC.current = self` in `viewDidLoad` (not nil). |
| 3 | `Sources/Flow.swift:328-360` | `dgRemoteTouch`: returns early if `PlatformLifecycle.shared.suspended`; clamps `nx/ny` to 0..1 and maps to stage points `(nx*1920, ny*1080)`. On **`began`**: `stage.hitTest(sp, with: nil)`, walks up `superview`s to the first `DGRemoteTouchable`, stores `remoteTouches[id] = cur`, calls `cur.dgRemoteTouchBegan(id:point:cur.convert(sp, from: stage))`. On `moved`/`ended`/`cancelled`: looks up `remoteTouches[id]` and forwards with `target.convert(sp, from: stage)`. Other phase strings are ignored (`default: break`). |
| 4 | `Sources/Flow.swift:309-318` | `viewDidLayoutSubviews` sets `stage.bounds = 1920×1080` and a uniform scale transform `min(w/1920, h/1080)`. `sp` is in stage bounds space, which is what `stage.hitTest` expects. `cur.convert(sp, from: stage)` yields controller-space points when the controller frame equals `stage.bounds`. |
| 5 | `Sources/Flow.swift:1053-1074` (`showSearchScene`) | `DG_SCREEN=search`: `clearStage()` (removes all stage subviews, clears `remoteTouches`), `SearchSceneController.make(frame: stage.bounds)`, `stage.addSubview(sc)`, `sc.frame = stage.bounds`, `sc.startSearch(place:state:)`, then `sc.setControlEnabled(true)` unless `DG_SEARCHNOCTRL` is set. |
| 6 | `Sources/SearchStageView.swift:53-55`; `Sources/SearchScene.swift:100-126` | `SearchStageView` (`MTKView`) has `isUserInteractionEnabled = false`; hidden/visible `statusLabel` is a `UILabel` (non-interactive by default); `SearchSceneController` (UIView, interaction enabled by default) is therefore the deepest interactive view → `stage.hitTest` returns the controller → step 3 finds `SearchSceneController: DGRemoteTouchable`. |
| 7 | old `SearchScene.swift` (native): `671-684` began, `686-695` moved, `697-703` ended | `guard searchActive, !paused, walking`; `p.x < bounds.width * 0.5` → stick (`stickVec` from finger offset, radius 110), else look drag → `applyLook(dx: p.x - lookLast.x, dy: p.y - lookLast.y)`. `walking = searchActive && !paused && controlEnabled` (`:282`). |
| 8 | old `SearchScene.swift:354-359` + `591-605` + `458-486` | `applyLook`: `pose.yaw += dx * Settings.shared.lookDegreesPerPoint`; `pose.pitch = clamp(pose.pitch - dy * sens * invert, ±89)`. `frameTick` (CADisplayLink, `.common` mode) builds `makeRequest()` from `pose` and pushes `stageView?.renderRequest`; `SearchRenderer.draw` uses `request.actor/yaw/pitch/fov` at `SearchRenderer.swift:873-874`. |
| 9 | old logging: `SearchScene.swift:195` (`start`), `:116` (`setFocus`), `SearchStageView.swift:39,61,81`, `SearchRenderer.swift:251` | **Nothing logged touch receipt, look deltas, pose, or movement.** |

### 1.2 Findings: handler is wired, but wave-2 could not observe it

No Flow / WBView / DGControl / coordinate defect was found on the search path (steps 1–9 are consistent: stage 1920×1080, `hitTest` in bounds space, `convert(from: stage)`, `bounds` 1920×1080 after `sc.frame = stage.bounds` ⇒ `DGInputRouter.scale = 1`; `stageView`/`statusLabel` never intercept hits; `CADisplayLink` runs in `.common`; `walking` is true under `DG_SCREEN=search` without `DG_SEARCHNOCTRL`). The wave-2 symptom — *no logged pose change* — is explained by these in-scope causes:

1. **No pose telemetry at all (primary).** A working right-half drag modified `pose.yaw/pitch` silently; `dg.log` contains no pose line before or after H05. **Fixed:** rate-limited `SearchScene: pose yaw=… pitch=… pos=(…) fov=… speed=… lookDegPerPt=… inv=… tag=…` (10 Hz + on-change, forced on `start`/`look`/`auto`) plus touch began / ignored / tap logs (`SearchScene.swift:329-364, 501-521, 781-876`).
2. **Wrong drag region split / silent ignore.** Old code used a **50/50 split** (`p.x < bounds.width * 0.5` → stick). The original `FDGTouch::Down` (`reference/reflux-player/Player/Source/DrunkenGoddess/DGTouch.cpp:39-48`) uses: top-right **menu corner** (`MenuAt(90,80)`, hit radius `MenuR*1.4 = 64.4` at S=1) → Menu; else **`P.X < Sz.X * .42` and no Walk finger** → Walk stick; else if no Look finger → Look. Any wave-2 drag starting in the left 42–50% of the stage was a **stick** (moves `pos`, not `yaw`), and every ignored/rejected touch (e.g. `DG_SEARCHNOCTRL`, paused, drag inside the menu corner) returned silently — nothing in `dg.log` said so. **Fixed:** `SearchSceneController` now uses the shared `DGInputRouter` (`Sources/InputRouter.swift:37-166`, the G14 FDGTouch port already used by `BarWalkController`) with the original 42% walk region, menu corner, 130 reach, 14 dead zone, 0.6 look swipe gain, short-tap classification, and rate-limited `SearchScene: touch … IGNORED` diagnostics (`SearchScene.swift:345-350, 786-862`).
3. **Touch look path missing original constants/steps.** Old G02 applied raw stage-point deltas immediately to `applyLook` with no `.6` swipe gain (`DGTouch.cpp:55-56`: `Moved += By / S * .6`), no 14-point dead zone (`DGTouch.cpp:53`), no 0.25 s capture delay (`DGSearch.cpp:67`: `if (U->Captured() && now > CaptureT + .25) L = U->Moved*.07*Sens; U->Moved = 0;` with `CaptureT` stamped when capture turns on, `DGUI.cpp:222,230-231`), no short-tap → `LeftMouseButton` examine (`DGTouch.cpp:63` → `DGSearch.cpp:88-89`), and no menu-corner tap → `Tab` → `WB_GameMenu` (`DGTouch.cpp:44,63` → `DGSearch.cpp:40` `UDGSearchHud::OnBack`). **Fixed** (`SearchScene.swift:249-289, 368-392, 530-542, 864-876`; `SearchTypes.swift:579-587`).

**Reported to H10 (no patch requested):** `dgRemoteTouch` correctly forwards `began/moved/ended/cancelled`; only exact phase strings work and only after a `began` that lands on a `DGRemoteTouchable` (the Mac wave-4 steps below use those spellings). `DGControl.swift` and `Flow.swift` were left untouched.

---

## 2. Fixes (`file:line` — workspace files, post-edit numbering)

### `Sources/SearchScene.swift` (744 → 916 content lines; +276/−104 vs native `ccb606a`)

| # | Change | Lines | Why |
|---|---|---|---|
| 1 | Replaced old touch state (`stickTouch/lookTouch/remoteStickId/remoteLookId/stickCenter/lookLast/stickRadius=110`) with `DGInputRouter` state: `router`, `localTouchIds`, `nextTouchId`, `lookAccum`, `captureT`, `lastTouchLogT`; telemetry/hook state `lastPoseLogT`, `lastLoggedPose`, `debugFOV`, `debugSpeedMul`, `autoMode`, `autoLogT`, `poseLogInterval = 0.1` | `81-96` | Shared FDGTouch port (G14) + H05 telemetry/hooks. All stale identifiers removed (static check). |
| 2 | `removeFromSuperview()` clears `router`, local ids, `lookAccum`, `stickVec` | `166-174` | No stuck fingers when the Flow stage is cleared/removed. |
| 3 | `startSearch`: reset router/accum/hooks; `captureT = CACurrentMediaTime()`; call `applyDebugEnvHooks()`; `maybeLogPose(force:true, tag:"start")`; start log now also prints `fov`, `speed`, `lookDegPerPt`, `invert`, `specialEffect` | `176-217` | Capture-stamp semantics; hooks applied after `pose = place.pose`; observability at launch. |
| 4 | `stopSearch`: `lookAccum = .zero`, `router.clear()`, `localTouchIds.removeAll()` | `219-239` | Matches old teardown semantics. |
| 5 | `setPaused`: on pause `router.reset()`; on resume re-stamp `captureT` and clear `lookAccum`, `router.reset()`, `stickVec = .zero` | `249-266` | `DGUI.cpp:222/231`: changing capture state stamps `CaptureT` and clears `Moved`. |
| 6 | `setControlEnabled`: false→true re-stamps `captureT`, clears `lookAccum`, `router.reset()`, `stickVec = .zero`; true→false resets router/inputs. Repeated `setControlEnabled(true)` does not re-stamp | `268-289` | `DGSearch.cpp:67` drops look for 0.25 s after walking starts; avoids a stale finger becoming a look drag. |
| 7 | `fovValue = fovOverride ?? debugFOV ?? Settings.shared.searchFOV`; `walkSpeedValue = Settings.searchBaseSpeed * (debugSpeedMul ?? Settings.shared.searchSpeedScale) * ownerSpeedMul`; `specialEffectsValue = specialEffectOverride ?? Settings.shared.specialEffect` | `315-322` | Live settings + `DG_WALKFOV`/`DG_WALKSPEED` override (same formula as `DGSearch.cpp:72`: `280 * clamp(SearchSpeed,50,130)/100 * W->Speed`). |
| 8 | Pose telemetry: `f1/f0`, `poseSummary()`, `maybeLogPose(force:tag:)` → `dgLog("SearchScene: pose yaw=… pitch=… pos=(x,y,z) fov=… speed=… lookDegPerPt=… inv=… tag=…\n")` | `326-343` | H05 goal 2; rate-limited (10 Hz, skipped when pose unchanged, forced on start/auto). |
| 9 | Touch diagnostics: `logTouchIgnored(remote:id:p:phase:)` (≤4 Hz) → `SearchScene: touch <phase> IGNORED … walking= active= paused= control=`; `logTouchBegan` → `SearchScene: touch began id= remote= p=(x,y) job=walk|look|menu|nothing|none walking= bounds=WxH`; `jobLabel` | `345-364` | Makes ignored touches and job classification visible in `dg.log`. |
| 10 | `syncStick()` (`stickVec = router.stick`), `queueLook` (adds `By/S*.6` delta to `lookAccum` only while walking), `consumeLookAccumulator` (applies after `now > captureT + 0.25`, always clears accumulator), `resetInputWhileNotWalking` (`router.reset()` when not walking) | `366-392` | `DGTouch.cpp:54-56`, `DGSearch.cpp:67`, `DGTouch.cpp:66-67,76`. |
| 11 | `applyAutoHook(dt)`: when `DG_WALKAUTO != 0`, sets `padLook=(0.02,0)` (slow turn), `padMove=(0.6,0)` (forward), forces a `tag=auto` pose log every 0.5 s | `396-405` | Scripted sweep for simulator evidence without `/touch`. |
| 12 | `applyDebugEnvHooks()`: reads `DG_WALKFOV` (clamped 70…110), `DG_WALKSPEED` (≥0 multiplier), `DG_WALKAUTO` (Int), `DG_WALKPOS` (`x,y[,yaw[,pitch]]`, keeps place floor Z, pitch clamped ±89), `DG_WALKLOOK` (`dx,dy` raw accumulator points → `applyLook`), each logged as `SearchScene: hook …` / `SearchScene: looktest dx=… dy=… yaw a->b pitch c->d` | `409-441` | H05 goal 2: `DG_WALK*` hooks for the search scene (previously absent — see §3). |
| 13 | `applyLook(dx:dy:)` now also pushes `stageView?.renderRequest = makeRequest()` and `maybeLogPose(tag:"look")` | `514-521` | Immediate visual update on look (reference applies look before move in the same tick) + log on look. |
| 14 | `examine(_:)` also `router.reset()`, `stickVec = .zero`, `lookAccum = .zero` after `controlEnabled = false` | `530-542` | Walking stops directly in `examine` (not through `setControlEnabled`), fingers must not stay a live look drag. |
| 15 | `frameTick`: while walking `applyAutoHook(dt)` + `consumeLookAccumulator()` before gamepad look/move; while not walking `resetInputWhileNotWalking()`; `maybeLogPose()` each unpaused tick | `623-654` | Tick-side accumulator drain, input reset (`DGTouch.cpp:76`), movement/pose telemetry. |
| 16 | Local touches rewritten on `DGInputRouter`: `touchesBegan/Moved/Ended/Cancelled`, `endTouches(_:cancelled:)`, ids `nextTouchId…`; ignores logged while not walking | `784-830` | Original multi-finger FDGTouch rules for on-device/simulator touches (`DGTouch.cpp:39-67`). |
| 17 | Remote touches rewritten on the same router with negative keys (`remoteKey(id) = -1 - id`); ignored `began`/`moved` logged; taps handled by `handleUp(_:remote:id:p:)`: `.click` → log `tap click` + `confirmInteract()`; `.menu` → log `tap menu` + `delegate?.searchSceneDidTapMenu(self)` | `832-876` | H05 goal 1; `/touch` now behaves exactly like the original finger table incl. tap-to-examine and menu-corner tap. |

### `Sources/SearchTypes.swift` (613 → 621 content lines; +8)

| Change | Lines | Why |
|---|---|---|
| Added `func searchSceneDidTapMenu(_ scene: SearchSceneController)` to `SearchSceneDelegate` and a default no-op implementation in `extension SearchSceneDelegate` | `579-587` | Menu-corner tap (FDGTouch Menu job → Tab → `UDGSearchHud::OnBack` → `WB_GameMenu`, `DGSearch.cpp:40`). Default implementation keeps existing/future G03 conformers compiling unchanged; G03 implements it to open `WB_GameMenu`. |

### Not changed (verified identical to `ccb606a`)
`SearchRenderer.swift`, `SearchShaders.swift`, `SearchStageView.swift`; all non-Search sources untouched.

---

## 3. Settings + debug-hook coverage audit (search scene)

### 3.1 Settings (`Sources/Settings.swift`, identical to main)

| Setting | Settings source | Search consumer (after H05) | Live? |
|---|---|---|---|
| **FOV** | `searchFOV` = `clamp(Get(SearchFOV),70,110)` (`Settings.swift:145,284`; range 70…110 step 5, default 80 `:84`; `DGScript.cpp:552`) | `fovValue` (`SearchScene.swift:315`) → `makeRequest` `r.fov` (`:766`) → `SearchRenderer.swift:873-874` `SearchCamera.viewProj(... fovX: request.fov ...)`; `SearchCamera` clamps 70…110 (`SearchScene.swift:884-893`); `projectToView` (`SearchScene.swift:471-484`) uses `req.fov`. `setFOV(_:)` override (`:295-297`), cleared by `refreshSettings()` (`:243-247`). | Yes, each tick (plus `refreshSettings()` push). `DG_WALKFOV` overrides the setting when set. |
| **Speed** | `searchSpeedScale` = `clamp(Get(SearchSpeed),50,130)/100` (`Settings.swift:146,286`; default 100 `:85`), `searchBaseSpeed = 280` (`:113`) | `walkSpeedValue = 280 * (debugSpeedMul ?? searchSpeedScale) * ownerSpeedMul` (`SearchScene.swift:316-320`) → `stepMovement` `target = world * walkSpeedValue` (`:699`), accel/brake rate 2048 (`:20-21,701`). `setOwnerSpeedMultiplier` = `W->Speed` (`:309-311`). | Yes, each tick. `DG_WALKSPEED` overrides the setting factor. |
| **Look sensitivity** | `lookSensitivityFactor = Steps[clamp(round(Get(lookSensitivity)/10),1,10)-1] * 3.75` (`Settings.swift:111-112,272-278`; default 30 `:80` → index 2 → 0.6×3.75 = 2.25), `lookDegreesPerPoint = 0.07 * factor` (`:281`; default 0.1575°/pt) | Mouse/Touch/remote-touch/`DG_WALKLOOK`: `applyLook(dx:dy:)` (`SearchScene.swift:514-521`) uses `Settings.shared.lookDegreesPerPoint` live. Touch delta = `By/S*0.6` from `DGInputRouter.move` (`InputRouter.swift:120-122`, `DGTouch.cpp:56`), applied by `consumeLookAccumulator` after the 0.25 s capture delay → net = original `.07*Sens*(By/S*.6)` (`DGSearch.cpp:66-67`). Gamepad: `applyGamepadLook` (`SearchScene.swift:656-665`) uses `lookSensitivityFactor * 60 * dt`. | Yes, each event/tick. |
| **Look invert** | `lookInvertFactor` = -1 if `lookInvert != 0` else +1 (`Settings.swift:252,279`; default 0 `:81`) | `applyLook`: `pitch - dy * sens * inv` (`SearchScene.swift:518`); `applyGamepadLook`: `pitch - lY * inv` (`:665`). | Yes. |
| **SpecialEffect** | `specialEffect` (`Settings.swift:251`; default 1 `:83`) | `specialEffectsValue = specialEffectOverride ?? Settings.shared.specialEffect` (`SearchScene.swift:321`) → `r.specialEffects` (`:770`) → renderer `frame.misc.z` (`SearchRenderer.swift:882`, consumed by `SearchShaders.swift:196` light loop) and post `postU.p0 = (sat, con, fx ? postVignette : 0, fx ? postGrain : 0)`, `postU.p1.y = fx ? request.dof : 0` (`SearchRenderer.swift:1017-1019`). `setSpecialEffectEnabled(_:)` override (`SearchScene.swift:291-293`). | Yes, each tick. |

**Note:** all four settings are read live from `Settings.shared` every tick/event; `refreshSettings()` (`SearchScene.swift:243-247`) only clears the explicit `fovOverride`/`specialEffectOverride` and immediately pushes a new render request (debug `DG_WALKFOV`/`DG_WALKSPEED` values persist until next `startSearch`, which re-reads them).

### 3.2 `DG_WALK*` hooks — before H05 vs after

| Hook | Opening walk (`Flow.showWalkOpening`, `Flow.swift:795-812`) | Search scene before H05 | Search scene after H05 (`SearchScene.swift:409-441`, called from `startSearch` `:212`) |
|---|---|---|---|
| `DG_WALKFOV` | raw `Float` → `walk.fovX` | **missing** (only `Settings.searchFOV` / `setFOV`) | `Float`, clamped **70…110** → `debugFOV`; precedence `setFOV` override > `DG_WALKFOV` > `Settings.searchFOV`; logged `SearchScene: hook DG_WALKFOV s -> fov`. |
| `DG_WALKSPEED` | raw `Float` → `walk.speedMul` replacing `searchSpeedScale` | **missing** | `Float`, `max(0, v)` multiplier replacing `searchSpeedScale` in `280 * mul * ownerSpeedMul`; logged `hook DG_WALKSPEED s -> speed <cm/s>` (e.g. `1.0` → 280, `0.5` → 140, `2` → 560). |
| `DG_WALKPOS` | `x,y[,yaw[,pitch]]` → `walk.setPose(x:y:yaw: pitch:)` (defaults yaw −160, pitch 0) | **missing** | `x,y[,yaw[,pitch]]` → `pose = (x, y, placeZ, yaw ?? current place yaw, clamp(pitch ?? 0, ±89))`; **keeps the place's floor Z** (bar 95, restroom −462, famRoom 95, `SearchTypes.swift:28-34`); logged `hook DG_WALKPOS cs -> yaw=… pitch=… pos=(…) z=place`. `x,y` only = same yaw as the place spawn. |
| `DG_WALKLOOK` | `dx,dy` raw accumulator pts → `applyLook` + `Walk: looktest dx=.. dy=.. yaw a->b pitch c->d` | **missing** | `dx,dy` raw accumulator pts → `applyLook` (no `.6` gain, direct mouse-accumulator equivalent, ordered **after** `DG_WALKPOS`) + `SearchScene: looktest dx=… dy=… yaw a->b pitch c->d` (default settings: yaw += `dx * 0.1575`). `applyLook` also logs `SearchScene: pose … tag=look`. |
| `DG_WALKAUTO` | `Int(env ?? "0")`; non-zero activates `updateAuto` waypoint path (`Walk.swift:354-376`) | **missing** | `Int`, non-zero sets `autoMode`; every walking tick `applyAutoHook` sets `padLook=(0.02,0)` (~5.6°/s yaw at default sens), `padMove=(0.6,0)` (168 cm/s forward) and logs a forced pose line every 0.5 s (`tag=auto`). **Disclosure:** this is a simple slow turn + forward sweep (to prove pose/rendering changes without `/touch`), not the opening walk's waypoint path; it stops if walking is disabled/paused. |

Existing search-specific debug env hooks left unchanged: renderer tuning `DG_SEARCHEXP/LIGHT/DIR/CANDLE/LAMP/ENV/FOG/BOTTLE/WALL/SAT/CON/VIG/GRAIN/AMB/OUTLINE` (`SearchRenderer.swift:254-281`), `DG_SEARCH_BARDIR` (`:1032-1040`), and Flow's `DG_SCREEN=search`, `DG_STEP` (place index 0 bar / 1 restroom / 2 famRoom), `DG_SEARCHNOCTRL` (`Flow.swift:1053-1074`).

---

## 4. Interact-points / prop-state API entry points — static verification

G03 files (`SearchRules/SearchSceneProtocol/SearchScript/SearchMode/SearchUI`) are **not present** in the current `Sources/` snapshot; the seam is `Sources/SearchTypes.swift` (`SearchSceneDelegate`, `SearchSceneControlling`), unchanged by G03 so far. Verified statically (script `h05_static_check.py` §4/§7, all PASS):

| Host need | Entry point (callable from a search-session host) | Defined at | Notes |
|---|---|---|---|
| Hold a session | `SearchSceneController.make(frame:)` / `SearchStageView` | `SearchScene.swift:133-135`, `SearchStageView.swift:29-43` | Builds controller + MTKView + renderer (falls back to status label). Flow debug hook already hosts it (`Flow.swift:1053-1074`). |
| Start / stop / pause | `startSearch(place:state:)`, `stopSearch()`, `setPaused(_:)`, `setControlEnabled(_:)` | `SearchScene.swift:176,219,249,268` | In `SearchSceneControlling` (`SearchTypes.swift:589-621`). |
| Prompt + focus | `currentFocus`, `currentPromptKey`, `currentApproachKey`; delegate `searchScene(_:focusChanged:promptKey:)`, `searchScene(_:approachKeyChanged:)` | `SearchTypes.swift:563,567,591-593`; `SearchScene.swift:544-560` | Prompt key e.g. `"SYS_BAR_FEMME"` → `"SYS_BAR_NOFEMME"` when `propState.famInRoom` (`:549`). Focus index = index into `SearchPoints.all`. |
| Interact / examine | `confirmInteract()`, `examine(_:)`; delegate `searchScene(_:didExamine:)` | `SearchTypes.swift:565,616,618`; `SearchScene.swift:525-542` | `confirmInteract` = E/Enter/Space/click/tap on focused enabled point; `examine` sets `controlEnabled=false` then emits `didExamine`. Host restores with `setControlEnabled(true)`. |
| Interact table | `SearchPoints.all: [SearchInteractDef]`, `SearchInteractDef` (`index, script, at, ext, yaw, prompt, front, kind, spot, rabbit`), `SearchAim.aimed(actor:yaw:pitch:points:enabled:)` | `SearchTypes.swift:118-196,200-250` | 28 points: finish, 3 keys, tips, doorToBar, famDoor/Exit, 3 paintings, 9 soul spots, 8 rabbits. |
| Prop state push | `setPropState(_ state: SearchPropState)`; `SearchPropState` fields (`keys`, `keysHidden`, `fragmentHidden`, `keyFadeSeconds`, `searchWin`, `lowMode`, `inRoom`, `challenge`, `endings`, `paintings`, `searches`, `spotSoul`, `soulCategory`, `rabbit`, `rabbitsMet`, `memos`, `famInRoom`, `famTableLevel`, `stand`, `lives`, `lifeKeep`, `soulCapturing`, `flameOutIndex`, `flameOutTime`) + `interactEnabled(_:)`, `paintingShown(_:)`, `soulCategoryValue(_:)`, `keyVisible(_:)` | `SearchTypes.swift:254-355`; `SearchScene.swift:303-306` | `setPropState` rebuilds the render request immediately; all interaction gating (`On()` conditions) and outline/sprite state derive from it next tick. |
| Warp / teleport | `warp(tag:)` (`Lose`, `OP_EnterBar`, `OP_DoorInSide`, `OP_DoorOutSide`, default), `warp(to:)`, `setPlayerLocation(_:_:_:)`, `setPlayerRotation(yaw:pitch:)` | `SearchTypes.swift:46-61,611-614`; `SearchScene.swift:445-469` | Used by G03 scripts (`StartSearch`, `SetPlayerLocation/Rotation`, `SetFamInRoom`, `ResumeSearch`). |
| World → view projection | `projectToView(_ ue: SIMD3<Float>) -> CGPoint?` | `SearchScene.swift:471-484` | In controller view coordinates (1920×1080 authored stage), nil if behind/off-screen. |
| Events for G03 | `searchSceneDidEndFrontDoor(_:)`, `searchScene(_:didTriggerFrontDoor:)`, `didStep(low:left:)`, `didRespawn(pose:)`, `searchSceneDidMoveGuide(_:)`, **`searchSceneDidTapMenu(_:)` (new, default no-op)** | `SearchTypes.swift:561-587`; call sites `SearchScene.swift:541,553,558,606,614,616,645,692,754,874` | All 10 delegate calls in `SearchScene.swift` are declared in the protocol; new menu method compiles for existing conformers via the default extension. |
| Input seams | `pressKey(_:down:)`, `clearKeys()`, `setGamepadInput(forward:right:lookX:lookY:)`, `applyLook(dx:dy:)`, `setOwnerSpeedMultiplier(_:)`, `pushRenderRequest()`; `DGRemoteTouchable` (`dgRemoteTouchBegan/Moved/Ended`); UIView touches | `SearchScene.swift:309-311,490-521,773-782,784-876`; `DGControl.swift:6-10` | `pressKey` maps `e/enter/return/space/gamepad_facebottom/gamepad_faceleft` → `confirmInteract()`; WASD/arrows held keys → movement. |
| Settings/DOF overrides | `setFOV(_:)`, `setSpecialEffectEnabled(_:)`, `setDof(_:)`, `refreshSettings()` | `SearchTypes.swift:603-609`; `SearchScene.swift:243-301` | Live settings also work with no calls. |

All 18 `SearchSceneControlling` requirements (16 funcs incl. 2 `warp` overloads + 8 vars) are implemented by `SearchSceneController`; verified by the static script.

---

## 5. Static checks (Windows only — no Swift compiler)

Tooling installed for this audit: `python -m pip install tree-sitter tree-sitter-swift` (Python 3.12.10, tree-sitter 0.27.0). Script: `%TEMP%\h05_static_check.py` (temp dir only, not committed to the workspace).

| Check | Result |
|---|---|
| tree-sitter Swift parse (ERROR/missing-node scan): `SearchScene.swift`, `SearchTypes.swift`, `SearchRenderer.swift`, `SearchShaders.swift`, `SearchStageView.swift`, `SearchHudUI.swift`, `InputRouter.swift`, `DGControl.swift`, `BarRenderer.swift`, `Settings.swift`, `native/Sources/Flow.swift`, `native/Sources/Walk.swift` | **12/12 OK, 0 errors** (`SearchScene.swift` 36,787 B / 916 lines; `SearchTypes.swift` 28,889 B / 621 lines). |
| Delimiter balance (comment/string/interpolation-aware braces/parens/brackets) on the two edited files | **0 errors, 0 unclosed**. |
| Symbol/API cross-check: `DGInputRouter.down/move/up/reset/clear/fingers/stick`, `MoveResult.lookDelta`, `UpResult.click/menu`, `Settings.searchBaseSpeed/lookDegreesPerPoint/lookInvertFactor/searchSpeedScale/searchFOV/specialEffect/lookSensitivityFactor`, `SearchPose(loc:yaw:pitch:)` | **All PASS**. |
| Stale identifier scan (`stickTouch`, `lookTouch`, `remoteStickId`, `remoteLookId`, `stickCenter`, `lookLast`, `stickRadius`, `updateStick(`) | **0 hits**. |
| `DG_WALKFOV/DG_WALKSPEED/DG_WALKPOS/DG_WALKLOOK/DG_WALKAUTO` env reads in `SearchScene.swift` | **5/5 present**. |
| Protocol conformance `SearchSceneControlling` (funcs + vars) and all `delegate?.…` calls declared in `SearchSceneDelegate`; `searchSceneDidTapMenu` default impl | **All PASS**. |
| Renderer consumption: `request.fov` → `SearchCamera.viewProj(fovX:)` + 70…110 clamp; `request.specialEffects` → `frame.misc.z` + post `fx`; `request.dof`; `makeRequest` copies `fov`/`specialEffects` | **All PASS**. |
| Diff scope vs `native/Sources` (CRLF-normalised): only `SearchScene.swift` (+276/−104) and `SearchTypes.swift` (+8) differ; 47 other files identical | **PASS** (purely in-scope). |
| Interact / prop-state symbols (`SearchPoints.all`, `SearchInteractDef`, `SearchAim.aimed`, `SearchPropState` fields + `interactEnabled`, `SearchOutline.highlights`, controller API list) | **All PASS**. |

The earlier G02 checks (arity, static member resolution, JSON validity, uniform layout) remain unchanged for files not edited here; `SearchRenderer/Shaders/StageView` are byte-identical to `ccb606a`.

**Not verifiable on Windows (must be done on Mac):** real `swiftc` type-checking, UIKit/Metal/QuartzCore/simd API signatures, MSL compile, simulator/device runtime, `dg.log` output, visual rendering.

---

## 6. Exact Mac wave-4 verification steps

Prerequisites: full host workspace with main `ccb606a` + the two H05 files (`Sources/SearchScene.swift`, `Sources/SearchTypes.swift` from this workspace) and the staged assets (`Resources/bar/**`, `Resources/img/**`, `Resources/data`, `Resources/text`, `Resources/wb`, fonts/frames as for G02).

```sh
# 0) Merge check + static parse (must print nothing / exit 0)
cd <full-host-workspace>
cmp Sources/SearchScene.swift <this-workspace>/Sources/SearchScene.swift
cmp Sources/SearchTypes.swift <this-workspace>/Sources/SearchTypes.swift
xcrun swiftc -parse Sources/*.swift

# 1) Simulator compile + install
sh build.sh simulator build/sim
xcrun simctl boot booted 2>/dev/null || true
xcrun simctl install booted build/sim/DrunkenGoddess.app

# 2) Launch search scene (bar) with console
xcrun simctl terminate booted com.pukey.drunkengoddessreflux 2>/dev/null || true
SIMCTL_CHILD_DG_SCREEN=search SIMCTL_CHILD_DG_STEP=0 \
  xcrun simctl launch --console booted com.pukey.drunkengoddessreflux
# (on the host's tunnel/live.py path use its /launch with DG_SCREEN=search&DG_STEP=0)
# In a second terminal (simulator shares the host network stack):
DATA=$(xcrun simctl get_app_container booted com.pukey.drunkengoddessreflux data)
LOG="$DATA/tmp/dg.log"
tail -f "$LOG" | grep -E "SearchScene|SearchStage|SearchRenderer"
# alternative: xcrun simctl spawn booted log stream --predicate 'eventMessage CONTAINS "DGLOG"'
```

**6.1 Startup evidence (no touches):** `dg.log` must show (after waiting > 0.6 s for the scene to settle):
- `SearchStage: renderer ready actors=… drawables=… status=…` / `SearchStage: first frame 1920x1080 …` (or the explicit unavailable line if assets are missing)
- `SearchScene: hook …` lines only for hooks you set
- `SearchScene: pose yaw=-160.0 pitch=0.0 pos=(539.6,17.7,95.0) fov=80 speed=280 lookDegPerPt≈0.158 inv=1 tag=start`
- `SearchScene: start place=bar pose=… yaw=-160.0 low=false win=false fov=80 speed=280 lookDegPerPt≈0.158 invert=1 specialEffect=1`
- `Flow: search scene place=bar`
- Screenshot: `xcrun simctl io booted screenshot wave4_search_start.png` (bar search view, HUD/prompt only if G03 merged; G02 scene renders geometry/lights/sprites).

**6.2 Look drag via `/touch` (right side; default settings lookSens 30 ⇒ `lookDegPerPt=0.1575`):**
```sh
T(){ curl -s -X POST http://127.0.0.1:8091/touch -H 'Content-Type: application/json' -d "$1"; echo; }
T '{"phase":"began","id":7,"x":0.70,"y":0.50}'
# drag right 0.16 of stage width in 8 steps (~38.4 stage px each, > 14 px dead zone)
for x in 0.72 0.74 0.76 0.78 0.80 0.82 0.84 0.86; do
  T "{\"phase\":\"moved\",\"id\":7,\"x\":$x,\"y\":0.50}"; sleep 0.05
done
T '{"phase":"ended","id":7,"x":0.86,"y":0.50}'
```
Expected `dg.log` lines:
- `SearchScene: touch began id=7 remote=1 p=(1344,540) job=look walking=1 bounds=1920x1080`
- ≥1 `SearchScene: pose yaw=… pitch=0.0 pos=(539.6,17.7,95.0) fov=80 speed=280 lookDegPerPt≈0.158 inv=1 tag=look` with **yaw increasing by ≈ +29.0°** total (184.3 accumulator pts × 0.1575), pitch unchanged; the view turns right.
- Screenshot after drag: `xcrun simctl io booted screenshot wave4_search_look_right.png` (compare against `wave4_search_start.png`).
- **Timing note:** a drag started within 0.25 s of `setControlEnabled(true)` (or after `setPaused(false)`) is dropped by design (`CaptureT + .25`, `DGSearch.cpp:67`) and logs nothing for look; wait >0.3 s first. A begin at `x < 0.42` (e.g. 0.30) logs `job=walk` and moves `pos` instead of turning; a begin in the top-right corner (`x≈0.953, y≈0.074`, radius 64.4 px) logs `job=menu`.
- **Pitch/invert check:** drag vertically (`y 0.50 → 0.64` in steps, ≈ +24.7° pitch down/up per invert sign): expect `pitch` change in `SearchScene: pose …`; with `DG_WALKLOOK=0,100` expect `pitch 0.0 -> -15.8` (inv=1) and `SearchScene: looktest dx=0.0 dy=100.0 yaw -160.0->-160.0 pitch 0.0->-15.8`.
- **Remote Y-axis note:** `/touch` `y` grows downward (UIKit space); dragging down (`dy > 0`) subtracts pitch × invert (`applyLook`: `pitch - dy*sens*inv`), matching `DGTouch`/`BarWalkController`.

**6.3 Walk stick via `/touch` (left 42%):**
```sh
T '{"phase":"began","id":8,"x":0.15,"y":0.75}'   # expect job=walk
T '{"phase":"moved","id":8,"x":0.15,"y":0.65}'   # up 108 px = 0.83 reach → forward
T '{"phase":"moved","id":8,"x":0.15,"y":0.55}'
T '{"phase":"ended","id":8,"x":0.15,"y":0.55}'
```
Expected: `SearchScene: touch began id=8 remote=1 p=(288,810) job=walk walking=1 bounds=1920x1080`; `SearchScene: pose … pos=(…)` with x/y moving forward along yaw −160° (`speed=280`); `focus`/approach events if near a door. Screenshot: `wave4_search_walk_stick.png`.

**6.4 Short tap → Examine / menu corner → menu event:**
- `began`+`ended` within < 0.4 s and < 14 px at e.g. `(0.70,0.50)`: `SearchScene: tap click id=… remote=1 focus=<n> walking=1`; when focus ≥ 0 (e.g. after `DG_WALKPOS` near a key, see below) → `confirmInteract()` → G03 gets `didExamine` (if G03 merged) / `controlEnabled` drops to 0.
- Short tap at `(0.953, 0.074)`: `SearchScene: tap menu id=… remote=1 p=(1830,80)`; G03 default no-op → nothing opens (disclosure), after G03 implements `searchSceneDidTapMenu` → `WB_GameMenu`.

**6.5 `DG_WALK*` hook matrix (each is a separate launch; wait > 0.6 s before touching):**
| Launch env | Expected `dg.log` evidence | Expected screen |
|---|---|---|
| `DG_WALKAUTO=1` | `SearchScene: hook DG_WALKAUTO 1 (scripted turn+walk sweep)` then `SearchScene: pose … tag=auto` every 0.5 s with yaw rising (~+2.8°/0.5 s) and pos moving (~84 cm/0.5 s until a wall) | View slowly pans right + walks forward; `wave4_search_auto_1.png`, `_2.png` differ |
| `DG_WALKLOOK=100,0 DG_WALKPOS=0,-200,-90,0` | `hook DG_WALKPOS … -> yaw=-90.0 pitch=0.0 pos=(0.0,-200.0,95.0) z=place`; `SearchScene: looktest dx=100.0 dy=0.0 yaw -90.0->-74.3 pitch 0.0->0.0`; `pose … tag=start` with yaw=-74.3, pos=(0.0,-200.0,95.0) (z kept at place floor 95) | Spawn in front of Fam/stand area facing −74.3° |
| `DG_WALKFOV=95 DG_WALKSPEED=0.5` | `hook DG_WALKFOV 95 -> 95`, `hook DG_WALKSPEED 0.5 -> speed 140`, `SearchScene: pose … fov=95 speed=140 …`; intermediate values outside 70…110 clamp (e.g. `DG_WALKFOV=50` → `70`) | Wider FOV; walking noticeably slower |
| `DG_SEARCHNOCTRL=1` (with `DG_SCREEN=search`) | on touch: `SearchScene: touch began IGNORED id=… remote=1 … walking=0 active=1 paused=0 control=0` (no pose lines change) | Negative control proving the ignore log |
| `DG_STEP=1` / `DG_STEP=2` | start pose restroom `(-1411,-633,-462) yaw=-30` / famRoom `(-727,-446,95) yaw=-90` in `SearchScene: pose … tag=start` | Other places spawn + render |
| Settings change (Settings UI or prefs: SearchFOV 95, SearchSpeed 70, LookSens 30→70, LookInvert on, SpecialEffect off) then drag | `pose … fov=95 speed=196 lookDegPerPt=… inv=-1`; yaw/pitch sign flips; special effects (vignette/grain/DOF) drop in screenshot | Live settings confirmed in search |
| Local simulator drag (mouse on Simulator window over the app, right half / left 42%) | same `SearchScene: touch began … remote=0 …` + `pose … tag=look` lines | Local touch path confirmed |

**6.6 Screenshot set for the Mac report:** `wave4_search_start.png`, `wave4_search_look_right.png`, `wave4_search_look_pitch.png`, `wave4_search_walk_stick.png`, `wave4_search_auto_1.png`, `wave4_search_auto_2.png`, `wave4_search_fov95_speed05.png`, `wave4_search_restroom.png`, `wave4_search_famroom.png`, plus the `dg.log` excerpt (`grep -E "SearchScene:|DGLOG" dg.log`). Device build (`sh build.sh device`) + one real-finger drag on device if available.

---

## PENDING MAC

1. `xcrun swiftc -parse Sources/*.swift` and real type-check via `sh build.sh simulator` / `sh build.sh device`. First spots to look at if the compiler complains (statically reviewed as valid, unproven without `swiftc`):
   - `DGInputRouter` usage in `SearchScene.swift:82,366-392,784-876` (`private(set) var fingers: [Int: Finger]` access, `Job?` switch `.some(.walk)` etc., `UpResult` `.click`/`.menu`, `in: bounds.size`).
   - `SearchSceneDelegate` default implementation in an `extension` (`SearchTypes.swift:584-587`) vs a future G03 conformer (`SearchSceneProtocol.swift` is not in this snapshot).
   - `switch res { case .none: … case .click: … case .menu: … }` without binding the associated value (`SearchScene.swift:866-875`) — valid Swift, confirm on compiler.
2. Metal shader compile (`SearchShaders.source`) and renderer runtime on simulator/device (unchanged from G02).
3. Simulator/device execution of §6 steps: `/touch` right-side look drag logs `SearchScene: touch began … job=look` + `SearchScene: pose … tag=look` with yaw ≈ +29°; left 42% stick moves `pos`; tap click/menu logs; `DG_WALKAUTO`/`DG_WALKLOOK`/`DG_WALKPOS`/`DG_WALKFOV`/`DG_WALKSPEED`/`DG_SEARCHNOCTRL` lines; live Settings changes; local touch drag; screenshots listed in §6.6.
4. G03 integration (not in snapshot): G03 conformer implements `searchSceneDidTapMenu(_:)` → open `WB_GameMenu` (`UDGSearchHud::OnBack`), drives `WB_InteractInputButton`/`WB_ApproachMessage` from delegate callbacks and `SearchPropState` via `setPropState`.

## PENDING ASSET (unchanged from G02 — not part of H05 edits)

- `Resources/bar/**` (`bar_layout.json`, `bar_assets.json`, `bar_orig_mats.json`, `bar_meta.json`, `bar_walk.json`, `pack/**` GLB/DGT, `movies/**`) and `Resources/img/**` (key originals `T_KEY_I_0*_*.png`, `t_fam_stand*_i_typea.png`, ghost frames `t_ghost_a_*.png`, fire frames) + `fonts`/`frames` are **not staged in `C:\agent-kit\Resources`** (only `data`, `text`, `wb`). On this Windows workspace the renderer reports `statusText` ("Search 3D scene unavailable…") / missing-sprite diagnostics instead of faking assets; touch/pose logs still work, the view stays on the status overlay/black background. **The Mac host must run wave-4 with the full asset bundle** (`Resources/bar/**` + `Resources/img/**`) for visual screenshots; otherwise only the log/DG_WALK* evidence is obtainable. Main agent to confirm bundle completeness.

## Residual gaps / disclosures

- **Source-level only:** no runtime evidence from this host; all §6 expectations are derived from the C++ reference (`DGTouch.cpp:39-67`, `DGSearch.cpp:40,66-90,155`), `DGUI.cpp:222/230-231`, `InputRouter.swift`, `Settings.swift` and the code above. Do not treat wave-4 items as verified until the Mac run logs/screenshots exist.
- **Wave-2 exact gesture unknown:** the wave-2 command coordinates were not recorded in the workspace, so we cannot say whether the Mac test dragged from the left 50% (stick in old code), inside the menu corner, or right side (silent look change); all three produced **no log line** before H05 and all three now log (ignored / job / pose).
- **0.25 s capture gate:** a drag within 0.25 s of entering walking (`setControlEnabled(true)` / `setPaused(false)` / `startSearch`) is intentionally dropped (original `CaptureT`), matching the PC mouse-capture behavior; the Mac test must wait >0.3 s after scene start before dragging.
- **`DG_WALKAUTO` search script is a simplified sweep** (slow right turn + forward), not the opening walk's waypoint path (`Walk.swift:354-376`); it exists only to make pose/render changes observable without `/touch`.
- **`DG_WALKPOS` in search keeps the place's floor Z** (`x,y[,yaw[,pitch]]`), whereas the opening-walk hook passes `setPose(x:y:yaw:pitch:)` on the fixed actor Z; `yaw` defaults to the place spawn yaw in search vs −160 in the opening walk. Documented above.
- **Menu corner:** G02 only emits `searchSceneDidTapMenu` (default no-op); actually opening `WB_GameMenu` is G03/U14's pause path. Until G03 implements the callback, a menu-corner tap logs `tap menu` and does nothing visible.
- **`setFOV`/`setSpecialEffectEnabled` overrides** still take precedence over `DG_WALKFOV` and `Settings.shared.specialEffect` until `refreshSettings()` (`SearchScene.swift:243-247,291-297`); `refreshSettings()` clears only the explicit `fovOverride`/`specialEffectOverride`, not `debugFOV`/`debugSpeedMul` (debug env values re-read on next `startSearch`).
- **Stuck-finger semantics:** when walking stops (`examine`, `setControlEnabled(false)`, `setPaused(true)`, `frameTick` non-walking reset), fingers still down become `.nothing` (original `FDGTouch::Reset`); they must lift before a new touch starts a drag. `Flow.clearStage()` removes the view → `removeFromSuperview()` clears the router.
- **No new tests added to the repo**; static checker lives only in `%TEMP%\h05_static_check.py` (temp), consistent with G02's temp-only check scripts.
- **`SearchScene.swift` line endings:** workspace copies are LF (main `ccb606a` files are CRLF); content diff is line-ending-only for untouched regions — copy files as-is or normalise to the main tree's convention (line numbers in this report are for the workspace copies).
