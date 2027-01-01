# G10 — Text/localization fidelity + typography lookup

- **Unit:** G10 (overall-fidelity package; not part of the v1.2 20-unit ledger)
- **Agent:** agent-6 on Windows RDP (`C:\agent-kit`, no Xcode / `xcrun` / simulator)
- **Date:** 2026-12-26
- **Status:** Source changes complete and statically checked. `xcrun swiftc -parse`, simulator build and visual checks are **PENDING MAC**.
- **Ownership:** G10 only. No task-progress files, queue files, other agents' workspaces or phone `/var/jb` paths were touched.

## 1. Summary

Implemented the original game's text and font rules from `reference/reflux-player/Player/Source/DrunkenGoddess/DGData.cpp` in the native port:

- Added `Sources/Localization.swift` containing the single `TextDB` loader/lookup/resolver/formatter (`text`, `hasText`, `rows`, `resolve`, `format`, `setLanguage`), with the original non-optional key-on-missing-row behavior, active-language → `en` → `ja` fallback, `\r` removal and literal `\n` conversion, and case-insensitive language lookup.
- Removed the invented `resolve` fallbacks (numeric `NSNumber` coercion and key-only `UI` lookup) and the optional `text(table:key:) -> String?` API; updated all call sites to direct table lookups (no data/name/empty-string substitution when a row is missing).
- Replaced manual placeholder substitution with `TextDB.shared.format` (`{0}`, `{1}`, … plus `{{`/`}}`), used by the level/round formats, match format helper and the discard label.
- Fixed specific mismatches: skip confirmation now uses `UI/SYS_CONTINUE_EVE_SKIP_NORMAL` (the previous fallback to `SYS_CONTINUE_EVE_SKIP` was not original), rule name/body and drink names use `FamRule`/`Drink` directly, soul popup uses `SoulsSkill/<id>_NAME` and `_TEXT`, card titles always concatenate `a + " " + b`, and special cards use CardNum 101/201.
- Rebuilt `FontBook` composite lookup for `Font_Main`/`Font_Heading` with the original primary/sub-font order and language-aware caching, and added the `DGData.cpp:205-209` `FontGlow_Outline` / `_BlackBelt` outline override in `WBView.textAttrs`.
- Kept already-correct text/typography code unchanged (e.g. `Settings.resolutionLabels` already uses `×`, TurnText and bonus-panel strings, `StoryText` shadow/skew).

No invented text was added. Missing rows/assets are listed under **PENDING TEXT/ASSET**.

## 2. Original rules (evidence)

### 2.1 Text loading, lookup and language (`DGData.cpp:35-70`)

| Rule | Original evidence | Port implementation |
|---|---|---|
| Strip `DA_LocalizeTextData_` prefix from table name | `DGData.cpp:37` | `TextDB.normTable` (`Localization.swift:29-33`) |
| Row must be a JSON array under `rows/<key>`; missing row logs `DG: no text <table>/<key>` and returns the key string | `DGData.cpp:50-54` | `Localization.swift:71-77` (`dgLog`, returns `key`) |
| Try language codes in order `GLang`, `"en"`, `"ja"`; comparison is case-insensitive | `DGData.cpp:44-48, 55-59` | `Localization.swift:48-50, 78-83` |
| First non-empty cell is used; strip `\r`; replace literal `\n` with newline; if row exists but no candidate cell has text return empty | `DGData.cpp:58-60` | `Localization.swift:79-83` |
| `HasText` only checks that the row array exists | `DGData.cpp:50` | `Localization.swift:58-61` |
| `SetLanguage` stores the raw code (system locale gets `zh-Hans`/`zh-Hant`, `GLang` remains raw) | `DGData.cpp:63-69` | `Localization.swift:19-27` (empty code still defaults to `"en"` for the previous API contract) |
| `TextOf`: string → string; object with `{table,key}` → localized text; object with `{src}` or `{inv}` → its string; anything else (including numbers) → empty | `DGData.cpp:147-161` | `Localization.swift:86-99` |
| `FText::Format` placeholders | `DGMatchUI.cpp:340, 354`, `DGSearch.cpp:440`, `DGMenus.cpp:508` | `Localization.swift:101-137` |

