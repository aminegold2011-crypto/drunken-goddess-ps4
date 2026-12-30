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

## Gameplay metadata extraction (task b01)

`extract_classes.py` builds `analysis/gameplay/classes.json` (`dgps4.gameplay.classes/1`),
the evidence-backed class and Blueprint hierarchy map for the shipped Windows build.

## Inputs

| Input | Default | Purpose |
| --- | --- | --- |
| Shipping executable | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | Native UE reflection registrations (`.rdata`), function extents (`.pdata`), static-class thunks and `/Script/<Module>` strings |
| `analysis/gameplay/blueprint_probe.json` | generated by `tools/ue5/blueprint_probe` | Exact cooked `BlueprintGeneratedClass` / `WidgetBlueprintGeneratedClass` direct parents from CDO `Class.Super` |
| `analysis/gameplay/asset_probe.json` | existing task output | Cooked package/export/property census, data-asset index and asset families |
| `analysis/iostore/packages.jsonl` | existing task output | Package path/type inventory for `/Game/Bacchus/` prefix counts and maps |

The executable and containers are never copied or modified; only derived metadata
and input SHA-256 hashes are written.

## Run

From the repository root (Windows, Python 3.12, no third-party Python packages):

```powershell
python tools\gameplay\extract_classes.py
```

Explicit paths and alternate output are supported:

```powershell
python tools\gameplay\extract_classes.py `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
  --blueprint-probe analysis\gameplay\blueprint_probe.json `
  --asset-probe analysis\gameplay\asset_probe.json `
  --packages analysis\iostore\packages.jsonl `
  --out analysis\gameplay\classes.json
```

Expected summary line:

```text
[extract_classes] native_bacchus=533 chobi=56 structs=103 enums=51 blueprints=275 widgets=101 external_bases=51 -> ...\analysis\gameplay\classes.json (1370392 bytes, sha256=1eaae5b1b572f6af8754ac15df00aec944e850d3719b5c56dd2ac0bb40b21b36)
```

Output is deterministic: no timestamps, all collections sorted, LF newlines, UTF-8
without BOM. Re-running on the same inputs produces the same SHA-256.

## Method

1. **Native reflection records.** Scan `.rdata` at 8-byte alignment for
   `[func_va, name_va, class_slot_va, 0]` where `func_va` lies in `.text`,
   `name_va` points to a null-terminated UTF-16 identifier in `.rdata`, and
   `class_slot_va` lies in the BSS tail of `.data` (`raw_size..vsize`). The scan
   finds 13,525 unique records.
2. **Module and superclass thunks.** Function byte lengths come from the `.pdata`
   `RUNTIME_FUNCTION` table. Each registration function is scanned for RIP-relative
   `LEA` targets. A target starting with `33 c9 e9` (`xor ecx, ecx; jmp rel32`) is a
   static-class thunk; its jump destination maps to another reflection record's
   registration function. The last thunk record is the direct superclass
   (`UObject` is omitted for direct `UObject` children). A target pointing to a
   UTF-16 `/Script/...` string gives the owning module.
3. **Runtime names.** UE strips a leading `U`/`A` reflection prefix when followed by
   an uppercase letter (`ABCS_Board` -> `BCS_Board`, `UCBS_Command` -> `CBS_Command`,
   `UObject` -> `Object`), which matches the names used by cooked Blueprint parents
   and data-asset classes.
4. **Blueprint classes.** `blueprint_probe.json` supplies each cooked generated
   class, direct parent (observed from CDO `Class.Super`), export/function/script
   expression counts. Parent chains follow Blueprint-to-Blueprint parents until a
   native/engine class. Related Blueprints are linked to a native class only when
   the cooked direct parent equals that class.
5. **Data assets.** The 412 data assets indexed in `asset_probe.json` are matched by
   cooked top-level export class name to runtime native class names. 237 link to
   `/Script/Bacchus` classes, 126 to `CBS_ScriptAsset`, and 49 belong to other
   classes (Enhanced Input actions/contexts, `/Script/LocalizeSystem`
   `LocalizeTextData`, and plugin data assets).
6. **Structs/enums.** `BCS_*`/`EBCS_*` records without static-class thunks or package
   `LEA` are listed separately; their `/Script/Bacchus` module is explicitly marked
   inferred.

Every anchored list in `architecture` is checked against the extracted native class
map. The script fails with a non-zero exit if any validation check fails (record
count, unresolved parent/module, missing function size, runtime-name collision,
unresolved Blueprint parent, unresolved data-asset class, unknown architecture
class name).

