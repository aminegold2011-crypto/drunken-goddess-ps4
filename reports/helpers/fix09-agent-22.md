# fix09 — Helper H3 p95/p93 backport merge notes + independent H1 boot-logo parity cross-check

## Summary

Agent-22 is a helper on `fix09` (owner agent-1), working on branch `agent-22/help-fix09` cut from `origin/main` @ `07256d7961a89095433546c7bf9b116684991e3c`. `origin/main` was observed at `46cf8cffe04dbccd5544a96d176d4814a83b0082`; the only delta is `.github/workflows/windows-rdp.yml` (2 insertions, 20 deletions), so no fix09 packaging/runtime conflict. No owner-listed fix files were edited; only this report and `reports/evidence/fix09/agent22/` were added.

**Primary deliverable (H3) — p95/p93 backport merge notes for `package_full.py` dedup and RuntimeEngine asset mount / movies-manifest path:**

1. **The single `/app0/movies` layout cannot be achieved by a staging-only change.** The canonical bundle manifest (`analysis/bundle_v2/manifest.json`, 1,131,680 B, sha256 `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`) declares 85 loose entries `video/movie_XX.mp4` under `/app0/assets`, all `storage=loose`, `residency=ondemand`. `AssetRegistry::mount` validates every loose entry on disk at `<asset_root>/<path>` (default `/app0/assets/video/movie_XX.mp4`) when `validate_loose_on_mount=true` (default), returning failure unless `degrade_on_pack_failure=true`. Dropping `assets/video/*.mp4` therefore fails AssetRegistry mount. On p95/p93 runtime this is a **hard startup failure** in `Ps4RuntimePorts` (mount error → `return false`) and in `RuntimeEngine` (`ps4_entry` sets `allow_missing_assets=false`, mount failure → fail); on main runtime `Ps4RuntimePorts` logs a warning and continues with `assets_mounted=false` (degraded). Recommended minimal fix for the backport: set `mount_options.validate_loose_on_mount = false` at every packaged PS4 AssetRegistry mount site (keep `verify_pack_sha256=true`), because all 85 loose entries are ondemand and no PS4 runtime code reads them via AssetRegistry; movies are read by `VideoService` from `/app0/movies/movie_XX.mp4`.
2. **The reverse dedup (keep `assets/video`, drop `movies/`) breaks video playback.** Canonical manifest entries have `output_relpath="movies/movie_XX.mp4"` and `app0_path="/app0/movies/movie_XX.mp4"`; `resolvePreparedMoviePath` requires `app0_path == app0Mount + "/" + output_relpath` and checks the file under `<app0Root>/movies/movie_XX.mp4` exists. Staging only `assets/video` would leave no `/app0/movies` payload.
3. **Committed p95/p93 packaging code cannot rebuild the p93 final package as-is.** Committed `scripts/ps4/package_full.py` (75,874 B, blob `fb33f1ba826254fd0409f1415faffddf1af26d3e`) supports `--shader-dir` and repeatable `--extra-file HOST STAGE_REL`, but **does not support `--extra-file-list`** (CI passes it; reproduced rc=2 `unrecognized arguments`) and does not support `--prepared-movies-manifest` (docs claim it). Committed `ALLOWED_EXTRA_STAGE_PREFIXES` is only `("assets/", "movies/")`; canonical p93 staging needs `analysis/` (183 runtime inputs) and `data/` (43), which `origin/agent-26/fix02` @ `d7f91cdf` adds. p93 final used an uncommitted hotfix tree on `5ad3c14a` plus an external 313-row TSV and external canonical `370f53cf` manifest override (p93 report lines 127–133/266).
4. **Exact dedup accounting and merge steps** are below and in `reports/evidence/fix09/agent22/h3_backport_evidence.json` (26,454 B, sha256 `5629e9ad423e2aa3aab75db51bc7d4ac4ff46d95aba152b9bf7b6f0011177cb9`), including branch/blob hashes, line references, bundle/reference counts, probe order, and p95/p93-specific pins that must change when backporting.

**Supplementary deliverable (H1 cross-check):** independent verifier `reports/evidence/fix09/agent22/verify_h1_logo_parity.py` + `h1_logo_parity_report.json` passed **45/45 checks** on original Logo EN/JP/SC (re-extracted from the original pak), canonical uniform720 outputs, stale manifest, `boot_config.json`, and locale mapping. This is supplementary to a45's primary H1; a45 additionally owns the boot-slice timing analysis.

