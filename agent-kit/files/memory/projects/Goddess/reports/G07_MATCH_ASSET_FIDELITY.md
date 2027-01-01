# G07 — Match + asset fidelity residue

- **Unit:** G07 (overall-fidelity package; not part of the v1.2 20-unit / F-series ledger)
- **Agent:** coding agent (Windows RDP host `agent-3`, workspace `C:\agent-kit`, no Xcode/simulator/device)
- **Report:** `G07_MATCH_ASSET_FIDELITY.md`
- **Date:** 2026-12-26 (UTC)
- **Verdict:** source edits applied and statically parsed; **`xcrun swiftc -parse`, simulator build/E2E and screenshots are PENDING MAC** (no Swift/Xcode toolchain exists on this host).

## 1. Summary

Four Swift source files were edited with minimal, C++/JSON-evidenced changes:

| File | Lines | Change |
|---|---|---|
| `Sources/MatchFlowUI.swift` | 161–317 | Replaced the old card-film stand-in controller with the real `WB_MainGame_RunSkill` widget lifecycle from `DGMatch.cpp` `FrontFilm` (`Fade`/`Start`/`Finish`, `DarkFade`, Skip padding shift, `WB_Common_TrickCancelButton` Back, `Film0` fade tail). Card art remains a logged stand-in because the movie media is not in the package. |
| `Sources/MatchUI.swift` | 228, 1296–1300, 2983–2984, 2994–2995, 3020–3027, 3043–3051 | Wired `MatchFilmController.onFilmFade` to `filmFade`; `cancelAll` stops `wallLoop`; `pickGlass` shows HUD `StatusCheckButton` only when `!cancel` and hides it on finish; starts/stops bottle-wall pulse via `wallLoop`; logs the C++ `Board()->Drink` / `Board()->Front` hover/leave requests as ADGBoard stand-ins. |
| `Sources/BarView.swift` | 181–186, 553–564 | Added `wallLoop`/`wallT` and computed `state.wallK` per `DGMatch.cpp:325-330` `WallGlow` (0.5 s curve `.3 -> 1 -> .3`), reset on loop start/stop, gated by `Settings.shared.specialEffect`. |
| `Sources/BarRenderer.swift` | 124–125, 1198–1202 | Added `BarDrawState.wallK` (default 1) and applied it to `bottlelight_Inst` tint in `drawList` for MainGame mode after the existing `backPaleMG` adjustment. |

Key findings on the carried-forward disclosures:

- **`T2DArray_Choise_*` hands: resolved / disclosure stale.** 15 exported frames are in the manifest (`Resources/img/t_choise_no_00..05.png`, `wait_00..03.png`, `yes_00..04.png`), `WB_Choise.json` `Hand_R`/`Hand_L` carry `Texture2DArray_Choise_Wait`, and `WBView` hand animation (`WBView.swift:72-78, 971-1007, 1572, 1688-1692`) already drives `Choise_Yes`/`Choise_No`/`Choise_Wait` from `MatchCards.swift:128,348` and `MatchFlowUI.swift:122,137-146`.
- **`T_Num_10`: present / disclosure stale.** `Resources/img/t_num_10.png` (25,058 B in manifest) and loaded by `BarView.swift:348` for the glass marker.
- **`t_maingame_runskillframe.png`: present.** `Resources/img/t_maingame_runskillframe.png` (388,299 B in manifest), referenced by `WB_Common_Frame.json` / `WB_GameOver.json` (not a match-scene gap).
- **`MP_MainGame_Runskill` and `Player/T_PLAYER_*.mp4`: PENDING ASSET.** 0 hits in the manifest; the 62 `.mp4` entries are only `Resources/bar/movies/{Event,Fam}`. Implemented explicit missing-media handling (real widget+anims, card-art stand-in logged).
- **`DG_Pick` screen JSON: PENDING ASSET (non-blocking).** 0 references in any `Resources/wb/*.json`; C++ registers `UDGPick` in code (`DGSearch.cpp:39`) and builds its `B0..B11` buttons at runtime (`DGStage.cpp:116-140`). Port keeps the equivalent world-space glass hit test + `SelectGlassGuide` label and now logs/reports the missing 3D board feedback.
- **`M_UI_BurnFireField` and `MI_Boot_Fam_ChromaKey`: PENDING ASSET.** 0 hits each in the manifest; only referenced by `WB_CardBurnFX.json` (FireField image, G06 scope) and `WB_Boot.json` (Boot Fam image) respectively; no match Swift code references them. No fake substitution added.
- **`rule_change()==false`: no divergence found, no code changed.** `Rules.swift:1057-1067` is line-for-line equivalent to `DGRules.cpp:607-618` (always returns true); Swift's retained `else` branch (`MatchUI.swift:2615-2627`) mirrors `DGMatch.cpp:495-496`.
- **Board 3D VFX/liquid/eyes/bubbles/widgets: residual gap disclosed (not faked).** Static board geometry (`SM_Board01`, tubes, eye spheres, liquid planes) exists in `bar_layout.json` and is drawn as static actors by `BarRenderer.buildScene`, but `ADGBoard`'s runtime widget components (`WB_MainGame_Board*`), eye glow/halo material animation (`M_DG_Eye`/`M_DG_EyeHalo`), liquid material params + 48 bubbles (`M_DG_Bubble`), and board flip/slide/shake/tilt/count-up are not implemented in the Swift port. Handled with truthful logs + documentation below.

## 2. Scope and constraints observed

