# Runtime fonts — selection, fragment, pack plan and d05 manifest (x03)

Status: implemented by task `x03` (agent-13). This document describes the
converted font deliverables, the runtime `dg.font-manifest/1` consumed by
`d05`/UI, the subsetting decision, and the hand-off to `x04`/`r05` for
full-corpus language coverage.

## Artifacts and inputs

| Path | Committed | Role |
| --- | --- | --- |
| `tools/assets/convert_fonts.py` | yes | stdlib-only converter, sfnt validator and manifest generator |
| `tests/assets/test_convert_fonts.py` | yes | synthetic sfnt/parser/stack tests + real-cache integration test |
| `analysis/fonts/font_fragment.json` | yes | `dg.asset-fragment/1` fragment (17 `type: font` entries) |
| `data/ui/font_manifest.json` | yes | runtime `dg.font-manifest/1` manifest for `d05`/UI |
| `docs/ui/fonts.md` | yes | this document |
| `reports/tasks/x03.md` | yes | task report with commands, hashes and counts |
| `C:\dgps4-cache\analysis\fonts\converted\pak\...\*.ttf/.otf` | **no** | extracted sfnt payloads from e02 (kept in cache) |

Inputs (committed, read-only for this tool):

- `analysis/fonts/font_inventory.json` from e02 — 48 font entries, 39 unique
  payloads, 7 duplicate groups, SHA-256
  `f915cf2fb50aa34838ed367002c65799aa5878e6612693d2ec7c4700a294f8e4`.
- `analysis/text/localization_map.json` from b13 — decoded `fonts` section
  (`composite_fonts`, `font_wrappers`) and the 15 shipped languages, SHA-256
  `dd8b441cf019c900e478a63c702e0d80e757e2d041b15323a996356225d90429`.

The fragment declares `"source_root": "C:/dgps4-cache/analysis/fonts"`, so
`tools/assets/build_manifest.py --fragment analysis/fonts/font_fragment.json
--out <somewhere>/asset_manifest.json` resolves the payloads on a fleet
machine without copying them into the repository. On another machine pass
`--source-root DIR` to the builder (or regenerate the fragment with
`--fonts-root DIR`). `convert_fonts.py --source-root TEXT` overrides only the
declared `source_root` string.

## Selection policy

All 17 selected faces are converted game `.ufont` payloads (the `.ufont`
wrapper was stripped by e02). Evidence:

- the decoded `Font_Main` and `Font_Heading` composites from
  `localization_map.json` (`Font_Main` has 10 referenced faces, `Font_Heading`
  has 6; `NotoSerifSC-Black` is shared by both, so the composite union is 15
  faces);
- two single-face UE `Font` wrappers with real widget usage references:
  `Amarante-Regular_Font` (5 widgets) and `promptfont_Font` (11 widgets).

That gives 17 faces, 17 unique payloads (no duplicates among selected faces).
Every selected face passes the strict parser: valid sfnt magic, table bounds,
per-table checksums (with `head.checkSumAdjustment` zeroed for the `head`
table), whole-file checksum `0xB1B0AFBA`, required tables, `head` magic and
units-per-em, `maxp`/`hhea`/`hmtx`/`loca` consistency, valid Unicode `cmap`
subtable (formats 0/4/6/12/14 supported; best subtable chosen in
`(3,10) > (0,6) > (0,4) > (3,1) > ...` order), and valid `name` strings. The
normalized `glyph_count` and best-`cmap` codepoint count are cross-checked
against e02's `fonttools` values, and the legacy name IDs 1/2 against e02.
The one OpenType face (`MinSans-SemiBold.otf`, `CFF ` table) is the only
`kind: opentype`; the other 16 are `kind: truetype`, `format: ttf`.

`fontMeta` normalization follows the strict schema in
`docs/ps4/asset_manifest.schema.json`: typographic name IDs 16/17 are
preferred over legacy IDs 1/2; `family` is 1..64 chars, `style` 1..32 chars,
`glyph_count` 0..131072, `kind` in `truetype|opentype|atlas`. Only the four
`fontMeta` keys are allowed; `meta` is copied verbatim by the builder.

### Selected faces

Stored bytes are the builder's actual `size` field (raw for resident faces,
zlib compressed for non-resident faces at default zlib level 6). Full SHA-256
values are in the fenced block below and in both JSON outputs.

