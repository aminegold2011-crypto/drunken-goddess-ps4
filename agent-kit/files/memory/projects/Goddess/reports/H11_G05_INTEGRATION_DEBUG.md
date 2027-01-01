# H11 — G05 endings/credits integration audit + deterministic `DG_SCREEN` debug hooks

- **Unit:** H11 (follow-up; NOT a G package, NOT part of the v1.2 20-unit / F ledger — do not count in `task4 X/20`)
- **Owner:** agent-11 (G05)
- **Workspace:** `C:\agent-kit` (Windows RDP; no Swift compiler / Xcode / simulator here)
- **Base:** main `ccb606a` — sources were verified byte-identical to `native/Sources` before edits (49 Swift files)
- **Date:** 2026-12-26
- **Status:** source edits + static checks **DONE**; **Swift compile / simulator screenshots / device run = PENDING MAC**; **full-host assets = PENDING FULL HOST** (minimal workspace)

---

## 1. Edits made (scope-compliant)

Only 3 files changed, all inside H11 scope; `CreditsScene.swift` audited and unchanged; no read-only file needed a patch; no `.agent/*`, task-progress, or phone files touched.

### 1.1 `Sources/Flow.swift` — add `DG_SCREEN=credits` (3 lines added at 239-241)

```diff
                 case "ending":
                     self.presentEvent("CS_Battle_GameOver", eventId: "debug:ending")
+                case "credits":
+                    // G05/H11: title credits overlay (same path as title Button_Credits -> CreditsController).
+                    self.titleCreditsPressed()
                 case "challenge":
```

- Runs inside the existing async `DG_SCREEN` switch in `StageVC.viewDidLoad` (`Flow.swift:208-253`), which executes **after** the synchronous `showTitle()` (`Flow.swift:200`). `titleCreditsPressed()` (`FrontEnd.swift:981-988`) guards `!titleLocked, !titleAsking, settings == nil, diffVC == nil` — all clear right after `showTitle()` — and calls `CreditsController.shared.presentCredits(on: stage)`.
- **No new strong hold is needed:** `CreditsController.shared` is a singleton that retains `tree`, `clip`, `data`, and the overlay is attached to `stage`. G06's `g06DebugHold` (`Flow.swift:181`, used by `g06DebugScreen` at `Flow.swift:263`) was **not modified**, so no G06 debug screen is affected. `clearStage()` already calls `CreditsController.shared.cancelAll()` (`Flow.swift:389`).
- `afterEventScript` (`Flow.swift:1553-1556`) only special-cases `debugScreen == "event" || debugScreen == "ending"`; `credits` never enters EventScene, and BackButton → `CreditsController.onBack()` → teardown returns to the title underneath. No change required.

### 1.2 `Sources/EventScene.swift` — `PlayStaffRoll` script argument parity (DGScript.cpp:964-966)

```diff
     private func showStaffRoll(_ cmd: ScriptCmd, done: @escaping () -> Void) {
         staffRollDone = done
-        let asset = cmd.s(0, "Roll")
-        let fade = CGFloat(cmd.f(1, "FadeSeconds", 0.5))
-        let wait = cmd.b(2, "Wait", true)
+        // DGScript.cpp:964-966: Data = O->S(0, "Data"); FadeSeconds = O->F(-1, "FadeSeconds", .5f);
+        // Wait = O->B(-1, "Wait", true) (named-only for FadeSeconds / Wait).
+        let asset = cmd.s(0, "Data")
+        let fade = CGFloat(cmd.f(-1, "FadeSeconds", 0.5))
+        let wait = cmd.b(-1, "Wait", true)
```

