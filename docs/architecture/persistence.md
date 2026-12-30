# Persistence layer architecture (settings + versioned saves)

Status: implemented for host builds and unit-tested (task **d09**, extended by
tasks **r04** and **b20**). d09's generic JSON envelope/settings v1 API remains
available and tested. r04 adds the b08-reconciled clean-room **DGRS** binary
envelope, typed gameplay save payloads (`ProfileSave`, `ChallengeSave`,
`SystemSave`, `AchievementsSave`), a b08-reconciled `GameUserSettings` schema v2
with legacy v1 migration, and the b08-proposed PS4 path layout. Task **b20**
adds native usmap reflection evidence and resolves all 39 b08
transient/runtime tokens (17 required, 22 not required, 0 unknown), extending
`ProfileSave` to schema v2 with 8 new fields and a deterministic v1->v2
migration (`migrate_profile_v1_to_v2`) while keeping the other gameplay
schemas at v1. Every field/behavior is mapped to b08/b20 evidence (and
unresolved gaps marked) in [`save_schema_evidence.md`](save_schema_evidence.md).
The DGRS/JSON formats are clean-room and **not** compatible with original UE
save files; PS4 hardware execution is still unverified.

> **Runtime layer (task r28):** the runtime save/profile/settings service,
> save slots, legacy settings migration, language ownership/b18 seam, write
> locks and BootFlow `BootSaveStore` adapter live in `src/persistence/` on top
> of this library. See [`persistence_service.md`](persistence_service.md) for
> its API, per-platform application paths, file layout, schemas and concurrency
> rules. The r04 material below remains the underlying `dg_save` library
> reference.

Source root: `src/save/` (C++17, no third-party dependencies).

```text
src/save/
  CMakeLists.txt                  standalone or add_subdirectory() static lib `dg_save`
  include/dg/save/
    error.hpp                     ErrorCode, Error, Result<T>
    json.hpp                      minimal JSON DOM + strict parser + deterministic writer
    save_io.hpp                   bounded read, atomic write, rename_replace, remove, join_path
    codec.hpp                     versioned/checksummed envelope + SaveCodec + migrations
    dgrs.hpp                      DGRS binary envelope, DgrsCodec, DgrsStore (r04)
    settings.hpp                  Audio/Display/Input/Language structs + JSON mapping
    game_user_settings.hpp        b08 GameUserSettings v2 + legacy v1 migration (r04)
    gameplay.hpp                  Profile/Challenge/System/Achievements schemas + stores (r04; ProfileSave v2 + v1->v2 migration in b20)
    store.hpp                     generic SaveStore: backup rotation, quarantine, fallback
    settings_store.hpp            typed SettingsStore on top of SaveStore
    paths.hpp                     SavePaths, legacy + DGRS layouts, platform selection
  src/                            implementations
  tests/test_save.cpp             31 host test cases / 1186 checks (no external framework)
tools/save/run_host_tests.py      deterministic configure + build + ctest + direct test run
docs/architecture/save_schema_evidence.md   b08/b20 evidence-mapped schema + gaps (r04/b20)
```

`src/save/CMakeLists.txt` builds two test binaries from the same test source:
`dg_save_tests` (host) and `dg_save_tests_ps4sim` (library + tests compiled
with `DG_PLATFORM_PS4=1`) so the PS4-conditional path selection is executed on
host without the PS4 SDK.

## 1. Envelope / file format

Every settings or save file is a UTF-8 JSON object in a versioned envelope:

```json
{
  "format": "drunken-goddess-save",
  "kind": "settings",
  "version": 1,
  "payload": {
    "audio": { "...": "..." },
    "display": { "...": "..." },
    "input": { "...": "..." },
    "language": { "...": "..." }
  },
  "checksum": "fnv1a64:0123456789abcdef"
}
```

- `format` must be exactly `drunken-goddess-save`.
- `kind` selects the payload schema (`settings` for settings files; any other
  string such as `save` for a gameplay slot). A codec rejects the wrong kind
  with `KindMismatch`.
- `version` is an integer payload schema version `>= 1`. It is **not** the
  envelope layout version.
- `payload` must be a JSON object. It is owned by the codec/validator for its
  `kind` + `version`.
