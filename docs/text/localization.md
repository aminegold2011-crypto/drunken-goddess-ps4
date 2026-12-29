# Localization and text formatting runtime (task d10)

Status: implemented and verified on the Windows host with MinGW GCC 14.2.0 and
Clang 20.1.8. The runtime is dependency-free C++17 (namespace `dg::text`) plus
a Python table importer (`tools/text/loc_import.py`). All committed fixtures
and tests use synthetic keys and strings only; no original game text is
committed.

## Layout

```text
src/text/utf8.{h,cpp}           UTF-8 decode/validate/encode (U+FFFD resync)
src/text/unicode.{h,cpp}        width, combining, CJK/kinsoku/hyphen tables
src/text/json_lite.{h,cpp}      strict JSON parser + json_quote serializer
src/text/loc_error.{h,cpp}      LocError (message + source/line/column)
src/text/loc_language.{h,cpp}   BCP 47-like tag normalization + truncation
src/text/loc_table.{h,cpp}      dg-loc v1 JSON / wide CSV model + canonical I/O
src/text/loc_formatter.{h,cpp}  single-pass {name} / {0} placeholder formatter
src/text/loc_runtime.{h,cpp}    Localizer: multi-table load, fallback lookup,
                                formatting, missing-key tracking
src/text/line_wrap.{h,cpp}      Latin/CJK line wrapping + ellipsis truncation
src/text/CMakeLists.txt         dg_text static library (alias dg::text)
tests/text/test_text.cpp        C++ unit tests (14 suites, 1828 checks)
tests/text/test_loc_import.py   Python unit tests for the importer (30 tests)
tests/text/fixtures/            synthetic long-format input + generated tables
tools/text/loc_import.py        long-format extract -> canonical JSON/CSV
tools/text/run_tests.py         builds + runs everything, prints PASS/FAIL
docs/text/localization.md       this document
```

### Build and test

The module builds standalone through its test tree (C++17, CTest) and can also
be added to the top-level project:

```powershell
# Whole module check: g++ + clang++ C++ tests, Python tests, fixture parity
python tools\text\run_tests.py

# Manual C++ only
cmake -S tests\text -B build\text -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build\text
ctest --test-dir build\text --output-on-failure
```

Top-level integration (for the integrator; not applied on this task branch):
add `add_subdirectory(text)` to `src/CMakeLists.txt` and
`add_subdirectory(text)` to the end of `tests/CMakeLists.txt`. Both CMake
files are guarded for use either as a subdirectory or as the standalone
`tests/text` project, and `src/text/CMakeLists.txt` links `dg_warnings` when
that target exists. The library exposes headers as `"src/text/<header>.h"`.

`LocError` carries `source()`, `line()` and `column()`; JSON schema, CSV and
UTF-8 errors include the source name and 1-based line/column when available.

## Public API summary

- **UTF-8 (`utf8.h`)**: `utf8_valid`, `utf8_next` (malformed byte advances one
  byte and yields U+FFFD), `utf8_decode`, `utf8_encode`, `utf8_append`,
  `utf8_length`.
- **Unicode (`unicode.h`)**: `codepoint_width(cp, ambiguous_wide)` (0/1/2),
  combining/variation-selector/zero-width predicates, CJK/kana/Hangul/
  fullwidth predicates, `is_space_break`, `is_glue_char`, kinsoku
  `is_no_line_start` / `is_no_line_end`, `is_hyphen_break`.
- **Language (`loc_language.h`)**: `try_normalize_language_tag`,
  `normalize_language_tag`, `language_truncation_chain`.
- **Table (`loc_table.h`)**: `LocTable` with `default_language`, `languages`,
  `fallbacks`, `entries`, `find_entry`, `has_key`, `find_translation`,
  `set_translation`, `remove_key`, `keys_with_prefix`, `merge`,
  `parse_json`/`parse_csv`, `load_json_file`/`load_csv_file`/`load_file`,
  `to_json`/`to_csv`.
