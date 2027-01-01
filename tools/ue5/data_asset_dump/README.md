# data_asset_dump (task b02)

Small .NET 10 / CUE4Parse companion to `tools/gameplay/data_asset_census.py`. It
decodes the typed properties of a selected list of cooked unversioned DataAsset
and DataTable packages and writes a derived JSON metadata file. It is the same
approach as `tools/ue5/cue4parse_probe` (task a07), narrowed to b02's five
representative assets so it can also dump any inventory path later.

## Requirements

- Windows + .NET SDK 10 or newer (verified with SDK 11.0.101, target `net10.0`).
- NuGet package `CUE4Parse` `1.2.2.202612` (restored automatically on build).
- Original game cache (`python bin\ps4-fetch.py ensure`), especially the
  shipping executable used to generate the `.usmap` mapping at run time.
- The shipped packages are **UE 5.8** cooked **unversioned**
  (`PKG_UnversionedProperties`), so `GAME_UE5_8` plus a `.usmap` mapping are
  mandatory. No mapping binary is committed to the repository.

## Run

```powershell
dotnet run --project tools\ue5\data_asset_dump -c Release -- `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --out  "C:\Users\RDP\AppData\Local\Temp\opencode\data_asset_reps.json"
```

Default `--assets` are the five b02 representatives:

- `Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset`
- `Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010.uasset`
- `Bacchus/Gameplay/MainGame/DA_MainGameRule.uasset`
- `Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BarPainting.uasset`
- `Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus.uasset`

To dump another asset (or every asset in `analysis/gameplay/data_assets.json`),
pass `--assets "Bacchus/...uasset;Bacchus/...uasset"` or `--assets @list.txt`
(one path relative to `Content/` per line).

## Output

`dgps4.data_asset_representatives/1` JSON:

- mapping provenance (generated `.usmap` byte size/SHA-256, struct/enum counts)
- per asset: package flags, name/import/export counts, cooked class, top-level
  export selection, every export with its class hierarchy, ordered typed
  properties (`name`, `type`, `value`), and for `DataTable` the row struct,
  columns and rows.
- Nested unversioned structs are unwrapped from `FScriptStruct.StructType`
  (`FStructFallback`) like a07. `FText` values are reported as
  `FText[StringTableEntry]` references, not inline text.

The Python census tool accepts this file with `--typed-reps <json>` and embeds it
under `representatives[].typed_inspection` and `typed_inspection` provenance in
`analysis/gameplay/data_assets.json`.

## Known limitations

- A `.usmap` mapping generated from the exact shipping executable is required;
  without it CUE4Parse cannot deserialize unversioned properties.
- Only derived metadata is written; no raw `.uasset` bytes, media, or mapping
  binary are committed.
- Struct/map summary output is capped for readability (depth 8, 32 array items,
  16 map entries, 64 struct fields, 400-char strings). Use CUE4Parse directly if
  deeper dumps are needed.