- `checksum` is `fnv1a64:<16 lowercase hex digits>` computed over the
  **canonical compact payload serialization** (sorted keys, no whitespace, no
  trailing newline). Editing payload bytes, pretty-printing differences, or a
  truncated/bit-flipped payload is detected; the checksum is an accidental
  corruption check, **not** an anti-cheat/anti-tamper signature.

Serialization details (`json.cpp`):

- Object keys are sorted (`std::map`), so encoding is deterministic.
- `dump_json(..., pretty=true)` uses fixed 2-space indentation and emits no
  trailing newline. Compact mode has no insignificant whitespace.
- Strict parser rejects trailing data, duplicate keys, leading zeros, raw
  control characters, bad escapes, lone UTF-16 surrogates and nesting deeper
  than 64 levels. `\uXXXX` escapes (including surrogate pairs) are decoded to
  UTF-8; raw UTF-8 bytes pass through unchanged.
- Doubles use shortest round-trip formatting (`%.15g`..`%.17g` verified by
  `strtod`) and always keep a decimal point/exponent (e.g. `1.0`) so re-parsing
  preserves Integer vs Real. Non-finite doubles are rejected/sanitized in
  settings and serialized as `null` by the generic JSON writer.
- Numbers are parsed with `strtoll`/`strtod`; host code must keep the C locale
  (do not call `setlocale(LC_NUMERIC, ...)` with a comma decimal separator).
- All library APIs return `Result<T>` / status structs; they do not throw
  exceptions on I/O, parse, checksum, validation or migration errors.

Limits: default read limit `StoreOptions::max_file_bytes = 4 MiB`; a larger
file is an `IoError` (prevents loading an unbounded file into memory).

## 2. API summary

### 2.1 Errors and JSON (`error.hpp`, `json.hpp`)

- `ErrorCode`: `Ok`, `IoError`, `NotFound`, `ParseError`, `InvalidEnvelope`,
  `ChecksumMismatch`, `KindMismatch`, `UnsupportedVersion`, `MigrationMissing`,
  `MigrationFailed`, `ValidationFailed`.
- `Result<T>` / `Result<void>`: `ok()`, `value()`, `take()`, `error()`.
- `Json`: Null/Bool/Integer/Real/String/Array/Object with type predicates,
  non-throwing accessors with fallbacks, `find`, `set`, `push`.
- `parse_json(string_view)` -> `Result<Json>` (`ParseError` with byte offset).
- `dump_json(const Json&, bool pretty=false, int indent=2)` -> `std::string`.

### 2.2 File I/O (`save_io.hpp`)

- `read_file(path, max_bytes=4MiB)` -> `FileReadResult { code, bytes, detail }`.
  Missing path gives `NotFound`; oversized/unreadable gives `IoError`.
- `atomic_write_file(path, bytes)` -> `Result<void>`. Creates missing parent
  directories, writes `<path>.tmp`, flushes to stable storage, then replaces
  `<path>` atomically. On any failure the temp file is removed and the old
  destination is left untouched.
- `rename_replace(from, to)`, `remove_file(path)`, `path_exists(path)`,
  `join_path(base, child)`.
- Paths are UTF-8 on all platforms. Windows converts UTF-8 to UTF-16 and uses
  `CreateFileW` / `WriteFile` / `FlushFileBuffers` / `MoveFileExW(...,
  MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)`. POSIX uses
  `open`/`write`/`fsync`/`close`/`rename` plus best-effort parent-directory
  `fsync` (guarded by `O_DIRECTORY`), and `mkdir` recursively.
- The library avoids `<filesystem>` so the PS4 toolchain does not need
  `std::filesystem`.

### 2.3 Envelope codec and migrations (`codec.hpp`)

- `Envelope { kind, version, payload }`.
- `encode_envelope` / `decode_envelope`: envelope + checksum validation.
- `SaveCodec(kind, current_version, validator)`:
  - `encode(payload, pretty)` validates payload then writes a current-version
    envelope.
  - `decode(text)` parses envelope, verifies checksum, rejects wrong kind,
    rejects `version > current_version` with `UnsupportedVersion` (file left
    untouched by callers), applies sequential migrations, then runs the
    validator.
  - `register_migration(from_version, fn)`: registers step `N -> N+1`
    (`bool(Json& payload, std::string& error)`), valid for
    `1 <= from_version < current_version`. Missing step ->
    `MigrationMissing`; `false` return -> `MigrationFailed`. Re-registering the
    same `from_version` replaces the hook.
  - `has_migration(n)`, `kind()`, `current_version()`.
