# b08 evidence-mapped save/settings schema (task r04, extended by b20)

Status: implemented in `src/save/` and host-tested (task **r04**; extended by
task **b20** runtime-token resolution). This document maps every clean-room
save/settings field and persistence behavior added in r04/b20 to task **b08**'s
original-build evidence and marks what remains unresolved. Task b20 adds native
usmap reflection for `BCS_SaveGame` (46 own UPROPERTYs), `BCS_SearchSaveState`
(12) and related owner classes, resolves all 39 b08 transient/runtime tokens
(17 required, 22 not required, 0 unknown) and extends `ProfileSave` to schema v2
with 8 new fields and a deterministic v1->v2 migration.

**Non-compatibility statement:** the DGRS envelope, JSON payloads, field types,
ranges, defaults, file layout and legacy migration below are clean-room
choices. They are **not** compatible with the original Windows UE5 save or
`GameUserSettings.ini` files, and no PS4 hardware execution has been verified.
b08 itself did not decode native UPROPERTY offsets, types or defaults; b20's
shipping-exe usmap reflection resolved reflected property names/types for the
save classes (and related owners), but not native UPROPERTY offsets, runtime
defaults or function bodies.

## 0. Evidence source

- Task b08 branch `origin/agent-58/b08` (commit `3e8c286`), not merged to main
  at the time of r04:
  - `analysis/gameplay/save_schema.json`
  - `docs/gameplay/save_schema.md`
  - `reports/tasks/b08.md`
  - `tools/gameplay/scan_save_clues.py`
- b08 verification line (copied from its report/doc):
  `verified evidence entries: exe=560 config=158 utoc_asset=13; invariants=36; errors=0`.
- Classification vocabulary from b08: **confirmed** = exact name/value/config
  line/filename literal/class mapping directly observed in the original PC
  artifacts (Shipping exe strings, pak configs, utoc refs, Steam settings);
  **hypothesized** = persistence membership, ownership, type, default or slot
  usage inferred from string clusters/naming/UE conventions; **inferred** =
  hypothesized name not observed verbatim.
- Offsets below are b08's file-offset evidence tokens (exe = ASCII, exe(w) =
  UTF-16LE wide string) from `save_schema.json`; `DefaultGame.ini:NNN` /
  `DefaultEngine.ini:NNN` are lines in the pak-extracted configs.
- Task b20 evidence (this task):
  - `analysis/gameplay/b20_token_evidence.json` — full 39-token evidence:
    classification, native usmap owners/types, Blueprint kismet / event-script /
    state-machine / data-asset consumer evidence, shipping-exe offsets and
    schema/migration impact.
  - `tools/gameplay/verify_b20_token_evidence.py` — deterministic cross-check
    of the evidence JSON, `save_schema.json` addendum, docs, exe offsets and an
    optional StateProbe `--dump-mappings` dump (11 classes, 11,593 types /
    2,079 enums in the dump header).
  - b20 resolution counts: **39 total — 17 required, 22 not required, 0
    unknown**. The 17 required are 7 direct `BCS_SaveGame` properties + 10
    runtime mirrors; 8 tokens are covered by existing r04 fields and 9 tokens
    map to 8 new `ProfileSave` v2 fields (the two `LevelWinCount` tokens share
    `levelWinCount`).
  - Offset correction found while re-checking b08 exe offsets: b08 listed
    `0x78fe4b0` as a second offset for `bChooseBorderlessResolution`, but the
    bytes at `0x78fe4b0` are the neighbor ASCII string `RunQualityBenchmark`;
    the token occurs once, at `0x78fe100` (47 valid token offsets total).

---

## 1. Envelope, store and path behaviors

| Behavior | Implemented in r04 | b08 evidence / plan | Status / gap |
|---|---|---|---|
| Clean-room binary envelope `DGRS` | magic `DGRS[4]`, envelope_version u16 LE = 1, payload_encoding u16 LE = 1 (JSON UTF-8), payload_length u32 LE, payload_crc32 u32 LE, payload_sha256[32], then UTF-8 JSON object (`dgrs.hpp/.cpp`) | `ps4_storage_plan.envelope` (magic, version, encoding, length, CRC32, SHA-256, JSON payload) | Clean-room plan; **not** an original UE container. CRC-32/ISO-HDLC + SHA-256, 64 MiB payload cap. |
| Payload schema version | top-level integer `schemaVersion` inside JSON; `DgrsCodec` injects/checks it, gates sequential migrations | `ps4_storage_plan.migration_policy`: envelope version gates framing; payload `SaveDataVersion`/`schemaVersion` gates fields | Clean-room naming; `SaveDataVersion` is confirmed as a field token but numeric value/semantics unverified. |
| Corrupt/truncated detection | header magic/version/encoding/length, exact payload length, CRC32 then SHA-256, then JSON parse | `ps4_storage_plan.atomic_write_procedure` + `envelope.reasoning` | Implemented and tested (all proper prefixes, bad magic/encoding/length/CRC/SHA, non-JSON body, oversize declaration). |
| Atomic write | `<path>.tmp` write + fsync + atomic replace; parent dirs created (`save_io.cpp`) | `atomic_write_procedure` steps 1-4 | Windows uses `MoveFileExW`; POSIX branch not compiled with PS4 toolchain in r04. |
| Backup rotation | On save, a valid previous primary is copied to `<path>.bak`; corrupt/newer primary never overwrites good backup | `atomic_write_procedure` step 3 ("rename current file to .bak or rotate one backup") | Implemented as copy-to-`.bak` before atomic replace, matching d09 `SaveStore`. |
| Recovery / quarantine | primary missing+copied backup -> `RecoveredFromBackup` and primary rewritten; corrupt primary -> `.corrupt`; corrupt backup -> `.bak.corrupt`; both bad -> `DefaultsAfterCorruption` defaults | `atomic_write_procedure` step 5 ("if primary fails, load .bak and report recovery") | Implemented. |
| Newer version handling | envelope version > 1 or payload `schemaVersion` > supported -> `UnsupportedVersion`/`UnsupportedNewerVersion`, files left byte-identical and never quarantined | `migration_policy`: "Unknown newer version: refuse to overwrite, surface error and keep backup" | Implemented and tested for primary and backup. |
| Older payload migration | `DgrsCodec::decode` applies registered `N -> N+1` hooks after checksum verification, then validates | `migration_policy`: "Older SaveDataVersion: migrate through deterministic pure functions tested on host" | Implemented for settings v1->v2 and `ProfileSave` v1->v2 (b20, `migrate_profile_v1_to_v2`); `ChallengeSave`, `SystemSave`, `AchievementsSave` remain at v1 with no migrations yet. |
| Missing fields | Missing keys take documented defaults; unknown keys ignored | `migration_policy`: missing fields take documented defaults | Implemented for all schemas. |
| Defensive caps | collections/strings/numbers bounded on validate and sanitize; max payload 64 MiB; read cap 4 MiB | `platform_adaptations`: "Cap saved collections ... defensively on load" | Caps are clean-room **guesses**: 1024 ID entries, 256 assignments, 256 key mappings, 256 achievement records, 512 stat records, ID 1..64 chars, text 128, timestamp 64, window title 256, counters 0..1e9. |
| PS4 root `/data/DrunkenGoddessReflux` | `kPs4DgrsSaveRoot`; `dgrs_save_paths_for(SavePlatform::PS4)` and compiled PS4 branch of `default_dgrs_save_paths()`; matches `platformDefaultSaveRoot("DrunkenGoddessReflux")` `/data/<app>` (p27) | `ps4_storage_plan.root` = `/data/DrunkenGoddessReflux` and `root_notes` (confirm on hardware; never use Windows Saved/) | **Updated by p27; not verified on PS4 hardware.** Env `DG_SAVE_DIR` and `--save-root` override. |
| Legacy d09 paths | `default_save_paths()` keeps host `dg-savedata`, PS4 `/data/drunken-goddess-reflux`; legacy `settings.json` / `saves/slot_<n>.json` | n/a (d09 clean-room legacy) | Preserved unchanged for d09 API/tests. DGRS layout is separate. |
| Files under DGRS root | `save/profile.sav`, `save/challenge.sav`, `save/system.sav`, `config/settings.sav`, `config/achievements.sav`, `config/benchmark_in_progress.txt` | `ps4_storage_plan.files` exact list | Clean-room filenames from b08 plan. b08 explicitly found **no** game literals `NormalSave.sav`/`ChallengeSave.sav`/`Settings.sav`; `SystemData` is the only system-save identifier candidate. |
| `AchievementPending_EOS.sav` | Not created; local achievements persist in `config/achievements.sav` | Literal confirmed exe(w) `0x793a530`; format/path unknown; no EOS on PS4 (`platform_adaptations`: local achievement records, keep pending flags for future bridge) | **Unresolved/not emulated**: original EOS retry-queue file format is unknown. |
| Benchmark marker | `config/benchmark_in_progress.txt` (`benchmark_marker_path()`) | `BacchusBenchmarkInProgress.txt` confirmed exe(w) `0x7939b48`; plan renames under `config/` | Marker file content/use is left to runtime; only path helper + DGRS root tested. |

