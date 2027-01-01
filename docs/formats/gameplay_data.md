# Compiled gameplay datasets (`dgps4.gameplay.*/1`)

Status: implemented by `tools/assets/compile_gameplay_data.py` (task `x05`, owner
agent-26). This document describes the deterministic, clean-room runtime
datasets compiled from the `e08` gameplay extracts and the `b02` gameplay
data-asset census, their index and asset fragment, and how they are validated
through `tools/assets/build_manifest.py`.

No original game files, executables, media, archives, or iOS-port artifacts
are read or embedded by this pipeline. Every payload is derived JSON under
`data/gameplay/`, generated only from committed clean-room sources.

## 1. Inputs and verification

The compiler reads exactly two inputs and verifies both before emitting
anything:

| Input | Path | Identity |
| --- | --- | --- |
| `e08` extracted gameplay JSON | `analysis/gameplay/extracted/` (60 files, 59 indexed + `index.json`) | `index.json` SHA-256 `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56` |
| `b02` data-asset census | `analysis/gameplay/data_assets.json` (406 inventory rows) | SHA-256 `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576` |

Verification gates (`gameplay_compile/common.py:Inputs`):

- `index.json` must have `schemaVersion == 1` and exactly 59 indexed files
  across the 30 expected categories; per-category record counts must match
  `EXPECTED_CATEGORY_COUNTS`; declared file lists must agree with
  `index.files`.
- The on-disk file set under the extracted root must equal the indexed set
  plus `index.json` (missing files and unexpected extra files fail with
  `e08 extracted directory drift`).
- Every indexed file is re-hashed: byte size, SHA-256 and `recordCount` (where
  declared) must match `index.json`.
- `e08` `stats` must keep the fixed counts (`dataTables: 3`,
  `localizeTables: 17`, `eventScripts: 127`, `soundWaves: 890`,
  `soundCues: 5`, `soundSystemAssets: 11`).
- Localization tables must contain 17 tables, 1,447 distinct keys, the exact
  15-language order (`ja, en, zh-hans, zh-hant, ko, fr, de, pl, ru, pt-br,
  es, es-419, it, tr, th`), no duplicate keys, and no missing/extra language
  per entry.
- The census must keep schema `dgps4-gameplay-data-assets-v1`,
  `summary.data_asset_like_total == 406`, exactly 406 inventory rows, required
  row fields, and unique `package_name` values.
- Compilation is all-or-nothing: on any `CompileError` the CLI exits 1, prints
  `error: ...` to stderr, writes no dataset, index or fragment, and emits
  nothing on stdout.

## 2. Command line

```powershell
# Regenerate data/gameplay/*.json, data/gameplay/index.json and the fragment
python tools\assets\compile_gameplay_data.py

# Rebuild in memory and verify existing outputs byte-for-byte (writes nothing)
python tools\assets\compile_gameplay_data.py --check
python tools\assets\compile_gameplay_data.py --check --json

# Alternate locations
python tools\assets\compile_gameplay_data.py `
  --extracted analysis\gameplay\extracted `
  --census analysis\gameplay\data_assets.json `
  --out-dir $env:TEMP\x05_out `
  --index $env:TEMP\x05_out\index.json `
  --fragment $env:TEMP\x05_out\gameplay_fragment.json
```

`--check` rebuilds everything in memory, compares all 25 dataset files, the
index and the fragment byte-for-byte, and reports missing files, byte drift,
and unexpected extra `*.json` files in `--out-dir` (exit 1, one `error:` line
per problem). `--json` prints a single machine-readable summary.

Related commands:

```powershell
python tests\assets\test_compile_gameplay_data.py -v

python tools\assets\build_manifest.py `
  --fragment analysis\gameplay\gameplay_fragment.json `
  --out $env:TEMP\x05_manifest\manifest.json `
  --generated-utc 2026-12-29T00:00:00Z --verify --no-jsonschema --json

python tools\ps4\validate_asset_manifest.py `
  $env:TEMP\x05_manifest\manifest.json --root $env:TEMP\x05_manifest `
  --verify-payloads --no-jsonschema
```

## 3. Outputs

25 datasets plus `data/gameplay/index.json` (26 JSON files, 4,028,315 bytes)
and `analysis/gameplay/gameplay_fragment.json`:

| Name | Payload | Schema | Residency | Priority | Bytes | SHA-256 |
| --- | --- | --- | --- | --- | ---: | --- |
| `asset_census` | `data/gameplay/asset_census.json` | `dgps4.gameplay.asset_census/1` | preload | 50 | 450339 | `d6cd968f5fc1ce3d3158471839102b168967577a2a1a1f6697e2fada2f8bdae5` |
| `audio_metadata` | `data/gameplay/audio_metadata.json` | `dgps4.gameplay.audio_metadata/1` | preload | 34 | 578734 | `c2f3c9e6a9a647e5638ac1735ddf2a022c8f66657a8ee69853f519ef51ba38a2` |
| `bar_rules` | `data/gameplay/bar_rules.json` | `dgps4.gameplay.bar_rules/1` | preload | 26 | 5404 | `d2aca2308614e02492b70e1f1d53db882273270802b92a0df1170df90355061e` |
| `chobi_assets` | `data/gameplay/chobi_assets.json` | `dgps4.gameplay.chobi_assets/1` | preload | 36 | 1506 | `c9e5d0a2da09c11a5ec6b3417b85f1984a6a83602879df1a6216ded3435c73db` |
| `config` | `data/gameplay/config.json` | `dgps4.gameplay.config/1` | resident | 4 | 8675 | `6e3e8cdd3e1d62ce2f79d9c229f50eaa1f0985d52f7968623a808b4eac521019` |
| `curves` | `data/gameplay/curves.json` | `dgps4.gameplay.curves/1` | preload | 36 | 4320 | `7e9109bc5a215ce52e22dcac87064a85ca24f82c22f9cc3b22f83689ac86abf3` |
| `decks` | `data/gameplay/decks.json` | `dgps4.gameplay.decks/1` | preload | 22 | 1624 | `606a3be3e3055ca57e69fb6a9e1d865fdae2fd7d5d8bcba1ee66a96af439e30b` |
| `diagnostics` | `data/gameplay/diagnostics.json` | `dgps4.gameplay.diagnostics/1` | preload | 50 | 142805 | `baf2c3ce9e435bb156940ed0be18647f25af1c8ceb6bba3242b06c8e5d988b5b` |
| `drinks` | `data/gameplay/drinks.json` | `dgps4.gameplay.drinks/1` | preload | 20 | 9456 | `597694c3f56fd0c8ee02516890844204175fb85cfc4a7db3614a7f7418baf821` |
| `fam_animations` | `data/gameplay/fam_animations.json` | `dgps4.gameplay.fam_animations/1` | preload | 36 | 67610 | `ac551a13b054b918d30c05162bed8e561a2fc45a2d2bcd1609d2fb91f3e9fdc2` |
| `fam_mouth_table` | `data/gameplay/fam_mouth_table.json` | `dgps4.gameplay.fam_mouth_table/1` | preload | 36 | 13822 | `7adb5747c8fd1989f803cbcaf15a2abe0a70d5dabb0d93de3da47233f8baa20c` |
| `fam_rules` | `data/gameplay/fam_rules.json` | `dgps4.gameplay.fam_rules/1` | preload | 20 | 30122 | `8f66b12ccbd21f9230068e0db96036a62b0cdab409545e7088b668d44911e8a9` |
| `level_looks` | `data/gameplay/level_looks.json` | `dgps4.gameplay.level_looks/1` | preload | 36 | 2491 | `84ecc5dbd6f5c38e9c1d93de1dc1ca6cf6f69addcbb2add019b009f404a9f215` |
| `levels` | `data/gameplay/levels.json` | `dgps4.gameplay.levels/1` | preload | 24 | 31352 | `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e` |
| `localization_keys` | `data/gameplay/localization_keys.json` | `dgps4.gameplay.localization_keys/1` | preload | 30 | 101397 | `b08ac7f84d97e58056e6687636737f65c7e57269b30902742f3fecdb5b003714` |
| `nega_pulse` | `data/gameplay/nega_pulse.json` | `dgps4.gameplay.nega_pulse/1` | preload | 36 | 1004 | `dfc98491999212e4886f12fbfc62912a3a1265bbcd376d30766760d1ca87bfbe` |
| `r03_bundle` | `data/gameplay/r03_bundle.json` | `dgps4.gameplay.r03_bundle/1` | preload | 60 | 364372 | `ac94e0f7ea11d323609e6e1d33f49d458de65aca478de3671812e2a5c91cf8c8` |
| `scoring` | `data/gameplay/scoring.json` | `dgps4.gameplay.scoring/1` | preload | 22 | 4235 | `5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea` |
| `script_metadata` | `data/gameplay/script_metadata.json` | `dgps4.gameplay.script_metadata/1` | preload | 32 | 379214 | `95829a6a84a36672ce5fd2f5fe4c0e33a3750c9f33b40fbca0d7ca54f82ef21b` |
| `search_mode` | `data/gameplay/search_mode.json` | `dgps4.gameplay.search_mode/1` | preload | 26 | 13958 | `ead5c46df23b6f9ff9e9a4ef10887ec0450b598f65bf117b93b20f608e7449bd` |
| `skill_items` | `data/gameplay/skill_items.json` | `dgps4.gameplay.skill_items/1` | preload | 20 | 55156 | `d50503484e060094f6188b1bed39f99c510de87b328f9321218a6af2e42d78b2` |
| `souls` | `data/gameplay/souls.json` | `dgps4.gameplay.souls/1` | preload | 24 | 72380 | `4f308eaf0b5e4bb79f86c37ae8895904c4897029e5272cdec61d5de090a75ed6` |
| `text` | `data/gameplay/text.json` | `dgps4.gameplay.text/1` | preload | 30 | 1500726 | `10ef04679e05efc51d7cfcd814fd539b1264a37bc20f264367833fcb8cbdbd5f` |
| `tips` | `data/gameplay/tips.json` | `dgps4.gameplay.tips/1` | preload | 36 | 4329 | `4e5f9be80fabcfb77a01d2ac971bf5f6906760b7b17c65616175fea5df82df2d` |
| `ui_metadata` | `data/gameplay/ui_metadata.json` | `dgps4.gameplay.ui_metadata/1` | preload | 34 | 151490 | `e6cafada3073ec2f10d87eb44ec40f448ca2cab23343ecb102de04e484a4f862` |

Total dataset payload: **3,996,521 bytes**. `data/gameplay/index.json` is
13,794 bytes, SHA-256
`ce1c8587cbdfa41983ddc9956a158b425afbd5c672c27cfd8547ea17575404bb`.
`analysis/gameplay/gameplay_fragment.json` is 9,607 bytes, SHA-256
`75ca8457adcf32e06b1794930dfa8e55057b66b631db1f74af3395ae40aa0dc2`.

Dependency graph (`deps` on the index and fragment entries; logical paths):

| Dataset | `deps` |
| --- | --- |
| `config` | none |
| `drinks`, `skill_items`, `fam_rules` | `gameplay/config` |
| `decks` | `gameplay/config`, `gameplay/drinks` |
| `scoring` | `gameplay/config` |
| `levels` | `gameplay/config`, `gameplay/fam_rules` |
| `souls` | `gameplay/config`, `gameplay/drinks`, `gameplay/skill_items` |
| `bar_rules` | `gameplay/config`, `gameplay/drinks`, `gameplay/skill_items`, `gameplay/fam_rules`, `gameplay/souls`, `gameplay/levels` |
| `search_mode` | `gameplay/config`, `gameplay/drinks`, `gameplay/skill_items`, `gameplay/script_metadata` |
| `localization_keys`, `script_metadata`, `audio_metadata`, `ui_metadata`, `level_looks`, `nega_pulse`, `tips`, `chobi_assets`, `curves`, `fam_mouth_table`, `asset_census`, `r03_bundle` | none |
| `text` | `gameplay/localization_keys` |
| `fam_animations` | `gameplay/script_metadata` |
| `diagnostics` | `gameplay/asset_census` |

`config` is the only `resident` dataset (priority 4, packed into `core`).
Every other dataset is `preload` (packed into `data` and zlib-compressed by
`build_manifest.py`). The compiler enforces unique dataset names, valid
residency, priority range `0..255`, only `config` may be resident, dependencies
must name datasets in this fragment, no self-dependencies, and an acyclic graph.

