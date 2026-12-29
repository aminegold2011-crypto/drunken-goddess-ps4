# Text / localization tools (tasks b13, e07, r05, x04 and runtime integration)

Clean-room inventory, extraction, verification, compilation and runtime import
of the shipped text/localization tables, language list, font assets and
Engine/plugin localization resources for Drunken Goddess Reflux. Everything is
derived only from the original Windows UE5 shipping build
(`C:\dgps4-cache\original`, never committed) and public tooling; no iOS-port
artifact is read or referenced.

## Layout

| Path | Purpose |
|---|---|
| `tools/text/localization_inventory.py` | Deterministic Python 3.10+ tool (b13) that parses the 17 `/Game/Bacchus/Text/DA_LocalizeTextData_*` packages, configs, `.locres`/`.locmeta` resources and PAK font index, runs the font probe, scans package references and writes `analysis/text/localization_map.json`. |
| `tools/text/extract_localization.py` | Deterministic Python 3.10+ tool (e07) that extracts all 17 game text tables (1,447 keys x 15 languages) into portable long/wide JSON+CSV and writes `aggregates.json`, `unicode_audit.json`, `fonts_audit.json`, `locres_comparison.json`, `reference_comparison.json` and `manifest.json` under `analysis/text/extracted/`. |
| `tools/text/verify_localization_extracts.py` | Standalone verifier for the committed `analysis/text/extracted/` artifacts. Needs no original files; optionally accepts `--original-root` to re-hash the manifest source files. |
| `tools/text/font_probe/` | Companion .NET 10 / CUE4Parse `1.2.2.202612` probe (`FontProbe.csproj`, `Program.cs`) that decodes 53 font packages (2 composite `UFont`, 24 simple `UFont` wrappers, 24 `FontFace`, 3 font materials) using a temporary `.usmap` generated from the shipping executable. Build output (`bin/`, `obj/`) is ignored and never committed. |
| `analysis/text/localization_map.json` | Committed derived map (schema `dgps4.localization_map/1`): identifiers, counts, language/font metadata, config evidence, static reference mappings, anomalies, validation and reproduction plan. No full localized text is stored. |
| `analysis/text/extracted/` | Committed e07 portable extracts and audits: `localization_long.json` / `localization_long.csv` (`loc_import.py` long format), `localization_dgloc.json` (`dg-loc` v1 JSON), `localization_wide.csv`, five audit/comparison JSONs and `manifest.json` (input/reference/output hashes). |
| `tools/text/loc_import.py` | Runtime importer (long JSON/CSV -> canonical `dg-loc` JSON / wide CSV); exercised by the extractor and tests. |
| `tools/text/loc_compile.py` | Canonical/long-format JSON or CSV -> compact runtime table (`dg-loc-compact` v1), placeholder audit, `r05-v1` / `--keys-file` subset selection and `dg.loc-manifest/1` manifest; `--verify` re-checks a compact table against its manifest (task r05). |
| `tools/text/loc_coverage.py` | Generates `dg.font-cmaps/1` range manifest from an `e07` `fonts_audit.json` + `data/ui/font_manifest.json`, and runs per-language/per-role font glyph coverage on a localization table, writing `dg.loc-coverage/1` (task r05). |
| `tools/assets/compile_localization.py` | Compiles the e07 extracts into the full 1,447-key x 15-language compact runtime bundle `data/localization/localization.json`, `data/localization/index.json` and `analysis/localization/localization_fragment.json` (task x04); `--check` verifies committed bytes. |
| `tools/text/run_tests.py` | Host test runner: C++ tests with g++/clang++ via CMake/CTest, Python unit tests, importer/compiler fixture parity, and real subset manifest + coverage reproducibility checks. |
| `data/text/localization_extract_subset.compact.json` | Committed 39-key x 15-language derived subset of the shipped localization tables (`dg-loc-compact`, 19,334 bytes; covers all 17 source DataAsset tables). |
| `data/text/localization_extract_subset.manifest.json` | `dg.loc-manifest/1` provenance, stats, placeholder audit and output digest for the subset (7,058 bytes). |
| `data/text/localization_extract_subset.coverage.json` | `dg.loc-coverage/1` font glyph coverage report for the subset (30 checks, 0 missing; 32,343 bytes). |
| `data/localization/localization.json` | Full compiled runtime localization dataset (1,447 keys x 15 languages, 1,489,004 bytes, sha256 `ce6fbc26...d854`) consumed by the r22 integration runtime. |
| `data/localization/index.json` | `dg.localization.index/1` build index for the full bundle (language menu order, fallback chains, per-table stats, placeholder audit). |
| `data/ui/font_cmap_ranges.json` | `dg.font-cmaps/1` cmap range data for the 17 UI manifest faces, derived from `e07` `fonts_audit.json` (249,590 bytes). |
| `tests/text/test_loc_compile.py` | Python tests for the compiler, coverage tool and committed derived data (12 tests). |
| `tests/assets/test_compile_localization.py` | Python tests for the x04 localization compiler and committed bundle (10 tests). |
| `tests/text/test_text.cpp` | C++ tests for `dg::text` including compact parsing, placeholder validation and the real extracted subset (17 suites, 2,106 checks). |
| `reports/tasks/b13.md`, `reports/tasks/e07.md`, `reports/tasks/r05.md`, `reports/tasks/x04.md` | Task reports: findings, verification and handoff. |