### 2.2 Composite fonts (`DGData.cpp:73-128`)

- `Font_Main` primary face `Oswald-Medium`; `Font_Heading` primary face `NotoSerif-Black` (`DGData.cpp:100-102`).
- `Font_Main` first adds `MinSans-SemiBold` for arrows `25B6`/`25C0` (`DGData.cpp:103`).
- Sub-font order: Japanese (`ShipporiAntiqueB1-Regular` / `NotoSerifJP-Black`), `zh-Hans` (`MiSans-Demibold` / `NotoSerifSC-Black`), Latin, `zh-Hant` (`MiSansTC-Demibold` / `NotoSerifTC-Black`), Korean (`MinSans-SemiBold` / `NotoSerifKR-Black`), Thai (`MiSansThai-Demibold` / `NotoSerifThai-Black`), then (non-heading) `NotoSansSymbols`, `NotoEmoji`, `NotoSerifTibetan`; fallback typeface `MiSans-Demibold` (`DGData.cpp:104-118`).
- Any other font path strips trailing `_Font` and uses that one face (`DGData.cpp:121-125`).

### 2.3 Glow outline material (`DGData.cpp:205-209`)

If the `SlateFontInfo` JSON has a `FontMaterial` string containing `FontGlow_Outline`:

- Ends with `BlackBelt` → outline size `3`, colour `(0.182, 0.238, 0.249, 0.6)`.
- Otherwise → outline size `4`, colour `(0, 0, 0, 0.85)`.
- The material is cleared, so this overrides any `OutlineSettings` in the node JSON (all 8 shipped font nodes had `OutlineColor: 0`).

WB layout audit found exactly 8 font nodes with `FontMaterial`: 7 × `MI_FontGlow_Outline` (`OutlineSize: 4, OutlineColor: 0`) and 1 × `MI_FontGlow_Outline_BlackBelt` (`OutlineSize: 6, OutlineColor: 0`).

## 3. Audit table and changes