## 4. Common formats

### 4.1 Envelope (24 datasets)

Every dataset except `r03_bundle` has exactly these top-level keys:

```json
{
  "schema": "dgps4.gameplay.<name>/1",
  "schemaVersion": 1,
  "generator": "x05-gameplay-data/1.0",
  "source": {
    "extractedIndexSha256": "1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56",
    "censusSha256": "bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576"
  },
  "counts": { "...": "dataset-specific integer counters" },
  "data": { "...": "dataset-specific payload" }
}
```

- `schema` is `dgps4.gameplay.<name>/1` for every dataset, including
  `r03_bundle` (whose file itself is a raw-root object without the envelope).
- `generator` is the producer id `x05-gameplay-data/1.0`.
- `source` records the SHA-256 of the two verified inputs, repeated identically
  in every dataset and in `index.json` and the fragment's `notes`/index.
- `counts` values are non-negative integers, integer lists, or string-keyed
  maps of integers; they mirror the dataset's `data` array/table lengths and
  the index's per-dataset `counts`.

### 4.2 Canonical serialization

All generated files are UTF-8 JSON with:

- keys sorted lexicographically at every object level (`sort_keys=True`);
- separators `,` and `:` with no extra whitespace (`separators=(",", ":")`);
- `ensure_ascii=False` so non-ASCII localized text is stored as UTF-8;
- a single trailing `\n` and no `\r\n`;
- floats serialized by Python's shortest round-trip representation.

Object member order is therefore alphabetical in the files (for example the
`texts` map inside each localization entry is alphabetical by language code),
while ordered lists such as `languages` / `languageOrder` preserve the
canonical 15-language order. Compilation contains no timestamps or random
state; two runs produce identical bytes.

### 4.3 `data/gameplay/index.json` (`dgps4.gameplay.index/1`)

```json
{
  "schema": "dgps4.gameplay.index/1",
  "generator": "x05-gameplay-data/1.0",
  "tool": {"name": "tools/assets/compile_gameplay_data.py", "producer": "x05-gameplay-data/1.0", "version": "1.0.0"},
  "fragment": "analysis/gameplay/gameplay_fragment.json",
  "source": {
    "extracted": "analysis/gameplay/extracted",
    "extractedIndexSha256": "6d35...",
    "census": "analysis/gameplay/data_assets.json",
    "censusSha256": "abc9..."
  },
  "datasets": [ /* 25 records, sorted by name */ ]
}
```

Each dataset record has keys `bytes`, `counts`, `deps`, `envelope`, `format`
(`"json"`), `logicalPath` (`gameplay/<name>`), `name`, `path`
(`data/gameplay/<name>.json`), `priority`, `residency`, `schema`,
`schemaVersion` (`1`), and `sha256` (of the exact payload bytes). `envelope` is
`false` only for `r03_bundle`. The index itself is build metadata and is
**not** a fragment entry; the fragment's `notes` points at it.

### 4.4 `analysis/gameplay/gameplay_fragment.json` (`dg.asset-fragment/1`)

- `schema`: `dg.asset-fragment/1`; `producer`: `x05-gameplay-data/1.0`;
  `source_root`: `../..` (resolved relative to the fragment file).
- `notes`: identifies the compiler inputs and the index.
- `entries`: 25 entries sorted by logical path `gameplay/<name>`, one per
  dataset (the index is excluded). Every entry has:
  - `path`: `gameplay/<name>`, `type: "data"`, `format: "json"`,
    `source: "data/gameplay/<name>.json"`, `codec: "auto"`;
  - `residency`, `priority`, `deps` (same as the index);
  - `sha256` and `raw_size` (same as the index `sha256` / `bytes`);
  - `meta: {dataset: "gameplay.<name>", encoding: "utf-8", schema: "dgps4.gameplay.<name>/1"}`.

`build_manifest.py` therefore emits one stored `core` entry
(`gameplay/config`, 8,675 bytes) and 24 zlib `data` entries, 25 entries total;
the verified local build is 742,676 pack bytes with `packs/core.dgpack`
8,819 bytes and `packs/data.dgpack` 733,857 bytes.

## 5. Dataset schemas

Every per-dataset schema below is enforced by compiler key checks, type/shape
normalizers and count assertions in `tools/assets/gameplay_compile/` and by
`tests/assets/test_compile_gameplay_data.py`. There are no standalone JSON
Schema files for these gameplay datasets.

### 5.1 `config` (resident, priority 4)

Source: `data/main_game_rule.json`, `data/characters.json`,
`data/character_setup.json`.

- `data.characterSetup[5]`: `{id, asset, className, exportIndex, status,
  warningCount, warnings, properties}` sorted by `asset`; 4 assets decode
  `status: "ok"`, 1 (`Data_PlayerSearch`) is `root_decode_failed`; 3 have empty
  `properties`.
- `data.characters[2]`: `fam` and `player` entries with `alcoholMax`, `asset`,
  `id`, `kind`, `levelUpThreshold`, `levelUpThresholdOffset {min,max}` (player
  has no level-up fields).
- `data.mainGameRule`: normalized rule object. Fields: `autoSaveToastClass`,
  `checkSkillItem`, `drinkDeckPatterns[4] {strongDrinkCount, weakDrinkCount,
  weight}`, `drinkTransformRules[2] {rate, requireTargetUnlocked,
  sourceAlcoholType, sourceDrink, sourceType, targetDrink}`,
  `escapeSpecialSouls[3]`, `famAnimationChooserTable`,
  `famSkillItemDataAssets[18]`, `gameLevelDatas[5]`, `hardModifiers`,
  `initialAlcoholMax` (14), `initialUnlockedDrinks[2]`, `levelLookSrsOutlineMaterial`,
  `levelRoundBannerClass`, `maxSearchAvailableCount` (4), `negaPulse`,
  `playerLevelDataTable`, `searchAvailableCountDenominator` (5),
  `selfDestructTrick`, `selfDestructUseCount` (3), `trickCancelButtonClass`,
  `trickCancelButtonOffset {x,y}`.
