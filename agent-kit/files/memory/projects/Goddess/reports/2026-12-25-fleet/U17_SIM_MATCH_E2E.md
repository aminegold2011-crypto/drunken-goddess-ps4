# U17 — Simulator verification II: match end-to-end (v1.2 update)

**Status: STATIC AUDIT COMPLETE — SIMULATOR / SCREENSHOT / `dg.log` EVIDENCE PENDING MAC.**

- Host this report was produced on: Windows RDP (`C:\agent-kit`), 2026-12-25 (agent-4).
- This host has **no Xcode, no `xcrun`, no `swift`/`swiftc`, and no iOS simulator** (verified: `Get-Command swift, swiftc, xcrun` returned nothing). It also has no `Resources/img`, `Resources/fonts`, `Resources/bar` or `Resources/frames` in the staged workspace.
- Therefore this report is a **static end-to-end audit** of the match code + WB widget inventory, plus **two concrete source fixes** and a ready-to-run **Mac simulator verification checklist**. Every runtime item (compile, launch, screenshot, `dg.log`, visual review) is explicitly marked **PENDING MAC** and must be executed on the full Mac host (`/Users/runner/gd/native2`) before U17 acceptance. Nothing below is observed simulator output.

---

## 1. Environment

| Item | Value |
|---|---|
| Host | Windows RDP, working directory `C:\agent-kit` |
| Xcode / `xcrun` / `swiftc` / simulator | **Not available** (`Get-Command swift, swiftc, xcrun` → no results) |
| Available tools used | Python 3.12.10, Node v22.24.0, PowerShell |
| Software installed for this task | None (no installs were needed) |
| Git / repo metadata | Not a git repo in workspace; live phone tree is `/var/jb/tmp/goddess/native` (reference only, unreachable here) |
| Workspace contents | `Sources/` (22 Swift files), `Info.plist`, `build.sh`, `package.sh`, `Resources/{data,text,wb}`, `native/` snapshot, `context/`, `tasks/`, `files/`, `skills/` |
| **Absent from workspace** | `Resources/img`, `Resources/fonts`, `Resources/bar`, `Resources/frames` — image asset existence/rendering and original-reference visual comparison are **PENDING MAC / full host** |
| Target Mac full host | `/Users/runner/gd/native2` (full `Resources/` + simulator + Xcode), per `SESSION_CONTEXT.md` / `context/status.md` |
| Sim bundle id | `com.pukey.drunkengoddessreflux` (1.0.2 build 1, minOS 16.0, iPhone SE2 / landscape 1920×1080 stage) |

Baseline for the two patches: `native/Sources/*.swift` is the pre-edit snapshot in the workspace. Verified identical to `Sources/` for `MatchUI.swift`, `MatchWorld.swift`, `Rules.swift`, `WBView.swift`, `Flow.swift`; only `Sources/MatchCards.swift` and `Sources/MatchFlowUI.swift` differ (diffs in §3).

---

## 2. Static end-to-end match trace

Verdict legend:
- **PASS (static)** — code path, referenced WB components/nodes/anims, and log points were traced and no defect found in static review. Runtime rendering/behaviour still **PENDING MAC**.
- **FIXED (static)** — a concrete source bug was found and patched; static re-check done; rebuild/re-run **PENDING MAC**.
- **GAP** — genuinely unimplemented or known gap.
- **PENDING MAC** — can only be decided by simulator execution / screenshots / `dg.log` / image files not on this host.

### 2.1 Beat summary

| # | Beat | Static verdict | Key code / widgets | Runtime evidence |
|---|---|---|---|---|
| 1 | Match entry, HUD, round setup | PASS (static) | `Flow.swift:176`, `1332-1350`; `MatchUI.swift:235, 306, 315, 367, 401, 415, 429`; `WB_MainGame` (+ `WB_Coin`, `WB_MainGame_RountTurnCount`, `WB_MainGame_CurrentFamRule`) | PENDING MAC |
| 2 | Bottle tray: Change/reroll, Lock In, bonus panel | PASS (static) | `MatchUI.swift:593, 608, 626, 662, 719, 733, 747, 766`; `Rules.swift:817, 825, 860`; `WB_Choise`, `WB_MainGame_DrinkDeckBonus` | PENDING MAC |
| 3 | Glass pick UI (`glassAtPoint`, guide, cancel) | PASS (static) | `MatchUI.swift:2536-2617`; `MatchWorld.swift:645-654`; `WB_MainGame_SelectGlassGuide`, `WB_Common_TrickCancelButton` | PENDING MAC (incl. image/render) |
| 4 | TakeGlass / shuffle (`startShuffle`, `step`) | PASS (static) | `MatchUI.swift:805, 816`; `MatchWorld.swift:448, 467, 492, 497, 502, 569, 587`; `Rules.swift:866` | PENDING MAC |
| 5 | Drink pick, Femme picks, cheers, drink result | PASS (static) | `MatchUI.swift:1230, 1305, 1341, 1359, 1387, 1455, 1485, 1599, 1623`; `Rules.swift:922, 1487`; `WB_MainGame_DrinkResult` (+ `_Number`), `WB_MainGame_DrinkResult_Number` | PENDING MAC |
| 6 | Hand cards (`BeforeStart_V2` / `SkillCard`), focus/info panel | **FIXED (static)** (Bug 1) + PASS (static) | `MatchUI.swift:933-1004`; `MatchCards.swift:109, 170, 424-480, 484-534`; `WB_MainGame_BeforeStart_V2`, `WB_MainGame_SkillCard`, `WB_CommonDialogue`, `WB_ChoiseHandItem_Right` | compile/re-run PENDING MAC |
| 7 | Trick cards: CHECK, TWOHAND, COOLOFF, BLESSING, BELL, BREAK, DOPING, HEAVENHELL, PUKEYKISS, RESET | HEAVENHELL **FIXED (static)** (Bug 2); others PASS (static) | `MatchUI.swift:1016-1190`; `Rules.swift:1439, 1442-1487`; `MatchFlowUI.swift:238-345`; `WB_CoinFlip`, `WB_CoinFlipResult`, `WB_PaperFlipbook` | compile/run PENDING MAC |
| 8 | Draw phase / discard / FamRule deception / View Hand | PASS (static) except known gaps | `MatchUI.swift:2042-2436, 2447-2505`; `WB_MainGame_DrawCard`, `WB_MainGame_SuggestFamRule`, `WB_MainGame_FamTrickHelpDialog`, `WB_MainGame_StatusCheck`, `WB_Choise` | PENDING MAC |
| 9 | MENU pause (`WB_GameMenu`, U14) | **GAP** (stub) | `MatchUI.swift:577-589`; JSON `WB_GameMenu`/`WB_GameMenu_OpenButton` exists but unwired | PENDING U14 implementation |
| 10 | Round end / win / lose / game over / draw | PASS (static) | `MatchUI.swift:1639-1722`; `Rules.swift:950, 968, 1420`; `WB_GameOver` | PENDING MAC |
| 11 | Growth / level-up overlay (`WB_LevelUpOk`, `WB_GameOver_StatusUp`) | PASS (static) | `MatchUI.swift:1760-2021`; `Rules.swift:293, 550`; `WB_LevelUpOk`, `WB_GameOver_Gauge`, `WB_GameOver_StatusUp` | PENDING MAC (U13 runtime evidence not present in workspace) |
| 12 | Result buttons: retry / next / title | PASS (static) | `MatchUI.swift:1723, 1988-2020`; `Flow.swift:1344-1347` (`onExitToTitle`, `onRematch`, `onNextLevel`); `WB_Choise` over-choice | PENDING MAC |

WB inventory was checked programmatically against `Resources/wb/*.json` (99 files): every component name referenced by `addComponent`/`component`/`screen` in `MatchUI.swift`, `MatchFlowUI.swift`, `MatchCards.swift`, `MatchWorld.swift`, `Flow.swift` exists (0 missing), and every literal `uiT`/`sysT` key used by the match files exists in `Resources/text/UI.json` (0 missing). Anims/root nodes were spot-checked for every widget used below (`In`/`Out`, `Start`, `FadeIn_Fam`, `FadeIn_Player`, `FadeIn`, `FadeOut`, `ShowChangeValue`, `RoundUp`, etc.).

---

### 2.2 Detailed beat trace