Documentation for the runtime formats, compiler, coverage checker and
provenance is in `docs/text/localization.md`; the compiled bundle format is
specified in `docs/formats/localization_bundle.md`.

## r05 runtime data reproduction

The committed subset and coverage artifacts are regenerated from the e07
extracts in `analysis/text/extracted/` with:

```powershell
python tools\text\loc_compile.py analysis\text\extracted\localization_dgloc.json `
  --profile r05-v1 --table-map analysis\text\localization_map.json `
  --compact-out data\text\localization_extract_subset.compact.json `
  --manifest-out data\text\localization_extract_subset.manifest.json
python tools\text\loc_coverage.py `
  --font-manifest data\ui\font_manifest.json `
  --fonts-audit analysis\text\extracted\fonts_audit.json `
  --generate-cmap data\ui\font_cmap_ranges.json
python tools\text\loc_coverage.py `
  --font-manifest data\ui\font_manifest.json `
  --cmap-manifest data\ui\font_cmap_ranges.json `
  --table data\text\localization_extract_subset.compact.json `
  --report-out data\text\localization_extract_subset.coverage.json
```

`python tools\text\run_tests.py` verifies these committed artifacts without
needing the external extracts: manifest digest/`--verify`, byte-identical
coverage report regeneration and Python/C++ byte parity for the fixtures.

## x04 full bundle reproduction

```powershell
python tools\assets\compile_localization.py --check
python tests\assets\test_compile_localization.py -v
```

## Requirements

- Python 3.10+ (standard library only) and the repository's existing
  `tools/ue5/event_scripts_inventory.py` and `tools/ue5/decompress_probe.py`
  helpers (imported read-only).
- An Oodle runtime DLL exporting `OodleLZ_Decompress`, passed via
  `--oodle-dll PATH` or `DG_OODLE_DLL` / `OO2CORE_DLL`. The DLL is not
  committed. Task b13 used the public OodleUE release `2026-06-04-1357`
  (`clang-cl-x64-release.zip`, `bin/oodle-data-shared.dll`, 998,400 bytes,
  SHA-256 `cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b`),
  extracted outside the repo to
  `C:\dgps4-cache\third_party\oodle\bin\oodle-data-shared.dll` (the script's
  default path).
- .NET 10 SDK and NuGet restore access for `CUE4Parse` `1.2.2.202612` to build
  and run `tools/text/font_probe` (or pass an existing probe JSON via
  `--font-probe-json`).
- Original cache populated with `python bin\ps4-fetch.py ensure`.

## Run

From the repository root (PowerShell):

```powershell
python tools\text\localization_inventory.py `
  --original-root C:\dgps4-cache\original `
  --oodle-dll C:\dgps4-cache\third_party\oodle\bin\oodle-data-shared.dll `
  --out analysis\text\localization_map.json
