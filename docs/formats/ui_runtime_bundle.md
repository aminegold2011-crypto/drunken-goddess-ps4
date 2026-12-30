# UI runtime data bundle `dgps4.ui_runtime_bundle/1`

Status: implemented by `tools/assets/compile_ui_layouts.py` (task `x07`).
The compiler turns the committed e06 UI layout extraction
(`analysis/ui/layouts/`, schema `dgps4.ui_widget_layout/1`, documented in
`analysis/ui/layouts/README.md`) into one deterministic runtime dataset for
the UI runtime (r06) and asset pipeline (x13/r13), plus a reference integrity
report and a single-entry `dg.asset-fragment/1` fragment.

Inputs are only committed JSON: 101 layout packages, the layout index and
screen map, texture/font/audio inventories, the extracted-audio manifest, the
localization key index, `game_levels.json`, and the committed gameplay dataset
files referenced by external data-asset properties. No original game binaries
are read, and no original payloads are embedded.

Related specifications:

- `docs/formats/asset_fragment.md` - `dg.asset-fragment/1` fragment schema.
- `docs/ps4/asset_manifest.schema.json` - final manifest and `data` entry `meta` shape.
- `analysis/ui/layouts/README.md` - source layout evidence (`dgps4.ui_widget_layout/1`).

## 1. Workflow

```text
analysis/ui/layouts/** + analysis inventories
   -> tools/assets/compile_ui_layouts.py
      -> analysis/ui/runtime/ui_layouts_bundle.json   dgps4.ui_runtime_bundle/1
      -> analysis/ui/runtime/reference_integrity.json dgps4.ui_reference_integrity/1
      -> analysis/ui/ui_fragment.json                 dg.asset-fragment/1
tools/assets/build_manifest.py --fragment analysis/ui/ui_fragment.json --verify
   -> data/ui/layouts packed as data/ui/layouts (type data, format json, preload, priority 32)
```

Commands:

```powershell
python tools/assets/compile_ui_layouts.py                 # regenerate the three outputs
python tools/assets/compile_ui_layouts.py --check         # exit 1 if committed outputs are stale
python tests/assets/test_compile_ui_layouts.py -v         # 17 integrity/determinism tests
python tools/assets/build_manifest.py --fragment analysis/ui/ui_fragment.json --out <tmp>/manifest.json --verify --json
```

`--repo DIR` and `--out-bundle/--out-report/--out-fragment FILE` override the
defaults when testing alternate trees. The compiler is Python 3 standard
library only.

## 2. Determinism and provenance

All three outputs are canonical JSON: UTF-8 (no `\u` escaping of non-ASCII),
`indent=2`, sorted keys, LF line endings, one trailing newline. There are no
timestamps and no absolute host paths, so repeated runs on identical inputs
are byte-identical.

`provenance` records every input file (`path`, `bytes`, `sha256`) in sorted
order: the 8 fixed inputs, the 101 widget layout files, and the 6 external
gameplay dataset files. `input_digest_sha256` is the SHA-256 of the sorted
`"<path>:<sha256>\n"` line list. The integrity report embeds the bundle's
`bytes` and `sha256` under `bundle_artifact`; the bundle only points at the
report path/summary, so there is no hash cycle. The fragment entry carries the
bundle `raw_size` and `sha256` so `build_manifest.py` can verify the source
payload before packing.

## 3. Canonical runtime paths

x07 defines forward-compatible canonical runtime paths for the assets the UI
layouts reference. The converter fragments expected from x01 (textures), x02
(fonts), x03 (audio), x04 (video), x05/x13/r10 (materials, UI widget runtime)
must either emit these same paths or update `RefResolver` in
`tools/assets/compile_ui_layouts.py` and regenerate the bundle together.

All `runtime_path` values obey the manifest idpath rules: lowercase ASCII
`[a-z0-9._-]` segments separated by `/`, total length 3..120, segment length
1..64, no trailing dots, no DOS device names.

