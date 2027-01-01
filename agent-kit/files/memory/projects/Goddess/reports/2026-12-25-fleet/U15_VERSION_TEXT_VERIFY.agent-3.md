# U15 — 1.2 version / text verification (Drunken Goddess native iPhone port v1.2)

- **Unit:** U15 (`tasks/U15_version_text_verify.md`)
- **Agent role:** A15 / agent-3
- **Host executed:** Windows RDP (`RUNNERVM4WWBS`, user `RDP`), no Xcode / `xcrun` / Swift toolchain / iOS simulator
- **Date:** 2026-12-25 20:11 UTC
- **Deliverable status:** **Source, plist and text-table verification COMPLETE on Windows (real command output below); Mac `xcrun swiftc -parse` and simulator screenshot/log checks are PENDING MAC.** No simulator output or screenshots were produced or fabricated here.

---

## 1. Environment / tooling actually available

| Item | Result |
|---|---|
| Workspace | `C:\agent-kit` (source copy: `Sources/`, `Resources/text`, `Resources/wb`, `Info.plist`, `build.sh`, `package.sh`) |
| `xcrun` / `swift` / `swiftc` / `simctl` | **Not present** — `Get-Command xcrun,swift,swiftc -ErrorAction SilentlyContinue` returned nothing |
| Python | 3.12.10 (used for `U15_text_check.py`, plistlib, JSON checks) |
| Swift syntax tool | `tree_sitter` 0.27.0 + `tree_sitter_swift` 0.7.4 (pip, installed earlier in this workspace; **syntax-only — no type-check, no UIKit SDK**) |
| Mac `xcrun swiftc -parse Sources/*.swift` | **PENDING MAC** |
| Simulator build / launch / screenshots / logs | **PENDING MAC** |
| New files added | `U15_text_check.py` (re-runnable static checker), `U15_VERSION_TEXT_VERIFY.md` (this report) |
| Source / plist / JSON edits | **None required / none made** — the required `Flow.swift` line and `Info.plist` values are already correct in this workspace |

---

## 2. Findings against the Goal items

### 2.1 Title version uses the text table (`Sources/Flow.swift`) — PASS, no edit needed

Verified actual bytes/lines of `Sources/Flow.swift`:

- `Flow.swift:5`:
  ```swift
  func sysT(_ k: String) -> String { TextDB.shared.text(table: "System", key: k) ?? "" }
  ```
- `Flow.swift:362` (raw bytes checked: `b'setText("Version", sysT("SYS_VERSION_000"))\r\n   '`):
  ```swift
  tree.setText("Version", sysT("SYS_VERSION_000"))
  ```
- `Flow.swift:363` (copyright label also table-driven):
  ```swift
  tree.setText("©Alliance Arts Inc.", sysT("SYS_COPYRIGHT"))
  ```
- `Select-String -Path Sources\*.swift -Pattern 'Ver\.1\.0\.0'` returned **no matches**; `U15_text_check.py` independently confirms `"Ver.1.0.0"` / `'Ver.1.0.0'` is absent from all `Sources/*.swift`.
- `WB_Title.json` (single-line JSON) has `Root/Version` → `TextBlock` with asset binding `{"table":"DA_LocalizeTextData_System","key":"SYS_VERSION_DEMO_000"}` (asset default value is `DEMO`), so the runtime override at `Flow.swift:362` is **required** and present. `Root/©Alliance Arts Inc.` is bound to `DA_LocalizeTextData_System/SYS_COPYRIGHT`; `Flow.swift:363` sets the same visible text via `sysT("SYS_COPYRIGHT")`.
- Runtime resolution: `TextDB.setLanguage` lowercases/empty→`en` (`Core.swift:224,231`), `langIndex` matches table languages case-insensitively and falls back to `en` (`Core.swift:242-243`), `SYS_VERSION_000` in `System.json` is `Ver.1.0.2` (all languages except `th`; see §2.4). `Settings.effectiveLanguage` maps empty stored language to `en` (`Settings.swift:246`), and `zh-hant` is in `Settings.languages` (`Settings.swift:101`).
- No edit was applied to `Flow.swift` (already matches the required line).

### 2.2 `Info.plist` — PASS (actual parsed values + source lines)

Read with Python `plistlib` and source line check:

| Key | Actual value | `Info.plist` line |
|---|---|---|
| `CFBundleIdentifier` | `com.pukey.drunkengoddessreflux` | `Info.plist:9-10` |
| `CFBundleShortVersionString` | `1.0.2` | `Info.plist:19-20` |
| `CFBundleVersion` | `1` | `Info.plist:21-22` |
| `MinimumOSVersion` | `16.0` | `Info.plist:23-24` |
| `CFBundleDevelopmentRegion` | `en` | `Info.plist:5-6` |
| `CFBundleExecutable` / `CFBundleName` | `DrunkenGoddess` / `DrunkenGoddess` | `Info.plist:7-8,13-14` |

No edit needed; bundle id and version already match v1.2 (1.0.2).

### 2.3 All 17 text tables validated — PASS (real `U15_text_check.py` output)

Command:
```powershell
cd C:\agent-kit
python U15_text_check.py > C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode\u15_out.txt
# exit code 0; output lines: 191 PASS, 0 FAIL
```

Actual table block from the output (bytes = actual file size on disk, `zh_miss`/`zh_empty` over `rows`, `all_empty` = any empty cell in any of the 15 columns, `zh==en` = number of rows whose zh-Hant string equals English, e.g. shared `YES`/`NO`/`Ver.1.0.2`/`©Alliance Arts Inc.`):

```text
table            bytes  rows langs  idx1 idx3     zh_miss zh_empty all_empty zh==en  notes
BarTalk.json    235603   200    15  en   zh-hant        0        0         0      0
Bar_Femme.json   43361    36    15  en   zh-hant        0        0         0      0
Bar_Souls.json  198794   162    15  en   zh-hant        0        0         0      0  complete JSON (198794 bytes, not truncated); SOULS_COMMON_REJECTION01_010 zh-Hant present=True
Battle.json     120529   235    15  en   zh-hant        0        0         0      1
DEMO.json         3842     5    15  en   zh-hant        0        0         0      0
Drink.json        3356    12    15  en   zh-hant        0        0         0      0
EndingCall.json  11961    26    15  en   zh-hant        0        0         0      4
Event.json      206635   200    15  en   zh-hant        0        0         0      0
FamRule.json     36559    38    15  en   zh-hant        0        0         0      0
Help.json        24063    14    15  en   zh-hant        0        0         0      0
Item.json        58803    38    15  en   zh-hant        0        0         0      0
Past.json        38483    26    15  en   zh-hant        0        0         0      0
SoulsSkill.json 121014   108    15  en   zh-hant        0        0         0      0
System.json      18822    33    15  en   zh-Hant        0        0         0      4  capitalized schema (zh-Hans/zh-Hant/pt-BR)
Trick.json      102199    72    15  en   zh-hant        0        0         0      4
Trophy.json      37477    70    15  en   zh-hant        0        0         0      1
UI.json          79673   172    15  en   zh-hant        0        0         0     32
TOTAL rows=1447 zh_missing=0 zh_empty=0 all_other_empty=0
```

Verified by the script for **all 17 tables**:

- Exactly the 17 expected tables exist under `Resources/text/`: `BarTalk, Bar_Femme, Bar_Souls, Battle, DEMO, Drink, EndingCall, Event, FamRule, Help, Item, Past, SoulsSkill, System, Trick, Trophy, UI` (total files: 17, total bytes 1,341,174).
- Every table parses as JSON with `langs` (15) + `rows` (dict of 15-string arrays); every table has `en` at index 1 and `zh-hant` at index 3 **case-insensitively**. `System.json` is the only table using capitalized codes `zh-Hans`, `zh-Hant`, `pt-BR`; `TextDB` lowercases both sides (`Core.swift:231,242`), so it resolves correctly.
- Every row is a list of 15 strings; **zh-Hant missing = 0, zh-Hant empty = 0 across all 1,447 rows**; **0 empty cells in any other language column** in all 17 tables.
- `System.json` `SYS_VERSION_000`: `Ver.1.0.2` in `ja, en, zh-Hans, zh-Hant, ko, fr, de, pl, ru, pt-BR, es, es-419, it, tr`; **`th` = `Ver. 1.0.2`** (extra space, actual data — unchanged). `SYS_COPYRIGHT`: `©Alliance Arts Inc.` in en and zh-Hant.
- **`Bar_Souls.json` actual state:** complete valid JSON, **198,794 bytes**, 162 rows, 15 languages, **0 missing / 0 empty zh-Hant cells** — it is **not truncated in this workspace**. `SOULS_COMMON_REJECTION01_010` zh-Hant is present and non-empty (`若渴望吾輩之力量，\n便承認不寬容之罪，告解吧。`, 23 characters including newline).
- `U15_text_check.py` final line:
  ```text
  SUMMARY PASS 0 failed; 1447 text rows, 74 audited zh-Hant values, 17 tables
  ```