#### Beat 1 — Match entry (PASS static / PENDING MAC)
- `Flow.swift:142-185` `viewDidLoad` handles `DG_SCREEN=match` (`Flow.swift:176`) → `startMatch(tutorial: false)`; `startMatch` is at `Flow.swift:1332-1351`, creates `BattleView` (`:1341`), wires result callbacks at `:1344-1347`.
- Debug hooks (`Flow.swift:12-14`): `DG_INSTANT` → `dgFast`; `DG_RESULT` → `dgForcedResult`; `DG_DIFFICULTY`/`DG_LEVEL`/`DG_STEP`; selftests `DG_V12SELFTEST`, `DG_V12SETTEST`.
- `MatchUI.swift`: `buildScene()` `:235` (adds `WB_MainGame`; logs missing at `:253, :270`), `wireHud()` `:306` (clicks `GameMenuOpenButton` `:307` → `menuPressed()`, `StatusCheckButton` `:308` → `statusPressed()`), `setupRound()` `:315` (`Rules.swift` state; env `DG_LEVEL :323`, `DG_XP :329`, `DG_WINS :336`, `DG_LIVES :340`, `DG_COINS :341`, `DG_RUN_XP :342`, `DG_DEAL :356`, `DG_RANK :358`, `DG_GAUGE :362`), `beginMatch()` `:367` (`DG_MATCHPHASE :372` debug jump to `cards` `:376` / `famRule` `:377`; forced result guard `:390`), `fadeIn()` `:401`, `setHud()` `:415`, `hudNumbers()` `:429`.
- Expected startup logs (static expectations, not observed here): `Match: setup level=… round=… diff=… p_max=… f_max=… hand=… coins=… lives=… xp=…`, plus `Match: debug …` lines when hooks set. Exactly one `WB_MainGame` component is added; creation failure logs `Match: WB_MainGame screen missing` / `Match: BarStageView unavailable`.

#### Beat 2 — Bottle tray and Lock In / Change (PASS static / PENDING MAC)
- `startBottles()` `MatchUI.swift:593`: resets two-hand/bell/halve/you/her arrays, `deal_bottles()` (`Rules.swift:817`), logs `Match: bottles turn=… bottles=… coins=…` `:602`, shows coin, waits `0.15s` fast / `1.0s` normal → `presentBottleTray()` `:608`.
- Tray: `MatchWorldView.trayMake` (`MatchWorld.swift:345`) sorts 3 bottles by ABV; logs `Match: tray down special=…` `:612`, `Match: bottles ready base=… special=… maxsame=… bonus=…` `:621`. Bonus panel `makeBonusPanel()` `:626` adds `WB_MainGame_DrinkDeckBonus`, `fadeBonusPanel()` `:644`, `dropBonusPanel()` `:654`.
- Choice overlay `presentBottleChoice()` `:662` uses `MatchChoiceController` (`MatchFlowUI.swift:6`, `WB_Choise` at `:44`; right button handling `:118-137`); logs `Match: choice open ok=… left=… right=… cost=… coins=… hand=…` `:683`. Debug auto-pick: `DG_BOTTLE` (`change`/`lock`, comma list), `DG_BOTTLE_GAP` (default 1.4), `DG_BOTTLE_DELAY` (default 1.2) at `:684-690`.
- Left/Change: `bottleChange()` `:719` → `reroll()` (`Rules.swift:825`), logs `Match: reroll ok=… cost=… coins=… rerolls=…` `:723` or `Match: SE Error` `:725`; `bottleChangeCancel()` `:733` (loss coin log `:737`) → `redrawBottleTray()` `:747` (`tray down … rerolls=…`, `bottles ready …` `:751, :762`), choice overlay reopens.
- Right/Lock In: `bottleLockIn()` `:766`: `lock_in()` (`Rules.swift:860`), `SE GainCoins` `:775`, `Match: lock_in bonus=… coins=… bottles=…` `:776`, `SE PutGlass glasses=…` `:789`, hold hook `DG_HOLD_PUT` `:791`, bonus panel faded/dropped, `startShuffle()` at `:798`.
- Hand-check button from bottles: `bottleHandCheck()` `:702` (opens read-only hand, closes → `Match: bottles hand check closed phase=…` `:714`). Same-controls reuse is intentional.

#### Beat 3 — Glass pick UI (PASS static / PENDING MAC)
- `MatchUI.swift:2536-2617 pickGlass(guide:cancel:ok:completion:)`:
  - Allowed list = passed `ok` ∩ not removed ∩ `taken == WHO_NONE` (`:2537`); logs `Match: pickGlass allowed=…` `:2538`; empty → completion(-1) `:2539`; missing world/bar/hud → completion(-1) `:2540` (graceful, no stuck state).
  - Guide: `h.show("SelectGlassGuide", true, 3)`, text `TextBlock_Guide`, plays `In`; logs `Match: guide=…` `:2547-2552`. Cancel button (when `cancel`) adds `WB_Common_TrickCancelButton` at `(1510,850,220,60)` with `SkipButton` → `pickGlassFinish(-1)` (`:2553-2559`).
  - Geometry hit-test: `TouchCatcher` overlay (`MatchUI.swift:4-16`) calls `pickGlassHover` `:2578` / `pickGlassTap` `:2587` → `MatchWorldView.glassAtPoint` (`MatchWorld.swift:654`, using `glassRect` `:645` and bar projection); tap outside any allowed glass gives `-1` = cancel/back (`:2590`).
  - `pickGlassFinish(_:)` `:2593`: removes overlay/cancel, plays guide `Out` (hides when finished), restores rig (`setRig` `:2604-2606`), re-looks glasses, logs `Match: SE SelectGlass glass=…` or `SE CancelSelected` `:2612`, invokes completion.
  - Debug hook `DG_PICK` + `DG_PICK_DELAY` (default 0.7) `:2570-2575`.
  - All animation names used (`In`, `Out` on `WB_MainGame_SelectGlassGuide`) exist in JSON. The actual glass sprite/guide artwork and 3D projection are **PENDING MAC** visual verification.

#### Beat 4 — TakeGlass / shuffle (PASS static / PENDING MAC)
- `startShuffle()` `MatchUI.swift:805`: calls `shuffle_glasses()` (`Rules.swift:866`), adds `MatchWorld` glasses (`glassesMake` `MatchWorld.swift:448`), logs `Match: shuffle mixed glasses=…` `:829`; phase `step()` `:816` drives animation with `shufflePose` (`MatchWorld.swift:569`) and hold hooks `DG_HOLD_MID`; emits `Match: SE PutGlass` at thresholds `:833-835`; `finishShuffle` (`MatchWorld.swift:587`) and logs `Match: shuffle done`; then transitions to hand phase.
- `MatchWorld.swift` helpers verified statically: `glassesMake` `:448`, `glassLook` `:467`, `hideGlassNumberRing` `:492`, `takeGlass` `:497`, `glassSelectToTypeB` `:502`, `trayMake` `:345`, `glassAtPoint` `:654`.
- `WB_MainGame_HandCheckButton` / `WB_MainGame_StatusCheck` and bottle HUD state are covered by log lines; motion/pose correctness **PENDING MAC**.

#### Beat 5 — Drink picks, cheers, drink result (PASS static / PENDING MAC)
- `finishCards()` `MatchUI.swift:1219` logs `Match: cards done …` and calls `startDrinkPhase()` `:1230` (`Match: drink start turn=… p=… f=… glasses=… hand=… two=… bell=… cooloff=…`).
- `drinkPickNext(k)` `:1305`: `drinkPicksTarget` = `0` if any glass removed (`drinkSkipPick`, e.g. BREAK), else `2` if `bTwo`, else `1` (`:1241`). Uses `pickGlass(guide: "SYS_BATTLE_GRASSCHOSEN", cancel: false, ok: [0,1,2])` (`:1311`).
  - Note (benign, not patched): lines `:1319-1320` transiently set `taken = WHO_PLAYER` then `WHO_NONE`, world `takeGlass(at)` `:1321`, then after 0.36s `:1323` set `WHO_PLAYER`, hides number ring, logs `Match: you take glass[k]=at …`. Final state correct; transient `WHO_NONE` is required so the second TWOHAND pick (`pickGlass` filters `taken == WHO_NONE`, `:2537`) can choose the other glass.
  - Two-hand: after first glass, holds hand in left alone (`Player_WaitCheer`, `handBoth(true)`), waits 0.5s, picks second (`:1326-1332`).