| Kind | Rule | Example |
| --- | --- | --- |
| Texture2D | `textures/ui/<slugged converted_filename without .png>`. The `Bacchus/Art/UI/` prefix is stripped; `Bacchus/Art/` becomes `art/`; `Bacchus/EventScript/` becomes `eventscript/`; other `Bacchus/` paths become `other/`; paths over 120 chars collapse to `textures/ui/<leaf>_<sha1(asset_path)[:8]>`. Non-ASCII/spaces become `_`. | `textures/ui/art/character/ghost/texture_menu/t_ghost_a_menu/t_ghost_a_menu_0001` |
| Texture2DArray layer | Same texture rule applied to each extracted layer PNG (`source_converted_filename`). Registered as role `texture_array_layer`; the array itself stays `not_converted`. | `textures/ui/art/character/player/media/t2darray_choise_wait/layer_000` |
| PaperSprite texture | Same texture rule applied to the underlying Texture2D (`..._Sprite` stripped), role `paper_sprite_texture`. | `textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/t_glass_a_typea_loop_0001` |
| Composite Font | `fonts/stacks/<snake(composite_name)>`; faces `fonts/faces/<snake(face_stem)>`. | `fonts/stacks/font_main`, `fonts/stacks/font_heading` |
| Font face wrapper | `fonts/faces/<snake(display_name)>` (wrapper asset name without `_Font` suffix); its wrapped face has the same path. | `fonts/faces/amarante_regular`, `fonts/faces/mi_sans_demibold`, `fonts/faces/promptfont` |
| SoundWave | `audio/se/<slug(SoundWave name)>`; decoded WAV path stays in `extracted_wav_path` (`SE/<Name>.wav`). | `audio/se/cancelselected` |
| FileMediaSource | `video/<slugged movie_rel>` keeping `.mp4`. | `video/logo/t_prerender_op_en.mp4` |
| Widget class | `ui/widgets/<lower asset_name>`; points at a package record in `packages`. | `ui/widgets/wb_boot` |

`snake()` lowercases, converts non-alphanumeric runs to `_`, and splits
lower/digit-to-upper transitions (`MiSans` -> `mi_sans`, `Opendialog` ->
`opendialog`). Duplicate font stems in the inventory are collapsed to one
canonical face per stem (preferring `ufont`, then a `converted/` payload,
then larger `font_bytes`, then id).

Asset families that are referenced but have no standalone runtime payload are
not given invented runtime paths; they are classified in the integrity report
instead (section 9).

## 4. Bundle top-level layout

| Key | Contents |
| --- | --- |
| `schema` | `"dgps4.ui_runtime_bundle/1"`. |
| `generator` | `tool`, `version`, `producer` (`"x07-ui-layouts/1.0"`). |
| `provenance` | Input file records, combined `input_digest_sha256`, task id, and notes on limitations. |
| `conventions` | Machine-readable summary of path rules, reference statuses, normalization rules and forward compatibility. |
| `summary` | Aggregate counts (see below). |
| `screens` | 17 screen entries in `screen_order` (16 populated + empty `misc`). |
| `level_ui_screen_groups` | Inferred shared screen groups `gameplay` and `shell`, each with `screens` and `basis`. |
| `levels` | 5 level entries from `DA_GameLevel_01..05`. |
| `levels_info` | Level count, group names, and the inference basis note. |
| `localization` | Role table, language list, resolved StringTable keys, missing keys. |
| `assets` | Runtime asset tables: `textures`, `fonts`, `sounds`, `videos`, `widgets`, `external_datasets`. |
| `reference_integrity` | `report_path` and a copy of the integrity summary. |
| `packages` | Map `asset_name` -> normalized package record (101 entries). |

### 4.1 Summary

Current committed build:

- 101 packages, 1,028 widgets, 928 widget slots, 279 texts, 77 animations in
  33 packages, 183 tracks/sections, 829 animation keys, 139 animation bindings,
  139 possessables, 9 packages with 31 dynamic component-delegate bindings.
- 17 screens (16 with packages; `misc` is empty), 5 levels.
- 154 unique references, 381 `asset_refs` entries, 583 `referenced_by`
  occurrences: 124 `resolved`, 9 `external_dataset`, 16 `not_converted`,
  4 `runtime_owned`, 1 `engine_internal`, 0 unexplained, 0 missing runtime
  assets.
- Runtime assets: 93 textures (81 direct + 11 Texture2DArray layer + 1
  PaperSprite texture), 5 font entries (2 composite stacks + 3 face wrappers,
  17 distinct face paths), 10 SoundWaves, 4 FileMediaSources, 23 widget
  classes, 9 external datasets.
- 91 StringTable keys (142 occurrences) all resolved against
  `analysis/text/localization_map.json`; 0 missing keys. 279 text bindings:
  224 widget-owned, 55 CDO defaults; 142 StringTable keys, 126 literals,
  11 culture-invariant strings.
- 14 widgets carry `WidgetNavigation` metadata; 34 packages / 145 widgets use
  a `UINav*` class hierarchy; 153 widgets are focusable (145 UINav + 8 native
  `Button`s); 10 widgets have an explicit `IsFocusable=false`.

## 5. Package records

`packages[asset_name]`:

| Field | Notes |
| --- | --- |
| `asset_name`, `package`, `file` | From `index.json` / layout header. |
| `class`, `parent_class`, `class_hierarchy` | From `index.json`. |
| `runtime_path` | `ui/widgets/<lower asset_name>`. |
| `screens` | `{primary, secondary[], groups[]}` cross-checked against `screens.json`. |
| `root_widget`, `root_widget_class`, `native_rooted` | `WB_OverkillBonus` has no serialized widget tree (`native_rooted=true`, empty `widgets`, null root). |
| `counts` | `exports`, `widgets`, `widget_slots`, `texts`, `animations`, `asset_refs`, `dynamic_bindings`, `navigation_widgets`, `ui_nav_widgets`, `focusable_widgets`, `explicit_focusable_widgets`, `explicit_focusable_false`, `inferred_focusable_widgets`, `inline_texts`, `font_nodes`. |
| `slot_class_counts` | Per-package slot class histogram. |
| `text_counts` | `by_scope`, `by_kind`, `by_history`. |
| `animation_names` | From the WidgetBlueprint. |
| `widgets` | Normalized widget nodes (section 5.1). |
| `texts` | Normalized FText bindings with parsed `location` (section 5.3). |
| `animations` | Normalized animations (section 6). |
| `dynamic_bindings` | Normalized `ComponentDelegateBinding` entries. |

Omitted from the source layout files: `defaults` and `extra_properties` CDO
dumps (79.9 KB / 2.6 KB raw, available for text and asset refs through
`texts[]` and `asset_refs[]`), `cooked_property_guids`, `orphan_widget_paths`,
`unresolved_refs`, `issues`, and duplicate `counts.widgets_reachable` /
`slot_exports`. The compiler raises `CompileError` if any source package has
orphan widgets, unresolved refs or issues, or if any source count disagrees
with the parsed arrays, so omitting those always-empty lists loses no
information.

### 5.1 Widget nodes

Fields: `path`, `name`, `export_index`, `class`, `class_hierarchy`, `parent`,
`depth`, `slot` (or null for the root), `visibility` (with the
`ESlateVisibility::` prefix stripped), `render_opacity`, `properties`,
`children` (paths), `focus`, and optional `b_is_variable` (only when true),
`text`, `font`, `render_transform`, `render_transform_pivot`, `navigation`.

Omitted from source widget records: `reachable_from_root` (always true,
enforced) and `children_count` (`len(children)`). Child and parent paths are
validated to exist in the same package.

