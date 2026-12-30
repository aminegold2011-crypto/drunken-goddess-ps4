# Runtime persistence service and BootFlow save adapter (r28)

Status: implemented and host-tested (task **r28**). Source root:
`src/persistence/` (C++17, static library `dg_persistence`, alias
`dg::persistence`, CMake target `dg_persistence`, namespace
`dg::persistence`). This module sits on top of the r04 `dg_save` DGRS
codecs/stores, d02 `dg_platform` paths, and g06 `dg_boot_sequence`; `dg_save`
remains standalone and dependency-free (no platform/boot link).

```text
src/persistence/
  CMakeLists.txt
  include/dg/persistence/
    paths.hpp          PersistencePaths, per-platform root resolution
    language.hpp       LanguageDefaults, ownership/sync policy (b18 seam)
    slot.hpp           SaveSlot schema, sanitization, codec, slot listing
    service.hpp        PersistenceService, load results, options, bootstrap
    boot_adapter.hpp   PersistenceBootSaveStore, BootConfig language seam
  src/
    paths.cpp  language.cpp  slot.cpp  service.cpp  boot_adapter.cpp
tests/persistence/test_persistence.cpp   25 host tests (dg_persistence_tests)
```

Related docs: r04 envelope/checksum/store mechanics in
[`persistence.md`](persistence.md); b08 evidence in
[`save_schema_evidence.md`](save_schema_evidence.md); boot state machine in
[`../gameplay/boot_state_machine.md`](../gameplay/boot_state_machine.md).

## 1. Per-platform paths and file layout

`PersistentPaths` (see `paths.hpp`) holds three normalized UTF-8 strings:
`root` (application save/data root), `cache_root` (regenerable cache, unused by
the service), and `legacy_root` (optional legacy d09 migration source).

`resolve_persistence_paths(PersistencePathOptions)` delegates to
`dg::platform::resolveAppPaths` (`src/platform/paths*.cpp`), so precedence is:

1. explicit `root_override` / `cache_override` (highest; CLI `--save-dir`,
   tests, packaging)
2. `$DG_SAVE_DIR` / `$DG_CACHE_DIR` environment overrides
3. portable mode (`options.portable` or `$DG_PORTABLE=1`):
   `<exeDir>/save` and `<exeDir>/cache`
4. OS per-user defaults: Windows `%LOCALAPPDATA%/<app>/save|cache`, Linux
   `$XDG_DATA_HOME/<app>/save|cache` or `~/.local/share/<app>/save|cache`,
   PS4 `/data/<app>` and `/temp0/<app>/cache` (p27: no extra `save` level;
   persistence adds `save/...` and `config/...`; not verified on hardware here)

`app_name` defaults to `"DrunkenGoddessReflux"`; `executable_dir_override`
allows deterministic portable tests. `legacy_root` defaults to
`default_legacy_save_root()` (PS4 build: `/data/drunken-goddess-reflux` — a
proposed migration source, unverified; host build: `""`). The helpers only
compute paths; no directory is created until a write (or `ensure_directories()`
/ `bootstrap()`) runs.

Layout under `root` (matches r04 `dgrs_save_paths_for()` for the shared files):

```text
<root>/save/profile.sav                    ProfileSave        DGRS kind "profile"   schema v1
<root>/save/challenge.sav                  ChallengeSave      DGRS kind "challenge" schema v1
<root>/save/system.sav                     SystemSave         DGRS kind "system"    schema v1
<root>/save/slots/slot_<0..15>.sav         SaveSlot           DGRS kind "slot"      schema v1
<root>/config/settings.sav                 GameUserSettings   DGRS kind "settings"  schema v2
<root>/config/achievements.sav             AchievementsSave   DGRS kind "achievements" schema v1
<root>/config/benchmark_in_progress.txt    r04 marker path only (unused)
```

Every store may also have sibling artifacts created by `DgrsStore` /
`GameUserSettingsStore` / the service:

| Suffix | Meaning |
|---|---|
| `.bak` | previous valid primary bytes rotated by `DgrsStore::save` (or raw legacy bytes imported from `settings.json` / legacy envelope at primary) |
| `.corrupt` | quarantined invalid primary bytes (never deleted) |
| `.bak.corrupt` | quarantined invalid backup bytes |
| `.tmp` | transient atomic-write temp file (removed on success/failure) |
| `.lock` | transient exclusive write-logic lock file (`<primary>.lock`) |

