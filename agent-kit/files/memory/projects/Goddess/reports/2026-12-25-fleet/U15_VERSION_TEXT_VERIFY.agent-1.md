# U15 — 1.2 version / text verification

- **Unit:** U15 (task4 +5%) — 1.2 version / text verification
- **Agent / report:** A15 / `U15_VERSION_TEXT_VERIFY.md`
- **Workspace:** `C:\agent-kit` (Windows RDP host)
- **Date:** 2026-12-25
- **Status:**
  - **VERIFIED HERE (Windows):** source line, `Info.plist`, all 17 text tables, `SYS_VERSION_000`, 34 required zh-Hant key/value checks, Bar_Souls workspace state.
  - **PENDING MAC:** `xcrun swiftc -parse Sources/*.swift`, simulator launch/screenshot verification. This Windows host has no Xcode, `xcrun`, `swift`, or `swiftc`.

## Verdict

- `Sources/Flow.swift:362` already contains the exact required table-driven line:
  `tree.setText("Version", sysT("SYS_VERSION_000"))`.
  No source edit was needed or made in this run. No `Ver.1.0.0` literal exists in any of the 22 `Sources/*.swift` files.
- `Info.plist` is `com.pukey.drunkengoddessreflux`, `CFBundleShortVersionString = 1.0.2`, build `1`, minOS `16.0`.
- All 17 `Resources/text/*.json` tables parse as valid JSON, each has 15 languages with `en` at index 1 and `zh-hant` at index 3 (case-insensitive), every row has 15 cells, and there are **0 missing/empty zh-Hant cells** across 1,447 rows.
- `System.json/SYS_VERSION_000` is `Ver.1.0.2` in both `en` and `zh-Hant` (only `th` uses the known `Ver. 1.0.2` space variant).
- All 34 required 1.2 / title / menu / settings / Trick / SoulsSkill zh-Hant values match the actual JSON. Raw output: `u15_check_output.txt`; checker: `check_u15_text.py`.

## 1. Source and Info.plist checks

Commands / evidence:

- `Sources/Flow.swift:5`
  ```swift
  func sysT(_ k: String) -> String { TextDB.shared.text(table: "System", key: k) ?? "" }
  ```
- `Sources/Flow.swift:362` (exact line; current workspace line, no edit required)
  ```swift
  tree.setText("Version", sysT("SYS_VERSION_000"))
  ```
- `Sources/Flow.swift:363-368` still overrides the copyright with `sysT("SYS_COPYRIGHT")` and adjusts the font/top offset as before.
- `Sources/*.swift` search: 22 files scanned, no `Ver.1.0.0` literal.
- `Info.plist:9-10` `CFBundleIdentifier` = `com.pukey.drunkengoddessreflux`.
- `Info.plist:19-20` `CFBundleShortVersionString` = `1.0.2`.
- `Info.plist:21-22` `CFBundleVersion` = `1`.
- `Info.plist:23-24` `MinimumOSVersion` = `16.0`.

`WB_Title.json` is a single-line minified JSON file (0 LF); key bindings were inspected by JSON node path (no line numbers exist in that file):

| WB_Title node path | Binding key | Resolved zh-Hant value |
|---|---|---|
| `/Root[4]/Version` | default `SYS_VERSION_DEMO_000`; overridden at `Flow.swift:362` to `SYS_VERSION_000` | `Ver.1.0.2` |
| `/Root[5]/©Alliance Arts Inc.` | `SYS_COPYRIGHT` | `©Alliance Arts Inc.` |
| `/Root[1]/VerticalBox_0[0]/Button_NewGame` | `SYS_05BTN_TTL_000` | `新遊戲` |
| `/Root[1]/VerticalBox_0[1]/Button_Continue` | `SYS_05BTN_TTL_010` | `繼續` |
| `/Root[1]/VerticalBox_0[3]/Button_Setting` | `SYS_05BTN_TTL_020` | `設定` |
| `/Root[1]/VerticalBox_0[4]/Button_Exit` | `SYS_05BTN_TTL_030` | `結束遊戲` |

## 2. Text-table verification (real Python check)

Command (UTF-8 output captured to `u15_check_output.txt`):

```powershell
cmd /c "set PYTHONIOENCODING=utf-8&& python check_u15_text.py > u15_check_output.txt 2>&1"; $LASTEXITCODE
```

Result: **exit code 0** — `U15 CHECK PASS (17/17 tables, 1447 rows, 0 missing/empty zh-Hant cells, 34 required strings)`.

