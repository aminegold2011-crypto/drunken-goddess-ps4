# b08 evidence-mapped save/settings schema (task r04)

Status: implemented in `src/save/` and host-tested (task **r04**). This document
maps every clean-room save/settings field and persistence behavior added in r04
to task **b08**'s original-build evidence and marks what remains unresolved.

**Non-compatibility statement:** the DGRS envelope, JSON payloads, field types,
ranges, defaults, file layout and legacy migration below are clean-room
choices. They are **not** compatible with the original Windows UE5 save or
`GameUserSettings.ini` files, and no PS4 hardware execution has been verified.
b08 itself states it did not decode native UPROPERTY offsets, types or defaults.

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
| Older payload migration | `DgrsCodec::decode` applies registered `N -> N+1` hooks after checksum verification, then validates | `migration_policy`: "Older SaveDataVersion: migrate through deterministic pure functions tested on host" | Implemented for settings v1->v2; gameplay schemas start at v1 with no migrations yet. |
| Missing fields | Missing keys take documented defaults; unknown keys ignored | `migration_policy`: missing fields take documented defaults | Implemented for all schemas. |
| Defensive caps | collections/strings/numbers bounded on validate and sanitize; max payload 64 MiB; read cap 4 MiB | `platform_adaptations`: "Cap saved collections ... defensively on load" | Caps are clean-room **guesses**: 1024 ID entries, 256 assignments, 256 key mappings, 256 achievement records, 512 stat records, ID 1..64 chars, text 128, timestamp 64, window title 256, counters 0..1e9. |
| PS4 root `/data/DGR-PS4` | `kPs4DgrsSaveRoot`; `dgrs_save_paths_for(SavePlatform::PS4)` and compiled PS4 branch of `default_dgrs_save_paths()` | `ps4_storage_plan.root` = `/data/DGR-PS4` and `root_notes` (confirm on hardware; never use Windows Saved/) | **Proposed, not verified on PS4 hardware.** Env `DG_SAVE_DIR` overrides. |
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

All gameplay schemas start at `schemaVersion = 1`; codecs have no migration
hooks yet. IDs are modeled as canonical string tokens (printable, 1..64 chars)
because b08's hypothesized native ID types (`int32` vs `FName`) are unresolved;
on read a JSON integer ID is accepted and normalized to its decimal string.
Collections are capped and deduplicated on sanitize (lists) where noted. Unknown
JSON keys are ignored; missing keys take defaults (empty collections, zero
integers, `false` booleans, empty strings).

### 3.1 `ProfileSave` (`save/profile.sav`)

Replaces Normal-mode `BCS_SaveGame` (`NormalSaveData`) + embedded
`BCS_SearchSaveState` per `ps4_storage_plan.field_mapping_summary`. Class
evidence: UClass wide `0x78e4220`, reflection `0x79196e8`; normal/challenge
tokens exe `0x78f8a00`, `0x78f8a20`; `ClearRound -> ClearRoundIndex` redirect
`DefaultEngine.ini:146`. `SaveDataVersion` (exe `0x78e0680`, int32 hypothesized)
is represented by top-level JSON `schemaVersion = 1`. The 4 challenge-target
fields are stored only in `ChallengeSave` (not duplicated in profile; b08's plan
allowed shared/duplicate fields "as needed" — clean-room choice: no duplication).