Property normalization (`properties`, inline `font`,
`render_transform*`):

- Nested FText dicts (`history_type` + `localized_string`/`culture_invariant_string`)
  become the normalized text record from section 5.3 (without `location`).
- Nested object references (`{name,class,path,kind,...}`) become
  `{name,class,ue_path,kind,status}` plus either `runtime_path` or
  `reason_code`/`reason` and any extra resolution fields (see section 9).
  `declared_class` is added when the effective class differs (inferred
  None-class refs keep `declared_class: null` and `inferred_class: true`).
  Local export subobject refs inside widget properties (`kind: "export"`,
  e.g. `Navigation` -> `WidgetNavigation`) become `runtime_owned` with
  `reason_code: "navigation_rules_not_serialized"` and keep `export_index`.
  These nested refs also appear in the integrity report's per-ref
  `referenced_by` lines even when the source `asset_refs` entry count differs.
- Other values (structs, arrays, scalars, UE enum strings such as
  `ETextJustify::Center`) are copied unchanged.

### 5.2 Slot normalization

Common fields: `class`, `export_index`, `order`; the source `export` string is
dropped. Raw UE enum prefixes are normalized:

- `CanvasPanelSlot`: `layout_data{anchors{min{x,y}, max{x,y}}, offsets{left,top,right,bottom}, alignment{x,y}}`, `auto_size`, `z_order`.
- `GridSlot`: `row`, `column`, `layer`, plus padding and alignments.
- `HorizontalBoxSlot`, `VerticalBoxSlot`: `size{rule, value}` (`ESlateSizeRule::` stripped, lowercase: `automatic` / `fill`), padding, alignments.
- `OverlaySlot`, `BorderSlot`, `ButtonSlot`, `SizeBoxSlot`, `WidgetSwitcherSlot`: padding and alignments.
- `ScrollBoxSlot`: padding and `horizontal_alignment` only.
- `ScaleBoxSlot`: alignments only.

`padding` is always `{left, top, right, bottom}`. `horizontal_alignment` /
`vertical_alignment` have `EHorizontalAlignment::HAlign_` /
`EVerticalAlignment::VAlign_` stripped and are lowercased (`fill`, `center`,
`left`, `right`, `top`, `bottom`).

### 5.3 Text records and localization

Inline node `text` and property FText values:

- `kind`: `string_table` | `literal` | `culture_invariant` (`None` history with
  a `culture_invariant_string`).
- `history_type`, `flags`, `key`, `text`, `source_string`,
  `localized_string`.
- StringTable entries additionally carry `table` (logical table `UI`, `Trick`,
  `System` from `localization_map.json` `key_index`), `source_table` (the
  serialized asset name such as `DA_LocalizeTextData_UI`), `namespace`, and
  `key_resolved`. Literal entries keep `namespace`. Culture-invariant entries
  keep `culture_invariant_string`.

Package `texts[]` are the authoritative 279 entries and add a parsed
`location`: `widget:<widget_path>.<property>` becomes
`scope: "widget"`, `widget_path`, `property`; `default:Default__<class>[.<struct>].<property>`
becomes `scope: "default"`, `cdo_class`, optional `cdo_struct`, `property`.
`cdo_class` is validated against the package class (nested struct CDOs such as
`WB_CommonDialogue_ForSearch_C.InteractPointData` keep the struct in
`cdo_struct`). Every widget-scoped location is validated to exist in the
package widget tree.

`localization` holds `languages` (15), `used_tables` (`UI`, `Trick`, `System`
with their `DA_LocalizeTextData_*` asset paths), `text_keys` (key -> `table`,
`namespace`, `occurrences`, `packages`, `source_tables`) and `missing_keys`
(empty). Keys are resolved by logical table only; actual localized strings
remain the responsibility of the text pipeline (`analysis/text/`).

### 5.4 Focus and navigation metadata

`focus` is present on every widget node as
`{focusable, source, ui_nav}`:

- `source: "explicit"` when the widget serializes `IsFocusable` (all 10 are
  `false` today; the raw property is also retained in `properties`).
- Otherwise `source: "inferred_class"` when the class hierarchy contains a
  `UINav*` class or a native focusable ancestor (`Button`, `CheckBox`,
  `Slider`, `EditableText`, `ComboBoxString`), else `source: "class_default"`.
- `ui_nav` is true when any `class_hierarchy` entry starts with `UINav`.

Widgets with a `Navigation` property (14 subobject references) get:

```json
"navigation": {
  "present": true,
  "class": "WidgetNavigation",
  "widget_navigation": "WidgetNavigation_3",
  "export_index": 22,
  "rules_extracted": false
}
```

and their normalized `properties.Navigation` resolves to `runtime_owned` with
`reason_code: "navigation_rules_not_serialized"`. e06 layouts do not serialize
the per-direction focus rules, so none are invented here.

## 6. Animations and dynamic bindings

77 animations across 33 packages; the compact form keeps every track,
section, easing, channel and keyframe:

- Animation: `name`, `export_index`, `display_label`, `signature`,
  `movie_scene`, `playback_range`, `display_rate`, `possessables[]`
  (`name`, `guid`, `parent_guid`, `tags`), `animation_bindings[]` and
  `bindings[]`.
- `animation_bindings[]`: `widget`, `slot_widget` (all null),
  `guid`, `is_root_widget` (14 true), `dynamic_binding` (null unless non-empty).
- `bindings[]`: `object_guid`, `widget`, `track_count`, `tracks[]`.
- Track: `export`, `export_index`, `class`, `signature`,
  `property{name, path, use_class_lookup}`, `section_count`, `sections[]`,
  optional `extra` (`Enum` ref normalized to `enum` name).
- Section: `export`, `export_index`, `class`, `signature`, `range` (null in 5
  sections), `easing{ease_in, ease_out -> {name, class}}`, `properties`
  (small raw maps such as `TransformMask`/`BlendType`/`EvalOptions`),
  `channels` keyed by channel name (`FloatCurve`, `ByteCurve`, ...).
- Channel: `pre_infinity_extrap`, `post_infinity_extrap`, `has_default_value`,
  `default_value`, `keys[]`, optional `tick_resolution`, optional `enum` name.
  Keys keep `frame`, `value` and optional tangent/interp fields verbatim
  (802 standard keys, 22 with `leave_tangent`, 4 minimal, 1 with
  arrive/leave tangents). Frame units and `display_rate` are source values.
- `dynamic_bindings[]` normalizes the 9 packages' `ComponentDelegateBinding`
  objects (`export`, `export_index`, `class`, `bindings[]` with
  `array_property`, `component`, `delegate`, `function`; 31 entries).

Frame transforms are retained as data only; evaluation semantics belong to
the UI runtime.

## 7. Screens and level map

`screen_order` entries are copied in order with `id`, `order`,
`package_count`, `primary_packages`, `secondary_packages`, `packages`
(primary then secondary), `totals`, `empty`. Every package is primary in at
most one screen; its `screens.groups` equals `{primary} U secondary` and is
validated against `index.json`. `misc` is the only empty screen.

`levels[]` keeps, per `DA_GameLevel_*` asset: `name`, `asset`, `class`,
`level_index` (`LevelIndex`; inferred 1 for `DA_GameLevel_01` from the asset
name with `level_index_source: "inferred_from_asset_name"`, explicit 2..5
otherwise), `round_count`, `rounds[]` (`internal_level`, `fam_table_level`,
`fam_alcohol_max`, `reroll_cost_base_override`; level 5 has 99 rounds),
`advance_condition` (`enabled`, `required_key_item_assets`,
`required_level_win_count`, `require_script_approval`), `search_bgm`,
`reroll_cost_base`, `battle_bgm_by_alcohol[]`, `key_items_lost_on_level_start[]`,
`key_items_returned_on_win[]`, `level_look`, optional `search_fam_texture`,
`fam_skill_item_count`, `fam_skill_items[]` (`asset`, `weight`,
`weight_scaling`, `change_cost`), `fam_skill_combo_base_chance`,
`fam_skill_combos[]` and `ui_screen_groups`.