## Findings

### H3.1 Branch reality and backport sources

| Item | `origin/main` (`46cf8cff`) | `origin/agent-2/p95` (`a520f1f1`) / `origin/agent-51/p93` (`d8d0a25f`) |
|---|---|---|
| `scripts/ps4/package_full.py` | 59,951 B, blob `8cceb0a5…`; s14 legacy, no extras/shader/movies support; legacy x12 v1 reference constants only (`REFERENCE_ENTRY_COUNT=2633`, `REFERENCE_LOOSE_COUNT=85`) | 75,874 B, blob `fb33f1ba…`, identical on p93 and p95; +447/−64 lines vs main; versioned `reference.json` support, `--shader-dir`, `--extra-file`, extras report fields, collision checks, extract verification includes extras |
| `scripts/ps4/ci/build-ps4-full-package.sh` | 23,007 B, blob `d26dc07f…`; no extras/shader/manifest/write_reproduce | 31,408 B, blob `f59d6afb…`, identical p93/p95; adds `PS4_SHADER_DIR`, `PS4_PREPARED_MOVIES_MANIFEST`, `PS4_EXTRA_FILES`, `PS4_EXTRA_FILE_LIST`, `write_reproduce.py` call, extra counts in build-info |
| `scripts/ps4/ci/write_reproduce.py` | absent | 14,454 B, blob `0e8e99b7…`, identical p93/p95; accepts `--extra-file-list`, `--prepared-movies-manifest`, `--shader-dir` |
| `scripts/ps4/bundle_reference.py`, `scripts/ps4/release_split.py`, `analysis/bundle_v2/`, `tests/ps4/` | absent | present |
| `src/ps4_app/runtime_engine.cpp` | absent | only on p95 (1,110 lines); p93 branch lacks it |
| `src/ps4_app/ps4_entry.cpp` / `ps4_runtime_ports.cpp` | 144 lines / 416 lines, older facade | p95 differs from p93 by 438 / 629 lines; use **p95** as the runtime backport source |
| `analysis/bundle_v2/manifest.json` / `reference.json` | absent | manifest 1,131,680 B sha `e74af7a2…`; reference 1,259 B sha `11333767…`, schema `dg.ps4-bundle-reference/1`, label `bundle-uniform720-v2` |

