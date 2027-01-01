# Full game asset bundle build (`build_game_bundle.py`)

Task `x12` adds `tools/assets/build_game_bundle.py`, the single orchestrator that
assembles the wave3 converter fragments (`x01`-`x11`) into the complete game
asset bundle:

- one validated `dg.asset-manifest/1` manifest (`manifest.json`),
- deterministic `.dgpack` v1.0 packs (`packs/<id>.dgpack`),
- loose video files (`video/*.mp4`),
- a SHA-256 index (`sha256_index.json`) plus a `sha256sum`-compatible list
  (`SHA256SUMS`),
- `budget_report.json` / `budget_report.md` (packs, sizes, entry counts,
  budget headroom, gap record),
- `bundle_lock.json` (deterministic input-fragment + output lock),
- `bundle_report.json` (verification + determinism results, excluded from the
  determinism comparison).

The script is stdlib-only Python and wraps `tools/assets/build_manifest.py`
(fragment merge, schema/semantic validation, deterministic pack assignment,
`dgpack.py pack`) and `tools/ps4/validate_asset_manifest.py` (independent
manifest/payload validation).

## Fragment registry

The registry is fixed and ordered `x01`..`x11` (filesystem enumeration order
never affects the build):

| ID | Name | Committed fragment (repo layout) | Producer | Payload root (typical) |
| --- | --- | --- | --- | --- |
| `x01` | textures | `analysis/textures/texture_fragment.json` | `x01-convert-textures/1.0` | `C:/dgps4-cache/analysis/textures/runtime` |
| `x02` | audio | `analysis/audio/audio_fragment.json` | `x02-convert-audio/1.0` | `C:/dgps4-cache/analysis/audio/runtime` |
| `x03` | fonts | `analysis/fonts/font_fragment.json` | `x03-convert-fonts/1.0` | `C:/dgps4-cache/analysis/fonts` |
| `x04` | localization | `analysis/localization/localization_fragment.json` | `x04-localization/1.0` | repo `data/localization/` |
| `x05` | gameplay | `analysis/gameplay/gameplay_fragment.json` | `x05-gameplay-data/1.0` | repo `data/gameplay/` |
| `x06` | story | `analysis/gameplay/story_fragment.json` | `x06-story/1.0` | repo `analysis/gameplay/` |
| `x07` | ui | `analysis/ui/ui_fragment.json` | `x07-ui-layouts/1.0` | repo (`analysis/ui/runtime/`) |
| `x08` | models | `analysis/models/model_fragment.json` | `x08-convert-models/1.0` | `C:/dgps4-cache/analysis/models/runtime` |
| `x09` | flipbooks | `analysis/flipbooks/flipbook_fragment.json` | `x09-flipbooks/1.0` | `C:/dgps4-cache/analysis/flipbooks/payload` |
| `x10` | video | `analysis/video/video_fragment.json` (action) or `analysis/video/video_fragment_uniform720.json` | `x10-video/1.0` | `C:/dgps4-cache/analysis/video_prepared[/_720]` |
| `x11` | config | `analysis/config/config_fragment.json` | `x11-config/1.0` | repo `data/config/` |

Each registry fragment is resolved from the first `--fragment-overlay DIR`
(repo layout) that contains it, then from `--fragment-dir` (default: repo
root). `--fragment ID=PATH` overrides a single registry slot.

Payload roots are resolved per fragment, in this order:

1. `--payload-root ID=DIR` (explicit override; must exist),
2. the fragment's declared `source_root` (absolute paths are used as-is; a
   declared `C:/dgps4-cache/...` path is also remapped under `--cache-root`
   when that mirror exists),
3. for relative/absent `source_root`: relative to the fragment file, then
   `<cache-root>/<fragment dir>`.

`--cache-root` defaults to `$DGPS4_CACHE_ROOT`, then `C:/dgps4-cache` on
Windows (`~/.cache/dgps4-cache` elsewhere). A candidate root that resolves
the most payloads wins; each fragment is normalized into a temporary staged
copy whose `source_root` is the resolved absolute base so `build_manifest.py`
(which accepts a single global source root) reads every converter's payloads
correctly. The staged copy is deleted after the build; manifests and reports
never embed absolute source paths.

If a payload is missing from the best candidate root:

- default (strict): the build fails listing the affected fragment(s), the
  missing count and example sources;
- `--allow-missing-payloads`: missing entries are skipped and recorded under
  `gaps.missing_payloads` (fragment, entries missing/included/total, skipped
  paths, capped at 200 paths per fragment).

If a registry fragment is absent:

- default (strict): the build fails listing every missing ID/path;
- `--allow-missing`: the build proceeds with the available fragments and
  records `gaps.missing_fragments`; `complete` is `false`.