- **Formatter (`loc_formatter.h`)**: `FormatArgs` (`set` named, `add`
  positional), `FormatOptions{strict}`, `format_text`.
- **Runtime (`loc_runtime.h`)**: `LocalizerOptions` (`default_language`,
  `fallbacks`, `missing_policy`, `record_missing_keys`), `Localizer` with
  `load_json`/`load_csv`/`load_json_file`/`load_csv_file`/`add_table`,
  `lookup_chain`, `lookup`, `format_key`, `missing_keys`.
- **Wrapping (`line_wrap.h`)**: `measure_text_width`, `wrap_text`,
  `join_lines`, `wrap_text_string`, `WrapOptions`, `WrapResult`.

## Canonical JSON table format (`dg-loc` v1)

UTF-8 JSON object. Required fields:

| Field | Type | Rule |
| --- | --- | --- |
| `format` | string | must equal `"dg-loc"` |
| `version` | number | must be `1` |
| `default_language` | string | valid language tag (canonicalised) |
| `entries` | object | key -> object of `language: string \| null` |

Optional fields:

| Field | Type | Rule |
| --- | --- | --- |
| `languages` | array of strings | declared languages (canonicalised, no duplicates, must include `default_language`); when present, every entry language and fallback base/target must be listed |
| `fallback` | object | language -> ordered array of fallback language tags; no self-reference, no duplicate target, no cycles (checked across the whole graph); base/target must be declared when `languages` is present |
| `description` | any | ignored metadata |
| `metadata` | any | ignored metadata |

Unknown top-level fields are rejected. Unknown fields inside entries are
rejected because every entry value must be an object of language strings or
`null`. Duplicate object keys, duplicate languages after canonicalisation and
invalid keys/tags are rejected with source line/column where available.

Semantics of values:

- `"text"` -> present translation (even when the string is empty: `""` is
  present and stops fallback).
- `null` -> explicitly missing translation (entry is accepted, no text is
  stored, lookup falls back). Missing language keys behave the same.
- Omitted key/language -> absent.

Canonical serialisation (`LocTable::to_json`, also produced by
`loc_import.py`):

- 2-space indentation, UTF-8, `\n` line endings, trailing newline.
- Top-level order: `format`, `version`, `default_language`, `languages`
  (sorted union), optional `fallback` (sorted keys, targets in declared order),
  `entries` (sorted keys, sorted language keys).