All 17 text JSON files are single-line minified files (0 LF), so keys are located by key name rather than line number. Table summary from the real run:

| Table | Bytes | Rows | Langs | en idx | zh-hant idx | Missing/empty zh-Hant |
|---|---:|---:|---:|---:|---:|---:|
| Bar_Femme.json | 43,361 | 36 | 15 | 1 | 3 | 0 |
| Bar_Souls.json | 198,794 | 162 | 15 | 1 | 3 | 0 |
| BarTalk.json | 235,603 | 200 | 15 | 1 | 3 | 0 |
| Battle.json | 120,529 | 235 | 15 | 1 | 3 | 0 |
| DEMO.json | 3,842 | 5 | 15 | 1 | 3 | 0 |
| Drink.json | 3,356 | 12 | 15 | 1 | 3 | 0 |
| EndingCall.json | 11,961 | 26 | 15 | 1 | 3 | 0 |
| Event.json | 206,635 | 200 | 15 | 1 | 3 | 0 |
| FamRule.json | 36,559 | 38 | 15 | 1 | 3 | 0 |
| Help.json | 24,063 | 14 | 15 | 1 | 3 | 0 |
| Item.json | 58,803 | 38 | 15 | 1 | 3 | 0 |
| Past.json | 38,483 | 26 | 15 | 1 | 3 | 0 |
| SoulsSkill.json | 121,014 | 108 | 15 | 1 | 3 | 0 |
| System.json | 18,822 | 33 | 15 | 1 | 3 | 0 |
| Trick.json | 102,199 | 72 | 15 | 1 | 3 | 0 |
| Trophy.json | 37,477 | 70 | 15 | 1 | 3 | 0 |
| UI.json | 79,673 | 172 | 15 | 1 | 3 | 0 |
| **TOTAL** | | **1,447** | | | | **0** |

`System.json` uses capitalized `zh-Hans` / `zh-Hant` / `pt-BR`; the checker and `TextDB` match language codes case-insensitively, so the `zh-hant` index is still **3** everywhere. `SYS_VERSION_000` values from the actual table:

```text
en       = 'Ver.1.0.2'
zh-Hant  = 'Ver.1.0.2'
th       = 'Ver. 1.0.2' (known extra-space locale variant)
```

## 3. Required zh-Hant strings (actual JSON values)

Every key below was checked by `check_u15_text.py`; **34/34 passed**. `\n` below denotes the JSON newline escape. These cover the audited 1.2 strings plus title, menu, settings, Trick and SoulsSkill entries from `context/u15_audit.md`.

| Table | Key | zh-Hant value |
|---|---|---|
| System | `SYS_VERSION_000` | `Ver.1.0.2` |
| System | `SYS_COPYRIGHT` | `©Alliance Arts Inc.` |
| UI | `SYS_05BTN_TTL_000` | `新遊戲` |
| UI | `SYS_05BTN_TTL_010` | `繼續` |
| UI | `SYS_05BTN_TTL_020` | `設定` |
| UI | `SYS_05BTN_TTL_030` | `結束遊戲` |
| UI | `SYS_05BTN_END_020` | `接關繼續` |
| UI | `SYS_DIALOGUE_FEMMEART_03_TITLE` | `豐饒女神` |
| Battle | `BATTLE_F-TRICK_LIMIT_000` | `你喜歡被人束縛吧？` |
| Battle | `BATTLE_F-TRICK_LIMIT_010` | `讓我來束縛你吧？` |
| Battle | `BATTLE_WIN_PHASE010_010` | `不行了……！！` |
| Bar_Femme | `BAR_F_START000_PHASE000_010` | `……我輸了……不過如果對手是達令，\n我或許還能再戰好幾次呢……？` |
| UI | `SYS_05BTN_MNU_010` | `醉酒把戲` |
| UI | `SYS_05BTN_MNU_013` | `結束遊戲` |
| UI | `SYS_05BTN_SET_ADD_000` | `特殊特效` |
| Trick | `SYS_00TRK_01_00` | `檢查` |
| Trick | `SYS_00TRK_01_02` | `點火，確認一個酒杯裡的內容物。\n有30%的機率隨機再確認一杯。` |
| SoulsSkill | `SOULS_UNIQUE_PRIDE01_NAME` | `傲慢之魂Ⅰ` |
| SoulsSkill | `SOULS_UNIQUE_PRIDE01_TEXT` | `地獄之酒「路西法苦艾酒」會出現在俄羅斯輪盤中。\n飲用後的下個抽牌階段，獲得醉酒把戲「天堂地獄」。` |
| SoulsSkill | `SOULS_COMMON_PRIDE05_NAME` | `傲慢之魂Ⅴ` |
| SoulsSkill | `SOULS_UNIQUE_SLOTH01_NAME` | `怠惰之魂Ⅰ` |
| SoulsSkill | `SOULS_COMMON_SLOTH05_NAME` | `怠惰之魂Ⅴ` |