- Owned G07 only. Did **not** touch `task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`, queue/current-task files; no progress script was present or called. No files were created outside `C:\agent-kit` (except Python packages installed into the host Python environment).
- Did not alter U14 game-menu functions or U17 rule math (`Rules.swift` unchanged).
- Preserved U17 debug hooks: `DG_PICK`/`DG_PICK_DELAY` (`MatchUI.swift:3004-3009`), `DG_INSTANT` via `dgFast` (`Flow.swift:12`), `DG_WALLB`/`DG_BPALE` (`BarRenderer.swift:302,325`), `DG_HIDE` etc.
- No GitHub repo creation/push/upload; no secrets written.
- Windows verification is static only; all runtime claims below are marked **PENDING MAC**.

### Reference files consulted

- F-series task specs in `tasks/F04_match_gaps.md`, `tasks/F09_gap_register.md`, `tasks/F11_match_rules_effects_audit.md`, `tasks/F14_match_asset_audit.md` (the named report files `F04_MATCH_GAPS.md`, `F09_GAP_REGISTER.md`, `F11_MATCH_RULES_EFFECTS_AUDIT.md`, `F14_MATCH_ASSET_AUDIT.md` are not present in this workspace; `tasks/` specs + current sources were used).
- C++: `reference/reflux-player/Player/Source/DrunkenGoddess/DGMatch.cpp`, `DGMatchUI.cpp/.h`, `DGRules.cpp`, `DGStage.cpp/.h`, `DGSearch.cpp`, `DGDirector.h`.
- Data: `Resources/wb/*.json` (99 files), `Resources/data/**`, `reference/resources-manifest.txt` (1,372 entries), `reference/bar-json/{bar_assets,bar_layout,bar_meta,bar_orig_mats,bar_walk}.json`.
- Swift: `Sources/MatchFlowUI.swift`, `MatchUI.swift`, `MatchCards.swift`, `MatchWorld.swift`, `WBView.swift`, `WB.swift`, `BarView.swift`, `BarRenderer.swift`, `BarData.swift`, `Rules.swift`, `Flow.swift`.

## 3. Gap table (evidence → before → after)