`game_levels.json` contains no serialized screen or widget references, so
level-to-screen associations are inferred shared groups, flagged with
`ui_screen_groups_basis: "inferred_no_serialized_level_screen_links"` and a
`basis` note per group. Consumers must treat this mapping as inferred, not as
extracted data.

## 8. Runtime asset tables

`assets[table][runtime_path]`:

- `textures`: `name`, `class`, `ue_path`, `source_converted_filename`,
  `width`, `height`, `sha256`, `converted_bytes`, `role`
  (`direct` | `texture_array_layer` | `paper_sprite_texture`), `related_to` for
  derived entries. Texture2DArray layer PNGs (11) and the PaperSprite texture
  (1) are registered so the integrity report can point at real canonical
  paths.
- `fonts`: `name`, `class: "Font"`, `ue_path`, `kind`
  (`composite_stack` | `face_wrapper`), `runtime_path`, `face_count`, `faces[]`
  (`stem`, `runtime_path`, `type`, `font_file_path`, `font_bytes`,
  `payload_bytes`, `glyph_count`, `sha256{font_data, extracted_payload}`,
  `source_variant_count`); composite entries add `stack_name`, wrappers add
  `wrapper_name`. 5 entries reference 17 distinct face paths.
- `sounds`: `name`, `class: "SoundWave"`, `ue_path`, `category`, `duration_s`,
  `sound_class`, `extracted_wav_path`, `extracted_wav_bytes`.
- `videos`: `name`, `class: "FileMediaSource"`, `ue_path`, `movie_rel`,
  `size_bytes`, `sha256`, `format_duration_s`.
- `widgets`: `name`, `class: "WidgetBlueprintGeneratedClass"`, `ue_path`
  (package path), `asset_name`, `generated_class`, `screens`,
  `primary_screen`. 23 entries (21 direct + 2 inferred None-class refs).
- `external_datasets`: keyed by asset name; `name`, `class`, `ue_path`,
  `dataset_path`, `dataset_asset`, `dataset_kind`, `dataset_sha256`. These
  point at committed extracted files under `analysis/gameplay/extracted/` and
  are not repacked into this bundle.

## 9. Reference resolution and integrity report

The compiler pre-resolves all 154 unique `(declared_class, ue_path)` keys from
the source `asset_refs` (381 entries) in deterministic order so runtime asset
tables and collision handling are stable, then normalizes packages through the
same cache. The integrity report `analysis/ui/runtime/reference_integrity.json`
schema `dgps4.ui_reference_integrity/1` contains:

- `summary`: counts by status, effective/declared class and reason code,
  `resolved_or_external_refs`, `explained_unresolved_refs`,
  `unexplained_unresolved_refs`, missing asset/key counts, text binding
  checks, `related_runtime_assets`.
- `refs[]`: one entry per unique `(declared_class, ue_path)` with `name`,
  `declared_class`, effective `class`, `kind`, `ue_path`, `occurrences`
  (referenced_by lines), `asset_ref_entries`, `packages`, sorted
  `referenced_by`, `status`, `runtime_path` or `reason_code`/`reason` and
  resolution details (`width`/`height`, `face_count`, `movie_rel`,
  `bundle_package`, `layer_texture_paths`, `related_texture_runtime_path`,
  `dataset_path`/`dataset_asset`/`dataset_sha256`, ...).
- `unexplained[]` (must be empty) and `missing{runtime_assets,
  localization_keys, text_bindings, sounds_without_extracted_wav}`.
- `related_runtime_assets{texture_array_layer_paths, paper_sprite_texture_paths,
  font_face_paths}`.