- Migrations only run after checksum verification, so corrupted data can never
  be "migrated" into a written file. The caller's payload is never written
  back unless it decodes to a valid current payload.

### 2.4 Generic save store (`store.hpp`)

`SaveStore(SaveCodec codec, std::string primary_path, StoreOptions { enable_backup=true, pretty=true, max_file_bytes=4MiB })`

- `save(payload)`:
  1. validate + encode at current version;
  2. if backup enabled, primary exists and **decodes validly** at the current
     schema, atomically write the previous primary bytes to
     `<primary>.bak` (a corrupt or newer-version primary is never rotated over
     a good backup);
  3. atomically write `<primary>.tmp` -> `<primary>`.
- `load(defaults)` -> `LoadOutcome { payload, status, error, detail, used_defaults }`.
  Never throws and never deletes an unrecognised newer file.
- Derived paths: backup `<primary>.bak`, quarantine `<primary>.corrupt`,
  backup quarantine `<primary>.bak.corrupt`.

Load status matrix (`LoadStatus`):

| Situation | Status | Returned data | Disk side effects |
|---|---|---|---|
| Primary valid | `Loaded` | primary | none |
| Primary missing, backup valid | `RecoveredFromBackup` | backup (migrated if old) | rewrite primary from recovered payload |
| Primary missing, backup missing | `DefaultsFileMissing` | defaults | none |
| Primary corrupt (parse/checksum/envelope/validation/migration), backup valid | `RecoveredFromBackup` | backup | move primary -> `.corrupt`, rewrite primary |
| Primary corrupt, no/bad backup | `DefaultsAfterCorruption` | defaults | move primary -> `.corrupt`; bad backup -> `.bak.corrupt` |
| Primary missing, backup corrupt | `DefaultsAfterCorruption` | defaults | move `.bak` -> `.bak.corrupt` |
| Primary or backup has `version > supported` | `UnsupportedNewerVersion` | defaults | **none** (file untouched; never quarantined) |
| Primary/backup read I/O failure | `IoFailure` | defaults | none |

`detail` is a human-readable trace (quarantine path, primary error, backup
recovery/rewrite result). A corrupted primary/backup is preserved for
post-mortem as `.corrupt` rather than silently deleted.

### 2.5 Settings schema and `SettingsStore` (`settings.hpp`, `settings_store.hpp`)

Current schema version: `kSettingsSchemaVersion = 1`, codec kind `settings`,
created by `make_settings_codec()`. Payload is four category objects under
`audio`, `display`, `input`, `language`. Missing categories/fields take
defaults; unknown fields/categories are ignored (forward compatibility).

| Category | Field | JSON type | Default | Sanitized range / rule |
|---|---|---|---|---|
| `audio` | `master_volume` | number | `1.0` | clamp `[0,1]` |
| `audio` | `bgm_volume` | number | `0.8` | clamp `[0,1]` |
| `audio` | `se_volume` | number | `0.8` | clamp `[0,1]` |
| `audio` | `voice_volume` | number | `0.9` | clamp `[0,1]` |
| `audio` | `muted` | bool | `false` | - |
| `display` | `width` | integer | `1920` | clamp `[640,7680]` |
| `display` | `height` | integer | `1080` | clamp `[360,4320]` |
| `display` | `fullscreen` | bool | `true` | - |
| `display` | `vsync` | bool | `true` | - |
| `display` | `brightness` | number | `1.0` | clamp `[0.5,2.0]` |
| `display` | `ui_scale` | number | `1.0` | clamp `[0.5,2.0]` |
| `input` | `mouse_sensitivity` | number | `1.0` | clamp `[0.1,5.0]` |
| `input` | `gamepad_sensitivity` | number | `1.0` | clamp `[0.1,5.0]` |
| `input` | `invert_y` | bool | `false` | - |
| `input` | `vibration` | bool | `true` | - |
| `input` | `layout` | string | `"default"` | printable, 1..64 chars else `"default"` |
| `input` | `remaps` | object<string,string> | `{}` | keys/values printable 1..128 chars, max 256 entries; invalid entries dropped |
| `language` | `language` | string | `"en"` | lowercased; `[a-z][a-z0-9-]*`, no `--`, 2..16 chars, not ending `-`; else `"en"` |
| `language` | `subtitles` | bool | `true` | - |
| `language` | `text_speed` | number | `1.0` | clamp `[0.5,2.0]` |

