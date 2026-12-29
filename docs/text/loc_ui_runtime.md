# Localization + font atlas runtime integration (task r22)

Status: implemented and verified on the Windows host with MinGW GCC 14.2.0,
CMake 3.31.6 and Ninja 1.13.2. The integration is dependency-free C++17
(`namespace dg::loc_ui`) layered on the d10/r05 `dg::text` runtime and the
d05 `dg::ui` font stack API. It joins the committed x04 localization dataset,
the x03 font catalog/cmap manifests and the x13 baked atlas manifest. No
original game binaries, sfnt fonts, `.r8` atlas pages or raw dumps are
committed or required for loading and auditing.

## Layout and build targets

```text
src/loc_ui/font_atlas_reader.{h,cpp}  streaming dg.font-atlas/1 reader (92k glyphs)
src/loc_ui/font_catalog.{h,cpp}       dg.font-manifest/1 + dg.font-cmaps/1 catalog
src/loc_ui/loc_ui_runtime.{h,cpp}     LocUiRuntime: languages, lookups, stacks, glyph plans, audits
src/loc_ui/loc_ui_boot.{h,cpp}        optional g06 BootFlow bridge
src/loc_ui/loc_ui_report.{h,cpp}      deterministic JSON integration report builder
src/loc_ui/audit_main.cpp             loc_ui_audit CLI
tests/loc_ui/test_loc_ui.cpp          host integration tests (8,456 checks)
analysis/text/loc_ui_integration_report.json  committed generated report
```

CMake targets (`src/loc_ui/CMakeLists.txt`, wired from the root `CMakeLists.txt`
after `src/ui`; tests wired after `tests/text` under `DG_BUILD_TESTS`):

- `dg_loc_ui` (alias `dg::loc_ui`): links `dg_text` and `dg_ui`. Public include
  directories are the repo root and `src/` so headers use `loc_ui/...`,
  `src/text/...` and `ui/font_stack.h`.
- `dg_loc_ui_boot` (alias `dg::loc_ui::boot`): links `dg_loc_ui` and
  `dg_boot_sequence`. Only defined when the `dg_boot_sequence` target exists.
- `dg_loc_ui_report` (alias `dg::loc_ui::report`): links `dg_loc_ui_boot`.
- `loc_ui_audit`: executable linked against `dg_loc_ui_report`.
- `test_loc_ui` (test name `loc_ui_runtime`) and test `loc_ui_audit_check`
  (`loc_ui_audit --repo <root> --check`).

The core `dg_loc_ui` target has no dependency on gameplay/boot code, save code
or a window/render backend.

## Inputs

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `data/localization/index.json` | 24,281 | `476c8019b6c2a829aa356bd92c0f67384065e02f8995a79a1e72c1f01765a3eb` |
| `data/localization/localization.json` | 1,489,004 | `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854` |
| `data/ui/font_manifest.json` | 57,142 | `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6` |
| `data/ui/font_cmap_ranges.json` | 249,590 | `696b0a15ea2269ff86bc3b3f09d2df09b9ebf01415e4d296f0690d9b8bb030e5` |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| `analysis/fonts/font_atlas_coverage.json` | 51,827 | `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa` |

`RuntimeOptions` overrides each path (relative paths resolve against
`repo_root`). Loading validates the index schema/aggregates, cross-checks the
table artifact byte size, fallback map, lookup chains, native language labels,
coverage block, the x13 coverage report summary/checks and every `(role,
language)` stack. Dataset facts observed at load:

- 17 localization tables / 1,447 keys / 15 languages = 21,705 values,
  863,185 characters, 7,078 newline occurrences in 6,219 values, 0 empty
  values, 3,023 unique printable glyph codepoints, 3 keys / 45 values with
  placeholders (`{0}`).
- Font catalog: 15 languages, 5 roles, 17 faces, 183,865 declared cmap
  codepoints. Atlas: 15 baked faces, 2 unbaked faces, 145 size records, 92,157
  glyph records (92,011 non-empty), 11,595 kerning pairs, 47 pages (4,096,679
  manifest bytes; page bitmaps are not committed).
- x13 coverage cross-check: 30 roles checked, 16,064 / 16,064 required
  resolutions, 0 baked glyph misses, 0 single-role baked misses, 0 unexplained
  misses.

