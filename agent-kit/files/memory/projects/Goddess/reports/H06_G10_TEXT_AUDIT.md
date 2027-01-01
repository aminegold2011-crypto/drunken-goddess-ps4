# H06 — G10 localization audit: new G04/G05/G06/G11 screen strings

- **Unit:** H06 (overall-fidelity follow-up; NOT a G package, NOT part of the v1.2 20-unit / F ledger; never count in task4 X/20)
- **Owner:** agent-6 (G10 owner)
- **Date:** 2026-12-26 (UTC)
- **Workspace:** `C:\agent-kit` (Windows RDP host; no Xcode / Swift toolchain / simulator)
- **Canonical base:** main `ccb606a` — G01–G14 merged EXCEPT G03; workspace `Sources/` is the canonical base (the older `native/Sources` snapshot was not used)
- **Deliverable:** this report (`H06_G10_TEXT_AUDIT.md`)

---

## 1. Verdict summary

| Question | Result |
|---|---|
| Any missing text-table key in the audited G04/G05/G06/G11 paths? | **No.** 0 missing among all literal lookups, generated keys, ENDING/SOUL/TRICK/TIPS/HELP/SETTINGS families, and all 143 WB JSON `{table,key}` references. |
| Any empty language cell? | **No.** 17 tables × 1,447 rows × 15 languages = 21,705 cells, all non-empty. |
| Any hardcoded English not backed by source evidence? | **No.** All non-table literals are original C++ literals (`Not saved: safe mode is on`, `？？？？？`, `(+%d)`, page `%d / %d`), numeric/glyph/format strings, caller-supplied strings, or shipped staff-roll / script data strings. |
| Any source edits required? | **None.** No concrete key/lookup defect found, so no edits were made to `Sources/Localization.swift` or the 15 in-scope files. |
| Language switching / typography | Mechanism static-verified (see §4, §5). Runtime language-switch and glyph/fit rendering are **PENDING MAC**. |
| Compile / simulator verification | **PENDING MAC** (Windows host has no `xcrun swiftc`, no Xcode, no simulator). Static checks only. |

**Status legend used below**
- **VERIFIED** — static evidence in workspace sources/tables/assets and original C++ reference line up.
- **VERIFIED-LITERAL** — literal string matches the original shipped C++ literal (not a missing table lookup).
- **OVERRIDDEN** — WB JSON design-time sample/placeholder text that the Swift path overwrites or hides before display (static trace; pixels PENDING MAC).
- **PARTIAL / UNKNOWN** — not fully determinable on Windows (wiring or runtime rendering).
- **PENDING MAC** — must be executed/verified on the Mac build host.

---

## 2. Evidence base and method

- **Shipped text tables:** `Resources/text/*.json` — 17 tables (`BarTalk`, `Bar_Femme`, `Bar_Souls`, `Battle`, `DEMO`, `Drink`, `EndingCall`, `Event`, `FamRule`, `Help`, `Item`, `Past`, `SoulsSkill`, `System`, `Trick`, `Trophy`, `UI`), each `{langs, rows}` with 15 language columns in order: `ja, en, zh-hans, zh-hant, ko, fr, de, pl, ru, pt-br, es, es-419, it, tr, th`.
- **Widget layouts:** `Resources/wb/*.json` (99 files) — text props are `{table,key}` (table prefix `DA_LocalizeTextData_`) or raw `{src}`/`{inv}` design-time placeholders.
- **Game data:** `Resources/data/Game/Gameplay/MainGame/Tips/DA_Tips.json` (17 `Entries` with `TextKey`), `Resources/data/Game/Gameplay/MainGame/SkillItem/DA_SkillItemV2_*.json` (`RankRequiredAlcohol`), `Resources/data/Game/EventScript/StaffRoll/*` (raw staff-roll rows).
- **Port source:** `Sources/Localization.swift`, `Sources/SaveSystem.swift` (read-only; out of edit scope), `Sources/Flow.swift`, `Sources/WB.swift`, `Sources/WBView.swift`, `Sources/ScriptParser.swift`, `Sources/Settings.swift`, `Sources/Rules.swift`, `Sources/MatchUI.swift`, and all 15 in-scope files:
  `EventScene.swift`, `EndingScene.swift`, `CreditsScene.swift`, `ChoiceUI.swift`, `DialogueUI.swift`, `HelpUI.swift`, `ItemRewardUI.swift`, `RewardAcceptUI.swift`, `SearchHudUI.swift`, `SoulResultUI.swift`, `TipsUI.swift`, `ToastUI.swift`, `TrickListUI.swift`, `FrontEnd.swift`, `SettingsUI.swift`.
- **Original C++ reference:** `reference/reflux-player/Player/Source/DrunkenGoddess/` — `DGMenus.cpp`, `DGMatchUI.cpp`, `DGSearch.cpp`, `DGScript.cpp`, `DGMatch.cpp`.
- **Original text semantics ported in `Localization.swift`:** `TextDB.text(table:key:)` mirrors `FDGData::Text` — active language → `en` → `ja`, missing row logs `DG: no text <table>/<key>` and returns the key, drops `\r`, converts literal `\n`; `resolve` handles `{table,key}` and raw `{src}`/`{inv}`; `format` implements `{0}`, `{1}` with `{{`/`}}` escapes (`Localization.swift:21-24, 71-137`).

---

## 3. Findings

Status column uses the legend in §1. All "VERIFIED" table checks mean: key exists in the named table **and** every one of its 15 language cells is non-empty.

### 3.1 Localization core and helpers

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `Sources/Localization.swift:21-27` | `setLanguage(_:)` / `language` | Stores active language code (empty → `en`); mirrors `FDGData::SetLanguage`. No edit needed. | VERIFIED |
| `Sources/Localization.swift:71-84` | `text(table:key:)` | Active → `en` → `ja`; missing row logs and returns key; row without text returns `""`. Matches `FDGData::Text`. | VERIFIED |
| `Sources/Localization.swift:88-99` | `resolve(_:)` | `{table,key}` resolves via `TextDB.text`; raw `{src}`/`{inv}` returned verbatim (design placeholders only visible if Swift never overrides/hides them). | VERIFIED |
| `Sources/Localization.swift:102-137` | `format(_:_:)` | `{n}` substitution with `{{`/`}}` literal braces. `SYS_05BTN_MNU_051`, `SYS_05BTN_TURN_000`, `SYS_05BTN_TURN_010` contain `{0}` in all 15 languages. | VERIFIED |
| `Sources/SaveSystem.swift:9-14` | `g06T/g06UI/g06Trick/g06Item/g06Souls/g06Help` | All delegate to `TextDB.shared.text` on `UI/Trick/Item/SoulsSkill/Help`/argument table. Out of H06 edit scope (read-only). | VERIFIED (out-of-scope file) |
| `Sources/SaveSystem.swift:17-21` | `g06Fmt(_:_:)` | Manual `replacingOccurrences(of: "{\(i)}", with:)` instead of `TextDB.shared.format`. Behavior equivalent for the `{0}`-only strings used by `SYS_05BTN_MNU_051` (all 15 cells contain `{0}`, no `{{`/`}}`). | OUT-OF-SCOPE OBSERVATION — no edit (not an allowed file; no defect) |
| `Sources/Flow.swift:5-8` | `sysT/uiT/evT/helpT` | `TextDB.shared.text` on `System/UI/Event/Help`. | VERIFIED |
| `Sources/ScriptParser.swift:98-113` | `ScriptCmd.textArg` / `t(_:_:)` | `{"st":[table,key]}` resolves through `TextDB`; plain strings/numbers pass through as shipped script data. Mirrors `TextArg` (DGScript.cpp:60-65). | VERIFIED |
| `Sources/WBView.swift:99-101` | `WBNodeView.text` | `dynamicText ?? TextDB.shared.resolve(node.props["Text"])` — keyed props re-resolve on redraw; `dynamicText` is a frozen resolved string until caller re-sets it. | VERIFIED |

