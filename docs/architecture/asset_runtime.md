# Asset runtime: `AssetRegistry` (task r10)

Status: implemented and verified on the Windows host (GCC 14.2.0, Clang 20 and
MSVC 19.44, C++17 and C++20). PS4 path/root selection is implemented behind
compile-time platform checks, but has not been compiled with OpenOrbis or run
on PS4 hardware yet.

This document describes the runtime asset layer in `src/assets/`: how a
`dg.asset-manifest/1` manifest is validated, how `.dgpack` bundles and loose
files are mounted, how logical asset IDs are resolved and cached, and what
other subsystems can rely on. Format and pipeline background live in
`docs/formats/dgpack.md`, `docs/ps4/asset_pipeline.md` and
`docs/formats/asset_fragment.md`.

## 1. Scope and source layout

| File | Responsibility |
| --- | --- |
| `src/assets/asset_registry.h` | Public API: manifest constants/enums/metadata structs, `AssetRegistry::MountOptions`, lookups, loading, cache controls, typed accessors, streaming, stats, platform path helpers. |
| `src/assets/asset_registry.cpp` | Mount/verification pipeline, pack catalog cross-check, dependency ordering, cache/eviction, streaming and typed loaders. |
| `src/assets/asset_manifest.cpp` | Manifest parser and semantic validator mirroring `tools/ps4/validate_asset_manifest.py` and `docs/ps4/asset_manifest.schema.json`. |
| `src/assets/asset_manifest_internal.h` | Internal `detail::parse_manifest_document()` shared by the registry and validation entry point. |
| `src/assets/manifest_json.{h,cpp}` | Internal strict RFC 8259 JSON parser (no third-party dependency). |
| `src/assets/sha256.{h,cpp}` | Internal SHA-256 implementation used for pack/loose/entry verification. |
| `src/assets/dgpack.{h,cpp}` | Existing dgpack v1.0 reader; r10 appends manifest/registry error codes to `dg::assets::ErrorCode`. |

All new code is clean-room C++17, standard library only, and lives in the
existing `dgpack` static library (`dg::assets` alias). CMake wiring in
`src/assets/CMakeLists.txt`:

- adds `sha256.cpp`, `manifest_json.cpp`, `asset_manifest.cpp` and
  `asset_registry.cpp` to the library;
- builds `asset_registry_tests` (linked against `dgpack`);
- when Python 3 is found, generates the synthetic fixture at configure/build
  time into `<build>/src/assets/asset_registry_fixture` via
  `tests/assets/make_asset_registry_fixture.py` and registers two CTest cases:
  `asset_registry_cpp_tests` and `asset_registry_fixture_validator`;
- the top-level CMake forces `DGPACK_BUILD_TESTS` to `DG_BUILD_TESTS`, so host
  full builds include the tests automatically; `src/assets` can also be
  configured standalone (`cmake -S src/assets -B <dir>`).

No generated binary fixture is committed. Only text fragments
(`tests/fixtures/asset_registry/fragments/registry_extra.json`, 2,427 bytes)
and the generator script are new in the tree; packs and loose files are built
from the committed synthetic sources under
`tests/fixtures/manifest_builder/source/` plus a generated 10,000-byte stream
probe.

## 2. Manifest model and validation

`AssetRegistry::validate_manifest_json(json, *info, *packs, *entries)` parses
and validates a manifest without touching the filesystem. It returns:

- `ErrorCode::ManifestParseFailed` for malformed JSON (strict parser rejects
  duplicate keys, trailing data, lone surrogates, excessive nesting, etc.);
- `ErrorCode::ManifestInvalid` for schema/semantic violations.

Output pointers are written only on success, so callers can pass sentinel
values and rely on them staying unchanged on failure.

The C++ validator mirrors the Python manifest validator: schema/game ID
constants, version and timestamp rules, `alignment_policy`, `io_hints`,
`packs[]` (unique IDs/paths, size bound, SHA-256 format, priority range,
`packs/<id>.dgpack` path convention), `entries[]` (canonical lowercase path,
unique paths, type/format/storage/codec/residency rules, alignment, offset
bounds and non-overlap, block table contiguity, dependency existence and
acyclicity, strict per-type `meta` shapes, GPU/stream constraints). The
public structs retain everything the runtime needs:

- `ManifestInfo` — top-level metadata and alignment/IO hints;
- `PackEntry` — declared pack plus mount-resolved `resource_path`,
  `available` and `error`;
- `AssetEntry` — declared entry plus `pack_index`, parsed metadata union
  (`TextureMeta`, `AudioMeta`, `VideoMeta`, `FontMeta`, `DataMeta`,
  `ShaderMeta`, `RawMeta`), dependency list and optional SHA-256.

Enum helpers (`asset_category_name`, `parse_asset_category`, etc.) and
`pack_type_for_category()` are public so tooling and tests can map manifest
categories to dgpack index types (`texture`, `audio`, `video`, `data`,
`font`; `shader` and `raw` map to dgpack `Other`).

## 3. Mount lifecycle and `MountOptions`

Entry points:

```cpp
Status AssetRegistry::mount(const MountOptions& options, AssetRegistry& out);
Status AssetRegistry::mount_from_manifest_text(std::string_view manifest_json,
                                               const MountOptions& options,
                                               AssetRegistry& out);
```

`mount()` resolves the asset root, reads `<root>/<manifest_name>` (default
`manifest.json`) and delegates to `mount_from_manifest_text()`. A failed mount
leaves an already-mounted `out` registry completely unchanged; a registry is
move-only.

### Root resolution

`resolve_asset_root(explicit_root)` picks, in order:

1. non-empty `explicit_root` (trailing `/` or `\` trimmed, preserving `C:/`);
2. non-empty `DG_ASSET_ROOT` environment variable;
3. platform default: `/app0/assets` (`kManifestPs4AssetRoot`) when compiled
   with `__ORBIS__`, `__PS4__` or `DG_TARGET_PS4`, otherwise `./assets`
   (`kManifestHostDefaultRoot`).

`compiled_for_ps4()` reports the compile-time target;
`default_asset_root(bool ps4_target)` returns `/app0/assets` or `./assets`
explicitly. Resource paths are always `<resolved_root>/<relative manifest
path>`; pack and loose entries follow the `docs/ps4/asset_pipeline.md` layout
(`assets/manifest.json`, `assets/packs/<id>.dgpack`, loose videos at
`assets/<path>`), which is also what the x12 full-game bundle assembly
produces and what the e11 `build_manifest.py` fixture pipeline emits.

### `MountOptions`

| Option | Default | Effect |
| --- | --- | --- |
| `asset_root` | `""` | Explicit root; empty uses the resolution rules above. |
| `manifest_name` | `"manifest.json"` | Manifest file name relative to the root. |
| `verify_pack_sha256` | `true` | Verify each pack file's SHA-256 against `packs[].sha256`. |
| `verify_loose_sha256` | `false` | Also verify loose-file SHA-256 during mount (size is always checked). |
| `verify_entry_sha256` | `false` | Verify an entry's raw payload SHA-256 on load/stream when the manifest declares one. |
| `validate_loose_on_mount` | `true` | Check loose files exist with the declared size at mount; otherwise check lazily on access. |
| `load_resident` | `true` | Eagerly load `residency=resident` entries into the pinned cache. |
| `preload_on_mount` | `false` | Also load all `residency=preload` entries (priority/path order). |
| `degrade_on_pack_failure` | `false` | Keep entries resolvable when a pack/loose check fails and return errors on access instead of failing mount. |
| `cache_budget_bytes` | 64 MiB | Raw-payload cache budget; `0` means unlimited. |

### Mount steps

1. Parse and validate the manifest document.
2. Resolve pack/loose resource paths; mark every pack available.
3. For each declared pack (manifest order): read the file, check declared byte
   size (`PackCatalogMismatch`), optionally verify whole-pack SHA-256
   (`ChecksumMismatch`), open it with `AssetPack::open_memory()` (format/CRC
   errors surface with their dgpack `ErrorCode`), then cross-check the pack
   index against the manifest (`ValidatePackCatalog`):
   - every manifest entry bound to the pack exists in the pack index;
   - pack entry type, compression (`stored`/`zlib`) and
     `offset`/`stored_size`/`raw_size` match the manifest;
   - no extra pack entry exists that the manifest does not declare for that
     pack.
4. If `validate_loose_on_mount`, check each loose entry's existence and size,
   optionally SHA-256.
5. If `load_resident`, load every resident entry (dependencies first) and pin
   it in cache.
6. If `preload_on_mount`, preload all preload-class entries sorted by
   ascending priority then path.

Strict mode returns the first failure (`PackUnavailable`, `ChecksumMismatch`,
`PackCatalogMismatch`, dgpack format errors, loose `IoError`/`SizeMismatch`).
With `degrade_on_pack_failure=true`, a failed pack is marked
`available=false` with `error` recorded; its entries remain discoverable and
resolve their resource path, but loading or streaming them returns
`PackUnavailable`. Failed loose files are skipped at mount and report their
error on access; resident/preload sweeps skip unavailable packs.

## 4. Lookup and resource paths

- `find(id)` / `contains(id)` normalize the query with the dgpack
  `normalize_path()` rules (ASCII lowercase, `/` separators, duplicate/trailing
  slash and `.`/`..` handling) and look up the canonical logical ID. Invalid or
  unknown IDs return `nullptr`/`false`.
- Entry pointers and references returned from `find()`, `entries()`,
  `packs()` and typed accessors stay valid while the registry remains mounted;
  re-mounting or destroying the registry invalidates them.
- `pack_resource_path(pack_id)` returns `<root>/<pack.path>` or empty.
- `resource_path(id)` returns the loose file path for loose entries or the
  containing pack path for packed entries (empty if unknown).
- `loose_path(id)` returns the path only for loose entries.
- `dependency_order(id, out)` fills a dependency-first topological order with
  the requested entry last, using an iterative DFS. It clears `out` on call and
  returns `false` (leaving `out` cleared in practice) for unknown IDs.

## 5. Loading, residency and dependencies

`AssetBytes` is `std::shared_ptr<const std::vector<uint8_t>>`; cache hits
return the same shared buffer instance.

- `load(id, out)` resolves the entry, rejects `residency=stream` with
  `StreamEntry`, loads transitive dependencies first (via topological order),
  then loads the entry. `out` is untouched on failure.
- Dependencies that are themselves stream entries fail with
  `DependencyFailed`; a failed dependency load is wrapped in
  `DependencyFailed` with the underlying message. `dependency_loads` counts
  dependency payload reads.
- On a miss, the payload is read from the pack (`AssetPack::read`, including
  CRC/size checks and stored/zlib decoding) or loose file (size checked;
  optionally SHA-256), optionally checked against the manifest entry SHA-256,
  then inserted into cache.
- `preload(id)` loads any non-stream entry into cache.
- `preload_all()` loads all `residency=preload` entries in ascending
  `priority`, then path order.

Residency policies:

| Residency | Runtime behavior |
| --- | --- |
| `resident` | Loaded at mount when `load_resident=true`; pinned in cache and never evicted (manual `evict()` returns `InvalidArgument`). |
| `preload` | Loaded by `preload_on_mount` or `preload_all()`; evictable, ranked after `ondemand` at equal priority. |
| `ondemand` | Loaded only on explicit `load()`/typed access (or as a dependency); evictable first at equal priority. |
| `stream` | Never accepted by `load()`/typed whole-entry loaders (`StreamEntry`); accessed with `stream_chunk()`. |

## 6. Cache policy and statistics

The cache maps canonical path to a shared payload buffer, size, LRU tick and
pinned flag. `cache_budget_bytes == 0` disables the limit.

- Before inserting a new payload, `EnsureRoom(size)` checks whether the
  payload can fit at all given the budget and pinned resident bytes (if not, it
  fails without evicting anything and increments `cache_limit_hits`), then
  evicts non-pinned entries worst-first until the payload fits.
- Eviction order among evictable entries: higher `priority` number first;
  at equal priority `ondemand` before `preload` (then other non-resident);
  then least-recently-used (`last_used` tick, updated on hits and inserts);
  then lexicographic path.
- `set_cache_budget_bytes(bytes)` immediately trims evictable entries
  worst-first if the budget shrinks; pinned residents remain.
- `evict(id)` removes one cached non-resident entry (`NotFound` if not cached,
  `InvalidArgument` if resident/pinned).
- `clear_cache()` drops all non-resident cached entries; pinned entries stay.
- `stats()` returns cumulative counters plus gauges:
  - counters: `cache_hits`, `cache_misses`, `loads` (payloads read from
    storage), `evictions`, `failed_loads` (storage/decode/hash failures),
    `dependency_loads`, `cache_limit_hits`, `bytes_read`, `bytes_evicted`,
    `stream_reads`, `stream_bytes`;
  - gauges: `cache_bytes`, `cache_entries`, `pinned_bytes`.
- `reset_stats()` zeroes the counters while preserving the three gauges.

A failed fit does not cache the payload and counts as one `cache_limit_hits`.
CRC/decode/SHA failures count as `failed_loads` and are not cached.

## 7. Typed accessors

All typed accessors check mounted state (`InvalidArgument`), lookup
(`NotFound`) and manifest type (`TypeMismatch`), load dependencies first, and
return metadata plus the cached payload:

| API | Required manifest type | Result fields |
| --- | --- | --- |
| `load_texture(id, TextureAsset&)` | `texture` | `entry`, `TextureMeta`, `gpu_direct`, `align`, `raw_size`, `bytes` |
| `load_audio(id, AudioAsset&)` | `audio` | `entry`, `AudioMeta`, `format`, `raw_size`, `bytes` |
| `load_video(id, VideoAsset&)` | `video` | `entry`, `VideoMeta`, `loose`, `resource_path`, `size`, `bytes` |
| `load_font(id, FontAsset&)` | `font` | `entry`, `FontMeta`, `format`, `raw_size`, `bytes` |
| `load_data(id, DataAsset&)` | `data` | `entry`, `DataMeta`, `format`, `raw_size`, `bytes` |
| `load_text(id, TextAsset&)` | `data` with `meta.encoding == "utf-8"` | `entry`, `DataMeta`, `text` (copy of payload as UTF-8 string) |

Loose videos are not read into RAM or cached: `load_video` validates the loose
file (existence/size, plus SHA-256 when `verify_entry_sha256` is on), sets
`loose=true`, fills `resource_path` for the platform video player
(`libdg_video`), and leaves `bytes` null. Packed videos load normally and also
report their containing pack as `resource_path`. `load_text` rejects non-UTF-8
data entries with `TypeMismatch`; `load_data` accepts any encoding.

## 8. Streaming reads

For entries with `residency=stream` (packed, `chunk_size` required):

- `stream_chunk_count(id)` returns
  `ceil(raw_size / chunk_size)` or `0` for non-stream/unknown entries.
- `stream_chunk(id, chunk_index, out)` validates the entry and range
  (`OutOfBounds` past the last chunk), reads
  `[offset + chunk_index*chunk_size, +chunk_size)` (clamped to `raw_size`)
  directly from the opened pack buffer, and returns the bytes without caching
  the whole entry. `stream_reads`/`stream_bytes` count successful reads.
- Unavailable packs return `PackUnavailable`; unknown IDs return `NotFound`;
  non-stream entries return `InvalidArgument`.

Note: current chunk reads copy from the in-memory pack buffer loaded at mount.
The API is deliberately chunk-shaped so a later PS4 backend can swap in
`pread`/double-buffered async IO behind the same contract; manifest entry
SHA-256 is not verified per stream chunk (whole-pack SHA-256 is verified at
mount when enabled).

## 9. Error codes

`dg::assets::ErrorCode` keeps existing dgpack values unchanged and appends:
`ManifestParseFailed`, `ManifestInvalid`, `PackCatalogMismatch`,
`PackUnavailable`, `TypeMismatch`, `DependencyFailed`, `StreamEntry`,
`CacheLimitExceeded`.

`Status` carries `code` and a non-empty human-readable `message` on failure;
`Status::ok()` / `operator bool` check success. No exceptions are thrown for
malformed assets or I/O errors in the registry paths.

## 10. Host tests and synthetic fixture

`tests/assets/test_asset_registry.cpp` runs six sections (589 checks total):

1. `manifest_validation` — valid fixture plus malformed JSON and semantic
   mutations mapped to `ManifestParseFailed`/`ManifestInvalid`, confirming
   output parameters remain untouched on failure.
2. `mount_and_lookup` — 9 packs / 22 entries mount, canonical lookup
   normalization, resource/loose/pack paths, resident pinning stats, eviction
   errors, `clear_cache`, unmounted behavior, in-memory manifest mount, root
   resolution (`/app0/assets`, `./assets`, explicit, `DG_ASSET_ROOT`).
3. `typed_accessors` — texture/audio/font/data/text/video metadata and
   payloads, `gpu_direct`, zlib vs stored, loose video resource path without
   RAM load, type mismatches and non-UTF-8 text rejection.
4. `residency_dependencies_streaming` — dependency order and transitive load
   stats, cache-hit behavior, preload/preload_all priority order, stream chunk
   boundaries/content and error paths.
5. `cache_policy` — LRU tie-breaking, priority-first eviction, residency rank,
   budget shrink/trim, pinned residents, failed-fit accounting, `reset_stats`.
6. `failure_modes` — on writable copies: missing pack (strict/degraded),
   corrupt payload SHA on/off, bad magic, truncated pack, missing/wrong-size/
   wrong-SHA loose video, catalog/manifest disagreement, entry SHA mismatch,
   invalid manifest mount, missing manifest, failed mount leaving mounted
   registry unchanged.

Fixture generator: `tests/assets/make_asset_registry_fixture.py --out-dir DIR`
merges the seven `tests/fixtures/manifest_builder/fragments/*.json` fragments
plus `registry_extra.json` and a generated stream probe through
`tools/assets/build_manifest.py` (fixed build ID `r10-synthetic-fixture`,
fixed timestamp `2026-12-29T00:00:00Z`). Result: 9 packs / 22 entries with
invariant raw payloads and entry metadata. Compressed stored sizes (and therefore
pack/manifest byte hashes) depend on the Python interpreter's zlib
implementation: on the recorded MinGW GCC C++20 full build (CMake-selected
Python 3.14.11) the generated manifest SHA-256 was
`b9a62ace7e23c28fa67eef1e6a8a4348640d326d91b5406b3b9977cc90743b14` (58,030 pack
bytes), while running the script with the shell's Python 3.12.10 (zlib 1.3.1)
produced `f7b12e80592241b51532d47ecfb74c5390d9409dd5b54afced83372b33112e6a`
(57,976 pack bytes). The C++ tests assert raw sizes/payloads, not compressed
pack sizes, so both pass. CTest also runs
`tools/ps4/validate_asset_manifest.py --verify-payloads` on the generated root.

## 11. Integration contract and known limits

- Call `AssetRegistry::mount()` once during boot after the asset root is
  known; keep one registry alive for the runtime (move-only, not copyable).
- Lookups and resource-path helpers are read-only after mount and safe to call
  from multiple threads; cache mutation (`load*`, `preload*`, `evict`,
  `clear_cache`, `set_cache_budget_bytes`, `stream_chunk`, stats resets) is
  intended for a single owner thread until a locking/async scheduler lands.
- Entry/typed pointers and shared payload buffers remain valid until the
  registry is destroyed or re-mounted. Typed accessors copy the pointer and
  buffer handle, so callers can hold `AssetBytes` after cache eviction.
- Mounting reads each whole pack into memory via `AssetPack::open_memory()`
  (with pack SHA-256 verification); maps/mmaps, direct-memory pools and async
  IO are not implemented yet. Tuning for PS4 (`mmap`/`pread`, 4 KiB streaming
  alignment, direct-memory allocation) is the main follow-up.
- `AssetRegistry` consumes x12's assembled root as-is: it requires only the
  documented `manifest.json` + `packs/*.dgpack` + loose paths layout and does
  not know about converter/X12 internals.
- `getenv` is wrapped with `_dupenv_s` on MSVC to stay warning-clean under
  `/W4 /WX`; other compilers use `std::getenv`.