| Id | Canonical asset path | Family / style | Format / kind | Glyphs | cmap cps | Raw bytes | Stored bytes | Residency / priority |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `oswald_medium` | `fonts/oswald_medium` | Oswald / Medium | ttf / truetype | 869 | 850 | 87,592 | 87,592 | resident / 0 |
| `noto_serif_black` | `fonts/noto_serif_black` | Noto Serif / Black | ttf / truetype | 3,784 | 2,965 | 506,576 | 506,576 | resident / 1 |
| `promptfont` | `fonts/promptfont` | PromptFont / Regular | ttf / truetype | 1,342 | 1,339 | 255,828 | 112,746 | preload / 20 |
| `amarante_regular` | `fonts/amarante_regular` | Amarante / Regular | ttf / truetype | 411 | 411 | 144,788 | 53,678 | preload / 21 |
| `noto_sans_symbols` | `fonts/noto_sans_symbols` | Noto Sans Symbols / Regular | ttf / truetype | 1,115 | 1,107 | 372,684 | 208,046 | preload / 22 |
| `noto_emoji` | `fonts/noto_emoji` | Noto Emoji / Regular | ttf / truetype | 1,891 | 1,489 | 1,982,596 | 1,230,693 | preload / 23 |
| `shippori_antique_b1_regular` | `fonts/shippori_antique_b1_regular` | Shippori Antique B1 / Regular | ttf / truetype | 16,166 | 15,367 | 13,051,212 | 5,772,426 | ondemand / 30 |
| `mi_sans_demibold` | `fonts/mi_sans_demibold` | MiSans / Demibold | ttf / truetype | 29,758 | 29,571 | 8,066,052 | 5,463,236 | ondemand / 31 |
| `mi_sans_tc_demibold` | `fonts/mi_sans_tc_demibold` | MiSans TC / Demibold | ttf / truetype | 15,254 | 15,068 | 4,037,180 | 2,703,352 | ondemand / 32 |
| `min_sans_semibold` | `fonts/min_sans_semibold` | Min Sans / SemiBold | otf / opentype | 23,158 | 23,424 | 3,810,156 | 3,003,565 | ondemand / 33 |
| `mi_sans_thai_demibold` | `fonts/mi_sans_thai_demibold` | MiSans Thai / Demibold | ttf / truetype | 152 | 99 | 36,728 | 18,544 | ondemand / 34 |
| `noto_serif_tibetan` | `fonts/noto_serif_tibetan` | Noto Serif Tibetan / Bold | ttf / truetype | 1,895 | 223 | 602,368 | 267,623 | ondemand / 35 |
| `noto_serif_sc_black` | `fonts/noto_serif_sc_black` | Noto Serif SC / Black | ttf / truetype | 30,916 | 30,928 | 14,808,452 | 8,335,898 | ondemand / 36 |
| `noto_serif_jp_black` | `fonts/noto_serif_jp_black` | Noto Serif JP / Black | ttf / truetype | 17,082 | 16,726 | 7,651,204 | 4,143,391 | ondemand / 37 |
| `noto_serif_tc_black` | `fonts/noto_serif_tc_black` | Noto Serif TC / Black | ttf / truetype | 20,803 | 20,748 | 9,960,964 | 5,709,780 | ondemand / 38 |
| `noto_serif_kr_black` | `fonts/noto_serif_kr_black` | Noto Serif KR / Black | ttf / truetype | 24,825 | 23,124 | 14,079,148 | 4,732,659 | ondemand / 39 |
| `noto_serif_thai_black` | `fonts/noto_serif_thai_black` | Noto Serif Thai / Black | ttf / truetype | 459 | 426 | 61,744 | 32,554 | ondemand / 40 |

Full SHA-256 of the sfnt payload (matches fragment `sha256` and manifest
`faces.*.sha256`):

```text
oswald_medium                d59f15623d7920a75bfc1fbe2e0099d17fd98931fae8c268e3d1777b78c7a30f
noto_serif_black             e4eabcacb66e365eebc3aa4a5fbf9ca672725e7cd99966a22b84ae5c60b739ec
promptfont                   a5fe3498acda95c12694ddb5c1b6eccd56a73826977bdda85756b24c7cf0eeb3
amarante_regular             33883758bd97923064ff9af521397fb616942346f8f949b8ecc061bfbb9c7373
noto_sans_symbols            f7e7e04b4a24b6c78893d50cbfd2b2f6cae49617ab047bfef668d252adb128f7
noto_emoji                   de6c18832938afc99caf132b39d6a30a19bac7f2e812e28db2535b4608d27551
shippori_antique_b1_regular  ea16a672a1441fe2a18366de830b5643022c77f8fd90f9cc7471ff44593ebde0
mi_sans_demibold             209bc982dda59dc05f6dda1c6145b91dea8fd24a28f903fe7f009313b06dc8e3
mi_sans_tc_demibold          3d1562c14c1f1677f389b4cc041bd9b45294215176a2742994c344241e5b05dd
min_sans_semibold            be38facf4fd285e1e1c0d6b898e89e98e0aa2e4406cb23b11dfae44fdd358711
mi_sans_thai_demibold        0f29697791b0f14c58e0465650f2db22511c2bb261c315025bc39a1b98f9064f
noto_serif_tibetan           1e8ca12dff8bf6adee21f5b0a6ba827fc2f9b3c515655983438371d1275e1d53
noto_serif_sc_black          723e9a6b062f1c6b85c274d1da8724c5d81094c9c8f45c9da8feeba7a60ac3bc
noto_serif_jp_black          095f170409309962ab32abbbeade4c5675f17b27bd6e8ce3eda0280e6b941243
noto_serif_tc_black          46a0371a479dd5984d0628f7d37c1cf9326bf781c602bd36775be75ff8beb72d
noto_serif_kr_black          5bd66d49a493c05855bbace8d635022e53d32e731b7141088aba3bdb4c445d2b
noto_serif_thai_black        10e4de572992d04e5562f528bac1e6d6ab17d78291d69ac7b53658824ac5a625
```

