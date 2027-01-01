# U20 — Final audit + delivery (Drunken Goddess native iPhone port v1.2)

**Mode:** Windows RDP **pre-audit** (agent-5, `ses_d51397d71ffeEHBOE9haWn6FCc`, 2026-12-25).
No phone `/var/jb` access, no Xcode/`xcrun`/`swiftc`, no `set-progress.sh`. Per the task's
"Windows RDP pre-audit mode" note, this report does **not** edit task-progress files, phone
memory, or run progress scripts — the main agent owns the final U20 audit, ledger/status
updates, `set-progress.sh done`, and the final IPA delivery check.

**Verdict of this pre-audit:** **U20 is NOT ready to be marked done yet.** The snapshot is
internally consistent for most units, but **U14 (WB_GameMenu pause overlay) is still an empty
stub in the source snapshot**, and **U16/U17 have no simulator evidence**, so the v1.2
delivery is blocked on U14 + Mac simulator verification (+ rebuild/re-validate the canonical
IPA after U14 is merged).

---

## 1. What was audited (inputs)

| Input | Location | State |
|---|---|---|
| Session snapshot | `SESSION_CONTEXT.md` | 2026-12-25 ~19:30 UTC — trust for unit status |
| Source snapshot | `Sources/*.swift` (22 files), `native/Sources/` | SHA-256 identical to each other; `native/SNAPSHOT.txt` = `2026-12-25T01:13:34Z` |
| Resource snapshot | `Resources/text` (17), `Resources/wb` (99), `Resources/data` | `text` + `wb` complete; no `img/fonts/frames/bar` in workspace (full host only) |
| `Info.plist` | workspace root | parsed with Python `plistlib` |
| Unit plan / ledger / notes | `context/{v12-unit-plan,evidence-ledger,status,u15_audit,v12-delta-evidence,v12-inventory,v12-settings-ui-notes,release_notes}.md` | unit plan + status are **stale** (see §4) |
| Task specs | `tasks/U13…U20_*.md` | read |
| Reports (`A01…A04`, `U15…U19`) | **not present in this workspace copy** | see §4 |

Tooling available on this host: Python 3.12.10, Node v22.24.0, PowerShell. **No** `swift`,
`swiftc`, `xcrun`, Xcode, simulator, or IPA/phone access. All Mac/simulator/device items are
therefore marked **PENDING MAC / PENDING PHONE** — none were fabricated.

---

## 2. Unit-by-unit audit (U1–U20)

Legend: **SRC ✔** = confirmed in the source/resource snapshot by a real check run here;
**CTX** = accepted in `SESSION_CONTEXT.md` only (evidence lives on phone/Mac, not in this
workspace); **PENDING** = not done / not verifiable.