### 3.2 `FrontEnd.swift` (language select, boot, title, difficulty, confirm, title dialogues)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `FrontEnd.swift:572-586` | Language buttons `{table:"UI", key:"SYS_05BTN_LNG_" + lang.key}` | 15 keys `SYS_05BTN_LNG_000/010/020/030/040/050/060/070/080/090/100/110/120/130/140` all exist/populated. `Settings.languages` order (`Settings.swift` 96-103) matches table. Matches `UDGLanguageSelect::Ready` / `FillLanguages` (DGMenus.cpp:86-105). | VERIFIED |
| `FrontEnd.swift:613-623` | `languagePicked(_:)` | `Settings.shared.setLanguage(code)` → `TextDB.setLanguage`, `refreshAllTexts()`, `markLanguage(i)`, focus. Mirrors DGMenus.cpp:105. Log line uses `uiT("SYS_05BTN_LNG_" + key)`. | VERIFIED (static; runtime PENDING MAC) |
| `FrontEnd.swift:626-633` | `languageDecide()` | Sets language, saves, `showBoot()`. Mirrors DGMenus.cpp:108. | VERIFIED |
| `FrontEnd.swift:715` | Skip `LabelText` ← `UI/SYS_05BTN_EVT_000` | `setLoc(skip, "LabelText", table: "UI", key: "SYS_05BTN_EVT_000")`; key exists ("Skip"/"スキップ"). Matches DGMenus.cpp:128. | VERIFIED |
| `FrontEnd.swift:761-778` | `applyTitleLocalized()`: Version ← `System/SYS_VERSION_000`; Copyright node ← `System/SYS_COPYRIGHT`; logo `WidgetSwitcher_20` ja=1, zh-hans=2, else 0 | Both System keys exist/populated (`Ver.1.0.2`, `©Alliance Arts Inc.`). WB_Title raw `/Root/Version` points at `System/SYS_VERSION_DEMO_000` — overridden here with `System/SYS_VERSION_000` as in `UDGTitle::Ready` (DGMenus.cpp:148); copyright node name `"©Alliance Arts Inc."` (exact © at `FrontEnd.swift:765`) matches WB node name and WB key `System/SYS_COPYRIGHT`. Logo index matches `UDGTitle::LanguageChanged` (DGMenus.cpp:139-143). | VERIFIED / OVERRIDDEN (WB default) |
| `FrontEnd.swift:781-801`, `970-978` | `showTitle()` calls `applyTitleLocalized()`; `titleSettingsClosed()` re-applies after `refreshAllText()` | Title rebuilt on show and localized text re-applied on return from Settings. | VERIFIED (static) |
| `FrontEnd.swift:851` | New Game overwrite confirm ← `UI/SYS_05BTN_TTL_080` | Key exists/populated; matches DGMenus.cpp:158. | VERIFIED |
| `FrontEnd.swift:896-897` | Challenge choice labels = `uiT("SYS_05BTN_TTL_010") + " " + TextDB.shared.format(uiT("SYS_05BTN_TURN_010"), ["\(wins + 1)"])` and `uiT("SYS_05BTN_TTL_000")` | Keys exist/populated; format key has `{0}` in all 15 langs. Matches DGMenus.cpp:166-169 (`"{0} {1}"`, `SYS_05BTN_TTL_010`, `SYS_05BTN_TURN_010`, `TTL_000`). | VERIFIED |
| `FrontEnd.swift:936` | Challenge overwrite confirm ← `UI/SYS_05BTN_TTL_081` | Key exists/populated; matches DGMenus.cpp:174. | VERIFIED |
| `FrontEnd.swift:958-967` | TitleRemark CS_Title_Settings pick `SYS_SETTINGS_000/010/020/030` via `sysT` | All 4 exist/populated in **System** table. `WB_MainGame_DialogueText` scope exists in WB_Setting (expanded tree). | VERIFIED (static; runtime display PENDING MAC) |
| `FrontEnd.swift:984` | Credits fallback toast ← `uiT("SYS_05BTN_TTL_061")` | Key exists ("CREDITS"/"クレジット"); original opening WB_Credits button/heading uses same key. | VERIFIED |
| `FrontEnd.swift:994` | Exit confirm ← `UI/SYS_05BTN_TTL_090` | Key exists; matches DGMenus.cpp:182. | VERIFIED |
| `FrontEnd.swift:1035-1037` | CS_Title_Exit picks `SYS_EXIT_000/010/020` via `sysT` | All 3 exist/populated in System table. | VERIFIED |
| `FrontEnd.swift:1097-1108` | CS_Title_NewGame ← `SYS_NEWGAME_000`; CS_Title_Continue picks `SYS_CONTINUE_000/010/020` via `sysT` | All 4 exist/populated in System table. | VERIFIED |
| `FrontEnd.swift:358-368` | Difficulty coin: `Overlay_0` hidden (1), `Money_text` ← `"\(dgProgress.coins)"` | Overrides WB_Coin raw `100`/`+50`; matches `UDGCoin::Ready` (`Show("Overlay_0", false)`, `Set(Coins)`), DGMenus.cpp:431-441. | OVERRIDDEN (WB raw) |
| `FrontEnd.swift:370-408` | Difficulty `Choose`/`refreshGaugeAndStats`: `Text_CurrentXP/NextXP/CurrentLevel/MaxLevel`, `Text_AlcoholMax/LP/InitialHandCount/HandLimit` ← integer strings | Overrides WB_DifficultySelect/WB_GameOver_Gauge raw `50 / 100`, `10 / 10`, `0` placeholders with live progress/level values. Integers are non-localized in original (FromInt). | OVERRIDDEN (WB raw) |
| `FrontEnd.swift:433-445` | `helpPressed(prefix)` → `WB_TutorialDialog` `Text_Title` ← `Help/<prefix>_TITLE`, `Text_Body` ← `Help/<prefix>_TEXT` | Callers pass `HELP_030` (Coin) at line 1179 and `HELP_060` (Gauge/LEVEL) at line 1182. `Help/HELP_030_TITLE/_TEXT`, `HELP_060_TITLE/_TEXT` exist/populated; override raw WB_TutorialDialog `【見出し】`/`本文`. Matches DGMenus.cpp:435, 465. | VERIFIED / OVERRIDDEN |
| `FrontEnd.swift:1162-1187`, `1172-1176` | Difficulty modal handlers, WB_Common_Frame fade, HelpButtons HELP_030/HELP_060 | Ties coin/gauge help buttons to `helpPressed`; `YesButton`/`NoButton`/`Card_Normal`/`Card_Hard` wired. Labels come from WB keyed overrides (§3.18). | VERIFIED |
| `FrontEnd.swift:60-160` | `TitleDialogue` / `DialogueRunner` `setText(scope, "TextBlock_1Line"/"2Line_...", …)` | Text passed in is already-resolved `sysT(...)` string; no literal English in engine. | VERIFIED |
| `FrontEnd.swift:896-900` | Challenge choice buttons via `WBStore.component("WB_ChoiseSimpleButton", overrides:["ComponentText": label])` | Raw `NavText` `"aaaaaaaaaa"` in component replaced by label override; `applyOverrides` maps `ComponentText → NavText` (`WB.swift:74-83`). | OVERRIDDEN |

### 3.3 `SettingsUI.swift` (WB_Setting screen)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `SettingsUI.swift:125-140` | Language buttons `WB_Setting_ChoiceButtonLang` override `{table:"UI", key:"SYS_05BTN_LNG_" + lang.key}` | Same 15 keys as title language select; all exist/populated. Raw component `NavText` `"Choice"` replaced. | VERIFIED / OVERRIDDEN |
| `SettingsUI.swift:179-199` | `refreshRow`: option `ValueText` ← `Settings.displayValue`; volume `NavText` ← numeric (+`%` only for `.searchSpeed`) | Overrides WB_Setting raw `VALUE` / `50` placeholders. Option values re-resolve localized labels via `Settings.options(for:)` → `uiT("SYS_05BTN_SET_"+suffix)` at call time. Matches `UDGOptionRow::Refresh` / `UDGVolumeRow::Refresh`. | OVERRIDDEN; keys VERIFIED |
| `SettingsUI.swift:201-227` | `refreshAllRows()` / `changed()` / `pickLanguage()` | Rows refreshed after any change; selected-language marks updated. | VERIFIED (static) |
| `SettingsUI.swift:231-243` | `setTab`: `DescriptionText` ← `uiT("SYS_05BTN_SET_02\(t)")`, t∈0..2 → `SYS_05BTN_SET_020/021/022` | All 3 exist/populated ("Change general/sound/language settings."). Overrides raw WB_Setting `DescriptionText` default `SYS_05BTN_SET_020`. | VERIFIED / OVERRIDDEN |
| `SettingsUI.swift:248-275` (with `Settings.swift:155-182, 93-97`) | Option list labels: `Settings.options(for:)` uses `uiT("SYS_05BTN_SET_" + suffix)` suffixes `075-087`, `071-074`, `037`, `038`; resolution labels `"\(w)x\(h)"` | All 19 UI suffixes exist/populated; resolution labels are technical `WxH` strings (non-localized in original). Each option button `WB_Setting_ChoiceButton` override `ComponentText` replaces raw `"Choice"`. | VERIFIED / OVERRIDDEN |
| `SettingsUI.swift:397-419` | Confirm message ← `uiT("SYS_05BTN_SET_060")`; Yes/No from WB_Setting_Confirm keyed props `UI/SYS_05BTN_SET_061/062` | `SET_060/061/062` exist/populated ("Apply settings?", "YES", "NO"). `SYS_05BTN_SET_060` overrides the same keyed default on `MessageText`. Matches `UDGConfirm::Ready`. | VERIFIED |
| `SettingsUI.swift:362-377` | `applyPending()`: `Settings.apply` → `TextDB.setLanguage(effectiveLanguage)`; `stageVC.refreshAllTexts()`; `setTab(tab, relayout:false)`; `changed()` | Re-resolves: keyed props on redraw, description rewritten, option/volume dynamic values recomputed in new language via `refreshAllRows`. Mirrors `UDGSettingMenu` apply path. | VERIFIED (static; runtime PENDING MAC) |
| `SettingsUI.swift:444-607` | `runUITest()` debug self-test assertions (`SYS_05BTN_SET_021/022/060/075`) | Keys `SET_021/022/060/075` exist/populated (ja `低` for 075). Debug-only (`DG_SCREEN=settings`, `DG_STEP=6`); not user-facing runtime text; not executed here. | VERIFIED (static); execution PENDING MAC |
| WB_Setting keyed props (`WB_Setting.json` raw) | Tabs `LabelText`: `TabBasic` `UI/SYS_05BTN_SET_010`, `TabSound` `011`, `TabLanguage` `012`; rows `ComponentText`/`LabelText`: `Row_Quality 030`, `WindowMode 031`, `Resolution 032`, `FrameRate 033`, `SpecialScreenEffect ADD_000`, `TextSpeed 034`, `LookSensitivity 035`, `LookInvert 036`, `SearchFieldOfView ADD_010`, `SearchMoveSpeed ADD_020`, `KeyboardLayout 070`, `VolumeMaster 040`, `VolumeBGM 041`, `VolumeSE 042`, `VolumeVoice 043`; `DefaultButton 050`, `DecideButton 051`, `BackButton 052`; `WB_Common_Frame HeadingText SET_000` | All 24 keys exist/populated in UI table. `applyOverrides` in `WB.swift:73-125` maps `ComponentText → NavText`, `LabelText → Label`, `HeadingText → HeadingTextBlock`; tab/row labels are keyed props (not frozen `dynamicText`), so they re-resolve on redraw after language change. Raw placeholders replaced: `VALUE`, `50`, `▼`, `◀`, `▶`, `TAB`, `Volume`, `Label`, `Choice`. `WB_MainGame_DialogueText` raw `WWWW…` sizing placeholders filled by TitleRemark dialogue. | VERIFIED / OVERRIDDEN |