### Residency, priority and canonical paths

- **resident** (2 faces, 594,168 B): `Oswald-Medium` (Font_Main default and
  `en` subtypeface, priority 0) and `NotoSerif-Black` (Font_Heading default and
  `en` subtypeface, priority 1). The builder puts resident entries in
  `packs/core.dgpack` with `codec: none`; the core pack is 594,392 B with
  headers/padding.
- **preload** (4 faces, 2,755,896 B raw / 1,605,163 B stored): `promptfont`,
  `amarante_regular`, `noto_sans_symbols`, `noto_emoji`. Small shared UI
  symbol/accent/prompt faces; the UI can load them eagerly into the font cache
  after the core pack is mapped.
- **ondemand** (11 faces, 76,165,208 B raw / 40,183,028 B stored): all
  language/script faces, loaded lazily when the active culture stack or a
  missing glyph needs them.
- Canonical path rule: lowercase ASCII `fonts/<snake_case_id>` (validated by
  the fragment path regex, 3..120 chars, no extension). The explicit table in
  `convert_fonts.py::SELECTION` prevents naming drift between fragment and
  runtime manifest.
- Non-resident entries omit `codec` so the builder's `auto` policy picks zlib
  whenever `compressed*10 <= raw*9`; all 15 non-resident faces clear that bar
  (observed compression 21%–66%) and end up as `zlib` in `packs/fonts.dgpack`
  (kind `font`, priority 32). No face is stored loose.

### Excluded inventory entries

Of the 48 e02 entries (39 unique payloads), 31 entries / 22 unique payloads /
19,633,148 B (18.72 MiB on disk; 14,462,060 B unique) are not selected:

| Reason | Entries | Unique payloads | Bytes | Stems |
| --- | ---: | ---: | ---: | --- |
| `engine_font` | 24 | 15 | 11,190,432 | 20 engine/Slate faces (Roboto* copies, DroidSansFallback, DroidSansMono, NotoSansThai-Regular, NotoNaskhArabicUI-Regular; `RobotoTiny` duplicates `RobotoLight`; 4 `EngineFonts` `.ufont` + Slate/old copies) |
| `uinavigation_plugin_face` | 6 | 6 | 499,212 | `Jupiteroid-*` (UINavigation plugin, 0 game UI refs in scanned assets) |
| `unreferenced_game_face` | 1 | 1 | 7,943,504 | `MiSans-Normal` (`MiSans-Normal_Font` wrapper has 0 references and is in no composite) |

Engine composite membership (from e02) confirms these are engine/Slate
defaults, not game UI: `Roboto` = DroidSansFallback + RobotoLight/Italic/
Regular/Bold/BoldItalic; `RobotoTiny` = DroidSansFallback + RobotoTiny
(duplicate of RobotoLight); `DroidSansMono` = DroidSansFallback + DroidSansMono.

**Checksum anomaly (excluded faces):** 13 of 48 inventory entries (all
`Roboto*` engine copies: 4 `Engine/Content/EngineFonts/Faces/*.ufont` and 9
`Engine/Content/Slate/**/*.ttf`) fail both the `head` table checksum (stored
vs computed with `checkSumAdjustment` zeroed) and the whole-file checksum
`0xB1B0AFBA`. Examples: `RobotoBold.ufont` / `Roboto-Bold.ttf` stored
`0xe503fad2` vs computed `0xf490c887`, whole `0xc13d7d6f`; `Roboto-Regular.ttf`
stored `0x14a0b2b9` vs computed `0xf490c85a`, whole `0x91a0c55b`; the other 11
show the same pair of mismatches. Their other tables parse; they are engine
faces with stale `head` adjustment values. All 17 selected game faces pass
strict checks (35/48 inventory entries are checksum-clean overall). The
converter rejects checksum-invalid selected payloads rather than repairing
them; no selected face needs repair.

## Composite roles, wrappers and derived d05 stacks

Decoded from `localization_map.json` (all subtypeface `scaling_factor` 1.0,
range bounds inclusive, `sub_face_index` 0). `cache_type` is
`EFontCacheType::Runtime` for both composites.

### `roles.main` — `Font_Main`

- default typeface: `Main` → `oswald_medium`
- fallback typefaces: `SC` → `noto_serif_sc_black`, `JA` →
  `shippori_antique_b1_regular`
- subtypefaces (decoded order):