## Language mapping

The canonical runtime UI language id is `ui_languages[].id` from
`data/localization/index.json` in `order` 0..14. `supported_language_culture`
is the g06 boot / save culture tag; `table_code` is the localization table
column (the `language_aliases` map turns `es-ES` into `es`). Font manifest ids
match `supported_language_culture`; the runtime joins them by `order`,
validates table-code/culture agreement, and keeps the runtime UI id in
`FontStackPlan::language_id`.

| Order | UI id | Table code | Font id / boot code / save culture | Save tag | Stack key | Label key (bare) | Label |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 0 | `en` | `en` | `en` | `en` | `en` | `SYS_05BTN_LNG_000` | English |
| 1 | `ja` | `ja` | `ja` | `ja` | `ja` | `SYS_05BTN_LNG_010` | 日本語 |
| 2 | `zh-Hans` | `zh-Hans` | `zh-Hans` | `zh-hans` | `zh-Hans` | `SYS_05BTN_LNG_020` | 简体中文 |
| 3 | `zh-Hant` | `zh-Hant` | `zh-Hant` | `zh-hant` | `zh-Hant` | `SYS_05BTN_LNG_030` | 繁體中文 |
| 4 | `ko` | `ko` | `ko` | `ko` | `default` | `SYS_05BTN_LNG_040` | 한국어 |
| 5 | `ru` | `ru` | `ru` | `ru` | `default` | `SYS_05BTN_LNG_050` | Русский |
| 6 | `fr` | `fr` | `fr` | `fr` | `default` | `SYS_05BTN_LNG_060` | Français |
| 7 | `de` | `de` | `de` | `de` | `default` | `SYS_05BTN_LNG_070` | Deutsch |
| 8 | `es` | `es` | `es-ES` | `es-es` | `default` | `SYS_05BTN_LNG_080` | Español (España) |
| 9 | `es-419` | `es-419` | `es-419` | `es-419` | `default` | `SYS_05BTN_LNG_090` | Español (Latinoamérica) |
| 10 | `it` | `it` | `it` | `it` | `default` | `SYS_05BTN_LNG_100` | Italiano |
| 11 | `pt-BR` | `pt-BR` | `pt-BR` | `pt-br` | `default` | `SYS_05BTN_LNG_110` | Português (Brasil) |
| 12 | `pl` | `pl` | `pl` | `pl` | `default` | `SYS_05BTN_LNG_120` | Polski |
| 13 | `tr` | `tr` | `tr` | `tr` | `default` | `SYS_05BTN_LNG_130` | Türkçe |
| 14 | `th` | `th` | `th` | `th` | `default` | `SYS_05BTN_LNG_140` | ไทย |

Label keys are stored qualified as `SYS_05BTN_LNG.<bare>` in the table. Boot
metadata uses the bare suffix (`SYS_05BTN_LNG_000..140` in steps of 10). The
native label string is identical in every language column, so the language
menu shows native names regardless of the selected UI language.

`LocUiRuntime::resolve_language_id` accepts the canonical UI id, supported
culture (`es-ES` -> `es`), font manifest id, table code and normalized
aliases case-insensitively; unknown input returns `""`. `to_save_language`
returns the lowercased supported culture (`es` -> `es-es`, `zh-Hans` ->
`zh-hans`, `pt-BR` -> `pt-br`), and `from_save_language` maps it back.
`dg::save::canonical_culture_name(tag)` recovers the canonical culture for all
15 tags (verified against `dg::save::supported_culture_names()`).

## Lookups, fallback chains and diagnostics

`LocUiRuntime` wraps `dg::text::Localizer` loaded from the compiled table and
uses the index `fallback.map` (14 entries; `en` is implicit) and
`fallback.lookup_chains` (15 chains). The localizer's runtime chains are
cross-checked against the index at load.

| Requested | Chain |
| --- | --- |
| `en` | `en` |
| `ja`, `ko`, `ru`, `fr`, `de`, `es`, `it`, `pl`, `tr`, `th` | self, `en` |
| `es-419` | `es-419`, `es`, `en` |
| `pt-BR` | `pt-BR`, `en`, `pt` |
| `zh-Hans`, `zh-Hant` | self, `en`, `zh` |