- `drinkPickedDone()` `:1341`: `slideRule(false)`, logs `Match: talk CS_Battle_Glass_Selected (script stand-in)` `:1345`, waits 1.0s (or 0.5s when `drinkSkipPick`) → `drinkAfterPicks()` `:1359`.
- `drinkAfterPicks()` `:1359`: resets `taken`, `fam_pick` (`Rules.swift:883`) for Femme (`0-2` picks depending on `bBell`), logs `Match: femme picks you=… her=… bell=…` `:1366`; per-girl glass `takeGlass` + `SE SelectGlass (Femme glass[k]=…)` `:1373`; waits `tcur + 0.3` → `drinkCheers()` `:1387`.
- `drinkCheers()` `:1387`: computes half/ABV, `bSealed`/`bAnyStrong`/`bSkipMe` (`:1392-1408`), logs `Match: drink calc …` `:1408`; `drinkFamAct` (`:1418, 1425`), `Player_Cheer`/`Player_Drink` hand anims, `Match: talk CS_Battle_Cheers` `:1421`, `SE Drinking` `:1432/1434`, pulse logging `:1429`, waits, drops hands, optional `Match: talk CS_Battle_Trick_PukeyKiss_AfterCheer` `:1444`, `drinkSettle` → `applyDrinksAndResult()` `:1455`.
- `applyDrinksAndResult()` `:1455`: applies `drink_glass` (`Rules.swift:922`) for player/her, `blessing_after_cheers` (`Rules.swift:1487`), `pukey` fragment `:1464`; logs `Match: drinks applied …` `:1465`; calls `showDrinkResult()` `:1485`.
- `showDrinkResult()` `:1485`: `WB_MainGame_DrinkResult` + `FadeIn_Fam`/`FadeIn_Player` timeline, logs `Match: SE CheersReaction`, `Match: talk CS_Battle_Judge_Start`, `Match: board set Fam=… You=…` `:1515, 1517, 1521, 1531`, `Match: result number <name>=…` `:1596`; debug hooks `DG_DBG_RESULT` `:1536`, `DG_HOLD_RESULT` `:1554`; finishes via `finishDrinkAfterResult()` `:1599` → `finishDrinkLog()` `:1623` (`DG: turn …`, `Match: turn … result=…`) → `matchEnd(r)` `:1639`.
- Widget nodes checked: `WB_MainGame_DrinkResult` (`NumberFam00/01`, `NumberPlayer00/01`, `Image_Drink_*`, `Overlay_0..3`), `WB_MainGame_DrinkResult_Number`, `WB_MainGame_DrinkDeckBonus`, `WB_Coin` (`Money_text`, `Money_obi`) exist.

#### Beat 6 — Hand cards and info panel (FIXED static Bug 1 + PASS static / PENDING MAC)
- `presentCardsHand()` `MatchUI.swift:933`: if `G.hand_n == 0` logs `Match: hand empty -> cards done (skips WB_MainGame_BeforeStart_V2)` and `finishCards()` (`:936-939`, round 1 limit 0). Otherwise `phase = .cards`, `viewCards()` `:943`, `setHud(false)`, builds `MatchCardVM.hand()`, autoFocus from `DG_NOFOCUS` absence, `hc.present(cards: handCards, autoFocus:)` `:948`, logs `Match: hand open cards=… vm=… present=…` `:949`, optional rule badge after 0.4s `:950-953`.
- `debugEnterCards()` `:956`: hooks `DG_ALC`, `DG_COINS`, `DG_DEAL` (comma-separated `C.*` type ints, see §2.3), `DG_RANK`, `DG_FOCUS` (focus card index after 1.0s), `DG_TAP` (simulated tap after 1.4s); logs `Match: hand ready …`, `after-focus`, `after-tap` from `MatchHandController.debugLog` `MatchCards.swift:537-569`.
- `MatchHandController.present` `MatchCards.swift:109`: adds `WB_MainGame_BeforeStart_V2` once (`:113`), installs `h.onFocusChange` (`:116`), wires right-hand `WB_ChoiseHandItem_Right` `NavButton` (`:118-137`; cancel/pick-glass `onPickGlass` → `cardsCancelled()`), `GameMenuOpenButton` (`:139-143` → backOverride/onBack), `StatusCheckButton` (`:145-148`). On open/reset hides `WB_CommonDialogue`, `CurrentFamRule`, `DiscardMessageBox` (vis 1 = hidden per `WBView.swift:1499-1508`), shows right hand unless `hideRight` (`:158-164`).
- `setCards` `:170`: page = min(count, 11); pages 0-10 reuse static `WB_MainGame_SkillCard` children of page pane, page 11 (11+ cards) builds dynamic `Overlay_Many` `WB_MainGame_SkillCard` children with angle/translation `:188-199`; configures each card (`configureCard` `:375`), plays `Start`, focuses first card (`:221`).
- Focus/info panel: `focusChanged` `:424`; `showCardPanel` `:450` shows `WB_CommonDialogue` via `setVis(panel, "WB_CommonDialogue", 3)` `:471` (visible, hit-test-invisible; scoped `find` `WBView.swift:1472-1475` matches the scope itself, so this works — corrected from an earlier suspicion), sets header/body/cost, plays `In`, logs `Match: SE OpenInfoPanel …` `:478`. **Bug 1** was here: focus moving to a non-card left the panel visible; fixed at `:435-443` (details §3.1).
- Card tap path: `tapped(_:)` `:484` (unusable logs `Match: SE TrickCardError card deny …`; usable logs `Match: card pick …` and plays use animation then `onPick`), `cardPicked` `MatchUI.swift:985` logs `Match: OnCard …`, `Match: useCard start …` `:1012`, runs `runUseCard` `:1016`.
- Cancel/back paths: `cancelCardUse` `:1193` (glass pick cancelled or film Back → `Match: card cancel reason=…`, returns card to hand, reopens hand or `finishCards`), `cardsCancelled` `:1210` (right-hand button → `finishCards`), `cardUseFinished` `:1179` (ends hand early on cooloff≥3, or after TWOHAND/BELL/BREAK/PUKEYKISS removed; otherwise reopens hand if any usable card left), `finishCards` `:1219`.

#### Beat 7 — Trick cards (HEAVENHELL FIXED static Bug 2; others PASS static / PENDING MAC)
Entry: `cardPicked` → `useCardCommence` `MatchUI.swift:1007` (shows `WB_Common_Frame`, closes hand, `setHud(false)`, normal view) → `runUseCard` `:1016`.
- Glass-requiring cards per `Rules.swift:1439` (`card_needs_glass`): **CHECK, BLESSING, BREAK, HEAVENHELL**. They first open `pickGlass` (`MatchUI.swift:1017-1034`) with `cancel: true`; `ok = [not removed and not (CHECK & already known)]` `:1019`; pick cancel leaves the card in hand (`:1023-1026`). Others go straight to `cardFilmThenUse` `:1041`. PUKEYKISS skips the card film (`:1043-1046`).
- `cardFilmThenUse` `:1041`: uses `MatchFilmController` (`MatchFlowUI.swift:165+`, card film stand-in; `WB_MainGame_SkillCard_Draw` / `Draw` / `ChangeToCard` declared in WB); Back cancels and keeps card (`:1054-1057`); otherwise `cardCommit` `:1076`.
- `cardCommit` `:1076`: pays `tax` (`spent(tax)`), `remove_card(i)` (`Rules.swift:346`), logs `Match: card committed type=… rank=… glass=… hand …->… tax=… cost=… coins=…` `:1081`; `hud.show("GameMenuOpenButton", true)` `:1091`; switches on card type `:1096-1163`:
  - `C.CHECK` (0): `at>=0` marks glass known; `PF_TRICKEFFECT_FIRE_A` (`openGlassFx` `:1063`); rank-based `check_extra_pct` (`Rules.swift:1442`) may reveal another unknown glass; logs `Match: check opened …` / `Match: check extra success glass=…`; wait 1.2s (0.4 fast).
  - `C.TWOHAND` (1): `bTwo = true; halve = twohand_halve_pct(r)` (`Rules.swift:1443`), logs `Match: twohand armed halve=…%`.
  - `C.COOLOFF` (2): `use_cooloff(r)`; logs `Match: cooloff p_alc=… p_max=… uses=…`; `cardUseFinished` ends hand at `cooloff_uses >= 3` (`:1186`).
  - `C.BLESSING` (3): `use_blessing(r, at)`; `PF_TRICKEFFECT_THUNDER_A`; logs `Match: blessing glass=… abv=…`; wait 0.5s (0.3 fast).
  - `C.BELL` (4): `bBell = rnd(100) < bell_pct(r)` (`Rules.swift:1444`); logs failure SE + `Match: bell rank=… pct=… success=…`; removal ends hand (`:1187`).
  - `C.BREAK` (5): `use_break(r, at)`; logs combined SE line `:1130`; spawns `PF_TRICKEFFECT_HAMMER_A`, fades glass (`glassFade`), removal ends hand; wait 1.0s (0.4 fast).
  - `C.DOPING` (6): sets `G.doping_rank = r`; logs `Match: doping armed rank=…`.
  - `C.HEAVENHELL` (7): creates `MatchCoinFlipController(host:)` (`MatchFlowUI.swift:238`), sets `coinCtl`, calls `flip(rank: r)` `:1145`; asynchronous callback runs `use_heavenhell(front, at)` (`Rules.swift:1466`), logs `Match: heavenhell front=… glass=… drink=… abv=… known=…` `:1149`, plays `PF_TRICKEFFECT_SMOKE_A` with `Trick_HeavenHell_Water/Spirytus` SE, `hudNumbers()`, then `finishCardReaction` wait 0.6s (0.3 fast); `return` at `:1154` (callback owns completion). **Bug 2** fixed in `MatchCoinFlipController.flip` (`MatchFlowUI.swift:267-280`) so a missing `WB_CoinFlip` widget no longer stalls the card (§3.2).
  - `C.PUKEYKISS` (8): sets `G.pukey_now = true; G.pukey_rank = r`; logs `Match: pukey armed rank=… now=…`; removal ends hand (`:1187`); drinking path handles kiss post-cheer and fragment logic (`:1392-1464`).
  - `C.RESET` (9): `use_reset(r)` (`Rules.swift:1473`); logs `Match: reset extraChecks=…`.
  - `default`: no-op (`LIVER`/`BADBUZZ` not in `battleScript` card effects).