| ID | Gap / disclosure | Original expectation (evidence) | Before in Swift | Status after G07 | Asset availability |
|---|---|---|---|---|---|
| G07-1 | Card film movie `MP_MainGame_Runskill` / `Player/T_PLAYER_*.mp4` | `DGMatch.cpp:334,348-350` `SkillMovie` → `FrontFilm("Player/T_PLAYER_"+BattleMovie[T], …, true)`; `WB_MainGame_RunSkill.json` defaults `MediaPlayer=/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill` | Old controller showed only card icon stand-in, no RunSkill widget | Real `WB_MainGame_RunSkill` widget + Fade/Start/Finish lifecycle implemented; movie media absent → explicit logged art stand-in (`MatchFlowUI.swift:237-249,261-263,274`) | **PENDING ASSET**: 0 `MP_MainGame_Runskill`, 0 `T_PLAYER_*.mp4` in manifest |
| G07-2 | RunSkill widget lifecycle (`WB_MainGame_RunSkill.json` present but unused) | `DGMatch.cpp:338-346,350-353`: Overlay, hide `MovieBackScaleBox`/`MovieDialogue`, Skip button, `DarkFade` op 1, Skip padding Right 430/Bottom 170, TrickCancelButton at (-190,-170), `Fade`, `Start` speed `3/Len`, `Finish` at `Len*.75`, end at `Half+.94` | Only a stand-in view; no FW widget, no animations, no card Back button | **FIXED (source)** — `MatchFlowUI.swift:201-275` (see §4.1); runtime PENDING MAC | JSON + `WB_Common_TrickCancelButton.json` + `WB_Common_SkipButton.json` present |
| G07-3 | `Film0` black transition tails not driven by card film | `DGMatch.cpp:350,353`: `Film0.To(0,0)` on open; end `bBlack = !bEnd && !bSkip`, `Film0.To(1, bBlack ? .03 : .25)`, wait `.05/.25` | `MatchUI` had film layer but film controller did not call it | **FIXED (source)** — `MatchUI.swift:1298` wires `onFilmFade` to `filmFade`; `MatchFlowUI.swift:266,283-292` call it on open/end; existing `cardCommit`/`cancelCardUse` clear film (`MatchUI.swift:1343,1445`) | n/a |
| G07-4 | Card Back path during film (`WB_Common_TrickCancelButton`) | `DGMatch.cpp:344-346`: Back beside Skip; `bCardBack=true`, `*bEnd=true` (cancel skill, stays in hand) | No Back button; only Skip | **FIXED (source)** — `MatchFlowUI.swift:224-258` builds Back tree at `(1510,850,220,60)`, `endFilm(byButton:true, back:true)` → `cancelledBack` → `cardFilmThenUse` calls `cancelCardUse` (`MatchUI.swift:1300-1310`) | JSON present |
| G07-5 | `DG_Pick` WB widget absent | `DGMatch.cpp:360-364`: `Open("DG_Pick",15)`, `UDGPick` runtime-built `B0..B11` world-projected invisible buttons (`DGStage.cpp:117-140`) | World-space glass hit test + `SelectGlassGuide` label fallback | Kept safe fallback (behaviorally equivalent hit test in `MatchWorld.swift:661`); documented missing JSON (`MatchUI.swift:2963`); **no fake widget** | **PENDING ASSET** (0 JSON references; code-registered screen) |
| G07-6 | `StatusCheckButton` shown during cancellable/card glass pick | `DGMatch.cpp:365`: `Show("StatusCheckButton", Mode==EMatch && !bCancel && !FreeGlass.Num())`; `369`: `Show(..., false)` on finish | Always hidden (no `show` call) | **FIXED (source)** — `MatchUI.swift:2983-2984` `h.show("StatusCheckButton", !cancel)`; `3049` hides on finish (port has no FreeGlass flow) | `WB_MainGame_StatusCheckButton.json` present |
| G07-7 | Hover/leave board preview for known glass | `DGMatch.cpp:363`: OnHover `Board()->Drink(BottlePic, DrinkName)` when Match & known; OnLeave `Board()->Front()`; `369` `Front()` on finish | No-op | **STAND-IN LOGGED** — `MatchUI.swift:3020-3027` logs requested Drink (glass/drink/pic/name) and Front on leave/prev hit; `3043-3051` logs Front on finish. 3D back face not rendered (ADGBoard absent) | Board back widget JSON present; 3D board actor absent in Swift |
| G07-8 | Bottle wall light pulse while picking glass (`bWallLoop`) | `DGMatch.cpp:325-330` `WallGlow`: `WallT = fmod(WallT+Dt,.5)`, `K = Lerp(.3,1, WallT<.1 ? 1-WallT/.1 : (WallT-.1)/.4)`, MID `Param = (68.330666,16.63703,43.608406)*K` for `bottlelight_Inst`; `366` `bWallLoop = bView && !bCancel; WallT=0`; `368` off | Wall light static | **FIXED (source)** — `BarView.swift:181-186,553-564`; `BarRenderer.swift:124-125,1198-1202`; `MatchUI.swift:228,2994-2995,3044`. Relative pulse multiplied onto calibrated `wallBoost` base; Special Effects OFF → steady | `bottlelight_Inst` material present in `bar_orig_mats.json` (68 refs) |
| G07-9 | `T2DArray_Choise_*` hand assets missing (disclosure) | `WB_Choise.json` `Hand_R`/`Hand_L` `Texture2DArray=/Game/Bacchus/Art/Character/Player/Media/T2DArray_Choise_Wait`, `Loop:true`; C++ `UDGChoice` hand anims | Previously documented as missing | **RESOLVED / disclosure stale** — 15 exported frames in manifest; `WBView.swift:972-995` plays `Choise_No/Wait/Yes` via `HandAnim` maps (`WBView.swift:998-1007`); called at `MatchCards.swift:128,348`, `MatchFlowUI.swift:122,137-146`; `WBView.swift:72-78` strips `T2DArray_` prefix | 15/15 expected `t_choise_*` frames in manifest |
| G07-10 | `T_Num_10` missing (disclosure) | Glass count marker `T_Num_10` | Previously documented missing | **RESOLVED / disclosure stale** — `Resources/img/t_num_10.png` (25,058 B) present in manifest; loaded `BarView.swift:341-355` | Present |
| G07-11 | `M_UI_BurnFireField` missing | `WB_CardBurnFX.json` `FireField` Image `ResourceObject /Game/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnFireField` | Not used in matching Swift; G06 screen scope | **PENDING ASSET** documented; no fake substitution; no G07 duplicate of G06 work (`WB_CardBurnFX.json` is G06) | 0 hits in manifest |
| G07-12 | `MI_Boot_Fam_ChromaKey` missing | `WB_Boot.json` `Fam` Image `ResourceObject /Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey` | Not used in match Swift (Boot screen) | **PENDING ASSET** documented; Swift's own `ChromaKey` helper (`WBView.swift:1746`, hand/movie keying) is unrelated | 0 hits in manifest |
| G07-13 | `rule_change()==false` behavior | `DGRules.cpp:607-618`: deduct cost unconditionally, `rule_changes++`, reroll up to 8 tries, **always returns true**; `DGMatch.cpp:495-496`: `else if (bAuto) *R=2; else { SE Error; wait .5 }` then `Drop(S); continue` | `Rules.swift:1057-1067` already identical; `MatchUI.swift:2603-2627` matches `ok` and `else` rebuild path | **NO CHANGE NEEDED** — audited, verified equivalent; no divergence to fix | n/a |
| G07-14 | 3D board widgets (`WB_MainGame_Board`, `_Back`, `_Drink`, `_Score`) not rendered | `DGMatchUI.cpp:437-465`: `ADGBoard` creates `Face`/`Back` `UWidgetComponent` with `WB_MainGame_Board` / `WB_MainGame_Board_Back` (+`WB_MainGame_Board_Drink`, `WB_MainGame_Board_Score`) | Not implemented; only logs | **PENDING 3D/MAC** — board JSONs available but no world-space widget renderer; board actions logged as stand-ins (`MatchUI.swift:2494,2613,2655,2672,3024,3026,3051`) | 4 board JSONs present; 3D widgets PENDING |
| G07-15 | Board liquid tubes, slosh, 48 bubbles | `DGMatchUI.cpp:466-491,568-591,610-622`: `FLiquid` spring, `Surf/Wave/SlopeX/SlopeY` material params, `M_DG_Bubble` up to 48 bubbles per tube, burst on change | Not implemented | **PENDING ASSET/3D** — static `SM_BoardLiquid_Wave` planes from `bar_layout.json` are drawn by static scene only (`BarRenderer.swift:800-855`); no dynamic params (materials fallback: `MI_BoardLiquid_Fam/Player` → `M_DG_Lit` in `bar_assets.json` missing list; `M_DG_Bubble` absent from exported materials) | Liquid GLBs present; materials PENDING/fallback |
| G07-16 | Board eye glow/flare/halo & dim | `DGMatchUI.cpp:507-566,592-609`: `GlowBegin`/`GlowChanged`/`GlowActivate`/`GlowEnd`, `M_DG_Eye` `Emis/White`, `M_DG_EyeHalo`, pulse/halo, `Eyes->GlowBegin()` `DGMatch.cpp:489`, `GlowChanged()` `495` | Log-only stand-ins (`MatchUI.swift:2494,2613,2655,2672`) | Remains log-only; **PENDING ASSET/3D** (`M_DG_Eye`, `M_DG_EyeHalo` absent from `bar_orig_mats.json`; static eye spheres exist in layout) | Static meshes present; dynamic materials/halo PENDING |
| G07-17 | Board flip/front/slide/shake/tilt/hop/score count-up | `DGMatchUI.cpp:451-465,467-472,492-505,592-608`; `DGMatch.h:80-124` | Not implemented | **PENDING 3D** — disclosed; hover/finish `Front`/`Drink` requests logged; board stays static | n/a |
| G07-18 | Special Effects setting gating for match-world VFX | Task requirement: board effects/glow respect `Settings.specialEffect`; existing port convention `MatchWorld.swift:203-204`, `BarRenderer.swift:1236-1237,1281,1287,1307` | Wall pulse didn't exist; other VFX gated | **FIXED (source)** — wall pulse gated in `BarView.swift:558`; existing gating untouched and unchanged in behavior | n/a |
| G07-19 | `t_maingame_runskillframe.png` / `T_Num_10` frame textures | `WB_Common_Frame.json`/`WB_GameOver.json` reference `T_MainGame_RunSkillFrame`; `T_Num_10` marker | Already available | **PRESENT / no change** — both in manifest (`388,299 B` / `25,058 B`) | Present |
| G07-20 | Card cancel/cleanup timers | `DGMatch.cpp:352-353` drops skill and kills script; port needs timers cancelled on cancel/exit | Old controller cleanup partial | **FIXED (source)** — `cancelTimers`/`gen` guard (`MatchFlowUI.swift:185-199`), `dropAndDone` (`295-305`), `cancelForExit` (`307-316`), called by `MatchUI.cancelAll` (`229`) | n/a |