- `counts`: `characterSetup` 5, `characterSetupDecoded` 4,
  `characterSetupEmptyProperties` 3, `characterSetupFailed` 1, `characters` 2,
  `drinkDeckPatterns` 4, `drinkTransformRules` 2, `escapeSpecialSouls` 3,
  `famSkillOrder` 18, `gameLevels` 5, `initialUnlockedDrinks` 2,
  `mainGameRules` 1.

### 5.2 `drinks`

Source: `data/drinks.json`. `data.drinks[12]`, sorted by `(drinkId, id)`;
duplicate `drinkId` fails. Item fields: `asset`, `className`, `id`, `drinkId`,
`nameText {table,key}`, `alcohol`, `tp`, `icon`, `additionalSkills[] {skill,
weight}`, `additionalSpecialSkill` (asset string or `null`), `special`,
`drawOnlyByTransform`, `ignorePerGlassAlcoholEffects`,
`alcoholFollowsBartender`. Counts: 8 special, 3 transform-only, 36 additional
skill entries, 7 special-skill links. All referenced `additionalSkills[].skill`
and `additionalSpecialSkill` assets must exist in `skill_items`.

### 5.3 `skill_items`

Source: `data/skill_items.json`. `data.skillItems[21]`, sorted by
`(skillItemId, 0 if variant=="v2" else 1, id)`.

- Each item: `asset`, `className`, `id`, `skillItemId`, `variant` (`"v2"` or
  `"legacy"`), `enabled`, `itemName`, `icon`, `descriptionImage`,
  `descriptionImageScale`, `requiredAlcohol`, `rankRequiredAlcohol[]`,
  `rankRequiredAlcoholMode`, `randomDrawRate`, `canSelect`, `autoRemove`,
  `autoRemoveRemainTurn`, `handCountDrawDecay`, `requiresUnopenedGlass`,
  `noFadeOnMovieFinish`, `special`, `skills[]`.
- Skill entry: `{afterCheerScript, forceMoveToSelectGlass, icons[], keyType,
  name, ranks[], reactionScript, skillScript, skillType, video}`; skills are
  sorted by `(keyType, skillType)`. Rank entry: `{description, effects[],
  rank, rankKey}` with ranks sorted `0..n-1`; an effect is `{className, name,
  objectKey, properties, template}`.
- 18 enabled V2 items (`DA_SkillItemV2_0001..0010`, `0101..0104`,
  `0201..0204`) and 3 disabled legacy placeholders
  (`DA_SkillItem_0006/0007/0008`, `variant: "legacy"`, `enabled: false`, empty
  ranks). Duplicate IDs `[6, 7, 8]` are intentional and recorded in
  `counts.duplicateSkillItemIds`; consumers resolving by `skillItemId` must
  prefer enabled V2 entries (`enabled == true` / `variant == "v2"`).
- 24 skill entries, 48 rank entries, 65 effect references.

### 5.4 `fam_rules`

Sources: `data/fam_skills.json`, `data/fam_skill_deck.json`,
`data/fam_trick_cutin.json`.

- `data.skills[19]`: `asset`, `className`, `skillItemId` (1..19, unique),
  `id`, `enabled`, `itemName`, `icon`, `cutInCategory`,
  `requiredFamAlcoholPercent`, `requiredUnlockedDrinks`,
  `requiredUnlockedSpecialDrinkCount`, `skills[]` (same skill shape as
  `skill_items`). 16 enabled, 3 disabled; sorted by `(skillItemId, id)`.
- `data.skillOrder[18]`: sorted asset paths from `DA_MainGameRule`.
- `data.skillDeck`: `{asset, className, id, items[20] {needRoundCount,
  skillItem}}`; all 20 items have `skillItem: null` (filled items 0).
- `data.trickCutIn`: `{asset, className, id, flipbooks[9] {asset, key}}`
  sorted by `key`.
- `data.hardModifiers`: mirrored from the main rule
  (`famAlcoholMaxMultiplier` 1.5, 1 combo weight multiplier, 1 skill ignoring
  the Fam alcohol condition).

### 5.5 `decks`

Sources: `data/deck_templates.json` and rule fields. `data.templates[4]`
sorted by `id`, each `{asset, className, id, rate, strongDrinkCount,
weakDrinkCount, omittedFields[]}`; 2 templates carry `omittedFields`.
`data.patterns[4]` copies the main-rule deck patterns; `data.initialUnlockedDrinks[2]`
lists drink asset paths.

### 5.6 `scoring`

Sources: `data/tables/DT_PlayerLevelStatus.json`, `data/characters.json`, rule
bindings.

- `data.playerLevelTable`: `{id, asset, className, exportIndex, rowStruct:
  "BCS_PlayerLevelTableRow", rowCount, rows[20]}`; rows sorted by `level`
  (1..20), each `{level, lp, handLimit, alcoholMax, trickCount, soulCapacity,
  soulVariety, xpToThisLevel, xpToThisLevelHard}`.
- `data.difficulty`: `minLevel` 1, `maxLevel` 20, `levelCount` 20,
  `maxXpToLevelNormal` 125, `maxXpToLevelHard` 191, `totalXpToLevelNormal`
  1372, `totalXpToLevelHard` 1934 (totals must equal the row sums).
- `data.characters`: `{fam, player}` normalized character records (player
  includes `abilitySets` and `inputConfig`).
- `data.ruleBindings`: `{initialAlcoholMax, playerLevelDataTable}`.

### 5.7 `bar_rules`

Sources: main rule, drinks, fam skills, souls, levels, special items.
`data.constants`: `{famAlcoholMaxMultiplier: 1.5, initialAlcoholMax: 14,
maxSearchAvailableCount: 4, searchAvailableCountDenominator: 5,
selfDestructUseCount: 3}`. `data.hardModifiers`: `{famAlcoholMaxMultiplier,
famSkillComboWeightMultipliers[1] {multiplier, skillItem},
famSkillsIgnoringFamAlcoholCondition[1] {asset, enabled, id, itemName,
skillItemId}}`. `data.initialUnlockedDrinks[2]` resolved to drink records
`{asset, id, drinkId, nameText, alcohol}`. `data.transformRules[2]` resolved
to source/target drink records with `rate`, `requireTargetUnlocked`,
`sourceAlcoholType`, `sourceType`. `data.specialItems`: `checkSkillItem`,
`selfDestructTrick` (both resolved skill-item records with `variant`),
`escapeSpecialSouls[3] {asset, id, soulId, soulName}`, `gameLevels[5]
{asset, id, order, levelIndex}`, `playerLevelDataTable` (asset path),
`negaPulse {asset, id}`, `famAnimationChooserTable`,
`levelLookSrsOutlineMaterial`, `trickCancelButtonOffset {x,y}`,
`widgetClasses {autoSaveToastClass, levelRoundBannerClass,
trickCancelButtonClass}`.

