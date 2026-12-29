# Compiled runtime localization bundle (task x04, dg-loc v1)

Status: implemented and verified by `tools/assets/compile_localization.py` and
`tests/assets/test_compile_localization.py` (10 tests). The runtime payload is
consumed by the d10 C++ text module (`src/text/loc_table.cpp`,
`src/text/loc_runtime.cpp`) and staged into the `data` pack by
`tools/assets/build_manifest.py`.

This document specifies the compact runtime dataset built from the e07
localization extracts, the metrics index, the asset fragment and the
deterministic build/check workflow. No raw UE5 package, `.locres` or original
media bytes are included.

## Files

| Path | Bytes | SHA-256 | Purpose |
| --- | ---: | --- | --- |
| `data/localization/localization.json` | 1,489,004 | `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854` | Runtime payload (`dg-loc` v1, compact UTF-8 JSON) |
| `data/localization/index.json` | 24,281 | `476c8019b6c2a829aa356bd92c0f67384065e02f8995a79a1e72c1f01765a3eb` | Build metrics, fallback chains, UI language order, provenance (not packed) |
| `analysis/localization/localization_fragment.json` | 824 | `d3033aea9229afa099de061bb2b2b1c436ea31932cfea84276792ed5011b3a63` | `dg.asset-fragment/1` entry with `dataset=localization` |
| `schemas/localization/dg_loc_runtime.schema.json` | — | — | Strict schema for the runtime payload |
| `schemas/localization/localization_index.schema.json` | — | — | Strict schema for the index |

The schemas use only the JSON Schema keyword subset implemented by
`validate_schema()` in `tools/assets/compile_config_data.py` (local `$ref`,
`type`, `const`, `enum`, `required`, `properties`, `additionalProperties`,
`propertyNames`, `minProperties`/`maxProperties`, `items`,
`minItems`/`maxItems`, `uniqueItems`, `minLength`/`maxLength`, `pattern`,
`minimum`/`maximum`, `allOf`/`anyOf`/`oneOf`/`not`). Annotations such as
`$schema`, `$id`, `title` and `description` are ignored by that validator.

## Source artifacts (e07)

The task brief named `analysis/localization/...`; the actual committed e07
extracts live under `analysis/text/extracted/` and are used unchanged:

| Role | Path | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| primary records | `analysis/text/extracted/localization_long.json` | 3,227,363 | `e09b9e916dd294f51f03bacc1e77b2ab91aab87b4ef6708b16b8a659d73a846a` |
| canonical dg-loc | `analysis/text/extracted/localization_dgloc.json` | 1,678,460 | `6f021642a4112498f7b469788dfa0106f42f7c690ac3ae0def1fa56ef7b92b4d` |
| canonical wide CSV | `analysis/text/extracted/localization_wide.csv` | 1,317,033 | `1744aa6879c73af51da9ffc600f72a9b74a1459add8127c333c5fc0fa6fdaf0f` |
| aggregates | `analysis/text/extracted/aggregates.json` | 73,282 | `050e76be33f61e8aa98e9f5d359ad8d8ad352ba1f331023360123d559935670c` |
| Unicode audit | `analysis/text/extracted/unicode_audit.json` | 139,452 | `ed3c069025797a5d088cf19de3bb22c9098df24b8640e1ab074cda96ec48be9c` |
| locres comparison | `analysis/text/extracted/locres_comparison.json` | 80,649 | `7bd7f6e0fbb271651d6ed25f672e7b945eac6302f4e7203ba3cc3cd92b4b8920` |
| e07 manifest | `analysis/text/extracted/manifest.json` | 10,122 | `66e55d00885fea1fc89ec235609a04c016a75727309cfaecf6ebd1fa95d7f92e` |
| UI language map (b13) | `analysis/text/localization_map.json` | — | recorded in `index.json:sources` |

`index.json:sources` records the exact byte size and SHA-256 of all eight
files; the compiler verifies the six e07 output hashes against e07's
`manifest.json` and independently re-imports `localization_long.json` with
`tools/text/loc_import.py`, comparing both canonical rendering bytes with
`localization_dgloc.json` and `localization_wide.csv`.

### Engine/plugin `.locres` exclusion