---

## 2. Settings schema — `GameUserSettings` (`config/settings.sav`)

Codec kind `"settings"`, current payload `schemaVersion = 2` (the d09 generic
`Settings` v1 remains kind `"settings"` version 1 in `settings.hpp`).

### 2.1 Fields

b08 section 4.1/4.2/4.3 class evidence: config mapping `GameUserSettingsClassName
= /Script/Bacchus.BCS_GameUserSettings` (`DefaultEngine.ini:79`), UClass/reflection
exe(w) `0x78d37d0`, exe(w) `0x79059e0`, field cluster `0x78d1ad8..0x78d1ec8`,
subsystem exe(w) `0x79339f0`.

| Clean-room JSON key | C++ field | b08 field / evidence | b08 class | Clean-room type / range / default | Type/default status |
|---|---|---|---|---|---|
| `textSpeedType` | `text_speed_type` | `TextSpeedType` — exe `0x78d1ad8`, `0x7928340`, `0x78f50f8`; `EBCS_TextSpeedType_{Slow,Normal,Fast,Maximum}` confirmed | confirmed name + enum members | string, one of `Slow`/`Normal`/`Fast`/`Maximum`; default `Normal` | Member **names** confirmed; native enum numeric values/int8 layout **unresolved**; stored by semantic name; default value guessed. |
| `soundVolumeMaster` | `sound_volume_master` | `SoundVolumeMaster` — exe `0x78d1ae8`, `DefaultGame.ini:548`, exe `0x7928608`; `DefaultVolume=100` | confirmed name + anchor value 100 | int 0..100; default 100 | Range 0..100 anchored by `DefaultVolume=100` (exact semantics hypothesized); int32/int8 unresolved. |
| `soundVolumeBGM` | `sound_volume_bgm` | `SoundVolumeBGM` — exe `0x78d1b00`, `DefaultGame.ini:548` | confirmed | int 0..100; default 100 | as above |
| `soundVolumeSE` | `sound_volume_se` | `SoundVolumeSE` — exe `0x78d1b10`, `DefaultGame.ini:548` | confirmed | int 0..100; default 100 | as above |
| `soundVolumeVoice` | `sound_volume_voice` | `SoundVolumeVoice` — exe `0x78d1b60`, `DefaultGame.ini:548` | confirmed | int 0..100; default 100 | as above |
| `lookSensitivityMouse` | `look_sensitivity_mouse` | `LookSensitivityMouse` — exe `0x78d1b88`, `0x78fa170` | confirmed name | number [0.1, 5.0]; default 1.0 | Native float hypothesized; **range/default guessed** (developer scales `LookSensitivityScalesMouse` confirmed by name, values unresolved). |
| `lookSensitivityGamepad` | `look_sensitivity_gamepad` | `LookSensitivityGamepad` — exe `0x78d1ba0`, `0x78fa170` | confirmed name | number [0.1, 5.0]; default 1.0 | as above (**guessed**). |
| `bSpecialScreenEffect` | `special_screen_effect` | `bSpecialScreenEffect` — exe `0x78d1c20`, `0x78fdd38` | confirmed | bool; default true | Default **guessed** (`bDefaultSpecialScreenEffect` confirmed by name exe `0x78a4568`, value unresolved). |
| `searchFieldOfView` | `search_field_of_view` | `SearchFieldOfView` — exe `0x78d1c38`, `0x78fb7a0` | confirmed name | number [60, 120]; default 90.0 | Native float hypothesized; **range/default guessed** (`Min/Max/DefaultSearchFieldOfView` confirmed names, values unresolved). |
| `searchMoveSpeedPercent` | `search_move_speed_percent` | `SearchMoveSpeedPercent` — exe `0x78d1c50`, `0x78fbe10` | confirmed name | number [10, 200]; default 100.0 | int32/float hypothesized; **range/default guessed** (`Min/Max/DefaultSearchMoveSpeedPercent` names confirmed, values unresolved). |
| `bInvertLookYMouse` | `invert_look_y_mouse` | `bInvertLookYMouse` — exe `0x78d1c68`, `0x78fd828` | confirmed | bool; default false | Default guessed. |
| `bInvertLookYGamepad` | `invert_look_y_gamepad` | `bInvertLookYGamepad` — exe `0x78d1cc0`, `0x78fd828` | confirmed | bool; default false | Default guessed. |
| `moveKeyPreset` | `move_key_preset` | `MoveKeyPreset` — exe `0x78d1cd8`, `0x78fabf0`, `0x78fb018` | confirmed name | int [0, 1024]; default 0 | Native type (int32 index or preset id) **unresolved**; range/default **guessed**. Reserved on controller-only PS4 per plan. |
| `borderlessRenderResolution` | `borderless_render_resolution` | `BorderlessRenderResolution` — exe `0x78d1ce8`, `0x78f9028`, `0x78ff2d0`; `EBCS_ScreenResolutionType_{480p,576p,720p,900p,1080p,1440p,4K}` confirmed | confirmed name + enum members | string one of the 7 member names; default `1080p` | Enum **member names** confirmed, numeric values unresolved; native representation (enum vs struct) hypothesized; default guessed. |
| `dialogueTextSpeedScale` | `dialogue_text_speed_scale` | `DialogueTextSpeedScale` — exe `0x78d1d08`, `0x78fca60`, `0x7928340` | confirmed name | number [0.5, 2.0]; default 1.0 | float hypothesized; **range/default guessed** (legacy d09 bounds reused). |
| `bDialogueIgnoreUserTextSpeed` | `dialogue_ignore_user_text_speed` | `bDialogueIgnoreUserTextSpeed` — exe `0x78d1d78`, `0x78fca60` | confirmed | bool; default false | Default guessed. |
| `bBacchusDefaultsApplied` | `bacchus_defaults_applied` | `bBacchusDefaultsApplied` — exe `0x78d1e30` | confirmed | bool; default false | Default guessed. |
| `bMoveKeyPresetInitialized` | `move_key_preset_initialized` | `bMoveKeyPresetInitialized` — exe `0x78d1ec8` | confirmed | bool; default false | Default guessed. |
| `keyMappings` | `key_mappings` | `KeyMappings` — exe `0x789e8f0`, exe(w) `0x789e158`; `BCS_KeyMapping` hypothesized; candidate fields `FromKey` (exe `0x789de40`), `KeyA` (`0x789d2f0`), `KeyB` (`0x789d330`) | container confirmed name; struct/field ownership **hypothesized** | array of `{fromKey, keyA, keyB}` strings; max 256 entries, fields <=64 printable chars; default `[]` | Native `TArray<BCS_KeyMapping>`/`FKey` **unresolved**; field-to-struct association hypothesized; cap **guessed**. Reserved on controller-only PS4. |
| `keySwaps` | `key_swaps` | `KeySwaps` — exe `0x789e8c0`, exe(w) `0x789d4c0`; `BCS_KeySwap` hypothesized; candidate fields `KeyA`/`KeyB` | container confirmed name; struct/fields hypothesized | array of `{keyA, keyB}` strings; max 256 entries | as above. Note: an object missing `keyA`/`keyB` is tolerated on read as empty strings; wrong types rejected. |
| `autoSelectLayoutKeys` | `auto_select_layout_keys` | `AutoSelectLayoutKeys` — exe `0x789e950` | confirmed | bool; default false | Default guessed. |
| `frameRateIndex` | `frame_rate_index` | inferred `FrameRateIndex` — exe `0x78cbbb8`, `0x78f9a28`, `0x7928708`, `0x7928040`, `0x78a42e8`, `0x78a41e0` | hypothesized (inferred name) | int [0, 64]; default 0 | **Name inferred, bounds/default guessed**; `DefaultFrameRateIndex`/`SteamDeckFrameRateIndex` names confirmed, values unresolved. |
| `windowModeIndex` | `window_mode_index` | inferred `WindowModeIndex` — exe `0x78d0320`, `0x78fd2a8`, `0x7928fe8`, `0x7928468`, `0x78a4290` | hypothesized (inferred name) | int [0, 64]; default 0 | **Name inferred/bounds guessed**; PC-only per plan (fixed display on PS4). |
| `qualityIndex` | `quality_index` | inferred `QualityIndex` — exe `0x78ce970`, `0x78fb448`, `0x78a3a08`, `0x78a3a70`, `0x78a4180` | hypothesized (inferred name) | int [0, 3]; default 0 | b08 hypothesized int32 0..3; **default guessed**, `DefaultQualityIndex` name confirmed value unresolved. |
| `resolutionSizeX` / `resolutionSizeY` | `resolution_size_x/y` | `ResolutionSizeX` exe `0x6ef2170`, `ResolutionSizeY` exe `0x6ef2180` | confirmed engine UPROPERTY names | int x [640, 7680] default 1920, y [360, 4320] default 1080 | Types/defaults/range **guessed** (d09 bounds); PC-oriented base field, not user-exposed on PS4 per plan. |
| `lastUserConfirmedResolutionSizeX/Y` | `last_user_confirmed_resolution_size_x/y` | `LastUserConfirmedResolutionSizeX` exe `0x6ef2190`, `...Y` exe `0x6ef21b8` | confirmed engine names | ints same bounds/default 1920x1080 | as above. |
| `preferredFullscreenMode` | `preferred_fullscreen_mode` | `PreferredFullscreenMode` exe `0x6ef2270` (`FullscreenMode` exe `0x6ef2240` not stored; runtime only) | confirmed engine name | int [0, 2]; default 0 | Enum mapping `0=fullscreen, 1=borderless, 2=windowed` is a **guessed UE convention**; native enum values unresolved. |
| `frameRateLimit` | `frame_rate_limit` | `FrameRateLimit` exe `0x6ef23b0` | confirmed engine name | number [0, 1000]; default 0.0 (UE convention 0 = uncapped) | Range **guessed**. |
| `bUseVSync` | `use_vsync` | `bUseVSync` exe `0x6ef2148` | confirmed engine name | bool; default true | Default **guessed**. |
| `audioQualityLevel` | `audio_quality_level` | `AudioQualityLevel` exe `0x6ef2308` | confirmed engine name | int [0, 10]; default 0 | Bounds/default **guessed**. |
| `bUseDynamicResolution` | `use_dynamic_resolution` | `bUseDynamicResolution` exe `0x6ef2158` | confirmed engine name | bool; default false | Default **guessed**. |
| `lastCPUBenchmarkResult` / `lastGPUBenchmarkResult` | `last_cpu/gpu_benchmark_result` | `LastCPUBenchmarkResult` exe `0x6ef2568`, `LastGPUBenchmarkResult` exe `0x6ef2580`; benchmark marker `BacchusBenchmarkInProgress.txt` | confirmed engine names | number [-1e9, 1e9]; default 0.0 | Type/value semantics **guessed**; benchmark cache only. |
| `language` | `language` | `BCS_SettingLanguage.CultureName` confirmed exe `0x789f9f0`; 15 `SupportedLanguages` in `DefaultGame.ini:533-547`; plan says persist culture name among 15 values | culture members confirmed; settings mirror hypothesized by `platform_adaptations` | string, one of `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`; default `en`; case-insensitive canonicalization | **Storage location is unresolved** (SystemSaveGame vs GameUserSettings vs INI); mirrored here by b08 plan; `SteamLanguage` aliases are lookup metadata only and not stored. |