These names/defaults are **provisional clean-room choices** pending original
game evidence; only the envelope, atomic write, recovery and migration
mechanics are intended to be stable.

API:

- `default_settings()`, `operator==` on all structs.
- `sanitize_settings(Settings&)`: clamps ranges, replaces non-finite values,
  normalizes language, removes invalid layout/remap entries. Never fails.
- `validate_settings_payload(const Json&, std::string& error)`: shape/type
  check used by the codec validator; wrong types fail with `ValidationFailed`.
- `settings_to_json(Settings)` (sanitizes first), `settings_from_json(Json)`
  (strict types, defaults for missing, ignores unknown, sanitizes ranges).
- `SettingsStore(path, StoreOptions)`:
  - `load()` -> `SettingsLoadOutcome { settings, status, error, detail, used_defaults }`
  - `save(Settings)` -> sanitizes + writes atomically via `SaveStore`.
  - `store()`, `path()` accessors for paths/status detail.

### 2.6 DGRS envelope and `DgrsStore` (`dgrs.hpp`)

r04 adds the b08-proposed clean-room binary envelope framing a UTF-8 JSON
payload object (kind `"settings"`, `"profile"`, `"challenge"`, `"system"`,
`"achievements"`):

| Offset | Size | Field |
|---:|---:|---|
| 0 | 4 | magic `"DGRS"` |
| 4 | 2 | `envelope_version` u16 LE = 1 |
| 6 | 2 | `payload_encoding` u16 LE = 1 (JSON UTF-8) |
| 8 | 4 | `payload_length` u32 LE (max 64 MiB) |
| 12 | 4 | `payload_crc32` u32 LE (CRC-32/ISO-HDLC of payload bytes) |
| 16 | 32 | `payload_sha256` (SHA-256 of payload bytes) |
| 48 | N | payload bytes |

- `encode_dgrs(Json, pretty)`, `decode_dgrs(bytes)` validate magic, envelope
  version (0 -> `InvalidEnvelope`, >1 -> `UnsupportedVersion`), encoding,
  length cap, exact length (`ParseError`), CRC32 and SHA-256
  (`ChecksumMismatch`), JSON parse and JSON-object payload.
- `DgrsCodec(name, current_version, validator)` mirrors `SaveCodec` over the
  JSON payload's top-level integer `schemaVersion`: `encode` injects
  `schemaVersion` when absent and rejects a mismatching value; `decode`
  verifies the envelope/hash, rejects `schemaVersion > current_version` with
  `UnsupportedVersion`, applies registered sequential `N -> N+1` migrations
  (setting `schemaVersion` after each step), then runs the validator.
- `DgrsStore(codec, primary_path, StoreOptions)` implements the same load/save
  status matrix as `SaveStore` in section 2.4, including `<path>.bak`
  rotation, `.corrupt` / `.bak.corrupt` quarantine, primary rewrite after
  backup recovery, defaults for missing files, disabled-backup mode, and
  byte-identical preservation on `UnsupportedNewerVersion`.
- Newer `DgrsCodec` / `DgrsStore` payload schema versions, envelope version 0
  and oversize lengths are rejected defensively; crc32/sha256 test vectors
  (empty, `"123456789"`, `"abc"`) are checked in `test_save.cpp`.

### 2.7 `GameUserSettings` v2 and legacy migration (`game_user_settings.hpp`)

- `GameUserSettings` carries the 21 b08 confirmed-name `BCS_GameUserSettings`
  fields plus 3 inferred display indices and selected engine
  `UGameUserSettings` base/benchmark fields and a 15-culture language mirror.
  JSON keys are camelCase matching the b08 field names (e.g.
  `textSpeedType`, `soundVolumeMaster`, `bUseVSync`).
- `make_game_user_settings_codec()` returns kind `"settings"`, current schema
  version `kGameUserSettingsSchemaVersion = 2`, with validator
  `validate_game_user_settings_payload` and migration 1 -> 2
  (`migrate_legacy_settings_payload`). The d09 generic `Settings` /
  `kSettingsSchemaVersion = 1` codec in `settings.hpp` is unchanged.