### 3.4 `EventScene.swift` (event/script screen, choices, panels, ending/credits hooks)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `EventScene.swift:267, 894-895` | Dialogue `cmd.t(0, "Text")` → `dlg.setText("MessageText", msg)` | `cmd.t` → `ScriptCmd.textArg` (`ScriptParser.swift:98-113`): `{st:[table,key]}` resolved through `TextDB`, plain script strings pass through (shipped Scripts.json data). Mirrors `FDGCmd::T`/`TextArg` (DGScript.cpp:66). | VERIFIED |
| `EventScene.swift:580` | Choices `cmd.texts(0, "Choices")` → `showChoice` → `ChoiceUI` | `ScriptCmd.texts` maps each entry through `textArg`; resolved/localized strings passed as button labels. | VERIFIED |
| `EventScene.swift:790-795` | Growth retry `cmd.t(0, "RetryText")` | Script-supplied localized/plain text; resolved same as dialogue. | VERIFIED |
| `EventScene.swift:801, 807, 811` | Panels: tutorial `cmd.t(0,"Title")` + `cmd.t(1,"Text")`; item get `Title`/`Text` + `cmd.s(2,"Image")` | Script-driven via `textArg`; no Swift literal English. Mirrors `ShowTutorial` / item-get commands. | VERIFIED |
| `EventScene.swift:887-895` | Script confirm dialog uses `WB_Setting_Confirm`, `MessageText` ← `cmd.t(0,"Text")` when non-empty | Keyed default is `UI/SYS_05BTN_SET_060`; script text overrides only if non-empty. | VERIFIED |
| `EventScene.swift:375, 388` | Panel title font `Font_Heading` size 40; body `Font_Main` size 30 | Original typography values in comments/source; rendering PENDING MAC (fonts not in workspace). | VERIFIED (code) / PENDING MAC (visual) |
| `EventScene.swift:495, 524` | ShowEnding → `EndingDirector.shared.showEnding(...)`; PlayStaffRoll → `CreditsController.shared.presentStaffRoll(...)` | Routes script endings/staff roll to G05 controllers. | VERIFIED |
| `EventScene.swift:318-333` | Choice buttons `b.title = label`; font size 28 if `label.count > 18` else 36 | Uses caller-supplied localized option labels; font-size rule is length-based (language-aware) not text-key related. | VERIFIED |

### 3.5 `EndingScene.swift` (WB_Ending)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `EndingScene.swift:25-47, 63-87` | `EndingSpec` defaults `table: "EndingCall"`; 11 specs (`END_000…END_100`) with heading/voice/name keys | Catalog uses 4 distinct heading keys (`END_HEADING_BAD`, `END_HEADING_TRUE_Q`, `END_HEADING_TRUE`, `END_HEADING_HAPPY`) + 11 voice + 11 name = 26 unique `EndingCall` rows, all exist and populated in 15 languages. | VERIFIED |
| `EndingScene.swift:362-371` | `showEnding`: heading/voice/name ← `TextDB.shared.text(table: spec.table, key: …)`; sets `FullVoiceText`, `NameText`, `HeadingRoot` visible, `HeadingTextBlock`, `HeadingSerifTextBlock`; hides `HeadingSerifTextBlock` when `full` | Overrides WB_Ending raw `NameText` `"PERDITION"`, `HeadingTextBlock` `"BAD END"`, `HeadingSerifTextBlock` `"「これで永遠に一緒だね？」"`. Matches DGScript.cpp:916-933 (`NameText` set in both layouts, `HeadingSerifTextBlock` hidden in Full). | VERIFIED / OVERRIDDEN (WB raw) |

### 3.6 `CreditsScene.swift` (WB_Credits)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `CreditsScene.swift:51-70` | Staff-roll rows loaded from `data/Game/EventScript/StaffRoll/<RowsTable>.json`, fields `Text`, `ImageSize`, `Style/Color`, etc. | Text originates from shipped data rows, not Swift literals and not a text table; original `DGMenus.cpp:356-415` draws the same raw staff-roll row strings (roles/names). Not a missing-key defect. | VERIFIED (data-sourced) |
| `CreditsScene.swift:139-141` | `Font_Main`, size × 4/3 | Mirrors `FDGData::Font(TEXT("Font_Main"), Size, TEXT("Main"))` and WBView Slate-point 4/3 px conversion (`WBView.swift:326-345`). | VERIFIED (code) / PENDING MAC (visual) |
| `CreditsScene.swift:338-351` | Skip button `WB_Common_SkipButton` `LabelText` ← `setLoc(..., table:"UI", key:"SYS_05BTN_EVT_000")` | Key exists/populated; matches `UDGStaffRoll::Ready` (DGMenus.cpp:416). | VERIFIED |
| WB_Credits keyed props | Heading `HeadingText` `UI/SYS_05BTN_TTL_061`; BackButton `UI/SYS_05BTN_SET_052`; scroll `▲`/`▼` raw `inv` glyph decorations; `BackGuideGlyph` `BCS_ButtonGuideGlyph` Action-based (draws ESC) | Keys exist/populated (`CREDITS`, `Back`). Raw `HeadingSerifTextBlock` sample hidden by `WB_Common_Frame` expansion (`WB.swift:138-147`, no `HeadingSerifText` override). | VERIFIED / OVERRIDDEN |

### 3.7 `ChoiceUI.swift` (WB_ChoiseSimple dialog)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `ChoiceUI.swift:29-78` | Caller-supplied `options: [String]` labels → `tree.setText(b, "NavText", label)` | Overrides WB_ChoiseSimpleButton raw `"aaaaaaaaaa"`. Callers: `FrontEnd.swift:895-900` (challenge dialog localized labels), `EventScene.swift:580` (`cmd.texts` localized choices), debug `Flow.swift:283` (debug opts only). Mirrors DGMenus.cpp:165-175. | VERIFIED / OVERRIDDEN |
| `ChoiceUI.swift:90-104` | `guidePressed` → `g06HelpKey(kind)` → `Help/HELP_xxx_TITLE/_TEXT` via `g06ShowTutorial(table:"Help", …)` | `g06HelpPages` mapping (`HelpUI.swift:13`) equals original `UDGHelp::Ready` page table `{"010","040","000","030","020","040","050","050","060"}` (DGMatchUI.cpp:372-386); `g06HelpKey` clamps 0…8. All 9 page slots map to existing rows: 7 unique pages (`HELP_000/010/020/030/040/050/060` `_TITLE`/`_TEXT`, 14 unique Help rows) all exist/populated in 15 languages. | VERIFIED |

### 3.8 `DialogueUI.swift` (search dialogue hosts)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `DialogueUI.swift:14-20` | Front-door line key: `level >= 3 ? "BAR_F_NEXTBATTLE_PHASE020_000" : "BAR_F_NEXTBATTLE_PHASE000_100"` via `g06T("Bar_Femme", key)` | Both `Bar_Femme` rows exist/populated (EN: "Darling... The key to the door is right here..." / "The key's over here."). Mirrors DGSearch.cpp:303. | VERIFIED |
| `DialogueUI.swift:58-66, 96-105` | `say(_:)` / `sayFrontDoorLine(level:)` set `WB_MainGame_DialogueText/TextBlock_1Line` with already-resolved text | Raw WB dialogue sizing `WWWW…` placeholders overwritten when text set. | VERIFIED |
| `DialogueUI.swift:84-126` | `approach(_ key)` stores UI key; tick sets `WB_ApproachMessage/TextBlock_Message` ← `g06UI(desiredApproach)`; `clearApproach()` clears | Door messages are `UI/` keys (e.g. `SYS_BAR_TOILET_DOOR`, `SYS_BAR_FAMROOM_DOOR`, `SYS_BAR_DOOR`), all exist/populated. Mirrors DGSearch.cpp:283-305. **No non-debug Swift caller of `approach`/`sayFrontDoorLine` was found in workspace** (only debug Flow hooks); search scene wiring is the existing G02/G03 gap, not a text defect. | VERIFIED lookup / PARTIAL wiring |
| `DialogueUI.swift:143-163, 186` | `G06SearchInfoController`: `Text_Heading` ← `g06SoulName(atSoul)`, `Text_Sub` ← `g06SoulText(atSoul)`; Help opens `G06SoulTrickHelpController` with soul cards, else `g06SoulHelp` | Soul name/text from `SoulsSkill/<id>_NAME/_TEXT` for all 54 `soul_ids` (108 rows exist/populated). Mirrors DGSearch.cpp:446-449, DGMatchUI.cpp:372-386. | VERIFIED; caller wiring PARTIAL (debug/unwired search scene) |
| `DialogueUI.swift:176-190` | Help button / tutorial path | `G06SoulTrickHelpController` when `cards` non-empty else `g06SoulHelp` tutorial; keys verified (see §3.9). | VERIFIED |