- `bundle_artifact{path, schema, bytes, sha256}`.

Status vocabulary:

| Status | Meaning |
| --- | --- |
| `resolved` | Canonical `runtime_path` exists in this bundle's `assets` tables (texture/font/sound/video/widget). |
| `external_dataset` | Resolved to a committed extracted gameplay dataset (`dataset_path`, `dataset_asset`, `dataset_sha256`). |
| `not_converted` | Known asset deliberately outside the UI bundle; `reason_code` + `reason`. |
| `runtime_owned` | Runtime-created object with no payload (MediaPlayer; local WidgetNavigation subobject inside properties). |
| `engine_internal` | Engine script enum (`ESlateVisibility` in `/Script/UMG`). |
| `missing` / `unresolved` | Fails integrity (unexplained). The compiler emits these with `extra_note` rather than raising, so the report explains the failure; the committed build has none. |

Current classification (154 unique refs / 381 entries / 583 occurrences):

| Class | Unique | Status | Reason code / resolution |
| --- | --- | --- | --- |
| Texture2D | 81 | `resolved` | `textures.ui.*` |
| Font | 5 | `resolved` | 2 stacks (`font_main`, `font_heading`) + 3 face wrappers |
| SoundWave | 10 | `resolved` | `audio/se/*` + decoded WAV |
| FileMediaSource | 4 | `resolved` | `video/*` |
| WidgetBlueprintGeneratedClass | 21 | `resolved` | `ui/widgets/*` |
| (None-class soft object) | 3 | `resolved` | inferred Texture2D `T_CARD_I_99_Background` and inferred widget classes `WB_MainGame_BeforeStart_V2`, `WB_MainGame_DialogueText`; `inferred_class: true` |
| External data assets | 9 | `external_dataset` | `DA_Drink_0010/0020/0040` -> `drinks.json`; `DA_SkillItemV2_0001/0003` -> `skill_items.json`; `DA_StaffRoll` -> `ui/staff_rolls.json`; `DA_Tips` -> `data/tips.json`; `CS_Menu_Exit` -> `event_scripts/menu.json`; `DT_PlayerLevelStatus` -> `data/tables/DT_PlayerLevelStatus.json` |
| Material | 9 | `not_converted` | `material_not_converted` |
| MaterialInstanceConstant | 3 | `not_converted` | `material_instance_not_converted` |
| Texture2DArray | 2 | `not_converted` | `texture_array_not_converted`; `layer_texture_paths` (4 + 7 = 11 layers) |
| PaperSprite | 1 | `not_converted` | `paper_sprite_not_converted`; `related_texture_runtime_path` |
| NiagaraSystem | 1 | `not_converted` | `niagara_not_converted` |
| MediaPlayer | 4 | `runtime_owned` | `media_player_runtime_object` |
| Class `/Script/UMG.ESlateVisibility` | 1 | `engine_internal` | `engine_script_enum` |

Nested object references inside normalized properties/fonts are resolved
through the same resolver and also carry `status`; the committed build has
410 `resolved`, 25 `not_converted` and 14 `runtime_owned` nested refs and no
unexplained nested refs. The integrity report's top-level `refs[]` stays
keyed by source `asset_refs` entries; consumers walking normalized packages
must tolerate nested refs (`WidgetNavigation`, materials, arrays, sprites,
Niagara, fonts and textures) appearing there.

## 10. Fragment

`analysis/ui/ui_fragment.json` is a `dg.asset-fragment/1` fragment with
`source_root: "."` and one entry whose `source` (`runtime/ui_layouts_bundle.json`)
is relative to the fragment directory (`analysis/ui/`):

```json
{
  "path": "data/ui/layouts",
  "type": "data",
  "format": "json",
  "residency": "preload",
  "priority": 32,
  "codec": "auto",
  "meta": {"dataset": "ui_layouts", "encoding": "utf-8", "schema": "dgps4.ui_runtime_bundle/1"}
}
```