```

Optional arguments:

- `--paks DIR` — override `<game>/Content/Paks`.
- `--exe PATH` — shipping executable used for `.usmap` generation.
- `--font-probe-json PATH` — reuse a previously generated FontProbe JSON.
- `--font-probe-project DIR` — override `tools/text/font_probe`.

The probe can also be run standalone:

```powershell
dotnet run --project tools\text\font_probe -c Release -- `
  --paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks `
  --exe  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --out  C:\Users\RDP\AppData\Local\Temp\opencode\font_probe.json
```

## What the tool does

1. Opens the main IoStore container through `tools/ue5/event_scripts_inventory.py`
   and parses the 17 `DA_LocalizeTextData_*` assets (0x0501 payload with 15
   language columns and 0x0500 rows). It validates language count, global key
   uniqueness, per-row value counts, full payload consumption and zero trailing
   bytes.
2. Opens the `.pak` through `tools/ue5/decompress_probe.py`, verifies stored
   SHA-1 for extracted config/locres files, and parses `DefaultGame.ini`,
   `DefaultEngine.ini`, `BaseEngine.ini`, `BaseGame.ini`,
   `DefaultUINavSettings.ini` and the loose Steam
   `supported_languages.txt`.
3. Parses every Engine `.locres` (v3), plugin `.locres` (v1) and `.locmeta`
   (v2/v0) resource for counts, versions, compiled cultures and structural
   checks (no text stored).
4. Runs `tools/text/font_probe` (or reuses `--font-probe-json`) to decode font
   packages and records composite typeface routing, script ranges, wrapper ->
   `FontFace` links and PAK font file index (`.ufont`, `.ttf`, `.tps`).
5. Scans raw bytes of every `/Game/Bacchus/ .uasset/.umap` package in the main
   container with `[A-Za-z0-9_-]{4,}` tokens and matches exact whole tokens
   against all 1,447 keys and font asset names. This yields key -> referencer
   lists, namespace-to-screen hints, table-only counts and font usage refs.
6. Emits sorted, UTF-8/LF JSON with no timestamps or machine-specific paths.
   Table records keep at most 3 short English samples each; full localized
   values are intentionally excluded.

## Output highlights (shipped build)

- 17 tables, 15 languages, 1,447 unique keys, 21,705 non-empty values,
  863,185 total characters across all languages, 0 validation issues.
- 105 table-qualified namespaces; 1,215 keys have a non-audio static
  referencer, 11 only audio-token refs, 221 table-only keys.
- 3,672 `/Game/Bacchus/` packages scanned (887,832,514 bytes); 2,015 non-self
  key reference pairs (1,351 non-audio, 664 audio-token).
- 53 font packages = 2 composite fonts, 24 wrappers, 24 `FontFace` assets,
  3 materials; 50 PAK font files (32 `.ufont`, 15 `.ttf`, 3 `.tps`).
- 49 `.locres` (13 Engine + 36 plugin) and 4 `.locmeta` files.

## Clean import / reproduction notes

- Keep all full localized values and font binaries outside git. To build the
  runtime text matrix, export the same 0x0501/0x0500 payload from the original
  DataAssets into a local non-committed cache keyed by exact key id and
  language code.
- Map languages by code, never column index: DataAsset column order is
  `ja,en,zh-hans,zh-hant,ko,fr,de,pl,ru,pt-br,es,es-419,it,tr,th` while the
  menu/config order is `en,ja,zh-Hans,zh-Hant,ko,ru,fr,de,es-ES,es-419,it,pt-BR,pl,tr,th`.
  The `System` table uses mixed-case `zh-Hans`/`zh-Hant`/`pt-BR`.
- Preserve exact key spellings (e.g. `EVE_000_CHOISE_*`) and keep the 221
  table-only keys (Trophy 70, Bar_Souls 54, UI 38, Item 28, Help 14, DEMO 5,
  System 5, Event 3, FamRule 2, Trick 2).
- Provide licensed font substitutes (Oswald, Noto, MiSans, Shippori Antique,
  Jupiteroid, etc.) or stage fonts from the user's own original install; do
  not commit `.ufont`/`.ttf`/`.tps` or font binaries.
- Re-run the tool after any input/tool change and verify byte-identical output
  (two consecutive runs in b13 produced the same SHA-256) and
  `validation.ok == true`.

## Localization extraction and verification (task e07)

From the repository root (PowerShell), with the original cache extracted and
the Oodle DLL in the default cache path (or pass `--oodle-dll PATH`):

```powershell
python tools\text\extract_localization.py
python tools\text\verify_localization_extracts.py `
  --original-root C:\dgps4-cache\original
```

