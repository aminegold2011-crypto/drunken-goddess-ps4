# Compiled runtime config bundles (`dg.config.*/1`)

Status: implemented by `tools/assets/compile_config_data.py` (task `x11`, owner
agent-16). This document describes the deterministic, clean-room configuration
payloads consumed by the PS4 runtime for input, audio cues, boot flow, save
defaults, and replay/version metadata. It also describes the emitted asset
fragment and how it is validated through `tools/assets/build_manifest.py`.

No original game files, media, executables, or save containers are read or
embedded by this pipeline. Every payload is small derived JSON under
`data/config/`, generated only from committed clean-room sources.

## 1. Outputs

| Dataset | Payload | Canonical schema | Asset path | Residency | Priority |
| --- | --- | --- | --- | --- | --- |
| `input_map` | `data/config/input_map.json` | `schemas/config/input_map.schema.json` | `data/config/input_map` | `resident` | 12 |
| `audio_cues` | `data/config/audio_cues.json` | `schemas/config/audio_cues.schema.json` | `data/config/audio_cues` | `preload` | 24 |
| `boot_config` | `data/config/boot_config.json` | `schemas/config/boot_config.schema.json` | `data/config/boot_config` | `resident` | 0 |
| `save_schema` | `data/config/save_schema.json` | `schemas/config/save_schema.schema.json` | `data/config/save_schema` | `resident` | 8 |
| `replay_version` | `data/config/replay_version.json` | `schemas/config/replay_version.schema.json` | `data/config/replay_version` | `ondemand` | 96 |

The compiler also writes two generated metadata files:

- `data/config/index.json` (`dg.config.index/1`): sha256, byte size, schema,
  asset path, residency, priority, and source-file hashes for every payload.
  It is build metadata and is **not** a fragment entry.
- `analysis/config/config_fragment.json` (`dg.asset-fragment/1`): five fragment
  entries with `type: "data"`, `format: "json"`, `source` pointing at the
  payload file, and `meta: {dataset, encoding: "utf-8", schema}`. Its
  `source_root` is `../..` (resolved relative to the fragment file's directory,
  i.e. the repository root by `build_manifest.py`).

Every payload has these common top-level fields:

- `schema`: dataset schema id, e.g. `dg.config.input_map/1`;
- `dataset`: dataset name;
- `generator`: `tools/assets/compile_config_data.py`;
- `generator_version`: `1.0.0`;
- `provenance`: `{sources: [{path, bytes, sha256}], notes: [...]}` over the
  committed source files used to compile the payload.

Each dataset schema uses JSON Schema draft 2020-12 with `additionalProperties:
false` at the payload root and strict shapes for runtime-facing tables.
`$defs` holds shared definitions and all `$ref` values are local.

## 2. Dataset summaries

### 2.1 `input_map` (15 logical actions, 2 action sets)

Compiled from `analysis/input/input_map.json`,
`analysis/input/ps4_mapping.json`, and `src/input/mappings.hpp`; intended for
`d07`/`s04` input consumers.

- `logical_actions`: 15 normalized logical actions with keyboard/mouse,
  gamepad, native enhanced-input mappings, Steam Input action pairs, PS4
  controls, and behavior notes.
- `action_sets`: `GameControls` (10 actions) and `SearchControls` (11 actions),
  21 action entries and 25 bindings total.
- `ds4_controls` and `ds4_physical_disposition`: 11 mapped DS4 controls, 9
  unbound controls, 1 unavailable system button, and 16 physical disposition
  fields with OpenOrbis masks. Analog sticks use normalized axis reads rather
  than button masks.
- `input_config_defaults`: `InputConfig` f32 defaults mirrored from
  `src/input/mappings.hpp` (stick deadzones 0.20/0.95, d-pad threshold 0.50,
  trigger deadzone 0.10, repeat delay 12 frames, repeat interval 4 frames).
- Additional evidence tables (input processing, hold/repeat, action-set
  switching, glyph plan, open questions) are copied from the source analysis
  so runtime/UI consumers do not have to parse analysis documents.
- `cross_references`: action-set names/ids, logical action ids, native-only
  actions, counts, and seven boolean integrity checks. Compilation fails if a
  binding mask is outside the DS4 disposition or the binding total drifts from
  the source coverage total.

### 2.2 `audio_cues` (890 assets, 100 cues)