- Original `PlayStaffRoll` (`reference/.../DGScript.cpp:964-967`): `O->S(0, TEXT("Data"))`, `O->F(-1, "FadeSeconds", .5f)`, `O->B(-1, "Wait", true)` — positional index 0 named `Data`, named-only `FadeSeconds` / `Wait`.
- `ScriptParser.swift` (`s` :71, `f` :49, `b` :60) prefers named args when present and falls back to the positional index only when `index >= 0`. The old code accepted a named `"Roll"` key (non-original) and positional fallbacks for `FadeSeconds`/`Wait` (non-original). Shipped rows `CS_EVENT_END02_00:84` (`{"asset":"DA_StaffRoll_END020"}`, named `FadeSeconds: 1.0`) and `CS_EVENT_END10_00:42` (`{"asset":"DA_StaffRoll_Ending"}`, no named args) parse identically before/after — pure parity fix, zero shipped-data behavior change.

### 1.3 `Sources/EventScene.swift` — `AchieveEnding` progress-only save (DGScript.cpp:769, DGUI.cpp:455)

```diff
         case "AchieveEnding":
             let n = cmd.i(0, "ID", 1)
-            G.endings |= 1 << n
-            G.endings_run |= 1 << n
-            if !dgProgress.endings.contains(n) { dgProgress.endings.append(n) }
-            if n >= 10 { dgProgress.challengeUnlocked = true }
             if !endingAchieved.contains(n) { endingAchieved.append(n) }
+            // DGScript.cpp:769: bits + Progress->Endings.AddUnique + challenge unlock + Sync + U->Save()
+            // (progress save only; SaveRun is not part of AchieveEnding, so no run snapshot/toast here).
+            progressionAchieveEnding(n)
             dgLog("EventScene: AchieveEnding \(n) endings=\(G.endings) run=\(G.endings_run)\n")
-            save_run()
             done(); return true
```

- **Bug fixed:** the old code mutated `G`/`dgProgress` then called `save_run()` (`Rules.swift:602-610`), which sets `bStarted = true`, snapshots `G` + `runChallenge` into `dgProgress.run`, calls `progress_save()`, and triggers `g06NotifySaveRun()`. Original `AchieveEnding` (`DGScript.cpp:769`) only sets `G->Endings`/`EndingsRun` bits, adds `N` to `U->Progress->Endings`, sets `bChallenge` unlock for `N >= 10`, then `Sync(); U->Save();` — and `UDGUI::Save()` (`DGUI.cpp:455`) saves **only** the `Progress` slot. The old `save_run()` therefore (a) started a run from `DG_SCREEN=ending` launched at title, (b) on real game-over (`MatchUI.swift:2190-2239`, lives ≤ 0) snapshotted a game-over state (`bStarted=true`, cleared lives) before the Growth screen, and (c) fired save-run toasts at ending achievement.
- `progressionAchieveEnding(n)` (`Progression.swift:120-129`) does exactly the original: OR `G.endings`/`G.endings_run` with `1 << n`, append to `dgProgress.endings` (unique), `challengeUnlocked = true` for `n >= 10`, `sync_progress()`, `progress_save()` (which honours `DG_NOPERSIST` / `DG_RESET_PROGRESS`). Ending unlocks still survive relaunch: `load_run` (`Rules.swift:617`), `native_new_game` (`Rules.swift:646`), and `native_new_challenge` (`Rules.swift:660`) all reapply `for e in dgProgress.endings { G.endings |= 1 << e }` from the loaded progress (`progress_load` at `Rules.swift:534-542`).

### 1.4 `Sources/EndingScene.swift` — two lifecycle fixes

```diff
         guard let stage = StageVC.current?.stage else { return nil }
+        // DGScript.cpp:919 Drop(Ending) happens before the new overlay is built.
+        cancelCurrent()
         guard let def = WBStore.shared.screen("WB_Ending") else {
             dgLog("Ending: WB_Ending layout missing\n")
             return nil
         }
         let tree = WBTreeView(screen: def)
...
         if !ok { return nil }
-        cancelCurrent()
```