`EBCS_SettingItem` (`Quality, WindowMode, Resolution, FrameRate, TextSpeed,
VolumeMaster, VolumeBGM, VolumeSE, VolumeVoice, Language, LookSensitivity,
LookInvert, KeyboardLayout, SpecialScreenEffect, SearchFieldOfView,
SearchMoveSpeed`), `EBCS_SettingTab`, `EBCS_LookInputDevice`, and keyboard
layouts (`QWERTY, COLEMAK, DVORAK, ZQSD, AZERTY`) are confirmed enum/layout
member names (b08 section 4.5); numeric enum values were not decoded and no
numeric enum encoding is persisted.

**Not persisted (compile-time / unresolved):** the 51
`BCS_DeveloperSettings_UserSettings` fields in b08 section 4.7. Their names are
confirmed, but almost all numeric defaults are unresolved; only
`DefaultVolume=100` (`DefaultGame.ini:548`), sound classes, widget/map paths,
mapping priorities (`-10`, `100`) and similar config strings have values. In
particular `Min/Max/DefaultSearchFieldOfView`,
`Min/Max/DefaultSearchMoveSpeedPercent`, `LookSensitivityScales*`,
`bDefaultSpecialScreenEffect`, `DefaultQualityIndex`, `DefaultResolution`,
`DefaultWindowModeIndex`, `DefaultFrameRateIndex`, `DefaultTextSpeedIndex` and
`DefaultVolume` names are confirmed but their numeric values are **not**
available, so ranges/defaults in the table above are explicitly guesses.

