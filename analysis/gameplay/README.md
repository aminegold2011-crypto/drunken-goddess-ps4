# Extracted gameplay data (task e08)

Portable, deterministic JSON extracts of the original Windows UE5 build's
gameplay DataAssets, DataTables, localization tables, event scripts, audio cue
metadata and UI metadata. Produced by `tools/gameplay/GameplayExtractor` from
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`; no original game files are
committed.

- Root: `analysis/gameplay/extracted/`
- Files: **60** (59 data/report files + `index.json`), **4,656,493 bytes**
- Manifest: `index.json` (`schemaVersion: 1`), SHA-256
  `6d350becf6a20e71068dd5af0510c194a49f8438e65943dbca5d38da901e0bad`
- Coverage: **3,651 / 3,651** `/Game/Bacchus` `.uasset` packages scanned
  (`loadFailures=0`, `rootUnavailable=0`), **1,294** in-scope records, **368**
  packages with CUE4Parse decode logs (all listed in `undecodable_assets.json`).

## Reproduce

Prerequisites:

- Original cache populated with `python bin\ps4-fetch.py ensure` (default
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`).
- .NET 10 SDK (built here with SDK 11.0.101 targeting `net10.0`) and NuGet
  package `CUE4Parse 1.2.2.202612` (restored by `dotnet build`).
- The `.usmap` mapping is generated on first run from the original shipping
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` via CUE4Parse
  `UsmapGenerator` and cached at
  `%TEMP%\dgps4_gameplay_<hash>.usmap` (not committed). Pass `--usmap` to
  reuse an existing mapping.
- Python 3.10+ (standard library only) for validation.

Full build, clean re-extract and validation:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\run_extract.ps1
```

Or directly:

```powershell
dotnet build tools\gameplay\GameplayExtractor\GameplayExtractor.csproj -c Release
dotnet run -c Release --no-build --project tools\gameplay\GameplayExtractor\GameplayExtractor.csproj -- `
  --original "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK" `
  --out analysis\gameplay\extracted --clean
python tools\gameplay\validate_extracted.py --root analysis\gameplay\extracted
```

Verified deterministic: the previous full rebuild/re-extract to a temp
directory produced 60/60 byte-identical files against this directory (and
`run_extract.ps1` reproduces the same tree). `validate_extracted.py` runs
**11,778 checks** covering manifest hashes, counts, canonical shapes, local and
external references, localization completeness, known gameplay values,
scripts, audio, UI, undecodables and inventory. The only build warning is
MSB3246 for a native DLL shipped inside CUE4Parse (0 errors).

## Directory layout and categories

| Category | Records | File(s) |
| --- | ---: | --- |
| `audio_cues` | 890 | `audio/cues.json` |
| `audio_sound_cues` | 5 | `audio/sound_cues.json` |
| `audio_sound_system` | 11 | `audio/sound_system.json` |
| `character_setup` | 5 | `data/character_setup.json` |
| `characters` | 2 | `data/characters.json` |
| `chobi_asset_table` | 1 | `data/chobi_asset_table.json` |
| `curves` | 6 | `data/curves.json` |
| `data_tables` | 3 | `data/tables/DT_PlayerLevelStatus.json`, `data/tables/DT_StaffRoll.json`, `data/tables/DT_StaffRoll_Ending.json` |
| `deck_templates` | 4 | `data/deck_templates.json` |
| `drinks` | 12 | `data/drinks.json` |
| `event_scripts` | 127 | `event_scripts/{battle,comic,event,fam_anim,menu,script_assets,search,title,trick}.json` |
| `fam_animations` | 72 | `data/fam_animations.json` |
| `fam_mouth_table` | 1 | `data/fam_mouth_table.json` |
| `fam_skill_deck` | 1 | `data/fam_skill_deck.json` |
| `fam_skills` | 19 | `data/fam_skills.json` |
| `fam_trick_cutin` | 1 | `data/fam_trick_cutin.json` |
| `game_levels` | 5 | `data/game_levels.json` |
| `interact_points` | 14 | `data/interact_points.json` |
| `key_items` | 3 | `data/key_items.json` |
| `level_looks` | 3 | `data/level_looks.json` |
| `main_game_rule` | 1 | `data/main_game_rule.json` |
| `nega_pulse` | 1 | `data/nega_pulse.json` |
| `skill_items` | 21 | `data/skill_items.json` |
| `souls` | 54 | `data/souls.json` |
| `text_tables` | 17 | `text/DA_LocalizeTextData_*.json` (17 tables, 1,447 keys) + `text/index.json` |
| `tips` | 1 | `data/tips.json` |
| `ui_asset_index` | 214 | `ui/ui_asset_index.json` |
| `ui_comic_movies` | 11 | `ui/comic_movies.json` |
| `ui_staff_rolls` | 3 | `ui/staff_rolls.json` |
| `reports` | 0 | `inventory.tsv`, `references_report.json`, `undecodable_assets.json` |