- (a) `EndingDirector.showEnding` (`EndingScene.swift:332-383`): original `ShowEnding` drops the current ending overlay **before** building the new one (`DGScript.cpp:919`). The old order kept a stale overlay alive if `WB_Ending` was missing. `cancelCurrent()` now runs at :336 before the layout guard; the duplicate call after the layout check was removed. (Inside `EndingScene.swift`, `cancelCurrent` at :438 removes the old overlay tree and nils it.)

```diff
     private func tick(_ dt: CGFloat) {
         guard let ov = overlay else { return }
         ov.tick(dt)
-        if ov.finished { overlay = nil }
+        // The hide completion can resume the script and re-enter showEnding synchronously; only
+        // clear the finished overlay that is still the current one.
+        if overlay === ov && ov.finished { overlay = nil }
     }
```

- (b) `EndingDirector.tick` (`EndingScene.swift:447-453`): `EndingOverlay.tick` → `finishHide()` (`EndingScene.swift:246-254`) invokes `hideCompletion` synchronously, which resumes the EventScene script (`EventScene.swift:511-515` `done()`); if the script synchronously enters `showEnding` again, `overlay` is replaced with a fresh non-finished overlay. Clearing only when `overlay === ov && ov.finished` prevents nil-ing the new overlay.

---

## 2. Integration audit (current main `ccb606a` + H11 edits)

All paths re-verified on the current tree; `[OK]` lines are also asserted by `_h11_static_check.py` §2.

### 2.1 Title → Credits

| Link | Evidence | Verdict |
|---|---|---|
| `Button_Credits` click in title tree | `Sources/FrontEnd.swift:830` `tree.onClick("Button_Credits") { [weak self] in self?.titleCreditsPressed() }` | OK |
| `titleCreditsPressed()` guard | `Sources/FrontEnd.swift:981-988` — guards `!titleLocked, !titleAsking, settings == nil, diffVC == nil`, calls `CreditsController.shared.presentCredits(on: stage)` at :983, else toast `SYS_05BTN_TTL_061`, logs `FE: Button_Credits -> WB_Credits ...` at :987 | OK |
| `WB_Credits` open | `Sources/CreditsScene.swift:289-291` `presentCredits` → `open(on:stage, asset: asset, staffRoll: false, ...)`; `:302-379`; layout guard `WBStore.shared.screen("WB_Credits")` at :310; attaches tree to stage, starts clip and tick handler (`:356`) | OK |
| `BackButton` return | `Sources/CreditsScene.swift:331` `tree.onClick("BackButton") { [weak self] in self?.onBack() }`; `onBack` :434-444; `WB_Credits.json` `BackButton` is a `WB_UINavButton_Text` component whose root is named `BackButton` containing `NavButton [UINavButtonBase]`; `WBView.swift:1277-1280` `onClick` resolves descendant button via `find`/`button(named:)` (`WBView.swift:1243-1259`) | OK (static; runtime PENDING MAC) |

### 2.2 Debug hooks

| Hook | Evidence | Verdict |
|---|---|---|
| `DG_SCREEN=ending` | `Sources/Flow.swift:237-238` `presentEvent("CS_Battle_GameOver", eventId: "debug:ending")` after `showTitle()` at :200; `presentEvent` :1499; script rows 0/1 `AchieveEnding [1.0]`, `ShowEnding [{"asset":"T_ENDING_000"}]`; EventScene `ShowEnding` :772 → `showEnding` :485-507 → `EndingDirector.shared.showEnding(spec, autoMode: autoPlay, onNext:)` :495 | OK |
| `DG_SCREEN=credits` (new) | `Sources/Flow.swift:239-241` → `titleCreditsPressed()` → `CreditsController.shared.presentCredits(on: stage)`; same path as the real button | OK (static; runtime PENDING MAC) |
| G06 debug hold untouched | `Sources/Flow.swift:181` `g06DebugHold`; `g06DebugScreen` :263; `clearStage` clears it at :425; `default: self.g06DebugScreen(scr, step: step)` :253 | OK, no conflict |
| Debug event completion returns to title | `Sources/Flow.swift:1549-1556` `afterEventScript`: `if debugScreen == "event" || debugScreen == "ending" { … showTitle() }` | OK (credits never enters EventScene) |