### 3.9 `HelpUI.swift` (help pages, soul help, WB_SoulTrickHelpDialog)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `HelpUI.swift:13-18` | `g06HelpPages = ["010","040","000","030","020","040","050","050","060"]`; `g06HelpKey(kind)` clamps 0…8 → `HELP_<page>` | Exact match with DGMatchUI.cpp:374 page table and Kind usage (372-386). All referenced `Help/HELP_*_TITLE/_TEXT` rows exist/populated (`HELP_000/010/020/030/040/050/060`). Raw `HELP_010…060` pages map to Help table. | VERIFIED |
| `HelpUI.swift:21-33` | `g06ActiveRule`, `g06SoulCards(atSoul:)` | `SoulCards` maps `souls[AtSoul].rmask` bits 0..9 → cards 1..10 (DGMatch.cpp:548-552). Card numbers feed 1-based Trick keys below. | VERIFIED |
| `HelpUI.swift:36-42` | `g06SoulHelp`: tutorial title/body = `g06SoulName/g06SoulText` | Soul keys verified for all 54 ids. Mirrors DGSearch.cpp:103. | VERIFIED |
| `HelpUI.swift:87-116` | `tricks()` for each card `num` and rank `r` 0..<4: `NameText` = `Trick/SYS_00TRK_%02d_00` + `" "` + `SYS_00TRK_00_%02d`; `DescriptionText` = `SYS_00TRK_%02d_%02d`; `RequiredAlcoholText` = `g06Fmt(UI/SYS_05BTN_MNU_051, ["\(card_need(num - 1, r))"])`; `NewBadge` hidden | All 54 generated Trick rows exist (10 card names, 4 level labels, 40 descriptions `i=1..10 × r=1..4`); `UI/SYS_05BTN_MNU_051` exists with `{0}` in all 15 languages. Overrides WB_TrickList_RankPanel raw JP placeholder names/descriptions/required text for **every** rank; `NewBadge` vis=1 (collapsed). Matches `UDGHelpPage::Tricks`/`Trick` (DGMatchUI.cpp:396-410). `card_need` is `threshold(type, r)` (`Rules.swift:369`). | VERIFIED / OVERRIDDEN |
| `HelpUI.swift:108-110` format | `g06Fmt` manual replacement on `SYS_05BTN_MNU_051` | All 15 cells contain `{0}` exactly; manual replacement yields identical result to `TextDB.format`. Out-of-scope `SaveSystem.g06Fmt` observation only. | VERIFIED |
| WB_SoulTrickHelpDialog raw | `OkButton/NavText` keyed `UI/SYS_05BTN_MNU_060` | Key exists/populated. No untranslated sample text nodes found in expanded tree. | VERIFIED |

### 3.10 `ItemRewardUI.swift` (WB_ItemGet + key items)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `ItemRewardUI.swift:36-37, 61-62` | `Text_Heading`/`Text_Sub` ← caller `title`/`text` | Caller strings are script/localized data (EventScene tutorial/item-get or key-item helpers). WB_ItemGet has no raw placeholder text besides keyed OK button. | VERIFIED |
| `ItemRewardUI.swift:113-123` | `g06KeyRow(bit)`: silver → `SYS_00KEY_01`, gold → `SYS_00KEY_02`, else `SYS_00KEY_03`; title `Item/<row>_00`, text `Item/<row>_01` | All 6 `Item/SYS_00KEY_01/02/03_00/_01` rows exist/populated. Mirrors DGScript.cpp:988. | VERIFIED |
| WB_ItemGet raw | `OkButton/NavText` keyed `UI/SYS_05BTN_MNU_060` | Exists/populated. | VERIFIED |

### 3.11 `RewardAcceptUI.swift` (WB_RewardAcceptDialogue — dormant)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `RewardAcceptUI.swift:1-15` | Header documents design-time sample placeholders (JP `"サンプルダイアログ見出し１６文字"`, `"WWWW…"`) with no text-table/data/script trigger; no C++ reference | Confirms the WB sample strings are unattested design-time placeholders; no key invented. | VERIFIED (dormant) |
| `RewardAcceptUI.swift:27-48` | Empty `heading/mainText/subText` → `tree.show(..., false)`; non-empty → `setText` caller string | Sample text is hidden when controller opens with defaults; never displays JP/WWWW placeholders. | VERIFIED |
| `Flow.swift:255-303` | Debug-only entry `DG_SCREEN=rewardaccept` with `uiT("SYS_05BTN_TTL_080")`, `SYS_05BTN_TTL_081`, `SYS_AUTOSAVE_000` | Only reachable through debug env hook; not in real flow. Keys exist/populated. No non-debug caller in workspace. | VERIFIED (debug-only/dormant); no real-flow use |

### 3.12 `SearchHudUI.swift` (search HUD, banner, black belt / death call)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `SearchHudUI.swift:16-69` | `G06SearchHudController`: coin `Money_text`/`Money_text_ChangeValue` ← integer strings; Help tutorial `g06ShowTutorial(table:"Help", titleKey:"HELP_030_TITLE", bodyKey:"HELP_030_TEXT")` | `HELP_030_TITLE/_TEXT` exist/populated. Coin values raw ints as original. | VERIFIED |
| `SearchHudUI.swift:110-140` | Coin: `Mutable_text` ← `"\(coinValue)"`, change value `"+\(by)"`/`"\(by)"`; `Overlay_0` hidden until change | Overrides WB_Coin/WB_SearchMode raw `100`/`+50`; numeric strings non-localized in original. | OVERRIDDEN (WB raw) |
| `SearchHudUI.swift:176-204` | `G06SearchBannerController`: `TextBlock_Level` ← `matchFormat(uiT("SYS_05BTN_TURN_000"), level)`; `TextBlock_Round` ← `matchFormat(uiT("SYS_05BTN_TURN_010"), round)` | `matchFormat` (`MatchUI.swift:31-33`) = `TextDB.shared.format(fmt, ["\(v)"])`. Keys exist/populated; `{0}` in all 15 cells. Overrides WB_SearchLevelRoundBanner raw `"Level {0}"`/`"Round {0}"`. Mirrors DGSearch.cpp:435-452 / DGScript.cpp banner. | VERIFIED / OVERRIDDEN |
| `SearchHudUI.swift:237-314` | `G06BlackBeltController`: `TextBlock_38` ← `beltText` / `deathText` (lines 264, 288, 306) | Overrides WB_MessageBlackBelt raw `"XXXXXXXX"`. DeathCall sets `Font = {FontObject:"Font_Heading", Size:57, TypefaceFontName:"Main", LetterSpacing:150}`, red color (lines 301-308) — matches `DGScript.cpp:873-879` (Font_Heading 57, Main, 150, red). | VERIFIED / OVERRIDDEN; visual PENDING MAC |
| `SearchHudUI.swift:69` | Help tutorial `HELP_030_TITLE/_TEXT` | Keys exist/populated. | VERIFIED |

### 3.13 `SoulResultUI.swift` (soul helpers + WB_SoulResult)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `SoulResultUI.swift:11-24` | `g06SoulID/g06SoulName/g06SoulText` → `g06Souls(id + "_NAME"/"_TEXT")` | All 54 `soul_ids` × 2 = 108 `SoulsSkill` rows exist/populated. Mirrors DGSearch.cpp:96-117. | VERIFIED |
| `SoulResultUI.swift:136-137` | `ValueText` ← `"\(max(0, v))"`; `BonusText` ← `"(+\(e))"` | Numeric/bonus strings match original `DGMenus.cpp:490-491` (`ValueText` int max(0,V), `BonusText` `(+%d)` shown only when bonus > 0). Overrides WB_SoulResult raw `0`/`(+0)` for all four stats. | VERIFIED-LITERAL / OVERRIDDEN |
| `SoulResultUI.swift:186-187` | Popup `SoulPopupNameText`/`SoulPopupDescriptionText` ← `sh.name`/`sh.text` | Sourced from `g06SoulName/g06SoulText` (SoulsSkill keys verified). | VERIFIED |
| WB_SoulResult keyed props | Labels `UI/SYS_05BTN_MNU_020/021/022/023`; heading `SYS_05BTN_MNU_010`; Ok `SYS_05BTN_MNU_060` | All exist/populated. Reasonable labels (`Alcohol Max`/`LP`/`Initial Hand`/`Hand Limit` etc. per UI table). Raw `HeadingSerifTextBlock` hidden by Common_Frame default. | VERIFIED / OVERRIDDEN |