Behaviour:

- `select_language(tag)` resolves aliases/cultures. On success it updates the
  selected id and table code and records a `language_selected` event
  (`ok=true`). Unknown input records `language_fallback` (`ok=false`); when
  `options.fallback_on_unsupported_language` is true (default) it selects `en`,
  otherwise it keeps the previous selection. It returns `false` either way.
- `lookup`/`lookup_in` and `format`/`format_in` accept a UI id, culture alias,
  table code or save tag. An unknown language records `language_fallback` and
  resolves with the default `en` table.
- Missing keys follow `options.missing_policy` (default `ReturnKey`, returning
  the requested key) and, when `record_missing_keys` is enabled, are added to
  `missing_keys()`. A `missing_key` event (`ok=false`) is recorded.
- Bare keys such as `SYS_STARTUP_000` resolve through the localizer alias map to
  `SYS_STARTUP.SYS_STARTUP_000` when `resolve_bare_keys` is true; a
  `bare_key_resolved` event (`ok=true`) records the mapping. Clean successful
  lookups record nothing.
- `format*` uses `dg::text::format` with strict options by default. A found key
  whose formatting fails yields `format_ok=false`, non-empty `errors` and a
  `format_error` event (`ok=false`) carrying the errors. Missing keys do not
  emit `format_error`.
- `load_patch_json` applies a `dg-loc` patch table with
  `DuplicatePolicy::Overwrite`. On success it records `patch_loaded`
  (`ok=true`); on parse/schema failure it returns `false`, fills `error`, emits
  no diagnostic and leaves the localizer unchanged. A patch with only an
  English value resolves via fallback at index 1 for `ja`/`pt-BR`/`zh-*` and
  index 2 for `es-419`.
- `language_menu()` resolves all 15 label keys in the selected language; every
  entry is found at fallback index 0 with `label == ui_label`.
- `audit_placeholders()` runs `dg::text::audit_placeholders` over the whole
  table: 1,447 keys, 21,705 values, 3 keys with placeholders, 45 occurrences,
  0 syntax errors, 0 mismatches, 0 issues. `audit_format_samples()` formats
  every value containing placeholders: 21,705 checked, 45 with placeholders,
  45 formatted OK, 0 failures. The first placeholder key
  (`SYS_05BTN_MNU.SYS_05BTN_MNU_051`) formats with positional `["42"]` in all
  15 languages and rejects empty args in strict mode.

Diagnostic kinds (`diagnostic_kind_name`): `language_selected`,
`language_fallback`, `bare_key_resolved`, `missing_key`, `format_error`,
`patch_loaded`.

## Font stack selection

`FontCatalog` parses `dg.font-manifest/1` and `dg.font-cmaps/1` without any
sfnt binaries. Roles are `main`, `heading` (composite) and `accent`, `prompt`,
`emphasis` (single-face). A stack plan returns the ordered face entries with
origin/load/residency and whether each face is baked in the atlas manifest.

- Composite roles look up `stacks[role][language.stack_key]`. Stack keys:
  `en`, `ja`, `zh-Hans`, `zh-Hant` are dedicated; the other 11 languages
  (including `es`, `es-419`, `pt-BR`, `th`) use `default`.
- Single-face roles yield one entry: `accent` -> `amarante_regular`, `prompt` ->
  `promptfont`, `emphasis` -> `mi_sans_demibold`.
- Main stacks place `oswald_medium` first; dedicated positions:
  `ja` adds `shippori_antique_b1_regular` second, `zh-Hans` adds
  `mi_sans_demibold` second, `zh-Hant` adds `mi_sans_tc_demibold` second.
  Heading stacks start with `noto_serif_black` for `en`/`default`; dedicated
  script faces are `noto_serif_jp_black` (ja), `noto_serif_sc_black` (zh-Hans),
  `noto_serif_tc_black` (zh-Hant), `noto_serif_kr_black` (ko) and
  `noto_serif_thai_black` (th), all present in the `default`/`en` stack order.
  (Heading `ja`/`zh-Hans`/`zh-Hant` still list `noto_serif_black` first and
  their dedicated face second, matching `font_manifest.json`.)
