# Converted asset tooling (`.dgpack` v1.0, canonical d03 format)

Canonical format: [`docs/formats/dgpack.md`](../../docs/formats/dgpack.md)
(C++ reader in `src/assets/`, unit tests + deterministic fixture in
`tests/fixtures/dgpack/` and `tests/assets/test_dgpack.cpp`).

## Python tool

`tools/assets/dgpack.py` packs, lists, verifies and extracts `.dgpack` v1.0 bundles:

```sh
python3 tools/assets/dgpack.py pack tests/fixtures/dgpack/manifest.json -o out.dgpack
python3 tools/assets/dgpack.py list out.dgpack --json
python3 tools/assets/dgpack.py verify out.dgpack --json
python3 tools/assets/dgpack.py extract out.dgpack out_dir
```

`tools/assets/make_fixture.py` regenerates the deterministic synthetic fixture
(`tests/fixtures/dgpack/`), and `tools/assets/test_dgpack.py` runs the Python
fixture/CLI tests:

```sh
python3 tools/assets/make_fixture.py --check tests/fixtures/dgpack
python3 tools/assets/test_dgpack.py --fixture-dir tests/fixtures/dgpack
```

The previous d12 chunked-format prototype is superseded; its design document is
retained at `docs/formats/converted_assets.md` for provenance only.

## Manifest builder (`build_manifest.py`)

`tools/assets/build_manifest.py` merges converter fragments
(`dg.asset-fragment/1`) into a validated `dg.asset-manifest/1` manifest,
assigns deterministic pack IDs/alignment, calls `tools/assets/dgpack.py pack`
for every pack, stages loose video files and can re-verify the result:

```sh
# Build packs + manifest (repeat --fragment for every converter, any order)
python3 tools/assets/build_manifest.py \
  --fragment tests/fixtures/manifest_builder/fragments/core.json \
  --fragment tests/fixtures/manifest_builder/fragments/textures.json \
  --fragment tests/fixtures/manifest_builder/fragments/fonts.json \
  --fragment tests/fixtures/manifest_builder/fragments/audio.json \
  --fragment tests/fixtures/manifest_builder/fragments/video.json \
  --fragment tests/fixtures/manifest_builder/fragments/localization.json \
  --fragment tests/fixtures/manifest_builder/fragments/gameplay.json \
  --out build/assets/manifest.json --build-id fixture-v1 --verify

# Verify an existing tree without rebuilding (validator --root --verify-payloads
# + dgpack.py verify + manifest/pack index cross-check)
python3 tools/assets/build_manifest.py --manifest build/assets/manifest.json --verify
python3 tools/ps4/validate_asset_manifest.py build/assets/manifest.json \
  --root build/assets --verify-payloads
```

Fragment schema, alignment/codec/pack rules, CLI options and per-converter
handoff commands (`e01`-`e08`) are documented in
[`docs/formats/asset_fragment.md`](../../docs/formats/asset_fragment.md).
Synthetic fixtures live in `tests/fixtures/manifest_builder/` and tests run
with:

```sh
python3 tests/assets/test_build_manifest.py -v
```

## Gameplay data compiler (`compile_gameplay_data.py`, x05)

`tools/assets/compile_gameplay_data.py` compiles the committed `e08` gameplay
extracts (`analysis/gameplay/extracted/`, 60 files) and the `b02` 406-row asset
census (`analysis/gameplay/data_assets.json`) into 25 deterministic runtime
JSON datasets, all under `data/gameplay/`, plus `data/gameplay/index.json`
(sha256/size/counts metadata, not a fragment entry) and
`analysis/gameplay/gameplay_fragment.json` (`dg.asset-fragment/1`, 25 `data`
entries sorted by path). It verifies input hashes/counts before writing and
writes nothing on failure:

```powershell
python tools\assets\compile_gameplay_data.py
python tools\assets\compile_gameplay_data.py --check
python tools\assets\compile_gameplay_data.py --check --json
python tests\assets\test_compile_gameplay_data.py -v
python tools\assets\build_manifest.py `
  --fragment analysis\gameplay\gameplay_fragment.json `
  --out $env:TEMP\dg_x05_manifest\manifest.json --verify --no-jsonschema --json
```