- `finishCardReaction` `:1169`: logs `Match: reaction CS_Trick_<Script>_Reaction rank=…`, waits `max(wait, 0.15 fast/0.5 normal)`, calls `cardUseFinished` `:1179`; `cardUseFinished` logs full state `:1185` and either `finishCards` or reopens hand. Card cancel/film exit paths `:1193-1217` restore HUD and card state; `cancelForExit()` in `MatchFlowUI.swift:334` invalidates timers/removes scopes if the controller exits.
- Card constants (`Rules.swift:14-16`): `CHECK=0, TWOHAND=1, COOLOFF=2, BLESSING=3, BELL=4, BREAK=5, DOPING=6, HEAVENHELL=7, PUKEYKISS=8, RESET=9` (10=LIVER, 11=BADBUZZ).

#### Beat 8 — Draw phase, discard, FamRule deception + 1.0.1 View Hand (PASS static except known gaps / PENDING MAC)
- After result log: `finishDrinkLog` `:1623` → if round not ended (`result()` says continue), `startDrawPhase()` `:2042`; env `DG_FAM` can force famRule path via `debugEnterFamRule` `:2024` / `DG_MATCHPHASE=famRule` `:377`.
- Draw: `startDrawPhase` `:2042` logs `Match: draw cards was=… new=… added=… kiss=… lastCard=… over=… hand_limit=…` `:2053`; `presentDrawOverlay` `:2082` adds `WB_MainGame_DrawCard` (`FadeIn`/`FadeOut`, `Dark`, `DiscardCoin`, `WB_Common_Frame`, `HorizontalBox_Card`) + `SE TrickCardServe` / `SE TakeTrickCard`; env `DG_DISCARD`, `DG_DISCARD_DELAY` `:2176-2177`; `drawDiscardPhase` `:2153` logs `Match: discard enter need=… buzz=… hand=… over=…`, per-card `Match: discard card idx=… gain=…`, `SE GainCoins`, then `drawFinish` `:2205`.
- `drawFinish` → `end_turn()` (`Rules.swift:432`), logs `Match: end_turn hand=… rules=… due=… gauge=…` `:2219`. If `rule_due()` (`Rules.swift:968`: gauge ≥ 3) → `famRuleStart()` `:2233`; else `startBottles()`.
- FamRule: `rule_suggest(true)` (`Rules.swift:1014`), logs `Match: FamRule begin …`, `rules_trace("rule_suggest")`, `Match: eyes glow begin (stand-in)`, `famRulePresentSuggestion` `:2257` → `famShowSuggestion` `:2294` adds `WB_MainGame_SuggestFamRule`, finds `Dialogue` (`WB_CommonDialogue`), `applyFamRulePanel` `:2276`, plays `In` (anim exists), logs `Match: FamRule suggestion shown …` `:2307`; then `famOpenChoice` `:2321` creates `MatchChoiceController` (`WB_Choise` via `MatchFlowUI.swift:44`) with left/right localized keys `SYS_05BTN_ING_050/051` and cost; `famConfigureChoice` `:2335` enables, wires `HandCheckButton` `:2340-2345`, logs `Match: FamRule choice open ok=…` / `set enabled=true …`.
  - Left `famChoiceLeft` `:2349`: `rule_change()` (`Rules.swift:1057`); `ok` → `SE LoseCoins`, disable, eyes glow stand-in, `famRulePresentSuggestion(newSuggestion: true)`; `!ok` → `SE Error`, re-enable after 0.5s (note `SESSION_CONTEXT.md:77-78`: `rule_change()==false` branch is acknowledged simplified; still functional re-enable path).
  - Right/fast `famChoiceFast` `:2370`: coins slide, after 0.8s drops suggestion/choice, waits 0.5s, `famRuleAccept` `:2389` → `rule_accept()` (`Rules.swift:1133`), logs `Match: FamRule accept SE PlayFam Suggest.Yes …`, eyes glow, cut-in wait (`0.9 + 6 frames + .034`), `famRuleFinish` `:2403` logs `Match: eyes glow end (stand-in)`, `DG: new rule …`, restores HUD/coin, waits 0.3s (0.05 fast) → `startBottles()`.
  - Help button `famRuleHelpPressed` `:2423`: adds `WB_MainGame_FamTrickHelpDialog`, finds `SuggestFamRule` → `Dialogue` and `OkButton`, logs `Match: SE OpenInfoPanel FamTrickHelp …`; `famRuleHelpClose` `:2438` removes scope and logs `Match: FamTrickHelp closed`. **Known gap carried from U12** (`SESSION_CONTEXT.md:77`): this help overlay was not visible in prior runs; cause not verifiable on Windows (missing images/renderer), so it remains a disclosed gap for Mac visual check, not a claimed fix.
  - 1.0.1 View Hand: `famRuleHandCheck` `:2490` → `loadingPausePresent` `:2447`: hides extra scopes (`famSuggestionScope`, choice scope) and bonus panel via `setVis(...,1)`, `setHud(false)`, sets `handCtl.readOnly = true`, presents all cards (`MatchCardVM.hand(all: true)`, `autoFocus: true`, `hideRight: true`), hides `StatusCheckButton`/`GameMenuOpenButton`, wires `onPickGlass`/`onBack` → `loadingPauseClose`, adds `WB_MainGame_StatusCheck`, clears `BackGuideGlyph`, shifts `BackButton`, sets `BackButton.onPress` → close; logs `Match: LoadingPause open cards=… vm=… readOnly=… phase=…` `:2473`.
  - `loadingPauseClose` `:2476`: restores `handCtl` callbacks (`onPick`, `onPickGlass`, `onBack`), removes back scope, invokes restore closure (re-shows suggestion/choice, logs `Match: FamRule View Hand back -> suggestion shown=… choice=…` `:2503`), logs `Match: LoadingPause closed phase=…` `:2487`.
  - `scheduleFamDebug` `:2507`: `DG_FAM=viewhand,back,change,accept,help` (comma list), `DG_FAM_GAP` (default 1.6), `DG_FAM_DELAY` (default 1.0); actions map to `famRuleHandCheck`, `loadingPauseClose`, `famChoiceCtl.simulatePress(false/true)`, `famRuleHelpPressed` `:2515-2520`.

#### Beat 9 — MENU pause (`WB_GameMenu`, U14) — GAP
- `MatchUI.swift:267` sets `hc.onBack = { gameMenuOpen() }`; `MatchCards.swift:139-143` wires hand `GameMenuOpenButton` to onBack; `MatchUI.swift:307` wires HUD `GameMenuOpenButton` → `menuPressed()`.
- `menuPressed()` `MatchUI.swift:577-580` logs `Match: GameMenuOpenButton pressed phase=…` then calls `gameMenuOpen()` `:587-589`, which is an **empty stub** (`// implemented with WB_GameMenu (unit 14)`). `statusPressed()` `:582-584` only logs `Match: StatusCheckButton pressed phase=…`.
- `WB_GameMenu.json` and `WB_GameMenu_OpenButton.json` exist in `Resources/wb` (checked): `WB_GameMenu` root `Root`, anims `Exit`/`In`/`Out`, nodes include `Dim`, `PanelOverlay`, `CoinBox`, `RoundBox`, `LevelRow`, etc.; `WB_GameMenu_OpenButton` has `OpenButton`. No code instantiates `WB_GameMenu`. Therefore pause/resume, Back-to-title confirm, Settings-from-menu, and "menu returns to same state" are **not verifiable and known unimplemented (U14)**. Do not claim U17 passes the menu-pause beat until U14 lands. This patch set did not touch `gameMenuOpen` (out of scope; U14 is a separate pending unit).