### 2.4 Audited zh-Hant values from the actual JSON files — PASS (74/74)

Every value below was asserted by `U15_text_check.py` against the actual `Resources/text/*.json` zh-Hant column (and all 74 PASS lines are in the run output). `\n` denotes a JSON newline escape.

- **`System.json`**: `SYS_VERSION_000` = `Ver.1.0.2`; `SYS_COPYRIGHT` = `©Alliance Arts Inc.`; `SYS_POSE_000` = `什麼什麼？`; `SYS_POSE_010` = `怎麼了？`; `SYS_POSE_020` = `好啊。我等你。`; `SYS_POSE_030` = `小憩一下吧。`; `SYS_POSE_040` = `在想事情嗎？`
- **`UI.json` title labels / settings**: `SYS_05BTN_TTL_000` = `新遊戲`; `SYS_05BTN_TTL_010` = `繼續`; `SYS_05BTN_TTL_020` = `設定`; `SYS_05BTN_TTL_030` = `結束遊戲`; `SYS_05BTN_TTL_040` = `Discord`; `SYS_05BTN_TTL_050` = `X(Twitter)`; `SYS_05BTN_TTL_061` = `CREDIT`; `SYS_05BTN_TTL_070` = `刪除存檔`; `SYS_05BTN_LNG_030` = `繁體中文`; `SYS_05BTN_SET_000` = `SETTING`; `SYS_05BTN_SET_060` = `要套用設定嗎？`; `SYS_05BTN_SET_075` = `低`; `SYS_05BTN_SET_ADD_000` = `特殊特效`; `SYS_05BTN_SET_020` = `變更基本設定。`; `SYS_05BTN_SET_021` = `變更聲音設定。`; `SYS_05BTN_SET_022` = `變更語言設定。`
- **`UI.json` menu / turns / confirm / dialogue**: `SYS_05BTN_MNU_010` = `醉酒把戲`; `SYS_05BTN_MNU_011` = `設定`; `SYS_05BTN_MNU_012` = `標題畫面`; `SYS_05BTN_MNU_013` = `結束遊戲`; `SYS_05BTN_MNU_014` = `返回`; `SYS_05BTN_MNU_015` = `LEVEL`; `SYS_05BTN_MNU_020` = `醉意值上限`; `SYS_05BTN_MNU_021` = `剩餘機會（蠟燭數）`; `SYS_05BTN_MNU_022` = `初始手牌數`; `SYS_05BTN_MNU_023` = `手牌上限`; `SYS_05BTN_MNU_024` = `靈魂`; `SYS_05BTN_MNU_030` = `NEW`; `SYS_05BTN_MNU_040` = `要返回標題畫面嗎？\n不會儲存進行中的該局遊戲。`; `SYS_05BTN_MNU_041` = `要結束遊戲嗎？\n不會儲存進行中的該局遊戲。`; `SYS_05BTN_MNU_050` = `？？？`; `SYS_05BTN_MNU_051` = `所需醉意值：{0}`; `SYS_05BTN_TURN_000` = `Level {0}`; `SYS_05BTN_TURN_010` = `局 {0}`; `SYS_05BTN_TURN_020` = `TURN`; `SYS_05BTN_SET_061` = `YES`; `SYS_05BTN_SET_062` = `NO`; `SYS_DIALOGUE_FEMMEART_03_TITLE` = `豐饒女神`
- **`Battle.json`**: `BATTLE_F-TRICK_LIMIT_000` = `你喜歡被人束縛吧？`; `BATTLE_F-TRICK_LIMIT_010` = `讓我來束縛你吧？`; `BATTLE_WIN_PHASE010_010` = `不行了……！！`
- **`Bar_Femme.json`**: `BAR_F_START000_PHASE000_010` = `……我輸了……不過如果對手是達令，\n我或許還能再戰好幾次呢……？`
- **`Trick.json`**: `SYS_00TRK_01_00` = `檢查`; `SYS_00TRK_00_01` = `Lv. 1`; `SYS_00TRK_01_02` = `點火，確認一個酒杯裡的內容物。\n有30%的機率隨機再確認一杯。`
- **`SoulsSkill.json`**: `SOULS_UNIQUE_PRIDE01_NAME` = `傲慢之魂Ⅰ`; `SOULS_UNIQUE_PRIDE01_TEXT` = `地獄之酒「路西法苦艾酒」會出現在俄羅斯輪盤中。\n飲用後的下個抽牌階段，獲得醉酒把戲「天堂地獄」。`; `SOULS_UNIQUE_PRIDE02_NAME` = `傲慢之魂Ⅱ`; `SOULS_UNIQUE_PRIDE02_TEXT` = `醉酒把戲卡「天堂地獄」獲得強化，\n依醉意值解放 Lv. 2 的效果。`; `SOULS_UNIQUE_PRIDE03_NAME` = `傲慢之魂Ⅲ`; `SOULS_UNIQUE_PRIDE03_TEXT` = `醉酒把戲卡「天堂地獄」獲得強化，\n依醉意值解放 Lv. 3 的效果。`; `SOULS_UNIQUE_PRIDE04_NAME` = `傲慢之魂Ⅳ`; `SOULS_UNIQUE_PRIDE04_TEXT` = `醉酒把戲卡「天堂地獄」獲得強化，\n依醉意值解放 Lv. MAX 的效果。`; `SOULS_COMMON_PRIDE05_NAME` = `傲慢之魂Ⅴ`; `SOULS_COMMON_PRIDE05_TEXT` = `下一局，地獄之酒「路西法苦艾酒」的出現機率提升。`; `SOULS_UNIQUE_SLOTH01_NAME` = `怠惰之魂Ⅰ`; `SOULS_UNIQUE_SLOTH01_TEXT` = `地獄之酒「貝爾菲格蜜酒」會出現在俄羅斯輪盤中。\n飲用後的下個抽牌階段，獲得醉酒把戲「錯亂之鐘」。`; `SOULS_UNIQUE_SLOTH02_NAME` = `怠惰之魂Ⅱ`; `SOULS_UNIQUE_SLOTH02_TEXT` = `醉酒把戲卡「錯亂之鐘」獲得強化，\n依醉意值解放 Lv. 2 的效果。`; `SOULS_UNIQUE_SLOTH03_NAME` = `怠惰之魂Ⅲ`; `SOULS_UNIQUE_SLOTH03_TEXT` = `醉酒把戲卡「錯亂之鐘」獲得強化，\n依醉意值解放 Lv. 3 的效果。`; `SOULS_UNIQUE_SLOTH04_NAME` = `怠惰之魂Ⅳ`; `SOULS_UNIQUE_SLOTH04_TEXT` = `醉酒把戲卡「錯亂之鐘」獲得強化，\n依醉意值解放 Lv. MAX 的效果。`; `SOULS_COMMON_SLOTH05_NAME` = `怠惰之魂Ⅴ`
- Note: level-5 keys use the `SOULS_COMMON_*05_*` prefix (not `SOULS_UNIQUE_*05_*`), matching the actual JSON.