`config` is the only `resident` dataset (priority 4, pack `core`); 24 `preload`
datasets (priorities 20-60) pack into `data`. The real fragment yields 25
manifest entries (1 stored + 24 zlib, 742,676 pack bytes) and validates with
`tools/ps4/validate_asset_manifest.py --verify-payloads`. Dataset schemas,
envelopes, index/fragment formats, counts, dependency graph and known gaps
(4 unresolved text refs, 17 unresolved tips keys, 24 census rows not
extracted, 44 in-scope decode issues, duplicate skill-item IDs 6/7/8, raw-root
`r03_bundle`) are documented in
[`docs/formats/gameplay_data.md`](../../docs/formats/gameplay_data.md).

## Audio converter (`convert_audio.py`)

Task `x02`: converts e03's decoded WAVs into raw PCM s16le runtime payloads
(cache only) and emits metadata-only `analysis/audio/audio_fragment.json`
(890 game entries, streaming BGM/long Voice, ondemand SE/short Voice/ME):

```sh
python tools/assets/convert_audio.py
python tests/assets/test_convert_audio.py -v
python tools/assets/build_manifest.py \
  --fragment analysis/audio/audio_fragment.json \
  --out /tmp/dg_x02_check/manifest.json --verify --json
```

Conversion rules, path/cue mapping, loop/priority/residency policy, pack
budgets, exclusions and reproduce commands are documented in
[`docs/audio/audio_conversion.md`](../../docs/audio/audio_conversion.md).

## Flipbook animation atlases (`convert_flipbooks.py`, x09)