- Unbaked faces: `noto_emoji` and `noto_serif_tibetan`, both with atlas reason
  `no_required_codepoints`. They remain in stack plans (`baked=false`) but are
  skipped during glyph planning and never count as glyph sources.
- `all_stack_plans()` yields 5 roles x 15 languages = 75 plans (285 entries:
  255 baked, 30 unbaked, 0 unknown).

Tier snapping: requested sizes are in quarter-pixels (`size_q4`).
`AtlasManifest::snap_to_tier` picks the nearest baked tier, preferring the
smaller tier on an exact tie.

- `main`: `[48, 56, 64, 72, 80, 88, 96, 112, 128, 144, 160, 192, 272]`
- `heading`: `[64, 96, 112, 128, 160, 192]`
- `accent` (`amarante_regular`): `[132, 136, 162, 168, 192, 270, 300, 330, 450]`
- `prompt` (`promptfont`): `[112, 120]`
- `emphasis` (`mi_sans_demibold`): `[64, 72, 112]`

## Glyph planning policy

`plan_text(role, language, size_q4, utf8)` and
`plan_key(role, language, key, size_q4)` resolve the stack at the snapped
tier and walk the UTF-8 codepoints in order. `plan_key` performs the lookup
in the language (recording `key_found`, `resolved_language`,
`fallback_index`) and plans the returned text; a missing key plans the key
itself with `key_found=false`.

For each codepoint:

1. `\n`, `\r`, `\t` -> `control` with reason `layout_control` (no glyph, no
   failure).
2. Malformed UTF-8 -> `failure` with reason `invalid_utf8` and codepoint
   U+FFFD (decoded with `dg::text::decode_utf8` resync rules).
3. Walk usable (baked) stack faces in manifest order. The first face with a
   baked glyph at the snapped tier -> `direct` (reason empty,
   `render_codepoint` = requested codepoint).
4. Otherwise choose a fallback face: the first baked stack face whose declared
   cmap ranges contain the codepoint (reason `cp_not_baked_in_stack`), else the
   first baked stack face (reason `cp_not_in_stack_cmap`).
5. If the chosen face has a replacement codepoint and that replacement is
   baked at the tier -> `replacement` (draws the replacement glyph;
   `render_codepoint` = replacement). Otherwise -> `missing_box` with
   `render_codepoint=0` and reason `replacement_not_baked` (or the codepoint
   reason when no replacement is declared).
6. If no baked face exists at the snapped tier -> `failure` with reason
   `no_baked_face_at_size`.

Replacement codepoints: 63 (`?`) for all baked faces except
`noto_serif_black` and `shippori_antique_b1_regular` (65,533, U+FFFD).
`mi_sans_thai_demibold` declares no replacement codepoint, so fallback on that
face yields an explicit missing box.

Observed explicit fallback examples (all covered by tests and the report):

| Role / language | Requested | Result | Face | Reason |
| --- | --- | --- | --- | --- |
| main / en, 96 | U+0E3F (THAI BAHT) | missing_box, render 0 | `mi_sans_thai_demibold` | `cp_not_baked_in_stack` |
| heading / en, 128 | U+2190 (LEFT ARROW) | replacement, render 63 | `noto_serif_kr_black` | `cp_not_baked_in_stack` |
| main / en, 96 | U+1F600 (GRINNING FACE) | replacement, render 63 | `oswald_medium` | `cp_not_in_stack_cmap` |
| heading / en, 128 | U+10FFFF | replacement, render 65533 | `noto_serif_black` | `cp_not_in_stack_cmap` |
| heading / en, 128 | U+0E3F | replacement, render 63 | `noto_serif_thai_black` | `cp_not_baked_in_stack` |
| main / en, 96 | `"\xFF"` malformed | failure | (none) | `invalid_utf8` |

Whole-dataset audit (`audit_glyphs(96, 128)`): 21,705 key plans per role
(43,410 total), 863,185 codepoints per role, **1,712,214 direct, 0
replacement, 0 missing_box, 14,156 control, 0 failure**, 0 keys with missing
glyphs, 0 missing lookups, 0 fallback lookups; 3,023 distinct printable
codepoints. Single-face role audits at requested/snapped sizes (192/192,
112/112, 112/112) cover every baked glyph in each face: accent 95, prompt
1,339, emphasis 1,428, all direct.