Class-to-category mapping is implemented in `Classify()` in
`tools/gameplay/GameplayExtractor/Program.cs`. Highlights:

- `BCS_MainGameRuleDataAsset` (1), `BCS_DrinkDataAsset` (12),
  `BCS_DrinkDeckTemplateDataAsset` (4), `BCS_SkillItemDataAsset` (21),
  `BCS_FamSkillItemDataAsset` (19), `BCS_SkillItemDeckDataAsset` (1),
  `BCS_FamTrickCutInDataAsset` (1), `BCS_SoulDataAsset` (54),
  `BCS_KeyItemDataAsset` (3), `BCS_GameLevelDataAsset` (5),
  `BCS_InteractPointDataAsset` (14), `BCS_NegaPulseDataAsset` (1),
  `BCS_TipsDataAsset` (1), `BCS_DrinkerDataAsset` (2).
- `character_setup` holds `BCS_SearchModeCharacterDataAsset`,
  `BCS_AbilitySet`, `BCS_InputConfig`,
  `BCS_BartenderSelectGlassAlgorithmDataAsset`,
  `SIB_SteamInputActionMappings`.
- `BCS_FamAnimationDataAsset` (83 total): 72 under `data/fam_animations.json`;
  the 11 under `/Game/Bacchus/Art/UI/Comic/Movie/` go to `ui/comic_movies.json`.
- `BCS_ChobiAssetTable` (1), `BCS_FamMouthDataAsset` (1),
  `BCS_StaffRollDataAsset` (3; `ui/staff_rolls.json`),
  `BCS_LevelLookDataAsset` (3), `CurveFloat`/`CurveVector` (6).
- `LocalizeTextData` (17), `DataTable` (3), `CBS_ScriptAsset` (126) +
  `BCS_EventScriptDataAsset` (1, `script_assets.json`).
- Audio subtree (`/Game/Bacchus/Audio/`): `SoundWave` (890, `audio/cues.json`),
  `SoundCue` (5), and 11 `SoundClass`/`SoundMix`/`SoundAttenuation`/
  `SoundSubmix`/submix preset assets (`audio/sound_system.json`).
- `ui/ui_asset_index.json` is an inventory of all 214 `/Game/Bacchus/Art/UI`
  `.uasset` packages (`asset`, `rootClass`, `exports`, `rootProperties`,
  `decoded`, `warningCount`); widget/blueprint bytecode is out of scope.

## File formats

All content JSON is compact single-line JSON with a trailing newline, except
`index.json` which is pretty-printed. Strings are UTF-8.

### `index.json` (manifest)

Pretty-printed. Keys:

- `schemaVersion`: `1`
- `generator`: `{name, version, runtime, engineVersionGame, mappings}`
- `source`: game/exe/paths plus `mountedFiles: 9998`, `bacchusUassets: 3651`
- `stats`: scan and category counts (e.g. `inScopeAssetCount: 1294`,
  `genericScopeRecords: 258`, `writtenFilesIncludingManifest: 60`)
- `bacchusRootClassCounts`: histogram of root cooked classes over all 3,651
  `/Game/Bacchus` packages (164 classes)
- `categories`: `{category: {recordCount, files[]}}`
- `files`: `{relativePath: {category, recordCount, bytes, sha256}}` for all 59
  non-manifest files (self-authenticating hashes)