### 2.2 Legacy d09 `Settings` v1 migration

`GameUserSettingsStore::load` first inspects a non-DGRS file at the configured
settings path. If it is a legacy d09 FNV JSON envelope (`format
"drunken-goddess-save"`, kind `"settings"`, version 1, or version 2 already in
the v2 payload shape), it migrates in memory, rotates the original bytes to
`<path>.bak` (when backups are enabled), and atomically rewrites the primary as
DGRS. Legacy envelope version > 2 returns `UnsupportedNewerVersion` untouched.
Invalid legacy payloads fall through to normal DGRS corruption handling
(quarantine to `.corrupt`, try backup, else defaults). A DGRS-framed
`schemaVersion: 1` legacy payload is migrated by the codec's registered v1->v2
hook (without rewriting on load, matching d09 migration semantics).

| Legacy d09 v1 field | v2 target | Rule | Status |
|---|---|---|---|
| `audio.master_volume` / `bgm_volume` / `se_volume` / `voice_volume` | `soundVolumeMaster/BGM/SE/Voice` | clamp [0,1], multiply 100, round half away from zero to int 0..100 | Scale is **guessed** clean-room mapping. |
| `language.text_speed` [0.5,2.0] | `dialogueTextSpeedScale` and `textSpeedType` | copy scale; thresholds `<0.75 -> Slow`, `<=1.25 -> Normal`, `<=1.75 -> Fast`, else `Maximum` | Thresholds are **guessed**; native mapping of `TextSpeedType` to scale is unresolved. |
| `input.mouse_sensitivity` / `gamepad_sensitivity` | `lookSensitivityMouse/Gamepad` | copy (clamped to v2 bounds) | direct |
| `input.invert_y` | `bInvertLookYMouse` and `bInvertLookYGamepad` | same value for both | split is **guessed** (legacy had one flag). |
| `display.width` / `height` | `resolutionSizeX/Y` and `lastUserConfirmedResolutionSizeX/Y` | copy | direct |
| `display.fullscreen` | `preferredFullscreenMode` | `true -> 0` (fullscreen), `false -> 2` (windowed) | Enum values **guessed**. |
| `display.vsync` | `bUseVSync` | copy | direct |
| `language.language` lowercase tag | `language` canonical culture | map case-insensitively to one of 15 names (`pt-br -> pt-BR`); unknown -> `en` | Fallback **guessed**. |
| `audio.muted`, `display.brightness`, `display.ui_scale`, `input.vibration`, `input.layout`, `input.remaps`, `language.subtitles` | dropped | no matching b08 field identified | **Dropped intentionally**; no data migration. |

---

## 3. Gameplay schemas

`ProfileSave` is at `schemaVersion = 2` (task b20) with a registered
deterministic `1 -> 2` migration (`migrate_profile_v1_to_v2` in
`src/save/src/gameplay.cpp`): parse the v1 payload (8 new fields optional),
emit the v2 JSON shape with documented defaults (`0`, `{}`, `false`) and
preserve all existing fields; an invalid v1 payload fails with
`MigrationFailed`. `ChallengeSave`, `SystemSave` and `AchievementsSave` remain
at `schemaVersion = 1` with no migration hooks.

Task b20 usmap reflection resolved the native ID/container types used by
`BCS_SaveGame`: ID lists are `ArrayProperty<IntProperty>` or
`ArrayProperty<NameProperty>`, maps are `MapProperty<IntProperty,IntProperty>`
or `MapProperty<NameProperty,IntProperty>`. Clean-room JSON still models IDs as
canonical string tokens (printable, 1..64 chars) and accepts JSON integer IDs
on read, normalizing them to decimal strings. Lists dedupe and drop invalid
entries on sanitize; maps cap at 1024 keys, assignment arrays at 256 items,
achievements at 256 records / 512 stats, counters 0..1e9. Unknown JSON keys
are ignored; missing keys take defaults (empty collections, zero integers,
`false` booleans, empty strings).

### 3.1 `ProfileSave` (`save/profile.sav`)