| b08 field | Clean-room JSON key | b08 evidence | b08 class | Native type hypothesis | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `SaveDataVersion` | `schemaVersion` (injected by codec) | exe `0x78e0680` | confirmed | int32 (hyp.) | int = 1 | Version semantics/native value unresolved. |
| `LastSavedTime` | `lastSavedTime` | exe `0x78e1ec8`, `0x78fd5c0`; `GetLastSavedTime` | confirmed | FDateTime/int64 ticks (hyp.) | string, printable <=64, default `""` | **Format guessed** (string timestamp, e.g. UTC ISO-8601); native representation unresolved. |
| `ClearRoundIndex` | `clearRoundIndex` | exe `0x78e0748`; `DefaultEngine.ini:146` redirect | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | Native type hypothesized. |
| `UnlockedDrinkIDs` | `unlockedDrinkIDs` | exe `0x78e0e70` | confirmed | TArray<int32> or TSet<int32> (hyp.) | array of ID tokens, max 1024, deduped; default `[]` | Native container/int IDs unresolved (**guessed** string tokens). |
| `CurrentSkillItemIDs` | `currentSkillItemIDs` | exe `0x78e0e88` | confirmed | TArray<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `AchievedEndingIDs` | `achievedEndingIDs` | exe `0x78e1088` | confirmed | TArray<int32>/TSet<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `EndingIDsReachedThisRun` | `endingIDsReachedThisRun` | exe `0x78e10a0` | confirmed | TArray<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `AcquiredTipIDs` | `acquiredTipIDs` | exe `0x78e14c0` | confirmed | TArray<int32>/TSet<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `ReadTipIDs` | `readTipIDs` | exe `0x78e1518` | confirmed | TArray<int32>/TSet<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `SeenPaintingIDs` | `seenPaintingIDs` | exe `0x78e15c0` | confirmed | TArray<int32>/TSet<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `OwnedKeyItemIDs` | `ownedKeyItemIDs` | exe `0x78e1fd8` | confirmed | TArray<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `EverAcquiredKeyItemIDs` | `everAcquiredKeyItemIDs` | exe `0x78e2090` | confirmed | TArray<int32>/TSet<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `PendingNextRoundSoulIDs` | `pendingNextRoundSoulIDs` | exe `0x78e2138` | confirmed | TArray<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `RecentAcquiredSoulIDs` | `recentAcquiredSoulIDs` | exe `0x78e21e0` | confirmed | TArray<int32> (hyp.) | array of ID tokens; default `[]` | as above |
| `AcquiredSoulCounts` | `acquiredSoulCounts` | exe `0x78e1ef0`, `0x78e1f30` | confirmed | TMap<key,int32> (hyp.) | object token -> int [0, 1e9], max 1024 keys; default `{}` | Key type/hypothesized map unresolved. |
| `EachRoundWinCounts` | `eachRoundWinCounts` | exe `0x78e0de0`, `0x78e0df8` | confirmed | TMap<key,int32> (hyp.) | object token -> int [0, 1e9], max 1024 keys; default `{}` | as above |
| `SearchState` | `search` | exe `0x78e22d8`, `0x78dda30`; struct wide `0x78ddb30`/`0x78dda30` | confirmed name; embedded struct hypothesized | `BCS_SearchSaveState` struct (hyp.) | object (see 3.2); default all-zero/empty | Field list confirmed by cluster; see 3.2 for unresolved member types. |
| `bHasSeenFamRuleSuggest` | `bHasSeenFamRuleSuggest` | exe `0x78e11b0` | confirmed | bool | bool, default false | - |
| `bHasSeenDrinkDeckHelp` | `bHasSeenDrinkDeckHelp` | exe `0x78e1248` | confirmed | bool | bool, default false | - |
| `bHasSeenFirstPlayHelp` | `bHasSeenFirstPlayHelp` | exe `0x78e12d0` | confirmed | bool | bool, default false | - |
| `bHasSeenLevelHelp` | `bHasSeenLevelHelp` | exe `0x78e1320` | confirmed | bool | bool, default false | - |
| `bHasSeenFamTrickHelp` | `bHasSeenFamTrickHelp` | exe `0x78e13b8` | confirmed | bool | bool, default false | - |
| `bHasAcquiredRabbitMemo` | `bHasAcquiredRabbitMemo` | exe `0x78e1460` | confirmed | bool | bool, default false | - |
| `bHasPressedChallengeButton` | `bHasPressedChallengeButton` | exe `0x78e16d8` | confirmed | bool | bool, default false | - |
| `OneNightCount` | `oneNightCount` | exe `0x78e17e8` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | Native type hypothesized. |
| `Coins` | `coins` | exe `0x78e19e8` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |
| `PlayerLevel` | `playerLevel` | exe `0x78e1ba0` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |
| `TotalXP` | `totalXP` | exe `0x78e1c00` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |
| `RunAlcoholConsumed` | `runAlcoholConsumed` | exe `0x78e1d48` | confirmed | int32/float (hyp.) | number [0, 1e9], default 0.0 | **Type unresolved** (int vs float); double chosen, range guessed. |

#### 3.2 Embedded `SearchState` (`profile.search`)

Struct evidence: exe(w) `0x78ddb30`, exe `0x78dda30`; field cluster
`0x78dd250..0x78dd640`; types hypothesized (b08 section 3.3).