- `references`, `undecodableReport`, `inventoryFile`, `canonicalization`

### Asset wrapper files

`data/*.json`, `audio/*.json`, `ui/comic_movies.json`, `ui/staff_rolls.json`,
`event_scripts/*.json` (except per-file categories below) share:

```json
{"category": "drinks", "assetCount": 12, "assets": [ /* records */ ]}
```

`assets` is sorted by asset path. Each record has:

- `asset`: `/Game/...` package path
- `className`: cooked root class
- `name`: root export name
- `exportIndex`: root export index in the package
- `properties`: canonicalized root tagged properties
- `objects` (optional): map of non-root export index string to
  `{name, className, outer?, properties?, ...}` for scripts, sound cues,
  animation assets and other multi-export packages
- `decodeWarningCount` / `decodeWarnings` (optional): child-export decode
  errors captured while the root still decoded
- SoundWave records (`audio/cues.json`) additionally carry:
  - `audio`: `{looping, channels, sampleRate, durationSeconds, totalSamples,
    soundGroup, soundClass, audioCategory, format?, dataBytes?}`
  - `stream`: `{format, chunks, dataBytes, audioDataBytes, sampleFrames,
    lastChunkSeekFrame?, bulkDataPayloadBytes?}`
  - `audioCategory` (derived from `/Bacchus/Audio/<Category>/...`),
    `envelopePointCount` (replaces raw waveform preview array),
    optional `rawDataBytes`, `compressedFormatData`, `subtitles`.
  Raw audio bytes are never included.
- `BCS_EventScriptDataAsset` in `event_scripts/script_assets.json` uses the
  same record shape (with `objects`).

### Per-asset tables

`data/tables/DT_*.json` (one file per table):

```json
{"asset": "/Game/...", "className": "DataTable", "name": "DT_PlayerLevelStatus",
 "exportIndex": 0, "rowStruct": "BCS_PlayerLevelTableRow", "rowCount": 20,
 "rows": {"1": {"XPToThisLevel": 0, "...": "..."}}}
```

- `DT_PlayerLevelStatus.json`: 20 rows (`BCS_PlayerLevelTableRow`)
- `DT_StaffRoll.json`: 1,181 rows (`BCS_StaffRollRow`; columns `Left`, `Center`,
  `Right`; 1,126 non-empty, 1,099 left / 13 center / 1,113 right)
- `DT_StaffRoll_Ending.json`: 183 rows (`BCS_StaffRollRow`; 85 non-empty)

### Text tables

`text/<TableName>.json` (one per `LocalizeTextData` asset):

```json
{"asset": "/Game/...", "className": "LocalizeTextData", "name": "...",
 "exportIndex": 0, "languages": ["ja", "en", "..."], "entryCount": 200,
 "entries": [{"key": "SYS_...", "texts": {"ja": "...", "...": "..."}}]}
```

- 17 tables, 1,447 total keys, 15 languages each, zero length mismatches.
- Entry order and language order are preserved exactly as stored in the
  asset. 16 tables use lowercase `zh-hans`, `zh-hant`, `pt-br`;
  `DA_LocalizeTextData_System` stores `zh-Hans`, `zh-Hant`, `pt-BR` and the
  extractor preserves that casing.
- `text/index.json`: `{category, languageOrder, totalKeys, tables: [{asset,
  file, keyCount, languages, lengthMismatches}]}`.
- 14 tables are referenced by extracted assets; `DA_LocalizeTextData_DEMO`,
  `DA_LocalizeTextData_Help` and `DA_LocalizeTextData_Trophy` are not
  referenced from extracted properties.

### `inventory.tsv`

Tab-separated, header row, one line per `/Game/Bacchus` `.uasset` (3,651 rows)
sorted by asset path. Columns:

`asset`, `root_class`, `exports`, `root_properties`, `scope`,
`warning_count`, `first_log`

`scope` is one of the category names above (`sound_waves` and `sound_cues` are
in-scope scopes that are serialized under `audio_cues` and
`audio_sound_cues` respectively) or `out-of-scope` (2,357 rows).

### `references_report.json`