| Order | Cultures | Face | Character ranges (hex, inclusive) |
| ---: | --- | --- | --- |
| 0 | `ja` | `shippori_antique_b1_regular` | 2000-206F, 2150-218F, 2190-21FF, 2500-25FF, 2600-266F, 2672-26FF, 3000-303F, 3040-309F, 30A0-30FF, 31F0-31FF, 3400-4DBF, 4E00-9FFF, F900-FAFF, FF00-FFEF |
| 1 | `zh-Hans` | `mi_sans_demibold` | 2000-206F, 3000-303F, 4E00-9FFF, FF00-FFEF |
| 2 | `en` | `oswald_medium` | 0000-00FF |
| 3 | `zh-Hant` | `mi_sans_tc_demibold` | 2000-206F, 3000-303F, 4E00-9FFF, FF00-FFEF |
| 4 | — | `min_sans_semibold` | 1100-11FF, 3130-318F, A960-A97F, AC00-D7AF, D7B0-D7FF |
| 5 | — | `mi_sans_thai_demibold` | 0E00-0E7F |
| 6 | — | `noto_sans_symbols` | 2670-2671 |
| 7 | — | `noto_emoji` | 1F300-1FAFF |
| 8 | — | `noto_serif_tibetan` | 0F00-0FFF |

### `roles.heading` — `Font_Heading`

- default typeface: `Main` → `noto_serif_black`
- fallback typefaces: `SC` → `noto_serif_sc_black`, `JP` →
  `noto_serif_jp_black`
- subtypefaces:

| Order | Cultures | Face | Character ranges (hex, inclusive) |
| ---: | --- | --- | --- |
| 0 | `ja` | `noto_serif_jp_black` | 2000-206F, 2150-218F, 2190-21FF, 2500-25FF, 2600-26FF, 3000-303F, 3040-309F, 30A0-30FF, 31F0-31FF, 3400-4DBF, 4E00-9FFF, F900-FAFF, FF00-FFEF |
| 1 | `zh-Hans` | `noto_serif_sc_black` | 2000-206F, 3000-303F, 4E00-9FFF, FF00-FFEF |
| 2 | `en` | `noto_serif_black` | 0000-00FF |
| 3 | `zh-Hant` | `noto_serif_tc_black` | 2000-206F, 3000-303F, 4E00-9FFF, FF00-FFEF |
| 4 | — | `noto_serif_kr_black` | 1100-11FF, 3130-318F, A960-A97F, AC00-D7AF, D7B0-D7FF |
| 5 | — | `noto_serif_thai_black` | 0E00-0E7F |

### Single-face wrapper roles

| Role | Wrapper (UE asset) | Face | Usage refs | Widgets (from b13) |
| --- | --- | --- | ---: | --- |
| `accent` | `Amarante-Regular_Font` | `amarante_regular` | 5 | WB_Coin, WB_GameMenu, WB_GameOver_Gauge, WB_MainGame_Board_Score, WB_Ending_Kari |
| `prompt` | `promptfont_Font` | `promptfont` | 11 | WB_GameMenu, WB_GameMenu_OpenButton, WB_TrickList, WB_MainGame_HandCheck, WB_MainGame_StatusCheck, WB_Common_OperateGuideItem, WB_InteractInputButton, WB_SoulTrickResult, WB_Setting, WB_TipsList, WB_Credits |
| `emphasis` | `MiSans-Demibold_Font` | `mi_sans_demibold` | 4 | WB_GameMenu, WB_GameOver_Gauge, WB_GameOver_StatusUp, WB_DifficultySelect |

`wrappers` maps the 17 selected UE `Font` wrapper names to face ids
(1:1 with faces); the 7 wrappers for excluded or duplicate faces are omitted
from that map but remain visible in e02/b13.

### Linear `FontStack` order (`stacks`)

`d05`'s `FontStack` resolves glyphs by trying faces in insertion order
(`src/ui/font_stack.h`); it has no per-face range gating. `convert_fonts.py`
therefore derives one linear order per composite and per culture key
(`default`, `en`, `ja`, `zh-Hans`, `zh-Hant`), deduplicated by face id:

1. default typefaces (decoded order);
2. subtypefaces whose `cultures` contains the culture key (skipped for
   `default`);
3. culture-less range subtypefaces (decoded order) — symbols, emoji, Hangul,
   Thai, Tibetan;
4. fallback typefaces (decoded order; duplicates dropped);
5. remaining other-culture subtypefaces (decoded order).

Each stack entry is `{ "face": id, "origin": "default|culture_subtype|
subtype|fallback", "load": "resident|preload|ondemand" }`. The decoded
character ranges stay in `roles.*.subtypefaces` as reference and for a future
range-gated resolver. Because ranges are not gated in the linear v1 stack, a
later fallback face can supply a codepoint outside its original range
(observed: `en` heading roman numerals U+2160..U+2164 resolve through
`noto_serif_kr_black` after `noto_serif_black`, and `en` main roman numerals
through `noto_sans_symbols` after `oswald_medium`); those are same-family
fallbacks and the font-warmup strings expect them to be present.

Derived stacks as generated (face ids in resolution order):