- Strings escape `"`, `\`, `\b`, `\f`, `\n`, `\r`, `\t` and other controls as
  `\u00xx`; non-ASCII is emitted as raw UTF-8.
- Empty tables render `"entries": {}`.

Example (synthetic):

```json
{
  "format": "dg-loc",
  "version": 1,
  "default_language": "en",
  "languages": [
    "en",
    "ja"
  ],
  "fallback": {
    "ja": ["en"]
  },
  "entries": {
    "UI.MENU.START": {
      "en": "Start Synthetic Game",
      "ja": "合成ゲームを開始"
    }
  }
}
```

`metadata`/`description` are not preserved by `to_json()`; canonical output
contains only schema fields.

## Wide CSV table format

```csv
key,en,ja
UI.MENU.START,Start Synthetic Game,合成ゲームを開始
UI.NOTE.NULL,,
```

Rules:

- First header column must be exactly `key`; remaining columns are language
  tags (canonicalised, at least one, no duplicates after canonicalisation).
- RFC 4180 quoting: `"..."` with `""` escapes, embedded commas/quotes/newlines.
  CRLF, LF and lone CR are accepted and normalised to `\n` inside quoted
  fields; a UTF-8 BOM is skipped; fully blank lines are ignored; a quote inside
  an unquoted field, an unterminated quote, text after a closing quote, or a
  row whose column count differs from the header is an error.
- `key` must pass key validation; duplicate keys are rejected.
- An empty cell means "missing" and is skipped. CSV cannot represent a present
  empty string or fallback chains: reloading a `to_csv()` round trip turns
  `""` into missing and drops fallbacks. Use JSON when either matters.
- `default_language` is passed to the loader (default `"en"`); `to_csv()`
  writes the default language as the first data column (if present in
  `languages()`) and then the remaining languages sorted.
- `load_file` dispatches `.csv` (case-insensitive) to `load_csv_file`
  semantics and everything else to JSON.

## Keys and namespaces

A key is valid when it is non-empty, valid UTF-8, contains no ASCII control
characters (`< 0x20` or `0x7F`), and has no leading or trailing ASCII
whitespace. Keys are case-sensitive and otherwise arbitrary UTF-8; the
recommended convention is `[A-Za-z0-9_.-]+` with `.` or `/` separating
namespace segments (for example `UI.HUD.SCORE`, `DIALOG.GREET`). Use the same
key format in extraction records (`namespace` + `.` + `key`) and runtime
lookups.

`keys_with_prefix(prefix)` uses namespace boundaries: with a prefix that does
not end in `.`, `/` or `:`, `"UI"` matches `"UI"` and `"UI.Start"` but not
`"UIMain"`; results are sorted.

## Language tags, fallback and lookup

Tags are a BCP 47-like subset, canonicalised by case/separator only (no alias
remapping): `ja_jp` -> `ja-JP`, `zh-hans-cn` -> `zh-Hans-CN`, `EN` -> `en`,
`jp_JP` -> `jp-JP`. Primary subtag is 2-8 ASCII letters; following subtags are
1-8 ASCII alphanumerics separated by `-` or `_`; tags are at most 64 bytes.
Case rules: primary lowercase, 4-letter alphabetic script Titlecase, 2-letter
alphabetic region UPPERCASE, digits/singletons/other subtags lowercase;
subtags after a 1-letter singleton are all lowercase.

Truncation chain (`language_truncation_chain`) drops single-letter extensions
first, then removes trailing subtags one at a time:
`zh-Hans-CN` -> `[zh-Hans-CN, zh-Hans, zh]`, `en-US` -> `[en-US, en]`,
`en-US-x-private` -> `[en-US-x-private, en-US, en]`.

`Localizer` lookup resolution (`lookup(key, language)`):

1. Normalise `language`; empty or invalid requests use the effective default.
   The default is `LocalizerOptions::default_language` if set, else the first
   loaded table's `default_language`, else `"en"`.
2. Walk the requested language's truncation chain. Each tag is appended once;
   after appending a tag its explicit fallback targets are appended
   depth-first and recursively expanded. For the same tag, option fallbacks
   are iterated before table fallbacks (both are kept). Tags are de-duplicated
   by first occurrence.
3. Append the default language's truncation chain and its fallback expansion
   last as a safety net.
4. Return the first chain entry with a translation **entry present** for the
   key; `""` counts as present, `null`/absent does not.

Example with `default_language=en`, table fallback `{"ko":["en","ja"],
"zh-Hans":["en"]}`:

- `lookup_chain("ko")` -> `[ko, en, ja]` (default `en` already seen).
- `lookup_chain("zh-Hans-CN")` -> `[zh-Hans-CN, zh-Hans, en, zh]`.
- `lookup_chain("fr")` -> `[fr, en]`.

`LookupResult` records `found`, `key`, `requested_language` (canonical, or raw
when invalid; effective default when empty), `resolved_language`, `text`,
`fallback_index`. On a miss, `text` is the key itself (`MissingKeyPolicy::
ReturnKey`) or `""` (`EmptyString`), and the key is added to `missing_keys()`
when `record_missing_keys` is true. `format_key` formats found text and skips
placeholder expansion on a miss (`format.ok=true`, `format.text=lookup.text`).

Loading and overlays: `Localizer` loaders parse/validate fully before merging.
`DuplicatePolicy` is `Error`, `KeepExisting`, or `Overwrite` (default for
`Localizer` loaders is `Overwrite`, patch semantics). Merging concatenates
fallback chains with duplicates removed and unions declared languages; the
localizer's default language stays authoritative.

## Placeholder formatting

Grammar for `format_text(pattern, args)`:

| Construct | Meaning |
| --- | --- |
| `{{` / `}}` | literal `{` / `}` |
| `{name}` | named argument from `FormatArgs::named` |
| `{0}`, `{1}`, ... | canonical positional argument from `FormatArgs::positional` |

- Names start with an ASCII letter or `_` and continue with letters, digits,
  `_`, `.`, `-`. (A purely numeric interior is always positional.)
- Spaces and tabs immediately inside the braces are trimmed: `{ player }` is
  `{player}`.
- Positional indices are canonical non-negative decimals without leading zeros
  (`{0}`, `{1}`, `{12}`; `{01}` is invalid). Out-of-range or overlong indices
  are missing positional placeholders.
- Substitution is single-pass: values are inserted literally and never
  rescanned, so a value `{b}` stays `{b}`.
- Strict mode (`FormatOptions::strict=true`, default) records every error with
  its byte offset in the pattern and still produces best-effort output where
  offending constructs stay literal: unclosed/nested `{` (best-effort keeps the
  `{` and continues), empty `{}`, invalid positional `{01}`, invalid name,
  missing named/positional argument, unmatched `}`.
- Non-strict mode (`strict=false`) never reports errors (`ok=true`,
  `errors` empty) and keeps missing/malformed placeholders literal.
- A named argument `"0"` is not used for `{0}`; positional placeholders only
  read `FormatArgs::positional`.

## Line wrapping

`WrapOptions`: `width` (> 0, required), `max_lines` (0 unlimited),
`ellipsis` (default U+2026 `…`), `break_long_words` (true),
`trim_trailing_spaces` (true), `ambiguous_width` (`Narrow` default, `Wide`
counts East Asian ambiguous characters as 2 columns). `width <= 0` or
`max_lines < 0` throws `std::invalid_argument`.

Model:

- Width is terminal columns. Wide/fullwidth CJK and wide emoji are 2; narrow
  characters 1; combining marks, variation selectors and format/zero-width
  marks 0. Clusters group base + combining/VS + ZWJ emoji sequences; a ZWJ
  emoji family counts as one width-2 cluster. `measure_text_width` uses the
  same cluster decoding (`\n`/`\r` count 0).
- Whitespace break characters are ASCII space/tab and U+3000. Tab and ASCII
  whitespace break clusters become single spaces; multiple spaces are
  preserved inside a line when no wrap happens, and trailing spaces at wrap
  points are dropped when `trim_trailing_spaces` is true. Leading paragraph
  spaces are kept as indentation when they fit with the first word; if they do
  not fit, the indent is dropped. All-space paragraphs yield an empty line
  when trimming, or are kept when `trim_trailing_spaces=false` if they fit.
- Latin words break at spaces and after hyphens (hyphen stays on the previous
  line; a hyphen never starts a line). Words wider than `width` are hard-split
  at cluster boundaries when `break_long_words=true`; with it false they
  overflow on one line. Remaining line capacity is reused: for example
  `"ab Supercalifragilistic cd"` at width 6 wraps to
  `ab|Superc|alifra|gilist|ic cd`.
- CJK/kana/Hangul/fullwidth/wide symbols break between clusters without
  spaces, with kinsoku rules: closing/terminal punctuation and small kana
  never start a line (`is_no_line_start`), opening brackets/prefixes never end
  a line (`is_no_line_end`), and hyphen/closing punctuation chains stay with
  the preceding character. When a line would end on a forbidden boundary the
  last legal break earlier in the line is used (push-in); an unbreakable run
  such as `あ。」` at width 4 or NBSP-glued `あ\u00A0い` at width 2 stays
  together and may exceed `width` rather than violate kinsoku/glue.
- Explicit `\n`, CRLF and lone CR start new lines; blank paragraphs produce
  empty lines; a single trailing newline terminates the last line instead of
  adding an empty line (`"a\nb\n"` -> `a|b`, `"a\n\n"` -> `a|`, `"\n"` ->
  empty single line). Empty input yields one empty line (`lines={""}`).
- `max_lines > 0`: if wrapping produces more lines, keep the first `max_lines`,
  set `truncated=true`, and replace the last kept line with the longest
  cluster prefix that fits together with as much of `ellipsis` as fits in
  `width` (if the ellipsis itself is wider than `width`, it is clipped to the
  prefix that fits).

Representative verified results (from `test_text.cpp`):

| Input | Options | Lines (`|` separator) |
| --- | --- | --- |
| `Hello world` | width 10 | `Hello|world` |
| `Hello   world` | width 8 | `Hello|world` |
| `Hello   world` | width 8, trim=false | `Hello   |world` |
| `  hello world` | width 8 | `  hello|world` |
| `well-known fact` | width 6 | `well-|known|fact` |
| `Supercalifragilistic` | width 6 | `Superc|alifra|gilist|ic` |
| `a\tb` | width 10 | `a b` |
| `e\u0301e\u0301e\u0301` | width 2 | `e\u0301e\u0301|e\u0301` |
| ZWJ family emoji x2 | width 2 | `family|family` |
| `あいうえおかきくけこ` | width 8 | `あいうえ|おかきく|けこ` |
| `あいう。えお` | width 6 | `あい|う。え|お` |
| `あ「いう」え` | width 6 | `あ「い|う」え` |
| `きょう` | width 4 | `きょ|う` |
| `你好，世界！` | width 6 | `你好，|世界！` |
| `Hello世界` | width 6 | `Hello|世界` |
| `あ\u00A0い` | width 2 | `あ\u00A0い` (atomic glue) |

Limitations: this is a deterministic approximation of UAX #14/kinsoku, not a
full Unicode line-breaking/shaping stack. It has no dictionary word breaking
(Thai/Lao/Khmer), bidi/Arabic shaping, ligature widths, or complete Unicode
tables (ranges are a documented compact subset in `unicode.cpp`); ambiguous
width is an explicit option rather than locale detection.

## Importing extracted original tables

The importer is `tools/text/loc_import.py`. It never reads the game cache
itself and bundles no original strings; extraction tasks (expected from `e07`,
with language/catalog context from `a12`/`b13`) produce a long-format file
that this script normalizes into the runtime formats. As of this task branch
(base `origin/main` `e9f35bf`) no `a12`, `b13`, or `e07` artifacts exist under
`analysis/text/` or `tools/text/`, so the input contract below is the agreed
bridge; when their extracts land, convert/export records to this shape and run
the command.

Long-format JSON (object with `records`, or a bare array of records):

```json
{
  "default_language": "en",
  "languages": ["en", "ja"],
  "fallback": {"ja": ["en"]},
  "records": [
    {"namespace": "UI", "key": "MENU.START", "lang": "en", "text": "Start"},
    {"namespace": "UI", "key": "MENU.START", "lang": "ja", "text": "..."}
  ]
}
```

Record fields: `namespace` optional (full key = `namespace + "." + key` when
non-empty), `key` required, `lang` required (`language` alias), `text` required
string or `null` (`value` alias; `null` means missing and is skipped). Unknown
record fields are rejected. Long-format CSV uses a header with `key`, `lang`
(or `language`), `text` (or `value`), optional `namespace`, in any column
order; blank rows are ignored.

CLI:

```powershell
python tools\text\loc_import.py extracted.json `
  --json-out data\text\strings.loc.json `
  --csv-out data\text\strings.loc.csv `
  --default-language en `
  --fallback "zh-Hans=en" `
  --on-conflict error
```

- `--json-out` / `--csv-out`: at least one required; canonical output
  byte-compatible with `LocTable::to_json()` / `to_csv()`.
- `--default-language`: overrides the input's default (default `en`).
- `--fallback BASE=TARGET[,TARGET...]`: repeatable; replaces the input
  fallback chain for that canonical base language, then the whole graph is
  re-validated (cycles, duplicates, declared language membership).
- `--on-conflict error|last-wins|first-wins`: duplicate key+language policy
  (default `error`).
- Validates keys, language tags, declared `languages` membership, fallback
  graph, and UTF-8 (lone surrogates rejected). Output is sorted deterministically.
- Exits 0 with `imported N record(s): E entries, L language(s), S null skipped,
  C conflict(s) resolved`; errors print `error: ...` to stderr and exit 1.
- The script is imported by `tests/text/test_loc_import.py` (30 tests) and its
  output for `tests/text/fixtures/extracted_sample.json` is byte-identical to
  the committed `sample.loc.json` / `sample.loc.csv`, which the C++ tests load
  and round-trip byte-for-byte.

Recommended language-tag mapping when exporting UE/Steam language names:
Steam's `supported_languages.txt` names (`english`, `french`, `german`,
`italian`, `japanese`, `koreana`, `polish`, `russian`, `schinese`, `spanish`,
`tchinese`, `thai`, `turkish`, `brazilian`, `latam`) and UE culture codes seen
in engine resources (`de`, `en`, `es-419`, `es`, `fr`, `it`, `ja`, `ko`, `pl`,
`pt-BR`, `ru`, `tr`, `zh-Hans`) should be converted by the extractor to
canonical BCP 47 tags, for example: `english->en`, `french->fr`,
`german->de`, `italian->it`, `japanese->ja`, `koreana->ko`, `polish->pl`,
`russian->ru`, `schinese->zh-Hans`, `spanish->es`, `tchinese->zh-Hant`,
`thai->th`, `turkish->tr`, `brazilian->pt-BR`, `latam->es-419`. The importer
does not alias tags (`jp_JP` stays `jp-JP`), so map before import. This mapping
is a clean-room convention, not derived from game text.