Compiled from `data/audio/audio_cue_manifest.json` and
`src/audio/include/dg/audio/cue_manifest.hpp`.

- `assets`: 890 canonical cue-manifest asset keys (`bgm` 31, `me` 6, `se` 144,
  `voice` 709). Keys are the canonical asset IDs emitted by this dataset.
- Each asset carries a predicted `x02_asset_id` (same string as the key) and
  predicted `x02_logical_path` (`audio/<key lowercased>`, <= 120 bytes per
  segment rules of the asset pipeline). **Task x02 has not published an audio
  fragment yet**, so links are explicitly labelled
  `x02_link_status: "predicted_pending_x02"` and `x02_linkage.status` is
  `predicted_pending_x02`. Consumers must reconcile against x02 when it lands
  and fail closed on any mismatch.
- `cues`: 100 cue definitions (5 `SC_*` sound cues and 95 `CS_*` cue sheets).
  889 direct asset references resolve to 790 distinct assets; 12 cue-to-cue
  cross-references resolve in both directions; 100 manifest assets are
  unreferenced and match `unresolved.unmapped_waves`.
- `sound_classes`: four classes (`SC_Master`, `SC_BGM`, `SC_SE`, `SC_Voice`);
  `controls`: 11 controls; `mix`: 13-field mix/ducking/pool configuration.
- `unresolved`: preserved from the source manifest. The curated
  `unresolved.unreferenced_assets` list has 14 entries; the computed
  unreferenced set is the 100 `unmapped_waves` (see the source note; some
  curated entries are unreferenced in the source wave inventory but are not in
  the unmapped list). This divergence is preserved, not silently rewritten.
- `x02_linkage` is strict and always includes `x02_artifact_present: false`
  for this revision; when x02 lands, update this block and the predicted
  fields rather than silently treating predictions as confirmed.

### 2.3 `boot_config` (15 languages, 3 logo variants)

Compiled from `src/gameplay/boot_sequence.{h,cpp}` and
`analysis/gameplay/boot_sequence.json` (g06/b15 evidence; there is no `b18`
branch/report artifact available at compile time).

- `maps`: boot/title map `Boot.Boot` and main-game sandbox map.
- `languages`: 15 `{code, display_key}` entries in the order
  `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr,
  th`, with inferred `SYS_05BTN_LNG_000..140` display keys.
- `logo_variants`: `EN`, `JP`, `SC`; `logo_movies` maps each variant to its
  external movie path; `logo_variant_for_language` maps all 15 codes
  (`ja`->`JP`, `zh-Hans`/`zh-Hant`->`SC`, all others->`EN`) and
  `logo_variant_rules` records the same rule.
- `notice_text_table` (`DA_LocalizeTextData_UI`), `notice_heading_key`
  (`SYS_ATTENTION_010`) and `notice_body_key` (`SYS_ATTENTION_020`) from the
  b18 WB_Boot binding, `show_splash` (`true`), `splash_skippable` (`true`),
  `notice_auto_advance` (`false`) (fix01: fresh-launch splash is enabled; the
  Legal Notice waits for ENTER and never auto-advances), switches,
  events (`1100..1103` navigation, `10` confirm, `11` cancel, `1` quit),
  states (8), phases (9), title actions/menu items (4), error codes (10), and
  12 required asset IDs.
- `timing_seconds` (fix01): `fade_in_seconds 0.5`, `hold_seconds 4.5`,
  `min_input_seconds 0.5`, `splash_lead_in_seconds 4.0`,
  `splash_seconds 11.5`, `min_loading_seconds 0.05`,
  `timeout_seconds 5.5`, `load_timeout_seconds 10.0`,
  `logo_fallback_duration_seconds 40.541667`. `hold_seconds` is only
  consulted when `notice_auto_advance=true`; `splash_lead_in_seconds` is the
  dark lead-in before the white Alliance Arts card (`splash_seconds`) and the
  window in which Confirm/Cancel is ignored. Splash values are bounded by the
  observed original p49/a34 captures, notice fade-in/hold follow the confirmed
  `WB_Boot Start_INST` timeline, and the logo duration is confirmed from
  `video_inventory.json`; the original cooked timer defaults remain only
  partially confirmed (b15 u2). Runtime may override these values.
- `boot_system_data`, `first_run_vs_subsequent_run`, `default_settings_summary`,
  `ps4_clean_room_checklist`, `sequence_digest`, and 7 open questions
  (`u1..u7`) preserve the analysis evidence.
