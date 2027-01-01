# H09 — G13 Match HUD Integration Audit (follow-up)

- **Unit:** H09 (follow-up audit; NOT a G package, NOT part of the v1.2 20-unit / F ledger; do not count in task4 X/20)
- **Owner:** agent-9 (G13 owner)
- **Canonical base:** main `ccb606a` refreshed workspace (`C:\agent-kit\Sources\`); `native\Sources\` is the pre-edit snapshot (CRLF copy, not modified)
- **Date:** 2026-12-26
- **Verification host:** Windows RDP — no Xcode, `xcrun`, Swift toolchain, iOS simulator, or device. **All compile / simulator / device / screenshot checks are PENDING MAC.** Static evidence only below. All line numbers below refer to the current post-fix `Sources/` tree unless explicitly marked pre-edit.

---

## 1. Result summary

Audited the refreshed `Sources/MatchUI.swift` HUD widget build/update paths against the G13 targets, reference `DGMatch.cpp` / `DGMatchUI.cpp` / `DGMenus.cpp`, and the WB widget JSON. Found **2 concrete HUD regressions**, both in `Sources/MatchUI.swift`, and fixed them with minimal edits:

| # | File:line | Bug | Fix |
|---|---|---|---|
| 1 | `Sources/MatchUI.swift:1041-1042` (`startBottles`) | `bannerShown` was a persistent property set `true` once at `presentBottleTray` (`:1068`) and never cleared. After turn 1 (and after a Femme's Deception rule change), `presentBottleTray` (`:1067-1071`) skipped `slideRound(true)` / `slideRule(true)`. Since `bottleLockIn` slides both banners out (`:1278-1280`), the `RoundTurnCount` and `CurrentFamRule` banners never returned on later turns / after FamRule. | Reset `bannerShown = false` at the start of each `startBottles()` (per-turn `Bottles()`), matching reference local `bool bBanner = false` (`DGMatch.cpp:200`, banner slide-in at `:208`, slide-out at `:228`). |
| 2 | `Sources/MatchUI.swift:640` (`slideRound(true)`) | `AudioEngine.shared.playSE("RoundStart", ui: true)` played without the matching HUD log line, although every other HUD SE has one and G13 documents `Match: SE RoundStart`. Reference `UDGRound::Slide(true)` (`DGMatchUI.cpp:368`) plays `In`, then `SE("RoundStart")`. | Added `dgLog("Match: SE RoundStart\n")` immediately after the `playSE` call (keeps `SE` before `Play("In")` call order as in reference). |

Exact edits (only these 3 added lines in the entire source tree; `Sources/` vs `native/Sources/` normalized diff has exactly these 2 hunks):

```diff
--- native/Sources/MatchUI.swift (pre-edit, CRLF-normalized)
+++ Sources/MatchUI.swift
@@ -638,4 +638,5 @@
             // DGMatchUI.cpp:368 UDGRound::Slide(true)
             AudioEngine.shared.playSE("RoundStart", ui: true)
+            dgLog("Match: SE RoundStart\n")
             h.play("In", scope: v) { [weak self] in self?.roundWait = 0.2 }
         } else if roundIn {
@@ -1038,4 +1039,6 @@
         phase = .bottles
         bTwo = false; bBell = false; halve = 0
+        // DGMatch.cpp:200 bBanner is local to Bottles(): the round/rule banners slide in once per turn.
+        bannerShown = false
         drinkYou = [-1, -1]; drinkHer = [-1, -1]
         bottleBusy = false
```

No changes were needed in read-only files (`MatchCards.swift`, `MatchWorld.swift`, `Rules.swift`, `Flow.swift`, `WBView.swift`); no read-only patches are proposed. Out-of-scope regions (round-end / game-over / menu flow, owned by agent-3/H03) were reviewed only, not edited. No task-progress files were touched.

---

## 2. HUD widget matrix (current post-fix line numbers)

Widget tree built in `MatchUI.buildScene` (`Sources/MatchUI.swift:318-371`): `WB_MainGame` becomes `hud` (`:338-343`), `wireHud(h)` (`:344`, defined `:390-424`); `filmLayer` is inserted below the HUD (`:357-365`), `fadeLayer` added above (`:366-370`). `MatchHandController.host = h` (`:345-352`), so hand/card scopes are HUD-owned children of the same `WBTreeView`.

| Widget | Node / binding (WB JSON + Swift) | Update sites (`Sources/MatchUI.swift`) | Status |
|---|---|---|---|
| **HUD root `WB_MainGame`** | `WB_MainGame.json` tree children: `WB_Coin`, `WB_Common_OperateGuide`, `RoundTurnCount`, `CurrentFamRule`, `GameMenuOpenButton`, `SelectGlassGuide`, `StatusCheckButton`; `wireHud` binds handlers and tick hooks | `buildScene:318-371`; `wireHud:390-424`; `setHud:575-583`; tick hooks added once (`famOverlayTick` `:395-398`; `roundTick`+`coinTick` `:399-405`); `cancelAll` unpause `:267-268` | Verified static; PENDING MAC |
| **Game menu button** | Instance `GameMenuOpenButton` (`WB_GameMenu_OpenButton`), expanded by `WBStore.expand` (`WB.swift:127-159`) to root renamed `GameMenuOpenButton` + child `OpenButton` (`Button`). `wireHud:391` `onClick("GameMenuOpenButton")` → `menuPressed` (`:754-757`) → `gameMenuOpen` (`:764-890`). `WBView.button(named:)` (`WBView.swift:1259-1266`) resolves the descendant `OpenButton`; `onClick` at `WBView.swift:1277-1278` | `setHud:579` `show("GameMenuOpenButton", b, 4)` (shown only while HUD normal); `startDrawPhase:2686` `setVis(hc.scope,"GameMenuOpenButton",3)`; `loadingPausePresent:3267` same; `cardCommit:1584` `hud?.show("GameMenuOpenButton", true)`; `gameMenuOpen` menu overlay `:783-794` | Verified static; PENDING MAC |
| **Status check button** | `StatusCheckButton` (`WB_MainGame_StatusCheckButton`: root contains `OpenButton | Button`), `wireHud:392` `onClick("StatusCheckButton")` → `statusPressed` (`:759-761`, log only). Component has descendant `OpenButton`, so binding resolves | `wireHud:394` hidden; `setHud:581` always `show(..., false)`; hand scopes explicitly show their own button (`:2684`, `:3265`) | Verified static; PENDING MAC |
| **Select-glass guide** | `SelectGlassGuide` (`WB_MainGame_SelectGlassGuide`), `wireHud:393` `show("SelectGlassGuide", false)` | Shown/hidden only by `pickGlass` (`:3358-3360` set vis 3 + guide text; `:3428-3430` `Out` then hide); Flow/EventScene own separate copies (`Flow.swift:1125-1173`). No overlap with bottle HUD updates | Verified static (disclosed `DG_Pick` widget absent, custom `pickOverlay` stand-in `:105-113`); PENDING MAC |
| **Round / turn banner** | `RoundTurnCount` (`WB_MainGame_RountTurnCount`): nodes `TextBlock_Level`, `TextBlock_Round`, `TextBlock_Turn`, `TextBlock_Turn_Count`, `HelpButton`; `HelpButton` → `famTutorialPressed(kind: 2)` (`wireHud:407-409`; page map `:3087` → `HELP_000`) | `updateRoundTexts:616-627` (level `SYS_05BTN_TURN_000`, round `SYS_05BTN_TURN_010`, turn count; in-viewport vs scope fallback); `hudNumbers:588-590` selects `roundIn ? roundShown : roundTurn`; `slideRound:630-649` (`roundIn`, stop `Out`, vis 4, `roundShown` clamp, `Play("In")`, `roundWait=.2`, SE `RoundStart` + log `:639-640`); `roundTick:652-663` (after `.2`: `roundShown = roundTurn`, texts, `RoundUp`, SE `RoundCountUp` + log `:660-661`); hide `setHud:577`; slide-in trigger `presentBottleTray:1067-1070`, slide-out `bottleLockIn:1279` | **Fixed:** per-turn banner reset `startBottles:1041-1042`; **Fixed:** RoundStart log `:640`. Layout/text/timing verified static; PENDING MAC |
| **Fam rule banner** | `CurrentFamRule` (`WB_MainGame_CurrentFamRule`): `TextBlock_SkillName`, `TextBlock_SkillName2`, `Overlay_Name2`, `ImageBar`, `ImageBar2`, `WB_Guide_Button`, `HelpButton_ActiveFamTrick2`; guides wired `wireHud:420-423` → `famRuleGuidePressed(idx:0/1)` (`:3062-3070+`), which opens `WB_MainGame_FamTrickHelpDialog` + SE `OpenInfoPanel` log `:3066-3067` | `hudNumbers:591-612` (`ruleHasAny`, empty rule hides vis 1 + `ruleIn=false`; skill names; `Overlay_Name2` vis 4 only when second name non-empty; tint `(0.92,0,0.31,1)` on both `ImageBar`s); `slideRule:666-682` (`!ruleHasAny` guard; In/Out; collapse to vis 1 on Out finish); hide `setHud:578`; slide-in `presentBottleTray:1070`; slide-out `bottleLockIn:1280`, `drinkPickedDone:1840`; re-show during drink `startDrinkPhase:1735` when `G.cooloff_uses < 3` | **Fixed:** per-turn / post-FamRule banner reset via `startBottles:1041-1042`. Text/tint/visibility verified static; PENDING MAC |
| **Coin widget** | `WB_Coin` (`WB_Coin.json`): `Money_text`, `Money_text_ChangeValue`, `Overlay_0`, `HelpButton`; `wireHud:411-418` sets `pose("In",10)`, hides `Overlay_0` (vis 1), initializes `coinValue = coinGoal = G.coins`, `Money_text`, `HelpButton` → `famTutorialPressed(kind: 3)` (`HELP_030`) | `setCoin:712-733` (delta, `Money_text`, change text, `Overlay_0` vis 3, `ShowChangeValue`); `coinSlide:685-709` (In/Out, reverse exit, deferred collapse when value != goal); `coinTick:736-750` (ticks every `.02`, `Update`, triggers reverse out on goal); `hudNumbers:613`; hide `setHud:580`; enters at `startBottles:1051`; exits at `bottleLockIn:1278`; re-enter on LoadingPause close `bottleHandCheck:1181` / `famRuleHandCheck:3303`; tax `cardCommit:1574-1582`; FamRule `famRuleStart:2861`, `famRuleFinish:3053`; result tick `showDrinkResult:2064`; drink finish `finishDrinkAfterResult` chain | Verified static (matches `DGMatchUI.cpp:353-371`, `DGMenus.cpp:435-455`); PENDING MAC |
| **Challenge bonus panel** | `WB_MainGame_DrinkDeckBonus.json`: root `CanvasPanel_54`, `Text_Heading`, `TextBlock_Basic`, `TextBlock_Special`, `TextBlock_SameAlcohol`, `TextBlock_CoinBonus`, `HelpButton`; SE `OpenInfoPanel` log `:1103-1104`; SE `ChallengeBonus` + log only when `maxsame >= 3` (`:1105`, `:1111`); `HelpButton` → `famTutorialPressed(kind: 0)` → `HELP_010` (`:1112`, page map `:3087`) | `makeBonusPanel:1094-1115` (replaces old scope, `addComponent`, `FadeIn`, texts: Basic `SYS_05BTN_ING_011 : base`, Special `SYS_05BTN_ING_013 : special*5`, Same `SYS_05BTN_ING_012 : × 2 / × 1.5 / 0`, CoinBonus `+ G.last_coin`); `fadeBonusPanel:1118-1126` (`FadeOut` then `removeScope`); `dropBonusPanel:1128-1132`; built in `presentBottleTray:1072` and `redrawBottleTray:1233`; hidden during LoadingPause `loadingPausePresent:3259` / restored `bottleHandCheck:1182` | Verified static (`×` bytes match `DGMatchUI.cpp:350`; `x 2`/`x 1.5` are ASCII `×` bytes in both); PENDING MAC |
| **HUD ready log** | `debugLogHud("ready")` (`:1337-1360`) logs `GameMenuOpenButton`, `RoundTurnCount` (+ subtx `TextBlock_Level/Round/Turn/Turn_Count`), `CurrentFamRule`, `WB_Coin`, and `bonusPanel` (+ `TextBlock_Basic/Special/SameAlcohol/CoinBonus/Text_Heading`) with frame/hidden/vis/text | Scheduled in `presentBottleTray:1075` (`after(0.6)`, not shortened by `dgFast`); all listed node names exist in the WB JSON | Verified static; PENDING MAC (log strings in runtime log checklist §6) |

Reference parity checks done on the HUD-only paths:

- `setHud` (`:575-583`) matches `UDGDirector::Hud` (`DGMatch.cpp:52-57`): hides `RoundTurnCount`, `CurrentFamRule`, `WB_Coin`, `StatusCheckButton`; shows `GameMenuOpenButton` with `b` (vis 4 = `SelfHitTestInvisible`); calls `hudNumbers()` only when `b`.
- `hudNumbers` (`:586-614`) matches `UDGDirector::HudNumbers` (`DGMatch.cpp:58-64`): `RoundTurnCount::Set(G.level,G.round,G.turn)` (shown while banner in, else current turn), `CurrentFamRule::Set(RuleName(0), RuleName(1))`, `WB_Coin::Set(G.coins, true)`.
- `slideRound` (`:630-649`) + `roundTick` (`:652-663`) match `UDGRound::Slide`/`Tick1` (`DGMatchUI.cpp:366-371`).
- `slideRule` (`:666-682`) + `hudNumbers` rule block match `UDGRule::Set`/`Slide` (`DGMatchUI.cpp:355-365`).
- `coinSlide`/`setCoin`/`coinTick` match `UDGCoin` (`DGMatchUI.cpp:353-371`, `DGMenus.cpp:435-455`), including deferred reverse-out when `coinValue != coinGoal` and `coinEndAfter`.
- Bonus texts/logs match `DGMatchUI.cpp:345,350-351`.
- WB node names checked programmatically: all present (see §4).

Hand / card HUD-owned interactions (read-only `MatchCards.swift`, no edits):

- `presentCardsHand` (`MatchUI.swift:1419-1440`) calls `setHud(false)` (`:1430`), opens hand via `handCtl.present` (`MatchCards.swift` card panel with its embedded `CurrentFamRule`), schedules `handCtl.showRules` after `.4 s` (`:1436-1439`).
- Embedded hand `CurrentFamRule` in `MatchCards.swift:620-640` (`showRules`) is separate from the HUD `WB_MainGame/CurrentFamRule` controlled by `setHud`/`hudNumbers`/`slideRule`; both use the same names/tint/vis semantics (`MatchCards.swift:163,177,624-637`). No conflict found: hand scope is a dynamic child added by `MatchHandController` (`host` = `hud`), HUD rule hidden by `setHud(false)` while hand is open.
- Card use/tax/cancel/draw transitions: `useCardCommence:1496` `setHud(false)`; tax `cardCommit:1574-1582` `setHud(true)`+`coinSlide(true)`+`hudNumbers()`+delayed `coinSlide(false)`; `cardUseFinished:1680`, `cancelCardUse:1694`, `cardsCancelled:1710`, `finishCards:1720`, `startDrinkPhase:1734` all restore `setHud(true)`; `startDrawPhase:2677` `setHud(false)` and hand-scope button vis adjustments (`:2684-2686`); `drawFinish:2837` `setHud(true)` then `end_turn()` + `hudNumbers()` → `famRuleStart` or `startBottles`; `showDrinkResult:1988` `setHud(false)` and `hudNumbers()` at `:2064`; `matchEnd:2159` `setHud(false)`.

---

## 3. Debug seeds verification

`dgDebugSeedsPending` is initialized `true` in `Flow.swift:15` and consumed once in `MatchUI.setupRound` (`MatchUI.swift:465-487`). Seed applications found across the sources:

| Seed | Application site (`Sources/MatchUI.swift` unless noted) | What it drives / verification |
|---|---|---|
| `DG_LEVEL` | `setupRound:467-472` (when `dgDebugSeedsPending`): sets `G.level = clamp(1..MAX_PLEVEL)`, `G.round = 1`, `G.level_wins = 0`, clears level flags; also `Flow.swift:211` when `DG_SCREEN` debug scene is used | Displayed HUD `RoundTurnCount/TextBlock_Level` via `updateRoundTexts` (`:619`, `:623`) after `hudNumbers`; game menu level text; log `Match: debug level=` (`:471`) and setup log (`:507`). Verified static. |
| `DG_LIVES` | `setupRound:484` | Not a directly bound HUD text; drives game-over branch `matchEnd:2193` (`G.lives <= 0`), logged in setup (`:507`); shown in pause menu `LPValueText` (`:822`). Verified static. |
| `DG_COINS` | `setupRound:485`; also `debugEnterCards:1446` (cards path override, after `setupRound`) | `WB_Coin` `Money_text` via `hudNumbers`→`setCoin` (`:613`, `:712-733`), bonuses/discard/card tax logic; logged in setup (`:507`), bonus, etc. Verified static. |
| `DG_DEAL` | `setupRound:500-505` (skipped when `DG_MATCHPHASE == "cards"`); `debugEnterCards:1448-1453` (cards path) | Fills `G.hand_n`/hand via `add_card` before `presentCardsHand`; affects hand cards/card VM, not HUD text; log `Match: debug deal [...]` (`:504`, `:1452`). Verified static. |
| `DG_ALC` | **Only** `debugEnterCards:1445` (`G.p_alc = v`), reachable via `DG_MATCHPHASE=cards` | Sets player alcohol used in cards path/logs (`presentCardsHand` log `:1435` has `p_alc=`); **not applied on the non-cards path** (disclosed below). Verified static. |
| `DG_GAUGE` | `setupRound:506` (`G.gauge = max(G.gauge, v)`), log `Match: debug gauge=` | Logic/resource value used by rule suggestion / `result()` / turn-end logs (`Match: turn ... gauge=...` `:2139`), not a HUD text widget; no HUD binding overwritten. Verified static. |
| `DG_MATCHPHASE=cards` | `beginMatch:529-537`: hides fade layer, sets `phase = .cards`, after 0.3 s calls `debugEnterCards:1442-1469`; returns before normal fade/bottles (`:537`) | Cards path skips `startBottles`/`presentBottleTray`/bonus/HUD ready log; applies `DG_ALC`/`DG_COINS`/`DG_DEAL`, calls `presentCardsHand` (`setHud(false)`), schedules hand ready log `handCtl?.debugLog("ready")` (`:1455`), optional `DG_FOCUS`/`DG_TAP`. `famRule` phase also supported (`:534`). Verified static. |

`DG_GAUGE` is intentionally not a displayed HUD number in the reference HUD either (HUD shows level/round/turn, rule names, coins, bonus; gauge appears in rule/turn logs). Disclosed so the Mac checklist does not expect a HUD text change from `DG_GAUGE` alone.

---

## 4. Integration / regression audit

### G06 hooks (`g06*`, trick list, first-help tutorial)

- **`gameMenuOpenTrickList`** (`:968-987`): guarded by `gameMenuTree != nil`, `trickListCtl == nil`, `!menuClosing`; opens `G06TrickListController(screenName: "WB_TrickList")` as a subview above the paused `WB_GameMenu` without unpausing (`menuPaused` stays true, HUD stays frozen); stores `trickListCtl`, sets `onBackSwipe`, `onClose` clears controller, refreshes `TrickNewBadge`, restores focus to `TrickListButton`, logs open/closed.
- **`trickListDismiss`** (`:990-995`): nulls `onClose` before `c.close()` so teardown does not fire stale focus/badge restore; called by `teardownGameMenu:999` and `cancelAll:252`.
- **`teardownGameMenu`** (`:997-1033`): dismisses confirm dialog, dismisses trick list, stops menu animations (`In/Out/Exit`), removes menu view, clears state, unpauses audio, and if `platformSuspended` holds `pausedActions` until `dgPlatformResume:281-303` (which re-asserts menu pause if `menuPaused` at `:285-292`); otherwise restores `hud?.tickPaused = false`, `hud?.isUserInteractionEnabled = true`, world/bar unpaused (`:1022-1026`) and resumes queued actions in order (`:1027-1029`). Verified static.
- **`firstHelpCtl`** (`:195`): shown only from `maybeShowFirstHelp` (`:1081-1092`), scheduled once per tray at `presentBottleTray:1077` (0.55 s; `dgFast` 0.2 s). Gate `:1082-1084`: `!cancelled`, `showTutorialOnStart`, `!dgFast`, `!dgProgress.firstHelp`, `phase == .bottles`, `choiceCtl != nil`, `!menuPaused`, `trickListCtl == nil`, `firstHelpCtl == nil`, `famHelpScope == nil`, `famTutorialScope == nil`, `!loadingPauseOpen`, `!ended`. On show: sets `dgProgress.firstHelp = true`, `progress_save()`, creates `g06ShowTutorial` HELP_000, clears `firstHelpCtl` in `onDone`, logs `shown=`/`closed`. `cancelAll:255` closes it with `closeNow()`. It is added as its own subview on `MatchUI` (`TipsUI.swift:54-62`), so it sits above the HUD and does not mutate any HUD node/visibility. Verified static.
- **`g06OwnsRuntime`** (`:196`): set `true` in `beginMatch:513-518`, `g06ActiveSaveToast` closure shows `G06AutoSaveToastController`; cleared in `cancelAll:256-261` (`g06OwnsRuntime`, `g06RunInProgress`, `g06ActiveSaveToast = nil`, `g06AutoSaveToastDismiss()`). `cancelAll:241-269` also closes `firstHelpCtl`, trick list, confirm/menu, clears paused actions and HUD frozen state. Verified static.
- **Non-blocking G06 observation (not edited — outside HUD edit scope):** `maybeShowFirstHelp` is one-shot per tray; if `gameMenuOpen` is opened within that ~0.55 s window, the guard returns without setting `firstHelp` and the check is not rescheduled for that tray. This does not affect HUD widgets/z-order; note for a future G06 follow-up only.

### G05 game-over ending fallback (`matchEnd`, read-only ownership H03 — audited, not edited)

- `matchEnd` (`:2151-2289`) sets `ended = true`, `phase = .over`, clears `G.gauge`, and calls `setHud(false)` at `:2159` (hides HUD widgets; leaves no HUD widget shown). It does not add HUD widgets or change HUD z-order.
- Case 2 with `G.lives <= 0` (`:2193-2244`):
  - Script path (`postMatchEvent != nil`): `postMatchThen(["CS_EVENT_020_00","CS_Battle_GameOver"])` runs script rows via G04/EventScene → `ShowingEnding`/`EndingDirector` → `finishGameOverState()` + `showGrowth()`. `finishGameOverState` (`:2215-2223`) records `AchieveEnding(1)` fallback only if script did not (`((G.endings >> 1) & 1) == 0 || !dgProgress.endings.contains(1)`).
  - Fallback (`postMatchEvent == nil`, `:2232-2244`): plays equivalent audio rows (`musicLevel(0,.3)`, `me004`, `Playerlimit`, `bgm200`, `musicLevel(1,.5)`), runs `finishGameOverState()`, then `EndingDirector.shared.presentGameOverEnding(onDone: showGrowth)` (`EndingScene.swift:417`); if the director cannot present it, calls `showGrowth()` directly (`:2241-2243`) without leaving an overlay behind (only the returned `true` path owns the EndingOverlay).
- Growth (`:2364-2397`) adds `WB_GameOver` via `hud?.addComponent` (`:2382`) on the existing HUD tree; `growthCleanup:2353-2361` removes scopes. Since HUD widgets were hidden by `setHud(false)`, growth does not conflict with HUD visibility/z-order (WB_GameOver is a later dynamic child above the hidden HUD widgets).
- Win/lose/draw branches (`:2162-2288`) likewise remain on the same `setHud(false)` state and hand off via callbacks (`onNextLevel`, `onExitToTitle`, `onRematch`); no branch re-shows HUD or leaves a hidden HUD widget required on screen.
- Audit status: verified statically; runtime ending/Growth handoff is **PENDING MAC** (and owned by H03).

### Game menu pause / HUD hide-restore / `GameMenuOpenButton`

- `gameMenuOpen` (`:764-890`): guard `:765-766` rejects while already paused/open/over; on open sets `menuPaused = true`, `hud?.tickPaused = true`, `hud?.isUserInteractionEnabled = false`, `world?.paused = true`, `bar?.dgPaused = true`, `bar?.isPaused = true` (`:783-789`), pauses game audio (`:791`), adds `WB_GameMenu` above HUD (`:793-794`), plays `In` (`:889`).
- `gameMenuClose` (`:938-948`): `Out` animation callback → `teardownGameMenu(resumeActions: true)` (`:945-947`). `gameMenuLeave` (`:951-964`): stops BGM, `Exit` animation → `teardownGameMenu(resumeActions: false)` then Flow transition.
- HUD unpause/restore: `teardownGameMenu:1022-1029` restores `tickPaused` / `isUserInteractionEnabled` / world/bar and executes paused actions in FIFO order; platform suspends while menu open re-freeze via `dgPlatformResume:285-292`. `cancelAll:262-268` also resets pause flags if view is torn down.
- `GameMenuOpenButton` handler resolution: verified statically via `WB_MainGame.json` (`GameMenuOpenButton` instance of `WB_GameMenu_OpenButton`) + `WB.swift:127-159` component expansion (root renamed to `GameMenuOpenButton`, child `OpenButton | Button`) + `WBView.swift:1259-1266` descendant search used by `button(named:)`/`onClick`. Static resolution proven; tap behavior **PENDING MAC**.
- HUD hide/restore paths audited:
  - Cards: `presentCardsHand:1430` / `useCardCommence:1496` hide (`setHud(false)`), `cardUseFinished:1680` / `cancelCardUse:1694` / `cardsCancelled:1710` / `finishCards:1720` restore.
  - Draw: `startDrawPhase:2677` hides HUD (and sets hand scope `StatusCheckButton` 1, `GameMenuOpenButton` 3 at `:2684-2686`); `drawFinish:2837` restores HUD before `end_turn`/`hudNumbers`.
  - LoadingPause: `loadingPausePresent:3254-3282` hides extra overlays (`extraHidden` vis 1 at `:3258`), hides bonus panel `:3259`, `setHud(false)` `:3260`, opens read-only hand with its own `StatusCheckButton`/`GameMenuOpenButton` (`:3264-3268`), adds `WB_MainGame_StatusCheck` scope with `BackButton` → `loadingPauseClose`. Restore callbacks: `bottleHandCheck:1178-1188` (`setHud(true)`, `coinSlide(true)`, bonus vis restore, choice scope vis 0 + enabled); `famRuleHandCheck:3300-3311` (`setHud(true)`, `coinSlide(true)`, suggestion/choice vis 0 + enabled). `loadingPauseClose:3284-3296` removes status scope and restores `handCtl` handlers before invoking restore.
  - `famRuleStart:2854-2870` / `famRuleFinish:3040-3058`: `setHud(true)`, `coinSlide(true)`, then `startBottles`; overlays closed via `dropFamSuggestion`/`famChoiceCtl?.close()`/`famCloseOverlaysNow`.
  - No path found that leaves `setHud(false)` without a restore or terminal handoff (`matchEnd` is terminal/intentional).

### Z-order / duplicate overlays (audited)

- Subview order in `buildScene`: `bar` → `world` → `hud` (`:328,333,342`) → `filmLayer` inserted **below** `hud` (`:363`) → `fadeLayer` added last (`:369`). HUD dynamic components (`hand scope`, `bonusPanel`, `WB_MainGame_DrinkResult`, `WB_GameOver`, `WB_TutorialDialog`, `WB_MainGame_StatusCheck`, `WB_MainGame_DrawCard`) are added as tree children via `WBTreeView.addComponent` (`WBView.swift:1556-1559`); `bonusPanel` replaces old scope before add (`:1097-1099`), `drinkResultScope` removes previous (`:1732`), `growthCleanup` removes previous (`:2372`), `loadingPauseBackScope` removed on close (`:3291`), `drawScope` removed on finish (`:2836`).
- `WB_GameMenu`/`WB_TrickList` are subviews of `MatchUI` added after `hud`, so they overlay HUD; menu pause freezes HUD (`:783-789`, `:1022-1026`). G06 tutorial and save-toast controllers are subviews on `MatchUI` host (above HUD, independent of HUD tree), and do not alter HUD node properties.
- No duplicate/animation overwrite issues found in HUD animations (`In`/`Out`/`RoundUp`/`ShowChangeValue`/`Update`/`FadeIn`/`FadeOut`): `slideRound`/`slideRule` stop the opposite animation before playing (`:634,644,671,676`), `coinSlide` stops `In`/`ShowChangeValue` and checks current visibility (`:687-708`), `roundTick`/`coinTick` guarded by state (`roundWait >= 0`, `coinValue != coinGoal`).

### Exact patches proposed for read-only files

None. (`MatchCards.swift`, `MatchWorld.swift`, `Rules.swift`, `Flow.swift`, `WBView.swift` were read-only and require no HUD patch from this audit.)

---

## 5. Static checks performed (Windows)

Commands run in `C:\agent-kit` (PowerShell / Python 3.12):

1. **Swift lexical/delimiter check (after edits):** Python lexer over all `Sources\*.swift` (strings including multiline, escapes, interpolation, nested block comments, delimiters `()[]{}`):
   - `Swift files scanned: 49 delimiter/string/comment errors: 0`
2. **WB JSON validation:** `Resources\wb\*.json` parse:
   - `WB JSON parsed: 99 errors: 0`
3. **HUD node-name existence check:**
   - `WB_MainGame.json`: checked `RoundTurnCount`, `CurrentFamRule`, `GameMenuOpenButton`, `WB_Coin`, `SelectGlassGuide`, `StatusCheckButton` → missing `[]`
   - `WB_MainGame_RountTurnCount.json`: `TextBlock_Level`, `TextBlock_Round`, `TextBlock_Turn`, `TextBlock_Turn_Count`, `HelpButton` → missing `[]`
   - `WB_MainGame_CurrentFamRule.json`: `TextBlock_SkillName`, `TextBlock_SkillName2`, `Overlay_Name2`, `ImageBar`, `ImageBar2`, `WB_Guide_Button`, `HelpButton_ActiveFamTrick2` → missing `[]`
   - `WB_Coin.json`: `Money_text`, `Money_text_ChangeValue`, `Overlay_0`, `HelpButton` → missing `[]`
   - `WB_MainGame_DrinkDeckBonus.json`: `Text_Heading`, `TextBlock_Basic`, `TextBlock_Special`, `TextBlock_SameAlcohol`, `TextBlock_CoinBonus`, `HelpButton` → missing `[]`
   - `WB_GameMenu_OpenButton.json`: `OpenButton` child `Button` → present
4. **Baseline diff check:** normalized line-ending diff `Sources\*.swift` vs `native\Sources\*.swift`:
   - only `MatchUI.swift` differs, exactly the 2 hunks shown in §1 (3 added lines).
5. **Platform toolchain:** `Get-Command xcrun,swift,swiftc` → not available on this Windows host. Therefore:
   - `xcrun swiftc -parse Sources/*.swift` — **PENDING MAC**
   - simulator/device build (`sh build.sh simulator`, package) — **PENDING MAC**
   - runtime screenshot/log verification — **PENDING MAC**

---

## 6. Mac wave-4 screenshot / runtime checklist (all PENDING MAC)

Run on the full build host with canonical `Sources/` after applying this H09 tree. Capture `dgLog` output alongside screenshots.

### A. Canonical match gameplay (`DG_SCREEN=match` or normal flow)

- [ ] Fresh match enters bottles: HUD root present; `GameMenuOpenButton` visible top-right; `RoundTurnCount` level/round texts match run state (`SYS_05BTN_TURN_000`/`SYS_05BTN_TURN_010` localized); `CurrentFamRule` skill names + red-pink bars `(0.92,0,0.31)` when a rule is active; `WB_Coin` slides in (`In`, `Money_text` = `G.coins`, `Overlay_0` hidden).
- [ ] First bottle tray ready: `RoundTurnCount` and `CurrentFamRule` slide `In` once (vis 4); `RoundUp`/round text update; `Match: SE RoundStart` log appears once; `Match: hud ready ...` log lists all HUD nodes with expected frames/texts/no MISSING.
- [ ] Lock in right hand: bonus coins added, `coinSlide(false)`/`slideRound(false)`/`slideRule(false)` play; after a full turn transition (draw → next turn bottles) verify **turn 2+ banners slide back in** (H09 fix #1) and `Match: SE RoundStart` appears once on the new turn's first tray (not on rerolls) (fix #2).
- [ ] Reroll left hand (`bottleChange`): bonus panel drops (`LoseCoins`), new tray/panel appears, banners do NOT re-slide in on the reroll, no duplicate coin/round animations.
- [ ] Drink phase: `CurrentFamRule` re-shows during glass picks when `cooloff_uses < 3` (`slideRule(true)`), hides on pick done; `DrinkResult` overlay shows and hides HUD during result, then `hudNumbers` updates; turn end/draw → next bottles.

### B. Cards / hand (`DG_MATCHPHASE=cards`, plus normal draw phase)

- [ ] `DG_MATCHPHASE=cards DG_DEAL=... DG_ALC=... DG_COINS=... DG_LEVEL=... DG_LIVES=... DG_GAUGE=...`: view opens on hand; HUD hidden (`setHud(false)`), `GameMenuOpenButton` visible on hand scope (vis 3); hand embedded `CurrentFamRule` shows rule names/tint via `showRules`; open/cancel card use, pay tax (if any) and verify `setHud(true)`+coin tax slide then `coinSlide(false)`; finish cards restores HUD and enters drink.
- [ ] Normal draw phase: `startDrawPhase` hides HUD, hand overlay + `WB_MainGame_DrawCard` (added below hand scope) shows new cards/discard coin, then `drawFinish` closes hand, removes draw scope, restores HUD (`setHud(true)`), `end_turn`, `hudNumbers`, next bottles.
- [ ] `DG_MATCHPHASE=cards` with `DG_ALC` reflected in logs/hand state; `DG_COINS` override reflected in `Match: hand open ... coins=...`; `DG_DEAL` applied only once in cards path (no doubled hand).
- [ ] `DG_GAUGE` presence affects rule/log state only (no HUD text expected); verify logs contain gauge in `rules_trace`/turn logs.

### C. Challenge bonus (`WB_MainGame_DrinkDeckBonus`)

- [ ] Force a tray with `maxsame >= 3` (deterministic seed/DG_BOTTLE): panel `FadeIn`; texts base `SYS_05BTN_ING_011`, special `SYS_05BTN_ING_013 ×5`, same `SYS_05BTN_ING_012 : × 2`, coin `+ last_coin`; logs `Match: SE OpenInfoPanel` and `Match: SE ChallengeBonus`; `HelpButton` opens HELP_010 tutorial dialog with `OpenInfoPanel` SE log and closes cleanly.
- [ ] Tray with `maxsame == 2`: same text `× 1.5`, NO `ChallengeBonus` SE/log; `maxsame <= 1`: `0`; verify `TextBlock_*` labels never show placeholder XXXXXXXX/key text.
- [ ] Lock-in drops panel; LoadingPause during bottles hides panel and restores it on close; Escape/menu open while panel shown freezes animations without removing panel; no stacked/duplicate panels after multiple rerolls (single `bonus=[...]` entry in `hud ready` log).

### D. Pause / menu / G05-G06 overlays

- [ ] Tap `GameMenuOpenButton` in bottles, cards-hand, and drink result: `WB_GameMenu` appears above HUD; HUD frozen (`tickPaused`, interaction disabled); logs `Match: GameMenuOpenButton pressed phase=...` and `Match: GameMenu open ...`; closing via Back resumes HUD animations/timers in order (`Match: GameMenu closed ... resumedActions=...`).
- [ ] In pause menu, TrickListButton opens `WB_TrickList` above paused `WB_GameMenu` without unpausing; back closes list, focuses TrickListButton, refreshes badge; menu Back/Title/Quit teardown does not leave a stray trick list or focus cursor (`trickListDismiss` covered).
- [ ] First-help tutorial: fresh progress + non-fast bottles tray → after ~0.55 s `HELP_000` tutorial appears (log `Match: first help tutorial HELP_000 shown=1`), closes with `closed` log, does not re-appear same run after `dgProgress.firstHelp=true`; open game menu before 0.55 s → tutorial does not appear over menu (non-blocking G06 observation noted in §4).
- [ ] LoadingPause "View Hand" during bottles and during FamRule suggestions: `WB_MainGame_StatusCheck` Back returns to same screen, choice/suggestion re-enabled, HUD + coin + bonus restored, `GameMenuOpenButton` usable on hand screen; closing via menu/Back leaves no leftover status-check scope.
- [ ] G05 game-over fallback (if testable without G04 script gate or with fallback env): `matchEnd` hides HUD (`setHud(false)`), ending overlay `WB_Ending` shows, `presentGameOverEnding`/fallback Growth opens `WB_GameOver`; after Growth/AchieveEnding no HUD widgets/overlays remain visible behind Title/rematch; logs `Match: game over ending=1 ...`.
- [ ] Optional platform suspend/resume while game menu is open: resume keeps HUD frozen/menu open until menu closes (`Match: resume after platform suspend (game menu still open) ...`), then actions resume on close.

Screenshots to capture (wave 4): (1) fresh bottles HUD + bonus panel (maxsame≥3, showing × 2 and ChallengeBonus log), (2) turn 2+ bottles HUD showing banners slid back in (regression fix #1), (3) card hand/draw phase with hand rule badge and hidden HUD, (4) drink result overlay + restored HUD after result, (5) pause menu over HUD with TrickList open, (6) LoadingPause hand check / stuck-overlay check.

---

## 7. Disclosures / limitations

- **Windows host:** no Swift compiler, Xcode, simulator, or device. Static checks only; compile/simulator/device/ending runtime verification and all screenshots remain **PENDING MAC**.
- `Resources/img` is not extracted in this Windows workspace; texture/visual fidelity (font metrics, sprite placement) was not runtime-verified; node names/props/layout were checked from WB JSON only.
- `DG_ALC` is honored only through `DG_MATCHPHASE=cards` (`debugEnterCards:1445`); it is not applied on the normal bottles path. `DG_GAUGE` affects rule/log state, not a HUD text widget. `DG_MATCHPHASE=cards` intentionally skips `setupRound`'s `DG_DEAL` block (`:500` guard) and applies `DG_DEAL`/`DG_ALC`/`DG_COINS` in `debugEnterCards:1444-1453`.
- `DG_RANK` is shared by setup deal and cards debug deal; default `0`.
- Pre-existing stand-ins disclosed in source comments (`DG_Pick` widget absent → world-space pick overlay; card film/BGM/etc. script stand-ins) were not changed.
- G13 original report (`G13_MATCH_HUD_FIDELITY.md`) has stale pre-merge line numbers; this report uses current post-merge line numbers in refreshed `Sources/MatchUI.swift`.
- `native/Sources` is the pre-edit baseline copy and was not modified. No task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`) or `.agent/*` files were touched.
- Non-blocking G06 observation (one-shot `maybeShowFirstHelp` skipped if menu opens in the .55 s window) is outside H09's HUD edit scope and was not edited.