#### Beat 10 — Round end / win / lose / game over / draw (PASS static / PENDING MAC)
- `Rules.swift:950-956 result()`: returns `3` if both `f_alc >= f_max` and `p_alc >= p_max`, `1` if only Femme (`f`) is at max, `2` if only the player (`p`) is at max, else `0`. (Also clamps last-call Femme excess at `:951-953`.)
- `matchEnd(_ r: Int)` `MatchUI.swift:1639` logs `DG: round over, result r (…)` `:1643`, resets `G.gauge = 0`, saves `last_p_alc`, hides HUD, reveals film layer when `r != 3` (`:1647-1648`), then switches on `r`:
  - `case 1` (Femme at max / player not; includes `DG_RESULT=1` and forced-overkill `DG_RESULT=4` which calls `matchEnd(1)` at `:386-392`): `victory_coins()` (`Rules.swift:958`) + `add_coins(w.coins)`, logs `Match: victory coins=+… total=… overkill=… first=… level=… wins=… run_xp=…` `:1656`; `level_won()` (`Rules.swift:1420`), `search_begin(true)`, `save_run()`, logs `Match: SearchSetup(true) level=…` `:1666`; `growth(retry: "", bLeftOnly: false, bOver: false)` `:1667` → callback logs `Match: result win -> next match (Search stand-in)` `:1669` and calls `onNextLevel` `:1670` → `Flow.swift:1347` `startMatch(tutorial:false)` (next match head applies `level_advance`, `:344-347`).
  - `case 2` (player at max / Femme not; includes `DG_RESULT=2`): if `G.lives <= 0` → game over: sets ending bit 1, saves, logs `Match: game over ending=1 lives=… run_xp=… xp=…` `:1680`; `growth(retry: "", bLeftOnly: false, bOver: true)` `:1681`; callback resets run via `native_new_challenge()`/`native_new_game(G.difficulty)` `:1683`, then `result == 1` → `save_run()`, `Match: result over result=1 -> title` `:1686`, `onExitToTitle` `:1687` → `Flow.swift:1344` `showTitle()`; `result != 1` (result 2) → `G.seen_opening = true; G.retry = true`, `Match: result over result=2 -> rematch` `:1691`, `onRematch` `:1692` → `Flow.swift:1345` `startMatch(tutorial:false)`. If `G.lives > 0` → lose: `G.lives -= 1`, `search_begin(false)`, `save_run()`, logs `Match: SearchSetup(false) lives=…` `:1704`; `growth(retry: "", bLeftOnly: false, bOver: false)` `:1705` → callback logs `Match: result lose -> next match (Search stand-in)` `:1707` and calls `onNextLevel` `:1708` → `Flow.swift:1347`.
  - `default` (case 0 neither at max, and any `r` other than 1/2 such as 3 both at max or `DG_RESULT=3` draw): `victory_coins()` + `add_coins`, logs `Match: draw coins=+… total=… run_xp=… -> RestartMainGame` `:1715`, waits 0.08s fast / 0.8s normal, calls `onRematch` `:1718` → `Flow.swift:1345` `startMatch(tutorial:false)`.
- Over-choice dialog inside growth (`MatchUI.swift:1936-1970`): `WB_Choise` left `SYS_05BTN_END_000`, right `SYS_05BTN_TTL_000` (unless `bLeftOnly`), `c.leftKeeps = false`, `onPick` maps left → `box.result = 1`, right → `2` (`:1946-1950`), logs `Growth: WB_Choise open ok=… left=… right=… bLeftOnly=…` `:1953`; fallback when missing widget sets `result = 1` and continues (`:1954-1961`).
- Result button fallbacks already present: missing `WB_LevelUpOk/OkButton` auto-closes (`MatchUI.swift:1930`), missing `WB_GameOver` → `done(bOver ? 1 : 0)` (`:1779`), missing `WB_MainGame_DrinkResult` → `finishDrinkAfterResult` (`:1491`).
- Forced-result debug: `DG_RESULT` (`Flow.swift:14`, read into `dgForcedResult` once per process); inside match `MatchUI.swift:382-394` logs `Match: debug forced result=…` and calls `matchEnd(...)` immediately. `dgDebugSeedsPending` (`:321-343`) seeds `DG_LEVEL`/`DG_XP`/`DG_WINS`/`DG_LIVES`/`DG_COINS`/`DG_RUN_XP` only on the first match per app process.

#### Beat 11 — Growth / level-up (PASS static / PENDING MAC; U13 evidence absent from workspace)
- `growth(retry:bLeftOnly:bOver:done:)` `MatchUI.swift:1760`: skips if `!bOver && G.run_xp <= 0` (logs `Growth: skip …` `:1763`); builds `MatchGrowthBox` (gauge/XP/lives/level from `WB_GameOver_Gauge`, `WB_GameOver_StatusUp`); `growthOpen` `:1795` logs `Growth: open bOver=… bLeftOnly=… L0=… X0=… run_xp=… xp=… coins=… lives=… diff=…` `:1791`; `apply_xp()` (`Rules.swift:293`) log `Growth: apply_xp …` `:1816`; `SkipButton` (env `DG_GROWTH_SKIP` `:1832`) `growthSkipPressed` `:1862` logs `Growth: SE ExpGauge_Loop SkipButton shown` / `Growth: SkipButton pressed x=…`; `growthTick` `:1869`; `growthFinishTick` `:1888`; `WB_LevelUpOk` panel `:1918` (missing auto-close `:1930`); `DG_OK` `:1920`; `Growth: WB_LevelUpOk OkButton pressed` `:1977`; `growthOkPressed` `:1974`; `growthFinishNonOver` `:1988` (`Growth: closed (non-over) …`); over choice `MatchChoiceController` `:1953` logs `Growth: WB_Choise open ok=… left=… right=… bLeftOnly=…`, `DG_CHOICE` `:1963` logs `Growth: debug choice press right=…`; `growthOverPick` `:1998` logs `Growth: over picked result=…`; `growthFinishOver` `:2013` logs `Growth: closed (over) result=…`; `G.gauge` sync via `udgGaugeInit` `:1728`; `Rules.swift:550 sync_progress`.
- **U13 runtime evidence is not present in this workspace** (no `A03_ROUND_END.md` carried over; `SESSION_CONTEXT.md:48` only says source edits applied to phone). Therefore growth overlay appearance / gauge tween / choice overlay remain **PENDING MAC** with screenshots + logs.

#### Beat 12 — Result buttons retry / next / title (PASS static / PENDING MAC)
- Mapping in `Flow.swift:1344-1347`: `bv.onExitToTitle = { showTitle() }`, `bv.onRematch = { startMatch(tutorial: false) }`, `bv.onNextLevel = { startMatch(tutorial: false) }`.
- Inside growth: non-over OK → `done(0)` (`MatchUI.swift:1995`) and the `matchEnd` completion calls `onNextLevel` (win/lose) with `dgResultNext` log; over-choice result `1` → `onExitToTitle` (title), result `2` → `onRematch` (retry), after `native_new_game`/`native_new_challenge` (`:1681-1693`); draw → `onRematch` (`:1718`). All destinations reach `StageVC` methods on the same stage; state reset depends on `Flow.swift:1332 startMatch` and `Rules.swift` run state (`save_run`/`load_run`). Runtime verification **PENDING MAC**.

---

### 2.3 Debug hooks useful for the Mac run

Verified from source (all read via `ProcessInfo.processInfo.environment`, so launch with `SIMCTL_CHILD_<NAME>=…` or via an existing helper script):
- `DG_SCREEN=match` (`Flow.swift:176`), `DG_INSTANT=1` (`Flow.swift:12`), `DG_DIFFICULTY`, `DG_LEVEL`, `DG_STEP` (`Flow.swift:157-159`), `DG_RESULT` (`Flow.swift:14`), `DG_V12SELFTEST`, `DG_V12SETTEST` (`Flow.swift:153-154`).
- Match setup: `DG_XP`, `DG_WINS`, `DG_LIVES`, `DG_COINS`, `DG_RUN_XP`, `DG_DEAL`, `DG_RANK`, `DG_GAUGE`, `DG_MATCHPHASE=cards|famRule`, `DG_CAM`, `DG_MCAM` (`MatchUI.swift:289-390`).
- Bottles: `DG_BOTTLE=change,lock` (comma list), `DG_BOTTLE_GAP`, `DG_BOTTLE_DELAY` (`:684-690`); `DG_HOLD_PUT` `:791`; `DG_HOLD_MID` `:812`.
- Hand/cards: `DG_ALC`, `DG_COINS`, `DG_DEAL` (type ints 0–9), `DG_RANK`, `DG_FOCUS=n`, `DG_TAP=n`, `DG_NOFOCUS` (`MatchUI.swift:946-982`). Note `DG_ALC`/`DG_COINS`/`DG_DEAL`/`DG_RANK` are consumed in `debugEnterCards()` (`DG_MATCHPHASE=cards`) and in `setupRound` for `DG_COINS`/`DG_DEAL`/`DG_RANK`.
- Glass pick: `DG_PICK=n` (index, fallback first allowed), `DG_PICK_DELAY` (`MatchUI.swift:2570-2575`).
- FamRule: `DG_FAM=viewhand,back,change,accept,help`, `DG_FAM_GAP`, `DG_FAM_DELAY` (`MatchUI.swift:2507-2531`).
- Drink result: `DG_DBG_RESULT`, `DG_HOLD_RESULT` (`MatchUI.swift:1536, 1554`); growth: `DG_GROWTH_SKIP`, `DG_OK`, `DG_CHOICE` (`:1832, 1920, 1963`); draw/discard: `DG_DISCARD`, `DG_DISCARD_DELAY` (`:2176-2177`).
- Coin flip: `DG_NOAUTO` (`MatchFlowUI.swift:261`).

