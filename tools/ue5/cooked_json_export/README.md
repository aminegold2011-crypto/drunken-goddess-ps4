# Cooked asset JSON export (task a14)

Reproducible bulk exporter for **every indexed `/Game/Bacchus` cooked package** in the shipped Drunken Goddess Reflux UE 5.8 build. It mounts the IoStore + Pak containers once, generates the `.usmap` mapping once per run, and writes one typed JSON document per package (`.uasset` + `.umap`) to an external output root plus a deterministic aggregate manifest committed in the repository.

Built on the verified task a07 CUE4Parse probe approach and the task b02 DataAsset/DataTable dump rules.

## Requirements

- Windows + .NET SDK 10 or newer (verified with SDK 11.0.101, target `net10.0`).
- NuGet package `CUE4Parse` `1.2.2.202612` (restored automatically on first build/run; `CUE4Parse-Natives.dll` ships in that package).
- Original game cache populated by `python bin\ps4-fetch.py ensure` at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` (the shipping executable is needed to generate mappings).
- No raw game files, `.usmap` binaries, Oodle DLLs or generated per-package JSON are committed.

## Run

From the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ue5\cooked_json_export\run.ps1
```

Defaults:

- `-Paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`
- `-OutRoot C:\dgps4-cache\extracted\cooked_json` (external cache, never inside the repo)
- `-Manifest <repo>\analysis\gameplay\cooked_export_manifest.json`
- `-Game GAME_UE5_8`, `-Jobs 0` (the exporter uses `min(4, CPU count)`, i.e. 4 on the fleet hosts)
- `-Exe` auto-derived as `<game root>\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`

Useful options:

```powershell
# Smoke test a single asset into temporary output/manifest
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ue5\cooked_json_export\run.ps1 `
  -OutRoot "$env:TEMP\a14_smoke\json" -Manifest "$env:TEMP\a14_smoke\manifest.json" `
  -Filter "DA_MainGameRule" -Jobs 2

# Explicit paths / pre-generated mapping
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ue5\cooked_json_export\run.ps1 `
  -Paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  -OutRoot "C:\dgps4-cache\extracted\cooked_json" `
  -Manifest "analysis\gameplay\cooked_export_manifest.json" `
  -Mappings "C:\path\to\mappings.usmap" -Exe "C:\path\to\Shipping.exe" -Game "GAME_UE5_8" -Jobs 4
```

Direct invocation (same arguments as `run.ps1`):

```powershell
dotnet run --project tools\ue5\cooked_json_export -c Release -- `
  --paks <PaksDir> --out-root <Dir> --manifest <json> `
  [--exe <Shipping.exe>] [--mappings <file.usmap>] [--game GAME_UE5_8] `
  [--root /Game/Bacchus] [--extensions .uasset,.umap] [--jobs N] `
  [--filter substr] [--limit N] [--progress-every N] [--keep-existing] [--allow-repo-output]
