# G09 — Overall-fidelity Mac verification wave 1 (G01/G02/G07/G08/G10/G13/G14)

Status: **IN PROGRESS / PARTIAL** (report updated incrementally). Simulator rebuild with the G02 debug-hook fix is still compiling at report-update time; runtime checks below marked PENDING REBUILD are queued to run against that build. Evidence already captured from the pre-fix simulator build is recorded honestly.

## 1. Environment
- Host: macOS 26.7.3 (25G342), x86_64 (Intel GitHub Actions macos-26-intel runner).
- Xcode 26.6 (17F113, Build version 17F113). `xcodebuild -version` / `xcode-select -p` = `/Applications/Xcode_26.6.app/Contents/Developer`.
- SDKs: iPhoneSimulator 26.5, iPhoneOS 26.5 (`xcodebuild -showsdks`).
- Simulator (booted): **iPhone 17** `C64CD6DE-06DF-4E9D-9CE0-084F51672E89`, iOS 26.5 runtime (Booted).
- Workspace: `/Users/runner/gd/agents/a21` (merged `main` overlay in `Sources/`; full `Resources/` present: `bar/`, `data/`, `fonts/`, `frames/`, `img/`, `text/`, `wb/`).
- Date (UTC): 2026-12-26.
- Commit note: no git repository in workspace (`.git` absent). Source snapshot timestamps 2026-12-26 02:21 UTC (checkpoint restore). This is the authoritative merged source for this wave.

## 2. Compile & build evidence

| Check | Command | Result | Evidence |
|---|---|---:|---|
| Swift parse | `xcrun swiftc -parse Sources/*.swift` | **PASS (rc=0)** | `build_parse.log` (`PARSE_RC=0`, no diagnostics). Note: parse checks syntax only, not full type-check. |
| Simulator build (pre-fix) | `sh build.sh simulator > build_sim.log 2>&1` | **PASS (rc=0)** | `build_sim.log`: `built build/simulator/DrunkenGoddess.app`, `real 18m26.710s`; 0 errors, 26 warnings (all unused-var/never-mutated style in existing sources, e.g. `Sources/BarData.swift:403` unused `pi`, `Sources/BarRenderer.swift:1087` `persp` never mutated, `Sources/WBView.swift:687/711` unused values, `Sources/Widgets.swift:429` unused `rad`). |
| Simulator rebuild (with G02 debug hook fix) | `sh build.sh simulator > build_sim.log 2>&1` | **IN PROGRESS** | Rebuilding after minimal Flow.swift fix (see §4). Will be recorded as rc and binary mtime when complete. |
| Device compile check | `sh build.sh device build/device_check` | **PENDING** | Not run yet (queued after sim rebuild/runtime checks if time allows). |

## 3. Runtime launch / capture method (evidence)
- Install: `xcrun simctl install C64CD6DE-06DF-4E9D-9CE0-084F51672E89 build/simulator/DrunkenGoddess.app` (rc=0, "INSTALL_OK").
- Launch: `xcrun simctl launch booted com.pukey.drunkengoddessreflux` with `SIMCTL_CHILD_DG_LOG=1` and scenario-specific `SIMCTL_CHILD_DG_*` env vars.
- Screenshots: `xcrun simctl io booted screenshot <file>.png` (portrait framebuffer 1206x2622) then rotated to landscape with `sips -r 270` (2622x1206). In-app frame capture also used via `DGControlServer` `GET /frame.jpg` (127.0.0.1:8091, simulator-only).
- Logs: app `dg.log` pulled from simulator app container `tmp/dg.log` (`xcrun simctl get_app_container ... data`); also `log show --predicate 'process == "DrunkenGoddess"'`.
- Touch automation: in-app `DGControlServer` `/touch` endpoint (POST JSON `{phase,id,x,y}` normalized 0..1), confirmed healthy (`{"ok":true}`).

## 4. Fix made (minimal, merge-gap)
- **G02 search debug hook (Flow.swift)** — G02 search scene sources existed (`SearchScene.swift`, `SearchStageView.swift`, `SearchRenderer.swift`, `SearchTypes.swift`) but were not reachable from `DG_SCREEN` debug dispatch and `Flow` held no search controller. Minimal additive hook added:
  - `Sources/Flow.swift:146` — `var searchScene: SearchSceneController?`
  - `Sources/Flow.swift:189` — `case "search": self.showSearchScene(step: step)` in `DG_SCREEN` switch (debug-only path)
  - `Sources/Flow.swift:297` — `searchScene = nil` in `clearStage()` cleanup
  - `Sources/Flow.swift:1080-1101` — `showSearchScene(step:)` creates `SearchSceneController.make(frame:)`, adds to stage, selects place by `DG_STEP` (0=bar, 1=restroom, 2=famRoom), calls `startSearch(place:state:)`, enables control unless `DG_SEARCHNOCTRL=1`, logs `Flow: search scene place=...`.
  - No gameplay/rule logic changed; no G03 integration claimed. This only makes the existing G02 scene reachable for verification.
  - Syntax: `xcrun swiftc -parse Sources/Flow.swift` rc=0 and full `swiftc -parse Sources/*.swift` rc=0 after the fix.