`locres_comparison.json` proves that the 49 Engine/plugin `.locres` resources
(863,621 entries, 30,827,650 characters) are separate boilerplate with **0**
overlapping keys and **0** overlapping namespaces against the 17 game text
tables. `.locres` is missing `th` and `zh-Hant`, and `values_committed=false`.
No `.locres` values enter the runtime bundle; `index.json:locres_excluded`
summarises the exclusion.

## Runtime payload format (`dg-loc` v1)

`data/localization/localization.json` is valid canonical `dg-loc` v1 JSON
accepted by `LocTable::parse_json` / `Localizer::load_json_file`. It is
minified for the asset pack (no insignificant whitespace) but keeps a fixed
top-level field order so the bytes are deterministic:

```json
{"format":"dg-loc","version":1,"default_language":"en","languages":["de","en","es","es-419","fr","it","ja","ko","pl","pt-BR","ru","th","tr","zh-Hans","zh-Hant"],"fallback":{"de":["en"],"es":["en"],"es-419":["es","en"],"...":"..."},"entries":{"TROPHY.TROPHY_01_NAME":{"de":"Der erste Toast","en":"First Toast","es":"Esa primera vez que brindamos.",...},"...":"..."}}
```

Rules enforced by the compiler and schema:

- Top-level keys in this exact order: `format`, `version`, `default_language`,
  `languages`, `fallback`, `entries` (no extra keys).
- `format = "dg-loc"`, `version = 1`, `default_language = "en"`,
  `languages` is the fixed 15-element ASCII-sorted array above.
- `fallback` has exactly 14 keys in ASCII-sorted order (English is the default
  and has no fallback entry); every value is an array of declared language
  tags. All bases/targets are declared, no self-references, no cycles.
- `entries` has exactly 1,447 keys in ASCII-sorted order; every key is
  `namespace.key` matching `^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$`.
- Every entry contains **all 15 languages** in the fixed `languages` order,
  and every value is a non-empty string (zero missing entries, zero empty
  strings).
- Compact serialization uses UTF-8 with `ensure_ascii=false`, separators `,`
  and `:`, insertion order preserved, and one trailing LF (no CR bytes).

### Languages, fallback and lookup chains

Canonical payload language columns are `de, en, es, es-419, fr, it, ja, ko,
pl, pt-BR, ru, th, tr, zh-Hans, zh-Hant`. All non-default languages fall back
to `en`; `es-419` explicitly falls back to `es` before `en`.

`index.json:fallback.lookup_chains` records the exact candidate lists produced
by `Localizer::lookup_chain()` (`src/text/loc_runtime.cpp`: truncation chain,
then each tag's explicit fallback depth-first, then the default chain,
de-duplicated):

| Requested | Chain |
| --- | --- |
| `de`, `es`, `fr`, `it`, `ja`, `ko`, `pl`, `ru`, `th`, `tr` | `[lang, en]` |
| `en` | `[en]` |
| `es-419` | `[es-419, es, en]` |
| `pt-BR` | `[pt-BR, en, pt]` (synthetic truncation tag `pt` misses) |
| `zh-Hans`, `zh-Hant` | `[lang, en, zh]` (synthetic truncation tag `zh` misses) |
| `es-ES` (UI culture alias, not a payload column) | `[es-ES, es, en]` |

The b13 language menu uses supported culture `es-ES` for the `es` payload
column; `index.json:language_aliases` records `{"es-ES": "es"}` for UI
consumers. No runtime alias table is needed because normalisation + truncation
already resolves `es-ES` to `es`.

### Metrics and coverage

| Metric | Value |
| --- | ---: |
| Tables | 17 |
| Keys | 1,447 |
| Languages | 15 |
| Language slots / present / missing / empty | 21,705 / 21,705 / 0 / 0 |
| Non-empty values | 21,705 |
| Total characters | 863,185 |
| Unique values / duplicate occurrences | 18,664 / 3,041 |
| Table-qualified namespaces / unique raw | 105 / 101 |
| Newline occurrences / values containing LF | 7,078 / 6,219 |
| Distinct non-control glyph codepoints | 3,023 |
| Longest value | `SYS_ATTENTION.SYS_ATTENTION_020` (402 chars, `fr`) |
| Brace placeholder values | 45 (`{0}` across 3 keys, 15 languages each) |
| Literal percent-sign values / printf specifiers | 225 / 0 |
| Leading / trailing whitespace anomalies | 0 / 4 (all `ja`) |