Per-language sample audits (`audit_samples`) check 8 keys per language
(120 sample rows total: own language label, a long battle-phase string, a
trophy text, the bare boot notice `SYS_STARTUP_000`, the placeholder key,
two turn strings and an attention string) plus each language's smoke text in
`main`/`heading`. All 15 languages are found at fallback index 0 and plan with
direct glyphs only.

Optional d05 bridge: `build_ui_font_stack(role, language, resolver)` builds a
`dg::ui::FontStack` in manifest order from sfnt files supplied by the caller's
resolver. Unbaked faces and empty resolver paths are skipped; unreadable files
are recorded in `failed_faces`/`errors`. No font binaries ship with the repo,
so the default tests exercise skip/failure paths only.

## Boot bridge (g06)

`loc_ui_boot.h` (target `dg_loc_ui_boot`) adds an optional layer over
`dg::gameplay::boot`:

- `boot_language_bindings(runtime)` / `boot_languages_match(runtime)` join the
  15 g06 `supported_languages()` rows (codes and bare display keys
  `SYS_05BTN_LNG_000..140`) with the localization labels. All 15 match, every
  label resolves at fallback index 0, and codes equal
  `supported_language_culture`.
- `resolve_boot_notice(runtime, key="SYS_STARTUP_000", language="")` resolves
  any localized text key for the boot bridge (default key resolves via bare
  alias to `SYS_STARTUP.SYS_STARTUP_000`; default language is the selected
  one). English text is `Pact sealed.`; all 15 languages resolve at fallback
  index 0. The b18 `BootConfig` WB_Boot binding uses `notice_heading_key`
  (`SYS_ATTENTION_010`) and `notice_body_key` (`SYS_ATTENTION_020`), which
  `configure_boot_runtime` resolves separately and joins with a blank line.
- `apply_boot_language(runtime, code)` accepts g06/save/font codes and
  canonical ids (`es-ES` -> `es`, `zh-hans` -> `zh-Hans`); unknown codes
  return false without changing selection or diagnostics.
  `make_boot_callbacks(runtime)` wires `BootCallbacks::apply_language` to it.
- `set_boot_saved_language` / `boot_saved_language_ui_id` persist and restore
  the g06 culture tag on `BootSystemData` (e.g. `es` -> `es-ES`).
- `configure_boot_runtime(runtime, options, config)` requires a loaded runtime
  whose languages match g06, validates `config` when supplied, selects the
  initial language from `options.system_language_code`, else
  `config.default_language`, else the runtime default, and fills
  `options.notice_text` from the resolved b18 WB_Boot notice keys for that
  language (`config.notice_heading_key` / `config.notice_body_key`, defaults
  `SYS_ATTENTION_010` / `SYS_ATTENTION_020`, joined by a blank line; the
  heading and body lookups are also exposed as `heading_notice` /
  `body_notice`). Null options, unloaded runtime, invalid config or a missing
  notice key return `ok=false` with `error`.

`tests/loc_ui/test_loc_ui.cpp` drives `BootFlow` with fast synthetic timings:
first-run reaches `LanguageSelect` (phase tick 15) with `es-ES` seeded and the
localized notice, confirm applies `es-ES` -> runtime `es`, persists `es-ES`
and reaches `Title`; a saved-language run (`fr`) skips the picker, reaches
`Title` in 3 steps and keeps the notice localized.

## Audit CLI and report

```text
loc_ui_audit [--repo DIR] [--out FILE] [--check] [--atlas-pages DIR]
```

- `--repo DIR`: repository root (default `.`).
- `--out FILE`: write the deterministic LF JSON report to `FILE` (relative to
  the current directory). Without `--out` the JSON is written to stdout.
- `--check`: compare `FILE` (or `analysis/text/loc_ui_integration_report.json`
  under `--repo`) byte-for-byte with a freshly generated report and require all
  internal checks to pass; prints `check ok` on success.
- `--atlas-pages DIR`: optionally probe `font_atlas_NNN.r8` page files; absent
  pages are reported as `present=0` and do not fail the audit.
- Exit codes: 0 success, 1 generation/check failure, 2 usage error.