| # | Unit | Snapshot check performed here | Pre-audit call |
|---|---|---|---|
| 1 | v1.2 delta evidence | `context/v12-delta-evidence.md` present and consistent with `u15_audit.md` (exe/pak hashes, 17/99/261 parity, delta list). Original hashes not re-computable (no original data here). | **CTX accepted** |
| 2 | Inventory mapping | `context/v12-inventory.md` present. | **CTX accepted** |
| 3 | Baseline sim build rc=0 | Not runnable on Windows. | **CTX accepted** (PENDING MAC to re-confirm) |
| 4 | 1.0.2 `HardModifiers` | `Rules.swift:970-1000` (`rule_ignores_alcohol`, `rule_ok` Astaquila branch, `rule_combo_weight` multiplier, hard-only `G.difficulty != 0`); `GameData.swift:141-142,283-291` parses `FamSkillsIgnoringFamAlcoholCondition` / `FamSkillComboWeightMultipliers` from hard rules; `v12_rules_selftest` at `Rules.swift:1495` has **13** `log(...)` assertions (`1504-1520`). | **SRC ✔** (sim 13/13 result from CTX) |
| 5 | Settings model | `Settings.swift`: `DGSet` 16 cases in 1.2 order, `defaultValues` (quality 2, resolution 4, lookSens 30→3.0, specialEffect 1, searchFOV 80, searchSpeed 100 …), 7 resolutions (`93-96`), 15 languages (`100-105`), keys `dg.settings.v` / `dg.settings.lang`; `v12_settings_selftest` at `324` with **34** `log(...)` assertions. | **SRC ✔** (sim 34/34 result from CTX) |
| 6 | WB_Setting UI | `SettingsUI.swift`: `SettingsController`, `WB_Setting` screen, tabs `TabBasic/TabSound/TabLanguage`, option/volume rows, 15-language grid, Defaults/Decide/Back + `WB_Setting_Confirm`; `Resources/wb/WB_Setting.json` present. | **SRC ✔** (sim `V12UITEST PASS 30/30` from CTX) |
| 7 | Settings applied | `Walk.swift:119-124,215-216` (look sensitivity/invert), `BarView.swift:545,550` (`specialEffects`), `Flow.swift:743-748` (walk FOV/speed from settings), plus match usage. | **SRC ✔** |
| 8 | Match foundation | `MatchUI.swift` `buildScene()` (~235-287) builds `BarStageView` + `MatchWorldView` + `WB_MainGame` HUD, wires `GameMenuOpenButton`/`StatusCheckButton` (`306-311`), `setupRound()` (~315+). | **SRC partial / CTX accepted** |
| 9 | Hand/card widgets | `MatchCards.swift` (`MatchCardVM`, `MatchHandController`, `cardOf`, `cardButton`), `MatchUI.swift:262-268` hand controller wiring. Report `A01_NOTES.md` not in workspace. | **SRC partial / CTX accepted** |
| 10 | Card effects (10 Trick cards) | `MatchUI.swift:985-1226` `cardPicked/cardFilmThenUse/cardCommit/cardUseFinished/cardsCancelled`; `Rules.swift` effect functions. Report `A02_CARD_EFFECTS.md` not in workspace. | **SRC partial / CTX accepted** |
| 11 | Bottles/glass/drink/result | `MatchUI.swift:593+` `startBottles`, `1229+` drink pipeline, `1485+` `showDrinkResult` (`WB_MainGame_DrinkResult`), `Resources/wb/WB_MainGame_DrinkResult.json` present. | **SRC partial / CTX accepted** |
| 12 | FamRule deception + View Hand | `MatchUI.swift:145-155,701+` (`viewhand`, `famRuleHandCheck`, `loadingPauseOpen`), `MatchCards.swift:90` read-only View Hand cards, `WB_MainGame_SuggestFamRule.json`, `WB_Choise.json` present. | **SRC partial / CTX accepted** |
| 13 | Round end / growth / result | `MatchUI.swift:156-158,1627-1660+` (`ended`, `growthBox`, `onNextLevel`, Growth/LevelUp path), `Resources/wb/WB_GameOver*.json` present. Report `A03_ROUND_END.md` not in workspace. | **SRC partial / CTX accepted** |
| **14** | **1.0.1 Game menu / `WB_GameMenu` pause overlay** | **`MatchUI.swift:586-589` is an empty stub:** `private func gameMenuOpen() { // implemented with WB_GameMenu (unit 14) }`. No reference to `WB_GameMenu`, `WB_GameMenu_QuitDialogue`, or `WB_GameMenu_SoulButton` anywhere in `Sources/*.swift` (WB JSONs exist in `Resources/wb`). Only partial plumbing exists: fields `gameMenuTree/gameMenuConfirm/menuClosing/menuPaused/pausedActions` (`159-165`), `after()` holds timers while paused (`195-198`), `cancelAll` removes menu trees (`218-221`), `onBack` hooks (`267`, `2482`), `GameMenuOpenButton` → `menuPressed()` → `gameMenuOpen()` (`307`, `577-580`). No Settings/Title/QuitDialogue handling, no HUD freeze for the menu, no close/resume path. `A04_GAMEMENU.md` absent. | **PENDING — NOT IMPLEMENTED** |
| **15** | 1.2 version / text verification | **Source edit IS present in the snapshot:** `Flow.swift:362` = `tree.setText("Version", sysT("SYS_VERSION_000"))`; no `Ver.1.0.0` / `1.0.0` string left in `Sources/*.swift`. `Info.plist`: bundle `com.pukey.drunkengoddessreflux`, `CFBundleShortVersionString` `1.0.2`, `CFBundleVersion` `1`, `MinimumOSVersion` `16.0`. Text-table Python check: **17/17 tables parse**, 15 languages each, `en` idx 1, `zh-hant` idx 3, **0 missing / 0 empty zh-Hant cells**; `SYS_VERSION_000` = `Ver.1.0.2` (ja/en/zh-hant), th = `Ver. 1.0.2`; `SYS_COPYRIGHT` = `©Alliance Arts Inc.`. All 1.2 zh-Hant strings present: `接關繼續` (UI `SYS_05BTN_END_020`), `豐饒女神` (UI `SYS_DIALOGUE_FEMMEART_03_TITLE`, BarTalk `BAR_TALK_PHASE020_030_010`), `你喜歡被人束縛吧` (Battle `BATTLE_F-TRICK_LIMIT_000`), `讓我來束縛你吧` (Battle `BATTLE_F-TRICK_LIMIT_010`), `不行了` (Battle `BATTLE_WIN_PHASE010_010`), `不過如果對手是達令` (Bar_Femme `BAR_F_START000_PHASE000_010`). `Resources/text` == `native/Resources/text` byte-identical. Remaining: `xcrun swiftc -parse` clean + simulator zh-hant title screenshot (**PENDING MAC**); `U15_VERSION_TEXT_VERIFY.md` not in workspace. | **SRC ✔ for source/text; PENDING MAC for final acceptance** |
| **16** | Simulator verification I (settings + 1.0.1 options) | No Mac/simulator here; no report in workspace. U6/U7 sim runs cover settings partially, but U16's dedicated pass (FOV/Speed/Sensitivity/SpecialEffect toggles, Defaults, Decide, Back screenshots reviewed, bugs fixed & re-shot) is not evidenced. | **PENDING MAC** |
| **17** | Simulator verification II (match end-to-end incl. MENU pause) | No Mac/simulator here; no report. Depends on U14 (menu step) + fresh E2E run per `tasks/U17_sim_verify_match_e2e.md`. | **PENDING MAC** |
| **18** | Device build + package + fetch | `SESSION_CONTEXT.md` lists DONE, but `U18_DEVICE_BUILD.md` is not in this workspace and the IPA is not accessible from Windows. **Structural issue:** the U18 task requires "sources are the accepted merged version (U13/U14 included)", yet U14 is still a stub in the snapshot → confirm which sources the current canonical IPA was built from (see §3). Last pre-U18 canonical noted in the task: 391,465,321 B, sha256 `87d5b5ff…` (2026-12-24 13:45 UTC). | **CTX accepted provisionally; must be REDONE or re-confirmed after U14** |
| **19** | IPA validation | `SESSION_CONTEXT.md` lists DONE; `U19_IPA_VALIDATION.md` not in workspace; validator not runnable here. Validator (`context/validate_ipa.sh`) checks: file size/sha256, zip integrity, single `.app` bundle, Info.plist keys, Mach-O arm64 + codesign, resources, dev-junk. | **CTX accepted provisionally; re-run after rebuild** |
| **20** | Final audit + delivery | This pre-audit. | **IN PROGRESS (main agent finalises)** |