| b08 field | Clean-room JSON key | b08 evidence | b08 class | Native type hypothesis | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `bInProgress` | `bInProgress` | exe `0x78dd250` | confirmed | bool | bool, default false | - |
| `bWin` | `bWin` | exe `0x78dd300` | confirmed | bool | bool, default false | - |
| `PlayerAlcohol` | `playerAlcohol` | exe `0x78dd308` | confirmed | int32/float (hyp.) | number [0, 1e9], default 0.0 | **Type unresolved**; double chosen. |
| `FamAlcohol` | `famAlcohol` | exe `0x78dd328` | confirmed | int32/float (hyp.) | number [0, 1e9], default 0.0 | **Type unresolved**; double chosen. |
| `RemainingSearchCount` | `remainingSearchCount` | exe `0x78dd380` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | Native type hypothesized. |
| `MaxSearchCount` | `maxSearchCount` | exe `0x78dd440` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |
| `LockDrink` | `lockDrink` | exe `0x78dd318` | confirmed | **unknown** (bool or id, hyp.) | string, printable <=128, default `""` | **Semantic type unresolved**; string chosen as guessed token. |
| `bResetGlassLocation` | `bResetGlassLocation` | exe `0x78dd450` | confirmed | bool | bool, default false | - |
| `SoulAssignments` | `soulAssignments` | exe `0x78dd480` | confirmed | TArray<BCS_SearchSavedSoulAssignment> (hyp.) | array of objects (see below), max 256; default `[]` | Element field membership unresolved (below). |
| `RabbitSpotName` | `rabbitSpotName` | exe `0x78dd4b0` | confirmed | FName/string (hyp.) | string, printable <=64, default `""` | Native type hypothesized. |
| `bRabbitFound` | `bRabbitFound` | exe `0x78dd500` | confirmed | bool | bool, default false | - |
| `RabbitAssignments` | `rabbitAssignments` | exe `0x78dd510` | confirmed | TArray<BCS_SearchSavedRabbitAssignment> (hyp.) | array of objects (see below), max 256; default `[]` | Element struct layout hypothesized. |
| `bFamRoomDocumentsRead` | `bFamRoomDocumentsRead` | exe `0x78dd550` | confirmed | bool | bool, default false | - |
| `bBarDrinkUsed` | `bBarDrinkUsed` | exe `0x78dd640` | confirmed | bool | bool, default false | - |

Nested structs:

| Struct (b08) | b08 field | Clean-room JSON key | b08 evidence | b08 class | Native type hypothesis | Clean-room type / rule | Gap |
|---|---|---|---|---|---|---|---|
| `BCS_SearchSavedRabbitAssignment` (exe(w) `0x78db400`) | `SpotName` | `spotName` | exe `0x78db288` | confirmed | FName/string (hyp.) | ID token string (int accepted on read), required non-empty on sanitize else entry dropped | Native type unresolved. |
| | `MemoID` | `memoID` | exe `0x78db294` | confirmed | int32/FName (hyp.) | ID token string, same rule | Native type unresolved. |
| | `bFaceDown` | `bFaceDown` | exe `0x78db2e0` | confirmed | bool | bool, default false | - |
| `BCS_SearchSavedSoulAssignment` (exe(w) `0x78dc4c0`) | `SpotID` | `spotID` | exe `0x78deae8` | **hypothesized** | int32/FName (hyp.) | ID token string (int accepted), required on sanitize else entry dropped | **Container membership hypothesized** (offset outside tight struct cluster, b08 section 3.3); type unresolved. |
| | `SoulID` | `soulID` | exe `0x78d9458` | **hypothesized** | int32/FName (hyp.) | ID token string (int accepted), same rule | as above. |

**Not persisted:** the 39 hypothesized transient/runtime tokens in b08 section
3.2 (`WasTrickAfterCheerScriptPlayedThisTurn`, `bHasWonAgainstFam`,
`FirstUsedTrickSkillItemID`, `KeyItems`, `KeyItemCache`, `CurrentCoins`,
`CurrentPlayerLevel`, `CurrentTotalXP`, `CurrentGameLevel`, `InternalLevel`,
`FamTableLevel`, `LevelRoundIndex`, `CurrentRunAlcoholConsumed`,
`ClearedRound`, `CurrentEachRoundWinCounts`, `SearchAssignments`,
`SkillItemRanks`, `SeenSkillRanks`, `SkillItemCache`, `DrinkCache`, `SoulCache`,
`KeyItemsReturnedThisWin`, `KeyItemsSpitThisWin`, `UnlockedSkillItems`,
`CurrentSkillItems`, `RetiredSkillItems`, `CurrentSoulCapacity`,
`CurrentSoulVariety`, `bWonCoinFlip`, `CurrentTurn`, `bFamInRoom`,
`bLevelAdvancedOnThisStart`, `bChooseBorderlessResolution`, etc.). b08 marks
their persistence membership as hypothesized and recommends recomputing them at
runtime unless playtesting proves a resume need; the runtime owner must decide
if any need a future schema migration.