### 2.3 EventScene delegation

| Item | Evidence | Verdict |
|---|---|---|
| `showEnding` | `Sources/EventScene.swift:485-507`: asset via `cmd.s(0, "Image")` :488, catalog lookup :489, delegates `EndingDirector.shared.showEnding(spec, autoMode: autoPlay, onNext:)` :495, forwards post-next taps `ov.onTapAfterNext = { self.endingTapForwarded() }` :505 | OK |
| `hideEnding` | `Sources/EventScene.swift:510-516`: `EndingDirector.shared.hideEnding(fadeSeconds: max(0.01, fade), keepBackSeconds: max(0, keep))` :511; reads `FadeSeconds` :776 default 0.3 and `KeepBackSeconds` default 0 (matches `DGScript.cpp:927-933`) | OK |
| `showStaffRoll` | `Sources/EventScene.swift:519-535`: `cmd.s(0, "Data")`, `cmd.f(-1, "FadeSeconds", 0.5)`, `cmd.b(-1, "Wait", true)` (fixed), `CreditsController.shared.presentStaffRoll(on: self, asset:, fadeSeconds:, wait:, autoMode: autoPlay)` :526 | **FIXED** |
| `endingTapForwarded` / `stageTapped` | `Sources/EventScene.swift:414-434`; overlay handles first tap (`EndingOverlay.handleBackgroundTap` :200-203 → `fireNext` :222-238, hold tap :240-244); subsequent taps forwarded to script `WaitNext` continuation | OK (runtime PENDING MAC) |
| `resetPresentation` | `Sources/EventScene.swift:160-205`; cancels `EndingDirector.shared.cancelCurrent()` when `endingDelegated` :169, cancels `CreditsController.shared.cancelAll()` when `staffRollDone != nil` :174; called from `cancel()` :150-158 and `scriptDone` :207-216 | OK |
| `WaitNext` / `FadeIn` / `PlayStaffRoll` dispatch | `Sources/EventScene.swift:577-580` (`autoPlay` waits 0.12 s), :593-599, :759-761, :772-777 | OK |
| `autoPlay` | `Sources/EventScene.swift:69-71` (`rt.skip || DG_EVENT_AUTO`), `rt.autoMode = DG_AUTO` :142 | OK |

### 2.4 MatchUI game-over fallback (read-only — no patch needed)

- `Sources/MatchUI.swift:2190-2239`: `if G.lives <= 0` → flags `bOverkill/bSealed` :2194 → fallback `if ((G.endings >> 1) & 1) == 0 || !dgProgress.endings.contains(1) { progressionAchieveEnding(1) }` :2216 → `postMatchThen(["CS_EVENT_020_00", "CS_Battle_GameOver"], flags: flags) { showGrowth() }` :2225-2228 → if `postMatchThen` can't run, `if !EndingDirector.shared.presentGameOverEnding(onDone: showGrowth)` :2238-2239.
- `Flow` wires `bv.postMatchEvent` at `Flow.swift:1485` → `presentEvents(preserveStage: true, then:)` (:1535).
- Verdict: intact; `AchieveEnding` fix (§1.3) also removes the game-over run snapshot side effect for this path.

### 2.5 Persistence / relaunch (read-only — no patch needed)

