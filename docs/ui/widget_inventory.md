# Recovered cooked UMG/UI widget trees, bindings and asset map (task p53)

Status: implemented by task `p53` (agent-41). Wave-5 derived inventory of every
shipped UMG widget Blueprint and every package those widgets reference, built
strictly from the original Windows shipping build (cooked IoStore packages + the
`.usmap` generated from the shipping executable). No original game binaries,
media payloads or host paths are embedded; only structure, paths, hashes and
localized strings are committed.

## Deliverables

| Path | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `analysis/ui/recovered_widget_trees.json` | 3,746,230 | `e0537d6412436d820e52729393b02cd355cab9169955cc0bad16fcdcbeddb481` | 101 widget package trees, slots, texts, animations, Kismet bindings, gaps |
| `analysis/ui/widget_assets_map.json` | 782,952 | `6ed5943a80ce3342b50be8bd076da392e0c27f902fc12251d42a7859c1b50b5d` | 279 hashed packages + references + derived artifact links |
| `analysis/ui/blueprint_evidence.json` | 607,734 | `f4067bb6d7738a48b54135f01c46f1ffe23cb0b2aca613b7acd4e8dab1588484` | Kismet bytecode evidence for the 101 widget classes (intermediate) |
| `analysis/ui/ui_asset_hashes.json` | 231,640 | `0f15d3f161e6222fa3716704bbea8f6c4b6c8fd6ae8613c82e2b5081b2ce94c7` | decompressed `.uasset` payload SHA-256 for the 279 packages |
| `schemas/ui/recovered_widget_trees.schema.json` | 45,608 | `5bad5beb9607bce96117e734010749941476c2100236102d985184c4f02612b8` | Draft 2020-12 JSON Schema for the trees output |
| `schemas/ui/widget_assets_map.schema.json` | 12,230 | `e62cfa5680d1ac48803d9c4146ac79af33db9784ba8f182bf080fca47c6ccc18` | Draft 2020-12 JSON Schema for the asset map |
| `tools/ue5/build_recovered_ui.py` | 137,463 | `f4a4fab5d9ca8b467b8d395ff3007bea19249157f9a6dffd8a2f171509cb3fce`\* | deterministic `summarize-kismet` / `build` / `check` tool (stdlib Python 3.12) |
| `tools/ue5/ui_asset_hash_probe/` | - | - | C#/.NET 10 companion probe (`CUE4Parse 1.2.2.202612`) that produces `ui_asset_hashes.json` |

\* hash recorded for the delivered script; if the script changes, rerun `build`
and `check` and update the table. `ui_asset_hash_probe/` usage and the
deterministic 279-package list recipe are documented in
`tools/ue5/ui_asset_hash_probe/README.md`.

Inputs pinned by `recovered_widget_trees.json.generated_from` (all committed):
`analysis/ui/layouts/index.json` (`dc467864…`), 101 layout files
(`manifest_sha256 afa2ff86…`, 3,092,679 bytes), e06 `widget_inventory.json`
(`737f6649…`), `blueprint_evidence.json`, `ui_asset_hashes.json`,
`analysis/text/localization_map.json` (`dd8b441c…`),
`data/localization/localization.json` (`ce6fbc26…`), and the texture/font/audio/
video inventories and fragments (`d376d1bb…`, `13ce8727…`, `b5d3d624…`,
`85f200d7…`, `18f9f218…`, `847cc479…`, `a706f8b9…`, `2c5655b4…`).

## Reproduce and verify

Tools/versions observed on agent-41: Python `3.12.10`, .NET SDK `11.0.101`
(target `net10.0`), CUE4Parse `1.2.2.202612`, shipping engine token `GAME_UE5_8`.

```powershell
# 0) One-time original cache (never committed)
python bin\ps4-fetch.py ensure

# 1) Package payload hashes (reads the original IoStore/pak containers via CUE4Parse;
#    writes only paths/hashes/sizes/chunk provenance). Package list = 101 widget
#    packages + 178 referenced packages = 279 package paths.
dotnet build tools\ue5\ui_asset_hash_probe\UiAssetHashProbe.csproj -c Release -o C:\dgps4-cache\tools\ui_asset_hash_probe
C:\dgps4-cache\tools\ui_asset_hash_probe\UiAssetHashProbe.exe `
  --iostore-packages analysis\iostore\packages.jsonl `
  --packages C:\Users\RDP\AppData\Local\Temp\opencode\p53\hash_packages.txt `
  --out analysis\ui\ui_asset_hashes.json