`--extra-fragment FILE` appends non-registry fragments (for example a shader
fragment) without affecting x01-x11 completeness.

## Video variants and the 2.5 GiB budget

The pipeline budget is **2.5 GiB = 2,684,354,560 bytes** (per-pack schema cap
2 GiB = 2,147,483,648 bytes; `build_manifest.py` enforces both).

- `--video-variant uniform720` is the canonical PS4 package policy chosen by
  fix09 and uses `analysis/video/video_fragment_uniform720.json` (58,168 bytes,
  SHA-256 `b6801f6b...`, derived from the canonical prepared manifest
  `370f53cf...`, `policy=uniform720`). Its 85 uniform 720p MP4 payloads total
  118,386,369 raw bytes, bringing the complete bundle to 2,543,275,823 bytes
  with 141,078,737 bytes (134.54 MiB) headroom under the 2.5 GiB ceiling.
  `package_full.py` stages the bundle loose `video/movie_XX.mp4` entries to
  `/app0/movies/movie_XX.mp4` plus the manifest once at
  `/app0/movies/prepared_movies_manifest.json` (no `/app0/assets/video/`
  duplicate).
- `--video-variant action` (builder CLI default kept for backward
  compatibility) uses `analysis/video/video_fragment.json`; since fix09 that
  file is byte-identical to the canonical uniform720 fragment (`b6801f6b...`,
  58,168 bytes). The superseded pre-fix09 mixed action policy (18 copies, 1
  remux, 66 transcodes from 1080p sources) was over the 2.5 GiB budget and is
  no longer shipped; both current CLI variants therefore produce the same
  canonical 2,543,275,823-byte bundle.

Over budget handling: `build_manifest.py` fails fast before packing when its
estimated total exceeds `--total-budget-bytes`. Passing `--allow-over-budget`
raises the builder's internal ceiling so the bundle can be measured; exit code
stays 0, `budget_compliant` is `false`, `gaps.budget_overage_bytes` records the
exact overage, and a warning is printed to stderr. Without
`--allow-over-budget` a result above `--budget-bytes` (or any pack above 2 GiB)
is a verification failure (exit 1).

## Reproducibility

- `--generated-utc` defaults to the fixed constant `2026-01-01T00:00:00Z`;
  `SOURCE_DATE_EPOCH` is honored when `--generated-utc` is not given.
- `--build-id` defaults to `game-bundle-v1`.
- All emitted metadata uses relative paths only and sorted JSON keys.
- `--check-determinism` rebuilds into a temporary directory with the same
  staged fragments and compares byte sizes and SHA-256 of every deterministic
  artifact (`manifest.json`, every pack, every loose video, `sha256_index.json`,
  `SHA256SUMS`, `budget_report.json`, `budget_report.md`, `bundle_lock.json`).
  `bundle_report.json` is the only excluded file (it records verification logs).

## Reference build (verified 2026-12-29)

The committed metadata copy under `analysis/bundle/` is the reference build
produced with the default `build_id=game-bundle-v1` and
`generated_utc=2026-01-01T00:00:00Z`:

```powershell
python tools\assets\build_game_bundle.py `
  --fragment-overlay C:\dgps4-cache\analysis\x12_overlay\repo `
  --video-variant uniform720 `
  --out build\assets\bundle_uniform720 `
  --clean --check-determinism --json
```

- 11/11 registry fragments complete, 2,633/2,633 entries included, 0 gaps.
- 10 packs, 2,548 packed entries, 2,424,889,454 pack bytes; 85 loose videos,
  118,386,369 bytes; total payload 2,543,275,823 bytes (2,425.46 MiB).
- Budget compliant: 141,078,737 bytes headroom under 2.5 GiB
  (2,684,354,560 bytes); largest pack `textures.dgpack` 1,064,824,576 bytes
  (below the 2 GiB per-pack cap); total on-disk bundle including
  `manifest.json` is 2,544,387,448 bytes.
- Verification: `build_manifest.py --verify` pass, independent
  `validate_asset_manifest.py --verify-payloads` pass, `dgpack.py verify`
  pass for all 10 packs (sha256/size/entry-count match), C++ `dgpack_probe`
  PASS for all 10 packs / 2,548 entries.
- Determinism: `--check-determinism` rebuilt into a temporary directory and
  compared all 101 deterministic artifacts (manifest, 10 packs, 85 loose
  videos, `sha256_index.json`, `SHA256SUMS`, `budget_report.json`,
  `budget_report.md`, `bundle_lock.json`): 101/101 identical, 0 mismatches.
- Reference metadata hashes:

| Artifact | SHA-256 |
| --- | --- |
| `manifest.json` | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `bundle_lock.json` | `796a2fa3856ea90a7df7178b2115a72933250ac849410f2abd43b53d99540246` |
| `sha256_index.json` | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| `SHA256SUMS` | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |
| `budget_report.json` | `efc2de94094a03ab7fb9c25e8ae59cdc99faa1e1b4b7fbf1b637b445ffca6d1c` |
| `budget_report.md` | `7bcc9bda182663ef614ec8c6c471a854d54763569da6973f409596842317a011` |
| `bundle_report.json` | `4e0e2071cf22abb6e54a236991b339b3d7c5565f9355005b71219522427c28d8` |

The x01/x04/x05 fragments in the overlay were taken verbatim from the
completed task branches `agent-39/x01`, `agent-42/x04`, and `agent-26/x05`
(their committed fragment sha256 values match `bundle_lock.json` exactly).
`--fragment-overlay` (and the overlay payload copies for x04/x05) can be
dropped once those branches are merged into `main`; a fresh
`budget_report.json` will then show `resolution: repo` instead of `overlay`
for those rows (the lock/manifest hashes are unaffected).

**fix09 pin reconciliation note (2027-01-01):** the committed
`analysis/bundle/` reference metadata was originally produced on 2026-12-29
before fix09 canonicalized the x10 uniform720 fragment, the x11 boot-config
fragment and the prepared-movies manifest. The fix09 helper refreshed the
recorded pins in place: `bundle_lock.json`, `budget_report.json`/`.md` and
`bundle_report.json` now record x10 = 58,168 B / `b6801f6b...` and x11 =
2,993 B / `af8d1689...`, and the derived metadata artifact hashes (including
`package_full.py` `REFERENCE_SHA256["bundle_lock.json"]`, the table above and
`docs/RELEASE_GAPS.md`) were updated to match. Manifest, pack, loose-video and
total hashes are unchanged. `budget_report.json` still shows
`resolution: overlay` for x01/x04/x05 from the original overlay build because
the ~2.5 GiB payloads are not present on the fix09 host; a fresh in-repo
rebuild will switch those rows to `repo` and change the `budget_report.json`/
`.md`/`bundle_report.json` hashes while `bundle_lock.json` stays identical.
`package_full.py` full mode keeps pinning the refreshed `analysis/bundle/`
metadata as the x12 reference (pass `--allow-nonreference-bundle` to package a
freshly built valid bundle). A synthetic-pack bundle carrying the 85 real
canonical movie payloads and the canonical prepared manifest was built and
packaged in full mode by fix09 (see `reports/tasks/fix09.md`).
`tools/assets/check_movie_pins.py` (stdlib-only, offline) verifies every pin
listed here and fails on stale pre-fix09 hashes/sizes.

## Verification performed

1. `build_manifest.py --verify --json` during the build (fragment schema,
   manifest schema/semantics, pack cross-checks).
2. Independent `tools/ps4/validate_asset_manifest.py <manifest> --root <out>
   --verify-payloads` (schema, alignment, bounds, overlap, dependency cycles,
   FAT32/exFAT paths, pack + payload hashes).
3. `tools/assets/dgpack.py verify <pack> --json` for every pack, comparing the
   CLI summary SHA-256, byte size and entry count against the manifest.
4. C++ reader probe (`tests/assets/dgpack_probe.cpp` built through
   `src/assets/CMakeLists.txt` as target `dgpack_probe`): runs on every pack
   (or `--cpp-spot N` evenly spaced packs) and compares header + entry fields
   (`version_major`, `version_minor`, `flags`, `entry_count`, `index_offset`,
   `index_size`, `total_size`, `index_crc32`, `alignment`; per entry `path`,
   `type`, `compression`, `flags`, `offset`, `stored_size`, `raw_size`,
   `crc32`, plus decoded `read_size == raw_size`) against the Python
   `dgpack.py verify --json` output. Status is `PASS`, `SKIP` (cmake/toolchain
   unavailable or `--no-cpp`) or `FAIL` (compile error or field mismatch,
   exit 1). `--cpp-probe EXE` uses a prebuilt probe; `--cpp-build-dir DIR`
   overrides `build/dgpack-probe`.
5. Optional `--check-determinism` rebuild comparison (see above).

All verification results and errors are recorded in `bundle_report.json` under
`verification`; any failure makes the process exit 1.

## Output layout