| Item | Evidence | Verdict |
|---|---|---|
| Progress key | `Sources/Rules.swift:532` `dgProgressKey = "dg.progress.v12"`; `progress_load` :534-542 (post-load `DG_RESET_PROGRESS` also calls `EndingGalleryStore.clear()` :538); `progress_save` :544-547 (skipped under `DG_NOPERSIST`); `progress_clear` :549-553 | OK |
| Ending bits in G | `sync_progress` :578-599 copies `G.endings` bits `0..<11` into `dgProgress.endings`; `progressionAchieveEnding` (`Progression.swift:120-129`) does bits + unique append + `n >= 10` challenge unlock + `sync_progress()` + `progress_save()` | OK |
| Restore across relaunch | `load_run` (`Rules.swift:613-621`, bits at :617), `native_new_game` (:629-648, bits :646), `native_new_challenge` (:651-663, bits :660) all OR `1 << e` for each `dgProgress.endings` | OK |
| Queries | `Progression.swift:133` `progressionHasEnding(_:)`, `:135` `progressionUnlockedEndings()` | OK |
| Gallery state (`EndingGalleryStore`) | `Sources/EndingScene.swift:107-136`: key `dg.endings.viewed.v12` :108, `unlockedIDs` from `dgProgress.endings` :110, `viewedIDs` :112-120, `markViewed` :122-131 (respects `DG_NOPERSIST`/`DG_RESET_PROGRESS`), `clear` :133; called at `EndingDirector.showEnding` :380 right before logging `Ending: show id=... image=...` :381 | OK (see residual note: port-only key) |
| No G06 conflict | `SaveSystem.swift:70-84` `g06SaveSystemInstall` suspend/resume hooks use `sync_progress()` + `progress_save()` (no run snapshot overwrite); `g06NotifySaveRun` (`:47-50`) only toasts when `g06RunInProgress && g06ActiveSaveToast` | OK |

### 2.6 Layout/component wiring (static checks only)

- `WB.swift:127-166`: `expand` inlines `WB_Common_Frame` (`HeadingRoot` visibility from `HeadingText`, `HeadingSerifTextBlock` from `HeadingSerifText`; `_autoPlayFadeIn` from `bAutoPlayFadeIn`). `EndingScene.showEnding` then explicitly toggles `HeadingRoot` / `HeadingSerifTextBlock` for `full` layout, matching `DGScript.cpp:916-926`.
- `WB_Credits.json`: root `CanvasPanel` → `InputBlocker`, `PanelOverlay` (`Blur`, `Content/VerticalBox` → `Body/HorizontalBox` → `RollArea [Border]`, `ScrollColumn/VerticalBox` → `ScrollUpButton/ScrollUpText`, `ScrollBar [Slider]`, `ScrollDownButton/ScrollDownText`; `FooterOverlay` → `BackButton`, `BackGuideGlyph`), `WB_Common_Frame`. All nodes referenced by `CreditsScene.swift` exist.
- `WB_Common_SkipButton.json`: root `RootSize` → `SkipButton [Button]` → `LabelText`; `CreditsScene.swift:343-352` adds the component, finds `SkipButton`, sets label from `UI/SYS_05BTN_EVT_000` (text present in `UI.json`). `WBView.swift` scoped `setLoc`/`find` (`:1583-1601`) resolves it.
- `DA_StaffRoll.json` / `DT_StaffRoll*.json`: all valid JSON; 19 rows in `DA_StaffRoll`, 5 `CenterOverrides`; single image override is `AA_logo` with `ImageSize 543.33×160` — matches the C++ hardcoded `AA_logo` (`DGMenus.cpp:382`) and `CreditsScene.swift:69` `strv(o["Image"]) ?? "AA_logo"`.
- Staff roll skip/scroll: `CreditsScene.swift` `open` :337-355 wires skip + `BackButton`/Up/Down/slider; `tick` :472-509 matches `DGMenus.cpp:412-425` (`A = clamp(Age/max(1, Dur-Hold))`, `bDone` when `Age > Dur`, silent `OnBack` after done).

### 2.7 Concrete bugs fixed (summary)