- `game_user_settings_from_legacy_v1(const Settings&)` deterministically maps
  d09 v1 fields: volumes `[0,1]` -> rounded percent 0..100; `text_speed` ->
  `TextSpeedType` (`<0.75 Slow`, `<=1.25 Normal`, `<=1.75 Fast`, else
  `Maximum`, guessed) and `dialogueTextSpeedScale`; sensitivities, invert,
  resolution, fullscreen (0/2 guessed), vsync; culture lower tag ->
  canonical 15-name culture (`pt-br -> pt-BR`); unmapped legacy fields
  (`muted`, `brightness`, `ui_scale`, `vibration`, `layout`, `remaps`,
  `subtitles`) dropped.
- `GameUserSettingsStore(path, StoreOptions)`:
  - `load()` returns `GameUserSettingsLoadOutcome { settings, status, error,
    detail, used_defaults }`.
  - If the primary is a legacy d09 FNV JSON envelope (kind `"settings"`,
    version 1 or 2), it migrates in memory, writes the original bytes to
    `<path>.bak` when backups are enabled, rewrites the primary as DGRS v2,
    and reports `Loaded` with a `migrated ...` detail. Legacy version > 2
    returns `UnsupportedNewerVersion` with the file untouched. Invalid legacy
    payloads fall through to normal DGRS corruption handling.
  - DGRS-framed schemaVersion 1 payloads migrate via the codec hook in memory.
  - Missing files -> `DefaultsFileMissing` with `default_game_user_settings()`;
    corrupt primary -> backup recovery/quarantine as in section 2.4.
- `sanitize_game_user_settings` clamps volumes 0..100, FOV [60,120], move
  speed [10,200], sensitivities [0.1,5.0], text speed scale [0.5,2.0], key
  mapping arrays (max 256 entries, 64-char printable fields), etc. These range
  and default values are guesses where b08 evidence is unresolved; see
  `save_schema_evidence.md` section 2.

### 2.8 Gameplay payloads and typed stores (`gameplay.hpp`)

`ProfileSave` is at schema version 2 (task b20); `ChallengeSave`, `SystemSave`
and `AchievementsSave` remain at schema version 1. Each kind is validated by a
`DgrsCodec` and persisted via a typed store exposing the same `DgrsStore`
policy as above:

| Type / store | Kind / file (`SavePaths`) | b08/b20 evidence mapping |
|---|---|---|
| `ProfileSave` / `ProfileStore` | `"profile"` / `save/profile.sav`, schema v2 | 29 non-challenge b08 `BCS_SaveGame` fields + `SearchState` (14 r04 fields) + `RabbitAssignment` (3) + `SoulAssignment` (2 hypothesized) + 8 b20 `BCS_SaveGame` fields (`GameLevel`, `LevelWinCount`, `SkillItemRanks`, `SeenSkillRanks`, `bHasWonAgainstFam`, `bBarDrinkBonusPending`, `bFamRoomMorningTalkPending`, `bFamInRoom`) confirmed by native usmap reflection |
| `ChallengeSave` / `ChallengeStore` | `"challenge"` / `save/challenge.sav`, schema v1 | 4 challenge-target `BCS_SaveGame` fields + `LastSavedTime` |
| `SystemSave` / `SystemStore` | `"system"` / `save/system.sav`, schema v1 | hypothesized `language` (15 cultures), `NoLanguageSelect`, `bootFlowPlayed`, `LastWindowTitle` |
| `AchievementsSave` / `AchievementsStore` | `"achievements"` / `config/achievements.sav`, schema v1 | `records{id -> unlocked, unlockedAtUtc, pending}`, `stats{id -> value, pendingDelta}` |
| `GameUserSettings` / `GameUserSettingsStore` | `"settings"` / `config/settings.sav`, schema v2 | section 2.7 |

- IDs are canonical string tokens (1..64 printable chars); b20 usmap reflection
  resolved the native container types (`ArrayProperty<IntProperty>` /
  `ArrayProperty<NameProperty>`, `MapProperty<IntProperty,IntProperty>` /
  `MapProperty<NameProperty,IntProperty>`), while JSON integer IDs are accepted
  on read and normalized to decimal strings. Lists dedupe and drop invalid
  entries on sanitize; maps cap at 1024 keys, assignment arrays at 256 items,
  achievements at 256 records / 512 stats, counters 0..1e9.
- Validators reject wrong JSON types, out-of-range numbers/strings, invalid
  culture names and over-cap collections (`ValidationFailed`); `from_json` is
  strict on shape/types and sanitizes/clamps values; `to_json` sanitizes before
  writing, so `save()` never writes an invalid payload.