### 3.3 `ChallengeSave` (`save/challenge.sav`)

Replaces Challenge-mode `BCS_SaveGame` (`ChallengeSaveData`) challenge fields
(`ps4_storage_plan.files` and `field_mapping_summary`: `ps4_target` starting
`challenge.sav`). `SaveDataVersion` -> `schemaVersion = 1`, `LastSavedTime` ->
`lastSavedTime` (same rule as profile). b08 plan mentioned duplicating
`Cleared/ClearRoundIndex` and shared progress "as needed"; clean-room choice:
those stay only in `profile.sav`.

| b08 field | Clean-room JSON key | b08 evidence | b08 class | Native type hypothesis | Clean-room JSON type / default / rule | Gap |
|---|---|---|---|---|---|---|
| `SaveDataVersion` | `schemaVersion` | exe `0x78e0680` | confirmed | int32 (hyp.) | int = 1 | Version semantics unresolved. |
| `LastSavedTime` | `lastSavedTime` | exe `0x78e1ec8`, `0x78fd5c0` | confirmed | FDateTime/int64 (hyp.) | string <=64, default `""` | Format guessed. |
| `ChallengeMaxStartedInternalLevel` | `maxStartedInternalLevel` | exe `0x78e0a08` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | Native type hypothesized. |
| `ChallengeBattleRound` | `battleRound` | exe `0x78e0b00` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |
| `bChallengeBattleUsesLevel4` | `battleUsesLevel4` | exe `0x78e0ca0` | confirmed | bool | bool, default false | - |
| `ChallengeBGMGameLevel` | `bgmGameLevel` | exe `0x78e0d08` | confirmed | int32 (hyp.) | int [0, 1e9], default 0 | as above |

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
2. **Native reflection not decoded:** UPROPERTY offsets, container types,
   numeric enum values (`EBCS_TextSpeedType`, `EBCS_ScreenResolutionType`,
   `PreferredFullscreenMode`, `EBCS_AchievementStatKind`), numeric defaults and
   class ownership are unresolved in b08.
3. **`LockDrink`, `PlayerAlcohol`, `FamAlcohol`, `RunAlcoholConsumed` types**
   are unresolved (`int32` vs `float` vs bool/id); current JSON types are chosen
   as documented guesses.
4. **`SpotID`/`SoulID`** membership in `BCS_SearchSavedSoulAssignment` is
   hypothesized (evidence offsets outside the tight struct cluster); ID/name
   native types (`int32` vs `FName`) are unresolved for every ID list/map.
5. **Settings numeric bounds/defaults** for FOV, move speed percent, look
   sensitivity, text speed scale, quality/frame/window indices, benchmark
   results and booleans are guesses; only `DefaultVolume=100` is anchored.
   Developer-default field names are confirmed but their values are not.
6. **`BCS_SystemSaveGame` / `SystemData`** serialized layout and contents are
   unknown; location of language/boot-flow state (SystemSaveGame vs
   GameUserSettings vs INI) is unresolved; `SystemData` role (slot name vs
   payload root) is unknown.
7. **`MySaveModule` / `SaveGameSystemModule`** runtime behavior and storage
   path are unverified (`DefaultEngine.ini:268` only).
8. **`AchievementPending_EOS.sav`** format/path and full achievement record
   fields are unknown; `unlocked` and `stats.<id>.value` are guessed field names.
9. **Transient vs persisted membership** of the 39 runtime-cluster tokens is
   unvalidated; they are omitted from the schema.
10. **PS4 runtime:** `/data/DGR-PS4` mount/permissions, POSIX `open/fsync/rename`
    semantics under OpenOrbis, `sceSaveData` metadata, power-loss behavior and
    all `DG_PLATFORM_PS4` paths are only host-simulated, never run on a PS4.
11. **Not implemented:** encryption/anti-tamper, compression, cloud sync,
    cross-process locking, EOS/Steam backend integration, controller mapping
    UI, UI-level application of the settings (consumers are later tasks).