| # | Bug | File:line (after) | Fix |
|---|---|---|---|
| 1 | `DG_SCREEN=credits` missing | `Flow.swift:239-241` | Add debug case delegating to `titleCreditsPressed()` |
| 2 | `PlayStaffRoll` used non-original `"Roll"` key + positional fallbacks for `FadeSeconds`/`Wait` | `EventScene.swift:523-525` | Match `DGScript.cpp:964-966`: `Data`, named-only `FadeSeconds`/`Wait` |
| 3 | `AchieveEnding` called `save_run()` (run snapshot + `bStarted=true` + g06 toast) instead of progress-only save | `EventScene.swift:764-771` | Call `progressionAchieveEnding(n)` (bits + unique + challenge unlock + `sync_progress` + `progress_save`) |
| 4 | `EndingDirector.showEnding` built new overlay before dropping the old one (guard failure left stale overlay) | `EndingScene.swift:334-340` | `cancelCurrent()` before layout guard, matching `DGScript.cpp:919` |
| 5 | `EndingDirector.tick` cleared `overlay` unconditionally; synchronous hide-completion → re-entrant `showEnding` could be nil-ed | `EndingScene.swift:447-453` | `if overlay === ov && ov.finished { overlay = nil }` |

---

## 3. Static verification (Windows only)

No Swift compiler is available on this host; the checks below are lexical/data/static-wiring checks only. Commands run from `C:\agent-kit` with Python 3.

| Command | Result |
|---|---|
| `python -X utf8 _h11_static_check.py` | exit 0 — `ALL H11 STATIC CHECKS PASSED` |
| `python -X utf8 _g05_static_check.py` | exit 0 — `ALL CHECKS PASSED` |
| `python -X utf8 _g05_verify2.py` | exit 0 — catalog 11 entries match script rows/text/DA data; manifest expected 21, missing on full host 0, workspace present 9/21 |

`_h11_static_check.py` covers:
1. Swift lexical delimiter scan of all **49** `Sources/*.swift` files (comment/string/interpolation aware) — all delimiters balanced (`Flow.swift` 1624 lines, `EventScene.swift` 922, `EndingScene.swift` 467, `CreditsScene.swift` 510).
2. 20 integration-wiring assertions with `file:line` output (all `[OK]`, listed in §2).
3. 8 H11 edit assertions (`Flow.swift:239`, `EventScene.swift:523/524/525/769`, `EndingScene.swift:334/452`, and `AchieveEnding` block contains no `save_run()`).
4. Script/data invariants: `CS_EVENT_END02_00:84` → `DA_StaffRoll_END020`, `FadeSeconds: 1.0`; `CS_EVENT_END10_00:42` → `DA_StaffRoll_Ending`, no named args; `CS_Battle_GameOver` 7 rows starting `AchieveEnding(1)`/`ShowEnding(T_ENDING_000)`; `DA_StaffRoll` image override `AA_logo 543.33×160`; text keys `SYS_05BTN_EVT_000` / `SYS_05BTN_TTL_061` present.
5. Diff vs `native/Sources` baseline: modified files = `Flow.swift`, `EventScene.swift`, `EndingScene.swift` only (`CreditsScene.swift` identical); full unified diff printed in §1.

**PENDING MAC:** `xcrun swiftc -parse Sources/*.swift` (type-check/parse), Xcode simulator build, runtime logs/screenshots, and device run were **not** run (impossible on Windows).

---

## 4. Mac wave-4 verification steps (PENDING MAC)

Run on the Mac full host workspace (main `ccb606a` + these 3 file edits applied). Use a clean install or reset progress (`DG_RESET_PROGRESS=1` once, or delete the app) before the persistence run.

### 4.1 `DG_SCREEN=ending` (script path, tap mode)