### 5.8 `search_mode`

Sources: `data/interact_points.json`, `data/key_items.json`, rule search
constants, `event_scripts/search.json`.

- `data.searchParams`: `{maxSearchAvailableCount: 4,
  searchAvailableCountDenominator: 5}`.
- `data.interactPoints[14]`: `{asset, className, id, spotId, enabled, script,
  appearOn, hiddenPaintingMaterial, hiddenPaintingSourceMaterials}` sorted by
  `(spotId, id)`; 11 enabled, 3 disabled; every `script` must exist in
  `script_metadata.scripts`; `spotId` values are unique.
- `data.keyItems[3]`: `{asset, className, id, keyItemId, nameText,
  descriptionText, icon, displaySpotId, grantOnFamDefeatedBy,
  unlockDrinksOnFirstGrant[]}` sorted by `(keyItemId, id)`; every
  `displaySpotId` must be a known interact-point `spotId`.
- `data.searchScripts[27]`: `{asset, className, name, commandCount,
  objectCount, assetRefCount, textRefCount, warningCount}` sorted by `asset`
  (625 commands, 2,394 objects, 4 warnings).
- `counts`: `disabledInteractPoints` 3, `enabledInteractPoints` 11,
  `interactPoints` 14, `keyItems` 3, `searchScriptCommands` 625,
  `searchScriptObjects` 2394, `searchScriptWarnings` 4, `searchScripts` 27.

### 5.9 `levels`

Sources: `data/game_levels.json`, main rule `GameLevelDatas`, fam skills, key
items, level looks, audio cues/sound cues. `data.levels[5]` follow the
main-rule `GameLevelDatas` order with `order` 1..5; `data.levelOrder` is the
same 5 asset paths. Each level has: `asset`, `className`, `exportIndex`, `id`,
`order`, `levelIndex`, `rounds[] {internalLevel, famTableLevel, famAlcoholMax,
rerollCostBaseOverride}`, `famSkillItems[] {skillItem, weight, weightScaling,
changeCost}`, `famSkillCombos` (list or `null`), `famSkillComboBaseChance`,
`advanceCondition {enabled, requiredLevelWinCount, requiredKeyItems[],
requireScriptApproval}`, `battleBgmByAlcohol[] {minAlcohol, sound}`,
`searchBgm`, `levelLook`, `searchFamTexture`, `keyItemsLostOnLevelStart[]`,
`keyItemsReturnedOnWin[]`, `rerollCostBase`. Totals: 111 rounds, 51
fam-skill items, 30 fam-skill combos (on levels that define them), 15 BGM
threshold entries, 3 levels with `levelLook`, 1 with `searchFamTexture`, 1 with
return conditions. Every referenced fam-skill/key-item/level-look/audio asset
is resolved against the corresponding extracted datasets (failing compile if
not).

### 5.10 `souls`

Sources: `data/souls.json`, main rule, skill items. `data.souls[54]`, sorted
by `(soulId, id)`, each: `asset`, `className`, `id`, `soulId`, `soulName`,
`category`, `descriptionMain`, `descriptionSub`, `acceptDescription`,
`choiceAcceptText`, `choiceRejectText`, `acquireEffect`, `acquireScript`,
`appearCondition`, `appearOn`, `passiveEffect`, `nextRoundEffect`,
`fixedSpotCandidates[]`, `guaranteedWhenAvailable`, `drawSeriesId`,
`drawWeight`, `requiredCoin`, `iconFlipbook`, `menuIconFlipbook`.
`data.categoryHistogram` sums to 43 (Special 2, Unique 41; 11 entries have
`category: null`), `data.effectKindHistogram` lists 9 effect kinds. Counts:
`withAcquireEffect` 33, `withAcquireScript` 2, `withAppearCondition` 42,
`withAppearOn` 3, `withChoiceTexts` 2, `withFixedSpotCandidates` 5,
`withNextRoundEffect` 11, `withPassiveEffect` 12, `guaranteedWhenAvailable` 5.

### 5.11 `level_looks`

Source: `data/level_looks.json`. `data.levelLooks[3]` sorted by `asset`, each
`{asset, className, exportIndex, id, postProcessMaterial,
searchPostProcessMaterial, overrideScreenDark, overrideFamTrickDim,
mosaicOffInStatusCheck, mosaicOffCameraOffset, mosaicOffStates[],
screenDarkAdd, srsTintScale}`. 5 mosaic-off states across the 3 looks, 1 with
mosaic states, 1 overriding screen dark, 1 with SRS tint scale.

### 5.12 `nega_pulse`

Source: `data/nega_pulse.json` (exactly 1 asset required). `data.negaPulse`:
`{asset, className, exportIndex, id, minAlcohol: 5, triggerAnchor,
startTimeFromPlayerDrink, material, lightColor {r,g,b,a,hex}, contrast,
nega {inTime, inEase, inExponent, outTime, outEase, holdTime},
normalNegaScale, colorShift, beatSound, beatSoundVolume}`.

### 5.13 `tips`

Source: `data/tips.json`. `data`: `tableId` (`DA_Tips`), `tableAsset`,
`entries[17]` sorted by `id` with `{id, textKey, textTable, textResolved,
title, body, listText, overrideListText}`, and `unresolvedTextKeys[17]
{id, textKey, textTable}`. 3 entries are painting memos (`PaintingMemo01..03`)
and the rest are `Memo000..Memo140`; 14 have `textTable: "None"` and 3
reference `DA_LocalizeTextData_UI`; **all 17 are unresolved** (no matching
localization key exists in the extracted tables), so `textResolved` is `false`
for every entry and the unresolved list is preserved verbatim.

### 5.14 `chobi_assets`

Source: `data/chobi_asset_table.json`. `data`: `tableId` (`DA_ChobiAssetTable`),
`tableAsset`, `className` (`BCS_ChobiAssetTable`), `exportIndex`,
`entries[9] {key, asset}` sorted by `key`.