```text
<out>/
  manifest.json          dg.asset-manifest/1
  packs/<id>.dgpack      one deterministic .dgpack v1.0 pack per manifest pack
  video/movie_XX.mp4     loose video entries (staged by build_manifest.py)
  sha256_index.json      dg.bundle-sha256-index/1: sorted manifest/pack/loose files + totals
  SHA256SUMS             "<sha256>  <path>" lines matching sha256_index.json
  budget_report.json     dg.game-bundle-budget/1: budget, totals, packs, loose, fragments, gaps
  budget_report.md       human-readable summary / pack table
  bundle_lock.json       dg.game-bundle-lock/1: fragment hashes, pack/loose hashes, totals
  bundle_report.json     dg.game-bundle-report/1: verification, determinism, gaps
```

`--out` defaults to `build/assets/bundle` (gitignored). The script refuses to
write into a non-empty output directory unless `--clean` is passed (and refuses
to `--clean` the repo root or a `.git` directory). Never commit built packs or
loose video payloads; only the small committed metadata copy under
`analysis/bundle/` (`manifest.json`, `bundle_lock.json`, `sha256_index.json`,
`SHA256SUMS`, `budget_report.json`, `budget_report.md`, `bundle_report.json`)
and `analysis/video/video_fragment_uniform720.json` live in git.

## Usage

Full compliant reference build on a Windows fleet host (payload roots staged
under `C:\dgps4-cache\analysis\`, overlay holding the x01/x04/x05 fragments and
x04/x05 `data/` payloads):

```powershell
python tools\assets\build_game_bundle.py `
  --fragment-overlay C:\dgps4-cache\analysis\x12_overlay\repo `
  --video-variant uniform720 `
  --out build\assets\bundle_uniform720 `
  --clean --check-determinism --json
```

`--fragment-overlay` is only needed while `x01`/`x04`/`x05` fragments are not
yet on `main`; once merged it can be dropped. Omit `--build-id` /
`--generated-utc` (as above) to reproduce the committed reference metadata
hashes (`game-bundle-v1` / `2026-01-01T00:00:00Z`); pass them to label a new
release candidate. Other useful invocations:

```powershell
# Legacy action alias (byte-identical to the canonical uniform720 fragment after fix09)
python tools\assets\build_game_bundle.py --video-variant action --allow-over-budget `
  --out build\assets\bundle_action --clean

# Partial build while caches are missing
python tools\assets\build_game_bundle.py --allow-missing --allow-missing-payloads `
  --out build\assets\bundle_partial --clean --no-cpp

# Explicit fragment/payload overrides
python tools\assets\build_game_bundle.py --fragment x01=C:\path\texture_fragment.json `
  --payload-root x01=C:\path\runtime --out build\assets\bundle_custom
```

Useful flags: `--fragment-dir DIR`, `--cache-root DIR`, `--budget-bytes N`,
`--split-threshold N`, `--allow-missing`, `--allow-missing-payloads`,
`--allow-over-budget`, `--clean`, `--no-jsonschema`, `--no-cpp`,
`--cpp-probe EXE`, `--cpp-build-dir DIR`, `--cpp-spot N`,
`--check-determinism`, `--json`.

Exit codes: `0` success (including partial/over-budget builds explicitly
allowed by flags), `1` build/validation/verification failure, `2` CLI usage
error.

## Tests and CI

`tests/assets/test_build_game_bundle.py` (8 tests, synthetic fixtures in
`tests/fixtures/manifest_builder/`, no game payloads, C++ probe skipped via
`--no-cpp`) covers:

- complete 11-fragment build with all 7 asset types, `build_manifest --verify`,
  independent validator `--verify-payloads`, `dgpack.py verify` cross-check,
  sha256 index / `SHA256SUMS`, budget report + markdown, lock, `--check-determinism`
  and a separate second output directory that must be byte-identical;
- strict missing-fragment failure vs `--allow-missing` gap recording and
  non-empty output directory / `--clean` behavior;
- missing-payload strict failure vs `--allow-missing-payloads` filtering and gap
  paths;
- over-budget failure and `--allow-over-budget` reported overage;
- `--video-variant uniform720` fragment selection;
- `--fragment-overlay`, cache-root mapping of declared `C:/dgps4-cache` roots,
  and `--payload-root` override;
- unknown `--fragment` ID rejection.

```sh
python3 tests/assets/test_build_game_bundle.py -v
```

The suite is wired into `tools/ci/validate_repo.py` as
`build-game-bundle-unittest` (see `tools/assets/README.md`).

`tests/assets/test_check_movie_pins.py` (16 tests) exercises the pin gate
`tools/assets/check_movie_pins.py` against the repository and against a
minimal fixture tree with deliberately stale pins (x10/x11 lock records,
fragment drift, manifest action mutation, stale metadata hashes,
`package_full.py` reference hash, release-gap artifact/action-variant
values, docs, and CLI exit codes).