## 5. Per-package checklist

### G13 Match HUD + G07 Match flow — **PARTIAL PASS (runtime evidence captured)**
Evidence (pre-fix simulator build, same merged match sources):
- Launch with `DG_SCREEN=match DG_INSTANT=1 DG_LEVEL=2 DG_COINS=37 DG_LIVES=3 DG_RUN_XP=80` rendered live match scene (not black/blank). `G09_match_gameplay.png` (workspace root) shows in-match gameplay: 3D bar background, bottle tray, 3 glasses, HUD (Level 2 / Round 1 / TURN 0), coin display (37), Challenge Bonus panel (`Base Score : 11`, `House Special : 0`, `Type Bonus : × 1.5`, `+ 16`), `Change`/`Lock In` buttons, GameMenu button.
- `logs/match_bottles.log` confirms match boot + HUD + bottle/choice flow: `Match: setup level=2 round=1 diff=0 ... coins=37 lives=3 ... run_xp=80`; `Match: bottles turn=1 bottles=[0, 1, 1] coins=37`; `Match: tray down special=false`; `Match: choice open ok=true left=Change right=Lock In cost=0 coins=37 hand=0`; `Match: hud ready GameMenuOpenButton=... RoundTurnCount=... CurrentFamRule=... WB_Coin=... roundsub TextBlock_Level=...Level 2...Round 1...TURN... TextBlock_Basic=Base Score : 11...Challenge Bonus`.
- Bottle tray / pick-glass / lock-in / shuffle / drink flow exercised via remote touch (`/touch`): `G09_match_pickglass.png` shows post-lock-in pick-glass state (guide "Choose a glass.", Level 2 Round 1 TURN 1, coins 53 after +16 gain). `logs/match_flow.log` shows: `Match: SE ClickHand Right` / `Match: SE ClickRightHand2` / `Match: SE GainCoins +16 coins=53` / `Match: lock_in bonus=16 ...` / `RulesTrace [lock_in] ...` / `Match: shuffle ... done` / `Match: pickGlass allowed=[0, 1, 2]` / `Match: guide=Choose` / `Match: SE SelectGlass glass=1` / drink/calc/cheers/result flow (`Match: drinks applied ...`, `RulesTrace [drinks] ...`, `Match: result number ...`, `RulesTrace [turn_end ...]`, draw `SE TrickCardServe/TakeTrickCard`, `Match: draw hand set cards=1`).
- G07 RunSkill/film path exercised (`DG_SCREEN=match DG_MATCHPHASE=cards DG_DEAL=1 DG_ALC=5 DG_TAP=0`): `logs/match_film.log` shows `Match: hand open cards=1 ... title=Double-Fist Lv. 1`, `Match: OnCard ...`, `Match: useCard start ...`, `DG: card 1 rank 0 ...`, `Match: film card Double-Fist Lv. 1 stand-in len=0.90 half=0.68 end=1.61 (video media not extracted; WB_MainGame_RunSkill Fade/Start/Finish)`, `Match: card committed ...`, reaction/finish. Video recording `shots/runskill.mov` captured (48.5s) and frames extracted to `shots/filmframes/` (195 jpg frames). **No crash.**
- G13/G07 gaps observed: RunSkill uses stand-in card art because `MP_MainGame_Runskill` video media is not extracted (`log: video media not extracted; WB_MainGame_RunSkill Fade/Start/Finish`) — disclosed/PENDING ASSET, not a crash. Some HUD widgets are debug/stand-in by design per source (board front stand-in noted in log `Match: board front (stand-in, ADGBoard pending)`). Missing-audio cues log as safe no-ops.
- Not fully verified this wave: full multi-round E2E to match result screen, all card types, FamRule/RunSkill card animations beyond sampled Double-Fist, device build.
- Screenshots: `G09_match_gameplay.png` (root, in-match), `G09_match_pickglass.png` (root), `G09_match_hand.png` (root), `shots/frame_now.jpg`, `shots/frame_drink_pick.jpg`, `shots/frame_after_lock2.jpg`, `shots/frame_after_pick4.jpg`.

### G08 Intro/bar 3D — **PARTIAL / PENDING RUNTIME (rebuild needed)**
Static/runtime evidence from pre-fix build:
- Bar renderer initialized and drew real 3D bar on match screen: `logs/match_bottles.log` shows `BarRenderer: actors=310 evVisible=274 mgVisible=264 drawablesEv=315 drawablesMg=301 meshFails=0 mats=144 baseTex=129 normalTex=71 mapsTex=13 evLights=15 mgLights=3 ...`, `BarStage: eventMode=false`, many `MAT ...` lines and `BarPost` exposure/post params. `G09_match_gameplay.png` shows rendered 3D bar background (not blank).
- `G09_match_pickglass.png` shows bar select-glass stage with glasses/bottles visible (WallGlow/selection state active in that flow; `Flow.pickGlass` sets wall glow loop / select guide per code path). Runtime WallGlow curve not separately frame-stepped in this run (PARTIAL).
- Intro/walk/corridor/bar-step screenshot sequence (DG_SCREEN=bar/walk/intro with DG_STEP): **PENDING REBUILD** (need to relaunch after fixed build installed; will capture).
- Metal pipeline compile status: no shader/pipeline crash observed in logs; renderer produced drawables (`meshFails=0`). No explicit "pipeline compile failed" log.