| Area / site | Before | Evidence | Action / status |
|---|---|---|---|
| New `Sources/Localization.swift:11-138` | `TextDB` lived in `Core.swift`; optional `text() -> String?`; missing row returned `nil`; load ignored row emptiness per language and used fixed fallback index | `DGData.cpp:35-70, 147-161` | **Fixed (static).** Added canonical `TextDB`: non-optional `text() -> String`, missing row logs and returns key, row with no localized cell returns `""`; cached table + langs under an `NSRecursiveLock`; `format` added. |
| `TextDB.resolve` (`Localization.swift:88-99`) | Non-string primitives coerced through `NSNumber`; key-only objects guessed `UI/<key>`; `inv` string interpolated | `DGData.cpp:147-161` | **Fixed (static).** Only string / `{table,key}` / `{src}` / `{inv}` produce text; everything else returns `""`. Audit of every `props.Text` object in `Resources/wb/*.json`: 150 objects — 44 `{table,key}`, 103 `{src}`, 3 `{inv}`, 0 key-only/numeric. |
| `TextDB.setLanguage` (`Localization.swift:19-27`) | Lower-cased the language code | `DGData.cpp:63-69` | **Fixed (static).** Stores raw code; `LangIndex` compares case-insensitively (`System.json` uses `zh-Hans`/`zh-Hant`/`pt-BR`, `UI.json` uses lowercase). Settings self-test expectations (`language == "ja"`) remain valid. |
| `Sources/Flow.swift:5-8` | `sysT`/`uiT`/`evT`/`helpT` appended `?? ""` | `DGData.cpp:54-60` | **Fixed.** Helpers now return `TextDB.shared.text(...)` directly; missing row yields the key string, not blank. |
| `Sources/Flow.swift:593-594` | Skip confirmation read `UI/SYS_CONTINUE_EVE_SKIP` with `SYS_CONTINUE_EVE_SKIP_NORMAL` only as fallback | `DGScript.cpp:429` confirms with `SYS_CONTINUE_EVE_SKIP_NORMAL` | **Fixed.** Direct `TextDB.shared.text(table:"UI", key:"SYS_CONTINUE_EVE_SKIP_NORMAL")`; both keys exist in `UI.json`. |
| `Sources/MatchUI.swift:20-28` (`matchRuleName`, `matchRuleBody`) | `TextDB.text(...) ?? GameData.shared.rule(r)?.name/body ?? ""` | `DGMatch.cpp:37-38` direct `FamRule` lookup (`SYS_01RUL_%02d_00/01`); `DGMatchUI.cpp:393` | **Fixed.** Rule `0` returns `""`; otherwise direct `TextDB.shared.text(table:"FamRule", key:...)`. Data fallback removed. |
| `Sources/MatchUI.swift:30-33` (`matchFormat`) | `fmt.replacingOccurrences(of: "{0}", ...)` | `DGMatchUI.cpp:354`, `DGSearch.cpp:440`, `DGMenus.cpp:508` | **Fixed.** Calls `TextDB.shared.format(fmt, ["\(v)"])`; handles repeated placeholders and literal braces. |
| `Sources/MatchUI.swift:691-692` (soul popup) | Used `souls[s].name` / `.text` (English JSON display fields) | `DGMenus.cpp:497`; `DGSearch.cpp:103-113` fills `Souls[I].Name/Text` from `SoulsSkill` `<id>_NAME/_TEXT` | **Fixed.** Direct `SoulsSkill/<soul_ids[s]>_NAME` and `_TEXT`. Verified all 54 `soul_ids` have both rows in `SoulsSkill.json`. |
| `Sources/MatchCards.swift:15-25` and `Sources/GameData.swift:366-382` (card title/text) | `title` skipped the separator when rank label was empty (`b.isEmpty ? a : "\(a) \(b)"`); card helpers fell back to `def?.name` / `""`; `GameData.cardTitle/cardText` used the passed rank's data-card `num` | `DGMatchUI.cpp:44-48` always returns `NumLabel + " " + RankLabel`; `DGMatchUI.cpp:49` uses CardNum + card rank | **Fixed.** Unconditional `a + " " + b`; CardNum is `101` for `C.LIVER`, `201` for `C.BADBUZZ`, else `type + 1`; no data fallback. |
| `Sources/MatchCards.swift:309-322` (discard label) | Manual `"\(uiT(...))\n(\(count)/\(must))"` | `DGMatchUI.cpp:340` `FText::Format("{0}\n({1}/{2})", UIText("SYS_05BTN_ING_081"), ticks, must)` | **Fixed.** `TextDB.shared.format("{0}\n({1}/{2})", [uiT("SYS_05BTN_ING_081"), "\(count)", "\(must)"])`. |
| `Sources/MatchWorld.swift:674-676` (`drinkName`) | Optional lookup with fallback to `GameData.shared.drinks[d].displayName` | `DGMatch.cpp:35` direct `Drink/SYS_02BOT_%d_00` with `(D+1)*10` | **Fixed.** Direct `TextDB.shared.text(table:"Drink", key:"SYS_02BOT_\((d+1)*10)_00")`; keys 10..120 verified present. |
| `Sources/GameData.swift:20, 103-104` (`DrinkDef.displayName`, `FamRuleDef.displayName/body`) | Optional lookup with JSON-name / `""` fallback | `DGMatch.cpp:35, 37-38`; table keys `Drink.json` / `FamRule.json` | **Fixed.** Direct `TextDB.shared.text` lookups. |
| `Sources/WBView.swift:1225-1227, 1524-1527` (`setLoc` overloads) | Only applied text when lookup returned non-optional | `DGData.cpp:54-60` returns the key on a missing row | **Fixed.** Unconditional `setText` / `dynamicText` assignment. |
| `Sources/Core.swift:160-271` (`FontBook`) | `Font_Main` → Oswald only; `Font_Heading` → NotoSerif-Black only; other faces mapped to file stems | `DGData.cpp:73-128` | **Fixed (static; approximation disclosed).** Composite cascade for `Font_Main`/`Font_Heading` with original primary + language-prioritized sub-fonts, only bundled/registered faces, system cascade for gaps; language-aware cache key; non-composite paths strip `_Font` and map file stem to PostScript name. |
| `Sources/WBView.swift:357-378` (`textAttrs`) | Used only `OutlineSettings` from JSON (numeric `OutlineColor: 0` became opaque black) | `DGData.cpp:205-209` | **Fixed (static).** Applies `FontGlow_Outline` / `BlackBelt` size and colour override; retained existing `-max(1, OutlineSize)` stroke-width approximation. |
| `Sources/Settings.swift:97` & self-tests | `resolutionLabels` joins with `×` | `DGMenus.cpp:234` `%d×%d` | **Verified, no change.** |
| TurnText / level-round text | `SYS_05BTN_TURN_000`/`010` formatted by `matchFormat` | `DGMatchUI.cpp:354`, `DGMenus.cpp:508` | **Verified, no change** (formatter now used). |
| Bonus panel (`MatchUI.swift` around 881-885), story text shadow/skew, HUD layout | Existing separators `" : "`, `× 2`, `× 1.5`, `0`, `+ %d`; `StoryText` shadow/skew; WB layout sizes/colours | `DGMatchUI.cpp:346-351`, WB JSON + prior U-series audits | **Verified, no change.** |
| All literal text keys in `Sources/*.swift` | Previously checked by F10-style audit; dynamic prefixes now re-checked | `Resources/text/*.json` | **Verified.** All literal keys and generated `SYS_05BTN_SET_###` / `SYS_05BTN_LNG_###` / `SYS_02BOT_*` / trick / rule keys resolve, except documented `FamRule` id 10 gap below. |