Legacy migration inputs (read-only; the service never writes these paths):

```text
<root>/settings.json                 active-root legacy d09 FNV envelope (checked first)
<legacy_root>/settings.json          explicit/compiled legacy root (checked second; skipped if "")
<root or legacy_root>/saves/slot_<n>.json   legacy untyped slots (path exposed only; not migrated)
```

`PersistencePaths::slot_path(n)` returns `""` outside `0..15` (16 slots,
`kMaxSaveSlots = 16`). `legacy_root_settings_path()` returns `""` when no
legacy root is configured; `legacy_slot_path(negative)` returns `""`.

## 2. Service API (`service.hpp`)

`PersistenceService(PersistencePaths, PersistenceOptions = {})` or
`PersistenceService::for_platform(PersistencePathOptions = {}, PersistenceOptions = {})`.

`PersistenceOptions`:

| Field | Default | Meaning |
|---|---|---|
| `store` | `StoreOptions{}` (`enable_backup=true`, `pretty=true`, `max_file_bytes=4 MiB`) | passed to every DGRS store |
| `languages` | `default_language_defaults()` (15 cultures, default `"en"`) | b18 seam; validated by language-aware entry points |
| `enable_write_lock` | `true` | `false` disables lock files (single-writer callers only; atomic writes still apply) |
| `lock_retries` | `100` | max retries after the first lock attempt (total attempts = retries + 1) |
| `lock_retry_delay_ms` | `5` | sleep between lock attempts (minimum 1 ms) |
| `lock_stale_ms` | `30000` | lock file older than this (mtime age) is reclaimed; `<= 0` disables stale reclaim |

Typed load results (`ServiceLoadResult<T>`, aliases `SystemLoadResult`,
`ProfileLoadResult`, `ChallengeLoadResult`, `SettingsLoadResult`,
`AchievementsLoadResult`, `SlotLoadResult`) carry `value`, `status`
(`dg::save::LoadStatus`), `error` (`dg::save::ErrorCode`), `detail`,
`used_defaults`, `migrated_legacy` (settings/slots), and
`usable()` (`!used_defaults && (Loaded || RecoveredFromBackup)`).

Global stores:

- `load_system/save_system`, `load_profile/save_profile`,
  `load_challenge/save_challenge`, `load_settings/save_settings`,
  `load_achievements/save_achievements`.
- Saves sanitize/normalize before encoding:
  `SystemSave`, `ProfileSave`, `ChallengeSave`, `AchievementsSave` sanitizers
  from r04; `save_settings` first normalizes `GameUserSettings.language`
  against `options.languages` (unsupported -> resolved default culture), then
  calls `GameUserSettingsStore::save`.
- Every `save_*` refuses to overwrite a newer-schema DGRS primary
  (`UnsupportedVersion`, detail `refusing to overwrite newer-schema save
  (...)`); `save_settings` additionally refuses a newer legacy FNV envelope at
  `config/settings.sav` (version > 2). A newer file is never rotated to `.bak`
  or quarantined.
- Load/save use the r04 status matrix (see `persistence.md` section 2.4):
  `Loaded`, `RecoveredFromBackup` (rewrites primary), `DefaultsFileMissing`,
  `DefaultsAfterCorruption` (quarantines to `.corrupt`/`.bak.corrupt`, returns
  defaults), `UnsupportedNewerVersion` (byte-identical, untouched),
  `IoFailure`.

Serialized read-modify-write helpers: `update_system`, `update_profile`,
`update_challenge`, `update_settings`, `update_achievements` take a
`std::function<bool(T&)>` mutator and run lock -> load -> mutate -> save:

- empty mutator -> `ValidationFailed` (`"<what> update mutator is empty"`),
  before any I/O or directory creation;
- missing file (`DefaultsFileMissing`) starts from defaults and creates it on
  commit; a `false`-returning mutator on a missing file does not create it;
- corrupt/unreadable/newer-schema files (`!usable() && status !=
  DefaultsFileMissing`) are refused with the load's error before the mutator
  runs, so quarantine evidence is never silently replaced with defaults;