### 3.14 `TipsUI.swift` (tutorial dialog + WB_TipsList)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `TipsUI.swift:12-40` | `g06TipKeys()` reads `DA_Tips.json` `Entries[].TextKey`; `g06TipTable`: `SYS_DIALOGUE*` → `UI`, else `Item`; `g06TipHas`: `Tips.contains(key)` or `PaintingMemo` + last-2 suffix for `SYS_DIALOGUE_FEMMEART_*` | 17 entries (`Memo000…Memo140` + 3 `SYS_DIALOGUE_FEMMEART_01..03`); matches `DGMenus.cpp:617-660` TipTable rule and `UDGProgress::Tips` semantics. | VERIFIED |
| `TipsUI.swift:68-69` | `G06TutorialController`: `Text_Title` ← `title`, `Text_Body` ← `body` (via `g06ShowTutorial`) | Overrides WB_TutorialDialog raw `【見出し】`/`本文`; title/body already resolved from `g06T(table, key + "_TITLE"/"_TEXT")` or `g06SoulName/g06SoulText`. WB subtitle keyed `UI/SYS_05BTN_ING_060` and Ok keyed `UI/SYS_05BTN_MNU_060` exist/populated. | VERIFIED / OVERRIDDEN |
| `TipsUI.swift:116-124` | `g06ShowTutorial(host:table:titleKey:bodyKey:)` → `g06T(table, titleKey/bodyKey)` | Resolves table keys at call time (language-aware). | VERIFIED |
| `TipsUI.swift:163-179` | `keys = g06TipKeys()`; `pages = max(1, (keys.count + 17) / 18)`; page buttons/PageText shown only when `pages > 1` | 17 entries ⇒ 1 page (18/page as original), so multi-page controls hidden. `EntryGrid` defaults cols 3 / 18 per page. | VERIFIED |
| `TipsUI.swift:188` | `PageText` ← `"\(page + 1) / \(pages)"` | Matches original numeric `%d / %d` page label; no table key exists/needed. Overrides WB_TipsList raw `1 / 2`. | VERIFIED-LITERAL / OVERRIDDEN |
| `TipsUI.swift:199-204` | `has` → `EntryText` ← `g06T(g06TipTable(key), key + "_TITLE")`; else `"？？？？？"` | 17 base keys × `_TITLE`/`_TEXT` checked in mapped table: `Item` 14×2 = 28 rows, `UI` 3×2 = 6 rows; all exist/populated in 15 languages. Locked literal `"？？？？？"` matches original `DGMenus.cpp:646-651`. Overrides WB_TipsList_Entry raw placeholder. | VERIFIED / VERIFIED-LITERAL |
| `TipsUI.swift:227-228` | Entry click → `g06ShowTutorial(host:title:g06T(table, key+"_TITLE"), body:g06T(table, key+"_TEXT"))` | Same 34 key rows verified. Locked entry plays `Error` SE and does not open. | VERIFIED |
| WB_TipsList raw | Heading keyed `UI/SYS_BAR_TIPS` ("Notes"); previous/next raw fullwidth glyphs `＜`/`＞`; `BackGuideGlyph` action-drawn; `HeadingSerifTextBlock` hidden by Common_Frame | Key exists; glyphs decorative. | VERIFIED / OVERRIDDEN |

### 3.15 `ToastUI.swift` (autosave toast)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `ToastUI.swift:59-60` | `notSaved ? "Not saved: safe mode is on" : g06UI("SYS_AUTOSAVE_000")` → `TextBlock_AutoSave` | Literal exactly matches original `DGMatch.cpp:559`: `bNot ? "Not saved: safe mode is on" : FDGData::Text("UI","SYS_AUTOSAVE_000")`. `UI/SYS_AUTOSAVE_000` exists/populated ("Autosave Complete"). Caller: `MatchUI.swift:517` `G06AutoSaveToastController.show(notSaved:)`. | VERIFIED / VERIFIED-LITERAL |

### 3.16 `TrickListUI.swift` (WB_TrickList)

| Location | String / key | Evidence | Status |
|---|---|---|---|
| `TrickListUI.swift:137, 143-148` | Unknown marker `q = g06UI("SYS_05BTN_MNU_050")`; known rank: `NameText` = `g06Trick("SYS_00TRK_%02d_00") + " " + g06Trick("SYS_00TRK_00_%02d")`; `DescriptionText` = `g06Trick("SYS_00TRK_%02d_%02d")`; `RequiredAlcoholText` = `g06Fmt(g06UI("SYS_05BTN_MNU_051"), [need])` with `need = card_need(i-1, r)` or `q` if unknown/out-of-range | `UI/SYS_05BTN_MNU_050` = `???` / `？？？`; `UI/SYS_05BTN_MNU_051` has `{0}` all langs; all 54 generated Trick rows exist/populated. Raw WB_TrickList_RankPanel placeholders overridden for all 4 ranks. Mirrors `DGMenus.cpp:553-615`. | VERIFIED / OVERRIDDEN |
| `TrickListUI.swift:134-135` | `DA_SkillItemV2_%04d.json` `RankRequiredAlcohol` | Data-driven requirement array; non-text. | VERIFIED (data) |
| `TrickListUI.swift:149` | `NewBadge` visibility `4` (HitTestInvisible) when new rank, `1` (Collapsed) otherwise; card `NewBadge` hidden after seen | Badge graphic/label from WB keyed asset (`UI/SYS_05BTN_MNU_030` "NEW"); matches original badge state behavior. | VERIFIED |
| WB_TrickList raw | Heading keyed `UI/SYS_05BTN_MNU_010`; Back keyed `UI/SYS_05BTN_MNU_014`; `HeadingSerifTextBlock` hidden by Common_Frame; `BackGuideGlyph` action-drawn | Keys exist/populated. | VERIFIED / OVERRIDDEN |
| `MatchUI.swift:969` | Real caller `G06TrickListController(screenName:"WB_TrickList")` | Confirms real-flow reachability (match/trick menu), not debug only. | VERIFIED |

### 3.17 Hardcoded / fallback / non-table literals review

| Location | Literal | Why it is acceptable | Status |
|---|---|---|---|
| `ToastUI.swift:59` | `"Not saved: safe mode is on"` | Exact original shipped C++ hardcoded literal (`DGMatch.cpp:559`); not a missing table key. | VERIFIED-LITERAL |
| `TipsUI.swift:203` | `"？？？？？"` | Exact original locked-tip placeholder (DGMenus.cpp:646-651). | VERIFIED-LITERAL |
| `TipsUI.swift:188` | `"\(page + 1) / \(pages)"` | Numeric page indicator matching original `%d / %d`. | VERIFIED-LITERAL |
| `SoulResultUI.swift:137` | `"(+\(e))"` | Original `(+%d)` bonus format (DGMenus.cpp:490-491). | VERIFIED-LITERAL |
| `FrontEnd.swift:363, 396-406`; `SearchHudUI.swift:115-121`; `SoulResultUI.swift:136` | numeric strings (coins, XP, levels, stats, values) | Original builds these from integers (`FromInt` / `FString::Printf`); no translation table row exists/needed. | VERIFIED-LITERAL |
| `SearchHudUI.swift:264, 288, 306`; `EndingScene.swift:369-371`; `TipsUI.swift:68-69, 201-204`; `TrickListUI.swift:143-148`; `HelpUI.swift:108-110`; `ChoiceUI.swift:57, 78`; `FrontEnd.swift:438-439, 515, 763-764, 899` | textual overrides on WB nodes | Values are resolved keys/data before `setText`/`setLoc`; none are raw English UI labels. | VERIFIED |
| `CreditsScene.swift:51-70` | staff roll row strings | Shipped data rows (`DT_StaffRoll` JSON), original renders them raw; no text-table key exists for staff roll rows. | VERIFIED (data-sourced) |
| `ChoiceUI.swift:29-78` | caller `label` strings | Caller-supplied localized/data strings; dead default none. | VERIFIED |
| `RewardAcceptUI.swift:27-48` | caller strings / WB sample placeholders | Dormant; hidden when empty; no real-flow trigger; debug only. | VERIFIED (dormant/debug-only) |
| `WBView.swift:918-935` | keycap glyphs `"W","A","S","D","ESC"` drawn for `BCS_ButtonGuideGlyph` Action 3/4/5 | Physical key names/decorative glyph drawing (not table text); matches original `UDG_Glyph` action mapping (`WBView.swift:898-907`). `BackGuideGlyph` raw `"Text Block"` Text prop is never drawn as text because `BCS_ButtonGuideGlyph` is drawn procedurally (`WBView.swift:308-311`, `898-935`). | VERIFIED (code; visual PENDING MAC) |

### 3.18 WB raw-placeholder / keyed-text audit (all audited screens)

Raw placeholders below are design-time sample strings in WB JSON. Each is either overwritten before display, hidden, or a decorative glyph/numeric value; keyed refs all resolve (143/143).

