# G02 — Search mode A: 3D exploration scene, player/camera, interaction

**Status: DONE at source level on Windows RDP** — additive Swift/Metal sources complete, static checks clean.
**PENDING MAC:** `xcrun swiftc -parse Sources/*.swift`, real Swift type-check, Metal shader compile, simulator/device run + screenshots cannot be done on this host (no Xcode / `xcrun` / simulator / `swiftc` installed; only `python 3.12.10`, `node v22.24.20`). See [PENDING MAC](#pending-mac).
**PENDING ASSET/MAIN:** bundle `Resources/bar/**`, `Resources/img/**`, `Resources/fonts`, `Resources/frames`, `Resources/bar/movies` are not staged in this agent workspace (only `Resources/data`, `Resources/text`, `Resources/wb` exist). See [PENDING ASSET/MAIN](#pending-assetmain).

## Scope / ownership
- Unit **G02** (overall-fidelity package; **not** part of the v1.2 20-unit / F-series ledger, never counts in task4 X/20).
- Additive files only (`Sources/Search*.swift`). **No** edits to `Flow.swift`, `MatchUI.swift`, `BarRenderer.swift`, `BarShaders.swift`, any other non-Search source, task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`), queue/current-task files, or F05/F09 reports. Verified by grep: no file outside `Sources/Search*.swift` references any `Search*` type.
- G03 owns search rules/UI/session scripts and Flow integration. G02 exposes the seam in `Sources/SearchTypes.swift` and does not execute `CS_Search_*` scripts.
- No GitHub repo/push/upload, no secrets were created or written.

## Files changed
| File | Lines | Status | Purpose |
|---|---|---|---|
| `Sources/SearchTypes.swift` | 613 | new (additive) | Places/poses, interaction-point table (`MakePoints`), aim raycast, prop/search state snapshot + gating predicates, outline table + highlights, sprite specs (keys/stand/rabbits/candle flames/soul ghost frames), render request, `SearchSceneDelegate` + `SearchSceneControlling` protocols. |
| `Sources/SearchScene.swift` | 744 | new (additive) | `SearchSceneController: UIView, DGRemoteTouchable, SearchSceneControlling` — first-person walker (capsule/eye/look/speed/accel/brake/step/fall respawn), `WalkGrid` collision + sliding, interact focus/front-gate/examine, approach-message + front-door triggers, key focus tween, footsteps, guide drop, pause/FOV/DOF/special-effect/owner-speed controls, keyboard/gamepad/touch/remote-touch input, `SearchCamera` view-projection. |
| `Sources/SearchRenderer.swift` | 1049 | new (additive) | Metal renderer for the bar search scene: reads real `bar/bar_layout.json`, `bar/bar_assets.json`, `bar/bar_walk.json`, `bar/pack/**` GLB/DGT through the existing `BarData` loaders/helpers; search-backup lighting (directional/point/spot with the search light tags), sprites (keys with focus scale, stand, rabbits, candle flames, prompt/guide marker, soul ghost sequence), outline rim overlays, fog + radial DOF/tone post pass; graceful "unavailable" status when assets are absent. |
| `Sources/SearchShaders.swift` | 359 | new (additive) | MSL sources (`scene`, `sprite`, `post`) + uniform structs (`SearchFrameU` 128 B, `SearchObjectU` 208 B, `SearchLightU` 64 B, `SearchSpriteU` 96 B, `SearchPostU` 32 B) + `SearchMatFlags`. |
| `Sources/SearchStageView.swift` | 84 | new (additive) | `SearchStageView: MTKView, MTKViewDelegate` host: `make()`, RGBA16F/depth32F 4×MSAA target, `renderRequest` pushes into renderer, idle pause toggle, `statusText` fallback label, `isUserInteractionEnabled = false`, `contentScaleFactor = 1.0`, first-frame log. |
| `G02_SEARCH_SCENE.md` | this file | updated | Final report. |

Workspace also contains helper check scripts only in the temp dir (`swift_parse_check.py`, `delim_check.py`, `arity_check.py`), not in the workspace.

## C++ / data evidence table
| Area | Evidence (`file:line`) | Mirrored in G02 |
|---|---|---|
| Walker capsule/eye/camera | `reference/reflux-player/Player/Source/DrunkenGoddess/DGSearch.cpp:43-58`, `DGSearch.h:12-26` | `SearchSceneController`: capsule radius 34, half-height 90, `EyeUp = 90`, low mode `EyeUp - 40` (= 50), aim height offset 80, default view yaw -90, pitch clamp ±89 (`DGSearch.cpp:54`, `SearchScene.swift:13-25,709-744`). |
| Walk tick / input axes / speed | `DGSearch.cpp:59-84` | `stepMovement`, `moveToward`, `updateFootsteps`: MaxWalkSpeed 280, accel/brake 2048, step height 45, speed × `clamp(searchWalkSpeed, 50, 130)/100`, look × `lookDegreesPerPoint` × sensitivity factors with `lookInverted`, low-mode eye, fall below Z -900 → respawn at (0,0,95) yaw -90. |
| Keyboard map | `DGSearch.cpp:85-90` → `ADGWalker::Key` (`DGControl`-style WASD/arrows, Space/Enter interact) | `pressKey(_:down:)`, `clearKeys()`; host forwards raw key state. |
| `Walking()` gate | `DGSearch.cpp:91` | `walking = searchActive && !paused && controlEnabled`; input ignored otherwise; `isControlEnabled` dropped on examine. |
| Interact points table | `DGSearch.cpp:118-141` (`MakePoints`) | `SearchPoints.all` (`SearchTypes.swift:134-198`): Finish `(7,-189,153)` script `CS_Serach_ConfirmFinishSearch` (original typo preserved) prompt `SYS_BAR_FEMME`; silver/gold/goddess key points; tips `(305,-112,179)` front `yaw+50`; door to bar; fam door/exit front `yaw`; 3 paintings; 9 soul spots; 8 rabbit spots; extents & `front = 999` default. |
| Aim sweep | `DGSearch.cpp:143-154` (`Aimed`) | `SearchAim.aimed` (`SearchTypes.swift:200-250`): ray from actor + (0,0,80) along aim, 100 cm reach, 5 cm radius, yaw-local box slab test, front gate `(E - At) · frontVec > 0`, painting priority, returns best index or -1. |
| Examine | `DGSearch.cpp:155` | `examine(_:)` / `confirmInteract()`: clears `controlEnabled`, sets focus/`Asked`-equivalent delegate event, prompt hidden. |
| Search setup / clear | `DGSearch.cpp:158-182` (`WalkerMake`, `SearchSetup`, `SearchClear`) | `startSearch(place:state:)` warps to `SearchPlace.pose` (start (0,0,95), yaw -90), resets focus/guide/keys/velocity; `stopSearch()` clears walker, input, delegate focus. |
| Restroom candles / lives | `DGSearch.cpp:184-196` (`Candles`) | `SearchSprites.flames` + `candleLine [3,1,2]` + `SearchPropState.lives` / `lifeKeep` / `flameOutIndex` / `flameOutTime`; renderer draws lit/unlit flames per state. |
| Outline table & materials | `DGSearch.cpp:201-247` (`Outlines`) | `SearchOutline.entries` / `highlights` (`SearchTypes.swift:357-425`): 14 entries; blue hint (`MI_SoulHint`), pink focus (`MI_SoulFocus`), grey hint/focus for `CS_Search_Tips` and `CS_Search_DoorToBar`; mirror brighter; aura only at armour spot; `bOn = Search && Walker && !IsValid(Soul)` → renderer hides overlays while `state.soulCapturing` (`SearchRenderer.swift:929-932`). |
| Sprites / prompt / approach / front door / guide | `DGSearch.cpp:249-309` (`SearchTick`) | Key sprites at (-91.5,-128.6,156.5), (-74.5,-155,171), (96,-136.4,158.3), tilt -18, 37.8 units, focus scale 1.15/0.1 s (`keyFocusScale`/`keyFocusSeconds`); stand sprite (0,-244,106.8) 215.6 units; rabbit sprite 49.5 units; prompt overlay key with `SYS_BAR_FEMME`→`SYS_BAR_NOFEMME` when `famInRoom`; approach boxes 90×90×120 + 60° facing; front door box (690,-115,110)/door (760,-118,110) with gold-key dialogue trigger `BAR_F_NEXTBATTLE_PHASE000_100`/`_020_000` and `Hush()` on leaving → `didTriggerFrontDoor` / `searchSceneDidEndFrontDoor`; guide dropped on first move (`searchSceneDidMoveGuide`). |
| Search lifecycle / places / tags | `DGSearch.cpp:312-351,407-415,456-503` (`Search`, `SearchLoop`, `TagAt`, `SearchDo`, `SearchCo`) | `SearchPlace` (`bar`, `restroom`, `famRoom`), `SearchTagPose.pose(for:)` for `OP_*` tags (`DGSearch.cpp:407-415`), `warp(tag:)`; script commands (`StartSearch`, `ResumeSearch`, `StopSearch`, `SetPlayerLocation/Rotation`, `SetFamInRoom`, `FamInRoom`, `SearchResumed`) are executed by G03 using the controlling API. |
| Soul capture | `DGSearch.cpp:352-377` (`TakeSoul`), `379-392` (`SoulSkipEnd`, `SoulResult`) | `SearchPropState.soulCapturing` + `flameOut*`; `SearchSprites` emits ghost frames from `Resources/data/Seq.json` (`PF_GHOST_*`, `PF_FIRE_A_*`); `setDof(_:)` toggles the radial blur during the capture close-up; G03 drives the sequence and scripts. |
| Search scripts / Flow entry | `Resources/data/Scripts.json` (`CS_Search_*`, `CS_Battle_Win` → `StartSearchMode`), `Resources/data/Seq.json` | Not executed by G02; referenced for event names/sequence ids only. |
| Scene data | `reference/bar-json/bar_layout.json` (310 actors, 38 lights, 46 hidden, 13 `Light_MainGame`, 23 `Light_Event000`, 18 `Light_Search_Backup`; 15 lights tagged `Light_Search_Backup`), `bar_assets.json` (3 keys: materials/fallback/byLeaf), `bar_orig_mats.json`, `bar_meta.json`, `bar_walk.json` (b64 grid), `Resources/data/Seq.json` (52 sequences) | `SearchRenderer.make(device:)` uses `BarLayoutData.load`, `BarAssetsData.load`, `BarMeshLoader`, `BarTextureStore`, `WalkGrid.load` from `Sources/BarData.swift`, `Sources/BarView.swift`, `Sources/Walk.swift`; search mode selects `Light_Search_Backup` lights and hides `Light_MainGame`/`Light_Event000` planes per tag. All JSON validated (see checks). |
| Settings | `Sources/Settings.swift` (`searchFOV`, `searchWalkSpeed`, `lookDegreesPerPoint`, `lookSensitivityFactor`, `lookInvertFactor`, `lookInverted`, `specialEffect`) | Read live each frame (`Settings.shared`) unless overridden by `setFOV`/`setSpecialEffectEnabled`/`setOwnerSpeedMultiplier`; `refreshSettings()` is a no-op hook for G03. |

## Implementation map
- **`SearchTypes.swift`** — pure value types and tables; no Metal/UIKit dependency except `CGPoint`/`CGSize` in the protocol (`CoreGraphics` via project imports). `SearchPropState` mirrors the slice of rules state the scene needs (`keys`, `keysHidden`, `fragmentHidden`, `keyFadeSeconds`, `searchWin`, `lowMode`, `inRoom`, `challenge`, `endings`, `paintings`, spot souls/categories, rabbits/met, `famInRoom`, `famTableLevel`, `stand`, `lives`, `lifeKeep`, `soulCapturing`, `flameOut*`) and derives gating predicates `paintingShown`, `soulCategoryValue`, `interactEnabled`, `keyVisible`.
- **`SearchScene.swift`** — `SearchSceneController` owns the walker simulation (`moveToward`, `stepMovement`, `updateFocus`, `updateApproach`, `updateKeyFocusTween`, `updateFootsteps`), display link (`CADisplayLink` running in `.common` modes), local touches (left half virtual stick, right half drag-look) and remote touch via `DGRemoteTouchable` (`dgRemoteTouchBegan/Moved/Ended`), and the programmatic API. `startSearch(place:state:)` loads `WalkGrid.load()`, sets pose from `place.pose`, resets state; `makeRequest()` snapshots actor/yaw/pitch/lowMode/FOV/state/focus/keyScales/specialEffects/time/dof and pushes to `stageView.renderRequest`. `SearchCamera.viewProj` builds the same UE-space → glTF-space view-projection as `BarRenderer` (pitch/yaw UE rotator, `ueToGltfPoint` scale 0.01).
- **`SearchRenderer.swift`** — builds `SearchDrawable` list from layout actors (search-mode visibility uses `Light_Search_Backup` tags, hides `MainGame`/`Event000`-only actors, skips helper blockers like `BarRenderer`), binds `BarPrim` meshes and DGT textures via `BarTextureStore`, applies material mapping from `bar_assets.json` + `bar_orig_mats.json`, uploads per-frame lights (max 35 × `SearchLightU` = 2240 B), draws sprites from `SearchSprites.build`, draws outline rim highlights through additive `outlineRim` flag, and runs the post pass (exposure, saturation/contrast, vignette, grain, radial DOF/fog) into `.bgra8Unorm` drawable. Reports `statusText` listing missing assets/sprites instead of faking art.
- **`SearchShaders.swift`** — Metal shaders compiled at runtime from Swift string literals via `device.makeLibrary(source:options:)` (same pattern as `BarShaders.scene/post`, `BarRenderer.swift:386-387`). Uniform layouts verified byte-for-byte against the Swift structs in `SearchRenderer.swift` (128/208/64/96/32 B).
- **`SearchStageView.swift`** — thin `MTKView` wrapper; G03 embeds/creates it (`SearchSceneController.make()` already builds one when a Metal device exists) or hosts `SearchSceneController` directly; when `SearchRenderer.make` fails (no device/assets) the view shows `statusLabel` with `statusText`/reason instead of a blank screen.

## Bugs found and fixed during audit
1. `SearchRenderer.swift:246` — sprite quad index buffer was `[0, 1, 2, 0, 2, 1 == 2 ? 2 : 2, 0, 2, 3]` (malformed second triangle) → `[0, 1, 2, 0, 2, 3]`.
2. `SearchScene.swift:379` — `setFocus(-1)` call was missing the `enabledPoints` argument → `setFocus(_:enabledPoints:)` now defaults `enabledPoints: [SearchInteractDef] = []`.
3. `SearchShaders.swift:276-290` + `SearchRenderer.swift:993-994` — sprite vertex shader bound `FrameU`/`SpriteU` at vertex `[[buffer(0)]]`/`[[buffer(1)]]`, colliding with `VIn [[stage_in]]` (vertex descriptor buffer 0); moved sprite vertex buffers to 1/2 and updated the sprite loop `setVertexBytes` to indices 1/2 (fragment stays 0/1), matching the project's `bar_vertex` convention.
4. `SearchRenderer.swift:929-932` + `SearchTypes.swift:289` — outlines were drawn unconditionally; original `Outlines()` is gated by `!IsValid(Soul)` (`DGSearch.cpp:234`). Added `SearchPropState.soulCapturing` and suppressed outline highlights while it is true.
5. `SearchTypes.swift:572-573` + `SearchScene.swift:448-453` — added `searchSceneDidEndFrontDoor(_:)` delegate event for the original `!bFront && bFrontDoor && bW → Hush()` (`DGSearch.cpp:304`) so G03 can stop the gold-key front-door line when walking away.
6. `SearchRenderer.swift:669-674` — missing-sprite diagnostic now checks the same candidate lists as `SearchSprites.build` (original art first, then staged fallback icon `img/gui_item_key_*_kari.png`), so a present fallback icon is not reported as missing.

## API contract for G03 (search UI / rules / session / Flow)
Defined in `Sources/SearchTypes.swift:542-613`; implemented by `SearchSceneController` (`Sources/SearchScene.swift`) and hosted by `SearchStageView` (`Sources/SearchStageView.swift`).

### Protocols
```swift
protocol SearchSceneDelegate: AnyObject {
    func searchScene(_ scene: SearchSceneController, focusChanged pointIndex: Int, promptKey: String?)
    func searchScene(_ scene: SearchSceneController, didExamine point: SearchInteractDef)
    func searchScene(_ scene: SearchSceneController, approachKeyChanged key: String)
    func searchScene(_ scene: SearchSceneController, didTriggerFrontDoor hasGoldKey: Bool)
    func searchSceneDidEndFrontDoor(_ scene: SearchSceneController)
    func searchScene(_ scene: SearchSceneController, didStep low: Bool, left: Bool)
    func searchScene(_ scene: SearchSceneController, didRespawn pose: SearchPose)
    func searchSceneDidMoveGuide(_ scene: SearchSceneController)
}

protocol SearchSceneControlling: AnyObject {
    var delegate: SearchSceneDelegate? { get set }
    var currentFocus: Int { get }            // index into SearchPoints.all, or -1
    var currentPromptKey: String? { get }    // e.g. "SYS_BAR_FEMME" / "SYS_BAR_NOFEMME" / script prompt key
    var currentApproachKey: String { get }   // "" | "SYS_BAR_DOOR" | "SYS_BAR_FAMROOM_DOOR" | "SYS_BAR_TOILET_DOOR"
    var playerPose: SearchPose { get }       // UE cm space, yaw/pitch degrees
    var isPaused: Bool { get }
    var isControlEnabled: Bool { get }
    var isSearchActive: Bool { get }

    func startSearch(place: SearchPlace, state: SearchPropState)
    func stopSearch()
    func refreshSettings()
    func setPaused(_ paused: Bool)
    func setControlEnabled(_ enabled: Bool)
    func setSpecialEffectEnabled(_ enabled: Bool)
    func setFOV(_ fov: Float)
    func setDof(_ amount: Float)
    func setPropState(_ state: SearchPropState)
    func warp(tag: String)
    func warp(to pose: SearchPose)
    func setPlayerLocation(_ x: Float, _ y: Float, _ z: Float)
    func setPlayerRotation(yaw: Float, pitch: Float)
    func confirmInteract()
    func examine(_ pointIndex: Int)
    func projectToView(_ ue: SIMD3<Float>) -> CGPoint?
}
```
Additional concrete members on `SearchSceneController` (not in the protocol, callable by G03 after casting or via `SearchSceneController.make()`):
- `static func make(frame: CGRect = 1920×1080) -> SearchSceneController` — builds view + `SearchStageView` + renderer (falls back to status label when Metal/assets unavailable).
- `let stageView: SearchStageView?`, `pressKey(_ key: String, down: Bool)`, `clearKeys()`, `setGamepadInput(forward:right:lookX:lookY:)`, `applyLook(dx:dy:)`, `setOwnerSpeedMultiplier(_:)`, `pushRenderRequest()`; touch handling via `DGRemoteTouchable` (`dgRemoteTouchBegan/Moved/Ended`).

### Types G03 supplies / consumes
- `SearchPlace`: `.bar`, `.restroom`, `.famRoom`; `pose` (`SearchPose` loc/yaw/pitch), `levelName`; `SearchTagPose.pose(for: "OP_…")`.
- `SearchPropState` — G03 owns the live rules state and calls `setPropState(_:)` whenever it changes (focus prompt text, keys on stands, stand/rabbit/soul sprites, candle flames, painting canvas and outline visibility are all derived from it in G02). Field-by-field defaults mean `SearchPropState()` is a valid empty state.
- `SearchInteractDef` (`index`, `script`, `at`, `ext`, `yaw`, `prompt`, `front`, `kind`, `spot`, `rabbit`) — `didExamine`/`confirmInteract()` hand G03 the point; G03 runs the `script` (`CS_Search_*`, `CS_Serach_ConfirmFinishSearch`, `CS_Search_Tips`, …) or the soul/rabbit flow. `SearchInteractKind` cases: `finish`, `key`, `tips`, `doorToBar`, `famDoor`, `famExit`, `paintingFam`, `paintingToilet`, `paintingBar`, `soulSpot`, `rabbit`.
- `SearchKeys` (`silver 1`, `gold 2`, `fragment 4`), `SearchSpot` (0…8, count 9), `SearchRabbitSpot` (0…7, count 8), `SearchSoulCategory` (`unique 0`, `common 1`, `special 2`).
- `SearchPoints.all`, `SearchAim.aimed(actor:yaw:pitch:points:)`, `SearchOutline.highlights(focus:state:points:)`, `SearchSprites.build(state:points:keyScales:)`, `SearchRenderRequest` — G02-internal or read-only helpers G03 may display (e.g. `projectToView` for world-anchored HUD).
- `SearchSceneController` also exposes `SearchCamera.viewProj(...)` for G03 if it needs matching HUD projection.

### Event semantics (mirror `SearchTick`, `DGSearch.cpp:249-309`)
| Delegate callback | When | G03 action |
|---|---|---|
| `focusChanged(pointIndex:promptKey:)` | Focus index or prompt key changes while walking | Show/hide `WB_InteractInputButton`, set prompt text (`SYS_BAR_FEMME`→`SYS_BAR_NOFEMME` when `famInRoom`), play `SearchFocus` SE on non-nil key; key sprite focus scale is already animated by G02. |
| `didExamine(point:)` | `confirmInteract()` with a valid enabled focus, or `examine(_:)` | Run the point's `script` / open soul, rabbit, painting, key pickup flow; `isControlEnabled` becomes false, so restore with `setControlEnabled(true)` after the UI/sequence. |
| `approachKeyChanged(key:)` | Approach box `SYS_BAR_DOOR`/`SYS_BAR_FAMROOM_DOOR`/`SYS_BAR_TOILET_DOOR` change | Drive `WB_ApproachMessage` fade (`NearDoor` ramp 5/s in original; key `""` = hide). |
| `didTriggerFrontDoor(hasGoldKey:)` | Front-door box entered with gold key and not away | Speak `BAR_F_NEXTBATTLE_PHASE000_100` or `BAR_F_NEXTBATTLE_PHASE020_000` (`G.level >= 3`); 3600 ms line. |
| `searchSceneDidEndFrontDoor(_:)` | Left gold-key front-door trigger while walking | `Hush()` (stop the line). |
| `didStep(low:left:)` | Footstep timer (0.5 s interval) while moving | Play footstep SE (alternating left/right; `low` while low-mode camera). |
| `didRespawn(pose:)` | Fell below Z -900 and respawned at (0,0,95) yaw -90 | Reset any search-session flags G03 tracks on respawn. |
| `searchSceneDidMoveGuide(_:)` | First movement after guide shown | Drop/hide the guide overlay (`WB_MainGame_SelectGlassGuide`). |

### Minimal integration sketch (G03)
```swift
let scene = SearchSceneController.make()
scene.delegate = self
scene.setPaused(true)                 // while game menu/UI frontmost
scene.startSearch(place: .bar, state: currentSearchState())
scene.setPropState(currentSearchState()) // push on every rules change
scene.setControlEnabled(true)         // after examine/sequence finishes
// host forwards keys: scene.pressKey("W", down: true) etc. (or rely on built-in touch/remote touch)
scene.setPaused(false)
// on search end:
scene.stopSearch()
```
G03 does not need to touch `Search*.swift` internals to host it; if a new delegate event is needed, it can be added to `SearchSceneDelegate`.

## Static checks run on Windows (no Xcode)
| Check | Command (from `C:\agent-kit`) | Result |
|---|---|---|
| Swift syntax parse (tree-sitter-swift ERROR-node scan, all 27 sources) | `python %TEMP%\swift_parse_check.py "Sources/*.swift"` | **All 27 files OK, exit 0** — includes `SearchRenderer.swift`, `SearchScene.swift`, `SearchShaders.swift`, `SearchStageView.swift`, `SearchTypes.swift`. |
| Delimiter balance (comment/string-stripped braces/parens/brackets + MSL brace balance in `scene`/`sprite`/`post`) | `python %TEMP%\delim_check.py "Sources/Search*.swift"` | All 5 OK: braces 0, parens 0, brackets 0; MSL `scene`/`sprite`/`post` braces 0/min 0. |
| Local call arity vs declarations | `python %TEMP%\arity_check.py "Sources/Search*.swift"` | **0 arity mismatches**. |
| Static member references in `Search*.swift` | inline python scan of `(SearchType).member` against declarations | 31 declared types; **0 unresolved static members**. |
| Non-Search references to Search types | `Select-String Sources\*.swift` excluding `Search*` for `SearchSceneController|SearchSceneDelegate|SearchSceneControlling|SearchStageView|SearchRenderer|SearchPoints|SearchPropState` | **None** (purely additive; Flow/MatchUI untouched). |
| JSON validation | `python` `json.load` on `reference/bar-json/*.json` (5 files) + `Resources/data/Seq.json` | All valid; dict sizes `bar_assets` 3, `bar_layout` 6, `bar_meta` 5, `bar_orig_mats` 4, `bar_walk` 8, `Seq.json` 52. |
| Project API cross-check (read) | `Sources/BarData.swift`, `BarView.swift`, `Walk.swift`, `Settings.swift`, `Core.swift` read in full for every called symbol | Signatures matched: `BarMeshLoader.buildPrim(device:positions:uvs:indices:slot:noCull:slotIdx:)`, `loadGLB()`, `basicShape()`, `BarTextureStore(device:packDir:)`, `BarLayoutData.load(from:)`, `BarAssetsData.load(from:)`, `barNum`, `ueToGltfPoint`, `ueModelMatrix`, `normalMatrix`, `ueQuatFromRotator`, `BarStageView.loadStraightRGBA(rel:device:)`, `WalkGrid.load()/move(from:delta:radius:)`, `Settings.shared.*`, `Res.assetName/norm`, `dgLog`, `DGRemoteTouchable`. |
| Layout/uniform audit | manual byte-offset check of MSL `FrameU`/`ObjectU`/`LightU`/`SpriteU`/`PostU` vs `Search*U` Swift structs | Sizes 128/208/64/96/32 B; max lights 35 × 64 B = 2240 B ≤ 4096 B `setFragmentBytes` limit; pipeline formats `.rgba16Float` color + `.depth32Float` depth, `.bgra8Unorm` drawable, sampleCount 4 consistent between view and pipelines. |

**Not verifiable on Windows (must be done by Mac host):** actual `swiftc` type-checking of Apple-only APIs (`MTKView`, `CADisplayLink`, `UIKit`, `simd`, `Metal`), MSL compilation via `device.makeLibrary(source:)`, and runtime layout/rendering.

## PENDING MAC
1. `xcrun swiftc -parse Sources/*.swift` in the full host workspace (and full `build.sh simulator` / device compile) — must be clean; fix any type errors reported. Known spots worth a first look:
   - `SearchStageView.swift` (`MTKViewDelegate` method signatures, `MTLDevice` lookup, `contentScaleFactor` on `MTKView`).
   - `SearchScene.swift` `UIView` property/method name collisions (`paused`, `focus`, `isPaused`, `contentScaleFactor`) — reviewed as non-conflicting but only the real compiler proves it.
   - `SearchScene.swift:379` `setFocus(_:enabledPoints:)` default argument (exercise the no-arg call path on start/stop).
   - `SearchRenderer.swift` struct-padding assumptions for `Search*U` vs MSL (line up via `MemoryLayout.offset(of:)` debug assert if a uniform mismatch appears).
2. Metal shader compile on device/simulator: `SearchShaders.source` (`scene`+`sprite`+`post`) must build with `makeLibrary`; verify `[[stage_in]]` vertex buffer indices (sprite vertex at buffers 1/2) and fragment buffer bindings (0/1/2) at runtime.
3. Bundle the search assets (see below) and run a simulator/device search smoke test: start search in bar, walk with `WalkGrid` collision, look (keyboard/gamepad/touch/remote touch), focus/prompt on each key/door/painting/soul/rabbit spot, `confirmInteract` → examine event, key pickup sprite + 1.15 focus scale, candle lives/flame out, approach message on both doors, gold-key front-door dialogue trigger + end event, pause freeze, FOV/speed/sensitivity/special-effect settings changes, low-mode after loss, fall/respawn, soul capture with `soulCapturing` outline suppression + DOF.
4. Capture screenshots for the Mac verification report (walk/look/rooms/lights/sprites/outlines/prompt), and confirm status label is not shown (i.e. `bar/**` and `img/**` actually loaded).

## PENDING ASSET/MAIN
- **Bundle `Resources/bar/**`** — `bar_layout.json`, `bar_assets.json`, `bar_orig_mats.json`, `bar_meta.json`, `bar_walk.json`, `pack/**` GLB meshes + DGT textures, `movies/**` — **not present in this workspace's `Resources/`** (only `reference/bar-json/*.json` reference copies exist). `SearchRenderer.make` reads them from the bundle (`bar/...`); with them absent on the device it shows `statusText` ("Search scene unavailable…") rather than fake geometry. **Main must ensure the full host bundle includes `Resources/bar/**`** (as `BarRenderer` already expects on the full host).
- **`Resources/img/**` sprites — absent from this workspace.** Relevant manifest entries (verified in `reference/resources-manifest.txt`):
  - Key art originals `T_KEY_I_00_SilverKey`, `T_KEY_I_01_GoldKey`, `T_KEY_I_02_GoddessKey` (`img/t_key_i_0*_*.png`) — **not in manifest**; code falls back to the staged icons `img/gui_item_key_silver_kari.png`, `img/gui_item_key_gold_kari.png`, `img/gui_item_key_famroom_kari.png` (all present in manifest; `skillcard_*key_kari.png` also in manifest as UI cards). If the originals exist on the full host under `img/`, they take priority.
  - `img/t_fam_stand1_i_typea.png` / `img/t_fam_stand2_i_typea.png` (`T_FAM_STAND*_I_TYPEA`) — **not in manifest as img files** (only `Resources/bar/movies/Fam/STANDBY_A_TYPEA_*/T_FAM_STANDBY_A_TYPEA_*.mp4` exist, which are the standby movies, not the stand sprite). Sprite missing is reported via `statusText`; no substitute art is invented. **PENDING ASSET/MAIN** if originals are recoverable.
  - `img/gui_item_340pxsq_stuffedanimal.png` — **present in manifest**, not staged here; loaded when bundle includes `Resources/img`.
  - Ghost/soul frames (`PF_GHOST_A`, `PF_GHOST_A_Menu`) and fire frames (`PF_FIRE_A_TYPEA_LOOP`, `PF_FIRE_A_TYPEB_LOOP1`, `PF_FIRE_A_TYPEB_OUT`) — mapped from `Resources/data/Seq.json` to `img/t_ghost_a_*.png`, `img/t_fire_a_typea_loop_*.png`, etc. `Seq.json` entries exist (8/8/12/12/12 frames); manifest has the `t_fire_a_type*` frames, ghost textures not listed in manifest → missing ghost frames are reported in `statusText` and skipped (soul sprite not drawn) rather than faked. **PENDING ASSET/MAIN** for ghost frames.
- `Resources/fonts`, `Resources/frames`, `Resources/bar/movies` — not in this workspace (G02 does not add fonts/frames; movie textures are outside G02 scope, see disclosures).
- Search UI/overlays (`WB_SearchMode`, `WB_InteractInputButton`, `WB_ApproachMessage`, `WB_Coin`, `WB_SoulResult`, `WB_SoulTrickResult`, guides, key-item UI) and `Resources/data/Game/Gameplay/Search/**` execution are G03's; local data contains only `Data_PlayerSearch.json` + two target-filter files (no input remap data), so G02 uses the C++ key map.

## Fidelity disclosures (G02 Metal scene vs UE original)
- **Scene source**: geometry, materials and lighting come from the real exported `Resources/bar/**` data via the existing `BarData`/`BarTextureStore` loaders and the `bar_layout.json` actor list; there is no procedural/placeholder geometry. Search lighting uses the original `Light_Search_Backup` tagged lights (15 tagged lights in `bar_layout.json`, intensities/attenuation/cones from export), with the `Light_MainGame`/`Light_Event000` actors excluded in search mode.
- **Approximation (shader is not the UE material graph)**: PBR-ish Metal shading with base/normal/roughness/metal/AO/emissive maps, tint, UV scale/offset, srgb/additive/unlit/noCull flags and a legacy falloff model approximating UE's light units. It is not bit-exact against UE's material shaders or baked lighting; exposure/ambient/fog presets are tuned approximations. Disclosed as **partial fidelity** (matches layout/materials/lights, not UE's exact shading).
- **Outlines**: the original swaps overlay materials `MI_SoulHint` / `MI_SoulFocus` / `MI_SoulHintGray` / `MI_SoulFocusGray` / `*_Mirror` (intensity 50 for mirror) on the 14 glow meshes, plus an aura particle at the armour (`NS_AnimeAura_Noise_Hard_Blue`). Those materials/particles are not in the workspace. G02 approximates them with an additive fresnel rim overlay (`outlineRim` flag) in hint blue / focus pink / grey, with a brighter mirror scale, toggled by the same gating rules (enabled points, grey for tips/restroom door, hidden while `soulCapturing`, armour aura not drawn). **Approximation disclosed.**
- **DOF / post**: original uses UE DoF (`ResetDepthOfField`, `Search_StartFromWin/Lose`, soul close-ups) and post settings; G02 uses a radial-blur/tone post pass driven by `setDof(_:)` and `Settings.specialEffect`, not UE's temporal DoF. **Approximation disclosed.**
- **Materials with no original data**: painting blank canvas / `MI_SPECIALART_Blank` mapping is implemented as an unlit dark material when the art material isn't present (original swaps art/blank materials on the 3 paintings based on `paintingShown`); missing texture slots fall back to the material's `fallback`/solid colour map, not to invented art.
- **Sprites**: key/stand/rabbit/candle/soul sprites are camera-facing quads using the original image names where available; key focus tween (1.15× over 0.1 s with 18° tilt), rabbit fully-facing 49.5 units, stand 215.6 units, candle flames with `lives`/`lifeKeep`/flame-out are as in `SearchTick`/`Candles`. Missing original art (see PENDING ASSET) is reported, not replaced by fake art; the staged key icon fallback is the original project's own UI icon and is disclosed here.
- **Not in G02 (G03 scope)**: search HUD/overlays (`WB_SearchMode`, coin, prompt/approach widgets), soul result/trick-result screens, script execution (`CS_Search_*`), session state persistence, Flow transitions, BGM/SE playback (G02 only emits `didStep`/focus events; it does not play audio), key-item UI, and in-game movie textures (`T_FAM_STANDBY_*.mp4` etc.).
- **No screenshots or runtime evidence from this host** — all runtime claims are **unknown/pending** until Mac verification (section above). What is verified here: sources complete, syntax/delimiter/arity/member scans clean, JSON valid, cited original data/constants present in `DGSearch.cpp`/reference JSON.