Per-language characters (all 1,447 values each): `de` 77,582; `en` 68,506;
`es` 70,571; `es-419` 70,762; `fr` 74,892; `it` 71,017; `ja` 29,349; `ko`
31,966; `pl` 68,844; `pt-BR` 68,373; `ru` 61,433; `th` 59,665; `tr` 63,855;
`zh-Hans` 23,687; `zh-Hant` 22,683.

Per-table key counts: `BarTalk` 200, `Bar_Femme` 36, `Bar_Souls` 162,
`Battle` 235, `DEMO` 5, `Drink` 12, `EndingCall` 26, `Event` 200,
`FamRule` 38, `Help` 14, `Item` 38, `Past` 26, `SoulsSkill` 108,
`System` 33, `Trick` 72, `Trophy` 70, `UI` 172.

Four raw namespaces are reused across tables (105 table-qualified names vs 101
unique raw): `SOULS_COMMON`, `SOULS_SPECIAL`, `SOULS_UNIQUE` (`Bar_Souls` +
`SoulsSkill`) and `SYS_CONTINUE` (`System` + `UI`). Keys are unique because
e07 raw keys themselves are globally unique.

Placeholder keys (all values contain `{0}`): `SYS_05BTN_MNU.SYS_05BTN_MNU_051`,
`SYS_05BTN_TURN.SYS_05BTN_TURN_000`, `SYS_05BTN_TURN.SYS_05BTN_TURN_010`.
Trailing whitespace anomalies are `ja` values ending in LF for
`DEMO_LAST.DEMO_LAST_EXPLANATION`,
`SYS_SELECT.SYS_SELECT_DIFFICULTY_01_TEXT`,
`SYS_SELECT.SYS_SELECT_DIFFICULTY_02_TEXT`, and a trailing space for
`SYS_VERSION.SYS_VERSION_DEMO_000`; values are preserved byte-for-byte from
e07 (no trimming). The only control character is LF (`U+000A`, 7,078
occurrences); all values are NFC, with no non-BMP, replacement characters,
surrogates or noncharacters.

## Index (`data/localization/index.json`)

Top-level schema id `dg.localization.index/1`; this file is metadata and is
not listed in the asset fragment. Sections:

- `format`, `artifact`: serialization rules and payload path/size/hash/counts.
- `source_note`, `sources`: e07 path discrepancy note and 8 hashed source refs.
- `default_language`, `languages`, `language_aliases`, `ui_languages`: b13
  menu order `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es, es-419, it, pt-BR,
  pl, tr, th`, each with menu label key (e.g. `SYS_05BTN_LNG.SYS_05BTN_LNG_000`)
  and label text.
- `fallback`: explicit map plus `lookup_chains` for all 15 columns.
- `coverage`, `totals`, `languages_stats`, `tables`, `namespaces`: metrics and
  per-language/table counts cross-checked against e07 aggregates/audit.
- `placeholders`, `anomalies`: normalized scan results (canonical full keys).
- `locres_excluded`: evidence summary for the `.locres` exclusion.
- `validation`: flags (`schema_valid`, roundtrip/crosscheck booleans,
  `languages_per_entry: 15`, no missing/empty).

## Asset fragment

`analysis/localization/localization_fragment.json` is a `dg.asset-fragment/1`
fragment:

```json
{
  "schema": "dg.asset-fragment/1",
  "producer": "x04-localization/1.0",
  "source_root": "../..",
  "generated_utc": "2026-12-29T00:00:00Z",
  "entries": [
    {
      "path": "data/localization/strings",
      "type": "data",
      "format": "json",
      "source": "data/localization/localization.json",
      "residency": "preload",
      "priority": 60,
      "meta": {"dataset": "localization", "encoding": "utf-8", "schema": "dg-loc/1"},
      "sha256": "ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854",
      "raw_size": 1489004
    }
  ]
}
```

`codec` is omitted so the default `auto` applies: because `preload`+`data`
allows zlib and the JSON shrinks by ~68%, `build_manifest.py` stores it
compressed in the `data` pack (verified: 1 entry, 0 stored, 1 zlib,
477,535 pack bytes, `--verify` pass).

## Commands