- `cross_references.save_system_keys` is
  `[language, noLanguageSelect, bootFlowPlayed, lastWindowTitle]`, matching
  `save_schema`'s `system` fields; the language code list matches
  `save_schema.enums.cultures`.

### 2.4 `save_schema` (clean-room save format)

Compiled from `src/save/**` and `analysis/gameplay/save_schema.json` (r04/b08
evidence). This is a **clean-room format** (`DGRS` envelope + UTF-8 JSON
payloads) and is explicitly **not compatible with original UE saves**
(`format_compatibility.compatible_with_original_saves: false`).

- `dgrs_envelope`: 48-byte little-endian header with `DGRS` magic, version 1,
  JSON encoding tag 1, 32-bit payload length, CRC-32, and SHA-256; 64 MiB
  payload cap; header field offsets total 48 bytes.
- `paths`: PS4 root `/data/DGR-PS4`, legacy root `/data/drunken-goddess-reflux`,
  host root `dg-savedata`, `DG_SAVE_DIR` override, DGRS file names
  (`save/profile.sav`, `save/challenge.sav`, `save/system.sav`,
  `config/settings.sav`, `config/achievements.sav`,
  `config/benchmark_in_progress.txt`) and legacy names. The PS4 root is a
  proposed clean-room path, not yet verified on hardware.
- `schemas`:
  - `user_settings` (`schemaVersion` 2, legacy 1): 36 fields plus
    `schemaVersion`, defaults, field groups (bcs-confirmed, bcs-inferred,
    engine-base, language mirror), enums for cultures (15), resolutions (7),
    and text speed types (4);
  - `profile`: 28 top-level fields plus `schemaVersion`; nested `search` object
    has 14 fields including `soulAssignments` and `rabbitAssignments`;
  - `challenge`: 5 fields; `system`: 4 fields; `achievements`: 2 map fields
    (`records`, `stats`).
- `caps`: 11 save limits mirrored from `src/save/**` (e.g. 1024 ID entries,
  64-byte IDs, 256 assignments, 256/512 achievement records/stats, 1e9
  gameplay counter, 256 key mappings).
- `migrations.settings_legacy_v1_to_v2`: deterministic migration metadata for
  legacy FNV settings, including volume scaling, text-speed band mapping,
  dropped legacy fields, and backup/rewrite policy; `newer_versions` states
  refusal to overwrite and `UnsupportedNewerVersion`.
- Field types/defaults/ranges are clean-room choices where b08 marked original
  types as guessed; see each schema's `provenance_note` and
  `evidence_unknowns`. They are not claims about original UE property layout.

### 2.5 `replay_version` (format/version contract)

Compiled from `src/replay/**`, `src/input/**`, `CMakeLists.txt`, and
`docs/replay_format.md`.

- `project`: `drunken_goddess` version parsed from `CMakeLists.txt`
  (`0.1.0` at this revision), plus `replay_format_version: 1`.
- `limits`: max scenario 128 bytes, max 1,000,000 frames, max 4,096 events per
  frame.
- `formats.binary`: `.dgrp` extension, `DGRP` magic (`44475250`), version 1,
  little-endian, 18 header fields, 5 frame fields, 2 event prefix fields, 2
  trailer fields, `DGRPEND\0` end marker (`44475250454e4400`), and body CRC-32
  rule.
- `formats.json`: canonical `dg-replay` format string, version 1, fixed key
  order for root (6 keys), config (5), input (6), frame (4), event common (2)
  and per-kind fields, unknown/missing/duplicate key rejection, `%.9g` float /
  `%.17g` double text formatting, and core-event hex payload rule.
- `event_kinds`: 5 dense IDs 1..5 (`RawKeyboard`, `RawGamepad`, `ActionSet`,
  `LogicalAction`, `CoreEvent`) with binary payload field lists and JSON field
  names, cross-checked against `formats.json.event_kind_fields`.
- `input_config_defaults` and `header_defaults.input_config` duplicate the
  `InputConfig` defaults (same values as `input_map.input_config_defaults`).
- `validation_rules` and `trace` mirror the codec/trace checks and trace line
  types (`HDR, FB, IN, LOG, EVT, TXN, RND, FE, END`).
- `cross_references`: action set names (`GameControls`, `SearchControls`, both
  present in the input analysis), 11 logical action names, payload path
  `data/config/input_map.json`, counts, and five integrity checks.