# 2) Kismet bytecode evidence (state_probe JSON over the 101 widget packages is
#    written under the cache/temp directory by tools/gameplay/state_probe)
python tools\ue5\build_recovered_ui.py summarize-kismet `
  --state-probe C:\Users\RDP\AppData\Local\Temp\opencode\p53\sp_all_ui.json `
  --out analysis\ui\blueprint_evidence.json

# 3) Build both committed outputs and verify them
python tools\ue5\build_recovered_ui.py build --repo-root .
python tools\ue5\build_recovered_ui.py check --repo-root .
```

`check` validates both JSONs against the committed schemas with the tool's
built-in stdlib subset validator (and separately against `jsonschema` 4.26.0
Draft 2020-12 during this task run: 0 errors), re-hashes every `generated_from`
input file and all 101 layout files, checks the 101 tree packages match the
layout index, verifies parent/child existence, slot presence and reachability
for all 1,028 widgets, verifies every animation target widget path and every
localized text key (including equality of the 99 embedded entries with
`data/localization/localization.json`), verifies the 8 allowed screen mappings,
and cross-checks `widget_assets_map.json` against the 279-package hash manifest
(279/279 asset entries hashed, all 381 layout asset refs resolved or flagged as
2 `/Script/UMG` script refs, 0 unresolved, Kismet binding counts equal to
`blueprint_evidence.json`). Package payload hashes themselves are computed by
`ui_asset_hash_probe.exe` directly from the original containers (not re-read by
`check`, which is host-cache independent). Last observed:

```text
[check] schema OK: recovered_widget_trees (https://drunken-goddess.local/schemas/ui/recovered_widget_trees.schema.json)
[check] schema OK: widget_assets_map (https://drunken-goddess.local/schemas/ui/widget_assets_map.schema.json)
[check] required screens covered: 8/8
[check] OK trees=analysis/ui/recovered_widget_trees.json assets=analysis/ui/widget_assets_map.json trees_sha256=e0537d6412436d820e52729393b02cd355cab9169955cc0bad16fcdcbeddb481 assets_sha256=6ed5943a80ce3342b50be8bd076da392e0c27f902fc12251d42a7859c1b50b5d
```

## Shipped screens (17 e06 groups, 8/8 required screens covered)

Every package belongs to an e06 screen group (`screens[].all_packages`);
`primary` packages are the group's own directory, `secondary` are sub-widgets
co-located with the screen. `required_screens[]` maps the eight acceptance
screens to real packages with the selector recorded in each entry.

| Required screen | Status | Matched package(s) | Packages | Widgets | Slots | Texts | Animations | Asset refs |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `language_select` | covered | `WB_LanguageSelect` | 1 | 7 | 6 | 1 | 0 | 4 |
| `title` | covered | `WB_Title_Logo`, `WB_Credits`, `WB_DifficultyCard`, `WB_DifficultySelect`, `WB_Title` | 5 | 106 | 101 | 40 | 3 | 29 |
| `menus` | covered | `WB_GameMenu`, `WB_GameMenu_OpenButton`, `WB_GameMenu_QuitDialogue`, `WB_GameMenu_SoulButton`, `WB_TrickList`, `WB_TrickList_Card`, `WB_TrickList_RankPanel` | 7 | 126 | 119 | 48 | 3 | 39 |
| `settings` | covered | `WB_Setting`, `WB_Setting_ChoiceButton`, `WB_Setting_ChoiceButtonLang`, `WB_Setting_Confirm`, `WB_Setting_OptionList`, `WB_Setting_OptionRow`, `WB_Setting_TabButton`, `WB_Setting_VolumeRow` | 8 | 89 | 81 | 41 | 1 | 41 |
| `pause` | covered | `WB_GameMenu` (shipped pause/menu alias, see gap `pause_screen_aliases_game_menu`) | 1 | 83 | 82 | 31 | 3 | 18 |
| `bar_hud` | covered | all 36 `bar_drink` + `main_hud` packages (`WB_MainGame*`, `WB_Choise*`, `WB_CoinFlip*`, `WB_GlassLabel`, `WB_OverkillBonus`, …) | 36 | 364 | 329 | 46 | 45 | 123 |
| `search` | covered | `WB_InteractInputButton`, `WB_ItemGet`, `WB_RewardAcceptDialogue`, `WB_SearchLevelRoundBanner`, `WB_SearchMode`, `WB_SoulTrickHelpDialog` | 6 | 32 | 26 | 16 | 5 | 12 |
| `result` | covered | `WB_CoinFlipResult`, `WB_MainGame_DrinkResult`, `WB_MainGame_DrinkResult_Number`, `WB_SoulResult`, `WB_SoulResult_SoulIcon`, `WB_SoulTrickResult` | 6 | 103 | 97 | 24 | 5 | 27 |

All 17 screen groups (`screens[]`, per-group counts are unique-package counts,
so a shared secondary package appears in each group it belongs to):

| Group | Packages (primary+secondary) | Widgets | Slots | Texts | Animations | Asset refs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `title` | 5 (5+0) | 106 | 101 | 40 | 3 | 29 |
| `boot` | 2 (2+0) | 17 | 15 | 3 | 1 | 12 |
| `main_hud` | 30 (24+6) | 265 | 236 | 34 | 30 | 86 |
| `bar_drink` | 10 (4+6) | 131 | 121 | 20 | 17 | 45 |
| `result` | 14 (6+8) | 170 | 156 | 43 | 9 | 50 |
| `game_menu` | 15 (7+8) | 215 | 200 | 89 | 4 | 80 |
| `settings` | 8 (8+0) | 89 | 81 | 41 | 1 | 41 |
| `game_over` | 4 (4+0) | 38 | 34 | 10 | 4 | 15 |
| `ending` | 2 (2+0) | 18 | 16 | 5 | 0 | 4 |
| `choice` | 4 (4+0) | 73 | 69 | 12 | 11 | 24 |
| `comic` | 1 (1+0) | 20 | 19 | 2 | 3 | 4 |
| `tips` | 2 (2+0) | 19 | 17 | 8 | 0 | 14 |
| `search_mode` | 10 (6+4) | 123 | 113 | 48 | 5 | 32 |
| `common_ui` | 23 (23+0) | 119 | 96 | 36 | 12 | 70 |
| `fx_misc` | 2 (2+0) | 8 | 6 | 0 | 0 | 23 |
| `engine_common` | 1 (1+0) | 3 | 2 | 0 | 0 | 2 |
| `misc` | 0 (0+0) | 0 | 0 | 0 | 0 | 0 |

Note: `pause` is intentionally mapped to the shipped `game_menu` group
(`WB_GameMenu`); no shipped package name or path contains "pause". That
decision is recorded as gap `pause_screen_aliases_game_menu` with the package
list as evidence, not hidden.

## Totals (trees output, `summary`)

- 101 widget packages, 0 extraction issues, 0 unresolved layout refs, 101/101
  package payload hashes present in the map.
- 1,028 widgets, 928 slots; all 1,028 widgets are reachable from their root.
  The one package with no cooked WidgetTree is `WB_OverkillBonus`
  (native-rooted, parent `BCS_OverkillBonusWidget`).
- 279 `FText` occurrences: 142 resolve to localized string-table keys (99 unique
  keys), 126 literal `Base` defaults, 3 `CultureInvariant` defaults, 8 empty
  defaults.
- 77 `WidgetAnimation`s in 33 packages, 139 animation bindings (125 resolve to a
  widget node, 14 target the UserWidget root), 183 tracks, 829 keyframes.
- 451 Kismet functions / 4,616 dumped bytecode lines across the 101 widget
  classes, 275 extracted binding sites (see below).
- 381 layout asset-ref occurrences: 379 package refs to 152 unique packages + 2
  `/Script/UMG` class refs (`ESlateVisibility` in `WB_Coin` and
  `WB_InteractInputButton`, marked `is_script_reference: true`).

Largest widget trees (widget count): `WB_MainGame_BeforeStart_V2` 85,
`WB_GameMenu` 83, `WB_Choise` 56, `WB_SoulResult` 56, `WB_Setting` 44,
`WB_DifficultySelect` 41.

## Widget trees and slots

Each `packages[]` entry carries `package`, `file`, `asset_name`,
`widget_output`, `class`, `parent_class`, `class_hierarchy`, `root_widget`,
`root_widget_class`, `screens`, `hash`, `counts`, `widget_blueprint`,
`widgets[]` (pre-order flattened nodes), `orphan_widget_paths`, `texts[]`,
`animations[]`, `bindings`, `asset_refs[]`, `unresolved_refs[]`, `issues[]`.

Widget nodes contain `path` (`Root/...`), `name`, `export_index`, `class`,
`class_hierarchy`, `parent`, `depth`, `reachable_from_root`, `slot`,
`b_is_variable`, `visibility` (ESlateVisibility), `render_opacity`,
`properties` (cooked defaults relevant to rendering: padding, color, alignment,
brush/font/text properties, text style, etc.), `children[]` and
`children_count`; optional `text` (raw FText history), `font`,
`render_transform`, `render_transform_pivot`.

Slot distribution over all 928 slots:

| Slot class | Count | Notable fields captured |
| --- | ---: | --- |
| `OverlaySlot` | 256 | padding, H/V alignment |
| `CanvasPanelSlot` | 192 | `layout_data` (anchors min/max, offsets, alignment), `auto_size`, `z_order` |
| `HorizontalBoxSlot` | 159 | padding, H/V alignment, `size` |
| `VerticalBoxSlot` | 158 | padding, H/V alignment, `size` |
| `SizeBoxSlot` | 79 | padding, H/V alignment |
| `WidgetSwitcherSlot` | 39 | padding, H/V alignment |
| `ButtonSlot` | 21 | padding, H/V alignment (gap `buttonslot_defaults_assumption`) |
| `ScaleBoxSlot` | 17 | padding, H/V alignment |
| `BorderSlot` | 3 | padding, H/V alignment |
| `ScrollBoxSlot` | 2 | padding, H/V alignment |
| `GridSlot` | 2 | `row`, `column`, `layer`, padding, H/V alignment |

## Animations, timers and Kismet bindings

Animation records (`packages[].animations[]`): `name`, `export_index`,
`display_label`, `signature`, `movie_scene`, `animation_bindings[]`
(`widget_name`, `animation_guid`, `is_root_widget`, `dynamic_binding`,
`target` = `{scope:"widget_node", widget_path}` or `{scope:"user_widget_root"}`),
`playback_range`, `display_rate` (74 animations at 20 fps, 3 at 24 fps),
`possessables[]`, `bindings[]` (per-widget track bindings with sections,
ranges, easing, and channels with keyframes/interpolation/tangents).

Representative animation sets: `WB_Choise` 7 (`Focus_HandLeft_INST`,
`Focus_HandRight_INST`, `FadeIn_INST`, `Yes_INST`, `No_Loop_INST`, `No_INST`,
`FadeOut_INST`), `WB_MainGame_SkillCard` 4, `WB_MainGame_RunSkill` 4,
`WB_GameMenu` 3 (`In_INST`, `Out_INST`, `Exit_INST`), `WB_Title` 3
(`FadeOut_INST`, `FadeInV2_INST`, `BlackIn_INST`), `WB_Coin` 4, `WB_Choice`
and the rest listed per package in the JSON.

Kismet calls (`bindings.animation_calls[]`, 92 sites): 58 statically resolve to
a named animation, 33 use a `NewPlayAnimationProxyObject` runtime proxy, 1 is
unresolved (gap `animation_calls_not_statically_linked`).

Timers (`bindings.timers[]`, 5 `K2_SetTimerDelegate` sites; parameter labels are
marked `hypothesis` with confidence string because they come from positional
argument order, not a named `FName`):

| Package / function | Callback | Time (s) | Looping | Handle field |
| --- | --- | ---: | --- | --- |
| `WB_Coin` / `ExecuteUbergraph_WB_Coin` | `Update Coin Text` | 0.02 | yes | `Count Timer` |
| `WB_GameOver_Gauge` / `ExecuteUbergraph_WB_GameOver_Gauge` | `Update` | 0.05 | yes | - |
| `WB_MainGame_DialogueText` / `ExecuteUbergraph_WB_MainGame_DialogueText` | `Update Text` | dynamic (`GetTextRevealIntervalSeconds` return) | yes | - |
| `WB_MainGame_DialogueText` / `ExecuteUbergraph_WB_MainGame_DialogueText` | `On FinishRead` | 1.0 | no | `Wait Finish Read Timer` |
| `WB_PlayerAnimation` / `ExecuteUbergraph_WB_PlayerAnimation` | `Update Texture Index` | 0.041667 | yes | `Timer_UpdateTextureIndex` |

Also captured: 14 timer handle operations (clear/set/invalidate linked to the
timer return variables) and 21 latent `Delay`/`DelayFrames`/`DelayUntilNextTick`
sites across 12 packages (`WB_GameOver` 5, `WB_Choise` 3,
`WB_ChoiseHandItem_Right` 3, `WB_MainGame_BeforeStart_V2` 2, one each in
`WB_PaperFlipbook`, `WB_MainGame_Board`, `WB_MainGame_RountTurnCount`,
`WB_MainGame_RunSkill`, `WB_MainGame_DialogueText`, `WB_PlayerAnimation`,
`WB_Title` (2.0 s), `WB_Ending_Kari` (5.0 s)).

Kismet binding sites (`bindings.*`, each with package/function/line/offset,
raw line, target and `target_resolution`):

| Category | Sites | Resolved to widget node | UserWidget root | Dynamic local | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| `visibility` (`SetVisibility`) | 75 | 58 | 13 | 4 | 0 |
| `enable` (`SetIsEnabled`) | 2 | 2 | 0 | 0 | 0 |
| `text_sets` (`SetText`) | 80 | 79 | 0 | 1 | 0 |
| `brush_sets` (`SetBrushFromTexture` 25, `SetBrushFromMaterial` 4, `SetBrushResourceObject` 3, `SetBrush` 2) | 34 | 31 | 0 | 3 | 0 |
| `style_calls` (`SetColorAndOpacity` 20, `SetRenderOpacity` 8) | 28 | 27 | 1 | 0 | 0 |
| `property_sets` (`Set*PropertyByName` 7) | 7 | 0 | 0 | 0 | 7 |

Visibility values written: `Collapsed` ×41, `SelfHitTestInvisible` ×11,
`HitTestInvisible` ×9, `Visible` ×4, `Hidden` ×2, plus 8 dynamic. The only
`SetIsEnabled` target is `WB_Title`'s `Button_Continue`, driven by
`DoesSaveDataExist` return values. All `Set*PropertyByName` sites write fields
on objects returned by Create/Spawn calls (gap
`kismet_property_sets_on_dynamic_objects`).

Additional Kismet constants: 49 `EX_TextConst` sites (19 resolve to localized
string-table keys, 30 unresolved: 18 empty, 9 format/source literal, 3
unresolved key), 141 object constants (60 engine/script module refs, 81 game
class/asset refs), 3 soft object constants. Delegate binds: 80.

## Texts and localization

`packages[].texts[]` records each cooked `FText` history (`StringTableEntry`,
`Base`, `None`) with the raw fields (`table`, `key`, `namespace`,
`source_string`, `flags`) and a `resolution` object. `localization.entries` is
keyed by `<namespace>.<key>` and stores the resolved table, namespace and all
15 shipped languages (`de`, `en`, `es`, `es-419`, `fr`, `it`, `ja`, `ko`, `pl`,
`pt-BR`, `ru`, `th`, `tr`, `zh-Hans`, `zh-Hant`; default `en`). 99 unique keys ×
15 languages = 1,485 values; tables: `UI` 92, `Trick` 4, `System` 3.

Localized-key occurrences by namespace (unique keys in parentheses):
`SYS_05BTN_MNU` 48 (18), `SYS_05BTN_SET` 33 (28), `SYS_05BTN_TTL` 15 (14),
`SYS_05BTN_ING` 14 (9), `SYS_05BTN_TURN` 5 (3), `SYS_SELECT` 5 (5),
`SYS_00TRK` 12 (4), `SYS_05BTN_BOARD` 2 (2), `SYS_ATTENTION` 2 (2),
`SYS_CONTINUE` 1, `SYS_AUTOSAVE` 1, `SYS_BATTLE` 1, `SYS_BAR` 1,
`SYS_VERSION` 1, `SYS_COPYRIGHT` 1.

`Base` defaults (126) and `CultureInvariant` defaults (3) are engine-authored
literal strings, not missing translations; 8 occurrences are empty default
text. Gap `literal_ftext_not_string_table` lists the literal counts; gap
`kismet_text_constants_not_localized_keys` records the 30 unresolved Kismet
`EX_TextConst` sites.

## Asset map (`analysis/ui/widget_assets_map.json`)

`assets[]` has 279 entries: the 101 widget Blueprints (roles `widget` +
`widget_class_ref`) and 178 referenced packages. Every entry carries
`package`, `asset_name`, `roles[]`, `classes[]`, `observed_classes[]`,
`class_evidence`, `hash` (real payload `sha256`, `size`, `pak_path`,
`package_type`, `container_file`, `container_id`, `package_id`, `chunk_count`),
`references.layout[]` (per layout site: widget package, reference name, object
path, class/raw class, kind, referenced-by widget paths), `references.kismet[]`
(object/soft constants with usage sites), `widget_packages[]`, optional
`widget` (tree summary), optional `derived` (joined committed artifact
inventories), `notes[]`, `reference_count`.

Hashing: `ui_asset_hash_probe` mounts the original paks read-only with
CUE4Parse `1.2.2.202612` (`GAME_UE5_8`), reads each decompressed `.uasset`
payload from `analysis/iostore/packages.jsonl` provenance and hashes it with
SHA-256. Result: 279/279 hashed, **69,362,107 bytes** total payload, 0 missing
in IoStore index, 0 missing in provider, 0 failed.

| Role | Packages | Derived join |
| --- | ---: | --- |
| `widget` / `widget_class_ref` | 101 | tree summary (`widgets`, `animations`, `counts`, screen group) |
| `texture` | 88 | 92 `Texture2D` layout refs → `texture_inventory.json` 92/92, `texture_fragment.json` 91/92 (1 missing, gap) |
| `texture_array` | 4 | inventory + fragment match |
| `font` | 5 | `data/ui/font_manifest.json` 5/5 (accent, heading, main, emphasis, prompt) + `font_atlas_manifest.json` |
| `sound_wave` | 33 | `audio_inventory.json` 33/33 + `data/audio/audio_catalog.json` 33/33 |
| `sound_cue` | 2 | `audio_inventory.json` 2/2 |
| `media_source` (`FileMediaSource`) | 6 | `video_inventory.json` 6/6 + `video_fragment.json` 6/6 (movies) |
| `media_player` | 4 | `audio_inventory.json` 4/4; runtime source binding gap |
| `media_texture` | 1 | hash + refs only |
| `material` | 10 | hash + refs only (no committed shader/parameter decoder) |
| `material_instance` | 4 | hash + refs only |
| `niagara_system` | 1 | hash + refs only |
| `paper_sprite` | 1 | hash + refs only |
| `data_asset` (`BCS_*DataAsset`) | 7 | hash + refs only |
| `data_table` | 1 | hash + refs only |
| `script_asset` (`CBS_ScriptAsset`) | 7 | hash + refs only |
| `class_ref` (`BlueprintGeneratedClass`/`BPFL_Common_C`) | 3 | hash + refs only |
| `soft_object_ref` | 2 | hash + refs only, class inferred (gap) |

`by_class` layout-reference counts: `WidgetBlueprintGeneratedClass` 101,
`Texture2D` 87, `SoundWave` 33, `Material` 10, `CBS_ScriptAsset` 7,
`FileMediaSource` 6, `Font` 5, `MaterialInstanceConstant` 4,
`MediaPlayer` 4, `Texture2DArray` 4, `SoundCue` 2, `BlueprintGeneratedClass` 2,
`SoftObject` 2, and 1 each of `DataTable`, `MediaTexture`, `NiagaraSystem`,
`PaperSprite`, `BPFL_Common_C`, `BCS_StaffRollDataAsset`, `BCS_TipsDataAsset`
plus data assets split as `BCS_DrinkDataAsset` 3 and `BCS_SkillItemDataAsset`
2 (class evidence combines layout and Kismet references).

Edges: 379 unique layout reference edges / 578 occurrence sites, 84 Kismet
reference edges. `b06_external_reference_packages` is 49 (from the earlier
layout-only inventory), of which 48 overlap the 379 layout refs;
`layout_refs_also_widget_packages` is 32 (widgets referencing other widgets,
e.g. `WB_GameMenu_OpenButton` inside `WB_GameMenu`). `unresolved` is empty.
`script_modules[]` lists `/Script/UMG` (1 path), `/Script/Engine` (2),
`/Script/Bacchus` (10) and `/Script/ModelViewViewModel` (1, not in the script
module hint table).

34 `warnings[]` explain packages whose payload graph is not decoded here (14
Material/MIC, 8 game data assets, 7 EventScript assets, 3 class/Blueprint refs,
1 PaperSprite, 1 NiagaraSystem).

## Gaps, confidence and unresolved items

Confirmed from cooked package data (high confidence): widget trees, slot types
and layout values, FText values/localized strings, animation tracks/curves and
keyframes, `SetVisibility`/`Set*` call sites and targets that are direct
instance variables, timers/delays where arguments are serialized constants, and
all package payload hashes.

Documented gaps in `recovered_widget_trees.json.gaps[]` (10):

| Gap id | Evidence summary | Next probe |
| --- | --- | --- |
| `native_rooted_empty_widget_tree` | `WB_OverkillBonus` (parent `BCS_OverkillBonusWidget`) has an empty cooked WidgetTree; defaults only | Recover native `RebuildWidget`/tick layout from shipping exe (p44/p55) |
| `animation_bindings_target_user_widget_root` | 14/139 animation bindings have `bIsRootWidget=true` | Apply those tracks to the UserWidget root (`RenderOpacity`/`RenderTransform`) |
| `animation_calls_not_statically_linked` | 33 `PlayAnimation` calls use runtime proxy objects, 1 dynamic | Resolve proxy creation argument in control-flow graph |
| `kismet_binding_targets_dynamic_variables` | 8 `Set*` sites target local variables / array or call results | Resolve in owning function data-flow (e.g. `Array_Get` over widget arrays) |
| `kismet_property_sets_on_dynamic_objects` | 7 `Set*PropertyByName` calls write fields on `Create`/`Spawn` return objects | Resolve created object class at the Create/Spawn call |
| `kismet_text_constants_not_localized_keys` | 30/49 `EX_TextConst` are format/source literals, empty, or unresolved keys | Resolve format text/args at call sites; treat literals as engine text |
| `soft_object_refs_without_serialized_class` | 2 layout soft-object refs have no serialized class (inferred from target package) | Confirm target class from package export table (already recorded in asset map) |
| `buttonslot_defaults_assumption` | `ButtonSlot` padding/alignment defaults recorded from cooked defaults | Cross-check with `UButtonSlot` CDO in exe/UMG source if pixel-exact layout needed |
| `literal_ftext_not_string_table` | 126 `Base` + 3 `CultureInvariant` literal FText occurrences | Expected literal/placeholder text; localize only the 142 keyed occurrences |
| `pause_screen_aliases_game_menu` | No package named/path "pause"; `WB_GameMenu` is the shipped pause/menu | Confirm menu/pause runtime entry points in p44/p22 |

Documented gaps in `widget_assets_map.json.gaps[]` (3):

| Gap id | Evidence summary | Next probe |
| --- | --- | --- |
| `asset_payloads_without_committed_decoder` | 32 referenced non-widget packages have real path + hash + sites, no decoded payload graph (materials/MIC 14, data assets/tables 8, script assets 7, class refs 3, paper sprite 1, Niagara 1, media texture 1; counted overlapping roles) | Decode material parameter graphs, data asset tables, EventScript assets in consumer tasks |
| `media_player_runtime_source_binding` | 4 `MediaPlayer` packages have no serialized `FileMediaSource` import | Bind at runtime from media code (p24/p42) |
| `texture_fragment_missing` | 1 of 92 referenced textures (`/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video`) has inventory metadata but no fragment entry | Build converter entry/regenerate fragment for that texture |

## Handoff / consumers

- **p10/p18/p22/p44/p55/p69**: use `recovered_widget_trees.json` as the layout
  and binding source; every widget node has an original package path, class and
  slot; every `asset_refs[]` path resolves into `widget_assets_map.json` with a
  real payload SHA-256 (except 2 `/Script/UMG` class refs marked as script refs).
- **UI runtime/UMG port**: load widgets from `packages[].widgets[]` (tree paths
  + slots + cooked properties), apply `animations[]` tracks against
  `widget_path` or the root UserWidget, drive `bindings` from the recovered
  functions and timers (treat `parameter_labels_hypothesis` fields as positional
  until verified).
- **p44 native UI**: `WB_OverkillBonus` has no cooked tree; `WB_GameMenu` is the
  pause menu; runtime proxy animation calls (33) and dynamic binding targets (8)
  need exe/data-flow resolution.
- **p69/asset pipeline**: the 32 undecoded packages and the 1 missing texture
  fragment are the remaining asset-decoder work; all package hashes are pinned
  for drift detection.

No console/hardware claim is made here; this is host-side cooked-data
recovery only and does not modify the PS4 renderer/runtime.