```text
main default  oswald_medium -> min_sans_semibold -> mi_sans_thai_demibold -> noto_sans_symbols -> noto_emoji -> noto_serif_tibetan -> noto_serif_sc_black -> shippori_antique_b1_regular -> mi_sans_demibold -> mi_sans_tc_demibold
main en       (same as main default; en has no extra face beyond oswald_medium)
main ja       oswald_medium -> shippori_antique_b1_regular -> min_sans_semibold -> mi_sans_thai_demibold -> noto_sans_symbols -> noto_emoji -> noto_serif_tibetan -> noto_serif_sc_black -> mi_sans_demibold -> mi_sans_tc_demibold
main zh-Hans  oswald_medium -> mi_sans_demibold -> min_sans_semibold -> mi_sans_thai_demibold -> noto_sans_symbols -> noto_emoji -> noto_serif_tibetan -> noto_serif_sc_black -> shippori_antique_b1_regular -> mi_sans_tc_demibold
main zh-Hant  oswald_medium -> mi_sans_tc_demibold -> min_sans_semibold -> mi_sans_thai_demibold -> noto_sans_symbols -> noto_emoji -> noto_serif_tibetan -> noto_serif_sc_black -> shippori_antique_b1_regular -> mi_sans_demibold
heading default/en  noto_serif_black -> noto_serif_kr_black -> noto_serif_thai_black -> noto_serif_sc_black -> noto_serif_jp_black -> noto_serif_tc_black
heading ja    noto_serif_black -> noto_serif_jp_black -> noto_serif_kr_black -> noto_serif_thai_black -> noto_serif_sc_black -> noto_serif_tc_black
heading zh-Hans  noto_serif_black -> noto_serif_sc_black -> noto_serif_kr_black -> noto_serif_thai_black -> noto_serif_jp_black -> noto_serif_tc_black
heading zh-Hant  noto_serif_black -> noto_serif_tc_black -> noto_serif_kr_black -> noto_serif_thai_black -> noto_serif_sc_black -> noto_serif_jp_black
```

### Language mapping and smoke coverage

`languages[]` has 15 entries in `DefaultGame.ini` `SupportedLanguages` order.
`id` is the canonical UI culture (`en`, `ja`, `zh-Hans`, `zh-Hant`, `ko`,
`ru`, `fr`, `de`, `es-ES`, `es-419`, `it`, `pt-BR`, `pl`, `tr`, `th`),
`table_code` is b13's table row id (lowercase forms such as `zh-hans`,
`pt-br`), `composite_culture` is set only for the four cultures that exist in
the composites, and `stack_key` is the `stacks[role]` key to use (the
composite culture, or `default`). Each entry carries the smoke text and the
per-role smoke resolution result (`faces_used`, `missing`).

| Language `id` | `table_code` | composite culture | stack key | Main faces used in smoke | Heading faces used in smoke |
| --- | --- | --- | --- | --- | --- |
| `en` | `en` | `en` | `en` | oswald_medium, noto_sans_symbols | noto_serif_black, noto_serif_kr_black |
| `ja` | `ja` | `ja` | `ja` | oswald_medium, shippori_antique_b1_regular | noto_serif_black, noto_serif_jp_black |
| `zh-Hans` | `zh-hans` | `zh-Hans` | `zh-Hans` | oswald_medium, mi_sans_demibold | noto_serif_black, noto_serif_sc_black |
| `zh-Hant` | `zh-hant` | `zh-Hant` | `zh-Hant` | oswald_medium, mi_sans_tc_demibold | noto_serif_black, noto_serif_tc_black |
| `ko` | `ko` | — | `default` | oswald_medium, min_sans_semibold | noto_serif_black, noto_serif_kr_black |
| `ru` | `ru` | — | `default` | oswald_medium | noto_serif_black |
| `fr` | `fr` | — | `default` | oswald_medium | noto_serif_black |
| `de` | `de` | — | `default` | oswald_medium | noto_serif_black |
| `es-ES` | `es` | — | `default` | oswald_medium | noto_serif_black |
| `es-419` | `es-419` | — | `default` | oswald_medium | noto_serif_black |
| `it` | `it` | — | `default` | oswald_medium | noto_serif_black |
| `pt-BR` | `pt-br` | — | `default` | oswald_medium | noto_serif_black |
| `pl` | `pl` | — | `default` | oswald_medium | noto_serif_black |
| `tr` | `tr` | — | `default` | oswald_medium | noto_serif_black |
| `th` | `th` | — | `default` | oswald_medium, mi_sans_thai_demibold | noto_serif_black, noto_serif_thai_black |

All 15 × 2 smoke checks pass (`missing: []`) against the actual cmaps. The
smoke strings are synthetic representatives (the converter's
`LANGUAGE_SMOKE_TEXT`), not the shipped strings; they are not a substitute for
x04/r05 full-corpus coverage. Observed block coverage of the primary faces
(`faces.*.coverage`, counts of covered codepoints in standard blocks):

