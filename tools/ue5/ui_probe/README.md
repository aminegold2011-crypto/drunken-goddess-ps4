# `tools/ue5/ui_probe` — CUE4Parse companion for the UI inventory (task b06)

Two-stage, clean-room pipeline for inventorying every UI package / Widget Blueprint of the
original Windows UE5 build:

1. **`tools/ue5/ui_probe`** (this C# console app, CUE4Parse `1.2.2.202612`) mounts all cooked
   packages from the original `Content/Paks`, decodes their typed properties with a generated
   `.usmap` mapping, and writes one **raw derived JSON dump** (schema `dgps4.ui_probe/1`)
   *outside the repository*.
2. **`tools/ue5/scan_ui_assets.py`** (stdlib-only Python) consumes that raw dump and emits the
   compact, deterministic, reviewed inventory `analysis/ui/widget_inventory.json`
   (schema `dgps4.ui_inventory/1`).

No original game bytes, media, or the generated `.usmap` are committed; only derived metadata
is produced.

## Requirements

- .NET 10 SDK (builds against `net10.0`; NuGet restores `CUE4Parse 1.2.2.202612`).
- Original Windows game files in `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`
  (never committed), specifically:
  - `Content/Paks/` (mounted packages; `GAME_UE5_8` unversioned cook)
  - `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (only used to regenerate the
    `.usmap` mapping when `--mappings` is not passed)

## Build & run (PowerShell)

```powershell
cd repo
dotnet build tools/ue5/ui_probe/UiProbe.csproj -c Release -v minimal
dotnet run --project tools/ue5/ui_probe -c Release --no-build -- `
  --paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks `
  --out  C:\dgps4-cache\work\ui_probe_raw.json
python tools/ue5/scan_ui_assets.py `
  --raw C:\dgps4-cache\work\ui_probe_raw.json `
  --out analysis/ui/widget_inventory.json
```

Options (`UiProbe --help`):

| option | default | meaning |
| --- | --- | --- |
| `--paks <dir>` | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks` | cooked packages directory |
| `--out <json>` | `%TEMP%\dgps4_b06_ui_probe.json` | raw dump output path |
| `--exe <path>` | `<paks>\..\..\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | exe used for `.usmap` generation |
| `--mappings <file.usmap>` | generated from `--exe` into `%TEMP%\dgps4_b06_ui_probe.usmap` | skip `.usmap` generation (useful for repeat runs) |
| `--game <EGame>` | `GAME_UE5_8` | CUE4Parse version container |

The cooked packages are **unversioned** (`PKG_UnversionedProperties`), so a `.usmap` mapping is
required to read properties. When not supplied it is generated with
`UsmapGenerator.Generate(exe, tempFile, EUsmapCompressionMethod.None)` (~1.65 MB, ~1.9 s) and its
size/sha256 are recorded in the dump provenance. The `.usmap` itself is never committed.

Exit codes: `0` success, `1` some packages failed to load (listed in `failed_packages`),
`2` bad arguments/missing paths, `3` mapping failure.

## What the probe scans and emits (`dgps4.ui_probe/1`)

For **every** `.uasset`/`.umap` file in the mounted pak set it loads the package, records the
canonical package path (`pkg.Name`), primary export + cooked class, and then:

- collects every package under `/Game/Bacchus/Art/UI/` (`scope: "art_ui"`) — the task brief's
  `/Game/Bacchus/UI` root does not exist in this build;
- also collects any package elsewhere whose primary class is `WidgetBlueprintGeneratedClass`
  or that contains a `WidgetBlueprintGeneratedClass` / `UserWidget`-derived export
  (`scope: "related_widget"`), e.g. `/Game/Bacchus/Art/Prop/Skill/BurnFX/WB_CardBurnFX`,
  `/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari`,
  `/Game/Bacchus/Gameplay/Prop/Glass/WB_GlassLabel`, `/CommonUI/WBP_VirtualPointer`;
- decodes every `LocalizeTextData` asset under `Bacchus/Text/` (17 tables) into
  `localization_tables` (key + per-language text array);
- records lightweight hints for external texture / texture-array / media assets
  (`asset_hints`: class + selected properties such as `ImportedSize`, `FilePath`, `Loop`);
- records `package_classes` (package path → primary cooked class) and `mapping_supertypes`
  (`BCS_*`, `WB_*`, and selected engine widget bases) plus `mapping_widget_types`.

Top-level keys of the raw dump:

| key | content |
| --- | --- |
| `schema` | `dgps4.ui_probe/1` |
| `tool`, `cue4parse_version`, `engine` | provenance (`GAME_UE5_8`, unversioned-package note) |
| `inputs`, `mappings` | host paths (not copied into the committed inventory), `.usmap` source/size/sha256/type counts |
| `summary` | package/widget/localization scan counts |
| `mapping_widget_types`, `mapping_supertypes` | type names and supertype chains from the `.usmap` |
| `ui_packages[]` | one entry per UI/related package: `file`, `asset_path`, `package`, `scope`, `cooked_class`, `primary_export_*`, `export_count`, `top_level_export_count`, `property_count`, `exports[]` |
| `other_widget_packages[]` | compact list of the `related_widget` packages |
| `localization_tables[]` | `asset`, `file`, `languages[]`, `entries[{key, texts[]}]` |
| `asset_hints` | package → `{class, properties}` for external textures/media |
| `package_classes` | package path → primary cooked class for all scanned packages |
| `failed_packages`, `logged_warnings` | load failures / captured CUE4Parse warnings |

Each `ui_packages[].exports[]` entry has `export_index`, `name`, `export_type`, `class`,
`class_hierarchy`, `is_top_level`, `outer_index`, `property_count`, and `properties[]`
(`{name, type, value}`). Values are summarized recursively with safety caps (`MaxDepth=7`,
`MaxArrayItems=40`, `MaxMapEntries=24`, `MaxStructFields=64`, `MaxStringLength=320`);
`FText` values are emitted structurally as
`{kind:"FText", history, table, key, namespace, source, localized, text}` so the Python stage
can resolve keys against `localization_tables`.

## Downstream stage

`tools/ue5/scan_ui_assets.py` validates the schema, reconstructs widget trees by export index
(slot `outer_index` = parent panel; `Slots` array ordering), resolves FText keys (en/ja),
derives embedding edges from child widget class names (`<Widget>_C`), groups packages into role
groups / priority tiers and writes `analysis/ui/widget_inventory.json`. Run it with `--check`
to confirm the committed inventory is byte-identical to a fresh regeneration.

## Observed run (2026-12, original Windows build)

```
[ui-probe] scanned=4201 loaded=4201 failed=0 ui_packages=218 related=4 localization_tables=17 localization_entries=1447 widget_mapping_types=164
[ui-probe] elapsed≈8.8s wrote ... (3918161 chars, sha256=10d8ba07e56ab82dbfa1244df0350255368efe9f7ef330d31d943d509b4a437a)
```

## Known limitations

- Import-table package indices (`FPackageObjectIndex[]`) are not decoded; the only reference
  evidence is serialized property values (object/class/soft refs) plus widget-tree node class
  names. Embedding edges (`embeds` / `embedded_by`) recover child-widget reuse; arbitrary
  Blueprint/import-only references are not present.
- `BCS_FamAnimationDataAsset` payloads are `FInstancedStruct` blobs and are not decoded (the
  class, package and usage are recorded).
- `FText` with `Base` history carries designer literals/placeholders (e.g. `XXXXXXXX`), not
  localization keys; only `StringTableEntry` texts resolve through the 17 tables.
- Property summaries are capped (see caps above); very large arrays/maps are truncated by
  `SummarizeValue` in `Program.cs`.
- No class named `BCS_ChobiWidget` exists in mappings or packages; see
  `mapping_clues.chobi_widget_existence` in the inventory.