### 5.15 `curves`

Source: `data/curves.json`. `data.curves[6]` sorted by `asset`: `{asset,
className, exportIndex, id, curveType ("float"|"vector"), keys[]}`; 3 float
and 3 vector curves with 13 keyframes total. Each key has `time`, `value`,
`arriveTangent`, `arriveTangentWeight`, `leaveTangent`, `leaveTangentWeight`,
`interpMode`, `tangentMode`, `tangentWeightMode`.

### 5.16 `fam_animations`

Source: `data/fam_animations.json`, with `Script` references resolved against
the `event_scripts/*.json` assets. `data.famAnimations[72]` sorted by `asset`: `{asset,
className, exportIndex, id, mode ("flipbook"|"movie"), data, objects[],
objectCount, script, warningCount, warnings[]}`. 10 flipbook, 62 movie; 9 have
a resolved `script`; 16 animation objects across 12 assets; 22 warnings across
12 assets (preserved, not fatal).

### 5.17 `fam_mouth_table`

Source: `data/fam_mouth_table.json`. `data`: `tableId` (`DA_FamMouthTable`),
`tableAsset`, `className` (`BCS_FamMouthDataAsset`), `exportIndex`,
`clips[11]` sorted by `clipName`. Each clip: `{clipName, frameCount, frameRate,
mediaSourcePath, sourceImageSize {x,y}, smallOpen, largeOpen}`; each mouth
variant has `{texture, extraTextures[], frameVariants[], imageSize,
imagePosition, textureSize, texturePosition, frameOffsetY}`. 481 total
frames, 1 clip with extra textures, 1 with frame variants.

### 5.18 `localization_keys`

Sources: the 17 `text/DA_LocalizeTextData_*.json` tables. `data.languageOrder`
is the canonical 15-language list; `data.tables[17]` sorted by `name` with
`{name, asset, keyCount}`; `data.keys[1447]` sorted by `key` with `{key,
table}`; keys must be globally unique across tables. 1,447 keys, 17 tables.

### 5.19 `text`

Sources: same 17 localization tables. `data.languages` is the canonical
15-language list; `data.tables[17]` sorted by `name` with `{name, asset,
className, exportIndex, languages[15], entryCount, entries[]}`; entries sorted
by `key`, each `{key, texts}` with all 15 language strings. 1,447 keys,
21,705 localized strings (1,447 x 15), 863,185 total characters (Unicode code
points, including empty strings). `text` pairs with `localization_keys` (same
key/table mapping and key counts).

### 5.20 `script_metadata`

Sources: the 9 `event_scripts/*.json` files. `data.scripts[127]` sorted by
`(asset, name)`: 126 `CBS_ScriptAsset` + 1 `BCS_EventScriptDataAsset`, each
`{asset, name, className, exportIndex, category, commandCount, objectCount,
commandClassHistogram, objectClassHistogram, textRefs[] {pointer, table, key},
assetRefCount, assetReferences[], fingerprint, textNamespaceGuid,
warningCount, warnings[]}`. `assetRefCount` counts occurrences (934 total);
`assetReferences` is the sorted unique list (277 distinct asset strings across
all scripts). 3,058 command refs, 6,422 objects, 215 distinct object classes,
1,108 text refs, 18 warnings on 11 scripts, 126 compiler fingerprints.
`data.summaries` holds category, command-class and object-class histograms plus
`distinctObjectClassCount`; histogram sums must equal the script totals.

### 5.21 `audio_metadata`

Sources: `audio/cues.json`, `audio/sound_cues.json`, `audio/sound_system.json`.

- `data.cues[890]` sorted by `asset`: `{asset, id, name, className,
  exportIndex, audioCategory (BGM|ME|SE|Voice), properties {looping,
  durationSeconds, sampleRate, channels, totalSamples, soundClass, soundGroup,
  timecodeOffset, maxDistance, attenuationSettings}, stream {format ("BINKA"),
  chunks, dataBytes, audioDataBytes, bulkDataPayloadBytes, sampleFrames,
  lastChunkSeekFrame}, envelopePointCount, subObjects[]}`.
- Category histogram: BGM 31, ME 6, SE 144, Voice 709. 37 looping cues, 713
  with envelope points, 461 with timecode offset, 1 with attenuation settings,
  1 with max distance, 1 with sub-objects. Stream totals: 2,113 chunks and
  141,513,967 `dataBytes` / `audioDataBytes` (metadata only; no audio payload
  is embedded).
- `data.soundCues[5]` sorted by `asset`: `{asset, id, name, className,
  exportIndex, properties {durationSeconds, firstNodeKey, maxDistance,
  soundClass, volumeMultiplier}, objects[] {key, name, className, template,
  properties}}` (31 objects).
- `data.soundSystem[11]` sorted by `asset`: `{asset, id, name, className,
  exportIndex, properties}` with class histogram (2 voice reflections presets,
  1 attenuation, 4 sound classes, 1 mix, 2 submixes, 1 reverb preset).

### 5.22 `ui_metadata`

Sources: `ui/ui_staff_rolls.json`, `ui/ui_staff_roll_tables.json`,
`ui/ui_comic_movies.json`, `ui/ui_asset_index.json`.

- `data.staffRollTables[2]` sorted by `asset`: DataTable records with
  `{name, asset, className, exportIndex, rowStruct: "BCS_StaffRollRow",
  rowCount, rows[]}`; rows are contiguous `R0001..Rnnnn` with `{key, left,
  center, right}`; 1,364 rows total.
- `data.staffRolls[3]` sorted by `asset`: `{asset, className, exportIndex, id,
  name, fontObject, rowsTable, entries[19], centerOverrides[5],
  headingStyle/roleStyle/nameStyle {fontSize}, lineSpacing, blankRowHeight,
  scrollSpeed, allowSkip, holdSeconds, maxConsecutiveBlankRows,
  targetDurationSeconds, skipButtonClass}`. Entry: `{type, text}`; override:
  `{text, useImage, image, imageSize, style {fontSize}, extraSpaceAbove,
  extraSpaceBelow}`. 57 entries and 15 center overrides total.