Replaces Normal-mode `BCS_SaveGame` (`NormalSaveData`) + embedded
`BCS_SearchSaveState` per `ps4_storage_plan.field_mapping_summary`. Class
evidence: UClass wide `0x78e4220`, reflection `0x79196e8`; normal/challenge
tokens exe `0x78f8a00`, exe `0x78f8a20`; `ClearRound -> ClearRoundIndex` redirect
`DefaultEngine.ini:146`. b20 usmap reflection confirms `BCS_SaveGame` has 46 own
UPROPERTYs: all 33 b08 field names plus 13 (`GameLevel`, `LevelWinCount`,
`SkillItemRanks`, `SeenSkillRanks`, `bFamInRoom`, `bFamRoomMorningTalkPending`,
`bHasWonAgainstFam`, `bBarDrinkBonusPending`, and 5 out-of-scope:
`AlcoholMax`, `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount`,
`Difficulty`). `SaveDataVersion` (exe `0x78e0680`, native `IntProperty`) is
represented by top-level JSON `schemaVersion = 2` for profile (v1 files migrate
through `migrate_profile_v1_to_v2`). The 4 challenge-target fields are stored
only in `ChallengeSave` (not duplicated in profile; b08's plan allowed
shared/duplicate fields "as needed" - clean-room choice: no duplication).

| b08/b20 field | Clean-room JSON key | Evidence | Class | Native type (b20 usmap / b08 hyp.) | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `SaveDataVersion` | `schemaVersion` (injected by codec) | exe `0x78e0680` | confirmed | `IntProperty` | int = 2 (profile schema v2) | Native type resolved by b20; version semantics/native value still unresolved. |
| `LastSavedTime` | `lastSavedTime` | exe `0x78e1ec8`, `0x78fd5c0`; `GetLastSavedTime` | confirmed | `StructProperty<DateTime>` | string, printable <=64, default `""` | Native type resolved by b20; clean-room string format is a guessed choice separate from native DateTime. |
| `ClearRoundIndex` | `clearRoundIndex` | exe `0x78e0748`; `DefaultEngine.ini:146` redirect | confirmed | `IntProperty` | int [0, 1e9], default 0 | Native type resolved by b20; offset/default unresolved. |
| `UnlockedDrinkIDs` | `unlockedDrinkIDs` | exe `0x78e0e70` | confirmed | `ArrayProperty inner=IntProperty` | array of ID tokens, max 1024, deduped; default `[]` | Native container/int types resolved by b20; clean-room canonical string ID tokens remain. |
| `CurrentSkillItemIDs` | `currentSkillItemIDs` | exe `0x78e0e88` | confirmed | `ArrayProperty inner=IntProperty` | array of ID tokens; default `[]` | as above |
| `AchievedEndingIDs` | `achievedEndingIDs` | exe `0x78e1088` | confirmed | `ArrayProperty inner=IntProperty` | array of ID tokens; default `[]` | as above |
| `EndingIDsReachedThisRun` | `endingIDsReachedThisRun` | exe `0x78e10a0` | confirmed | `ArrayProperty inner=IntProperty` | array of ID tokens; default `[]` | as above |
| `AcquiredTipIDs` | `acquiredTipIDs` | exe `0x78e14c0` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | Native type resolved as FName elements by b20; string tokens remain. |
| `ReadTipIDs` | `readTipIDs` | exe `0x78e1518` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `SeenPaintingIDs` | `seenPaintingIDs` | exe `0x78e15c0` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `OwnedKeyItemIDs` | `ownedKeyItemIDs` | exe `0x78e1fd8` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `EverAcquiredKeyItemIDs` | `everAcquiredKeyItemIDs` | exe `0x78e2090` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `PendingNextRoundSoulIDs` | `pendingNextRoundSoulIDs` | exe `0x78e2138` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `RecentAcquiredSoulIDs` | `recentAcquiredSoulIDs` | exe `0x78e21e0` | confirmed | `ArrayProperty inner=NameProperty` | array of ID tokens; default `[]` | as above |
| `AcquiredSoulCounts` | `acquiredSoulCounts` | exe `0x78e1ef0`, `0x78e1f30` | confirmed | `MapProperty inner=NameProperty value=IntProperty` | object token -> int [0, 1e9], max 1024 keys; default `{}` | Native key/value types resolved by b20; decimal string keys remain. |
| `EachRoundWinCounts` | `eachRoundWinCounts` | exe `0x78e0de0`, `0x78e0df8` | confirmed | `MapProperty inner=IntProperty value=IntProperty` | object token -> int [0, 1e9], max 1024 keys; default `{}` | as above |
| `SearchState` | `search` | exe `0x78e22d8`, `0x78dda30`; struct wide `0x78ddb30`/`0x78dda30` | confirmed | `StructProperty<BCS_SearchSaveState>` | object (see 3.2); default all-zero/empty | Native struct resolved by b20; see 3.2 for reflected members and discrepancies. |
| `bHasSeenFamRuleSuggest` | `bHasSeenFamRuleSuggest` | exe `0x78e11b0` | confirmed | `BoolProperty` | bool, default false | Native type resolved by b20. |
| `bHasSeenDrinkDeckHelp` | `bHasSeenDrinkDeckHelp` | exe `0x78e1248` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenFirstPlayHelp` | `bHasSeenFirstPlayHelp` | exe `0x78e12d0` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenLevelHelp` | `bHasSeenLevelHelp` | exe `0x78e1320` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasSeenFamTrickHelp` | `bHasSeenFamTrickHelp` | exe `0x78e13b8` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasAcquiredRabbitMemo` | `bHasAcquiredRabbitMemo` | exe `0x78e1460` | confirmed | `BoolProperty` | bool, default false | as above |
| `bHasPressedChallengeButton` | `bHasPressedChallengeButton` | exe `0x78e16d8` | confirmed | `BoolProperty` | bool, default false | as above |
| `OneNightCount` | `oneNightCount` | exe `0x78e17e8` | confirmed | `IntProperty` | int [0, 1e9], default 0 | Native type resolved by b20; offset/default unresolved. |
| `Coins` | `coins` | exe `0x78e19e8` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |
| `PlayerLevel` | `playerLevel` | exe `0x78e1ba0` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |
| `TotalXP` | `totalXP` | exe `0x78e1c00` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |
| `RunAlcoholConsumed` | `runAlcoholConsumed` | exe `0x78e1d48` | confirmed | `IntProperty` | number [0, 1e9], default 0.0 | Native type resolved as IntProperty by b20; r04 keeps JSON number/double for flexibility (alignment follow-up); offset/default unresolved. |
| `GameLevel` (b20) | `gameLevel` | b20 usmap `BCS_SaveGame.GameLevel`; runtime mirror token `CurrentGameLevel` | confirmed (b20 reflection) | `IntProperty` | int [0, 1e9], default 0; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `LevelWinCount` (b20) | `levelWinCount` | b20 usmap `BCS_SaveGame.LevelWinCount`; tokens `LevelWinCount`, `CurrentLevelWinCount` | confirmed (b20 reflection) | `IntProperty` | int [0, 1e9], default 0; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `SkillItemRanks` (b20) | `skillItemRanks` | b20 usmap `BCS_SaveGame.SkillItemRanks` | confirmed (b20 reflection) | `MapProperty inner=IntProperty value=IntProperty` | object canonical decimal int32 token -> int [0, 1e9], max 1024 keys, default `{}`; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `SeenSkillRanks` (b20) | `seenSkillRanks` | b20 usmap `BCS_SaveGame.SeenSkillRanks` | confirmed (b20 reflection) | `MapProperty inner=IntProperty value=IntProperty` | same as `skillItemRanks`; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `bHasWonAgainstFam` (b20) | `bHasWonAgainstFam` | b20 usmap `BCS_SaveGame.bHasWonAgainstFam` | confirmed (b20 reflection) | `BoolProperty` | bool, default false; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `bBarDrinkBonusPending` (b20) | `bBarDrinkBonusPending` | b20 usmap `BCS_SaveGame.bBarDrinkBonusPending` | confirmed (b20 reflection) | `BoolProperty` | bool, default false; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `bFamRoomMorningTalkPending` (b20) | `bFamRoomMorningTalkPending` | b20 usmap `BCS_SaveGame.bFamRoomMorningTalkPending` | confirmed (b20 reflection) | `BoolProperty` | bool, default false; v1->v2 default | New in schema v2; native offset/default unresolved. |
| `bFamInRoom` (b20) | `bFamInRoom` | b20 usmap `BCS_SaveGame.bFamInRoom` | confirmed (b20 reflection) | `BoolProperty` | bool, default false; v1->v2 default | New in schema v2; native offset/default unresolved. |