## 4. Source changes in detail

### 4.1 `Sources/MatchFlowUI.swift` — `MatchFilmController` (lines 161–317)

Replaced the old card-only stand-in with the real widget lifecycle from `DGMatch.cpp:335-354`:

- `present(card:bCard:total:soulSkip:done:)` (`201`):
  - `addComponent("WB_MainGame_RunSkill")` (`205`) — real overlay JSON, z-order handled by the existing HUD component stack (`WB_MainGame` HUD remains host).
  - Hides `MovieBackScaleBox` and `MovieDialogue` (`216-217`); `Image` hidden until "open" (`219`, then `263` sets `HitTestInvisible` equivalent `3`).
  - `!bCard && soulSkip` hides `SkipButton` (`220`) — matches C++ comment "that one skips the whole swallowing".
  - `SkipButton` `onPress` → `endFilm(byButton: true, back: false)` (`221-223`).
  - **Card branch** (`224-259`):
    - `DarkFade` → `HitTestInvisible` (`3`) and `RenderOpacity = 1` (`226-227`), matching C++ `SetVisibility(HitTestInvisible); SetRenderOpacity(1)`.
    - `SkipButton` slot `Padding.Right = 430` (`190 + 240`), `Padding.Bottom = 170` (`229-236`), then `relayout()` (`260`).
    - Card art stand-in `UIImageView` (aspect-fit, 450×800 at `(735,150)`) inserted immediately **below `DarkFade`** so Skip/Back and fades draw over it (`237-249`); `c.icon` is `MatchCardVM.icon`.
    - `WB_Common_TrickCancelButton` at `(1510, 850, 220, 60)` (bottom-right, equivalent to `AtCorner(-190,-170)` at 1920×1080 stage) with its `SkipButton` → `endFilm(byButton: true, back: true)` (`250-258`). `Back` sets `cancelledBack = true`; `dropAndDone` passes it to the completion so `cardFilmThenUse` calls `cancelCardUse` instead of `cardCommit`.
  - Timing stand-in: `len = bCard ? max(total, 0.35) : 0.25` (`212`), `half = len * 0.75` (`213`), `endAt = dgFast ? len : half + 0.94` (`214`). Caller passes `total: dgFast ? 0.45 : 0.9` (`MatchUI.swift:1300`). This mirrors C++ `Half = Len*.75`, `End = Half + .94`, and `Speed > 1 && Now > T0 + 1` fast path via `dgFast`. Since the movie is missing there is no `GetDuration()`, so `Len` is the scaled stand-in length; `Start` speed `3/len` makes `Start`'s 2.25 s animation last exactly `half`.
  - Animations: `play("Fade", scope: v)` (`264`, 0.5 s `DarkFade` 1→0), `play("Start", scope: v, speed: 3/len)` (`265`), `play("Finish", scope: s)` at `half` (`269-272`, `Dark` 0.3→0, `BackgroundBlur_27` 3.5→0, `DarkFade` 0→1 inside 0.933 s), `onFilmFade?(0, 0)` clears `Film0` on open (`266`).
  - End: `after(endAt) → endFilm(byButton:false, back:false)` (`273`); `endFilm` computes `bBlack = !byButton`, `dur = bBlack ? .03 : .25`, calls `onFilmFade?(1, dur)`, then drops after `.05` / `.25` (`278-293`); `dropAndDone` removes art, cancel tree, widget scope, clears callbacks, calls completion (`295-305`).
  - Log line `Match: film card/skill … stand-in len=… half=… end=…` (`274`) makes the missing-media stand-in explicit in device logs.
  - `cancelForExit` (`307-316`) is called from `MatchUI.cancelAll` (`229`) and on repeated `present` (`203`).

No mutable shared state is retained by timers (`gen` guard), and callbacks are cleared on cancel so an exiting match cannot invoke `cardCommit`/`cancelCardUse`.