- `data.comicMovies[11]` sorted by `asset`: `{asset, className, exportIndex,
  id, data {mediaSource, mediaPlayerOptions, reopenOnReplay}}`.
- `data.uiAssetIndex[214]` sorted by `asset`: `{asset, rootClass, exports,
  rootProperties, warningCount, decoded}`; 137 decoded, 77 undecoded, 502
  warnings, root-class histogram sums to 214.
- `data.uiAssetIndexComicMovieOverlap[11]`: sorted asset paths present in
  both UI inventory and comic movies.

### 5.23 `asset_census`

Source: `analysis/gameplay/data_assets.json` (406 rows) cross-checked with the
`e08` extracted primary assets and `ui/ui_asset_index.json`.

- `data.censusSchema` (`dgps4-gameplay-data-assets-v1`), `censusTool
  {name, version}`, `censusSource` (container/index metadata copied verbatim),
  `censusSummary` (category/class/name-prefix/tier histograms and totals),
  `directoryIndexPathCount` (5,365), `directoryIndexSha256`, `droppedRowFields`
  (`["evidence"]`).
- `data.rows[406]` sorted by `assetPath`. 27 fields per row (all b02 inventory
  fields except the dropped free-form `evidence`): `assetName`, `assetPath`,
  `category`, `chunkBytes`, `chunkIndex`, `classConfidence`, `cookedClass`,
  `cookedClassRefKind`, `cue4parseClass`, `cue4parseDataTable`,
  `cue4parsePropertyNames[]`, `directory`, `exportCount`, `file`,
  `guessedClass`, `localNameCount`, `mainExportName`, `mainExportPublicHash`,
  `nameBasedClassGuess`, `nameClassHint`, `namePrefix`, `packageFlags`,
  `packageName`, `primaryExportIndex`, `primaryExportSelectionRule`, `tier`,
  `topLevelExportCount`.
- Category histogram: custom_data_asset 2, data_asset 232, data_table 3,
  event_script_asset 126, input_asset 19, input_mapping_data_asset 1,
  localization_data_asset 17, postprocess_blendable_data_asset 2,
  table_like_asset 2, targeting_data_asset 1 (tiers: gameplay_data 257,
  other_dataasset_derived 149). 401 rows carry `cue4parsePropertyNames` (1,771
  names total); 3 carry `cue4parseDataTable`.
- `data.extractedCrossCheck`: 382 census rows match an extracted primary
  asset, 24 do not (19 input assets, 2 post-process, 2 table-like, 1 targeting);
  1,294 extracted primary assets, 912 not in the census (all audio cues/sound
  cues/sound system and curves); 214 UI inventory rows, 11 overlapping
  extracted primaries, 1,497 unique extracted paths including UI inventory,
  1,115 not in the census.
- `data.extractedCrossCheckLists`: sorted `censusOnlyAssets[24]` and
  `uiInventoryPrimaryOverlap[11]`.

### 5.24 `diagnostics`

Source: e08 index, census, cross-checks, text reference audit, tips audit,
external reference report, undecodable report. `data` keys:

- `e08Index`: selected index metadata (`schemaVersion`, `generator`, `source`,
  `stats`, `canonicalization`, `inventoryFile`, `indexedFileCount` 59,
  `extractedIndexSha256`, `bacchusRootClassCounts`, `categories` with sorted
  file lists and record counts).
- `census`: `{schema, bytes, sha256, rowCount, directoryIndexSha256}`;
  `censusCrossCheck` and `censusCrossCheckLists` repeat the `asset_census`
  summary/lists.
- `textReferenceAudit`: scans 38 extracted JSON files; 1,487 text refs in 12
  files (1,483 resolved, 4 unresolved), per-file and per-table counts, sorted
  `failures[4] {file, pointer, ownerAsset, table, key, reason}`, and
  `unusedTables[3]` (`DA_LocalizeTextData_DEMO`, `_Help`, `_Trophy`).
- `tipsAudit`: 17 entries, 0 resolved, 17 unresolved, `byTextTable` (3 in
  `DA_LocalizeTextData_UI`, 14 in `"None"`), and `unresolved[]`.
- `externalReferences`: summary (717 unique external references, 705 resolved
  to `.uasset` packages, 9 to `.umap` maps, 0 other, 3 unresolved), sorted
  `unresolved` list, and note.
- `undecodableAssets`: summary (3,651 Bacchus `.uasset` files, 368 packages
  with decode logs, 0 load failures, 0 root unavailable, 44 in-scope issues: 41
  `root_ok_with_child_warnings`, 2 `empty_root_properties`, 1
  `root_decode_failed`), `inScopeIssues[44]` sorted by `(asset, status)`,
  `inScopeStatusHistogram`, `inScopeRootDecodeFailed` (1),
  `packageDecodeLogs[368]` sorted by `asset` (with `rootClass`, `rootName`,
  `rootDecodeFailed`, `rootProperties`, `warningCount`, `messageCount`),
  `packageDecodeLogCount` (368), `packageLogsRootDecodeFailed` (296),
  `packageDecodeLogClassHistogram`, and four explanatory `notes`.

### 5.25 `r03_bundle` (raw root, no envelope, priority 60)

Built for the existing `r03` C++ gameplay runtime loader. The file has exactly
two top-level keys: `schemaVersion: 1` and `tables`. It intentionally omits the
`dgps4.gameplay.*` envelope, `generator` and `source` (the index marks
`envelope: false`; the inputs' hashes remain recorded in the index and
fragment). `tables` contains 9 keys:

- 7 wrapper tables copied verbatim from e08 after validating each wrapper's
  `category`, `assetCount == len(assets)` and non-empty `assets`:
  `deck_templates`, `drinks`, `fam_skills`, `game_levels`, `key_items`,
  `main_game_rule`, `skill_items` (65 assets total). Each wrapper keeps
  `{category, assetCount, assets}` and the original asset/property shape.
- `player_levels`: the validated `data/tables/DT_PlayerLevelStatus.json` table
  (`{asset, className, exportIndex, name, rowStruct, rowCount, rows[20]}`).
- `text_tables[4]`: `DA_LocalizeTextData_Drink` (12), `_FamRule` (38),
  `_Item` (38), `_Trick` (72) — 160 entries, each `{asset, className, name,
  exportIndex, languages[15], entryCount, entries[]}` with entries sorted by
  `key` and `texts` covering all 15 languages.