`raw_size` and `sha256` in the entry match the bundle bytes.
`build_manifest.py --fragment analysis/ui/ui_fragment.json --out <tmp> --verify`
packages the single entry into a `data` pack (`data/ui/layouts`) and verifies
the zlib payload round-trip. No timestamps are emitted, so the fragment itself
is deterministic; the manifest builder's `generated_utc` is its own output.

## 11. Limitations and follow-ups

- **WidgetNavigation rules are not serialized by e06.** Only presence,
  subobject name/export index and `rules_extracted: false` are recorded. A
  future extractor revision that serializes `WidgetNavigation` rules must
  extend this schema and regenerate.
- **Focusability is partly inferred.** Explicit `IsFocusable` exists on only
  10 widgets (all false); the remaining focusable flags come from the
  `UINav*` class hierarchy or native focusable widget classes. r06 should treat
  `source: "inferred_class"` as a heuristic, not extracted engine state.
- **Level-to-screen grouping is inferred.** `game_levels.json` has no screen
  links; `gameplay`/`shell` groups are assigned to every level and flagged as
  inferred. Do not use them for level-specific screen selection without
  runtime verification.
- **Texture2DArray is not converted as a GPU array.** Its 11 extracted layer
  PNGs are exposed as `not_converted` related `texture_array_layer` texture
  assets; array setup (layer ordering, GPU format) belongs to the texture
  pipeline (x01/r10).
- **PaperSprite is not converted.** Only the underlying Texture2D resolves
  (`paper_sprite_texture`); sprite geometry/pivot is not extracted here.
- **Materials/material instances and Niagara systems are not converted** and
  have no runtime assets yet; UI brushes referencing them keep their normalized
  ref with `status: "not_converted"` and `reason_code`.
- **External gameplay datasets are referenced, not repacked.** Runtime
  resource loading must load `dataset_path` from the gameplay/event-script
  fragments; `dataset_sha256` is the SHA-256 of the canonical JSON bytes of
  that file at compile time.
- **Videos are loose entries.** The UI fragment packs only the JSON dataset;
  video payloads already have their own manifest path (`video/*.mp4`) and are
  not bundled into the UI data pack.
- **`WB_OverkillBonus` is native-rooted** (no serialized WidgetTree); the
  package exists with zero widgets and null root. Runtime must implement its
  native class.
- **CDO `defaults`/`extra_properties` dumps are not embedded.** Their text and
  asset references are already merged into `texts[]` and `asset_refs[]`; any
  other default values must be read from the e06 layouts if needed.
- **Animation dynamic bindings are extracted as empty** (139 bindings all
  null function/params) and are preserved as such rather than invented.
- **Fonts are references only.** The bundle lists face paths and metadata
  (hashes, byte sizes, file paths from the font inventory); actual font
  payloads are produced by the font converter (x02/r10). Converters must emit
  the `fonts/stacks/*` and `fonts/faces/*` paths above or update the resolver.

## 12. Verification

- `python tools/assets/compile_ui_layouts.py` -> 101 packages, 1,028 widgets,
  928 slots, 279 texts, 77 animations, 17 screens, 5 levels, 154 unique refs,
  0 unexplained, 0 missing keys.
- `python tools/assets/compile_ui_layouts.py --check` -> exit 0.
- `python tests/assets/test_compile_ui_layouts.py -v` -> 17 tests OK:
  deterministic byte-identical rerun for all three outputs; tree/slot/text
  counts and link validation; every ref resolved or explained with a reason;
  nested refs checked; asset tables (fonts/stacks/faces, sounds, videos,
  widgets, textures); navigation/focus metadata; screens/levels; animation
  keyframe preservation against the raw layouts; fragment validation via
  `build_manifest.py --verify --json` (1 entry, 1 `data` pack, source SHA-256
  verified).