**Accounting check (for the main agent):**
- `SESSION_CONTEXT.md`: accepted = U1–U13, U18, U19 = **15/20 → 75%**, matching the reported
  `task4.txt = 75%`. Arithmetic is consistent with the accepted list, **provided** U14/U16/U17
  stay pending and U18/U19 remain valid for the delivered IPA.
- **Do not** advance task4 for U14 (stub), U15 (until Mac verify), U16, U17.
- Once U15's Mac check passes it can be accepted (+5% → 80% max before U14/U16/U17).
- `set-progress.sh done` must only be called after: U14 implemented + compiles + sim shot;
  U16 + U17 sim passes; U15 Mac parse/zh-hant title check; device rebuild + package + fetch
  **of the post-U14 sources**; U19 re-validation on that IPA; ledger/status/unit-plan updated;
  one IPA only under `/var/jb/tmp/dg/`.

---

## 3. Critical findings / risks for the main agent

1. **U14 blocker (confirmed in source).** `Sources/MatchUI.swift:586-589` `gameMenuOpen()` is a
   no-op. Tapping `GameMenuOpenButton` only logs `Match: GameMenuOpenButton pressed phase=…`
   and returns; no `WB_GameMenu` overlay, no Settings/Title/Back/`QuitDialogue`, no pause of
   HUD/world (only `after()` timer holding scaffolding exists). U17's E2E step "MENU pause
   (`WB_GameMenu`, U14)" cannot pass until this is implemented.