- Default output directory: `analysis/text/extracted/` (override with
  `--out-dir`; the extractor is deterministic, so reruns into a temporary
  directory produce byte-identical files).
- `verify_localization_extracts.py` works without original files (useful in
  CI). With `--original-root` it also re-hashes the four source files recorded
  in `manifest.json` (3 main container files + 1 loose `Roboto-Medium.ttf`).
- Extracted totals: 17 tables, 1,447 keys, 15 languages, 21,705 non-empty
  values, 863,185 characters, 105 table-qualified namespaces (101 unique raw
  namespaces), 3,023 unique non-control glyph codepoints, all values NFC and
  UTF-8 without BOM with LF-only line endings. Only U+000A is a control
  character (7,078 occurrences in 6,219 values).
- Placeholders/markup: literal `%` occurs in 225 values (225 occurrences; 0
  printf-style format specifiers), `{0}` occurs in 45 values across
  `SYS_05BTN_MNU_051`, `SYS_05BTN_TURN_000` and `SYS_05BTN_TURN_010` (all 15
  languages), and no HTML/XML-style tags occur.
- Trailing whitespace occurs in 4 Japanese values (3 end with LF, 1 ends with
  a space); values are preserved verbatim.
- Fonts: 48 font files (47 PAK: 32 `.ufont`, 15 `.ttf`; 1 loose `.ttf`), all
  cmaps parsed (302,905 codepoints), 0 mismatches against e02
  `font_inventory.json`. Composite `Font_Heading` and `Font_Main` routing has 0
  unresolved languages/glyphs across the 15 languages; fallback faces are
  required for 240 (Heading) and 244 (Main) routed glyph requirements.
- Locres: 49 `.locres` (13 Engine v3, 36 plugin v1) and 4 `.locmeta`,
  863,621 entries, 13 cultures; `th` and `zh-Hant` lack `.locres` resources; 0
  key/namespace overlap with the game tables. No `.locres` values are committed
  (counts/encoding/hashes only).
- No original binaries, `.locres`/`.locmeta`, font binaries, Oodle DLL or
  Oodle runtime are committed; all generated files are below 5 MiB and
  manifest-listed.

## Limitations

- Static literal-token matching cannot see dynamically constructed keys;
  table-only keys may still be referenced at runtime.
- The scan covers only `/Game/Bacchus/` packages in the main IoStore container;
  `/UINavigation`, `/Engine`, `_Fab` and PAK binaries are excluded, so
  Jupiteroid font usage refs are 0 only within the scanned scope.
- `FontFace .ufont` glyph payloads are not parsed; only package metadata,
  `SourceFilename` basenames, PAK sizes and header hashes are recorded.
- Engine/plugin `.locres` files are engine/plugin boilerplate strings, not game
  narrative; `th` and `zh-Hant` have no Engine `.locres` resource.
- The composite font `fonts_audit.json` "routed" coverage is an explicit
  routing model derived from decoded composite fields/cmaps, not an execution
  of UE5's font cache; no font binaries are shipped for runtime rendering.
- `extract_localization.py` fails loudly if the shipped-build counts change;
  update its `EXPECTED_*` constants only after re-verifying reference checks.
- `th` has only one `.locres` (`OnlineSubsystem` plugin) and `zh-Hant` has
  none; runtime UI must supply its own localized font fallback and should not
  expect Engine `.locres` strings in those languages.