## 4. Text table inventory / key audit

All 17 files under `Resources/text/` parse as valid JSON with 15 language columns and no malformed/empty row arrays (1,447 rows total):

`BarTalk 200`, `Bar_Femme 36`, `Bar_Souls 162`, `Battle 235`, `DEMO 5`, `Drink 12`, `EndingCall 26`, `Event 200`, `FamRule 38`, `Help 14`, `Item 38`, `Past 26`, `SoulsSkill 108`, `System 33`, `Trick 72`, `Trophy 70`, `UI 172`.

- `System.json` language codes are `ja, en, zh-Hans, zh-Hant, ko, fr, de, pl, ru, pt-BR, es, es-419, it, tr, th`; other tables use lowercase `zh-hans`/`zh-hant`/`pt-br`. Case-insensitive `LangIndex` handles both.
- Only three `UI` keys contain format placeholders: `SYS_05BTN_MNU_051` (`Required Intoxication: {0}`), `SYS_05BTN_TURN_000` (`Level {0}`), `SYS_05BTN_TURN_010` (`Round {0}`).
- `FamRule.json` has no `SYS_01RUL_10_00` / `_01`; `DA_FamSkillItem_0010.json` has `bIsEnabled: 0` and placeholder `ItemName: "[DA_LocalizeTextData_FamRule:SYS_01RUL_10_00]"`. If rule 10 is ever enabled, the original and this port both log/display the key (see PENDING TEXT).
- `DA_FamSkillItem_0010.json` is the only data item with a `[DA_LocalizeTextData_...]` placeholder `ItemName` found in the inspected rule set; it is disabled.

## 5. Files changed (exact sites)

| File | Lines | Change |
|---|---|---|
| `Sources/Localization.swift` | 1-138 (new) | `TextDB` loader, `setLanguage`/`language`, `hasText`, `rows`, `text`, `resolve`, `format` |
| `Sources/Core.swift` | 160-271 | Rewrote `FontBook` composite lookup; removed the old `TextDB` class (previously 219-284) |
| `Sources/Flow.swift` | 5-8 | Text helper functions return non-optional `TextDB.text` |
| `Sources/Flow.swift` | 593-594 | Skip confirmation uses `UI/SYS_CONTINUE_EVE_SKIP_NORMAL` |
| `Sources/MatchUI.swift` | 20-28, 30-33 | Rule name/body direct `FamRule` lookup; `matchFormat` uses `TextDB.format` |
| `Sources/MatchUI.swift` | 690-692 | Soul popup reads `SoulsSkill/<soul_id>_NAME/_TEXT` |
| `Sources/MatchCards.swift` | 15-25 | Card title/text direct `Trick` lookup; unconditional `a + " " + b` |
| `Sources/MatchCards.swift` | 309-322 | Discard label built with `TextDB.format` |
| `Sources/GameData.swift` | 20, 103-104 | Drink/FamRule display-name and body direct lookups |
| `Sources/GameData.swift` | 366-382 | Card title/text CardNum (101/201) and direct `Trick` lookup |
| `Sources/MatchWorld.swift` | 674-676 | `drinkName` direct `Drink` lookup |
| `Sources/WBView.swift` | 357-378 | `FontGlow_Outline` / `BlackBelt` outline override in `textAttrs` |
| `Sources/WBView.swift` | 1225-1227, 1524-1527 | `setLoc` unconditional text assignment |