Import path once extracts exist: `e07` writes long-format JSON/CSV under
`analysis/text/` (or a cache path outside git); run `loc_import.py` to produce
committed canonical tables only if they are small derived manifests without
original game text (never commit original game dumps); runtime loads them
with `Localizer::load_json_file`/`load_csv_file` and validates with
`run_tests.py` plus the C++ test binary.

## Compiled runtime bundle (task x04)

e07's extracts (`analysis/text/extracted/localization_long.json` and canonical
`localization_dgloc.json` / `localization_wide.csv`) are now compiled into the
committed runtime dataset `data/localization/localization.json` (17 tables,
1,447 keys x 15 languages, explicit fallback chains, compact canonical JSON)
with metadata in `data/localization/index.json` and an asset fragment at
`analysis/localization/localization_fragment.json`. The C++ runtime loads it
unchanged with `Localizer::load_json_file` / `LocTable::load_json_file`.
Rebuild and verify with `python tools/assets/compile_localization.py` and
`python tools/assets/compile_localization.py --check`; tests live in
`tests/assets/test_compile_localization.py`. Full format, fallback-chain,
metrics and exclusion details: `docs/formats/localization_bundle.md`. Schema:
`schemas/localization/dg_loc_runtime.schema.json`. This does not change the
`dg-loc` v1 parser/runtime contract or `loc_import.py`; the compiled payload
adds the explicit fallback map to the same 1,447x15 entry data.

## Known limitations and next steps

- No real game string table has been imported yet because `a12`/`b13`/`e07`
  artifacts are not on `main`. Once they land, align their record schema with
  `loc_import.py` (or add an adapter under `tools/text/`) and verify counts
  and fallbacks against the catalog.
- Crafted `text` values can contain placeholder tokens that a translator did
  not intend; strict formatting reports them as missing arguments by design.
- JSON parser is a compact RFC 8259 parser (no comments/trailing commas; number
  output is not re-serialised except for schema validation). `metadata` is
  validated as JSON but dropped from canonical output.
- Line wrapping is a deterministic approximation (see limitations above);
  Line-breaking improvement (Thai dictionary break, fuller Unicode activation
  classes, bidi) can be layered onto `decode_clusters`/tokenization without
  changing the public API.
- Top-level CMake wiring is left to the integrator as described above; the
  standalone test build is the authoritative verification harness for now.
