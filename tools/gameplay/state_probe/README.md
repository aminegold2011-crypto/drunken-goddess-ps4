# `state_probe` — cooked Blueprint / Kismet probe (task b05)

CUE4Parse (.NET 10) command-line probe used by task b05 to reconstruct the
main-game state machine from the **original shipping UE5 build**. It reads the
game's IoStore containers directly and writes **derived metadata only**
(class/CDO properties, widget tree nodes, function metadata and a
reflection-based Kismet bytecode listing). No raw package bytes, assets or
media are emitted or committed.

Companion to `tools/gameplay/data_asset_census.py` (b02) and
`tools/ue5/data_asset_dump/` (typed DataAsset dump). The probe lives here
because it targets Blueprint classes, Kismet bytecode and maps, not just
DataAssets.

## Requirements

- .NET SDK 10 (`dotnet --version` -> `10.x`).
- NuGet package `CUE4Parse` `1.2.2.202612` (restored by `dotnet build`).
- Original game cache at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`
  (`python bin\ps4-fetch.py ensure`).
- A `.usmap` mapping matching the shipping executable. By default the probe
  generates a temporary one from the shipping `.exe`; pass `--mappings <file>`
  to reuse an existing mapping.
- Build outputs (`bin/`, `obj/`) are git-ignored and must not be committed.

## Build

```powershell
dotnet build tools\gameplay\state_probe\StateProbe.csproj -c Release
```

## Run

```powershell
# Probe a list of packages (relative to ...\Content\, semicolon-separated or @file)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --out "$env:TEMP\state_probe.json" `
  --assets "@C:\Users\RDP\AppData\Local\Temp\opencode\b05_state_assets.txt"

# Same, without Kismet disassembly (smaller/faster; properties/widgets/classes only)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --out "$env:TEMP\ui_probe.json" --no-kismet --assets "@...\b05_ui_assets.txt"

# Dump native class/enum shapes from the .usmap (regex filter, case-insensitive)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --dump-mappings "BCS_.*(State|MainGame|Phase|Progress|Save)"

# Scan every Bacchus/** .uasset/.umap NameMap for a regex (b16; no Kismet load)
dotnet run --project tools\gameplay\state_probe -c Release --no-build -- `
  --mappings "C:\Users\RDP\AppData\Local\Temp\dgps4_b05_state_probe.usmap" `
  --scan-refs "GA_MainGameState_|WB_CoinFlip|CoinFlip\.Finish|FixResult" `
  --out "$env:TEMP\scan_refs_states.json"
```

Options (`Program.cs` `PrintUsage`):

| Option | Meaning |
| --- | --- |
| `--paks <dir>` | Paks directory (default `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`) |
| `--out <json>` | Output JSON (default `analysis/gameplay/state_probe.json`) |
| `--exe <path>` | Shipping exe used to generate the temporary `.usmap` |
| `--mappings <file.usmap>` | Reuse an existing mapping instead of generating one |
| `--game <EGame>` | CUE4Parse game override (default `GAME_UE5_8`) |
| `--assets <spec>` | Package paths relative to `Content/`, `;`/`,`-separated, or `@list.txt` |
| `--no-kismet` | Skip Kismet bytecode disassembly |
| `--dump-mappings <regex>` | Print matching `.usmap` structs/enums and exit |
| `--scan-refs <regex>` | Scan NameMaps of all `Bacchus/**` `.uasset`/`.umap` packages (3672 in b16) for the regex; writes schema `dgps4.scan_refs/1` (`packages_scanned`, `packages_failed`, `matching_packages`, `matches[{file, matched_names, matched_imports, matched_exports}]`) and exits. Matching is against the package NameMap only; `matched_imports`/`matched_exports` are best-effort placeholders (empty) and NameMap hits can include local names, so absence of a class name in all other packages is reliable negative evidence for static Blueprint package references, while a hit outside the definition package still needs package-level confirmation. |

## Output (`schema: "dgps4.state_probe/1"`)

Top-level keys: `schema`, `mappings`, `assets[]`, `names[]`.

Per loaded asset (`assets[]`):