- Latin languages (en/fr/de/es/it/pt/pl/tr) + Russian: `oswald_medium` covers
  latin_basic 95, latin_1 95, latin_ext_a 128, latin_ext_b 80, cyrillic 222
  codepoints of U+0400-U+04FF (all 66 Russian alphabet letters А-Я/а-я/Ё/ё
  are present); `noto_serif_black` covers latin_basic 95, latin_1 96,
  latin_ext_a 128, latin_ext_b 208, cyrillic 256. Note Oswald has no
  number_forms block (roman numerals go to `noto_sans_symbols`).
- `ja`: `shippori_antique_b1_regular` covers hiragana 92, katakana 94,
  cjk_unified 13,586, cjk_ext_a 201, fullwidth_forms 80, punctuation 28,
  number_forms 12; `noto_serif_jp_black` covers hiragana 93, katakana 96,
  cjk_unified 12,744, cjk_ext_a 202.
- `zh-Hans`: `mi_sans_demibold` covers cjk_unified 20,976, cjk_ext_a 6,582;
  `noto_serif_sc_black` covers cjk_unified 20,992, cjk_ext_a 6,592.
- `zh-Hant`: `mi_sans_tc_demibold` covers cjk_unified 13,075; heading
  `noto_serif_tc_black` covers cjk_unified 15,384, cjk_ext_a 574.
- `ko`: `min_sans_semibold` covers hangul_syllables 11,172 (plus cjk_unified
  9,990); heading `noto_serif_kr_black` covers hangul_syllables 11,172 (plus
  cjk_unified 8,138).
- `th`: `mi_sans_thai_demibold` and `noto_serif_thai_black` each cover 87
  codepoints of the 128-codepoint Thai block (U+0E00-U+0E7F); the smoke string
  exercises 43 distinct Thai letters/words and passes. Full Thai coverage must
  be checked against the compiled Thai strings once x04/r05 exist.
- `noto_sans_symbols` covers number_forms 42 (incl. U+2160-U+2164),
  misc_symbols 135, dingbats 35, arrows 10, emoji 122; `noto_emoji` covers
  emoji 1,184 and misc_symbols 83 (monochrome outline emoji; no CBDT color
  bitmap tables). `mi_sans_thai_demibold` and `noto_serif_tibetan` are the
  only Thai/Tibetan faces in their composite paths; `noto_serif_tibetan`
  covers tibetan 211.

**Open coverage coordination (x04/r05):** both `x04` (localization compiler,
deps `e07`, `b13`) and `r05` (localization runtime, deps `d10`, `b13`, `e07`)
were open at x03 delivery time (`deps_ok=False`); there are no compiled
runtime string tables yet, so full-corpus glyph coverage cannot be computed.
Hand-off: once x04 produces compiled per-language strings, r05 (or a follow-up
script) should union `ord(ch)` over each language's strings, skip controls
(U+0000-U+001F etc.), and resolve through `stacks[main|heading][stack_key]`
using the cmap sets of `faces` (the converter's `resolve_smoke_text` is the
reference algorithm). If any codepoint misses, either the composite evidence
is incomplete or a fallback face is missing; extend `SELECTION`/stack evidence
rather than silently adding a face. The `th` 87/128 Thai block and the
CJK/Hangul coverage above are the most likely places to surface gaps.

## Subsetting decision vs PS4 memory budgets

**Decision: full faces in v1 (`subsetting.policy = "full_faces_v1"`,
`subsetting_applied = false`).** Ship all 17 evidenced sfnt faces unmodified
and place them in two packs; do not subset glyph tables, cmap, or layout
tables.

Observed sizes from `build_manifest.py`:

| Residency | Faces | Raw bytes | Stored bytes | Pack |
| --- | ---: | ---: | ---: | --- |
| resident | 2 | 594,168 (0.57 MiB) | 594,168 (0.57 MiB) | `core.dgpack` (594,392 B incl. header/padding) |
| preload | 4 | 2,755,896 (2.63 MiB) | 1,605,163 (1.53 MiB) | `fonts.dgpack` |
| ondemand | 11 | 76,165,208 (72.64 MiB) | 40,183,028 (38.32 MiB) | `fonts.dgpack` |
| **total** | **17** | **79,515,272 (75.83 MiB)** | **42,382,359 (40.42 MiB)** | `fonts.dgpack` 41,789,450 B (39.85 MiB) + `core.dgpack` 594,392 B; both packs 42,383,842 B (40.42 MiB) |

Against the budgets in `docs/ps4/asset_pipeline.md`:

- `core.dgpack` budget is <= 64 MiB (aim 24–32 MiB). Fonts add only 0.57 MiB
  of resident payload to core; the font pack is outside core. This leaves the
  core budget to the boot/runtime assets.
- The `fonts` pack is 39.85 MiB, well under the 2.5 GiB total asset ceiling;
  the builder's split threshold (1.5 GiB default) is not approached.