## Output layout

- `inputs`, `evidence_method`, `validation` — hashes, method and pass/fail counts.
- `module_summary` — counts per module and primary category.
- `native_classes.classes` (533) — `/Script/Bacchus` classes with runtime/record name,
  module, category, tags, parent, inheritance chain, registration offsets/VA,
  thunk records, direct subclasses, linked Blueprints/data assets.
- `chobiscript_classes.classes` (56) — `/Script/ChobiScript` classes.
- `external_base_classes.classes` (51) — engine/plugin ancestors referenced by target
  chains, with module and direct target children.
- `native_structs_and_enums.types` (154) — 103 `BCS_*` structs + 51 `EBCS_*` enums.
- `blueprint_classes.entries` (275) — every cooked Blueprint generated class, direct
  parent, inheritance chain, Blueprint parent chain, owner scope, category, counts.
- `widgets`, `components` — native and Blueprint widget/component rosters.
- `asset_inventory` — IoStore, Blueprint probe and asset probe summaries.
- `architecture` — framework, actors, components, subsystems, UI, abilities/effects,
  scripting/event system, audio, input, data/configuration, layering vs Unreal
  plumbing examples and key inheritance examples.
- `open_questions`, `limitations`.

## Related probe

`tools/ue5/blueprint_probe` generated `analysis/gameplay/blueprint_probe.json`
(CUE4Parse 1.2.2.202612, 4201/4201 packages loaded, 0 failures). See its README.

## Skill items extraction (task b09)

This directory contains the deterministic extractor used to produce
`analysis/gameplay/skill_items.json` for task **b09 — Bar / drink / skill-item
rule research**.

Everything is derived from the original Windows UE5.6 build in
`C:\dgps4-cache\original` (never committed). No iOS-port artifact is read,
referenced, or required.

## Files

| Path | Purpose |
| --- | --- |
| `extract_b09.py` | Self-contained Python parser for the main IoStore container (`.utoc`/`.ucas`), Zen package headers, unversioned property headers, localization tables, and the gameplay data assets. Emits `analysis/gameplay/skill_items.json`. |
| `cue_meta_dump/` | Small C# helper using `CUE4Parse 1.2.2.202612` (`EGame.GAME_UE5_6`, empty type mappings) to resolve package import/export metadata that is awkward to recover from hashed Zen import IDs in pure Python. |
| `meta_targets.txt` | Sorted list of the 157 target asset basenames (62 data assets + 17 localization tables + 10 bar-system assets + 68 skill-effect blueprint classes). |
| `../../analysis/gameplay/skill_items.json` | Generated inventory manifest (source of truth for extracted identifiers, imports, payload hex, localization text, evidence levels, and gaps). |

## Prerequisites

- Python 3.10+ (stdlib only; Oodle is called through `ctypes`).
- .NET SDK 10 for `cue_meta_dump` (NuGet restore of `CUE4Parse 1.2.2.202612`).
- An Oodle data decompression DLL compatible with this build. The local run
  used `oodle-data-shared.dll` from the WorkingRobot/OodleUE
  `2026-06-04-1357` `clang-cl-x64-release.zip` release. The DLL is **not**
  committed (external binary; do not add binaries to the repo). Pass its path
  with `--oodle`.

## Reproduce

Run from the repository root. Paths below are the fleet defaults; change them
if the original cache or Oodle DLL lives elsewhere.

### 1. Build resolved import/export metadata

```powershell
dotnet run --project tools/gameplay/cue_meta_dump/cue_meta_dump.csproj -- `
  "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  "C:\Users\RDP\AppData\Local\Temp\opencode\b09\meta_clean.json" `
  "tools/gameplay/meta_targets.txt"
