# CUE4Parse cooked asset probe (task a07)

Reproducible Windows/.NET probe that mounts the shipped Drunken Goddess Reflux UE 5.8 IoStore + Pak containers and writes a small aggregate manifest (`analysis/gameplay/asset_probe.json`).

## Requirements

- Windows + .NET SDK 10 or newer (verified with SDK 11.0.101, target `net10.0`).
- NuGet package `CUE4Parse` `1.2.2.202612` (restored automatically by `dotnet run`).
- Original game cache populated by `python bin\ps4-fetch.py ensure` at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`, or explicit `-Paks`.
- The shipping executable for `.usmap` mapping generation (default derived from the paks dir). No hand-made mapping file is needed.

## Run

From the repo root:

```powershell
powershell -ExecutionPolicy Bypass -File tools\ue5\cue4parse_probe\run.ps1
```

Explicit paths / pre-generated mapping:

```powershell
powershell -ExecutionPolicy Bypass -File tools\ue5\cue4parse_probe\run.ps1 `
  -Paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  -Out "analysis\gameplay\asset_probe.json" `
  -Mappings "C:\path\to\mappings.usmap" `
  -Game "GAME_UE5_8"
```

Direct invocation:

```powershell
dotnet run --project tools\ue5\cue4parse_probe -c Release -- --paks <Paks> --out <json> [--mappings <usmap>] [--exe <shipping.exe>] [--game GAME_UE5_8]
```

The first run writes `obj/`/`bin/` (ignored by the local `.gitignore`) and needs NuGet access to restore CUE4Parse. A generated mapping is written to `%TEMP%\dgps4_a07_mappings.usmap` (1,651,197 bytes, sha256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de` for the current original cache) and is intentionally not committed.

## What it does

1. Generates a `.usmap` mapping from the shipping executable's UE reflection data with `CUE4Parse.MappingsProvider.Usmap.UsmapGenerator` (using the bundled `CUE4Parse-Natives.dll`), or uses `--mappings` if given.
2. Mounts all `.utoc`/`.pak` containers with `DefaultFileProvider` and `EGame.GAME_UE5_8`, `ReadScriptData=true` (needed because packages are cooked unversioned).
3. Loads every `.uasset`/`.umap` package, walks exports/properties (unwrapping `FScriptStruct.StructType` and nested arrays/maps/structs) and records:
   - container/file/extension counts, package load success/failure counts and errors
   - top export classes, key gameplay class counts, path groups
   - top-level DataAssets (by class + property names), UserDefinedStructs (cleaned field names/defaults), DataTables (rows/row struct/columns/sample rows), Blueprint/WidgetBlueprint packages and function/Kismet-expression counts, EventScript class counts, localization data assets, map list
   - audio/media classes, all `FileMediaSource` -> `.mp4` paths, and distinct `/Game/.../Audio/` + `/Game/.../Movie/` property references
   - detailed small samples for representative assets (DataAsset with nested map struct, DataTable, UserDefinedStruct, FileMediaSource, MediaPlayer, SoundWave, SoundCue, Blueprint, EventScript, MainGameRule DataAsset, LocalizeTextData)
4. Writes only aggregate metadata JSON; no raw `.uasset` payloads, audio/video bytes, or mapping binary are committed.

## Known limitations (also embedded in the manifest)

- Shipping packages are **UE 5.8 unversioned** (`++UE5+Release-5.8`, `PKG_UnversionedProperties`), so a mapping file is mandatory. `EGame.GAME_UE5_8` is the verified mode.
- `global.utoc` has no directory index and is skipped by CUE4Parse; main IoStore + Pak provide all 9,998 files.
- The main `.pak` is version 12 (CUE4Parse logs an "unsupported version" warning) but mounts and loads correctly.
- `FText` properties are `StringTableEntry` references (empty `ToString()`); localized strings live in `LocalizeTextData` assets.
- Kismet bytecode is parsed to `KismetExpression` items; this probe records expression counts/flags, not decompiled code.
