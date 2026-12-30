# Cooked Blueprint parent probe (task b01)

Small CUE4Parse (.NET 10) tool that loads every cooked `.uasset` / `.umap` package in
the shipped Windows build and records every `BlueprintGeneratedClass` and
`WidgetBlueprintGeneratedClass` together with its observed direct superclass.

The direct superclass is read from the CDO export's `Class.Super` (the parent of the
generated class, e.g. `BlueprintGeneratedClass` export `BP_GameMode_Boot_C` has CDO
`Default__BP_GameMode_Boot_C`, whose class's cooked `Super` is `BCS_GameModeBase`).
This is baked package data, not a naming guess.

## Requirements

- Windows + .NET SDK 10 or newer (verified with SDK 11.0.101, target `net10.0`).
- NuGet `CUE4Parse` `1.2.2.202612` (restored automatically).
- Original game cache populated by `python bin\ps4-fetch.py ensure`, or explicit paths.
- The `.usmap` mappings are generated from the shipping executable by the probe
  (same method as `tools/ue5/cue4parse_probe`), so no committed mapping file is needed.

## Run

From the repo root:

```powershell
powershell -ExecutionPolicy Bypass -File tools\ue5\blueprint_probe\run.ps1
```

Explicit paths:

```powershell
dotnet run --project tools\ue5\blueprint_probe -c Release -- `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --out "analysis\gameplay\blueprint_probe.json"
```

Output `analysis/gameplay/blueprint_probe.json` (`dgps4.blueprint_probe/1`) lists all
275 cooked Blueprint generated classes (174 regular + 101 widget, including 8 outside
`/Game/Bacchus`), their parent, export/function/script-expression counts. The build is
aggregate metadata only; no original game bytes are written into the repository.
