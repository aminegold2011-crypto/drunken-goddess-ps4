# U16 — Simulator verification I: Settings screen + 1.0.1 options

- **Unit:** U16 (task `U16_sim_verify_settings.md`)
- **Host executed:** Windows RDP (`RUNNERVM4WWBS`, user `RDP`), no Xcode / `xcrun` / iOS simulator / Swift toolchain
- **Date:** 2026-12-25 20:04 UTC
- **Deliverable status:** **PARTIAL — static audit + concrete source fixes completed on Windows; ALL simulator build / screenshot / on-device runtime verification items are PENDING MAC** (no simulator output or screenshots were produced or fabricated here).

---

## 1. Environment / what was actually run

| Item | Value |
|---|---|
| Workspace | `C:\agent-kit` (standard agent copy: `Sources/`, `Resources/text`, `Resources/wb`, `context/`, `build.sh`, `package.sh`) |
| Xcode / `xcrun` / `swiftc` / `simctl` | **Not present** (`Get-Command xcrun,swift,swiftc,simctl` returned nothing) |
| Python | 3.12.10 |
| Extra tooling installed | `tree_sitter` 0.27.0 + `tree_sitter_swift` 0.7.4 via pip (syntax-only Swift parse; **not** a compiler/type-checker) |
| New helper file | `U16_static_check.py` (cross-platform Python 3, no third-party deps; static JSON/source audit) |

Files audited: `Sources/SettingsUI.swift`, `Sources/Settings.swift`, `Sources/Flow.swift`, `Sources/WBView.swift`, `Sources/WB.swift`, `Sources/Walk.swift`, `Sources/BarView.swift`, `Sources/BarRenderer.swift`, `Sources/MatchUI.swift`, `Resources/wb/WB_Setting*.json`, `Resources/text/UI.json`, against `context/v12-settings-ui-notes.md` and `tasks/U16_sim_verify_settings.md`.

---

## 2. Source bugs found and fixed (minimal edits)

### Bug 1 (major, static) — Language grid disappeared / collapsed to ~1.5 px rows

- **Where:** `Sources/WBView.swift:265-280` (`WBNodeView.measure`)
- **Cause:** `UniformGridPanel` had no `measure` case. It fell into `default:` (max of children = a single 300×56 button). In `WB_Setting.json`, `PageLanguage > SizeBox_0(1500×350) > LanguageButtonPanel(UniformGridPanel, SizeBoxSlot VerticalAlignment=Center)` takes its arranged height from its desired height. A desired height of 56 with `SlotPadding` 10 × (4+1) leaves `(56 − 50) / 4 = 1.5 px` per button cell in `layoutNode` (`WBView.swift:472-483`), so the 15-language grid was laid out as ~1.5 px high strips.
- **Fix:** added the UMG `UUniformGridPanel` desired-size case:
  ```swift
  case "UniformGridPanel":
      // UUniformGridPanel desired size: max child size per cell + SlotPadding around every cell.
      let n = children.filter { !$0.collapsed }.count
      if n > 0 {
          let cols = max(1, Int(ceil(sqrt(Double(n)))))
          let rows = max(1, Int(ceil(Double(n) / Double(cols))))
          let sp = padding(p["SlotPadding"])
          var cw: CGFloat = 0, ch: CGFloat = 0
          for c in children where !c.collapsed {
              let d = c.measure(avail)
              cw = max(cw, d.width)
              ch = max(ch, d.height)
          }
          size = CGSize(width: cw * CGFloat(cols) + sp.left * CGFloat(cols + 1),
                        height: ch * CGFloat(rows) + sp.top * CGFloat(rows + 1))
      }
  ```