| WB screen / component | Raw text found in JSON | Resolution in port | Status |
|---|---|---|---|
| `WB_Title` | `/Root/Version` keyed `System/SYS_VERSION_DEMO_000`; dialogue `WWWW…` sizing; buttons keyed `SYS_05BTN_TTL_000/005/010/020/030/040/050/061`, `MNU_030`, `TTL_060/063/070` (hidden release buttons), copyright keyed `System/SYS_COPYRIGHT` | `applyTitleLocalized` (`FrontEnd.swift:763-764`) overrides Version → `System/SYS_VERSION_000` and copyright → `System/SYS_COPYRIGHT`; all keys exist. Release buttons hidden (`FrontEnd.swift:791-794`). | VERIFIED / OVERRIDDEN |
| `WB_Boot` | none (Attention keyed `UI/SYS_ATTENTION_010/020`; Skip `UI/SYS_05BTN_EVT_000`) | Keys exist/populated. | VERIFIED |
| `WB_LanguageSelect` | none (Decide keyed `UI/SYS_05BTN_SET_051`; language buttons built dynamically) | Keyed + dynamic keys exist. | VERIFIED |
| `WB_DifficultySelect` (+`WB_DifficultyCard`, `WB_Coin`, `WB_GameOver_Gauge`) | `Text_AlcoholMax/LP/InitialHandCount/HandLimit` `"0"`; coin `100`/`+50`; gauge `50 / 100`, `10 / 10`; card `Text_Title`/`Text_Description` `"Text Block"`; `BackGuideGlyph` `"Text Block"` | Overridden by `FrontEnd.swift:358-408`; card titles/descriptions via `TitleText`/`DescriptionText` overrides `UI/SYS_SELECT_DIFFICULTY_01/02_TITLE/_TEXT`; labels `UI/SYS_05BTN_MNU_020-023`; heading `UI/SYS_SELECT_DIFFICULTY`; Yes/No `UI/SYS_05BTN_SET_051/052`; `BackGuideGlyph` procedural. | VERIFIED / OVERRIDDEN; render PENDING MAC |
| `WB_Coin` / `WB_SearchMode` | `100`, `+50` | Overridden by difficulty coin (`FrontEnd.swift:363`) / search HUD coin (`SearchHudUI.swift:115-140`). | OVERRIDDEN |
| `WB_GameOver_Gauge` | `50`, ` / `, `100`, `10`, `/`, `10` | Overridden by `FrontEnd.swift:396-399`; heading keyed `UI/SYS_05BTN_MNU_015` exists. | OVERRIDDEN |
| `WB_Ending` | `NameText` `"PERDITION"`, `HeadingTextBlock` `"BAD END"`, `HeadingSerifTextBlock` `"「これで永遠に一緒だね？」"` | Overridden from `EndingCall` in `EndingScene.swift:363-371`. | OVERRIDDEN |
| `WB_ChoiceSimple` / `WB_ChoiseSimpleButton` | `"aaaaaaaaaa"` (`WB_ChoiseSimpleButton` default) | Overridden via `ComponentText` override (`FrontEnd.swift:899`, `ChoiceUI.swift:57/78`) or dynamic label. | OVERRIDDEN |
| `WB_SharedDialogue` / `WB_CommonDialogue_ForSearch` / `WB_MainGame_DialogueText` (all hosts incl. `WB_Setting`, `WB_Title`, `WB_SearchMode`) | `"WWWWWWWWWWWWW"` size-measurement placeholders in 1-line/2-line text nodes | Filled by `setText` when dialogue/remark shown (`DialogueUI.swift:60/100/115`, `FrontEnd.swift:100-155`, `WBView` dialogue runner); hidden otherwise. | OVERRIDDEN / PARTIAL (wiring) |
| `WB_ApproachMessage` | none (set via `DialogueUI.swift:115` from UI key) | `g06UI(desiredApproach)` resolves UI key. | VERIFIED |
| `WB_MessageBlackBelt` | `"XXXXXXXX"` | Overridden `SearchHudUI.swift:264/288/306`. | OVERRIDDEN |
| `WB_SearchLevelRoundBanner` | `"Level {0}"`, `"Round {0}"` | Overridden `SearchHudUI.swift:203-204` via `uiT` + `matchFormat`. | OVERRIDDEN |
| `WB_SoulResult` | `0` ×4, `(+0)` ×4 | Overridden `SoulResultUI.swift:136-137`; labels keyed `UI/SYS_05BTN_MNU_020-023`, heading `010`, Ok `060`. | OVERRIDDEN |
| `WB_SoulTrickResult` | `BackGuideGlyph` `"Text Block"`; `HeadingSerifTextBlock` sample hidden by Common_Frame | Heading `UI/SYS_05BTN_MNU_010`, Back/Ok `SYS_05BTN_MNU_060` keyed; glyph procedural. | VERIFIED / OVERRIDDEN |
| `WB_SoulTrickHelpDialog` | none beyond keyed Ok `UI/SYS_05BTN_MNU_060` | Rank panels overridden in `HelpUI.swift:108-110`. | VERIFIED |
| `WB_TipsList` | `PageText` `"1 / 2"`; `PreviousPageButton` `＜`, `NextPageButton` `＞`; `BackGuideGlyph` `"Text Block"`; `HeadingSerifTextBlock` sample hidden | `PageText` overridden (`TipsUI.swift:188`) and only shown when `pages > 1`; arrows decorative; glyph procedural; heading `UI/SYS_BAR_TIPS` keyed. | VERIFIED / OVERRIDDEN |
| `WB_TipsList_Entry` | raw title/sample text | Overridden `TipsUI.swift:201/203` with localized `_TITLE` or locked `？？？？？`. | OVERRIDDEN |
| `WB_TrickList` / `WB_TrickList_Card` / `WB_TrickList_RankPanel` | RankPanel raw JP sample name/description/required; `BackGuideGlyph` `"Text Block"`; `HeadingSerifTextBlock` hidden | Overridden in `TrickListUI.swift:143-148` and `HelpUI.swift:108-110`; badges keyed `UI/SYS_05BTN_MNU_030`; headings keyed `MNU_010`/`MNU_014`. | OVERRIDDEN |
| `WB_TutorialDialog` | `Text_Title` `"【見出し】"`, `Text_Body` `"本文"` | Overridden by `TipsUI.swift:68-69` and `FrontEnd.swift:438-439`; subtitle `UI/SYS_05BTN_ING_060`, Ok `UI/SYS_05BTN_MNU_060` keyed. | OVERRIDDEN |
| `WB_Setting` (+ components `WB_Setting_OptionRow`, `WB_Setting_VolumeRow`, `WB_Setting_TabButton`, `WB_Setting_ChoiceButton`, `WB_Setting_ChoiceButtonLang`, `WB_Setting_OptionList`) | raw `VALUE`, `50`, `▼`, `◀`, `▶`, `TAB`, `Volume`, `Label`, `Choice`, `aaaaaaaaaa` (`WB_UINavButton_Text` default), `HeadingSerifTextBlock` sample, `BackGuideGlyph` `"Text Block"` | Overridden by `SettingsUI.swift` (`refreshRow`, `setTab`, option/language buttons) and keyed component overrides (`WB.swift:73-125`); all 24 WB_Setting label keys verified; `HeadingSerifTextBlock` hidden; glyph procedural. | VERIFIED / OVERRIDDEN |
| `WB_Setting_Confirm` | none raw (`MessageText` keyed `UI/SYS_05BTN_SET_060`, Yes/No keyed `SET_061/062`) | Keys exist/populated. | VERIFIED |
| `WB_Credits` | `▲`/`▼` inv glyphs, `BackGuideGlyph` `"Text Block"`, `HeadingSerifTextBlock` hidden | Heading keyed `UI/SYS_05BTN_TTL_061`, Back `UI/SYS_05BTN_SET_052`, Skip `UI/SYS_05BTN_EVT_000` in `CreditsScene.swift:351`; glyphs decorative. | VERIFIED / OVERRIDDEN |
| `WB_ItemGet` | none raw (`OkButton` `UI/SYS_05BTN_MNU_060`) | Key exists. | VERIFIED |
| `WB_RewardAcceptDialogue` | sample JP heading + `WWWW…` desc/sub | Dormant controller hides when empty or caller sets text; debug only. | VERIFIED (dormant) |

---

## 4. Language switching (`TextDB.shared.setLanguage` / `uiT`)

**Mechanism (static-verified):**
1. `TextDB.setLanguage(_:)` (`Localization.swift:21-24`) updates active language; empty → `en`. `TextDB.text` (`Localization.swift:71-84`) tries active language → `en` → `ja`; missing row logs and returns key.
2. `Settings.setLanguage(_:)` / `apply(values:language:)` (`Settings.swift:219-233`) sanitize and call `TextDB.shared.setLanguage(effectiveLanguage)`.
3. **Title language select:** `FrontEnd.languagePicked(i)` (`FrontEnd.swift:613-623`) → `Settings.shared.setLanguage(code)` → `refreshAllTexts()` → `markLanguage(i)`. `languageDecide()` (`FrontEnd.swift:626-633`) persists and calls `showBoot()`, after which `showTitle()` builds a fresh `WB_Title` tree and calls `applyTitleLocalized()` (`FrontEnd.swift:781-801`).
4. **Settings language tab:** `SettingsUI.pickLanguage` sets `pendingLang`; `applyPending()` (`SettingsUI.swift:367-377`) applies via `Settings.apply` (which sets `TextDB` language), calls `stageVC?.refreshAllTexts()`, rewrites `DescriptionText` via `setTab(tab, relayout: false)`, and `changed()` → `refreshAllRows()` recomputes option/volume `dynamicText` values using `Settings.displayValue` (which calls `uiT`-backed `Settings.options(for:)`). Keyed WB props (tabs, row labels, buttons, language buttons) re-resolve on redraw because `WBNodeView.text` uses `TextDB.resolve` when `dynamicText` is nil (`WBView.swift:99-101`).
5. **`refreshAllTexts()`** (`SettingsUI.swift:620-626`) walks the stage, calling `WBTreeView.refreshAllText()` (`WBView.swift:1232-1239`) → `setNeedsDisplay()` + `relayout()`. Keyed props re-resolve; frozen `dynamicText` labels only refresh when the screen rebuilds (all screens are newly constructed per open) or the controller re-sets them (Settings rows/description do; Title re-applies `applyTitleLocalized` on show and on settings close at `FrontEnd.swift:970-978`).
6. **Title dialogue / script strings:** `sysT(...)` resolved at call time (`FrontEnd.swift:965-967, 1035-1037, 1108`; `EventScene` via `ScriptCmd.textArg`).