2. **Canonical IPA vs accepted sources.** U18/U19 are listed DONE while U14 is pending. Either
   the canonical IPA was built without the menu (so it must be rebuilt after U14) or with
   unaccepted intermediate edits. The only U18 precondition note available is the merged
   U13/U14 requirement. **Action:** check phone `U18_DEVICE_BUILD.md` / `U19_IPA_VALIDATION.md`,
   compare IPA build mtime + embedded source behavior against `Sources/` (e.g. a quick sim
   check of the MENU button in the delivered build), and rebuild + re-fetch + re-validate the
   canonical IPA once U14 is merged and U15/U16/U17 are confirmed.
3. **`Bar_Souls.json` truncation disclosure conflicts with the snapshot.** `SESSION_CONTEXT.md`
   "known gaps" states `Resources/text/Bar_Souls.json` is truncated at 152,064 bytes mid-row
   `SOULS_COMMON_REJECTION01_010`, but in this workspace copy (and `native/Resources/text`)
   `Bar_Souls.json` is **198,794 bytes, parses cleanly, 162 rows, 0 missing/empty zh-Hant**, and
   `SOULS_COMMON_REJECTION01_010` is present with 15 language cells. `context/u15_audit.md`
   also reported 162 rows / 0 missing on the phone. **Action:** `sha256sum` the phone copy
   against the workspace copy; if the phone/full-host copy is good, remove the disclosure;
   if it is really truncated, restore it from the workspace copy before the final build.
4. **Stale project docs.** `context/v12-unit-plan.md` header says "task4.txt 55% | DONE 9/20"
   and marks rows 9, 10, 11, 13, 18, 19, 20 PENDING (contradicts SESSION_CONTEXT 75% and
   U9–U13 accepted). `context/status.md` stops at 2026-12-23 16:32 (before U8 acceptance).
   `context/evidence-ledger.md` is the 3D-intro-only ledger (no v1.2 rows).
   `context/release_notes.md` is the 2026-12-21 release (old SHA `0597d62c…`, 153 MiB, says
   title shows "Ver.1.0.0" and match rules simplified) — **must be rewritten** for the final
   delivery. The main agent must update `memory/projects/Goddess/{status,evidence-ledger,
   v12-unit-plan}.md` (phone memory) — drafts in §5/§6.
5. **Reports missing from this workspace.** `A01_NOTES.md`, `A02_CARD_EFFECTS.md`,
   `A03_ROUND_END.md`, `A04_GAMEMENU.md`, `U15_VERSION_TEXT_VERIFY.md`,
   `U16_SIM_SETTINGS_VERIFY.md`, `U17_SIM_MATCH_E2E.md`, `U18_DEVICE_BUILD.md`,
   `U19_IPA_VALIDATION.md` are not in `C:\agent-kit` (only task specs exist under `tasks/`).
   Presumably they live in phone memory/agent workspaces; the main agent should ensure they
   are archived alongside memory before declaring U20 done.

---

## 4. Real verification outputs from this pre-audit

Host: Windows, Python 3.12.10. Read-only checks over `C:\agent-kit`.

### 4.1 Text tables (`Resources/text/*.json`)

```
text_files: 17
  BarTalk.json:    size=235603 rows=200 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Bar_Femme.json:  size=43361  rows=36  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Bar_Souls.json:  size=198794 rows=162 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Battle.json:     size=120529 rows=235 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  DEMO.json:       size=3842   rows=5   langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Drink.json:      size=3356   rows=12  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  EndingCall.json: size=11961  rows=26  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Event.json:      size=206635 rows=200 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  FamRule.json:    size=36559  rows=38  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Help.json:       size=24063  rows=14  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Item.json:       size=58803  rows=38  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Past.json:       size=38483  rows=26  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  SoulsSkill.json: size=121014 rows=108 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  System.json:     size=18822  rows=33  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Trick.json:      size=102199 rows=72  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  Trophy.json:     size=37477  rows=70  langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
  UI.json:         size=79673  rows=172 langs=15 en_idx=1 zh_idx=3 zh_missing=0 zh_empty=0
tables_passing_structural_check: 17 / 17
Resources/text vs native/Resources/text: no differences
System.json:SYS_VERSION_000 -> ja=Ver.1.0.2 en=Ver.1.0.2 zh-hant=Ver.1.0.2 th=Ver. 1.0.2
System.json:SYS_COPYRIGHT  -> ©Alliance Arts Inc. (ja/en/zh-hant/th)
1.2 zh-Hant strings:
  '接關繼續'         -> UI.json:SYS_05BTN_END_020
  '豐饒女神'         -> BarTalk.json:BAR_TALK_PHASE020_030_010; UI.json:SYS_DIALOGUE_FEMMEART_03_TITLE
  '你喜歡被人束縛吧' -> Battle.json:BATTLE_F-TRICK_LIMIT_000
  '讓我來束縛你吧'   -> Battle.json:BATTLE_F-TRICK_LIMIT_010
  '不行了'           -> BarTalk.json:BAR_TALK_CHALLENGE_093_000; Battle.json:BATTLE_WIN_PHASE010_010
  '不過如果對手是達令' -> Bar_Femme.json:BAR_F_START000_PHASE000_010
```