The C++ loader (`src/gameplay/data/*.cpp`, tested against this file) reports
12 drinks, 21 skill items, 19 fam skills, 3 key items, 4 deck templates, 5 game
levels, 1 main game rule, 20 player levels, 4 text tables, 0 errors and the 2
known `SYS_01RUL_10_00` / `SYS_01RUL_10_01` missing-key warnings for
`DA_FamSkillItem_0010`.

## 6. Counting and ordering invariants

The unit test suite and compiler assert at least the following:

- All 25 dataset names are unique; index records, fragment entries and
  `data/gameplay/*.json` sets agree exactly (25 + `index.json` = 26 files).
- Every payload's `sha256`, byte size, `counts` and `deps` in the index and
  fragment equal the actual dataset bytes and the compiled result.
- Envelopes have the exact six top-level keys; `r03_bundle` has exactly
  `schemaVersion` and `tables`.
- Array orderings are deterministic and explicit: assets by path, drinks by
  `(drinkId, id)`, skill items by `(skillItemId, variant v2 first, id)`, fam
  skills by `(skillItemId, id)`, souls by `(soulId, id)`, interact points by
  `(spotId, id)`, key items by `(keyItemId, id)`, levels by main-rule order,
  localization tables by name, localization keys/entries by key, script
  records by `(asset, name)`, staff-roll rows `R0001..Rnnnn`, mouth clips by
  `clipName`, curves/fam animations/audio/UI records by asset, tips by id,
  chobi entries by key, census rows by `assetPath`, diagnostics issue/log
  lists by `(asset, status)` / `asset`, and text-reference failures by
  `(file, pointer, table, key)`.
- Total counts match the sources: 60 extracted files (59 indexed + index),
  406 census rows, 1,447 x 15 localization strings, 12 drinks, 21 skill
  items, 19 fam skills, 54 souls, 127 scripts, 890 audio cues, 214 UI
  inventory rows and 5 game levels.
- Compiling twice gives identical bytes for all 27 generated files.
- `check_outputs` detects missing datasets/index/fragment, byte drift in each,
  and unexpected extra `*.json` in the output directory.
- `build_manifest.py` with the real payloads yields 25 entries and a manifest
  that `validate_asset_manifest.py --verify-payloads` accepts.

## 7. Known gaps and unresolved inputs (preserved, not invented)

These facts originate in the shipped build or the e08/b02 extracts and are
deliberately recorded in `diagnostics` and the affected datasets rather than
silently repaired:

- **Text references**: 1,487 scanned refs, 4 unresolved. 3 are missing keys
  `SYS_01RUL_10_00` (2 refs) and `SYS_01RUL_10_01` (1 ref) in table
  `DA_LocalizeTextData_FamRule` on `DA_FamSkillItem_0010` (item name, skill
  name, rank description). 1 is a missing table
  `d313a61d-417b-7093-0a76-0580886f86a5` key
  `c4ca4238a0b923820dcc509a6f75849b` on `CS_Search_BarDrink`. Tables
  `DA_LocalizeTextData_DEMO`, `_Help` and `_Trophy` are present in `text` but
  never referenced by the extracted gameplay data.
- **Tips**: all 17 tips entries have unresolved `textKey`/`textTable` (14 use
  the literal string `"None"`; 3 point at `DA_LocalizeTextData_UI` without a
  matching key). The compiled dataset retains the original keys and unresolved
  list; the runtime must supply fallback/blank tip text until a clean key
  source exists.
- **Census vs extracts**: 24 of 406 census rows were not extracted by e08 (19
  input actions/contexts, 2 post-process dark blendables, 2 Chooser tables, 1
  targeting preset; all have zero cue4parse rows). 912 extracted primary
  assets (890 SoundWaves, 5 sound cues, 11 sound-system assets, 6 curves) are
  outside the b02 census by design; the UI inventory adds 214 rows with 11
  overlapping extracted primaries.
- **Decoder gaps**: 44 in-scope decoded assets carry CUE4Parse issues
  (41 root-ok-with-child-warnings, 2 empty root properties:
  `Data_AbilitySet_Player` and `DA_Fam_SelectGrassAlgorithm`, 1 root decode
  failure: `Data_PlayerSearch`). 368 packages have decode logs (296 with failed
  roots, mostly out-of-scope art/blueprint classes). Blueprint classes
  referenced by skill items (`BP_SkillEffect_*` / `GA_*`) were not decoded;
  DataAsset records keep the template/class references.
- **External references**: 3 external paths do not resolve against the mounted
  original file list: `/Engine/EngineResources/Black`,
  `/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00`,
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`.
- **Legacy skill-item placeholders**: IDs 6, 7 and 8 each have an enabled V2
  asset and a disabled legacy `DA_SkillItem_0006/0007/0008` asset with empty
  ranks. `skill_items` deliberately preserves both, sorted V2 first, and
  reports `duplicateSkillItemIds: [6, 7, 8]`; runtime lookup by ID must take
  the enabled V2 entry.
- **r03 compatibility**: `r03_bundle.json` is the only raw-root dataset and
  the only dataset whose schema has no envelope/generator/source (required by
  the existing r03 loader). All 159 text references in its tables resolve
  except the two known `FamRule` keys noted above; the 7 wrapper tables are
  copied from e08 without the per-dataset normalized `data` shapes used by
  `drinks`, `skill_items`, etc.
- The compiler performs no source extraction, decompilation, or asset
  conversion; it only compiles and validates the committed e08/b02 JSON.

## 8. Tests

`tests/assets/test_compile_gameplay_data.py` (22 stdlib `unittest` tests,
~2.3 s) covers: dataset registry and dependency graph, committed bytes match
the compiler, `--check` CLI modes, drift/missing/extra detection, canonical
UTF-8 JSON, envelopes/source hashes, index consistency, fragment consistency,
input drift rejection (modified/missing/extra extracted files, tampered census
row counts and summary, no partial outputs), missing-input behavior, repeat
compile determinism, count/schema/order checks for all 25 datasets, the known
diagnostics gaps, and `build_manifest.py` + `validate_asset_manifest.py` on the
real 25-entry fragment. Run from the repository root:

```powershell
python tests\assets\test_compile_gameplay_data.py -v
```