- `file`: Content-relative package path (e.g.
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.uasset`).
- `exports[]`: every export with `export_index`, `name`, `class`, `kind`
  (`function` when the export is a `UFunction` with bytecode),
  `is_top_level`, `outer_index`.
  - Non-function exports carry typed `properties[]` (CDO defaults,
    widget-tree links, `NextStateAbilityClass`, `StateName`, tags, ...).
  - Function exports carry `parameters[]`, `script_expression_count`,
    `kismet[]` (one line per `EX_*` statement with `@StatementIndex` and
    resolved call/virtual-call/string/name/object/jump operands) and
    `summary{calls, virtual_calls, strings, name_consts, object_consts,
    bound_functions, variables}`.
- Assets that fail to load are listed with an `error` field instead of
  crashing the run.

## Notes / limitations

- The probe is read-only and emits no raw package payloads; the `names[]`
  array can be large (several hundred KB to MB for big UI/map packages), so
  run outputs to a temp directory rather than into the repo.
- Kismet disassembly is a reflection walk over CUE4Parse `FKismetExpression`
  nodes. It preserves statement order and offsets, and resolves calls,
  object constants, strings, name constants, variable paths and jump targets.
  It is **not** a full Blueprint decompiler: control-flow reconstruction
  (which entry function reaches which block, latent/async callbacks,
  `PushExecutionFlow`/`ComputedJump` targets) must be done by reading the
  listing. Entry-point functions usually contain a single `EX_IntConst`
  bytecode offset pointing into the owning `ExecuteUbergraph_*` statement
  list; that offset can be matched against the `@offset` column.
- Kismet `EX_JumpIfNot` targets print as bytecode offsets (`CodeOffset=...`),
  not statement indices; convert by matching the `@offset` of statements.
- `--dump-mappings` prints native classes/enums only; native function bodies
  are not available from cooked assets and remain unobserved.
- Oodle decompression is provided by CUE4Parse/OodleUE from NuGet; the Oodle
  DLL path used by `data_asset_census.py` is not needed here.
- `--scan-refs` only reads package NameMaps (fast, no Kismet load) and reports
  `schema: dgps4.scan_refs/1`. It is a negative-reference check, not a call
  graph: a name present in a package NameMap does not prove a call edge, and
  native references or dynamically loaded paths may not appear at all.

## b05 probe runs (evidence provenance)

Run outputs were written to
`C:\Users\RDP\AppData\Local\Temp\opencode\` (not committed):

| Output | Assets | Bytes | SHA-256 |
| --- | --- | --- | --- |
| `b05_state_probe_k.json` (Kismet) | 32 state/system packages | 2,740,085 | `113b7618e84a5d6da55006b86f8a8a927dc46c01bb6a99620cad0e989ed5e904` |
| `b05_flow_probe_k.json` (Kismet) | 5 (`Boot`, `LV_Sandbox_MainGame`, `WB_Title`, `WB_GameOver`, `WB_GameMenu`) | 1,316,769 | `93140482ef363fc7c2459bd4e9e91fa0c82b1250a1b289e68f4c097e05ef4038` |
| `b05_ui_probe.json` (`--no-kismet`) | 34 UI/audio/map packages | 2,647,667 | `fe8508bac5aec94ba703514dc8dce4f06007f1c4b4b75bd931367f0630d575d9` |
| `b05_boot_probe_k.json` (Kismet) | 1 (`Boot.umap`) | 62,490 | `992e2c63c89c4f4b75802530c14ff98a6901f63fb05ad2fe4407ed36b5832e65` |
| `b05_data_probe.json` | 8 data/localization packages | 189,692 | `164563b5a914fab087d13689c88e36e009b3728fc1cf9a2299cfffbb47397630` |
| `b05_state_probe.json` (`--no-kismet`) | 32 state/system packages | 836,090 | `f4b17170ac5721741b590de30b108936ab5784e8165030bae2fe90496527862c` |

All runs loaded every requested package with 0 errors: 32/32, 5/5, 34/34,
1/1 and 8/8 (the `_k` state probe supersedes the earlier no-Kismet 32-asset
run for Kismet analysis). How the
evidence maps onto states and transitions is documented in
`docs/gameplay/state_machine.md` and `analysis/gameplay/state_machine.json`.

## b16 probe runs (follow-up evidence)

All outputs written to
`C:\Users\RDP\AppData\Local\Temp\opencode\b16\` (not committed):

| Output | Scope | Bytes | SHA-256 |
| --- | --- | --- | --- |
| `b16_state_probe_k.json` (Kismet) | 12 assets (SelectedGlassBoth, BustPlayer, CoinFlip, SelectGlassBartender, 1stCheers, CustomDeck, ReduceAlcohol, BustBoth, Ending, Ending_01, Ending_02, Start), 12/12 loaded, 0 errors | 588,218 | `a469a611d122b0b3dd256f02389d51668e96e783dec082569032eda5436dbb55` |
| `probe_bpdrinker.json` (Kismet) | 2 assets (`BP_Drinker_Player`, `DA_LevelLook_L4`), 2/2 loaded, 0 errors | 51,729 | `e4f2663bb50c508429a9a3480fd3efe92a010af387703238e728066179521b29` |
| `scan_refs_states.json` (`--scan-refs`) | 3672 scanned, 0 failed, 32 matching packages | 17,765 | `5805ee841bb984e7ab228a837a18be1ba944827d0a8e77ee2831d740da059209` |
| `scan_refs_coinflip.json` (`--scan-refs`) | 3672 scanned, 0 failed, 48 matching packages | 22,375 | `bb0e495d29a4a8942fd49044645d10e72f0602c345f96889d92fb46106836dda` |
| `scan_refs_b16.json` (`--scan-refs`) | 3672 scanned, 0 failed, 14 matching packages | 6,522 | `92edc1d59d8346e2282559176a6379c0b4df32bfacbbd387a6b11d3cd28ef53e` |

The `--scan-refs` implementation was added for b16 in `Program.cs` (option
parsing plus `ScanRefs` branch after `relToKey` construction). Native
disassembly evidence in b16 was taken read-only from the shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) with
capstone/pefile; no executable bytes or disassembly dumps are committed.