### 2.5 1.2 zh-Hant marker strings in the tables — PASS

Script substring search across the zh-Hant column of all 17 tables (actual results):

- `接關繼續` → `UI.json` key `SYS_05BTN_END_020` (1 hit)
- `豐饒女神` → `UI.json` key `SYS_DIALOGUE_FEMMEART_03_TITLE` (+ `BarTalk.json` key `BAR_TALK_PHASE020_030_010`)
- `不行了` → `Battle.json` key `BATTLE_WIN_PHASE010_010` (+ `BarTalk.json` key `BAR_TALK_CHALLENGE_093_000`)

### 2.6 Swift syntax verification available on Windows — syntax-only PASS, `swiftc` PENDING MAC

- No Swift compiler/toolchain is installed on this Windows host (`Get-Command xcrun,swift,swiftc` empty); the task's Windows RDP note applies.
- Tree-sitter Swift parse (syntax only, **not** type-checking) over all **22** `Sources/*.swift` files:
  ```text
  tree-sitter swift files parsed: 22 errors: 0
  ```
- Full Swift parse/type-check and simulator verification remain **PENDING MAC**:
  ```sh
  xcrun swiftc -parse Sources/*.swift
  sh build.sh simulator
  ```

---

## 3. Mac verifier commands and expected checks (PENDING MAC)