- Runtime cache budget: `data/localization/UI/font caches` is 96 MiB per
  `docs/ps4/asset_pipeline.md`. Even if every one of the 17 full raw sfnt
  files were resident at once (75.83 MiB), the sfnt bytes alone fit under
  96 MiB; with the planned lazy loading the working set is much smaller:
  resident 0.57 MiB (594,168 B) + preload 2.63 MiB (2,755,896 B) = 3.19 MiB
  (3,350,064 B), plus at most the active language's raw faces (largest single
  face 14.12 MiB `noto_serif_sc_black` at 14,808,452 B; worst main+heading
  pair for `zh-Hans` is MiSans-Demibold 8,066,052 B + NotoSerifSC-Black
  14,808,452 B = 22,874,504 B = 21.82 MiB, so 26,224,568 B = 25.01 MiB raw
  total) before d05's glyph atlas pages. The cache budget is an estimate until measured on
  PS4 with d05's atlas page limit (`docs/architecture/ui_text.md`: default
  8 pages; glyph atlas memory is separate from the sfnt bytes).
- The builder compresses all 15 non-resident faces with zlib (21–66% saving;
  smallest MinSans-SemiBold 3,810,156 → 3,003,565 B = 21.2%, largest
  NotoSerifKR-Black 14,079,148 → 4,732,659 B = 66.4%; e.g. NotoSerifSC-Black
  14,808,452 → 8,335,898 B, ShipporiAntiqueB1-Regular 13,051,212 → 5,772,426 B,
  MiSans-Demibold 8,066,052 → 5,463,236 B). Decompression is per-face on the runtime load path;
  this is a one-time cost when a language is first used.

Why not subset now:

- x03 has no compiled string corpus (`x04`/`r05` are open). Subsetting to a
  guessed character set risks dropping dynamic text (player names, Steam
  input, platform prompts, debug text) and arbitrary symbols; missing glyphs
  become tofu/`?` at runtime.
- The selected faces already fit the pack and cache budgets without
  subsetting, so subsetting buys no needed budget relief today.
- Rewriting `glyf`/`CFF `/`loca`/`hmtx`/`cmap`/GPOS/GSUB safely is
  nontrivial; the converter is deliberately stdlib-only to stay reproducible
  in fleet/CI (no fontTools dependency at conversion time), and e02 already
  extracted valid faces from the game wrappers.

Revisit triggers: (a) x04/r05 produce the full per-language codepoint sets and
a subset can be proven complete (still keep fallback for dynamic text);
(b) measured PS4 memory or pack size exceeds budget; (c) load-time/atlas
pressure makes a smaller glyph set worthwhile. Future subsetting should be a
separate converter revision emitting a new fragment/revision (UTF-8 string
corpus-driven, never dropping the resident defaults or dynamic-text fallback),
or an x13 raster atlas for fixed UI glyph sets.

## Runtime manifest `data/ui/font_manifest.json` (`dg.font-manifest/1`)

Deterministic JSON (`indent=2`, ASCII-escaped, trailing newline, no
timestamps; regenerating from the same inputs yields byte-identical files).
Top-level fields:

| Field | Meaning |
| --- | --- |
| `schema` | `"dg.font-manifest/1"` |
| `generator`, `generator_version` | `tools/assets/convert_fonts.py`, `1.0` |
| `generated_from` | inventory/localization paths + SHA-256, fragment path + `fragment_sha256` (links manifest to exact fragment bytes) |
| `subsetting` | policy, `full_face_count`, raw totals, `by_residency`, decision text |
| `stack_order` / `stack_order_note` | derivation rule for linear stacks |
| `coverage_blocks` | standard block names and inclusive ranges used for `faces.*.coverage` |
| `faces` | 17 records keyed by face id: `stem`, `asset_path`, `format`, `kind`, `family`, `style`, `glyph_count`, `cmap_codepoints`, `bytes`, `sha256`, `residency`, `priority`, `source_payload` (cache-relative), `source_asset` (UE container path), `coverage`, `roles` |
| `roles` | `main`/`heading` composite roles (`default_typeface`, `fallback_typeface`, `subtypefaces` with ranges) and single-face `accent`/`prompt`/`emphasis` (wrapper, refs, description) |
| `wrappers` | sorted map of selected UE wrapper asset names → face id |
| `stacks` | `{ "main": { culture: [ {face, origin, load} ] }, "heading": {...} }` for `default`, `en`, `ja`, `zh-Hans`, `zh-Hant` |
| `languages` | 15 entries: `id`, `table_code`, `order`, `composite_culture`, `stack_key`, `smoke_text`, `smoke_coverage` (`main`/`heading`: `ok`, `faces_used`, `missing`) |
| `validation` | self-check summary (`all_language_smoke_tests_pass`, `all_selected_sfnt_checks_passed`, counts, culture keys) |
| `excluded` | inventory counts, excluded counts/bytes, `by_reason` breakdown with stems |

### Integration notes for d05 / UI

1. **Pack lookup**: use `faces[id].asset_path` (e.g. `fonts/oswald_medium`)
   with the runtime asset manifest's `entries[].path` / pack index. Resident
   faces are in `core.dgpack` (`codec: none`), the others in `fonts.dgpack`
   (`codec: zlib`). Decompress to the raw sfnt bytes and pass them to
   `dg::ui::FontFace::from_memory` (no file extension, no `.ufont` wrapper).