- **b20 `ProfileSave` v2 fields** (`kProfileSchemaVersion = 2`):
  `game_level` (`gameLevel`, int [0,1e9], default 0), `level_win_count`
  (`levelWinCount`, int [0,1e9], default 0), `skill_item_ranks` /
  `seen_skill_ranks` (`skillItemRanks` / `seenSkillRanks`, object canonical
  decimal int32 ID token -> int [0,1e9], max 1024 keys, default `{}`),
  `has_won_against_fam` (`bHasWonAgainstFam`), `bar_drink_bonus_pending`
  (`bBarDrinkBonusPending`), `fam_room_morning_talk_pending`
  (`bFamRoomMorningTalkPending`), `fam_in_room` (`bFamInRoom`) — all bools
  default false.
- **`ProfileSave` v1 -> v2 migration:** `make_profile_codec()` registers the
  deterministic pure hook `migrate_profile_v1_to_v2` for `1 -> 2`. It parses the
  v1 payload with the 8 new fields optional, fills documented defaults and
  re-emits the v2 shape with all existing r04 fields preserved; an invalid v1
  payload fails with `MigrationFailed` (never silently defaulted). On-disk v1
  `profile.sav` files load through `ProfileStore` as `Loaded` with migrated
  values. `ChallengeSave`, `SystemSave` and `AchievementsSave` have no
  migrations.
- **b20 token resolution:** of the 39 b08 transient/runtime tokens, 17 are
  required (7 direct `BCS_SaveGame` properties + 10 runtime mirrors; 8 tokens
  covered by existing r04 fields `coins`, `playerLevel`, `totalXP`,
  `runAlcoholConsumed`, `clearRoundIndex`, `eachRoundWinCounts`,
  `search.soulAssignments`, `currentSkillItemIDs`; 9 tokens mapped to the 8 new
  v2 fields, with `LevelWinCount` and `CurrentLevelWinCount` sharing
  `levelWinCount`) and 22 are not required (transient/getter state, runtime
  caches, derived values, rule/data-asset config, settings/UI flow flag), 0
  unknown. Full evidence: `analysis/gameplay/b20_token_evidence.json`;
  machine-readable schema addendum: `b20_token_resolution` in
  `analysis/gameplay/save_schema.json`.
- `profile.sav` does not duplicate the 4 challenge-only fields (stored in
  `challenge.sav`).
- All field-by-field evidence rows, evidence offsets and unresolved gaps are in
  [`save_schema_evidence.md`](save_schema_evidence.md); the 39-token table is
  in `docs/gameplay/save_schema.md` section 3.2.

## 3. PS4 path assumptions (explicitly flagged)

`paths.hpp` provides two layouts plus explicit platform helpers
`legacy_save_paths_for(SavePlatform, env_override)` and
`dgrs_save_paths_for(SavePlatform, env_override)` (`SavePlatform::{Host,PS4}`):

- Legacy d09 layout (`default_save_paths()`, unchanged): Host uses
  `$DG_SAVE_DIR` if set and non-empty, else relative `dg-savedata`; PS4 build
  (`__ORBIS__` or `DG_PLATFORM_PS4` defined) uses `$DG_SAVE_DIR` if set, else
  **assumed** root `/data/drunken-goddess-reflux` (`settings.json`,
  `saves/slot_<n>.json`; slot 0-based, negative slot returns empty path).
- b08-reconciled DGRS layout (`default_dgrs_save_paths()`): same
  `$DG_SAVE_DIR` override, otherwise host `dg-savedata` or PS4 root
  `/data/DrunkenGoddessReflux` (updated by task p27 from b08's proposed
  `/data/DGR-PS4` to match `platformDefaultSaveRoot("DrunkenGoddessReflux")`;
  not verified on hardware). Methods: `profile_path()` -> `<root>/save/profile.sav`,
  `challenge_path()` -> `<root>/save/challenge.sav`, `system_path()` ->
  `<root>/save/system.sav`, `game_settings_path()` ->
  `<root>/config/settings.sav`, `achievements_path()` ->
  `<root>/config/achievements.sav`, `benchmark_marker_path()` ->
  `<root>/config/benchmark_in_progress.txt`.