1. Build/run simulator with `DG_SCREEN=ending` (optionally `DG_TRACE=1` for `traceEnabled` logs).
2. Expect: title builds underneath → `CS_Battle_GameOver` runs → row 0 `AchieveEnding` logs `EventScene: AchieveEnding 1 endings=2 run=2` (with `DG_TRACE=1` also `EventScene: ShowEnding via EndingDirector id=1 asset=T_ENDING_000 full=false`) → row 1 `ShowEnding` builds `WB_Ending` with `T_ENDING_000` (if texture present; otherwise brush left authored — PENDING ASSET) and logs `Ending: show id=1 full=false image=T_ENDING_000`.
3. Overlay fade-in (~0.3 s) with voice key `END_000_VOICE` (played if voice asset exists). First tap before 1 s must not advance (`EndingOverlay` >1 s rule, `DGScript.cpp:923`).
4. Tap after 1 s → script continues: `FadeIn 0.5`, `SetBGMVolume [0.3,0.3]`, `Wait 2.0`, `WaitNext`, `HideEnding` (`FadeSeconds 0.3`, `KeepBackSeconds 0.2`). Expect overlay text/picture fade and black keep-back before drop.
5. At `WaitNext`: tap again; expect `HideEnding` then `afterEventScript` returns to title; logs `StageVC: onEventFinished debug:ending endings=[1] retryFrom=0` and `StageVC: debug event debug:ending finished, returning to title`.
6. Repeat with `DG_SCREEN=ending DG_EVENT_AUTO=1` (and/or `DG_AUTO=1`): expect auto progression: first Next auto after >1 s, `WaitNext` auto after 0.12 s, ending returns to title with **no taps**. Confirm no `save_run` toast appears and `dg.progress.v12` gained ending `1` without a `run` snapshot from a title debug launch.

### 4.2 `DG_SCREEN=credits` (new hook) and title `Button_Credits`

1. Run simulator with `DG_SCREEN=credits`: expect title builds then `WB_Credits` opens over it; logs `FE: Button_Credits -> WB_Credits (DA_StaffRoll credits via CreditsController)` and `Credits: open DA_StaffRoll staffRoll=false area=<W>x<H> rollH=<H> rows=19`; clip scrolls automatically after ~1.5 s (`DA_StaffRoll`, 19 rows, `ScrollSpeed 245`).
2. Verify `ScrollUpButton`/`ScrollDownButton` jump ∓200 px, slider drag scrubs the clip, `BackButton` click tears down overlay and returns to title (title controls usable).
3. Manual path: launch without `DG_SCREEN`, tap title `Button_Credits`: same overlay/log as step 1; `BackButton` returns to title.
4. Run the same from a game-screen `clearStage()` transition or after `DG_SCREEN=credits` then title action: confirm `clearStage()` (`Flow.swift:388-389`) cancels credits/ending overlay and no leaked view remains.
5. G06 sanity: `DG_SCREEN=challenge`, `DG_SCREEN=settings DG_STEP=6` etc. still work (untouched `g06DebugHold`/`g06DebugScreen`).

### 4.3 Staff roll script path (event ending)

1. Open any event script reaching `PlayStaffRoll` (e.g. `DG_EVENT=CS_EVENT_END10_00` or end-10 route / `DG_SCREEN=event DG_EVENT=CS_EVENT_END02_00`): expect `DA_StaffRoll_Ending` / `DA_StaffRoll_END020` staff roll via `CreditsController.presentStaffRoll`; `FadeSeconds` named arg honored for END02 (1.0 s), skip component present with label `UI/SYS_05BTN_EVT_000`; auto-finishes after duration; skip click finishes and resumes script (`staffRollDone` callback).
2. Confirm `resetPresentation` cancels the staff roll when the EventScene is cancelled mid-roll.

### 4.4 Relaunch persistence

1. After achieving ending 1 (either §4.1 or a real game over to ending), inspect `UserDefaults`/logs for `dg.progress.v12` containing `endings: [1]` and `dg.endings.viewed.v12` containing `1`.
2. Kill and relaunch: `progress_load()` loads `dg.progress.v12`; confirm `progressionHasEnding(1) == true`, `progressionUnlockedEndings()` contains `1`, and new game (`native_new_game`) / new challenge (`native_new_challenge`) / `load_run` reapply `G.endings` bit 1.
3. Check `n >= 10` ending (e.g. ending 10/11 via debug script or direct `progressionAchieveEnding(10)`) sets `challengeUnlocked = true` and persists.
4. Negative controls: `DG_NOPERSIST=1` → progress and gallery not written; `DG_RESET_PROGRESS=1` → `progress_clear` + `EndingGalleryStore.clear()` empties both.