No simulator/screenshot evidence was produced on Windows. Run on the Mac simulator host with this workspace synced into the Mac build workspace:

```sh
# 0) Syntax-only parse and simulator build
xcrun swiftc -parse Sources/*.swift          # expected: no diagnostics, exit 0
python3 U15_text_check.py                    # expected: exit 0, SUMMARY PASS 0 failed; 1447 rows, 74 audited values, 17 tables
sh build.sh simulator                        # expected: simulator .app rebuilt (rc=0)

# 1) Cold-launch Title in zh-Hant (no DG_LANG hook exists; prefs write is the simplest launch-path test)
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl spawn booted defaults write com.pukey.drunkengoddessreflux dg.settings.lang -string zh-hant
xcrun simctl spawn booted defaults read com.pukey.drunkengoddessreflux dg.settings.lang   # expected: zh-hant
xcrun simctl launch booted com.pukey.drunkengoddessreflux

# 2) Capture Title screenshot (or use the project's existing screenshot helper) for evidence
```

**Expected Title screen (verify from a real simulator screenshot/log; not observed on Windows):**

- `Version` text node = **`Ver.1.0.2`** (from `System.json` `SYS_VERSION_000`, set at `Flow.swift:362`), on the title movie background.
- Copyright = **`©Alliance Arts Inc.`** (`Flow.swift:363`).
- Title button labels in zh-Hant: `新遊戲`, `繼續` (disabled without a save), `設定`, `結束遊戲`; secondary title labels `Discord`, `X(Twitter)`, `CREDIT`, `刪除存檔`.
- Check for missing-glyph boxes on CJK text (the font fallback note in `context/u15_audit.md:210`; the minimal Windows workspace does not contain `Resources/fonts`, so glyph rendering could only be checked on the Mac/full host).
- Cleanup while app is not running:
  ```sh
  xcrun simctl spawn booted defaults delete com.pukey.drunkengoddessreflux dg.settings.lang
  ```

**Alternative runtime-path check (optional, tests in-app Language tab):** launch with `SIMCTL_CHILD_DG_SCREEN=settings SIMCTL_CHILD_DG_STEP=2 xcrun simctl launch --console booted com.pukey.drunkengoddessreflux`, pick `繁體中文` (`SYS_05BTN_LNG_030` → key `030`; `SettingsUI.swift` `pickLanguage`/`decide`), press Decide, confirm `要套用設定嗎？` (`SYS_05BTN_SET_060`) with Yes; Settings description/labels should switch immediately (e.g. `變更語言設定。`), and after closing Settings the title Version should read `Ver.1.0.2`. Also verify `Settings → Sound/Basic/Language` tabs render and the Language grid shows 15 buttons (covered by the U16 checks).

**Persistence check (optional):**
```sh
xcrun simctl spawn booted defaults read com.pukey.drunkengoddessreflux dg.settings.lang   # zh-hant
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl launch booted com.pukey.drunkengoddessreflux                                # relaunch: Title remains zh-Hant
```

**Evidence to record in this report before U15 acceptance on Mac:** exit status of `xcrun swiftc -parse`, build exit status, actual screenshot path(s), simulator console/log line if any, and the actual rendered `Version` string. These are **PENDING MAC** here.

---

## 4. Acceptance checklist (`tasks/U15_version_text_verify.md`)