- `Test PathLayoutsAndPs4Selection` checks both explicit platform values and
  the compile-time `#if defined(__ORBIS__) || defined(DG_PLATFORM_PS4)` branch;
  CMake builds the same test source a second time as `dg_save_tests_ps4sim`
  with `DG_PLATFORM_PS4=1`.

**Unconfirmed hypotheses / assumptions to validate on hardware (c12) and wire
in platform layer d02:**

1. That an OpenOrbis/ps4-kit homebrew process can create/write `/data/...`
   directly. If the real writable mount differs (e.g. a title-specific
   directory, `/user/...`, or the PS4 `sceSaveData` API which mounts savedata
   at a path chosen by the platform), d02 should supply the concrete root via
   `SavePaths{root}` or by constructing `SaveStore`/`SettingsStore` with an
   absolute path. No icon/savedata metadata or `sceSaveData` wrapper is
   implemented here.
2. That the PS4 libc provides POSIX `open`/`write`/`fsync`/`close`/`rename`/
   `unlink`/`stat`/`mkdir` with the same semantics as Linux for the atomic
   temp+rename sequence and `fsync`. The POSIX branch is compiled only in
   non-Windows builds and has not yet been compiled with the PS4 toolchain in
   this task.
3. That C++17 `std::variant`, `std::string_view` and transparent `std::map`
   comparators are available in the PS4 toolchain's libc++ (the library
   deliberately avoids `<filesystem>` and exceptions in its API).
4. Device filenames are UTF-8 and case-sensitive handling matches POSIX; each
   save slot is single-writer (no cross-process lock is implemented).

## 4. How to extend the schema

### 4.1 Add a settings field or category

1. Add the field to the struct in `settings.hpp` with a default value and
   update `operator==`.
2. Add it to `validate_settings_payload` (type check), `settings_to_json`
   (writer), `settings_from_json` (strict read + default for missing) and
   `sanitize_settings` (range/format rules) in `settings.cpp`.
3. Bump `kSettingsSchemaVersion` and register a migration for the previous
   version in `make_settings_codec()` (or a factory that registers migrations)
   so existing files are upgraded in memory during `decode`:

```cpp
SaveCodec make_settings_codec() {
    SaveCodec codec("settings", 2, &validate_settings_payload);
    codec.register_migration(1, [](Json& payload, std::string& error) {
        // v1 -> v2: e.g. move/rename fields, never fail on valid v1 data.
        if (!payload.is_object()) { error = "v1 payload not object"; return false; }
        return true;
    });
    return codec;
}
```

4. Add round-trip/migration/corruption tests in `src/save/tests/test_save.cpp`
   (use `CodecMigrationsAndErrors` and `OnDiskMigrationSettingsFile` as
   patterns). Old files remain readable; new files are written at the new
   version; newer-version files are left untouched with `UnsupportedVersion`.

### 4.2 Gameplay save slots (generic schema today)

Until b08 confirms the real gameplay fields, use a `SaveCodec` with kind
`"save"` and a version/validator, plus `SaveStore` per slot; the payload is an
arbitrary JSON object owned by that codec:

```cpp
SaveCodec codec("save", 1, [](const Json& payload, std::string& error) {
    const Json* chapter = payload.find("chapter");
    if (chapter && !chapter->is_integer()) { error = "chapter must be an integer"; return false; }
    return true;
});
SavePaths paths = default_save_paths();
SaveStore slot0(codec, paths.slot_path(0));
LoadOutcome out = slot0.load(Json::object());   // defaults when no file yet
if (out.status == LoadStatus::Loaded) { /* use out.payload */ }
slot0.save(out.payload);                        // validated + atomic + backup
```

When gameplay fields are confirmed: define a typed struct + validator,
register migrations from the provisional versions, bump the codec version, and
keep all writes through `SaveStore::save`. `GenericGameSavePayload` and
`OnDiskMigrationSettingsFile` tests demonstrate the generic path and an on-disk
migration.

## 5. Build, test and integration

Standalone host build (no dependency on d01/d02; can be merged later):

```powershell
python tools\save\run_host_tests.py --clean
# or manual:
cmake -S src/save -B build/save-host -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/save-host
ctest --test-dir build/save-host --output-on-failure
.\build\save-host\dg_save_tests.exe
```

For the project CMake skeleton (d01), add:

```cmake
add_subdirectory(src/save)
target_link_libraries(<your_target> PRIVATE dg_save)
```