Additional audited values that also passed in the script output: `SYS_05BTN_MNU_011`=`設定`, `012`=`標題畫面`, `014`=`返回`, `020`=`醉意值上限`, `021`=`剩餘機會（蠟燭數）`, `022`=`初始手牌數`, `023`=`手牌上限`, `024`=`靈魂`, `SYS_05BTN_SET_020`=`變更基本設定。`, `021`=`變更聲音設定。`, `022`=`變更語言設定。`, and `Trick/SYS_00TRK_00_01`=`Lv. 1`.

## 4. `Bar_Souls.json` actual workspace state

- Workspace file: `Resources/text/Bar_Souls.json`
- Size: **198,794 bytes**
- Last byte: `0x7D` (`}`)
- SHA-256: `facd740e601d9957b918db177ef809e095ef2738bacdf6306ce1ddeb511d3670`
- Valid JSON: **True**; rows: **162**; all 15 cells per row; 0 missing/empty zh-Hant.
- `SOULS_COMMON_REJECTION01_010` is present; its zh-Hant value is:
  `若渴望吾輩之力量，\n便承認不寬容之罪，告解吧。`
- `SESSION_CONTEXT.md` / `context/u15_audit.md` record a known phone-side file truncated at **152,064 bytes** mid-row `SOULS_COMMON_REJECTION01_010`. That describes the phone copy noted in the context snapshot; the workspace copy actually checked here is complete and valid as reported above. This Windows run did not access or modify the phone file.

## 5. Raw command output

Command and exit status:

```text
cmd /c "set PYTHONIOENCODING=utf-8&& python check_u15_text.py > u15_check_output.txt 2>&1"; $LASTEXITCODE
0
```

Full output read back from `u15_check_output.txt`:

```text
=== U15 version / text verification ===
workspace: C:\agent-kit
[PASS] Sources/Flow.swift:362: tree.setText("Version", sysT("SYS_VERSION_000"))
[PASS] Sources/Flow.swift: sysT() helper is defined before use
[PASS] Sources/Flow.swift: sysT() reads System table
[PASS] Sources/*.swift: no "Ver.1.0.0" literal (22 files scanned)
[PASS] Info.plist: CFBundleIdentifier = 'com.pukey.drunkengoddessreflux'
[PASS] Info.plist: CFBundleShortVersionString = '1.0.2'
[PASS] Info.plist: CFBundleVersion = '1'
[PASS] Info.plist: MinimumOSVersion = '16.0'

=== Text tables (17 files under Resources/text/) ===
Table                Bytes   Rows Langs en_idx zh_idx  zh_missing_or_empty
--------------------------------------------------------------------------
Bar_Femme.json       43361     36    15      1      3                    0
Bar_Souls.json      198794    162    15      1      3                    0
BarTalk.json        235603    200    15      1      3                    0
Battle.json         120529    235    15      1      3                    0
DEMO.json             3842      5    15      1      3                    0
Drink.json            3356     12    15      1      3                    0
EndingCall.json      11961     26    15      1      3                    0
Event.json          206635    200    15      1      3                    0
FamRule.json         36559     38    15      1      3                    0
Help.json            24063     14    15      1      3                    0
Item.json            58803     38    15      1      3                    0
Past.json            38483     26    15      1      3                    0
SoulsSkill.json     121014    108    15      1      3                    0
System.json          18822     33    15      1      3                    0
Trick.json          102199     72    15      1      3                    0
Trophy.json          37477     70    15      1      3                    0
UI.json              79673    172    15      1      3                    0
--------------------------------------------------------------------------
TOTAL                        1447                                        0
[PASS] 17 text tables present (expected 17)
[PASS] all 17 text tables parsed as valid JSON
[PASS] missing/empty zh-Hant cells across all tables = 0
[PASS] every table has 15 languages, en at index 1, zh-hant at index 3 (case-insensitive)
[PASS] every row in every table is a 15-cell array

=== System.json SYS_VERSION_000 ===
en       = 'Ver.1.0.2'
zh-Hant  = 'Ver.1.0.2'
th       = 'Ver. 1.0.2' (known extra-space locale variant)
[PASS] System.json SYS_VERSION_000 en = 'Ver.1.0.2'
[PASS] System.json SYS_VERSION_000 zh-Hant = 'Ver.1.0.2'

=== Required zh-Hant strings ===
[PASS] System.json :: SYS_VERSION_000 = 'Ver.1.0.2'
[PASS] System.json :: SYS_COPYRIGHT = '©Alliance Arts Inc.'
[PASS] UI.json :: SYS_05BTN_TTL_000 = '新遊戲'
[PASS] UI.json :: SYS_05BTN_TTL_010 = '繼續'
[PASS] UI.json :: SYS_05BTN_TTL_020 = '設定'
[PASS] UI.json :: SYS_05BTN_TTL_030 = '結束遊戲'
[PASS] UI.json :: SYS_05BTN_END_020 = '接關繼續'
[PASS] UI.json :: SYS_DIALOGUE_FEMMEART_03_TITLE = '豐饒女神'
[PASS] Battle.json :: BATTLE_F-TRICK_LIMIT_000 = '你喜歡被人束縛吧？'
[PASS] Battle.json :: BATTLE_F-TRICK_LIMIT_010 = '讓我來束縛你吧？'
[PASS] Battle.json :: BATTLE_WIN_PHASE010_010 = '不行了……！！'
[PASS] Bar_Femme.json :: BAR_F_START000_PHASE000_010 = '……我輸了……不過如果對手是達令，\n我或許還能再戰好幾次呢……？'
[PASS] UI.json :: SYS_05BTN_MNU_010 = '醉酒把戲'
[PASS] UI.json :: SYS_05BTN_MNU_011 = '設定'
[PASS] UI.json :: SYS_05BTN_MNU_012 = '標題畫面'
[PASS] UI.json :: SYS_05BTN_MNU_013 = '結束遊戲'
[PASS] UI.json :: SYS_05BTN_MNU_014 = '返回'
[PASS] UI.json :: SYS_05BTN_MNU_020 = '醉意值上限'
[PASS] UI.json :: SYS_05BTN_MNU_021 = '剩餘機會（蠟燭數）'
[PASS] UI.json :: SYS_05BTN_MNU_022 = '初始手牌數'
[PASS] UI.json :: SYS_05BTN_MNU_023 = '手牌上限'
[PASS] UI.json :: SYS_05BTN_MNU_024 = '靈魂'
[PASS] UI.json :: SYS_05BTN_SET_ADD_000 = '特殊特效'
[PASS] UI.json :: SYS_05BTN_SET_020 = '變更基本設定。'
[PASS] UI.json :: SYS_05BTN_SET_021 = '變更聲音設定。'
[PASS] UI.json :: SYS_05BTN_SET_022 = '變更語言設定。'
[PASS] Trick.json :: SYS_00TRK_01_00 = '檢查'
[PASS] Trick.json :: SYS_00TRK_00_01 = 'Lv. 1'
[PASS] Trick.json :: SYS_00TRK_01_02 = '點火，確認一個酒杯裡的內容物。\n有30%的機率隨機再確認一杯。'
[PASS] SoulsSkill.json :: SOULS_UNIQUE_PRIDE01_NAME = '傲慢之魂Ⅰ'
[PASS] SoulsSkill.json :: SOULS_UNIQUE_PRIDE01_TEXT = '地獄之酒「路西法苦艾酒」會出現在俄羅斯輪盤中。\n飲用後的下個抽牌階段，獲得醉酒把戲「天堂地獄」。'
[PASS] SoulsSkill.json :: SOULS_COMMON_PRIDE05_NAME = '傲慢之魂Ⅴ'
[PASS] SoulsSkill.json :: SOULS_UNIQUE_SLOTH01_NAME = '怠惰之魂Ⅰ'
[PASS] SoulsSkill.json :: SOULS_COMMON_SLOTH05_NAME = '怠惰之魂Ⅴ'
required key/value checks: 34/34 passed

=== File integrity note: Bar_Souls.json ===
workspace size = 198794 bytes; last byte = 0x7D ('}'); valid JSON = True
sha256 = facd740e601d9957b918db177ef809e095ef2738bacdf6306ce1ddeb511d3670
rows = 162; SOULS_COMMON_REJECTION01_010 present = True
context/SESSION_CONTEXT phone note: truncated at 152,064 bytes mid-row SOULS_COMMON_REJECTION01_010; the workspace copy above is what was checked here.

U15 CHECK PASS (17/17 tables, 1447 rows, 0 missing/empty zh-Hant cells, 34 required strings)
```

