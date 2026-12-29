# Gameplay data tools

## e08 — DataAsset / DataTable extraction to portable JSON

- `GameplayExtractor/` — .NET 10 console app (`net10.0`, `CUE4Parse`
  `1.2.2.202612`) that scans all 3,651 `/Game/Bacchus` `.uasset` packages in
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`, generates
  or reuses a `.usmap` mapping from the original shipping exe, canonicalizes
  typed properties/DataTable rows/event scripts/audio/UI metadata and writes
  `analysis/gameplay/extracted/` (required with `--clean`).
- `run_extract.ps1` — one-shot build + clean extract + validate wrapper.
  Parameters: `-OriginalDir`, `-OutDir` (default
  `analysis/gameplay/extracted`), `-UsmapPath` (optional; generated in
  `%TEMP%` when omitted), `-SkipValidate`.
- `validate_extracted.py` — Python 3 standard-library validator for
  `analysis/gameplay/extracted/` (11,778 checks: manifest hashes and sizes,
  category/record counts, compact-JSON/bytes limits, canonical shapes, local
  and external reference resolution, localization completeness and order,
  known gameplay values, script/audio/UI invariants, undecodable report and
  inventory). Exit code 0 on success.

Full documentation of the extracted files, schemas, counts, canonicalization
rules and undecodable report is in `analysis/gameplay/README.md`.

```powershell
# Build + regenerate analysis\gameplay\extracted\ + validate
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\run_extract.ps1

# Validate an existing output directory only
python tools\gameplay\validate_extracted.py --root analysis\gameplay\extracted
```

Requirements: .NET 10 SDK (verified with 11.0.101 targeting `net10.0`),
network/NuGet restore for `CUE4Parse 1.2.2.202612`, original cache fetched with
`python bin\ps4-fetch.py ensure`, and Python 3.10+. The generated `.usmap` and
original game files stay outside the repo. A benign `MSB3246` warning is
emitted for a native DLL bundled in CUE4Parse; the build has 0 errors.

## b02 — `data_asset_census.py`

Standalone, deterministic Python 3 census of every DataAsset / DataTable-like
package under `/Game/Bacchus`, reading the shipped UE 5.8 IoStore containers
directly (no original files are copied into the repo).

What it does:

- Parses the `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas` directory index and
  `global.utoc/.ucas` (ZenPackage name/import/export tables, `ScriptObjects`).
- Selects the **primary top-level export** (`Outer == null`; exact asset
  basename, then basename prefix, then first non-`Default__`, then first) and
  resolves its cooked class via package import public-export hashes.
- Emits two inventory tiers:
  - `gameplay_data` (257): DataAsset classes, `LocalizeTextData`, `DataTable`,
    `BCS_AbilitySet`, `BCS_InputConfig`, `BCS_ChobiAssetTable`, `ChooserTable`.
  - `other_dataasset_derived` (149): remaining `/Game/Bacchus` assets whose
    class is DataAsset-derived (`CBS_ScriptAsset`, `InputAction`,
    `InputMappingContext`, `BCS_PostProcessDarkBlendable`,
    `SIB_SteamInputActionMappings`, `TargetingPreset`).
- Records `asset_path`, Content-relative `file`, resolved class + evidence,
  package flags, local name count, export count, top-level export selection
  rule, public export hash.
- Inspects five representative assets (imports, exports, unversioned-property
  header fragments, readable strings).
- With `--probe-json <asset_probe.json>` it cross-checks all classes against
  task a07's CUE4Parse probe and attaches serialized property-name lists
  (`cue4parse_property_names`) to the 401 DataAsset-derived entries.
- With `--typed-reps <reps.json>` it embeds CUE4Parse typed property values
  and DataTable rows produced by `tools/ue5/data_asset_dump` into the
  representative assets (`typed_inspection`).
- Emits `extraction_plan` for decoding the whole inventory.

### Requirements

- Python 3.10+ (standard library only).
- An Oodle runtime DLL compatible with the shipped containers, passed with
  `--oodle-dll` or `DG_OODLE_DLL` (not committed). Task b02 used the public
  OodleUE release `2026-06-04-1357` (`bin/oodle-data-shared.dll`).
- Original cache extracted with `python bin\ps4-fetch.py ensure`.

### Run

```powershell
python tools\gameplay\data_asset_census.py `
  --oodle-dll "C:\Users\RDP\AppData\Local\Temp\opencode\oodle\bin\oodle-data-shared.dll" `
  --probe-json "C:\Users\RDP\AppData\Local\Temp\opencode\a07\analysis\gameplay\asset_probe.json" `
  --typed-reps "C:\Users\RDP\AppData\Local\Temp\opencode\data_asset_reps.json" `
  --out analysis\gameplay\data_assets.json
```

`--probe-json` and `--typed-reps` are optional for a standalone class census;
the committed `analysis/gameplay/data_assets.json` was generated with both.

### Output

Schema `dgps4-gameplay-data-assets-v1`, deterministic JSON. Key fields:
`source`, `summary`, `inventory` (406 rows under /Game/Bacchus),
`excluded_prefix_lookalikes`, `representatives` (5 with `typed_inspection`),
`cross_check_with_a07`, `typed_inspection_provenance`, `extraction_plan`,
`directory_index_sha256` + `directory_index_sorted_paths` (5,365 indexed
files; note `/Bacchus` total 4,778 includes 1,106 `.ubulk`, 21 `.umap`,
3,651 `.uasset`).

## Companion typed dump

`tools/ue5/data_asset_dump/` (CUE4Parse 1.2.2.202612, .NET 10) decodes typed
properties and DataTable rows for any `inventory[].file` list using a `.usmap`
generated from the shipping executable. See its README.

## Limitations

- `FText` values are `StringTableEntry` references; join keys against the 17
  `LocalizeTextData` assets for localized text.
- Nested unversioned structs arrive as `FScriptStruct.StructType`
  (`FStructFallback`) and must be unwrapped.
- The `.usmap` mapping and Oodle DLL are not committed; both are external
  runtime prerequisites (mapping is regenerated from the exact exe).