### 4.2 `Sources/MatchUI.swift`

- **Line 228** `cancelAll`: `bar?.wallLoop = false` before tearing down film/coin/pick timers (keeps bottle light steady after leaving match).
- **Line 1296–1300** `cardFilmThenUse`: creates `MatchFilmController(host:)`, sets `film.onFilmFade = { [weak self] to, dur in self?.filmFade(to, dur) }`, stores `filmCtl = film`, calls `film.present(card: vm, bCard: true, total: dgFast ? 0.45 : 0.9)`. Existing callback (`1300-1310`) unchanged: Back → `cancelCardUse`, natural/Skip end → `cardCommit`. Those functions already call `filmFade(0, 0.25)` (`1445`) and `filmFade(0, 0.30)` (`1343`), restoring the pre-G07 post-film transition.
- **Line 2983–2984** `pickGlass`: `h.show("StatusCheckButton", !cancel)` (C++ Match && !bCancel && no FreeGlass; port has no FreeGlass flow).
- **Line 2994–2995**: `barv.wallLoop = !cancel` (C++ `bWallLoop = bView && !bCancel`, Match view, no FreeGlass).
- **Line 3020–3027** `pickGlassHover`: when the hovered glass is known, logs `Match: board drink preview (stand-in, ADGBoard pending) glass=… drink=… pic=… name=…` using `MatchWorldView.bottlePic(_:)` (`MatchWorld.swift:673`) and `drinkName(_:)` (`674`); on leaving a previous glass logs `Match: board front (stand-in, ADGBoard pending)`. This preserves the C++ request state for future 3D board wiring and for Mac log checks without faking a board render.
- **Line 3043–3051** `pickGlassFinish`: `bar?.wallLoop = false` (`3044`), hides `StatusCheckButton` (`3049`), logs board front stand-in (`3051`). Guide `Out` animation and `pickCompletion` unchanged.
- `DG_PICK` / `DG_PICK_DELAY` block (`3004-3009`) untouched.

### 4.3 `Sources/BarView.swift`

- **Lines 181–186**: `var wallLoop = false { didSet { if wallLoop != oldValue { wallT = 0 } } }` and `private var wallT: Float = 0` (C++ `WallT = 0` at loop start).
- **Line 553**: `state.specialEffects = Settings.shared.specialEffect` (pre-existing; precedes the new block). **Lines 555–564**: when `wallLoop && state.specialEffects`, advances `wallT = (wallT + dt).truncatingRemainder(dividingBy: 0.5)`, computes `a = wallT < 0.1 ? 1 - wallT / 0.1 : (wallT - 0.1) / 0.4`, sets `state.wallK = 0.3 + 0.7 * a`; otherwise keeps `state.wallK = 1` and resets `wallT = 0`.
  - Matches C++ `WallGlow` curve: at `t=0` K=1, falls to .3 at `t=.1`, rises to 1 at `t=.5` (same as `Lerp(.3, 1, 1-WallT/.1)` then `(WallT-.1)/.4`). Note: original `Lerp` expression is `Lerp(.3,1, 1-WallT/.1)` which at t=0 gives 1 and t=.1 gives .3 — same as our `0.3 + 0.7 * a`.
  - **Port decision/disclosure:** C++ applies `WallGlow` regardless of the `SpecialEffect` setting; the port gates decorative match-world VFX by `Settings.shared.specialEffect` (existing convention in `MatchWorld.swift:203-204` and `BarRenderer.swift:1236-1237`). G07 follows that convention per the task requirement ("respect `Settings.specialEffect`").

### 4.4 `Sources/BarRenderer.swift`