#### 3.2 Embedded `SearchState` (`profile.search`)

Struct evidence: exe(w) `0x78ddb30`, exe `0x78dda30`; field cluster
`0x78dd250..0x78dd640`; b20 usmap reflection confirms
`BCS_SearchSaveState` has 12 own UPROPERTYs and nested
`BCS_SearchSavedSoulAssignment` (2) / `BCS_SearchSavedRabbitAssignment` (3).
r04's `LockDrink` and `bResetGlassLocation` are b08 cluster-derived clean-room
extras that are **not** reflected native fields (documented in
`b20_token_evidence.json` `r04_discrepancies_and_notes`; unchanged in b20).

| b08/b20 field | Clean-room JSON key | Evidence | Class | Native type (b20 usmap / b08 hyp.) | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `bInProgress` | `bInProgress` | exe `0x78dd250` | confirmed | `BoolProperty` | bool, default false | - |
| `bWin` | `bWin` | exe `0x78dd300` | confirmed | `BoolProperty` | bool, default false | - |
| `PlayerAlcohol` | `playerAlcohol` | exe `0x78dd308` | confirmed | `IntProperty` | number [0, 1e9], default 0.0 | Native type resolved as IntProperty by b20; r04 stores double for flexibility. |
| `FamAlcohol` | `famAlcohol` | exe `0x78dd328` | confirmed | `IntProperty` | number [0, 1e9], default 0.0 | as above |
| `RemainingSearchCount` | `remainingSearchCount` | exe `0x78dd380` | confirmed | `IntProperty` | int [0, 1e9], default 0 | Native type resolved by b20; offset/default unresolved. |
| `MaxSearchCount` | `maxSearchCount` | exe `0x78dd440` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |
| `LockDrink` | `lockDrink` | exe `0x78dd318` | confirmed (b08 cluster) | **not reflected** | string, printable <=128, default `""` | **Not a native `BCS_SearchSaveState` property** per b20 usmap; clean-room extra with unresolved semantics. |
| `bResetGlassLocation` | `bResetGlassLocation` | exe `0x78dd450` | confirmed (b08 cluster) | **not reflected** | bool, default false | **Not a native `BCS_SearchSaveState` property** per b20 usmap; clean-room extra. |
| `SoulAssignments` | `soulAssignments` | exe `0x78dd480` | confirmed | `ArrayProperty inner=StructProperty<BCS_SearchSavedSoulAssignment>` | array of objects (see below), max 256; default `[]` | Native container resolved by b20; nested fields see below. |
| `RabbitSpotName` | `rabbitSpotName` | exe `0x78dd4b0` | confirmed | `NameProperty` | string, printable <=64, default `""` | Native type resolved as FName by b20; clean-room string token. |
| `bRabbitFound` | `bRabbitFound` | exe `0x78dd500` | confirmed | `BoolProperty` | bool, default false | - |
| `RabbitAssignments` | `rabbitAssignments` | exe `0x78dd510` | confirmed | `ArrayProperty inner=StructProperty<BCS_SearchSavedRabbitAssignment>` | array of objects (see below), max 256; default `[]` | Native container resolved by b20; nested fields see below. |
| `bFamRoomDocumentsRead` | `bFamRoomDocumentsRead` | exe `0x78dd550` | confirmed | `BoolProperty` | bool, default false | - |
| `bBarDrinkUsed` | `bBarDrinkUsed` | exe `0x78dd640` | confirmed | `BoolProperty` | bool, default false | - |

Nested structs (b20 usmap reflected fields vs r04 clean-room names):

| Struct (b08) | Native reflected field (b20) | r04 JSON key | b08 field/evidence | Class | Native type | Clean-room type / rule | Gap / discrepancy |
|---|---|---|---|---|---|---|---|
| `BCS_SearchSavedRabbitAssignment` (exe(w) `0x78db400`) | `SpotName` | `spotName` | `SpotName` exe `0x78db288` | confirmed | `NameProperty` | ID token string (int accepted on read), required non-empty on sanitize else entry dropped | Native type resolved as FName by b20; string token kept. |
| | `MemoID` | `memoID` | `MemoID` exe `0x78db294` | confirmed | `NameProperty` | ID token string, same rule | Native type resolved as FName by b20 (r04 string token). |
| | `bFound` | `bFaceDown` | `bFaceDown` exe `0x78db2e0` | confirmed (b08) / reflected `bFound` | `BoolProperty` | bool, default false | **Name discrepancy:** native field is `bFound`, r04 models `bFaceDown`; left unchanged by b20. |
| `BCS_SearchSavedSoulAssignment` (exe(w) `0x78dc4c0`) | `SpotName` | `spotID` | `SpotID` exe `0x78deae8` | **hypothesized** (b08) / reflected `SpotName` | `NameProperty` | ID token string (int accepted), required on sanitize else entry dropped | **Name discrepancy:** native field is `SpotName`; `SpotID` is not reflected. r04 `spotID` unchanged by b20. |
| | `SoulID` | `soulID` | `SoulID` exe `0x78d9458` | hypothesized (b08) | `NameProperty` | ID token string (int accepted), same rule | Native field/type confirmed (`SoulID`, `NameProperty`) by b20; r04 string token kept. |