- mutator returns `false` -> `ValidationFailed` (`"<what> update mutator
  rejected the change"`), no write.

Other methods: `ensure_directories()` (creates `<root>/save/slots` and
`<root>/config`), `has_game_save()` (true iff `save/profile.sav` or `.bak`
exists or any slot primary/`.bak` exists), `load_all()` (consistent snapshot of
all five stores + slot list + `has_game_save` under the sorted set of locks;
on lock failure all five loads report `IoFailure` with the lock error, slots
are still listed read-only and `has_game_save` is computed), and the composite
operations in sections 6-8.

## 3. Save slots (`slot.hpp`)

`SaveSlot` is a self-contained clean-room save-game payload stored as DGRS
kind `"slot"`, `kSlotSchemaVersion = 1`, `kMaxSlotLabelLength = 128`,
`kMaxPlayTimeSeconds = 1000000000`:

```json
{
  "schemaVersion": 1,
  "slot": 0,
  "savedAt": "2026-12-29T10:11:12Z",
  "label": "Slot label",
  "playTimeSeconds": 0,
  "profile": { "...": "ProfileSave fields (r04)" },
  "challenge": { "...": "ChallengeSave fields (r04)" }
}
```

- `sanitize_save_slot` clamps `slot` to `0..15` and `play_time_seconds` to
  `0..1e9`, strips control characters and truncates `saved_at` to 64 bytes and
  `label` to 128 bytes (whitespace is not trimmed), and sanitizes embedded
  profile/challenge saves. `default_save_slot(slot)` builds an empty slot.
- `make_save_slot_codec()` validates payload schema/types plus embedded
  profile/challenge; unknown keys are ignored, optional text/sections default.
- The service binds the codec to the expected file index: a payload whose
  `slot` does not match the file index (or default 0 for an absent field) is
  rejected as corrupt. Copying `slot_0.sav` over `slot_2.sav` is therefore
  rejected, quarantined, and backup recovery is attempted.
- `summarize_save_slot` derives `SaveSlotSummary` (`slot`, `saved_at`,
  `label`, `play_time_seconds`, `clear_round_index`, `player_level`,
  `coins`). `SlotState` is `Empty`, `Valid`, `Corrupt`,
  `UnsupportedVersion`, or `IoError`.

Service slot API:

| Call | Behavior |
|---|---|
| `load_slot(slot)` | locked, recovery-aware load (may quarantine / recover backup). Out-of-range returns `IoFailure` + `ValidationFailed` (`slot N is out of range 0..15`) and `default_save_slot(0)`. |
| `create_slot(slot)` / `create_slot(slot, initial)` | locked; fails `AlreadyExists` if primary OR `.bak` exists; overrides `initial.slot = slot`, sanitizes, writes DGRS primary (no `.bak` on create), returns the stored value. Out-of-range -> `ValidationFailed`. |
| `save_slot(value)` | locked; updates an existing slot (`NotFound` if neither primary nor `.bak` exists); sanitizes; refuses newer DGRS primary; `DgrsStore` rotates the valid previous primary to `.bak`. Out-of-range -> `ValidationFailed`. |
| `update_slot(slot, mutator)` | locked read-modify-write of an existing slot. Missing -> `NotFound` (`slot N does not exist`); non-usable -> load error (`cannot update slot N: ...`, mutator not called); empty mutator -> `ValidationFailed` (`slot update mutator is empty`); `false` -> `ValidationFailed` (`slot update mutator rejected the change`); forces `value.slot = slot` after the mutator, sanitizes, then saves. |
| `delete_slot(slot)` | locked; removes primary, `.bak`, `.corrupt`, `.bak.corrupt`, `.tmp`; `NotFound` if none existed. Works on newer-schema slots too. Out-of-range -> `ValidationFailed`. |
| `list_slots()` | read-only scan of all 16 slots; never quarantines or writes. Uses primary, or `.bak` when primary is missing (detail `primary missing; backup present`, state `Valid` if it decodes). Reports `Empty`, `Valid`, `Corrupt` (including bad schema/slot-index mismatch), `UnsupportedVersion`, or `IoError`. |

## 4. Corruption, backup recovery, and error handling