- **Lines 124–125**: `BarDrawState.wallK: Float = 1`.
- **Lines 1198–1202** in `drawList`, after the existing `backPaleMG` block (`1191-1197`):
  `if !state.eventMode && state.wallK != 1 && d.mat.name.contains("bottlelight_Inst") { obj.tint = SIMD4(obj.tint.x * wallK, ..., obj.tint.w) }`.
  - The material tint is built at `BarRenderer.swift:630` as `(68.330666, 16.63703, 43.608406) * wallBoost`, with `wallBoost = 0.3` default (`233`, overridable `DG_WALLB` at `302`). Outside pick, `wallK = 1`, so the calibrated non-pick look is unchanged. During a non-cancel pick, the same material pulses between 30% and 100% of its calibrated base (matching the C++ relative curve `.3..1`; the port's default base `0.3` is the pre-existing art calibration, not changed here).
  - Event mode and non-`bottlelight_Inst` materials are unaffected.
  - Existing `specialEffects` post gating (`1236-1237,1281,1287,1307`) untouched.

## 5. Asset availability matrix and PENDING ASSET list

Manifest = `reference/resources-manifest.txt` (authoritative listing of the full host/phone package). Workspace-local `Resources/` on this Windows host contains only `data/`, `text/`, `wb/`; `img/`, `bar/`, `fonts/` are not present locally, so runtime loading was not tested on Windows.

| Asset / required item | Expected by (source) | Manifest result | Local workspace | Handling / status |
|---|---|---|---|---|
| `MP_MainGame_Runskill` (RunSkill media) | `WB_MainGame_RunSkill.json` defaults `MediaPlayer`; `DGMatch.cpp:334` `SkillMovie` cards | **0 hits** | absent | **PENDING ASSET** — card art stand-in below `DarkFade`, logged (`MatchFlowUI.swift:237-249,274`) |
| `Player/T_PLAYER_*.mp4` (card BattleMovie[T]) | `DGMatch.cpp:334` `SkillMovie` | **0 hits** (`T_PLAYER_*` = 20 `t_player_cheer_*.png` textures only; all 62 `.mp4` are `Resources/bar/movies/{Event,Fam}`) | absent | **PENDING ASSET** for card-film video; `CS_Trick_*` scripts run as before (not media) |
| `WB_MainGame_RunSkill.json` | `DGMatch.cpp:338` | 1 (`Resources/wb/WB_MainGame_RunSkill.json`, 3,685 B) | present | Used (`MatchFlowUI.swift:205-266`) |
| `WB_Common_TrickCancelButton.json` | `DGMatch.cpp:346,364` | 1 | present | Used (`MatchFlowUI.swift:250`, `MatchUI.swift:2985`) |
| `WB_Common_SkipButton.json` | RunSkill child | 1 | present | Used via RunSkill widget |
| `WB_MainGame_StatusCheckButton.json` | `DGMatch.cpp:365,369` | 1 | present | Used (`MatchUI.swift:2984,3049`) |
| `WB_MainGame_SelectGlassGuide.json` | `DGMatch.cpp:365` | 1 | present | Used (existing) |
| `DG_Pick` screen JSON | `DGMatch.cpp:360` `Open("DG_Pick")`; class registered `DGSearch.cpp:39`; buttons built in code `DGStage.cpp:117-140` | **0 hits** in manifest and 0 in `Resources/wb/*.json` | absent | **PENDING ASSET** (screen layout only; world-space hit-test fallback works; status logged as stand-in) |
| `T2DArray_Choise_*` (single texture array) | `WB_Choise.json` `Hand_R`/`Hand_L` | 0 as single asset | absent | **RESOLVED via exported frames** (below) |
| `Resources/img/t_choise_no_00..05.png` (6), `wait_00..03.png` (4), `yes_00..04.png` (5) | `WBView.swift:998-1007` `HandAnim` maps | **15/15 present** (e.g. `no_00` 42,013 B, `wait_00` 58,351 B, `yes_00` 53,164 B) | absent locally (full host) | Used by `WBView.handTick` via `Res.shared.image`; no G07 change needed |
| `T_Num_10` (`Resources/img/t_num_10.png`) | `BarView.swift:348` glass marker | 1 (25,058 B) | absent locally (full host) | Already loaded; disclosure stale |
| `t_maingame_runskillframe.png` | `WB_Common_Frame.json`, `WB_GameOver.json` | 1 (388,299 B) | absent locally | Present; not a match gap |
| `M_UI_BurnFireField` | `WB_CardBurnFX.json` FireField image (G06) | **0 hits** | absent | **PENDING ASSET**; not referenced in match Swift; no fake substitution |
| `MI_Boot_Fam_ChromaKey` | `WB_Boot.json` Fam image (Boot screen) | **0 hits** | absent | **PENDING ASSET**; not referenced in match Swift; no fake substitution |
| `WB_MainGame_Board.json`, `_Back.json`, `_Drink.json`, `_Score.json` | `DGMatchUI.cpp:447-449` `ADGBoard` widgets | **4 present** | `Resources/wb/` present | Present but not rendered in Swift's static 3D board → PENDING 3D board renderer |
| `M_DG_Eye`, `M_DG_EyeHalo`, `M_DG_Bubble` | `DGMatchUI.cpp:553-564,581` | **0** in `bar_orig_mats.json` (176 materials) and manifest | absent | **PENDING ASSET** for eye glow/halo and liquid bubbles; static eye spheres exist in layout |
| `M_DG_Tube`, `MI_BoardLiquid_Fam`, `MI_BoardLiquid_Player` | `bar_layout.json` board liquid/tube actors | In `reference/bar-json/bar_assets.json` `missing` (11 entries) with fallbacks `MI_Board01`, `M_DG_Lit` | fallback in renderer | Disclosed: static fallback materials used; dynamic liquid parameters not possible without original materials |
| `SM_Board01.glb`, `SM_BoardTube01.glb`, `SM_BoardLiquid_Wave.glb` | `bar_layout.json` board actors | present under `Resources/bar/pack/Game/Bacchus/Art/Enviroment/Prop/Mesh/` | absent locally | Static board geometry rendered by `BarRenderer` layout scene (`BarRenderer.swift:800-855`) |
| `Resources/bar/bar_layout.json`, `bar_assets.json`, `bar_meta.json`, `bar_orig_mats.json` | `BarData.swift:121,190` | present in manifest (copies in `reference/bar-json/`) | `Resources/bar` absent locally | Static checks used `reference/bar-json` copies; runtime PENDING MAC |

### Exact required assets to close remaining PENDING ASSET items

1. **RunSkill card movies:** original UE media package providing `MP_MainGame_Runskill` and the `Player/T_PLAYER_<BattleMovie>` movie files resolved by `DGMatch.cpp:334` (or an exported media set matching that path table). Until provided, the widget lifecycle runs with card-icon stand-in.
2. **`DG_Pick` widget JSON:** `WB_DG_Pick.json` (or layout data `B0..B11` with slot geometry) — C++ builds it in code; not required for the current hit-test flow.
3. **Board eye/halo/bubble materials:** `M_DG_Eye`, `M_DG_EyeHalo`, `M_DG_Bubble` (plus dynamic parameter contract) and original `M_DG_Tube`, `MI_BoardLiquid_Fam`, `MI_BoardLiquid_Player` materials, and a world-space widget renderer for `WB_MainGame_Board*` to reproduce `ADGBoard` faithfully.
4. **Non-match screen assets (tracked by other units):** `M_UI_BurnFireField` for G06 `WB_CardBurnFX`; `MI_Boot_Fam_ChromaKey` for the Boot screen.

## 6. Static verification (Windows only)

Environment: Windows, Python 3.12.10. `Get-Command xcrun,swiftc,swift,xcodebuild` → none found (`No Xcode/swift toolchain on Windows`). Installed via pip for static Swift syntax parsing (allowed by RDP autonomy): `tree-sitter 0.27.0`, `tree-sitter-swift 0.7.4` (`python -m pip install tree-sitter tree-sitter-swift`).

| Check | Command / method | Result |
|---|---|---|
| JSON parse (`Resources/wb`, `Resources/data`) | Python `json.load` over all `.json` | **365/365 parsed OK**, 0 bad |
| Swift syntax parse of edited files | `tree_sitter` + `tree_sitter_swift` (error/missing node walk) | `MatchFlowUI.swift` 444 lines has_error=False 0 error nodes; `MatchUI.swift` 3068 lines has_error=False 0; `BarView.swift` 762 lines has_error=False 0; `BarRenderer.swift` 1498 lines has_error=False 0 |
| Swift toolchain compile (`xcrun swiftc -parse`) | not available on Windows | **PENDING MAC** |
| Simulator build / E2E / screenshots | not available on Windows | **PENDING MAC** |
| RunSkill JSON evidence | parsed `WB_MainGame_RunSkill.json`: children `BackgroundBlur_27`, `Dark`, `MovieBackScaleBox[MovieBackImage]`, `Image`, `MovieDialogue`, `DarkFade`, `SkipButton[Padding Right 190 Bottom 170]`; anims `Fade 0.50002`, `Finish 1.00002`, `Start_Full 3.00002`, `Start 2.25002`; defaults `MediaPlayer=/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill` | matches implementation |
| WB_Choise hand evidence | parsed `Resources/wb/WB_Choise.json`: `Hand_R`/`Hand_L` `WB_PlayerAnimation`, `Texture2DArray=/Game/Bacchus/Art/Character/Player/Media/T2DArray_Choise_Wait`, `Loop=true`; `Hand_L` `RenderTransform.Scale=[-1,1]` | matches `WBView` hand code |
| Manifest asset checks | 1,372 entries; counts in §5 | e.g. `MP_MainGame_Runskill=0`, `T_PLAYER_*.mp4=0`, `DG_Pick=0`, `M_UI_BurnFireField=0`, `ChromaKey=0`, `t_choise_*=15`, `T_Num_10=1`, `t_maingame_runskillframe=1`, `WB_MainGame_Board*=4`, `.mp4=62` all under `Resources/bar/movies/{Event,Fam}` |
| `bar_layout.json` board actor evidence | Python walk over `reference/bar-json/bar_layout.json` | 310 actors; 12 `BoardPart` tags: `RuleIcon_Left/Right`, `SM_BoardTube_Left/Right` (`SM_BoardTube01`, `M_DG_Tube`), `BoardMesh` (`SM_Board01`, `MI_SRS_ScoreBoard`), `EyeHalo_Center/Left/Right` (hidden, no mats), `EyeMesh_Center/Left/Right` (`Sphere`, `M_DG_Eye`, location/scale present), `LiquidMesh_Left/Right` (`SM_BoardLiquid_Wave`, `MI_BoardLiquid_Fam/Player`); tags `Eye.Center/Left/Right`, `Liquid.Femme/You` |
| `bar_assets.json` missing list | parsed `reference/bar-json/bar_assets.json` | 11 missing material slots incl. `M_DG_Tube`→`MI_Board01`, `MI_BoardLiquid_Fam/Player`→`M_DG_Lit` |
| `bar_orig_mats.json` | parsed `reference/bar-json/bar_orig_mats.json` | 176 materials; `bottlelight_Inst` present (68 mentions), `BoardLiquid` 10; `M_DG_Eye`, `EyeHalo`, `M_DG_Bubble` absent |
| Edited file scope | directory mtimes + listing | Only `Sources/MatchFlowUI.swift`, `Sources/MatchUI.swift`, `Sources/BarView.swift`, `Sources/BarRenderer.swift` modified (2026-12-26 01:36–01:39 UTC) + this report. No progress files present (`task*.txt`/`fuction.txt`/`overall.txt`/`set-progress.sh` = none); no menu/settings/rules files edited |
| API cross-check (manual) | `WBView.swift` signatures | `addComponent(_:) -> WBNodeView?` (1465), `find(_:_:)` (1492), `button(in:named:)` (1497), `button(named:)` (1180), `setVis` (1519/1524), `show` (1219), `find(_:)` (1164), `setOpacity(_:_:)` (1568), `play(_:scope:speed:…)` (1586), `relayout()` (1138), `removeScope` (1469), `WBTreeView(component:)` (1059); `filmFade(_:_:then:)` at `MatchUI.swift:1143`; `dgFast` at `Flow.swift:12`; `asDict` at `Core.swift:8`; `MatchCardVM.icon` at `MatchCards.swift:5,25`; `MatchWorldView.bottlePic`/`drinkName` at `MatchWorld.swift:673-674`. All new call sites match these signatures. |

Note: tree-sitter parse validates syntax, not full Swift type checking; the API cross-check above is manual. **No compiled/simulator evidence is claimed from this Windows host.**

## 7. PENDING MAC verification checklist

1. **Compile:** `xcrun swiftc -parse Sources/*.swift` (clean) and `sh build.sh simulator` (or full host build) — must succeed with the 4 edited files.
2. **RunSkill card film — normal (not `DG_INSTANT`):**
   - Use a card (or `DG_SCREEN=match` with cards phase). Expect log `Match: film card <title> stand-in len=0.90 half=0.68 end=1.62` (video media not extracted) and `WB_MainGame_RunSkill` overlay with `DarkFade` starting opaque then fading out over 0.5 s; `Dark`/blur `Start` ramps; `Finish` at ~0.68 s; end fade-to-black `.03` + wait `.05`; then `cardCommit` runs and `filmFade(0, .30)` clears the film.
   - Press **Back** (`WB_Common_TrickCancelButton` bottom-right): card stays in hand, log `Match: card back idx=… stays hand`, black `.25` tail then `cancelCardUse` fade-out; no commit.
   - Press **Skip** beside Back (Skip padding Right 430/Bottom 170): film finishes with `.25` fade to black then commit.
   - With `DG_INSTANT=1`: film scales to run end ~0.45 s and E2E flow completes; verify no hang/timeout.
3. **Glass pick (`pickGlass`):**
   - Card glass pick (`cancel=true`): `StatusCheckButton` stays hidden; `SelectGlassGuide` shows; `wallLoop` stays off.
   - Drink pick (`cancel=false`): `StatusCheckButton` becomes visible during pick and hides after pick; bottle wall light (`bottlelight_Inst`) pulses 0.3→1→0.3 on a 0.5 s cycle during pick and returns steady after finish.
   - With Settings **Special Effects OFF**: wall light stays steady during pick (no pulse); other gated VFX remain off per existing behavior.
   - Hover known glass: log `Match: board drink preview (stand-in, ADGBoard pending) glass=… drink=… pic=… name=…`; leave/finish: `Match: board front (stand-in, ADGBoard pending)` — note the 3D board itself remains unrendered (disclosed).
   - `DG_PICK=0 DG_PICK_DELAY=0.7` still auto-picks.
4. **Hand choise animations:** in FamRule suggestion/growth choice, `WB_Choise` `Hand_R`/`Hand_L` play exported `t_choise_yes/no/wait` frames (no missing-hand blank); verify `Hand_L` mirrored.
5. **`T_Num_10` marker:** Bar/MainGame glass marker log `BarStage: glassMarker T_Num_10 image=ok`.
6. **Rule change:** FamRule left "Change Rule" → coins deducted, `rule_changes` incremented, suggestion rerolls, `Match: eyes glow changed (stand-in)`; right "Lock In" → accepted; View Hand back restores choice/suggestion; no regression (code unchanged).
7. **Board residue baseline:** capture MainGame screenshot to confirm static board meshes/tubes/eyes/liquid planes render with fallback materials and no dynamic board widgets/eye glow/bubbles (expected disclosure).
8. **Regression:** U14 game menu open/close/Back during match (including during film/glass pick — `cancelAll`/`filmCtl.cancelForExit` cleanup), U16 settings untouched, U17 full match E2E (cards, bottle, drink, round end) passes.

## 8. Disclosures / remaining gaps

- **Card film media absent:** `MP_MainGame_Runskill` / `Player/T_PLAYER_*.mp4` are not in the package. The port runs the real `WB_MainGame_RunSkill` widget + Fade/Start/Finish/cancel paths and displays the card art as an explicitly logged stand-in (not original movie content). Timing is scaled to the stand-in `len` (normal `0.9 s` stand-in → end `1.62 s` + `.05` tail; `DG_INSTANT` → end `0.45 s`) rather than the original 3-second fallback movie; this changes card-commit latency slightly versus the previous stand-in and has no test references in the workspace — confirm in Mac E2E.
- **Non-card FrontFilm path:** implemented from C++ (`bCard=false`: `len=.25`, `soulSkip` hides Skip, no DarkFade/Back/art) but the current Swift caller (`cardFilmThenUse`) only uses `bCard=true`; non-card path is not exercised by any current flow.
- **ADGBoard 3D residue (not faked):** board widgets (`WB_MainGame_Board*`), eye glow/halo/flare, liquid tube fill/slosh/48 bubbles, board flip/front/drink preview/slide/shake/tilt/count-up remain unimplemented; static board geometry from `bar_layout.json` renders with fallback materials where originals are missing. Board interactions are logged as stand-ins; PENDING ASSET/3D renderer.
- **`DG_Pick` widget JSON missing:** the port uses a world-space glass hit test with the shipped guide label; `B0..B11` invisible button list is not present as JSON (C++ builds it in code). Behavior-equivalent fallback; not visually identical to a future exported layout if one differs.
- **`M_UI_BurnFireField` (G06 `WB_CardBurnFX`) / `MI_Boot_Fam_ChromaKey` (Boot screen):** remain missing; tracked as PENDING ASSET, not substituted.
- **WallGlow calibration:** pulse is relative to the port's calibrated `wallBoost=0.3` base, not the C++ absolute `Param`; default non-pick appearance is preserved. Pulse is gated by `Settings.shared.specialEffect` (port convention; C++ does not gate `WallGlow` itself).
- **Static checks only:** no `xcrun swiftc -parse`, simulator build, E2E run, or screenshots were possible on this Windows host; all runtime verification is **PENDING MAC**.
- **Local workspace resources:** only `Resources/wb`, `Resources/data`, `Resources/text` are present locally; binary assets (`img`, `bar`, `fonts`) and GLB pack exist on the full Mac/phone host per manifest and were not loaded here.

## 9. Files changed

- `Sources/MatchFlowUI.swift` — `MatchFilmController` rewritten (`161-317`; class at `167`).
- `Sources/MatchUI.swift` — `228`, `1296-1300`, `2983-2984`, `2994-2995`, `3020-3027`, `3043-3051`.
- `Sources/BarView.swift` — `181-186`, `553-564`.
- `Sources/BarRenderer.swift` — `124-125`, `1198-1202`.
- `G07_MATCH_ASSET_FIDELITY.md` — this report.