```

Expected final line: `packages=157 errors=0` (an MSB3246 warning about a
non-managed native DLL in the NuGet package is harmless and was observed in
the local run).

`meta_targets.txt` can be regenerated from the container directory index by
matching basenames:

- `DA_Drink_NNNN` (12), `DA_SkillItemV2_NNNN` (18), `DA_SkillItem_NNNN` (3),
  `DA_FamSkillItem_NNNN` (19), `DA_FamSkillItem_Deck`, `DA_FamTrickCutIn`,
  `DA_DeckTemplateNN` (4), `DA_KeyItem_*` (3), `DA_MainGameRule`
- `DA_LocalizeTextData_*` (17)
- `BP_Drink`, `BP_DrinkPlacementHandler`, `BP_SkillItem`,
  `BP_SkillItemPlacementHandler`, `BP_DrinkEffect_*`, `BP_DrinkResultEffect_*`,
  `SM_DrinkPlane` (10)
- `BP_SkillEffect_*`, `GA_FamSkillEffect_*`, `GA_SkillEffect_*` (68)

### 2. Extract the manifest

```powershell
python tools/gameplay/extract_b09.py `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --oodle "C:\Users\RDP\AppData\Local\Temp\opencode\b09\oodle\bin\oodle-data-shared.dll" `
  --meta "C:\Users\RDP\AppData\Local\Temp\opencode\b09\meta_clean.json" `
  --out "analysis\gameplay\skill_items.json"
```

Expected console output:

- `wrote analysis\gameplay\skill_items.json bytes 363711`
- summary: `drinks=12`, `skill_items_v2=18` (`active=10`, `buff_debuff=8`),
  `skill_items_legacy=3`, `fam_skill_items=19`, `fam_skill_item_deck=1`,
  `fam_trick_cutin=1`, `deck_templates=4`, `key_items=3`,
  `main_game_rule=1`, `bar_system_assets=10`, `effect_catalog_assets=68`,
  `localization_tables=17`, `localization_entries_total=1447`
- `oodle_decompress_calls 68`
- `missing_localization_keys` contains only `SYS_01RUL_10_00` and
  `SYS_01RUL_10_01` (a real data gap; see `extraction_gaps` G3).

The run is deterministic: two runs over the same inputs produced identical
SHA-256 `3310DEFB806711A41C2C00B29E1BE4148F40315BBDF38770F02E006C54199DBE`
(363,711 bytes).

## What the Python parser covers

- Main IoStore `.utoc` (version 8, 5,970 TOC entries, 24,930 compression
  blocks, 5,365 files with paths) and `.ucas` chunk reads; Oodle blocks are
  decompressed through `OodleLZ_Decompress`.
- Zen package headers (name batch, import map, export map, payloads) and
  unversioned property headers (schema property indices + zero masks).
- `DA_LocalizeTextData_*` tables: 15 languages per table, per-entry key and
  strings, trailing 4 zero bytes. `DA_LocalizeTextData_System` spells
  `zh-Hans`/`zh-Hant`/`pt-BR` differently from the other 16 tables; labels are
  canonicalized to the `Drink` table casing while preserving raw labels under
  `localization.language_label_variants`.
- Drink IDs/keys/textures/base+bonus skill imports; V2 skill item IDs, exact
  text-key sets, localized level descriptions, card textures, scripts, media,
  effect blueprint classes, and effect export raw payloads with candidate
  numeric interpretations; legacy 3-item layout (embedded Japanese
  name/description, two GUID strings, texture); FamRule items (keys, names,
  descriptions, ability classes, GA blueprints, icons); deck/template payloads;
  key items; main game rule raw payload and resolved references; bar-system
  assets; skill-effect class catalog.

## Evidence boundaries / known gaps

The full machine-readable list is `extraction_gaps` in
`analysis/gameplay/skill_items.json`. Summary:

- **No `.usmap`/type mappings**: target packages use unversioned properties
  (`PackageFlags 0x80002200`; legacy skill items `0x80042200`). Property names
  and exact types cannot be recovered with CUE4Parse empty mappings; the
  manifest records schema indices, raw payload hex, and candidate scalar
  interpretations only. Field semantics are deliberately not claimed.
- **Main `.pak` v12** was not decoded; only the IoStore container is covered.
- **FamRule 10 localization** (`SYS_01RUL_10_00/01`) is absent from all 17
  localization tables even though `DA_FamSkillItem_0010` references it.
- **Effect semantics** (e.g. 90/30/60, +1..+4/-1..-4, 2.0/3.0) are candidate
  decodes; confirm against `BP_SkillEffect_*` / `GA_FamSkillEffect_*` bytecode
  or runtime tests before treating them as rules.
- **Drink ABV fields** are not decoded from payload bytes; only localized
  rule text mentions specific ABV values (e.g. Water -3, Hellspirytus 9).
---

## EventScript payload decoder (task r02)

`event_script_decoder.py` is a standalone, deterministic Python 3.10+ decoder
(standard library only) for the 126 `CBS_ScriptAsset` EventScript packages. It
parses the unversioned property byte streams captured by task b04 in
`analysis/gameplay/event_scripts.json` using only the derived schema metadata
in `analysis/gameplay/event_command_schema.json` (produced by
`tools/ue5/event_schema_dump`). It does not read game binaries, packages, or a
`.usmap` at runtime and embeds no raw game bytes.

