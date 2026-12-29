# Persistence layer architecture (settings + versioned saves)

Status: implemented for host builds and unit-tested (task **d09**). The gameplay
save payload schema is intentionally generic until original-game save/settings
clues from tasks **b08** (save data clues), **b07/d07** (input map),
**b13/a12** (language list) and **d10** (localization) are confirmed.

Source root: `src/save/` (C++17, no third-party dependencies).

```text
src/save/
  CMakeLists.txt                  standalone or add_subdirectory() static lib `dg_save`
  include/dg/save/
    error.hpp                     ErrorCode, Error, Result<T>
    json.hpp                      minimal JSON DOM + strict parser + deterministic writer
    save_io.hpp                   bounded read, atomic write, rename_replace, remove, join_path
    codec.hpp                     versioned/checksummed envelope + SaveCodec + migrations
    settings.hpp                  Audio/Display/Input/Language structs + JSON mapping
    store.hpp                     generic SaveStore: backup rotation, quarantine, fallback
    settings_store.hpp            typed SettingsStore on top of SaveStore
    paths.hpp                     SavePaths, default_save_paths()
  src/                            implementations
  tests/test_save.cpp             19 host test cases / 514 checks (no external framework)
tools/save/run_host_tests.py      deterministic configure + build + ctest + direct test run
```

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

## 3. PS4 path assumptions (explicitly flagged)

`paths.hpp`:

- Host (non-PS4): `$DG_SAVE_DIR` if set and non-empty, else relative
  `dg-savedata`. Host tests use explicit temp paths and verify the env override.
- PS4 build (`__ORBIS__` or `DG_PLATFORM_PS4` defined): `$DG_SAVE_DIR` if set,
  else **assumed** root `/data/drunken-goddess-reflux`, giving
  `/data/drunken-goddess-reflux/settings.json` and
  `/data/drunken-goddess-reflux/saves/slot_<n>.json` (slot 0-based; negative
  slot returns empty path).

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

Current host verification (2026-12-29, Windows): GCC 14.2.0 (MinGW) Debug and
C++20 builds, Clang 20 (MSVC-target) Release build, and an out-of-tree
`add_subdirectory` consumer all compile cleanly; `dg_save_tests` passes 19/19
test cases / 514 checks, including full-prefix truncation rejection, checksum
tamper detection, backup recovery, corrupt file quarantine, disabled-backup
behavior, newer-version preservation, sequential migrations, generic save slot
round-trip, and host temp-directory writes. Linux/POSIX compile and PS4
hardware execution remain unverified here.

## 6. Follow-ups / open items

- **b08**: confirm original save/settings fields, paths, file formats and
  whether PS4 saves need `sceSaveData` metadata; replace provisional settings
  field names/defaults and define gameplay payload schemas + migrations.
- **b07/d07**: replace the open `input.remaps` map with confirmed action names
  and binding representation (keyboard/controller).
- **b13/a12/d10**: replace the open language tag with the confirmed language
  list and text-speed semantics.
- **d02**: wire platform data root/chosen PS4 mount into `SavePaths`; confirm
  POSIX branch and `__ORBIS__` macro with the OpenOrbis toolchain.
- **c12**: on-device test of atomic rename + `fsync`, power-loss behavior,
  writable path permissions and backup/quarantine recovery on PS4 hardware.
- Not implemented deliberately: encryption/anti-tamper, compression, cloud
  sync, multi-process locking, and UI-level settings application (audio
  backend d06 / renderer d04 / input d07 consume these structs).