`tools/assets/convert_flipbooks.py` converts the 74 e05 Paper2D flipbook WebPs
into runtime RGBA8 atlas pages, `dg.anim-flipbook/1` descriptors and a
`dg.asset-fragment/1` fragment (committed metadata in `analysis/flipbooks/`,
payloads in `C:\dgps4-cache\analysis\flipbooks\`). See
[`docs/formats/flipbook_animation.md`](../../docs/formats/flipbook_animation.md)
and `analysis/flipbooks/README.md`; tests are in
`tests/assets/test_convert_flipbooks.py` (requires Pillow for WebP cases).

## Model/material converter (`convert_models.py`)

`tools/assets/convert_models.py` (task x08) validates the e05 static-mesh GLBs and material
params JSON from the derived cache (`C:\dgps4-cache\analysis\models`), emits byte-identical
GLB copies + normalized material JSON + catalog/index under the cache runtime directory, and
writes the committed `analysis/models/model_fragment.json`:

```powershell
python tools\assets\convert_models.py
python tests\assets\test_convert_models.py -v
python tools\assets\build_manifest.py --fragment analysis\models\model_fragment.json `
  --out $env:TEMP\dg_x08_manifest\manifest.json --verify --json
```

Fragment entries: 89 `raw/glb` (`models/static/<slug>`) and 265 `data/json` (263 materials,
catalog, index). The current d04/s06 runtime is 2D-only; see `analysis/models/README.md`
§ "Runtime asset conversion (task x08)" for counts, schema and runtime scope.


## Asset pipeline validation gate (`check_asset_pipeline.py`)

`tools/assets/check_asset_pipeline.py` is the stdlib-only CI gate for the
wave3 converted-asset pipeline. It is offline, needs no original game files and
writes all test payloads into a temp directory (nothing large is committed):

```sh
python3 tools/assets/check_asset_pipeline.py               # full gate (+ C++ probe)
python3 tools/assets/check_asset_pipeline.py --no-cpp      # skip C++ probe
python3 tools/assets/check_asset_pipeline.py -v            # also show subcheck logs
python3 tools/assets/check_asset_pipeline.py --cpp-build-dir build/asset-pipeline-gate/cpp
python3 tools/assets/check_asset_pipeline.py --cpp-probe /path/to/dgpack_probe
```

Subchecks (each prints `[PASS]`, `[FAIL]` or `[SKIP]`; final line is
`ASSET-PIPELINE-GATE: PASS|FAIL subchecks=N failed=N skipped=N ...`; exit 0
when no subcheck fails, `SKIP` is allowed):

| Subcheck | Coverage |
| --- | --- |
| `metadata` | Schema + semantic validation of every committed `dg.asset-fragment/1` fragment and `dg.asset-manifest/1` manifest under `analysis/`, `tests/fixtures/` and `docs/ps4/examples/` (payloads are **not** required to exist; canonical paths, per-type `meta` JSON schema, alignment/codec/storage/stream/deps rules, duplicate conflict policy are checked). |
| `determinism.generated` | Writes tiny synthetic stand-ins for all 7 asset types (textures, audio, font, data, video, shader, raw), zlib + stored + stream + `gpu_direct` + loose video + cross-fragment deps + exact duplicate entries to a temp tree, builds twice (sorted fragments + `--generated-utc` vs reversed fragments + `SOURCE_DATE_EPOCH=1798502400`), asserts byte-identical manifest/packs/loose files, runs `build_manifest.py --verify`, `validate_asset_manifest.py --root --verify-payloads`, independent path/alignment/budget/pack-index policy checks, and repacks every emitted pack manifest with `dgpack.py pack`. |
| `determinism.committed` | The same two-build determinism/verification/policy/repack checks over the committed fixtures in `tests/fixtures/manifest_builder/`. |
| `dgpack-cpp-crosscheck` | Builds `tests/assets/dgpack_probe.cpp` through `src/assets/CMakeLists.txt` (also registered as CTest `dgpack_cpp_probe_fixture`) and compares its JSON header/entry table and decoded sizes against the Python `dgpack.py` parser for every generated/committed fixture pack plus `tests/fixtures/dgpack/sample.dgpack`. Reported `SKIP` when cmake or a C++ toolchain is unavailable or with `--no-cpp`; compile or comparison errors are `FAIL`. |
| `x-compiler-selftests` | Runs every offline compiler selftest with no arguments (exit 0 = pass): `tools/assets/selftest_*.py` / `*_selftest.py` and wave3 x-task regression suites `tests/assets/test_convert_*.py` (currently `test_convert_audio.py`, `test_convert_flipbooks.py`, `test_convert_fonts.py`, `test_convert_models.py`). Reported `SKIP` when none are present. |

Metadata unit tests for the gate live in `tests/assets/test_check_asset_pipeline.py`:

```sh
python3 tests/assets/test_check_asset_pipeline.py -v
```

The gate is wired into `tools/ci/validate_repo.py` as `asset-pipeline-gate`
(`--no-cpp` in `--quick` mode; full mode reuses the build dir
`<build-root>/asset-gate-cpp` for the C++ probe), `asset-pipeline-unittest` and
`build-manifest-unittest`, and runs in both jobs of
`.github/workflows/build-host.yml` (Linux GCC and Windows MSVC).

## Canonical movie/bundle pin checker (`check_movie_pins.py`; fix09)

`tools/assets/check_movie_pins.py` is a deterministic, offline, stdlib-only
checker for the canonical prepared-movie pack and every downstream pin that
records it. It exits 0 when all checks pass and 1 otherwise; `--json` prints a
machine-readable result and `--repo-root DIR` checks another tree (used by the
tests to prove stale pins are rejected).

```sh
python3 tools/assets/check_movie_pins.py
python3 tools/assets/check_movie_pins.py --json
python3 tests/assets/test_check_movie_pins.py -v
```

It verifies the canonical `analysis/video/prepared_movies_manifest.json`
(292,017 B CRLF, SHA-256 `370f53cf...`, 85 `uniform720` transcodes,
`escalated=0`, recomputed `pack_digest_sha256 a670e088...`), both byte-identical
58,168 B video fragments (`b6801f6b...`), all 11 fragment pins and metadata
artifact hashes in `analysis/bundle/` (`bundle_lock.json`,
`budget_report.json`/`.md`, `bundle_report.json`, `manifest.json`, `README.md`),
`scripts/ps4/package_full.py` reference hashes/counts,
`analysis/release_gaps.json` artifacts and action-variant arithmetic,
`docs/RELEASE_GAPS.md` artifact rows, and the movie/bundle doc pins. It also
rejects stale pre-fix09 hashes/sizes (for example the old `60,170` B x10 lock
pin, the old compact manifest, and the superseded action-variant projection) in
the active metadata/doc files.

## Texture converter (`convert_textures.py`, `derive_texture_semantics.py`; x01)

`tools/assets/convert_textures.py` converts the e01 extracted PNG cache
(`C:\dgps4-cache\analysis\textures`) into 1,101 runtime texture payloads
(1,035 `/Game/` Texture2D/Texture2DArray assets; 8 arrays flattened to 74
layers) and emits metadata-only `analysis/textures/texture_fragment.json`
(`dg.asset-fragment/1`, 843,707 B, sorted by path, deterministic). Formats:
PF_BC7→bc7, PF_DXT5→bc3, PF_DXT1→bc1, PF_BC5→bc5 (R,G), PF_B8G8R8A8→bgra8,
PF_G8→r8; 256-byte GPU-direct alignment; UI entries single-mip preload
priority 32 (`ui` pack), other textures ondemand priority 128 (`textures`
pack). Binary payloads stay in cache under
`C:\dgps4-cache\analysis\textures\runtime`.

The encoder is the C++17 helper `tools/assets/native/texture_codec.cpp`
(compiled on demand into temp cache, with vendored `stb_image`, `stb_dxt`,
`bc7enc`, `bcdec`; see `tools/assets/native/README.md`). sRGB flags come from
`analysis/textures/texture_semantics.json`, derived from the e09 render-probe
dump with `tools/assets/derive_texture_semantics.py`.

```sh
python tools/assets/derive_texture_semantics.py \
  --render-dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl \
  --out analysis/textures/texture_semantics.json
python tools/assets/convert_textures.py --dry-run --json
python tools/assets/convert_textures.py --jobs 4
python tests/assets/test_convert_textures.py -v
python tools/assets/build_manifest.py \
  --fragment analysis/textures/texture_fragment.json \
  --source-root C:\dgps4-cache\analysis\textures\runtime \
  --out "$env:TEMP\x01_validate\assets\manifest.json" --build-id x01-check --verify --json
```

Full policy, format/mip/sRGB/path rules, exclusion table, budgets and
limitations are in
[`docs/rendering/texture_pipeline.md`](../../docs/rendering/texture_pipeline.md).
## Localization compiler (`compile_localization.py`, x04)

`tools/assets/compile_localization.py` compiles the committed e07 extracts under
`analysis/text/extracted/` (plus b13's `analysis/text/localization_map.json`)
into the compact deterministic runtime bundle and asset fragment:

```powershell
python tools\assets\compile_localization.py             # regenerate outputs
python tools\assets\compile_localization.py --check     # verify committed bytes
python tests\assets\test_compile_localization.py -v     # 10 stdlib tests
```

Outputs (all LF, deterministic, small derived data):

- `data/localization/localization.json` — 1,489,004 B, sha256
  `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854`;
  minified `dg-loc` v1 accepted by d10's `LocTable`/`Localizer`:
  17 tables, 1,447 canonical `namespace.key` entries x 15 languages
  (21,705 non-empty values, 0 missing, 0 empty), explicit fallback chains
  (default `en`; `es-419 -> es -> en`). Cross-checked byte-for-byte against
  e07's `localization_dgloc.json`, `localization_wide.csv`,
  `aggregates.json` and `unicode_audit.json`; engine/plugin `.locres` data is
  excluded (zero key/namespace overlap).
- `data/localization/index.json` — metrics, per-language/table counts, UI
  language menu order/labels, exact C++ `lookup_chains`, source hashes and
  provenance (not packed).
- `analysis/localization/localization_fragment.json` — one `data/json` entry
  `data/localization/strings`, `residency: "preload"`, `priority: 60`,
  `meta: {dataset: "localization", encoding: "utf-8", schema: "dg-loc/1"}`.
  `build_manifest.py --fragment analysis\localization\localization_fragment.json
  --out <temp>\manifest.json --verify --json` packs it zlib-compressed into
  the `data` pack (477,535 B verified).

Schemas: `schemas/localization/dg_loc_runtime.schema.json` and
`schemas/localization/localization_index.schema.json`. Full specification and
verification evidence: [`docs/formats/localization_bundle.md`](../../docs/formats/localization_bundle.md).

## Full game bundle orchestrator (`build_game_bundle.py`, x12)

`tools/assets/build_game_bundle.py` orchestrates the x01-x11 converter
fragments through `build_manifest.py` and emits the manifest, `.dgpack` packs,
loose video, `sha256_index.json` + `SHA256SUMS`, `budget_report.json` /
`budget_report.md`, `bundle_lock.json` and `bundle_report.json`. It resolves
per-fragment payload roots (including `C:/dgps4-cache` remapping under
`--cache-root` and `--payload-root ID=DIR` overrides), verifies with
`build_manifest.py --verify`, `validate_asset_manifest.py --verify-payloads`,
`dgpack.py verify --json` for every pack and the C++ `dgpack_probe` reader
(`--no-cpp` to skip, `--cpp-spot N` for a deterministic subset), and can
rebuild into a temp directory to prove determinism (`--check-determinism`):

```powershell
# With x01/x04/x05 staged in an overlay until their branches merge
python tools\assets\build_game_bundle.py `
  --fragment-overlay C:\dgps4-cache\analysis\x12_overlay\repo `
  --video-variant uniform720 --check-determinism `
  --out C:\dgps4-cache\x12_bundle\uniform720 --clean --json

python tests\assets\test_build_game_bundle.py -v
```

Design, registry, budget/variant rules, verification and flags are documented
in [`docs/ps4/bundle_build.md`](../../docs/ps4/bundle_build.md). The committed
metadata copy of the reference build is in `analysis/bundle/`.