2. **Primary stacks**: choose `role = "main"` for body/UI text and
   `"heading"` for headings; pick `stack_key` from the active language's
   `languages[]` entry (`composite_culture` or `default`) and build the linear
   `FontStack` in the listed order. The two resident faces should be loaded
   at startup; `load: "preload"` entries can be loaded after the core pack is
   available; `load: "ondemand"` entries should be loaded when a lookup in the
   current stack misses (or when the language changes), then inserted at the
   position from `stacks`.
3. **Single-face roles**: `accent` (Amarante), `prompt` (promptfont), and
   `emphasis` (MiSans-Demibold) are direct stacks of one face for the listed
   widget usages.
4. **Fallback**: d05 implements the original composite-font missing-glyph
   policy — direct glyph from the first covering face, otherwise the fallback
   face's replacement codepoint (per-face `replacement_policy` in
   `analysis/fonts/font_atlas_manifest.json`, else U+FFFD then `?`) or its
   `.notdef` missing box when the face has no replacement. Pass each face's
   `FontReplacementPolicy` when calling `FontStack::add_file` /
   `add_face`; `LocUiRuntime::build_ui_font_stack` already copies it from the
   atlas manifest. There is no synthetic 5x7 bitmap fallback and an empty stack
   draws no glyphs. `noto_emoji` is monochrome outline (`glyf`), so d05 renders
   it through the normal alpha atlas (no CBDT color emoji support needed).
   See `docs/architecture/ui_text.md` section 5 and
   `docs/text/fit_textblock.md` for the recovered UMG text fit solver.
5. **Manifest regeneration**: the runtime manifest embeds `fragment_sha256`
   and input hashes. Whenever the fragment or localization map changes,
   rerun `convert_fonts.py` and check `--check` so the runtime manifest stays
   in lockstep with the pack fragment.

## Reproduce and verify

All commands run from the repository root (`C:\dgps4-a13\repo`); payloads
must be extracted in `C:\dgps4-cache\analysis\fonts` (from `e02` /
`tools/fonts/font_inventory.py`).

```powershell
# 1. Generate the committed fragment + runtime manifest (stdlib only).
python tools\assets\convert_fonts.py
# or confirm existing outputs are byte-identical to a fresh run:
python tools\assets\convert_fonts.py --check --json

# 2. Validate the fragment against real payloads and build the packs.
#    (--out is the manifest file; packs/ is created beside it.)
python tools\assets\build_manifest.py `
  --fragment analysis\fonts\font_fragment.json `
  --out "$env:TEMP\x03build\asset_manifest.json" `
  --generated-utc 2026-12-29T00:00:00Z --verify --json

# 3. Unit + real-cache integration tests.
python tests\assets\test_convert_fonts.py -v
```

Recorded outputs (2026-12-29, Python 3.12.10, zlib level 6, builder defaults):

- `convert_fonts.py --check` -> `ok: true`, fragment SHA-256
  `c17f6ef249d5d825f96cc68b1bf675abe79148c8f5607752253c180e3b72766b`
  (10,723 B), runtime manifest SHA-256
  `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6`
  (57,142 B).
- `tests\assets\test_convert_fonts.py` -> `Ran 19 tests ... OK` (17 synthetic
  tests + 2 real-cache tests; the latter are skipped if the cache is absent).
- `build_manifest.py --verify`: `verified: true`, 17 entries, 1 fragment,
  0 duplicates, 2 packs: `core.dgpack` 594,392 B (2 stored, SHA-256
  `9b629fcc0a417c8a81ee2cddba14f0942e598a35cd807cbfc54872b764e9e48e`) and
  `fonts.dgpack` 41,789,450 B (15 zlib, SHA-256
  `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e`), total
  42,383,842 B; manifest SHA-256
  `86d35ac63b0347f835397aec2553e986cf7071ce6769c3d484cd78d3f746041a`
  (7,095 B at the fixed `--generated-utc`). Without the fixed timestamp only
  `generated_utc`/manifest hash change; pack hashes are unchanged.
- Note: `build_manifest.py --out` takes a manifest JSON file path (not a
  directory); passing an existing directory fails with a `PermissionError`
  from the final `os.replace`. Packs are written under the manifest's parent
  directory unless `--assets-root` is given.

## Limitations and open items

- Full-corpus language coverage is **not yet verified** (synthetic smoke
  strings only); x04/r05 must run the codepoint union check described above.
- PS4 runtime memory/load-time measurements are host estimates only; no PS4
  execution was performed in x03.
- No subsetting; no bitmap/atlas font output; no glyph shaping (d05 has no
  HarfBuzz/shaping; the faces carry GSUB/GPOS tables untouched but the
  runtime does not apply them — same limitation documented by d05).
- `source_root` in the committed fragment is the fleet cache path
  `C:/dgps4-cache/analysis/fonts`; use `--source-root`/`--fonts-root` on
  machines with a different cache layout.
