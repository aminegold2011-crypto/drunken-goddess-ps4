# Story runtime bundle (`dgps4.story_bundle/1`)

Task x06 packages r02's decoded EventScript corpus into a compact, runtime-loadable
JSON bundle for `dg::story::ScriptLibrary` / `dg::story::ScriptVm`, plus a split
index and a `dg.asset-fragment/1` manifest. Everything here is derived metadata:
no original `.uasset`, binary payload, audio, image, or text-table body is
committed.

## Committed artifacts

| File | Schema | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| `analysis/gameplay/story_bundle.json` | `dgps4.story_bundle/1` | 3,475,630 | `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` |
| `analysis/gameplay/story_index.json` | `dgps4.story_index/1` | 262,850 | `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8` |
| `analysis/gameplay/story_fragment.json` | `dg.asset-fragment/1` | 629 | `fff14f14cae0b33b1b7161e15e5513f711909276b171a288a414fa7bb0afd3ce` |

Both JSON documents are compact UTF-8 single-line JSON. Hashes are over the exact
committed file bytes; verify them with `compile_story.py --check` or the host
CLI rather than relying on this table after any regenerated change.

## Reproduce and verify

Prerequisites: Python 3.10+ (standard library only) and, for the C++ verifier, a
host CMake build (`DG_TARGET_PS4=OFF`, C++17/20, e.g. MinGW g++ 14 or clang 20).

```sh
# Regenerate the three artifacts from r02 decoded JSON + command schema.
python tools/assets/compile_story.py

# Deterministic check: regenerate in memory and compare exact bytes.
python tools/assets/compile_story.py --check
python tools/assets/compile_story.py --json --quiet

# Optional per-script runtime entries + split_index.json in a scratch directory.
python tools/assets/compile_story.py --split-dir /tmp/story_split

# Host C++ verifier: loads every script via ScriptLibrary, runs ScriptVm.
# Built as target dg_story_bundle_cli (not part of the PS4 runtime image).
dg_story_bundle_cli \
  --bundle analysis/gameplay/story_bundle.json \
  --index analysis/gameplay/story_index.json \
  --split-dir /tmp/story_split \
  --json

# Single-script smoke run.
dg_story_bundle_cli --script cs_battle_start
```

`compile_story.py` exits `0` on success/clean `--check`, `1` on any compile,
oracle, localization or artifact mismatch, and `2` on CLI usage error.
`dg_story_bundle_cli` exits `0` when all structural, index, split and VM checks
pass, `1` on verification/runtime failure, and `2` on usage error.

The host C++ tests `story.bundle_verifies_packaged_scripts` and
`story.bundle_rejects_missing_and_malformed_scripts` (in `tests/test_story.cpp`,
registered in CTest along with `story_bundle_cli.default` and
`story_bundle_cli.json`) cover the same package through
`dg::story::verify_story_bundle_text` / `verify_story_bundle_file`.

## Corpus invariants (oracle counts)

Both the Python compiler and the C++ verifier pin these r02 oracle counts. Any
count drift is a hard failure.

| Key | Value |
| --- | ---: |
| `scripts` | 126 |
| `nodes` | 6,547 |
| `roots` | 126 |
| `commands` | 6,054 |
| `conditions` | 367 |
| `entry_nodes` | 3,057 |
| `properties` | 6,541 |
| `command_classes` | 173 |
| `specialized_command_classes` | 41 |
| `silent_command_classes` | 4 |
| `typed_event_command_classes` | 37 |
| `generic_command_classes` | 132 |
| `generic_command_exports` | 741 |
| `condition_classes` | 41 |
| `reference_count` | 6,421 |
| `run_script_targets` | 153 |
| `run_script_targets_resolved` | 152 |
| `missing_run_script_targets` | 1 |
| `jump_targets` | 65 |
| `jump_targets_resolved` | 65 |
| `localization_refs` | 1,108 |
| `localization_keys` | 774 |
| `localization_tables` | 9 |
| `localization_base_refs` | 1 |

Category distribution of the 126 assets: `Event` 37, `Search` 27, `Battle` 20,
`Trick` 20, `Comic` 9, `FamAnim` 8, `Title` 4, `Menu` 1.