(Disclosure: the workspace copy of `Bar_Souls.json` parses cleanly — see §3.3 for the
conflicting truncation note.)

### 4.2 Info.plist (Python plistlib)

```
CFBundleIdentifier = 'com.pukey.drunkengoddessreflux'
CFBundleShortVersionString = '1.0.2'
CFBundleVersion = '1'
MinimumOSVersion = '16.0'
```

### 4.3 Source snapshot checks (PowerShell `Select-String`, read-only)

```
Flow.swift:362  tree.setText("Version", sysT("SYS_VERSION_000"))          # U15 edit present
Sources/*.swift grep 'Ver\.1\.0\.0|1\.0\.0' -> no matches                  # stale literal gone
MatchUI.swift:586-589  /// Unit 14 hook: full WB_GameMenu pause overlay.
                       private func gameMenuOpen() {
                           // implemented with WB_GameMenu (unit 14)
                       }
Sources/*.swift grep 'WB_GameMenu|QuitDialogue|SoulButton' -> only the 3 MatchUI comments above
Rules.swift:1495 v12_rules_selftest   -> 13 log(...) assertions (1504-1520)
Rules.swift:972/980/987 HardModifiers -> rule_ignores_alcohol / Astaquila rule_ok / rule_combo_weight
GameData.swift:141-142,283-291       -> hard rule arrays parsed
Settings.swift:324 v12_settings_selftest -> 34 log(...) assertions
Settings.swift:93-96 7 resolutions; :100-105 15 languages
SettingsUI.swift SettingsController / WB_Setting tabs TabBasic, TabSound, TabLanguage
Resources/wb: 99 JSON incl. WB_GameMenu.json, WB_GameMenu_QuitDialogue.json,
  WB_GameMenu_SoulButton.json, WB_GameMenu_OpenButton.json, WB_Setting.json, WB_MainGame.json,
  WB_MainGame_BeforeStart_V2.json, WB_MainGame_DrinkResult.json, WB_GameOver.json,
  WB_GameOver_StatusUp.json, WB_GameOver_Gauge.json
Sources vs native/Sources: 22/22 SHA-256 SAME; no native-only files
```

### 4.4 Not run (and why)

- `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, simulator shots, device
  build/package, `validate_ipa.sh`, IPA/phone checks: **not available on this Windows host —
  PENDING MAC / PENDING PHONE**. No Swift toolchain is installed here (`swift`/`swiftc` not on
  PATH).

---

## 5. Mac / phone verification checklist to close U20 (exact commands)

Run on the full Mac build workspace (`/Users/runner/gd/native2`, after syncing the final
sources incl. U14) unless noted "phone":

```sh
# 0. Sync final sources from phone source of truth (phone side, after U14 merged):
#    cd /var/jb/tmp/goddess/native && tar cf - Sources/*.swift Info.plist build.sh package.sh \
#      | /var/jb/tmp/opencode/bin/macssh 'tar xf - -C /Users/runner/gd/native2'

