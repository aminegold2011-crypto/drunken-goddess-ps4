# fam_dump (task b11)

Small .NET 10 / CUE4Parse `1.2.2.202612` typed dumper for the Fam gameplay
subset. It decodes cooked **UE 5.8 unversioned** packages (`GAME_UE5_8` plus a
`.usmap` mapping generated at run time from the shipping executable) and emits
`dgps4.fam_typed/1` JSON that `tools/ue5/fam_animations_inventory.py` turns
into `analysis/gameplay/fam_animations.json`.

No mapping file, original package or binary is committed. Build output
(`bin/`, `obj/`) is ignored by this directory's `.gitignore`.

## Requirements

- Windows + .NET SDK 10 or newer (target `net10.0`).
- NuGet `CUE4Parse` `1.2.2.202612` (restored on build).
- Original cache: `python bin\ps4-fetch.py ensure`
  (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks` and the
  shipping executable under `Binaries\Win64`).

## Build

```powershell
dotnet build tools\ue5\fam_dump -c Release
```

Produces `tools\ue5\fam_dump\bin\Release\net10.0\FamDump.exe`.

## Asset lists

`--assets @list.txt` takes one Content-relative `.uasset` path per line. The
four lists used for the committed manifest are the sorted `source_file` values
from `analysis/gameplay/fam_animations.json`
`packages.selections.<key>.assets[]` for keys `main` (537),
`event_scripts` (189), `trick` (29) and `audio` (52). Selection policy is
encoded in the manifest `packages.selection_policy` and the list order is
lexicographic, so the dumps are byte-deterministic.

## Run

```powershell
$exe = "tools\ue5\fam_dump\bin\Release\net10.0\FamDump.exe"
& $exe --assets "@$env:TEMP\fam_list_main.txt"          --out "$env:TEMP\fam_typed_main.json"
& $exe --assets "@$env:TEMP\fam_list_event_scripts.txt" --out "$env:TEMP\fam_eventscripts_typed.json"
& $exe --assets "@$env:TEMP\fam_list_trick.txt"         --out "$env:TEMP\fam_trick_typed.json"
& $exe --assets "@$env:TEMP\fam_list_audio.txt"         --out "$env:TEMP\fam_audio_typed.json"
```

**Do not pass `--mappings` when regenerating the committed hashes.** The
dumper always generates the same mapping in `%TEMP%`
(`dgps4_b11_fam_dump.usmap`, 1,651,197 bytes, SHA-256
`d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`), but
passing `--mappings` records `"source": "provided"` instead of
`"source": "generated_from_shipping_executable"`. That 26-byte metadata
difference changes the output SHA-256 and would fail the generator's
deterministic source check.

Expected outputs:

| key | file | bytes | sha256 | assets |
| --- | --- | ---: | --- | ---: |
| `main` | `fam_typed_main.json` | 2,478,800 | `889068bef7b34c814f44acf5a7d76a522a93b3a976d3d23b5850bf5910629054` | 537 |
| `event_scripts` | `fam_eventscripts_typed.json` | 5,551,421 | `7fb2bebc77c530db8a9ec4a3d2065b9435694233422ab0ed410219628937cb26` | 189 |
| `trick` | `fam_trick_typed.json` | 293,753 | `b9795755d6397586d6f2bc7c4d56ac13b2b16bbf8cc5ebdc8d526465d2d1cc1a` | 29 |
| `audio` | `fam_audio_typed.json` | 516,580 | `d337f4b6f9b83351b2cf4034f491104f725d33d817e1bdbe272d21f6f02a2d4a` | 52 |

Each dump records `requested_assets_matches_assets: true`,
`loaded_assets == asset_count` and `failed_assets: 0`.

## Build the manifest

```powershell
python tools\ue5\fam_animations_inventory.py --typed-dir "$env:TEMP" --out "$env:TEMP\fam_test.json"
```

With the dumps above (generator 1.1.0, task b17) this produces 3,088,333
bytes, SHA-256
`08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c` (identical
to `analysis/gameplay/fam_animations.json`) and `validation: 604/604 passed,
0 failed`.