```

Exit codes: `0` = completed and (no failures or >=95% `.uasset` acceptance), `1` = acceptance not met, `2` = bad arguments/unsafe output root, `3` = mapping generation/mount failed.

## What a run does

1. **Output-root safety.** Refuses an output root inside the current working directory/repo unless `--allow-repo-output` is passed. On a clean run it only deletes an existing output root when it is empty or carries the `.dgps4_cooked_json_root` marker it wrote; it then recreates the directory and marker. `--keep-existing` skips cleaning.
2. **Mapping once per run.** Generates `%TEMP%\dgps4_a14_mappings.usmap` once with `CUE4Parse.MappingsProvider.Usmap.UsmapGenerator` from the shipping executable (or uses `--mappings`). Shipping packages are unversioned (`PKG_UnversionedProperties`), so mappings are mandatory. The `.usmap` SHA-256 and type counts are recorded in the manifest; the binary is never committed.
3. **Provenance hashes.** SHA-256 + byte size of every file in the Paks directory and the shipping executable are computed once and recorded.
4. **Containers mounted once.** `DefaultFileProvider` with `EGame.GAME_UE5_8`, `ReadScriptData = true`, and the generated mapping mounts the main `.utoc` + `.pak`; `global.utoc` (no directory index) is recorded as unmounted. Provider and mappings are shared across all packages (no per-asset re-extraction or re-mounting).
5. **Selection.** Indexes all provider files under `/Game/Bacchus` and exports the selected package extensions (default `.uasset` + `.umap`), sorted by Content-relative path. `--filter` is a case-insensitive substring match on that path; `--limit` caps the count.
6. **Parallel processing.** Packages are processed by `--jobs` workers (default 4); each worker loads a package through the shared provider, walks every export, and writes its own JSON file. Results are re-assembled in sorted order, so output is deterministic regardless of worker scheduling.
7. **Typed serialization.** For each export: class, class hierarchy, flags, outer/type, top-level marker, typed properties with declared type + struct/enum/inner-type details + `array_index`/`array_size`, `FText` history metadata, arrays/maps/sets/structs, native CUE4Parse structs via public fields, `FSoftObjectPath`/`FPackageIndex`/delegates/interfaces, `UserDefinedStruct` fields + defaults, `UFunction` flags + bytecode expression count, and DataTable / StringTable payloads. Per-package errors are caught per value (recorded as `value_errors`) and per package (recorded as failed status with an error category).
8. **Primary export rule** (same as b02): exact basename match among top-level exports, then `<basename>_` prefix, then first non-`Default__`, then first top-level export. `cooked_class` comes from that export.
9. **References.** Every non-null object/soft-object/interface/delegate reference and `/Game/`/`/Script/` path string is recorded with kind, raw target, export index/name and property path; package-level external targets feed the manifest's `top_referenced_packages`.
10. **Manifest.** Writes sorted per-package entries (status, cooked class, counts, JSON bytes/SHA-256, DataTable/localization summary, error fields on failures) and aggregate sections to the manifest path.

## Outputs

### Per-package JSON (not committed)

`<out-root>/<Content-relative path>.json`, e.g. `C:\dgps4-cache\extracted\cooked_json\Bacchus\Gameplay\MainGame\DA_MainGameRule.uasset.json`.

Schema `dgps4.cooked_asset_json/1`:

- top level: `schema`, `asset_path`, `file`, `extension`, `cooked_class`, `class_hierarchy`, `primary_export_name`, `primary_export_index`, `primary_export_property_count`, `export_count`, `top_level_export_count`, `property_count`, `package` (name, flags, name/import/export counts, package name, soft-object path count), `imports`, `exports`, `data_tables`, `string_tables`, `references`, `reference_count`, optional `localization` (`entries`, `languages`), optional `value_errors`, optional `truncations`.
- each export: `export_index`, `name`, `export_type`, `class`, `class_hierarchy`, `is_top_level`, `outer_index`, `flags`, `property_count`, `properties[]` (`name`, `type`, optional `struct_type`/`enum_type`/`inner_type`/`value_type`/`array_index`/`array_size`, `value`), optional `data_table` (`row_struct`, `row_count`, `columns`, `rows[]` with `row_key` + `values`), `string_table` (`table_namespace`, `key_count`, `entries`, optional `metadata`), `user_defined_struct`, `function` (`function_flags`, `script_expression_count`).
- Each JSON document is deterministic (fixed ordering, invariant formatting, UTF-8 without BOM).

### Aggregate manifest (committed, small derived metadata)

`analysis/gameplay/cooked_export_manifest.json`, schema `dgps4.cooked_export_manifest/1`:

- `tool`/`tool_version`/`cue4parse_version`/`asset_schema`, `engine` (`egame`, detected exe release, note),
- `inputs` (container files + exe with bytes/SHA-256), `mappings` (source, once-per-run flag, bytes, SHA-256, struct/enum counts, `committed: false`),
- `containers` (mounted/unmounted VFS, total files), `selection` (root, extension counts, selected counts/filter/limit),
- `run` (jobs, parallel flag, mapping generation count, log warning count/list, output layout),
- `summary` (totals, success/acceptance rates, JSON bytes, per-extension/per-group/per-cooked-class tables),
- `top_export_classes` (top 60), `references` (total, `by_kind`, top 30 referenced packages),
- `data_tables`, `string_tables`, `localization_data_assets`, `errors` (failed packages + categories + examples), `value_errors`, `truncations`,
- `packages` (one sorted entry per selected package), `limitations`.

## Verification

The Python verifier (standard library only) recomputes the manifest from its 3,672 per-package entries and, when the output root exists, validates the complete per-package JSON set:

```powershell
python tools\ue5\cooked_json_export\verify_manifest.py
```

Options: `--manifest <json>`, `--out-root <dir>` (default `C:\dgps4-cache\extracted\cooked_json` or `$DG_COOKED_JSON_OUT`), `--skip-files`, `--skip-json-parse`, `--json`.

It checks header/provenance/shape, sorted unique package paths, status rules, recomputed summary totals/rates/class tables, DataTable/StringTable/localization inventories, error/value-error/truncation counts, reference kind ordering; then walks the output root and checks the exact JSON file set (no missing/extra files), every byte size and SHA-256, parses all 3,672 documents, cross-checks each against its manifest entry (counts, exports, properties, tables, localization), and recomputes export-class/reference-kind/top-referenced-package aggregates directly from the JSON documents. Non-zero exit = at least one failed check.

### Baseline full-run result (current original cache, 2026-12-29)

```text
[export] generated usmap once from PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe in 1.4s
[export] engine=GAME_UE5_8 detected_release=5.8 mounted_files=9998 mappings structs=11593 enums=2079 usmap_bytes=1651197 sha256=d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de
[export] root=/Game/Bacchus indexed_files=4881 extensions=.uasset,.umap selected=3672 uasset=3651 umap=21 jobs=4
[export] done total=3672 succeeded=3672 failed=0 uasset_ok=3651/3651 uasset_pct=100.00% json_files=3672 json_bytes=74847907 imports=37984 exports=17575 properties=44869 references=25237 value_errors=0 truncations=0
[export] data_tables=3 string_tables=0 localize_assets=17 log_warnings=0 elapsed=9.0s
[export] wrote manifest ...\cooked_export_manifest.json (2450326 bytes, sha256=f99678263fcc01a061e1a90dca485f8cb0e6736b393574f9989366b43f95c2b5)
```

```text
[verify] manifest bytes=2450326 sha256=f99678263fcc01a061e1a90dca485f8cb0e6736b393574f9989366b43f95c2b5
[verify] packages=3672 ok=3672 failed=0 uasset=3651 umap=21 json_bytes=74847907
[verify] files_checked=3672 json_parsed=3672 exports=17575 references=25237 imports=37984
[verify] checks=583129 errors=0
[verify] RESULT: PASS
```

- Acceptance: **3,651/3,651 `.uasset` (100%)** plus all **21 `.umap`** exported; 0 failed packages, 0 value errors, 0 truncations.
- Mapping: 1,651,197 bytes, SHA-256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`, 11,593 struct types / 2,079 enum types; generated once and stored in `%TEMP%`, not committed.
- DataTables: 3 packages / 1,384 rows (`DT_StaffRoll` 1,181, `DT_StaffRoll_Ending` 183, `DT_PlayerLevelStatus` 20); StringTables: 0 in this build; `LocalizeTextData`: 17 assets / 1,447 entries.
- Top cooked classes: `Texture2D` 993, `SoundWave` 890, `PaperSprite` 527, `BlueprintGeneratedClass` 161, `MaterialInstanceConstant` 154, `CBS_ScriptAsset` 126, `WidgetBlueprintGeneratedClass` 100, `StaticMesh` 88, `FileMediaSource` 85, `BCS_FamAnimationDataAsset` 83.
- Determinism: re-running the full export reproduced the exact manifest SHA-256 `f9967826...5c2b5`.