- **Expected result (static math, to be confirmed on Mac):** 15 buttons → `cols = 4`, `rows = 4`; `wb_Setting_ChoiceButtonLang` height 56 → panel desired height `56*4 + 10*5 = 274` (≥ 200) → `SizeBox_0` centers it vertically in 350 → `layoutNode` gives `cw = (1500−50)/4 = 362.5`, `ch = (274−50)/4 = 56`. Matches the original mapping (`Row = i/4, Col = i%4`, HorizontalAlignment Fill, `v12-settings-ui-notes.md:42-46`).
- **Impact on other slots:** layout formula was already `ceil(sqrt(n))` columns; I did not change it. Other `UniformGridPanel` assets (`WB_LanguageSelect.json`, `WB_TipsList.json`) are not referenced by any file in `Sources/` today; if used later, their measure now follows UMG grid desired size.

### Bug 2 (moderate, static) — `PageLanguage` slot alignment was overwritten to top-left, breaking centering

- **Where:** `Sources/SettingsUI.swift:68-83` (`configureTreeForSettings`)
- **Cause:** previous code set `HorizontalAlignment = 0, VerticalAlignment = 0` unconditionally on `PageBasic`, `PageSound`, `PageLanguage`. `WB_Setting.json` gives `PageLanguage` an explicit `WidgetSwitcherSlot {HorizontalAlignment: 2, VerticalAlignment: 2}` (Center) so its 1500×350 `SizeBox_0` is centered; overwriting it to 0/0 changed `overlayRect` to fill the full page box instead of the original centered slot behavior. (`PageBasic`/`PageSound` omit alignment in JSON; WBView defaults omitted Overlay alignments to 1=top-left, whereas UMG `WidgetSwitcherSlot` omitted defaults to Fill=0.)
- **Fix:** only fill alignments that are omitted:
  ```swift
  for name in ["PageBasic", "PageSound", "PageLanguage"] {
      guard let page = tree.find(name) else { continue }
      var slot = page.node.slot ?? [:]
      if slot["HorizontalAlignment"] == nil { slot["HorizontalAlignment"] = 0 }
      if slot["VerticalAlignment"] == nil { slot["VerticalAlignment"] = 0 }
      page.node.slot = slot
  }
  ```
- **Result:** `PageBasic`/`PageSound` keep Fill (0,0), `PageLanguage` keeps its explicit Center (2,2).

### Bug 3 (minor, static) — Selected-language highlight could keep a zero frame after picking a language