**Note:** dynamic strings resolved once and stored in `dynamicText` (e.g., `EndingScene` heading/voice/name, `TipsUI` entry titles) rely on screen rebuild on re-open, which matches the flow (overlays open per event/entry). No in-place language toggle exists while those overlays are open. Runtime confirmation of all 15 languages is **PENDING MAC**.

---

## 5. Typography / G10 rules (as evidenced in source)

| Rule | Location | Evidence |
|---|---|---|
| Slate points → iOS px at 4/3 | `Sources/WBView.swift:326-345` | `rawFontSize()` reads `Font.Size` or defaults 24; `textFontSize() = raw * 4.0/3.0`; font resolved via `fontFromProp` or fallback `Font_Main`. Comments cite Slate 96 DPI. |
| Font fallback | `Sources/WBView.swift:336-345` | Missing `Font` prop falls back to `FontBook.shared.font(path:"Font_Main", size:)`. |
| Line height | `Sources/WBView.swift:346-353` | `LineHeightPercentage` applied as `paragraphStyle.lineHeightMultiple` when >0 and ≠1. |
| Color / shadow | `Sources/WBView.swift:354-365` | `ColorAndOpacity` parsed via `parseColor`; `ShadowOffset` → `NSShadow`. |
| Kill DeathCall typography | `Sources/SearchHudUI.swift:301-308` | `Font_Heading`, Size 57, `TypefaceFontName:"Main"`, `LetterSpacing:150`, red `ColorAndOpacity [1,0,0,1]`; matches `DGScript.cpp:873-879`. |
| Event panel fonts | `Sources/EventScene.swift:375, 388` | Title `Font_Heading` 40; body `Font_Main` 30. |
| Credits font | `Sources/CreditsScene.swift:139-141` | `Font_Main`, `size * 4.0/3.0` (mirrors `FDGData::Font("Font_Main", Size, "Main")`). |
| Choice option fit | `Sources/EventScene.swift:326-329` | Option label font size 28 when `label.count > 18` else 36 (length-based fit). |
| Button guide glyph keycaps | `Sources/WBView.swift:308-311, 898-935` | `BCS_ButtonGuideGlyph` Action 3/4 → `W A S D` tiles, Action 5 → `ESC` tile, drawn procedurally; tile size derived from font size (0.95/0.11 factors). Raw `"Text Block"` prop not rendered. |
| No new per-language font override in G06 screens | All 15 files | No language-conditional font size/spacing branches other than existing original rules above; text fit relies on WB `BCS_FitTextBlock`/layout and the rules above. |

**Workspace limitation:** `Resources/fonts` is not present in this minimal workspace; font manifest names (`Amarante-Regular`, `MiSans-Demibold`, `NotoSerif-Black`, `NotoSerifJP-Black`, `Oswald-Medium`, `ShipporiAntiqueB1-Regular`, `promptfont`) cannot be rendered/measured here. Visual glyph coverage and fit for all 15 languages (especially long Latin: de/pl/ru/es-419/pt-br; Thai line-breaking) are **PENDING MAC**.

---

## 6. Debug-only / sample strings check

| Item | Evidence | Status |
|---|---|---|
| `G06RewardAcceptController` sample strings | `RewardAcceptUI.swift:1-15` documents design sample placeholders and no C++/script/data trigger; `init` hides empty fields (`RewardAcceptUI.swift:27-48`); only invocation is debug `Flow.swift:255-303` (`DG_SCREEN=rewardaccept`), which builds labels from real keys; no non-debug caller found. | VERIFIED (never in real flow) |
| `DG_SCREEN` G06 debug screens (`soulresult`, `soultrickhelp`, `tips`, `tutorial`, `choicesimple`, `searchhud`, `searchbanner`, `blackbelt`, `deathcall`, `rewardaccept`) | `Flow.swift:180-198, 255-303` — gated on `ProcessInfo.processInfo.environment["DG_SCREEN"]` (debug env hook, also used for Mac screenshot harness); held via `g06DebugHold`. | VERIFIED (debug-only) |
| `SettingsUI.runUITest()` | `SettingsUI.swift:444-607`, invoked only for debug `DG_SCREEN=settings` step; static text assertions only; not user flow. | VERIFIED (debug-only; not run here) |
| WB demo/sample text leaking into real flow | Checked every raw placeholder in §3.18: all are overridden/hidden on real paths. Exceptions require runtime leak test on simulator (checklist §8). | VERIFIED (static) / PENDING MAC (visual leak check) |
| `WB_Title` demo version key `SYS_VERSION_DEMO_000` | Overridden by `applyTitleLocalized` to `SYS_VERSION_000` in all title opens (`FrontEnd.swift:763-764`, called 801, 976). | VERIFIED / OVERRIDDEN |

---

## 7. Fixes made

**None.** No concrete text-key/lookup defect was found in `Sources/Localization.swift` or the 15 in-scope files; no edits were applied (no files were modified outside this report).

Candidates examined and explicitly **not** changed:

| Candidate | Why no edit |
|---|---|
| `Sources/SaveSystem.swift:17-21` `g06Fmt` manual `{i}` replacement instead of `TextDB.shared.format` | File is outside H06 edit scope (`Localization.swift` + 15 G04/G05/G06/G11 files only). Behavior is identical for `UI/SYS_05BTN_MNU_051` (all 15 cells contain `{0}`, no literal brace escapes). Recorded as an out-of-scope observation for the main agent / future unit. |
| `WB_Title` JSON `/Root/Version` default key `System/SYS_VERSION_DEMO_000` vs Swift `System/SYS_VERSION_000` | Original `UDGTitle::Ready` explicitly sets Version to `System/SYS_VERSION_000`; Swift already does this in `applyTitleLocalized` (`FrontEnd.swift:763`); both keys exist. Not a defect. |
| `DialogueUI.approach(_:)` / `sayFrontDoorLine` have no non-debug Swift caller | Wiring gap of the unwired 3D search scene (existing G02/G03 disclosure), not a wrong/missing text lookup. Keys and lookup mechanism are correct (`UI` keys via `g06UI`, `Bar_Femme` keys via `g06T`). No text edit made. |
| `RewardAcceptUI` WB sample placeholders not in text tables | No evidenced trigger; task forbids inventing strings; controller hides sample text when fields empty; debug only. Recorded as DORMANT. |
| `SYS_05BTN_SET_001/002` absent from UI table | Not referenced anywhere in Swift or WB assets (only non-existent probe keys); not a defect. | 
| `g06Fmt`-formatted `SYS_05BTN_MNU_051` in `HelpUI.swift:110` / `TrickListUI.swift:148` | Key exists with `{0}` in all 15 languages; `g06Fmt` equivalent. Verified. |

No missing-key entries need to be recorded as PENDING; the only PENDING items are runtime/compile checks on the Mac host.

---

## 8. Static verification commands and results (Windows, Python 3.12.10)

All commands were run from `Set-Location C:\agent-kit` with `$env:PYTHONIOENCODING='utf-8'` and inline Python (`@' ... '@ | python -`). No Swift compiler/runtime exists on this host.