The single unresolved `RunScript` target is r02-documented: script
`cs_serach_confirmfinishsearch`, export `44`, raw path
`/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` (normalized without
the `.CS_EVENT_060_00` suffix) has no matching exported script in the corpus.
The verifier requires exactly this missing target; any other unresolved target
fails.

## `story_bundle.json` schema

Top-level keys:

```json
{
  "schema": "dgps4.story_bundle/1",
  "producer": "tools/assets/compile_story.py/1.0",
  "source": { "...": "..." },
  "counts": { "...": "..." },
  "command_classes": { "<ClassName>": { "...": "..." } },
  "generic_command_classes": ["<ClassName>", "..."],
  "condition_classes": ["<ClassName>", "..."],
  "assets": [ { "...": "..." } ]
}
```

### `source`

Provenance and input hashes, used by the C++ verifier to reject a bundle built
from different inputs:

- `decoded_schema`: `dgps4.event_script_decoded/1`
- `decoded_sha256`: SHA-256 of the exact bytes of
  `analysis/gameplay/event_scripts_decoded.json`
  (`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).
- `decoder`: `tools/gameplay/event_script_decoder.py`
- `command_schema`: `dgps4.event_command_schema/1`
- `command_schema_sha256`: SHA-256 of the exact bytes of
  `analysis/gameplay/event_command_schema.json`
  (`553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`).
- `source_inventory_sha256`, `source_schema_sha256`: passthrough provenance
  hashes from the decoded corpus header.
- `oracle_checked_exports` (`6547`), `oracle_checked_properties` (`6541`),
  `oracle_mismatch_count` (`0`): r02's byte-level oracle verification summary.

Exact file bytes are hashed without newline translation. The bundle pins the
raw-byte SHA-256 (`553d6405...`) of the schema as originally authored with CRLF
line endings; the C++ story verifier
(`src/story/src/bundle.cpp`, `kCommandSchemaSha256`) enforces the same pin. The
repository stores `analysis/gameplay/event_command_schema.json` as an
LF-normalized blob (SHA-256
`d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`, recorded in
r02's decoded JSON header) because of the repository-wide `text=auto eol=lf`
policy (r02's original CRLF bytes were normalized by `0e1ae717`), so a fresh
checkout materializes LF bytes and a raw recompile would hash to `d53eb1ef...`.
`python tools/assets/compile_story.py --check` therefore retries the compile
with the schema re-encoded to the alternate EOL (`lf->crlf`, or `crlf->lf` for
Windows CRLF worktrees) and accepts the run only when the regenerated
`story_bundle.json` (`07185bc0...`), `story_index.json` (`b587603b...`) and
fragment match the committed files byte-for-byte; the JSON result reports
`schema_eol_equivalent: true` and `schema_eol_variant`. Any real metadata drift
still fails. Do not regenerate the bundle from the LF schema for shipping: the
resulting `command_schema_sha256` (`d53eb1ef...`) is rejected by the C++
runtime; convert a schema copy to CRLF and pass it via `--schema` instead.

### `counts`

The 24 keys in the oracle table above. Values are computed by the compiler from
the normalized assets and checked against both `EXPECTED_COUNTS` in Python and
`oracle_counts()` in C++. The C++ verifier also checks the bundle's reported
`counts` object equals the oracle and recomputes every count from the bundled
assets.

### `command_classes`

Object keyed by command class name. All 173 observed command classes are listed;
each entry has:

- `super_type`: schema parent class (`null` if none)
- `dispatch`: `typed` (37), `silent` (4), or `generic` (132)
- `event_kind`: typed event kind for `typed` classes (omitted otherwise)
- `generic`: boolean; `true` for the 132 generic classes
- `export_count`: total command exports of this class in the corpus
- `script_count`: number of assets using this class
- `observed_properties`: sorted property names actually present in exports
- `schema_properties`: command-schema property descriptors (`name`, `type` with
  UE kind and optional `enum`/`struct`/`inner` metadata)

`generic_command_classes` is the sorted array of the 132 class names with
`generic: true`; `condition_classes` is the sorted array of the 41 observed
condition class names. `silent` classes are `CBS_Command_Comment`,
`CBS_Command_Label`, `CBS_Command_Case`, and `CBS_Command_Weight`; they affect
VM control flow (labels/cases/weights) but emit no output event.

### `assets` (script entries)

Each element is one normalized EventScript, sorted by `script_id`, and is
directly consumable by r02's `ScriptLibrary::load_from_json_text` (which reads
`asset_path`, `event_script_category`, `event_script_relative_path`,
`root_export_index`, `execution_order_export_indices`, and `exports`). Asset
fields:

- `script_id`: canonical ID = basename of `asset_path` lowercased; matches
  `^[a-z0-9][a-z0-9_]*$` and is globally unique (for example
  `CS_Battle_Start` -> `cs_battle_start`).
- `asset_path` / `canonical_path`: normalized package path
  `/Game/Bacchus/EventScript/<Category>/<Basename>` (no trailing object suffix).
- `basename`, `relative_path`, `category`: path components.
- `event_script_category`, `event_script_relative_path`: loader-visible aliases
  kept by r02's parser.
- `root_export_index`: index of the final export (class `CBS_ScriptAsset`).
- `root_node`: `"<script_id>#<root_export_index>"`.
- `execution_order_export_indices`: top-level execution order (the root
  `Commands` reference array); required non-empty entries at the VM entry point.
- `entry_nodes`: `["<script_id>#<index>", ...]` in execution order.
- `counts`: per-script `{nodes, roots, commands, conditions, entry_nodes,
  properties, references, localization_refs}`.
- `exports`: normalized node array, indexed by array position = `export_index`.
- `localization_refs`: FText references in this script, each
  `{export_index, node_id, property, history_type, table_id, key, source_string}`.
- `sha256`: `canonical_sha256(entry)` over the entry without this field.

Each export/node has:

- `export_index`: contiguous `0..N-1` matching the array position.
- `node_id`: `"<script_id>#<export_index>"`.
- `name`: original export object name; `class_name`: original class name.
- `role`: `root`, `command`, or `condition`.
- `dispatch`: `root`, `typed`, `silent`, `generic`, or `condition`.
- `event_kind`: present for `typed` command classes; names the VM output event
  kind (for example `dialogue`, `wait_choice`, `run_script`).
- `outer_export_index`, `top_level_order`: original nesting/order metadata
  (`null` when absent); `is_root`: boolean.
- `properties`: ordered `{name, type, value}` list. Types keep the decoded UE
  property kind (`BoolProperty`, `FloatProperty`, `IntProperty`, `EnumProperty`,
  `NameProperty`, `StrProperty`, `TextProperty`, `StructProperty`,
  `ArrayProperty`); values are typed JSON (`FText` objects carry `flags`,
  `history_type`, `table_id`, `key`, and optional `namespace`,
  `source_string`, `localized_string`). Values are validated against the r02
  command schema property kinds at compile time.
- `references`: present only on nodes with reference-array properties; maps
  property name (`Commands`, `ThenCommands`, `ElseCommands`, `SubCommands`,
  `Conditions`, `Cases`, `Candidates`) to target node IDs. Target roles are
  enforced (`command`, `condition`, `CBS_Command_Case`, `CBS_Command_Weight`).
- `script_target`: present only on `CBS_Command_RunScript`; object
  `{raw, normalized, target_script_id, resolved}` where `target_script_id` is
  `null` when `resolved` is `false`.

References in the decoded payload use UE `package_index` (`target export + 1`);
the bundle rewrites them to canonical node IDs and preserves the decoded
reference arrays as validation input.

## `story_index.json` schema

Split metadata and reverse indexes derived from the bundle:

- `schema`: `dgps4.story_index/1`, `producer`: compiler id.
- `bundle`: `{path: "story_bundle.json", schema: "dgps4.story_bundle/1",
  sha256, bytes}`; the C++ verifier requires `sha256` and `bytes` to match the
  loaded bundle.
- `source`, `counts`: same content as the bundle.
- `scripts`: 126 summary records with `script_id`, `asset_path`,
  `canonical_path`, `basename`, `relative_path`, `category`,
  `root_export_index`, `root_node`, `entry_nodes`, `entry_export_indices`,
  `counts`, `sha256`, and `bytes` (compact JSON byte length of the asset entry).
- `command_classes`: counts (`total`, `specialized`, `typed_event`, `silent`,
  `generic`) plus sorted `specialized_classes`, `typed_event_classes`,
  `silent_classes`, and `generic_classes` arrays.
- `condition_classes`: sorted array of 41 condition classes.
- `localization`: `{ref_count: 1108, unique_keys: 774, named_table_count: 9,
  base_ref_count: 1, tables, keys}`. `tables` maps each named
  `DA_LocalizeTextData_*` table to `{ref_count, key_count}`; `keys` maps each
  FText key to `{table_id, ref_count, script_ids}` (sorted script IDs). The one
  `Base` history-type reference has `table_id: null` and is counted in
  `base_ref_count` rather than in a named table.

## `story_fragment.json` (`dg.asset-fragment/1`)

Manifest fragment consumed by `tools/assets/build_manifest.py`:

- `schema`: `dg.asset-fragment/1`, `producer`: `x06-story/1.0`, plus a short
  clean-room note.
- `entries`:
  - `path: "data/story/scripts"`, `type: "data"`, `format: "json"`,
    `source: "story_bundle.json"`, `residency: "preload"`, `priority: 20`,
    `meta: {dataset: "story_scripts", encoding: "utf-8", schema:
    "dgps4.story_bundle/1"}`.
  - `path: "data/story/index"`, `type: "data"`, `format: "json"`,
    `source: "story_index.json"`, `residency: "preload"`, `priority: 21`,
    `meta: {dataset: "story_index", encoding: "utf-8", schema:
    "dgps4.story_index/1"}`.

## Per-script split entries (`--split-dir`)

`compile_story.py --split-dir DIR` writes 127 files: 126 `"<script_id>.json"`
runtime entries plus `split_index.json`.

- Per-script entry schema `dgps4.story_script_entry/1`:
  `{schema, producer, script_id, script_sha256, assets: [<single asset entry>]}`.
  It is loadable by `ScriptLibrary::load_from_json_text`; `script_sha256`
  equals the asset entry's `sha256`.
- `split_index.json` schema `dgps4.story_split_index/1`:
  `{schema, producer, bundle_sha256, scripts: [{script_id, file, sha256, bytes}]}`
  sorted by filename. `sha256`/`bytes` cover the exact per-script file bytes.

The host CLI with `--split-dir` checks: every expected file exists and matches
`split_index.json` hashes/sizes, each entry loads as exactly one script with
metadata identical to the bundled asset, each split script's isolated VM trace
matches the same single script taken from the bundle, and the combined 126
split entries reproduce the full-bundle forward VM trace.

## Runtime loading and VM smoke verification

`dg::story::verify_story_bundle_text(bundle_text, index_text = {})` and
`verify_story_bundle_file(bundle_path, index_path = {}, split_dir = {})` in
`src/story/src/bundle.cpp` perform, without throwing:

1. Strict JSON parse and schema/source/count/catalog checks.
2. `ScriptLibrary::load_from_json_text` load of the bundle; script count 126.
3. Asset-by-asset validation of canonical IDs, paths, root/entry nodes,
   execution order, node roles/dispatch, typed property values against schema,
   all 6,421 identifier references, `RunScript` resolution (152 resolved + the
   one known missing target), and all 65 `Jump` targets.
4. Localization key/table aggregation and key cross-script consistency.
5. Deterministic VM smoke of all 126 scripts through `ScriptVm` with seed
   `12345`, `max_commands_per_step = 20000`, `max_call_depth = 32`, driving
   timers/advance/choice/external waits deterministically, forward and reverse
   script order. Expected result: 126 finished, 0 faulted, 0 stuck, 3,182
   output events, 4,699 executed commands, 324 diagnostics, identical
   forward/reverse XOR trace hash. The current host build reports trace hash
   `97ac94bb6086d825` (forward/reverse equal); the verifier always enforces
   equality and reports the hash, while pinning that value in
   `kOracleTraceHash` remains optional to avoid coupling to floating-point
   serialization across toolchains.
6. Optional `story_index.json` consistency (bundle hash/bytes, counts, script
   summaries, class lists, localization tables/keys) and optional split
   directory checks.

`verify_story_bundle_file` also reports clean errors for missing files,
malformed JSON, schema/source/count/index mismatches, missing scripts, loader
failures, wrong node IDs, and tampered index/split content; failures are
collected in `BundleReport::errors` with `ok == false`.

## Generic command classes (132)

Classes whose `dispatch` is `generic` are executed by `ScriptVm`'s generic
handler: the VM emits an `OutputEvent` with `kind: "command"`, the command
class/name, and its typed property payload as the raw command intent (no
gameplay semantics are invented in the clean-room VM yet). These 741 exports are
preserved losslessly in the bundle so future gameplay systems can bind them.
There are 128 `BCS_ChobiCommand_*` classes and 4 `BP_ChobiCommand_*` classes
(the complete sorted list from `generic_command_classes`):

- `BCS_ChobiCommand_AchieveEnding`
- `BCS_ChobiCommand_Achievement`
- `BCS_ChobiCommand_AddCoin`
- `BCS_ChobiCommand_AddGlass`
- `BCS_ChobiCommand_AdvanceChallengeRounds`
- `BCS_ChobiCommand_ApplyBattleStartBonus`
- `BCS_ChobiCommand_ApproveLevelAdvance`
- `BCS_ChobiCommand_ArrangeGlassesSymmetric`
- `BCS_ChobiCommand_BoardEndFaceToCamera`
- `BCS_ChobiCommand_BoardFaceToCamera`
- `BCS_ChobiCommand_BreakAllGlasses`
- `BCS_ChobiCommand_CameraShake`
- `BCS_ChobiCommand_ChangeComicImage`
- `BCS_ChobiCommand_ClearFamRoomMorningTalk`
- `BCS_ChobiCommand_ClearVoiceEffect`
- `BCS_ChobiCommand_ComicBlackOut`
- `BCS_ChobiCommand_CountUpFamAlcoholMax`
- `BCS_ChobiCommand_DestroyActor`
- `BCS_ChobiCommand_DisablePlayerControl`
- `BCS_ChobiCommand_EnableDrunkEffect`
- `BCS_ChobiCommand_EnablePlayerControl`
- `BCS_ChobiCommand_EndBoardDrinkPreview`
- `BCS_ChobiCommand_EndComic`
- `BCS_ChobiCommand_EndMainGame`
- `BCS_ChobiCommand_HideBoard`
- `BCS_ChobiCommand_HideComicBlackOut`
- `BCS_ChobiCommand_HideDeathCall`
- `BCS_ChobiCommand_HideEnding`
- `BCS_ChobiCommand_HideFrame`
- `BCS_ChobiCommand_HideFullscreenMovie`
- `BCS_ChobiCommand_HideGlowImages`
- `BCS_ChobiCommand_HideInputGuide`
- `BCS_ChobiCommand_HideNoise`
- `BCS_ChobiCommand_HideOverkillBonus`
- `BCS_ChobiCommand_HidePlayerAnim`
- `BCS_ChobiCommand_HideScreenImage`
- `BCS_ChobiCommand_HideSearchFam`
- `BCS_ChobiCommand_HideSubLevel`
- `BCS_ChobiCommand_HideWhiteOut`
- `BCS_ChobiCommand_LockInput`
- `BCS_ChobiCommand_MarkPaintingSeen`
- `BCS_ChobiCommand_MarkTipAcquired`
- `BCS_ChobiCommand_MoveComicImage`
- `BCS_ChobiCommand_PauseMovie`
- `BCS_ChobiCommand_PlayFamTrickCutIn`
- `BCS_ChobiCommand_PlayFullscreenFlipbook`
- `BCS_ChobiCommand_PlayFullscreenMovie`
- `BCS_ChobiCommand_PlayMovie`
- `BCS_ChobiCommand_PlayPlayerAnim`
- `BCS_ChobiCommand_PlaySequence`
- `BCS_ChobiCommand_PlaySkillMovie`
- `BCS_ChobiCommand_PlayStaffRoll`
- `BCS_ChobiCommand_PreloadClass`
- `BCS_ChobiCommand_PreloadFamAnim`
- `BCS_ChobiCommand_PreloadFamTrickCutIn`
- `BCS_ChobiCommand_PreloadMovie`
- `BCS_ChobiCommand_PrepareBoardDrinkPreview`
- `BCS_ChobiCommand_RadialBlur`
- `BCS_ChobiCommand_RecordOneNight`
- `BCS_ChobiCommand_ReleaseWinCamera`
- `BCS_ChobiCommand_RemoveAllGlasses`
- `BCS_ChobiCommand_ResetCameraOffset`
- `BCS_ChobiCommand_ResetDepthOfField`
- `BCS_ChobiCommand_ResetScreenDark`
- `BCS_ChobiCommand_ResetVignette`
- `BCS_ChobiCommand_RestartMainGame`
- `BCS_ChobiCommand_ResumeSearchMode`
- `BCS_ChobiCommand_RetryFromLastBattleOnRetry`
- `BCS_ChobiCommand_RetryFromPreviousSearchOnRetry`
- `BCS_ChobiCommand_RetryFromSearchOnRetry`
- `BCS_ChobiCommand_SetActorTexture`
- `BCS_ChobiCommand_SetCameraFOV`
- `BCS_ChobiCommand_SetCameraOffset`
- `BCS_ChobiCommand_SetChallengeBGMLevel`
- `BCS_ChobiCommand_SetComicDialoguePosition`
- `BCS_ChobiCommand_SetDepthOfField`
- `BCS_ChobiCommand_SetDrunkEffectLevel`
- `BCS_ChobiCommand_SetFamInRoom`
- `BCS_ChobiCommand_SetFamRoomDocumentsRead`
- `BCS_ChobiCommand_SetGlassLabel`
- `BCS_ChobiCommand_SetGoddessFragmentDisplayHidden`
- `BCS_ChobiCommand_SetKeyItemDisplayHidden`
- `BCS_ChobiCommand_SetPlayerInFamRoom`
- `BCS_ChobiCommand_SetPlayerLocation`
- `BCS_ChobiCommand_SetPlayerRotation`
- `BCS_ChobiCommand_SetPresentationLevel`
- `BCS_ChobiCommand_SetScreenDark`
- `BCS_ChobiCommand_SetVignette`
- `BCS_ChobiCommand_SetVoiceEffect`
- `BCS_ChobiCommand_ShowBlackBelt`
- `BCS_ChobiCommand_ShowBoard`
- `BCS_ChobiCommand_ShowBoardDrinkPreview`
- `BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview`
- `BCS_ChobiCommand_ShowComicChromaKey`
- `BCS_ChobiCommand_ShowComicFlipbook`
- `BCS_ChobiCommand_ShowComicImageOverlay`
- `BCS_ChobiCommand_ShowDeathCall`
- `BCS_ChobiCommand_ShowEnding`
- `BCS_ChobiCommand_ShowGlowImage`
- `BCS_ChobiCommand_ShowGrowthScreen`
- `BCS_ChobiCommand_ShowGrowthScreenLeftOnly`
- `BCS_ChobiCommand_ShowInputGuide`
- `BCS_ChobiCommand_ShowItemGet`
- `BCS_ChobiCommand_ShowLevelRoundBanner`
- `BCS_ChobiCommand_ShowLevelUp`
- `BCS_ChobiCommand_ShowMainGameHud`
- `BCS_ChobiCommand_ShowNoise`
- `BCS_ChobiCommand_ShowOverkillBonus`
- `BCS_ChobiCommand_ShowRabbitMemo`
- `BCS_ChobiCommand_ShowScreenImage`
- `BCS_ChobiCommand_ShowSearchFam`
- `BCS_ChobiCommand_ShowSoulResult`
- `BCS_ChobiCommand_ShowSubLevel`
- `BCS_ChobiCommand_ShowTipsList`
- `BCS_ChobiCommand_ShowTutorial`
- `BCS_ChobiCommand_SpawnActor`
- `BCS_ChobiCommand_SpawnEffect`
- `BCS_ChobiCommand_StartComic`
- `BCS_ChobiCommand_StartComicNoSkip`
- `BCS_ChobiCommand_StopEffect`
- `BCS_ChobiCommand_StopEffectImmediate`
- `BCS_ChobiCommand_StopFullscreenFlipbook`
- `BCS_ChobiCommand_StopMovie`
- `BCS_ChobiCommand_TiltBoard`
- `BCS_ChobiCommand_UseBarDrink`
- `BCS_ChobiCommand_VanishActor`
- `BCS_ChobiCommand_WarpPlayer`
- `BCS_ChobiCommand_WhiteOut`
- `BP_ChobiCommand_AddCoinBattleWin_C`
- `BP_ChobiCommand_HideCoinUI_C`
- `BP_ChobiCommand_HideSelectGlassGuide_C`
- `BP_ChobiCommand_ShowSelectGlassGuide_C`