All store I/O reuses r04's atomic write sequence (`<primary>.tmp` -> fsync ->
replace) and DGRS CRC32 + SHA-256 verification. Service-level additions:

- `ErrorCode` in `dg/save/error.hpp` gained `AlreadyExists`, `Busy`, and
  `Conflict` (the last is reserved for future write conflicts and currently
  unused by the service).
- Load status mapping is unchanged from `persistence.md` section 2.4.
  Corruption of a primary with a valid backup returns `RecoveredFromBackup`,
  moves the corrupt primary to `.corrupt`, and rewrites the primary from the
  recovered payload. Corrupt primary and backup both return
  `DefaultsAfterCorruption` with both quarantined and primary/backup removed.
- Newer envelope/schema versions return `UnsupportedNewerVersion` and leave
  every file byte-identical (no `.corrupt`, no `.bak` rotation); subsequent
  saves refuse with `UnsupportedVersion`.
- Service loads skip locking (and never create directories/files) when
  neither primary nor `.bak` (settings also: legacy candidates) exists. When a
  store file exists and its lock cannot be acquired, the load returns
  `failure_load_result`: defaults + `IoFailure` + the lock code/detail. For
  `load_settings` the default model's language is `resolve_default_language
  (options.languages)`.
- `failure_load_result` normalizes `ErrorCode::Ok` to `IoFailure` so blocked
  loads (`UnsupportedNewerVersion` / `IoFailure`) always report a concrete
  error.

## 5. Legacy d09 settings migration

Two paths migrate legacy d09 `Settings` v1 data to `GameUserSettings` v2:

1. **Legacy file in a migration location** (primary `config/settings.sav`
   missing). Candidates are checked in order: `<root>/settings.json`, then
   `<legacy_root>/settings.json` when configured. For each candidate that
   exists:
   - `decode_envelope` (FNV-1a64 checksum, `format ==
     "drunken-goddess-save"`); invalid -> `DefaultsAfterCorruption`, source
     left untouched, next candidate tried.
   - kind must be `"settings"` (else `DefaultsAfterCorruption` +
     `KindMismatch`, `expected 'settings'`); version > 2 ->
     `UnsupportedNewerVersion` + `UnsupportedVersion` (`newer than supported`).
   - the payload is framed as DGRS with `schemaVersion = env.version`, decoded
     by `make_game_user_settings_codec()` (runs the registered v1 -> v2
     migration), parsed via `game_user_settings_from_json`, and re-encoded as
     DGRS schema v2 (`options.store.pretty`).
   - when `store.enable_backup`, the raw legacy bytes are written to
     `config/settings.sav.bak`; then the DGRS primary is written atomically.
     The legacy source is never modified or deleted.
   - success returns the parsed value directly: `status = Loaded`,
     `migrated_legacy = true`, detail `migrated legacy d09 settings from
     <candidate> (v<v> -> DGRS schema v2) to <primary>; source left
     untouched`. A second load reads the DGRS primary with `migrated_legacy =
     false`.
   - If every present candidate fails, the first failure is reported (defaults
     + its status/error) and no primary is created. If no candidate exists ->
     `DefaultsFileMissing` (language = resolved default culture).
2. **Legacy FNV envelope already at `config/settings.sav`**.
   `GameUserSettingsStore::load` detects the legacy FNV JSON envelope:
   - v1/v2 kind `"settings"` migrates in memory, rotates raw legacy bytes to
     `.bak`, rewrites the primary as DGRS v2, and reports `Loaded` detail
     `migrated legacy d09 settings envelope v1 to DGRS schema v2; legacy file
     rotated to .bak`. The service flags `migrated_legacy = true` (detected
     before the store load by non-DGRS magic).
   - version > 2 -> `UnsupportedNewerVersion` (`legacy settings envelope
     version N is newer than supported version 2 (file left untouched)`).
     `save_settings` separately refuses (`refusing to overwrite newer legacy
     settings envelope (version N > 2): <path>`); `sync_language`,
     `set_language`, `save_boot_state`, and `bootstrap` fail with
     `UnsupportedVersion` / `settings load failed: ...` and leave the bytes
     untouched.
   - garbage at primary falls through to normal DGRS corruption handling:
     primary quarantined to `.corrupt`, `DefaultsAfterCorruption`, no
     migration flag.
- Legacy untyped slots (`saves/slot_<n>.json`) are not imported; only the
  path helper exists until original slot fields are evidenced.

## 6. Language ownership and the b18 seam (`language.hpp`)

Ownership model:

- **`SystemSave.language` is authoritative** for the boot language.
  `no_language_select` is its inverse (`language.empty()`). An empty language
  means "not chosen yet" and keeps the first-run picker visible.
- **`GameUserSettings.language` is a mirror.** When `SystemSave` has a saved
  canonical language, that language wins and the settings mirror is rewritten
  to match. `SystemSave` is never seeded from `GameUserSettings.language`
  (even a default `"en"` mirror must not suppress the picker).
- Unsupported/invalid system language is cleared (`language = ""`,
  `no_language_select = true`, `system_language_invalid = true`); saved
  system language always overwrites the mirror. Unsupported settings language
  resets to the resolved default culture (`settings_language_invalid = true`).
  `active_language = saved canonical system language`, else
  `resolve_default_language(defaults, settings.language)`.
- `sync_language_models(system, settings, defaults)` is pure and idempotent:
  returns `LanguageSyncReport {system_changed, settings_changed,
  system_language_invalid, settings_language_invalid, has_saved_language,
  active_language}`. A second call reports no changes.

`LanguageDefaults { supported, default_culture = "en" }` is the b18 seam.
`validate_language_defaults` requires `supported` (when non-empty) to contain
unique entries (case-insensitive) drawn from the 15 persisted culture names
accepted by `dg_save` (`canonical_culture_name`); an empty `supported` list
means the built-in 15-culture table. `default_culture` must be non-empty and
resolve within the table. Adding a brand-new culture requires extending
`dg_save` and `BootConfig` first. `canonical_language` returns the persisted
canonical spelling or `""`; `resolve_default_language(defaults, preferred)`
falls back preferred -> configured default -> first supported -> `"en"`.

b18 (boot open questions u1-u7) was still in progress when r28 landed
(`origin/claims/b18` only); `language_defaults_from_boot_config(const
BootConfig&)` is the concrete seam: it copies recognized cultures from
`BootConfig.languages` (skipping unknown codes and case-insensitive
duplicates) and picks `default_language` when present, else chooses `"en"` if
supported, else the first listed culture; if no code is recognized it returns
the built-in 15-culture table. Callers pass the result into
`PersistenceOptions::languages`.

Service-level language operations:

- `load_settings`: on defaults (`used_defaults`), `value.language =
  resolve_default_language(options.languages)` so a configured fallback
  applies to a missing settings file (e.g. `"fr"` -> `"fr"`).
- `set_language(culture)`: validates `options.languages` first
  (`ValidationFailed`, detail `invalid language defaults: ...`), canonicalizes
  `culture` (unsupported -> `ValidationFailed`, `unsupported language culture
  '<culture>'`), locks settings + system (sorted), refuses blocked loads
  (`settings load failed: ...` / `system load failed: ...`), sets
  `SystemSave.language = canonical`, `no_language_select = false`, syncs
  models, then saves system and settings. If the settings save fails, returns
  the error with detail `system language saved; settings mirror save failed:
  ...`.
- `sync_language(persist = true)`: validates defaults, locks settings + system
  (unless neither store is present), refuses blocked system/settings loads ->
  `ok=false` with `system load failed: ...` / `settings load failed: ...`;
  computes `report` via `sync_language_models`. Writable only when
  `system_changed && system.usable()` (never creates `system.sav`, never
  writes corrupt defaults) and `settings_changed && (settings.usable() ||
  DefaultsFileMissing)` (creates missing `settings.sav` only to mirror a
  saved system language). Non-writable changes are noted in `detail`
  (`system language change not persisted: ...` / `settings mirror change not
  persisted: ...`). `persist=false` writes nothing (`dry run
  (persist=false): changes not written`). Persisting writes system then
  settings only when changed; details: `system save written`,
  `settings mirror written` (also when both were written), or `language state
  already consistent`.
- `save_boot_state(BootSystemUpdate {has_played_boot_flow, has_saved_language,
  language_code})`: validates defaults; when `has_saved_language` is true
  canonicalizes the code (unsupported -> `ValidationFailed`, detail
  `unsupported language code '<code>'`), else stores an empty language.
  Locks settings + system; refuses `UnsupportedNewerVersion` (`refusing to
  overwrite newer system save: ...`) and `IoFailure` (`system load failed:
  ...`); preserves `lastWindowTitle`; sets `boot_flow_played`, `language`,
  `no_language_select = language.empty()`. Writes `system.sav` first; detail
  `system save written`. Then, when the language is non-empty, best-effort
  mirrors into settings: loads settings; if writable
  (`usable()` or `DefaultsFileMissing`) and `settings.language != language`,
  saves it (`settings_mirror_updated = true`); corrupt/unreadable settings are
  quarantined by the load and reported as `system save written; settings
  mirror skipped: <detail>` without failing the system save; a mirror save
  error yields `system save written; settings mirror save failed: <error>`.
  Note: confirming `"en"` on a fresh root does not create `settings.sav`
  because the missing-settings default model is already `"en"`; confirming
  any other culture writes the mirror.

## 7. Write locks and concurrency

Every mutating operation (and every load that might quarantine or rewrite a
file) runs under an exclusive per-primary lock file `<primary>.lock`:

- Created atomically with `CreateFileW(..., CREATE_NEW, shareMode=0)` on
  Windows or `open(O_CREAT|O_EXCL|O_WRONLY, 0600)` on POSIX; parent directory
  is created if needed. On Windows, `ERROR_FILE_EXISTS` (80),
  `ERROR_ALREADY_EXISTS` (183), `ERROR_ACCESS_DENIED` (5), and
  `ERROR_SHARING_VIOLATION` (32) are all treated as contention/retry (the
  latter two occur while the holder is opening/closing/deleting the lock
  file).
- Wait loop: up to `lock_retries + 1` attempts with `lock_retry_delay_ms`
  sleep (`dg::platform::sleepForMs`). Timeout -> `ErrorCode::Busy`, detail
  `timed out after N retries waiting for write lock is held: <lock path>`.
  Other creation errors -> `IoError` with the platform error detail.
- Stale reclaim: if the lock file's mtime age exceeds `lock_stale_ms`
  (> 0), the lock is removed and creation retried once immediately; `<= 0`
  disables reclaim.
- Multi-file operations (`load_all`, `sync_language`, `set_language`,
  `save_boot_state`, `bootstrap`) acquire the sorted unique set of lock paths
  and release in reverse order (RAII `LockHandle` closes the handle and
  deletes the lock file), preventing deadlock and partial-lock leaks.
- Loads for a completely absent store skip locking so a fresh root is never
  created/modified by reads (`store_present` = primary or `.bak`; settings
  also legacy candidates).
- `enable_write_lock=false` bypasses lock files for deterministic
  single-writer callers/tests; atomic tmp+rename writes still apply. Locks
  serialize threads and cooperative processes but are advisory: they do not
  stop an external program from writing the files directly, and stale-lock
  reclaim assumes a crashed holder is older than `lock_stale_ms`.

## 8. BootFlow adapter (`boot_adapter.hpp`)

`PersistenceBootSaveStore` implements `dg::gameplay::boot::BootSaveStore` over
a `PersistenceService` (constructed from a service or from
`(PersistencePaths, PersistenceOptions)`). Introspection: `service()`,
`last_load()`, `last_save_detail()`, `load_calls()`, `save_calls()`.

`load()` maps the system store outcome to `BootSaveLoadResult`:

| System load status | BootSaveStatus | Data |
|---|---|---|
| `Loaded`, `RecoveredFromBackup` | `Ok` | `has_played_boot_flow = bootFlowPlayed`; `has_saved_language` true only when language is non-empty, canonical in `options.languages`, and `!noLanguageSelect`; `language_code` = canonical string or `""`; `has_game_save = service.has_game_save()` |
| `DefaultsFileMissing` | `NotFound` | defaults; `has_game_save` from `has_game_save()` |
| `DefaultsAfterCorruption` | `Corrupt` | defaults + `error = load detail` (`...; no backup available`) |
| `UnsupportedNewerVersion` | `Corrupt` | defaults + `error = "unsupported newer system save schema: <detail>"` (BootFlow recovers with defaults; `save()` then refuses to overwrite) |
| `IoFailure` | `IoError` | defaults + `error = lock/load detail` |

`save(const BootSystemData&, std::string* error)` maps to
`BootSystemUpdate {has_played_boot_flow = data.has_played_boot_flow,
has_saved_language = data.has_saved_language, language_code =
data.has_saved_language ? data.language_code : ""}`. A
`has_saved_language=false` update never stores `data.language_code`.
`last_save_detail()` mirrors the service detail (`system save written`,
mirror skip/failure text, `refusing to overwrite newer system save: ...`,
etc.); on failure `*error` is that detail (or the error-code name if empty).
`has_game_save` is not persisted by `save()`; it is recomputed from disk on
every `load()` via `has_game_save()` (profile primary/backup or any slot
primary/backup).

With real save directories (`fast_boot_config()` in tests):

- First run on a fresh root: `Checks` loads `NotFound` -> logo completes ->
  `save_boot_state(has_played_boot_flow=true, no language)` writes
  `system.sav` (detail `system save written`, settings untouched) ->
  `LanguageSelect` (default index 0 = `en`) -> confirm saves `"ja"` to system
  and mirrors to `settings.sav` -> `Title` (`language=ja
  continue=disabled`). `save_writes` = 2, `save_calls()` = 2.
- Second run with `system.sav` (`ja`, played) and a saved profile: straight to
  `Title` (`language=ja continue=enabled`), no logo/language state, zero
  saves, `title_continue_enabled = true`.
- Corrupt primary with no backup: adapter reports `Corrupt` (error contains
  `no backup available`); BootFlow sets `save_recovered`, goes through the
  logo and picker, and the logo save rewrites a valid `system.sav`; the
  damaged bytes remain in `system.sav.corrupt`.
- Corrupt primary with a valid `.bak`: `load()` reports `Ok` from
  `RecoveredFromBackup`; BootFlow enters `Title` with no recovery banner and
  no saves; primary is rewritten DGRS and `.corrupt` holds the bad bytes.
- Newer-schema `system.sav`: adapter reports `Corrupt`; logo save fails with
  `refusing to overwrite newer system save: ...` -> `ErrorState`
  (`SaveWriteFailed`, detail starts `boot flow flag:`). Retrying from Error
  (confirm) re-runs and fails identically; the newer file is never modified,
  quarantined, or backed up.
- Saved system with `bootFlowPlayed=true` and no language: only
  `LanguageSelect` runs (logo skipped), confirm saves the chosen language.

## 9. `bootstrap()` behavior

`bootstrap()` is the first-launch helper:

1. validates `options.languages` (`ValidationFailed`, `invalid language
   defaults: ...`; happens before directory creation);
2. `ensure_directories()` creates `<root>/save/slots` and `<root>/config`;
3. locks settings + system (sorted);
4. loads settings (migrating legacy JSON candidates if primary is missing):
   - blocked (`UnsupportedNewerVersion` / `IoFailure`) or
     `DefaultsAfterCorruption` -> `ok=false`, `error = load_block_error
     (settings.error)`, `detail = "settings load failed: " + settings.detail`,
     returns `settings` result. Corrupt primaries are already quarantined to
     `settings.sav.corrupt`; a retry sees a missing file and creates defaults.
   - `DefaultsFileMissing` -> saves default settings (`settings_created =
     true`, status `Loaded`, `used_defaults = false`, detail `created default
     settings.sav`);
   - a newly created default with configured default culture `"ja"` already
     has language `"ja"`;
5. loads system; blocked -> `ok=false` (`system load failed: ...`);
6. runs language sync inline: system is saved only when `system_changed &&
   system.usable()` (never creates `system.sav`); settings are saved only
   when `settings_changed` and settings are usable/missing (e.g. a saved
   system language `"ja"` with no settings file creates `settings.sav` and
   sets `out.settings.value = set_model`); language save failures fail
   bootstrap;
7. success: `ok=true`, detail `bootstrap complete`, `out.language.ok` true.

## 10. Build, tests, and verification

Build wiring: root `CMakeLists.txt` adds `src/persistence` after
`src/gameplay` and `tests/persistence` under `DG_BUILD_TESTS`;
`tests/persistence/CMakeLists.txt` builds `dg_persistence_tests` linking
`dg_persistence` and `dg_warnings`, registered with CTest only for non-PS4
targets. `dg_persistence` uses C++17 (`cxx_std_17`), `/W4 /permissive-` (MSVC)
or `-Wall -Wextra -Wpedantic` (GCC/Clang); library code avoids
`<filesystem>`.

Host verification (2026-12-29, Windows, MinGW GCC 14.2.0, CMake 3.31.6,
Ninja 1.13.2, Release):

```powershell
cmake -S repo -B build-r28 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build build-r28
ctest --test-dir build-r28 --output-on-failure -j 4
.\build-r28\bin\dg_persistence_tests.exe
python tools\save\run_host_tests.py
```

- `dg_persistence_tests`: 25 test cases, 0 failed checks. Coverage: path
  layout/resolution/precedence and dg_save layout parity; language defaults,
  BootConfig seam, ownership/sync/idempotence; typed missing/round-trip/
  atomic backup/corruption quarantine/backup recovery/newer-schema
  preservation; slot lifecycle, out-of-range, sanitize, index-mismatch
  corruption, backup-only, delete, listing/read-only; legacy settings JSON
  migration (candidate priority/failover, kind mismatch, newer version,
  external legacy root, primary legacy envelope v1/v3, garbage); boot-state
  language mirroring/skip/validation; `sync_language` dry-run/persist/subset
  invalidation/blocked loads; `bootstrap` (missing settings, saved system
  mirror, corrupt settings refusal + retry, newer-schema settings); write
  locks (Busy timeout, stale reclaim on/off, lock disable, two-thread
  lost-update test with 2x25 increments, concurrent `create_slot`
  exactly-one-winner, composite-operation lock Busy, `load_all` Busy);
  update helper mutator handling; BootFlow integration over real save
  directories (first/returning run, corrupt recovery, backup recovery
  silent, newer-schema preservation through Error retry, logo-skip picker,
  BootConfig default language, direct adapter save without saved-language
  flag).
- `ctest`: 88/88 tests passed (includes existing `dg_save_tests`,
  `dg_save_tests_ps4sim`, `dg_boot_sequence_tests`, and `dg_persistence_tests`).
- `tools/save/run_host_tests.py`: 30 dg_save tests / 1106 checks / 0 failed
  (dg_save remains standalone and dependency-free).

## 11. PS4 caveats and open items

- Host Windows verification only. The POSIX lock branch (`open(O_CREAT|O_EXCL)`,
  `unlink`, `stat`) compiles only in non-Windows builds and has not been
  compiled/run with the OpenOrbis toolchain in r28; `default_legacy_save_root`
  PS4 branch (`/data/drunken-goddess-reflux`) is compile-time-selected and
  not hardware-tested.
- `dg_platform::resolveAppPaths` PS4 default (`/data/<app>` + `cache` under
  `/temp0`, p27) is not hardware-verified; if `sceSaveData` mounts a different
  path, pass `PersistencePathOptions::root_override`, the runtime
  `--save-root PATH` option, or a `PersistencePaths` with the concrete root.
  `save_io.cpp` uses `sceKernelOpen/Fstat/Pread/Write/Fsync/Close/Rename/Stat/
  Unlink/Mkdir` on Orbis (p27); the POSIX lock branch still needs a hardware
  run.
- Lock files use exclusive-create + unlink without a kernel file lock; on PS4
  the atomic-create semantics of `open(O_CREAT|O_EXCL)` on the target mount
  must be verified. Stale-lock reclaim relies on mtime; clock skew across
  processes could reclaim a live lock if a single write takes longer than
  `lock_stale_ms` (default 30 s).
- b18 findings (u1-u7) were not available during implementation. The
  `LanguageDefaults` / `language_defaults_from_boot_config` seam isolates the
  default culture and supported-subset policy; re-check the 15-culture list,
  `"en"` fallback policy, and BootConfig binding when b18 lands.
- Slot JSON, `SaveSlotSummary`, sanitize limits, and defaults are clean-room
  choices; the original UE slot format and field set remain unresolved.
- Legacy untyped slot files (`saves/slot_<n>.json`) are not migrated; only
  legacy settings JSON / d09 envelopes are. `ErrorCode::Conflict` is reserved.