### 4.5 Compile/resource

- `xcrun swiftc -parse Sources/*.swift` — must be clean.
- Simulator build (`sh build.sh simulator` or host Xcode flow) and confirm no missing symbol for `progressionAchieveEnding`/`cmd.s(0, "Data")`.
- On the full host, check `Resources/img` for `t_ending_000.png` … `t_ending_100.png`, `aa_logo.png`, fonts, `END_*_VOICE` voice + ending BGM/SE, and `WB_Ending_Kari` usage (see §5).

---

## 5. Residual gaps / disclosures (honest, PENDING)

- **PENDING MAC:** compile, simulator, device, logs/screenshots for §4 are not run and not claimed. All H11 results are static (delimiter/data/wiring audit).
- **PENDING ASSET (minimal workspace / full host):**
  - `WB_Ending_Kari` is shipped but **unused** by the port: the ending overlay uses `WB_Ending` + `WB_Common_Frame` per the C++ `ShowEnding` path (`DGScript.cpp:916-926`); keep as documented unused layout unless a parity review later shows Kari is required.
  - Minimal workspace has only 9/21 manifest assets (`_g05_verify2.py`: `expected=21 missing_on_full_host=[] workspace present 9/21`); ending images (`T_ENDING_000`…), `AA_logo` PNG, `Font_Main`/`Font_Heading` TTF/OTF, `END_*_VOICE` voice files, ending BGM/SE, and video media were not readable here. `applyEndingImage` (`EndingScene.swift:455`) leaves the authored brush untouched when a texture is missing, so endings still render text/layout on a missing asset; runtime visual parity is only confirmable on the full host.
- **Staff roll layout:** `DG_StaffRoll` WB is not exported in the shipped data; port renders the real `WB_Credits` tree + `WB_Common_SkipButton` component (class `WB_Common_SkipButton_C` in data). Text/layout/scroll/skip formulas match `DGMenus.cpp:357-425` per static audit, but visual parity is simulator-only.
- **Endings 2–11:** catalog specs + `EndingCatalog` are in place, but whether each event script actually reaches its `ShowEnding` row is hook-only / depends on G04 event-script execution on the Mac simulator; H11 verified only that the shipped scripts contain the rows and the catalog matches them (`_g05_verify2.py`). Ending 1 (`CS_Battle_GameOver`) is the fully wired debug path.
- **Gallery viewed state:** `dg.endings.viewed.v12` is a port-only UserDefaults key (no original save field); it honours `DG_NOPERSIST`/`DG_RESET_PROGRESS` and is cleared with progress.
- **H11 accounting:** H11 is a follow-up, not a v1.2 G package; do **not** add it to `task4 X/20` or the F ledger.
- **Read-only files:** `FrontEnd.swift`, `MatchUI.swift`, `Rules.swift`, `Progression.swift` were audited; no patches are requested or required. (If a future change wants `viewedIDs` to be NSNumber-safe for plist round-trips, that would be an optional follow-up in `EndingScene.swift`, not a blocker.)
- **No repo/progress mutations:** no `.agent/*`, `task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`, GitHub, or secret operations were performed.

---

## 6. Modified files

- `Sources/Flow.swift` (+3 lines at 239-241)
- `Sources/EventScene.swift` (`showStaffRoll` :521-525; `AchieveEnding` :764-771)
- `Sources/EndingScene.swift` (`showEnding` :334-340; `tick` :447-453)
- Reports/helpers added in workspace root: `H11_G05_INTEGRATION_DEBUG.md`, `_h11_static_check.py`