## 3. Build and validation

From the repository root (Python 3 stdlib only; no `jsonschema` package is
required):

```powershell
python tools/assets/compile_config_data.py           # compile and write 7 outputs
python tools/assets/compile_config_data.py --check   # byte-compare all 7 outputs, writes nothing
python tests/assets/test_compile_config_data.py -v   # 30 tests
```

`--check` exits 0 when all payloads, `data/config/index.json`, and
`analysis/config/config_fragment.json` match the compiler output byte for byte;
it exits 1 on any missing/modified output and 2 on a source/compile/schema
error. `--repo-root DIR` can point at another checkout.

The compiler performs source-token drift checks before reading evidence
(`InputConfig` fields in `src/input/mappings.hpp`, boot constants/language/asset
tokens in `src/gameplay/boot_sequence.{h,cpp}`, DGRS constants in
`src/save/**`, replay constants and CMake version). If a source changes, the
compiler fails with an explicit drift error instead of emitting stale data.

Validate the emitted fragment with real payloads (temporary build output;
`--no-jsonschema` is used on hosts without the optional `jsonschema` package):

```powershell
$out = "C:\Users\RDP\AppData\Local\Temp\opencode\x11"
python tools/assets/build_manifest.py --fragment analysis/config/config_fragment.json `
  --out "$out/manifest.json" --generated-utc 2026-12-29T00:00:00Z `
  --verify --no-jsonschema --json
python tools/ps4/validate_asset_manifest.py "$out/manifest.json" `
  --root "$out" --verify-payloads --no-jsonschema
```

At this revision the build reports 5 entries / 1 fragment, `core.dgpack`
(3 resident entries, 312,902 bytes) and `data.dgpack` (2 preload/ondemand
entries zlib-compressed, 32,871 bytes), total 345,773 bytes, `verified: true`,
and the validator reports `payloads=verified`. The validator needs the pack
files beside the manifest (`--root "$out"`), because `build_manifest.py`
writes `packs/*.dgpack` relative to the output manifest directory.

## 4. Determinism and change policy

- Canonical serialization is UTF-8 JSON with sorted object keys, 2-space
  indent, LF line endings, and exactly one trailing newline. No timestamps or
  host paths are embedded in payloads.
- Fragment timestamps are fixed (`generated_utc: 2026-12-29T00:00:00Z`) for
  reproducible bytes; rebuilds with the same sources produce identical hashes.
- `data/config/index.json` records payload and source hashes; regenerate it
  with the compiler whenever any input or schema changes.
- Never hand-edit compiled payloads or schemas in isolation: edit the builder
  and/or source analysis, then run the compiler and tests. Adding or renaming
  a dataset requires updating `DATASET_ORDER`, `DATASET_SPECS` in the compiler,
  its schema, tests, and this document.
- The fragment entries are `type: "data"`; `build_manifest.py` owns pack
  assignment, compression, alignment, and final physical order. Resident
  entries cannot use zlib and land in `core.dgpack`; preload/ondemand entries
  land in the data pack group if they are not resident.

## 5. Known limitations / next steps

- **x02 audio links are predictions only.** No x02 manifest/fragment exists in
  the repository at this revision, so `audio_cues` carries predicted
  `audio/<key lowercased>` paths and warns consumers. Reconcile and update
  when x02 publishes its asset IDs/paths; verify actual audio payload sizes
  and hashes at that point.
- **b18 boot artifact unavailable.** Boot config is compiled from the committed
  `src/gameplay/boot_sequence.{h,cpp}` and `analysis/gameplay/boot_sequence.json`
  evidence; no separate b18 branch/report was available. Boot timings are
  synthetic/inferred and explicitly marked as such.
- **Save layout is clean-room.** `DGRS` and the JSON schemas are new choices;
  many original UPROPERTY types/defaults remain unresolved (`evidence_unknowns`),
  and the PS4 storage root has not been verified on hardware.
- **Optional schema dependency.** The committed compiler embeds a small
  draft-2020-12 subset validator (local `$ref`, type/const/enum, object/array
  constraints, string/number bounds, `allOf`/`anyOf`/`oneOf`/`not`), because
  fleet Windows hosts do not have the `jsonschema` package. CI can additionally
  run a full draft-2020-12 validator over `schemas/config/*.schema.json` and
  `data/config/*.json` when that package is available.