No gameplay logic, asset rendering, or other agents' units were modified.

## 6. Static verification (Windows)

Commands / scripts run in `C:\agent-kit` with Python 3 (UTF-8 mode):

1. **Swift delimiter / string / comment balance** (`swift_balance.py`, handles `//`, `/* */`, `"""`, escapes):
   - Result: **OK for all 23 Swift files, 0 failures** (`Localization.swift`: 138 lines; `Core.swift`: 271; `Flow.swift`: 1395; `MatchUI.swift`: 3046; `MatchCards.swift`: 611; `GameData.swift`: 422; `MatchWorld.swift`: 677; `WBView.swift`: 1825).
2. **Text-table validation and key audit** (`g10_verify.py`):
   - 17 JSON tables parsed; all rows have 15 cells; 1,447 total rows.
   - All literal keys in `uiT/sysT/evT/helpT`, literal `text(table:key:)` calls, and explicit `SYS_*` literals resolve. Dynamic-prefix warnings are expected (`SYS_05BTN_SET_`, `SYS_05BTN_LNG_`, `SYS_05BTN_SET_02\(t)`), and generated keys checked separately.
   - Exact missing pattern: `SYS_01RUL_10_00` / `SYS_01RUL_10_01` (table gap, rule disabled). Generated Drink, Trick and rule keys for enabled rules resolve.
3. **WB `Text` property audit** (`g10_wbprops.py`):
   - 150 `props.Text` objects: 44 `{table,key}`, 103 `{src}`, 3 `{inv}`, 0 unsupported/key-only.
   - 8 `FontMaterial` font nodes: 7 plain `MI_FontGlow_Outline`, 1 `MI_FontGlow_Outline_BlackBelt`.
   - 119 `Font_Main`, 19 `Font_Heading`, 11 `Amarante-Regular_Font`, 11 `promptfont_Font`, 10 `MiSans-Demibold_Font` `FontObject` references.
4. **Grep proof**:
   - No remaining `TextDB.shared.text(...) ??` fallbacks in `Sources/*.swift`.
   - `TextDB` exists only in `Sources/Localization.swift`; `FontBook` only in `Sources/Core.swift`.
   - No `setLoc` optional `if let` text guards remain.
5. **Not run (unavailable on Windows):** `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator`, simulator/device runtime tests, screenshots.

## 7. PENDING MAC verification checklist

1. `xcrun swiftc -parse Sources/*.swift` — confirm the new `Localization.swift`, non-optional `TextDB.text` call sites, `FontBook` `UIFontDescriptor` cascade construction, and `WBView.textAttrs` compile cleanly on the Mac toolchain.
2. `sh build.sh simulator` — full UIKit/CoreText compile check (especially `UIFontDescriptor.AttributeName.cascadeList` bridging and `CTFontDescriptorCopyAttribute` cast).
3. Run the existing settings self-tests (`DG_V12SETTEST=1`): Japanese labels (`低`/`高`), `TextDB.shared.language == "ja"`, `Settings.resolutionLabels` with `×`, English fallback after reset must still pass.
4. Runtime checks/screenshots: language switch across all 15 locales; HUD level/round strings (`Level {0}`, `Round {0}`); discard button label `{0}\n({1}/{2})`; soul popup name/description; game menu / spell card titles and bodies (including special cards 101/201); skip confirmation; glow-outline legibility on the 8 `FontGlow_Outline` nodes; CJK/Korean/Thai glyph fallback for `Font_Main`/`Font_Heading`.

## 8. PENDING TEXT / ASSET