---

## 3. Bugs found, fixes, static re-verification

Only two source files were modified (`Sources/MatchCards.swift`, `Sources/MatchFlowUI.swift`). No changes to U9 hand layout logic, U10 card-effect math, U13 growth math, or `Flow.swift`.

### 3.1 Bug 1 — Stale hand info panel (`WB_CommonDialogue`) when focus left the hand cards

- **File:** `Sources/MatchCards.swift`, `MatchHandController.focusChanged` (patched lines **435–443**; original line 435).
- **Symptom / root cause:** `MatchCards.swift:424 focusChanged` returns early when the focused button is not a hand card (`guard idx >= 0 && … else { return }`), without hiding the previously opened `WB_CommonDialogue` info panel. The `panelOpen` flag was written (`:155, :175, :240, :441, :472`) but never read. `WBView.swift:1360-1375 beginTouch` calls `focus(b)` for any newly touched button (right-hand `NavButton`, `GameMenuOpenButton`, `StatusCheckButton`); `focus` at `:1256-1270` fires `onFocusChange` → `focusChanged(btn)` with `idx == -1`; the old `WB_CommonDialogue` stayed visible (stale overlay) over the hand/HUD after moving focus away from a card (e.g. tabbing/tapping to the right-hand button or menu/status button).
- **Fix applied** (exact lines):
  ```swift
  guard idx >= 0 && idx < cardViews.count && idx < cards.count else {
      // Focus left the hand cards (right-hand button / MENU / status): hide the info panel.
      if panelOpen, let s = scope, let panel = h.find(s, "WB_CommonDialogue") {
          h.stop("In", scope: panel)
          h.setVis(panel, 1)
      }
      panelOpen = false
      return
  }
  ```
  `WBView.swift:1499-1508 setVis` maps visibility value `1` to `isHidden = true` (UMG Collapsed/Hidden), while `showCardPanel` (`MatchCards.swift:471`) uses value `3` to make it visible; so `setVis(panel, 1)` hides the panel after stopping its `In` animation.
- **Static re-verification:**
  - Diff `native/Sources/MatchCards.swift` vs `Sources/MatchCards.swift`: exactly one hunk, original line 435 → new lines 435–443 (+8 lines); file is 592 lines (was 584).
  - Confirmed `panelOpen` is set `true` in `showCardPanel` (`:472`) and reset on `present`/`setCards`/`close` (`:155, :175, :240, :441`).
  - Confirmed `WB_CommonDialogue` exists in `WB_MainGame_BeforeStart_V2.json` (and is hidden at open by `:158, :174`, shown via `setVis(...,3)` at `:471`).
  - Python balanced-delimiter/string/comment scan of `MatchCards.swift`: OK (not a Swift compiler; parse/type-check **PENDING MAC**).
- **Re-verification pending:** Mac compile `xcrun swiftc -parse Sources/*.swift`, simulator rebuild, focus card → focus right-hand button → screenshot showing info panel gone, `dg.log` no `WB_CommonDialogue` leftover. **PENDING MAC.**

### 3.2 Bug 2 — HEAVENHELL coin flip could stall card use forever when `WB_CoinFlip` missing

- **File:** `Sources/MatchFlowUI.swift`, `MatchCoinFlipController.flip` (patched lines **267–272, 274, 278–280**; file 345 lines, was 339).
- **Symptom / root cause:** original `MatchFlowUI.swift:267` did `let v = h.addComponent("WB_CoinFlip")` with no nil handling; if the component failed to load, `flipScope` stayed `nil`, `tickFrame` returned immediately, and a repeating `Timer` (30 Hz) was still scheduled. Its closure (`guard let self = self, let v = self.flipScope else { return }`) never called `stop()`, never cleared `onDone`, and never invoked the completion. In `MatchUI.swift:1141-1154` (HEAVENHELL) `cardCommit` returns early and relies on the callback for `finishCardReaction`/`cardUseFinished`; so a missing `WB_CoinFlip` left `cardBusy = true`, the hand closed, and the match permanently stalled (plus a repeating timer leak).
- **Fix applied** (exact lines):
  ```swift
  guard let v = h.addComponent("WB_CoinFlip") else {
      dgLog("Match: coin flip widget missing WB_CoinFlip -> front\n")
      self.onDone = nil
      onDone(true)
      return
  }
  flipScope = v
  if let b = h.button(in: v, named: "Button_24") {
      b.onPress = { [weak self] in self?.hit = true }
  }
  ...
  timer?.invalidate()
  timer = Timer.scheduledTimer(withTimeInterval: 1.0 / 30.0, repeats: true) { [weak self] t in
      guard let self = self, let v = self.flipScope else { t.invalidate(); return }
  ```
  This mirrors the existing missing-host fallback (`guard let h = host else { onDone(true); return }`, `:259`): front/water default, no leaked timer. `timer?.invalidate()` before rescheduling also prevents overlapping timers on repeated flips; the closure self-invalidates if the flip scope disappeared. `cancelForExit()` (`:334-344`) already invalidates the timer and removes scopes.
- **Static re-verification:**
  - Diff `native/Sources/MatchFlowUI.swift` vs `Sources/MatchFlowUI.swift`: three hunks only (original 267 → 267–272; original 269 → 274; original 273–274 → 278–280); later line numbers shift by +6 (`tickFrame` 301, `stop` 310, `cancelForExit` 334).
  - `WB_CoinFlip.json` exists in `Resources/wb` with `Image_Flipbook`/`Button_24`; `WB_CoinFlipResult.json` has `Image_Coin` and `Start` anim; `WB_PaperFlipbook.json` exists. Image assets referenced (`t_coinflip_a_0001…0018`, `t_coinflip_i_typea`, `t_coinflip_i_typeb` at `MatchFlowUI.swift:251-253, 319`) are **not checkable here** because `Resources/img` is absent → **PENDING MAC/full host** (if images are missing on Mac, controller still completes via existing fallback behavior, but visual should be logged).
  - Python delimiter/string/comment scan of `MatchFlowUI.swift`: OK (not a Swift compiler; parse/type-check **PENDING MAC**).
- **Re-verification pending:** Mac compile/rebuild; HEAVENHELL card via `DG_DEAL` in simulator, verify `Match: coin stopped frame=… front=…` / `Match: heavenhell …` / `Match: cardUseFinished …` and no stall; screenshot coin flip + result. **PENDING MAC.**

### 3.3 Investigated and deliberately NOT patched

- **Scoped `find` self-match suspicion (corrected, not a bug):** `WBView.swift:1472-1475` scoped `find(_ scope:, _ name:)` returns `scope` itself if `scope.node.name == name`. Therefore `MatchCards.swift:471 h.setVis(panel, "WB_CommonDialogue", 3)` does affect the panel node itself and makes it visible; and `MatchCards.swift:158/174` `setVis(s, "WB_CommonDialogue", 1)` hides the descendant. No change made.
- **Transient `taken` flip in `drinkPickNext` (benign, not patched):** `MatchUI.swift:1319-1320` sets `G.glass[at].taken = WHO_PLAYER` then immediately `WHO_NONE`, before `takeGlass` `:1321`, and finally `WHO_PLAYER` after 0.36s `:1323`. Final state is correct and the temporary `WHO_NONE` lets TWOHAND pick a second distinct glass because `pickGlass` filters `taken == WHO_NONE` (`:2537`). Runtime ordering check remains **PENDING MAC**.
- **`statusPressed()` / `gameMenuOpen()`:** left as-is; U14 pause menu is an unimplemented unit, not a minimal U17 fix; reported as gap.

---

## 4. Remaining gaps / unreachable items on this host