**b20 token resolution (replaces b08 "not persisted" hypothesis):** all 39
hypothesized transient/runtime tokens from b08 section 3.2 were classified in
`analysis/gameplay/b20_token_evidence.json` — **17 required, 22 not required,
0 unknown**. Of the required tokens, 7 are direct `BCS_SaveGame` UPROPERTYs
(`bHasWonAgainstFam`, `bBarDrinkBonusPending`, `bFamRoomMorningTalkPending`,
`LevelWinCount`, `SkillItemRanks`, `SeenSkillRanks`, `bFamInRoom`) and 10 are
runtime mirrors of persisted fields (`CurrentCoins`, `CurrentPlayerLevel`,
`CurrentTotalXP`, `CurrentLevelWinCount`, `CurrentGameLevel`,
`CurrentRunAlcoholConsumed`, `ClearedRound`, `CurrentEachRoundWinCounts`,
`SearchAssignments`, `CurrentSkillItems`). Eight are covered by existing r04
fields (`coins`, `playerLevel`, `totalXP`, `runAlcoholConsumed`,
`clearRoundIndex`, `eachRoundWinCounts`, `search.soulAssignments`,
`currentSkillItemIDs`); nine map to the 8 new `ProfileSave` v2 fields in
section 3.1 (`LevelWinCount` and `CurrentLevelWinCount` both map to
`levelWinCount`). The 22 not-required tokens are transient/getter state, runtime
caches, derived values, rule/data-asset config or a UI/settings flow flag
(`bChooseBorderlessResolution`); no schema or migration change is needed for
them. Host tests cover v2 round-trip/validation/clamping and
`ProfileSaveV1Migration` (v1 decode, on-disk `ProfileStore` migration, invalid
v1 -> `MigrationFailed`).

### 3.3 `ChallengeSave` (`save/challenge.sav`)

Replaces Challenge-mode `BCS_SaveGame` (`ChallengeSaveData`) challenge fields
(`ps4_storage_plan.files` and `field_mapping_summary`: `ps4_target` starting
`challenge.sav`). `SaveDataVersion` -> `schemaVersion = 1`, `LastSavedTime` ->
`lastSavedTime` (same rule as profile). b08 plan mentioned duplicating
`Cleared/ClearRoundIndex` and shared progress "as needed"; clean-room choice:
those stay only in `profile.sav`.

| b08 field | Clean-room JSON key | b08 evidence | b08 class | Native type (b20 usmap) | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `SaveDataVersion` | `schemaVersion` | exe `0x78e0680` | confirmed | `IntProperty` | int = 1 (challenge schema stays v1) | Native type resolved by b20; version semantics unresolved. |
| `LastSavedTime` | `lastSavedTime` | exe `0x78e1ec8`, `0x78fd5c0` | confirmed | `StructProperty<DateTime>` | string <=64, default `""` | Native type resolved by b20; clean-room string format guessed. |
| `ChallengeMaxStartedInternalLevel` | `maxStartedInternalLevel` | exe `0x78e0a08` | confirmed | `IntProperty` | int [0, 1e9], default 0 | Native type resolved by b20; offset/default unresolved. |
| `ChallengeBattleRound` | `battleRound` | exe `0x78e0b00` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |
| `bChallengeBattleUsesLevel4` | `battleUsesLevel4` | exe `0x78e0ca0` | confirmed | `BoolProperty` | bool, default false | - |
| `ChallengeBGMGameLevel` | `bgmGameLevel` | exe `0x78e0d08` | confirmed | `IntProperty` | int [0, 1e9], default 0 | as above |

### 3.4 `SystemSave` (`save/system.sav`)

b08 section 5: class `BCS_SystemSaveGame` confirmed by name (exe(w) `0x7926918`,
exe(w) `0x7930f40`), but **no UPROPERTY-name cluster** was found next to the
class strings, so all fields below are hypothesized; `SystemData` (exe
`0x7650458`, exe(w) `0x7939c88`) is the only payload/slot identifier candidate.
`systemDataVersion` is represented by JSON `schemaVersion = 1`.

| b08 field / inferred name | Clean-room JSON key | b08 evidence | b08 class | Native type hypothesis | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `saved_language` (inferred name) | `language` | exe `0x789f9f0`, `0x789fa80`, exe(w) `0x7939dc0`, `0x79298f8`, `0x79289d0`, `0x7928b50`, `0x7929a48`, `0x79290d0`; `DefaultGame.ini:533-547` | hypothesized (inferred name) | CultureName string (15 values) or index (hyp.) | string `""` or one of 15 canonical culture names; default `""`; sanitize canonicalizes case-insensitively, unknown -> `""` + `noLanguageSelect=true` | **Storage container/location unresolved** (could be GameUserSettings or INI); field name inferred; persisted value modeled as culture name. |
| `NoLanguageSelect` | `noLanguageSelect` | exe(w) `0x7939dc0`, exe `0x79290d0` | hypothesized | bool or sentinel enum/string (hyp.) | bool; default true; derived invariant after sanitize: true iff `language` empty | **Type unresolved** (bool/enum/string). |
| `bootFlowPlayed` (inferred name) | `bootFlowPlayed` | exe `0x784a058`, `0x784a480`, `0x7868fd0`, exe(w) `0x784a6f8`, `0x785bdd0` | hypothesized (inferred name) | bool (hyp.) | bool, default false | Membership/container unresolved. |
| `LastWindowTitle` | `lastWindowTitle` | exe(w) `0x7554a70` | hypothesized | FString (hyp.) | string, printable <=256, default `""`; reserved empty on PS4 per plan | PC window-manager field; PS4 writes empty (not enforced in codec). |
| `systemDataVersion` (inferred name) | `schemaVersion` | exe(w) `0x7930f40`, exe(w) `0x7939c88`, exe `0x78e0680` | hypothesized (inferred name) | int32 (hyp.) | int = 1 | Version semantics unresolved. |
| `SystemData` | not modeled as field | exe `0x7650458`, exe(w) `0x7939c88` | hypothesized | unknown (slot name or serialized property name) | n/a — file is `save/system.sav` | **Unresolved**: whether `SystemData` is a slot name or payload root and what `BCS_SystemSaveGame` stores is unknown. |