`src/save/CMakeLists.txt` builds `dg_save` as a static library and defaults
`DG_SAVE_BUILD_TESTS` to `ON` only when it is the top-level project, so
`add_subdirectory` does not force tests into the main build (override with
`-DDG_SAVE_BUILD_TESTS=ON` if wanted).

Current host verification (2026-12-29, Windows, b20): GCC 14.2.0 (MinGW)
Debug build via `python tools\save\run_host_tests.py --clean`; CTest runs 2/2
binaries (`dg_save_tests` and `dg_save_tests_ps4sim`), each passing 31/31 test
cases / 1186 checks (the original 19 d09 cases / 514 checks and 11 r04 cases
remain and pass; b20 adds `ProfileSaveV1Migration` and extends
`ProfileSaveRoundTripAndValidation` for the 8 v2 fields — 1 new case / 80 new
checks vs r04's 30 cases / 1106 checks). b20 coverage includes profile v2
round-trip/validation/clamping, v1 payload decode, on-disk `ProfileStore`
migration and invalid-v1 `MigrationFailed`. Earlier r04 verification also
covered DGRS vectors/truncation/corruption, codec migrations/versioning, store
recovery/backup/newer-version preservation, settings v2
validation/sanitize/migration/legacy import, gameplay
round-trips/validation/caps, and host/PS4 path selection. r04/b20 have not been
rebuilt with Clang/C++20. Linux/POSIX compile and PS4 hardware execution remain
unverified here.

## 6. Follow-ups / open items

- **b08 (r04/b20 status)**: field names/evidence are mapped in
  [`save_schema_evidence.md`](save_schema_evidence.md) and gameplay/settings
  schemas exist. b20 decoded native usmap reflection (property names/types) for
  `BCS_SaveGame` (46 own UPROPERTYs), `BCS_SearchSaveState` (12), nested
  assignment structs and related owner classes, and resolved all 39 b08
  transient/runtime tokens (17 required, 22 not required, 0 unknown). Still
  unresolved: native UPROPERTY offsets/runtime defaults/function bodies,
  numeric enum values, `BCS_SystemSaveGame`/`SystemData` layout,
  language/boot-flow storage location, `MySaveModule` behavior,
  `AchievementPending_EOS.sav` format, and exact settings numeric
  ranges/defaults (FOV, move speed, sensitivity, quality index, benchmark
  results). Legacy d09 `Settings` v1 remains the old generic schema; new
  runtime code should use `GameUserSettingsStore` and typed gameplay stores
  (`ProfileStore` writes schema v2 and migrates v1 files).
- **b20 schema follow-ups (out of scope for b20):** decide whether to align r04
  `SearchState` with reflected native fields (`LockDrink`/`bResetGlassLocation`
  are not reflected; soul assignment native `SpotName` vs r04 `spotID`; rabbit
  `bFound` vs r04 `bFaceDown`), whether to store `RunAlcoholConsumed` /
  `PlayerAlcohol` / `FamAlcohol` as integers, and whether to add the 5
  out-of-scope `BCS_SaveGame` properties (`AlcoholMax`,
  `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount`, `Difficulty`)
  in a future profile/challenge schema bump + migration. Evidence:
  `analysis/gameplay/b20_token_evidence.json`.
- **b07/d07**: `GameUserSettings.keyMappings`/`keySwaps` use hypothesized
  `fromKey/keyA/keyB` strings; replace with confirmed action names and
  binding representation once b07/d07 lands (keyboard mappings are reserved/
  ignored on controller-only PS4).
- **b13/a12/d10**: 15 culture names from `DefaultGame.ini:533-547` are
  implemented; text-speed enum numeric values and the legacy scale-to-type
  thresholds remain guesses.
- **d02**: wire platform data root/chosen PS4 mount into `SavePaths`; confirm
  POSIX branch and `__ORBIS__` macro with the OpenOrbis toolchain.
- **c12**: on-device test of atomic rename + `fsync`, power-loss behavior,
  writable path permissions and backup/quarantine recovery on PS4 hardware.
- Not implemented deliberately in `dg_save`: encryption/anti-tamper,
  compression, cloud sync, and locking (r28's `PersistenceService` adds
  advisory `<primary>.lock` files above this library; see
  [`persistence_service.md`](persistence_service.md)), plus UI-level settings
  application (audio backend d06 / renderer d04 / input d07 consume these
  structs).