`build_integration_report` is pure (no filesystem writes) and emits schema
`dg.loc-ui-integration-report/1` with top-level keys `schema`, `generator`,
`summary`, `inputs`, `localization`, `languages`, `fallback`, `placeholders`,
`font_stacks`, `glyph_coverage`, `single_role_audits`, `samples`, `boot`,
`diagnostics`. `summary.checks` holds nine booleans:
`localization_integrity`, `coverage_report_crosscheck`,
`font_catalog_binding`, `glyph_coverage`, `single_role_glyphs`,
`language_samples`, `placeholders_and_format`, `boot_bridge`,
`diagnostics_and_fallback`; `summary.failed_checks` is empty and
`summary.all_ok` is true.

The diagnostics section runs one scenario per event kind (language switch to
`es-ES`, bare key in `de`, missing key in `fr`, unsupported language `xx-YY`,
valid patch `R22.FALLBACK_PROBE` with `en` only, invalid patch rejected,
fallback lookups in `ja`/`es-419`, strict format error on the placeholder key)
and records `events_total=6` with each of the six kinds exactly once.

Committed report:
`analysis/text/loc_ui_integration_report.json`, 233,366 bytes, SHA-256
`383c68dd221ef0ca8534d0e1ceaff56378fe9bb27ef9043524d9440e68bc8b26`,
LF only, deterministic across repeated runs (verified by `--check` and by
generating twice to separate files).

## Verification

```powershell
cmake -S . -B build/r22
cmake --build build/r22 --target loc_ui_audit test_loc_ui
.\build\r22\bin\loc_ui_audit.exe --repo . --out analysis/text/loc_ui_integration_report.json
.\build\r22\bin\loc_ui_audit.exe --repo . --check
.\build\r22\bin\test_loc_ui.exe
ctest --test-dir build/r22 -R "loc_ui" --output-on-failure
```

Observed on the Windows host:

- `test_loc_ui.exe`: 11 test groups, **8,456 checks, 0 failures** (dataset
  integrity, runtime option variants, language resolution/switching, language
  menu, lookups/fallbacks/patches, placeholders/format, font stacks, glyph
  planning, glyph audits/samples, boot bridge, report builder).
- `ctest -R loc_ui`: 2/2 passed (`loc_ui_runtime` 12.00 s,
  `loc_ui_audit_check` 2.50 s).
- `loc_ui_audit --repo . --check`: `check ok` (233,366 bytes); two fresh
  generations to separate files matched the committed report hash exactly.

## Known gaps and follow-ups

- **Atlas page bitmaps are not present locally.** The 47 `.r8` pages belong in
  `C:\dgps4-cache\analysis\fonts\atlas` per x13 and are never committed. The
  runtime validates the manifest and plans glyphs from manifest metrics; it
  does not upload, sample or verify page pixel data. `--atlas-pages DIR` can
  probe page presence once a cache is available.
- **No sfnt binaries are committed.** The d05 `FontStack` bridge needs a host
  resolver to supply font files; without them faces are skipped/failed. Actual
  PS4 GNM text rendering and texture upload are outside this task and remain
  with d05/PS4 integration.
- **Two faces are unbaked:** `noto_emoji` and `noto_serif_tibetan`
  (`no_required_codepoints` in the x13 atlas). Emoji/Tibetan codepoints in
  these stacks therefore produce explicit replacement or missing-box outcomes
  (for example U+1F600 in `main/en` -> replacement `?` in `oswald_medium`).
  Re-baking those faces with x13 would be required for real emoji/Tibetan
  glyphs.
- **`mi_sans_thai_demibold` has no replacement codepoint**, so fallback
  codepoints routed to it become missing boxes (U+0E3F in `main/en`). This is
  intentional explicit reporting, not a direct glyph.
- **Single-face roles** (`accent`, `prompt`, `emphasis`) cover their own baked
  cmap glyphs (95 / 1,339 / 1,428 direct at snapped tiers); text outside those
  cmaps is reported as replacement or missing box rather than silently drawn.
- **Language menu labels are native names stored in every column**, not
  translated names; this matches the compiled dataset and boot metadata.
- **Placeholder validation covers the `{0}` positional token** present in the
  dataset (3 keys / 45 values); named placeholders or plural rules are not
  exercised because the dataset contains none.