### 3.5 `AchievementsSave` (`config/achievements.sav`)

b08 section 6: `BCS_AchievementSubsystem` class wide `0x784aed0`/`0x78568a0`;
record tokens (`UnlockedAtUtc` exe `0x784cef8`, `bPending` exe `0x784cf28`,
`PendingDelta` exe `0x784d7a0`); 35 achievement definitions and 53 stat
definitions parsed from `DefaultGame.ini:564-651`; `AchievementPending_EOS.sav`
literal exe(w) `0x793a530`. Record/stat layout, ownership and container format
are hypothesized; b08's definitions are compile-time tables and are not copied
into this library (runtime can supply IDs; arbitrary printable IDs accepted).

| Clean-room JSON key | C++ field | b08 field / evidence | b08 class | Clean-room type / default / cap | Gap |
|---|---|---|---|---|---|
| `records` | `records` | Local `BCS_AchievementRecord` entries (`UnlockedAtUtc`, `bPending`) | record layout hypothesized | object id -> record; max 256 entries; default `{}` | Container/record ownership unresolved. |
| `records.<id>.unlocked` | `unlocked` | inferred from record semantics; b08 lists `UnlockedAtUtc`/`bPending` fields only | **guessed clean-room field** | bool, default false | Unlock flag name/type not observed as a token; timestamp presence is the only evidence. |
| `records.<id>.unlockedAtUtc` | `unlocked_at_utc` | `UnlockedAtUtc` exe `0x784cef8` | hypothesized | string <=64 printable, default `""` | Native type (FDateTime/string) unresolved; format guessed. |
| `records.<id>.pending` | `pending` | `bPending` exe `0x784cf28` | hypothesized | bool, default false | - |
| `stats` | `stats` | Local `BCS_AchievementStatRecord` entries (`PendingDelta`) | hypothesized | object id -> stat; max 512 entries; default `{}` | Container layout unresolved. |
| `stats.<id>.value` | `value` | Inferred stat record value (`BCS_AchievementStatRecord`; stat definitions have `Kind=Sum/Max/UnlockedCount`, defaults 0 in Steam metadata) | **guessed clean-room field** | int [-1e9, 1e9]; default 0 | Field name/native type not observed; range guessed. |
| `stats.<id>.pendingDelta` | `pending_delta` | `PendingDelta` exe `0x784d7a0` | hypothesized | int [-1e9, 1e9]; default 0 | Native int32 hypothesized; negative values allowed for queued corrections. |

`AchievementPending_EOS.sav` (EOS retry queue) is **not** recreated; PS4 plan
calls for local records and keeping pending flag/delta for a future bridge.

---

## 4. Summary of unresolved gaps (explicit non-claims)

1. **No real-format compatibility:** DGRS, JSON payloads, ranges, defaults and
   migration thresholds are clean-room; none of them is verified against
   original UE save/settings files or PS4 hardware.
2. **Native reflection partially resolved (b20):** property names and reflected
   types for `BCS_SaveGame` (46 own UPROPERTYs), `BCS_SearchSaveState` (12),
   nested assignment structs and related owner classes were decoded from the
   shipping-exe usmap in b20. Still unresolved: native UPROPERTY offsets,
   runtime default values, numeric enum values (`EBCS_TextSpeedType`,
   `EBCS_ScreenResolutionType`, `PreferredFullscreenMode`, `EBCS_Difficulty`,
   `EBCS_AchievementStatKind`) and function bodies.
3. **Alcohol fields and SearchState discrepancies:** b20 usmap resolves
   `RunAlcoholConsumed`, `PlayerAlcohol` and `FamAlcohol` as `IntProperty`, while
   r04 stores JSON numbers (double) for flexibility — alignment is a follow-up.
   `LockDrink` and `bResetGlassLocation` are r04 clean-room extras **not**
   reflected on native `BCS_SearchSaveState`. Native soul assignment fields are
   `SpotName`/`SoulID` (`NameProperty`), not `SpotID`; native rabbit assignment
   uses `bFound`, not `bFaceDown`; these r04 schema discrepancies are documented
   in `b20_token_evidence.json` and left unchanged by b20 (out of scope).
4. **ID/name native types resolved, JSON representation unchanged:** every ID
   list/map native type is now known (`ArrayProperty<IntProperty>` /
   `ArrayProperty<NameProperty>`, `MapProperty<IntProperty,IntProperty>` /
   `MapProperty<NameProperty,IntProperty>`), but clean-room JSON keeps canonical
   string ID tokens; integer IDs are accepted and normalized on read.
5. **Settings numeric bounds/defaults** for FOV, move speed percent, look
   sensitivity, text speed scale, quality/frame/window indices, benchmark
   results and booleans are guesses; only `DefaultVolume=100` is anchored.
   Developer-default field names are confirmed but their values are not. b20
   also observed native `BCS_GameUserSettings` property types (e.g. FOV and
   volumes as `IntProperty`, `BorderlessRenderResolution` as
   `StructProperty<IntPoint>`, `DialogueTextSpeedScale` as `FloatProperty`);
   r04's settings schema was not changed by b20.
6. **`BCS_SystemSaveGame` / `SystemData`** serialized layout and contents are
   unknown; location of language/boot-flow state (SystemSaveGame vs
   GameUserSettings vs INI) is unresolved; `SystemData` role (slot name vs
   payload root) is unknown.
7. **`MySaveModule` / `SaveGameSystemModule`** runtime behavior and storage
   path are unverified (`DefaultEngine.ini:268` only).
8. **`AchievementPending_EOS.sav`** format/path and full achievement record
   fields are unknown; `unlocked` and `stats.<id>.value` are guessed field names.
9. **Out-of-scope native `BCS_SaveGame` properties:** b20 reflection exposes 5
   properties beyond b08/b20 scope (`AlcoholMax`, `PersistentAlcoholMaxBonus`,
   `LP`, `InitialActiveTrickCount`, `Difficulty`); they are not added to
   `ProfileSave` and need a future schema/migration decision.
10. **Runtime behavior validation:** the 39 runtime-cluster tokens are resolved
    (17 required, 22 not required, 0 unknown) and no longer omitted, but
    playtesting/instrumentation on a legal PC run is still useful to confirm
    recomputation rules for caches/transient flags and clean-room defaults.