1. **All runtime evidence is PENDING MAC:** no compile, launch, simulator screenshots, visual review, or `dg.log` from this Windows host. The two patches are unbuilt and untested at runtime.
2. **U14 MENU pause (`WB_GameMenu`)**: `MatchUI.swift:587-589 gameMenuOpen()` is an empty stub; `menuPressed()` `:577-580` / `statusPressed()` `:582-584` only log. `WB_GameMenu` / `WB_GameMenu_OpenButton` WB JSON exist but are not instantiated. Pause/resume, title confirm, and menu Settings are unreachable until U14 is implemented.
3. **U13 runtime evidence absent**: no prior U13 screenshots/logs in this workspace; growth overlay (`WB_LevelUpOk`, `WB_GameOver_StatusUp`, `WB_GameOver_Gauge`) and `sync_progress` behavior can only be statically confirmed → **PENDING MAC**.
4. **Missing image assets in workspace**: `Resources/img` (and `fonts/bar/frames`) absent, so texture existence/render for coin flip (`t_coinflip_a_*`, `t_coinflip_i_typea/b`), cards, bottles, glasses, and guide icons cannot be verified here; `Res.shared.image(asset:)` (`Core.swift:109-126`) loads `resRoot/img/<norm>.png`. Full-host/Mac **PENDING**.
5. **FamTrickHelp overlay**: `MatchUI.swift:2423-2443` constructs `WB_MainGame_FamTrickHelpDialog` (`SuggestFamRule`/`Dialogue`, `OkButton`), but `SESSION_CONTEXT.md:77` records that this overlay was not visible in prior U12 runs (known gap). Needs Mac render check; not fixed here (no render evidence to locate cause).
6. **`rule_change() == false` branch simplified** (`SESSION_CONTEXT.md:77-78`): code exists (`MatchUI.swift:2361-2367` error + re-enable after 0.5s) but acknowledged simplified; runtime check pending.
7. **Original 3D board liquid/glow + card film `SkillMovie` stand-ins**: disclosed approximations (`MatchUI.swift:1040` comment; `SESSION_CONTEXT.md:79-80`); reference-frame comparison (`/var/jb/tmp/goddess/vr/`, `refshots/`) is **PENDING MAC** (reference frames are on phone/full host).
8. **Card reachability in sim**: all 10 trick cards are statically routed through `cardCommit` `:1096-1163`, but natural RNG may not surface all of them in one run; Mac checklist uses `DG_DEAL` to force each type (0–9) and `DG_PICK` for glass cards. Unreachable in sim without hooks: none identified in code, but runtime must confirm each.
9. **Device-only concerns** (Metal performance/first-frame timing, real touch) are out of scope for simulator; covered by U18/U19 on device.
10. **Phone paths** (`/var/jb/...`) used by helper scripts are reference only; helper scripts (`v12matchtest.sh`, `simrun.sh`, `fetchshot.sh`, `v12uitest.sh`, `shot.sh`) are not present in this Windows workspace, so their exact internals are unverified here — use the direct commands below and/or inspect them on the Mac host.

---

## 5. Mac simulator end-to-end verification checklist — ALL ITEMS **PENDING MAC**

> Run on the full Mac build host `/Users/runner/gd/native2` (has Xcode/simulator and full `Resources/`). Do **not** claim any item below until actually observed and logged. Copy this section's results/screenshots/log excerpts into this report afterwards.

### 5.1 Sync, parse, build (PENDING MAC)
On the phone/main host (if sources only changed here) or via repo sync, stage the two modified files + full tree onto the Mac host:
```sh
# from phone / source host (reference path)
cd /var/jb/tmp/goddess/native && tar cf - Sources Info.plist build.sh package.sh Resources \
  | /var/jb/tmp/opencode/bin/macssh 'tar xf - -C /Users/runner/gd/native2'
```
On the Mac host:
```sh
ssh mac 'cd /Users/runner/gd/native2 && xcrun swiftc -parse Sources/*.swift'   # expect rc=0, no diagnostics
ssh mac 'cd /Users/runner/gd/native2 && sh build.sh simulator'                 # expect rc=0, record "built ..." app path
```
(If `build.sh simulator` outputs the `.app` path, use it below; `context/status.md:7` references `/Users/runner/gd/native2/build/simulator`.)

### 5.2 Launch / screenshot / log capture basics (PENDING MAC)
```sh
# booted simulator (replace "booted" with device UDID if multiple are booted)
xcrun simctl terminate booted com.pukey.drunkengoddessreflux || true
SHOT_DIR=/Users/runner/gd/native2/shots/u17; mkdir -p "$SHOT_DIR"
# Launch with env hooks passed through simctl:
SIMCTL_CHILD_DG_SCREEN=match SIMCTL_CHILD_DG_INSTANT=1 \
  xcrun simctl launch --terminate-running-process booted com.pukey.drunkengoddessreflux
# Screenshot at time T:
xcrun simctl io booted screenshot "$SHOT_DIR/u17_01.png"
# dg.log (written by dgLog to NSTemporaryDirectory()/dg.log, BarRenderer.swift:8-17):
DATA=$(xcrun simctl get_app_container booted com.pukey.drunkengoddessreflux data)
cat "$DATA/tmp/dg.log"
# or unified log:
xcrun simctl spawn booted log show --last 3m --predicate 'eventMessage CONTAINS "DGLOG"' --style compact
```
Existing Mac helpers (inspect before use; signature from `context/status.md:14`): `sh /Users/runner/gd/native2/shot.sh <screen> <step> out <wait> | base64 -d > shot.png`. Env-driven hooks may require a wrapper or direct `simctl launch` as above.

### 5.3 Scenario runs and expected evidence (each PENDING MAC)

Record for every run: command, screenshot filename, the relevant `dg.log` excerpt, and PASS/FAIL + visual notes. Expected log fragments below are from source (not observed).