| Goal / acceptance item | Status | Evidence |
|---|---|---|
| 1. `Flow.swift` title version uses `sysT("SYS_VERSION_000")`; stale hardcoded `"Ver.1.0.0"` gone | **PASS (static)** | `Flow.swift:362` exact line + raw bytes; no `Ver.1.0.0` in `Sources/*.swift`; `Flow.swift:5` `sysT` definition |
| 2. `Info.plist` `CFBundleShortVersionString` = `1.0.2`, bundle id `com.pukey.drunkengoddessreflux` | **PASS (static)** | `Info.plist:9-10`, `Info.plist:19-20`; parsed with `plistlib` |
| 3. Validate all 17 text tables (15 langs, en idx 1, zh-hant idx 3 case-insensitive; `SYS_VERSION_000` = `Ver.1.0.2` en+zh-hant; count/report missing/empty zh-Hant; report `Bar_Souls.json` actual state) | **PASS (real Python run)** | `U15_text_check.py`: 191 PASS / 0 FAIL, exit 0; 1447 rows, 0 missing/0 empty zh-Hant, 0 other empty; `Bar_Souls.json` 198,794 bytes valid/complete, 162 rows; `SYS_VERSION_000` en/zh-hant = `Ver.1.0.2` |
| 4. Verify zh-Hant 1.2 strings exist; record key → zh-Hant table from actual JSON | **PASS (real Python run)** | 74 audited values PASS (§2.4); markers `接關繼續`, `豐饒女神`, `不行了` present (§2.5) |
| 5. Syntax verification (`xcrun swiftc -parse` on Mac, or available on Windows with pending note) | **PARTIAL / PENDING MAC** | No Swift toolchain on Windows; tree-sitter syntax parse 22/22 files, 0 errors (syntax-only); `xcrun swiftc -parse Sources/*.swift` pending on Mac |
| 6. Document exact simulator commands + expected Title for Mac verifier | **DONE (documented)** / execution **PENDING MAC** | §3; expected `Version` = `Ver.1.0.2`, buttons `新遊戲`/`繼續`/`設定`/`結束遊戲`, `©Alliance Arts Inc.` |
| Do not touch U14 (GameMenu) or unrelated sources | **PASS** | No source edits made at all in this unit; only added `U15_text_check.py` + this report |
| Real outputs only, no placeholders/invented screenshots | **PASS** | Outputs pasted in §1–§2; all simulator/screenshot items marked PENDING MAC |

---

## 5. Remaining gaps / disclosures

1. **Mac verification not executed here** — `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, simulator launch with `dg.settings.lang = zh-hant`, and screenshot/log capture are **PENDING MAC**. Tree-sitter parse is syntax-only and does not substitute for `swiftc` type-checking.
2. **No source edits were required** — `Flow.swift:362` and `Info.plist` already match the v1.2 target in this workspace (the earlier `context/u15_audit.md` described a stale `Flow.swift` hardcode on the phone source; the workspace copy is already fixed). `release_notes.md` is not present in the minimal Windows workspace, so the optional stale-note cleanup at `context/u15_audit.md` §5 (full-host `release_notes.md:17`) was not done here.
3. **Thai data quirk** — `System.json` `SYS_VERSION_000` column `th` is `"Ver. 1.0.2"` with an extra space (all other 14 columns are `"Ver.1.0.2"`). Left unchanged as source data; flagged for awareness. For zh-Hant the value is exactly `Ver.1.0.2`.
4. **In-place language switch caveat from prior audit** — `context/u15_audit.md:183-186` notes `WBTreeView.refreshAllTexts()` does not clear `dynamicText` on nodes set via `setText`/`setLoc`; for zh-Hant the Version/Copyright strings are identical to English so the title shows the correct value either way, but a `th` switch while the title tree is alive could show stale spacing until the title rebuilds/relaunches. Not changed in U15 (outside minimal scope; runtime behavior pending Mac check).
5. **`WB_Title.json` asset default** — `Root/Version` binds `SYS_VERSION_DEMO_000` (`DEMO`), which is intentionally overridden at runtime by `Flow.swift:362`; no JSON edit needed. Layout is auto-sized (`bAutoSize: true`), 18 px source → 24 pt native (`Oswald-Medium` via font book), so `Ver.1.0.2` fits; visual confirmation is PENDING MAC.
6. **Fonts / full resources absent in this minimal workspace** — `Resources/fonts`, `Resources/img`, movie frames, etc. live on the phone/full Mac host; CJK glyph fallback and the title movie background can only be verified visually on the Mac simulator.
7. **U14 (GameMenu) was not touched.**

---

## 6. File change list

| File | Action | Notes |
|---|---|---|
| `Sources/Flow.swift` | none (verified) | `Flow.swift:5` `sysT`; `Flow.swift:362` `tree.setText("Version", sysT("SYS_VERSION_000"))`; `Flow.swift:363` copyright `sysT("SYS_COPYRIGHT")` |
| `Info.plist` | none (verified) | bundle id / version / minimum OS checked |
| `Resources/text/*.json` (17 files) | none (verified) | all parse; 0 missing/empty zh-Hant; 0 empty cells in all columns |
| `U15_text_check.py` | added | Re-runnable Python 3 static checker (real output: 191 PASS / 0 FAIL, exit 0) |
| `U15_VERSION_TEXT_VERIFY.md` | added | This report |
