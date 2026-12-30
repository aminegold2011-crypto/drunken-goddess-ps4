# event_schema_dump (task r02)

Small .NET 10 / CUE4Parse companion to `tools/gameplay/event_script_decoder.py`.
It reads the 126 cooked `CBS_ScriptAsset` EventScript packages listed in
`analysis/gameplay/event_scripts.json` with CUE4Parse and a `.usmap` mapping
generated from the shipping executable, then writes two derived metadata files:

- a schema catalog (class/struct/enum layouts and package import names) used by
  the clean-room Python decoder, and
- a full typed property dump used only as an oracle to verify the Python
  decoder (`--verify-dump`; kept outside the repo because of its size).

Passing `--bp-out <json>` additionally dumps the 6 cooked
`EventScript/Command/BP_ChobiCommand_*.uasset` Blueprint packages (including K2
script bytecode for each `UFunction`) to a small committed derived artifact used
by the p54 EventScript catalog; see "Blueprint command bytecode" below.

No raw package bytes, media, binaries, or `.usmap` mapping are committed.

## Requirements

- Windows + .NET SDK 10 or newer (verified with SDK 11.0.101, target `net10.0`).
- NuGet package `CUE4Parse` `1.2.2.202612` (restored automatically on build).
- Original game cache (`python bin\ps4-fetch.py ensure`), including the shipping
  executable used to generate the `.usmap` mapping at run time.
- `analysis/gameplay/event_scripts.json` from task b04.

## Run

```powershell
dotnet run --project tools\ue5\event_schema_dump -c Release -- `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --inventory analysis\gameplay\event_scripts.json `
  --schema-out analysis\gameplay\event_command_schema.json `
  --out "C:\Users\RDP\AppData\Local\Temp\opencode\r02_dump.json" `
  --bp-out analysis\gameplay\event_bp_command_bytecode.json
```

Defaults: `--paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`,
`--inventory analysis\gameplay\event_scripts.json`, `--out
analysis\gameplay\event_script_dump.json`, `--schema-out
%TEMP%\event_command_schema.json`, `--game GAME_UE5_8`, and mapping generation
from `<game>/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` into
`%TEMP%\dgps4_r02_event_schema_dump.usmap`. Pass `--mappings <file.usmap>` to
reuse an existing mapping, or `--asset <substring>` to decode a subset for
debugging. `--bp-out` is optional; when given it writes the 6-package Blueprint
bytecode summary after the provider is initialized (it does not depend on
`--asset`).

## Output

- Schema (`dgps4.event_command_schema/1`): `mappings` provenance (source,
  `.usmap` byte size and SHA-256, counts), `counts`
  (`classes`, `structs`, `enums`, `properties`), `classes`, `structs`, `enums`,
  and `asset_imports` (per-script package imports used to resolve exported
  class names).
- Typed dump (`dgps4.event_script_schema_dump/2`): mapping provenance, per
  asset root/ordering metadata, and every export with class, outer/top-level
  indices, and ordered typed properties (`name`, `type`, `value`). It is the
  oracle compared by `event_script_decoder.py --verify-dump <json>`.

## Blueprint command bytecode (`--bp-out`)

`--bp-out <json>` writes schema `dgps4.bp_command_bytecode/1`: the 6 cooked
`EventScript/Command/BP_ChobiCommand_*` packages (the 4 unmapped BP command
classes observed in the 126 scripts plus the unused `HideLetterBox` and
`ShowLetterBox`), their exports, allowlisted UFunction fields
(`UFunction.FunctionFlags`, `UFunction.EventGraphFunction`,
`UFunction.EventGraphCallOffset`, `UStruct.SuperStruct`, `UStruct.Children`,
`UStruct.ChildProperties`, `UObject.Outer`), and full CUE4Parse
`ScriptBytecode` JSON arrays per function. Output is LF-normalized UTF-8 with a
deterministic key order.

Committed artifact: `analysis/gameplay/event_bp_command_bytecode.json`
(6 packages, 12 functions, 121 expressions, 127,658 bytes, SHA-256
`ac288fc0b5abd1832ccd1461e27c5a348a4b1eeda0b19006a73db70229ea3031`).
`tools/gameplay/build_eventscript_catalog.py` summarizes these functions
(`Execute` calls `ExecuteUbergraph_*`, ubergraph calls/local virtuals/object and
int constants/instance-variable refs) for the four unknown-BP catalog entries
and two unused packages.

## Determinism and EOL note

The C# JSON writer emits CRLF on Windows; the committed schema was normalized
to LF (689,679 B, SHA-256
`d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`), while a
fresh C# run produces 719,355 chars (CRLF) with SHA-256
`553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`. The
committed `event_scripts_decoded.json` records
`source_schema_sha256=553d6405...`; re-decoding with the LF schema produces
identical values, and `tools/gameplay/validate_eventscript_catalog.py` accepts
either form with an explicit EOL note.

Observed on agent-5 (2026-12-29):

```text
[dump] assets=126/126 failed=0 classes=215 structs=10 enums=14 exports=6547 decoded_props=6541 elapsed=3.3s
[dump] schema wrote analysis\gameplay\event_command_schema.json (sha256=553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad)
[dump] values wrote C:\Users\RDP\AppData\Local\Temp\opencode\r02_dump.json (sha256=714707f3fd5f1fb1c1e45ca06a1aa79187b8ffcdc5ee46c412a9f15c4947f744)
```

The generated `.usmap` was 1,651,197 bytes, SHA-256
`d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.

## Limitations

- A `.usmap` mapping generated from the exact shipping executable is required;
  without it CUE4Parse cannot deserialize unversioned UE 5.8 properties.
- The dump exposes cooked serialized properties, including editor-only or
  default markers where present; the Python decoder deliberately keeps the
  same JSON shape so verification is byte-for-byte comparable.
- `bin/` and `obj/` build output are ignored by the local `.gitignore`.