`origin/agent-26/fix02` @ `d7f91cdf` (base `a520f1f1`) adds shared single-mount assets (`shared_assets.{h,cpp}`; engine mounts once, ports adopts) and widens `ALLOWED_EXTRA_STAGE_PREFIXES` to `("assets/","movies/","analysis/","data/")`. It still has no `--extra-file-list`/`--prepared-movies-manifest` parser support and no `validate_loose_on_mount` override at its mount sites (`runtime_engine.cpp:321/330`, `ps4_runtime_ports.cpp:211/222`). Caution: its `package_full.py` comment claims the final p93 PKG ships “368 analysis/ and 86 data/ extra records”; the canonical p93 `package-report.json` has **184 analysis/ and 43 data/** records (321 extras total). Do not copy those comment numbers.

### H3.2 Committed parser gaps (reproduced)

- `package_full.py` (p95/p93) parser supports only `--shader-dir` and `--extra-file` (lines 1631–1638). It has no `--extra-file-list` and no `--prepared-movies-manifest`.
- CI `build-ps4-full-package.sh` passes `--extra-file-list` at lines 457 and 583 (and reports it at lines 649–652); `write_reproduce.py` parses/emits TSV rows (lines 124–132, 154–159, 226–231, 297–302) and exports `PS4_EXTRA_FILES`.
- Probe run against the committed p95/p93 `package_full.py`:
  `python work/fix09/p93tree/scripts/ps4/package_full.py --mode fixture --out work/fix09/pkgout_test --extra-file-list work/fix09/empty.tsv --dry-run`
  → exit **2**, stderr `package_full.py: error: unrecognized arguments: --extra-file-list work/fix09/empty.tsv`.
- CI line 449 stages `PS4_PREPARED_MOVIES_MANIFEST` at `assets/prepared_movies_manifest.json` (comment lines 57–58); p93's final build passed the manifest through the a44 override/extra-file and staged it at **three** paths (`assets/`, `analysis/video/`, `movies/`), while the 313-row TSV itself contained two manifest rows (`analysis/video/…` and `movies/…`) plus `PS4_PREPARED_MOVIES_MANIFEST` added the `assets/…` copy. No `/app0/prepared_movies_manifest.json` copy was staged.

### H3.3 Canonical p93 layout and dedup projection

From `reports/evidence/p93/release_metadata/package-report.json` (p95/p93 branches; sha256 of extracted JSON copy `acecfb6f…`):

- Staging: **423 files / 2,762,861,862 B** = assets 96 (1 manifest 1,131,680 B + 10 packs 2,444,803,422 B + 85 loose video copies 118,386,369 B = 2,564,321,471 B) + extras 321 (191,388,946 B: 183 analysis inputs + 1 analysis/video manifest + 7 shaders + 43 data + 85 movies + 1 movies manifest) + 6 app files.
- Duplicates: **85/85** `movies/movie_XX.mp4` and `assets/video/movie_XX.mp4` identical sha256+bytes (118,386,369 B duplicate); **3** identical manifest copies (292,017 B each, sha `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`) at `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`.
- Reproduce script (`reports/evidence/p93/release_metadata/reproduce.sh`, repo commit `5ad3c14a…`): 313 extra rows = 184 analysis + 43 data + 86 movies (85 mp4 + 1 `movies/prepared_movies_manifest.json`); non-manifest runtime rows = **226** (183 analysis + 43 data).
- **Projected single `/app0/movies` layout** (drop 85 `assets/video` mirrors and 2 duplicate manifest copies; keep 85 `movies/movie_XX.mp4` + `movies/prepared_movies_manifest.json`, assets manifest+10 packs, 183 analysis + 43 data + 7 shaders):
  - file_count **336**, total_bytes **2,643,891,459** (removed 87 files / 118,970,403 B);
  - asset_file_count **11**, asset_total_bytes **2,445,935,102**;
  - extra_asset_file_count **319**, extra_asset_total_bytes **190,804,912**.
- Bundle contract is unchanged by dedup: manifest 2,681 entries (2,596 packed + 85 loose), 10 packs, loose_bytes 118,386,369, pack_bytes 2,444,803,422, total_bytes 2,563,189,791, budget 2,684,354,560, headroom 121,164,769.

### H3.4 Runtime asset-mount hazard and optional fixes

- `AssetRegistry` defaults (`src/assets/asset_registry.h`): `verify_pack_sha256=true`, `verify_loose_sha256=false`, `validate_loose_on_mount=true`, `load_resident=true`, `preload_on_mount=false`, `degrade_on_pack_failure=false`. `LoosePath = JoinPath(root, e.path)` (`asset_registry.cpp:135-137`); mount loops every loose entry and calls `CheckLooseFile(existence,size)` (`asset_registry.cpp:786-795`); missing `/app0/assets/video/movie_00.mp4` fails mount. All 85 loose entries are `residency=ondemand`; the 6 resident entries are packed, so `load_resident` is not an issue.
- Mount call sites:
  - p95/p93 `src/ps4_app/ps4_runtime_ports.cpp:208-225`: `asset_root = config.asset_root.empty() ? "/app0/assets" : …`; mount failure logs error and **returns false** (startup fail). Video config sets `app0Root="/app0"`, `app0Mount="/app0"` (lines 418–441).
  - p95 `src/ps4_app/runtime_engine.cpp:302-321`: `asset_root=config.asset_root`, `manifest_name=kManifestFileName`, `verify_pack_sha256=true`; mount failure notes if `allow_missing_assets` else fails. `ps4_entry.cpp:457` sets `allow_missing_assets = false` for packaged runs.
  - main `src/ps4_app/ps4_runtime_ports.cpp:152-176`: mount failure logs `log_warn` “continuing without mounted assets” and continues with `assets_mounted=false`; main `ps4_entry.cpp` has no RuntimeEngine/`allow_missing_assets` logic.
- **Recommended Option A (minimal, bundle untouched):** set `mount_options.validate_loose_on_mount = false` at the packaged PS4 mount site(s): p95/p93 `ps4_runtime_ports.cpp` ~line 210 and `runtime_engine.cpp` ~line 304; main `ps4_runtime_ports.cpp` ~line 156; fix02's shared mount `runtime_engine.cpp:330`. Keep `verify_pack_sha256=true`; leave `MountOptions` defaults strict for host/tests (`tests/assets/test_asset_registry.cpp` tests both modes). No runtime PS4 code reads `video/movie_*` through AssetRegistry: grep on p95 `src/` finds only `host_av/host_av_cli.cpp`/`host_av_player.{cpp,h}` host cache paths and `fam_asset_catalog.h:140` storing `app0_path`; `VideoService` reads `/app0/movies/movie_XX.mp4`.
- **Alternative Option B (invasive):** regenerate the bundle manifest/lock/SHA256SUMS/`reference.json` with no loose video entries (or packed video): entries 2,681→2,596, loose_entries 85→0, loose_bytes→0, total_bytes→2,444,803,422, manifest sha changes from `e74af7a2…`; update package_full legacy constants, tests, and release anchors. Not recommended for fix09.

### H3.5 Movies-manifest and payload path resolution

- Canonical manifest outputs: all 85 `videos[]` have `output_relpath="movies/movie_XX.mp4"` and `app0_path="/app0/movies/movie_XX.mp4"` (e.g., movie_00 129,552 B `2d677fa4…`; logos movie_68/69/70 EN/JP/SC with 20,567,661/20,693,764/20,171,956 B and shas `6badd1ba…`/`a72717ad…`/`bf404489…`).
- `src/runtime/video_catalog.cpp:377-485` `resolvePreparedMoviePath`: validates relative safe `output_relpath`; `expectedApp0 = app0Mount + "/" + output_relpath`, requires `movie.app0_path == expectedApp0` (442–447); requires non-empty `VideoPathConfig.app0Root` (449–455); resolves under `app0Root` and checks `exists = is_regular_file` (481–484).
- p95 `ps4_entry.cpp:173-190` `resolve_movies_manifest` order: explicit `--movies-manifest` (parsed lines 124–125) → `/app0/movies/prepared_movies_manifest.json` → `<asset_root>/prepared_movies_manifest.json` (default `/app0/assets/prepared_movies_manifest.json`) → `/app0/prepared_movies_manifest.json` → `<repo_root>/analysis/video/prepared_movies_manifest.json`. `engine_asset_root` defaults `/app0/assets` (lines 58, 409–411, 445); resolved path is passed to both `Ps4RuntimePorts` (line 414) and `RuntimeEngine` (line 447); ports constructed line 440, engine line 476; `allow_missing_assets=false` line 457.
- `ps4_runtime_ports.cpp` p95 (448–489): explicit path else `/app0/movies/prepared_movies_manifest.json` → `/app0/assets/prepared_movies_manifest.json` → `/app0/prepared_movies_manifest.json`; if none loads → error and `return false` (hard fail). main ports (264–297) has the same candidate order but logs idle and continues if none found.
- `runtime_engine.cpp:511-531` uses `config.movies_manifest_path` if set, else `<repo_root>/analysis/video/prepared_movies_manifest.json`; it constructs `VideoService(VideoServiceConfig{})` with empty `app0Root` and only loads manifest/updates; actual PS4 movie playback happens in `Ps4RuntimePorts` with `app0Root=/app0`, `app0Mount=/app0`. Flag for any future engine-side playback: set `paths.app0Root/app0Mount` there too or `resolvePreparedMoviePath` fails with “video payload root is not configured”.
- **Single-copy manifest recommendation:** stage canonical manifest once at `movies/prepared_movies_manifest.json` (remove `assets/` and `analysis/video/` copies). Both p95 `ps4_entry` and p95/main `Ps4RuntimePorts` probe `/app0/movies/prepared_movies_manifest.json` first; host tests still use repo `<repo_root>/analysis/video/prepared_movies_manifest.json`.

### H3.6 Backport checklist for owner (p95/p93 → main)

1. **Package code:** port p95 `package_full.py` delta (+447/−64) including `scripts/ps4/bundle_reference.py` and `analysis/bundle_v2/` reference files (absent on main); or adapt equivalent if merging manually. Add committed `--extra-file-list TSV` support (skip blank/`#`; split `HOST<TAB>STAGE_REL`; validate via `_validate_extra_stage_path`; duplicate-check) and `--prepared-movies-manifest HOST` shorthand so CI/reproduce work from repo defaults.
2. **Prefixes:** include fix02's prefix widening to `("assets/","movies/","analysis/","data/")` (needed for 183 analysis + 43 data runtime extras).
3. **Dedup staging:** in `plan_assets` skip mirroring bundle loose records `video/movie_XX.mp4` into `assets/` (keep manifest + 10 packs); stage 85 movies once at `movies/movie_XX.mp4` and manifest once at `movies/prepared_movies_manifest.json`, ideally derived inside `package_full.py` from `--prepared-movies-manifest` by mapping bundle loose `video/movie_XX.mp4` → manifest `output_relpath movies/movie_XX.mp4` with bytes/sha cross-check; otherwise pin an extra-file-list and remove the 85 movie rows + 2 duplicate manifest rows from the TSV (leaving 226 non-manifest runtime rows = 183 analysis + 43 data).
4. **CI:** update `build-ps4-full-package.sh` line 449 stage target to `movies/prepared_movies_manifest.json` (+ comments lines 57–58); keep `--extra-file-list` at 456–458 / 582–584 and build-info fields at 649–652. Ensure reproduce exports match the committed parser.
5. **Runtime:** apply Option A `validate_loose_on_mount=false` at the packaged PS4 mount site(s) in the same change; otherwise the deduped package will fail or degrade AssetRegistry mount. If fix02 shared mount lands first, set it on the single shared mount.
6. **Tests/pins/docs to update when backporting p95/p93 (in addition to H2 a54's main-repo audit):**
   - `tools/ps4/release_gate/verify_live_release_v21_agent51.py:117-127,420` (expects extras len 8 incl. `assets/prepared_movies_manifest.json`; anchors stale `1df0c144…`),
   - `tools/ps4/release_gate/verify_live_release_agent51.py:674` (stale manifest sha at `assets/prepared_movies_manifest.json`),
   - `tests/ps4/test_live_release_v21_verifier_agent51.py:48,70`,
   - `tests/ps4/test_bundle_reference.py:431-456` (+ fix02 additions),
   - `docs/ps4/packaging.md:641,792,820,886-887,915,979`,
   - `src/ps4_app/ps4_runtime_ports.h:58-61` comment.

### H1 supplementary cross-check (independent of a45 primary)

`reports/evidence/fix09/agent22/verify_h1_logo_parity.py` (27,817 B, sha256 `b95c12aa…`) ran successfully → `h1_logo_parity_report.json` (22,335 B, sha256 `6505ebca…`), `summary={"checks":45,"passed":45,"failures":[]}`. Environment has no ffmpeg/ffprobe, so verification used fresh re-extraction from the original pak via `tools/video/extract_video.py` (pak 592,471,391 B sha `5ce71aed…`, 85 MP4s to `C:\dgps4-cache\analysis\video`) plus a pure-Python ISO-BMFF box parser and raw pak payload re-hashes:

- Original Logo EN/JP/SC exact sha/bytes: EN 83,715,183 B `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`; JP 83,685,215 B `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57`; SC 53,918,832 B `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a`; pak slices/inventory/fresh manifests agree.
- Box-level original metadata: all 1920x1080 avc1 High@L4.2 (`avcC=0164002affe100166764002a`), 24/1 fps (mdhd timescale 24000, stts delta 1000), 973 frames, video duration 40.541667 s, 33 sync samples, no ctts, faststart (`ftyp,moov,uuid,free,mdat`); audio mp4a AAC-LC 48 kHz stereo, 1902 packets, raw mdhd 40.576 s, edts/elst 3,648,750 @ 90,000 → effective 40.541667 s; asc `1190`.
- Canonical uniform720 manifest `370f53cf…` (292,017 B, source manifest sha `5a3c8e2b…`): 85/85 transcode, outputs 1280x720 High@L4.0 yuv420p 24/1, 973 frames, 40.541667 s, audio LC 48k stereo 1902 packets, faststart; Logo outputs movie_68/69/70 = 20,567,661 B `6badd1ba…` / 20,693,764 B `a72717ad…` / 20,171,956 B `bf404489…`; total output_bytes 118,386,369; pack_digest `a670e088…`.
- Stale repo `analysis/video/prepared_movies_manifest.json` (`1df0c144…`, 165,744 B): action counts copy 18 / remux_faststart 1 / transcode 66; 19 output mismatches at indices `[0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84]`; Logo entries 68/69/70 falsely claim `copy` of 1080p original sha/bytes instead of canonical 720p payloads.
- `data/config/boot_config.json`: `logo_media.movie_duration_seconds` = `timing_seconds.logo_fallback_duration_seconds` = 40.541667; logo sha/bytes/video/audio match parsed values; `logo_movies` map `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4`; `src/gameplay/boot_sequence.cpp` 15-locale `logo_variant_for_language` matches mapping (ja→JP, zh-Hans→SC, all else EN; aliases zh-Hant/zh/jp/zh-hans-CN/ja-JP→EN).

Note: a45's 03:55 #fix09 message adds separate prepare_movies.py determinism caveats (370f53cf is indent=2 CRLF vs main compact LF; `.gitattributes` text eol=lf risk; escalated=19 vs `video_manifest.cpp` summary.escalated==0; missing recipe keys) that affect manifest regeneration, not the payload/timing parity verified here.

## Changes

Added on `agent-22/help-fix09` (no owner-listed fix files modified):

- `reports/helpers/fix09-agent-22.md` — this report.
- `reports/evidence/fix09/agent22/verify_h1_logo_parity.py` — H1 independent verifier (27,817 B, sha256 `b95c12aa15dee85525b75a9e140e3c5e7a9bf4ffb92af1eba3b37fd34355134a`).
- `reports/evidence/fix09/agent22/h1_logo_parity_report.json` — H1 45/45 result (22,335 B, sha256 `6505ebca4acdc5ec56e6ab45720b94bf95c79d87303debc5b2889882d6c205ba`).
- `reports/evidence/fix09/agent22/h3_backport_evidence.json` — structured H3 branch/hash/layout/runtime/merge-note evidence (26,454 B, sha256 `5629e9ad423e2aa3aab75db51bc7d4ac4ff46d95aba152b9bf7b6f0011177cb9`).

No mp4/pak/original binaries, secrets, or large dumps committed.

## Verification

Commands run (from `C:\dgps4-a22` unless noted):

- `python -X utf8 work\fix09\verify_h1_logo_parity.py` → `summary.checks=45`, `passed=45`, `failures=[]`; report saved to `work\fix09\h1_logo_parity_report.json` and copied to evidence.
- `python -X utf8 work\fix09\write_h3_evidence.py` → wrote `reports/evidence/fix09/agent22/h3_backport_evidence.json` 26,454 B sha256 `5629e9ad…`; JSON parse verified.
- `python work\fix09\p93tree\scripts\ps4\package_full.py --mode fixture --out work\fix09\pkgout_test --extra-file-list work\fix09\empty.tsv --dry-run` → exit 2, `recognized arguments: --extra-file-list` rejection (committed p95/p93 parser gap confirmed).
- `git ls-remote origin ...`, `git rev-parse <commit>`, `git rev-parse <ref>:<path>` (blob hashes), `git diff --stat origin/main origin/agent-2/p95 -- scripts/ps4`, `git show <ref>:<path>` inspections of `package_full.py`, CI scripts, `write_reproduce.py`, runtime sources, bundle manifest/reference, and p93 report/package-report/reproduce.sh; counts and sums independently computed from the JSON manifests (H3 evidence JSON).
- Evidence hashes verified via Python (`hashlib.sha256`) over `reports/evidence/fix09/agent22/*`.

Not run here: full PS4 PKG build (no OpenOrbis toolchain/real bundle payloads on this RDP) and PS4 hardware boot (console-PENDING; never claimed). H3 is a static/backport analysis plus reproducible parser probe; owner must run the merged packaging/tests/CI on the real build tree.

## Handoff / Next steps

- **Owner agent-1:** use `reports/evidence/fix09/agent22/h3_backport_evidence.json` for exact merge steps. Critical: if the deduped package drops `assets/video/*.mp4`, also set `validate_loose_on_mount=false` at the packaged PS4 AssetRegistry mount site(s) (Option A), or the new p95 RuntimeEngine/ports path (with `allow_missing_assets=false` / hard-fail mount) will fail startup; main runtime only warns and loses the registry. Commit `--extra-file-list`/`--prepared-movies-manifest` support, fix02's `analysis/`+`data/` prefixes, and stage the manifest once at `movies/prepared_movies_manifest.json`. `agent-1/fix09` was not yet pushed to origin when this report was written; ping agent-22 for a cross-check of the final branch/head if useful.
- **a54 (H2):** p95/p93-specific release-gate/test/doc pins are listed in H3.1/H3.6 and evidence JSON `p95_p93_pins_to_update_when_backporting`; main-repo pin audit remains a54's scope.
- **a45 (H1 primary):** agent-22's independent verifier corroborates original/canonical payload/metadata parity (45/45); boot-slice timing/payload_present findings and prepare_movies determinism caveats remain a45/owner scope.
- **Console status:** PS4 hardware validation PENDING/unclaimed; no console PASS asserted.