Unique external asset references collected from canonicalized properties and
subobject templates, resolved against the mounted original file list:

- `summary`: 717 unique references — 705 `.uasset` packages, 9 `.umap` maps,
  0 other content/engine paths, 3 unresolved
- `unresolved`: `/Engine/EngineResources/Black`,
  `/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00`,
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`
- lists: `unresolved`, `resolvedToUassetPackages`, `resolvedToUmapMaps`,
  `resolvedToOtherContentOrEnginePaths`

Every external `asset` reference nested in extracted `properties`/`objects`
(2,734 occurrences) is present in one of these lists.

### `undecodable_assets.json`

- `summary` counts, `notes`
- `inScopeIssues` (44):
  - 41 `root_ok_with_child_warnings` — root/data properties decoded, but
    child/subobject exports logged CUE4Parse errors (scripts, animation data,
    skill items; messages included)
  - 2 `empty_root_properties` — root decoded without errors but has zero
    tagged properties:
    `/Game/Bacchus/Gameplay/Character/Fam/DA_Fam_SelectGrassAlgorithm`
    (`BCS_BartenderSelectGlassAlgorithmDataAsset`) and
    `/Game/Bacchus/Gameplay/Character/Player/Data_AbilitySet_Player`
    (`BCS_AbilitySet`). `note` explains that defaults may be native; verify
    before relying on them.
  - 1 `root_decode_failed` —
    `/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch`
    (`BCS_SearchModeCharacterDataAsset`) with CUE4Parse
    `Could not read ... [ParserException]` message preserved in `messages`.
- `allBacchusPackagesWithDecodeLogs` (368): every `/Game/Bacchus` package that
  emitted at least one decode log, with `asset`, `rootClass`, `rootName`,
  `rootDecodeFailed`, `messages`. 296 root failures (144
  `BlueprintGeneratedClass`, 88 `StaticMesh`, 60 `WB_*` widget graphs, 2
  `LevelSequence`, 1 `CameraRigAsset`, 1 `BCS_SearchModeCharacterDataAsset`);
  4 `BlueprintGeneratedClass` packages have child-only warnings.

## Canonicalization rules

Implemented in `tools/gameplay/GameplayExtractor/Canonicalizer.cs` and also
recorded in `index.json.canonicalization`:

- **FText**: `{table, key}` for localized table references, `{literal}` for
  inline string literals, `{text}` for culture-invariant strings, `null` for
  empty FText.
- **Asset references**: `{asset: "/Game/..."}` for root asset references;
  `{asset, export?, class?, name?}` for non-root external object references;
  `{$ref: "#/objects/N"}` or `{$ref: "#"}` for same-package exports.
- **Soft object paths**: `{asset, subPath?}`.
- **Gameplay tags**: flattened dotted tag strings.
- **Maps**: ordered arrays of `{Key, Value}` entries.
- **Enums**: `EnumName::Value` strings.
- **Objects**: per-record map keyed by export index string; local refs use
  `#/objects/<index>`.
- **SoundWave**: `CookedEnvelopeTimeData` replaced by `envelopePointCount`;
  raw audio chunks omitted.

## Limitations and next steps

- Child-export decode warnings (`root_ok_with_child_warnings`, 41 in-scope;
  368 packages total) come from CUE4Parse limitations on BlueprintGeneratedClass
  and widget bytecode; root/data properties are complete, but Blueprint
  function bodies are not reconstructed.
- `Data_PlayerSearch` root decode fails in CUE4Parse; its properties are not
  available in the extract. `DA_Fam_SelectGrassAlgorithm` and
  `Data_AbilitySet_Player` have empty tagged properties and may rely on native
  class defaults.
- 2,357 `/Game/Bacchus` packages are out of scope (textures, meshes, maps,
  materials, blueprints, widget assets, animation sequences, etc.) and only
  appear in `inventory.tsv`; `ui/ui_asset_index.json` indexes the 214 UI
  packages.
- Raw audio data is intentionally not extracted; use the `audio`/`stream`
  metadata and the original `.uasset`/`.ucas` chunks for decoding.
- Tools: `tools/gameplay/README.md` documents the extractor, validator and
  the b02 census tool.