### Run

```powershell
python tools\gameplay\event_script_decoder.py `
  --inventory analysis\gameplay\event_scripts.json `
  --schema analysis\gameplay\event_command_schema.json `
  --out analysis\gameplay\event_scripts_decoded.json `
  --verify-dump "C:\Users\RDP\AppData\Local\Temp\opencode\r02_dump.json" `
  --summary
```

`--verify-dump` and `--summary` are optional; `--asset <substring>` decodes a
subset for debugging. The oracle dump is produced outside the repo by
`tools\ue5\event_schema_dump` (see its README) and is not committed.

### Output

Schema `dgps4.event_script_decoded/1`, committed at
`analysis/gameplay/event_scripts_decoded.json` (3,447,156 bytes, SHA-256
`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`):

- `counts` / `errors` / `verification`: 126 assets, 6,547/6,547 exports,
  6,541 properties, 0 failed exports, 0 errors. All 6,547 exports end with the
  expected four zero bytes (`trailing_bytes_stripped` 26,188).
- `assets[]`: `asset_path`, category/directory metadata, `root_export_index`,
  `execution_order_export_indices`, `execution_order_names`, and `exports[]`
  with `export_index`, `name`, `class_name`, `outer_export_index`,
  `top_level_order`, `is_root`, and ordered `properties[{name, type, value}]`.
- Values are typed JSON: numbers/bools/strings, `FText` objects
  (`flags`, `history_type`, `table_id`, `key`, `source_string`,
  `localized_string`), enum strings (`Enum::Value`), `{package_index, name}`
  object references (`export_index = package_index - 1`), and
  `{"instanced_struct": {"properties": {...}}}` payloads.
- Coverage of the observed 215 classes: 1 root (`CBS_ScriptAsset`), 173 command
  classes (6,054 exports: 12 `CBS_Command_*`/3,183 + 157
  `BCS_ChobiCommand_*`/2,854 + 4 `BP_ChobiCommand_*_C`/17), and 41 condition
  classes (367 exports: 3 `CBS_Condition_*`/130 + 38
  `BCS_ChobiCondition_*`/237). All 215 classes exist in the schema; 0 unknown.

Observed verification run: `[verify] checked_exports=6547
checked_properties=6541 mismatches=0`; decoded output SHA-256 matches the
committed 3,447,156-byte JSON above. The clean-room C++ loader/VM in
`src/story/` consumes this decoded JSON directly.

### Limitations

- The companion `EventSchemaDump` oracle and the generated `.usmap` are
  external prerequisites for `--verify-dump`; only the schema catalog and the
  decoded output are committed.
- `FText` payloads remain `StringTableEntry` references; localization happens
  at runtime via the text tables.
- All observed payloads decode (0 unknown classes/properties). At r02 time 132
  of the 173 command classes had no typed handler yet; task r27 classifies 128
  of them and leaves 4 explicit unknowns (see below).

## EventScript typed command handlers (task r27)

`classify_event_commands.py` derives the r27 command-handler catalog and C++
descriptor table deterministically from the committed decoded payloads
(`analysis/gameplay/event_scripts_decoded.json`) and schema metadata
(`analysis/gameplay/event_command_schema.json`). It reads no game binaries or
raw payload bytes.

```powershell
python tools\gameplay\classify_event_commands.py --summary
python tools\gameplay\classify_event_commands.py --check
```

Committed outputs:

- `analysis/gameplay/event_command_handlers.json` (`dgps4.event_command_handlers/1`,
  159,818 bytes, SHA-256
  `f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691`):
  per-class status/evidence for all 173 command classes, plus summary counts
  and source SHA-256 hashes.
- `src/story/include/dg/story/command_handlers.hpp` and
  `src/story/src/command_table.cpp` (generated C++ descriptor table consumed by
  `ScriptVm`).

Classification result:

- **Before r27:** 41 typed classes (37 typed-event emitters + 4 silent control
  classes) and 132 generic classes (741 exports).
- **After r27:** 169 typed classes (165 typed-event emitters + 4 silent
  controls) and 4 explicit unknown generic classes (17 exports). 128
  `BCS_ChobiCommand_*` classes with mapped schema entries became typed events
  (724 exports, 285 field descriptors). Each event kind is the snake_case class
  suffix; fields are normalized snake_case schema properties:
  - `raw`: decoded JSON value copied unchanged (bool `bFoo` -> `foo`);
  - `struct_summary`: `InstancedStruct`/`GameplayTag` -> path/tag summary
    string;
  - `text`: raw `FText` object plus `<field>_key`;
  - `enum_suffix`: `Enum::Value` -> `Value` (non-string values copied raw).
- **Explicit unknowns (kept as generic `command` events):**
  `BP_ChobiCommand_AddCoinBattleWin_C` (4 exports),
  `BP_ChobiCommand_HideCoinUI_C` (6),
  `BP_ChobiCommand_HideSelectGlassGuide_C` (4),
  `BP_ChobiCommand_ShowSelectGlassGuide_C` (3). All four have schema
  `mapped=false` and zero observed properties in every decoded export, so their
  events carry the raw `properties` plus `category: "unknown"`,
  `schema_mapped: false`, and the catalog's `unknown_reason`.
- Typed and unknown-generic handlers preserve the r02 `Wait` rule: when `Wait`
  is true, the first positive numeric value among `Duration`, `FadeSeconds`,
  `MaxWaitSeconds`, `Seconds` enters a timer wait; otherwise they continue.
  `Wait` is only observed true for 4 `HideComicBlackOut` exports
  (`CS_EVENT_090_00` #18/#19 and `CS_EVENT_END02_00` #32/#33).

## Search mode research (task b10)

- `extract_search_mode.py` - stdlib-only deterministic extractor for the Search
  mode inventory and rules. It reads the cooked package JSON export
  (`cooked_json`, produced by `tools/ue5/cooked_json_export`) and writes
  `analysis/gameplay/search_mode.json` (schema `dgps4.search_mode.v1`).
- Covers the 27 Search event scripts (full command trees, 1,897 command
  nodes), 19 referenced event scripts (18 present; `CS_EVENT_060_00` missing),
  9 core + 10 related UI widgets, 14 interact-point DataAssets, 30 map interact
  actors, 9 key-item packages, 5 GameLevel DataAssets, 17 tips, 54 souls, 76
  audio packages, 11 movie media sources, 10 materials/post-process assets,
  player/camera/input/targeting metadata, maps, and 17 localization tables
  (672 referenced tokens, 646 resolved, 26 unresolved Base placeholders).
- The narrative report (flow, rules, evidence labels, gaps, required-assets
  checklist) is `docs/gameplay/search_mode.md`.

```powershell
python tools\gameplay\extract_search_mode.py `
  --export-root C:\dgps4-cache\extracted\cooked_json `
  --out analysis\gameplay\search_mode.json