- **Where:** `Sources/SettingsUI.swift:208-215` (`changed()`) and `Sources/SettingsUI.swift:156-165` (`setImageSelected`)
- **Cause:** `changed()` previously ran `refreshAllRows()` (which ends in `tree.relayout()`) **before** `refreshLanguages()`. Picking a language therefore expanded its `SelectedImage` (Visibility `1 → 3`, collapsed → visible) only **after** the relayout; its frame stayed `.zero` until some later relayout.
- **Fix (order):** `refreshLanguages()` now runs before `refreshAllRows()` so the newly visible `SelectedImage` is measured/laid out in the same `relayout()`.
- **Fix (defensive animation state):** `setImageSelected` now clears `v.animVis = nil` and `v.animOpacity = nil` alongside `visOverride`/`isHidden`/`RenderOpacity` (same cleanup pattern as `WBTreeView.show`/`setVis` at `WBView.swift:1217-1219`, `1517`, `1522`), so a stale animation opacity/visibility can never mask the selection mark. (`WB_Setting*.json` currently contains no anims on these components, so this is robustness rather than today's trigger.)

### Test coverage added for the two UI defects (in existing debug self-test)

- **Where:** `Sources/SettingsUI.swift:491-492` and `500-502` inside `SettingsController.runUITest()` (reached via `DG_SCREEN=settings DG_STEP=6` — existing debug hook preserved).
- **Added checks (2):**
  1. `LanguageButtonPanel.layoutFrame.height >= 200` → `"language grid laid out with 4 rows (h=…)"`
  2. selected `Lang_<ja>` `SelectedImage.bounds` width & height > 0 → `"selected language highlight has a non-zero frame after pick"`
- Normal-path `check(...)` calls go from **30 → 32**; expected summary on Mac is now **`V12UITEST SUMMARY PASS 32/32 PASS`** (the two guard-failure `check(false, …)` branches at lines 528/549 only run on setup failure).
- No shipped-behavior debug UI was added; all changes are in the existing `DG_SCREEN=settings`/`DG_STEP` self-test path and the shared `WBView` measure.

### Not changed (audited, matches notes/original)

- `Sources/Settings.swift`: enum order (`quality=0 … specialEffect=13, searchFOV=14, searchSpeed=15`), defaults (`lookSensitivity 30`, `specialEffect 1`, `searchFOV 80`, `searchSpeed 100`, `lookInvert 0`), ranges (`10..100/10`, `70..110/5`, `50..130/10`, `0..1/1`), persistence keys `dg.settings.v` / `dg.settings.lang`, derived factors (`Settings.swift:10-148, 242-288`).
- `Sources/SettingsUI.swift`: option/volume row lists, `hiddenOnPhone` rows (`Row_WindowMode`, `Row_KeyboardLayout`), slider quantization `round((min + f*(max−min))/step)*step` (`:326-333`), Defaults split (`tab 1` resets only slots 5…8; `tab 0` resets non-volume slots including LookSensitivity/FOV/Speed because those are not `volMaster…volVoice`, matching `v12-settings-ui-notes.md:17-18`), Decide apply/save/disable (`:351-364`), Back clean/dirty confirm flow (`:366-395`), option-list placement/clamping and item selection (`:236-306`). Text-key wiring `SYS_05BTN_SET_02<Tab>`, `SYS_05BTN_SET_060`, row labels and `SYS_05BTN_LNG_*` verified against `Resources/text/UI.json`.
- `Sources/Flow.swift`: `DG_SCREEN/DG_STEP` hook (`:153-181`), `Title Button_Setting → openSettings()` (`:398`), walk settings sampling (`:743-748`); `refreshAllTexts()` extension (`:589-595`).
- Runtime effect wiring: `State.specialEffects` fed from `Settings.shared.specialEffect` every frame (`BarView.swift:545`, logged `fx=` at `:550`); `BarRenderer.swift:1229-1230` disables DOF when off, `:1274/1280/1300` zero vignette/bloom/grain when off. Walk FOV sampled from `Settings.searchFOV`, speed multiplier from `Settings.searchSpeedScale` (`Flow.swift:745-748`), look sensitivity/inversion read live in `Walk.swift:122-124`, used in `applyLook` (`:214-216`) and camera FOV (`:174`), speed (`:305`).

---

## 3. Static verification actually run on Windows (commands + observed output)

1. **Swift syntax parse (substitute only — no type-check, no UIKit SDK)**
   ```
   python -c "import tree_sitter_swift,tree_sitter,glob; ..."   # parse Sources/*.swift, count ERROR/missing nodes
   ```
   Result: **all 23 Swift files parsed with 0 ERROR nodes** (`Anim, BarData, BarRenderer, BarShaders, BarView, Core, DGControl, Flow, GameData, MatchCards, MatchFlowUI, MatchUI, MatchWorld, MovieView, Rules, Settings, SettingsUI, WB, WBView, Walk, Widgets, main`).
2. **Asset / model consistency audit**
   ```
   cd C:\agent-kit && python U16_static_check.py
   ```
   Result: **65 PASS, 0 FAIL, exit 0 — `SUMMARY PASS 0 failed, 62 UI keys / checks total`**. It verified: DGSet order; all 8 option + 7 volume rows exist with matching `Item` raw values (`Row_SpecialScreenEffect→13`, `Row_SearchFieldOfView→14`, `Row_SearchMoveSpeed→15`, `Row_LookSensitivity→10`); JSON page rows == controller rows (no orphans); 1.0.1 rows not hidden; all required child nodes exist in `WB_Setting`, `WB_Setting_TabButton/OptionRow/VolumeRow/OptionList/ChoiceButton/ChoiceButtonLang/Confirm`; `SelectedImage` defaults are Collapsed (1); `UI.json` has 15 language columns and all 62 concrete `SYS_05BTN_*` keys referenced by sources/assets are present and non-empty in all 15 columns; JSON Min/Max/Interval props agree with `Settings.range` (LookSensitivity Min 10, max omitted→default 100, Interval 10; FOV 70–110 interval omitted→default 5; MoveSpeed 50–130/10); defaults; PageLanguage geometry (`SizeBox_0` 1500×350, slot padding 10, explicit Center alignments, Basic/Sound omitted alignments).
3. **Source greps** for runtime hooks/settings usage (`Settings.shared`, `specialEffects`, `searchFOV`, `searchSpeed`, `lookSensitivity`, `Walk: settings`, `V12UITEST`, `DG_SCREEN`, `Button_Setting`) — line references cited in §2/§4.

**Not run / cannot be run here:** `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, `v12uitest.sh`, `shot78.sh`, `v12walktest.sh`, any simulator launch/screenshot/log capture. Tree-sitter parsing does **not** replace Swift type-checking; the added Swift lines are syntactically clean but compile confirmation is PENDING MAC.

---

## 4. Acceptance checklist (TASK.md)

Legend: **STATIC PASS** = source/asset evidence checked on Windows only; **PENDING MAC** = requires simulator build/screenshot/log on the Mac host; **GAP** = known unimplemented/deviation.

| # | Check | Status | Evidence / notes |
|---|---|---|---|
| 1 | Settings opens from Title `Button_Setting`, renders `WB_Setting` tabs Basic/Sound/Language + rows | **PENDING MAC** (static wiring PASS) | `Flow.swift:398`, `SettingsUI.swift:47-64`, `U16_static_check.py` nodes/tabs/rows |
| 2 | New rows present and correctly bound: `Row_SpecialScreenEffect`, `Row_SearchFieldOfView`, `Row_SearchMoveSpeed`, `Row_LookSensitivity` | **STATIC PASS** / screenshot **PENDING MAC** | `Item` 13/14/15/10 match DGSet; `Row_*` on PageBasic; `SettingsUI.swift:27-45` |
| 3 | Toggle SpecialEffect; adjust FOV, Speed, Sensitivity, Invert; value labels update | **STATIC PASS** logic / visual **PENDING MAC** | options `037/038`, ranges, `stepVolume`/`handleSlider`/`refreshRow`; UI self-test exercises quality, speed arrow, FOV slider; Invert/specialEffect options verified statically only |
| 4 | Defaults restores defaults (Basic vs Sound split; Language → `en`) | **STATIC PASS** logic / **PENDING MAC** | `SettingsUI.swift:337-349`; self-test checks Sound volumes 100, Basic FOV 80/speed 100; language-tab Default not covered by self-test |
| 5 | Decide saves + persists + disables when clean | **STATIC PASS** logic / persistence **PENDING MAC** | `SettingsUI.swift:351-364`; self-test re-reads `Settings(defaults:.standard,keyPrefix:"dg.settings")` after Decide and Confirm-Yes |
| 6 | Dirty Back shows `WB_Setting_Confirm`; No discards, Yes applies; clean Back returns to Title | **STATIC PASS** logic / dialog pixels **PENDING MAC** | `SettingsUI.swift:366-395`; self-test covers clean close, dirty confirm message `SYS_05BTN_SET_060`, No, Yes |
| 7 | Language grid 15 languages applies/persists; ja/en labels (`低/LOW`, `中`, `高/HIGH` …) | **PENDING MAC** (two layout fixes above target this) | Before fix grid was ~1.5 px rows (static); after fix expected 4×4 362.5×56 buttons; selftest checks 15 buttons, panel height ≥200, selected highlight bounds >0, ja `SYS_05BTN_SET_075 == 低`, persistence, en restore `LOW` |
| 8 | Special Effect OFF suppresses bar/match visual effects | **STATIC PASS** wiring / frame compare **PENDING MAC** | `BarView.swift:545,550`; `BarRenderer.swift:1229-1230,1274,1280,1300`; walk & match both use `BarStageView` (`MatchUI.swift:238`) |
| 9 | FOV changes walk camera FOV; Speed scales walk speed; LookSensitivity used by look controls | **STATIC PASS** wiring / observed **PENDING MAC** | `Flow.swift:745-748` logs `Walk: settings fov=… speedMul=… lookSens=… invert=… specialEffect=…`; `Walk.swift:122-124,174,214-216,305` |
| 10 | No crashes / no `dg.log` errors; screenshots show real rendered UI | **PENDING MAC** | No simulator run on Windows |

---

## 5. Mac simulator verification procedure (run on full Mac build workspace)

> Copy the updated `Sources/SettingsUI.swift`, `Sources/WBView.swift` and `U16_static_check.py` into the full Mac workspace first. macOS has no GNU `timeout`; app logs go to stderr/console and `NSTemporaryDirectory()/dg.log` inside the app data container.

### 5.1 Pre-build checks
```sh
xcrun swiftc -parse Sources/*.swift
# expected: no diagnostics, exit 0
python3 U16_static_check.py
# expected: SUMMARY PASS 0 failed (65 PASS lines)
sh build.sh simulator
# expected: rc=0, simulator .app rebuilt
```

### 5.2 Automated settings UI self-test
```sh
v12uitest.sh settings 6 8            # recorded command from TASK.md; DG_SCREEN=settings DG_STEP=6 triggers runUITest()
```
Equivalent direct launch:
```sh
xcrun simctl terminate booted com.pukey.drunkengoddessreflux 2>/dev/null || true
SIMCTL_CHILD_DG_SCREEN=settings SIMCTL_CHILD_DG_STEP=6 \
  xcrun simctl launch --console booted com.pukey.drunkengoddessreflux
```
**Expected log output:**
- 32 lines `V12UITEST PASS …` (including `phone hides Row_WindowMode and Row_KeyboardLayout`, `1.0.1 rows present (SpecialEffect/FOV/MoveSpeed/LookSensitivity)`, `language grid filled 15 buttons`, `language grid laid out with 4 rows (h=274)`, `selected language button shows SelectedImage`, `selected language highlight has a non-zero frame after pick`, `Decide saves and disables`, `Decide persisted settings + language to UserDefaults`, `dirty Back opens WB_Setting_Confirm with UI/SYS_05BTN_SET_060`, `Confirm No discards pending changes and closes`, `Confirm Yes applies+saves pending changes and closes`, `all three tabs switch with matching descriptions`).
- Final line: **`V12UITEST SUMMARY PASS 32/32 PASS`** (previous run recorded 30/30 before the two added checks). **FAIL** on either new language-grid/highlight check means the layout fix needs follow-up — capture the log and a Language-tab screenshot.
- No `DGLOG`/crash lines from the settings flow.

Settings model self-test:
```sh
xcrun simctl terminate booted com.pukey.drunkengoddessreflux 2>/dev/null || true
SIMCTL_CHILD_DG_V12SETTEST=1 xcrun simctl launch --console booted com.pukey.drunkengoddessreflux
# expected: V12TEST SET PASS ... lines and V12TEST SET SUMMARY PASS 35/35 PASS
```
(Rules self-test: `SIMCTL_CHILD_DG_V12SELFTEST=1`, expected all PASS — unchanged by U16.)

### 5.3 Screenshots to capture and review
Use the existing Mac scripts (`shot78.sh`, `fetchshot.sh`, `simrun.sh`; capture location per script, prior evidence dir `/var/jb/tmp/goddess/`), or direct `xcrun simctl io booted screenshot <file>.png` at each state. Keep all shots for the unit report.

| Shot | Launch env / action | What to verify in the PNG |
|---|---|---|
| S0 Title | normal launch | Title renders, Settings button visible |
| S1 Basic (clean) | `DG_SCREEN=settings DG_STEP=0` | Real `WB_Setting` chrome (blur/frame), 3 tabs with Basic highlighted, left column Quality/Resolution/FrameRate/Special Effects/TextSpeed; right column LookSensitivity/LookInvert/Exploration FOV/Movement Speed; WindowMode/KeyboardLayout absent; Default/Decide(disabled)/Back footer; description `Change general settings.`; values `Special Effects = On`, `Exploration FOV = 80`, `Movement Speed = 100%`, `Look Sensitivity = 30` |
| S2 Option list | `DG_SCREEN=settings DG_STEP=3` | Option list panel directly below Row_Quality, 3 choices, current choice highlighted, sized to row width |
| S3 Sound (dirty) | `DG_SCREEN=settings DG_STEP=7` | PageSound volume rows Master/BGM/SE/Voice with sliders/arrows, updated numbers, Decide enabled |
| S4 Language | `DG_SCREEN=settings DG_STEP=2` | 15 language buttons in 4×4 grid, each 56 px tall (not a thin strip), panel centered in its box, current language (`English` if fresh) shows highlight |
| S5 Confirm | dirty then Back (`DG_STEP=5` or tap) | `WB_Setting_Confirm` overlay with `Apply settings?`, Yes/No buttons, dimmed settings behind |
| S6 ja labels | Language tab → tap `日本語` → Decide | Description/labels become Japanese (`低/中/高` etc.); Language tab re-opened shows `日本語` highlighted |
| S7 en back | Language tab → tap `English` → Decide | Labels revert to English (`LOW`, `HIGH` …) |

### 5.4 Persistence / relaunch
```sh
xcrun simctl spawn booted defaults read com.pukey.drunkengoddessreflux dg.settings.v
xcrun simctl spawn booted defaults read com.pukey.drunkengoddessreflux dg.settings.lang
# after Decide/Confirm-Yes with non-defaults: array contains changed slots (e.g. specialEffect 0, searchFOV 110, searchSpeed 120, lookSensitivity 40) and lang e.g. ja/en
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl launch booted com.pukey.drunkengoddessreflux
# reopen Settings from Title: values + language persist; Decide disabled until dirty
```
Clean up test defaults when finished (while app not running):
`xcrun simctl spawn booted defaults delete com.pukey.drunkengoddessreflux dg.settings.v` / `... dg.settings.lang` (this wipes the domain keys for the app).

### 5.5 Runtime gameplay effects (walk + match)
```sh
# Walk with saved FOV/speed/LookSensitivity (e.g. FOV 110, speed 130%, sensitivity 100, Invert On, SpecialEffect Off)
v12walktest.sh          # or launch walk screen with DG_WALKAUTO etc. and capture dg.log/stderr
```
- Expect log `Walk: settings fov=110.0 speedMul=1.3 lookSens=9.375 invert=-1.0 specialEffect=0` (values follow saved settings: `fov = clamp(SearchFOV,70,110)`, `speedMul = clamp(SearchSpeed,50,130)/100`, `lookSens = Steps[...] × 3.75`, `invert = ±1`).
- `DG_WALKLOOK=100,0` (existing hook, `Flow.swift:756-763`) must log `Walk: looktest dx=100 dy=0 yaw …->… pitch …->…`; yaw changes by `dx * Walk.lookSens` where `Walk.lookSens = 0.20 * Settings.lookSensitivityFactor / 2.25` (default 30 → 0.20; 100 → 0.8333); Invert only flips vertical pitch (`Walk.swift:214-216`, matches original `Yaw += L.X; Pitch = clamp(Pitch − L.Y * Inv)`).
- Compare walk screenshots with SpecialEffect On vs Off (expect DOF/bloom/vignette/grain differences when the walk/bar post effects are active); confirm `BarStage: … fx=0` vs `fx=1` in log (`BarView.swift:550`).
- Match: launch match (`DG_SCREEN=match` or normal flow), compare with SpecialEffect Off: `BarStage: … fx=0` in log; DOF/bloom/vignette/grain suppressed via `BarRenderer.swift:1229-1300`. Note MatchUI alcohol "screen pulse" / FamRule "eyes glow" are log-only stand-ins (`MatchUI.swift:1429, 2243, 2359, 2395, 2412`) — no visible effect exists to suppress.
- Log hygiene: inspect `dg.log` (in app data container `tmp/dg.log`; get path with `xcrun simctl get_app_container booted com.pukey.drunkengoddessreflux data`) for unhandled errors/crashes; note benign `DGDEBUG … MISSING` lines if any.

### 5.6 Re-verification after fixes
Re-run 5.1–5.5 after the two source fixes are in the Mac build; record the new `V12UITEST SUMMARY PASS 32/32 PASS` line and attach S1–S7 PNG paths in this report before U16 acceptance.

---

## 6. Remaining gaps / disclosures / pending items

1. **All simulator/screenshot/runtime evidence is PENDING MAC** — this Windows run supplies static evidence and fixes only; U16 acceptance cannot be granted from Windows.
2. **No real Swift compile/type-check on Windows** — `xcrun swiftc -parse Sources/*.swift` (and full simulator build) must be run on the Mac; tree-sitter parse is syntax-only.
3. **Language-grid / SelectedImage fixes are static-analysis-based** — the expected `h=274` and non-zero highlight bounds need confirmation by the new self-test checks and S4/S6/S7 screenshots on Mac.
4. **Known parity gaps (pre-existing, not introduced here; not fixed in U16 static scope):**
   - Title remark dialogue/voice `CS_Title_Settings` on opening Settings is not implemented (no script/voice runtime) — already noted in `v12-settings-ui-notes.md:128-140`.
   - Row-edit / tab / confirm sound effects (SE) are deferred until the audio subsystem exists (`SettingsUI.swift:12`).
   - Option-list open fade (original `RenderOpacity 0 → 1` after ~0.05 s) is not implemented; the list appears immediately.
   - Keyboard/gamepad tab cycling (Q/E, shoulder keys) and `OnStep` navigation are touch-only omissions (no hardware-key/gamepad hook); Back-swipe/gesture handling in Settings is not hooked beyond footer `BackButton`/option-list background tap.
   - MatchUI "screen pulse"/"eyes glow" are stand-in logs; SpecialEffect only gates real `BarRenderer` post effects.
   - Walk FOV/speed are sampled when the walk screen is constructed (`Flow.swift:745-748`); look sensitivity/inversion are live (`Walk.swift:122-124`). Since Settings opens from Title, effect on gameplay is observed on next walk/match entry (no mid-walk settings overlay in the original flow).
5. **U17 (match end-to-end simulator verification) remains pending on Mac** and is out of scope here.

---

## 7. File change list (this unit, Windows host)

| File | Lines | Change |
|---|---|---|
| `Sources/SettingsUI.swift` | 68-83 | `configureTreeForSettings`: only default **omitted** page slot alignments to Fill; preserve `PageLanguage` explicit Center (2,2) |
| `Sources/SettingsUI.swift` | 156-165 | `setImageSelected`: clear `animVis` / `animOpacity` together with visibility/opacity overrides |
| `Sources/SettingsUI.swift` | 208-215 | `changed()`: `refreshLanguages()` before `refreshAllRows()` so selected highlight gets laid out |
| `Sources/SettingsUI.swift` | 491-492, 500-502 | `runUITest()`: two new checks (language grid height ≥ 200; selected `SelectedImage` non-zero bounds) → expected 32/32 |
| `Sources/WBView.swift` | 265-280 | `measure()`: added `UniformGridPanel` desired-size case (grid rows/cols + `SlotPadding`) |
| `U16_static_check.py` | new | Re-runnable static consistency audit (65 checks) |
| `U16_SIM_SETTINGS_VERIFY.md` | new | This report |

No shipped-behavior debug UI added; existing debug env hooks (`DG_SCREEN=settings`, `DG_STEP`, `DG_V12SETTEST`, `DG_WALKAUTO`, `DG_WALKLOOK`, etc.) preserved.