- **Missing original auxiliary font faces** (not present in the workspace `Resources/fonts` and not in `reference/resources-manifest.txt:636-642`; only `Amarante-Regular.ttf`, `MiSans-Demibold.ttf`, `NotoSerif-Black.ttf`, `NotoSerifJP-Black.ttf`, `Oswald-Medium.ttf`, `ShipporiAntiqueB1-Regular.ttf`, `promptfont.ttf` are shipped):
  - `MinSans-SemiBold.ttf` (Korea + arrow glyphs in `Font_Main`)
  - `MiSansTC-Demibold.ttf` (Traditional Chinese in `Font_Main`)
  - `MiSansThai-Demibold.ttf` (Thai in `Font_Main`)
  - `NotoSansSymbols.ttf`, `NotoEmoji.ttf`, `NotoSerifTibetan.ttf` (`Font_Main` symbol/emoji/Tibetan ranges)
  - `NotoSerifSC-Black.ttf`, `NotoSerifTC-Black.ttf`, `NotoSerifKR-Black.ttf`, `NotoSerifThai-Black.ttf` (`Font_Heading` CJK/Korean/Thai faces)
  - Until these are supplied, iOS system-font cascade covers the missing glyphs (visual differences possible).
- **`FamRule` keys `SYS_01RUL_10_00` and `SYS_01RUL_10_01`**: absent from `Resources/text/FamRule.json` in the shipped data; `DA_FamSkillItem_0010.json` has `bIsEnabled: 0`. Original fallback (return key) is implemented; no text was invented. If rule 10 is enabled by future data, it needs real table rows or stays as the key string.
- **`DA_FamSkillItem_0010.json` placeholder `ItemName`** (`[DA_LocalizeTextData_FamRule:SYS_01RUL_10_00]`): original data placeholder, disabled; not used by the port.
- **`WB_TrickList` `RequiredAlcoholFormat` (`UI/SYS_05BTN_MNU_051`) / `RequiredAlcoholLabel` (`UI/SYS_05BTN_ING_021`)**: the WB defaults reference `SYS_05BTN_MNU_051` (`Required Intoxication: {0}`), but the current port's TrickList overlay does not implement that label (owned by the Trick/GameMenu units). `TextDB.format` now supports it when wired.

## 9. Disclosures / approximations

1. **Composite font cascade is a UIKit approximation of Slate culture/range selection.** Slate chooses sub-fonts by culture (`ja`, `zh-Hans`, `zh-Hant`) and explicit Unicode ranges inside one string. UIKit's `UIFontDescriptor.cascadeList` has no per-range/culture selection; the implementation prioritizes the active language's CJK/Thai/Korean face, then follows the original order, uses only registered bundled faces, and delegates remaining gaps to UIKit's system cascade. For mixed-script strings (e.g. Chinese + Japanese, Korean + Japanese, language names) glyph source may differ from Slate even when all fonts are present.
2. **Missing auxiliary faces** (listed above) are skipped; system fallback is used, which is not the original typeface.
3. **Outline stroke width scale retained.** Slate `OutlineSize` is in pixels while UIKit `.strokeWidth` is a percentage of font point size. The pre-existing port approximation `-Double(max(1, outlineSize))` was kept to avoid an unverified visual change; only the material-driven size/colour override was added. Exact thickness needs Mac screenshot comparison.
4. **`parseColor` numeric-zero behavior not changed.** `parseColor(0)` yields black with alpha 1 (the original treats numeric zero as a clear colour). The 8 `FontGlow_Outline` nodes are now overridden by the material rule, but other numeric-zero colours (e.g. WidgetStyle `SpecifiedColor: 0` / `ColorUseRule: 0` on button styles) remain as before; changing global colour parsing was out of G10 scope and risky.
5. **Cache/logging differences.** The original reloads a table on every lookup and logs the caller's table string; the port caches parsed tables and logs the normalized table name. Missing tables are cached as empty (no repeated disk IO), and lookups are serialized by `NSRecursiveLock`. Behavior of returned strings matches the original rules.
6. **`TextDB.setLanguage("")`** keeps the pre-existing API meaning (English); explicit codes are stored raw. `Settings` always passes a valid raw code.
7. **No runtime visual verification on Windows.** All fixes are static-audit complete; simulator/device appearance, glyph coverage, stroke thickness and any layout shifts due to the non-empty missing-key behavior must be confirmed on the Mac host.