### G02 Search 3D scene — **PENDING REBUILD (hook added, not yet runtime-verified)**
- Static: `SearchSceneController`, `SearchStageView`, `SearchRenderer`, `SearchTypes` compile and are present. `SearchStageView` uses MTKView delegate (`draw(in:)`) and logs first frame (`SearchStage: first frame ...`). `SearchRenderer` loads `bar/bar_layout.json`, `bar_assets.json`, `bar/pack/**` from bundle; status reported via overlay when missing.
- Merge gap found and fixed minimally (see §4): added `DG_SCREEN=search` debug hook in `Sources/Flow.swift` to make scene reachable. Rebuild with fix is in progress.
- Runtime walk/look/screenshots: **PENDING REBUILD**.

### G10 Text/localization — **PARTIAL PASS**
- Title screen screenshot `g09_title.png` (root) shows real localized/UI strings rendered (`Copyright (C) Alliance Arts Inc. All rights reserved.`, `Ver. 1.0.2`, `Quit Game`, `New Game`, `Continue`, `Settings`) — not raw keys/blank labels.
- Match HUD text resolved from tables/data in logs: `Level 2`, `Round 1`, `TURN`, `Base Score : 11`, `House Special : 0`, `Type Bonus : × 1.5`, `Challenge Bonus`, `Choose a glass.`, card title `Double-Fist Lv. 1` etc.
- Settings screen screenshots / key-missing grep: **PENDING RUNTIME** (queued).

### G14 Platform/input/lifecycle — **PARTIAL PASS (static + limited runtime)**
- `DGControlServer` simulator-only guard verified statically: `Sources/main.swift:17-20` contains `#if targetEnvironment(simulator) DGControlServer.shared.start() #endif` (also comment states "simulator test bridge only; a device build has no local viewer and should not open a listening socket").
- `PlatformLifecycle` started and logged: `Platform: lifecycle started os=Version 26.5 (Build 23F77) category=AVAudioSessionCategoryPlayback` present in `logs/match_bottles.log`, `logs/match_flow.log`, `logs/match_film.log` (and app `dg.log`).
- Background/resign/resume runtime check: **PENDING RUNTIME** (queued via simctl terminate/relaunch and lifecycle log capture).
- Multi-touch/rotation/aspect manual device checks: **PENDING MAC/DEVICE** (not possible in this automated wave).

### G01 Audio fidelity — **PARTIAL / PENDING ASSET (no crash, safe missing-asset no-ops)**
- Audio init did not crash. `Audio: missing asset BGM_bgm010` / `Platform: lifecycle started ... category=AVAudioSessionCategoryPlayback` logged on launch (`logs/title.log` excerpt; match logs also show `Audio: missing asset BGM_bgm030_1`, `SE_*` missing-asset lines such as `SE_SwitchPhase`, `SE_ClickButton`, `SE_GainCoins`, `SE_SelectGlass`, `SE_Drinking`, etc.).
- Missing-audio behavior is safe no-op/log (no fake synthesized audio observed; code logs missing asset). Actual original BGM/SE/voice binaries are **PENDING ASSET** (not present in bundled `Resources/` for this workspace run) — cannot verify real playback.
- Volume/settings live behavior: **PENDING RUNTIME**.

## 6. Remaining gaps / honest disclosure
- **Verified:** parse rc=0; simulator build rc=0 (pre-fix); app installs/launches on iPhone 17 iOS 26.5 sim; match scene renders real HUD/gameplay (screenshot evidence); bottle/pick-glass/lock-in/drink/draw flow logs; RunSkill/film controller exercised (log + video frames); no crash in captured runs; DGControlServer guarded by `#if targetEnvironment(simulator)`; PlatformLifecycle start log present; audio missing-asset path logs safely (no crash).
- **Partial:** G08 intro/bar screenshots beyond match-bar background not yet captured this wave; WallGlow curve only indirectly observed; search scene runtime not yet captured (hook fix added, rebuild pending); G10 settings screen screenshot/log not captured; G14 background/resume not yet exercised; G01 real audio playback PENDING ASSET.
- **Unknown / not run:** device compile check (`build.sh device build/device_check`), physical device install/behavior, full match E2E to all endings/results, all card types, real BGM/SE/voice playback.
- No task-progress files were edited. No GitHub repo/push/upload performed. No secrets written.