## 6. Swift syntax verification — PENDING MAC

Windows toolchain check (real output):

```text
> foreach ($c in 'swift','swiftc','xcrun') { $g = Get-Command $c -ErrorAction SilentlyContinue; if ($g) { "$c: $($g.Source)" } else { "$c: NOT FOUND" } }
swift: NOT FOUND
swiftc: NOT FOUND
xcrun: NOT FOUND
python --version
Python 3.12.10
```

No Swift parser or Xcode is installed on this Windows RDP host. Therefore `xcrun swiftc -parse Sources/*.swift` is **PENDING MAC** (not failed, not run here). Run on the full Mac build host from the synced native source directory:

```sh
cd /Users/runner/gd/native2
xcrun swiftc -parse Sources/*.swift
```

Expected result: exit code 0 with no parse diagnostics.

## 7. Exact Mac simulator verification steps — PENDING MAC

Per the U15 task and `context/u15_audit.md`, the launch path reads `dg.settings.lang` from `UserDefaults.standard`; there is no `DG_LANG` environment hook. Use these exact commands on the Mac simulator host after syncing `Sources/*.swift` and building the simulator app:

```sh
# 1. Cold-launch in zh-hant
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl spawn booted defaults write com.pukey.drunkengoddessreflux dg.settings.lang -string zh-hant
xcrun simctl launch booted com.pukey.drunkengoddessreflux

# 2. Optional readback (while not running)
xcrun simctl spawn booted defaults read com.pukey.drunkengoddessreflux dg.settings.lang
# expected: zh-hant

# 3. Cleanup after capture
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
xcrun simctl spawn booted defaults delete com.pukey.drunkengoddessreflux dg.settings.lang
```

Expected title screen after the U15 fix:

- `Version` = `Ver.1.0.2`
- Title buttons: `新遊戲` (`Button_NewGame`), `繼續` (`Button_Continue`, may be disabled/hidden when no save is available), `設定` (`Button_Setting`), `結束遊戲` (`Button_Exit`)
- Copyright: `©Alliance Arts Inc.`
- Secondary labels: `Discord`, `X(Twitter)`, `CREDIT`, `刪除存檔`

Optional runtime-path check without prefs write (uses the real Settings → Language tab):

```sh
xcrun simctl terminate booted com.pukey.drunkengoddessreflux
SIMCTL_CHILD_DG_SCREEN=settings SIMCTL_CHILD_DG_STEP=2 xcrun simctl launch booted com.pukey.drunkengoddessreflux
```

Select `繁體中文`, press Decide, confirm `要套用設定嗎？` with Yes, verify the Settings labels/description switch to zh-Hant, close Settings, and check the title labels + `Ver.1.0.2`. Save the simulator screenshot and `dg.log` as U15/U16 evidence; this Windows host did not run any simulator command.

## 8. Remaining gaps / disclosures

- **PENDING MAC:** `xcrun swiftc -parse Sources/*.swift` was not run here because no Swift/Xcode toolchain exists on this Windows host.
- **PENDING MAC:** simulator screenshot/log verification of zh-Hant title, settings, and the 1.2 strings is not claimed here; only source and JSON/file checks were possible in this workspace.
- **Font rendering check on Mac:** `Resources/fonts` contains no dedicated Traditional Chinese font; `WB_Title` CJK labels rely on iOS system fallback. Check for missing-glyph boxes visually during simulator verification.
- **Phone vs workspace `Bar_Souls.json`:** workspace copy is valid at 198,794 bytes (162 rows); `SESSION_CONTEXT.md` still records a 152,064-byte truncated phone copy. Resolve/sync on the phone/full host if the phone still has the truncated version.
- **Stale doc outside U15 source scope:** `context/release_notes.md:17` still says the title version shows `Ver.1.0.0`; optional doc cleanup for the main agent (not edited here).
- **No source edits made:** `Sources/Flow.swift:362` was already correct; added only `check_u15_text.py`, `u15_check_output.txt`, and this report in `C:\agent-kit`.