```

Output is byte-identical across runs: 1,358,834 bytes, SHA256
`C01D12EA01316188477FBEA66C5810819DA440B4541FCD19596EE76FF21AF7A6`.
`--quiet` suppresses the summary line; only `cooked_json` is read (no original
binaries or media are copied into the repo).

## Fam runtime manifest (task g04)

- `build_fam_runtime_manifest.py` - stdlib-only deterministic reducer that
  compacts b11/b17 `analysis/gameplay/fam_animations.json` (3,088,333 bytes,
  SHA-256 `08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c`)
  into `analysis/gameplay/fam_runtime_manifest.json` (schema
  `dgps4.fam-runtime.v1`, 159,754 bytes, SHA-256
  `6ee56b2c18e2d5f3edf9428ce651373370785d8013b43f420f96dfa3a2ac673d`).
- Task b17 also adds `fam_b17_probe.py` (133 manifest/native/evidence checks;
  disassembles original Shipping constructors/evaluators/comparators in
  `C:\dgps4-cache\original` without committing it) and `fam_chooser_eval.py`
  (stdlib evaluator for `CT_MovieSource_Fam_V3`/`_Demo`, 143/143 self-test
  vectors). Narrative doc: `docs/gameplay/fam_runtime.md`.
- Carries 72 animation DataAssets (62 d11 media-backed + 10 PaperFlipbook),
  54 media sources, 30 flipbooks (764 frames), the
  `CS_Battle_FamRule_CutIn` command-tree reconstruction (entry wait 0.33 s,
  sound switch, fullscreen movie / in-scene cut-in branch, trailing
  `FamTableLevel` check), 9 trick cut-in flipbooks, 19 skill items with their
  `CutInCategory`, the `CT_MovieSource_Fam_V3` chooser rows as ordered DA lists,
  and 20 explicit `gaps` entries for data that is absent or not decoded in the
  cooked assets (Blueprint bytecode, curve keys, audio/movie payloads, ...).
- Skill items with no `CutInCategory` property normalize to `"None"` (items
  0005, 0010, 0018).

```powershell
python tools\gameplay\build_fam_runtime_manifest.py
python tools\gameplay\build_fam_runtime_manifest.py --check
```

`--check` exits non-zero if the committed manifest is stale. The C++17 runtime
consuming it lives in `src/gameplay/fam_manifest.cpp`,
`src/gameplay/fam_runtime.{h,cpp}` (target `dg_fam_runtime`, alias
`dg::gameplay::fam`) with host tests in `tests/test_fam_*.cpp`
(`dg_fam_runtime_tests`).

## EventScript opcode/handler catalog (task p54)

Deterministic reference catalog for all 126 cooked `CBS_ScriptAsset` EventScript
packages, generated solely from committed derived artifacts (no original binaries
or raw media required):

- `build_eventscript_catalog.py` - builds `analysis/gameplay/eventscript_catalog.json`
  and `docs/gameplay/eventscript_catalog.md`; `--check` verifies byte-identical
  output against the committed artifacts.
- `validate_eventscript_catalog.py` - independent validator that re-decodes every
  raw export payload from `analysis/gameplay/event_scripts.json` with
  `event_script_decoder.py`, compares against the committed decoded oracle, and
  checks all counts, classes, references, defaults, BP bytecode summaries,
  anomalies, exe links and Markdown coverage. Exit codes: 0 pass, 1 validation
  failure, 2 missing/malformed artifact or usage error; `--json` emits machine
  output.
- `build_eventscript_exe_links.py` - builds `analysis/gameplay/eventscript_exe_links.json`
  from the p38 handler index, p09 interim vtables, `classes.json` and the original
  shipping executable (255 native class links, 101,988 B, SHA-256
  `653beb0fa505d78e24a702a87c0edf12ec6fdcb0e144c8efc9ee9f2e8eb24897`).
- `tests/gameplay/test_eventscript_catalog.py` - stdlib unittest baseline,
  CLI/exhaustive negative corruption tests and BP/switch-pattern assertions.

Committed results:

- `analysis/gameplay/eventscript_catalog.json` - schema
  `dgps4.eventscript_catalog/1`, 3,283,013 B, SHA-256
  `d095c8ce26bb6ffb6b80d722bfbe68397e4f39d6d31dbc7ca2353be02d222d96`.
- `docs/gameplay/eventscript_catalog.md` - 153,129 B, SHA-256
  `102d7407b1a20da8f304f1d643ccdb62bd5420baafdfbb9c7a755dce1efe693f`.
- 126 scripts / 6,547 exports (126 roots + 6,054 commands + 367 conditions) /
  6,541 serialized properties; 173 command classes (BCS 157, CBS 12, BP 4) and
  41 condition classes (BCS 38, CBS 3); 6,421 resolved object references
  (strict bijection over non-root exports); 1,108 `FText` occurrences (1,107
  `StringTableEntry` + 1 `Base`) across 9 tables / 773 distinct `table:key`.
- 4 unknown Blueprint command classes / 17 exports in 10 scripts (zero serialized
  properties, no native handler); their K2 bytecode is in
  `analysis/gameplay/event_bp_command_bytecode.json` (schema
  `dgps4.bp_command_bytecode/1`, 6 packages, 12 functions, 121 expressions,
  127,658 B, SHA-256
  `ac288fc0b5abd1832ccd1461e27c5a348a4b1eeda0b19006a73db70229ea3031`).
  2 unused cooked BP packages (`HideLetterBox`/`ShowLetterBox`).
- 1 unresolved `RunScript` target (`Search/CS_Serach_ConfirmFinishSearch`
  export 44 -> absent `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`);
  2 backward jumps in `Event/EVENT_230/CS_EVENT_230_00` (exports 126/127);
  10 Switch/Case anomaly records (pattern-tagged: `result_index_with_default`,
  `other_conditions_with_default`, `mixed_result_index_and_other_conditions`,
  `result_index_only`).
- 18 native constructor default records (Wait ctor `0x14448f1b0`, Weight ctor
  `0x14448f210`), 11 case studies, 210 classes with never-serialized properties.

```powershell
python tools\gameplay\build_eventscript_catalog.py --check
python tools\gameplay\validate_eventscript_catalog.py
python -m unittest tests.gameplay.test_eventscript_catalog -v
```