# 1. Parse + simulator build (Mac)
cd /Users/runner/gd/native2
xcrun swiftc -parse Sources/*.swift            # expect: clean, no output
sh build.sh simulator                          # expect: rc=0, "built build/simulator/DrunkenGoddess.app"

# 2. U15 zh-Hant + version on simulator (Mac)
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl spawn booted defaults write com.pukey.drunkengoddessreflux dg.settings.lang -string zh-hant
xcrun simctl launch booted com.pukey.drunkengoddessreflux
#    -> screenshot title: Version = Ver.1.0.2; 新遊戲 / 繼續 / 設定 / 結束遊戲; ©Alliance Arts Inc.

# 3. U14 sim shot: WB_GameMenu over Drunken Deception card screen; Back returns to same state
#    (use existing v12matchtest.sh / simrun.sh + fetchshot.sh harness; record dg.log lines).

# 4. U16 / U17 full pass per tasks/U16_sim_verify_settings.md and U17_sim_match_e2e.md
#    (settings toggles incl. SpecialEffect/FOV/Speed/Sensitivity/Defaults/Decide/Back;
#     match start -> bottles -> glass -> drink -> hand -> cards -> FamRule deception/View Hand
#     -> MENU pause -> round/win/lose -> result buttons).

# 5. Rebuild device + package + fetch ONE canonical IPA (Mac -> phone)
sh build.sh device                             # expect rc=0, "built build/device/DrunkenGoddess.app"
sh package.sh DrunkenGoddess.ipa               # record size / sha256 / path
#    fetch atomically to /var/jb/tmp/dg/DrunkenGoddess.ipa
# phone:
unzip -t /var/jb/tmp/dg/DrunkenGoddess.ipa
ls -la /var/jb/tmp/dg/                         # exactly ONE *.ipa
sha256sum /var/jb/tmp/dg/DrunkenGoddess.ipa

# 6. U19 validator (phone)
sh context/validate_ipa.sh /var/jb/tmp/dg/DrunkenGoddess.ipa   # expect RESULT: PASS

# 7. Bar_Souls parity (phone vs workspace snapshot)
sha256sum /var/jb/tmp/goddess/native/Resources/text/Bar_Souls.json
#    workspace copy: 198,794 bytes, 162 rows, SOULS_COMMON_REJECTION01_010 present
```

---

## 6. Drafts for project-memory updates (main agent to apply)

### 6.1 `memory/projects/Goddess/v12-unit-plan.md` — header + status rows

Header: `Current: task4.txt 75% | DONE 15/20 rows | Updated: 2026-12-25`

Rows to change from PENDING to DONE (evidence from SESSION_CONTEXT; keep existing evidence
text where present):

| # | status | evidence to record |
|---|---|---|
| 9 | DONE | `A01_NOTES.md`; MatchCards.swift + hand wiring in MatchUI.swift |
| 10 | DONE | `A02_CARD_EFFECTS.md`; all 10 Trick cards via MatchUI/Rules |
| 11 | DONE | shots `u11b_*`, `u11c_*`, `u11e_res.png`; bonus panel fixed vs ref224 |
| 13 | DONE | `A03_ROUND_END.md`; Rules.swift sync_progress + MatchUI growth guards |
| 18 | DONE | `U18_DEVICE_BUILD.md` — **re-confirm/redo after U14 merge** (record size/sha256/mtime) |
| 19 | DONE | `U19_IPA_VALIDATION.md` — **re-run on final IPA** |
| 15 | PENDING MAC → DONE after verify | Flow.swift:362 `sysT("SYS_VERSION_000")` + 17/17 text tables + Info.plist 1.0.2 verified in snapshot; Mac parse + sim zh-hant title pending |
| 14, 16, 17 | PENDING | U14 stub at MatchUI.swift:586-589; U16/U17 need Mac simulator evidence |
| 20 | PENDING | this pre-audit; main agent finalises |

### 6.2 `memory/projects/Goddess/evidence-ledger.md` — add a v1.2 section

Append (after the existing 3D-intro ledger):

```md
## v1.2 update evidence (2026-12-25, U20 pre-audit on Windows RDP snapshot 01:13 UTC)
VERIFIED (source snapshot, Windows pre-audit):
- Sources == native/Sources (22 files SHA-256 identical).
- Rules.swift 1.0.2 HardModifiers (rule_ignores_alcohol / rule_ok / rule_combo_weight) +
  GameData hard arrays + v12_rules_selftest 13 assertions.
- Settings.swift 16 DGSet slots, defaults/ranges, 7 resolutions, 15 languages, persistence keys +
  v12_settings_selftest 34 assertions.
- SettingsUI.swift WB_Setting tabs/rows/footer; settings applied in Walk/Bar/Flow/Match.
- Flow.swift:362 uses sysT("SYS_VERSION_000"); Info.plist 1.0.2 / bundle / minOS 16.0;
  17/17 text tables 15 langs, en idx1, zh-hant idx3, 0 missing/empty zh-Hant; SYS_VERSION_000 =
  Ver.1.0.2; 1.2 zh-Hant lines present (接關繼續/豐饒女神/你喜歡被人束縛吧/讓我來束縛你吧/不行了/不過如果對手是達令).
- Resources/text == native/Resources/text; wb 99 JSON incl. WB_GameMenu*, WB_Setting, GameOver.
ACCEPTED FROM MAIN-AGENT CONTEXT (not re-verifiable on Windows):
- U3 sim baseline, U4/U5 selftest runtime results, U6 V12UITEST 30/30, U7 walk settings shots,
  U8-U13 sim match shots/logs, U18 device build/package/fetch, U19 validator PASS.
PENDING / DISCLOSED:
- U14 WB_GameMenu pause overlay NOT implemented in snapshot (MatchUI.swift:586-589 stub).
- U15 Mac swiftc -parse + sim zh-hant title screenshot pending.
- U16 / U17 simulator verification reports not produced.
- U18/U19 must be redone or explicitly re-confirmed on the final post-U14 IPA.
- Bar_Souls.json: workspace copy complete (198,794 B, 162 rows); phone truncation note to be
  rechecked and the disclosure removed or fixed.
- U18/U19 report files and A01-A04 / U15 reports not present in the Windows workspace snapshot.
CARRIED-FORWARD FIDELITY DISCLOSURES (unchanged):
- 3D intro corridor/bar/glass are sampled movie frames / stand-ins / custom Metal approximation;
  EV/MG lighting partial (right pillar lower half dark, floor tiles brighter, MG backlight uniform).
- Missing original assets: T2DArray_Choise_* hands, M_UI_BurnFireField, MI_Boot_Fam_ChromaKey,
  MP_MainGame_Runskill / DG_Pick WB JSON, T_Num_10.
- FamTrickHelp overlay not visible (U12); FamRule rule_change()==false branch simplified.
- Match board rebuilt from WB widgets + Rules.swift; 3D board effects/liquid/glow approximated.
- Out of scope: multiplayer/network, Search 3D scenes, Win11 Smart App Control.
```

### 6.3 `memory/projects/Goddess/status.md` — final section skeleton

```md
## v1.2 update delivery (2026-12-25) — task4 XX%
- Canonical IPA: /var/jb/tmp/dg/DrunkenGoddess.ipa — <SIZE> B, sha256 <SHA256>, mtime <UTC>,
  <ENTRIES> entries, bundle com.pukey.drunkengoddessreflux 1.0.2 (1), minOS 16.0, arm64, ad-hoc.
- One IPA only under /var/jb/tmp/dg/ (list output).
- U1–U13, U18, U19 accepted; U14/U15/U16/U17/U20 per §2 of U20_FINAL_AUDIT.md.
- Verification: <validator result>, <sim shot names>, <logs>.
- Gaps/disclosures: see evidence-ledger v1.2 section.
```

---

## 7. Final delivery summary skeleton (to be filled after Mac/phone steps)

> **Drunken Goddess Reflux — native iOS port v1.2 update**
> **IPA:** `/var/jb/tmp/dg/DrunkenGoddess.ipa` (only IPA in the folder)
> **Size:** `<SIZE>` B · **SHA-256:** `<SHA256>` · **Built:** `<UTC mtime>` · **Entries:** `<N>`
> **Bundle:** `com.pukey.drunkengoddessreflux` · **Version:** 1.0.2 (build 1) · **Min iOS:** 16.0 · **arm64**, ad-hoc signed
>
> **What changed in v1.2**
> - 1.0.1 Settings (`WB_Setting`) — Basic/Sound/Language tabs; Special Effects toggle, Exploration FOV 80 (70–110), Movement Speed 100% (50–130), Look Sensitivity default 3, look invert; 7 resolutions, 15 languages; Defaults/Decide/Back with dirty confirm; applied to walk/bar/match; persisted in UserDefaults.
> - 1.0.1 Game menu (`WB_GameMenu`) pause overlay from MENU on Drunken Deception (Settings / Title with `QuitDialogue` confirm / Back), pausing match timers, world and HUD, resuming on close — `[status: U14 pending in snapshot → must be implemented before delivery]`.
> - 1.0.1 View Hand on Femme's Deception proposals (read-only `WB_MainGame_BeforeStart_V2` fan, Back returns to proposal).
> - 1.0.2 Rules `HardModifiers` — Strong: Astaquila ignores the 50% max-intoxication requirement; Demon's Decree+Astaquila and Femme's Blessing+Astaquila combo weights ×2; normal rule unchanged (`v12_rules_selftest` 13/13).
> - 1.0.2 text/version — title version from `System/SYS_VERSION_000` (`Ver.1.0.2`); 17 data tables include 1.2 zh-Hant lines; `Info.plist` 1.0.2.
> - Native match rebuilt on real WB widgets + Rules: Match foundation/HUD, hand & card widgets, all 10 Trick cards, bottles/glass/drink/result, FamRule deception + View Hand, round end/growth/result.
>
> **Verification evidence**
> - `xcrun swiftc -parse Sources/*.swift`: `<clean/pending>`
> - Simulator build `build.sh simulator`: `<rc=0 + date>`
> - Settings `V12UITEST PASS 30/30`; Rules selftest `13/13`; Settings selftest `34/34`
> - Sim shots/logs: `m8i.png`, `u11b_*`, `u11c_*`, `u11e_res.png`, `u12*`, `<U14/U16/U17 shot names>`; `dg.log` `<no crash/errors>`
> - Text-table check: 17/17 tables, 15 languages, 0 missing/empty zh-Hant; 1.2 zh-Hant lines present
> - Device build + package: `<rc=0, commands>`; `unzip -t` `<OK>`; `validate_ipa.sh`: `<RESULT: PASS, checks N passed, 0 failed>`
> - `/var/jb/tmp/dg/` contains exactly one IPA: `DrunkenGoddess.ipa`
>
> **Remaining gaps / disclosures**
> - 3D intro (corridor/bar/glass) and match board effects are approximations/rebuilds over the shipped WB/Rules data, not the original UE rendering; lighting partial (EV right pillar lower half dark, floor tiles brighter, MG backlight panels slightly uniform).
> - Missing original assets/subs: `T2DArray_Choise_*` hands, `M_UI_BurnFireField`, `MI_Boot_Fam_ChromaKey`, `MP_MainGame_Runskill`/`DG_Pick` WB JSON, `T_Num_10`.
> - `FamTrickHelp` overlay not visible; `FamRule rule_change()==false` branch simplified.
> - `<Bar_Souls.json status after recheck>`.
> - Out of scope: multiplayer/network, Search 3D scenes, Win11 Smart App Control.
> - U14/U16/U17: `<status>`.

---

## 8. Ranked next actions (main agent)

1. **Implement U14** (`WB_GameMenu` overlay in `MatchUI.swift`: open from `gameMenuOpen()`,
   pause `menuPaused` + world/HUD, Settings/Title/Back, `WB_GameMenu_QuitDialogue` confirm,
   close → resume same card state) — currently a stub at `MatchUI.swift:586-589`. Dispatch
   A04 / Mac host; produce `A04_GAMEMENU.md`.
2. **Mac verify U15** (`xcrun swiftc -parse`, simulator zh-Hant title shot) and archive
   `U15_VERSION_TEXT_VERIFY.md`.
3. **Mac U16 + U17** simulator passes (settings options; full match E2E incl. MENU pause),
   archive `U16_SIM_SETTINGS_VERIFY.md`, `U17_SIM_MATCH_E2E.md`.
4. **Rebuild U18** from the final merged sources; fetch to the single canonical IPA; record
   size/sha256/mtime; **re-run U19** validator; update `U18_DEVICE_BUILD.md` / `U19_IPA_VALIDATION.md`.
5. **Reconcile `Bar_Souls.json`** parity + remove or fix the truncation disclosure.
6. **Update memory** (`status.md`, `evidence-ledger.md`, `v12-unit-plan.md`, `ACTIVE_TASK.md`,
   rewrite `release_notes.md`) using §6/§7; audit `set-progress.sh status` against accepted units;
   only then `set-progress.sh done "<result>"` and final delivery reply.

---

*Prepared by agent-5 on Windows RDP, 2026-12-25. No task-progress files, phone memory, or
`set-progress.sh` were touched. All Windows-run checks are read-only; Mac/phone items are
explicitly marked pending.*