| Check | Result |
|---|---|
| Parse all `Resources/text/*.json` (17 tables) | OK. 17 tables, 15 languages each, 1,447 rows total, **21,705 cells, 0 empty**, every row has exactly 15 cells. |
| EndingCall 26 keys (11 name + 11 voice + 4 headings) | 26/26 exist; 0 empty cells in any of 15 languages. |
| SoulsSkill keys for `soul_ids` (`Rules.swift:1255`, 54 ids) `_NAME`/`_TEXT` | 108/108 exist; 0 empty cells. |
| Trick generated keys (10 card names + 4 level labels + 10×4 rank descriptions = 54 rows) | 54/54 exist; 0 empty cells. |
| `DA_Tips.json` 17 entries → `_TITLE`/`_TEXT` in mapped table (Item 14×2 = 28, UI 3×2 = 6) | 34/34 exist; 0 empty cells; 17 entries ⇒ 1 page at 18/page. |
| UI keys: language labels 15/15 (`SYS_05BTN_LNG_*`), Settings options suffixes 19/19, Settings UI/misc keys (`SET_000/010/011/012/020-022/030-043/050-052/060-062/ADD_000/010/020`) 30/30, misc UI keys 43/43, `SET_02\(t)` → `020/021/022` 3/3 | All exist/populated. |
| System keys: `SYS_VERSION_000`, `SYS_VERSION_DEMO_000`, `SYS_COPYRIGHT`, `SYS_SETTINGS_000/010/020/030`, `SYS_NEWGAME_000`, `SYS_CONTINUE_000/010/020`, `SYS_EXIT_000/010/020` | 14/14 exist/populated. |
| Help keys: page table + HelpButton prefixes (`HELP_000/010/020/030/040/050/060` `_TITLE`/`_TEXT`) | 14/14 unique rows exist/populated in all 15 languages. |
| Bar_Femme front door keys | 2/2 exist/populated. |
| Item key rows `SYS_00KEY_01/02/03_00/_01` | 6/6 exist/populated. |
| Format keys `SYS_05BTN_MNU_051`, `SYS_05BTN_TURN_000`, `SYS_05BTN_TURN_010` | All 15 cells of each contain `{0}`. |
| All literal table lookups in `Sources/*.swift` (`uiT`, `sysT`, `helpT`, `evT`, `g06UI`, `g06Trick`, `g06Item`, `g06T`, Settings option/language families) | 0 missing (probe keys `SYS_05BTN_SET_001/002` are unreferenced and excluded). |
| H06 key-like string literals scan (15 files; 69 literals matching `SYS_/HELP_/BAR_/END_/SOULS_/MEMO`) | 0 unresolved after accounting for verified dynamic prefix/row families (`HELP_`, `SOULS_`, `SYS_05BTN_LNG_`, `SYS_DIALOGUE_FEMMEART_`, `SYS_00KEY_01..03`, `SYS_SETTINGS_*`, `SYS_CONTINUE_*`, `SYS_EXIT_*`). |
| WB JSON `{table,key}` references (all 99 `Resources/wb/*.json`, recursive) | 143 refs checked, 0 missing (after stripping `DA_LocalizeTextData_`). |
| WB raw text inventory (expanded component + instance overrides for all audited screens) | Every raw placeholder classified in §3.18 as overridden/hidden/decorative; keyed override refs 0 missing. |
| Swift structural sanity check (string/char literals, line/block comments, `()[]{}` balance) over all 49 `Sources/*.swift` | 49/49 files: 0 balance/lexer errors. |
| `xcrun swiftc -parse Sources/*.swift` | **PENDING MAC** — no `xcrun`/Swift on Windows. |
| Simulator build / runtime language + typography + placeholder-leak screenshots | **PENDING MAC** (checklist §9). |

---

## 9. Mac wave-4 text checklist (to run on the Mac build host)

- [ ] **Compile:** `cd <mac workspace> && xcrun swiftc -parse Sources/*.swift` → clean (0 errors/warnings expected); then simulator build (`sh build.sh simulator` if applicable).
- [ ] **Language select (`WB_LanguageSelect`):** cycle all 15 languages; buttons show `SYS_05BTN_LNG_*`; selected mark follows; Decide → Boot → Title in chosen language; Title Version shows `SYS_VERSION_000` (`Ver.1.0.2`, not `DEMO`), copyright `©Alliance Arts Inc.`, logo switch ja=1 / zh-hans=2 / else 0.
- [ ] **Title:** buttons `New Game`, `Continue`, `Challenge`, `Setting`, `Exit`, `Credits`, `Discord`, `Twitter`; overwrite confirm `SYS_05BTN_TTL_080`; challenge dialog `Continue Round N` (formatted `SYS_05BTN_TTL_010` + `TURN_010`) / `New Game`; overwrite `TTL_081`; exit confirm `TTL_090`; title dialogue lines for New Game / Continue / Settings remark / Exit in the active language.
- [ ] **Difficulty modal (`WB_DifficultySelect`):** heading, `Card_Normal`/`Card_Hard` titles + descriptions, live gauge/stat integer values, coin value, `Yes`/`No` labels, Coin HelpButton dialog (`HELP_030_TITLE/_TEXT`), Gauge HelpButton dialog (`HELP_060_TITLE/_TEXT`); verify no raw `"Text Block"`, `0`, `50`, `100`, `VALUE`, `+50` placeholders appear.
- [ ] **Settings (`WB_Setting`):** tab labels `SYS_05BTN_SET_010/011/012`; per-tab description `020/021/022`; all visible row labels (`030-036`, `ADD_000/010/020`, `040-043`); hidden rows `Row_WindowMode`/`Row_KeyboardLayout`; option lists localized for Quality/FrameRate/TextSpeed/LookInvert/SpecialEffect; resolution `WxH` labels; Default/Decide/Back `050/051/052`; confirm `060/061/062`; BackGuideGlyph ESC.
- [ ] **Settings language change live refresh:** change language tab → Decide → Yes; confirm all tab labels, row labels, option values, current description, and buttons show the new language (no stale-language `dynamicText`), then close Settings and verify Title version/copyright/logo updated.
- [ ] **Event screen (`EventScene`):** script dialogue in non-English (localized `{st}` rows), choices, tutorial panel, item-get panel, growth retry, script confirm; check no raw key strings like `SYS_...` or missing-text logs.
- [ ] **Endings (all 11):** heading/voice/name from `EndingCall`; verify no `PERDITION` / `BAD END` / `「これで永遠に一緒だね？」` sample text; Full vs non-Full layout: `HeadingSerifTextBlock` hidden in Full, `NameText` visible in both.
- [ ] **Credits (`WB_Credits`):** heading `CREDITS`, staff-roll rows from data (raw strings as original), Skip button `SYS_05BTN_EVT_000`, scroll arrows not broken.
- [ ] **Soul result (`WB_SoulResult`):** 4 stat labels, values `0`/`( +N )` overwritten, soul name/text from `SoulsSkill`; popup name/description.
- [ ] **Tips (`WB_TipsList`):** heading `Notes`, 17 entry titles in active language (or locked `？？？？？` when not owned), click opens tutorial `Title`/`Body`; with test progress >18 tips verify `PageText` `1 / 2` etc; no raw `1 / 2` when 1 page.
- [ ] **Trick list (`WB_TrickList`):** heading `MNU_010`, Back `MNU_014`, cards, rank popup known `SYS_00TRK_*` names/desc + `Required Intoxication: N`, unknown `???`/`？？？`, NewBadge `NEW`.
- [ ] **SoulTrickHelp (`WB_SoulTrickHelpDialog`):** 4 ranks per linked card with full names/desc/required; no raw JP placeholders; Ok label `MNU_060`.
- [ ] **Search HUD / debug screens (if wired or via `DG_SCREEN`):** banner `Level 2` / `Round 1` formatted; coin integers; DeathCall font/size/spacing/red; BlackBelt text; Tips/Tutorial/Choice dialogs; RewardAccept only under debug.
- [ ] **AutoSave toast:** normal `Autosave Complete` localized (`SYS_AUTOSAVE_000`); safe-mode toast shows original literal.
- [ ] **Placeholder leak + missing-text log sweep:** run through all screens in `en` + `ja` + one long Latin (`de`) + `th`/`ru`; scan device log for `DG: no text ` (expected 0); visually scan for raw `SYS_`, `???`, `WWW`, `Text Block`, `VALUE`, `【見出し】`, `XXXXXXXX`, `PERDITION`, `(+0)`, `1 / 2`, `aaaaaaaaaa`.
- [ ] **Typography/fit:** check long localized strings in Settings rows, Difficulty cards, Trick rank panels, Ending headings/voice, Title challenge dialog, Tips titles; confirm no clipping/overflow (especially de/ru/es-419/pt-br/th/tr/pl and zh-hant/ko).
- [ ] **Evidence capture:** record pass/fail and screenshots per checked screen/language; append results to H06 report and accept unit only with Mac evidence.

---

## 10. Disclosures, gaps and classifications

**Verified (static, this host):**
- All text-table keys referenced by the 15 in-scope files' literal lookups and generated families exist and are populated in all 15 languages (0 missing, 0 empty cells across 21,705 cells).
- All 143 WB `{table,key}` references resolve.
- Hardcoded literals in scope match original C++ or are numeric/glyph/caller/data strings (no unsupported English labels).
- Debug-only sample controllers (`G06RewardAcceptController`, `DG_SCREEN` hooks, `SettingsUI.runUITest`) are not in real flow.
- Every raw WB sample placeholder on audited screens is overridden or hidden by static trace.

**Partial:**
- `DialogueUI` search overlay controllers (`G06SharedDialogueController`, `G06SearchInfoController`) and `SearchHudUI` controllers (`G06SearchHudController`, `G06SearchBannerController`, `G06BlackBeltController`) have no non-debug call sites in the workspace; text lookup logic is verified statically, but real-flow display depends on the existing G02/G03 search-scene wiring gap.
- WC `WB_CommonDialogue_ForSearch`/`WB_SharedDialogue`/`WB_MainGame_DialogueText` sizing placeholders and some WB overlay layouts verified in JSON/Swift trace only; rendered appearance not inspected.

**Unknown / blocked on Windows:**
- Runtime language switch behavior across all 15 languages, pixel-level glyph coverage and text fit (fonts not present in minimal workspace), actual Swift compilation (`swiftc -parse`), simulator/device build.

**PENDING MAC:** all items in §9 (compile, runtime language switch, typography/fit, placeholder-leak sweep, screenshots).

**Deviations from ideal audit conditions:**
- No Swift compiler/toolchain on Windows: only Python static validation + manual source review; no fabricated compile/test results.
- Workspace contains only `Resources/text`, `Resources/wb`, and partial `Resources/data`; `fonts`, `img`, `bar`, `frames` and other asset folders are absent here (as documented in workspace notes), so visual typography verification is deferred to the full Mac host.
- Out-of-scope observation (not edited): `SaveSystem.swift:17-21` `g06Fmt` manual placeholder replacement could use `TextDB.shared.format` for consistency; functional behavior is equivalent for current `{0}` strings.
- No source edits were needed; no missing-key placeholders were invented.