| Run | Launch env (prefix each with `SIMCTL_CHILD_`) | Steps / screenshots to capture | Expected `dg.log` (from source) / checks | Status |
|---|---|---|---|---|
| R1 Entry + bottles | `DG_SCREEN=match DG_INSTANT=1 DG_BOTTLE=change,lock DG_BOTTLE_GAP=1.5 DG_LEVEL=1 DG_COINS=20` | 0.5s HUD; 1.5s tray; 2.5s after reroll; 4s lock-in/shuffle; 6s hand or drink | `Match: setup level=1 …`; `Match: bottles turn=…`; `Match: tray down special=…`; `Match: bottles ready base=… special=… maxsame=… bonus=…`; `Match: choice open ok=…`; after change: `Match: reroll ok=…` + `SE LoseCoins` + `tray down … rerolls=1`; after lock: `Match: lock_in bonus=…`; `Match: SE PutGlass`; no `Match: WB_MainGame screen missing`, no `BarStageView unavailable` | PENDING MAC |
| R2 Bottle hand-check + cancel | `DG_SCREEN=match DG_INSTANT=1` with scripted taps on HUD hand/status or `DG_BOTTLE` + inspect controls; verify `StatusCheckButton` only logs (U14 gap not claimed) | screenshot hand-check open + closed | `Match: bottles hand check closed phase=…`; check no blank/stale overlay | PENDING MAC |
| R3 Hand + info panel focus bug | `DG_SCREEN=match DG_INSTANT=1 DG_MATCHPHASE=cards DG_DEAL=0,1,4,8 DG_RANK=2 DG_FOCUS=0` | screenshot focused card 0 with info panel; then tap right-hand `NavButton` / HUD `GameMenuOpenButton` (or use `xcrun simctl io` / remote touch) and screenshot after focus leaves cards | `Match: hand open cards=4 vm=4 … present=true`; `Match: hand ready …`; `Match: hand after-focus … panel=[… vis=3 …]`; after focus leaves, `panel=… vis=1 … hid=true` (Bug 1 re-verified) | PENDING MAC |
| R4 Card: CHECK | `DG_MATCHPHASE=cards DG_DEAL=0 DG_RANK=2 DG_ALC=0 DG_PICK=0 DG_PICK_DELAY=0.5` | guide screenshot at pick; card FX screenshot; hand closed/drink start | `Match: pickGlass allowed=…`; `Match: guide=…`; `Match: SE SelectGlass glass=0`; `Match: OnCard idx=0 type=0 …`; `Match: useCard start idx=0 type=0`; `Match: card committed type=0 …`; `Match: check opened glass=0 known=true …`; (optional `check extra success`); `Match: reaction CS_Trick_Check_Reaction …`; `Match: cardUseFinished type=0 …` | PENDING MAC |
| R5 Card: TWOHAND | `DG_DEAL=1 DG_RANK=3 DG_PICK=0 DG_PICK_DELAY=0.4` (plus second pick auto `DG_PICK`? `DG_PICK` fires once per `pickGlass` call; use default auto or two runs; see note) | two glass picks at drink (left hand, then second), cheers halved ABV screenshot | `Match: twohand armed halve=…%`; `Match: card committed type=1 …`; `Match: drink start … two=true`; two `Match: you take glass[k]=…`; `Match: drink calc … glasses=2 half=[…]`; `Match: drinks applied …` | PENDING MAC |
| R6 Card: COOLOFF / BLESSING / BELL / BREAK / DOPING / RESET | separate runs `DG_DEAL=<type> DG_RANK=0..3` (BLESSING/BREAK need `DG_PICK=0`); e.g. `DG_DEAL=2`, `DG_DEAL=3 DG_PICK=0`, `DG_DEAL=4`, `DG_DEAL=5 DG_PICK=0`, `DG_DEAL=6`, `DG_DEAL=9` | card film/use, FX (`PF_TRICKEFFECT_THUNDER_A`/`HAMMER_A`), hand reopens or closes as expected | `Match: cooloff p_alc=… uses=…`; `Match: blessing glass=0 abv=…`; `Match: bell rank=… pct=… success=…`; `SE Trick_Breakthrough_Shatter …`; `Match: doping armed rank=…`; `Match: reset extraChecks=…`; then `Match: cardUseFinished …` (no stuck cardBusy) | PENDING MAC |
| R7 Card: HEAVENHELL | `DG_DEAL=7 DG_RANK=0 DG_PICK=0` (try ranks 0–3; optional `DG_NOAUTO` for manual coin stop) | screenshot coin flip + `WB_CoinFlipResult`; verify `WB_CoinFlip` renders and callback completes | `Match: pickGlass …`; `Match: card committed type=7 …`; `Match: coin stopped frame=… front=…`; `Match: heavenhell front=… glass=0 …`; `Match: reaction CS_Trick_HeavenHell_Reaction …`; `Match: cardUseFinished type=7 …`; also test missing-widget fallback only if `WB_CoinFlip` load failure known (`Match: coin flip widget missing WB_CoinFlip -> front`) | PENDING MAC |
| R8 Card: PUKEYKISS | `DG_DEAL=8 DG_RANK=1` | verify film skipped, drink kiss post-cheer, fragment/result | `Match: pukey armed rank=1 now=true`; `Match: card committed type=8 …`; `Match: talk CS_Battle_Trick_PukeyKiss_AfterCheer rank=1`; `Match: drinks applied … fragment=…` | PENDING MAC |
| R9 Result + growth non-over + retry/next | `DG_SCREEN=match DG_INSTANT=1 DG_RESULT=1 DG_GROWTH_SKIP=1 DG_OK=1` (win path, forced at `MatchUI.swift:382-394`; use a fresh process per scenario because `DG_RESULT`/seed hooks are read once). Also test `DG_RESULT=2 DG_LIVES=1` (lose, lives→0) and `DG_RESULT=3` (draw) in separate launches. | screenshot drink result/forced end state, growth gauge/level-up overlay (`WB_GameOver_Gauge`, `WB_GameOver_StatusUp`, `WB_LevelUpOk`), after OK; next match screen | `Match: debug forced result=1 …`; `DG: round over, result 1 …`; `Match: victory coins=+…`; `Match: SearchSetup(true) …`; `Growth: open bOver=false …`; `Growth: apply_xp …`; `Growth: WB_LevelUpOk open …`; `Growth: closed (non-over) …`; `Match: result win -> next match (Search stand-in)` (lose: `Match: SearchSetup(false) lives=…` + `Match: result lose -> next match (Search stand-in)`; draw: `Match: draw coins=+… -> RestartMainGame`); no black screen | PENDING MAC |
| R10 Game over + over-choice retry/title | `DG_SCREEN=match DG_INSTANT=1 DG_RESULT=2 DG_LIVES=0 DG_CHOICE=right` (rematch) and a separate run with `DG_CHOICE=left` (title) | screenshot `WB_GameOver` + `WB_Choise` over-choice; verify title and rematch destinations | `Match: debug forced result=2 …`; `DG: round over, result 2 …`; `Match: game over ending=1 lives=0 …`; `Growth: open bOver=true …`; `Growth: WB_Choise open ok=true … left=<SYS_05BTN_END_000> right=<SYS_05BTN_TTL_000> bLeftOnly=false`; `Growth: debug choice press right=true/false`; `Growth: over picked result=2` (right) → `Match: result over result=2 -> rematch` → new match start (`Match: setup …`); left → `Growth: over picked result=1` → `Match: result over result=1 -> title` → title visible (`showTitle`) | PENDING MAC |
| R11 Draw + FamRule + View Hand | `DG_MATCHPHASE=famRule DG_FAM=help,viewhand,back,change,accept DG_FAM_GAP=1.8 DG_FAM_DELAY=0.8` (and separate run `…change` first, then run `accept` via `DG_FAM=change,accept`); ensure `G.gauge≥3` or `DG_GAUGE=3` | screenshots: draw overlay `WB_MainGame_DrawCard`, discard, FamRule suggestion (`WB_MainGame_SuggestFamRule` + `Dialogue`), choice `WB_Choise`, View Hand `WB_MainGame_StatusCheck` + read-only hand, after back suggestion restored, after accept rule HUD; FamTrickHelp overlay screenshot | `Match: draw cards was=… new=…`; `Match: discard enter …`; `Match: end_turn … due=true …`; `Match: FamRule begin …`; `Match: FamRule suggestion shown …`; `Match: FamRule choice open ok=true …`; `Match: LoadingPause open cards=… readOnly=true …`; `Match: LoadingPause closed …`; `Match: FamRule View Hand back -> suggestion shown=true choice=true`; `Match: FamRule change ok=…`; `Match: FamRule accept …`; `Match: FamRule suggestion + choice closed`; `DG: new rule …`; `Match: eyes glow end`; then `Match: bottles turn=…` again | PENDING MAC |
| R12 Pause menu (U14 gap expected) | any match run; tap `WB_GameMenu_OpenButton` / hand `GameMenuOpenButton` | screenshot; expect only log, **no** `WB_GameMenu` overlay (known U14 gap) | `Match: GameMenuOpenButton pressed phase=…` (and `Match: StatusCheckButton pressed phase=…` if pressed) | GAP (U14) |

Notes for the Mac runner:
- `DG_PICK` is consumed each time `pickGlass` opens (`MatchUI.swift:2570-2575`), so a TWOHAND run with two sequential pickGlass calls needs either `DG_PICK` unset (manual/remote touch) or a scripted second action; alternatively test TWOHAND by tapping glasses in the simulator.
- Hand progress is timer-driven (`after`), so use `DG_INSTANT=1` for fast runs and normal speed for screenshots of animation beats. Screenshots must be taken after the relevant scene has actually rendered; verify no black/blank frames and no stale overlays.
- Ensure no `Match: … missing`/`unavailable` warnings appear in `dg.log` except expected disclosed gaps.
- After the Mac run, update this report: add simulator device/iOS version, build rc, screenshot list/paths, `dg.log` excerpts, per-beat PASS/FAIL, and any new bugs found with exact `file:line` fixes + re-run.

---

## 6. Static verification commands actually run on this Windows host

| Command / check | Result |
|---|---|
| `Get-Command swift, swiftc, xcrun -ErrorAction SilentlyContinue` | no output (unavailable) |
| `python --version` / `node --version` | Python 3.12.10 / v22.24.0 |
| Python delimiter/string/comment balance scan on `Sources/{MatchUI,MatchCards,MatchFlowUI,MatchWorld,Rules,WBView}.swift` | `OK` for all 6 files (not a Swift parser) |
| Python `difflib` diff `native/Sources/*` vs `Sources/*` | only `MatchCards.swift` (orig 435 → new 435–443, +8 lines) and `MatchFlowUI.swift` (orig 267→267–272, 269→274, 273–274→278–280, +6 lines) changed; `MatchUI.swift`, `MatchWorld.swift`, `Rules.swift`, `WBView.swift`, `Flow.swift` byte-identical |
| Python WB reference check across `Resources/wb/*.json` | 99 WB JSON; all component names used by match/flow sources exist (0 missing); lit `uiT`/`sysT` keys used in match files exist in `Resources/text/UI.json` (0 missing) |
| WB node/anim spot checks (Python) | `WB_MainGame`, `WB_Coin`, `WB_MainGame_RountTurnCount`, `WB_MainGame_CurrentFamRule`, `WB_MainGame_SelectGlassGuide`, `WB_MainGame_DrinkDeckBonus`, `WB_MainGame_DrinkResult` (+ `_Number`), `WB_MainGame_SuggestFamRule`, `WB_CommonDialogue`, `WB_MainGame_FamTrickHelpDialog`, `WB_Common_TrickCancelButton`, `WB_Choise`, `WB_ChoiseHandItem_Right`, `WB_MainGame_BeforeStart_V2`, `WB_MainGame_SkillCard`, `WB_MainGame_SkillCard_Draw`, `WB_MainGame_DrawCard`, `WB_GameOver`, `WB_GameOver_Gauge`, `WB_GameOver_StatusUp`, `WB_LevelUpOk`, `WB_MainGame_StatusCheck`, `WB_MainGame_StatusCheckButton`, `WB_MainGame_HandCheckButton`, `WB_Common_TrickCancelButton`, `WB_CoinFlip`, `WB_CoinFlipResult`, `WB_PaperFlipbook`, `WB_GameMenu` (`Exit`/`In`/`Out`), etc. present |
| `xcrun swiftc -parse Sources/*.swift` | **PENDING MAC** (not available on Windows) |
| Simulator build / runs / screenshots / `dg.log` | **PENDING MAC** |

---

*Report saved incrementally by agent-4 (U17, Windows RDP). No phone task/progress files were touched and `set-progress.sh` was not called. The main agent must execute §5 on the Mac full host before accepting U17.*