## Limitations

- Packages are cooked unversioned; mappings are required and must come from the matching shipping executable (or a known-good `.usmap`).
- `global.utoc` has no directory index and is not mounted by CUE4Parse; the main `.pak` + `.utoc` cover all 3,672 indexed `/Game/Bacchus` packages (0 warnings).
- `FText` properties are serialized with history metadata (`StringTableEntry` table id/key/source/localized strings); this exporter does not join localized text against the 17 `LocalizeTextData` assets.
- Kismet bytecode is parsed for expression counts but not decompiled; only function flags and `script_expression_count` are recorded.
- Native engine structs without reflected fields in cooked data (e.g. `NiagaraParameterStore`, `PointerToUberGraphFrame`) serialize as `{}` and optional uncooked native fields as `null`; gameplay DataAssets, DataTables and `LocalizeTextData` are fully populated.
- Static-array properties keep list order and carry `array_index`/`array_size` when set; DataTable rows are emitted in `RowMap` order.
- Only derived typed metadata is written; no raw `.uasset`/`.ucas` bytes, media, Oodle DLLs or `.usmap` binaries are committed. Generated JSON lives only under `C:\dgps4-cache\extracted\cooked_json`.

## Files

- `CookedJsonExport.csproj` - `net10.0` console project pinned to `CUE4Parse 1.2.2.202612`.
- `Program.cs` - exporter, serializer, manifest writer, CLI.
- `run.ps1` - one-command Windows runner with defaults.
- `verify_manifest.py` - manifest + per-package JSON verifier.
- `.gitignore` - ignores `bin/` and `obj/`.
- `README.md` - this document.