```powershell
# Regenerate committed outputs (deterministic bytes)
python tools\assets\compile_localization.py

# Verify committed outputs without writing
python tools\assets\compile_localization.py --check

# Tests (stdlib unittest; 10 tests covering counts, all-15 samples, roundtrip,
# fallback semantics, schemas/tamper, determinism, CLI --check, manifest build)
python tests\assets\test_compile_localization.py -v

# Fragment -> temporary manifest/pack verification (never commit build output)
python tools\assets\build_manifest.py `
  --fragment analysis\localization\localization_fragment.json `
  --out $env:TEMP\dg_loc_manifest\manifest.json --verify --json

# Repo gates
python tools\assets\check_asset_pipeline.py --no-cpp
python tools\ci\validate_repo.py --quick
```

## Runtime integration notes

- Load once with `dg::text::Localizer::load_json_file` (or
  `LocTable::load_json_file`) at boot/preload; lookup keys use canonical
  `namespace.key` form (for example `TROPHY.TROPHY_01_NAME`,
  `SYS_05BTN_MNU.SYS_05BTN_MNU_051`).
- The C++ `Localizer` owns fallback resolution, truncation and `{0}`/`{name}`
  formatting. d10's runtime does not read `index.json`; UI flows (r05) can use
  `index.json:ui_languages` for the 15-entry language menu and label keys.
- When an entry is intentionally patched to omit a language, set it to `null`
  or omit the language in a patch table; do not store an empty string (empty
  string counts as present and returns `""`). The committed dataset has no
  missing or empty entries, so every lookup resolves at `fallback_index = 0`
  for its requested column.

## Verification evidence

- `python tools\assets\compile_localization.py --check`: all 3 outputs match
  committed bytes (hashes above).
- `python tests\assets\test_compile_localization.py -v`: 10 tests OK.
- `python tools\assets\build_manifest.py --fragment
  analysis\localization\localization_fragment.json --out <temp>\manifest.json
  --verify --json`: exit 0, `verified=true`, 1 entry, `data` pack zlib.
- `python tools\assets\check_asset_pipeline.py --no-cpp`: PASS (5 subchecks,
  1 skipped).
- `python tools\ci\validate_repo.py --quick`: PASS (21 passed, 0 failed, 9
  skipped on the task branch).
- Temporary MinGW g++ C++ probe linked against `src/text/*.cpp` loaded
  `data/localization/localization.json` through `LocTable::load_json_file` and
  `Localizer::load_json_file`: 1,447 entries, 15 languages, 14 fallback maps,
  all 15 direct lookups found at `fallback_index=0`, `es-ES -> es` at index 1,
  exact chains for `es-419`, `pt-BR`, `zh-Hans`, `zh-Hant`, `es-ES`, empty
  language and missing-key policy verified (`CXX_PROBE_OK`). The probe lived
  only in `%TEMP%` and is not committed.

## Clean-room provenance and limitations

- Built exclusively from original Windows UE5 extracts already committed by
  e07 under `analysis/text/extracted/`, b13's `analysis/text/localization_map.json`,
  and clean-room schema/compiler code. No iOS-port source, code, report,
  asset or memory was read or referenced.
- No original `.uasset`, `.pak`, `.ucas`, `.utoc`, `.locres`, audio/video,
  font or image bytes are committed; the payload contains compact derived text
  strings and metadata only. `data/localization/localization.json` is 1.49 MB
  of UTF-8 JSON derived from the e07 table records.
- e07's pretty canonical `localization_dgloc.json` (1,678,460 bytes, 2-space
  indent, no fallback map) remains the canonical import/export format for
  `loc_import.py`; the x04 payload is the same 1,447x15 entries minified with
  explicit fallback chains for runtime packing. e07's wide CSV order puts
  `en` first followed by ASCII-sorted languages; `index.json` records the
  menu order separately.
- `analysis/text/extracted/` vs the brief's `analysis/localization/` source
  path is an intentional documentation note, not an unresolved blocker:
  `analysis/localization/localization_fragment.json` is the only file x04
  writes under `analysis/localization/`.
- Branch `agent-42/x04` merged e07's branch (`agent-43/e07`) at delivery time
  because e07 was not yet on `origin/main`; both e07 and x04 are now merged
  into `origin/main` (e07 via `6bd51e6`, x04 via `723cd22`), so the compiled
  localization artifacts and fragment below are present on `main`.
